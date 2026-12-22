# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep feed`: pressure budget, part sizes and burn of a pressure-fed system (docs/models/feed-system.md)."""
from __future__ import annotations

import json
from pathlib import Path


def add_cli(sub):
    p = sub.add_parser("feed", help="pressure-fed supply: line, valve and bottle sizes, tank-to-chamber budget, burn with tank blowdown or regulator")
    p.add_argument("config")
    p.add_argument("--system", default=None, metavar="FILE.yaml", help="feed system file (default: the config's feed_system block)")
    p.add_argument("--example", action="store_true", help="use the made-up feed system of the demo engine")
    p.add_argument("--burn", type=float, default=5.0, metavar="S", help="burn time for the sizes and the burn march (default 5)")
    p.add_argument("--no-march", action="store_true", help="budget and sizes only")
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


def cli_main(a, cfg):
    from bsep_sim.cli import _flags, _table, _write_csv
    from bsep_sim.engine.hardware import freeze
    from bsep_sim.feed import system as S
    from bsep_sim.report.document import _json_default
    from bsep_sim.server.compute import analyse_cooled
    fs = load_system(cfg, a.system, a.example, a.gas_model)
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
    _flags(flags)
    (out / "feed.json").write_text(json.dumps(data, indent=1, default=_json_default), encoding="utf-8")
    print(f"\nwritten to {out}")
    return 0
