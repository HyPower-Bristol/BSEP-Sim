# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep igniter`: torch size, spark margin, heat share and start timing (docs/models/igniter.md)."""
from __future__ import annotations

from pathlib import Path

from bsep_sim.textio import dump_json


def add_cli(sub):
    p = sub.add_parser("igniter", help="igniter: torch size, spark ignition margin, heat given to the engine flow, start timing")
    p.add_argument("config")
    p.add_argument("--igniter", default=None, metavar="FILE.yaml", help="igniter file (default: the config's igniter block)")
    p.add_argument("--example", action="store_true", help="use the made-up torch of the demo engine")
    p.add_argument("--start", action="store_true", help="also run the engine start on its feed lines with this igniter (needs a feed_system block with valve times)")
    p.add_argument("--feed-example", action="store_true", help="use the made-up feed system of the demo engine for --start")
    p.add_argument("-o", "--out", default=None, help="folder for igniter.json (default runs/<name>_igniter)")


def load_stage(cfg, path=None, example=False):
    from bsep_sim.igniter.spec import IgniterStage
    if path and example:
        raise ValueError("give --igniter or --example, not both")
    if path:
        import yaml
        d = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError(f"{path}: expected a mapping with device")
        return IgniterStage(**d.get("igniter", d))
    if example:
        from bsep_sim.igniter.example import EXAMPLE
        return IgniterStage(**EXAMPLE)
    if cfg.igniter is None:
        raise ValueError("the config has no igniter block: give --igniter FILE.yaml, or --example for the demo torch")
    return cfg.igniter


def design_point(cfg):
    """The engine at its design point without the cooling march, losses or structures."""
    from bsep_sim.engine.analysis import analyze
    return analyze(cfg.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None, injector_face=None)))


def cli_main(a, cfg):
    from bsep_sim.cli import _flags, _table, flag_code
    from bsep_sim.feed.verdict import FAILED
    from bsep_sim.igniter import model as M
    from bsep_sim.report.document import _json_default
    stage = load_stage(cfg, a.igniter, a.example)
    o = M.assess(design_point(cfg), stage)
    t, e, d = o["torch"], o["engine"], o["delay"]
    if t:
        f, s, c = t["flows"], t["spark"], t["times"]
        print(f"torch: O2/{t['fuel']} {t['mdot'] * 1e3:.2f} g/s at {t['pc'] / 1e5:.1f} bar, core {t['T_core']:.0f} K, mixed {t['T_mix']:.0f} K, throat {t['throat']['d'] * 1e3:.2f} mm")
        _table([dict(feed=n, flow_g_s=f[k] * 1e3, orifice_mm=t["d_orifice"][k] * 1e3, CdA_mm2=t["cda"][k] * 1e6) for n, k in (("oxygen", "ox"), ("core fuel", "core"), ("cooling fuel", "coolant"))])
        print(f"spark: {s['p_cold'] / 1e5:.2f} bar and core O/F {s['of_core']:.1f} before it lights, pressure x diameter {s['pd']:.0f} Pa m"
              + ("" if s["limit"] is None else f", limit {s['limit']:.0f} Pa m, margin x{s['margin']:.1f} ({s['source']})"))
        print(f"times: mixture at the spark {c['mixed'] * 1e3:.1f} ms, lights {c['lights'] * 1e3:.1f} ms, 95 % pressure {c['ready'] * 1e3:.1f} ms, off {c['off'] * 1e3:.0f} ms")
    print(f"\nigniter: {(e['power'] or 0) / 1e3:.1f} kW" + ("" if e["energy"] is None else f", {e['energy'] / 1e3:.1f} kJ while lit")
          + ("" if e["flow_share"] is None else f", flow {100 * e['flow_share']:.2f} % of the engine flow")
          + ("" if e["heat_share"] is None else f", heats {100 * e['heat_share']:.1f} % of the engine flow to {e['T_ignite']:.0f} K"))
    print("\nigniters that lit an engine:")
    _table([dict(igniter=x["name"], flow_share_pct=" to ".join(f"{100 * v:.2f}" for v in dict.fromkeys((x["share_lo"], x["share_hi"]))), source=x["source"]) for x in o["published"]])
    print("\ndelay: " + (f"{d['mass'] * 1e3:.1f} g collects in {d['delay'] * 1e3:.1f} ms at full flow, bound {d['p_bound'] / 1e5:.0f} bar if burnt at once. "
                         if d["checked"] else "LATE IGNITION NOT CHECKED, no delay entered. ") +
          f"{d['delay_limit'] * 1e3:.2f} ms keeps it at {d['p_limit'] / 1e5:.0f} bar")
    if o["checks"]:
        print("\nchecks:")
        _table(o["checks"], ["quantity", "sim", "hand", "ratio", "method"])
    flags, data = list(o["flags"]), dict(igniter=stage.model_dump(mode="json"), result=o)
    if a.start:
        from bsep_sim.engine.hardware import freeze
        from bsep_sim.feed.cli import load_system
        from bsep_sim.server.compute import analyse_cooled
        r, w = M.start(freeze(analyse_cooled(cfg)[0]), load_system(cfg, None, a.feed_example), stage)

        def ms(v):
            return "-" if v is None else f"{v * 1e3:.1f} ms"
        print(f"\nstart: igniter ready {ms(w['ready'])}, fuel in the chamber {ms(w['arrives']['fuel'])}, oxidiser {ms(w['arrives']['ox'])}, engine burns {ms(w['t_ignition'])}, "
              f"90 % pressure {ms(w['t_90'])}, torch outlet no longer choked {ms(w['t_unchoke'])}, igniter off {ms(w['off'])}")
        flags += r.flags
        data["start"] = dict(times=w, summary=r.summary, t=r.t, series=r.series)
    _flags(list(dict.fromkeys(flags)))
    out = Path(a.out or f"runs/{cfg.name}_igniter")
    out.mkdir(parents=True, exist_ok=True)
    (out / "igniter.json").write_text(dump_json(data, indent=1, default=_json_default), encoding="utf-8")
    print(f"\nwritten to {out}")
    return flag_code(flags, a.strict, FAILED)
