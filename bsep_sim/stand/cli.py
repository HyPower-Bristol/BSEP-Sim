# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Commands of the test stand: `bsep stand`, `bsep readings`, `bsep water` and `bsep hazard` (docs/models/stand.md)."""
from __future__ import annotations

from pathlib import Path

from bsep_sim.textio import dump_json

BAR = 1e5
CMDS = ("readings", "stand", "water", "hazard")


def add_cli(sub):
    p = sub.add_parser("readings", help="expected load cell, flow meter and pressure readings of a planned fire, and how well the results will be known")
    p.add_argument("hardware", help="as-built engine file (.yaml) or an engine config")
    p.add_argument("--pc", type=float, default=None, help="chamber pressure, bar abs (default: the design point)")
    p.add_argument("--of", type=float, default=None, help="O/F (default: the design point)")
    p.add_argument("--p-amb", type=float, default=None, help="ambient pressure at the site, bar abs (default 1.01325)")
    p.add_argument("--eta", type=float, default=None, help="c* efficiency")
    p.add_argument("--instruments", default=None, metavar="FILE.yaml", help="instrument list with ranges and stated errors")
    p.add_argument("--example", action="store_true", help="use a made-up instrument list")
    p.add_argument("-o", "--out", default=None, help="folder for readings.json and readings.csv (default runs/<name>_readings)")

    p = sub.add_parser("stand", help="test stands on record: list, show, or check a planned fire against limits, flows, tanks and channels")
    p.add_argument("action", choices=("list", "show", "check", "save"))
    p.add_argument("hardware", nargs="?", default=None, help="check: as-built engine file (.yaml) or an engine config")
    p.add_argument("--stand", default=None, metavar="NAME", help="a stand on record, or a stand file (.yaml)")
    p.add_argument("--pc", type=float, default=None, help="chamber pressure, bar abs (default: the design point)")
    p.add_argument("--of", type=float, default=None, help="O/F (default: the design point)")
    p.add_argument("--p-amb", type=float, default=None, help="ambient pressure, bar abs (default 1.01325)")
    p.add_argument("--eta", type=float, default=None, help="c* efficiency")
    p.add_argument("--burn", type=float, default=None, help="burn time, s")
    p.add_argument("-o", "--out", default=None, help="folder for stand.json (default runs/<name>_stand)")

    p = sub.add_parser("water", help="plan a run with water in the jacket: which flow gives a well measured heat load, no boiling and enough pressure")
    p.add_argument("hardware", help="as-built engine file (.yaml) or an engine config")
    p.add_argument("--pc", type=float, default=None, help="chamber pressure, bar abs (default: the design point)")
    p.add_argument("--of", type=float, default=None, help="O/F (default: the design point)")
    p.add_argument("--p-amb", type=float, default=None, help="ambient pressure, bar abs (default 1.01325)")
    p.add_argument("--eta", type=float, default=None, help="c* efficiency")
    p.add_argument("--burn", type=float, default=None, help="burn time, s (default 5)")
    p.add_argument("--run", default=None, metavar="FILE.yaml", help="water supply, instruments and wanted error (class WaterRun)")
    p.add_argument("--example", action="store_true", help="use a made-up water supply")
    p.add_argument("-o", "--out", default=None, help="folder for water.json and water.csv (default runs/<name>_water)")

    p = sub.add_parser("hazard", help="separation distances of a stand with liquid oxygen and fuel, and the size of an oxygen spill")
    p.add_argument("config", help="engine config (.yaml), for the propellants")
    for n, h in (("ox", "all liquid oxygen on the stand, kg"), ("fuel", "all fuel on the stand, kg"), ("people", "distance to the nearest unprotected person or building in use, m"), ("road", "distance to the nearest public road or path, m"),
                 ("store", "distance to the next stand or propellant store, m"), ("spill", "liquid oxygen spilt, kg")):
        p.add_argument(f"--{n}", type=float, default=None, help=h)
    p.add_argument("--no-fragments", action="store_true", help="propellants held by thin casings or none: blast distance only")
    p.add_argument("--barricade", action="store_true", help="a barricade stands between this stand and the next")
    p.add_argument("-o", "--out", default=None, help="folder for hazard.json (default runs/<name>_hazard)")


def _yaml(path, key):
    import yaml
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError(f"{path}: expected a mapping")
    return d.get(key, d)


def _setting(a, hw):
    from bsep_sim.engine.offdesign import setting_from_args
    if a.pc is None:
        a.pc = hw.design.pc / BAR
    if a.of is None:
        a.of = hw.config.operating.of
    return setting_from_args(a)


def _finish(out, name, data, flags, failed=(), open_=(), strict=False):
    """Write the result and return the exit code: 3 when a check failed (docs/models/design-report.md#exit-codes)."""
    from bsep_sim.cli import _flags, verdict_code
    from bsep_sim.report.document import _json_default
    _flags(flags)
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(dump_json(data, indent=1, default=_json_default), encoding="utf-8")
    print(f"\nwritten to {out}")
    return verdict_code(failed, open_, strict)


def _open_flags(flags):
    return [f.removeprefix("NOT CHECKED").lstrip(": ").split(". ")[0] for f in flags if f.startswith("NOT CHECKED")]


def _pct(v):
    return None if v is None else 100.0 * v


def _readings(a):
    from bsep_sim.cli import _table, _write_csv
    from bsep_sim.engine.offdesign import load_hardware
    from bsep_sim.stand import readings as R
    if bool(a.instruments) == a.example:
        raise ValueError("give an instrument list with --instruments FILE.yaml, or --example for a made-up one")
    hw = load_hardware(a.hardware)
    spec = R.Readings(**(R.EXAMPLE if a.example else _yaml(a.instruments, "readings")))
    o = R.sheet(hw, _setting(a, hw), spec)
    s = o["setting"]
    print(f"{hw.name}: Pc {s['pc'] / BAR:.2f} bar, O/F {s['of']:.3f}, ambient {s['p_amb'] / BAR:.4f} bar, c* efficiency {s['eta_cstar']:.3f}\n")
    scale = {"Pa": (1 / BAR, "bar"), "m3/s": (1e3, "L/s")}
    rows = []
    for r in o["instruments"]:
        k, u = scale.get(r["unit"], (1.0, r["unit"]))
        rows.append(dict(instrument=r["name"], reading=r["reading"] * k, unit=u, full_scale_pct=_pct(r["share"]), error_pct=_pct(r["rel"]), pulses_per_s=r.get("pulses")))
    _table(rows)
    print("\nresults of the fire:")
    _table([dict(result=r["name"], expected=r["value"], error_pct=_pct(r["rel"])) for r in o["results"]])
    t = o["site"]
    print(f"\nthrust {t['thrust']:.0f} N here, {t['standard']:.0f} N at 1.01325 bar, {t['vacuum']:.0f} N in vacuum. 10 mbar more ambient pressure takes {-10 * t['per_mbar']:.1f} N")
    if o["checks"]:
        print("\nchecks:")
        _table(o["checks"], ["quantity", "sim", "hand", "ratio", "method"])
    out = Path(a.out or f"runs/{hw.name.replace(' ', '_')}_readings")
    out.mkdir(parents=True, exist_ok=True)
    _write_csv(out / "readings.csv", rows)
    return _finish(out, "readings.json", dict(spec=spec.model_dump(mode="json"), result=o), o["flags"])


def _record(name):
    from bsep_sim.stand import library as L
    if not name:
        raise ValueError("name a stand with --stand. On record: " + ", ".join(L.names()))
    return L.own(L.read(name)) if str(name).endswith((".yaml", ".yml")) else L.get(name)


def _show(v, unit):
    return None if v is None else v / BAR if unit == "Pa" else v


def _stand(a):
    from bsep_sim.cli import _table
    from bsep_sim.stand import library as L
    if a.action == "list":
        rows = []
        for n in L.names():
            r = L.get(n)
            lim = [v for v in r.limits.model_dump().values() if v is not None]
            rows.append(dict(stand=n, limits=len(lim), channels=len(r.channels), instruments=len(r.readings.instruments) if r.readings else 0, notes=r.notes.split(".")[0]))
        _table(rows)
        return 0
    rec = _record(a.stand)
    if a.action == "save":
        print(f"saved to {L.save(rec)}")
        return 0
    if a.action == "show":
        print(f"{rec.name}. {rec.notes}\n")
        _table([dict(limit=k, value=str(v), source=rec.source.get(k, "") or ("changed by the user" if k in rec.changed else "none")) for k, v in rec.limits.model_dump().items() if v is not None] or [dict(limit="none on record")])
        print("\nchannels:")
        _table([dict(quantity=k, channel=v) for k, v in rec.channels.items()] or [dict(quantity="none on record")])
        return 0
    if not a.hardware:
        raise ValueError("bsep stand check needs an engine config or hardware file")
    from bsep_sim.engine.offdesign import load_hardware
    hw = load_hardware(a.hardware)
    o = L.check_fire(hw, _setting(a, hw), rec, a.burn)
    print(f"{hw.name} at {a.pc:g} bar, O/F {a.of:g} on {rec.name}: {o['verdict'].upper()}\n")
    _table([dict(check=r["name"], value=_show(r["value"], r["unit"]), limit=_show(r["limit"], r["unit"]), unit="bar" if r["unit"] == "Pa" else r["unit"], kind=r["kind"], status=r["status"],
                 source=r["source"][:60]) for r in o["rows"]])
    return _finish(Path(a.out or f"runs/{hw.name.replace(' ', '_')}_stand"), "stand.json", dict(stand=rec.model_dump(mode="json"), result=o), o["flags"],
                   [r["name"] for r in o["rows"] if r["status"] == "fail"], [r["name"] for r in o["rows"] if r["status"] == "not checked"] + _open_flags(o["flags"]), a.strict)


def _water(a):
    from bsep_sim.cli import _table, _write_csv
    from bsep_sim.engine.offdesign import load_hardware
    from bsep_sim.stand import water as W
    if bool(a.run) == a.example:
        raise ValueError("give the water supply with --run FILE.yaml, or --example for a made-up one")
    hw = load_hardware(a.hardware)
    w = W.WaterRun(**(W.EXAMPLE if a.example else _yaml(a.run, "water")))
    o = W.plan(hw, _setting(a, hw), w)
    print(f"{hw.name} at {a.pc:g} bar, O/F {a.of:g}, water at {w.p_in / BAR:.1f} bar and {w.T_in:.0f} K\n")
    rows = [dict(kg_s=r["mdot"], heat_kW=None if r.get("Q") is None else r["Q"] / 1e3, rise_K=r.get("rise"), out_bar=None if r.get("p_out") is None else r["p_out"] / BAR, hot_wall_K=r.get("T_wg"),
                 wall_below_boiling_K=r.get("wall_margin"), error_pct=_pct(r.get("error")), use="yes" if r["usable"] else "; ".join(r["why"])) for r in o["rows"]]
    _table(rows)
    k = o["pick"]
    if k:
        print(f"\nflow to use {k['mdot']:.3f} kg/s, {k['water_used']:.1f} kg for the burn. " + ("" if k["settle"] is None else f"The reading settles in {k['settle']:.1f} s. ")
              + ("" if k["factor_error"] is None else f"The heat load factor will be known to {100 * k['factor_error']:.1f} %."))
        if o["fuel"]["Q"]:
            print(f"cooled by its fuel the same fire gives {o['fuel']['Q'] / 1e3:.0f} kW")
        print("\nchecks:")
        _table(o["checks"], ["quantity", "sim", "hand", "ratio", "method"])
    out = Path(a.out or f"runs/{hw.name.replace(' ', '_')}_water")
    out.mkdir(parents=True, exist_ok=True)
    _write_csv(out / "water.csv", rows)
    return _finish(out, "water.json", dict(run=w.model_dump(mode="json"), result=o), o["flags"], [] if k else ["no water flow in this range works"], _open_flags(o["flags"]), a.strict)


def _hazard(a):
    from bsep_sim.cli import _table
    from bsep_sim.engine import io
    from bsep_sim.stand import hazard as H
    cfg = io.load(a.config)
    s = H.Site(ox_mass=a.ox, fuel_mass=a.fuel, people=a.people, road=a.road, store=a.store, spill=a.spill, fragments=not a.no_fragments, barricade=a.barricade)
    o = H.distances(cfg.operating.oxidizer, cfg.operating.fuel, s)
    print(f"{cfg.name}: {o['oxidiser']} and {o['fuel']}, {o['source']}\n")
    if o["equivalent"] is not None:
        print(f"{o['total']:g} kg of propellant counts as {o['equivalent']:.1f} kg of explosive ({100 * o['factor']:g} %)")
        print(f"distance for blast alone {o['blast']:.0f} m" + (f", for fragments {o['fragment']:.0f} m" if o["fragment"] else "") + "\n")
    print(f"{o['verdict'].upper()}" + (f": the standard gives no distance for so little propellant, {o['decides']} has to decide" if o["decides"] and o["verdict"] != "fail" else "") + "\n")
    _table([dict(what=r["name"], needed_m=r["need"], entered_m=r["have"], state=r["status"], note="WARNING: closer than the table" if r["close"] else "guide only" if r["guide"] else "") for r in o["rows"]])
    if o["spill"]:
        q = o["spill"]
        print(f"\n{q['mass']:g} kg of oxygen gives {q['gas']:.1f} m3 of gas, enough to bring {q['mixed']:.0f} m3 of air to 23.5 % oxygen (a half ball of {q['radius']:.1f} m)")
    print("\nchecks:")
    _table(o["checks"], ["quantity", "sim", "hand", "ratio", "method"])
    out = Path(a.out or f"runs/{cfg.name.replace(' ', '_')}_hazard")
    out.mkdir(parents=True, exist_ok=True)
    return _finish(out, "hazard.json", dict(site=s.model_dump(mode="json"), result=o), o["flags"],
                   [r["name"] for r in o["rows"] if r["status"] == "fail"], [r["name"] for r in o["rows"] if r["status"] == "not checked"] + _open_flags(o["flags"]), a.strict)


def cli_main(a):
    return dict(readings=_readings, stand=_stand, water=_water, hazard=_hazard)[a.cmd](a)
