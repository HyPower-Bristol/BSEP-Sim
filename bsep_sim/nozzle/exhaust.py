# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exhaust on a deflector or the ground, and plume radiation to a surface beside or behind the nozzle (docs/models/exhaust-loads.md).

Sources: Evans and Sparks, NASA TN D-1275 (1963), launch deflector design criteria: jet velocity on the axis Eq 1-2, film coefficient Eq 3, normal
shock Eq 4-6, plate forces Eq 10-14. Oblique shock: NACA Report 1135 relations. Water-vapour emissivity: NASA SP-3080 Fig 6-33. Carbon
dioxide: the relation of bsep_sim.heat.radiation. Every result is for one engine firing onto a dry, uncooled surface."""
from __future__ import annotations

import csv
import functools
import math

import numpy as np
from scipy.optimize import brentq, minimize_scalar

from bsep_sim.textio import TABLES

G0, SIGMA = 9.80665, 5.670374e-8
CORE_EQ1 = 0.5 / 0.053             # Eq 1: length of undiminished velocity, exit diameters
# speeds of two OpenFOAM runs, docs/models/exhaust-loads.md, read again from data/verification/exhaust by tests/test_nozzle_exhaust.py
SPEED_CHECK = ("The speed in the core FAILED its check on the demo engine in OpenFOAM. From 1 to 6.7 exit diameters it is 0.78 to 1.11 times the exit speed, where at least 0.80 and "
               "at most 1.05 were asked for, and 1.00 is used here. The pressure on the axis runs from 0.3 to 4.3 bar abs, so pressure and heat on a plate near a shock can be far off. "
               "Beyond 6.7 exit diameters it is NOT CHECKED. The force is that of the whole jet and does not depend on this")
CORE = 52.5 * 12 / 43.14           # the longer core of the two engines measured in Fig 1 and 2 (12.5 and 14.6), above Eq 1
MEASURED = TABLES / "nozzle/19630004149_Fig1-2_exhaust_axis_velocity.csv"
EMISSIVITY = TABLES / "hotgas/19730019075_Fig6-33_total_emissivity_water_vapour.csv"
RE_TRANSITION = (1e5, 2e6)         # TN D-1275 p. 10: where the film coefficient peaks


# --- jet and plate --------------------------------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def _tips():
    """(distance in exit diameters, share of the exit velocity) of the contour tips of each measured engine."""
    out = {}
    for r in csv.DictReader(x for x in MEASURED.read_text(encoding="utf-8").splitlines() if x[0] != "#"):
        out.setdefault(r["engine"], []).append((float(r["distance_ft"]) * 12 / float(r["exit_diameter_in"]), float(r["velocity_ft_s"]) / float(r["exit_velocity_ft_s"])))
    return [tuple(np.array(v).T) for v in out.values()]


def axis_velocity(x_over_d: float) -> float:
    """Velocity on the jet axis over the exit velocity: the highest of Eq 2 (r = 0) and of the straight lines between the measured contour tips of
    the two engines of Fig 1 and 2. 1 to the end of the longer measured core. A straight line lies above a logarithmic reading between the
    same two tips. Another engine can lie higher: UNVALIDATED."""
    if not 0 <= x_over_d < math.inf:
        raise ValueError("distance from the exit must be a finite number at or above 0")
    if x_over_d <= CORE:
        return 1.0
    return max([min(1.0, 10 ** 0.79 / x_over_d)] + [float(np.interp(x_over_d, x, u, right=0.0)) for x, u in _tips()])


def plate_force(F: float, angle: float, shape: str = "plate") -> dict:
    """Force of a jet of momentum flux F [N] on a deflector inclined at `angle` [rad] to the jet. along = in the direction of the jet, side =
    across it. plate: the gas leaves along the plate. bucket: it is then turned to leave at right angles to the jet. wedge: two plates back to
    back, each taking half."""
    if not 0 < angle <= math.pi / 2 + 1e-12:
        raise ValueError("the angle between jet and plate must be above 0 and up to 90 degrees")
    s, c = math.sin(angle), math.cos(angle)
    if shape == "plate":
        return dict(along=F * s * s, side=F * s * c, normal=F * s)
    if shape == "bucket":
        return dict(along=F * (s * s + c * c), side=F * (s * c + c * (1 - s)), normal=F * s)
    if shape == "wedge":
        return dict(along=F * s * s, side=0.0, normal=F * s / 2)
    raise ValueError("shape must be plate, bucket or wedge")


def oblique_shock(M: float, g: float, angle: float) -> dict | None:
    """Weak shock that turns a stream of Mach M by `angle` [rad]. None when the shock is detached."""
    turn = lambda b: math.atan(2 / math.tan(b) * (M * M * math.sin(b) ** 2 - 1) / (M * M * (g + math.cos(2 * b)) + 2))
    if M <= 1:
        return None
    lo = math.asin(1 / M)
    top = minimize_scalar(lambda b: -turn(b), bounds=(lo, math.pi / 2), method="bounded", options=dict(xatol=1e-10)).x
    if angle > turn(top):
        return None
    b = brentq(lambda z: turn(z) - angle, lo + 1e-12, top)
    n = (M * math.sin(b)) ** 2
    p, r = 1 + 2 * g / (g + 1) * (n - 1), (g + 1) * n / ((g - 1) * n + 2)
    m2 = math.sqrt((1 + (g - 1) / 2 * n) / (g * n - (g - 1) / 2)) / math.sin(b - angle)
    return dict(beta=b, p=p, rho=r, T=p / r, mach=m2)


def pitot(M: float, g: float) -> float:
    """Stagnation pressure behind a normal shock over the static pressure ahead of it (Rayleigh)."""
    if M <= 1:
        return (1 + (g - 1) / 2 * M * M) ** (g / (g - 1))
    a = ((g + 1) / 2 * M * M) ** (g / (g - 1))
    return a * (2 * g / (g + 1) * M * M - (g - 1) / (g + 1)) ** (-1 / (g - 1))


def film_coefficient(rho, V, mu, k, pr, x) -> float:
    """Local coefficient of a turbulent layer on a flat plate, Eq 3 [W/(m2 K)]."""
    return 0.0296 * (rho * V * x / mu) ** 0.8 * pr ** (1 / 3) * k / x


def slab_time(h, T_gas, T_start, T_limit, thickness, k, rho, cp, t_max=3600.0) -> float | None:
    """Time [s] for the hot face of a plate, insulated behind, to reach T_limit. Exact series for constant properties. None if it never does
    within t_max."""
    if T_limit <= T_start:
        return 0.0
    if T_gas <= T_limit:
        return None
    Bi, a = h * thickness / k, k / (rho * cp)
    z = np.array([brentq(lambda y: y * math.sin(y) - Bi * math.cos(y), n * math.pi + 1e-12, (n + 0.5) * math.pi - 1e-12) for n in range(200)])
    A = 4 * np.sin(z) / (2 * z + np.sin(2 * z)) * np.cos(z)
    goal = (T_gas - T_limit) / (T_gas - T_start)
    f = lambda t: float(np.sum(A * np.exp(-z * z * a * t / thickness ** 2))) - goal
    t0 = 2e-5 * thickness ** 2 / a
    if f(t0) <= 0:
        return t0
    return None if f(t_max) > 0 else float(brentq(f, t0, t_max, xtol=1e-6))


# --- radiation ------------------------------------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def _chart():
    rows = [r for r in csv.reader(x for x in EMISSIVITY.read_text(encoding="utf-8").splitlines() if x[0] != "#")][1:]
    out = {}
    for T, pl, e in rows:
        out.setdefault(float(T), []).append((math.log(float(pl)), math.log(float(e))))
    return {T: np.array(sorted(v)).T for T, v in sorted(out.items())}


def water_emissivity(T: float, pl: float) -> float:
    """Total emissivity of water vapour at 1 atm (SP-3080 Fig 6-33). T 600 to 2900 K, pl = partial pressure x path in cm atm. Below the lowest curve the
    emissivity falls in proportion to pl."""
    c = _chart()
    Ts = list(c)
    if not Ts[0] <= T <= Ts[-1]:
        raise ValueError(f"gas temperature {T:.0f} K is outside the emissivity chart, {Ts[0]:.0f} to {Ts[-1]:.0f} K")
    if not 0 < pl <= 1000:
        raise ValueError("optical path outside the emissivity chart, up to 1000 cm atm")

    def at(t):
        x, y = c[t]
        v = math.log(pl)
        return y[0] + (v - x[0]) if v < x[0] else float(np.interp(v, x, y))
    return math.exp(float(np.interp(T, Ts, [at(t) for t in Ts])))


def gas_emissivity(T, x_h2o, x_co2, p, path) -> float:
    """Emissivity of a gas body: water from the chart, carbon dioxide from the relation of heat.radiation, added without the overlap (high side)."""
    from bsep_sim.heat import radiation
    e = water_emissivity(T, x_h2o * p / 101325.0 * path * 100) if x_h2o > 0 else 0.0
    if x_co2 > 0:
        e += radiation.q_kirchberger(0.0, x_co2 * p, path, T) / (SIGMA * T ** 4)
    return min(e, 1.0)


def view_beside(r, L, s, z=0.0, n=400) -> float:
    """View factor from a small surface facing the axis of a cylinder of radius r and length L, at distance s from the axis and z along from the start."""
    if s <= r:
        raise ValueError("the surface must be outside the plume")
    a = (np.arange(n) + 0.5) / n * math.acos(r / s)                         # half of the visible arc
    zz = (np.arange(4 * n) + 0.5) / (4 * n) * L - z
    A, Z = np.meshgrid(a, zz, indexing="ij")
    dx, dy = s - r * np.cos(A), r * np.sin(A)
    d2 = dx * dx + dy * dy + Z * Z
    f = dx * np.maximum(dx * np.cos(A) - dy * np.sin(A), 0.0) / (math.pi * d2 * d2)
    return float(2 * f.sum() * r * math.acos(r / s) / n * L / (4 * n))


def view_base(r, L, s, n=600) -> float:
    """View factor from a small surface in the exit plane, facing along the jet, at distance s from the axis, to a cylinder of radius r and length L."""
    if s <= r:
        raise ValueError("the surface must be outside the nozzle exit")
    a = (np.arange(n) + 0.5) / n * math.acos(r / s)
    e = np.geomspace(1e-4 * r, L, 4 * n + 1)
    zz, dz = 0.5 * (e[1:] + e[:-1]), np.diff(e)
    A, Z = np.meshgrid(a, zz, indexing="ij")
    dx, dy = s - r * np.cos(A), r * np.sin(A)
    d2 = dx * dx + dy * dy + Z * Z
    f = Z * np.maximum(dx * np.cos(A) - dy * np.sin(A), 0.0) / (math.pi * d2 * d2)
    return float(2 * (f * dz[None, :]).sum() * r * math.acos(r / s) / n)


# --- one engine ------------------------------------------------------------------------------------------------------------------------

def exit_gas(cfg, res) -> dict:
    """Gas at the nozzle exit from CEA: static pressure and temperature, Mach number, gamma, density, speed, transport and composition. The
    static temperature carries the c* efficiency squared, as the chamber temperature does."""
    from bsep_sim.thermochem import cea
    o = cfg.operating
    p = {"fuel": "IPA", "ox": "LOX", "ox_T": None, "ox_p": None, **(o.prop or {})}
    c, _, _ = cea._obj(o.ipa_dfh_source, o.fuel_T, 0.101325e6, p["ox_T"], p["ox_p"], p["fuel"], p["ox"])
    pn = o.pc / getattr(res.perf, "pinj_over_pinf", 1.0)          # the nozzle of a finite-area combustor runs from a lower pressure
    kw = dict(Pc=pn * cea.PSIA_PER_PA, MR=o.of, eps=cfg.chamber.eps, frozen=1 if o.frozen else 0)
    Te = c.get_Temperatures(**kw)[2] * 5 / 9 * o.eta_cstar ** 2
    mw, g = c.get_exit_MolWt_gamma(**kw)
    M = c.get_MachNumber(**kw)
    cp, mu, k, pr = c.get_Exit_Transport(**kw)
    sp = c.get_SpeciesMoleFractions(**{**kw, "frozen": 0})[1]
    x = lambda *n: next((float(sp[q][3]) for q in n if q in sp), 0.0)
    R = 8314.462618 / mw
    pe = pn / c.get_PcOvPe(**kw)
    if o.freeze_eps is not None and o.freeze_eps < cfg.chamber.eps:          # composition held from the freeze point. Viscosity, conductivity and Pr stay those above
        from bsep_sim.thermochem import expansion
        f = expansion.frozen_from(pn, o.of, o.freeze_eps, cfg.chamber.eps, o.ipa_dfh_source, o.fuel_T, o.prop)
        mw, cp, _, _ = expansion.mixture(f.x, f.T_e)
        R = 8314.462618 / mw
        g, pe, Te = cp / (cp - R), pn / f.pc_over_pe, f.T_e * o.eta_cstar ** 2
        M, x = f.u_e / math.sqrt(g * R * f.T_e), lambda *n: next((f.x[q.lstrip("*")] for q in n if q.lstrip("*") in f.x), 0.0)
    return dict(p=pe, T=Te, mach=M, gamma=g, R=R, rho=pe / (R * Te), V=M * math.sqrt(g * R * Te), mu=mu * 1e-4, k=k * 0.4184, pr=pr, x_h2o=x("H2O"), x_co2=x("*CO2", "CO2"),
                x_co=x("*CO", "CO"), x_h2=x("*H2", "H2"), T_chamber=float(res.perf.tc) * o.eta_cstar ** 2)


def analyse(cfg, *, distance, angle_deg, shape="plate", plate=None, target=None) -> dict:
    """Loads of the exhaust of one engine at its design point.

    distance: nozzle exit to the plate along the jet axis [m]. angle_deg: between jet and plate. plate: dict(thickness, k, rho, cp, T_limit, T_start) for the
    time to reach T_limit. target: distance from the jet axis [m] of a surface that sees the plume."""
    from bsep_sim.engine.analysis import analyze
    for name, v in dict(distance=distance, target=target, **{f"plate {k}": v for k, v in (plate or {}).items()}).items():
        if v is not None and not 0 < float(v) < math.inf:
            raise ValueError(f"{name} must be a finite number above 0")
    res = analyze(cfg.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None, feed=None)), run_regen=False)
    if res.summary.get("nozzle_separated"):
        raise ValueError(f"the nozzle is separated at {cfg.operating.pc / 1e5:.1f} bar, so its exit flow and thrust are not those of a full nozzle. The exhaust loads are NOT CHECKED: "
                         "raise the chamber pressure or lower the area ratio")
    g, a = exit_gas(cfg, res), math.radians(angle_deg)
    d_e, pa = 2 * float(res.contour.r[-1]), cfg.operating.p_amb
    F = float(res.thrust)                                   # momentum flux less the pressure term, unchanged along the jet
    xd = distance / d_e
    u = axis_velocity(xd)
    out = dict(thrust=F, exit_diameter=d_e, distance=distance, x_over_d=xd, core_length=CORE * d_e, in_core=xd <= CORE, velocity_ratio=u, gas=g, force=plate_force(F, a, shape),
               angle_deg=angle_deg, shape=shape, speed_check=SPEED_CHECK, notes=[])
    if "nozzle_separated" not in res.summary:
        out["notes"].append("Flow separation in the nozzle is NOT CHECKED: this point is outside the range of the criterion. The loads are those of a full nozzle")
    sh = oblique_shock(g["mach"], g["gamma"], a)
    top = pitot(g["mach"], g["gamma"]) * g["p"]
    p_peak = sh["p"] * g["p"] if sh else top
    out.update(attached=bool(sh), p_peak=pa + max(p_peak - pa, 0.0) * u ** 2, p_stagnation=pa + max(top - pa, 0.0) * u ** 2)
    out["heat"] = None
    if sh is None:
        out["notes"].append("The shock stands off the plate at this angle. The heat transfer at a stagnation point is NOT CHECKED: use a smaller angle or measure it")
    else:
        T2 = g["T"] * sh["T"]
        V2 = sh["mach"] * math.sqrt(g["gamma"] * g["R"] * T2)
        rho2, f = g["rho"] * sh["rho"], (T2 / g["T"]) ** 0.6
        mu2, k2 = g["mu"] * f, g["k"] * f
        T0 = T2 * (1 + (g["gamma"] - 1) / 2 * sh["mach"] ** 2)
        Tr = T2 + g["pr"] ** (1 / 3) * (T0 - T2)
        xs = [Re * mu2 / (rho2 * V2) for Re in RE_TRANSITION]
        h = [film_coefficient(rho2, V2, mu2, k2, g["pr"], x) for x in xs]
        out["heat"] = dict(h_max=h[0], h_low=h[1], x_max=xs[0], x_low=xs[1], T_recovery=Tr, q_max=h[0] * (Tr - 300.0), q_low=h[1] * (Tr - 300.0), T=T2, mach=sh["mach"], times=None)
        if plate:
            q = {k_: float(plate[k_]) for k_ in ("thickness", "k", "rho", "cp", "T_limit")}
            if min(q.values()) <= 0:
                raise ValueError("plate thickness, conductivity, density, specific heat and limit temperature must be above 0")
            Ts = float(plate.get("T_start") or 293.15)
            out["heat"]["times"] = [slab_time(x, Tr, Ts, q["T_limit"], q["thickness"], q["k"], q["rho"], q["cp"]) for x in h]
    if not out["in_core"]:
        out["notes"].append("The plate is past the core of the jet. The pressure is for the axis, with the higher velocity of two measured LOx/RP-1 exhausts and of Eq 2. "
                            "The heat is that of the core. UNVALIDATED for this engine")
    if str((cfg.operating.prop or {}).get("fuel", "IPA")).upper() == "RP1":
        out["notes"].append("Kerosene exhaust carries soot, which radiates far more than the gas. Soot radiation is NOT CHECKED")
    if target is not None:
        out["radiation"] = radiation(g, d_e / 2, CORE * d_e, target, pa)
    return out


def radiation(g, r, L, s, p_amb) -> dict:
    """Heat flux [W/m2] from the core of the plume, a cylinder of the exit radius r and length L, to a surface at s from the axis. low: gas at the exit
    static temperature. high: gas at the chamber temperature, which stands for burning with the outside air."""
    path = 1.8 * r                                         # mean beam length of a long cylinder, 0.9 diameters
    F = dict(beside=max(view_beside(r, L, s, z) for z in np.linspace(0, L, 9)), base=view_base(r, L, s))
    out = dict(distance=s, length=L, path=path, view=F)
    for k, T in (("low", g["T"]), ("high", g["T_chamber"])):
        T = min(max(T, 600.0), 2900.0)
        e = gas_emissivity(T, g["x_h2o"], g["x_co2"], p_amb, path)
        out[k] = dict(T=T, emissivity=e, beside=e * SIGMA * T ** 4 * F["beside"], base=e * SIGMA * T ** 4 * F["base"])
    return out
