# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Combustion products along the nozzle, finite-area combustor and freeze point (docs/models/thermochem-expansion.md). SI units.

products       mole fractions, temperature, pressure and Mach number at the injector end, combustor end, throat and exit, from CEA
finite_area    CEA's finite-area combustor: Mach number at the end of the cylinder and the loss of stagnation pressure by heating the
               moving gas. The nozzle then runs from the lower stagnation pressure p_nozzle = p_injector / (p_inj/p_inf).
frozen_from    equilibrium expansion to the area ratio eps_f, composition held from there on. CEA itself freezes at the chamber or the
               throat only, so the frozen part is integrated here with CEA's own species data (NASA-9 polynomials of thermo.inp).
"""
from __future__ import annotations

import functools
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from bsep_sim.thermochem import cea

RU = 8314.51                   # J/(kmol K), the value CEA2 uses with these polynomials
G0 = 9.80665


# --- species data -------------------------------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def _thermo():
    """{gas species: (M kg/kmol, [(T_lo, T_hi, a1..a7, b1, b2)])} from the thermo.inp shipped with RocketCEA."""
    import rocketcea
    lines = (Path(rocketcea.__file__).parent / "thermo.inp").read_text(encoding="utf-8", errors="replace").splitlines()
    num = lambda s: [float(s[i:i + 16].replace("D", "E")) if s[i:i + 16].strip() else 0.0 for i in range(0, 80, 16)]          # noqa: E731
    out, i = {}, 0
    while i < len(lines) - 1:
        head = lines[i + 1]
        m = re.match(r"\s?(\d+)\s", head[:3])
        if lines[i][:1] in ("!", " ", "") or not m or len(head) < 65 or int(m.group(1)) == 0:
            i += 1
            continue
        n, phase = int(m.group(1)), head[50:52].strip()
        rows = []
        for j in range(n):
            a = i + 2 + 3 * j
            lo, hi = float(lines[a][:11]), float(lines[a][11:22])
            c1, c2 = num(lines[a + 1].ljust(80)), num(lines[a + 2].ljust(80))
            rows.append((lo, hi, *c1, c2[0], c2[1], c2[3], c2[4]))
        if phase == "0":
            out.setdefault(lines[i][:18].split()[0], (float(head[52:65]), rows))
        i += 2 + 3 * n
    return out


def species(name, T):
    """(M, cp, h, s0) of a gas species: kg/kmol, J/(kmol K), J/kmol with CEA's enthalpy of formation, J/(kmol K) at 1 bar."""
    M, rows = _thermo()[name]
    r = next((r for r in rows if T <= r[1]), rows[-1])
    if T < rows[0][0] - 1e-6:
        raise ValueError(f"{name}: {T:.0f} K is below the species data ({rows[0][0]:.0f} K)")
    a1, a2, a3, a4, a5, a6, a7, b1, b2 = r[2:]
    cp = a1 / T ** 2 + a2 / T + a3 + a4 * T + a5 * T ** 2 + a6 * T ** 3 + a7 * T ** 4
    h = -a1 / T ** 2 + a2 * math.log(T) / T + a3 + a4 * T / 2 + a5 * T ** 2 / 3 + a6 * T ** 3 / 4 + a7 * T ** 4 / 5 + b1 / T
    s = -a1 / T ** 2 / 2 - a2 / T + a3 * math.log(T) + a4 * T + a5 * T ** 2 / 2 + a6 * T ** 3 / 3 + a7 * T ** 4 / 4 + b2
    return M, RU * cp, RU * T * h, RU * s


def mixture(x, T):
    """(M, cp, h, s0) of a frozen mixture {species: mole fraction} per kg: kg/kmol, J/(kg K), J/kg, J/(kg K) (without the mixing and pressure terms)."""
    v = np.array([species(k, T) for k in x])
    y = np.array(list(x.values()))
    M = float(y @ v[:, 0])
    return M, float(y @ v[:, 1]) / M, float(y @ v[:, 2]) / M, float(y @ v[:, 3]) / M


# --- CEA calls ----------------------------------------------------------------------------------------------------------------------

def _prop(prop):
    return {"fuel": "IPA", "ox": "LOX", "ox_T": None, "ox_p": None, **(prop or {})}


def _obj(dfh, fuel_T, prop, pc):
    p = _prop(prop)
    return cea._obj(dfh, fuel_T, cea.fuel_pressure(p["fuel"], fuel_T, pc), p["ox_T"], p["ox_p"], p["fuel"], p["ox"])[0]


def _fractions(c, pc, of, eps, frozen=0, throat=0, floor=5e-6):
    """[{species: x}] at chamber, throat, exit (gas and condensed names as CEA prints them, without the * mark)."""
    _, d = c.get_SpeciesMoleFractions(Pc=pc * cea.PSIA_PER_PA, MR=of, eps=eps, frozen=frozen, frozenAtThroat=throat, min_fraction=floor)
    return [{k.lstrip("*"): float(v[i]) for k, v in d.items() if float(v[i]) > 0.0} for i in (1, 2, 3)]


@dataclass
class FiniteArea:
    contraction: float
    mach: float                 # at the end of the cylinder
    pinj_over_pend: float       # static pressure, injector end over combustor end
    pinj_over_pinf: float       # injector-end pressure over the stagnation pressure that feeds the nozzle
    T_end: float


def finite_area(pc, of, contraction, dfh="chao_rossini_1965", fuel_T=298.15, prop=None):
    """CEA finite-area combustor (RP-1311 Part I section 6.4) at injector-end pressure pc [Pa]."""
    if not contraction > 1.0:
        raise ValueError("finite-area combustor: the contraction ratio must be above 1")
    c = _obj(dfh, fuel_T, prop, pc)
    out = c.get_full_cea_output(Pc=pc * cea.PSIA_PER_PA, MR=of, eps=2.0, short_output=1, show_transport=0, pc_units="psia", output="siunits", fac_CR=float(contraction))
    m = re.search(r"Pinj/Pinf\s*=\s*([\d.]+)", out)
    row = lambda k: [float(v) for v in re.search(rf"^ {k}\s+(.+)$", out, re.M).group(1).split()]          # noqa: E731
    try:
        T, ratio = row(r"T, K"), float(m.group(1))
    except AttributeError as e:
        raise ValueError(f"finite-area combustor: CEA gave no solution at contraction ratio {contraction:g}") from e
    kw = dict(Pc=pc * cea.PSIA_PER_PA, MR=of, fac_CR=float(contraction))
    return FiniteArea(float(contraction), float(c.get_Chamber_MachNumber(**kw)), float(c.get_Pinj_over_Pcomb(**kw)), ratio, T[1])


@dataclass
class FrozenFrom:
    eps_f: float
    eps: float
    isp_vac: float              # s
    pc_over_pe: float
    T_f: float
    T_e: float
    u_e: float
    x: dict                     # composition carried on


def frozen_from(pc, of, eps_f, eps, dfh="chao_rossini_1965", fuel_T=298.15, prop=None):
    """Equilibrium to area ratio eps_f (1 = throat), frozen from there to eps. pc: nozzle stagnation pressure, Pa."""
    if not (math.isfinite(eps_f) and eps_f >= 1.0):
        raise ValueError("freeze point: the area ratio must be at least 1 (the throat)")
    c = _obj(dfh, fuel_T, prop, pc)
    ps = pc * cea.PSIA_PER_PA
    if eps_f >= eps:                                           # never reached: equilibrium to the exit
        i, _, _ = c.get_IvacCstrTc(Pc=ps, MR=of, eps=eps)
        x = _fractions(c, pc, of, eps)[2]
        T = float(c.get_Temperatures(Pc=ps, MR=of, eps=eps)[2]) / 1.8
        r = float(c.get_PcOvPe(Pc=ps, MR=of, eps=eps))
        M = sum(cea_mass(k) * v for k, v in x.items())
        G = pc / (float(c.get_Cstar(Pc=ps, MR=of)) * cea.FT) / eps
        return FrozenFrom(eps_f, eps, float(i), r, T, T, G * RU / M * T * r / pc, x)
    G_t = pc / (float(c.get_Cstar(Pc=ps, MR=of)) * cea.FT)       # throat mass flux
    if eps_f == 1.0:
        x = _fractions(c, pc, of, 2.0)[1]
        T_f, p_f = float(c.get_Temperatures(Pc=ps, MR=of, eps=2.0)[1]) / 1.8, pc / float(c.get_Throat_PcOvPe(Pc=ps, MR=of))
    else:
        x = _fractions(c, pc, of, eps_f)[2]
        T_f, p_f = float(c.get_Temperatures(Pc=ps, MR=of, eps=eps_f)[2]) / 1.8, pc / float(c.get_PcOvPe(Pc=ps, MR=of, eps=eps_f))
    bad = [k for k in x if k not in _thermo()]
    if bad:
        raise ValueError(f"freeze point: {', '.join(bad)} is condensed or has no gas data, and a frozen two-phase expansion is not modelled")
    tot = sum(x.values())
    x = {k: v / tot for k, v in x.items()}
    M, _, h_f, s_f = mixture(x, T_f)
    R = RU / M
    u_f = G_t / eps_f * R * T_f / p_f

    def state(T):
        _, _, h, s = mixture(x, T)
        p = p_f * math.exp((s - s_f) / R)
        u = math.sqrt(max(u_f ** 2 + 2.0 * (h_f - h), 0.0))
        return p, u

    f = lambda T: math.log(state(T)[0] * state(T)[1] / (R * T) / (G_t / eps))          # noqa: E731
    hi = T_f
    if f(hi) <= 0:                                             # rounding in CEA's printed state right at the freeze point
        T_e = T_f
    else:
        lo = 0.98 * T_f
        while f(lo) > 0:
            lo *= 0.95
            if lo < 200.0:
                raise ValueError("freeze point: the frozen gas cools below 200 K, the end of the species data")
        T_e = brentq(f, lo, hi, xtol=1e-6)
    p_e, u_e = state(T_e)
    return FrozenFrom(eps_f, eps, (u_e + p_e * eps / G_t) / G0, pc / p_e, T_f, T_e, u_e, x)


def cea_mass(name):
    d = _thermo()
    if name not in d:
        raise ValueError(f"{name}: condensed or no gas data")
    return d[name][0]


def products(cfg):
    """Combustion products of an engine config: dict(stations=[...], species={name: [x at each station]}, basis, finite_area, freeze).
    Species below 1e-5 at every station are left out."""
    from bsep_sim.engine.analysis import chamber_contraction
    o, ch = cfg.operating, cfg.chamber
    kw = dict(dfh=o.ipa_dfh_source, fuel_T=o.fuel_T, prop=o.prop)
    fa = finite_area(o.pc, o.of, chamber_contraction(cfg), **kw)
    pn = o.pc / fa.pinj_over_pinf if o.finite_area else o.pc
    c = _obj(o.ipa_dfh_source, o.fuel_T, o.prop, pn)
    ps, fz = pn * cea.PSIA_PER_PA, 1 if o.frozen else 0
    X = _fractions(c, pn, o.of, ch.eps, fz, floor=1e-6)
    T = [float(v) / 1.8 for v in c.get_Temperatures(Pc=ps, MR=o.of, eps=ch.eps, frozen=fz)]
    p = [pn, pn / float(c.get_Throat_PcOvPe(Pc=ps, MR=o.of)), pn / float(c.get_PcOvPe(Pc=ps, MR=o.of, eps=ch.eps, frozen=fz))]
    M = [0.0, 1.0, float(c.get_MachNumber(Pc=ps, MR=o.of, eps=ch.eps, frozen=fz))]
    fr = None
    if o.freeze_eps is not None and not o.frozen:
        fr = frozen_from(pn, o.of, o.freeze_eps, ch.eps, **kw)
        X[2], T[2], p[2] = fr.x, fr.T_e, pn / fr.pc_over_pe
        Mw, cp, *_ = mixture(fr.x, fr.T_e)
        M[2] = fr.u_e / math.sqrt(cp / (cp - RU / Mw) * RU / Mw * fr.T_e)
    names = sorted({k for x in X for k in x}, key=lambda k: -X[0].get(k, 0.0) - X[2].get(k, 0.0))
    names = [k for k in names if max(x.get(k, 0.0) for x in X) >= 1e-5]
    basis = "frozen at the chamber composition" if o.frozen else "equilibrium" if fr is None else f"equilibrium to area ratio {o.freeze_eps:g}, frozen from there"
    return dict(stations=[dict(name=n, T_K=T[i], p_Pa=p[i], mach=M[i]) for i, n in enumerate(("chamber", "throat", "exit"))],
                species={k: [x.get(k, 0.0) for x in X] for k in names}, basis=basis,
                finite_area=dict(contraction=fa.contraction, mach=fa.mach, pinj_over_pend=fa.pinj_over_pend, pinj_over_pinf=fa.pinj_over_pinf, T_end_K=fa.T_end, applied=o.finite_area))


def along(cfg, eps):
    """Mach number, temperature (K) and pressure (Pa) at area ratios `eps`, negative upstream of the throat, as `products` has them at the throat and the exit.
    Downstream every point is a CEA solution. Upstream CEA is asked at the chamber and the throat only: between them T0/T - 1 goes with the square of the Mach number and
    p with a power of T, both through CEA's two ends."""
    o = cfg.operating
    chamber, throat, _ = products(cfg)["stations"]
    pn, T0, Tt = chamber["p_Pa"], chamber["T_K"], throat["T_K"]
    c, ps, fz = _obj(o.ipa_dfh_source, o.fuel_T, o.prop, pn), pn * cea.PSIA_PER_PA, 1 if o.frozen else 0
    g = 2.0 * (T0 / Tt - 1.0) + 1.0
    power = math.log(pn / throat["p_Pa"]) / math.log(T0 / Tt)
    ratio = lambda M: (2.0 / (g + 1.0) * (1.0 + (g - 1.0) / 2.0 * M * M)) ** ((g + 1.0) / (2.0 * (g - 1.0))) / M          # noqa: E731
    out = dict(mach=[], T_K=[], p_Pa=[])
    for e in eps:
        if abs(e) <= 1.0 + 1e-4:
            M, T, p = 1.0, Tt, throat["p_Pa"]
        elif e < 0:
            M = brentq(lambda m: ratio(m) + e, 1e-4, 1.0)
            T = T0 / (1.0 + (g - 1.0) / 2.0 * M * M)
            p = pn * (T / T0) ** power
        elif o.freeze_eps is not None and not o.frozen and e > o.freeze_eps:
            f = frozen_from(pn, o.of, o.freeze_eps, e, dfh=o.ipa_dfh_source, fuel_T=o.fuel_T, prop=o.prop)
            Mw, cp, *_ = mixture(f.x, f.T_e)
            M, T, p = f.u_e / math.sqrt(cp / (cp - RU / Mw) * RU / Mw * f.T_e), f.T_e, pn / f.pc_over_pe
        else:
            T = float(c.get_Temperatures(Pc=ps, MR=o.of, eps=e, frozen=fz)[2]) / 1.8
            p = pn / float(c.get_PcOvPe(Pc=ps, MR=o.of, eps=e, frozen=fz))
            M = float(c.get_MachNumber(Pc=ps, MR=o.of, eps=e, frozen=fz))
        for k, v in zip(out, (M, T, p)):
            out[k].append(float(v))
    return out


def freeze_table(cfg, eps_f):
    """Ideal vacuum and ambient Isp (no c* efficiency) and exit temperature: equilibrium, each freeze area ratio, frozen at the chamber."""
    from bsep_sim.engine.analysis import chamber_contraction
    o, ch = cfg.operating, cfg.chamber
    if not len(eps_f) or any(not (math.isfinite(float(v)) and float(v) >= 1.0) for v in eps_f):
        raise ValueError("freeze point: give area ratios from 1 (the throat), each a finite number")
    r = finite_area(o.pc, o.of, chamber_contraction(cfg), o.ipa_dfh_source, o.fuel_T, o.prop).pinj_over_pinf if o.finite_area else 1.0
    pn, rows = o.pc / r, []
    perf = lambda fz: cea.performance(pn, o.of, ch.eps, o.ipa_dfh_source, frozen=fz, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop)          # noqa: E731
    c = _obj(o.ipa_dfh_source, o.fuel_T, o.prop, pn)
    T = lambda fz: float(c.get_Temperatures(Pc=pn * cea.PSIA_PER_PA, MR=o.of, eps=ch.eps, frozen=fz)[2]) / 1.8          # noqa: E731
    eq, fz = perf(False), perf(True)
    rows.append(dict(expansion="equilibrium", isp_vac_s=float(eq.isp_vac), isp_amb_s=float(eq.isp_amb), T_exit_K=T(0)))
    for e in sorted((float(v) for v in eps_f), reverse=True):
        f = frozen_from(pn, o.of, e, ch.eps, o.ipa_dfh_source, o.fuel_T, o.prop)
        rows.append(dict(expansion=f"frozen from area ratio {e:g}" + (" (throat)" if e == 1.0 else ""), isp_vac_s=f.isp_vac, isp_amb_s=float(eq.isp_amb) + f.isp_vac - float(eq.isp_vac), T_exit_K=f.T_e))
    rows.append(dict(expansion="frozen at the chamber", isp_vac_s=float(fz.isp_vac), isp_amb_s=float(fz.isp_amb), T_exit_K=T(1)))
    return rows
