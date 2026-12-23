# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Propellant pairs side by side: ideal performance of each at its best mixture ratio (docs/models/propellants.md, "Comparing pairs")."""
from __future__ import annotations

import math

from bsep_sim.thermochem import cea, userprop

DEFAULT_PAIRS = ("LOX/IPA", "LOX/ETHANOL", "LOX/METHANE", "LOX/RP1", "N2O/IPA", "N2O/ETHANOL")
FUEL_T = dict(METHANE=111.67)               # normal boiling point; other fuels at 293.15 K
N2O_T = 288.15
OF_RANGE = {"LOX": (0.6, 5.0), "N2O": (1.5, 12.0)}
COLUMNS = (("of", ""), ("isp_amb_s", "s"), ("isp_vac_s", "s"), ("cstar_m_s", "m/s"), ("tc_K", "K"), ("mw", "g/mol"), ("gamma", ""), ("bulk_density", "kg/m3"), ("density_isp", "kg s/m3"))


def parse_pair(text):
    """'N2O/ETHANOL:w=0.1' -> (ox, fuel spec, label). The oxidiser comes first."""
    ox, _, fuel = str(text).strip().partition("/")
    ox = ox.upper()
    base, _, tail = fuel.partition(":")
    fuel = base.upper() + (":" + tail.lower() if tail else "")
    if ox not in cea.OXIDIZERS:
        raise ValueError(f"propellant pair {text!r}: write OXIDISER/FUEL with the oxidiser one of {', '.join(cea.OXIDIZERS)}")
    cea.parse_fuel(fuel)
    return ox, fuel, f"{ox}/{fuel}"


def _density(name, T, p, user_density=None):
    from bsep_sim.engine.hardware import density
    if userprop.is_user(name):
        return user_density
    if ":w=" in name:
        return None                       # no density model for water blends
    if name == "N2O":                     # saturated liquid when the tank pressure is the vapour pressure
        from bsep_sim.props import n2o
        return float(n2o.liquid(T, max(p, n2o.psat(T))).rho)
    return density(name, T, p)


def best_of(perf, lo, hi, key="isp_amb", n=23):
    """Mixture ratio of the largest `key` of perf(of): grid, then golden section to 1e-3. Raises when the maximum sits on the range end."""
    g = (math.sqrt(5.0) - 1.0) / 2.0
    of = [lo * (hi / lo) ** (i / (n - 1)) for i in range(n)]
    val = []
    for x in of:
        try:
            v = float(getattr(perf(x), key))
        except ValueError:                # outside the burnable range
            v = -math.inf
        val.append(v if math.isfinite(v) else -math.inf)
    i = max(range(n), key=val.__getitem__)
    if i in (0, n - 1):
        raise ValueError(f"the best mixture ratio lies outside {lo:g} to {hi:g}")
    a, b = of[i - 1], of[i + 1]
    c, d = b - g * (b - a), a + g * (b - a)
    fc, fd = getattr(perf(c), key), getattr(perf(d), key)
    while b - a > 1e-3:
        if fc > fd:
            b, d, fd = d, c, fc
            c = b - g * (b - a)
            fc = getattr(perf(c), key)
        else:
            a, c, fc = c, d, fd
            d = a + g * (b - a)
            fd = getattr(perf(d), key)
    return 0.5 * (a + b)


def compare(pairs=DEFAULT_PAIRS, *, pc=40e5, eps=6.0, p_amb=101325.0, frozen=False, basis="isp_amb", of=None, fuel_T=None, n2o_T=N2O_T,
            dfh="chao_rossini_1965", sweep=0, users=()):
    """One row per pair at the same Pc, area ratio and ambient pressure, each at its own best O/F (or at `of`). Ideal CEA values, no efficiency.
    basis: 'isp_amb', 'isp_vac' or 'cstar', the quantity the best O/F maximises. users: [(label, ox spec, fuel spec, rho_ox, rho_fuel, ox_T, fuel_T)].
    sweep: number of O/F points per pair for a curve (0 = none). Returns dict(rows, curves, basis, notes)."""
    if basis not in ("isp_amb", "isp_vac", "cstar"):
        raise ValueError("basis must be isp_amb, isp_vac or cstar")
    for name, v in (("O/F", of), ("fuel temperature", fuel_T), ("N2O temperature", n2o_T)):
        if v is not None and not (math.isfinite(v) and v > 0):
            raise ValueError(f"{name} must be a finite number above 0, got {v}")
    if not (all(math.isfinite(v) for v in (pc, eps, p_amb)) and pc > 0 and eps > 1 and p_amb > 0):
        raise ValueError("chamber pressure and ambient pressure must be above 0 and the area ratio above 1")
    jobs = []
    for text in pairs:
        ox, fuel, label = parse_pair(text)
        base = fuel.partition(":")[0]
        jobs.append((label, ox, fuel, None, None, n2o_T if ox == "N2O" else None, fuel_T or FUEL_T.get(base, 293.15)))
    jobs += list(users)
    if not jobs:
        raise ValueError("no propellant pairs given")
    rows, curves = [], {}
    for label, ox, fuel, ro, rf, T_o, T_f in jobs:
        perf = lambda x: cea.performance(pc, x, eps, dfh, frozen=frozen, p_amb_pa=p_amb, fuel_T=T_f, fuel_p=pc, fuel=fuel, ox=ox, ox_T=T_o)          # noqa: B023, E731
        lo, hi = OF_RANGE.get(ox, (0.3, 12.0))
        try:
            x = float(of) if of is not None else best_of(perf, lo, hi, basis)
            p = perf(x)
        except (ValueError, RuntimeError) as e:
            rows.append(dict(pair=label, error=str(e)))
            continue
        ro_ = _density(ox, T_o or 90.17, 1.2 * pc, ro)
        rf_ = _density(fuel, T_f, 1.2 * pc, rf)
        bulk = (1 + x) / (x / ro_ + 1 / rf_) if ro_ and rf_ else float("nan")
        rows.append(dict(pair=label, of=x, isp_amb_s=float(p.isp_amb), isp_vac_s=float(p.isp_vac), cstar_m_s=float(p.cstar), tc_K=float(p.tc), mw=float(p.mw_chamber),
                         gamma=float(p.gamma_chamber), bulk_density=bulk, density_isp=bulk * float(p.isp_amb), mode=p.amb_mode))
        if sweep:
            pts = []
            for i in range(sweep):
                y = lo + (min(hi, 2.5 * x) - lo) * i / (sweep - 1)
                try:
                    q = perf(y)
                    pts.append(dict(of=y, isp_amb_s=float(q.isp_amb), isp_vac_s=float(q.isp_vac), cstar_m_s=float(q.cstar), tc_K=float(q.tc)))
                except (ValueError, RuntimeError):
                    pass
            curves[label] = pts
    notes = [f"ideal CEA values at {pc / 1e5:g} bar, area ratio {eps:g}, ambient {p_amb / 1e5:.4g} bar, {'frozen' if frozen else 'equilibrium'} expansion, no c* or nozzle efficiency",
             ("each pair at the O/F given" if of is not None else f"each pair at the O/F of its largest {dict(isp_amb='ambient Isp', isp_vac='vacuum Isp', cstar='c*')[basis]}"),
             f"fuels at 293.15 K, methane at 111.67 K, LOx at 90.17 K, N2O saturated at {n2o_T:g} K, unless a fuel temperature is given"]
    return dict(rows=rows, curves=curves, basis=basis, notes=notes)


def user_pairs(cfg):
    """The pair of a config with a user-defined propellant, in the form `users` takes, else []."""
    o = cfg.operating
    if not (o.user_fuel or o.user_oxidizer):
        return []
    p = o.prop
    ox = o.user_oxidizer.name if o.user_oxidizer else o.oxidizer
    fu = o.user_fuel.name if o.user_fuel else o.fuel
    return [(f"{ox}/{fu}", p["ox"], cea.split_pressure(p["fuel"])[0], o.user_oxidizer.density if o.user_oxidizer else None, o.user_fuel.density if o.user_fuel else None, o.ox_T, o.fuel_T)]
