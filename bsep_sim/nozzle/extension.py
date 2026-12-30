# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Nozzle extensions, cut-backs and swaps on frozen hardware (docs/models/nozzle-extension.md).

The chamber, injector, throat and the existing nozzle are frozen; only the wall downstream of a joint (an extension)
or the wall of the whole divergent part (a swap, a cut-back) changes. Mass flow, Pc and O/F come from the frozen
engine (bsep_sim.engine.offdesign.predict_fire); this module changes only what the nozzle does with them.

Geometry (all from the existing exit point E and its wall angle theta_E):
  conical    straight wall at half-angle alpha (default alpha = theta_E: tangent, no kink)
  parabola   the existing Rao parabola (quadratic Bezier through N and E with the end slopes) continued past E
  bell       a new Rao-type parabola from E (slope theta_E) to a new exit (area ratio, exit angle theta_e2, length)
SP-8120 sec 2.1.2.1.4 (printed p19): an extension of an existing nozzle is contoured from the exit-plane flow as a
starting line, and for area ratios above 15 a straight-wall extension performs nearly the same as an optimised one.

Performance bookkeeping (identical to bsep_sim.engine.analysis for the existing nozzle, so a zero-length extension
returns the existing number):
  F = mdot c* [ lam (CF_vac - pe eps/pc) + (pe - pa) eps/pc - dCF_kin - dCF_BL ]
  lam     divergence efficiency. Existing nozzle: the repo value (SP-125 Fig 4-12 node). Modified nozzle:
          lam_new = lam_old + [cos(theta_e,new) - cos(theta_e,old)]/2, the exit-wall-angle form of SP-125 Eq 4-8,
          lam = (1 + cos alpha)/2 (printed p90). An ESTIMATE; the 2-D Euler check (euler_check) resolves it.
  dCF_BL  Bartz 1955 integral boundary layer on the whole contour (bsep_sim.nozzle.losses), wall temperature from the
          regen march for the existing wall and from the extension cooling model for the new wall
  dCF_kin GRI-Mech 3.0 finite-rate march on the whole contour (bsep_sim.nozzle.kinetics)
Separation: Schmucker criterion on the 1-D wall pressure (bsep_sim.nozzle.separation), Kalt-Badal for the separated
thrust, Schmucker Eq 20-21 for side loads (bsep_sim.nozzle.sideload): all UNVALIDATED for these engines.

Joint wall-pressure step: Prandtl-Meyer isentropic turning through the angle difference at the joint (textbook
relation; the book is not held, so no page is claimed: it is checked against the 2-D Euler solver).
Thrust identity used as a hand check: in quasi-1-D flow d(mdot u + p A) = p dA, so the thrust gained by lengthening
the wall from eps1 to eps2 is  A_t integral_{eps1}^{eps2} (p - pa) d eps  (exact, constant gamma).

Cooling of the extension: 'regen' (the frozen jacket continued, a new section; hot-wall result from the engine march),
'radiation' (wall temperature from h (T_aw - T_w) = sigma eps (1 + f_i)(T_w^4 - T_sink^4): the balance of Gross,
NASA CR-160874 p15 (PDF p23) and Hart, NASA CR-167714 p108, emissivity 0.85 typical for a coated wall; no value for
oxidised IN718 is held, so the emissivity is an input), 'heat_sink' (thin wall, lumped capacity, transient).
Axial conduction and gas radiation are not modelled. Film dump is out of scope.
Structure (wall strength, buckling, flange, bolts, seal): bsep_sim.nozzle.extension_structure.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.optimize import brentq

from bsep_sim.geometry import contour as ct
from bsep_sim.heat import bartz
from bsep_sim.nozzle import performance as perf_mod
from bsep_sim.nozzle.sideload import SCREEN_NOTE
from bsep_sim.nozzle import separation as sep
from bsep_sim.textio import dump_json
from bsep_sim.nozzle.extension_structure import ExtensionJoint, ExtensionStructure

G0 = 9.80665
P_STD = 101325.0
SIGMA_SB = 5.670374419e-8            # W/(m2 K4), CODATA 2018 (exact in the 2019 SI via h, k_B, c)
D2R = math.pi / 180.0


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


# --- materials: only those held in the repo with a source -------------------------------------------------------------

def _materials():
    from bsep_sim.materials import extension as xm, liner as lm, registry
    held = {n: xm.get(n) for n in xm.NAMES}
    return {
        "IN718": dict(material=registry.get("IN718"), rho=lm.RHO_IN718, cp=lm.in718_cp,
                      source="density and c_p: Agazhanov, Samoshkin & Kozlovskii, J. Phys.: Conf. Ser. 1382 (2019) 012175, "
                             "Table 2 (bsep_sim.materials.liner); c_p linear across 800-1100 K (UNVALIDATED there)",
                      T_caution=1033.0, T_limit=1255.0,
                      T_source="1033 K top of every held IN718 creep, rupture and LCF dataset (docs/sources/structures/"
                               "in718-failure-data-2026-12-16.md sec 6); 1255 K end of the strength data"),
        "CuCrZr": dict(material=registry.get("CuCrZr_wrought_SAA"), rho=lm.RHO_CUCRZR_PROXY, cp=lm.thermal_mass("CuCrZr")[0],
                       source="OFHC copper proxy for c_p (Chen 2023 Table 3) and density 8900 (Li & Zinkle 2012): flagged "
                              "proxy, UNVALIDATED", T_caution=None, T_limit=None,
                       T_source="no temperature limit is held for CuCrZr: UNVALIDATED"),
        **{n: dict(material=m, rho=float(m.prop("rho").v[0]), cp=m.prop("cp").at, T_caution=None, T_limit=m.T_wg_limit,
                   source=f"density: {m.prop('rho').source}. c_p: {m.prop('cp').source} (docs/sources/materials-extension.md)",
                   T_source=m.T_wg_limit_basis) for n, m in held.items()},
    }


EMISSIVITY_PRESETS = {
    "coating_typical_0.85": (0.85, "Gross, NASA CR-160874 p15 (PDF p23) and Hart, NASA CR-167714 p108: 'typical 0.85' for the "
                                   "coated Cb-alloy nozzle extension. No IN718 measurement"),
    "C103_silicide_0.70": (0.70, "Materion C-103 application note: silicide-coated C-103, 0.70 at 1073 K (0.82 at 1473 K)"),
    "ZrC_0.86": (0.86, "NASA SP-8124 (1977) PDF p39: 'Zr C with an emissivity of 0.86' considered as an emissivity coating"),
}


# --- the change ---------------------------------------------------------------------------------------------------------

class NozzleChange(_M):
    """What is done to the nozzle. Give the target as one of eps (area ratio), pe (exit pressure at the operating point,
    Pa) or length (m). kind 'extend': a bolt-on from the existing exit; 'cut': the nozzle cut back; 'swap': a new
    divergent part (and optionally a new throat) on the same chamber (see NozzleSwap)."""
    kind: Literal["extend", "cut"] = "extend"
    eps: float | None = Field(None, gt=1, description="target exit area ratio")
    pe: float | None = Field(None, gt=0, description="target exit pressure, Pa, at the operating point (Pc, O/F of the fire)")
    length: float | None = Field(None, gt=0, description="extend: added length m. Cut: divergent length from the throat m")
    shape: Literal["conical", "parabola", "bell"] = "conical"
    alpha_deg: float | None = Field(None, gt=0, lt=60, description="conical: half-angle. None = tangent to the exit angle")
    theta_e_deg: float | None = Field(None, gt=0, lt=60, description="bell: new exit wall angle (below the joint angle)")
    length_fraction: float = Field(0.5, gt=0, lt=1, description="bell: where the length sits between the tangent cone "
                                   "(shortest, 0) and a cone at the new exit angle (longest, 1); a geometric parameter")
    fit_from: float | None = Field(None, description="parabola: x (m) where the continued parabola starts. None = the "
                                   "existing parabola's start, or half the divergent length for an imported contour")
    cooling: Literal["radiation", "heat_sink", "regen"] = "radiation"
    material: str = "IN718"
    thickness: float | None = Field(None, gt=0, description="extension wall thickness, m (mass, heat sink, joint stress)")
    emissivity: float | None = Field(None, gt=0, le=1.0, description="outer and inner total emissivity, radiation cooling (None = the held table "
                                    "of the material, C103 and CarbonCarbon only)")
    view_factor_fi: float = Field(0.0, ge=0, description="f_i of the balance: internal view factor to the end planes (no "
                                  "value held, 0 = outer surface radiation only)")
    T_sink: float = Field(0.0, ge=0, description="K, radiation sink temperature (0 = deep space as in the source, 300 for a "
                          "ground stand)")
    burn: float | None = Field(None, gt=0, description="s, burn time for the heat-sink transient")
    T_initial: float = Field(293.15, gt=0, description="K, wall temperature at ignition")
    structure: ExtensionStructure = Field(default_factory=ExtensionStructure, description="extend: factors, exit ring and joint of the structural checks")

    @model_validator(mode="after")
    def _t(self):
        n = sum(v is not None for v in (self.eps, self.pe, self.length))
        if n == 0:
            raise ValueError("give a target: eps, pe or length")
        if self.kind == "extend":
            if self.shape == "bell":
                if self.length is None and self.eps is None and self.pe is None:
                    raise ValueError("bell extension needs eps or pe (and theta_e_deg)")
                if self.theta_e_deg is None:
                    raise ValueError("bell extension needs theta_e_deg, the new exit wall angle")
            elif n > 1:
                raise ValueError(f"{self.shape} extension: give exactly one of eps, pe, length")
        else:
            if self.shape != "conical" or self.alpha_deg is not None or self.theta_e_deg is not None:
                raise ValueError("a cut-back keeps the existing wall: shape, alpha_deg and theta_e_deg do not apply")
            if n != 1:
                raise ValueError("cut: give exactly one of eps, pe, length")
        if self.material not in _materials():
            raise ValueError(f"material {self.material!r} is not held with a source. Held: {sorted(_materials())}")
        return self


class NozzleSwap(_M):
    """A different divergent part, and optionally a different throat, on the same chamber and injector. The chamber
    cylinder (injector face to the break) is frozen; everything downstream of it is new. Parametric (Huzel & Huang
    SP-125 contour, bsep_sim.geometry.contour) or a contour file (CSV x, r, or DXF)."""
    r_t: float | None = Field(None, gt=0, description="new throat radius, m. None = the frozen throat (divergent part only)")
    eps: float | None = Field(None, gt=1)
    divergent: Literal["cone", "parabola"] = "parabola"
    alpha_deg: float | None = None
    theta_n_deg: float | None = None
    theta_e_deg: float | None = None
    l_frac: float | None = None
    theta_conv_deg: float | None = Field(None, description="convergent half-angle. None = the frozen chamber's")
    r1_over_rt: float | None = None
    r2_over_rt: float | None = None
    r_cu_over_rt: float | None = None
    contour_file: str | None = Field(None, description="CSV (x, r) or DXF of the divergent part from its throat. Its throat "
                                     "radius must equal the new throat radius")
    contour_unit: Literal["m", "mm"] = "mm"
    label: str = ""

    @model_validator(mode="after")
    def _s(self):
        if self.contour_file is None:
            if self.eps is None:
                raise ValueError("swap needs eps, or a contour_file")
            if self.divergent == "cone" and self.alpha_deg is None:
                raise ValueError("cone swap needs alpha_deg")
            if self.divergent == "parabola" and None in (self.theta_n_deg, self.theta_e_deg, self.l_frac):
                raise ValueError("parabola swap needs theta_n_deg, theta_e_deg, l_frac")
        return self


# --- operating point ----------------------------------------------------------------------------------------------------

@dataclass
class OpPoint:
    """What the frozen engine delivers to the nozzle."""
    pc: float
    of: float
    mdot: float
    eta: float
    fuel_T: float
    dfh: str
    frozen: bool
    prop: dict
    A_t: float
    r_t: float
    x_tw: np.ndarray | None = None      # existing-wall hot-wall temperature table (regen march), x m
    T_wg: np.ndarray | None = None
    q: np.ndarray | None = None
    gas_cfg: object = None
    r_curv: float = 0.0
    cooling_note: str = ""
    expansion: dict = field(default_factory=dict)      # finite_area_cr and freeze_eps of the engine (nozzle/performance.py, expansion_of)

    def pc_over_pe(self, eps, pc=None):
        return perf_mod.pc_over_pe(pc or self.pc, self.of, eps, self.dfh, self.frozen, self.prop, **self.expansion, fuel_T=self.fuel_T)

    @classmethod
    def from_prediction(cls, hw, pred):
        if not pred.ok:
            raise ValueError(f"the engine does not solve at this point: {pred.infeasible}")
        P = pred.performance
        cfg = pred.result.config
        o = cfg.operating
        st = pred.stations or {}
        x = np.asarray(st.get("x", []), float)
        order = np.argsort(x) if len(x) else x
        return cls(pc=P["pc"], of=P["of"], mdot=P["mdot_total"], eta=P["eta_cstar"], fuel_T=o.fuel_T, dfh=o.ipa_dfh_source,
                   frozen=o.frozen, prop=dict(o.prop), A_t=P["A_t_m2"], r_t=hw.r_t,
                   x_tw=x[order] if len(x) else None, T_wg=np.asarray(st["T_wg"], float)[order] if len(x) else None,
                   q=np.asarray(st["q"], float)[order] if len(x) else None, gas_cfg=cfg, r_curv=0.0, expansion=perf_mod.expansion_of(cfg))

    @classmethod
    def from_values(cls, hw, pc, of, eta, fuel_T=293.15):
        """Without an engine solve (hand checks, sweeps): mdot = pc A_t / (eta c*)."""
        from bsep_sim.thermochem import cea
        o = hw.config.operating
        e = hw.config.chamber.eps
        ex = perf_mod.expansion_of(hw.config)
        prop = {**o.prop, "fuel": o.fuel_spec(fuel_T)}
        c = cea.performance(pc, of, e, o.ipa_dfh_source, frozen=o.frozen, fuel_T=fuel_T, **ex, **prop)
        At = hw.throat_area
        return cls(pc=pc, of=of, mdot=pc * At / (eta * c.cstar), eta=eta, fuel_T=fuel_T, dfh=o.ipa_dfh_source,
                   frozen=o.frozen, prop=prop, A_t=At, r_t=hw.r_t, gas_cfg=hw.config, expansion=ex)


# --- 1-D gas relations at the operating point ---------------------------------------------------------------------------

class Gas:
    """CEA values and the equivalent constant-gamma expansion of the existing and the new exit, for one (Pc, O/F)."""

    def __init__(self, op: OpPoint, eps_ref: float):
        from bsep_sim.thermochem import cea
        self.op = op
        self._cea = cea
        self.ref = cea.performance(op.pc, op.of, eps_ref, op.dfh, frozen=op.frozen, fuel_T=op.fuel_T, **op.expansion, **op.prop)
        self.cstar = op.eta * self.ref.cstar
        self.tc = self.ref.tc
        self.gamma_ch = self.ref.gamma_chamber
        self._cache = {}

    def at(self, eps):
        k = round(float(eps), 9)
        if k not in self._cache:
            op = self.op
            p = self._cea.performance(op.pc, op.of, eps, op.dfh, frozen=op.frozen, fuel_T=op.fuel_T, **op.expansion, **op.prop)
            r = op.pc_over_pe(eps)
            self._cache[k] = (p, op.pc / r, sep.gamma_equivalent(r, eps))
        return self._cache[k]

    def pe(self, eps):
        return self.at(eps)[1]

    def gamma_eq(self, eps):
        return self.at(eps)[2]

    def cf_vac(self, eps):
        return self.at(eps)[0].cf_vac


def eps_from_pe(op: OpPoint, pe: float, eps_lo: float = 1.5, eps_hi: float = 600.0) -> float:
    """Area ratio whose CEA exit pressure at the operating point is pe: brentq on p_c/p_e (RocketCEA)."""
    target = op.pc / pe
    f = lambda e: op.pc_over_pe(e) - target
    if f(eps_lo) * f(eps_hi) > 0:
        raise ValueError(f"no area ratio between {eps_lo:g} and {eps_hi:g} gives an exit pressure of {pe / 1e5:.4g} bar "
                         f"at Pc {op.pc / 1e5:g} bar")
    return brentq(f, eps_lo, eps_hi, xtol=1e-10)


def prandtl_meyer(m, g):
    """nu(M), rad. Textbook isentropic-expansion relation (no page held; checked against the Euler solver)."""
    a = math.sqrt((g + 1.0) / (g - 1.0))
    return a * math.atan(math.sqrt((g - 1.0) / (g + 1.0) * (m * m - 1.0))) - math.atan(math.sqrt(m * m - 1.0))


def mach_from_nu(nu, g, hi=60.0):
    return brentq(lambda m: prandtl_meyer(m, g) - nu, 1.0 + 1e-12, hi, xtol=1e-13)


def turning_pressure_ratio(m1, g, dtheta):
    """p2/p1 for the wall turning by dtheta (rad, + away from the axis = expansion, - toward it = compression) from a wall
    Mach number m1, isentropic simple wave. Valid for weak turning; a real concave turn above a few degrees steepens to
    a shock (not modelled: flagged by the caller)."""
    nu2 = prandtl_meyer(m1, g) + dtheta
    if nu2 <= 0:
        return float("nan")
    m2 = mach_from_nu(nu2, g)
    f = lambda m: (1.0 + 0.5 * (g - 1.0) * m * m) ** (-g / (g - 1.0))
    return f(m2) / f(m1)


# --- geometry -----------------------------------------------------------------------------------------------------------

def exit_angle(contour, n=1) -> float:
    """Wall angle (rad) at the exit from the last n points."""
    return math.atan2(contour.r[-1] - contour.r[-1 - n], contour.x[-1] - contour.x[-1 - n])


def _slope_at(contour, x, h=None):
    h = h or 0.01 * (contour.x[-1] - contour.x[0])
    r1, r0 = float(contour.radius(min(x + h, contour.x[-1]))), float(contour.radius(max(x - h, contour.x[0])))
    return (r1 - r0) / (min(x + h, contour.x[-1]) - max(x - h, contour.x[0]))


def _joined(contour, xs, rs, name, x_exit=None):
    """Contour with the points (xs, rs) appended after its exit."""
    xs, rs = np.asarray(xs, float), np.asarray(rs, float)
    keep = xs > contour.x[-1] + 1e-12
    x = np.concatenate([contour.x, xs[keep]])
    r = np.concatenate([contour.r, rs[keep]])
    segs = tuple(contour.segments) + ((name, float(contour.x[-1]), float(x[-1])),)
    return ct.Contour(x=x, r=r, r_t=contour.r_t, x_injector=contour.x_injector, x_exit=float(x[-1]), segments=segs)


@dataclass
class Geometry:
    contour: object
    joint_x: float
    theta_joint: float          # existing wall angle at the exit, rad
    theta_start: float          # new wall angle just after the joint, rad
    theta_end: float            # new wall angle at the new exit, rad
    eps_old: float
    eps_new: float
    length: float
    shape: str
    flags: list = field(default_factory=list)
    info: dict = field(default_factory=dict)

    @property
    def mismatch_deg(self):
        return math.degrees(self.theta_start - self.theta_joint)


def _bezier(p0, q, p2, t):
    t = np.asarray(t, float)
    return ((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * q[0] + t ** 2 * p2[0],
            (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * q[1] + t ** 2 * p2[1])


def _tangent_intersection(p0, m0, p2, m2):
    qx = (p2[1] - p0[1] + m0 * p0[0] - m2 * p2[0]) / (m0 - m2)
    return qx, p0[1] + m0 * (qx - p0[0])


def extend_geometry(contour, ch: NozzleChange, eps_target: float | None, n: int = 160) -> Geometry:
    """Extended contour for kind 'extend'. eps_target is the area ratio resolved from eps or pe (or None for length)."""
    xe, re_, rt = float(contour.x[-1]), float(contour.r[-1]), contour.r_t
    th_e = exit_angle(contour)
    eps_old = (re_ / rt) ** 2
    flags = []
    if th_e <= 0:
        raise ValueError("the existing wall does not diverge at its exit (wall angle <= 0): nothing to extend from")
    r_new = rt * math.sqrt(eps_target) if eps_target is not None else None
    if eps_target is not None and eps_target <= eps_old * (1 + 1e-9):
        raise ValueError(f"target area ratio {eps_target:.3f} does not exceed the existing {eps_old:.3f}: use a cut-back")
    info = {}
    if ch.shape == "conical":
        a = th_e if ch.alpha_deg is None else ch.alpha_deg * D2R
        if r_new is None:
            r_new = re_ + ch.length * math.tan(a)
        L = (r_new - re_) / math.tan(a)
        rs = np.linspace(re_, r_new, n)
        xs = xe + (rs - re_) / math.tan(a)
        c2 = _joined(contour, xs, rs, "extension: cone")
        return _finish_geo(c2, xe, th_e, a, a, eps_old, L, "conical", flags, info)
    if ch.shape == "parabola":
        seg = next((s for s in contour.segments if s[0] == "parabola"), None)
        x0 = ch.fit_from if ch.fit_from is not None else (seg[1] if seg else xe - 0.5 * (xe - 0.0))
        if not 0 < x0 < xe:
            raise ValueError("parabola continuation: fit_from must lie between the throat and the exit")
        p0 = (x0, float(contour.radius(x0)))
        m0, m2 = _slope_at(contour, x0, h=1e-4 * xe if seg and x0 == seg[1] else None), math.tan(th_e)
        if seg and x0 == seg[1]:
            m0 = math.tan(_slope_start_parabola(contour, seg))
        if m0 - m2 < 1e-6:
            raise ValueError("the existing wall is straight from the fit point: a continued parabola is a cone (use shape conical)")
        qx, qy = _tangent_intersection(p0, m0, (xe, re_), m2)
        if not x0 < qx < xe:
            raise ValueError("the existing wall is not a parabola with these end slopes (tangents do not meet between the ends)")
        t = np.linspace(1.0, 1.0 + 40.0, 40001)
        px, py = _bezier(p0, (qx, qy), (xe, re_), t)
        dx = np.gradient(px, t)
        dy = np.gradient(py, t)
        good = (dx > 0) & (dy > 1e-9)
        stop = int(np.argmin(good)) if not good.all() else len(t) - 1
        px, py = px[:stop], py[:stop]
        if len(px) < 5:
            raise ValueError("the existing parabola already has zero slope at its exit: it cannot be continued")
        r_max = float(py[-1])
        info.update(eps_max_reachable=(r_max / rt) ** 2, length_to_max=float(px[-1] - xe),
                    parabola_fit_from_m=x0, tangent_start_deg=math.degrees(math.atan(m0)))
        if r_new is None:
            if ch.length > px[-1] - xe:
                raise ValueError(f"a continued parabola reaches zero slope after {1e3 * (px[-1] - xe):.1f} mm "
                                 f"(eps {(r_max / rt) ** 2:.2f}); length {1e3 * ch.length:.1f} mm is beyond it")
            r_new = float(np.interp(xe + ch.length, px, py))
        if r_new >= r_max:
            raise ValueError(f"a continued parabola cannot reach area ratio {(r_new / rt) ** 2:.2f}: its slope falls to zero at "
                             f"eps {(r_max / rt) ** 2:.2f} after {1e3 * (px[-1] - xe):.1f} mm. Use a conical or a bell extension")
        rs = np.linspace(re_, r_new, n)
        xs = np.interp(rs, py, px)
        sl = np.gradient(rs, xs)
        c2 = _joined(contour, xs, rs, "extension: parabola continued")
        th_end = math.atan(float(sl[-1]))
        L = float(xs[-1] - xe)
        flags.append(f"continued parabola: wall angle falls from {math.degrees(th_e):.2f} to {math.degrees(th_end):.2f} deg over "
                     f"{1e3 * L:.0f} mm. The highest area ratio this wall can reach is {(r_max / rt) ** 2:.1f} "
                     f"(slope zero after {1e3 * (px[-1] - xe):.0f} mm)")
        return _finish_geo(c2, xe, th_e, math.atan(float(sl[0])), th_end, eps_old, L, "parabola", flags, info)
    # bell
    th2 = ch.theta_e_deg * D2R
    if th2 >= th_e:
        raise ValueError(f"bell extension: the new exit angle {ch.theta_e_deg:.2f} deg must be below the joint angle "
                         f"{math.degrees(th_e):.2f} deg (use conical for a straight wall)")
    if r_new is None:
        raise ValueError("bell extension needs eps or pe (the length alone does not fix the exit radius)")
    dr = r_new - re_
    m1, m2 = math.tan(th_e), math.tan(th2)
    Lmin, Lmax = dr / m1, dr / m2
    L = ch.length if ch.length is not None else Lmin + ch.length_fraction * (Lmax - Lmin)
    if not Lmin < L < Lmax:
        raise ValueError(f"bell extension: for this area ratio and angles the length must lie between {1e3 * Lmin:.1f} mm "
                         f"(tangent cone) and {1e3 * Lmax:.1f} mm (cone at the new exit angle); got {1e3 * L:.1f} mm")
    p2 = (xe + L, r_new)
    qx, qy = _tangent_intersection((xe, re_), m1, p2, m2)
    t = np.linspace(0.0, 1.0, n)
    xs, rs = _bezier((xe, re_), (qx, qy), p2, t)
    c2 = _joined(contour, xs, rs, "extension: bell")
    return _finish_geo(c2, xe, th_e, th_e, th2, eps_old, L, "bell", flags, info)


def _slope_start_parabola(contour, seg):
    """Wall angle at the start N of the existing parabola from the points just after it (one-sided)."""
    x = contour.x
    i = int(np.searchsorted(x, seg[1]))
    j = min(i + 3, len(x) - 1)
    return math.atan2(contour.r[j] - contour.r[i], x[j] - x[i])


def _finish_geo(c2, xe, th_e, th_s, th_end, eps_old, L, shape, flags, info) -> Geometry:
    eps_new = (c2.r[-1] / c2.r_t) ** 2
    g = Geometry(c2, xe, th_e, th_s, th_end, eps_old, eps_new, L, shape, list(flags), dict(info))
    d = math.degrees(th_s - th_e)
    if abs(d) > 0.5:
        g.flags.append(f"SLOPE MISMATCH at the joint: the new wall starts at {math.degrees(th_s):.2f} deg against the existing "
                       f"exit angle {math.degrees(th_e):.2f} deg ({d:+.1f} deg)")
    g.info["added_eps_per_100mm"] = float((eps_new - eps_old) / (1e3 * L) * 100.0) if L > 0 else None
    return g


def cut_geometry(contour, ch: NozzleChange, eps_target: float | None) -> Geometry:
    """Existing wall cut back at an area ratio (or divergent length from the throat). The new wall keeps its slope."""
    x, r, rt = contour.x, contour.r, contour.r_t
    eps_old = (r[-1] / rt) ** 2
    thr = x > 0
    if ch.length is not None:
        if not 0 < ch.length < x[-1]:
            raise ValueError(f"cut length must lie between 0 and the divergent length {1e3 * x[-1]:.1f} mm")
        xc = ch.length
    else:
        if not 1.0 < eps_target < eps_old * (1 - 1e-9):
            raise ValueError(f"cut-back target area ratio must lie between 1 and the existing {eps_old:.3f}")
        rc = rt * math.sqrt(eps_target)
        xs, rs = x[thr], r[thr]
        if np.any(np.diff(rs) < 0):
            raise ValueError("the divergent wall is not monotone: cannot cut at an area ratio")
        xc = float(np.interp(rc, rs, xs))
    rc = float(contour.radius(xc))
    if rc <= rt * 1.0001:
        raise ValueError("the cut plane is at the throat")
    m = x < xc
    xs = np.append(x[m], xc)
    rs = np.append(r[m], rc)
    segs = tuple(s for s in contour.segments if s[1] < xc)
    segs = tuple((s[0], s[1], min(s[2], xc)) for s in segs)
    c2 = ct.Contour(x=xs, r=rs, r_t=rt, x_injector=contour.x_injector, x_exit=xc, segments=segs)
    th_old, th_new = exit_angle(contour), exit_angle(c2)
    g = Geometry(c2, xc, th_old, th_new, th_new, eps_old, (rc / rt) ** 2, x[-1] - xc, "cut", [], {})
    g.flags.append(f"CUT-BACK: the wall is cut where it is still {math.degrees(th_new):.2f} deg (exit angle was "
                   f"{math.degrees(th_old):.2f} deg): the exit is no longer the end of the designed bell and the divergence "
                   "loss rises. The regen jacket is cut with it (coolant inlet manifold moves to the new exit)")
    return g


# --- lambda -------------------------------------------------------------------------------------------------------------

def lambda_for(lam_base: float, th_base: float, th_new: float) -> tuple[float, str]:
    """lam_new = lam_base + (cos th_new - cos th_base)/2 : the exit-wall-angle form of SP-125 Eq 4-8 (printed p90), taken as
    a difference from the repo's node for the existing nozzle. An estimate; the Euler solver is the resolved check."""
    lam = min(lam_base + 0.5 * (math.cos(th_new) - math.cos(th_base)), 1.0)
    return lam, (f"lambda {lam:.4f} = {lam_base:.4f} + [cos({math.degrees(th_new):.2f} deg) - cos({math.degrees(th_base):.2f} "
                 "deg)]/2: SP-125 Eq 4-8 (p90) applied to the change of exit wall angle. ESTIMATE (no measurement)")


# --- thermal: gas side on the extension ----------------------------------------------------------------------------------

class ExtGas:
    """Bartz 1957 gas side (the engine's own constant, gas-side scale and ratio table) on the new contour, driven by the
    adiabatic wall temperature of the source balance (Gross CR-160874 p15): q = h (T_aw - T_w), h from Bartz Eq 7 evaluated at
    T_w. The silica deposit and gas radiation of the engine basis are not applied on the extension (conservative)."""

    def __init__(self, hw, op: OpPoint, contour, gas: Gas):
        from bsep_sim.engine import analysis as an
        from bsep_sim.heat import regen
        from bsep_sim.thermochem import cea
        cfg = op.gas_cfg or hw.config
        self.contour, self.gamma = contour, gas.gamma_ch
        self.t0 = gas.tc * op.eta ** 2
        tr = cea.chamber_transport(op.pc, op.of, hw.config.chamber.eps, op.dfh, frozen=True, fuel_T=op.fuel_T, **op.prop)
        self.pr = tr.pr
        C = bartz.C_BARTZ_1965 if cfg.gas_side_constant == "bartz_1965" else bartz.C_BARTZ_1957
        ratio = None
        self.flags = []
        if cfg.gas_side is not None:
            C *= cfg.gas_side.scale
            if cfg.gas_side.ratio_table:
                label, *ratio = an.gas_side_ratio(cfg.gas_side.ratio_table)
                if cfg.gas_side.ratio_smooth:
                    ratio[1] = an.smooth_points(*ratio)
                xr_end = float(ratio[0][-1])
                self.flags.append(f"gas side on the extension: ratio table '{label}' ends at x/r_t {xr_end:.1f}. Its end value is "
                                  "held beyond (UNVALIDATED extrapolation)")
        self.bg = regen.BartzGas(contour, self.t0, gas.gamma_ch, tr.cp, tr.mu, tr.pr, op.mdot,
                                 r_curv=hw.config.chamber.r1_over_rt * contour.r_t, C=C, ratio=ratio)
        self.tr = tr

    def mach(self, x):
        return self.bg.mach(x)

    def taw(self, x):
        m, _ = self.bg.mach(x)
        return bartz.t_adiabatic_wall(self.t0, m, self.gamma, self.pr)

    def h(self, x, tw):
        q, _ = self.bg.q(x, tw)
        return q / (self.t0 - tw)

    def q_aw(self, x, tw):
        return self.h(x, tw) * (self.taw(x) - tw)


def radiation_wall_temperature(h_fn, t_aw, emissivity, f_i=0.0, t_sink=0.0, bracket=(150.0, None)):
    """Wall temperature T that solves h(T) (T_aw - T) = sigma eps (1 + f_i) (T^4 - T_sink^4)  (Gross CR-160874 p15, Hart
    CR-167714 p108). h_fn(T) may depend on T. emissivity: a number or a function of T."""
    hi = t_aw - 1e-6
    eps = emissivity if callable(emissivity) else lambda T: emissivity
    f = lambda T: h_fn(T) * (t_aw - T) - SIGMA_SB * eps(T) * (1.0 + f_i) * (T ** 4 - t_sink ** 4)
    lo = max(bracket[0], t_sink + 1.0)
    if f(lo) < 0:
        return lo
    return brentq(f, lo, hi, xtol=1e-6)


def heat_sink_history(h_fn, t_aw, thickness, rho, cp_fn, T0, t_end, emissivity=None, f_i=0.0, t_sink=0.0, n=400):
    """Lumped thin wall: rho cp(T) delta dT/dt = h(T)(T_aw - T) - sigma eps (1 + f_i)(T^4 - T_sink^4) (radiation only when an
    emissivity is given). Returns (t, T). Valid while the wall is thermally thin (Biot small): not checked, flagged."""
    from scipy.integrate import solve_ivp

    def rhs(t, y):
        T = y[0]
        qrad = 0.0 if emissivity is None else SIGMA_SB * emissivity * (1.0 + f_i) * (T ** 4 - t_sink ** 4)
        return [(h_fn(T) * (t_aw - T) - qrad) / (rho * cp_fn(T) * thickness)]

    ts = np.linspace(0.0, t_end, n)
    s = solve_ivp(rhs, (0.0, t_end), [T0], t_eval=ts, rtol=1e-8, atol=1e-6, method="LSODA")
    return s.t, s.y[0]


def wall_area(contour, x0, x1):
    """Lateral (wetted) area of the surface of revolution between x0 and x1: integral 2 pi r ds."""
    m = (contour.x >= x0 - 1e-12) & (contour.x <= x1 + 1e-12)
    x, r = contour.x[m], contour.r[m]
    ds = np.hypot(np.diff(x), np.diff(r))
    return float(np.sum(math.pi * (r[1:] + r[:-1]) * ds))


# --- the nozzle performance model ---------------------------------------------------------------------------------------

class NozzleModel:
    """Thrust and Isp of one contour at one (Pc, O/F), as a function of ambient pressure. Vacuum parts (lambda, boundary
    layer, kinetics) are computed once; separation is checked at each ambient pressure."""

    def __init__(self, contour, op: OpPoint, lam: float, *, losses: bool = True, tw_over_t0=None, gas: Gas | None = None,
                 eps_ref: float | None = None, label: str = "nozzle", lam_note: str = ""):
        self.contour, self.op, self.lam, self.label, self.lam_note = contour, op, lam, label, lam_note
        self.eps = float((contour.r[-1] / contour.r_t) ** 2)
        self.gas = gas or Gas(op, eps_ref or self.eps)
        self.cstar = self.gas.cstar
        p, self.pe, self.gamma = self.gas.at(self.eps)
        self.cf_vac_ideal = p.cf_vac
        self.cf_mom_vac = lam * (p.cf_vac - self.pe * self.eps / op.pc)
        self.d_cf_bl = self.d_cf_kin = 0.0
        self.eta_kin = None
        self.notes = []
        if losses and tw_over_t0 is not None:
            self._losses(tw_over_t0)

    def _losses(self, tw):
        from bsep_sim.nozzle import kinetics, losses
        op, g = self.op, self.gas
        try:
            tr = g._cea.chamber_transport(op.pc, op.of, self.eps, op.dfh, frozen=True, fuel_T=op.fuel_T, **op.prop)
            bl = losses.boundary_layer(self.contour, op.mdot, tr.mu, self.gamma, tw)
            d = losses.bl_thrust_coefficient_loss(self.contour, bl, op.pc, op.of, self.gamma, op.dfh, op.frozen, op.prop, op.fuel_T)
            self.d_cf_bl = d["dcf_vac"]
            self.notes.append(f"boundary layer {d['dcf_vac'] / d['cf_vac_inv']:.2%} of vacuum CF (Bartz 1955 / Powell A-1)")
        except (ValueError, RuntimeError) as e:
            self.notes.append(f"boundary-layer loss not evaluated: {e}")
        try:
            k = kinetics.kinetic_efficiency(self.contour, op.pc, op.of, op.dfh, op.fuel_T, op.prop)
            self.eta_kin = k.eta
            self.d_cf_kin = (1.0 - k.eta) * self.cf_mom_vac
            self.notes.append(f"kinetics eta {k.eta:.4f} (GRI-Mech 3.0 subset, UNVALIDATED)")
        except (ValueError, RuntimeError, KeyError) as e:
            self.notes.append(f"kinetic loss not evaluated: {e}")

    def full_flow_cf(self, p_amb):
        return (self.cf_mom_vac + (self.pe - p_amb) * self.eps / self.op.pc) - self.d_cf_kin - self.d_cf_bl

    def separation(self, p_amb, criterion="schmucker", wall_pressure=None):
        op = self.op
        if p_amb <= 0 or self.pe >= p_amb or op.pc <= p_amb:
            return None            # exit wall pressure above ambient: cannot separate
        try:
            return sep.separation_location(self.contour, op.pc, p_amb, self.gamma, criterion, wall_pressure=wall_pressure)
        except ValueError:
            return None

    def at(self, p_amb):
        op = self.op
        s = self.separation(p_amb)
        out = dict(p_amb=p_amb, pe=self.pe, pe_over_pa=(self.pe / p_amb) if p_amb > 0 else math.inf, separated=False,
                   eps_sep=None, x_sep=None, psep_over_pa=None, pe_over_psep=None)
        if s is not None:
            out.update(separated=bool(s.separated), eps_sep=s.eps_sep if s.separated else None, x_sep=s.x_sep,
                       psep_over_pa=s.psep_over_pa, pe_over_psep=s.pe_over_pa_full / s.psep_over_pa)
        if s is not None and s.separated:
            pi, pe_i, _ = self.gas.at(s.eps_sep)
            cf_i = pi.cf_vac
            cf_ideal, case, _ = perf_mod.kalt_badal_thrust_coefficient(op.pc, p_amb, s.psep_over_pa * p_amb, s.eps_sep, self.eps, cf_i)
            # the decrement of the full-flow nozzle (divergence, boundary layer, kinetics), scaled by the momentum thrust of the attached
            # part so that the thrust is continuous at the onset of separation (scale 1) and the loss shrinks as the separation point moves in
            mom_i = cf_i - pe_i * s.eps_sep / op.pc
            mom_e = self.cf_vac_ideal - self.pe * self.eps / op.pc
            delta = (1.0 - self.lam) * mom_e + self.d_cf_kin + self.d_cf_bl
            cf = cf_ideal - delta * min(max(mom_i / mom_e, 0.0), 1.0)
            out.update(cf=cf, loss_scale=min(max(mom_i / mom_e, 0.0), 1.0),
                       basis="Kalt-Badal separated thrust; the full-flow loss decrement scaled by the attached momentum thrust "
                             "(an assumption, for continuity at the onset); UNVALIDATED")
        else:
            cf = self.full_flow_cf(p_amb)
            out.update(cf=cf, basis="full flow: lambda, boundary layer and kinetics applied")
        out["thrust"] = op.mdot * self.cstar * cf
        out["isp"] = self.cstar * cf / G0
        return out

    def pc_over_pa_full_flow(self):
        """p_c/p_a above which this contour flows full by the Schmucker criterion (sideload.full_flow_pc_over_pa); None if
        the criterion's range has no crossing. The lowest chamber pressure that flows full is this times p_a."""
        from bsep_sim.nozzle import sideload
        try:
            return sideload.full_flow_pc_over_pa(self.contour, self.gamma)
        except ValueError:
            return None


# --- altitude -----------------------------------------------------------------------------------------------------------

DEFAULT_ALT = (0.0, 500.0, 1000.0, 2000.0, 3000.0, 5000.0, 7500.0, 10000.0, 15000.0, 20000.0, 30000.0, 50000.0, 80000.0)


def ambient_pressure(z):
    from bsep_sim.flight import atmosphere as atm
    return atm.pressure(float(z))


def altitude_table(models: dict, altitudes=DEFAULT_ALT):
    """{name: [dict(z, p_amb, thrust, isp, separated, ...) for each altitude] + a 'vacuum' row}."""
    out = {}
    for name, m in models.items():
        rows = []
        for z in altitudes:
            r = m.at(ambient_pressure(z))
            r["z"] = float(z)
            rows.append(r)
        v = m.at(1e-3)
        v.update(z=None, p_amb=0.0, separated=False)
        v["cf"] = m.full_flow_cf(0.0)
        v["thrust"] = m.op.mdot * m.cstar * v["cf"]
        v["isp"] = m.cstar * v["cf"] / G0
        rows.append(v)
        out[name] = rows
    return out


def crossover(base: NozzleModel, new: NozzleModel, z_hi: float = 85000.0):
    """Altitude (m) above which `new` gives more Isp than `base`; None if one is better everywhere (reported as such)."""
    d = lambda z: new.at(ambient_pressure(z))["isp"] - base.at(ambient_pressure(z))["isp"]
    zs = np.linspace(0.0, z_hi, 69)
    ds = [d(z) for z in zs]
    if ds[0] >= 0:
        return dict(z=None, note="the extension gives at least the existing nozzle's Isp from sea level up")
    for i in range(len(zs) - 1):
        if ds[i] < 0 <= ds[i + 1]:
            return dict(z=brentq(d, zs[i], zs[i + 1], xtol=1.0), note="")
    return dict(z=None, note=f"no crossover below {z_hi / 1e3:.0f} km")


def crossover_pa(base: NozzleModel, new: NozzleModel):
    """Ambient pressure (Pa) at which the two give the same thrust (equal mdot, so equal Isp)."""
    f = lambda lp: new.at(math.exp(lp))["thrust"] - base.at(math.exp(lp))["thrust"]
    lo, hi = math.log(50.0), math.log(1.2e5)
    if f(lo) * f(hi) > 0:
        return None
    return math.exp(brentq(f, lo, hi, xtol=1e-6))


# --- hardware variants --------------------------------------------------------------------------------------------------

def _freeze_cooling(cfg, con_old, r_t_new):
    """Cooling blocks with every channel dimension written as a table against the old contour's absolute axial position, so
    that a new contour (longer, shorter, other throat) leaves the as-built channels where they were: values are held beyond
    the old ends. x/r_t entries (points, split_outside) are re-expressed against the new throat radius."""
    from bsep_sim.engine.analysis import _Station3
    if cfg.cooling is None:
        return None
    out = []
    xs = np.linspace(float(con_old.x[0]), float(con_old.x[-1]), 80)
    scale = con_old.r_t / r_t_new
    for k in cfg.cooling:
        d = k.model_dump()
        for dim in ("width", "height", "wall"):
            st = _Station3(getattr(k, dim), con_old)
            v = [st(float(x)) for x in xs]
            d[dim] = dict(chamber=v[0], throat=st(0.0), exit=v[-1], points=[[float(x) / r_t_new, float(a)] for x, a in zip(xs, v)])
        if d.get("split_outside"):
            d["split_outside"] = [d["split_outside"][0] * scale, d["split_outside"][1] * scale]
        if d.get("helix_points"):
            d["helix_points"] = [[a * scale, b] for a, b in d["helix_points"]]
        out.append(d)
    return out


def config_with_contour(cfg, r_t_old: float, contour, *, lam: float | None):
    """EngineConfig with `contour` as an imported contour (area ratio, L*, throat from its table), the divergence efficiency
    `lam` given, and the cooling channels frozen against absolute position (see _freeze_cooling)."""
    from bsep_sim.engine.analysis import build_contour
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.hardware import _imported_chamber
    con_old = build_contour(cfg, r_t_old)
    xr = np.column_stack([contour.x, contour.r])
    ch = _imported_chamber(xr, cfg.chamber).model_dump()
    ch["lambda_div"] = lam
    d = cfg.model_dump()
    d["chamber"] = ch
    d["cooling"] = _freeze_cooling(cfg, con_old, float(contour.r_t))
    return EngineConfig.model_validate(d)


def hardware_with_contour(hw, contour, *, lam: float | None, note: str = ""):
    """The frozen hardware with another hot-wall contour (extension, cut-back, swap): same injector, same channels (as-built
    channel measurements are baked in), a replaced throat drops the measured throat diameter. Ready for predict_fire."""
    cfg = hw.as_built_config()[0]
    cfg2 = config_with_contour(cfg, hw.r_t, contour, lam=lam)
    rt_new = float(contour.r_t)
    new_throat = abs(rt_new - hw.r_t) > 1e-9 * hw.r_t
    ab = hw.as_built.model_copy(update=dict(channel_width=None, channel_height=None, wall_thickness=None, roughness_ra=None))
    if new_throat:
        ab = ab.model_copy(update=dict(throat_diameter=None, throat_source=""))
    return hw.model_copy(update=dict(config=cfg2, r_t=rt_new if new_throat else hw.r_t, as_built=ab,
                                     name=f"{hw.name} [{note}]" if note else hw.name,
                                     frozen_from=hw.frozen_from + (f". Nozzle: {note}" if note else "")))


def rao_angles(eps, l_frac):
    """(theta_n, theta_e) deg of the Rao parabola from SP-125 Fig 4-14 (geometry.bell_angles). ValueError outside eps 5-50 or Lf 60-100."""
    from bsep_sim.geometry.bell_angles import rao_chart
    return rao_chart(eps, l_frac)


def new_bell_contour(hw, eps, l_frac, angles=None):
    """A full new parabolic bell of area ratio eps on the frozen chamber and throat (same cylinder, convergent and throat arcs,
    angles from SP-125 Fig 4-14 unless given)."""
    from bsep_sim.engine.analysis import build_contour
    cfg = hw.config
    if cfg.chamber.contour_xr:
        raise ValueError("a new parametric bell needs a parametric chamber: this hardware has an imported contour")
    thn, the = angles or rao_angles(eps, l_frac)
    c2 = cfg.chamber.model_copy(update=dict(eps=eps, divergent="parabola", theta_n_deg=thn, theta_e_deg=the, l_frac=l_frac))
    return build_contour(cfg.model_copy(update=dict(chamber=c2)), hw.r_t), (thn, the)


def swap_contour(hw, sw: NozzleSwap):
    """New contour for a swap: parametric (frozen chamber parameters, new throat and/or divergent part) or from a file."""
    from bsep_sim.engine.analysis import build_contour
    from bsep_sim.engine.hardware import read_contour_file
    cfg = hw.config
    if sw.contour_file:
        xr = read_contour_file(sw.contour_file, sw.contour_unit)
        con = ct.Contour(x=xr[:, 0] - xr[int(np.argmin(xr[:, 1])), 0], r=xr[:, 1], r_t=float(xr[:, 1].min()),
                         x_injector=float(xr[0, 0] - xr[int(np.argmin(xr[:, 1])), 0]), x_exit=float(xr[-1, 0] - xr[int(np.argmin(xr[:, 1])), 0]),
                         segments=(("imported contour", float(xr[0, 0]), float(xr[-1, 0])),))
        old = build_contour(cfg, hw.r_t)
        if abs(con.r[0] - old.r[0]) > 0.01 * old.r[0]:
            raise ValueError(f"the new contour's chamber radius {1e3 * con.r[0]:.2f} mm differs from the frozen chamber's "
                             f"{1e3 * old.r[0]:.2f} mm: it is not for this chamber")
        return con
    if cfg.chamber.contour_xr:
        raise ValueError("a parametric swap needs a parametric chamber. For an imported hardware give contour_file")
    c = cfg.chamber
    rt = sw.r_t or hw.r_t
    old = build_contour(cfg, hw.r_t)
    cyl = next(sg for sg in old.segments if sg[0] == "cylinder")
    # frozen: the chamber radius, the cylinder length and the chamber-to-cone arc of the existing hardware (not L*, not the contraction
    # ratio or arc ratios of the old throat); the convergent section, throat arcs and divergent part are new
    geo = dict(r_t=rt, r_c=float(old.r[0]), theta_conv=math.radians(sw.theta_conv_deg if sw.theta_conv_deg is not None else c.theta_conv_deg),
               r_cu=c.r_cu_over_rt * hw.r_t if sw.r_cu_over_rt is None else sw.r_cu_over_rt * rt,
               r1=(sw.r1_over_rt if sw.r1_over_rt is not None else c.r1_over_rt) * rt,
               r2=(sw.r2_over_rt if sw.r2_over_rt is not None else c.r2_over_rt) * rt, eps=sw.eps, divergent=sw.divergent,
               alpha=None if sw.alpha_deg is None else math.radians(sw.alpha_deg),
               theta_n=None if sw.theta_n_deg is None else math.radians(sw.theta_n_deg),
               theta_e=None if sw.theta_e_deg is None else math.radians(sw.theta_e_deg), l_frac=sw.l_frac, n=300)
    return ct.build(l_cyl=float(cyl[2] - cyl[1]), **geo)


def swap_lambda(hw, sw: NozzleSwap, con, lam_base: float, th_base: float):
    """Divergence efficiency of a swapped nozzle: cone (1 + cos alpha)/2 (SP-125 Eq 4-8, p90); parabola at a Fig 4-12 node
    (Lf 85, 100 or 60); otherwise the exit-angle estimate against the existing nozzle."""
    th = exit_angle(con)
    if sw.contour_file is None and sw.divergent == "cone":
        return 0.5 * (1.0 + math.cos(sw.alpha_deg * D2R)), "cone: lambda = (1 + cos alpha)/2, SP-125 Eq 4-8 (p90)"
    if sw.contour_file is None:
        try:
            lam = perf_mod.divergence_efficiency_sp125(sw.l_frac, sw.eps)
            return lam, f"parabola Lf {100 * sw.l_frac:.0f} %: SP-125 Fig 4-12 node (+-0.0015 digitising, {perf_mod.SP125_NOTE})"
        except ValueError:
            pass
    return lambda_for(lam_base, th_base, th)


# --- the evaluation -----------------------------------------------------------------------------------------------------

def _ext_stations(geo: Geometry, n=25):
    x0, x1 = geo.joint_x, float(geo.contour.x[-1])
    return np.linspace(x0, x1, n)


def _ext_cooling(hw, op, gas, extgas: ExtGas, geo: Geometry, ch: NozzleChange, flags: list) -> dict:
    """Wall temperature of the extension along its length for 'radiation' and 'heat_sink' (regen is taken from the engine march)."""
    mats = _materials()
    mat = mats[ch.material]
    xs = _ext_stations(geo)
    out = dict(mode=ch.cooling, x=xs.tolist(), eps=[float(geo.contour.area_ratio(x)) for x in xs],
               mach=[extgas.mach(float(x))[0] for x in xs], T_aw=[extgas.taw(float(x)) for x in xs])
    if ch.cooling == "radiation":
        held = mat["material"].props.get("emissivity") if ch.emissivity is None else None
        if ch.emissivity is None and held is None:
            raise ValueError(f"radiation cooling needs an emissivity: none is held for {ch.material}. Held reference values: "
                             + "; ".join(f"{k} = {v[0]} ({v[1]})" for k, v in EMISSIVITY_PRESETS.items())
                             + ". No value for oxidised IN718 is held.")
        eps = held.at if held is not None else ch.emissivity
        T, q = [], []
        for x in xs:
            x = float(x)
            Tw = radiation_wall_temperature(lambda T, x=x: extgas.h(x, T), extgas.taw(x), eps, ch.view_factor_fi, ch.T_sink)
            T.append(Tw)
            q.append(extgas.q_aw(x, Tw))
        out.update(T_w=T, q=q, T_w_max=max(T), q_max=max(q), emissivity=ch.emissivity if held is None else held.at(max(T)), f_i=ch.view_factor_fi, T_sink=ch.T_sink,
                   basis="h (T_aw - T_w) = sigma eps (1 + f_i)(T_w^4 - T_sink^4): Gross CR-160874 p15, Hart CR-167714 p108")
        flags.append("radiation-cooled wall: steady balance at each station, no axial conduction, no joint flange or cold-bolt "
                     "heat path, no gas radiation, no silica deposit (the wall temperature is a bound near the joint, where "
                     "conduction into the cooled nozzle would lower it)")
        if ch.T_sink == 0.0:
            flags.append("radiation sink at 0 K (deep space, as in the source balance): on a ground stand the sink is ambient and "
                         "natural convection helps. The 0 K balance is the higher-temperature one")
        if held is not None:
            flags.append(f"emissivity from the held table: {held.condition} ({held.source.replace("; ", ", ")})"
                         + ("" if len(held.T) == 1 or held.inside(max(T)) else ", end value used beyond the table"))
        elif ch.emissivity not in {v[0] for v in EMISSIVITY_PRESETS.values()}:
            flags.append(f"emissivity {ch.emissivity:g} is the caller's input"
                         + (". No emissivity of oxidised IN718 is held in the repo" if ch.material == "IN718" else ""))
        else:
            flags.append("emissivity is the source's 'typical' coating value (no measurement of this wall)")
    elif ch.cooling == "heat_sink":
        if ch.thickness is None or ch.burn is None:
            raise ValueError("heat-sink cooling needs thickness (m) and burn (s)")
        Tend, traces, q0 = [], {}, []
        tt = None
        for i, x in enumerate(xs):
            x = float(x)
            t, T = heat_sink_history(lambda T, x=x: extgas.h(x, T), extgas.taw(x), ch.thickness, mat["rho"], mat["cp"],
                                     ch.T_initial, ch.burn, ch.emissivity, ch.view_factor_fi, ch.T_sink, n=121)
            tt = t
            Tend.append(float(T[-1]))
            traces[i] = T.tolist()
            q0.append(extgas.q_aw(x, ch.T_initial))
        Th = np.array(traces[max(range(len(xs)), key=lambda i: traces[i][-1])])
        t_lim, t_caut = (None if T is None or Th[-1] < T else float(np.interp(T, Th, tt)) for T in (mat["T_limit"], mat["T_caution"]))
        out.update(T_w=Tend, T_w_max=max(Tend), q=q0, q_max=max(q0), t=tt.tolist(), T_history=traces,
                   thickness=ch.thickness, burn=ch.burn, T_initial=ch.T_initial, material=ch.material,
                   t_to_limit=t_lim, t_to_caution=t_caut, hottest_station=int(np.argmax(Tend)),
                   basis="lumped thin wall: rho cp delta dT/dt = h (T_aw - T) [- sigma eps (1 + f_i) T^4 when an emissivity is given]")
        flags.append("heat-sink wall: lumped capacity (thin wall, no through-thickness gradient, no axial conduction, no joint "
                     "heat path); the wall is uncooled, so it only survives a burn shorter than the time to its temperature limit")
        kp, Tm = mat["material"].prop("k"), max(Tend)
        Bi = max(extgas.h(float(x), Tend[i]) for i, x in enumerate(xs)) * ch.thickness / kp.at(Tm)
        out["biot_estimate"] = Bi
        flags.append(f"lumped-wall check: Bi = h delta / k = {Bi:.3f} with the held conductivity at {Tm:.0f} K"
                     + ("" if Bi <= 0.1 else ". Above 0.1: the gas-side face is hotter than this mean wall temperature"))
        cp = mat["material"].props.get("cp")
        if cp is not None and Tm > cp.span[1] + 1.0:
            flags.append(f"c_p of {ch.material} is held to {cp.span[1]:.0f} K. Its end value is used above")
    out["material"] = ch.material
    out["material_source"] = mat["source"]
    return out


def _regen_continuation(hw, op, pred, setting, geo, lam_n, lam_note, flags):
    """The frozen jacket continued over the extension: the engine march on the extended contour (same flows, same injector
    and channels; channel dimensions held at their old exit values beyond the old exit, the coolant entering at the new exit)."""
    from bsep_sim.engine.offdesign import FireSetting, predict_fire
    if hw.config.cooling is None:
        raise ValueError("regen cooling of the extension needs a cooling jacket in the hardware")
    S = setting if setting is not None else FireSetting(**pred.setting)
    hw2 = hardware_with_contour(hw, geo.contour, lam=lam_n, note="regen-cooled extension")
    p2 = predict_fire(hw2, S, fast=True, suggest_backpressure=False)
    if not p2.ok:
        flags.append(f"REGEN CONTINUATION DOES NOT SOLVE: {p2.infeasible}")
        return dict(mode="regen", solved=False, reason=p2.infeasible)
    st = p2.stations
    x = np.asarray(st["x"], float)
    o = np.argsort(x)
    xe = _ext_stations(geo)
    Tw = np.interp(xe, x[o], np.asarray(st["T_wg"])[o])
    q = np.interp(xe, x[o], np.asarray(st["q"])[o])
    base_c = pred.coolant if pred is not None else {}
    flags.append("regen-cooled extension: the jacket is continued over the new wall (a new section: coolant enters at the new exit, "
                 "channel dimensions held at their old exit values, as many channels as the old exit, so the lands widen with "
                 "the radius). The whole-jacket result below replaces the existing engine's")
    flags.extend(f for f in ([p2.feed["jacket_dp_note"]] if p2.feed.get("jacket_dp_note") else []) if f not in flags)
    return dict(mode="regen", solved=True, x=xe.tolist(), T_w=Tw.tolist(), q=q.tolist(), T_w_max=float(Tw.max()), q_max=float(q.max()),
                coolant_whole_jacket=p2.coolant, thermal_whole_jacket=p2.thermal, coolant_existing=base_c,
                dT_out_K=(p2.coolant["T_out"] - base_c.get("T_out", float("nan"))) if base_c else None,
                dp_jacket_bar_change=((p2.coolant["dp_total"] - base_c["dp_total"]) / 1e5) if base_c else None,
                limit_status=p2.status, basis="heat march (bsep_sim.heat.regen) on the extended contour. UNVALIDATED")


def _caution(material, T_w_max, t=None):
    """The sentence for a wall above the last held creep and fatigue data but under its strength limit, or None."""
    m = _materials()[material]
    if m["T_caution"] is None or not T_w_max > m["T_caution"]:
        return None
    return (f"CREEP AND FATIGUE NOT CHECKED: the wall reaches {T_w_max:.0f} K" + (f", above {m['T_caution']:.0f} K after {t:.2f} s" if t else "")
            + f". The creep, rupture and fatigue data held for {material} end at {m['T_caution']:.0f} K, so the life of a hotter wall is not known")


def _tw_over_t0(op, geo: Geometry, cool: dict | None, t0):
    """x -> T_w / T_0 for the boundary-layer integral: the engine march on the existing wall, the extension cooling model on the new one."""
    xj = geo.joint_x
    xt, Tt = (op.x_tw, op.T_wg) if op.x_tw is not None else (None, None)
    xe = np.asarray(cool["x"]) if cool else None
    Te = np.asarray(cool["T_w"]) if cool else None
    fallback = 0.3 * t0

    def f(x):
        if x <= xj or xe is None:
            if xt is None:
                return 0.3
            return float(np.interp(min(x, xj), xt, Tt)) / t0
        return float(np.interp(x, xe, Te)) / t0
    if xt is None and xe is None:
        return fallback / t0
    return f


def _p_wall_1d(eps, pc, gamma):
    return pc * sep.wall_pressure_ratio(max(eps, 1.0), gamma)


def _pressure_force(contour, x0, x1, pc, gamma, p_amb, n=400):
    """Axial force of the extension wall, integral (p_w - p_a) dA_proj from x0 to x1 with the 1-D wall pressure; dA_proj = 2 pi r dr."""
    xs = np.linspace(x0, x1, n)
    r = np.asarray(contour.radius(xs), float)
    eps = (r / contour.r_t) ** 2
    p = np.array([_p_wall_1d(e, pc, gamma) for e in eps]) - p_amb
    return float(np.trapezoid(p * 2.0 * math.pi * r, r))


@dataclass
class ExtensionResult:
    ok: bool
    change: dict
    operating: dict
    geometry: dict
    performance: dict
    altitude: dict
    sea_level: dict
    separation: dict
    side_load: dict
    throttle: list
    joint: dict
    cooling: dict
    mass: dict
    loads: dict
    structure: dict
    losses: dict
    new_nozzle: dict
    euler: dict | None
    flags: list
    provenance: dict
    models: dict = field(default_factory=dict, repr=False)

    def to_dict(self):
        from bsep_sim.engine.offdesign import _jsonable
        d = {k: getattr(self, k) for k in self.__dataclass_fields__ if k != "models"}
        return _jsonable(d)


def _yield_ok(hw, T, mat):
    """IN718 yield strength at T from the held tables (structures.allowables); None outside the data or for other materials."""
    if mat != "IN718":
        return None, "no strength data held for this material"
    from bsep_sim.structures import allowables as al
    cond = (hw.config.structures.tensile_condition if hw.config.structures else None) or "wrought_Haynes_plate"
    try:
        return float(al.yield_strength(T, cond)), f"IN718 yield, condition {cond} (bsep_sim.structures.allowables)"
    except (ValueError, KeyError) as e:
        return None, f"IN718 yield not held at {T:.0f} K for {cond}: {e}"


def evaluate_extension(hw, change: NozzleChange, setting=None, *, pred=None, op: OpPoint | None = None, losses: bool = True,
                       altitudes=DEFAULT_ALT, throttle_pc=None, p_amb: float = P_STD, euler: bool = False,
                       compare_new: bool = True, l_frac_new: float = 0.85, eta: float | None = None) -> ExtensionResult:
    """An extension or a cut-back on frozen hardware, at the operating point of `setting` (a FireSetting; Pc and O/F or any
    two of the usual) or of a given `pred` / `op`. See the module docstring for the models and what is not modelled."""
    from bsep_sim.engine.offdesign import predict_fire
    flags = []
    if op is None:
        if pred is None:
            if setting is None:
                raise ValueError("give a FireSetting, a prediction or an operating point")
            pred = predict_fire(hw, setting, fast=True, suggest_backpressure=False)
        op = OpPoint.from_prediction(hw, pred)
        p_amb = pred.setting.get("p_amb", p_amb) if isinstance(pred.setting, dict) else p_amb
    con = pred.result.contour if pred is not None else _base_contour(hw)
    eps_old = float((con.r[-1] / con.r_t) ** 2)
    gas = Gas(op, eps_old)
    eps_t = change.eps
    if change.pe is not None:
        eps_t = eps_from_pe(op, change.pe)
    geo = extend_geometry(con, change, eps_t) if change.kind == "extend" else cut_geometry(con, change, eps_t)
    th_base = exit_angle(con)
    lam_b = None
    if pred is not None:
        lam_b = pred.nozzle.get("lambda_div")
    if lam_b is None:
        lam_b = 0.5 * (1.0 + math.cos(th_base))
        flags.append(f"existing nozzle: no Fig 4-12 divergence value for this contour. Lambda = (1 + cos {math.degrees(th_base):.2f} deg)/2 "
                     "(SP-125 Eq 4-8, an estimate)")
    lam_n, lam_note = lambda_for(lam_b, th_base, geo.theta_end if change.kind == "extend" else geo.theta_end)
    extgas = ExtGas(hw, op, geo.contour, gas)
    flags += extgas.flags
    cool = None
    if change.kind == "extend":
        if change.cooling in ("radiation", "heat_sink"):
            cool = _ext_cooling(hw, op, gas, extgas, geo, change, flags)
        else:
            cool = _regen_continuation(hw, op, pred, setting, geo, lam_n, lam_note, flags)
        if cool.get("T_w_max") is not None:
            cool["caution"] = _caution(change.material, cool["T_w_max"], cool.get("t_to_caution"))
            flags += [cool["caution"]] if cool["caution"] else []
    t0 = extgas.t0
    tw_new = _tw_over_t0(op, geo, cool if cool and "T_w" in cool else None, t0)
    tw_old = _tw_over_t0(op, Geometry(con, float(con.x[-1]), 0, 0, 0, 0, 0, 0, "", [], {}), None, t0)
    base = NozzleModel(con, op, lam_b, losses=losses, tw_over_t0=tw_old, gas=gas, label="existing")
    new = NozzleModel(geo.contour, op, lam_n, losses=losses, tw_over_t0=tw_new, gas=gas, label="extended" if change.kind == "extend" else "cut-back")
    models = {"existing": base, new.label: new}
    nn = None
    if compare_new and change.kind == "extend":
        try:
            nn = _new_nozzle(hw, op, gas, geo.eps_new, l_frac_new, losses, tw_old, new)
            models["new nozzle (same area ratio)"] = nn["model"]
        except ValueError as e:
            nn = dict(note=f"not compared: {e}")
    alt = altitude_table(models, altitudes)
    sl_b, sl_n = base.at(p_amb), new.at(p_amb)
    co = crossover(base, new)
    co["p_amb_equal_thrust"] = crossover_pa(base, new)
    sea = dict(p_amb=p_amb, thrust_existing=sl_b["thrust"], thrust_new=sl_n["thrust"], isp_existing=sl_b["isp"], isp_new=sl_n["isp"],
               delta_thrust=sl_n["thrust"] - sl_b["thrust"], delta_isp=sl_n["isp"] - sl_b["isp"],
               penalty_pct=100.0 * (sl_n["thrust"] / sl_b["thrust"] - 1.0), crossover=co,
               separated_existing=sl_b["separated"], separated_new=sl_n["separated"],
               vacuum_gain_pct=100.0 * (alt["extended" if change.kind == "extend" else "cut-back"][-1]["thrust"] / alt["existing"][-1]["thrust"] - 1.0))
    sep_d = {}
    for nm, m in (("existing", base), (new.label, new)):
        r = m.at(p_amb)
        pf = m.pc_over_pa_full_flow()
        sep_d[nm] = dict(pe=m.pe, pe_over_pa=m.pe / p_amb, pe_over_psep=r.get("pe_over_psep"), separated=r["separated"], x_sep=r["x_sep"],
                         eps_sep=r["eps_sep"], psep_over_pa=r.get("psep_over_pa"), pc_over_pa_full_flow=pf,
                         pc_min_full_flow=None if pf is None else pf * p_amb, margin_ok=(r.get("pe_over_psep") or 9e9) >= hw.limits.separation_margin)
    sl_d = {nm: _side(m, p_amb) for nm, m in (("existing", base), (new.label, new))}
    thr = _throttle(hw, op, geo, base, new, throttle_pc, p_amb, lam_b, lam_n)
    joint = _joint(hw, op, gas, extgas, geo, cool, change, base, new, p_amb, sl_n, flags)
    mass, loads = _mass_loads(hw, op, geo, change, cool, joint, new, sl_d, p_amb, flags)
    struct = _structure(op, geo, change, cool, new, sl_d, p_amb) if change.kind == "extend" else {}
    lo = _loss_delta(base, new)
    eul = euler_check(hw, op, gas, geo, base, new, p_amb, nn_model=(nn or {}).get("model")) if euler else None
    flags += list(geo.flags)
    flags += _flow_flags(geo, op, gas, joint)
    flags.append(lam_note)
    flags += [f"{new.label}: {n}" for n in new.notes]
    if not losses:
        flags.append("boundary-layer and kinetics losses NOT evaluated (losses=False): divergence-corrected thrust only")
    flags.append("side loads: " + SCREEN_NOTE)
    flags.append("separation and side loads: Schmucker / Kalt-Badal / Schmucker Eq 20-21 on the 1-D wall pressure: UNVALIDATED for these "
                 "engines (docs/models/nozzle-separation.md); 1-D wall pressure is biased low against measured bell wall pressure")
    flags.append("SP-8120 sec 2.2.4 (printed p41): little if any sea-level testing is done with a nozzle extension fitted, because of "
                 "separation loads on the structure and because the steady wall temperature differs from space")
    if p_amb > 0.5 * P_STD and sl_n["separated"]:
        flags.append("SEA-LEVEL SEPARATION on the extended nozzle at this Pc: thrust is the Kalt-Badal estimate (UNVALIDATED) and a "
                     "side-load / shell-loading risk")
    prov = dict(hardware=hw.name, fingerprint=hw.fingerprint(), change=change.model_dump(mode="json"))
    return ExtensionResult(True, change.model_dump(mode="json"), _op_dict(op), _geo_dict(geo, con), _perf_table(models, p_amb), alt, sea,
                           sep_d, sl_d, thr, joint, cool or {}, mass, loads, struct, lo, nn_dict(nn), eul, flags, prov, models=dict(models, _geo=geo, _op=op, _gas=gas))


def nn_dict(nn):
    if nn is None:
        return {}
    return {k: v for k, v in nn.items() if k != "model"}


def _base_contour(hw):
    from bsep_sim.engine.analysis import build_contour
    return build_contour(hw.config, hw.r_t)


def _op_dict(op: OpPoint):
    return dict(pc=op.pc, of=op.of, mdot=op.mdot, eta_cstar=op.eta, fuel_T=op.fuel_T, A_t=op.A_t, r_t=op.r_t)


def _geo_dict(g: Geometry, con):
    return dict(shape=g.shape, joint_x=g.joint_x, eps_old=g.eps_old, eps_new=g.eps_new, added_length=g.length,
                length_total=float(g.contour.x[-1]), length_old=float(con.x[-1]), theta_joint_deg=math.degrees(g.theta_joint),
                theta_start_deg=math.degrees(g.theta_start), theta_end_deg=math.degrees(g.theta_end), mismatch_deg=g.mismatch_deg,
                r_exit_old=float(con.r[-1]), r_exit_new=float(g.contour.r[-1]), info=g.info,
                contour_xr=np.column_stack([g.contour.x, g.contour.r]).tolist())


def _perf_table(models, p_amb):
    out = {}
    for nm, m in models.items():
        r = m.at(p_amb)
        out[nm] = dict(eps=m.eps, pe=m.pe, lam=m.lam, cf_sea_level=r["cf"], thrust_sea_level=r["thrust"], isp_sea_level=r["isp"],
                       separated=r["separated"], thrust_vacuum=m.op.mdot * m.cstar * m.full_flow_cf(0.0), isp_vacuum=m.cstar * m.full_flow_cf(0.0) / G0,
                       d_cf_bl=m.d_cf_bl, d_cf_kin=m.d_cf_kin, eta_kin=m.eta_kin, basis=r["basis"])
    return out


def _loss_row(m):
    return dict(lam=m.lam, d_cf_bl=m.d_cf_bl, d_cf_kin=m.d_cf_kin, d_isp_bl=m.cstar * m.d_cf_bl / G0, d_isp_kin=m.cstar * m.d_cf_kin / G0,
                eta_kin=m.eta_kin)


def _loss_delta(a, b):
    ra, rb = _loss_row(a), _loss_row(b)
    # divergence loss in Isp (vacuum): (1 - lam) x momentum term
    dv = lambda m: m.cstar / G0 * (1.0 - m.lam) / m.lam * m.cf_mom_vac
    return dict(existing=ra, new=rb, d_divergence_isp_s=dv(b) - dv(a), d_bl_isp_s=rb["d_isp_bl"] - ra["d_isp_bl"],
                d_kinetics_isp_s=rb["d_isp_kin"] - ra["d_isp_kin"],
                note="positive = more loss in the extended nozzle (Isp seconds, vacuum basis); divergence loss = (1 - lam)/lam x momentum thrust")


def _side(m, p_amb):
    from bsep_sim.nozzle import sideload
    out = {}
    try:
        s = sideload.side_load_at(m.contour, m.op.pc, p_amb, m.gamma)
        out.update(steady_N=s.force, x_sep=s.x_sep, eps_sep=s.eps_sep, mach_sep=s.mach_sep, status=s.status)
    except ValueError as e:
        out.update(steady_N=None, steady_note=str(e))
    try:
        pk = sideload.peak_side_load(m.contour, p_amb, m.gamma, sideload.ramp(m.op.pc, p_amb))
        out.update(start_peak_N=pk.force, start_peak_pc_bar=pk.pc_over_pa * p_amb / 1e5, start_peak_x_sep=pk.x_sep,
                   start_peak_note="largest Eq (21) load over a Pc ramp from 2 p_a to the operating Pc; K_g = 1 (maximum); "
                                   "UNVALIDATED. " + sideload.SCREEN_NOTE)
    except ValueError as e:
        out.update(start_peak_N=None, start_peak_note=str(e))
    return out


def _throttle(hw, op, geo, base, new, pcs, p_amb, lam_b, lam_n):
    """Separation and side load of both nozzles as Pc is throttled (mdot follows Pc: same throat, same c* efficiency)."""
    from bsep_sim.nozzle import sideload
    if pcs is None:
        pcs = [op.pc * f for f in (1.0, 0.8, 0.6, 0.5, 0.4, 0.3, 0.2)]
    rows = []
    for pc in pcs:
        if pc <= p_amb * 1.05:
            continue
        OpPoint.from_values(hw, pc, op.of, op.eta, op.fuel_T)
        row = dict(pc_bar=pc / 1e5)
        for nm, m in (("existing", base), ("extended", new)):
            ratio = op.pc_over_pe(m.eps, pc)
            gamma, pe = sep.gamma_equivalent(ratio, m.eps), pc / ratio
            r = dict(pe_bar=pe / 1e5, pe_over_pa=pe / p_amb)
            try:
                s = sep.separation_location(m.contour, pc, p_amb, gamma, "schmucker")
                r.update(separated=bool(s.separated), pe_over_psep=s.pe_over_pa_full / s.psep_over_pa, eps_sep=s.eps_sep if s.separated else None)
                if s.separated:
                    try:
                        r["side_load_N"] = sideload.side_load_at(m.contour, pc, p_amb, gamma).force
                    except ValueError:
                        r["side_load_N"] = None
            except ValueError as e:
                r.update(separated=None, note=str(e))
            row[nm] = r
        rows.append(row)
    return rows


def _joint(hw, op, gas, extgas, geo, cool, change, base, new, p_amb, sl_n, flags):
    xj = geo.joint_x
    eps_j = geo.eps_old
    g_eq = base.gamma
    M, _ = extgas.mach(xj)
    p_j = _p_wall_1d(eps_j, op.pc, g_eq)
    Taw = extgas.taw(xj)
    Ts = gas.tc * op.eta ** 2 / (1.0 + 0.5 * (gas.gamma_ch - 1.0) * M * M)
    dth = geo.theta_start - geo.theta_joint
    step = turning_pressure_ratio(M, gas.gamma_ch, dth) if abs(dth) > 1e-6 else 1.0
    j = dict(x=xj, eps=eps_j, p_wall_1d=p_j, p_wall_over_pc=p_j / op.pc, mach_1d=M, T_static_gas=Ts, T_aw=Taw,
             turning_deg=math.degrees(dth), pressure_step_prediction=step,
             pressure_step_basis="Prandtl-Meyer isentropic turning through the wall-angle difference (textbook, checked against the Euler solver)")
    if op.x_tw is not None:
        j.update(T_wall_engine_side=float(np.interp(xj, op.x_tw, op.T_wg)), q_engine_side=float(np.interp(xj, op.x_tw, op.q)))
    if cool and "T_w" in cool:
        j.update(T_wall_extension=cool["T_w"][0], q_extension=cool["q"][0], T_wall_extension_max=cool["T_w_max"],
                 temperature_note="extension wall at the joint is the steady/transient value of the cooling model with no axial "
                                  "conduction. The engine-side wall is the regen march")
    j["p_wall_1d_extension_exit"] = _p_wall_1d(geo.eps_new, op.pc, g_eq)
    return j


def _mass_loads(hw, op, geo, change, cool, joint, new, sl_d, p_amb, flags):
    mats = _materials()
    mat = mats[change.material]
    xj, xe = geo.joint_x, float(geo.contour.x[-1])
    A = wall_area(geo.contour, xj, xe)
    mass = dict(wall_area_m2=A, thickness=change.thickness, material=change.material, density=mat["rho"], source=mat["source"],
                note="shell only: no flange, bolts, seal, stiffeners or coating")
    mass["mass_kg"] = None if change.thickness is None else mat["rho"] * change.thickness * A
    pc, g = op.pc, new.gamma
    r_j = float(geo.contour.radius(xj))
    F_vac = _pressure_force(geo.contour, xj, xe, pc, g, 0.0)
    out = dict(joint_radius=r_j, axial_force_vacuum=F_vac)
    s = new.separation(p_amb)
    x_end = xe
    if s is not None and s.separated:
        x_end = min(max(s.x_sep, xj), xe)
        out["separation_inside_extension"] = bool(s.x_sep > xj)
    out["axial_force_sea_level"] = _pressure_force(geo.contour, xj, x_end, pc, g, p_amb) if x_end > xj else 0.0
    out["axial_force_basis"] = ("integral of (p_w - p_a) dA_proj over the extension with the 1-D wall pressure, attached part only at sea "
                                "level. Positive is forward (the extension pushes on the engine, joint in compression) and negative is aft (the bolts pull "
                                "the extension along). It excludes the extension's own weight and inertia")
    p_in = joint["p_wall_1d"]                  # the existing exit's CEA pressure (exact at the joint); the profile beyond uses gamma_eq of the new exit
    out["pressure_at_joint_gauge_sea_level"] = p_in - p_amb
    if p_in < p_amb:
        flags.append(f"EXTERNAL PRESSURE on the joint shell at this ambient pressure: wall pressure {p_in / 1e5:.3f} bar is below ambient "
                     f"{p_amb / 1e5:.3f} bar (over-expanded exit), so the thin shell is in hoop compression"
                     + ("" if change.thickness is not None else ". Buckling is not assessed without a wall thickness"))
    if change.thickness is not None:
        out["hoop_stress"] = (p_in - p_amb) * r_j / change.thickness
        T = (cool or {}).get("T_w", [None])[0] if cool else None
        if T is not None:
            sy, note = _yield_ok(hw, T, change.material)
            out["hoop_yield_at_joint_wall_T"] = sy
            out["hoop_utilisation"] = None if sy is None else out["hoop_stress"] / sy
            out["yield_note"] = note
        out["hoop_basis"] = "thin shell sigma = (p_w - p_a) r / t at the joint. No flange stiffness, no thermal stress"
    ssl = sl_d.get("extended") or sl_d.get("cut-back") or {}
    if "x_sep" in ssl and ssl.get("steady_N") is not None and ssl["x_sep"] > xj:
        arm = ssl["x_sep"] - xj
        M_b = ssl["steady_N"] * arm
        out.update(side_load_N=ssl["steady_N"], bending_arm=arm, bending_moment=M_b)
        if change.thickness is not None:
            out["bending_stress"] = M_b / (math.pi * r_j ** 2 * change.thickness)
        out["bending_basis"] = "steady Eq (21) side load (K_g = 1) acting at the separation point on the extension, moment at the joint. Thin ring section pi r^2 t. UNVALIDATED"
    else:
        out["bending_note"] = "no side load inside the extension at this point (flows full, or separation upstream of the joint)"
    pk = ssl.get("start_peak_N")
    if pk and ssl.get("start_peak_x_sep") is not None and ssl["start_peak_x_sep"] > xj:
        arm = ssl["start_peak_x_sep"] - xj
        out.update(start_peak_moment=pk * arm)
        if change.thickness is not None:
            out["start_peak_bending_stress"] = pk * arm / (math.pi * r_j ** 2 * change.thickness)
    return mass, out


def _structure(op, geo, change, cool, new, sl_d, p_amb):
    """Wall strength, buckling and joint checks (extension_structure.assess) at the stations of the cooling model."""
    from bsep_sim.nozzle import extension_structure as es
    if change.thickness is None:
        return dict(status="unknown", checks=[], note="give a wall thickness to run the structural checks")
    if not cool or "T_w" not in cool:
        return dict(status="unknown", checks=[], note="no wall temperature: " + str((cool or {}).get("reason", "not solved")))
    xs = np.asarray(cool["x"], float)
    pw = np.array([_p_wall_1d(float(geo.contour.area_ratio(x)), op.pc, new.gamma) for x in xs])
    s, sl, gaps = new.separation(p_amb), sl_d.get("extended") or {}, {}
    if p_amb > 0:                       # a load that could not be worked out is a gap, never zero
        if s is None and new.pe < p_amb:
            gaps["ambient"] = "separation at this pressure is outside the range of the criterion"
        elif s is not None and s.separated and sl.get("steady_N") is None:
            gaps["ambient"] = "side load not worked out: " + str(sl.get("steady_note", "no reason held"))
        if sl.get("start_peak_N") is None:
            gaps["start-up"] = "side load not worked out: " + str(sl.get("start_peak_note", "no reason held"))
    held = _materials()[change.material]
    return es.assess(held["material"], change.structure, T_caution=held["T_caution"], contour=geo.contour, xs=xs, T_w=cool["T_w"], t=change.thickness,
                     p_wall=pw, p_amb=p_amb, x_sep=s.x_sep if s is not None and s.separated else None,
                     psep_over_pa=None if s is None else s.psep_over_pa, side_steady=sl.get("steady_N") or 0.0,
                     side_peak=sl.get("start_peak_N") or 0.0, x_side_peak=sl.get("start_peak_x_sep"), gaps=gaps)


def _flow_flags(geo, op, gas, joint):
    out = []
    d = geo.mismatch_deg
    th_e = math.degrees(geo.theta_joint)
    if geo.shape == "cut":
        return out
    if d < -0.5:
        out.append(f"RE-COMPRESSION RISK: the new wall turns {abs(d):.1f} deg toward the axis at the joint: compression waves. The "
                   f"isentropic estimate raises the wall pressure by x{joint['pressure_step_prediction']:.2f} at the joint and a real "
                   "concave turn steepens into a shock (not modelled) that thickens the boundary layer and can separate it")
    elif d > 0.5:
        out.append(f"CONVEX KINK at the joint: the wall turns {d:.1f} deg away from the axis. Expansion fan, wall pressure falls by "
                   f"x{joint['pressure_step_prediction']:.2f} at the joint (isentropic estimate): local over-expansion at the lip")
    if geo.theta_end < geo.theta_start - math.radians(0.5):
        out.append(f"the wall angle keeps falling along the extension ({math.degrees(geo.theta_start):.1f} to {math.degrees(geo.theta_end):.1f} deg): "
                   "continued turning toward the axis. The flow leaving an existing bell differs from the uniform flow a bell designed from the throat "
                   "expects, so the compression waves stay uncancelled by the upstream contour (SP-8120 sec 2.1.2.1.4, p19)")
    if th_e < 8.0:
        out.append(f"the existing exit angle is shallow ({th_e:.1f} deg): a tangent extension adds area slowly "
                   f"(about {geo.info.get('added_eps_per_100mm', float('nan')):.1f} area ratio per 100 mm here); a steeper cone adds area faster "
                   "but makes a convex kink, a bell that flattens further turns the flow back toward the axis")
    if geo.shape == "conical" and geo.eps_new > 15:
        out.append("SP-8120 sec 2.1.2.1.4 (p19): above area ratio 15 a straight-wall extension performs nearly the same as an optimised "
                   "contoured one")
    return out


def _new_nozzle(hw, op, gas, eps, l_frac, losses, tw_old, ext_model):
    con, (thn, the) = new_bell_contour(hw, eps, l_frac)
    lam = perf_mod.divergence_efficiency_sp125(l_frac, eps)
    m = NozzleModel(con, op, lam, losses=losses, tw_over_t0=tw_old, gas=gas, label="new nozzle")
    return dict(model=m, eps=eps, length=float(con.x[-1]), l_frac=l_frac, theta_n_deg=thn, theta_e_deg=the, lam=lam,
                length_vs_extended=float(con.x[-1] - ext_model.contour.x[-1]),
                note=f"a full new Rao parabola at Lf {100 * l_frac:.0f} % on the same chamber and throat; angles from SP-125 Fig 4-14 "
                     f"(digitised, +-0.7 deg); lambda {lam:.4f} the Fig 4-12 node ({perf_mod.SP125_NOTE}); the wall-temperature profile of the existing wall is "
                     "reused for its boundary layer (it has no jacket of its own here)")


# --- 2-D Euler check ----------------------------------------------------------------------------------------------------

def cf_vac_perfect(eps, gamma):
    """Vacuum thrust coefficient of calorically perfect, isentropic 1-D flow: Gamma sqrt(2 gamma/(gamma-1) [1 - (pe/pc)^((g-1)/g)])
    + eps pe/pc with Gamma^2 = gamma (2/(gamma+1))^((gamma+1)/(gamma-1)), from SP-125 Eqs (1-18) to (1-20), printed p7."""
    pr = sep.wall_pressure_ratio(eps, gamma)
    G = math.sqrt(gamma * (2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (gamma - 1.0)))
    return G * math.sqrt(2.0 * gamma / (gamma - 1.0) * (1.0 - pr ** ((gamma - 1.0) / gamma))) + eps * pr


def euler_check(hw, op, gas, geo, base, new, p_amb, quality="fast", d_joint=3e-3, nn_model=None):
    """Run bsep_sim.cfd.euler2d on the existing and the extended contour with the engine's own gas (as euler2d.from_engine: T0 = Tc
    eta^2, R from the CEA chamber molecular weight, gamma = cp/(cp - R) frozen) and compare thrust per unit mass flow and the wall
    pressure across the joint with this module's model. Inviscid, calorically perfect, no kinetics: it resolves the divergence
    loss and the 2-D wall pressure, nothing else."""
    from bsep_sim.cfd import euler2d as E
    R = 8314.462618 / gas.ref.mw_chamber
    from bsep_sim.thermochem import cea
    tr = cea.chamber_transport(op.pc, op.of, hw.config.chamber.eps, op.dfh, frozen=True, fuel_T=op.fuel_T, **op.prop)
    g = float(tr.cp / (tr.cp - R))
    kw = dict(p0=float(op.pc), T0=float(gas.tc * op.eta ** 2), gamma=g, R=float(R), p_amb=float(p_amb), quality=quality)
    f0 = E.solve(base.contour, **kw)
    f1 = E.solve(geo.contour, **kw)
    f2 = E.solve(nn_model.contour, **kw) if nn_model is not None else None
    s0, s1 = f0.summary, f1.summary
    i0, i1 = s0["thrust_vac"] / s0["mdot"], s1["thrust_vac"] / s1["mdot"]
    eps0, eps1 = base.eps, new.eps
    cf0, cf1 = cf_vac_perfect(eps0, g), cf_vac_perfect(eps1, g)
    lam_euler0 = (s0["thrust_vac"] / (op.pc * math.pi * base.contour.r_t ** 2 * s0["cd"])) / cf0
    lam_euler1 = (s1["thrust_vac"] / (op.pc * math.pi * base.contour.r_t ** 2 * s1["cd"])) / cf1
    xj = geo.joint_x

    def wall_ratio(f, x0, x1):
        w = f.wall
        return float(np.interp(x1, w["x"], w["p"]) / np.interp(x0, w["x"], w["p"]))
    d = min(d_joint, 0.4 * xj)
    p1 = lambda x: _p_wall_1d(float(geo.contour.area_ratio(x)), op.pc, g)
    one_d = p1(xj + d) / p1(xj - d)
    pm = turning_pressure_ratio(float(np.interp(xj, f1.wall["x"], f1.wall["mach"])), g, geo.theta_start - geo.theta_joint) \
        if abs(geo.theta_start - geo.theta_joint) > 1e-6 else 1.0
    w = f1.wall
    m = (w["x"] > xj - 5 * d) & (w["x"] < xj + 5 * d)
    ratio_pm_1d = one_d * pm
    out = dict(
        gas=dict(gamma=g, R=R, T0=kw["T0"], p0=kw["p0"], note="calorically perfect gas, frozen chamber gamma (the CEA real gas of the model is unused)"),
        solver=dict(existing_converged=s0["converged"], extended_converged=s1["converged"], seconds=s0["seconds"] + s1["seconds"],
                    flags=list(f0.flags) + list(f1.flags), quality=quality),
        isp_vac_euler=dict(existing=i0 / G0, extended=i1 / G0, gain_pct=100.0 * (i1 / i0 - 1.0)),
        isp_vac_1d_perfect_x_lambda=dict(gain_pct=100.0 * (new.lam * cf1 / (base.lam * cf0) - 1.0), lam_existing=base.lam, lam_extended=new.lam),
        isp_vac_1d_perfect_ideal=dict(gain_pct=100.0 * (cf1 / cf0 - 1.0)),
        isp_vac_model_cea=dict(gain_pct=100.0 * (new.cf_mom_vac + new.pe * new.eps / op.pc) / (base.cf_mom_vac + base.pe * base.eps / op.pc) * 100.0 / 100.0 - 100.0),
        lambda_euler=dict(existing=lam_euler0, extended=lam_euler1, model_existing=base.lam, model_extended=new.lam,
                          note="Euler vacuum thrust / (Pc A_t Cd x perfect-gas 1-D CF_vac); includes the Euler solver's own numerical error"),
        thrust_sl_euler=dict(existing=s0["thrust_amb"], extended=s1["thrust_amb"], p_amb=p_amb,
                             note="unseparated (inviscid) flow: separation is not in an Euler solution, see SEPARATION_LIKELY flag"),
        joint=dict(x=xj, d=d, wall_pressure_ratio_euler=wall_ratio(f1, xj - d, xj + d), wall_pressure_ratio_1d=one_d,
                   turning_step_prandtl_meyer=pm, wall_pressure_ratio_1d_times_pm=ratio_pm_1d,
                   euler_wall_x=w["x"][m].tolist(), euler_wall_p=w["p"][m].tolist(), euler_wall_mach=w["mach"][m].tolist(),
                   one_d_wall_p=[p1(x) for x in w["x"][m]], turning_deg=math.degrees(geo.theta_start - geo.theta_joint)))
    if f2 is not None:
        s2 = f2.summary
        cf2 = cf_vac_perfect(nn_model.eps, g)
        out["new_nozzle"] = dict(isp_vac_euler=s2["thrust_vac"] / s2["mdot"] / G0, gain_pct_vs_existing=100.0 * (s2["thrust_vac"] / s2["mdot"] / i0 - 1.0),
                                 lambda_euler=(s2["thrust_vac"] / (op.pc * math.pi * base.contour.r_t ** 2 * s2["cd"])) / cf2, lam_model=nn_model.lam,
                                 extension_minus_new_pct=100.0 * (i1 / (s2["thrust_vac"] / s2["mdot"]) - 1.0),
                                 note="a full new Rao bell of the same area ratio (Fig 4-14 angles, Lf 85 %), same Euler gas")
    out["isp_vac_model_cea"]["gain_pct"] = 100.0 * (
        (new.cf_mom_vac + new.pe * new.eps / op.pc) / (base.cf_mom_vac + base.pe * base.eps / op.pc) - 1.0)
    return out


# --- swaps --------------------------------------------------------------------------------------------------------------

def swap_nozzle(hw, sw: NozzleSwap, setting, *, fast: bool = False, altitudes=DEFAULT_ALT, p_amb: float = P_STD) -> dict:
    """A different nozzle (divergent part, optionally the throat too) on the same chamber and injector. The injector CdA, the
    chamber cylinder and the jacket channels are frozen; the engine is re-solved on the new throat and contour (a new throat
    changes Pc, flows, injector dP and delivery pressures for the same settings). fast: leave out the boundary-layer and
    kinetics losses, on both nozzles and in the altitude table."""
    from bsep_sim.engine.analysis import build_contour
    from bsep_sim.engine.offdesign import predict_fire
    pred0 = predict_fire(hw, setting, fast=fast, suggest_backpressure=False)
    con0 = build_contour(hw.as_built_config()[0], hw.r_t)
    con = swap_contour(hw, sw)
    th0 = exit_angle(con0)
    lam0 = pred0.nozzle.get("lambda_div") or 0.5 * (1.0 + math.cos(th0))
    lam, note = swap_lambda(hw, sw, con, lam0, th0)
    label = sw.label or (f"eps {(con.r[-1] / con.r_t) ** 2:.1f}" + (f", throat {2e3 * con.r_t:.2f} mm" if abs(con.r_t - hw.r_t) > 1e-9 else ""))
    hw2 = hardware_with_contour(hw, con, lam=lam, note=f"swap: {label}")
    pred1 = predict_fire(hw2, setting, fast=fast, suggest_backpressure=False)
    flags = [note]
    new_throat = abs(con.r_t - hw.r_t) > 1e-9 * hw.r_t
    frozen = ["chamber cylinder and injector face", "injector CdA of both circuits", "jacket channel dimensions (by axial position)",
              "stand limits and as-built jacket measurements"] + ([] if new_throat else ["throat"])
    changed = ["divergent contour"] + (["throat radius (measured throat diameter dropped), convergent section"] if new_throat else [])
    if new_throat:
        flags.append("NEW THROAT: the convergent section and throat are a new part. The jacket channels are copied by axial position "
                     "(UNVALIDATED assumption: a swapped throat insert would be machined with its own channels)")
        flags.append("the stored throat discharge / measured throat diameter belong to the old throat. c* efficiency is carried over unchanged")
    out = dict(label=label, frozen=frozen, changed=changed, flags=flags, lam=lam, lam_note=note, contour_xr=np.column_stack([con.x, con.r]).tolist(),
               existing=pred0.to_dict() if pred0.ok else dict(ok=False, infeasible=pred0.infeasible),
               swapped=pred1.to_dict() if pred1.ok else dict(ok=False, infeasible=pred1.infeasible), hardware=hw2)
    if pred0.ok and pred1.ok:
        a, b = pred0.performance, pred1.performance
        out["delta"] = {k: b[k] - a[k] for k in ("pc_bar", "of", "mdot_total", "thrust", "isp_sl")}
        out["delta"]["p_fuel_gauge_bar"] = (pred1.feed["p_fuel_gauge_bar"] - pred0.feed["p_fuel_gauge_bar"]) if pred0.feed.get("p_fuel_gauge_bar") is not None else None
        out["delta"]["p_ox_gauge_bar"] = (pred1.feed["p_ox_gauge_bar"] - pred0.feed["p_ox_gauge_bar"]) if pred0.feed.get("p_ox_gauge_bar") is not None else None
        op = OpPoint.from_prediction(hw2, pred1)
        out["basis"] = "divergence only" if fast else "divergence, boundary layer and kinetics"
        gas = Gas(op, float((con.r[-1] / con.r_t) ** 2))
        tw = None if fast else _tw_over_t0(op, Geometry(con, float(con.x[-1]), 0, 0, 0, 0, 0, 0, "", [], {}), None, gas.tc * op.eta ** 2)
        m = NozzleModel(con, op, lam, losses=not fast, tw_over_t0=tw, gas=gas, label="swapped")
        out["altitude"] = altitude_table({"swapped": m}, altitudes)["swapped"]
        out["separation"] = m.at(p_amb)
    return out


def cut_back_hardware(hw, change: NozzleChange, setting):
    """Hardware, prediction and geometry of a cut-back nozzle (jacket cut with it). For kind 'cut' only."""
    if change.kind != "cut":
        raise ValueError("cut_back_hardware needs kind='cut'")
    from bsep_sim.engine.offdesign import predict_fire
    pred0 = predict_fire(hw, setting, fast=True, suggest_backpressure=False)
    op = OpPoint.from_prediction(hw, pred0)
    con = pred0.result.contour
    eps_t = change.eps if change.pe is None else eps_from_pe(op, change.pe)
    geo = cut_geometry(con, change, eps_t)
    lam0 = pred0.nozzle.get("lambda_div") or 0.5 * (1.0 + math.cos(exit_angle(con)))
    lam, note = lambda_for(lam0, exit_angle(con), geo.theta_end)
    return hardware_with_contour(hw, geo.contour, lam=lam, note=f"cut-back to eps {geo.eps_new:.2f}"), geo, note, pred0


# --- family, trajectory -------------------------------------------------------------------------------------------------

def family_models(hw, options: dict, pc: float, of: float, eta: float, *, base_setting_kw=None, losses=False):
    """NozzleModel for each option at one chamber pressure. options: name -> None (the existing nozzle) | NozzleChange |
    NozzleSwap. Same-throat options share one engine solve; a swap with a new throat is solved on its own hardware."""
    from bsep_sim.engine.offdesign import FireSetting, predict_fire
    kw = dict(base_setting_kw or {})
    S = FireSetting(pc=pc, of=of, eta_cstar=eta, **kw)
    pred0 = predict_fire(hw, S, fast=True, suggest_backpressure=False)
    op0 = OpPoint.from_prediction(hw, pred0)
    con0 = pred0.result.contour
    th0 = exit_angle(con0)
    lam0 = pred0.nozzle.get("lambda_div") or 0.5 * (1.0 + math.cos(th0))
    gas0 = Gas(op0, float((con0.r[-1] / con0.r_t) ** 2))
    tw0 = _tw_over_t0(op0, Geometry(con0, float(con0.x[-1]), 0, 0, 0, 0, 0, 0, "", [], {}), None, gas0.tc * op0.eta ** 2)
    out, notes = {}, {}
    for name, o in options.items():
        if o is None:
            out[name] = NozzleModel(con0, op0, lam0, losses=losses, tw_over_t0=tw0 if losses else None, gas=gas0, label=name)
        elif isinstance(o, NozzleChange):
            eps_t = o.eps if o.pe is None else eps_from_pe(op0, o.pe)
            geo = extend_geometry(con0, o, eps_t) if o.kind == "extend" else cut_geometry(con0, o, eps_t)
            lam, n = lambda_for(lam0, th0, geo.theta_end)
            out[name] = NozzleModel(geo.contour, op0, lam, losses=losses, tw_over_t0=tw0 if losses else None, gas=gas0, label=name)
            notes[name] = n
        elif isinstance(o, NozzleSwap):
            con = swap_contour(hw, o)
            lam, n = swap_lambda(hw, o, con, lam0, th0)
            notes[name] = n
            if abs(con.r_t - hw.r_t) <= 1e-9 * hw.r_t:
                out[name] = NozzleModel(con, op0, lam, losses=losses, tw_over_t0=tw0 if losses else None, gas=gas0, label=name)
            else:
                hw2 = hardware_with_contour(hw, con, lam=lam, note=f"swap: {name}")
                p2 = predict_fire(hw2, S, fast=True, suggest_backpressure=False)
                if not p2.ok:
                    raise ValueError(f"option {name!r} does not solve at Pc {pc / 1e5:g} bar: {p2.infeasible}")
                op2 = OpPoint.from_prediction(hw2, p2)
                out[name] = NozzleModel(con, op2, lam, losses=False, label=name)
        else:
            raise TypeError(f"option {name!r}: expected None, NozzleChange or NozzleSwap")
    return out, notes


def family(hw, options: dict, pcs, of: float, eta: float, altitudes=DEFAULT_ALT, *, trajectory=None, base_setting_kw=None,
           losses=False) -> dict:
    """One chamber with several nozzles or extensions compared over altitude and chamber pressure. Returns, per option, Isp and
    thrust on the (Pc, altitude) grid, the option with the highest Isp (and highest thrust) at each point, and, for a flight
    `Trajectory` (bsep_sim.flight), the burn-averaged Isp of each option along that trajectory at each Pc. The trajectory is the
    one given: it is not re-flown with each nozzle's thrust."""
    pcs = [float(p) for p in pcs]
    grid = {}
    names = list(options)
    traj_out = {}
    for pc in pcs:
        models, notes = family_models(hw, options, pc, of, eta, base_setting_kw=base_setting_kw, losses=losses)
        rows = {}
        for nm, m in models.items():
            rows[nm] = [m.at(ambient_pressure(z)) for z in altitudes]
        grid[pc] = dict(rows=rows, notes=notes, models=models)
        if trajectory is not None:
            traj_out[pc] = trajectory_isp(trajectory, models)
    best_isp = {pc: [max(names, key=lambda n: grid[pc]["rows"][n][i]["isp"]) for i in range(len(altitudes))] for pc in pcs}
    best_f = {pc: [max(names, key=lambda n: grid[pc]["rows"][n][i]["thrust"]) for i in range(len(altitudes))] for pc in pcs}
    return dict(altitudes=list(altitudes), pcs=pcs, options=names,
                isp={pc: {n: [r["isp"] for r in grid[pc]["rows"][n]] for n in names} for pc in pcs},
                thrust={pc: {n: [r["thrust"] for r in grid[pc]["rows"][n]] for n in names} for pc in pcs},
                separated={pc: {n: [bool(r["separated"]) for r in grid[pc]["rows"][n]] for n in names} for pc in pcs},
                best_isp=best_isp, best_thrust=best_f, trajectory=traj_out,
                notes={pc: grid[pc]["notes"] for pc in pcs}, models={pc: grid[pc]["models"] for pc in pcs},
                flags=["each option at fixed Pc and O/F. Mass flow follows the throat. Boundary-layer and kinetics losses "
                       + ("included" if losses else "NOT included (losses=False): comparison is divergence-corrected only")])


def trajectory_isp(traj, models: dict, n: int = 41, z_max: float = 85999.0) -> dict:
    """Burn-averaged Isp, mean thrust and impulse of each model along a flight Trajectory: F(t) from the model at the ambient pressure
    of the trajectory's altitude (site altitude added), over the engine's burn, mass flow constant. Also the best-at-every-instant
    envelope (a nozzle that adapts instantly)."""
    eng = traj.rocket.mass.engine
    t0, t1 = float(eng.time[0]), float(min(eng.burn_end, traj.t[-1]))
    ts = np.linspace(t0, t1, n)
    z = np.clip(np.interp(ts, traj.t, traj.pos[:, 2]) + traj.launch.site_altitude, 0.0, z_max)
    pa = np.array([ambient_pressure(v) for v in z])
    out = {}
    best = np.zeros(n)
    for nm, m in models.items():
        F = np.array([m.at(p)["thrust"] for p in pa])
        out[nm] = dict(mean_isp=float(np.trapezoid(F, ts) / (G0 * m.op.mdot * (t1 - t0))), mean_thrust=float(np.mean(F)),
                       impulse=float(np.trapezoid(F, ts)))
        best = np.maximum(best, F / m.op.mdot)
    out["_best_at_each_instant"] = dict(mean_isp=float(np.trapezoid(best, ts) / (G0 * (t1 - t0))),
                                        note="upper bound: the best option at every instant (a nozzle that adapts); needs the same mdot")
    out["_burn"] = dict(t0=t0, t1=t1, z_start=float(z[0]), z_end=float(z[-1]))
    return out


def flight_engine_inputs(res_dict_or_result, p_ref: float = P_STD) -> dict:
    """thrust_sl, exit_area and a flag for bsep_sim.flight (EngineIn / Engine test_ambient_pa): valid only when the extended nozzle
    flows full at the reference pressure (the flight code adds (p_test - p_amb) A_e linearly)."""
    r = res_dict_or_result
    m = r.models["extended"] if "extended" in r.models else r.models["cut-back"]
    row = m.at(p_ref)
    return dict(thrust_sl=row["thrust"], exit_area=math.pi * float(m.contour.r[-1]) ** 2, mdot=m.op.mdot, test_ambient_pa=p_ref,
                valid=not row["separated"],
                note="valid for flight only when the nozzle flows full at p_ref" if not row["separated"] else
                     "SEPARATED at the reference pressure: the flight code's linear (p_test - p_amb) A_e correction does not apply")


# --- one entry for fire / envelope ---------------------------------------------------------------------------------------

def change_from_dict(d):
    if d is None:
        return None
    if isinstance(d, (NozzleChange, NozzleSwap)):
        return d
    return NozzleSwap(**d["swap"]) if "swap" in d else NozzleChange(**d)


def predict_fire_with_change(hw, setting, change, *, fast: bool = True, startup: bool = False, suggest_backpressure: bool = True,
                             losses: bool | None = None):
    """predict_fire with a nozzle extension, cut-back or swap applied. The engine side (flows, injector, jacket, chug) is
    the frozen engine's. Cut-back, swap and regen-cooled extension re-solve the engine on the new hardware; radiation-cooled and
    heat-sink extensions leave it as it is and replace the nozzle part (thrust, Isp, separation, side loads, the separation
    limit check). The returned FirePrediction gains `extension` on `nozzle`."""
    from bsep_sim.engine.offdesign import limit_checks, predict_fire, verdict
    change = change_from_dict(change)
    if change is None:
        return predict_fire(hw, setting, fast=fast, startup=startup, suggest_backpressure=suggest_backpressure)
    if isinstance(change, NozzleSwap):
        r = swap_nozzle(hw, change, setting, fast=fast)
        p = predict_fire(r["hardware"], setting, fast=fast, startup=startup, suggest_backpressure=suggest_backpressure)
        p.flags = r["flags"] + p.flags
        return p
    if change.kind == "cut":
        hw2, geo, note, _ = cut_back_hardware(hw, change, setting)
        p = predict_fire(hw2, setting, fast=fast, startup=startup, suggest_backpressure=suggest_backpressure)
        p.flags = list(geo.flags) + [note] + p.flags
        return p
    if change.cooling == "regen":
        pred0 = predict_fire(hw, setting, fast=True, suggest_backpressure=False)
        if not pred0.ok:
            return pred0
        op = OpPoint.from_prediction(hw, pred0)
        con = pred0.result.contour
        eps_t = change.eps if change.pe is None else eps_from_pe(op, change.pe)
        geo = extend_geometry(con, change, eps_t)
        lam0 = pred0.nozzle.get("lambda_div") or 0.5 * (1.0 + math.cos(exit_angle(con)))
        lam, note = lambda_for(lam0, exit_angle(con), geo.theta_end)
        hw2 = hardware_with_contour(hw, geo.contour, lam=lam, note="regen-cooled extension")
        p = predict_fire(hw2, setting, fast=fast, startup=startup, suggest_backpressure=suggest_backpressure)
        p.flags = list(geo.flags) + [note] + p.flags
        return p
    pred = predict_fire(hw, setting, fast=fast, startup=startup, suggest_backpressure=suggest_backpressure)
    if not pred.ok:
        return pred
    er = evaluate_extension(hw, change, pred=pred, losses=(not fast) if losses is None else losses, altitudes=(0.0,), compare_new=False,
                            throttle_pc=[pred.performance["pc"]])
    m = er.models["extended"]
    p_amb = setting.p_amb
    r = m.at(p_amb)
    pred.performance.update(thrust=r["thrust"], isp_sl=r["isp"], cf_amb=r["cf"], isp_basis=r["basis"] + " (nozzle extension)")
    pred.nozzle.update(separated=bool(r["separated"]), pe_over_psep=r.get("pe_over_psep"), psep_over_pa=r.get("psep_over_pa"),
                       eps=m.eps, lambda_div=m.lam, side_load=_overlay_side(er.side_load["extended"]),
                       extension=dict(change=er.change, geometry={k: v for k, v in er.geometry.items() if k != "contour_xr"},
                                      sea_level=er.sea_level, joint=er.joint, mass=er.mass, loads=er.loads,
                                      cooling={k: v for k, v in er.cooling.items() if k not in ("T_history",)}))
    pred.quantities.update(thrust=r["thrust"], pe_over_psep=r.get("pe_over_psep"))
    pred.checks = limit_checks(hw, pred.quantities, burn=setting.burn)
    pred.status = verdict(pred.checks)
    pred.flags = er.flags + pred.flags
    return pred


def _overlay_side(s):
    return dict(steady_N=s.get("steady_N"), steady_status=s.get("status"), steady_note=s.get("steady_note"),
                start_peak_N=s.get("start_peak_N"), start_peak_at_pc_bar=s.get("start_peak_pc_bar"), start_peak_note=s.get("start_peak_note"))


# --- command line -------------------------------------------------------------------------------------------------------

_UNIT_KEYS = {"length_mm": ("length", 1e-3), "thickness_mm": ("thickness", 1e-3), "pe_bar": ("pe", 1e5), "fit_from_mm": ("fit_from", 1e-3)}


def _val(v):
    try:
        return float(v)
    except ValueError:
        return v


def spec_from_string(text: str, kind: str):
    """'eps=25,shape=conical,cooling=radiation,emissivity=0.85,thickness_mm=1.5' -> NozzleChange (kind 'extend' | 'cut') or NozzleSwap
    ('swap': eps, throat_mm = throat DIAMETER, file = contour file). Keys ending _mm / _bar are converted to SI."""
    kv = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise ValueError(f"nozzle spec item {part!r}: expected key=value")
        k, v = part.split("=", 1)
        kv[k.strip()] = _val(v.strip())
    out = {}
    for k, v in kv.items():
        if k in _UNIT_KEYS:
            n, f = _UNIT_KEYS[k]
            out[n] = float(v) * f
        elif k == "throat_mm":
            out["r_t"] = float(v) * 1e-3 / 2.0
        elif k == "file":
            out["contour_file"] = str(v)
        elif k == "unit":
            out["contour_unit"] = v
        elif k == "fi":
            out["view_factor_fi"] = v
        else:
            out[k] = v
    try:
        if kind == "swap":
            return NozzleSwap(**out)
        return NozzleChange(kind=kind, **out)
    except Exception as e:                     # pydantic ValidationError -> a short message
        raise ValueError(f"nozzle spec {text!r}: {str(e).splitlines()[0] if not hasattr(e, 'errors') else '; '.join(x['loc'][-1] + ': ' + x['msg'] if x['loc'] else x['msg'] for x in e.errors())}") from None


_JOINT_UNITS = {"mm": 1e-3, "mm2": 1e-6, "MPa": 1e6, "kN": 1e3}


def structure_from_strings(checks: str | None, joint: str | None) -> dict:
    """'fs_buckling=1.4,exit_ring=yes' and 'n_bolts=12,bolt_circle_mm=86,bolt_stress_area_mm2=14.2,preload_stress_MPa=150,...' ->
    the `structure` block of a NozzleChange. A key ending in _mm, _mm2, _MPa or _kN is converted to SI."""
    def read(text, what):
        out = {}
        for part in filter(None, (p.strip() for p in text.split(","))):
            k, eq, v = part.partition("=")
            if not eq:
                raise ValueError(f"{what} item {part!r}: expected key=value")
            stem, _, unit = k.strip().rpartition("_")
            v = _val(v.strip())
            out[stem if unit in _JOINT_UNITS else k.strip()] = v * _JOINT_UNITS[unit] if unit in _JOINT_UNITS else v
        return out
    s = read(checks, "--checks") if checks else {}
    if joint:
        s["joint"] = read(joint, "--joint")
    return s


def change_from_args(a):
    for kind in ("extend", "cut", "swap"):
        v = getattr(a, kind, None)
        if v:
            ch = spec_from_string(v, kind)
            s = structure_from_strings(getattr(a, "checks", None), getattr(a, "joint", None))
            if s and kind != "extend":
                raise ValueError("--checks and --joint go with --extend")
            return ch.model_copy(update=dict(structure=ExtensionStructure.model_validate(s))) if s else ch
    return None


def add_cli(x):
    """Arguments of `bsep extension` (the operating arguments are those of `fire`)."""
    g = x.add_mutually_exclusive_group()
    g.add_argument("--extend", default=None, metavar="SPEC", help="e.g. eps=25,shape=conical,cooling=radiation,emissivity=0.85,thickness_mm=1.5")
    g.add_argument("--cut", default=None, metavar="SPEC", help="cut back: eps=6 | pe_bar=0.9 | length_mm=40")
    g.add_argument("--swap", default=None, metavar="SPEC", help="eps=6,divergent=cone,alpha_deg=15 | eps=9,throat_mm=17,divergent=parabola,... | file=nozzle.dxf,unit=mm")
    x.add_argument("--checks", default=None, metavar="SPEC", help="extension structure: fs_strength=, fs_buckling=, fs_joint= (required factors, "
                   "default 1), exit_ring=yes (exit held round)")
    x.add_argument("--joint", default=None, metavar="SPEC", help="extension flange: n_bolts=12,bolt_stress_area_mm2=14.2,bolt_proof_strength_MPa=580,"
                   "bolt_uts_MPa=800,preload_stress_MPa=150,seal_diameter_mm=74,bolt_circle_mm=86,outer_diameter_mm=98,thickness_mm=6,gasket_load_kN=2,"
                   "T_flange=600,T_bolt=500,T_seal_max=700")
    x.add_argument("--option", action="append", default=None, metavar="NAME=KIND:SPEC",
                   help="family mode: a nozzle option, e.g. 'ext25=extend:eps=25' or 'existing=existing' (repeat); use with --pcs")
    x.add_argument("--pcs", default=None, help="family: chamber pressures, bar, comma list")
    x.add_argument("--flight", default=None, help="family: a flight config YAML (bsep_sim.flight); mean Isp along its trajectory")
    x.add_argument("--alt-km", default=None, help="altitudes, km, comma list (default 0 ... 80)")
    x.add_argument("--throttle", default=None, help="Pc values for the throttle table, bar, comma list (default 100, 80, 60 ... 20 %% of Pc)")
    x.add_argument("--euler", action="store_true", help="also run the 2-D Euler solver on both contours (about 20 s)")
    x.add_argument("--no-losses", action="store_true", help="skip the boundary-layer and kinetics losses (faster)")
    x.add_argument("--no-new", action="store_true", help="skip the comparison with a full new nozzle of the same area ratio")
    x.add_argument("--csv", default=None, help="altitude table CSV")
    x.add_argument("--plot", default=None, help="PNG of thrust and Isp against altitude")
    x.add_argument("--json", default=None)
    return x


def _f(v, d=1):
    return "-" if v is None else f"{v:.{d}f}"


def print_extension(r: ExtensionResult):
    g, s, j = r.geometry, r.sea_level, r.joint
    kind = r.change["kind"]
    print(f"{kind} {r.change['shape'] if kind == 'extend' else ''}: eps {g['eps_old']:.2f} -> {g['eps_new']:.2f}, "
          f"{'added' if kind == 'extend' else 'removed'} length {1e3 * g['added_length']:.1f} mm "
          f"(nozzle {1e3 * g['length_old']:.1f} -> {1e3 * g['length_total']:.1f} mm), exit angle {g['theta_joint_deg']:.2f} -> {g['theta_end_deg']:.2f} deg")
    o = r.operating
    print(f"  operating point: Pc {o['pc'] / 1e5:.1f} bar, O/F {o['of']:.3f}, mdot {o['mdot']:.4f} kg/s (frozen engine, same throat)")
    nm = "extended" if kind == "extend" else "cut-back"
    print(f"  SEA LEVEL: thrust {s['thrust_existing']:.0f} -> {s['thrust_new']:.0f} N ({s['penalty_pct']:+.1f} %), Isp {s['isp_existing']:.1f} -> {s['isp_new']:.1f} s. "
          f"Vacuum gain {s['vacuum_gain_pct']:+.1f} %")
    c = s["crossover"]
    print("  crossover: " + (f"extension gives more Isp above {c['z'] / 1e3:.1f} km (equal thrust at {s['crossover']['p_amb_equal_thrust'] / 1e3:.1f} kPa)"
                             if c["z"] is not None else c["note"]))
    for n, d in r.separation.items():
        print(f"  separation, {n}: pe {d['pe'] / 1e5:.3f} bar ({d['pe_over_pa']:.2f} pa), pe/p_sep {_f(d['pe_over_psep'], 2) if d['pe_over_psep'] is not None else 'n/a (pe above pa)'} -> "
              f"{'SEPARATED at eps ' + _f(d['eps_sep']) if d['separated'] else 'full flow'}. Lowest Pc that flows full at sea level "
              f"{_f(None if d['pc_min_full_flow'] is None else d['pc_min_full_flow'] / 1e5)} bar")
    for n, d in r.side_load.items():
        print(f"  side load, {n}: steady {_f(d.get('steady_N'), 1)} N. Start-up peak {_f(d.get('start_peak_N'), 1)} N (UNVALIDATED, published screen)")
    print("  side load: " + SCREEN_NOTE)
    if kind == "cut":
        print(f"  cut plane at x {1e3 * j['x']:.1f} mm: p_w {j['p_wall_1d'] / 1e5:.3f} bar, Mach {j['mach_1d']:.2f}. The jacket is cut with the wall "
              "(coolant inlet moves to the new exit): run `fire --cut` for the coolant and wall result")
    else:
        print(f"  joint at x {1e3 * j['x']:.1f} mm: p_w {j['p_wall_1d'] / 1e5:.3f} bar, Mach {j['mach_1d']:.2f}, gas T static {j['T_static_gas']:.0f} K, T_aw {j['T_aw']:.0f} K. "
              f"Engine-side wall {_f(j.get('T_wall_engine_side'), 0)} K at {_f(None if j.get('q_engine_side') is None else j['q_engine_side'] / 1e6, 2)} MW/m2. "
              f"Extension wall {_f(j.get('T_wall_extension'), 0)} K at {_f(None if j.get('q_extension') is None else j['q_extension'] / 1e6, 2)} MW/m2. "
              f"Turning {j['turning_deg']:+.1f} deg, wall-pressure step x{j['pressure_step_prediction']:.2f}")
    if r.cooling and "T_w_max" in r.cooling:
        c = r.cooling
        print(f"  cooling {c['mode']}: wall max {c['T_w_max']:.0f} K, heat flux max {c['q_max'] / 1e6:.2f} MW/m2"
              + (f". Hits the temperature limit after {c['t_to_limit']:.2f} s" if c.get("t_to_limit") else ""))
    m, l = r.mass, r.loads
    if kind == "extend":
        print(f"  mass {_f(m.get('mass_kg'), 3)} kg (shell {m['wall_area_m2'] * 1e4:.0f} cm2 x {_f(None if m['thickness'] is None else m['thickness'] * 1e3, 2)} mm {m['material']}). "
            f"joint axial force {l['axial_force_vacuum']:.0f} N (vacuum), {l['axial_force_sea_level']:.0f} N (sea level; + forward, joint in compression). "
            f"bending {_f(l.get('bending_moment'), 2)} N m")
        if r.structure.get("checks"):
            print("  structure (margin 0 is the limit, UNVALIDATED):")
            for c in r.structure["checks"]:
                k, u = (1e6, "MPa") if c["unit"] == "Pa" else (1.0, c["unit"])
                v = ["-" if q is None else f"{q / k:.4g} {u}".strip() for q in (c["value"], c["limit"])]
                word = {"pass": "PASS", "fail": "FAIL", "unknown": "NOT CHECKED"}[c["status"]]
                print(f"    {word:11s} {c['label']}, {c['case']}: {v[0]} against {v[1]}, margin {_f(c['margin'], 2)}"
                      + (f" ({c['note']})" if c["note"] and c["status"] != "pass" else ""))
        elif r.structure.get("note"):
            print(f"  structure: {r.structure['note']}")
    lo = r.losses
    print(f"  loss change (Isp s, vacuum basis): divergence {lo['d_divergence_isp_s']:+.2f}, boundary layer {lo['d_bl_isp_s']:+.2f}, kinetics {lo['d_kinetics_isp_s']:+.2f}")
    if r.new_nozzle and "eps" in r.new_nozzle:
        n = r.new_nozzle
        pn = r.performance.get("new nozzle (same area ratio)")
        print(f"  full new nozzle, same eps: length {1e3 * n['length']:.0f} mm. Sea-level Isp {pn['isp_sea_level']:.1f} s vs extended "
              f"{r.performance[nm]['isp_sea_level']:.1f} s. Vacuum Isp {pn['isp_vacuum']:.1f} vs {r.performance[nm]['isp_vacuum']:.1f} s")
    if r.euler:
        e = r.euler
        print(f"  Euler 2-D check (vacuum Isp gain): Euler {e['isp_vac_euler']['gain_pct']:+.2f} %, model {e['isp_vac_model_cea']['gain_pct']:+.2f} %, ideal 1-D {e['isp_vac_1d_perfect_ideal']['gain_pct']:+.2f} %. "
              f"Joint wall-pressure ratio Euler {e['joint']['wall_pressure_ratio_euler']:.3f} vs 1-D x Prandtl-Meyer {e['joint']['wall_pressure_ratio_1d_times_pm']:.3f}")
    if r.throttle:
        print("  throttling at this ambient pressure (pe/p_sep, S = separated, side load N):")
        for row in r.throttle:
            a, b = row["existing"], row["extended"]
            fm = lambda d: f"{_f(d.get('pe_over_psep'), 2):>5s}{'S' if d.get('separated') else ' '}{'' if d.get('side_load_N') is None else f' {d['side_load_N']:.0f} N'}"
            print(f"    Pc {row['pc_bar']:5.1f} bar   existing {fm(a):12s}  {nm} {fm(b)}")
    print("  altitude table (km: thrust N / Isp s, S = separated):")
    base_rows, new_rows = r.altitude["existing"], r.altitude[nm]
    for b, n in zip(base_rows, new_rows):
        z = "vac " if b["z"] is None else f"{b['z'] / 1e3:4.1f}"
        print(f"    {z}  existing {b['thrust']:7.1f} / {b['isp']:6.1f}{'S' if b['separated'] else ' '}   {nm} {n['thrust']:7.1f} / {n['isp']:6.1f}{'S' if n['separated'] else ' '}")
    print("  flags:")
    for f in r.flags:
        print("   -", f)


def plot_extension(r: ExtensionResult, path):
    """Thrust gain against altitude (new minus existing, N) and Isp of every option, one PNG."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    for nm, rows in r.altitude.items():
        z = [row["z"] / 1e3 for row in rows if row["z"] is not None]
        ax[0].plot(z, [row["thrust"] for row in rows if row["z"] is not None], label=nm)
        ax[1].plot(z, [row["isp"] for row in rows if row["z"] is not None], label=nm)
    for a, y in zip(ax, ("thrust, N", "Isp, s")):
        a.set_xlabel("altitude, km")
        a.set_ylabel(y)
        a.grid(alpha=0.3)
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def cli_main(a, hw) -> int:
    from pathlib import Path
    from bsep_sim.cli import verdict_code
    from bsep_sim.engine.offdesign import setting_from_args
    S = setting_from_args(a)
    alt = DEFAULT_ALT if not a.alt_km else tuple(float(v) * 1e3 for v in a.alt_km.split(","))
    if a.option:
        opts = {}
        for item in a.option:
            name, _, rest = item.partition("=")
            kind, _, spec = rest.partition(":")
            opts[name] = None if kind == "existing" else spec_from_string(spec, kind)
        if not a.pcs:
            raise ValueError("--option needs --pcs (chamber pressures, bar)")
        pcs = [float(v) * 1e5 for v in a.pcs.split(",")]
        of = S.of if S.of else 1.5
        eta = S.eta_cstar if isinstance(S.eta_cstar, float) else hw.design.eta_cstar
        traj = None
        if a.flight:
            from bsep_sim.flight import config as fc
            import yaml
            fcfg = fc.FlightConfig.model_validate(yaml.safe_load(Path(a.flight).read_text(encoding="utf-8")))
            traj = fc.fly(fcfg)[0]
        fam = family(hw, opts, pcs, of, eta, alt, trajectory=traj, losses=not a.no_losses)
        for pc in fam["pcs"]:
            print(f"Pc {pc / 1e5:g} bar, O/F {of:g}: Isp s (S = separated) by altitude km")
            print("   alt   " + "  ".join(f"{n[:14]:>14s}" for n in fam["options"]) + "   best Isp")
            for i, z in enumerate(fam["altitudes"]):
                print(f"  {z / 1e3:5.1f}  " + "  ".join(f"{fam['isp'][pc][n][i]:13.1f}{'S' if fam['separated'][pc][n][i] else ' '}" for n in fam["options"]) + f"   {fam['best_isp'][pc][i]}")
            if traj is not None:
                print("  burn-averaged Isp along the flight trajectory: " + ", ".join(
                    f"{n} {v['mean_isp']:.1f} s" for n, v in fam["trajectory"][pc].items() if not n.startswith("_")) +
                    f". Best at every instant {fam['trajectory'][pc]['_best_at_each_instant']['mean_isp']:.1f} s")
        for f in fam["flags"]:
            print("  -", f)
        if a.json:
            from bsep_sim.engine.offdesign import _jsonable
            Path(a.json).parent.mkdir(parents=True, exist_ok=True)
            Path(a.json).write_text(dump_json(_jsonable({k: v for k, v in fam.items() if k != "models"}), indent=1), encoding="utf-8")
            print(f"written to {a.json}")
        return 0
    ch = change_from_args(a)
    if ch is None:
        raise ValueError("give --extend, --cut or --swap (or --option with --pcs for a family)")
    if isinstance(ch, NozzleSwap):
        r = swap_nozzle(hw, ch, S, altitudes=alt)
        print(f"swap {r['label']}: frozen: {'; '.join(r['frozen'])}. Changed: {'; '.join(r['changed'])}")
        if "delta" in r:
            d = r["delta"]
            print(f"  basis: {r['basis']}. Change at the same settings: thrust {d['thrust']:+.0f} N, Isp {d['isp_sl']:+.2f} s, Pc {d['pc_bar']:+.2f} bar, mdot {d['mdot_total']:+.4f} kg/s, "
                  f"fuel delivery {_f(d['p_fuel_gauge_bar'], 2)} bar, LOx delivery {_f(d['p_ox_gauge_bar'], 2)} bar")
            sw = r["swapped"]
            print(f"  swapped nozzle: status {sw['status']}, separation pe/p_sep {_f(sw['nozzle'].get('pe_over_psep'), 2)}, "
                  f"{'SEPARATED' if sw['nozzle']['separated'] else 'full flow'}. Lambda {r['lam']:.4f}")
            print("  altitude (km: thrust N / Isp s): " + "; ".join(f"{'vac' if row['z'] is None else row['z'] / 1e3:>4}: {row['thrust']:.0f}/{row['isp']:.1f}" for row in r["altitude"]))
        for f in r["flags"]:
            print("  -", f)
        if a.json:
            from bsep_sim.engine.offdesign import _jsonable
            Path(a.json).parent.mkdir(parents=True, exist_ok=True)
            Path(a.json).write_text(dump_json(_jsonable({k: v for k, v in r.items() if k != "hardware"}), indent=1), encoding="utf-8")
            print(f"written to {a.json}")
        sw = r.get("swapped") or {}
        apart = bool((sw.get("nozzle") or {}).get("separated"))
        return verdict_code((["the flow separates in the new nozzle"] if apart else []) + ([] if sw.get("status") not in ("fail", "infeasible") else [f"the fire with the new nozzle: {sw['status']}"]),
                            [f"the fire with the new nozzle: {sw['status']}"] if sw.get("status") in ("unvalidated", "not checked") else [] if sw else ["the fire with the new nozzle"], a.strict)
    thr = None if not a.throttle else [float(v) * 1e5 for v in a.throttle.split(",")]
    r = evaluate_extension(hw, ch, S, losses=not a.no_losses, altitudes=alt, throttle_pc=thr, p_amb=S.p_amb, euler=a.euler,
                           compare_new=not a.no_new)
    print_extension(r)
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(dump_json(r.to_dict(), indent=1), encoding="utf-8")
        print(f"written to {a.json}")
    if a.csv:
        from bsep_sim.cli import _write_csv
        rows = []
        for nm, rr in r.altitude.items():
            for row in rr:
                rows.append(dict(nozzle=nm, altitude_m=row["z"], p_amb_pa=row["p_amb"], thrust_N=row["thrust"], isp_s=row["isp"], separated=int(bool(row["separated"]))))
        _write_csv(a.csv, rows)
        print(f"written to {a.csv}")
    if a.plot:
        print(f"written to {plot_extension(r, a.plot)}")
    return verdict_code(*verdicts(r), a.strict)


def verdicts(r) -> tuple[list, list]:
    """(failed, open) checks of an ExtensionResult: separation at sea level on the new nozzle, the structure of the extension and its wall limit."""
    new = "extended" if r.change["kind"] == "extend" else "cut-back"
    apart = [n for n, d in r.separation.items() if d["separated"] and n != "existing"]
    bad = [f"the flow separates at sea level ({new})"] if apart else []
    checks = r.structure.get("checks") or []
    bad += [f"{c['label']}, {c['case']}" for c in checks if c["status"] == "fail"]
    left = [f"{c['label']}, {c['case']}" for c in checks if c["status"] == "unknown"]
    if r.change["kind"] == "extend" and not checks:
        left.append("the structure of the extension")
    if r.cooling and r.cooling.get("t_to_limit"):
        bad.append(f"the extension wall reaches its limit after {r.cooling['t_to_limit']:.2f} s")
    if r.cooling and r.cooling.get("limit_status") in ("fail", "infeasible"):
        bad.append(f"the cooled wall: {r.cooling['limit_status']}")
    return bad, left
