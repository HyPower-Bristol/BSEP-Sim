# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""2-propanol (IPA) thermodynamic properties from the EEoS-NN fundamental equation of state of
Scalabrin and Stringari, J. Phys. Chem. Ref. Data 38, 127-170 (2009), doi:10.1063/1.3112608.

Stated validity: 280-600 K, p <= 50 MPa (paper s6.2); not recommended near the critical point.
The liquid from 255 to 280 K follows the handbook equations of Perry's Chemical Engineers' Handbook, 8th ed. (2008), Tables 2-32 and 2-153, scaled to
meet the equation of state at 280 K (`_state_cold`, docs/models/props-ipa.md). Vapour pressure there is that of the equation of state.
Equation numbers below refer to that paper. Outside the validity range every public function
raises unless allow_extrapolation=True, and then the result is flagged by the caller.

Derivatives of the Helmholtz energy are taken numerically: first derivatives by complex step
(exact to round-off), second derivatives by central differences of complex-step first derivatives.
Verified against the paper's own Tables 26-27 (tests/test_props_ipa.py).
"""

from __future__ import annotations

import cmath
import functools
import math
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq, fsolve

R = 8.314472            # J/(mol K), paper s6.1 (Mohr and Taylor 2005)
M = 60.096e-3           # kg/mol, Table 1
TC, PC, RHOC = 508.3, 4.764e6, 271.0   # K, Pa, kg/m3 (Table 1): PR basic-equation inputs
OMEGA = 0.667714        # Table 1
T_MIN, T_MAX, P_MAX = 280.0, 600.0, 50e6
T_COLD = 255.0                         # K, the liquid between here and T_MIN is joined on from handbook equations
COLD_NOTE = "IPA below 280 K follows handbook equations joined to the main property model at 280 K. UNVALIDATED below 273 K"
# Perry, 8th ed.: Table 2-32 (density, kmol/m3, 185.26 to 508.3 K) and Table 2-153 (heat capacity, J/(kmol K), 185.26 to 355.3 K)
_RHO_COLD = (1.1799, 0.2644, 508.3, 0.24653)
_CP_COLD = (471710.0, -4172.1, 14.745, -0.0144)

# Peng-Robinson basic equation, Eqs. (19)-(23), (26)
_C1, _C2, _C3 = 0.37464, 1.54226, -0.26992
_K = _C1 + _C2 * OMEGA + _C3 * OMEGA ** 2
_B = 0.07780 * R * TC / PC                       # m3/mol
_ACOEF = 0.45724 * (R * TC) ** 2 / PC            # Pa m6/mol2, times alpha(Tr)

# Neural network shape functions, Eqs. (27)-(35), Table 17
_BETA = 0.01
_AMIN, _AMAX = 0.05, 0.95
_VMIN = np.array([184.7, 0.0])      # T [K], rho [mol/L]
_VMAX = np.array([1000.0, 16.0])
_WMIN = np.array([0.7, 0.7])        # theta, phi
_WMAX = np.array([1.3, 1.3])
_WIJ = np.array([   # rows i = 1..3 (T, rho, bias1), columns j = 1..7
    [-3.8637901e4, -2.5020396e2, -2.4944556e2, 3.5098474e2, -1.2492607e3, -7.4828584e2, 3.1451497e2],
    [-1.2974242e4, -1.4376269e2, -1.6541755e2, 4.4106993e1, -4.1265840e2, -7.3512844e1, -6.2072798e2],
    [8.6907251e3, 1.1801736e2, 1.2340248e2, -7.9568092e1, 4.5591762e3, -5.8022350e1, 9.3381448e2],
])
_WJK = np.array([   # rows j = 1..8 (8 = bias2), columns k = 1..2 (theta, phi)
    [1.1428544, 2.6297001e4],
    [-6.8098574e3, 1.2440510e3],
    [5.0337434e3, 2.0046389e2],
    [-1.8357513e3, -9.2114177e2],
    [-2.2821420e3, 4.1913229e3],
    [6.7630984e2, -1.4279916e4],
    [7.0514476e3, -7.1034481e3],
    [-2.5460679e3, 3.8584896e3],
])

# Ideal-gas heat capacity, Eq. (53), Table 15
_F = np.array([4.15473, 1.28915e1, 4.54092, 2.90755, 6.54520])
_G = np.array([np.nan, 1.73544e3, 4.02984e2, 9.26287e2, 4.46676e3])


def _g(z):
    return np.arctan(_BETA * z) / math.pi + 0.5


def shape_functions(T, rho_molL):
    """theta, phi of Eqs. (17)-(18) from the NN (inputs T in K and density in mol/L)."""
    u = (_AMAX - _AMIN) / (_VMAX - _VMIN)
    U = [u[0] * (T - _VMIN[0]) + _AMIN, u[1] * (rho_molL - _VMIN[1]) + _AMIN, 1.0]
    H = [_g(U[0] * _WIJ[0, j] + U[1] * _WIJ[1, j] + U[2] * _WIJ[2, j]) for j in range(7)] + [1.0]
    s = (_AMAX - _AMIN) / (_WMAX - _WMIN)
    out = []
    for k in range(2):
        S = _g(sum(H[j] * _WJK[j, k] for j in range(8)))
        out.append((S - _AMIN) / s[k] + _WMIN[k])
    return out[0], out[1]


def _a0r(T0, rho0):
    """PR residual Helmholtz energy, Eq. (26); rho0 in mol/m3."""
    a = _ACOEF * (1 + _K * (1 - np.sqrt(T0 / TC))) ** 2
    br = _B * rho0
    return -np.log(1 - br) + a / (R * T0 * 2 * math.sqrt(2) * _B) * \
        np.log((1 + (1 - math.sqrt(2)) * br) / (1 + (1 + math.sqrt(2)) * br))


def alpha_r(T, rho):
    """Reduced residual Helmholtz energy a^R(T, rho), Eqs. (2), (15)-(18); rho in mol/m3."""
    if _scalar(T, rho):
        try:
            return _alpha_r_scalar(complex(T) if isinstance(T, complex) else float(T), complex(rho) if isinstance(rho, complex) else float(rho))
        except (ValueError, ZeroDivisionError, OverflowError):
            pass                  # outside the domain of log / sqrt for reals: the numpy path returns nan or inf as before
    theta, phi = shape_functions(T, rho * 1e-3)
    return _a0r(T / theta, rho * phi)


def alpha_ig(T, rho):
    """Reduced ideal-gas Helmholtz energy, Eq. (52) with Eq. (53), up to the constants a1 + a2/T and
    ln(1/rho0), which only shift h and s and are fixed by the reference state (see _REF)."""
    f1, f, g = _F[0], _F[1:], _G[1:]
    return np.log(rho) - (f1 - 1) * np.log(T) + \
        sum(fi * np.log(np.exp(gi / T) - 1) - fi * gi / T for fi, gi in zip(f, g))


# Reference state (paper s6.1): saturated liquid at 273.15 K has h = 200 kJ/kg, s = 1 kJ/(kg K).
# Set by _set_reference() on first use; stored as the integration constants c0 + c1/T of a^ig.
_REF = {"c0": 0.0, "c1": 0.0, "set": False}


# Scalar fast path (the EOS is evaluated about a million times in a cooling march): the same expressions as shape_functions, _a0r,
# alpha_r and alpha_ig in plain Python floats and complex numbers (math / cmath) in place of numpy scalars. Same operations in the same
# order; values agree with the numpy path to about 1e-12 relative at the densest liquid states and to round-off elsewhere (tests/test_props_ipa.py::test_scalar_fast_path).
_S2 = math.sqrt(2.0)
_UT = (_AMAX - _AMIN) / (_VMAX[0] - _VMIN[0])
_UR = (_AMAX - _AMIN) / (_VMAX[1] - _VMIN[1])
_VT0, _VR0 = float(_VMIN[0]), float(_VMIN[1])
_UT, _UR = float(_UT), float(_UR)
_WI = [[float(v) for v in r] for r in _WIJ]
_WK = [[float(v) for v in r] for r in _WJK]
_SK = [float((_AMAX - _AMIN) / (_WMAX[k] - _WMIN[k])) for k in range(2)]
_WM = [float(_WMIN[k]) for k in range(2)]
_FF, _GG = [float(v) for v in _F[1:]], [float(v) for v in _G[1:]]
_F1 = float(_F[0])


def _gs(z):
    return (cmath.atan(_BETA * z) if isinstance(z, complex) else math.atan(_BETA * z)) / math.pi + 0.5


def _alpha_r_scalar(T, rho):
    cx = isinstance(T, complex) or isinstance(rho, complex)
    lg, sq = (cmath.log, cmath.sqrt) if cx else (math.log, math.sqrt)
    r = rho * 1e-3
    U0 = _UT * (T - _VT0) + _AMIN
    U1 = _UR * (r - _VR0) + _AMIN
    H = [_gs(U0 * _WI[0][j] + U1 * _WI[1][j] + 1.0 * _WI[2][j]) for j in range(7)] + [1.0]
    sh = []
    for k in range(2):
        a = 0
        for j in range(8):
            a += H[j] * _WK[j][k]
        sh.append((_gs(a) - _AMIN) / _SK[k] + _WM[k])
    T0, rho0 = T / sh[0], rho * sh[1]
    a0 = _ACOEF * (1 + _K * (1 - sq(T0 / TC))) ** 2
    br = _B * rho0
    return -lg(1 - br) + a0 / (R * T0 * 2 * math.sqrt(2) * _B) * lg((1 + (1 - _S2) * br) / (1 + (1 + _S2) * br))


def _alpha_scalar(T, rho):
    """alpha_ig + c0 + c1/T + alpha_r for scalar T, rho (float or complex)."""
    cx = isinstance(T, complex) or isinstance(rho, complex)
    lg, ex = (cmath.log, cmath.exp) if cx else (math.log, math.exp)
    ig = 0
    for fi, gi in zip(_FF, _GG):
        ig += fi * lg(ex(gi / T) - 1) - fi * gi / T
    return lg(rho) - (_F1 - 1) * lg(T) + ig + _REF["c0"] + _REF["c1"] / T + _alpha_r_scalar(T, rho)


_FAST = True      # False: the numpy path everywhere (reference for tests/test_props_ipa.py::test_scalar_fast_path)


def _scalar(*v):
    return _FAST and all(isinstance(x, (int, float, complex)) for x in v)      # numpy float64 / complex128 scalars subclass these; arrays do not


def _alpha(T, rho):
    if _scalar(T, rho):
        try:
            return _alpha_scalar(complex(T) if isinstance(T, complex) else float(T), complex(rho) if isinstance(rho, complex) else float(rho))
        except (ValueError, ZeroDivisionError, OverflowError):
            pass
    return alpha_ig(T, rho) + _REF["c0"] + _REF["c1"] / T + alpha_r(T, rho)


def _d1(fun, T, rho, var):
    """First derivative by complex step."""
    h = 1e-20
    if var == "T":
        return np.imag(fun(T + 1j * h * T, rho)) / (h * T)
    return np.imag(fun(T, rho + 1j * h * rho)) / (h * rho)


def _d2(fun, T, rho, v1, v2):
    """Second derivative: central difference (in v2) of the complex-step derivative in v1."""
    e = 1e-5
    if v2 == "T":
        d = e * T
        return (_d1(fun, T + d, rho, v1) - _d1(fun, T - d, rho, v1)) / (2 * d)
    d = e * rho
    return (_d1(fun, T, rho + d, v1) - _d1(fun, T, rho - d, v1)) / (2 * d)


def snap_cold(T):
    """T, or T_COLD for a temperature that is below it by rounding only (-18.15 degC + 273.15 is 254.99999999999997 K)."""
    return T_COLD if T_COLD - 1e-6 <= T < T_COLD else T


def check_cold(T):
    """T, with rounding below the limit taken off. Refuse IPA colder than the held property data, in plain words."""
    T = snap_cold(T)
    if T < T_COLD:
        raise ValueError(f"IPA at {T:.2f} K ({T - 273.15:.1f} degC) is colder than the property data held here, which start at {T_COLD:g} K ({T_COLD - 273.15:g} degC). "
                         "Warm the fuel to that temperature or more. No result is given below it")
    return T


def _check(T, p=None, allow=False):
    if allow:
        return snap_cold(T)
    T = check_cold(T)
    if not T <= T_MAX or (p is not None and p > P_MAX):
        raise ValueError(f"IPA EOS outside validity 255-600 K, <=50 MPa (T={T}, p={p}); "
                         "Scalabrin and Stringari 2009 s6.2")
    return T


def pressure(T, rho):
    """p [Pa] at T [K], molar density rho [mol/m3]: p = rho R T (1 + rho daR/drho)."""
    return rho * R * T * (1 + rho * _d1(alpha_r, T, rho, "rho"))


def pressure_slope(T, rho):
    """(p, dp/drho) at T, rho: the same two values as pressure() and dp_drho(), the first derivative of a^R computed once."""
    ar_d = _d1(alpha_r, T, rho, "rho")
    ar_dd = _d2(alpha_r, T, rho, "rho", "rho")
    return rho * R * T * (1 + rho * ar_d), R * T * (1 + 2 * rho * ar_d + rho ** 2 * ar_dd)


def dp_drho(T, rho, ar_d=None):
    if ar_d is None:
        ar_d = _d1(alpha_r, T, rho, "rho")
    ar_dd = _d2(alpha_r, T, rho, "rho", "rho")
    return R * T * (1 + 2 * rho * ar_d + rho ** 2 * ar_dd)


def density(T, p, phase=None, allow_extrapolation=False):
    """Molar density [mol/m3] at T [K], p [Pa]. With several mechanically stable roots the one of
    lowest Gibbs energy is returned unless phase='liquid' or 'vapour' is given."""
    T = _check(T, p, allow_extrapolation)
    if _cold_liquid(T, p, phase):
        return density(T_MIN, p, "liquid", allow_extrapolation) * _rho_cold(T) / _rho_cold(T_MIN)
    return _density_eos(T, p, phase)


def liquid_pressure(T, rho):
    """p [Pa] of the liquid at T [K], molar density rho [mol/m3]: the inverse of `density`, below T_MIN too, where `pressure` alone would leave the joined density."""
    T = snap_cold(T)
    return pressure(T_MIN, rho * _rho_cold(T_MIN) / _rho_cold(T)) if T_COLD <= T < T_MIN else pressure(T, rho)


def _cold_liquid(T, p, phase):
    return T_COLD <= T < T_MIN and phase not in ("vapour", "vapor") and (phase == "liquid" or p >= psat_ancillary(T))


def _rho_cold(T):
    c1, c2, c3, c4 = _RHO_COLD
    return c1 / c2 ** (1.0 + (1.0 - T / c3) ** c4)


def _cp_cold(T, over_T=False, integral=False):
    """Handbook heat capacity, J/(kmol K). integral: its antiderivative, or with over_T that of cp/T."""
    a, b, c, d = _CP_COLD
    if not integral:
        return a + b * T + c * T * T + d * T ** 3
    if over_T:
        return a * math.log(T) + b * T + c * T * T / 2 + d * T ** 3 / 3
    return a * T + b * T * T / 2 + c * T ** 3 / 3 + d * T ** 4 / 4


def _density_eos(T, p, phase=None):
    grid = np.concatenate([np.geomspace(1e-3, 3000.0, 200), np.linspace(3000.0, 16500.0, 400)[1:]])
    with np.errstate(invalid="ignore", divide="ignore"):
        f = pressure(T, grid) - p          # whole grid in one vectorised evaluation
    roots = []
    for i in range(len(grid) - 1):
        if np.isfinite(f[i]) and np.isfinite(f[i + 1]) and f[i] * f[i + 1] < 0:
            r = brentq(lambda x: pressure(T, x) - p, grid[i], grid[i + 1], xtol=1e-12, rtol=1e-14)
            if dp_drho(T, r) > 0:
                roots.append(r)
    if not roots:
        raise ValueError(f"no stable density root at T={T} K, p={p} Pa")
    if phase == "liquid":
        return max(roots)
    if phase in ("vapour", "vapor"):
        return min(roots)
    return min(roots, key=lambda r: _gibbs_rt(T, r))


def _gibbs_rt(T, rho):
    _ensure_ref()
    return _alpha(T, rho) + pressure(T, rho) / (rho * R * T)


@dataclass
class State:
    T: float        # K
    p: float        # Pa
    rho: float      # kg/m3
    u: float        # J/kg
    h: float        # J/kg
    s: float        # J/(kg K)
    cv: float       # J/(kg K)
    cp: float       # J/(kg K)
    w: float        # m/s


def state_Trho(T, rho_mol):
    """All properties at T [K], molar density [mol/m3]."""
    _ensure_ref()
    a = _alpha(T, rho_mol)
    aT = _d1(_alpha, T, rho_mol, "T")
    aTT = _d2(_alpha, T, rho_mol, "T", "T")
    arD = _d1(alpha_r, T, rho_mol, "rho")
    arDT = _d2(alpha_r, T, rho_mol, "rho", "T")
    p = rho_mol * R * T * (1 + rho_mol * arD)
    u = -R * T * T * aT
    s = R * (-T * aT - a)
    h = u + p / rho_mol
    cv = -R * (2 * T * aT + T * T * aTT)
    dpdT = rho_mol * R * (1 + rho_mol * arD + rho_mol * T * arDT)
    dpdr = dp_drho(T, rho_mol, arD)
    cp = cv + T * dpdT ** 2 / (rho_mol ** 2 * dpdr)
    # mechanically unstable state (inside the spinodal): no speed of sound
    w = math.sqrt(cp / cv * dpdr / M) if dpdr > 0 and cp / cv > 0 else float('nan')
    return State(T, p, rho_mol * M, u / M, h / M, s / M, cv / M, cp / M, w)


def state_Tp(T, p, phase=None, allow_extrapolation=False):
    T = _check(T, p, allow_extrapolation)
    if _cold_liquid(T, p, phase):
        return _state_cold(T, p, state_Tp(T_MIN, p, "liquid", allow_extrapolation))
    return state_Trho(T, density(T, p, phase, allow_extrapolation))


def _state_cold(T, p, j):
    """Liquid below T_MIN. j: the equation of state at (T_MIN, p). The handbook equations give the change with temperature and j the level, so nothing steps at T_MIN.
    cv and the speed of sound are the equation of state carried on."""
    e = state_Trho(T, _density_eos(T, p, "liquid"))
    f = j.cp / _cp_cold(T_MIN)
    rho = j.rho * _rho_cold(T) / _rho_cold(T_MIN)
    h = j.h - f * (_cp_cold(T_MIN, integral=True) - _cp_cold(T, integral=True))
    s = j.s - f * (_cp_cold(T_MIN, True, True) - _cp_cold(T, True, True))
    return State(T, p, rho, h - p / rho, h, s, e.cv, f * _cp_cold(T), e.w)


# Ancillary vapour pressure, Eq. (47), Table 11 (used only to start the saturation solve)
_PSAT_A = (-1.89913e1, 1.28986e1, -1.67499e1, 2.04326e1, -1.53832e1)
_PSAT_N = (1.10, 1.27, 2.89, 4.51, 7.34)


def psat_ancillary(T):
    tau = 1 - T / TC
    return PC * math.exp(sum(a * tau ** n for a, n in zip(_PSAT_A, _PSAT_N)) / (T / TC))


# Ancillary saturated densities, Eqs. (48)-(49), Table 11 (used only to start the solve)
_RL_A, _RL_N = (-3.5760e-2, -2.955e-3, 1.44586, -2.54731e-1), (0.003, 0.26, 0.27, 2.03)
_RV_A, _RV_N = (-5.12147e1, 8.83036e1, -4.20013e1, -8.17898), (0.588, 0.603, 0.606, 2.16)


def rhosat_ancillary(T):
    """(rho_liq, rho_vap) in mol/m3 from Eqs. (48)-(49)."""
    tau = 1 - T / TC
    rl = RHOC * math.exp(sum(a * tau ** n for a, n in zip(_RL_A, _RL_N)))
    rv = RHOC * math.exp(sum(a * tau ** n for a, n in zip(_RV_A, _RV_N)) / (T / TC))
    return rl / M, rv / M


def saturation(T, allow_extrapolation=False, _start=None):
    """(psat [Pa], rho_liq [mol/m3], rho_vap [mol/m3]): equal pressure and Gibbs energy, solved by
    Newton in (ln rho_l, ln rho_v) from the ancillary densities."""
    T = _check(T, None, allow_extrapolation)
    if T >= 507.0 and not allow_extrapolation:
        raise ValueError("saturation not computed within 1.5 K of the EOS critical point "
                         "(508.52 K, EOS not recommended there, paper s6.2)")

    def ar(r):
        return alpha_r(T, r)

    def res(x):
        rl, rv = math.exp(x[0]), math.exp(x[1])
        dl, dv = _d1(alpha_r, T, rl, "rho"), _d1(alpha_r, T, rv, "rho")
        pl = rl * R * T * (1 + rl * dl)
        pv = rv * R * T * (1 + rv * dv)
        gl = math.log(rl) + ar(rl) + pl / (rl * R * T)
        gv = math.log(rv) + ar(rv) + pv / (rv * R * T)
        return [(pl - pv) / (R * T * rl), gl - gv]

    rl0, rv0 = _start if _start is not None else rhosat_ancillary(T)
    with np.errstate(invalid="ignore"):                    # a trial density past the co-volume, the residual check below decides
        x = fsolve(res, [math.log(rl0), math.log(rv0)], xtol=1e-13, full_output=True)[0]
    rl, rv = math.exp(x[0]), math.exp(x[1])
    ok = max(abs(v) for v in res(x)) < 1e-9 and rl / rv > 1.01 \
        and dp_drho(T, rl) > 0 and dp_drho(T, rv) > 0
    if not ok and _start is None and T > 470.0:
        # near Tc: continue in temperature from a converged solution at 470 K
        _, rl, rv = saturation(470.0, True)
        for Ti in np.linspace(470.0, T, int(math.ceil((T - 470.0) / 0.5)) + 1)[1:]:
            _, rl, rv = saturation(Ti, True, (rl, rv))
        return pressure(T, rv), rl, rv
    if not ok:
        raise RuntimeError(f"saturation did not converge at T={T} K: residual {res(x)}, rho_l={rl}, rho_v={rv}")
    return pressure(T, rv), rl, rv


@functools.lru_cache(maxsize=1)
def _tsat_spline():
    T = np.concatenate([np.linspace(250.0, 490.0, 121), np.linspace(490.0, 506.9, 41)[1:]])
    lnp, st = [], None
    for Ti in T:
        ps, rl, rv = saturation(float(Ti), True, st)
        st = (rl, rv)
        lnp.append(math.log(ps))
    return CubicSpline(lnp, T), math.exp(lnp[0]), math.exp(lnp[-1])


def t_sat(p):
    """Saturation temperature [K] at p [Pa], 250 to 506.9 K: spline through `saturation`, within 1 mK of solving it directly (tested)."""
    f, lo, hi = _tsat_spline()
    if not lo <= p <= hi:
        raise ValueError(f"IPA saturation temperature held for {lo:.3g} to {hi:.4g} Pa, got {p:.4g}")
    return float(f(math.log(p)))


def _ensure_ref():
    if _REF["set"]:
        return
    _REF["set"] = True                     # constants zero during the solve below
    T0 = 273.15
    _, rl, _ = saturation(T0, allow_extrapolation=True)
    st = state_Trho(T0, rl)
    # h/(R T) shifts by c1/T * ... : with a += c0 + c1/T, u -> u - R c1, s -> s - R c0
    _REF["c1"] = ((200e3 - (st.h - st.u)) * M - st.u * M) / R   # u -> u + R c1
    _REF["c0"] = (st.s * M - 1e3 * M) / R                       # s -> s - R c0
