# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Engine-level analysis chain: CEA performance -> throat sizing -> contour -> regen march -> screening flags.

Each step calls the verified component model; this module adds no physics of its own except the bookkeeping stated
here (docs/models/engine-api.md):
  delivered c* = eta_c* c*_ideal;  Isp_sl = c* Cf_amb / g0 with Cf_amb the CEA 1-D ambient thrust coefficient
  (no divergence, boundary-layer or separation loss unless the nozzle module is applied);  mdot = F / (Isp_sl g0);
  A_t = mdot c* / Pc;  Bartz driving temperature T0 = T_c,ideal eta_c*^2 (Huzel & Huang SP-125 p.102 design practice).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from bsep_sim.heat.pointcheck import off_points, smooth_points
from bsep_sim.engine import wall_limit
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.provenance import manifest
from bsep_sim.geometry import bell_angles
from bsep_sim.geometry import contour as ct
from bsep_sim.heat import regen
from bsep_sim.materials import liner as liner_mod
from bsep_sim.props.fluids import COOLPROP, FUEL_COOLANTS
from bsep_sim.textio import input_file, read_user_text
from bsep_sim.thermochem import cea

G0 = 9.80665
CF_CHECKED_ETA = 0.909   # lowest measured c* over the CEA value of the 14 windows in data/validation/delivered_cf_cr171714.csv (test 166, 28.3 to 30.3 s)
MIN_FLAME_T = 900.0   # K: below this CEA returns decomposition products, not a flame


@dataclass
class EngineResult:
    config: EngineConfig
    perf: object
    cstar: float
    isp_sl: float
    cf_amb: float
    mdot: float
    mdot_fuel: float
    mdot_ox: float
    thrust: float
    contour: object
    regen: object | None = None
    channels: object | None = None
    coolant_mdot: float | None = None
    liner: object | None = None
    gas: object | None = None
    rough_gas: object | None = None
    coating_gas: object | None = None
    circuits: list = field(default_factory=list)          # analysed cooling circuits, empty without cooling or without its march
    summary: dict = field(default_factory=dict)
    flags: list = field(default_factory=list)
    manifest: dict = field(default_factory=dict)


class _Station3:
    """Linear in local wall radius: chamber->throat on x<0, throat->exit on x>0 (picklable)."""

    def __init__(self, s, con):
        self.s, self.con = s, con
        self.r_c, self.r_t, self.r_e = float(con.r[0]), con.r_t, float(con.r[-1])

    def __call__(self, x):
        s = self.s
        if s.points:
            return float(np.interp(x / self.r_t, *zip(*s.points)))
        r = float(self.con.radius(x))
        if x <= 0:
            return s.throat + (s.chamber - s.throat) * (r - self.r_t) / (self.r_c - self.r_t)
        return s.throat + (s.exit - s.throat) * (r - self.r_t) / (self.r_e - self.r_t)


class _Helix:
    """Channel angle (rad) along x from helix_points."""

    def __init__(self, pts, r_t):
        self.x, self.a, self.r_t = [p[0] for p in pts], [math.radians(p[1]) for p in pts], r_t

    def __call__(self, x):
        return float(np.interp(x / self.r_t, self.x, self.a))


def gas_side_ratio(path):
    """(label, x/r_t, h/Bartz) from a CFD ratio table; '# label: ...' is its first comment line."""
    p = input_file(path, working_dir=False)
    if not p.exists():
        raise ValueError(f"gas_side.ratio_table {path} not found")
    lines = read_user_text(p).splitlines()
    label = next((ln.split(":", 1)[1].strip() for ln in lines if ln.lower().startswith("# label:")), p.stem)
    rows = [ln.split(",") for ln in lines if ln.strip() and not ln.startswith("#")]
    if [c.strip() for c in rows[0][:2]] != ["x_over_rt", "h_ratio"]:
        raise ValueError(f"{path}: columns must be x_over_rt, h_ratio")
    x, h = np.array([[float(v) for v in r[:2]] for r in rows[1:]]).T
    if len(x) < 2 or np.any(np.diff(x) <= 0) or np.any(h <= 0):
        raise ValueError(f"{path}: x_over_rt must increase and h_ratio must be > 0")
    return label, x, h


class _Split:
    """2 branches per channel outside [x1, x2] (given / r_t), else 1."""

    def __init__(self, span, r_t):
        self.a, self.b = span[0] * r_t, span[1] * r_t

    def __call__(self, x):
        return 1 if self.a <= x <= self.b else 2


class _Roof:
    """Roof facet angles of a printed helical channel, following the contour slope (heat.regen.roof_angles)."""

    def __init__(self, k, con, helix):
        self.k, self.con, self.helix = k, con, helix
        self._t, self._h = _Station3(k.wall, con), _Station3(k.height, con)

    def __call__(self, x):
        e, lo, hi = 1e-5, self.con.x_injector, self.con.x_exit
        a, b = max(x - e, lo), min(x + e, hi)
        s = (float(self.con.radius(b)) - float(self.con.radius(a))) / (b - a)
        hx = self.helix(x)
        if self.k.roof_helix_at == "closeout":      # constant pitch: tan(helix) grows with radius, so the closeout side is steeper
            r, t, h = float(self.con.radius(x)), self._t(x), self._h(x)
            q = math.hypot(1.0, s)
            hx = math.atan(math.tan(hx) * (r + (t + h) / q) / (r + t / q))
        ov = self.k.roof_overhang_deg
        if self.k.roof_overhang_points:
            ov = float(np.interp(x / self.con.r_t, *zip(*self.k.roof_overhang_points)))
        return regen.roof_angles(hx, s, math.radians(ov), self.k.build == "nozzle_up")


class _Const:
    def __init__(self, v):
        self.v = v

    def __call__(self, x):
        return self.v




R_T_DRAWN = (1e-5, 100.0)     # throat radius a contour is drawn for, m: far wider than any engine, to catch a slip in the inputs that set it


def build_contour(cfg: EngineConfig, r_t: float):
    c = cfg.chamber
    if not c.contour_xr and not R_T_DRAWN[0] <= r_t <= R_T_DRAWN[1]:      # said here, or the chamber length gets the blame
        raise ValueError(f"the throat radius {'is' if c.r_t is not None else 'comes out at'} {r_t:.3g} m, outside {R_T_DRAWN[0]:g} to {R_T_DRAWN[1]:g} m: check "
                         + ("the throat radius (chamber.r_t)" if c.r_t is not None else "the chamber pressure (operating.pc) and the thrust (chamber.thrust)"))
    if c.contour_xr:
        x, r = np.asarray(c.contour_xr, dtype=float).T
        i = int(np.argmin(r))
        x = x - x[i]
        return ct.Contour(x=x, r=r, r_t=float(r[i]), x_injector=float(x[0]), x_exit=float(x[-1]),
                          segments=(("imported contour", float(x[0]), float(x[-1])),))
    tn, te = bell_angles.of_chamber(c)
    geo = dict(r_t=r_t, r_c=r_t * math.sqrt(c.contraction), theta_conv=math.radians(c.theta_conv_deg),
               r_cu=c.r_cu_over_rt * r_t, r1=c.r1_over_rt * r_t, r2=c.r2_over_rt * r_t, eps=c.eps,
               divergent=c.divergent, alpha=cfg.deg(c.alpha_deg), theta_n=cfg.deg(tn), theta_e=cfg.deg(te), l_frac=c.l_frac, n=300,
               gamma=moc_gamma(cfg) if c.divergent in ("tic", "toc") else None, moc_start=c.moc_start)
    return ct.build(l_cyl=ct.l_cyl_for_lstar(c.l_star, **geo), **geo)


def chamber_contraction(cfg) -> float:
    """Chamber to throat area ratio: of the imported contour when there is one, else the input."""
    pts = cfg.chamber.contour_xr
    return (pts[0][1] / min(r for _, r in pts)) ** 2 if pts else cfg.chamber.contraction


def exit_pressure(res) -> float:
    """Static pressure at the nozzle exit, Pa, of the full-flowing 1-D expansion, with the finite-area combustor and freeze point of the config."""
    from bsep_sim.nozzle import performance
    o, eps = res.config.operating, res.config.chamber.eps
    pn = o.pc / getattr(res.perf, "pinj_over_pinf", 1.0)
    if o.freeze_eps is not None:
        from bsep_sim.thermochem import expansion
        return pn / expansion.frozen_from(pn, o.of, o.freeze_eps, eps, o.ipa_dfh_source, o.fuel_T, o.prop).pc_over_pe
    return pn / performance.cea_pc_over_pe(pn, o.of, eps, o.ipa_dfh_source, o.frozen, o.prop, o.fuel_T)


def moc_gamma(cfg: EngineConfig) -> float:
    """Gamma for the MOC contour: the input, else CEA frozen chamber cp/(cp - R), as bsep_sim.cfd.euler2d.from_engine."""
    if cfg.chamber.moc_gamma is not None:
        return cfg.chamber.moc_gamma
    o = cfg.operating
    perf = cea.performance(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb,
                           fuel_T=o.fuel_T, **o.prop)
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    R = 8314.462618 / perf.mw_chamber
    return float(tr.cp / (tr.cp - R))


NO_FEED = "p_in=None needs a feed block (injector dP/Pc) to set the jacket outlet pressure"
WATER_P_IN = "WATER coolant needs p_in"
NO_WALL_T = "losses.boundary_layer needs a cooling block (wall temperature) or losses.t_wall_over_t0"


def certain_stops(cfg) -> list[str]:
    """Reasons why analyze() will refuse a config that the schema accepts, as far as the config alone shows them."""
    out = []
    for k in cfg.cooling or []:
        if k.p_in is None and (cfg.feed is None or k.coolant == "WATER"):
            out.append(NO_FEED if cfg.feed is None else WATER_P_IN)
    if cfg.losses is not None and cfg.losses.boundary_layer and cfg.cooling is None and cfg.losses.t_wall_over_t0 is None:
        out.append(NO_WALL_T)
    return list(dict.fromkeys(out))


def analyze(cfg: EngineConfig, run_regen: bool = True, gas_scale: float = 1.0, ipa_table: bool = False, judge_wall: bool = True) -> EngineResult:
    """gas_scale multiplies the Bartz constant. It exists only to evaluate the held-out residual band
    (engine/band.py); any value other than 1 is flagged and is not a design value. ipa_table swaps the IPA property
    model for a table of it (heat.regen.IPATableCoolant), for design studies; off by default. judge_wall holds the hot wall to the limit of its liner
    (heat.wall_section.judge); callers that hold it to a limit of their own switch it off."""
    if not gas_scale > 0:
        raise ValueError(f"gas_scale must be > 0, got {gas_scale}")
    o, c = cfg.operating, cfg.chamber
    cold = _cold_ipa(cfg)
    if cfg.film is not None and (o.finite_area or o.freeze_eps is not None):
        raise ValueError("operating.finite_area and operating.freeze_eps are not available with a film block (its performance is two stream tubes)")
    perf = cea.performance(o.pc, o.of, c.eps, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb, fuel_T=o.fuel_T,
                           finite_area_cr=chamber_contraction(cfg) if o.finite_area else None, freeze_eps=o.freeze_eps, **o.prop)
    if not (math.isfinite(perf.tc) and perf.tc >= MIN_FLAME_T):
        raise ValueError(f"O/F {o.of:g} for {o.oxidizer}/{o.fuel} at {o.pc / 1e5:g} bar gives a chamber temperature of "
                         f"{perf.tc:.0f} K: below {MIN_FLAME_T:.0f} K there is no sustained combustion and CEA returns only "
                         "the propellants' decomposition products. Choose an O/F inside the burnable range")
    cstar = o.eta_cstar * perf.cstar
    isp_sl = cstar * perf.cf_amb / G0
    if not (math.isfinite(isp_sl) and isp_sl > 0):
        raise ValueError(f"sea-level thrust coefficient {perf.cf_amb:.3g} is not positive at Pc {o.pc / 1e5:g} bar, ambient "
                         f"{o.p_amb / 1e5:g} bar, expansion ratio {c.eps:g}: the chamber pressure is too low for the nozzle "
                         "to produce thrust at this ambient pressure")
    film_perf = None
    if cfg.film is not None and cfg.film.performance_penalty:
        from bsep_sim.heat import film as fm
        fr = cfg.film.fraction
        film_perf = fm.film_performance_penalty(o.pc, o.of / (1 - fr), fr, c.eps, basis="fuel", frozen=o.frozen,
                                                p_amb=o.p_amb, dfh_source=o.ipa_dfh_source, fuel_T=o.fuel_T, **o.prop)
        cstar = o.eta_cstar * film_perf.cstar
        isp_sl = o.eta_cstar * film_perf.isp_amb
    if c.thrust is not None:
        mdot = c.thrust / (isp_sl * G0)
        r_t = math.sqrt(mdot * cstar / o.pc / math.pi)
    else:
        r_t = c.r_t
        mdot = o.pc * math.pi * r_t ** 2 / cstar
    thrust = mdot * isp_sl * G0
    con = build_contour(cfg, r_t)
    mf, mo = mdot / (1 + o.of), mdot * o.of / (1 + o.of)
    res = EngineResult(cfg, perf, cstar, isp_sl, isp_sl * G0 / cstar, mdot, mf, mo, thrust, con)
    res.gas_scale, res.ipa_table = gas_scale, ipa_table
    if cold:
        res.flags.append(cold)
    if gas_scale != 1.0:
        res.flags.append(f"GAS SIDE SCALED x{gas_scale:.4g} on the Bartz constant: residual-band evaluation only. "
                         "Excluded from design values")
    if film_perf is not None:
        res.summary.update(film_eta_cstar=film_perf.eta_cstar, film_eta_isp_amb=film_perf.eta_isp_amb,
                           of_core=o.of / (1 - cfg.film.fraction))
        res.flags.append(f"film {cfg.film.fraction:.0%} of fuel: two-stream-tube penalty (unmixed film = upper bound on "
                         f"the loss, over-predicted the CR-171714 penalty), film eta_c* {film_perf.eta_cstar:.3f} "
                         "multiplies the input eta_c*")
    res.flags.append(f"Cf_amb is CEA 1-D ({'frozen' if o.frozen else 'shifting'}), no divergence/BL/separation loss "
                     f"(CEA ambient mode: {perf.amb_mode})")
    if o.oxidizer == "LOX" and o.ox_T is not None and o.ox_p is None:
        res.flags.append(f"ASSUMED: oxygen pressure {o.prop['ox_p'] / 1e5:.1f} bar abs at the injector inlet, 1.2 times the chamber pressure. Only operating.ox_T is given. Enter operating.ox_p to replace it")
    if o.eta_cstar < 0.95:
        res.flags.append("T0 = Tc eta_c*^2 applied below eta_c* 0.95: SP-125 states it at 0.975 (extrapolation)")
    if o.eta_cstar < CF_CHECKED_ETA:
        res.flags.append(f"THRUST AND ISP: c* efficiency {o.eta_cstar:g} is below {CF_CHECKED_ETA:g}, the lowest at which the thrust coefficient was compared with a test (LOx/ethanol, "
                         "NASA CR-171714). It is that of fully mixed gas. Poor mixing or unburnt propellant can also lower what the nozzle delivers, which is not modelled")
    res.summary.update(r_t_mm=r_t * 1e3, d_t_mm=2e3 * r_t, r_c_mm=float(con.r[0]) * 1e3, r_e_mm=float(con.r[-1]) * 1e3,
                       length_mm=(con.x_exit - con.x_injector) * 1e3, l_star_m=con.l_star(), mdot=mdot, mdot_fuel=mf,
                       mdot_ox=mo, thrust_sl=thrust, isp_sl=isp_sl, cstar=cstar, cf_amb=res.cf_amb, tc_ideal=perf.tc)
    if o.finite_area:
        res.summary.update(chamber_mach=perf.chamber_mach, p_inj_over_p_nozzle=perf.pinj_over_pinf, p_nozzle_stagnation=o.pc / perf.pinj_over_pinf)
        res.flags.append(f"FINITE-AREA COMBUSTOR: gas leaves the cylinder at Mach {perf.chamber_mach:.3f}, the nozzle runs from {o.pc / perf.pinj_over_pinf / 1e5:.2f} bar for "
                         f"{o.pc / 1e5:.2f} bar at the injector. c* and Cf are referred to the injector-end pressure (docs/models/thermochem-expansion.md)")
    if o.freeze_eps is not None:
        res.flags.append(f"FREEZE POINT: equilibrium to area ratio {o.freeze_eps:g}, composition held from there. The flow-field and kinetics tools keep their own expansion")
    from bsep_sim.engine import propellants, size_limits
    propellants.assess(res)
    res.flags += ["SIZE: " + size_limits.text(r) for r in size_limits.check(con, cfg.limits) if not r["ok"]]
    _nozzle(res)
    if cfg.cooling is not None and run_regen:
        _regen(res)
        if judge_wall:
            _judge_wall(res)
        res.flags.extend(wall_limit.flags(cfg, con))
    elif cfg.feed is not None:
        _budget(res)
    if cfg.cooling is None and cfg.screens is not None and cfg.screens.head_end:
        from bsep_sim.heat import head_end
        head_end.run(res)                          # says that it was not checked
    if cfg.structures is not None and cfg.structures.joints:
        from bsep_sim.structures import joints
        res.joints = joints.of(res)
        res.flags.extend(joints.flags(res.joints))
    if cfg.injector_face is not None and (run_regen or cfg.cooling is None):
        from bsep_sim.heat import injector_face as _face
        _face.run(res)
    if cfg.uncooled is not None:
        if cfg.gas_side is not None and cfg.gas_side.model == "integral":
            raise ValueError("uncooled chamber: the integral gas side needs the wall temperatures of a cooling march, use the Bartz model")
        from bsep_sim.heat import uncooled
        _regen(res)
        uncooled.run(res)
    if cfg.losses is not None:
        if run_regen or cfg.losses.t_wall_over_t0 is not None:
            _losses(res)
        else:
            res.flags.append("delivered Isp: not evaluated without the cooling march (it needs the wall temperature)")
    res.manifest = manifest(cfg)
    return res


def _judge_wall(res):
    from bsep_sim.heat import wall_section
    w = wall_limit.wall_limit(res.config, tensile_table=True)
    if w.limit is not None:
        wall_section.record(res, wall_section.judge(res, w.limit), w.source if w.source.startswith("the ") else "the " + w.source if w.source.startswith("end of") else w.source)


def hot_faces(res):
    """[(circuit index, leg index, hottest metal at the hot face at each station of the leg, K, or None where the 2-D section cannot be solved)]. The march with
    the heat that spreads sideways added, never below the march (heat.wall_section). The strength, creep and coating checks read this."""
    from bsep_sim.heat import wall_section
    out = []
    for i, c in enumerate(res.circuits):
        for j, leg in enumerate(c["legs"]):
            try:
                d = wall_section.over_march(res, c, i, leg)
            except (RuntimeError, ValueError):
                d = None
            out.append((i, j, None if d is None else np.asarray(leg.arrays()["T_wg"], float) + d))
    return out


def _losses(res):
    """Boundary-layer and kinetic decrements of the delivered sea-level Isp (docs/models/nozzle-losses.md). Applied to
    the divergence-corrected thrust coefficient: CF = CF_div - dCF_kin - dCF_BL, Isp = c* CF / g0 with the delivered c*."""
    from bsep_sim.nozzle import kinetics, losses, performance, separation as sep
    cfg, o, lc = res.config, res.config.operating, res.config.losses
    ncf = lambda m: res.flags.append(f"delivered Isp: {m}")
    sm = res.summary
    if sm.get("nozzle_separated"):
        ncf("not evaluated, the nozzle is separated at this point")
        return
    pe = exit_pressure(res)
    gam = sep.gamma_equivalent(o.pc / res.perf.pinj_over_pinf / pe, cfg.chamber.eps)
    lam = sm.get("lambda_div")
    cf_mom_vac = (lam if lam is not None else 1.0) * (res.perf.cf_vac - pe * cfg.chamber.eps / o.pc)
    d_cf_bl = d_cf_kin = 0.0
    if lc.boundary_layer:
        if res.regen is not None:
            st = stations(res)
            i = np.argsort(st["x"])
            tw = lambda x: float(np.interp(x, st["x"][i], st["T_wg"][i])) / sm["T0_gas"]
            tw_note = "regen-march hot-wall temperature"
        elif lc.t_wall_over_t0 is not None:
            tw, tw_note = lc.t_wall_over_t0, f"given T_w/T_0 = {lc.t_wall_over_t0:g}"
        else:
            raise ValueError(NO_WALL_T)
        tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
        bl = losses.boundary_layer(res.contour, res.mdot, tr.mu, gam, tw)
        d = losses.bl_thrust_coefficient_loss(res.contour, bl, o.pc, o.of, gam, o.ipa_dfh_source, o.frozen, o.prop, o.fuel_T)
        d_cf_bl = d["dcf_vac"]
        sm.update(bl_theta_exit_mm=bl.theta_exit * 1e3, bl_delta_star_exit_mm=bl.delta_star_exit * 1e3,
                  bl_delta_star_throat_mm=bl.delta_star_throat * 1e3, bl_cd_displacement=d["cd_displacement"],
                  d_cf_bl=d_cf_bl, d_isp_bl=res.cstar * d_cf_bl / G0, eps_effective=d["eps_prime"])
        res.boundary_layer = bl
        ncf(f"boundary layer {d_cf_bl / d['cf_vac_inv']:.2%} of vacuum CF (Bartz 1955 integral momentum thickness, Powell "
            f"TM 33-548 A-1, wall: {tw_note}, BL starts at the injector face, no measured LOx/IPA BL loss: UNVALIDATED)")
    if lc.kinetics:
        try:
            k = kinetics.kinetic_efficiency(res.contour, o.pc, o.of, o.ipa_dfh_source, o.fuel_T, o.prop)
            d_cf_kin = (1.0 - k.eta) * cf_mom_vac
            sm.update(eta_kin=k.eta, eta_kin_frozen_bound=k.eta_frozen, d_cf_kin=d_cf_kin,
                      d_isp_kin=res.cstar * d_cf_kin / G0)
            ncf(f"kinetics eta {k.eta:.4f} (frozen-from-throat bound {k.eta_frozen:.4f}); GRI-Mech 3.0 H/C/O subset "
                "outside its 10 atm / 2500 K validation, equilibrium to the throat, UNVALIDATED")
        except (ValueError, RuntimeError, KeyError) as e:
            ncf(f"kinetic loss not evaluated: {e}. No delivered Isp is given, because it would leave this loss out")
            return
    if lam is None:
        ncf("no divergence efficiency for this contour: components reported, no delivered Isp total")
        return
    cf = sm["cf_sl_div"] - d_cf_kin - d_cf_bl
    sm.update(cf_sl_delivered=cf, isp_sl_delivered=res.cstar * cf / G0)
    ncf(f"{sm['isp_sl_delivered']:.2f} s sea level = divergence {sm['isp_sl_div']:.2f} - boundary layer "
        f"{sm.get('d_isp_bl', 0.0):.2f} - kinetics {sm.get('d_isp_kin', 0.0):.2f} s. c* efficiency is the input "
        f"{o.eta_cstar:g}. Injector mixing/vaporisation losses are inside that input")


def delivered_losses(sm):
    """Names of the losses inside isp_sl_delivered of a summary, for its label."""
    return "divergence" + (", boundary layer" if "d_isp_bl" in sm else "") + (", kinetics" if "d_isp_kin" in sm else "")


def _nozzle(res):
    """Separation check (Schmucker, adopted in docs/models/nozzle-separation.md) and throat Cd (inviscid corrected
    toroidal series; the laminar viscous deficit is not applied at engine Reynolds numbers)."""
    from bsep_sim.nozzle import discharge, performance
    cfg, o = res.config, res.config.operating
    try:
        pn = o.pc / res.perf.pinj_over_pinf
        sl = performance.sea_level_performance(res.contour, pn, o.of, o.p_amb, criterion="schmucker",
                                               dfh_source=o.ipa_dfh_source, frozen=o.frozen, eta_cstar=o.eta_cstar,
                                               prop=o.prop, fuel_T=o.fuel_T)
        res.summary.update(nozzle_separated=float(sl.separated), psep_over_pa=sl.psep_over_pa,
                           isp_sl_nozzle=sl.isp + (o.eta_cstar * (res.perf.isp_vac - cea.performance(pn, o.of, cfg.chamber.eps, o.ipa_dfh_source, fuel_T=o.fuel_T,
                                                                                                      **o.prop).isp_vac) if o.freeze_eps is not None else 0.0))
        pe = exit_pressure(res)
        res.summary["pe_over_psep"] = pe / (sl.psep_over_pa * o.p_amb)
        if sl.separated:
            res.flags.append(f"NOZZLE: separated at eps {sl.eps_sep:.2f} by Schmucker ({sl.status})")
        res.flags.append("nozzle: Schmucker criterion held-out AAD 23-26 % on bells. 1-D wall pressure biased low "
                         "(separation location is an early bound)")
    except ValueError as e:
        res.flags.append(f"nozzle separation check not applicable: {e}")
    moc_r = None
    if cfg.chamber.divergent == "tic" and not cfg.chamber.contour_xr:
        from bsep_sim.geometry import moc
        c = cfg.chamber
        moc_r = moc.tic(round(moc_gamma(cfg), 5), c.r2_over_rt, c.eps, c.l_frac, c.r1_over_rt if c.moc_start == "transonic" else None)
        res.summary.update(moc_mach_design=moc_r[3], moc_theta_arc_deg=math.degrees(moc_r[4]), moc_lambda_div=moc_r[6])
    toc_r = None
    if cfg.chamber.divergent == "toc" and not cfg.chamber.contour_xr:
        from bsep_sim.geometry import rao
        c = cfg.chamber
        toc_r = rao.bell(*rao.key(moc_gamma(cfg), c.r1_over_rt, c.r2_over_rt, c.eps, c.l_frac))
        res.summary.update(moc_theta_arc_deg=math.degrees(toc_r["theta_n"]), moc_theta_exit_deg=math.degrees(toc_r["theta_e"]), moc_mach_lip=toc_r["mach_e"],
                           moc_lambda_div=toc_r["lambda_div"], moc_pa_optimum=toc_r["pa_opt"] * o.pc)
    if cfg.chamber.divergent == "parabola" and not cfg.chamber.contour_xr:
        tn, te = bell_angles.of_chamber(cfg.chamber)
        res.summary.update(bell_theta_n_deg=tn, bell_theta_e_deg=te)
        if cfg.chamber.theta_n_deg is None:
            res.flags.append(f"bell angles {tn:.1f} and {te:.1f} deg from Rao's chart (SP-125 Fig 4-14, read to about 0.2 deg)")
    if cfg.chamber.lambda_div is not None:
        lam = cfg.chamber.lambda_div
        pe = exit_pressure(res)
        cf_d = performance.delivered_cf(res.perf.cf_vac, o.pc, pe, o.p_amb, cfg.chamber.eps, lam)
        res.summary.update(lambda_div=lam, cf_sl_div=cf_d, isp_sl_div=res.cstar * cf_d / G0)
        res.flags.append(f"divergence lambda {lam:.4f} GIVEN for this contour (chamber.lambda_div: a modified nozzle, "
                         "basis in the nozzle-change record)"
                         + ("" if cfg.losses is not None else ". Boundary-layer and kinetics losses not included (add a losses block)"))
    elif cfg.chamber.contour_xr:
        from bsep_sim.geometry import rao
        c, con = cfg.chamber, res.contour
        i = int(np.argmin(con.r))
        try:
            w = rao.wall_flow_cached(round(moc_gamma(cfg), 5), round(c.r1_over_rt, 6), tuple((con.x[i:] / con.r_t).tolist()), tuple((con.r[i:] / con.r_t).tolist()))
            lam = min(w["lambda_div"], 1.0)
            pe = exit_pressure(res)
            cf_d = performance.delivered_cf(res.perf.cf_vac, o.pc, pe, o.p_amb, c.eps, lam)
            res.summary.update(lambda_div=lam, cf_sl_div=cf_d, isp_sl_div=res.cstar * cf_d / G0, wall_flow_mass_err=w["mass_err"], wall_flow_force_err=w["force_err"])
            res.flags.append(f"divergence lambda {lam:.4f} from the characteristics along the imported wall, mass check {w['mass_err']:+.2%}, force check {w['force_err']:+.2%}. UNVALIDATED: agrees with the 2-D Euler solver to 0.0007, no measurement held"
                             + ("" if cfg.losses is not None else ". Boundary-layer and kinetics losses not included (add a losses block)"))
        except ValueError as e:
            res.flags.append(f"divergence loss of the imported contour not worked out: {e}. The 2-D Euler solver gives it")
    elif toc_r is not None:
        c, lam = cfg.chamber, toc_r["lambda_div"]
        pe = exit_pressure(res)
        cf_d = performance.delivered_cf(res.perf.cf_vac, o.pc, pe, o.p_amb, c.eps, lam)
        res.summary.update(lambda_div=lam, cf_sl_div=cf_d, isp_sl_div=res.cstar * cf_d / G0)
        pa = toc_r["pa_opt"] * o.pc
        res.flags.append(f"divergence lambda {lam:.4f} of the thrust-optimised contour (Rao 1958), wall angles {math.degrees(toc_r['theta_n']):.1f} and "
                         f"{math.degrees(toc_r['theta_e']):.1f} deg, mass check {toc_r['mass_err']:+.2%}. UNVALIDATED: agrees with the 2-D Euler solver to 0.0005, no measurement held. "
                         + (f"This exit radius is the best one for the length at an ambient pressure of {pa / 1e5:.2f} bar" if pa > 0 else
                            "A larger exit radius would give more thrust at this length, even in vacuum")
                         + ("" if cfg.losses is not None else ". Boundary-layer and kinetics losses not included (add a losses block)"))
    elif moc_r is not None:
        c = cfg.chamber
        _, _, _, M_D, th_T, err, lam = moc_r
        pe = exit_pressure(res)
        cf_d = performance.delivered_cf(res.perf.cf_vac, o.pc, pe, o.p_amb, c.eps, lam)
        res.summary.update(lambda_div=lam, cf_sl_div=cf_d, isp_sl_div=res.cstar * cf_d / G0)
        res.flags.append(f"divergence lambda {lam:.4f} from the MOC wall-pressure integral (truncated ideal contour, "
                         f"design Mach {M_D:.3f}, arc to {math.degrees(th_T):.1f} deg, ideal-nozzle check 1.000 with the transonic start, 0.999 with the uniform one, "
                         f"mass check {err:+.2%}). UNVALIDATED: no measurement held"
                         + ("" if cfg.losses is not None else ". Boundary-layer and kinetics losses not included (add a losses block)"))
    elif cfg.chamber.divergent == "cone":
        lam = 0.5 * (1.0 + math.cos(math.radians(cfg.chamber.alpha_deg)))
        cf_d = performance.delivered_cf(res.perf.cf_vac, o.pc, exit_pressure(res), o.p_amb, cfg.chamber.eps, lam)
        res.summary.update(lambda_div=lam, cf_sl_div=cf_d, isp_sl_div=res.cstar * cf_d / G0)
        res.flags.append(f"divergence lambda {lam:.4f} of a {cfg.chamber.alpha_deg:g} deg cone, (1 + cos alpha) / 2, for flow from a point source. UNVALIDATED"
                         + ("" if cfg.losses is not None else ". Boundary-layer and kinetics losses not included (add a losses block)"))
    elif cfg.chamber.divergent == "parabola":
        try:
            lam = performance.divergence_efficiency_sp125(cfg.chamber.l_frac, cfg.chamber.eps)
            pe = exit_pressure(res)
            cf_d = performance.delivered_cf(res.perf.cf_vac, o.pc, pe, o.p_amb, cfg.chamber.eps, lam)
            res.summary.update(lambda_div=lam, cf_sl_div=cf_d, isp_sl_div=res.cstar * cf_d / G0)
            res.flags.append(f"divergence lambda {lam:.4f} (SP-125 Fig 4-12 node, +-0.0015 digitising): {performance.SP125_NOTE}"
                             + ("" if cfg.losses is not None else ". Boundary-layer and kinetics losses not included (add a losses block)"))
        except ValueError as e:
            res.flags.append(f"divergence efficiency not applied: {e}")
    if cfg.film is not None:
        res.flags.append("nozzle separation and divergence Cf evaluated for uniform mixing at the overall O/F "
                         "(film stream not resolved)")
    if cfg.chamber.r1_over_rt < discharge.R_MIN:              # reported only: the throat size does not use it
        res.flags.append(f"throat Cd NOT CHECKED: r1_over_rt {cfg.chamber.r1_over_rt:g} is below {discharge.R_MIN:g}, where the series for the discharge coefficient "
                         "diverges. A sharp throat passes less flow than the ideal value used here")
    else:
        cd = discharge.cd_throat(cfg.chamber.r1_over_rt, res.perf.gamma_chamber)
        res.summary["cd_inviscid"] = cd.cd
        res.flags.append(f"throat Cd {cd.cd:.4f} inviscid, {cd.status}: {cd.note}")


def _where(w, con):
    return {"injector": con.x_injector, "throat": 0.0, "exit": con.x_exit}[w] if isinstance(w, str) else float(w)


def build_channels(k, con):
    """heat.regen.Channels of one cooling circuit config `k` on contour `con` (one leg's channel count)."""
    helix = math.radians(k.helix_deg)
    nl = k.n_legs
    hx = _Helix(k.helix_points, con.r_t) if k.helix_points else _Const(helix) if helix else None
    ch = regen.Channels(n=k.n_channels // nl, width=_Station3(k.width, con),
                        height=_Station3(k.height, con), wall=_Station3(k.wall, con), roughness=k.roughness,
                        ra=k.ra, ra_kind=k.ra_kind, gable_deg=k.roof_gable_deg, fillet=k.corner_fillet, roof_shape=k.roof_shape,
                        roof=_Roof(k, con, hx) if k.roof_overhang_deg and hx else None, helix=hx, n_circ=k.n_channels if nl > 1 else None,
                        branch=_Split(k.split_outside, con.r_t) if k.split_outside else None)
    ro = k.roughness_orientation
    if ro is not None:
        from bsep_sim.heat import roughness_orientation as rori
        ch.ra_faces = rori.make(ch, con, hx, k.build == "nozzle_up", ro.curve, ro.points)
        ch.ra_mix = ro.mix
    if k.curvature == "taylor":
        from bsep_sim.heat import curvature as cv
        ch.curvature = cv.PathCurvature(con, ch.wall, ch.height, hx)
    return ch


def performance_sweep(cfg: EngineConfig, of=None, pc=None, eps=None) -> list[dict]:
    """Ideal CEA performance over a grid of mixture ratios `of`, chamber pressures `pc` [Pa] and area ratios `eps`
    (each defaults to the config's value; any may be a list). Rows: c*, Isp_vac, Isp at p_amb (CEA 1-D ambient estimate)
    and their eta_c* delivered counterparts. Isp_sl_div / delivered figures need the contour: use `analyze`."""
    from bsep_sim.nozzle.performance import expansion_of
    o, c, ex = cfg.operating, cfg.chamber, expansion_of(cfg)
    ls = lambda v, d: [d] if v is None else list(v) if hasattr(v, "__iter__") else [v]
    rows = []
    for pc_ in ls(pc, o.pc):
        for of_ in ls(of, o.of):
            for e in ls(eps, c.eps):
                p = cea.performance(pc_, of_, e, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb, fuel_T=o.fuel_T,
                                    **ex, **o.prop)
                rows.append(dict(pc_bar=pc_ / 1e5, of=of_, eps=e, tc_K=p.tc, cstar_ideal=p.cstar,
                                 isp_vac_ideal=p.isp_vac, isp_amb_ideal=p.isp_amb, amb_mode=p.amb_mode,
                                 cstar_delivered=o.eta_cstar * p.cstar, isp_amb_cea_etacstar=o.eta_cstar * p.isp_amb))
    return rows


def _ipa_table_class():
    """The one tabulated IPA model of the suite: offdesign.IPATableWide (5 K x 5 bar, 255-600 K, 10-150 bar, liquid only
    below the critical pressure). It reproduces heat.regen.IPATableCoolant node for node over that class's 50-150 bar,
    255-600 K range (tests/test_extension.py), so `ipa_table=True` (the optimiser, the design studies) and the test-day
    code share one table. heat.regen.IPATableCoolant is kept only for the live server's own comparison."""
    from bsep_sim.engine.offdesign import IPATableWide
    return IPATableWide


JACKET_DP_STEPS = tuple(5e5 * 2 ** i for i in range(7))          # Pa above the injector requirement: 5 to 320 bar, tried in turn
COARSE_STATIONS = 30


def leg_dp_floor(ch, con, xs, mdot, rho) -> float:
    """Pressure drop, Pa, that one pass of a jacket cannot go below: friction less the largest possible recovery of dynamic pressure.

    ch: Channels, xs: the march's own stations in flow order, mdot: flow of one channel, rho: density at the start of the pass, the highest in it (the
    coolant warms and its pressure falls). Each factor is a bound on what the march uses between two stations:
      friction   f at infinite Reynolds number for a straight channel (a curved one only adds), the smaller mass flux, the larger hydraulic diameter,
                 the shorter path and the start density
      momentum   the march adds (G_a + G_b)/2 (u_b - u_a). With u = G/rho this is [G_b^2/rho_b - G_a^2/rho_a]/2 + G_a G_b (1/rho_b - 1/rho_a)/2. The
                 second part is not negative while the density falls, and the first adds up to its end values, so the sum is at least -G_in^2/(2 rho_in)."""
    G, f, dh, pf = [], [], [], []
    for x in xs:
        *_, area, d = ch.section(float(x), float(con.radius(float(x))))
        G.append(mdot / ch.branches(float(x)) / area)
        f.append(ch._friction_straight(1e9, d, float(x)))
        dh.append(d)
        pf.append(ch.path_factor(float(x)))
    G, f, dh, pf = (np.array(v) for v in (G, f, dh, pf))
    ds = np.hypot(np.diff(xs), np.diff(con.radius(xs)))
    lo, hi = (lambda v: np.minimum(v[1:], v[:-1])), (lambda v: np.maximum(v[1:], v[:-1]))
    return float((np.sum(lo(f) * lo(G) ** 2 / hi(dh) * lo(pf) * ds) - G[0] ** 2) / (2.0 * rho))


def jacket_dp_floor(res, k, p_max) -> float:
    """Pressure drop, Pa, that this jacket cannot go below at any inlet pressure up to p_max (leg_dp_floor per pass, at the density of the cold coolant at
    p_max). 0 when the bound says nothing. Raises ValueError when the channels do not fit on the wall."""
    con, ch = res.contour, build_channels(k, res.contour)
    lo, hi = sorted((_where(k.x_from, con), _where(k.x_to, con)))
    xs = np.linspace(lo, hi, k.n_stations)
    try:
        for x in xs:
            ch.section(float(x), float(con.radius(float(x))))
    except ValueError as e:
        raise ValueError(f"cooling channels do not fit: {e}") from e
    m = k.mdot if k.mdot is not None else (res.mdot_ox if k.coolant == "LOX" else res.mdot_fuel) * k.flow_fraction
    cool = regen.IPACoolant() if k.coolant == "IPA" else regen.OxygenCoolant() if k.coolant == "LOX" else regen.CoolPropCoolant(COOLPROP[k.coolant])
    rho = cool.state_Tp(k.T_in, p_max).rho
    first = xs if k.direction == "co" else xs[::-1]
    legs = [leg_dp_floor(ch, con, first if i % 2 == 0 else first[::-1], m / ch.n, rho) for i in range(k.n_legs)]
    return sum(legs) if min(legs) > 0 else 0.0


def _first_inlet(res, k, gas, need):
    """(p_in, circuit) of the first inlet pressure, in steps above the injector requirement, at which the jacket passes the flow. Steps whose
    whole pressure friction would use up are skipped: the march cannot succeed there, so the step found is the same as without the skip. After a first failure a coarse march finds the step, so that a jacket that never passes the flow is refused quickly."""
    top = need + JACKET_DP_STEPS[-1]
    floor = jacket_dp_floor(res, k, top)
    head = f"jacket cannot pass the flow at any inlet pressure up to Pc-req + {JACKET_DP_STEPS[-1] / 1e5:.0f} bar"
    if floor >= top:
        raise ValueError(f"{head}: friction alone needs at least {floor / 1e5:.0f} bar with these channels. Use more, wider or deeper channels, a shorter cooled length or less coolant")
    steps = [s for s in JACKET_DP_STEPS if need + s > floor]          # at the others the pressure falls to zero inside the jacket
    first, coarse = None, k.model_copy(update=dict(n_stations=min(COARSE_STATIONS, k.n_stations)))

    def attempt(cfg_k, s):
        nonlocal first
        try:
            return _march_circuit(res, cfg_k, gas, need + s)
        except (ValueError, RuntimeError) as e:
            first = first or f"{e} (inlet {(need + s) / 1e5:.1f} bar)"
            return None

    c = attempt(k, steps[0])
    if c is not None:
        return need + steps[0], c
    rest = steps[1:]                       # the first step has failed on the full march
    i = next((j for j, s in enumerate(rest) if attempt(coarse, s) is not None), len(rest) - 1)
    for s in rest[max(i, 0):]:
        c = attempt(k, s)
        if c is not None:
            return need + s, c
    raise ValueError(f"{head}; first failure: {first}")


def _march_circuit(res, k, gas, p_in):
    con = res.contour
    nl = k.n_legs
    ch = build_channels(k, con)
    if k.coolant == "IPA":
        cool, mcool = (((res.ipa_table if callable(res.ipa_table) else _ipa_table_class()) if res.ipa_table else regen.IPACoolant)(),
                      res.mdot_fuel * k.flow_fraction)
    elif k.coolant == "LOX":
        cool, mcool = regen.OxygenCoolant(), res.mdot_ox * k.flow_fraction
    elif k.coolant in ("ETHANOL", "METHANE", "RP1"):
        cool, mcool = regen.CoolPropCoolant(COOLPROP[k.coolant]), res.mdot_fuel * k.flow_fraction
    else:
        cool, mcool = regen.CoolPropCoolant("Water"), None
    if k.mdot is not None:
        mcool = k.mdot
    if k.correlation == "spencer_rousar" and k.coolant != "LOX":
        raise ValueError("Spencer-Rousar Eq 7 is an oxygen correlation")
    if k.correlation == "liu_winterton":
        from bsep_sim.heat.flow_boiling import FlowBoiling
        corr = FlowBoiling(k.coolant)
    else:
        corr = {"dittus_boelter": regen.h_dittus_boelter, "spencer_rousar": regen.h_spencer_rousar}[k.correlation]
    xr = tuple(sorted((_where(k.x_from, con), _where(k.x_to, con))))
    if xr[1] - xr[0] < 1e-6:
        raise ValueError(f"cooling span x_from {k.x_from!r} to x_to {k.x_to!r} has zero length: nothing is cooled")
    for xs_ in np.linspace(xr[0], xr[1], 25):
        t_, r_ = ch.wall(float(xs_)), float(con.radius(float(xs_)))
        if t_ >= r_:
            raise ValueError(f"liner thickness {t_ * 1e3:.3g} mm is not less than the wall radius {r_ * 1e3:.3g} mm at "
                             f"x = {xs_ * 1e3:.1f} mm: the wall would fill the bore")
    legs, T, p = [], k.T_in, p_in
    other = "co" if k.direction == "counter" else "counter"
    dirs = [k.direction if i % 2 == 0 else other for i in range(nl)]
    for d in dirs:
        r = regen.march(con, ch, mcool, cool, p, T, gas, corr, res.liner.conductivity, direction=d,
                        n_stations=k.n_stations, x_range=xr)
        legs.append(r)
        p = float(r.arrays()["p"][-1])
        T = cool.state_ph(p, r.H_out).T
    return dict(cfg=k, channels=ch, cool=cool, mdot=mcool, legs=legs, p_in=p_in, p_out=p, T_out=T,
                Q=sum(r.Q_total for r in legs), x_range=xr)


# lowest coolant Reynolds number each correlation is for. Dittus-Boelter: Humble, Lowdermilk and Desmon, NACA Report 1020 (1951), pages 349 and 350: 0.023 Re^0.8 Pr^0.4
# represents their tube data above about 10,000, and below it no single line does (air, surface properties). The transient model leaves it there too. Spencer-Rousar: the lowest
# Reynolds number of the held oxygen tests (data/validation/sc_oxygen_spencer_residuals.csv).
RE_RANGE = {"dittus_boelter": 1.0e4, "spencer_rousar": 1.8e5, "liu_winterton": 1.0e4}          # the last one rests on Dittus-Boelter
REJECTED = "LOX with Dittus-Boelter: rejected on O2 data (+113 % bias near 60 bar), so the wall reads far too cold. Use spencer_rousar"


def correlation_rejected(k) -> bool:
    """The data held for this coolant speak against the chosen correlation, so no station of the circuit is checked."""
    return k.coolant == "LOX" and k.correlation == "dittus_boelter"


RE_NAME = {"dittus_boelter": "Dittus-Boelter", "spencer_rousar": "Spencer-Rousar", "liu_winterton": "Dittus-Boelter"}
RE_LAMINAR = 2300.0


def _coolant_reynolds(res):
    """Lowest coolant Reynolds number, and the stations below the range of the chosen correlation, where the coolant side is not checked. No number changes."""
    rows = [(i, c, leg.arrays()) for i, c in enumerate(res.circuits) for leg in c["legs"]]
    i, c, a = min(rows, key=lambda r: r[2]["Re"].min())
    j = int(np.argmin(a["Re"]))
    n, low, hot = 0, [], max(rows, key=lambda r: r[2]["T_wg"].max())
    for k, q, b in rows:
        lim = np.inf if correlation_rejected(q["cfg"]) else RE_RANGE[q["cfg"].correlation]
        n += len(b["Re"])
        low += [(k, q, x, re) for x, re in zip(b["x"], b["Re"]) if re < lim]
    h = int(np.argmax(hot[2]["T_wg"]))
    hot_low = correlation_rejected(hot[1]["cfg"]) or bool(hot[2]["Re"][h] < RE_RANGE[hot[1]["cfg"].correlation])
    res.summary.update(coolant_Re_min=float(a["Re"][j]), coolant_Re_min_x_mm=float(a["x"][j] * 1e3), coolant_not_checked_stations=float(len(low)), coolant_stations=float(n),
                       coolant_not_checked_at_hottest=float(hot_low))
    for k in sorted({r[0] for r in low}):
        mine = [r for r in low if r[0] == k]
        if correlation_rejected(mine[0][1]["cfg"]):
            res.flags.append(f"COOLANT SIDE: NOT CHECKED at all {len(mine)} stations of circuit {k + 1}. {REJECTED}")
            continue
        q, xs, lim = mine[0][1], [r[2] * 1e3 for r in mine], RE_RANGE[mine[0][1]["cfg"].correlation]
        re = min(r[3] for r in mine)
        name = RE_NAME[q["cfg"].correlation]
        res.flags.append(f"COOLANT SIDE: NOT CHECKED at {len(mine)} of {sum(len(b['Re']) for kk, _, b in rows if kk == k)} stations of circuit {k + 1}, between x = {min(xs):.0f} and {max(xs):.0f} mm: "
                         f"the Reynolds number falls to {re:.0f}, below the {lim:.0f} that {name} is for" + (", and the flow is laminar there" if re < RE_LAMINAR else "")
                         + ". The coefficient and the wall and coolant temperatures there are not supported"
                         + (". The hottest point of the wall is one of these stations" if hot_low and hot[0] == k else ""))


COLD_IPA = "IPA below 280 K"


def _cold_ipa(cfg):
    """COLD_NOTE when the design uses IPA below the stated range of its equation of state, else None. Refuses IPA colder than the held data."""
    from bsep_sim.props import ipa
    T = [cfg.operating.fuel_T] if cfg.operating.fuel == "IPA" else []
    T += [k.T_in for k in cfg.cooling or [] if k.coolant == "IPA"]
    for t in T:
        ipa.check_cold(t)
    return f"{ipa.COLD_NOTE}. The coldest IPA here is at {min(T):.1f} K" if T and min(T) < ipa.T_MIN else None


# Gas side with a soot layer against the water-cooled LOX/RP-1 calorimeter of NASA TP-2862 (docs/verification/copper-chamber-tests.md). The layer was inferred on another chamber, cooled with LOX
# (NASA TM-88805). docs/models/heat-gas-side.md
SOOT = "SOOT LAYER"
SOOT_TEXT = (f"{SOOT}: a layer on the wall of a LOX/RP-1 chamber can put the wall temperature and the heat flux on the unsafe side. Against the water-cooled calorimeter of NASA TP-2862 the throat "
             "heat flux was 57 % low in the mean with a soot layer that had been inferred on another chamber, cooled with LOX (NASA TM-88805), outside the limit of -13 to +35 % set beforehand. "
             "With the clean wall, the default, it was 19 % high in the mean. No soot thickness measured on the calorimeter is held (UNVALIDATED)")
SOOT_SHORT = "a soot layer inferred on another chamber read the throat heat flux 57 % low against NASA TP-2862, so this value can be on the unsafe side"


def _less_heat(cfg):
    """What takes heat off the wall in this design, a list: a deposit, a coating, a gas side scaled below 1. All three do what a soot layer does."""
    g = cfg.gas_side
    return ([] if cfg.deposit is None or not cfg.deposit.thickness else [f"a deposit of {cfg.deposit.thickness * 1e6:.0f} um"]) + (
        [] if cfg.coating is None else [f"a coating of {cfg.coating.thickness * 1e6:.0f} um"]) + ([] if g is None or not g.scale < 1.0 else [f"a gas side scaled by {g.scale:g}"])


def soot_layer(cfg):
    """Whether the wall results of this design rest on a layer on the wall of a chamber that burns RP-1, or on a heat flux lowered in its place."""
    return cfg.cooling is not None and cfg.operating.fuel == "RP1" and bool(_less_heat(cfg))


def soot_text(cfg):
    """SOOT_TEXT with what stands for the layer in this design."""
    ox = cfg.operating.oxidizer
    return SOOT_TEXT + f". This design has {' and '.join(_less_heat(cfg))}" + ("" if ox == "LOX" else f", and no comparison is held for {ox} with RP-1")


# Pressure drop of the roughness model (ks/Dh = 18 Ra/Dh - 0.05, Stimpson 2016 Eq 9) against water flow in 45 printed channels of P. R. Gradl's dissertation (NTRS 20250001477,
# Tables 7.5 and 7.6, Fig 12.3), predicted over measured: (median, lowest). Eq 9 was fitted to a roughness of the surface with the waviness removed and no cut-off given, so it is open
# which mean roughness of these channels it takes, and with it whether the pressure drop reads low or high. docs/models/regen-cooling.md
RA_OVER_DH_HELD = 0.0044
DP_RATIO = {"none": (0.45, 0.22),                       # no roughness set, a smooth wall: all 45 channels (highest 0.99, the 11 as-built ones 0.26 in the median)
            "line": (0.75, 0.57),                       # Ra along a line, Ra/Dh below the limit: 26 channels, highest 0.99
            "areal_filtered": (0.91, 0.70)}             # Sa after a 0.8 mm filter, Sa/Dh below the limit: 25 channels, highest 1.47. Sa without a filter: 0.96 to 2.62, no entry
# the same above the limit, where the model does better: 19 channels along a line, 20 with the filter. Not flagged, and the lowest one still counts against a spare supply pressure
DP_RATIO_ABOVE = {"line": (1.0, 0.77), "areal_filtered": (1.0, 0.85)}
SA_OVER_DH_HELD = 0.0039                 # the smoothest of the 45 channels by the roughness without a filter. Below it that roughness is outside the comparison
KS_OVER_DH_HELD = 0.0008                 # sand grain that gives the measured friction (Colebrook): 44 of the 45 channels lie above, the smoothest at 0.0001, the next at 0.0009
JACKET_DP_LOW = "JACKET PRESSURE DROP CAN READ LOW"


def _sand_grain(ch):
    return ch.ra_faces is None and ch.ra is None and ch.roughness > 0


def _areal(ch):
    return ch.ra_faces is None and bool(ch.ra) and ch.ra_kind == "areal"


def _held(ch):
    """Roughness over Dh below which these channels are flagged."""
    return KS_OVER_DH_HELD if _sand_grain(ch) else SA_OVER_DH_HELD if _areal(ch) else RA_OVER_DH_HELD


def _dp_ratio(ch):
    """Ratios (median, lowest) below and above _held for the roughness of these channels. A kind that is not known takes those of the line roughness, the lowest of the
    three kinds, and so does an areal one below the smoothest channel. A sand grain below that of the printed channels is a smooth wall."""
    if ch.ra_faces is None and not ch.ra:
        return DP_RATIO["none"], (1.0, 1.0)
    kind = ch.ra_kind if ch.ra_faces is None and ch.ra_kind in DP_RATIO else "line"
    return DP_RATIO[kind], (1.0, 1.0) if _areal(ch) else DP_RATIO_ABOVE[kind]


def smooth_channels(ch, con, xs):
    """Roughness over Dh at the stations xs: Ra, or the sand grain where the design gives that. No roughness at all counts as Ra = 0."""
    ra = [ch.roughness for x in xs] if _sand_grain(ch) else [sum(r * w for r, w, *_ in ch.ra_faces(float(x))) if ch.ra_faces is not None else ch.ra or 0.0 for x in xs]
    return np.array([r / ch.section(float(x), float(con.radius(float(x))))[6] for r, x in zip(ra, xs)])


def smooth_channel_text(q, ch):
    """Why the jacket pressure drop can read low, for Ra/Dh values q (smooth_channels), or an empty text when it does not."""
    held = _held(ch)
    if not (q < held).any():
        return ""
    end = ". The supply pressure to set can be short by the same amount (UNVALIDATED, docs/models/regen-cooling.md)"
    if ch.ra_faces is None and not ch.ra and not _sand_grain(ch):
        return (f"{JACKET_DP_LOW}: no channel roughness is set, so the friction is that of a smooth wall. Against water flow in 45 printed channels a smooth wall gave 0.22 to 0.99 of the "
                f"measured pressure drop, 0.45 in the median and 0.26 for the 11 as-built ones{end}")
    n = f"at {int((q < held).sum())} of {len(q)} stations"
    if _sand_grain(ch):
        return (f"{JACKET_DP_LOW}: the sand-grain roughness over the channel size is down to {q.min():.2g} {n}. The friction of 44 of 45 printed channels stands for {held:g} or more, so this is a "
                f"smooth wall. Against water flow in them a smooth wall gave 0.22 to 0.99 of the measured pressure drop, 0.45 in the median. A drawn or machined wall can be that smooth{end}")
    if _areal(ch):
        return (f"{JACKET_DP_LOW} OR HIGH: the surface roughness without a filter over the channel size is down to {q.min():.4f} {n}, below the {held:g} of the smoothest of the 45 printed channels "
                f"it was compared with. How the pressure drop reads there is not known, so the lowest ratios of all kinds of roughness are taken, 0.57 and 0.75 in the median{end}")
    where = f"the channel is smooth for the roughness model {n}, Ra/Dh down to {q.min():.4f}"
    kind = ch.ra_kind if ch.ra_faces is None else None
    if kind == "line":
        return (f"{JACKET_DP_LOW}: {where}. Its roughness was measured along a line, and the model takes one of the surface. Below Ra/Dh = {RA_OVER_DH_HELD:g} it gave 0.57 to 0.99 of the pressure "
                f"drop measured in 26 printed channels, 0.75 in the median{end}")
    return (f"{JACKET_DP_LOW} OR HIGH: {where}. The model was fitted to a surface roughness with the waviness removed and no cut-off given, so it is open which measured roughness it takes. "
            "Over 45 printed channels it gave from 0.70 of the measured pressure drop (lowest channel, 0.8 mm filter) to 2.07 times it (median of the polished ones, no filter)"
            + ("" if kind else ". The design does not say how its roughness was measured (cooling.ra_kind). With one along a line it gave down to 0.57") + end)


def jacket_dp_notes(res):
    """The flags of a result that say that its jacket pressure drop can read low."""
    return [f for f in res.flags if f.startswith(JACKET_DP_LOW)]


def jacket_dp_short(sm, prop):
    """Short form for a table row: what the jacket drop of the fuel or the oxidiser would add at the median and at the lowest ratio, or an empty text."""
    a = sm.get(f"{prop}_jacket_dp_add_median")
    if a is None:
        return ""
    top = sm[f"{prop}_jacket_dp_add_max"] / 1e5
    return (f"channel too smooth for the roughness model: {a / 1e5:.2g} bar more at the median of the measured channels, {top:.2g} bar at the worst" if a > 0 else
            f"{top:.2g} bar more at the worst of the printed channels")


def _smooth_channel_flag(res):
    """Flag for channels below the roughness where the pressure drop of the march holds, and what the drop can read low by, also above it. No number of the march changes."""
    add = {}
    for i, c in enumerate(res.circuits):
        ch, low, dp, qs = c["channels"], 0.0, 0.0, []
        for leg in c["legs"]:
            a = leg.arrays()
            q = smooth_channels(ch, res.contour, a["x"])
            w, d = (q < _held(ch)).astype(float), -np.diff(a["p"])
            low, dp = low + float(np.sum(d * 0.5 * (w[:-1] + w[1:]))), dp + float(d.sum())
            qs.append(q)
        text, (below, above) = smooth_channel_text(np.concatenate(qs), ch), _dp_ratio(ch)
        med, top = (low * (1.0 / v - 1.0) + (dp - low) * (1.0 / w - 1.0) for v, w in zip(below, above))
        if not top > 0.0:
            continue
        prop = "fuel" if c["cfg"].coolant in FUEL_COOLANTS else "ox" if c["cfg"].coolant == "LOX" else "water"
        old = add.get(prop, (0.0, 0.0))
        add[prop] = (max(old[0], med), max(old[1], top))
        if text:
            res.flags.append(text + f". Circuit {i + 1}: {dp / 1e5:.2f} bar here, {(dp + med) / 1e5:.2f} bar at the median ratio and {(dp + top) / 1e5:.2f} bar at the lowest")
    for prop, (med, top) in add.items():
        res.summary.update({f"{prop}_jacket_dp_add_median": med, f"{prop}_jacket_dp_add_max": top})


def _flow_boiling(res):
    """Boiling at the channel floor (heat.flow_boiling) for circuits that ask for it: where it acts, the margin to the critical heat flux and what is not checked."""
    from bsep_sim.heat import boiling, flow_boiling as fb
    sm = res.summary
    for ic, c in enumerate(res.circuits):
        k = c["cfg"]
        if k.correlation != "liu_winterton":
            continue
        where, n, on, dry, worst, gain, open_, why = f"BOILING circuit {ic + 1}: ", 0, 0, 0, None, 1.0, 0, {}
        for leg in c["legs"]:
            a = leg.arrays()
            n += len(a["x"])
            for x, p, Tb, Tw, V, h, psi, g, re in zip(*(a[q] for q in ("x", "p", "T_b", "T_wc", "velocity", "h_c", "psi_floor", "boil", "Re"))):
                Ts = fb.t_sat(k.coolant, float(p))
                if Ts is None and p < fb.fluid(k.coolant)[0]:
                    if Tw <= Tb + 1e-9:
                        continue
                    w = ["the pressure is " + (f"above {fb.PR_RANGE[1]:g}" if p > 0.5 * fb.fluid(k.coolant)[0] else f"below {fb.PR_RANGE[0]:g}") + " of the critical pressure, where the formula ends and none is used"]
                elif Ts is None or Tw <= Ts or Tb >= Ts:
                    continue
                else:
                    on, gain = on + 1, max(gain, float(g))
                    b = c["cool"].state_Tp(float(Tb), float(p))
                    q = float(h * psi * (Tw - Tb))                    # at the floor of the channel
                    chf, w = fb.critical_flux(k.coolant, float(p), float(V), float(Tb), Ts, float(V * b.rho), float(re), b)
                    w = w + fb.outside_the_tests(k.coolant, float(p), float(V), q, Ts - Tb, float(re), float(Tw - Ts))
                    dry += boiling.reached(chf / q)
                    if worst is None or chf / q < worst[0]:
                        worst = (chf / q, float(x))
                open_ += bool(w)
                for t in w:
                    why[t] = why.get(t, 0) + 1
        for key, v in (("boil_stations", on), ("boil_not_checked_stations", open_), ("boil_dry_stations", dry), ("boil_total_stations", n)):          # over all circuits
            sm[key] = sm.get(key, 0.0) + float(v)
        sm["boil_gain_max"] = max(sm.get("boil_gain_max", 1.0), float(gain))
        if not on and not open_:
            res.flags.append(where + "the wall stays below the boiling point or the coolant is above its critical pressure at every station, so the result is the single-phase one")
            continue
        if on:
            res.flags.append(where + f"it acts at {on} of {n} stations and raises the coefficient at the channel floor by up to {gain:.2f} times. The formula was compared with water in a 7.9 mm "
                             "tube heated all round, not with a channel: UNVALIDATED")
        if worst is not None:
            res.summary["boil_chf_margin_min"] = min(worst[0], res.summary.get("boil_chf_margin_min", math.inf))
            if k.coolant == "ETHANOL":                              # for IPA the screen below does it, for water the relation is not checked
                res.summary["chf_margin_min"] = min(worst[0], res.summary.get("chf_margin_min", math.inf))
            near = f", less than the {boiling.CAUTION:g} that the scatter of the formula asks for: no clear pass" if worst[0] < boiling.CAUTION else ""
            res.flags.append(where + (f"FAIL: the channel floor reaches the critical heat flux at {dry} of {n} stations, and the ratio to it is {worst[0]:.2f} at x = {worst[1] * 1e3:.0f} mm. The wall "
                                      "dries out there and gets hotter than this result" if dry else
                                      f"critical heat flux over heat flux is {worst[0]:.2f} at its lowest, at x = {worst[1] * 1e3:.0f} mm{near}"))
        if why:
            res.flags.append(where + f"NOT CHECKED at {open_} of {n} stations: " + ", ".join(f"{t} ({m})" for t, m in why.items()))


def _orientation_roughness(res):
    """Summary and flag for coolant-channel roughness by print orientation (heat.roughness_orientation), when a circuit uses it."""
    for i, c in enumerate(res.circuits):
        fm = c["channels"].ra_faces
        if fm is None:
            continue
        ro = c["cfg"].roughness_orientation
        xs = np.linspace(*c["x_range"], 60)
        ra_eff = np.array([sum(r * w for r, w, *_ in fm(float(x))) for x in xs])
        res.summary.update({f"c{i}_ra_eff_mean_um": float(ra_eff.mean() * 1e6), f"c{i}_xi_min_deg": fm.xi_min, f"c{i}_xi_max_deg": fm.xi_max})
        res.flags.append(f"COOLANT ROUGHNESS BY PRINT ORIENTATION (circuit {i + 1}): {ro.curve if ro.points is None else 'user table'}, mix {ro.mix}; "
                         f"face angles to the build direction {fm.xi_min:.0f}-{fm.xi_max:.0f} deg, perimeter-weighted Ra {ra_eff.min() * 1e6:.1f}-{ra_eff.max() * 1e6:.1f} um; "
                         "UNVALIDATED for printed hardware (no printed sample); heat transfer takes no roughness credit; the transient and off-design models keep the single Ra"
                         + (". Some faces lie outside the table's valid angle range and take its end value" if fm.clamped else ""))


def _regen(res: EngineResult):
    cfg, con, o, f = res.config, res.contour, res.config.operating, res.config.feed
    fm_cfg = cfg.film
    of_core = o.of / (1 - fm_cfg.fraction) if fm_cfg else o.of
    pc_core = res.perf if fm_cfg is None else cea.performance(o.pc, of_core, cfg.chamber.eps, o.ipa_dfh_source,
                                                              frozen=o.frozen, fuel_T=o.fuel_T, **o.prop)
    tr = cea.chamber_transport(o.pc, of_core, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T,
                               **o.prop)
    res.liner = liner_mod.get(cfg.liner)
    t0 = pc_core.tc * o.eta_cstar ** 2
    from bsep_sim.heat import bartz as bz
    C = (bz.C_BARTZ_1965 if cfg.gas_side_constant == "bartz_1965" else bz.C_BARTZ_1957) * getattr(res, "gas_scale", 1.0)
    ratio, label = None, "Bartz as published"
    if cfg.gas_side is not None:
        C *= cfg.gas_side.scale
        if cfg.gas_side.ratio_table:
            label, *ratio = gas_side_ratio(cfg.gas_side.ratio_table)
            res.flags.append(f"GAS SIDE from ratio table '{label}', carried to this engine by x/r_t: UNVALIDATED off the engine it was run for")
            off = off_points(*ratio)
            if off:
                at = ", ".join(f"{ratio[0][i]:.2f}" for i in off)
                if cfg.gas_side.ratio_smooth:
                    ratio[1] = smooth_points(*ratio)
                    res.flags.append(f"GAS SIDE table SMOOTHED as chosen: the values at x/r_t {at} are replaced by the line between their neighbours, UNVALIDATED")
                    label += ", smoothed"
                else:
                    res.flags.append(f"GAS SIDE table has points that sit off their neighbours at x/r_t {at}. The table is used as given")
        if cfg.gas_side.scale != 1.0:
            label += f" x{cfg.gas_side.scale:g}"
            res.flags.append(f"GAS SIDE x{cfg.gas_side.scale:g} on {'the integral model' if cfg.gas_side.model == 'integral' else 'Bartz'}: an assumption about the injector and near-wall gas, UNVALIDATED for this engine")
    res.gas_side_label = label
    integral = cfg.gas_side is not None and cfg.gas_side.model == "integral"
    if integral:
        from bsep_sim.heat.gas_integral import IntegralGas
        gs = cfg.gas_side
        gas = IntegralGas(con, t0, pc_core.gamma_chamber, tr.cp, tr.mu, tr.pr, res.mdot, r_curv=cfg.chamber.r1_over_rt * con.r_t,
                          n=gs.integral_n, cf_model=gs.integral_cf, re_theta0=gs.integral_re_theta0,
                          scale=gs.scale * getattr(res, "gas_scale", 1.0), ratio=ratio)
        res.gas_side_label = "integral boundary layer" + (label[len("Bartz as published"):] if label.startswith("Bartz as published")
                                                          else f" with ratio table '{label}'")
        res.flags.append(f"GAS SIDE integral boundary-layer march from the injector face (Elliott-Bartz-Silver method as in Bartz 1965, n {gs.integral_n:g}, "
                         f"Cf on {gs.integral_cf} properties, Re_theta {gs.integral_re_theta0:g} at the face): held-out against JPL TR 32-415 only, "
                         "UNVALIDATED for combustion gas and for the injector-end start (docs/models/heat-gas-integral.md)")
        if ratio is not None:
            res.flags.append("gas_side.ratio_table is a ratio to Bartz and is applied here on the integral heat flux: the table already holds measured "
                             "JPL heat flux, so the two are not independent (UNVALIDATED combination)")
    else:
        if cfg.chamber.r1_over_rt * bz.D_OVER_RC_MAX < 2.0:
            raise ValueError(f"r1_over_rt {cfg.chamber.r1_over_rt:g} is sharper than the throats that the Bartz equation covers ({2.0 / bz.D_OVER_RC_MAX:.3f} or more), "
                             "so the cooling cannot be worked out. Raise it, or set gas_side.model to integral. That is another model of the heat flow, whose wall "
                             "reads about 140 K colder on the demo engine. The engine itself is no cooler")
        gas = regen.BartzGas(con, t0, pc_core.gamma_chamber, tr.cp, tr.mu, tr.pr, res.mdot,
                             r_curv=cfg.chamber.r1_over_rt * con.r_t, C=C, ratio=ratio)
    core_gas = gas
    if cfg.gas_side_constant == "bartz_1965" and not integral:
        res.flags.append("gas side: Bartz 1965 constant C = 0.0225 (published alternative, lowers h 13.5 % vs 1957)")
    rg = cfg.gas_side.roughness if cfg.gas_side is not None else None
    if rg is not None:
        from bsep_sim.heat import roughness as rough
        ks = rg.ks if rg.ks is not None else rough.ks_from_flack_schultz(
            rg.k_rms if rg.k_rms is not None else rough.k_rms_from_ra(rg.ra), rg.skewness)
        fin = None if rg.finished_from is None else tuple(sorted((_where(rg.finished_from, con), _where(rg.finished_to, con))))
        gas = rough.RoughGas(gas, ks, fin, rg.smooth_below)
        res.rough_gas = gas
        res.flags.append(f"GAS WALL ROUGHNESS ks {ks * 1e6:.1f} um" + ("" if rg.ks is not None else " (converted by Flack-Schultz 2010 Eq 27: "
                         "+113 %/+106 % at 2.5/5.0 um rms, -28 % at 26.4 um, error unknown at 8-15 um)") +
                         (f", finished (smooth) x {fin[0] * 1e3:.1f} to {fin[1] * 1e3:.1f} mm" if fin else "") +
                         f": Norris-form factor on Bartz h, smooth below {rg.smooth_below}. UNVALIDATED for combustion gas "
                         "(air and H2/O2 copper sources, Boldman validation pack pending, docs/models/heat-roughness.md)")
    if fm_cfg is not None:
        from bsep_sim.heat import film as fm
        kw = dict(psi_m_inj=fm_cfg.psi_m_inj, s_i=fm_cfg.slot_height, uc=fm_cfg.u_c) if fm_cfg.state == "gas" else dict(psi_l=fm_cfg.psi_l,
                                                                                 delta=fm_cfg.delta)
        gas = fm.FilmCooledGas(gas, fm_cfg.fraction, res.mdot, o.of, x_injection=_where(fm_cfg.x_injection, con),
                               pc=o.pc, mw_core=pc_core.mw_chamber / 1e3, cp_e=tr.cp, pr_e=tr.pr,
                               coolant=fm.IPAFilmCoolant(), t_inj=fm_cfg.t_inj, state=fm_cfg.state, **kw)
        res.summary["film_W_kg_s"] = gas.w_film
        res.flags.append("FILM credit UNVALIDATED: SP-8124 entrainment model predicted the wrong sign on CR-171714 "
                         "platelet data and over-predicted the benefit on EDM data (non-conservative); core gas at "
                         f"of_core {of_core:.3f}; film flow taken from the fuel feed, regen flow_fraction is the user's")
        if gas.model is not None:
            res.flags += [f"film: {m}" for m in gas.model.flags]
    if cfg.deposit is not None:
        from bsep_sim.heat.deposit import DepositGas
        gas = DepositGas(gas, cfg.deposit.thickness, cfg.deposit.conductivity)
        res.flags.append(f"PDMS SiO2 deposit: uniform {cfg.deposit.thickness * 1e6:.0f} um at k {cfg.deposit.conductivity:.2f} "
                         "W/(m K) as a gas-side series resistance. UNVALIDATED (real deposits uneven, grow with burn time)")
    if soot_layer(cfg):
        res.flags.append(soot_text(cfg))
    if cfg.gas_side is not None and cfg.gas_side.radiation:
        from bsep_sim.heat import radiation as rad
        xw, xc = rad.chamber_mole_fractions(o.pc, of_core, o.ipa_dfh_source, o.fuel_T, o.prop)
        gas = rad.RadiatedGas(gas, con, t0, pc_core.gamma_chamber, o.pc, xw, xc)
        res.summary.update(q_rad_barrel=gas.q_rad(con.x_injector), q_rad_throat=gas.q_rad(0.0))
        res.flags.append(f"GAS RADIATION added (H2O {xw:.3f}, CO2 {xc:.3f} mole fraction): Kirchberger 2008 correlation "
                         "via Koehler 2020, 20-37 mm GOX/kerosene 30-60 bar basis. Unit of r inferred, extrapolated "
                         "outside the cylinder, no soot, UNVALIDATED (docs/models/heat-radiation.md)")
    if cfg.coating is not None:
        from bsep_sim.heat.deposit import DepositGas
        cg = cfg.coating
        gas = DepositGas(gas, cg.resistance * cg.conductivity, cg.conductivity)   # bond coat included
        res.coating_gas = gas
        res.flags.append(f"TBC coating: {cg.thickness * 1e6:.0f} um at k {cg.conductivity:.2f} W/(m K) as a series layer on the metal "
                         "(under any deposit); UNVALIDATED; no coating stress, spall or delamination model, not in the wall stress model")
    res.gas = gas
    if integral:
        _integral_wall(res, gas, core_gas)
    if cfg.cooling is None:                          # chamber without a jacket: only the gas side is needed
        res.summary["T0_gas"] = t0
        return
    res.circuits = []
    for k in cfg.cooling:
        if k.p_in is not None:
            c = _march_circuit(res, k, gas, k.p_in)
        else:
            if f is None:
                raise ValueError(NO_FEED)
            if k.coolant == "WATER":
                raise ValueError(WATER_P_IN)
            fu = k.coolant in FUEL_COOLANTS
            need = o.pc * (1 + (f.dp_inj_over_pc_fuel if fu else f.dp_inj_over_pc_ox)) + \
                (f.dp_orifice_fuel if fu else f.dp_orifice_ox)
            p_in, c = _first_inlet(res, k, gas, need)          # bracket: raise the inlet until the jacket can pass the flow
            prev, choked = None, 0.0            # choked: the highest inlet found too low for the jacket to pass the flow
            for _ in range(25):                 # secant on the outlet-pressure miss (the jacket drop depends on the inlet state)
                err = c["p_out"] - need
                if abs(err) < 1e3:
                    break
                slope = 1.0
                if prev is not None and err != prev[1]:
                    slope = (err - prev[1]) / (p_in - prev[0])
                    if not 0.1 < slope < 10.0:
                        slope = 1.0
                prev = (p_in, err)
                p_in = max(p_in - err / slope, need * 1.0001)
                while True:
                    if p_in <= choked:
                        p_in = 0.5 * (choked + prev[0])
                    try:
                        c = _march_circuit(res, k, gas, p_in)
                        break
                    except (ValueError, RuntimeError):
                        if prev[0] - p_in < 1e4:
                            raise
                        choked = p_in
            c["converged_err_Pa"] = c["p_out"] - need
            if abs(c["converged_err_Pa"]) > 5e3:
                res.flags.append(f"JACKET OUTLET PRESSURE NOT CONVERGED: circuit {len(res.circuits)} outlet misses the injector "
                                 f"requirement by {c['converged_err_Pa'] / 1e5:+.3f} bar after 25 secant steps")
        res.circuits.append(c)
    res.regen = res.circuits[0]["legs"][0]
    if integral:
        _integral_check(res, core_gas)
    res.channels = res.circuits[0]["channels"]
    res.coolant_mdot = res.circuits[0]["mdot"]
    _orientation_roughness(res)
    from bsep_sim.heat import curvature as cv
    cv.report(res)
    _coolant_reynolds(res)
    _flow_boiling(res)
    _smooth_channel_flag(res)
    st = stations(res)
    from collections import Counter
    n_flag = Counter(f for c in res.circuits for leg in c["legs"] for fl in leg.flags for f in fl)
    res.flags.extend(f"{f} (at {n} station{'s' if n > 1 else ''})" for f, n in n_flag.items())
    res.summary.update(q_max=float(st["q"].max()), T_wg_max=float(st["T_wg"].max()),
                       T_wc_max=float(st["T_wc"].max()), Q_jacket=sum(c["Q"] for c in res.circuits),
                       u_max=float(st["velocity"].max()), T0_gas=t0)
    for i, c in enumerate(res.circuits):
        tag = f"c{i}_{c['cfg'].coolant}"
        res.summary.update({f"{tag}_p_in": c["p_in"], f"{tag}_p_out": c["p_out"], f"{tag}_dp": c["p_in"] - c["p_out"],
                            f"{tag}_T_out": c["T_out"], f"{tag}_Q": c["Q"], f"{tag}_mdot": c["mdot"]})
        steps = [dp for leg in c["legs"] for _, dp in leg.splits]
        if steps:
            res.summary[f"{tag}_dp_split"] = sum(steps)
            res.flags.append(f"CHANNEL SPLIT AND MERGE: {sum(steps) / 1e5:.3g} bar of circuit {i + 1}'s pressure drop is lost where the channels split and merge "
                             "(sudden change of flow area, GFSSP v6 Eqs 38-41). A tapered rib loses less. UNVALIDATED for channels")
    _manifolds(res)
    if f is not None:
        _budget(res)
    res.flags.extend(screen(res))
    if cfg.structures is not None:
        _structures(res)
        _survival(res)
    if res.rough_gas is not None:
        _rough_summary(res)
    if cfg.coating is not None:
        _coating_check(res)
    if cfg.screens is not None:
        from bsep_sim.engine import screens as _sc
        _sc.run(res, cfg.screens)
    if cfg.channel_fault is not None:
        from bsep_sim.engine import screens as _sc
        _sc.fault_summary(res)


def _gas_surface_profile(res, circuits):
    """(x, T_s) of the gas-side surface from marched circuits: T_wg + q R for the deposit and coating layers on the metal."""
    cfg = res.config
    r_ser = (cfg.deposit.thickness / cfg.deposit.conductivity if cfg.deposit is not None else 0.0) + \
        (cfg.coating.resistance if cfg.coating is not None else 0.0)
    xs = {}
    for c in circuits:
        leg = c["legs"][0]
        for x, tw, q in zip(leg.x, leg.T_wg, leg.q):
            xs[float(x)] = float(tw) + float(q) * r_ser
    xx = np.array(sorted(xs))
    return xx, np.array([xs[x] for x in xx])


def _integral_wall(res, gas, core, tol=1.0, max_iter=10):
    """Fixed point between the integral boundary layer (needs the wall-temperature history) and the cooling march (needs the heat
    flux): march the circuits with the current history, set the new surface temperatures, repeat until they move less than tol K."""
    cfg, o, f = res.config, res.config.operating, res.config.feed
    for it in range(max_iter):
        circuits = []
        for k in cfg.cooling:
            if k.p_in is not None:
                circuits.append(_march_circuit(res, k, gas, k.p_in))
                continue
            if f is None:
                return                           # the main solve raises its own error for a missing feed block
            fu = k.coolant in FUEL_COOLANTS
            need = o.pc * (1 + (f.dp_inj_over_pc_fuel if fu else f.dp_inj_over_pc_ox)) + (f.dp_orifice_fuel if fu else f.dp_orifice_ox)
            try:
                c = _march_circuit(res, k, gas, need * 1.1 + 5e5)
            except (ValueError, RuntimeError):   # a jacket that needs more than this to pass the flow
                c = _first_inlet(res, k, gas, need)[1]
            circuits.append(c)
        x, ts = _gas_surface_profile(res, circuits)
        d = core.wall_residual(x, ts)
        res.summary["integral_wall_iterations"] = it + 1
        if d < tol:
            return
        core.set_wall(x, ts)
    res.flags.append(f"integral gas side: wall-temperature history not converged after {max_iter} passes (last change {d:.1f} K)")


def _integral_check(res, core):
    """Compare the history the boundary layer was marched over with the final solution; report the miss and the layer diagnostics."""
    x, ts = _gas_surface_profile(res, res.circuits)
    d = core.wall_residual(x, ts)
    dg = core.diagnostics()
    res.summary.update(integral_wall_residual_K=d, integral_re_theta_min=dg["re_theta_min"], integral_re_theta_min_x=dg["x_re_theta_min"])
    res.flags.append(f"integral gas side: wall history differs from the final wall by {d:.1f} K at most. Momentum-thickness Reynolds number "
                     f"minimum {dg['re_theta_min']:.0f} at x = {dg['x_re_theta_min'] * 1e3:.1f} mm" +
                     (" (below 600, where the JPL layers left fully turbulent flow: the turbulent model is not valid there)" if dg["below_turbulent"] else ""))
    if d > 3.0:
        res.flags.append(f"integral gas side: wall history not converged to the final solution ({d:.1f} K): re-run to iterate further")


def _rough_summary(res):
    a = res.regen.arrays()
    pr = res.rough_gas.profile(a["x"])
    i = int(np.argmax(pr["ks_plus"]))
    res.summary.update(gas_rough_ks=res.rough_gas.ks, gas_rough_F_max=float(pr["F"].max()),
                       gas_rough_F_throat=res.rough_gas.factor(0.0)[0], gas_rough_ks_plus_max=float(pr["ks_plus"][i]),
                       gas_rough_ks_plus_throat=res.rough_gas.factor(0.0)[1])
    ksp = res.rough_gas.factor(0.0)[1]
    reg = "hydraulically smooth" if ksp < 5 else "transitionally rough" if ksp < 70 else "fully rough"
    res.flags.append(f"gas wall roughness: ks+ at the throat {ksp:.1f} ({reg}, Nikuradse limits 5 and 70, textbook), peak ks+ {pr['ks_plus'][i]:.1f} "
                     f"at x = {a['x'][i] * 1e3:.1f} mm. " + _boldman_text(ksp, float(pr["ks_plus"][i]), a["x"][i], res.rough_gas.ks)
                     + ". Roughness growth in service not modelled")


def _boldman_text(ksp_throat, ksp_peak, x_peak, ks):
    if ksp_throat > 0:
        return f"Boldman 1970 sublayer threshold ks+ 20 = {20.0 / ksp_throat * ks * 1e6:.1f} um at the throat"
    if ksp_peak > 0:
        return f"throat finished (smooth); Boldman 1970 sublayer threshold ks+ 20 = {20.0 / ksp_peak * ks * 1e6:.1f} um at x = {x_peak * 1e3:.1f} mm"
    return "all stations finished (smooth)"


def _coating_check(res):
    cg = res.config.coating
    st = stations(res)
    g = res.coating_gas
    faces = hot_faces(res)
    Tm = np.concatenate([np.asarray(res.circuits[i]["legs"][j].arrays()["T_wg"], float) if T is None else T for i, j, T in faces])
    if any(T is None for *_, T in faces):
        res.flags.append("TBC temperatures: NOT CHECKED for the heat that spreads sideways in the wall, the 2-D section cannot be solved for this layout")
    q = np.array([res.gas.q(float(x), float(t))[0] for x, t in zip(st["x"], Tm)])
    Ts = np.array([g.surface_temperature(float(x), float(t)) for x, t in zip(st["x"], Tm)])
    t_bond = Tm + (q * cg.bond_thickness / cg.bond_conductivity if cg.bond_thickness > 0 else 0.0)
    res.coating_profile = dict(x=st["x"], T_metal=Tm, T_surface=Ts, T_bond=t_bond)
    i = int(np.argmax(t_bond))
    res.summary.update(tbc_T_surface_max=float(Ts.max()), tbc_T_bond_max=float(t_bond[i]), tbc_T_bond_x=float(st["x"][i]))
    res.flags.append(f"TBC bond line {t_bond[i]:.0f} K at x = {st['x'][i] * 1e3:.1f} mm (metal hot face + q t_bond/k_bond), coating surface "
                     f"{Ts.max():.0f} K max")
    for lim, val, nm in ((cg.bond_T_limit, t_bond[i], "bond-line"), (cg.surface_T_limit, Ts.max(), "coating surface")):
        if lim is None:
            res.flags.append(f"TBC {nm} temperature: no limit given, none assumed")
        elif val > lim:
            res.flags.append(f"TBC {nm} temperature {val:.0f} K above the user limit {lim:.0f} K")


MANIFOLD_FACTORS = (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4)


def _manifolds(res):
    """Flow distribution among the channels of every circuit that has a manifold block (heat/manifold.py, run at each
    tee gamma, worst reported). Channel characteristic: the march re-run at flow factors 0.6-1.4 at the analysed inlet
    pressure on at most 60 stations; outside that range dp follows the end-point power law and T_wg is held
    (flagged). Starved-channel dT_wg takes the channel gas side as unchanged (no inter-channel conduction): upper bound.
    The reported entry/exit dp is the mean branch dp beyond the channel's own (K_in, K_out and header losses between
    the ring nodes). The feed budget gets the loss from the inlet ports to the outlet ports less the channel's own, which adds the
    flow round both rings and the head that sets it moving."""
    from bsep_sim.heat import manifold as mf
    cfg = res.config
    t_co = cfg.structures.closeout_thickness if cfg.structures and cfg.structures.closeout_thickness else 0.0
    worst = None
    for ic, c in enumerate(res.circuits):
        k = c["cfg"]
        mc = k.manifold
        if mc is None:
            continue
        ends = {c["channels"].branches(float(c["legs"][0].x[j])) for j in (0, -1)}
        if len(ends) > 1:
            raise ValueError("manifold: a channel split at one ring only is unsupported")
        n, m_tot = k.n_channels * ends.pop(), c["mdot"]
        m_nom = m_tot / n
        mch, dpc, Twg = [], [], []
        for f in MANIFOLD_FACTORS:
            try:
                ck = _march_circuit(res, k.model_copy(update=dict(mdot=f * m_tot, n_stations=min(k.n_stations, 60))), res.gas,
                                    c["p_in"])
            except (ValueError, RuntimeError) as e:
                raise ValueError(f"manifold channel curve: march failed at flow factor {f}: {e}") from e
            a = ck["legs"][0].arrays()
            mch.append(f * m_nom)
            dpc.append(float(a["p"][0] - a["p"][-1]))
            Twg.append(float(a["T_wg"].max()))
        mch, dpc, Twg = np.array(mch), np.array(dpc), np.array(Twg)

        def dp_fun(m, mch=mch, dpc=dpc):
            if m < 0:
                return -dp_fun(-m)
            if mch[0] <= m <= mch[-1]:
                return float(np.interp(m, mch, dpc))
            j0, j1, e = (0, 1, 0) if m < mch[0] else (-2, -1, -1)
            nexp = math.log(dpc[j1] / dpc[j0]) / math.log(mch[j1] / mch[j0])
            return float(dpc[e] * (m / mch[e]) ** nexp)

        a = c["legs"][0].arrays()
        con, ch = res.contour, c["channels"]
        x_in, x_out = float(a["x"][0]), float(a["x"][-1])
        sec_in, sec_out = (ch.section(x, float(con.radius(x))) for x in (x_in, x_out))
        st_in = c["cool"].state_Tp(float(a["T_b"][0]), float(a["p"][0]))
        st_out = c["cool"].state_Tp(float(a["T_b"][-1]), float(a["p"][-1]))
        # ring radius: jacket radius at the ring's end (hot wall + liner + channel height + closeout) + half header
        def ring(x, sec, st, area, dh, n_ports, gamma):
            r_ring = float(con.radius(x)) + sec[2] + sec[1] + t_co + dh / 2
            return mf.Ring(area=area, dh=dh, radius=r_ring, rho=st.rho, mu=st.mu, n_ports=n_ports, gamma=gamma,
                           port_offset=math.radians(mc.port_offset_deg), roughness=mc.roughness)

        rows = []
        for g in mc.gammas:
            r = mf.distribute(n, m_tot, ring(x_in, sec_in, st_in, mc.inlet_area, mc.inlet_dh, mc.ports_in, g),
                              ring(x_out, sec_out, st_out, mc.outlet_area, mc.outlet_dh, mc.ports_out, g), dp_fun,
                              sec_in[5], st_in.rho, mc.K_in, mc.K_out)
            if r.flags:
                res.flags += [f"circuit {ic}, gamma {g}: {m}" for m in r.flags]
            mmin = float(r.m.min())
            rows.append(dict(gamma=g, dp_ports=r.dp_ports - dp_fun(m_nom), min=mmin / m_nom, max=float(r.m.max()) / m_nom, nonuni=r.nonuniformity,
                             dp=float((r.p_in.mean() - r.p_out.mean()) - dp_fun(m_nom)),
                             dT=float(np.interp(mmin, mch, Twg) - np.interp(m_nom, mch, Twg)), m=r.m / m_nom,
                             clamped=mmin < mch[0]))
        w = {"min": min(r_["min"] for r_ in rows), "max": max(r_["max"] for r_ in rows),
             "nonuni": max(r_["nonuni"] for r_ in rows), "dp": max(r_["dp"] for r_ in rows),
             "dT": max(r_["dT"] for r_ in rows), "dp_ports": max(r_["dp_ports"] for r_ in rows)}
        c["dp_manifold"] = w["dp_ports"]
        c["manifold"] = dict(w, cases=rows)
        if any(r_["clamped"] for r_ in rows):
            res.flags.append(f"MANIFOLD circuit {ic}: starved channel below the 0.6 flow-factor range of the channel "
                             "curve. dT_wg held at the 0.6 value (lower bound)")
        if w["nonuni"] > 0.05:
            res.flags.append(f"MANIFOLD circuit {ic}: channel flow nonuniformity (max-min)/mean "
                             f"{w['nonuni']:.1%} > 5 % (worst over gammas {mc.gammas}); min/mean {w['min']:.3f}")
        worst = w if worst is None else {"min": min(worst["min"], w["min"]), "max": max(worst["max"], w["max"]),
                                         "nonuni": max(worst["nonuni"], w["nonuni"]),
                                         "dp": max(worst["dp"], w["dp"]), "dp_ports": max(worst["dp_ports"], w["dp_ports"]), "dT": max(worst["dT"], w["dT"])}
    if worst is not None:
        res.summary.update(manifold_min_over_mean=worst["min"], manifold_max_over_mean=worst["max"],
                           manifold_dp_entry_exit_bar=worst["dp"] / 1e5, manifold_dp_ports_bar=worst["dp_ports"] / 1e5, manifold_dT_wg_K=worst["dT"])
        res.flags.append("manifold: 1-D ring-header network, tee momentum recovery bracketed by gamma (not "
                         "uncertainty); swirl, port jets, header curvature and inter-channel conduction not "
                         "modelled; no CFD or test cross-check: UNVALIDATED")


def gas_static_pressure(res):
    """Local static pressure from 1-D isentropic flow at the CEA chamber gamma (frozen-gamma approximation)."""
    from bsep_sim.heat import bartz
    con, g, pc = res.contour, res.perf.gamma_chamber, res.config.operating.pc

    def p(x):
        eps = (float(con.radius(x)) / con.r_t) ** 2
        m = bartz.mach_from_area_ratio(max(eps, 1.0), g, supersonic=x > 0)
        return pc * (1 + 0.5 * (g - 1) * m * m) ** (-g / (g - 1))
    return p


def _structures(res):
    from bsep_sim.materials import registry
    from bsep_sim.structures import station as stn
    cfg = res.config
    s = cfg.structures
    pg = gas_static_pressure(res)
    mat = registry.structural(cfg.liner)
    if mat is not None:
        missing = mat.missing(registry.STRUCTURAL_REQUIRED)
        if missing:
            res.flags.append(f"STRUCTURES: no data for {', '.join(missing)} for liner {cfg.liner}: structures not "
                             "assessed (the thermal result does not need them)")
            res.summary["structures_ok"] = 0.0
            res.structures_missing = missing
            return
        mat.reset()
        cond = dict(tensile_condition=cfg.liner, modulus_condition=cfg.liner, expansion_condition=cfg.liner,
                    skip_life_without_ra=True, allow_extrapolation=True)
        res.flags.append(f"STRUCTURES: material properties from the registry entry for liner {cfg.liner} "
                         "(structures.tensile/modulus/expansion_condition are IN718 tables and are not used)")
    else:
        cond = dict(tensile_condition=s.tensile_condition, modulus_condition=s.modulus_condition,
                    expansion_condition=s.expansion_condition, skip_life_without_ra=s.skip_life_without_ra,
                    allow_extrapolation=False)
    rows = []
    faces = hot_faces(res)
    res.summary["structures_T_hot_max"] = max(float(np.max(res.circuits[i]["legs"][j].arrays()["T_wg"] if T is None else T)) for i, j, T in faces)
    if any(T is None for *_, T in faces):
        res.flags.append("STRUCTURES: hot face from the 1-D march, NOT CHECKED for the heat that spreads sideways in the wall: the 2-D section cannot be solved for this layout")
    for i, j, T in faces:
        c = res.circuits[i]
        try:
            rows += stn.assess_stations(c["legs"][j], c["channels"], res.contour, pg, T_start=s.T_start,
                                        RA_pct=s.RA_pct, t_closeout=s.closeout_thickness, T_hot=T, **cond)
        except ValueError as e:
            res.flags.append(f"STRUCTURES: no allowable data ({e}); design outside the material tables")
            res.summary["structures_ok"] = 0.0
            return
    sm = stn.summary(rows, s.required_cycles)
    if mat is not None:
        sm["status"] = f"UNVALIDATED ({cfg.liner} chamber)"
        for r in rows:
            r.status = sm["status"]
    res.structures = rows
    res.summary.update({k: v for k, v in sm.items() if isinstance(v, float)})
    res.summary["structures_ok"] = 1.0
    if s.closeout_thickness is None:
        res.flags.append("STRUCTURES: yield SF omits the closeout restraint of the liner's mean expansion "
                         "(set structures.closeout_thickness); 2-D FE shows the hot-face stress 3-4x higher")
    if sm["max_melan_hot"] > 1.0:
        res.flags.append(f"STRUCTURES: hot-face Melan ratio {sm['max_melan_hot']:.2f} > 1: cyclic plasticity at the "
                         "hot face, life needs an LCF method")
    if sm["min_life"] != sm["min_life"]:
        res.flags.append(f"STRUCTURES: LCF life not assessed: tensile {cond['tensile_condition']} has no reduction of area"
                         if mat is None else f"STRUCTURES: no data for reduction of area / LCF for liner {cfg.liner}: "
                         "life not assessed (yield screen and shakedown ratio only)")
    t_hot = max(r.T_wg for r in rows)
    why = []                                       # why a life of this wall is not one that data stand behind, also where the formula gives a number
    if sm["min_life"] != sm["min_life"]:
        why.append("the wall screen gives no life: no reduction of area is held for this material")
    if mat is not None:
        why.append(f"no low-cycle fatigue data are held for {cfg.liner}")
    elif t_hot > 1033.0:
        why.append(f"the hot wall of {t_hot:.0f} K is above 1033 K, the limit of every held creep, rupture and low-cycle fatigue dataset")
    if s.printed != "wrought":
        why.append(f"no life data are held for the printed condition {s.printed}")
    res.life_not_assessed = "; ".join(why)
    if mat is not None:
        ext = {p: n for p, n in mat.extrap.items() if n}
        res.summary["structures_extrapolated_props"] = float(len(ext))
        res.summary["structures_beyond_data"] = float(sum(p in ("yield", "uts", "E", "thermal_strain") for p in ext))
        for p, n in ext.items():
            lo, hi = mat.props[p].span
            res.flags.append(f"STRUCTURES: {cfg.liner} {p} used to {mat.T_used[p]:.0f} K, held data {lo:.0f}-{hi:.0f} K: end "
                             f"value held ({n} calls)" + (", NON-CONSERVATIVE (strength and modulus fall with T)"
                                                         if p in ("yield", "uts", "E") else ""))
        for p, why in mat.borrowed().items():
            if p in registry.STRUCTURAL_REQUIRED:
                res.flags.append(f"STRUCTURES: {cfg.liner} {p} is borrowed from another condition: {why}")
        if mat.T_wg_limit is not None and t_hot > mat.T_wg_limit:
            res.flags.append(f"STRUCTURES: hot wall {t_hot:.0f} K above the {cfg.liner} limit {mat.T_wg_limit:.0f} K "
                             f"({mat.T_wg_limit_basis})")
        from bsep_sim.structures import rupture
        none = "LCF data: none held" if rupture.spread(cfg.liner) else "creep, rupture and LCF data: none held"
        res.flags.append(f"STRUCTURES: {none} for {cfg.liner}. Not assessed")
    if mat is None and t_hot > 1033.0:
        res.flags.append(f"STRUCTURES: hot wall {t_hot:.0f} K is above 1033 K (760 C), the limit of every held IN718 creep, "
                         "rupture and LCF dataset: fires to failure cannot be assessed here "
                         "(docs/sources/structures/in718-failure-data-2026-12-16.md)")
    res.flags.append(f"structures: {sm['status']}. Tensile {cond['tensile_condition']}, expansion {cond['expansion_condition']}, "
                     "cycle definition per "
                     "structures/station.py (uniform start, steady firing, chilldown not modelled)")
    if s.required_sf_yield is not None and sm["min_sf_yield"] < s.required_sf_yield:
        res.flags.append(f"STRUCTURES: min yield SF {sm['min_sf_yield']:.2f} < required {s.required_sf_yield}")
    from bsep_sim.structures import checks
    fatigue = checks.fatigue_row(res)
    if fatigue["status"] == checks.FAIL:
        res.flags.append(f"STRUCTURES: min life {fatigue['value']:.0f} cycles < required {checks.fires_needed(s):.0f}")


def _survival(res):
    """Proof/burst, buckling, throat growth, trapped liquid, creep (structures/survival.py; docs/models/structures-survival.md).
    Adds summary keys surv_* and flags; res.survival holds the full result. Runs when the structures block has a closeout
    thickness and a MEOP source (structures.meop_g or a feed block)."""
    from bsep_sim.structures import survival as sv
    s = res.config.structures
    if s.closeout_thickness is None or not res.summary.get("structures_ok") or (s.meop_g is None and res.config.feed is None):
        return
    try:
        out = sv.assess(res)
    except ValueError as e:
        res.flags.append(f"SURVIVAL: not assessed ({e})")
        return
    res.survival = out
    res.summary.update(sv.summary_keys(out))
    res.flags.extend(sv.flags(out))


BUDGET_FLAGS = tuple(f"FEED: {p} {w}" for p in ("fuel", "ox") for w in ("needs", "flow"))


def _budget(res):
    """Supply pressure of both propellants (engine/supply.py): the rows in res.feed_budget, the totals in the summary. When the cooling march was
    left out, the side that feeds a jacket has no margin, since its jacket drop is not known."""
    from bsep_sim.engine import supply
    f = res.config.feed
    res.feed_budget = supply.budget(res)
    res.flags += supply.unused(res.config)
    for prop, deliv, mmax, mdot in (("fuel", f.p_fuel_delivery, f.mdot_fuel_max, res.mdot_fuel),
                                    ("ox", f.p_ox_delivery, f.mdot_ox_max, res.mdot_ox)):
        if mmax is not None and mdot > mmax:
            res.flags.append(f"FEED: {prop} flow {mdot:.3f} kg/s exceeds the {mmax:.3f} kg/s limit")
        if res.regen is None and supply.circuits_of(res.config, prop):
            del res.feed_budget[prop]
            res.flags.append(f"FEED: {prop} pressure not checked: it needs the pressure drop of the jacket, and the cooling march was left out")
            continue
        b = res.feed_budget[prop]
        p_req = b["p_required"]
        res.summary[f"{prop}_p_required"] = p_req
        res.summary[f"{prop}_p_margin"] = b["margin"]
        res.summary[f"{prop}_p_not_included"] = float(len(b["missing"]))
        res.flags += [x for x in ["FEED " + supply.missing_flag(prop, b["missing"]) if b["missing"] else None] if x and x not in res.flags]
        if b["margin"] < 0:
            res.flags.append(f"FEED: {prop} needs {p_req/1e5:.1f} bar abs, delivery limit {deliv/1e5:.1f} bar abs")


def stations(res):
    """All legs of all circuits concatenated (each leg heats its own strip of wall)."""
    keys = ("x", "q", "T_wg", "T_wc", "T_b", "p", "velocity", "h_c", "eta")
    out = {k: [] for k in keys + ("circuit", "leg")}
    for i, c in enumerate(res.circuits):
        for j, leg in enumerate(c["legs"]):
            a = leg.arrays()
            for k in keys:
                out[k].extend(a[k].tolist())
            out["circuit"].extend([i] * len(a["x"]))
            out["leg"].extend([j] * len(a["x"]))
    return {k: np.asarray(v, dtype=float) for k, v in out.items()}


def screen(res: EngineResult) -> list[str]:
    """Regime flags from the verified screening models (no numbers are altered)."""
    out = []
    st = stations(res)
    L = res.liner
    lo, hi = L.T_range
    from bsep_sim.heat.wall_section import ONE_D_FLAG
    out.append(ONE_D_FLAG)                                   # heat.wall_section takes it away when it has solved the section
    n_out = int(((st["T_wg"] > hi) | (st["T_wc"] < lo)).sum())
    if n_out:
        out.append(f"liner {L.name}: wall temperatures outside its conductivity data ({lo:.0f}-{hi:.0f} K) at "
                   f"{n_out}/{len(st['T_wg'])} stations (end value held, {L.description})")
    for i, c in enumerate(res.circuits):
        if c["cfg"].n_legs > 1:
            out.append(f"circuit {i}: turn-manifold loss not modelled. Legs treated as independent wall strips "
                       "(no circumferential conduction between neighbouring channels)")
        for leg in c["legs"]:
            if c["cfg"].coolant == "IPA":
                out.extend(_screen_ipa(res, c, leg))
            elif c["cfg"].coolant == "LOX":
                out.extend(_screen_lox(res, c, leg))
            else:
                out.extend(_screen_coolprop(c, leg))
    return list(dict.fromkeys(out))


def _screen_coolprop(c, leg):
    import CoolProp.CoolProp as CP
    name = c["cfg"].coolant
    fluid = COOLPROP[name]
    a = leg.arrays()
    boils = c["cfg"].correlation == "liu_winterton"
    out = [f"{name} coolant: CoolProp reference EOS/transport, Dittus-Boelter" + (" with boiling at the channel floor" if boils else f". Boiling and CHF not modelled for {name}")]
    if name == "RP1":
        out.append("RP1 coolant properties are n-dodecane (surrogate, no held data bound the difference from RP-1): "
                   "UNVALIDATED. Kerosene coking/thermal-stability wall limit: no source held")
    if name == "METHANE":
        out.append("METHANE coolant: Dittus-Boelter not validated for methane (real-fluid property variation near the "
                   "critical point is in the EOS, the correlation is not corrected for it): UNVALIDATED")
    pc = CP.PropsSI("Pcrit", fluid)
    sub = a["p"] < pc
    if sub.any():
        tsat = [CP.PropsSI("T", "P", float(p), "Q", 0, fluid) for p in a["p"][sub]]
        n = int((a["T_wc"][sub] > tsat).sum())
        if n and not boils:
            out.append(f"{name}: T_wc above saturation at {n} stations (subcooled boiling likely, not modelled)")
    return out


def _screen_lox(res, c, leg):
    a = leg.arrays()
    out = ["LOX coolant: IN718 maximum coolant-side wall temperature in high-pressure O2 not yet set from data "
           f"(max T_wc here {a['T_wc'].max():.0f} K): UNVALIDATED"]
    if c["cfg"].correlation == "dittus_boelter":
        out.append(REJECTED)
    if a["T_b"].max() > 148.9:
        out.append("O2 bulk above 148.9 K: Hendricks region IV (near-pseudo-critical) at some stations")
    return out


def _screen_ipa(res, c, leg):
    from bsep_sim.heat import boiling
    from bsep_sim.props import ipa
    out = []
    a = leg.arrays()
    p, Tb, Twc = a["p"], a["T_b"], a["T_wc"]
    sub = p < ipa.PC
    if sub.any():
        worst, margins = None, []
        p_hi = ipa.saturation(506.9, allow_extrapolation=True)[0]
        for i in np.flatnonzero(sub):
            if p[i] >= p_hi:
                out.append(f"IPA within 1.6 K of critical saturation (p = {p[i]/1e5:.2f} bar): boiling screen not "
                           "computed (EOS not recommended there)")
                continue
            Tsat = ipa.t_sat(p[i])
            if Twc[i] <= Tsat:
                continue
            if Tb[i] >= Tsat:
                out.append(f"bulk IPA saturated at x = {a['x'][i]:.3f} m: two-phase flow not modelled")
                break
            w_n, h, *_ = c["channels"].section(a["x"][i], float(res.contour.radius(a["x"][i])))
            psi = a["psi_floor"][i]                      # curved channel: the floor flux is psi times the rib-root flux
            qc = max(psi, 1.0) * leg.Qp[i] / ((psi * w_n + 2 * a["eta"][i] * h) * c["channels"].path_factor(a["x"][i]))
            try:
                chf, tag = boiling.chf_meyer1998(p[i], a["velocity"][i], Tsat, Tb[i]), ""
            except ValueError:
                chf = boiling.chf_meyer1998(p[i], a["velocity"][i], Tsat, Tb[i], allow_extrapolation=True)
                tag = " (Meyer extrapolated)"
            margins.append((chf / qc, i, tag))
        if margins:                                          # the hottest wetted point of the 2-D section takes more heat than the march says, by up to 14 %
            from bsep_sim.heat import wall_section
            low = min(margins)[0]
            near = sorted(v for v in margins if v[0] < 1.25 * low)[:12]
            up = wall_section.wet_flux_ratio(res, c, next(k for k, v in enumerate(res.circuits) if v is c), leg, [i for _, i, _ in near])
            if up is None:
                out.append("critical heat flux: from the wall temperature of the 1-D march, NOT CHECKED for a hotter corner of the channel, the 2-D section cannot be solved for this layout")
            m, i, tag = min((m / (up[i] if up else 1.0), i, tag) for m, i, tag in near)
            worst = (m, a["x"][i], tag)
        if worst:
            say = "FAIL, the wall dries out: " if boiling.reached(worst[0]) else "no clear pass: " if worst[0] < boiling.CAUTION else ""
            out.append(f"subcooled boiling (T_wc > T_sat): {say}minimum CHF/q_coolant = {worst[0]:.2f} at x = "
                       f"{worst[1]:.3f} m{worst[2]}. Meyer 1998 in-sample scatter +/-20 %, ethanol data")
            res.summary["chf_margin_min"] = min(worst[0], res.summary.get("chf_margin_min", np.inf))
    else:
        out.append("IPA above its critical pressure throughout: no boiling")
        if Tb.max() > 495.0:
            out.append("IPA bulk above 495 K: Hendricks region IV (near-pseudo-critical, deterioration possible)")
    if Twc.max() > 600:
        out.append("T_wc above IPA EOS range (600 K): coolant wall states extrapolated")
    if Tb.max() > 403.13:
        out.append("IPA bulk above 403 K: viscosity UNVALIDATED")
    if Tb.max() > 323.08:
        out.append("IPA bulk above 323 K: conductivity extrapolated (ethanol corresponding states, validated 293-323 K)")
    out.append("IPA coking/decomposition wall limit: no source held (UNVALIDATED)")
    return out


# --- transient (start-up, firing, shutdown of circuit 0; docs/models/engine-sequence-api.md) ----------------------

@dataclass
class TransientRun:
    result: object           # heat.transient.TransientResult
    summary: dict
    flags: list
    inputs: dict             # numpy arrays on result.t: t, pc_n, mdot, p_out, of (nan before ignition / after cut-off)
    circuit: object = None   # heat.transient.TransientCircuit that produced it (liner node geometry for thermocouple readings)
    boiling_check: dict | None = None        # the one place for "does the coolant boil": status PASS, FAIL or NOT CHECKED, text, window (_boiling_check)
    soak: dict | None = None  # {'fast', 'slow'}: heat.soakback.SoakBack after the flow has stopped (Transient.soak_time)


_IPA_TABLE = None
P_ATM = 101325.0
DT_PROFILE = 0.005
DT_OUT = 0.05
T_AFTER_MIN, T_AFTER_MAX = 6.0, 60.0      # s after cut-off: shortest run when t_after is not given, and the longest run in any case
GRID_THROAT = 1.0            # widest spacing of the transient's stations next to the throat, over the throat radius, without a flag (errors by spacing: docs/models/transient-regen.md)
GAS_ON = (0.1, 0.2)          # gas heat flux ramped smoothstep between these Pc/Pc_nominal (numerical: no RHS step)


def _ipa_table():
    global _IPA_TABLE
    if _IPA_TABLE is None:
        from bsep_sim.heat import transient as tr
        _IPA_TABLE = tr.IPATable(regen.IPACoolant())
    return _IPA_TABLE


def _ramp_profiles(tc):
    sr, pr, burn = tc.shutdown_ramp, tc.pc_ramp, tc.burn
    if burn <= pr:
        raise ValueError(f"transient: burn {burn} s must exceed pc_ramp {pr} s")
    t0 = -tc.ox_lead - 0.25
    t_half = burn + 0.5 * sr
    t_end = max(burn + sr + (T_AFTER_MIN if tc.t_after is None else min(tc.t_after, T_AFTER_MAX)), t_half + tc.fuel_lag + sr)          # past the end of the flow, also when t_after is shorter
    tt = np.arange(t0, t_end + DT_PROFILE, DT_PROFILE)
    v = [0.0, 0.0, 1.0, 1.0, 0.0]
    prof = dict(pc=np.interp(tt, [t0, 0.0, pr, burn, burn + sr], v),
                ox=np.interp(tt, [t0, -tc.ox_lead, -tc.ox_lead + pr, burn, burn + sr], v),
                fuel=np.interp(tt, [t0, 0.0, pr, t_half + tc.fuel_lag, t_half + tc.fuel_lag + sr], v))
    return tt, prof


_AEL_CACHE: dict = {}      # one entry: the channels of the file last read (keyed on path, mtime, size, channel names)


def _ael_profiles(tc):
    from bsep_sim.data.ael import AELFile
    ch = tc.channels
    from pathlib import Path
    path = input_file(tc.ael_file)
    if not path.exists():
        private = "r2s_drive" in Path(tc.ael_file).parts
        raise ValueError(f"transient: ael_file {tc.ael_file} not found"
                         + (" (private test data that the public repository does not hold)" if private else ""))
    st = path.stat()
    key = (str(path.resolve()), st.st_mtime_ns, st.st_size, tuple(ch[k] for k in ("pc", "fuel_mdot", "ox_mdot")))
    c = _AEL_CACHE.get(key)
    if c is None:                      # reading the three channels from the HDF5 file takes about 0.8 s each time
        with AELFile(path) as f:
            c = {k: f.channel(ch[k]) for k in ("pc", "fuel_mdot", "ox_mdot")}
        _AEL_CACHE.clear()
        _AEL_CACHE[key] = c
    on = c["pc"].time[c["pc"].data > 5.0]
    if not len(on):
        raise ValueError(f"transient: {ch['pc']} never exceeds 5 in {tc.ael_file}: no firing found")
    t_on = float(on.min())
    grid = np.arange(t_on - 1.0, t_on + 12.0, DT_PROFILE)
    out = {}
    for k, name in (("pc", "pc"), ("fuel_mdot", "fuel"), ("ox_mdot", "ox")):
        d = c[k]
        sel = (d.time > t_on + 2.0) & (d.time < t_on + 4.5)
        ref = float(d.data[sel].mean()) if sel.any() else float("nan")
        if not ref > 0.0:
            raise ValueError(f"transient: channel {ch[k]} has no positive steady-window mean (2.0-4.5 s after "
                             f"ignition): {ref}")
        n = max(1, int(round(DT_PROFILE / float(np.median(np.diff(d.time))))))
        x = np.convolve(d.data, np.ones(n) / n, mode="same")
        out[name] = np.interp(grid, d.time, x) / ref
    tt = grid - t_on
    t_cut = float(tt[np.nonzero(out["pc"] > 0.5)[0][-1]])
    if tc.burn is not None and tc.burn < t_cut - 0.01:
        raise ValueError(f"transient: burn {tc.burn} s is shorter than the measured firing ({t_cut:.2f} s); only "
                         "lengthening is supported")
    if tc.burn is not None and tc.burn > t_cut:
        if t_cut - 1.0 < 2.0:
            raise ValueError(f"transient: measured firing ({t_cut:.2f} s) too short to hold a steady part (the "
                             "steady window starts at 2.0 s and the hold starts 1 s before cut-off)")
        hold = tc.burn - t_cut
        pre, post = tt <= t_cut - 1.0, tt > t_cut - 1.0
        i_ss = np.nonzero((tt > 2.0) & (tt < 4.5))[0]
        t_hold = np.arange(t_cut - 1.0, t_cut - 1.0 + hold, DT_PROFILE)
        out = {k: np.concatenate([v[pre], np.full(len(t_hold), v[i_ss].mean()), v[post]]) for k, v in out.items()}
        tt = np.concatenate([tt[pre], t_hold, tt[post] + hold])
    return tt, out


def _table_profiles(tc, res):
    """User table (config.Transient.table or table_file) as fractions of nominal on the profile grid (engine/profile.py)."""
    from bsep_sim.engine import profile as pf
    if tc.table is not None:
        cols = tc.table
    else:
        cols = pf.read_csv(input_file(tc.table_file))
    return pf.resolve(cols, res.config.operating.pc, res.mdot_fuel, res.mdot_ox)


def _gas_film(res, tt, prof):
    """film(t) -> (factor on the steady h_g, T0), and of_at(t). h_g = h_g,ss (Pc_n c*_ss / c*(O/F))^0.8, T0 = Tc(O/F) eta_c*^2 (CEA at the
    design Pc), as the transient study scripts. The Bartz scaling at fixed geometry is the standard Pc^0.8 / c*-mass-flux scaling of
    Bartz Eq 7 (UNVALIDATED for transients)."""
    o = res.config.operating
    ofs = np.unique(np.append(np.linspace(0.6, 4.0, 35), o.of))
    perf = [cea.performance(o.pc, of, res.config.chamber.eps, o.ipa_dfh_source, frozen=o.frozen, p_amb_pa=o.p_amb,
                            fuel_T=o.fuel_T, **o.prop) for of in ofs]
    tc_t, cs_t = np.array([p.tc for p in perf]), np.array([p.cstar for p in perf])
    cs_ss = float(np.interp(o.of, ofs, cs_t))
    eta = o.eta_cstar
    pc, mf, mo = prof["pc"], prof["fuel"], prof["ox"]

    def at(t, a):
        return float(np.interp(t, tt, a))

    def of_at(t):
        return o.of * max(at(t, mo), 1e-3) / max(at(t, mf), 1e-3)

    def film(t):
        of = min(max(of_at(t), ofs[0]), ofs[-1])
        T0 = float(np.interp(of, ofs, tc_t)) * eta ** 2
        pn = at(t, pc)
        if pn <= GAS_ON[0]:
            return 0.0, T0
        s = min((pn - GAS_ON[0]) / (GAS_ON[1] - GAS_ON[0]), 1.0)
        return s * s * (3.0 - 2.0 * s) * (pn * cs_ss / float(np.interp(of, ofs, cs_t))) ** 0.8, T0

    return film, of_at


def _gas_model(res, tt, prof):
    gas = res.gas
    film, of_at = _gas_film(res, tt, prof)

    def q(x, Twg, t):
        k, T0 = film(t)
        if k == 0.0 or Twg >= T0:
            return 0.0
        Tr = min(max(Twg, 250.0), gas.t0 - 1.0)
        return k * gas.q(x, Tr)[0] / (gas.t0 - Tr) * (T0 - Twg)

    return q, of_at


def _profiles(tc, res):
    """(times, fractions of nominal, notes) of the start and stop that the transient block asks for."""
    if tc.profile == "table":
        return _table_profiles(tc, res)
    return (*(_ramp_profiles(tc) if tc.profile == "ramp" else _ael_profiles(tc)), [])


def transient(res: EngineResult, tcfg=None, keep_nodes=False) -> TransientRun:
    """Start-up, firing and shutdown of cooling circuit 0 with heat.transient (config.Transient defines the profile;
    `tcfg` overrides res.config.transient). Steady references in the summary are a regen march on the same stations.
    keep_nodes: also keep the liner node temperatures (result.T_nodes, run.circuit.g[j]["t"] for the depths)."""
    from bsep_sim.heat import transient as tr
    tc = tcfg if tcfg is not None else res.config.transient
    if tc is None:
        raise ValueError("transient: no transient block in the config and none given")
    if not getattr(res, "circuits", None):
        raise ValueError("transient: needs an analysed cooling circuit (cooling block, run_regen)")
    if res.config.film is not None:
        raise ValueError("transient: the film-cooled gas side is not supported")
    c = res.circuits[0]
    k = c["cfg"]
    if k.coolant != "IPA":
        raise ValueError(f"transient: IPA coolant only (liquid property table), circuit 0 is {k.coolant}")
    if k.n_legs != 1:
        raise ValueError("transient: single-pass circuits only")
    t_co = tc.closeout_thickness
    if t_co is None and res.config.structures is not None:
        t_co = res.config.structures.closeout_thickness
    if t_co is None:
        raise ValueError("transient: closeout thickness not set (transient.closeout_thickness or "
                         "structures.closeout_thickness)")
    cp, rho_w = liner_mod.thermal_mass(res.config.liner)
    o = res.config.operating
    m0, T_in, p_out0 = c["mdot"], k.T_in, c["p_out"]
    if p_out0 <= o.pc:
        raise ValueError(f"transient: steady jacket outlet pressure {p_out0:.4g} Pa is not above Pc {o.pc:.4g} Pa")
    dp_inj = p_out0 - o.pc
    tt, prof, table_notes = _profiles(tc, res)
    if tc.profile == "table" and float(np.max(prof["pc"])) < 0.9:
        raise ValueError(f"transient: Pc stays below 90 % of nominal in the table (peak {float(np.max(prof['pc'])):.3g})")
    q, of_at = _gas_model(res, tt, prof)
    t_cut_prof = float(tt[np.nonzero(prof["pc"] > 0.5)[0][-1]])
    cuts = bool(prof["pc"][-1] <= GAS_ON[0])                     # the profile ends with the gas heat off
    t_quiet = None
    if not cuts:
        t_end, t_max = min(t_cut_prof + min(tc.t_after or T_AFTER_MIN, T_AFTER_MAX), float(tt[-1])), None
    else:                                                        # fine steps until the gas heat is off and flow and outlet pressure have their last values, then on until it is settled
        po = np.maximum(o.pc * np.maximum(prof["pc"], 0.0) + dp_inj * np.maximum(prof["fuel"], 0.0) ** 2, tc.p_hold)
        late = [np.nonzero(prof["pc"] > GAS_ON[0])[0], np.nonzero(np.abs(prof["fuel"] - prof["fuel"][-1]) > 0.01)[0], np.nonzero(np.abs(po - po[-1]) > 0.005 * po[-1])[0]]
        t_quiet = float(tt[max(int(i[-1]) for i in late if len(i))]) + DT_PROFILE
        t_max = t_cut_prof + T_AFTER_MAX if tc.t_after is None else min(t_cut_prof + min(tc.t_after, T_AFTER_MAX), float(tt[-1]))
        t_end = min(max(min(t_cut_prof + T_AFTER_MIN, float(tt[-1])), t_quiet), t_max)

    def mdot(t):
        return m0 * max(float(np.interp(t, tt, prof["fuel"])), 0.0)

    def p_out(t):
        return max(o.pc * max(float(np.interp(t, tt, prof["pc"])), 0.0)
                   + dp_inj * (mdot(t) / m0) ** 2, tc.p_hold)

    circ = tr.TransientCircuit(res.contour, c["channels"], _ipa_table(), regen.h_dittus_boelter,
                               res.liner.conductivity, cp, rho_w, t_closeout=t_co, direction=k.direction,
                               n_stations=tc.n_stations, n_liner=tc.n_liner, x_range=c["x_range"],
                               re_turb=tc.re_turb)
    n_extrap = res.liner.extrapolated_calls
    t_eval = np.arange(tt[0], t_end, DT_OUT)
    r = circ.run(tr.Inputs(mdot=mdot, p_out=p_out, T_in=lambda t: T_in, gas_q=q), (float(tt[0]), t_end),
                 circ.initial(T_in), t_eval, max_step=0.01, keep_nodes=keep_nodes or tc.soak_time is not None, t_cut=t_cut_prof if cuts else None, t_max=t_max, t_quiet=t_quiet,
                 until_settled=tc.t_after is None)
    # steady references: the march on the stations of the design, or on as many as here when that is more
    ref = _march_circuit(res, k.model_copy(update=dict(n_stations=max(k.n_stations, tc.n_stations))), res.gas, c["p_in"])
    a = ref["legs"][0].arrays()
    Twg_ss, Tout_ss = float(a["T_wg"].max()), float(a["T_b"][-1])

    t = r.t
    pcn = np.interp(t, tt, prof["pc"])
    firing = np.nonzero(pcn >= 0.9)[0]
    if not len(firing):
        raise ValueError("transient: Pc stays below 90 % of nominal in the simulated window")
    i_f = int(firing[-1])
    below = np.nonzero(pcn[i_f:] < 0.5)[0]
    i_cut = i_f + int(below[0]) if len(below) else len(t) - 1
    Twg, Tout = r.T_wg.max(axis=1), r.T_b[:, -1]
    mism = np.max(0.5 * (r.T_wg + r.T_wc) - r.T_closeout, axis=1)

    def t95(y, ss):
        hit = np.nonzero(y[:i_cut + 1] >= y[0] + 0.95 * (ss - y[0]))[0]
        return float(t[hit[0]]) if len(hit) else float("nan")

    dt = float(np.mean(np.diff(t)))
    boil = r.boiling.any(axis=1)
    post = slice(i_cut + 1, None)
    s = dict(t_Twg95_s=t95(Twg, Twg_ss), Twg_peak_K=float(Twg[:i_cut + 1].max()), Twg_steady_K=Twg_ss,
             Twg_overshoot_K=max(float(Twg[:i_cut + 1].max()) - Twg_ss, 0.0), t_Tout95_s=t95(Tout, Tout_ss),
             Tout_steady_K=Tout_ss, closeout_mismatch_peak_K=float(mism[:i_cut + 1].max()),
             closeout_mismatch_steady_K=float(mism[i_f]), superheat_time_s=dt * int(r.wall_superheat.any(axis=1).sum()),
             bulk_boiling_t_s=float(t[np.argmax(boil)]) if boil.any() else float("nan"),
             post_cutoff_Twc_max_K=float(r.T_wc[post].max()) if i_cut + 1 < len(t) else float("nan"),
             post_cutoff_Tb_max_K=float(r.T_b[post].max()) if i_cut + 1 < len(t) else float("nan"))
    flags = list(r.flags)
    check = _boiling_check(res, tc, circ, r, t_cut_prof if cuts else None, p_out0, t_quiet)
    if check["status"] != "PASS":
        flags.insert(0, f"BOILING CHECK: {check['status']}. {check['text']}")
    if tc.t_after is not None and tc.t_after > T_AFTER_MAX:
        flags.append(f"TRANSIENT: {_cut_note(tc)}")
    if s["t_Tout95_s"] != s["t_Tout95_s"]:
        flags.append(f"TRANSIENT: burn too short for T_out to reach 95 % of steady ({Tout_ss:.1f} K) before cut-off "
                     f"(T_out {Tout[i_cut]:.1f} K at cut-off, t = {t[i_cut]:.2f} s)")
    if s["t_Twg95_s"] != s["t_Twg95_s"]:
        flags.append(f"TRANSIENT: burn too short for T_wg to reach 95 % of steady ({Twg_ss:.1f} K) before cut-off")
    if res.liner.extrapolated_calls > n_extrap:
        flags.append(f"liner {res.liner.name}: conductivity extrapolated in the transient "
                     f"({res.liner.extrapolated_calls - n_extrap} calls)")
    if not res.config.liner.startswith("IN718"):
        from bsep_sim.materials import registry
        for p, why in registry.get(res.config.liner).borrowed().items():
            if p in ("cp", "rho"):
                flags.append(f"transient: liner {res.config.liner} {p} is a flagged proxy ({why}): UNVALIDATED")
    flags.append("transient: UNVALIDATED against measured start-up/shutdown temperatures. Gas-side Pc and c* "
                 "scaling of Bartz h and the start-up sequence are assumptions. No boiling model")
    xs = np.sort(r.x)
    if xs[0] < 0.0 < xs[-1]:
        i0 = int(np.argmin(np.abs(xs)))
        gap = float(np.diff(xs)[max(i0 - 1, 0):i0 + 1].max())
        if gap > GRID_THROAT * res.contour.r_t:
            flags.append(f"TRANSIENT GRID: the stations next to the throat are {1e3 * gap:.1f} mm apart, more than {GRID_THROAT:g} throat radius. The hottest wall can read several kelvin low, "
                         f"and more the wider they are: raise transient.n_stations until this note goes")
    if tc.p_hold > P_ATM:
        flags.append(f"transient: {check['hold']}")
    if tc.profile == "table":
        flags.append("transient: user-drawn profile (linear between rows, applied as fractions of the engine's nominal Pc and "
                     "flows, the gas side follows Pc and O/F quasi-steadily): the start matches what the table says, nothing more")
        flags.extend(f"transient table: {n}" for n in table_notes)
    if tc.profile == "ael":
        flags.append("transient: AEL flow and Pc shapes (normalised by their own steady window) are applied to this "
                     "engine's nominal values: assumes its start matches that stand and control")
    inputs = dict(t=t, pc_n=pcn, mdot=np.array([mdot(x) for x in t]), p_out=np.array([p_out(x) for x in t]),
                  of=np.where(pcn > GAS_ON[0], np.array([of_at(x) for x in t]), np.nan))
    circ.inp = None                      # the profile closures are local functions: keep the run picklable (report workers)
    run = TransientRun(r, s, flags, inputs, circ, boiling_check=check)
    if tc.soak_time is not None:
        _soak_back(run, tc)
    return run


def _soak_back(run, tc):
    """Heat soak-back after the flow has stopped (heat/soakback.py): both boiling bounds, summary keys soak_* and a flag."""
    from bsep_sim.heat import soakback as sb
    run.soak = sb.from_transient(run, tc.p_hold, tc.soak_time)
    f, w = run.soak["fast"], run.soak["slow"]
    a, b = f.summary(), w.summary()
    lo = lambda k: float(np.nanmin([a[k], b[k]])) if not (np.isnan(a[k]) and np.isnan(b[k])) else float("nan")          # noqa: E731
    run.summary.update(soak_start_s=f.t0, soak_T_wc_max_K=max(a["T_wc_max_K"], b["T_wc_max_K"]), soak_T_closeout_max_K=max(a["T_closeout_max_K"], b["T_closeout_max_K"]),
                       soak_T_sat_K=f.sat["T"], soak_boil_start_s=lo("boil_start_s"), soak_dry_start_s=lo("dry_start_s"),
                       soak_coolant_g=float(f.m0.sum() * 1e3), soak_boiled_min_g=min(a["boiled_g"], b["boiled_g"]), soak_boiled_max_g=max(a["boiled_g"], b["boiled_g"]),
                       soak_vapour_rate_max_g_s=max(a["vapour_rate_max_g_s"], b["vapour_rate_max_g_s"]),
                       soak_T_end_max_K=max(a["T_metal_end_max_K"], b["T_metal_end_max_K"]))
    note = f"SOAK-BACK: {a['boiled_fraction']:.0%} of the {f.m0.sum() * 1e3:.0f} g of coolant left in the jacket boils off within {tc.soak_time:g} s at {f.p / 1e5:.3g} bar abs" \
        if a["boiled_fraction"] > 1e-3 else f"SOAK-BACK: the coolant left in the jacket does not boil within {tc.soak_time:g} s at {f.p / 1e5:.3g} bar abs"
    run.flags.append(note + ". Two bounds on the boiling flux, open jacket with nothing flowing, no heat to the surroundings: UNVALIDATED (docs/models/heat-soak-back.md)")
    i = int(np.argmin(np.abs(run.result.t - f.t0)))
    if run.result.boiling[:i + 1].any():
        run.flags.append("SOAK-BACK: the coolant reached saturation while it was still flowing: the transient carries it on as a liquid, and the soak-back "
                         "march turns the heat above saturation into vapour at its start")


def _cut_note(tc):
    return f"The {tc.t_after:g} s set for t_after were cut to {T_AFTER_MAX:g} s, the longest run"


def _boiling_check(res, tc, circ, r, t_cut, p_out0, t_quiet):
    """The boiling check of circuit 0, the one that was run (_boiling_of_the_run), with what it does not cover: every other cooling circuit reads NOT CHECKED, and
    then the check as a whole does not pass."""
    out = _boiling_of_the_run(tc, circ, r, t_cut, p_out0, t_quiet)
    if tc.t_after is not None and tc.t_after > T_AFTER_MAX:
        out["text"] += f". {_cut_note(tc)}"
    names = [f"circuit {i} ({c['cfg'].coolant}, x = {min(c['x_range']) * 1e3:.0f} to {max(c['x_range']) * 1e3:.0f} mm)" for i, c in enumerate(res.circuits)]
    out["circuits"] = [dict(circuit=i, coolant=c["cfg"].coolant, status=out["status"] if i == 0 else "NOT CHECKED") for i, c in enumerate(res.circuits)]
    if len(names) > 1:
        out["text"] += f". This is {names[0]}. NOT CHECKED: {', '.join(names[1:])}, because the transient runs the first circuit only"
        out.update({k: "NOT CHECKED" for k in ("status", "before_cutoff", "after_cutoff") if out[k] == "PASS"})
    return out


def _boiling_of_the_run(tc, circ, r, t_cut, p_out0, t_quiet):
    """Whether the bulk coolant boils in a transient, with the window that was run. status and after_cutoff: PASS only when the coolant left in the jacket cannot get
    hotter any more (heat/transient.py is_settled), FAIL when it reaches saturation, else NOT CHECKED with the temperature, the rate and the margin at the end."""
    from bsep_sim.props import ipa
    t_end = float(r.t[-1])
    out = dict(status="NOT CHECKED", before_cutoff="PASS", after_cutoff="NOT CHECKED", t_cutoff_s=t_cut, t_end_s=t_end, after_cutoff_s=None if t_cut is None else t_end - t_cut,
               t_after_typed_s=tc.t_after, longest_s=T_AFTER_MAX, settled=bool(r.settled), t_boil_s=None, x_mm=None, T_K=None, T_boil_K=None, rate_K_s=None, margin_K=None, T_most_K=None,
               p_hold_bar=tc.p_hold / 1e5, hold=None)
    if tc.p_hold > P_ATM:
        out["hold"] = (f"the jacket outlet is assumed to stay at {tc.p_hold / 1e5:.3g} bar abs or more after cut-off. This needs hardware that is not modelled: a back-pressure element with its "
                       "relief behaviour. The pressure rise of trapped liquid is not modelled either"
                       + (f". A relief valve alone does not do it: the outlet runs at {p_out0 / 1e5:.0f} bar during the fire, and after it the jacket drains through the injector"
                          if p_out0 > tc.p_hold else ""))
    boil = r.boiling
    if boil.any():
        out["settled"] = bool(r.settled)                              # True: every station that can boil has done so in this window
        i = int(np.argmax(boil.any(axis=1)))
        j = int(np.argmax(np.where(boil[i], r.T_b[i], -1.0)))
        early = t_cut is None or r.t[i] <= t_cut
        out.update(status="FAIL", t_boil_s=float(r.t[i]), x_mm=float(r.x[j] * 1e3), T_K=float(r.T_b[i, j]), before_cutoff="FAIL" if early else "PASS",
                   after_cutoff="FAIL" if t_cut is not None and boil[r.t > t_cut].any() else "NOT CHECKED",
                   text=f"The coolant boils from t = {r.t[i]:.2f} s" + ("" if t_cut is None else f", {abs(r.t[i] - t_cut):.2f} s {'before' if early else 'after'} cut-off")
                        + f", at x = {r.x[j] * 1e3:.0f} mm. Results after that are not valid")
        return out
    if t_cut is None:
        out["text"] = "No boiling up to the end of the profile, which has no cut-off, so the coolant left in the jacket afterwards is not covered"
        return out
    window = f"The run ends {t_end - t_cut:{'.1f' if t_end - t_cut >= 0.1 else '.2g'}} s after cut-off"
    if r.stopped:
        early = t_end < t_cut
        out["before_cutoff"] = "NOT CHECKED" if early else "PASS"
        window = f"The integrator stopped at t = {t_end:.2f} s, {abs(t_end - t_cut):.1f} s {'before' if early else 'after'} cut-off ({r.stopped.rstrip('.')}), so what follows is not covered"
    if r.settled:
        i, j = np.unravel_index(int(np.argmax(np.where((r.t > t_cut + DT_OUT)[:, None], r.T_b, 0.0))), r.T_b.shape)
        ts = float(circ.props.tsat_at(r.p[i, j]))
        out.update(status="PASS", after_cutoff="PASS", x_mm=float(r.x[j] * 1e3), T_K=float(r.T_b[i, j]), T_boil_K=ts if math.isfinite(ts) else None, margin_K=ts - float(r.T_b[i, j]) if math.isfinite(ts) else None,
                   text=f"No boiling. {window}, when the coolant cannot get hotter. Its highest temperature after cut-off is {r.T_b[i, j]:.0f} K at x = {r.x[j] * 1e3:.0f} mm"
                   + (f". The pressure is above the critical {ipa.PC / 1e5:.1f} bar, where IPA does not boil, but its properties change fast near {ipa.TC:.0f} K (UNVALIDATED within about 10 K of it)"
                      if r.p[i, j] >= ipa.PC and r.T_b[i, j] > ipa.TC - 10.0 else ""))
        return out
    look = getattr(circ, "end", None)
    if look is None:
        out["text"] = window
        return out
    gap = look["T_sat"] - look["T_b"]
    j = int(np.argmin(np.where((look["rate"] > 0) | (look["flow"] > 0), gap, np.inf)))
    fin = math.isfinite(float(gap[j]))
    out.update(x_mm=float(r.x[j] * 1e3), T_K=float(look["T_b"][j]), rate_K_s=float(look["rate"][j]), T_boil_K=float(look["T_sat"][j]) if fin else None, margin_K=float(gap[j]) if fin else None,
               T_most_K=float(look["T_most"][j]))
    changing = t_quiet is not None and t_end + DT_OUT < t_quiet          # the energy bound does not cover inputs that still change
    if changing:
        out["T_most_K"] = None
    why = "" if r.stopped else " while the outlet pressure or the flow still changes" if changing else " while the coolant still " + ("heats" if look["rate"][j] > 0 else "flows")
    out["text"] = (f"{window}{why}: {look['T_b'][j]:.0f} K at x = {r.x[j] * 1e3:.0f} mm, {look['rate'][j]:+.1f} K/s"
                   + (f", {gap[j]:.0f} K below boiling at {look['T_sat'][j]:.0f} K" if fin else ", above the critical pressure")
                   + ("" if changing else f". The heat left in the wall there{' and upstream' if look['flow'] > 0 else ''} can take it to {look['T_most'][j]:.0f} K at most"))
    return out


def startup_stress(res: EngineResult, run: TransientRun, pc_min: float = 0.3) -> list[dict]:
    """The station structures screen (structures/station.py) at every transient output time with Pc/Pc_nom >= pc_min
    up to cut-off, on the transient's own T_wg, T_wc, T_b, coolant p and closeout node (so the closeout lag enters the
    mismatch membrane). Gas static pressure: the steady 1-D value scaled by Pc_n(t). Each snapshot is screened as the
    end state of a cycle from structures.T_start (the steady screen's cycle definition). A snapshot outside the
    material tables is reported as such (NaN margins), never extrapolated. UNVALIDATED, as the steady screen."""
    from types import SimpleNamespace
    from bsep_sim.structures import station as stn
    s = res.config.structures
    if s is None:
        raise ValueError("start-up stress needs a structures block")
    from bsep_sim.structures import allowables as al
    cond = dict(zip(("tensile_condition", "modulus_condition", "expansion_condition"),
                    al.liner_conditions(res.config.liner, s, None)))
    r, pcn = run.result, run.inputs["pc_n"]
    t_co = (res.config.transient.closeout_thickness if res.config.transient is not None else None) or \
        s.closeout_thickness
    pg0 = gas_static_pressure(res)
    x = np.asarray(r.x)
    asc = x[0] < x[-1]
    i_cut = int(np.nonzero(pcn >= 0.9)[0][-1]) if (pcn >= 0.9).any() else len(r.t) - 1
    rows = []
    for i in range(i_cut + 1):
        pn = float(pcn[i])
        if pn < pc_min:
            continue
        snap = SimpleNamespace(x=list(x), T_wg=list(r.T_wg[i]), T_wc=list(r.T_wc[i]), T_b=list(r.T_b[i]),
                               p=list(r.p[i]))
        tco = r.T_closeout[i]
        xs, ts = (x, tco) if asc else (x[::-1], tco[::-1])
        row = dict(t=float(r.t[i]), pc_n=pn, T_wg_max=float(r.T_wg[i].max()),
                   mismatch_max=float(np.max(0.5 * (r.T_wg[i] + r.T_wc[i]) - tco)))
        try:
            st = stn.assess_stations(snap, res.circuits[0]["channels"], res.contour, lambda xx, pn=pn: pg0(xx) * pn,
                                     closeout=lambda xx, xs=xs, ts=ts: float(np.interp(xx, xs, ts)),
                                     T_start=s.T_start, RA_pct=s.RA_pct, skip_life_without_ra=True,
                                     t_closeout=t_co, **cond)
            sm = stn.summary(st)
            row.update(min_sf_yield=sm["min_sf_yield"], x_min_sf_mm=1e3 * sm["x_min_sf_yield"],
                       max_melan_hot=sm["max_melan_hot"], max_shakedown_ratio=sm["max_shakedown_ratio"], status="ok")
        except ValueError as e:
            row.update(min_sf_yield=float("nan"), x_min_sf_mm=float("nan"), max_melan_hot=float("nan"),
                       max_shakedown_ratio=float("nan"), status=f"outside material tables: {e}")
        rows.append(row)
    return rows


def shutdown_study(res: EngineResult, lags=(0.0,), holds=(P_ATM,), workers=None) -> list[dict]:
    """Shutdown cases: fuel (coolant) flow held for each `lag` s after Pc < 50 %, and the jacket outlet held at each
    `holds` pressure (Pa abs, back-pressure element), on the config's transient block (schema defaults if none).
    Reports the post-cut-off peaks. Same model and flags as transient()."""
    from concurrent.futures import ProcessPoolExecutor
    from bsep_sim.engine.config import Transient
    base = res.config.transient or Transient()
    cases = [(lag, ph) for ph in holds for lag in lags]
    tcs = [base.model_copy(update=dict(fuel_lag=float(lag), p_hold=float(ph))) for lag, ph in cases]
    if workers == 1 or len(tcs) == 1:
        runs = [transient(res, tc) for tc in tcs]
    else:
        with ProcessPoolExecutor(max_workers=workers or min(len(tcs), 6)) as ex:
            runs = list(ex.map(transient, [res] * len(tcs), tcs))
    rows = []
    for (lag, ph), run in zip(cases, runs):
        s = run.summary
        c = run.boiling_check
        rows.append(dict(fuel_lag_s=lag, p_hold_bar=ph / 1e5, boiling_check=c["status"], after_cutoff_s=c["after_cutoff_s"], post_cutoff_Twc_max_K=s["post_cutoff_Twc_max_K"],
                         post_cutoff_Tb_max_K=s["post_cutoff_Tb_max_K"], bulk_boiling_t_s=s["bulk_boiling_t_s"],
                         superheat_time_s=s["superheat_time_s"], Twg_peak_K=s["Twg_peak_K"],
                         **{k: v for k, v in s.items() if k.startswith("soak_")},
                         flags="; ".join(f for f in run.flags if f.startswith(("BOILING", "BULK", "WALL", "PROPERTIES", "SOAK")))))
    return rows


def _throttle_point(args):
    cfg, r_t0, pc0, pc = args
    d = cfg.model_dump()
    d["operating"]["pc"] = pc
    d["chamber"]["thrust"], d["chamber"]["r_t"] = None, r_t0
    if d.get("feed") is not None:
        k = pc / pc0                                   # fixed injector: dp ~ mdot^2 ~ Pc^2, so dp/Pc ~ Pc
        d["feed"]["dp_inj_over_pc_fuel"] *= k
        d["feed"]["dp_inj_over_pc_ox"] *= k
    d["transient"] = None
    d["name"] = f"{cfg.name}_pc{pc / 1e5:g}"
    return analyze(EngineConfig.model_validate(d))


def throttle_map(cfg: EngineConfig, pcs, workers=None) -> list[dict]:
    """Fixed hardware at other chamber pressures `pcs` [Pa] (docs/models/engine-throttle.md). The throat radius and contour are
    those of the design point (thrust target resolved once at cfg.operating.pc; r_t input held), channel geometry,
    O/F, eta_c* and all other inputs held; the injector pressure drop follows a fixed injector, dp/Pc proportional to Pc
    (feed.dp_inj_over_pc_* scaled by Pc/Pc_design); the jacket inlet pressure is re-solved for that requirement, so
    cooling circuits need p_in = None and a feed block. The oxidiser and fuel flows follow mdot = Pc A_t / c*.
    One row per pressure, in the order given; analyse failures are returned as a row with `error`."""
    from concurrent.futures import ProcessPoolExecutor
    pcs = [float(p) for p in pcs]
    if not pcs or any(not p > 0 for p in pcs):
        raise ValueError("pcs must be a non-empty list of chamber pressures > 0 [Pa]")
    if cfg.cooling is not None:
        if cfg.feed is None or any(k.p_in is not None for k in cfg.cooling):
            raise ValueError("throttle needs cooling p_in = None and a feed block (the jacket inlet pressure follows "
                             "the injector requirement at each Pc)")
    pc0 = cfg.operating.pc
    r_t0 = analyze(cfg.model_copy(update=dict(losses=None)), run_regen=False).contour.r_t
    jobs = [(cfg, r_t0, pc0, p) for p in pcs]
    if workers == 1 or len(jobs) == 1:
        outs = [_safe(_throttle_point, j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers or min(len(jobs), 6)) as ex:
            outs = list(ex.map(_safe, [_throttle_point] * len(jobs), jobs))
    rows = []
    for pc, out in zip(pcs, outs):
        if isinstance(out, str):
            rows.append(dict(pc_bar=pc / 1e5, pc_over_design=pc / pc0, error=out))
            continue
        s = out.summary
        row = dict(pc_bar=pc / 1e5, pc_over_design=pc / pc0, thrust_sl_ideal_N=s["thrust_sl"], mdot=s["mdot"],
                   isp_sl_ideal=s["isp_sl"], r_t_mm=s["r_t_mm"])
        for k_in, k_out in (("isp_sl_div", "isp_sl_div"), ("isp_sl_delivered", "isp_sl_delivered"),
                            ("nozzle_separated", "nozzle_separated"), ("pe_over_psep", "pe_over_psep"),
                            ("T_wg_max", "T_wg_max_K"), ("wall_judged_T_max", "wall_T_K"), ("T_wc_max", "T_wc_max_K"), ("q_max", "q_max_W_m2"),
                            ("fuel_p_required", "fuel_p_required_Pa"), ("fuel_p_margin", "fuel_p_margin_Pa"), ("fuel_p_not_included", "fuel_p_not_included"),
                            ("ox_p_required", "ox_p_required_Pa"), ("ox_p_margin", "ox_p_margin_Pa"), ("ox_p_not_included", "ox_p_not_included"),
                            ("min_sf_yield", "min_sf_yield")):
            if k_in in s:
                row[k_out] = s[k_in]
        for k_in, k_out in (("_T_out", "coolant_T_out_K"), ("_dp", "jacket_dp_Pa")):
            key = next((k for k in s if k.startswith("c0_") and k.endswith(k_in)), None)
            if key:
                row[k_out] = s[key]
        row["thrust_sl_N"] = s["mdot"] * G0 * row.get("isp_sl_delivered", row.get("isp_sl_div", s["isp_sl"]))
        row["thrust_basis"] = ("delivered (divergence, boundary layer, kinetics)" if "isp_sl_delivered" in row else
                               "divergence-corrected" if "isp_sl_div" in row else "ideal 1-D")
        if out.config.feed is not None:
            row["dp_inj_over_pc_fuel"] = out.config.feed.dp_inj_over_pc_fuel
        fl = []
        if s.get("nozzle_separated"):
            fl.append("SEPARATED (Schmucker)")
        elif "pe_over_psep" in s and s["pe_over_psep"] < 1.2:
            fl.append("exit wall pressure within 20 % of the separation pressure (SP-8120 sec 3.1.2.1.3 margin rule)")
        fl += [f for f in out.flags if f.startswith((COLD_IPA, SOOT, "FEED", JACKET_DP_LOW, "STRUCTURES: min", "STRUCTURES: hot-face", "NOZZLE"))]
        row["flags"] = "; ".join(fl)
        rows.append(row)
    return rows


def _safe(fn, arg):
    try:
        return fn(arg)
    except (ValueError, RuntimeError) as e:
        return f"{type(e).__name__}: {e}"
