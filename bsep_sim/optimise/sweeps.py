# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Standard sweeps in one result format (docs/models/optimise.md): rows, column labels and units, the optimum marked, the
current design's point. Up to four nested variables. Ideal CEA performance and sizing only; nothing here is tuned.

  sweep_of / sweep_pc / sweep_eps / sweep_altitude / sweep_lstar / sweep_throat / sweep_burn, or `sweep(cfg, axes)`.
Sizing follows analysis.analyze: c*_delivered = eta_c* c*, A_t = F / (Pc Cf_amb), mdot = Pc A_t / c*_delivered.
Altitude: the hardware is sized at the design ambient pressure and flown at the altitude's pressure (US Standard Atmosphere 1976).
"""
from __future__ import annotations

import itertools
import math
import os
from types import SimpleNamespace
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from bsep_sim.engine.config import EngineConfig

G0, R_U = 9.80665, 8.314462618
AXES = {"of": ("Mixture ratio O/F", "-"), "pc": ("Chamber pressure", "bar(abs)"), "eps": ("Nozzle area ratio", "-"),
        "frozen": ("Expansion", "0 shifting / 1 frozen"), "alt": ("Altitude", "m"), "l_star": ("Characteristic length L*", "m"),
        "thrust": ("Thrust target at design ambient", "N"), "r_t": ("Throat radius", "mm"),
        "v_fuel": ("Fuel tank volume", "L"), "v_ox": ("Oxidiser tank volume", "L")}
COLS = {"tc_K": ("Chamber temperature (ideal)", "K"), "gamma": ("Chamber gamma", "-"), "mw": ("Chamber molar mass", "g/mol"),
        "cstar_ideal": ("c* ideal", "m/s"), "cstar_eff": ("c* with c* efficiency", "m/s"),
        "isp_vac_ideal": ("Vacuum Isp, ideal", "s"), "isp_vac_eff": ("Vacuum Isp with c* efficiency", "s"),
        "isp_amb_ideal": ("Isp at ambient, ideal", "s"), "isp_amb_eff": ("Isp at ambient with c* efficiency", "s"),
        "pe_bar": ("Exit pressure", "bar(abs)"), "pe_over_pa": ("Exit pressure / ambient", "-"), "p_amb_bar": ("Ambient pressure", "bar(abs)"),
        "cf_amb": ("Thrust coefficient at ambient (CEA 1-D)", "-"), "thrust_N": ("Thrust", "N"), "mdot": ("Total mass flow", "kg/s"),
        "mdot_fuel": ("Fuel flow", "kg/s"), "mdot_ox": ("Oxidiser flow", "kg/s"), "r_t_mm": ("Throat radius", "mm"),
        "d_t_mm": ("Throat diameter", "mm"), "at_cm2": ("Throat area", "cm2"),
        "cstar_hand": ("c* by hand from Tc, M, gamma", "m/s"), "cstar_hand_ratio": ("hand / CEA", "-"),
        "separated": ("Flow separated (Schmucker, 1 = yes)", "-"), "pe_over_psep": ("Exit pressure / separation pressure", "-"),
        "isp_sep_s": ("Isp with separation handled", "s"), "thrust_sep_N": ("Thrust with separation handled", "N"),
        "v_chamber_cm3": ("Chamber volume to the throat (L* x A_t)", "cm3"), "l_cyl_mm": ("Cylinder length", "mm"),
        "l_chamber_mm": ("Injector to throat length", "mm"), "t_res_ms": ("Gas residence time L*/(Gamma^2 c*)", "ms"),
        "t_fuel_s": ("Burn time, fuel tank", "s"), "t_ox_s": ("Burn time, oxidiser tank", "s"), "burn_s": ("Burn time", "s"),
        "limiting": ("Limiting tank", ""), "m_fuel_kg": ("Usable fuel", "kg"), "m_ox_kg": ("Usable oxidiser", "kg"),
        "v_ox_balanced_l": ("Oxidiser tank that burns out with the fuel tank", "L")}
AXKEY = {"pc": "pc_bar", "r_t": "r_t_mm"}
GEOM = ("v_chamber_cm3", "l_cyl_mm", "l_chamber_mm", "t_res_ms")
DEFAULT_COLS = ("tc_K", "gamma", "mw", "cstar_ideal", "cstar_eff", "isp_vac_ideal", "isp_vac_eff", "isp_amb_ideal", "isp_amb_eff",
                "pe_bar", "pe_over_pa", "cf_amb", "thrust_N", "mdot", "mdot_fuel", "mdot_ox", "r_t_mm", "d_t_mm", "at_cm2")


@dataclass
class SweepResult:
    kind: str
    title: str
    axes: list
    columns: list
    rows: list
    optimum: list = field(default_factory=list)
    current: dict | None = None
    notes: list = field(default_factory=list)
    hand: dict | None = None

    def to_dict(self):
        return dict(kind=self.kind, title=self.title, axes=self.axes, columns=self.columns, rows=self.rows, optimum=self.optimum,
                    current=self.current, notes=self.notes, hand=self.hand)


def gamma_big(g):
    return math.sqrt(g) * (2.0 / (g + 1.0)) ** ((g + 1.0) / (2.0 * (g - 1.0)))


def cstar_hand(tc, mw_g_mol, gamma):
    return math.sqrt(R_U * tc / (mw_g_mol * 1e-3)) / gamma_big(gamma)


def eps_for_exit_pressure_hand(gamma, pe_over_pc):
    """Isentropic area ratio that expands a perfect gas to pe/pc (Sutton eq 3-25)."""
    r = pe_over_pc
    return math.sqrt(2.0 * gamma / (gamma - 1.0) * r ** (2.0 / gamma) * (1.0 - r ** ((gamma - 1.0) / gamma))) ** -1 * gamma_big(gamma)


@lru_cache(maxsize=64)
def _obj(pid, dfh, fuel_T, fuel_p, prop):
    from bsep_sim.thermochem import cea
    p = {"fuel": "IPA", "ox": "LOX", "ox_T": None, "ox_p": None, **dict(prop)}
    return cea._obj(dfh, fuel_T, fuel_p, p["ox_T"], p["ox_p"], p["fuel"], p["ox"])


def _perf(pid, pc, of, eps, frozen, pa, dfh, fuel_T, prop):
    try:
        return _perf1(pid, pc, of, eps, frozen, pa, dfh, fuel_T, prop)
    except KeyError:                       # rocketcea's per-propellant cache is replaced when another CEA_Obj of the same cards is built
        _obj.cache_clear()
        return _perf1(pid, pc, of, eps, frozen, pa, dfh, fuel_T, prop)


@lru_cache(maxsize=8192)
def _perf1(pid, pc, of, eps, frozen, pa, dfh, fuel_T, prop):
    """thermochem.cea.performance and nozzle.performance.cea_pc_over_pe with the CEA object kept (the library call rebuilds
    the IPA card from the equation of state every time, 20 ms); same numbers. pid keeps forked workers on their own CEA directory."""
    from bsep_sim.thermochem import cea
    c, hf, ho = _obj(pid, dfh, fuel_T, cea.fuel_pressure(dict(prop).get("fuel", "IPA"), fuel_T, pc), prop)
    cea._rc.ROCKETCEA_DATA_DIR = cea._data_dir()
    pp, fz = pc * cea.PSIA_PER_PA, int(frozen)
    isp_vac, cs, tc = c.get_IvacCstrTc(Pc=pp, MR=of, eps=eps, frozen=fz)
    mw, gam = c.get_Chamber_MolWt_gamma(Pc=pp, MR=of, eps=eps)
    isp_amb, _ = c.estimate_Ambient_Isp(Pc=pp, MR=of, eps=eps, Pamb=pa * cea.PSIA_PER_PA, frozen=fz)
    cstar = cs * cea.FT
    with np.errstate(divide="ignore", invalid="ignore"):           # CEA returns zeros where it finds no solution, point() refuses them
        p = SimpleNamespace(cstar=cstar, isp_vac=isp_vac, isp_amb=isp_amb, cf_amb=isp_amb * G0 / cstar, tc=tc * 5.0 / 9.0, mw_chamber=mw, gamma_chamber=gam)
        return p, pc / c.get_PcOvPe(Pc=pp, MR=of, eps=eps, frozen=fz)


@lru_cache(maxsize=8192)
def _perf_options(pid, pc, of, eps, frozen, pa, dfh, fuel_T, prop, finite_area_cr, freeze_eps):
    """(performance, exit pressure) with the finite-area combustor and the freeze point, on the path of the engine calculation."""
    from bsep_sim.nozzle import performance
    from bsep_sim.thermochem import cea
    ex = dict(finite_area_cr=finite_area_cr, freeze_eps=freeze_eps)
    return (cea.performance(pc, of, eps, dfh, frozen=frozen, p_amb_pa=pa, fuel_T=fuel_T, **ex, **dict(prop)),
            pc / performance.pc_over_pe(pc, of, eps, dfh, frozen, dict(prop), **ex, fuel_T=fuel_T))


def _cea(cfg, pc, of, eps, frozen, pa):
    from bsep_sim.nozzle.performance import expansion_of
    o, ex = cfg.operating, expansion_of(cfg)
    if frozen:
        ex["freeze_eps"] = None                        # frozen at the chamber leaves no later freeze point
    if any(v is not None for v in ex.values()):
        return _perf_options(os.getpid(), float(pc), float(of), float(eps), bool(frozen), float(pa), o.ipa_dfh_source, o.fuel_T, tuple(sorted(o.prop.items())), **ex)
    return _perf(os.getpid(), float(pc), float(of), float(eps), bool(frozen), float(pa), o.ipa_dfh_source, o.fuel_T, tuple(sorted(o.prop.items())))


def point(cfg: EngineConfig, geometry=False, **v):
    """One design point: every column of COLS that needs only CEA and sizing. v: of, pc (bar), eps, frozen, alt (m), l_star (m),
    thrust (N), r_t (mm); anything missing is the config's value. geometry adds the chamber columns (needs the contour)."""
    o, c = cfg.operating, cfg.chamber
    pc = v["pc"] * 1e5 if "pc" in v else o.pc
    of, eps = v.get("of", o.of), v.get("eps", c.eps)
    frozen = bool(v.get("frozen", o.frozen))
    pa = o.p_amb
    if v.get("alt") is not None:
        from bsep_sim.flight import atmosphere
        pa = atmosphere.pressure(float(v["alt"]))
    p, pe = _cea(cfg, pc, of, eps, frozen, pa)
    p0 = p if pa == o.p_amb else _cea(cfg, pc, of, eps, frozen, o.p_amb)[0]
    for q_ in {id(p): p, id(p0): p0}.values():
        if not all(math.isfinite(float(x)) for x in (q_.cstar, q_.isp_vac, q_.isp_amb, q_.cf_amb, q_.tc)) or q_.cstar <= 0 or q_.isp_vac <= 0:
            raise ValueError(f"CEA returned no valid solution at O/F {of:g}, Pc {pc / 1e5:g} bar, area ratio {eps:g} "
                             f"({'frozen' if frozen else 'shifting'} expansion): outside the burnable mixture range or the pressure ratio is out of range")
    eta = o.eta_cstar
    cs = eta * p.cstar
    if "thrust" in v or ("r_t" not in v and c.thrust is not None):
        f_design = float(v.get("thrust", c.thrust))
        a_t = f_design / (pc * p0.cf_amb)
    else:
        a_t = math.pi * (v["r_t"] * 1e-3 if "r_t" in v else c.r_t) ** 2
    mdot = pc * a_t / cs
    r_t = math.sqrt(a_t / math.pi)
    row = dict(pc_bar=pc / 1e5, of=of, eps=eps, frozen=int(frozen), tc_K=float(p.tc), gamma=float(p.gamma_chamber), mw=float(p.mw_chamber),
               cstar_ideal=float(p.cstar), cstar_eff=cs, isp_vac_ideal=float(p.isp_vac), isp_vac_eff=eta * float(p.isp_vac),
               isp_amb_ideal=float(p.isp_amb), isp_amb_eff=eta * float(p.isp_amb), pe_bar=pe / 1e5, pe_over_pa=pe / pa,
               p_amb_bar=pa / 1e5, cf_amb=float(p.cf_amb), thrust_N=mdot * eta * float(p.isp_amb) * G0, mdot=mdot,
               mdot_fuel=mdot / (1 + of), mdot_ox=mdot * of / (1 + of), r_t_mm=r_t * 1e3, d_t_mm=2e3 * r_t, at_cm2=a_t * 1e4)
    if "alt" in v:
        row["alt"] = float(v["alt"])
        row.update(_separation(cfg, pc, of, eps, frozen, pa, mdot, eta, pe))
    if "l_star" in v or geometry:
        row.update(_geometry(cfg, r_t, v.get("l_star", c.l_star), eps, row["cstar_eff"], row["gamma"]))
        row["l_star"] = float(v.get("l_star", c.l_star))
    return row


def _contour(cfg, r_t, l_star, eps):
    from bsep_sim.engine.analysis import build_contour
    return build_contour(cfg.model_copy(update=dict(chamber=cfg.chamber.model_copy(update=dict(l_star=l_star, eps=eps)))), r_t)


def _geometry(cfg, r_t, l_star, eps, cstar, gamma):
    from bsep_sim.stability.chug import gas_residence_time_gamma
    try:
        con = _contour(cfg, r_t, l_star, eps)
    except ValueError as e:
        return dict(geometry_error=str(e))
    from bsep_sim.geometry import contour as ct
    return dict(v_chamber_cm3=l_star * math.pi * r_t ** 2 * 1e6, l_chamber_mm=-con.x_injector * 1e3,
                l_cyl_mm=1e3 * ct.l_cyl_for_lstar(l_star, **_geo(cfg, r_t, eps)),
                t_res_ms=1e3 * gas_residence_time_gamma(l_star, cstar, gamma))


def _geo(cfg, r_t, eps):
    from bsep_sim.geometry import bell_angles
    c = cfg.chamber.model_copy(update=dict(eps=eps))
    tn, te = bell_angles.of_chamber(c)
    return dict(r_t=r_t, r_c=r_t * math.sqrt(c.contraction), theta_conv=math.radians(c.theta_conv_deg), r_cu=c.r_cu_over_rt * r_t,
                r1=c.r1_over_rt * r_t, r2=c.r2_over_rt * r_t, eps=eps, divergent=c.divergent, alpha=cfg.deg(c.alpha_deg),
                theta_n=cfg.deg(tn), theta_e=cfg.deg(te), l_frac=c.l_frac, n=300, moc_start=c.moc_start,
                gamma=__import__("bsep_sim.engine.analysis", fromlist=["moc_gamma"]).moc_gamma(cfg) if c.divergent in ("tic", "toc") else None)


def _separation(cfg, pc, of, eps, frozen, pa, mdot, eta, pe):
    from bsep_sim.nozzle import performance
    o = cfg.operating
    try:
        p = _cea(cfg, pc, of, eps, frozen, o.p_amb)[0]
        con = _contour(cfg, math.sqrt(mdot * p.cstar * eta / pc / math.pi), cfg.chamber.l_star, eps)
        pn = pc / getattr(p, "pinj_over_pinf", 1.0)
        sl = performance.sea_level_performance(con, pn, of, pa, dfh_source=o.ipa_dfh_source, frozen=frozen, eta_cstar=eta, prop=o.prop, fuel_T=o.fuel_T)
    except ValueError:
        return dict(separated=float("nan"), pe_over_psep=float("nan"), isp_sep_s=float("nan"), thrust_sep_N=float("nan"))
    isp = sl.isp
    if getattr(p, "freeze_eps", None) is not None:                     # as engine.analysis: the separated value less what the held composition costs
        from bsep_sim.thermochem import cea
        isp += eta * (p.isp_vac - cea.performance(pn, of, eps, o.ipa_dfh_source, frozen=frozen, fuel_T=o.fuel_T, **o.prop).isp_vac)
    return dict(separated=float(sl.separated), pe_over_psep=pe / (sl.psep_over_pa * pa), isp_sep_s=isp, thrust_sep_N=mdot * isp * G0)


def _meta(key):
    return dict(key=key, label=COLS[key][0] if key in COLS else AXES[key][0], unit=COLS[key][1] if key in COLS else AXES[key][1])


def sweep(cfg: EngineConfig, axes: dict, optimum=(), columns=None, kind="nested", title="Sweep", refine=True, geometry=False, check=False):
    """Cartesian sweep of up to four named axes (keys of AXES except tank volumes); the first axis is the curve's x, the others
    give one curve each. optimum: [(column, "max"|"min")], marked per curve. Returns a SweepResult."""
    if not 1 <= len(axes) <= 4:
        raise ValueError("a sweep needs 1 to 4 variables")
    bad = [k for k in axes if k not in AXES or k in ("v_fuel", "v_ox")]
    if bad:
        raise ValueError(f"unknown sweep variable {bad}. Choose from {[k for k in AXES if not k.startswith('v_')]}")
    vals = {k: [v if k == "frozen" else float(v) for v in vs] for k, vs in axes.items()}
    if any(not len(v) for v in vals.values()):
        raise ValueError("every sweep variable needs at least one value")
    names = list(vals)
    rows, skipped = [], []
    for combo in itertools.product(*vals.values()):
        try:
            rows.append({**point(cfg, geometry=geometry, **dict(zip(names, combo))), **{k: v for k, v in zip(names, combo) if k in ("thrust", "r_t")}})
        except ValueError as e:
            skipped.append(str(e))
    if not rows:
        raise ValueError(f"every point of the sweep failed. The first: {skipped[0]}")
    cols = [k for k in (columns or DEFAULT_COLS) if k in rows[0]] + [k for k in rows[0] if k in COLS and k not in (columns or DEFAULT_COLS)
                                                                    and k in ("separated", "isp_sep_s", "thrust_sep_N", *GEOM)]
    if check and "cstar_ideal" in cols:
        for r in rows:
            r["cstar_hand"] = cstar_hand(r["tc_K"], r["mw"], r["gamma"])
            r["cstar_hand_ratio"] = r["cstar_hand"] / r["cstar_ideal"]
        cols += ["cstar_hand", "cstar_hand_ratio"]
    x = names[0]
    key = lambda r: tuple(r[AXKEY.get(n, n)] for n in names[1:])  # noqa: E731
    opt = []
    for col, sense in optimum:
        for g in dict.fromkeys(key(r) for r in rows):
            idx = [i for i, r in enumerate(rows) if key(r) == g]
            ys = [rows[i][col] for i in idx]
            if not any(y == y for y in ys):
                continue
            j = idx[int(np.nanargmax(ys) if sense == "max" else np.nanargmin(ys))]
            rec = dict(column=col, sense=sense, group=dict(zip(names[1:], g)), row=j, x=rows[j][AXKEY.get(x, x)], value=rows[j][col])
            if refine and x in ("of", "pc", "eps", "l_star") and len(idx) > 2:
                rec.update(_refine(cfg, rows, idx, j, x, names, g, col, sense, geometry))
            opt.append(rec)
            rows[j].setdefault("optimum", []).append(col)
    cur = point(cfg, geometry=geometry, **({"alt": 0.0} if "alt" in names else {}), **({"l_star": cfg.chamber.l_star} if "l_star" in names else {}))
    return SweepResult(kind, title, [dict(_meta(n), values=vals[n]) for n in names], [_meta(k) for k in cols], rows, opt, cur,
                       ["ideal 1-D performance. Delivered figures are on Sizing"]
                       + ([f"{len(skipped)} point(s) left out, no valid CEA solution there. The first: {skipped[0]}"] if skipped else []))


def _refine(cfg, rows, idx, j, x, names, g, col, sense, geometry):
    from scipy.optimize import minimize_scalar
    xk = AXKEY.get(x, x)
    k = idx.index(j)
    lo, hi = rows[idx[max(k - 1, 0)]][xk], rows[idx[min(k + 1, len(idx) - 1)]][xk]
    fixed = dict(zip(names[1:], g))
    sgn = -1.0 if sense == "max" else 1.0
    f = lambda t: sgn * point(cfg, geometry=geometry, **{**fixed, x: t})[col]  # noqa: E731
    r = minimize_scalar(f, bounds=(lo, hi), method="bounded", options=dict(xatol=1e-6 * max(abs(hi), 1.0)))
    return dict(x_refined=float(r.x), value_refined=float(sgn * r.fun))


def _around(v, lo, hi, n):
    return list(np.linspace(lo * v, hi * v, n))


def sweep_of(cfg, of=None, pc=None, frozen=(False, True), eps=None):
    """Mixture ratio at several chamber pressures, shifting and frozen. Optimum per curve: c*, vacuum Isp, sea-level Isp."""
    o = cfg.operating
    axes = {"of": of if of is not None else _around(o.of, 0.6, 1.6, 21), "pc": pc if pc is not None else [o.pc / 1e5 * s for s in (0.5, 0.75, 1.0, 1.25)],
            "frozen": list(frozen)}
    if eps is not None:
        axes["eps"] = eps
    r = sweep(cfg, axes, [("cstar_eff", "max"), ("isp_vac_eff", "max"), ("isp_amb_eff", "max")], kind="of", title="Mixture ratio sweep", check=True)
    r.notes.append("c* hand check: sqrt(R_u Tc / M) / Gamma(gamma) with CEA's Tc, M and gamma. The column 'hand / CEA' gives the ratio")
    return r


def sweep_pc(cfg, pc=None, of=None, eps=None):
    o = cfg.operating
    axes = {"pc": pc if pc is not None else _around(o.pc / 1e5, 0.4, 1.6, 25)}
    for k, v in (("of", of), ("eps", eps)):
        if v is not None:
            axes[k] = v
    return sweep(cfg, axes, [("isp_amb_eff", "max")], kind="pc", title="Chamber pressure sweep")


def sweep_eps(cfg, eps=None, pc=None, of=None):
    """Area ratio with the sea-level optimum, which is exit pressure = ambient (hand value in `hand`)."""
    from scipy.optimize import brentq
    o, c = cfg.operating, cfg.chamber
    axes = {"eps": eps if eps is not None else _around(c.eps, 0.3, 2.5, 29)}
    for k, v in (("pc", pc), ("of", of)):
        if v is not None:
            axes[k] = v
    r = sweep(cfg, axes, [("isp_amb_eff", "max")], kind="eps", title="Expansion ratio sweep")
    pc_ = (pc[0] if pc else o.pc / 1e5) * 1e5
    of_ = of[0] if of else o.of
    p, _ = _cea(cfg, pc_, of_, c.eps, o.frozen, o.p_amb)
    lo, hi = min(axes["eps"]), max(axes["eps"])
    try:
        e_cea = brentq(lambda e: _cea(cfg, pc_, of_, e, o.frozen, o.p_amb)[1] - o.p_amb, lo, hi)
    except ValueError:
        e_cea = float("nan")
    r.hand = dict(eps_pe_equals_pa_CEA=e_cea, eps_pe_equals_pa_hand=eps_for_exit_pressure_hand(float(p.gamma_chamber), o.p_amb / pc_),
                  gamma_chamber=float(p.gamma_chamber), pc_bar=pc_ / 1e5, of=of_,
                  note="hand: isentropic area ratio for pe/pc = pa/pc at the CEA chamber gamma. Gamma falls along a real nozzle")
    return r


def sweep_altitude(cfg, alt=None, pc=None, of=None):
    """Thrust and Isp against altitude for hardware sized at the design ambient pressure, with the Schmucker separation flag."""
    axes = {"alt": alt if alt is not None else list(np.linspace(0.0, 40e3, 17))}
    for k, v in (("pc", pc), ("of", of)):
        if v is not None:
            axes[k] = v
    r = sweep(cfg, axes, [("thrust_N", "max")], kind="altitude", title="Altitude sweep", columns=("p_amb_bar", "pe_over_pa", "isp_amb_eff", "thrust_N", "mdot"))
    r.notes.append("separation: Schmucker criterion on the config contour. Separated-flow thrust is the Kalt-Badal estimate, UNVALIDATED. n/a where the criterion does not apply")
    return r


def sweep_lstar(cfg, l_star=None, pc=None):
    axes = {"l_star": l_star if l_star is not None else _around(cfg.chamber.l_star, 0.4, 2.0, 17)}
    if pc is not None:
        axes["pc"] = pc
    r = sweep(cfg, axes, (), kind="lstar", title="L* sweep", columns=("cstar_eff", "mdot", "at_cm2"), geometry=True)
    r.notes.append("contour rebuilt per L* with the config's convergent and contraction. Chamber length is injector to throat")
    return r


def sweep_throat(cfg, thrust=None, r_t=None, pc=None):
    if thrust is not None and r_t is not None:
        raise ValueError("give one of thrust or r_t")
    ax = {"r_t": r_t} if r_t is not None else {"thrust": thrust if thrust is not None else _around(cfg.chamber.thrust or 1.0, 0.25, 2.0, 15)}
    if r_t is None and cfg.chamber.thrust is None:
        raise ValueError("the config sizes the throat by r_t: give thrust or r_t values")
    if pc is not None:
        ax["pc"] = pc
    return sweep(cfg, ax, (), kind="throat", title="Thrust and throat size", columns=("thrust_N", "mdot", "mdot_fuel", "mdot_ox", "r_t_mm", "d_t_mm", "at_cm2"))


def _density(fluid, T, p):
    if fluid == "IPA":
        from bsep_sim.heat.regen import IPACoolant
        return IPACoolant().state_Tp(T, p).rho
    if fluid == "LOX":
        from bsep_sim.heat.regen import OxygenCoolant
        return OxygenCoolant().state_Tp(T, p).rho
    import CoolProp.CoolProp as CP
    from bsep_sim.props.fluids import COOLPROP
    return CP.PropsSI("D", "T", T, "P", p, COOLPROP[fluid])


def sweep_burn(cfg, v_fuel_l=None, v_ox_l=None, usable=1.0, p_tank=None, T_fuel=None, T_ox=None):
    """Burn time from tank volumes at the design flow. usable = fraction of the tank volume that can be burned (1.0 = all, an input).
    v_ox_l None: the oxidiser tank that burns out together with the fuel tank is reported instead."""
    o = cfg.operating
    p0 = point(cfg)
    tf = T_fuel or (cfg.cooling[0].T_in if cfg.cooling and cfg.cooling[0].coolant == o.fuel else 293.15)
    to = T_ox or o.ox_T or 90.17
    pt = p_tank or (cfg.feed.p_ox_delivery if cfg.feed else 10e5)
    for u in (o.user_fuel, o.user_oxidizer):
        if u is not None and u.density is None:
            raise ValueError(f"burn time needs the density of {u.name}")
    rf = o.user_fuel.density if o.user_fuel else _density(o.fuel, tf, pt)
    ro = o.user_oxidizer.density if o.user_oxidizer else _density(o.oxidizer, to, pt)
    if v_fuel_l is None:
        v_fuel_l = [t * p0["mdot_fuel"] / rf / usable * 1e3 for t in (5, 10, 15, 20, 30, 45, 60)]
    rows = []
    for vf in v_fuel_l:
        for vo in (v_ox_l if v_ox_l is not None else [None]):
            t_f = vf * 1e-3 * usable * rf / p0["mdot_fuel"]
            vo_b = t_f * p0["mdot_ox"] / ro / usable * 1e3
            t_o = t_f if vo is None else vo * 1e-3 * usable * ro / p0["mdot_ox"]
            rows.append(dict(v_fuel=float(vf), v_ox=float(vo if vo is not None else vo_b), t_fuel_s=t_f, t_ox_s=t_o, burn_s=min(t_f, t_o),
                             limiting="fuel" if t_f <= t_o else "oxidiser", m_fuel_kg=vf * 1e-3 * usable * rf, m_ox_kg=(vo if vo is not None else vo_b) * 1e-3 * usable * ro,
                             v_ox_balanced_l=vo_b))
    axes = [dict(_meta("v_fuel"), values=list(map(float, v_fuel_l)))] + ([dict(_meta("v_ox"), values=list(map(float, v_ox_l)))] if v_ox_l is not None else [])
    cols = ["t_fuel_s", "t_ox_s", "burn_s", "limiting", "m_fuel_kg", "m_ox_kg", "v_ox_balanced_l"]
    return SweepResult("burn", "Burn time from tank volume", axes, [_meta(k) for k in cols], rows, [], None,
                       [f"design flow {p0['mdot_fuel']:.4g} kg/s fuel, {p0['mdot_ox']:.4g} kg/s oxidiser. Liquid density {rf:.1f} (fuel, {tf:.1f} K) and {ro:.1f} kg/m3 "
                        f"(oxidiser, {to:.1f} K) at {pt / 1e5:.1f} bar. Usable fraction {usable:g}"])


SWEEPS = {"of": sweep_of, "pc": sweep_pc, "eps": sweep_eps, "altitude": sweep_altitude, "lstar": sweep_lstar, "throat": sweep_throat, "burn": sweep_burn}
