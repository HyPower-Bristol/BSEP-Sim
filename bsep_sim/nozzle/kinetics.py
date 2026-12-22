# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Finite-rate chemistry in the supersonic nozzle: the kinetic (recombination-lag) loss of delivered Isp.

Model. Quasi-1D steady flow of an ideal-gas mixture of H, H2, O, O2, OH, H2O, CO, CO2 (the species that make up
> 99.9 % of equilibrium LOx/alcohol products; HO2, HCO and the carbon-chain species are left out), along the actual
contour area. Unknowns u, T, p, Y_k from continuity, momentum, energy and species equations:
    du/dx = u [ -dlnA/dx - (sum h_k dY_k/dx)/(cp T) + W sum (dY_k/dx)/W_k ] / (1 - M_f^2),   M_f the frozen Mach number
    dT/dx = -(u du/dx + sum h_k dY_k/dx)/cp,   dp/dx = -rho u du/dx,   dY_k/dx = w_k W_k/(rho u)
(derived here from the four conservation relations and the ideal-gas law; checked by the limits in the tests).
Rates and thermodynamics are GRI-Mech 3.0 as printed (Smith et al., 7/30/99), read from
data/external/web-primaries/BERKELEY__gri-mech30/: 15 reactions of the H/O/C subset by their exact printed lines (CHEMKIN
units cm3 mol s, cal/mol), third-body efficiencies as printed, O+CO(+M)<=>CO2(+M) with the printed LOW constants and no
Troe fit (Lindemann), reverse rates from the equilibrium constants of the NASA-7 data (thermo30.dat).
Start state: CEA equilibrium composition and temperature at A/A* = EPS_START on the supersonic side (equilibrium to just
past the throat, the usual starting assumption), energy from the CEA chamber state with the same NASA-7 data. The
equilibrium reference is the same march with every rate multiplied by EQ_SCALE, so the efficiency
    eta_kin = (u_e + p_e/(rho_e u_e))_finite-rate / (u_e + p_e/(rho_e u_e))_equilibrium     (vacuum thrust per mass flow)
compares consistent numbers; rate_scale = 0 gives the frozen-from-start bound.
Limits (not uncertainties): GRI-Mech 3.0 is validated for 1000-2500 K, 0.01-10 atm flames; 60 bar and 3000 K are outside
it; the pressure/area field is not perturbed by the finite rates (first order; the loss is small); no HO2/HCO channels;
no source for LOx/IPA nozzle recombination is held. UNVALIDATED.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

R_U = 8.314462618          # J/(mol K)
R_CAL = 1.98720            # cal/(mol K), CHEMKIN activation energies
P0 = 101325.0
EPS_START = 1.05
EQ_SCALE = 1.0e5
SPECIES = ("H", "H2", "O", "O2", "OH", "H2O", "CO", "CO2")
ATOMS = {"H": (0, 1, 0), "H2": (0, 2, 0), "O": (0, 0, 1), "O2": (0, 0, 2), "OH": (0, 1, 1), "H2O": (0, 2, 1),
         "CO": (1, 0, 1), "CO2": (1, 0, 2)}                           # (C, H, O)
W_ATOM = (12.0107, 1.00794, 15.9994)                                     # g/mol
W = np.array([sum(n * w for n, w in zip(ATOMS[s], W_ATOM)) for s in SPECIES]) * 1e-3     # kg/mol
REACTIONS = (
    "2O+M<=>O2+M", "O+H+M<=>OH+M", "O+H2<=>H+OH", "O+CO(+M)<=>CO2(+M)", "O2+CO<=>O+CO2", "H+O2<=>O+OH",
    "2H+M<=>H2+M", "2H+H2<=>2H2", "2H+H2O<=>H2+H2O", "2H+CO2<=>H2+CO2", "H+OH+M<=>H2O+M", "OH+H2<=>H+H2O",
    "2OH<=>O+H2O", "OH+CO<=>H+CO2")
DATA = Path(__file__).resolve().parents[2] / "data" / "external" / "web-primaries" / "BERKELEY__gri-mech30"


def _thermo():
    lines = (DATA / "thermo30.dat").read_text(encoding="utf-8").splitlines()
    out = {}
    for i, ln in enumerate(lines):
        name = ln[:18].split()[0] if ln[:18].split() else ""
        if name in SPECIES and ln.rstrip().endswith("1") and name not in out:
            tl, th, tm = (float(ln[45 + 10 * k:55 + 10 * k]) for k in range(3))
            c = []
            for j in (1, 2, 3):
                c += [float(lines[i + j][15 * k:15 * k + 15]) for k in range(5) if lines[i + j][15 * k:15 * k + 15].strip()]
            out[name] = dict(tl=tl, th=th, tm=tm, hi=np.array(c[:7]), lo=np.array(c[7:14]))
    miss = set(SPECIES) - set(out)
    if miss:
        raise RuntimeError(f"thermo30.dat: species {sorted(miss)} not found")
    return out


def _parse_eff(line):
    return {k: float(v) for k, v in re.findall(r"([A-Z0-9]+)/\s*([0-9.]+)\s*/", line)}


def _stoich(side):
    d = {}
    for t in side.replace("(+M)", "").split("+"):
        if t == "M":
            continue
        m = re.match(r"(\d*)(.+)", t)
        d[m.group(2)] = d.get(m.group(2), 0) + int(m.group(1) or 1)
    return d


def _reactions():
    lines = (DATA / "grimech30.dat").read_text(encoding="utf-8").splitlines()
    out = []
    for name in REACTIONS:
        i = next(k for k, ln in enumerate(lines) if ln.startswith(name + " ") or ln.split()[:1] == [name])
        f = lines[i][len(name):].split()
        A, n, Ea = float(f[0]), float(f[1]), float(f[2])
        lhs, rhs = name.split("<=>")
        r = dict(name=name, A=A, n=n, Ea=Ea, rea=_stoich(lhs), pro=_stoich(rhs), kind="plain", eff={})
        j = i + 1
        nxt = lines[j] if j < len(lines) else ""
        if "(+M)" in name:
            low = re.search(r"LOW/\s*(\S+)\s+(\S+)\s+(\S+)/", nxt)
            r.update(kind="falloff", low=tuple(float(v) for v in low.groups()))
            nxt = lines[j + 1]
            if "TROE" in nxt:
                raise RuntimeError(f"{name}: Troe fit not implemented")
            r["eff"] = _parse_eff(nxt)
        elif "+M" in name:
            r.update(kind="third")
            r["eff"] = _parse_eff(nxt)
        if r["kind"] != "plain" and r["eff"] == {} and not name.startswith("2H+M"):
            pass
        out.append(r)
    return out


class Mechanism:
    def __init__(self):
        self.th = _thermo()
        self.rx = _reactions()
        self.nu = np.zeros((len(self.rx), len(SPECIES)))
        for i, r in enumerate(self.rx):
            for s, n in r["pro"].items():
                self.nu[i, SPECIES.index(s)] += n
            for s, n in r["rea"].items():
                self.nu[i, SPECIES.index(s)] -= n
        self.eff = np.ones((len(self.rx), len(SPECIES)))
        for i, r in enumerate(self.rx):
            for s, v in r["eff"].items():
                if s in SPECIES:
                    self.eff[i, SPECIES.index(s)] = v

    def _coef(self, k, T):
        d = self.th[SPECIES[k]]
        return d["hi"] if T >= d["tm"] else d["lo"]

    def h_molar(self, T):
        """J/mol per species."""
        out = np.empty(len(SPECIES))
        for k in range(len(SPECIES)):
            a = self._coef(k, T)
            out[k] = R_U * T * (a[0] + a[1] * T / 2 + a[2] * T ** 2 / 3 + a[3] * T ** 3 / 4 + a[4] * T ** 4 / 5 + a[5] / T)
        return out

    def cp_molar(self, T):
        out = np.empty(len(SPECIES))
        for k in range(len(SPECIES)):
            a = self._coef(k, T)
            out[k] = R_U * (a[0] + a[1] * T + a[2] * T ** 2 + a[3] * T ** 3 + a[4] * T ** 4)
        return out

    def g_molar(self, T):
        """Standard-state (1 atm) Gibbs energy J/mol."""
        out = np.empty(len(SPECIES))
        h = self.h_molar(T)
        for k in range(len(SPECIES)):
            a = self._coef(k, T)
            s = R_U * (a[0] * math.log(T) + a[1] * T + a[2] * T ** 2 / 2 + a[3] * T ** 3 / 3 + a[4] * T ** 4 / 4 + a[6])
            out[k] = h[k] - T * s
        return out

    def progress(self, T, rho, Y):
        """(forward, reverse) rates of progress per reaction, mol/(cm3 s), third-body factor included."""
        X = rho * Y / W                                   # mol/m3
        C = X * 1e-6                                      # mol/cm3
        g = self.g_molar(T)
        fw, rv = np.empty(len(self.rx)), np.empty(len(self.rx))
        ct = P0 / (R_U * T) * 1e-6                        # mol/cm3 at 1 atm
        for i, r in enumerate(self.rx):
            kf = r["A"] * T ** r["n"] * math.exp(-r["Ea"] / (R_CAL * T))
            M = float(np.dot(self.eff[i], C))
            if r["kind"] == "falloff":
                a0, n0, e0 = r["low"]
                k0 = a0 * T ** n0 * math.exp(-e0 / (R_CAL * T))
                pr = k0 * M / kf
                kf = kf * pr / (1.0 + pr)
            dn = float(self.nu[i].sum())
            kc = math.exp(-float(np.dot(self.nu[i], g)) / (R_U * T)) * ct ** dn
            pf = 1.0
            for s, n in r["rea"].items():
                pf *= C[SPECIES.index(s)] ** n
            pp = 1.0
            for s, n in r["pro"].items():
                pp *= C[SPECIES.index(s)] ** n
            m = M if r["kind"] == "third" else 1.0
            fw[i], rv[i] = kf * pf * m, kf / kc * pp * m
        return fw, rv

    def rates(self, T, rho, Y, scale=1.0):
        """Net molar production rates, mol/(m3 s)."""
        fw, rv = self.progress(T, rho, Y)
        return scale * ((fw - rv) @ self.nu) * 1e6


_MECH = None


def mechanism():
    global _MECH
    if _MECH is None:
        _MECH = Mechanism()
    return _MECH


def cea_state(pc, of, eps, dfh_source="chao_rossini_1965", fuel_T=293.15, prop=None):
    """(T_chamber, Y_chamber, T_eps, Y_eps, p_eps) on the 8 species from CEA equilibrium (RocketCEA): chamber and the
    supersonic station at area ratio eps; mole fractions renormalised over the 8 species."""
    from bsep_sim.thermochem import cea
    p = {"fuel": "IPA", "ox": "LOX", "ox_T": None, "ox_p": None, **(prop or {})}
    c, _, _ = cea._obj(dfh_source, fuel_T, 0.101325e6, p["ox_T"], p["ox_p"], p["fuel"], p["ox"])
    pcp = pc * cea.PSIA_PER_PA
    sp = c.get_SpeciesMoleFractions(Pc=pcp, MR=of, eps=eps, frozen=0)[1]
    T = c.get_Temperatures(Pc=pcp, MR=of, eps=eps, frozen=0)
    pe = pc / c.get_PcOvPe(Pc=pcp, MR=of, eps=eps, frozen=0)

    def col(i):
        x = np.array([next((sp[k][i] for k in sp if k.lstrip("*") == s), 0.0) for s in SPECIES], dtype=float)
        x = x / x.sum()
        y = x * W
        return y / y.sum()
    return T[0] * 5.0 / 9.0, col(1), T[2] * 5.0 / 9.0, col(3), pe


@dataclass
class KineticResult:
    eta: float
    f_kin: float
    f_eq: float
    f_frozen: float
    eta_frozen: float
    t_exit: float
    mach_start: float


def _march(mech, contour, u0, T0, p0, Y0, scale, eps_start, rtol=1e-7):
    from scipy.integrate import solve_ivp
    xa = np.linspace(contour.x_injector, contour.x_exit, 6000)
    ra = np.asarray(contour.radius(xa), dtype=float)
    ea = (ra / contour.r_t) ** 2
    sel = (xa > 0) & (ea >= eps_start)
    xs, lnA = xa[sel], np.log(ea[sel])
    dl = np.gradient(lnA, xs)

    def rhs(x, y):
        u, T, p = y[0], y[1], y[2]
        Y = np.clip(y[3:], 0.0, None)
        Y = Y / Y.sum()
        Wm = 1.0 / float(np.sum(Y / W))
        rho = p * Wm / (R_U * T)
        wdot = mech.rates(T, rho, Y, scale)
        dY = wdot * W / (rho * u)
        hk = mech.h_molar(T) / W
        cp = float(np.dot(mech.cp_molar(T), Y / W))
        Rg = R_U / Wm
        S = Wm * float(np.sum(dY / W))
        hdy = float(np.dot(hk, dY))
        mf2 = u * u / (cp / (cp - Rg) * Rg * T)
        du = u * (-float(np.interp(x, xs, dl)) - hdy / (cp * T) + S) / (1.0 - mf2)
        dT = -(u * du + hdy) / cp
        return np.concatenate(([du, dT, -rho * u * du], dY))
    y0 = np.concatenate(([u0, T0, p0], Y0))
    sol = solve_ivp(rhs, (xs[0], xs[-1]), y0, method="BDF", rtol=rtol,
                    atol=np.concatenate(([1e-4, 1e-4, 1e-2], np.full(len(Y0), 1e-11))))
    if not sol.success:
        raise RuntimeError(f"kinetic nozzle march failed: {sol.message}")
    u, T, p = sol.y[0, -1], sol.y[1, -1], sol.y[2, -1]
    Y = np.clip(sol.y[3:, -1], 0, None)
    Y /= Y.sum()
    rho = p / (R_U / (1.0 / float(np.sum(Y / W))) * T)
    return u + p / (rho * u), T


def kinetic_efficiency(contour, pc, of, dfh_source="chao_rossini_1965", fuel_T=293.15, prop=None, rate_scale=1.0,
                       eps_start=EPS_START):
    mech = mechanism()
    Tc, Yc, Ts, Ys, ps = cea_state(pc, of, eps_start, dfh_source, fuel_T, prop)
    h0 = float(np.dot(mech.h_molar(Tc) / W, Yc))
    u0 = math.sqrt(2.0 * (h0 - float(np.dot(mech.h_molar(Ts) / W, Ys))))
    Wm = 1.0 / float(np.sum(Ys / W))
    mach0 = u0 / math.sqrt(float(np.dot(mech.cp_molar(Ts), Ys / W)) / (float(np.dot(mech.cp_molar(Ts), Ys / W)) - R_U / Wm)
                           * R_U / Wm * Ts)
    f_k, t_e = _march(mech, contour, u0, Ts, ps, Ys, rate_scale, eps_start)
    f_e, _ = _march(mech, contour, u0, Ts, ps, Ys, EQ_SCALE, eps_start)
    f_f, _ = _march(mech, contour, u0, Ts, ps, Ys, 0.0, eps_start)
    return KineticResult(f_k / f_e, f_k, f_e, f_f, f_f / f_e, t_e, mach0)
