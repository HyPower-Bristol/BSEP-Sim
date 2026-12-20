# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Barrowman (1967) normal force and centre of pressure, extended per Niskanen (2013), and a drag build-up.

Primary sources
  [B67] J. S. Barrowman, "The Practical Calculation of the Aerodynamic Characteristics of Slender Finned Vehicles",
        MSc dissertation, Catholic Univ. of America, 1967 (NASA/TM-2001-209983, NTRS 20010047838).
  [N13] S. Niskanen, "OpenRocket Technical Documentation v13.05", 2013 (= 2009 MSc thesis, Helsinki UT).
Equation numbers below are the sources'. Where [B67] and [N13] differ the choice is stated at the function.

Scope and validity (source-stated or checked in docs/models/flight.md)
  * Small angle of attack, steady irrotational flow, rigid body, sharp nose tip, flat-plate fins [B67 2.40, N13 3.2].
  * Fins: subsonic Gothert-corrected Diederich form [B67 3-6]. Subsonic is used here only up to MACH_SUB_MAX = 0.8.
    Between MACH_SUB_MAX and the supersonic-leading-edge limit the model is NOT valid ([B67] analyses transonic only
    qualitatively): `static_aero` raises unless `allow_transonic=True`, which linearly interpolates the fin normal
    force slope and CP between the two valid ends (an interpolation of the module's own, not a sourced method), and
    the result is flagged `transonic_interpolated=True`.
  * Supersonic fins: Busemann third-order flat-plate strip theory [B67 3-7 and App. A], tip Mach-cone strips weighted
    by 1/2 [B67 App. A p.84], requires a supersonic leading edge (beta > tan of LE sweep); fin CP from [N13 3.35-3.36]
    (empirical, quoted by Niskanen from his ref [18], not re-verified against that source).
  * Supersonic body normal force and CP are set equal to the subsonic values, as [N13 p.22] does; [B67] used a
    second-order shock-expansion method here, which is not implemented.
  * Fin-body interference K_T(B) = 1 + r_t/(s + r_t) [N13 3.56 citing Barrowman's NARAM paper]. [B67] eq 3-96 as
    printed gives non-physical values (see docs/sources/flight/VERIFICATION.md), so the thesis form is not used.
  * Body lift (Galejs) [N13 3.26-3.27], K = 1.1, optional (`body_lift`).
All lengths in metres, angles in radians, stations x measured aft from the nose tip.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

import numpy as np

MACH_SUB_MAX = 0.8
GAMMA_AIR = 1.4
GALEJS_K = 1.1        # [N13 3.26], quoting Galejs / Hoerner-type handbook; source of the 1.1 not held


class ValidityError(ValueError):
    """A model was asked for a condition outside its documented validity range."""


# --------------------------------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------------------------------

def _simps(y, x):
    from scipy.integrate import simpson
    return simpson(y, x=x)


@dataclass
class Component:
    """Axisymmetric body component occupying stations [x0, x0 + length]. `radius(xl)` gives the local radius at
    local coordinate xl in [0, length]."""
    kind: str
    x0: float
    length: float
    radius: Callable[[np.ndarray], np.ndarray]
    n: int = 2001
    _cache: dict = field(default_factory=dict, repr=False, compare=False)

    def _grid(self):
        xl = np.linspace(0.0, self.length, self.n)
        return xl, np.asarray(self.radius(xl), float)

    @property
    def r_fore(self) -> float:
        return float(self.radius(np.array([0.0]))[0])

    @property
    def r_aft(self) -> float:
        return float(self.radius(np.array([self.length]))[0])

    def _memo(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    def volume(self) -> float:
        def f():
            xl, r = self._grid()
            return float(_simps(math.pi * r ** 2, xl))
        return self._memo("vol", f)

    def wetted_area(self) -> float:
        def f():
            xl, r = self._grid()
            dr = np.gradient(r, xl)
            return float(_simps(2 * math.pi * r * np.sqrt(1.0 + dr ** 2), xl))
        return self._memo("wet", f)

    def planform_area(self) -> float:
        def f():
            xl, r = self._grid()
            return float(_simps(2.0 * r, xl))
        return self._memo("plan", f)

    def planform_centroid(self) -> float:
        """x_lift of [N13 3.27] in stations from the nose tip."""
        def f():
            xl, r = self._grid()
            a = _simps(2.0 * r, xl)
            return self.x0 + float(_simps(xl * 2.0 * r, xl)) / a
        return self._memo("cen", f)

    def aft_slope(self) -> float:
        xl, r = self._grid()
        return float((r[-1] - r[-2]) / (xl[-1] - xl[-2]))


def Cylinder(x0: float, length: float, radius: float) -> Component:
    return Component("cylinder", x0, length, lambda xl: np.full_like(np.asarray(xl, float), radius))


def Transition(x0: float, length: float, r_fore: float, r_aft: float) -> Component:
    """Conical frustum (shoulder if r_aft > r_fore, boattail if r_aft < r_fore)."""
    return Component("transition", x0, length,
                     lambda xl: r_fore + (r_aft - r_fore) * np.asarray(xl, float) / length)


@dataclass
class Nose(Component):
    shape: str = "table"
    kappa: float = 1.0
    drag_equivalent: Optional[str] = None  # for tabulated shapes: 'cone' or 'ogive' (user choice, stated)


def make_nose(x0: float, length: float, base_radius: float, shape: str = "tangent_ogive", kappa: float = 1.0,
              table: Optional[tuple[Sequence[float], Sequence[float]]] = None,
              drag_equivalent: Optional[str] = None) -> Nose:
    """Nose cones of [N13 App. A]: 'cone' (A.1), 'tangent_ogive' / 'secant_ogive' with parameter kappa (A.2-A.5),
    'ellipsoid' (A.6), or 'table' = (x/length, r) samples (e.g. a drawing)."""
    L, R = length, base_radius
    if shape == "cone":
        f = lambda xl: R * np.asarray(xl, float) / L
    elif shape == "tangent_ogive":
        rho_t = (R ** 2 + L ** 2) / (2 * R)                       # [N13 A.2]
        f = lambda xl: np.sqrt(np.maximum(rho_t ** 2 - (L - np.asarray(xl, float)) ** 2, 0.0)) + R - rho_t   # A.5, kappa = 1
    elif shape == "secant_ogive":
        raise NotImplementedError("secant ogive: the transcribed [N13 A.4-A.5] text is not unambiguous; not implemented")
    elif shape == "ellipsoid":
        f = lambda xl: R * np.sqrt(np.maximum(1.0 - (1.0 - np.asarray(xl, float) / L) ** 2, 0.0))  # A.6
    elif shape == "table":
        if table is None:
            raise ValueError("table nose needs (x_over_L, radius) arrays")
        xs, rs = np.asarray(table[0], float) * L, np.asarray(table[1], float)
        f = lambda xl: np.interp(np.asarray(xl, float), xs, rs)
    else:
        raise ValueError(f"unknown nose shape {shape!r}")
    return Nose("nose", x0, length, f, shape=shape, kappa=kappa, drag_equivalent=drag_equivalent)


@dataclass
class FinSet:
    """Trapezoidal fins. `x_root_le` = station of the root-chord leading edge; `sweep_x` = x_t, distance along the
    root chord from root LE to tip LE; `semispan` = s measured from the body surface; `thickness` = t (flat plate
    for the normal-force model)."""
    n: int
    root_chord: float
    tip_chord: float
    semispan: float
    sweep_x: float
    x_root_le: float
    thickness: float = 0.0
    profile: str = "rectangular"     # 'rectangular' | 'rounded' | 'airfoil' ([N13 3.4.4])
    roll_angle: float = 0.0

    # derived planform quantities
    @property
    def area(self) -> float:
        return 0.5 * (self.root_chord + self.tip_chord) * self.semispan

    @property
    def aspect_ratio(self) -> float:
        """A = 2 s^2 / A_fin ([N13 p.24, 3.35]); equals the 'aspect ratio of the exposed fin' pair of [B67 3-6]."""
        return 2.0 * self.semispan ** 2 / self.area

    @property
    def midchord_sweep(self) -> float:
        cr, ct, xt, s = self.root_chord, self.tip_chord, self.sweep_x, self.semispan
        return math.atan(((xt + 0.5 * ct) - 0.5 * cr) / s)

    @property
    def le_sweep(self) -> float:
        return math.atan(self.sweep_x / self.semispan)

    @property
    def mac(self) -> float:
        cr, ct = self.root_chord, self.tip_chord
        return 2.0 / 3.0 * (cr * cr + ct * ct + cr * ct) / (cr + ct)       # [B67 3-24]

    @property
    def x_mac_le(self) -> float:
        cr, ct = self.root_chord, self.tip_chord
        return self.sweep_x / 3.0 * (cr + 2 * ct) / (cr + ct)               # [N13 3.34] first term

    @property
    def y_mac(self) -> float:
        cr, ct = self.root_chord, self.tip_chord
        return self.semispan / 3.0 * (cr + 2 * ct) / (cr + ct)              # [B67 3-26]


@dataclass
class Vehicle:
    """Aerodynamic geometry: body components in order from the nose, plus fin sets."""
    components: list
    fins: list = field(default_factory=list)
    reference_area: Optional[float] = None
    base_exit_area: float = 0.0          # nozzle exit area subtracted from base area while thrusting ([N13 p.50])
    roughness_m: float = 0.0             # surface roughness height Rs (0 = hydraulically smooth)
    parasitic: list = field(default_factory=list)   # (length, r_ext, r_int) launch lugs / pins

    def __post_init__(self):
        if not self.components or self.components[0].kind != "nose":
            raise ValueError("first component must be the nose")
        x = self.components[0].x0
        for c in self.components:
            if abs(c.x0 - x) > 1e-9:
                raise ValueError(f"component {c.kind} starts at {c.x0}, expected {x}: components must be contiguous")
            x += c.length
        for a, b in zip(self.components[:-1], self.components[1:]):
            if abs(a.r_aft - b.r_fore) > 1e-9:
                raise ValueError("body radius must be continuous between components ([B67] 3.21 requires it)")
        if self.reference_area is None:
            rmax = max(max(c.r_fore, c.r_aft) for c in self.components)
            self.reference_area = math.pi * rmax ** 2

    @property
    def length(self) -> float:
        c = self.components[-1]
        return c.x0 + c.length

    @property
    def reference_diameter(self) -> float:
        return 2.0 * math.sqrt(self.reference_area / math.pi)

    def mean_radius(self, a: float, b: float) -> float:
        """Mean body radius over stations [a, b] (cumulative-integral table, built once)."""
        if not hasattr(self, "_rcum"):
            xs = np.linspace(self.components[0].x0, self.length, 4001)
            rs = np.array([self.radius_at(float(x)) for x in xs])
            cum = np.concatenate([[0.0], np.cumsum(0.5 * (rs[1:] + rs[:-1]) * np.diff(xs))])
            self._rcum = (xs, cum)
        xs, cum = self._rcum
        return float((np.interp(b, xs, cum) - np.interp(a, xs, cum)) / (b - a))

    def radius_at(self, x: float) -> float:
        for c in self.components:
            if c.x0 - 1e-12 <= x <= c.x0 + c.length + 1e-12:
                return float(c.radius(np.array([x - c.x0]))[0])
        raise ValueError(f"station {x} outside body")


# --------------------------------------------------------------------------------------------------
# Normal force and centre of pressure
# --------------------------------------------------------------------------------------------------

def fin_cp_fraction(fin: FinSet, mach: float) -> float:
    """Chordwise CP position in units of MAC behind the MAC leading edge. 0.25 for M <= 0.5; [N13 3.35] for M >= 2
    (A = 2 s^2/A_fin); quintic p(M) between ([N13 3.36]) with p(.5)=.25, p'(.5)=0, p(2)=f(2), p'(2)=f'(2),
    p''(2)=p'''(2)=0. Niskanen gives the constraints, not the coefficients; the polynomial is solved here."""
    if mach <= 0.5:
        return 0.25
    A = fin.aspect_ratio

    def f(m):
        b = math.sqrt(m * m - 1.0)
        return (A * b - 0.67) / (2 * A * b - 1.0)

    def df(m, h=1e-6):
        return (f(m + h) - f(m - h)) / (2 * h)

    if mach >= 2.0:
        return f(mach)
    # solve for polynomial coefficients c0..c5 of p(M)
    M1, M2 = 0.5, 2.0
    rows, rhs = [], []

    def row(m, order):
        return [math.perm(k, order) * m ** (k - order) if k >= order else 0.0 for k in range(6)]

    rows += [row(M1, 0), row(M1, 1), row(M2, 0), row(M2, 1), row(M2, 2), row(M2, 3)]
    # [N13 3.36] sets p''(2) = p'''(2) = 0
    rhs += [0.25, 0.0, f(M2), df(M2), 0.0, 0.0]
    c = np.linalg.solve(np.array(rows), np.array(rhs))
    return float(sum(c[k] * mach ** k for k in range(6)))


def fin_cp_station(fin: FinSet, mach: float) -> float:
    return fin.x_root_le + fin.x_mac_le + fin_cp_fraction(fin, mach) * fin.mac


def _fin_cna_subsonic_one(fin: FinSet, mach: float, aref: float) -> float:
    """(C_N_alpha)_1, one fin, [B67 3-6] with Gothert beta = sqrt(1-M^2)."""
    beta = math.sqrt(1.0 - mach * mach)
    A = fin.aspect_ratio
    cg = math.cos(fin.midchord_sweep)
    return 2 * math.pi * A * (fin.area / aref) / (2.0 + math.sqrt(4.0 + (beta * A / cg) ** 2))


def busemann_K(mach: float, gamma: float = GAMMA_AIR):
    """First, second, third order Busemann coefficients, [B67 3-7] (thesis form, with the -12 M^2 term in K3, which
    Niskanen's text layer omits)."""
    m2 = mach * mach
    b2 = m2 - 1.0
    b = math.sqrt(b2)
    k1 = 2.0 / b
    k2 = ((gamma + 1) * m2 * m2 - 4.0 * b2) / (4.0 * b ** 4)
    k3 = ((gamma + 1) * mach ** 8 + (2 * gamma ** 2 - 7 * gamma - 5) * mach ** 6 + 10 * (gamma + 1) * m2 * m2
          - 12.0 * m2 + 8.0) / (6.0 * b ** 7)
    return k1, k2, k3


def _fin_cna_supersonic_one(fin: FinSet, mach: float, aref: float, nstrips: int = 400,
                            tip_correction: bool = True) -> float:
    """Supersonic (C_N_alpha)_1 per fin: Busemann strips on a flat plate (lower surface eta = +alpha, upper -alpha),
    d(C_L)/d(alpha) at alpha -> 0, from [B67 3-7, App. A eqs 1-16]: net strip pressure coefficient = 2 K1 alpha.
    Strip portions behind the tip Mach cone carry half the pressure coefficient ([B67 App. A p.84]). Requires a
    supersonic leading edge."""
    beta = math.sqrt(mach * mach - 1.0)
    if beta <= math.tan(fin.le_sweep):
        raise ValidityError(
            f"fin leading edge is subsonic at M={mach} (beta={beta:.3f} <= tan(LE sweep)={math.tan(fin.le_sweep):.3f}); "
            "Busemann strip theory ([B67] App. A) is not applicable")
    s, cr, ct, xt = fin.semispan, fin.root_chord, fin.tip_chord, fin.sweep_x
    y = (np.arange(nstrips) + 0.5) / nstrips * s
    dy = s / nstrips
    le = xt * y / s
    chord = cr + (ct - cr) * y / s
    te = le + chord
    if tip_correction:
        cone = xt + beta * (s - y)                 # trace of the tip-LE Mach cone on the planform
        start = np.maximum(le, cone)
        lw = np.clip(te - start, 0.0, None)
    else:
        lw = np.zeros_like(y)
    eff = chord - 0.5 * lw                          # half pressure coefficient behind the cone
    k1, _, _ = busemann_K(mach)
    return float(np.sum(2.0 * k1 * eff * dy) / aref)


def _interference(fin: FinSet, veh: Vehicle) -> float:
    """K_T(B) = 1 + r_t/(s + r_t) [N13 3.56]; r_t = body radius at the root-chord midpoint."""
    rt = veh.radius_at(fin.x_root_le + 0.5 * fin.root_chord)
    return 1.0 + rt / (fin.semispan + rt)


_MULTIFIN = {1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: 0.948, 6: 0.913, 7: 0.854, 8: 0.810}   # [N13 3.54]


def _n_fin_factor(fin: FinSet) -> float:
    n = fin.n
    mult = _MULTIFIN.get(n, 0.750)
    if n >= 3:
        s2 = n / 2.0                                   # [N13 3.53]
    else:
        s2 = sum(math.sin(2 * math.pi * k / n + fin.roll_angle) ** 2 for k in range(1, n + 1))
    return s2 * mult


def _fin_terms(fin: FinSet, veh: Vehicle, mach: float, allow_transonic: bool):
    """Return (CNalpha_total_for_this_finset, x_cp_station, flags)."""
    aref = veh.reference_area
    k = _interference(fin, veh)
    nf = _n_fin_factor(fin)
    # supersonic lower bound: supersonic LE
    m_le = math.sqrt(1.0 + math.tan(fin.le_sweep) ** 2) * 1.0001
    m_sup_lo = max(1.2, m_le)
    flags = {"transonic_interpolated": False}

    def sub(m):
        return nf * k * _fin_cna_subsonic_one(fin, m, aref), fin_cp_station(fin, m)

    def sup(m):
        return nf * k * _fin_cna_supersonic_one(fin, m, aref), fin_cp_station(fin, m)

    if mach <= MACH_SUB_MAX:
        c, x = sub(mach)
    elif mach >= m_sup_lo:
        c, x = sup(mach)
    else:
        if not allow_transonic:
            raise ValidityError(
                f"M={mach}: fin normal force is not valid between M={MACH_SUB_MAX} (Barrowman subsonic) and "
                f"M={m_sup_lo:.3f} (supersonic leading edge); pass allow_transonic=True for the flagged interpolation")
        c1, x1 = sub(MACH_SUB_MAX)
        c2, x2 = sup(m_sup_lo)
        w = (mach - MACH_SUB_MAX) / (m_sup_lo - MACH_SUB_MAX)
        c, x = (1 - w) * c1 + w * c2, (1 - w) * x1 + w * x2
        flags["transonic_interpolated"] = True
    return c, x, flags


@dataclass
class StaticAero:
    mach: float
    alpha: float
    cn: float              # normal force coefficient at alpha (reference area)
    cn_alpha: float        # cn / alpha (per rad) at this alpha; the alpha -> 0 slope when alpha = 0
    x_cp: float            # station from nose tip
    body_cna: float
    fin_cna: float
    transonic_interpolated: bool
    body_lift_cn: float


def static_aero(veh: Vehicle, mach: float, alpha: float = 0.0, body_lift: bool = True,
                allow_transonic: bool = False) -> StaticAero:
    """Normal-force coefficient, slope and CP station at Mach `mach` and angle of attack `alpha` (rad).

    Slender-body components follow [B67 3-66, 3-89] / [N13 3.19, 3.28] with the sin(alpha) kept; the sum is the
    moment sum [N13 3.29]. Fins add their linear slope times sin(alpha) (their local incidence at the roll angle
    is already included in the N/2 factor). The Galejs body-lift term K (A_plan/A_ref) sin^2(alpha) [N13 3.26] adds
    to the normal force at the planform centroid [N13 3.27] when `body_lift`.
    """
    if mach < 0.0:
        raise ValueError("mach must be >= 0")
    if abs(alpha) > math.radians(90):
        raise ValidityError("alpha beyond 90 deg")
    aref = veh.reference_area
    sa = math.sin(alpha) if alpha != 0.0 else 1.0     # alpha = 0: use the slopes (CP in the linear limit)
    terms = []                      # (CN, station)
    body_cna = 0.0
    lift_cn = 0.0
    for c in veh.components:
        a0 = math.pi * c.r_fore ** 2
        a1 = math.pi * c.r_aft ** 2
        da = a1 - a0
        if abs(da) > 1e-15:
            cna = 2.0 / aref * da                                   # [B67 3-66], [N13 3.19]
            xb = c.x0 + (c.length * a1 - c.volume()) / da          # [N13 3.28]
            terms.append((cna * sa, xb))
            body_cna += cna
        if body_lift and alpha != 0.0:
            cl = GALEJS_K * c.planform_area() / aref * sa * sa
            if cl != 0.0:
                terms.append((cl, c.planform_centroid()))
                lift_cn += cl
    fin_cna = 0.0
    trans = False
    for f in veh.fins:
        c, x, fl = _fin_terms(f, veh, mach, allow_transonic)
        terms.append((c * sa, x))
        fin_cna += c
        trans = trans or fl["transonic_interpolated"]
    cn_sum = sum(t[0] for t in terms)
    if cn_sum == 0.0:
        raise ValidityError("zero normal force: centre of pressure undefined")
    xcp = sum(t[0] * t[1] for t in terms) / cn_sum
    if alpha != 0.0:
        return StaticAero(mach, alpha, cn_sum, cn_sum / alpha, xcp, body_cna, fin_cna, trans, lift_cn)
    return StaticAero(mach, alpha, 0.0, body_cna + fin_cna, xcp, body_cna, fin_cna, trans, 0.0)


# --------------------------------------------------------------------------------------------------
# Drag build-up (zero angle of attack) [N13 3.4, App. B]; Barrowman 4.x where stated
# --------------------------------------------------------------------------------------------------

def cf_flat_plate(re: float, mach: float, roughness_over_length: float = 0.0, model: str = "niskanen") -> float:
    """Compressible skin-friction coefficient for a fully turbulent boundary layer.

    model='niskanen' [N13 3.78-3.84]: Cf = 1/(1.50 ln Re - 5.6)^2 (smooth), roughness-limited
    Cf = 0.032 (Rs/L)^0.2 above Re_crit = 51 (Rs/L)^-1.039, Cf = 1.48e-2 for Re < 1e4; compressibility
    Cf (1 - 0.1 M^2) (M < 1) and Cf/(1+0.15 M^2)^0.58 (M > 1; roughness-limited Cf/(1+0.18 M^2), never below the
    smooth turbulent value).
    model='barrowman' [B67 4-6, 4-9, 4-10, 4-12, 4-13]: Cf = 1/(3.46 log10 Re - 5.6)^2 - 1700/Re (Re > 5e5), with
    0.09 (smooth) / 0.12 (rough) subsonic factors. Not applicable below Re = 5e5 (raises).
    """
    if re <= 0:
        raise ValidityError("Re must be positive")
    rs_l = roughness_over_length
    if model == "niskanen":
        if re < 1e4:
            cf_s = 1.48e-2
        else:
            cf_s = 1.0 / (1.50 * math.log(re) - 5.6) ** 2
        rough = False
        cf = cf_s
        if rs_l > 0.0:
            re_crit = 51.0 * rs_l ** -1.039
            if re > re_crit:
                cf = 0.032 * rs_l ** 0.2
                rough = True
        if mach < 1.0:
            return cf * (1.0 - 0.1 * mach ** 2)
        smooth_c = cf_s / (1.0 + 0.15 * mach ** 2) ** 0.58
        if rough:
            return max(cf / (1.0 + 0.18 * mach ** 2), smooth_c)
        return smooth_c
    if model == "barrowman":
        if re < 5e5:
            raise ValidityError("Barrowman 4-6 needs Re > 5e5")
        cf_s = 1.0 / (3.46 * math.log10(re) - 5.6) ** 2 - 1700.0 / re
        cf = cf_s
        rough = False
        if rs_l > 0.0 and re > 51.0 * rs_l ** -1.039:
            cf = 0.032 * rs_l ** 0.2
            rough = True
        if mach < 1.0:
            return cf * (1.0 - (0.12 if rough else 0.09) * mach ** 2)
        smooth_c = cf_s / (1.0 + 0.15 * mach ** 2) ** 0.58
        return max(cf / (1.0 + 0.18 * mach ** 2), smooth_c) if rough else smooth_c
    raise ValueError(model)


def _cd_stag(mach: float) -> float:
    """[N13 B.1, B.2] pressure drag of a blunt cylinder face, referenced to its frontal area."""
    if mach < 1.0:
        q = 1.0 + mach ** 2 / 4.0 + mach ** 4 / 40.0
    else:
        q = 1.84 - 0.76 / mach ** 2 + 0.166 / mach ** 4 + 0.035 / mach ** 6
    return 0.85 * q


def _cd_cone_pressure(mach: float, fn: float, joint_cd0: float) -> float:
    """Nose-cone pressure drag, referenced to the nose base area, [N13 3.86, 3.87, B.2-B.6]."""
    eps = math.atan(1.0 / (2.0 * fn))
    se = math.sin(eps)

    def b4(m):
        return 2.1 * se ** 2 + 0.5 * se / math.sqrt(m * m - 1.0)

    cd1 = 1.0 * se                                          # B.6
    slope1 = 4.0 / (GAMMA_AIR + 1.0) * (1.0 - 0.5 * cd1)    # B.5
    if mach >= 1.3:
        return b4(mach)
    if mach >= 1.0:
        # quadratic through CD(1) = B.6, CD'(1) = B.5, CD(1.3) = B.4
        c1 = b4(1.3)
        a2 = (c1 - cd1 - slope1 * 0.3) / 0.09
        d = mach - 1.0
        return cd1 + slope1 * d + a2 * d * d
    a = cd1 - joint_cd0
    if a <= 0.0 or joint_cd0 >= cd1:
        return joint_cd0
    b = slope1 / a
    return a * mach ** b + joint_cd0                        # [N13 3.87]


def _cd_nose_pressure(nose: Nose, mach: float) -> float:
    """Referenced to nose base area. Cone and ogives only: other shapes need Stoney's data curves (not held)."""
    fn = nose.length / (2.0 * nose.r_aft)
    phi = math.atan(nose.aft_slope())
    cd0 = 0.8 * math.sin(phi) ** 2                           # [N13 3.86]
    kind = nose.shape
    if kind == "table":
        kind = nose.drag_equivalent
        if kind is None:
            raise ValidityError("tabulated nose needs drag_equivalent='cone' or 'tangent_ogive'")
    if kind not in ("cone", "tangent_ogive", "secant_ogive"):
        raise NotImplementedError(
            f"nose pressure drag for shape {kind!r} needs Stoney's data curves ([N13 B.3]), not held")
    if mach <= 0.8 and kind != "cone":
        return cd0
    cd = _cd_cone_pressure(mach, fn, cd0)
    if kind in ("tangent_ogive", "secant_ogive"):
        k = 1.0 if kind == "tangent_ogive" else nose.kappa
        if mach > 1.0:
            return (0.72 * (k - 0.5) ** 2 + 0.82) * cd        # [N13 B.8]
        return cd
    return cd


def _cd_base(mach: float) -> float:
    """[N13 3.94] (from Hoerner-type data via Niskanen's ref [18]): referenced to base area."""
    return 0.12 + 0.13 * mach ** 2 if mach < 1.0 else 0.25 / mach


def _cd_fin_le_perp(mach: float) -> float:
    """[N13 3.89] after [B67], rounded leading edge, referenced to fin frontal area, flow normal to the edge."""
    if mach < 0.9:
        return (1.0 - mach ** 2) ** -0.417 - 1.0
    if mach < 1.0:
        return 1.0 - 1.785 * (mach - 0.9)
    return 1.214 - 0.502 / mach ** 2 + 0.1095 / mach ** 4


@dataclass
class DragBreakdown:
    mach: float
    reynolds: float
    friction: float
    nose_pressure: float
    transition_pressure: float
    fin_pressure: float
    base: float
    parasitic: float

    @property
    def total(self) -> float:
        return (self.friction + self.nose_pressure + self.transition_pressure + self.fin_pressure + self.base
                + self.parasitic)

    @property
    def total_without_base(self) -> float:
        return self.total - self.base


def drag_coefficient(veh: Vehicle, mach: float, reynolds: float, powered: bool = False,
                     cf_model: str = "niskanen") -> DragBreakdown:
    """Zero-angle-of-attack drag coefficient (reference area = veh.reference_area), [N13 3.75, 3.85-3.97].

    `reynolds` is based on total body length. Fully turbulent boundary layer everywhere ([N13 p.43]).
    The boat-tail slope effect on base pressure is neglected, as in [N13]; powered flight only subtracts the
    nozzle exit area from the base area ([N13 p.50]). This is a model-rocket heuristic with no plume physics:
    for liquid engines it is UNVALIDATED.
    """
    aref = veh.reference_area
    L = veh.length
    rs_l = veh.roughness_m / L if veh.roughness_m > 0 else 0.0
    cf = cf_flat_plate(reynolds, mach, rs_l, cf_model)
    # skin friction (3.85)
    a_body = sum(c.wetted_area() for c in veh.components)
    fb = L / veh.reference_diameter
    fin_corr = 0.0
    for f in veh.fins:
        fin_corr += (1.0 + 2.0 * f.thickness / f.mac) * 2.0 * f.n * f.area
    friction = cf * ((1.0 + 1.0 / (2.0 * fb)) * a_body + fin_corr) / aref

    nose_p = 0.0
    trans_p = 0.0
    base_area = math.pi * veh.components[-1].r_aft ** 2
    cd_base_dot = _cd_base(mach)
    for c in veh.components:
        if c.kind == "nose":
            nose_p += _cd_nose_pressure(c, mach) * math.pi * c.r_aft ** 2 / aref
        elif c.kind == "transition":
            a0, a1 = math.pi * c.r_fore ** 2, math.pi * c.r_aft ** 2
            if a1 > a0:                       # shoulder: nose-like, area = difference ([N13 p.48])
                trans_p += _cd_cone_pressure(mach, c.length / (2.0 * c.r_aft), 0.0) * (a1 - a0) / aref
            elif a1 < a0:                     # boattail (3.88)
                gam = c.length / (2.0 * (c.r_fore - c.r_aft))
                if gam < 1.0:
                    fac = 1.0
                elif gam < 3.0:
                    fac = (3.0 - gam) / 2.0
                else:
                    fac = 0.0
                # (CD)_pressure = (A_base/A_boattail) * CD_base * fac, referenced to boattail area; convert to Aref:
                # A_boattail * [A_base/A_boattail ...] = A_base * CD_base * fac
                trans_p += fac * cd_base_dot * a1 / aref
    # fins (3.89-3.93), reference = frontal area N t s
    fin_p = 0.0
    for f in veh.fins:
        a_front = f.n * f.thickness * f.semispan
        if a_front == 0.0:
            continue
        if f.profile == "rectangular":
            le = _cd_stag(mach)
        elif f.profile in ("rounded", "airfoil"):
            le = _cd_fin_le_perp(mach)
        else:
            raise ValueError(f.profile)
        le *= math.cos(f.le_sweep) ** 2
        te = {"rectangular": 1.0, "rounded": 0.5, "airfoil": 0.0}[f.profile] * cd_base_dot
        fin_p += (le + te) * a_front / aref
    base_a = base_area - (veh.base_exit_area if powered else 0.0)
    if base_a < 0.0:
        raise ValidityError("nozzle exit area exceeds base area")
    base = cd_base_dot * base_a / aref
    # parasitic (3.95, 3.96)
    par = 0.0
    for (l, r_ext, r_int) in veh.parasitic:
        d = 2.0 * r_ext
        a_par = math.pi * r_ext ** 2 - math.pi * r_int ** 2 * max(1.0 - l / d, 0.0)
        par += max(1.3 - 0.3 * l / d, 1.0) * _cd_stag(mach) * a_par / aref
    return DragBreakdown(mach, reynolds, friction, nose_p, trans_p, fin_p, base, par)


def pitch_damping_moment_coeff(veh: Vehicle, x_cg: float, omega: float, v: float) -> float:
    """Rough pitch-damping coefficient magnitude of [N13 3.58-3.60]: body portions fore and aft of the CG
    (C = 0.55 l^4 r_t omega^2/(A_ref d v^2)) plus fins (0.6 N A_fin xi^3 omega^2 /(A_ref d v^2), N <= 4).
    Source calls it a rough estimate (notable only near apogee). Opposes the pitch rate."""
    if v <= 0:
        return 0.0
    d = veh.reference_diameter
    aref = veh.reference_area
    tot = 0.0
    # body: fore and aft portions, average radius
    for (a, b) in ((0.0, x_cg), (x_cg, veh.length)):
        l = b - a
        if l <= 0:
            continue
        rt = veh.mean_radius(a, b)
        tot += 0.55 * l ** 4 * rt / (aref * d)
    for f in veh.fins:
        xi = abs(fin_cp_station(f, 0.0) - x_cg)
        tot += 0.6 * min(f.n, 4) * f.area * xi ** 3 / (aref * d)
    return tot * omega ** 2 / v ** 2
