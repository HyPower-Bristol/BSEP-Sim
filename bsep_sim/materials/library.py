# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Material library: every property table in bsep_sim/tables/materials and every liner condition, ready to list, preview and
plot against each other (docs/models/materials.md).

Two kinds of entry share one form. A liner condition (materials/registry.py) can be chosen in a design. A table is one CSV file
as it was read from its source, which may hold several specimens or directions. Values are only ever the held points, in SI or
the unit of UNITS. Nothing is extended beyond the first and last point."""
from __future__ import annotations

import csv
import functools
import math

import numpy as np

from bsep_sim.materials import registry as rg

UNITS = dict(k="W/(m K)", cp="J/(kg K)", rho="kg/m3", E="GPa", nu="-", thermal_strain="-", alpha="1e-6/K", **{"yield": "MPa"}, uts="MPa",
             elongation="percent")
LABELS = dict(k="Thermal conductivity", cp="Specific heat", rho="Density", E="Young's modulus", nu="Poisson's ratio",
              thermal_strain="Thermal strain", alpha="Mean expansion coefficient", **{"yield": "Yield strength, 0.2 %"}, uts="Tensile strength",
              elongation="Elongation")
# start of the property name in the tables: (key, {unit in the file: factor to UNITS})
_NAMES = (("thermal_conductivity", "k", {"W/(m K)": 1.0}), ("specific_heat", "cp", {"J/(g K)": 1e3, "J/(kg K)": 1.0}),
          ("density", "rho", {"kg/m3": 1.0}), ("E", "E", {"GPa": 1.0}), ("poisson_ratio", "nu", {"": 1.0, "-": 1.0}),
          ("thermal_strain", "thermal_strain", {"-": 1.0, "mm/mm": 1.0}), ("thermal_expansion_percent", "thermal_strain", {"percent": 0.01}),
          ("CTE_mean", "alpha", {"1e-6/K": 1.0, "ppm/K": 1.0, "1/K": 1e6}), ("yield_0.2", "yield", {"MPa": 1.0}), ("UTS", "uts", {"MPa": 1.0}),
          ("elongation", "elongation", {"percent": 1.0}))
_SKIP = ("_error", "_scatter", "NOT_USED", "_pure_Cu")
FAMILIES = (("GRCop", "GRCop"), ("CuCrZr", "CuCrZr"), ("NARloy", "NARloy-Z"), ("OFHC", "Copper"), ("copper", "Copper"),
            ("AlSi10Mg", "AlSi10Mg"), ("Haynes", "Haynes"), ("IN718", "IN718"), ("c103", "Niobium C-103"), ("carbon_carbon", "Carbon-carbon"),
            ("graphite", "Graphite"), ("ti6al4v", "Ti-6Al-4V"))
KEY_PROPS = ("k", "yield", "uts", "E", "thermal_strain", "cp", "rho")
MAX_COMPARE = 6


def short(prop):
    """Name of a property inside a sentence."""
    s = LABELS[prop].split(",")[0]
    return s if s.startswith(("Young", "Poisson")) else s.lower()


def family(name):
    low = name.lower()
    return next((f for start, f in FAMILIES if low.startswith(start.lower())), "Other")


def _canonical(prop, unit):
    if any(s in prop for s in _SKIP):
        return None
    for start, key, units in _NAMES:
        if (prop == start or prop.startswith(start + "_")) and unit in units:
            return key, units[unit], prop[len(start):].strip("_")
    return None


@functools.lru_cache(maxsize=1)
def tables():
    """{file stem: dict(props={key: {series label: dict(T, v, source, note)}}, sources)} of every CSV in bsep_sim/tables/materials."""
    out = {}
    for path in sorted(rg._DIR.glob("*.csv")):
        acc = {}
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(q for q in f if not q.startswith("#")):
                T, v, c = rg._num(r["T_K"]), rg._num(r["value"]), _canonical(r["property"], r["unit"])
                if T is None or v is None or c is None or not math.isfinite(v):
                    continue
                key, factor, tag = c
                # one line per specimen, direction or source. A file can hold the same property from two sources
                lab = " ".join(q for q in (tag.replace("_", " "), "" if not r["source"] else r["source"].split(";")[0][:60]) if q)
                s = acc.setdefault(key, {}).setdefault(lab, dict(T=[], v=[], source=f"{r['source']}; {r['page_or_table']}", note=r["notes"]))
                s["T"].append(T)
                s["v"].append(v * factor)
        for series in acc.values():
            for s in series.values():
                o = np.argsort(s["T"], kind="stable")
                s["T"], s["v"] = [s["T"][i] for i in o], [s["v"][i] for i in o]
        out[path.stem] = dict(props=acc, sources=sorted({s["source"].split(";")[0] for x in acc.values() for s in x.values()}))
    return out


def yield_flux(name, T):
    """Heat flux times wall thickness [W/m] at which a fully restrained flat wall of liner `name` first yields from the
    through-thickness gradient alone: 2 (1 - nu) k Sy / (E alpha), all at T. None where k, Sy, E or the expansion is not held at T.
    A Poisson's ratio held at one temperature only is used as it is."""
    m = rg.get(name)
    if "nu" not in m.props or any(p not in m.props or not m.props[p].inside(T) for p in ("k", "yield", "E", "thermal_strain")):
        return None
    at = {p: m.props[p].at(T) for p in ("k", "yield", "E", "nu")}
    t = m.props["thermal_strain"]
    dT = min(25.0, t.span[1] - T, T - t.span[0]) if t.span[0] + 1 < T < t.span[1] - 1 else None
    if dT is None:
        return None
    alpha = (t.at(T + dT) - t.at(T - dT)) / (2 * dT)
    return 2 * (1 - at["nu"]) * at["k"] * at["yield"] * 1e6 / (at["E"] * 1e9 * alpha)


def card(name, T):
    """Preview of one liner condition at temperature T [K]: each property's value there, or why there is none."""
    m = rg.get(name)
    rows = []
    for p in (*KEY_PROPS, "nu", "elongation"):
        pr = m.props.get(p)
        if pr is None:
            rows.append(dict(prop=p, label=LABELS[p], unit=UNITS[p], value=None, why="not held"))
            continue
        lo, hi = pr.span
        single = hi - lo < 1e-9
        ok = pr.inside(T)
        rows.append(dict(prop=p, label=LABELS[p], unit=UNITS[p], value=pr.at(T) if ok or single else None, T_lo=lo, T_hi=hi, points=len(pr.T),
                         how=pr.how, source=pr.source, condition=pr.condition, borrowed=pr.borrowed or "", note=pr.note,
                         why="" if ok else f"held at {lo:.0f} K only" if single else f"held from {lo:.0f} to {hi:.0f} K"))
    return dict(liner=name, family=family(name), description=m.description, T=T, props=rows, yield_flux=yield_flux(name, T),
                structural_missing=m.missing(rg.STRUCTURAL_REQUIRED), T_wg_limit=m.T_wg_limit, T_wg_limit_basis=m.T_wg_limit_basis,
                T_wg_caution=m.T_wg_caution, T_melt=m.T_melt, T_melt_kind=m.T_melt_kind, oxygen_note=m.oxygen_note)


def cards(T):
    """The previews of every liner at one temperature, for the picker."""
    if not 0 < T < 5000:
        raise ValueError("temperature: 0 to 5000 K")
    return dict(T=T, liners=[card(n, T) for n in rg.NAMES])


def index():
    """Every entry with the properties and spans it holds: liners first, then the tables."""
    out = []
    for n in rg.NAMES:
        m = rg.get(n)
        out.append(dict(id="liner:" + n, name=n, kind="liner", family=family(n), description=m.description,
                        props={p: list(pr.span) for p, pr in m.props.items() if p in UNITS}, sources=sorted({pr.source.split(";")[0] for pr in m.props.values()}),
                        borrowed=sorted(m.borrowed())))
    for n, t in tables().items():
        out.append(dict(id="table:" + n, name=n, kind="table", family=family(n), description="property table as read from its source",
                        props={p: [min(s["T"][0] for s in x.values()), max(s["T"][-1] for s in x.values())] for p, x in t["props"].items()},
                        sources=t["sources"], borrowed=[]))
    return out


def series(entry, prop):
    """[dict(label, T, v, source, note, borrowed)] of one property of an entry id, at the held points. Empty when it holds none."""
    if prop not in UNITS:
        raise ValueError(f"unknown property {prop!r}. Choose from {', '.join(UNITS)}")
    kind, _, name = str(entry).partition(":")
    if kind == "liner":
        pr = rg.get(name).props.get(prop)
        return [] if pr is None else [dict(label=name, T=[float(q) for q in pr.T], v=[float(q) for q in pr.v], source=pr.source, note=pr.note,
                                           borrowed=pr.borrowed or "")]
    if kind == "table" and name in tables():
        return [dict(label=f"{name} {lab}".strip(), T=list(s["T"]), v=list(s["v"]), source=s["source"], note=s["note"], borrowed="")
                for lab, s in tables()[name]["props"].get(prop, {}).items()]
    raise ValueError(f"unknown material {entry!r}")


def compare(entries, prop):
    """The series of up to MAX_COMPARE entries on one property, the entries that hold none of it, and the common temperature span."""
    if not 1 <= len(entries) <= MAX_COMPARE:
        raise ValueError(f"compare 1 to {MAX_COMPARE} materials")
    found = {e: series(e, prop) for e in dict.fromkeys(entries)}
    held = [s for x in found.values() for s in x]
    lo, hi = max((s["T"][0] for s in held), default=None), min((s["T"][-1] for s in held), default=None)
    return dict(prop=prop, label=LABELS[prop], unit=UNITS[prop], series=[dict(s, id=e) for e, x in found.items() for s in x],
                missing=[e for e, x in found.items() if not x], common_span=[lo, hi] if held and hi > lo else None)


def add_cli(sub):
    m = sub.add_parser("materials", help="material library: list, preview, compare, or try other liners in a design (docs/models/materials.md)")
    m.add_argument("names", nargs="*", help="liner or table names: one previews it, two or more compare them")
    m.add_argument("--property", default="k", choices=list(UNITS), help="property to compare (default k)")
    m.add_argument("--T", type=float, default=600.0, help="temperature of the preview, K")
    m.add_argument("--design", default=None, metavar="CONFIG", help="what-if table: this design with each liner that has the data (or with the names given)")
    m.add_argument("-o", "--out", default=None, help="also write the result as JSON")


def _entry(name):
    if ":" in name:
        return name
    return ("liner:" if name in rg.NAMES else "table:") + name


def run_cli(a):
    if a.design:
        d = _cli_design(a)
    elif not a.names:
        d = index()
        for e in d:
            print(f"{e['kind']:5s}  {e['name']}\n         " + ", ".join(f"{p} {lo:.0f}-{hi:.0f} K" for p, (lo, hi) in e["props"].items()))
    elif len(a.names) == 1 and _entry(a.names[0]).startswith("liner:"):
        d = card(a.names[0].removeprefix("liner:"), a.T)
        print(f"{d['liner']}: {d['description']}\nat {a.T:g} K")
        for r in d["props"]:
            v = f"{r['value']:.5g} {r['unit']}" if r["value"] is not None else "NOT HELD"
            print(f"  {r['label']:28s} {v:20s} {r['why']}{'  borrowed: ' + r['borrowed'] if r.get('borrowed') else ''}")
        lim = "none held" if d["T_wg_limit"] is None else f"{d['T_wg_limit']:.0f} K"
        print(f"  hot-wall limit {lim} ({d['T_wg_limit_basis']})")
        if d["yield_flux"]:
            print(f"  heat flux x thickness at first yield {d['yield_flux'] * 1e-3:.2f} kW/m (restrained flat wall)")
    else:
        d = compare([_entry(n) for n in a.names], a.property)
        print(f"{d['label']}, {d['unit']}")
        for s in d["series"]:
            print(f"  {s['label']}\n    " + "  ".join(f"{T:.0f} K {v:.4g}" for T, v in zip(s["T"], s["v"])) + f"\n    {s['source']}")
        for e in d["missing"]:
            print(f"  {e}: NOT HELD")
    if a.out:
        import json
        from pathlib import Path
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(d, indent=1), encoding="utf-8")
        print(f"written to {a.out}")
    return 0


def _cli_design(a):
    from bsep_sim.engine import io
    from bsep_sim.server import cae_studies, tier3
    names = a.names or [n for n in rg.NAMES if not rg.get(n).missing(("k", *rg.STRUCTURAL_REQUIRED))]
    d = cae_studies.st_materials(io.load(a.design), dict(liners=names), tier3.Ctx())
    print(f"{'liner':38s} {'hot wall K':>10s} {'limit K':>8s} {'margin K':>9s} {'yield SF':>9s} {'shakedown':>10s}  {'wall temperature':27s} stress")
    f = lambda v, n: "-" if v is None else f"{v:.{n}f}"                                                   # noqa: E731
    for r in d["rows"]:
        if r.get("error"):
            print(f"{r['liner']:38s} NOT CHECKED: {r['error']}")
            continue
        print(f"{r['liner']:38s} {f(r['T_wg_max_K'], 0):>10s} {f(r['limit_K'], 0):>8s} {f(r['wall_margin_K'], 0):>9s} "
              f"{f(r['min_sf_yield'], 2):>9s} {f(r['max_shakedown_ratio'], 2):>10s}  {r['wall_state']:27s} {r['stress_state']}")
    return d
