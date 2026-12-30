# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Growth of a flaw in the hot face of the liner over the fires, and the largest flaw that survives them (docs/models/structures-crack.md). SI units.

Flaw       half ellipse, depth a, half length c, a/c fixed, at the hot face, opened by the restrained thermal strain of a fire. It ends at 0.8 of the wall, the
           limit of the stress-intensity equation, which is close to a leak.
Load       strain range of the hot face eps_th(T_wg) - eps_th(T_coolant), both in-plane directions held by the closeout (the cycle of station.py at the surface).
           Stress range E de/(1 - nu), at most S_y hot + S_y cold. The rest of the strain is plastic.
Driving    dJ = 2 pi F^2/Q a [ds^2/(2 E) + h0 ds de_p]. F and Q of Newman and Raju for tension (NASA TM-85793, Eqs 2, 13 to 19). h0 = 3 sqrt(n)/4 of Dowling (NASA
           CR-179474, Eqs 41b and 42, page 18 for a half-circular surface crack), with the effective plastic strain 2 de_p of equal strain in both directions. Full range = bound. `tension` counts only the part of the cycle above zero stress, S_y cold.
Growth     trend lines of da/dN against dJ for wrought IN718, Fig 12 of Orange (NASA TM-106490), read off the figure, 538 to 649 C. Up to 538 C the line at
           538 C. Above, the faster of it and the line of slow cycles near 650 C, because slow cycles let the crack grow with time. No data above 649 C.
Fracture   K at the end depth under S_y cold against 93 MPa m^0.5, wrought sheet at room temperature (NASA CR-101942, Table 22: 84.9 ksi in^0.5).

UNVALIDATED for a printed wall: the growth data are wrought, and no printed crack-growth data are held."""
from __future__ import annotations

import math

import numpy as np

# (dJ [MPa m], da/dN [mm]) at both ends of each line: read at 267 and 282 pixels a decade, reading error 3 pixels = 3 %
LINES = {"538C, 0.6 cycles/min": ((2.61e-3, 3.72e-4), (1.096e-1, 1.18e-1)), "593C, 10 cycles/min": ((4.34e-3, 1.01e-3), (5.18e-2, 1.83e-2)),
         "649C, 10 cycles/min": ((4.23e-3, 1.67e-3), (5.50e-2, 2.31e-2)), "650 to 480C gradient": ((7.28e-3, 1.96e-2), (6.93e-2, 1.94e-1))}
COOL, SLOW = "538C, 0.6 cycles/min", "650 to 480C gradient"
T_COOL, T_END = 811.15, 922.15
A_END = 0.8
SHOWN_FIRES = 3               # calculated when no number of fires is given, as in the creep check
K_IC = 84.9 * 1.0988 * 1e6                    # Pa m^0.5
PASS, FAIL, NOT = "PASS", "FAIL", "NOT CHECKED"


def shape(a_c, a_t):
    """Largest F^2/Q along the crack front (surface and deepest point), tension, wide plate, a/c <= 1 (NASA TM-85793 Eqs 2, 13, 15 to 19)."""
    q = 1.0 + 1.464 * a_c ** 1.65
    m = (1.13 - 0.09 * a_c) + (-0.54 + 0.89 / (0.2 + a_c)) * a_t ** 2 + (0.5 - 1.0 / (0.65 + a_c) + 14.0 * (1.0 - a_c) ** 24) * a_t ** 4
    deep, surf = m, m * (1.1 + 0.35 * a_t ** 2) * math.sqrt(a_c)
    return max(deep, surf) ** 2 / q


def line(name, dJ):
    """da/dN in m for dJ in Pa m on one line, carried on beyond its ends."""
    (x0, y0), (x1, y1) = LINES[name]
    n = math.log(y1 / y0) / math.log(x1 / x0)
    return 1e-3 * y0 * (dJ * 1e-6 / x0) ** n


def rate(dJ, T):
    """Growth per fire, m. None above the temperature of the data."""
    if T > T_END:
        return None
    g = line(COOL, dJ)
    return g if T <= T_COOL else max(g, line(SLOW, dJ))


def held(dJ, T):
    """-1, 0 or 1: dJ below, inside or above the lines used at T."""
    x = dJ * 1e-6
    names = [COOL] if T <= T_COOL else [COOL, SLOW]
    return 1 if x > min(LINES[n][1][0] for n in names) else -1 if x < max(LINES[n][0][0] for n in names) else 0


def exponent(Sy, Su):
    """n of e_p ~ s^n through the 0.2 % yield strength and the tensile strength, reached at the true plastic strain 1/n (Considere): (ln(500/n) - 1)/n = ln(Su/Sy)."""
    from scipy.optimize import brentq
    if not Su > Sy:
        raise ValueError("the tensile strength must be above the yield strength")
    return brentq(lambda n: (math.log(500.0 / n) - 1.0) / n - math.log(Su / Sy), 1.0, 183.0)


def plastic_factor(n):
    """h0 of NASA CR-179474 Eq 41b, plane strain. For a half-circular surface crack it met finite elements at n = 10 and was 8 % above them at n = 20."""
    return 0.75 * math.sqrt(n)


def driving(a, a_c, t, ds, dep, E, n=15.0):
    """dJ, J/m2. Eq 42: J/Je = 1 + h0 (E'/E)(effective plastic / effective elastic strain) with Je = K^2/E', the elastic part taken without the (1 - nu^2) of plane strain."""
    return 2.0 * math.pi * shape(a_c, min(a / t, A_END)) * a * (ds * ds / (2.0 * E) + plastic_factor(n) * ds * dep)


def cycle(deps, E, nu, Sy_hot, Sy_cold, part="full"):
    """(stress range, plastic strain range) of the hot face for a restrained strain range deps in both directions."""
    ds = min(E * deps / (1.0 - nu), Sy_hot + Sy_cold)
    dep = max(deps - (1.0 - nu) * ds / E, 0.0)
    if part == "tension":                       # the wall is hot in compression, at most at S_y hot, so only the rest of the range is tension
        return max(ds - Sy_hot, 0.0), dep
    return ds, dep


def fires(a0, a_c, t, T, ds, dep, E, n=15.0, steps=400):
    """(fires from depth a0 to 0.8 t, share of the depths whose growth lies outside the data). inf when nothing drives it."""
    end = A_END * t
    if a0 >= end:
        return 0.0, 0.0
    if ds <= 0.0:
        return math.inf, 0.0
    a = np.geomspace(a0, end, steps)
    J = [driving(x, a_c, t, ds, dep, E, n) for x in a]
    g = np.array([rate(j, T) for j in J])
    w = np.array([held(j, T) for j in J])
    f = 1.0 / g
    N = np.concatenate([[0.0], np.cumsum(0.5 * (f[1:] + f[:-1]) * np.diff(a))])
    up = np.nonzero(w > 0)[0]                   # above the data nothing is known: the count stops there
    return float(N[up[0]] if len(up) else N[-1]), float(np.mean(w != 0))


def allowable(n_fires, a_c, t, T, ds, dep, E, n=15.0, a_min=1e-6):
    """Largest starting depth that takes at least n_fires to 0.8 t. 0 when even a_min does not."""
    if fires(a_min, a_c, t, T, ds, dep, E, n)[0] < n_fires:
        return 0.0
    lo, hi = a_min, A_END * t
    for _ in range(50):
        m = math.sqrt(lo * hi)
        lo, hi = (m, hi) if fires(m, a_c, t, T, ds, dep, E, n)[0] >= n_fires else (lo, m)
    return lo


def assess(res, depth=None, aspect=1.0, n_fires=None):
    """The flaw over the cooled wall of an analysed engine. -> dict(status, rows per station, worst, allowable, ...)."""
    from bsep_sim.structures import allowables as al
    from bsep_sim.structures.checks import fires_needed
    cfg, s = res.config, res.config.structures
    if s is None or not getattr(res, "structures", None):
        raise ValueError("the crack check needs a structures block and wall stresses (cooling, tensile data at the wall temperature)")
    if not 0.0 < aspect <= 1.0:
        raise ValueError("aspect is the depth over half the surface length, above 0 and up to 1")
    f = s.flaw
    depth = depth if depth is not None else f.depth if f else None
    if depth is not None and not depth > 0.0:
        raise ValueError("the depth of the flaw must be above 0")
    aspect = f.aspect if f and aspect == 1.0 else aspect
    need = n_fires or fires_needed(s)
    n = need or SHOWN_FIRES
    out = dict(depth=depth, aspect=aspect, n_fires=n, rows=[], K_Ic=K_IC)
    if not cfg.liner.startswith("IN718"):
        return dict(out, status=NOT, why=f"growth data are held for IN718 only, the liner is {cfg.liner}", worst=None)
    Sc, st = al.yield_strength(s.T_start, s.tensile_condition, True), []
    cold = al.tensile(s.T_start, s.tensile_condition, True)
    for c in res.circuits:                       # the order of res.structures. Two legs or circuits can stand at the same x, each with its own coolant
        for leg in c["legs"]:
            st += [(float(b), float(c["channels"].section(float(x), float(res.contour.radius(float(x))))[2])) for x, b in zip(leg.x, leg.T_b)]
    for r, (Tb, t) in zip(res.structures, st, strict=True):
        e = lambda T: al.thermal_strain(T, True, s.expansion_condition)          # noqa: E731
        deps = abs(e(r.T_wg) - e(Tb))
        E, nu = al.youngs_modulus(0.5 * (r.T_wg + r.T_wc), s.modulus_condition, True), r.stress.nu
        row = dict(x=float(r.x), T_wg=float(r.T_wg), T_wc=float(r.T_wc), t=t, strain=deps)
        if r.T_wg <= T_END:
            hot = al.tensile(r.T_wg, s.tensile_condition, True)
            Sh = hot["Sy"]
            m = row["exponent"] = max(exponent(q["Sy"], q["Su"]) for q in (cold, hot))          # the larger one drives the crack harder
            for part in ("full", "tension"):
                ds, dep = cycle(deps, E, nu, Sh, Sc, part)
                k = "" if part == "full" else "_tension"
                row["allowable" + k] = allowable(n, aspect, t, r.T_wg, ds, dep, E, m)
                if depth is not None:
                    row["fires" + k], row["beyond" + k] = fires(depth, aspect, t, r.T_wg, ds, dep, E, m)
                if part == "full":
                    row.update(stress=ds, plastic=dep)
            row["K_end"] = Sc * math.sqrt(math.pi * A_END * t * shape(aspect, A_END))
        out["rows"].append(row)
    known = [r for r in out["rows"] if "allowable" in r]
    out["not_covered"], out["stations"] = len(out["rows"]) - len(known), len(out["rows"])
    why = [] if need else [f"the number of fires is not given (structures.n_fires or required_cycles). Shown for {n}"]
    if s.printed != "wrought" or s.tensile_condition.startswith("lpbf"):
        why.append("the wall is printed and the growth data are of wrought metal")
    why += [f"{out['not_covered']} of {out['stations']} stations are above {T_END:.0f} K, where no growth data are held"] if out["not_covered"] else []
    if not known:
        return dict(out, status=NOT, why=". ".join(why), worst=None)
    w = out["worst"] = min(known, key=lambda r: r["allowable"])
    out.update(allowable=w["allowable"], allowable_tension=min(r["allowable_tension"] for r in known), K_end=max(r["K_end"] for r in known))
    bad = []
    if depth is None:
        why.append("no flaw depth is given (structures.flaw.depth), so only the largest depth that survives is known")
    else:
        q = min(known, key=lambda r: r["fires"])
        out.update(fires=q["fires"], fires_tension=min(r["fires_tension"] for r in known), x_fires=q["x"])
        b = max(known, key=lambda r: r["beyond"])
        if b["beyond"]:
            out["beyond"] = b["beyond"]
            why.append(f"{100 * b['beyond']:.0f} % of the crack depths at x = {1e3 * b['x']:.0f} mm are outside the growth data, on a line carried on")
        if q["fires"] < n:
            # the count stops where the driving force is above the data, which is before the end of the wall
            left = depth < A_END * q["t"] and held(driving(A_END * q["t"], aspect, q["t"], q["stress"], q["plastic"], al.youngs_modulus(0.5 * (q["T_wg"] + q["T_wc"]), s.modulus_condition, True), q["exponent"]), q["T_wg"]) > 0
            bad.append(f"a flaw {1e3 * depth:.3g} mm deep {'leaves the growth data after' if left else 'grows through 0.8 of the wall in'} {q['fires']:.0f} fires at x = {1e3 * q['x']:.0f} mm, {n} are needed")
    if out["K_end"] > K_IC:
        bad.append(f"the wall can break before it leaks: {out['K_end'] / 1e6:.0f} against {K_IC / 1e6:.0f} MPa m^0.5")
    return dict(out, status=FAIL if bad else NOT if why else PASS, why=". ".join(bad + why))


def add_cli(sub):
    from bsep_sim.cli import STRICT
    p = sub.add_parser("flaw", help="growth of a flaw in the hot wall over the fires, and the largest flaw that survives them (docs/models/structures-crack.md)")
    p.add_argument("config", help="design file with cooling and structures")
    p.add_argument("--depth", type=float, default=None, help="depth of the flaw, mm (default structures.flaw.depth)")
    p.add_argument("--aspect", type=float, default=1.0, help="depth over half the surface length, up to 1 for a half circle")
    p.add_argument("--fires", type=int, default=None, help="fires to survive (default the larger of structures.n_fires and required_cycles)")
    p.add_argument("--strict", action="store_true", help=STRICT)


def run_cli(a, cfg):
    from bsep_sim.engine.analysis import analyze
    o = assess(analyze(cfg.model_copy(update=dict(transient=None, losses=None))), None if a.depth is None else a.depth * 1e-3, a.aspect, a.fires)
    print(f"flaw: {o['status']}" + (f". {o['why']}" if o["why"] else ""))
    if o["worst"]:
        w = o["worst"]
        print(f"  largest half-ellipse that survives {o['n_fires']} fires: {1e3 * o['allowable']:.3f} mm deep at x = {1e3 * w['x']:.0f} mm, wall {1e3 * w['t']:.2f} mm, {w['T_wg']:.0f} K, strain range {100 * w['strain']:.2f} %")
        print(f"  if only the tensile part of the cycle opens it: {1e3 * o['allowable_tension']:.3f} mm")
        if "fires" in o:
            print(f"  the given flaw lasts {o['fires']:.0f} fires, {o['fires_tension']:.0f} with the tensile part only")
    print("UNVALIDATED: growth data of wrought IN718, 538 to 649 C")
    from bsep_sim.cli import verdict_code
    return verdict_code(*(["flaw in the hot wall"] if o["status"] == s else [] for s in (FAIL, NOT)), a.strict)
