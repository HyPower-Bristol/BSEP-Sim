# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep feed`: pressure budget, part sizes and burn of a pressure-fed system (docs/models/feed-system.md)."""
from __future__ import annotations

from pathlib import Path

from bsep_sim.textio import dump_json


def add_cli(sub):
    p = sub.add_parser("feed", help="pressure-fed supply: line, valve and bottle sizes, tank-to-chamber budget, burn with tank blowdown or regulator")
    p.add_argument("config")
    p.add_argument("--system", default=None, metavar="FILE.yaml", help="feed system file (default: the config's feed_system block)")
    p.add_argument("--example", action="store_true", help="use the made-up feed system of the demo engine")
    p.add_argument("--burn", type=float, default=5.0, metavar="S", help="burn time for the sizes and the burn march (default 5)")
    p.add_argument("--no-march", action="store_true", help="budget and sizes only")
    p.add_argument("--transient", choices=("start", "stop", "both"), default=None, help="also run the start or stop with pressure waves in the lines "
                   "(docs/models/feed-transient.md)")
    p.add_argument("--sequence", action="store_true", help="also plan the test order: purge, chill-down, start, stop and purge (docs/models/sequence.md)")
    p.add_argument("--calibrate", nargs="?", const="", default=None, metavar="FIRES.yaml", help="line loss factor and orifice area from measured fires: a file with a list called "
                   "fires, or none for the ones in the feed system. Writes the feed system with both as labelled inputs (docs/models/feed-calibration.md)")
    p.add_argument("--fire-csv", default=None, metavar="FILE.csv", help="with --calibrate: a reduced fire (docs/models/test-day.md). Needs --p-amb, and --tank-fuel or --tank-ox")
    p.add_argument("--p-amb", type=float, default=None, metavar="BAR", help="ambient pressure of --fire-csv")
    p.add_argument("--tank-fuel", type=float, default=None, metavar="BAR", help="gas pressure in the fuel tank in --fire-csv, abs")
    p.add_argument("--tank-ox", type=float, default=None, metavar="BAR", help="gas pressure in the oxidiser tank in --fire-csv, abs")
    p.add_argument("--err-flow", type=float, default=None, metavar="PCT", help="stated error of the flows in --fire-csv")
    p.add_argument("--err-p", type=float, default=None, metavar="BAR", help="stated error of the pressures in --fire-csv")
    p.add_argument("--gas-model", choices=("adiabatic", "isothermal"), default=None, help="override the heat-exchange limit of the gas")
    p.add_argument("-o", "--out", default=None, help="folder for feed.json and feed_burn.csv (default runs/<name>_feed)")


def load_system(cfg, path=None, example=False, gas_model=None):
    from bsep_sim.feed.spec import FeedSystem
    if path and example:
        raise ValueError("give --system or --example, not both")
    if path:
        import yaml
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError(f"{path}: expected a mapping with fuel and ox")
        fs = FeedSystem(**d.get("feed_system", d))
    elif example:
        from bsep_sim.feed.example import EXAMPLE
        fs = FeedSystem(**EXAMPLE)
    elif cfg.feed_system is not None:
        fs = cfg.feed_system
    else:
        raise ValueError("the config has no feed_system block: give --system FILE.yaml, or --example for the demo system")
    return fs.model_copy(update=dict(gas_model=gas_model)) if gas_model else fs


def _smallest(z):
    if "d_min" in z:
        return f"{z['d_min'] * 1e3:.2f} mm"
    return f"Kv {z['kv_min']:.2f}" if "kv_min" in z else "-"


def _transient(r):
    s = r.summary
    print(f"\n{s['what']}:")
    _tbl([dict(side=k, wave_m_s=d["wave_speed"], peak_bar=d["peak"] / 1e5, at_ms=d["peak_t"] * 1e3, sudden_stop_bar=d["joukowsky"] / 1e5,
               arrives_ms=None if d["arrives"] is None else d["arrives"] * 1e3) for k, d in s["sides"].items()])
    if s["what"] == "start" and s["t_ignition"] is not None:
        print(f"  burns at {s['t_ignition'] * 1e3:.1f} ms with {s['held_fuel'] * 1e3:.1f} g fuel and {s['held_ox'] * 1e3:.1f} g oxidiser collected, "
              + (f"{s['burns'] * 1e3:.1f} g can burn: at most {s['p_bound'] / 1e5:.0f} bar if all at once. {s['mass_at_pc'] * 1e3:.2f} g gives the steady Pc"
                 if s["screened"] else "HARD-START SCREEN NOT RUN"))
        if s["t_90"] is not None:
            print(f"  90 % of {s['pc_steady'] / 1e5:.2f} bar at {s['t_90'] * 1e3:.1f} ms")
    if r.checks:
        _tbl(r.checks, ["quantity", "sim", "hand", "ratio", "method"])


def _tbl(*a):
    from bsep_sim.cli import _table
    _table(*a)


def _trapped(rows):
    print("\nshut-in segments:")
    _tbl([dict(segment=o["name"], fluid=o["fluid"], bar_per_K=o["rate"] / 1e5, limit_bar=o["limit"] / 1e5, warming_K=o["rise_limit"], time_s=o.get("time_limit"),
               relief_mm2=o["relief"]["cda_needed"] * 1e6 if o.get("relief") else "not checked" if o.get("relief_missing") else None,
               relief_case=o["relief"]["state"] if o.get("relief") else None) for o in rows])


def load_fires(a):
    """The fires of --calibrate and --fire-csv, or None to use those of the feed system."""
    from bsep_sim.feed.spec import Fire
    fires = []
    if a.calibrate:
        import yaml
        d = yaml.safe_load(Path(a.calibrate).read_text(encoding="utf-8"))
        d = d.get("fires") if isinstance(d, dict) else d
        if not isinstance(d, list):
            raise ValueError(f"{a.calibrate}: expected a list called fires")
        fires += [Fire(**f) for f in d]
    if a.fire_csv:
        from bsep_sim.engine.offdesign import load_measured_csv
        from bsep_sim.feed.calibrate import from_measured
        if a.p_amb is None or (a.tank_fuel is None and a.tank_ox is None):
            raise ValueError("--fire-csv needs --p-amb, and --tank-fuel or --tank-ox: a reduced fire does not hold the tank pressures")
        m = load_measured_csv(a.fire_csv, a.p_amb * 1e5)
        e = (None if a.err_flow is None else a.err_flow / 100, None if a.err_p is None else a.err_p * 1e5)
        fires.append(Fire(name=m.label[:120], **{s: from_measured(m, s, p * 1e5, *e) for s, p in (("fuel", a.tank_fuel), ("ox", a.tank_ox)) if p is not None}))
    return fires or None


def _calibrate(a, cfg, fs):
    import yaml

    from bsep_sim.cli import _flags, flag_code
    from bsep_sim.feed import calibrate as K
    from bsep_sim.feed.verdict import FAILED
    from bsep_sim.report.document import _json_default
    from bsep_sim.server.compute import analyse_cooled
    fires = load_fires(a)
    if fires is not None:
        fs = fs.model_copy(update=dict(fires=fires))
    o = K.calibrate(analyse_cooled(cfg)[0], fs)

    def bar(v):
        return None if v is None else v / 1e5
    for s, r in o["sides"].items():
        print(f"\n{K.WORD[s]}:")
        _tbl([dict(fire=x["name"], kg_s=x["mdot"], loss_bar=bar(x["loss"]), calculated_bar=bar(x["model_loss"]), factor=x["factor"], error=x["err_factor"], orifice_mm2=None if x["cda"] is None else x["cda"] * 1e6,
                   inlet_off_before_bar=bar(x["before"]), after_bar=bar(x.get("after")), left_out_bar=bar(x.get("held_out"))) for x in r["rows"]])
        if r["factor"] is None:
            print("  no factor")
            continue
        b = r["budget"]
        print(f"  factor {r['factor']:.3f}" + ("" if r["cda"] is None else f", orifice {r['cda'] * 1e6:.3f} mm2") + f", from {r['source']}")
        print(f"  at the design flow: line {bar(b['dp_line']['before']):.2f} -> {bar(b['dp_line']['after']):.2f} bar, spare {bar(b['margin']['before']):+.2f} -> {bar(b['margin']['after']):+.2f} bar")
        if r["held_out"] is not None:
            print(f"  each fire predicted from the others: inlet pressure off by {bar(r['held_out']):.3f} bar rms")
    print("\nchecks:")
    _tbl(o["checks"], ["quantity", "sim", "hand", "ratio", "method"])
    _flags(o["flags"])
    out = Path(a.out or f"runs/{cfg.name}_feed")
    out.mkdir(parents=True, exist_ok=True)
    (out / "feed_calibration.json").write_text(dump_json(o, indent=1, default=_json_default), encoding="utf-8")
    (out / "feed_system_calibrated.yaml").write_text(yaml.safe_dump(dict(feed_system=o["system"]), sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"\nwritten to {out}")
    return flag_code(o["flags"], a.strict, FAILED)


def cli_main(a, cfg):
    from bsep_sim.cli import _flags, _table, _write_csv, flag_code
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.feed import system as S
    from bsep_sim.feed.verdict import FAILED
    from bsep_sim.report.document import _json_default
    from bsep_sim.server.compute import analyse_cooled
    fs = load_system(cfg, a.system, a.example, a.gas_model)
    if a.calibrate is not None or a.fire_csv:
        return _calibrate(a, cfg, fs)
    res = analyse_cooled(cfg)[0]
    o = S.size(res, fs, a.burn)
    for s, d in o["sides"].items():
        print(f"\n{s}: {d['fluid']} {d['mdot']:.4f} kg/s, tank {d['p_tank'] / 1e5:.2f} bar")
        _table([dict(part=r["part"], v_m_s=r["v"], dp_bar=r["dp"] / 1e5, p_out_bar=r["p_out"] / 1e5, above_vapour_bar=r["vapour_margin"] / 1e5,
                     smallest=_smallest(r["size"])) for r in d["rows"]])
        print(f"  line {d['dp_line'] / 1e5:.2f} bar, delivered {d['p_delivered'] / 1e5:.2f} bar, engine needs {d['p_required'] / 1e5:.2f} bar, "
              f"margin {d['margin'] / 1e5:+.2f} bar, tank pressure needed {d['p_tank_needed'] / 1e5:.2f} bar")
        print(f"  liquid for {a.burn:g} s {d['liquid_needed'] * 1e3:.2f} L of {d['liquid'] * 1e3:.2f} L, longest burn {d['burn_available']:.1f} s")
        if d.get("regulator"):
            r = d["regulator"]
            print(f"  regulator area needed {r['area_needed'] * 1e6:.2f} mm2 for {r['gas_flow'] * 1e3:.1f} g/s at {r['inlet'] / 1e5:.0f} bar inlet")
    if o.get("bottle"):
        b = o["bottle"]
        print(f"\nbottle {b['volume'] * 1e3:.1f} L at {b['p'] / 1e5:.0f} bar, {b['mass']:.2f} kg {fs.gas}: {b['volume_needed'] * 1e3:.2f} L needed "
              f"(ideal gas {b['volume_ideal'][fs.gas_model] * 1e3:.2f} L)")
    flags, out = list(o["flags"]), Path(a.out or f"runs/{cfg.name}_feed")
    out.mkdir(parents=True, exist_ok=True)
    for n in ("feed_burn.csv", "feed_start.csv", "feed_stop.csv"):          # of an earlier run, which may have been of another design
        (out / n).unlink(missing_ok=True)
    data = dict(system=fs.model_dump(mode="json"), size=o)
    if not a.no_march:
        b = S.burn(freeze(res), fs, a.burn)
        n, step = len(b.t), max(1, len(b.t) // 10)
        rows = [dict(t_s=float(t), pc_bar=b.series["pc"][i] / 1e5, of=b.series["of"][i], thrust_N=b.series["thrust"][i], p_fuel_tank_bar=b.series["p_tank_fuel"][i] / 1e5,
                     p_ox_tank_bar=b.series["p_tank_ox"][i] / 1e5, p_bottle_bar=b.series["p_bottle"][i] / 1e5 if fs.bottle else None) for i, t in enumerate(b.t)]
        print("\nburn:")
        _table([r for i, r in enumerate(rows) if i % step == 0 or i == n - 1])
        print(f"ends at {b.summary['burn']:.2f} s: {b.summary['end']}")
        print("\nchecks:")
        _table(b.checks, ["quantity", "sim", "hand", "ratio", "method"])
        flags += b.flags
        _write_csv(out / "feed_burn.csv", rows)
        data["burn"] = dict(t=b.t, series=b.series, summary=b.summary, checks=b.checks)
    if fs.trapped:
        from bsep_sim.feed import trapped
        data["trapped"] = trapped.assess_all(cfg, fs)
        _trapped(data["trapped"])
        flags += [f for o in data["trapped"] for f in o["flags"]]
    if a.transient:
        from bsep_sim.feed import transient
        hw = freeze(res)
        for w in ("start", "stop") if a.transient == "both" else (a.transient,):
            r = transient.run(hw, fs, w)
            _transient(r)
            flags += r.flags
            _write_csv(out / f"feed_{w}.csv", [dict(t_s=float(t), **{k: float(v[i]) for k, v in r.series.items()}) for i, t in enumerate(r.t)])
            data[w] = dict(t=r.t, series=r.series, summary=r.summary, checks=r.checks)
    if a.sequence:
        from bsep_sim.feed import sequence
        o = data["sequence"] = sequence.plan(res, fs, cfg.igniter)
        print("\nsequence, s from the start command:")
        _table([dict(start=e["start"], end=e["end"], side=e["side"], event=e["name"] + (" (lower bound)" if e.get("bound") else "")) for e in o["events"]])
        print(f"{'fuel' if o['lead'] < 0 else 'oxidiser'} reaches the chamber first, by {abs(o['lead']) * 1e3:.0f} ms")
        if o["chill"] and o["chill"]["needed"]:
            c = o["chill"]
            print(f"chill-down: at least {c['time_min']:.1f} s and {c['use_min']:.2f} to {c['use_max']:.2f} kg of LOx for {c['heat'] / 1e3:.0f} kJ in the metal")
        _table(o["checks"], ["quantity", "sim", "hand", "ratio", "method"])
        flags += o["flags"]
    _flags(list(dict.fromkeys(flags)))
    (out / "feed.json").write_text(dump_json(data, indent=1, default=_json_default), encoding="utf-8")
    print(f"\nwritten to {out}")
    return flag_code(flags, a.strict, FAILED)
