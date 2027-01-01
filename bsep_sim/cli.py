# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""`bsep` command line. Every command takes an engine config (YAML/JSON, schema: `bsep schema`) and calls the same
functions as the UI and the Python API.

  check      validate a config and say what it will compute
  run        steady analysis -> run folder
  report     full design report (HTML + Markdown + data; --pdf adds a PDF, --datasheet the one-page sheet) -> report folder
  diff       two designs side by side: inputs that differ and the main results
  safety-case  the design checks sorted by what failed and what is open, for a review by people (docs/models/safety-case.md)
  datasheet  one-page datasheet (HTML + PDF): headline numbers with status, limit and source, drawings, wall-T chart
  sensitivity  one-at-a-time what-if sensitivity of the current design: dOutput/dInput table and tornado data (no uncertainty stated)
  uncertainty  known part of the uncertainty: stated measurement errors and held residuals only (docs/models/uncertainty.md)
  preset     resize only (new thrust / Pc, shape ratios kept); reuse the injector (CdA held, flows solved)
  transient  start-up / firing / shutdown of cooling circuit 0 (--stress adds the start-up structures screen)
  shutdown   shutdown cases: fuel lag x jacket outlet back-pressure
  layer      gas boundary layer drawn on the wall, and where the flow accelerates strongly (docs/models/heat-layer.md)
  gas        combustion products at chamber, throat and exit, chamber Mach number, freeze point (docs/models/thermochem-expansion.md)
  mass       dry mass, metal and jacket volumes, trapped coolant, fill and purge time (docs/models/mass-volumes.md)
  tc         thermocouple reading at a depth, inversion, junction lag (docs/models/thermocouple.md)
  band       held-out residual band on the cooling result
  injector   swirl injector sizing at the design point
  feed       pressure-fed supply: line, valve and bottle sizes, budget, burn with blowdown or regulated tanks (docs/models/feed-system.md)
  manifold   smallest jacket ring manifold that keeps the channel flows even (docs/models/manifold-shape.md)
  ring       port count and header size of the jacket ring, with a check against 3-D runs (docs/models/manifold-optimise.md)
  igniter    torch size, spark margin, heat share and start timing (docs/models/igniter.md)
  flaw       growth of a flaw in the hot wall over the fires, and the largest that survives (docs/models/structures-crack.md)
  printstrain distortion and residual stress of the printed wall (docs/models/structures-print-strain.md)
  ratchet    thinning of the hot wall over several fires with three hardening laws (docs/models/structures-ratcheting.md)
  joints     bolts, flange thickness, joint separation and O-ring of the chamber joints (docs/models/structures-joints.md)
  orifice    plain orifice sizing for any fluid (no config)
  stand      test stands on record, and a planned fire against their limits (docs/models/stand.md)
  hazard     separation distances of a stand and the size of an oxygen spill (docs/models/stand.md)
  water      plan of a run with water in the jacket to measure the heat load (docs/models/stand.md)
  readings   expected instrument readings of a fire and the errors of its results (docs/models/stand.md)
  asbuilt    inspection table of the finished part to the as-built record of a hardware file (docs/models/as-built.md)
  live       the file of a running test beside the prediction, and which channel leaves its band (docs/models/live-test.md)
  testdata   test data of any logger through a channel map: steady window, events, results with their source (docs/models/test-data.md)
  view       wall temperature map, heat balance, cooling circuit by station, map over two inputs (docs/models/result-views.md)
  throttle   fixed hardware at other chamber pressures
  propellants  propellant pairs side by side at their best O/F (docs/models/propellants.md)
  export     contour and channel CSV and DXF
  sweep      ideal CEA sweeps: O/F, Pc, area-ratio grid; --kind of|pc|eps|altitude|lstar|throat|burn|nested
  solve      give some quantities and solve for others, with a count of what is free (docs/models/optimise.md)
  optimise   design optimiser from a study YAML (bsep_sim.optimise)
  trade      trade table (grid) from a study YAML
  fire       fixed hardware: predict a fire from flows, pressures or Pc and O/F (docs/models/test-day.md)
  envelope   fixed hardware: allowed region over Pc (or flow) and O/F
  compare-fire  a measured fire against the prediction; inferred values
  extension  nozzle extension, cut-back or swap on fixed hardware (docs/models/nozzle-extension.md); fire and envelope take --extend/--cut/--swap
  nozzle     bell with the highest thrust at sea level inside a length (docs/models/nozzle-optimise.md)
  plan       test plan CSV + printable HTML
  flight     fly a vehicle to apogee and down, from constant thrust, an engine design, a throttle schedule or a thrust table
  vehicle    read an OpenRocket or RASAero file into a flight config
  apogee     O/F, Pc and area ratio for the highest apogee of a vehicle
  handcalc   hand calculation next to to every simulation quantity (--out CSV, --transient, --cfd)
  examples   worked examples from books and reports, with the printed answer beside the program's own
  verify     verification registry
  heatflux   heat flux at the hot wall from thermocouples in it; firefilter: flows and c* efficiency through a burn (docs/models/inverse-heat-flux.md)
  clip       a camera clip on the clock of the test record: shared events, markers with their error (docs/models/camera-clip.md)
  fires      prediction against every fire that is held (docs/verification/fires.md)
  cfd        OpenFOAM cases: list, predict, write, run, follow, read (docs/models/openfoam-runner.md)
  outside    results of an outside CFD, FE or test program beside the prediction (docs/models/outside-results.md)
  schema     config JSON schema
  ui         browser UI
  serve      live calculation server for the new front end (bsep_sim.server; docs/models/live-server.md)
  app        desktop window: live server plus BSEP-Sim/CAE in a native window
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

from bsep_sim.textio import dump_json, is_nan

EXIT_CONFIG, EXIT_MODEL, EXIT_FAILED = 2, 1, 3          # docs/models/design-report.md#exit-codes
STRICT = "exit 3 also when a check is open (NOT CHECKED or NO DATA)"
STRICT_TABLE = STRICT + " or needs a decision"


def verdict_code(failed, open_, strict=False, decide=(), left_out=()) -> int:
    """Print the failed and the open checks of a solved case, those that need a decision and those that were left out, and return the exit code: 3 when one
    failed (with strict: or is any of the others), else 0."""
    rows = [(k, v) for k, v in (("FAILED", failed), ("NOT CHECKED", open_), ("NEEDS A DECISION", decide), ("LEFT OUT WITH --no-regen", left_out)) if v]
    if rows:
        print("\n" + "\n".join(f"{k}: " + "; ".join(v) for k, v in rows))
    if failed:
        print("The calculation finished. Exit code 3 says that a check named after FAILED is outside its limit.")
    elif strict and rows:
        print("The calculation finished. Exit code 3 says that a check named above has no pass yet, which --strict counts.")
    return EXIT_FAILED if failed or (strict and rows) else 0


def table_code(d, strict=False, where=None) -> int:
    """verdict_code of the design-checks table of a ReportData. where: only the rows of this part of the table."""
    from bsep_sim.report.document import checks, sort_checks
    k = sort_checks([r for r in checks(d) if where in (None, r[4])])
    names = lambda what: [r[0] for r in k[what]]          # noqa: E731
    code = verdict_code(names("failed"), names("open"), strict, [f"{r[0]} ({r[3].lower()})" for r in k["decide"]], names("left_out"))
    if k["not_run"]:
        print("Not run here: " + "; ".join(names("not_run")))
    return code


def flag_code(flags, strict=False, failed=()) -> int:
    """verdict_code of a command whose checks are lines of text. failed: how a line of a failed check starts. A line with NOT CHECKED in it is open."""
    short = lambda f: f.split(". ")[0].rstrip(".")                                                           # noqa: E731
    open_ = [f for f in dict.fromkeys(flags) if "NOT CHECKED" in f]
    bad = [f for f in dict.fromkeys(flags) if f not in open_ and f.startswith(tuple(failed) or "\0")]
    return verdict_code([short(f) for f in bad], [short(f).replace("NOT CHECKED: ", "").replace("NOT CHECKED ", "") for f in open_], strict)


def _verify(rest):
    try:
        from bsep_sim.validation import registry
    except ModuleNotFoundError as e:
        if not (e.name or "").startswith("bsep_sim.validation"):
            raise
        print(f"bsep verify: the verification registry is not available ({e})", file=sys.stderr)
        return 2
    return int(registry.main(rest))


def _print_kv(d, w=28):
    for k, v in d.items():
        print(f"{k:{w}s} n/a" if is_nan(v) else f"{k:{w}s} {v:.6g}" if isinstance(v, float) else f"{k:{w}s} {v}")


def _table(rows, keys=None, fmt=".4g"):
    rows = list(rows)
    if not rows:
        return
    keys = keys or [k for k in rows[0] if not isinstance(rows[0][k], (list, dict))]
    cells = [["n/a" if is_nan(r.get(k)) else format(r[k], fmt) if isinstance(r.get(k), float) else "-" if k in r and r[k] is None else str(r.get(k, "")) for k in keys] for r in rows]
    w = [max(len(k), *(len(c[i]) for c in cells)) for i, k in enumerate(keys)]
    print("  ".join(k.ljust(w[i]) for i, k in enumerate(keys)))
    for c in cells:
        print("  ".join(x.ljust(w[i]) for i, x in enumerate(c)))


def _write_csv(path, rows):
    rows = list(rows)
    keys = list(dict.fromkeys(k for r in rows for k in r if not isinstance(r[k], (list, dict))))
    from bsep_sim.textio import csv_row
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(map(csv_row, rows))


def _flags(flags):
    if flags:
        print("\nflags:\n  " + "\n  ".join(flags))


def _injector_svg(path, results):
    """Section and face drawing of each sized injector, from its geometry block. One file per element count."""
    if path is None:
        return
    from bsep_sim.injector import drawing
    for n, d in results.items():
        out = Path(path)
        if len(results) > 1:
            out = out.with_name(f"{out.stem}_{n}{out.suffix or '.svg'}")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(drawing.sheet(d["geometry"]), encoding="utf-8")
        print(f"drawing written to {out}")


def _analyze(cfg, **kw):
    from bsep_sim.engine.analysis import analyze
    return analyze(cfg, **kw)


def _study(a):
    import time
    from bsep_sim.optimise import StudySpec, run_study
    from bsep_sim.optimise.study import STUDIES
    try:
        spec = StudySpec.from_yaml(a.study)
        if a.seed is not None:
            spec = spec.model_copy(update=dict(method=spec.method.model_copy(update=dict(seed=a.seed))))
        if a.cmd == "trade":
            spec = spec.model_copy(update=dict(method=spec.method.model_copy(update=dict(name="grid", refine=None, levels=a.levels or spec.method.levels))))
        if a.closest is not None:
            spec = spec.model_copy(update=dict(method=spec.method.model_copy(update=dict(closest_evals=a.closest))))
        if a.stated_ranges:
            spec = type(spec).model_validate({**spec.model_dump(), "stated_ranges": True})
        if a.over:
            from bsep_sim.engine.band import over_prediction_cases
            from bsep_sim.engine.config import EngineConfig
            if spec.cases:
                raise ValueError("the study has its own cases, so --over is not used with it")
            cases = over_prediction_cases(EngineConfig.model_validate(spec.base_dict()), a.over)
            for k, v in cases.items():
                print(f"case {k}: gas-side scale {v['gas_side']['scale']:.4g}")
            spec = spec.model_copy(update=dict(cases=cases))
        out = a.out or STUDIES / (spec.name + ("_trade" if a.cmd == "trade" else ""))
        last = [0.0]

        def progress(p):
            if time.time() - last[0] > 2.0:
                last[0] = time.time()
                best = "-" if p["best"] is None else f"{p['best']:.5g}"
                print(f"  [{p['phase']}] {p['done']} of at most {p['total']} designs, {p['n_feasible']} feasible, {p['n_failed']} failed, best {best}, {p['elapsed_s']:.0f} s", file=sys.stderr, flush=True)
        r = run_study(spec, out, fresh=a.fresh, workers=a.workers, progress=progress)
    except ValueError as e:
        if a.debug:
            raise
        print(f"bsep {a.cmd}: {e}", file=sys.stderr)
        return EXIT_CONFIG
    print(r.summary())
    d = r.designs
    if a.cmd == "trade":
        d = d[d["tag"].str.startswith("grid")]
    cols = [v for v in r.variable_names] + [c for c in d.columns if c.startswith(("obj:", "con:"))] + ["status"]
    if a.cmd == "trade":
        import pandas as pd
        with pd.option_context("display.width", 200, "display.max_columns", 30, "display.float_format", "{:.5g}".format):
            print(d[cols].to_string(index=False))
            for _, x in d[d["status"] == "failed"].iterrows():
                print(f"failed at {', '.join(f'{v} = {x[v]:.5g}' for v in r.variable_names)}: {x['reason']}")
            if len(r.variable_names) == 2:
                for c in [c for c in d.columns if c.startswith(("obj:", "con:"))]:
                    print(f"\n{c} (rows {r.variable_names[0]}, columns {r.variable_names[1]})")
                    print(d.pivot_table(index=r.variable_names[0], columns=r.variable_names[1], values=c))
    else:
        if len(r.pareto):
            print("\nPareto set:")
            _table(r.pareto.sort_values(r.pareto.columns[[c.startswith("obj:") for c in r.pareto.columns].index(True)]).to_dict("records"), cols[:-1])
        if len(r.sensitivity):
            print("\nsensitivity (change of the objective for a step of the variable, and rank correlation over all designs):")
            _table(r.sensitivity.to_dict("records"), ["variable", "objective", "d_low", "d_high", "spearman"])
        if r.verified:
            print(f"\nverification (not the table: {r.verified['set']}, ipa_table {r.verified['ipa_table']}): {r.verified['status']} {r.verified['reason']}")
            print("  objectives " + ", ".join(f"{k} {v:.5g} (search {r.verified['table_objectives'][k]:.5g})" for k, v in r.verified["objectives"].items()))
    print(f"\nwritten to {out}" + ("" if r.info["status"] == "done" else ". Stopped: the same command goes on from here"))
    return 0 if r.info["status"] == "done" else EXIT_MODEL


def _vals(tokens):
    """['1:2:5', '3'] -> [1, 1.25, ..., 2, 3]; lo:hi:n is n evenly spaced values."""
    if tokens is None:
        return None
    out = []
    for t in tokens:
        if ":" in t:
            lo, hi, n = t.split(":")
            out += [float(v) for v in __import__("numpy").linspace(float(lo), float(hi), int(n))]
        else:
            out.append(float(t))
    return out


def _sweep_kind(a, cfg):
    from bsep_sim.optimise import sweeps as sw
    fr = {"shifting": (False,), "frozen": (True,), "both": (False, True), None: None}[a.frozen]
    v = lambda x: _vals(x)  # noqa: E731
    if a.kind == "nested":
        axes = {k: x for k, x in (("of", v(a.of)), ("pc", v(a.pc)), ("eps", v(a.eps)), ("alt", v(a.alt)), ("l_star", v(a.lstar)), ("thrust", v(a.thrust)),
                                  ("r_t", v(a.rt)), ("frozen", list(fr) if fr else None)) if x}
        r = sw.sweep(cfg, axes, [("isp_amb_eff", "max")], title="Nested sweep", geometry="l_star" in axes)
    elif a.kind == "of":
        r = sw.sweep_of(cfg, of=v(a.of), pc=v(a.pc), eps=v(a.eps), **({"frozen": fr} if fr else {}))
    elif a.kind == "pc":
        r = sw.sweep_pc(cfg, pc=v(a.pc), of=v(a.of), eps=v(a.eps))
    elif a.kind == "eps":
        r = sw.sweep_eps(cfg, eps=v(a.eps), pc=v(a.pc), of=v(a.of))
    elif a.kind == "altitude":
        r = sw.sweep_altitude(cfg, alt=v(a.alt), pc=v(a.pc), of=v(a.of))
    elif a.kind == "lstar":
        r = sw.sweep_lstar(cfg, l_star=v(a.lstar), pc=v(a.pc))
    elif a.kind == "throat":
        r = sw.sweep_throat(cfg, thrust=v(a.thrust), r_t=v(a.rt), pc=v(a.pc))
    else:
        r = sw.sweep_burn(cfg, v_fuel_l=v(a.tank_l), v_ox_l=v(a.ox_tank_l), usable=a.usable)
    ax = [x["key"] for x in r.axes]
    keys = list(dict.fromkeys([{"pc": "pc_bar", "r_t": "r_t_mm"}.get(k, k) for k in ax] + [c["key"] for c in r.columns]))[:9]
    rows = [dict(x, **{"*": ",".join(x.get("optimum", []))}) for x in r.rows]
    _table(rows, [k for k in keys if k in rows[0]] + ["*"])
    print("\n" + "  ".join(f"{c['key']} = {c['label']} [{c['unit']}]" for c in r.columns[:9]))
    for o in r.optimum:
        print(f"optimum {o['column']} ({o['sense']}) {o['group'] or ''}: x = {o.get('x_refined', o['x']):.5g}, value {o.get('value_refined', o['value']):.5g}")
    if r.current:
        print("current design: " + ", ".join(f"{k} {r.current[k]:.5g}" for k in keys if k in r.current and isinstance(r.current[k], float)))
    if r.hand:
        print("hand check: " + "; ".join(f"{k} {x:.5g}" if isinstance(x, float) else f"{k} {x}" for k, x in r.hand.items()))
    if r.kind == "of":
        d = [x["cstar_hand_ratio"] for x in r.rows]
        print(f"c* by hand / CEA: {min(d):.4f} to {max(d):.4f}")
    for n in r.notes:
        print("note: " + n)
    out = Path(a.out or f"runs/{cfg.name}_sweep_{a.kind}.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(out, [dict(x, optimum=",".join(x.get("optimum", []))) for x in r.rows])
    if a.json:
        Path(a.json).write_text(dump_json(r.to_dict(), indent=1, default=float), encoding="utf-8")
    print(f"\nwritten to {out}")
    return 0


def _uncertainty(a, cfg):
    from bsep_sim.optimise import uncertainty as un
    c, r = un.uncertainty(cfg, outputs=a.outputs, ipa_table=a.ipa_table, workers=a.workers)
    print(f"design {cfg.name}\n")
    if not c["known"]:
        for m in c["unrun"]:
            print(f"NOT CHECKED. {m['label'].split(' (')[0]}: {m['why']}.")
        print(un.NONE + " No input has a stated measurement error, and no held residual applies to this design." if r is None and not c["unrun"] else un.NONE if not c["unrun"] else "")
    for o in c["outputs"].values():
        print(f"{o['label']}: {o['value']:.5g} {o['unit']}\n  {o['text']}")
        for t in o["terms"]:
            print(f"    {t['input']} {t['lo']:.4g} to {t['hi']:.4g} {t['unit']}: {t['y_lo']:.5g} to {t['y_hi']:.5g} {o['unit']}" + ("" if t["standard"] is None else f", standard {t['standard']:.3g}"))
    for t in {t["input"]: t for o in c["outputs"].values() for t in o["terms"]}.values():
        print(f"\n{t['input']}: {t['kind']}, {t['source']}" + (f" ({t['note']})" if t["note"] else ""))
    print("\nnot in it:")
    for m in c["missing"]:
        print(f"  {m['input']}: {m['why']}")
    print("  the models: only the residuals named above are carried")
    for m in c["skipped"]:
        print(f"not calculated: {m['output']}: {m['why']}")
    for n in r.notes if r else []:
        print("note: " + n)
    if a.json:
        Path(a.json).write_text(json.dumps(c, indent=1), encoding="utf-8")
        print(f"\nwritten to {a.json}")
    return 0


def _global_sensitivity(a, cfg):
    from bsep_sim.optimise import global_sens as gs
    r = gs.analyse(cfg, a.method, n=a.n, inputs=a.inputs, outputs=a.outputs, workers=a.workers, stations=a.stations, progress=lambda i, n: print(f"  analysis {i}/{n}", file=sys.stderr, flush=True) if i % 10 == 0 or i == n else None)
    print(f"{r.label}\n\ndesign {r.config_name}, {r.method}, {r.n_runs} analyses in {r.seconds:.0f} s\n\nranges:")
    for i in r.inputs:
        print(f"  {i['name']} {i['lo']:.4g} to {i['hi']:.4g} {i['unit']}, now {i['x0']:.4g}: {i['source']} ({i['note']})")
    for n, why in r.held:
        print(f"  {n} held: {why}")
    for o, m in r.outputs.items():
        w = r.worst[o]
        at = lambda d: ", ".join(f"{k} {v:.4g}" for k, v in d.items())
        print(f"\n{m['label']} [{m['unit']}]: {r.base[o]:.6g} as designed, " + (f"{w['low']:.6g} ({at(w['at_low'])}) to {w['high']:.6g} ({at(w['at_high'])})" if w["checked"] else "NOT CHECKED over the ranges, an analysis failed"))
        _table(r.of(o), ["input", *(("mu", "mu_star", "sigma") if r.method == "morris" else ("first", "first_lo", "first_hi", "total", "total_lo", "total_hi"))], fmt=".4g")
    for n in r.notes:
        print("note: " + n)
    for x, why in r.failed:
        print("failed at " + ", ".join(f"{k} {v:.4g}" for k, v in x.items()) + f": {why}")
    if a.json:
        Path(a.json).write_text(json.dumps(r.to_dict(), indent=1, default=float), encoding="utf-8")
    return EXIT_FAILED if r.n_failed else 0


def _surrogate(a, cfg):
    from bsep_sim.optimise import surrogate as su
    path = Path(a.out or f"runs/{cfg.name}_surrogate.json")
    if a.range:
        s = su.build(cfg, su.parse_ranges(a.range), n=a.n, holdout=a.holdout, stations=a.stations, workers=a.workers, progress=lambda i, n: print(f"  analysis {i}/{n}", file=sys.stderr, flush=True) if i % 10 == 0 or i == n else None)
        su.save(s, path)
        print(f"{s['n_fitted']} fitted and {s['n_held_out']} held-out points, {s['n_failed']} failed, {s['seconds']:.0f} s, {s['stations']} stations along the engine. Error at the held-out points:")
        _table([dict(output=o, unit=s["outputs"][o]["unit"], largest=e["largest"], rms=e["rms"], mean=e["mean"], spread=e["spread"]) for o, e in s["error"].items()], fmt=".3g")
        print(f"written to {path}")
    elif not path.is_file():
        raise ValueError(f"{path}: no such file. Give --range to make the surface")
    else:
        s = su.load(path, cfg)
    if s["stations"] != s["design_stations"]:
        print(f"The surface uses {s['stations']} stations and the design {s['design_stations']}. The difference between the two is not in the error")
    from bsep_sim.server.compute import merged_limits
    top = (merged_limits(None, cfg).get("T_wg_max") or {}).get("max")
    for pt in a.at or []:
        r = su.ask(s, {k: float(v) for k, _, v in (t.partition("=") for t in pt)}, top)
        print("\nat " + ", ".join(f"{k} {v:.5g}" for k, v in r["at"].items()) + ("" if r["checked"] else f"   NOT CHECKED: {r['why']}"))
        for v in r["values"].values():
            print(f"  {v['label']}: {v['value']:.5g} {v['unit']}, largest held-out error {v['error']:.2g}" + (f". {v['word']}" if v['word'] else ""))
    if a.at:
        print("\n" + su.LABEL)
    return 0


def _sensitivity(a, cfg):
    from bsep_sim.optimise.sensitivity import sensitivity
    r = sensitivity(cfg, inputs=a.inputs, step=a.step, outputs=a.outputs, ipa_table=a.ipa_table, workers=a.workers, ranges=a.ranges,
                    progress=lambda i, n: print(f"  analysis {i}/{n}", file=sys.stderr, flush=True))
    print(f"{r.label}\n\ndesign {r.config_name}. Tier: {r.tier}. {1 + 2 * len(r.inputs) + 2 * len(r.ranges or [])} analyses in {r.seconds:.0f} s" + (", IPA property table" if r.ipa_table else "") + "\n")
    _table([dict(input=i["name"], unit=i["unit"], base=i["x0"], step=i["step"], low=i["x_lo"], high=i["x_hi"]) for i in r.inputs], fmt=".5g")
    for i in r.inputs:
        for w in i["failed"]:
            print(f"  {i['name']}: {w}")
    for o, m in r.outputs.items():
        print(f"\n{m['label']} [{m['unit']}]: base {r.base[o]:.6g}   (sorted by swing = output at the high step minus the low step)")
        _table([dict(input=x["input"], step=x["step"], y_low=x["y_lo"], y_high=x["y_hi"], swing=x["swing"], dY_dX=x["dydx"], per=x["input_unit"], elasticity=x["elasticity"], basis=x["basis"])
                for x in r.tornado(o)], fmt=".5g")
        if r.ranges:
            print("over the stated ranges:")
            _table([dict(input=x["input"], low=x["r_lo"], high=x["r_hi"], unit=x["input_unit"], y_low=x["ry_lo"], y_high=x["ry_hi"], lowest=x["ry_min"], highest=x["ry_max"], kind=x["r_kind"]) for x in r.tornado(o, True)], fmt=".5g")
    if r.ranges is not None:
        print("\nstated ranges:" + ("" if r.ranges else " none"))
        for x in r.ranges:
            print(f"  {x['input']} {x['lo']:.4g} to {x['hi']:.4g} {x['unit']}: {x['source']} ({x['note']})")
        for k, why in r.held:
            print(f"  {k} held: {why}")
    for k, why in r.skipped:
        print(f"skipped {k}: {why}")
    for n in r.notes:
        print("note: " + n)
    if a.handcheck:
        from bsep_sim.validation import handcalc as hc
        checks = hc.sensitivity_checks(r, cfg, _analyze(cfg))
        print("\nhand checks (closed-form derivative against the table):")
        _table(hc.to_rows(checks), ["quantity", "hand", "sim_value", "unit", "ratio", "status"], fmt=".4g")
        for c in checks:
            print(f"  [{c.status}] {c.quantity}: {c.note}")
    out = Path(a.out or f"runs/{cfg.name}_sensitivity.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(out, r.rows)
    if a.json:
        Path(a.json).write_text(dump_json(r.to_dict(), indent=1, default=float), encoding="utf-8")
    if a.svg:
        from bsep_sim.report import figures as fg
        Path(a.svg).mkdir(parents=True, exist_ok=True)
        for o in r.outputs:
            (Path(a.svg) / f"tornado_{o}.svg").write_text(fg.tornado(r, o), encoding="utf-8")
            if r.tornado(o, True):
                (Path(a.svg) / f"tornado_stated_{o}.svg").write_text(fg.tornado(r, o, True), encoding="utf-8")
    print(f"\nwritten to {out}")
    return 0


def parser():
    ap = argparse.ArgumentParser(prog="bsep", description="BSEP-Sim liquid rocket engine analysis. "
                                 "Every command takes an engine config; `bsep check CONFIG` first.")
    ap.add_argument("--debug", action="store_true", help="show full tracebacks")
    ap.add_argument("--version", action="store_true", help="show the version and stop")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="command")
    c = sub.add_parser("check", help="validate a config and list what it will compute")
    c.add_argument("config")
    r = sub.add_parser("run", help="steady analysis. Writes a run folder")
    r.add_argument("config")
    r.add_argument("-o", "--out", default=None, help="run folder (default runs/<name>)")
    r.add_argument("--no-regen", action="store_true")
    r.add_argument("--strict", action="store_true", help=STRICT_TABLE + ", or was left out with --no-regen")
    p = sub.add_parser("report", help="full design report (HTML + Markdown + data files)")
    p.add_argument("config")
    p.add_argument("-o", "--out", default=None, help="report folder (default runs/<name>_report)")
    p.add_argument("--format", default="html,md", help="comma list of html, md, pdf (default html,md)")
    p.add_argument("--pdf", action="store_true", help="also write report.pdf (A4, text and tables vector, figures 300 dpi)")
    p.add_argument("--datasheet", action="store_true", help="also write the one-page datasheet, datasheet.html and datasheet.pdf")
    p.add_argument("--quick", action="store_true", help="skip the residual band, the transient and the what-if sensitivity")
    p.add_argument("--zip", action="store_true", help="also write the report folder as one zip to send, without folders of this computer in it")
    p.add_argument("--no-band", action="store_true")
    p.add_argument("--no-transient", action="store_true")
    p.add_argument("--strict", action="store_true", help=STRICT_TABLE)
    p.add_argument("--workers", type=int, default=None, help="worker processes for the band (default up to 6)")
    p.add_argument("--no-sensitivity", action="store_true")
    t = sub.add_parser("transient", help="start-up/firing/shutdown of cooling circuit 0 (config transient block, "
                                         "else schema defaults)")
    t.add_argument("config")
    t.add_argument("-o", "--out", default=None, help="run folder (default runs/<name>_transient)")
    t.add_argument("--strict", action="store_true", help=STRICT_TABLE)
    t.add_argument("--stress", action="store_true", help="also the structures screen at each start-up snapshot")
    t.add_argument("--soak", type=float, default=None, metavar="S", help="also heat soak-back and boil-off of the coolant left in the jacket, S seconds after the flow stops")
    t.add_argument("--profile", default=None, metavar="FILE.csv", help="user-drawn profile: CSV with a header of t and any of pc, fuel, ox "
                   "(fractions of nominal) or pc_bar, fuel_kg_s, ox_kg_s. Replaces the config's profile (other transient settings kept)")
    t.add_argument("--recorded", default=None, metavar="FILE", help="profile of a recorded fire: a stand file (.h5) with --channels, or any logger's file with --map")
    t.add_argument("--channels", default=None, metavar="pc=ID,fuel=ID,ox=ID", help="with a stand file: the channel of each quantity")
    t.add_argument("--map", default=None, metavar="MAP.yaml", help="with a logger's file: its channel map (bsep testdata --propose)")
    t.add_argument("--p-amb", type=float, default=None, help="ambient pressure on the day of the record, bar abs")
    t.add_argument("--window", type=float, nargs=2, default=None, metavar=("START", "END"), help="steady window of the record, s (default: found)")
    gs = sub.add_parser("gas", help="combustion products (mole fractions) at chamber, throat and exit, chamber Mach number, freeze point against frozen and equilibrium flow")
    gs.add_argument("config")
    gs.add_argument("--freeze", type=float, nargs="*", default=None, metavar="EPS", help="also the performance for these freeze area ratios (1 = throat)")
    gs.add_argument("-o", "--out", default=None, help="CSV path of the mole fractions")
    ms = sub.add_parser("mass", help="dry mass, metal and jacket volumes, trapped coolant, fill and purge time from the geometry")
    ms.add_argument("config")
    ms.add_argument("-o", "--out", default=None, help="CSV of the parts (default none)")
    ms.add_argument("--closeout", type=float, default=None, metavar="MM", help="closeout thickness (default structures / transient block)")
    ms.add_argument("--material", action="append", default=[], metavar="PART=CONDITION", help="liner, rib, closeout or injector_plate")
    ms.add_argument("--extra", action="append", default=[], metavar="NAME:CM3[:MATERIAL]", help="a further part of this volume (e.g. rings, injector body)")
    ms.add_argument("--extra-kg", action="append", default=[], metavar="NAME:KG", help="a further part of this mass")
    ms.add_argument("--purge-mdot", type=float, default=None, metavar="KG_S", help="N2 purge mass flow")
    ms.add_argument("--purge-p", type=float, default=None, metavar="BAR", help="jacket absolute pressure during the purge")
    ms.add_argument("--purge-T", type=float, default=293.15, metavar="K")
    ms.add_argument("--purge-volumes", type=float, default=1.0, help="jacket volumes of N2 swept (time reported as t_sweep)")
    tk = sub.add_parser("tc", help="thermocouple at a station: reading against T_wg and q, inversion, junction lag")
    tk.add_argument("config")
    tk.add_argument("--x", type=float, required=True, metavar="MM", help="axial position from the throat, mm (nearest march station)")
    tk.add_argument("--depth", type=float, nargs="+", required=True, metavar="MM", help="depth(s) from the hot wall, mm")
    tk.add_argument("--angle", type=float, default=None, metavar="DEG", help="circumferential angle from a channel centreline "
                    "(0 = under a channel, half the channel pitch = rib centre, default rib centre)")
    tk.add_argument("--model", choices=("auto", "2d", "1d"), default="auto")
    tk.add_argument("--gas-scale", type=float, default=1.0, help="multiplier on the gas-side heat transfer (scenario)")
    tk.add_argument("--reading", type=float, default=None, metavar="K", help="infer T_wg and q from this reading at the first --depth")
    tk.add_argument("--pair", type=float, nargs=4, default=None, metavar=("D1_MM", "T1_K", "D2_MM", "T2_K"),
                    help="infer T_wg and q from two liner readings")
    tk.add_argument("--tau", type=float, default=None, metavar="S", help="junction time constant: run the transient and report the lagged reading")
    tk.add_argument("--closeout-node", action="store_true", help="--tau: use the closeout node instead of a liner depth")
    from bsep_sim.heat.layer import add_cli as _add_layer
    _add_layer(sub)
    un = sub.add_parser("uncooled", help="the chamber without a jacket for a short fire: heat sink, radiation-cooled or ablative wall (docs/models/heat-uncooled.md)")
    un.add_argument("config", help="its cooling block is left out. Its uncooled block is used when there is one")
    un.add_argument("--concept", choices=["heat_sink", "radiation", "ablative"], default=None)
    un.add_argument("--thickness", type=float, default=None, metavar="MM", help="one wall thickness")
    un.add_argument("--material", default=None, help="liner condition name (default the config's liner)")
    un.add_argument("--burn", type=float, default=None, metavar="S")
    un.add_argument("--emissivity", type=float, default=None)
    un.add_argument("--T-limit", type=float, default=None, metavar="K")
    un.add_argument("-o", "--out", default=None, help="CSV path of the wall along the axis")
    s = sub.add_parser("shutdown", help="shutdown cases: fuel lag x jacket outlet back-pressure hold")
    s.add_argument("config")
    s.add_argument("--lag", type=float, nargs="+", default=[0.0], help="fuel lag(s), s")
    s.add_argument("--hold", type=float, nargs="+", default=[1.01325], help="jacket outlet hold(s), bar abs")
    s.add_argument("-o", "--out", default=None, help="CSV path (default runs/<name>_shutdown.csv)")
    b = sub.add_parser("band", help="held-out residual band on the cooling result")
    b.add_argument("config")
    b.add_argument("-o", "--out", default=None, help="CSV path (default runs/<name>_band.csv)")
    b.add_argument("--workers", type=int, default=None)
    i = sub.add_parser("injector", help="injector sizing at the design point, every element type (config injector block)")
    i.add_argument("config")
    i.add_argument("--elements", type=int, nargs="+", default=None,
                   help="element count(s) (overrides injector.n_elements)")
    i.add_argument("-o", "--out", default=None, help="JSON path (default runs/<name>_injector.json)")
    i.add_argument("--svg", default=None, help="also write the element section and face drawing to this SVG file")
    i.add_argument("--cstar", action="store_true", help="also compare the c* efficiency input with reported values and the "
                                                        "prediction")
    from bsep_sim.injector.plain_orifice import add_cli as _add_orifice
    _add_orifice(sub)
    from bsep_sim.optimise.ring_cli import add_cli as _add_ring
    _add_ring(sub)
    from bsep_sim.structures.sector3d import add_cli as _add_sector
    _add_sector(sub)
    from bsep_sim.structures.checks import add_cli as _add_checks
    _add_checks(sub)
    from bsep_sim.materials.library import add_cli as _add_materials
    _add_materials(sub)
    from bsep_sim.injector.cold_flow import add_cli as _add_cold_flow
    _add_cold_flow(sub)
    df = sub.add_parser("diff", help="two designs side by side: every input that differs, and the main results")
    df.add_argument("config", help="design A")
    df.add_argument("other", help="design B")
    df.add_argument("-o", "--out", default=None, help="folder for design_diff.html and .md (default: print only)")
    sc = sub.add_parser("safety-case", help="the design checks sorted by what failed and what is still open, for a review by people (gives no approval)")
    sc.add_argument("config")
    sc.add_argument("-o", "--out", default=None, help="folder (default runs/<name>_safety_case)")
    sc.add_argument("--quick", action="store_true", help="leave out the residual band and the transient. Their rows read NOT CHECKED")
    sc.add_argument("--strict", action="store_true", help=STRICT_TABLE)
    sc.add_argument("--workers", type=int, default=None, help="worker processes for the band (default up to 6)")
    d = sub.add_parser("datasheet", help="one-page datasheet: HTML + PDF (about a minute: the design and its bare-wall twin are analysed)")
    d.add_argument("config")
    d.add_argument("-o", "--out", default=None, help="output path or stem. Writes .pdf and .html (default runs/<name>_datasheet.pdf)")
    d.add_argument("--strict", action="store_true", help=STRICT_TABLE)
    se = sub.add_parser("sensitivity", help="one-at-a-time what-if sensitivity of the design: dOutput/dInput and tornado data (no uncertainty stated)")
    se.add_argument("config")
    se.add_argument("--step", default="5%", help="default step, relative ('5%%'); each input may carry its own: pc=2%%, n_channels=1, coolant_T_in=10 (input's unit)")
    from bsep_sim.optimise.sensitivity import INPUTS as _SENS_INPUTS
    se.add_argument("--inputs", nargs="+", default=None, help="inputs, or name=step (default all that the config has): " + ", ".join(_SENS_INPUTS))
    se.add_argument("--outputs", nargs="+", default=None, help="metric names (default: ideal and delivered Isp, delivered thrust, peak hot wall, coolant out T, jacket dp, fuel pressure margin, min yield SF)")
    se.add_argument("--workers", type=int, default=4, help="worker processes (1 = in this process)")
    se.add_argument("--ipa-table", action="store_true", help="IPA property table (about 20x faster, wall differs by about 0.1 K)")
    se.add_argument("-o", "--out", default=None, help="CSV path (default runs/<name>_sensitivity.csv)")
    se.add_argument("--json", default=None, help="also write the full result as JSON")
    se.add_argument("--svg", default=None, help="folder for one tornado SVG per output")
    se.add_argument("--ranges", action="store_true", help="also move each input over its stated range: stated_errors of the design, held residuals, published ranges")
    se.add_argument("--handcheck", action="store_true", help="closed-form derivatives next to the table (analyses the base design once more)")
    from bsep_sim.optimise.solve_cli import add_cli as _add_solve
    _add_solve(sub)
    gs = sub.add_parser("global-sensitivity", help="Morris or Sobol sensitivity and the worst case over the inputs whose range has a source")
    gs.add_argument("config")
    gs.add_argument("--method", choices=["morris", "sobol"], default="morris", help="morris ranks the inputs with few runs, sobol gives shares of the variance")
    gs.add_argument("-n", type=int, default=None, help="paths for morris (default 10), samples for sobol (default 64, a power of two)")
    gs.add_argument("--inputs", nargs="+", default=None, help="only these inputs (default every input with a stated range)")
    gs.add_argument("--outputs", nargs="+", default=None, help="metric names (default as `bsep sensitivity`)")
    gs.add_argument("--stations", type=int, default=None, help="cooling stations of every run (default the design's own)")
    gs.add_argument("--workers", type=int, default=4, help="worker processes (1 = in this process)")
    gs.add_argument("--json", default=None, help="write the result as JSON")
    su = sub.add_parser("surrogate", help="fast what-if: a surface fitted to the cooling march over ranges you choose, with its error at held-out points")
    su.add_argument("config")
    su.add_argument("--range", nargs="+", default=None, metavar="NAME=LOW:HIGH", help="inputs and their ranges, e.g. of=1.0:1.6 pc=30:50 (names as `bsep sensitivity`)")
    su.add_argument("-n", type=int, default=None, help="fitted points besides the corners (default 15 for each input)")
    su.add_argument("--holdout", type=int, default=40, help="points that only measure the error")
    su.add_argument("--stations", type=int, default=None, help="cooling stations of every run (default the design's own)")
    su.add_argument("--workers", type=int, default=4, help="worker processes (1 = in this process)")
    su.add_argument("-o", "--out", default=None, help="file of the surface (default runs/<name>_surrogate.json)")
    su.add_argument("--at", nargs="+", action="append", default=None, metavar="NAME=VALUE", help="read the surface here. Without --range the file of -o is read. Repeat for more points")
    un = sub.add_parser("uncertainty", help="the known part of the uncertainty: stated measurement errors and held residuals carried to each result")
    un.add_argument("config")
    un.add_argument("--outputs", nargs="+", default=None, help="metric names (default as `bsep sensitivity`)")
    un.add_argument("--workers", type=int, default=4, help="worker processes (1 = in this process)")
    un.add_argument("--ipa-table", action="store_true", help="IPA property table (about 20x faster)")
    un.add_argument("--json", default=None, help="write the result as JSON")
    from bsep_sim.engine.result_views import add_cli as _add_view
    _add_view(sub)
    from bsep_sim.engine.presets import add_cli as _add_presets
    _add_presets(sub)
    from bsep_sim.feed.cli import add_cli as _add_feed
    _add_feed(sub)
    from bsep_sim.feed.manifold_cli import add_cli as _add_manifold
    _add_manifold(sub)
    from bsep_sim.stand.cli import add_cli as _add_stand
    _add_stand(sub)
    from bsep_sim.validation.fires import add_cli as _add_fires
    _add_fires(sub)
    from bsep_sim.data.daq_cli import add_cli as _add_testdata
    _add_testdata(sub)
    from bsep_sim.data.asbuilt_cli import add_cli as _add_asbuilt
    _add_asbuilt(sub)
    from bsep_sim.data.live_cli import add_cli as _add_live
    _add_live(sub)
    from bsep_sim.data.inverse_cli import add_cli as _add_inverse
    _add_inverse(sub)
    from bsep_sim.data.camera_cli import add_cli as _add_clip
    _add_clip(sub)
    from bsep_sim.cad.stl_cli import add_cli as _add_printcheck
    _add_printcheck(sub)
    from bsep_sim.igniter.cli import add_cli as _add_igniter
    _add_igniter(sub)
    from bsep_sim.structures.joints import add_cli as _add_joints
    _add_joints(sub)
    from bsep_sim.structures.crack import add_cli as _add_flaw
    _add_flaw(sub)
    from bsep_sim.structures.ratchet import add_cli as _add_ratchet
    _add_ratchet(sub)
    from bsep_sim.structures.print_strain import add_cli as _add_print
    _add_print(sub)
    h = sub.add_parser("handcalc", help="hand calcs next to the simulation: quantity, hand, sim, ratio, status")
    h.add_argument("config", help="engine config (or a flight config: the file has a top-level `body` key)")
    h.add_argument("-o", "--out", default=None, help="CSV path")
    h.add_argument("--transient", action="store_true", help="also run the config transient block and check it")
    h.add_argument("--cfd", action="store_true", help="also check the CFD and FE result files of the repository, and say which of them cannot be checked")
    ru = sub.add_parser("rules", help="sizing checks against published rules of thumb: injector drop, L*, stay time, contraction, angles, coolant Re")
    ru.add_argument("config")
    ru.add_argument("--no-jacket", action="store_true", help="skip the cooling march (and its rows)")
    ru.add_argument("-o", "--out", default=None, help="CSV path")
    th = sub.add_parser("throttle", help="fixed hardware at other chamber pressures (thrust, Isp, wall and coolant "
                                         "temperatures, separation flag)")
    th.add_argument("config")
    th.add_argument("--pc", type=float, nargs="+", required=True, help="chamber pressure(s), bar")
    th.add_argument("--workers", type=int, default=None)
    th.add_argument("-o", "--out", default=None, help="CSV path (default runs/<name>_throttle.csv)")
    from bsep_sim.cad.cli import add_cli as _add_cad
    _add_cad(sub)
    from bsep_sim.optimise.nozzle_cli import add_cli as _add_nozzle
    _add_nozzle(sub)
    pp = sub.add_parser("propellants", help="propellant pairs side by side at their best O/F: Isp, c*, Tc, densities")
    pp.add_argument("config", nargs="?", default=None, help="take Pc, area ratio, ambient pressure and a user-defined propellant from this config")
    pp.add_argument("--pairs", nargs="+", default=None, metavar="OX/FUEL", help="for example LOX/IPA N2O/ETHANOL LOX/ETHANOL:w=0.1 (default: all six pairs)")
    pp.add_argument("--pc", type=float, default=None, help="bar (default 40, or the config)")
    pp.add_argument("--eps", type=float, default=None, help="area ratio (default 6, or the config)")
    pp.add_argument("--of", type=float, default=None, help="one O/F for every pair in place of the best one")
    pp.add_argument("--basis", choices=["isp_amb", "isp_vac", "cstar"], default="isp_amb", help="what the best O/F maximises")
    pp.add_argument("--frozen", action="store_true")
    pp.add_argument("-o", "--out", default=None, help="CSV path")
    im = sub.add_parser("contour", help="replace the gas-side wall of a design by one read from a CSV or DXF file, and analyse it")
    im.add_argument("config")
    im.add_argument("file", help="CSV (x, r) or ASCII DXF, injector face to exit")
    im.add_argument("--unit", choices=["m", "mm", "in", "auto"], default=None, help="unit of the file (default mm for a CSV, the header's unit for a DXF)")
    im.add_argument("-o", "--save", default=None, metavar="YAML", help="save the design with this contour, for bsep run and the app")
    pf = sub.add_parser("print-limits", help="cooling channels against the print limits of the design, and channels that meet them")
    pf.add_argument("config")
    pf.add_argument("--profile", choices=["lpbf_in718"], default=None, help="use these typical limits where the design holds none")
    pf.add_argument("--fit", action="store_true", help="change liner, channel size, roof, closeout and channel count until every limit is met")
    pf.add_argument("-o", "--save", default=None, metavar="YAML", help="with --fit: save the changed design")
    sz = sub.add_parser("size", help="throat, exit and length against what can be made, and what would fit")
    sz.add_argument("config")
    sz.add_argument("--min-throat", type=float, metavar="MM", help="smallest throat diameter that can be made")
    sz.add_argument("--max-exit", type=float, metavar="MM", help="largest exit diameter")
    sz.add_argument("--max-length", type=float, metavar="MM", help="largest length from injector face to exit")
    eh = sub.add_parser("exhaust", help="exhaust on a deflector or the ground, and plume radiation to a nearby surface")
    eh.add_argument("config")
    eh.add_argument("--distance", type=float, required=True, metavar="M", help="nozzle exit to the plate along the jet, m")
    eh.add_argument("--angle", type=float, required=True, metavar="DEG", help="angle between jet and plate, 90 = flat on")
    eh.add_argument("--shape", choices=["plate", "bucket", "wedge"], default="plate")
    eh.add_argument("--target", type=float, default=None, metavar="M", help="distance from the jet axis of a surface that sees the plume, m")
    eh.add_argument("--plate", default=None, metavar="MM,K,RHO,CP,TMAX", help="plate thickness mm, conductivity W/(m K), density kg/m3, specific heat J/(kg K), highest face temperature K")
    sd = sub.add_parser("sideload", help="nozzle side load over a start: published screen and the ceiling of one-sided separation")
    sd.add_argument("config")
    sd.add_argument("--p-amb", type=float, default=None, metavar="BAR", help="ambient pressure (default: the design's)")
    ex = sub.add_parser("export", help="contour (CSV, DXF), cooling channels (CSV, DXF layers) and STL of the gas volume, liner and channels")
    ex.add_argument("config")
    ex.add_argument("-o", "--out", default=None, help="output folder (default runs/<name>_export)")
    ex.add_argument("--displacement", action="store_true", help="draw the wall outside the designed contour by the boundary-layer displacement "
                    "thickness, so that the core flow sees the designed shape (runs the cooling march)")
    ex.add_argument("--no-mirror", action="store_true", help="DXF: upper half only")
    ex.add_argument("--no-stl", action="store_true", help="leave out gas.stl, liner.stl and channels.stl")
    sw = sub.add_parser("sweep", help="ideal CEA sweeps: O/F, Pc, area ratio grids (default) or a named kind with optimum and current point")
    sw.add_argument("config")
    sw.add_argument("--kind", default="grid", choices=["grid", "of", "pc", "eps", "altitude", "lstar", "throat", "burn", "nested"],
                    help="grid = O/F x Pc x eps table; others = standard sweeps (docs/models/optimise.md); nested = up to 4 of the value flags")
    for f, h in (("of", "mixture ratio(s)"), ("pc", "bar"), ("eps", "area ratio(s)"), ("alt", "altitude(s), m"), ("lstar", "L*, m"),
                 ("thrust", "thrust target(s), N"), ("rt", "throat radius, mm"), ("tank-l", "fuel tank volume(s), L (burn)"), ("ox-tank-l", "oxidiser tank volume(s), L (burn)")):
        sw.add_argument(f"--{f}", nargs="+", default=None, help=h + ". Values or lo:hi:n")
    sw.add_argument("--frozen", choices=["shifting", "frozen", "both"], default=None, help="expansion for of/nested sweeps (of: both)")
    sw.add_argument("--usable", type=float, default=1.0, help="burn: usable fraction of tank volume")
    sw.add_argument("-o", "--out", default=None, help="CSV path (default runs/<name>_sweep.csv)")
    sw.add_argument("--json", default=None, help="also write the full result (columns, units, optimum, current point) as JSON")
    for n, h in (("optimise", "design optimiser from a study YAML (DE, NSGA-II Pareto, grid, LHS, refine)"), ("trade", "trade table: the study's variables on a grid")):
        o = sub.add_parser(n, help=h)
        o.add_argument("study", help="study YAML (configs/studies/)")
        o.add_argument("-o", "--out", default=None, help="study folder (default runs/studies/<name>)")
        o.add_argument("--workers", type=int, default=4, help="worker processes (at most 4)")
        o.add_argument("--fresh", action="store_true", help="start again. The files already in the study folder are kept in a before_ folder. Without it a stopped study goes on from there")
        o.add_argument("--over", type=float, nargs="+", default=None, metavar="K", help="robust: every design must also work when the model over-predicts the coolant rise K times, e.g. 1.3 3.1")
        o.add_argument("--stated-ranges", action="store_true", help="robust: every design is also run at each corner of the ranges that have a source, and the worst counts")
        o.add_argument("--closest", type=int, default=None, metavar="N", help="spend up to N designs on the feasible design closest to the starting one")
        o.add_argument("--seed", type=int, default=None)
        if n == "trade":
            o.add_argument("--levels", type=int, default=None, help="grid levels per variable (default: the spec's method.levels)")
    from bsep_sim.engine.offdesign import add_cli as _add_testday
    _add_testday(sub)
    from bsep_sim.flight.cli import add_cli as _add_flight
    _add_flight(sub)
    from bsep_sim.project.cli import add_cli as _add_project
    _add_project(sub)
    from bsep_sim.server.job_list import add_cli as _add_jobs
    _add_jobs(sub)
    ex = sub.add_parser("examples", help="worked examples from books and reports, with the printed answer beside the program's own")
    ex.add_argument("id", nargs="?", help="one example, in full. Left out, all are listed")
    ex.add_argument("--csv", help="write every answer to this file")
    sub.add_parser("verify", help="verification registry. Further arguments go to it (--csv, --md)")
    sub.add_parser("outside", help="results of an outside CFD, FE or test program beside the prediction")
    sub.add_parser("cfd", help="OpenFOAM cases: list, predict, write, run, status, results; `bsep cfd --help`")
    sub.add_parser("schema", help="print the config JSON schema")
    mg = sub.add_parser("migrate", help="upgrade an older design or as-built engine file to the current schema: shows the diff, "
                        "writes only with --write (keeps FILE.bak)")
    mg.add_argument("file")
    mg.add_argument("--write", action="store_true", help="write the migrated file (original kept as FILE.bak)")
    u = sub.add_parser("ui", help="start the browser UI")
    u.add_argument("--port", type=int, default=8080)
    sv = sub.add_parser("serve", help="live calculation server on 127.0.0.1 (WebSocket + REST); test page at /dev")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--workers", type=int, default=2, help="worker processes for the cooling march and tier 3 (default 2)")
    dk = sub.add_parser("app", help="desktop window: the live server plus BSEP-Sim/CAE in a native window")
    dk.add_argument("--page", default="/cae/", help="page to open, /old for the older app (default /cae/)")
    dk.add_argument("--workers", type=int, default=2)
    for name in ("size", "uncooled", "feed", "manifold", "igniter", "stand", "water", "hazard", "extension"):
        sub.choices[name].add_argument("--strict", action="store_true", help=STRICT)
    return ap


def _check(a, cfg):
    o = cfg.operating
    print(f"{a.config}: valid ({cfg.name}: {o.oxidizer}/{o.fuel}, Pc {o.pc/1e5:g} bar, O/F {o.of:g})")
    parts = [("performance, contour, nozzle", True),
             (f"cooling: {len(cfg.cooling or [])} circuit(s)", cfg.cooling is not None),
             ("feed budget", cfg.feed is not None), ("structures screen", cfg.structures is not None),
             ("film cooling", cfg.film is not None),
             ("transient (config block)" if cfg.transient else "transient (schema-default ramp in `bsep report`)",
              cfg.cooling is not None),
             ("injector sizing", cfg.injector is not None or cfg.orifice_injector is not None)]
    for name, on in parts:
        print(f"  [{'x' if on else ' '}] {name}")
    from bsep_sim.engine.analysis import certain_stops
    stops = certain_stops(cfg)
    for s in stops:
        print(f"  the analysis will stop: {s}")
    return EXIT_CONFIG if stops else 0


def _mass(a, cfg):
    from bsep_sim.engine import mass as ms
    from bsep_sim.validation import handcalc as hc
    res = _analyze(cfg)
    mats = {}
    for m in a.material:
        part, _, name = m.partition("=")
        if not name:
            raise ValueError(f"--material {m!r}: use PART=CONDITION")
        mats[part] = name
    extras = []
    for e in a.extra:
        f = e.split(":")
        if len(f) not in (2, 3):
            raise ValueError(f"--extra {e!r}: use NAME:CM3[:MATERIAL]")
        extras.append(dict(name=f[0], volume_m3=float(f[1]) * 1e-6, **({"material": f[2]} if len(f) == 3 else {})))
    for e in a.extra_kg:
        f = e.split(":")
        if len(f) != 2:
            raise ValueError(f"--extra-kg {e!r}: use NAME:KG")
        extras.append(dict(name=f[0], mass_kg=float(f[1])))
    purge = None
    if a.purge_mdot is not None or a.purge_p is not None:
        if a.purge_mdot is None or a.purge_p is None:
            raise ValueError("a purge needs both --purge-mdot and --purge-p")
        purge = dict(mdot=a.purge_mdot, p=a.purge_p * 1e5, T=a.purge_T, n_volumes=a.purge_volumes)
    rep = ms.mass_report(res, materials=mats or None, closeout=a.closeout * 1e-3 if a.closeout else None, purge=purge, extras=extras)
    _print_kv(rep["summary"])
    print()
    _table(rep["parts"], ["part", "material", "volume_cm3", "density", "mass_kg"])
    print()
    _table(rep["circuits"], ["circuit", "coolant", "n_channels", "jacket_volume_mL", "trapped_cold_g", "trapped_design_g", "fill_time_s",
                             "transit_time_s", "path_length_mm"])
    checks = ms.hand_checks(res)
    if purge:
        checks.append(ms.purge_hand_check(rep["summary"]["jacket_volume_mL"] * 1e-6, purge["mdot"], purge["p"], purge["T"], rep["purge"]))
    print("\nhand calcs:")
    _table(hc.to_rows(checks), ["quantity", "hand", "sim_value", "unit", "ratio", "status"])
    _flags(rep["flags"])
    if a.out:
        _write_csv(a.out, rep["parts"])
        print(f"\nwritten to {a.out}")
    return 0


def _tc(a, cfg):
    from bsep_sim.heat import thermocouple as T
    res = _analyze(cfg)
    flags = []
    rows = []
    for d in a.depth:
        r = T.forward(res, a.x, d, a.angle, a.gas_scale, a.model)
        flags += [f for f in r.pop("flags") if f not in flags]
        rows.append(r)
    print(f"station x = {rows[0]['x_mm']:.3f} mm, {rows[0]['model']} model. Liner {rows[0]['liner_mm']:.2f} mm, channel layer "
          f"{rows[0]['channel_height_mm']:.2f} mm, closeout {rows[0]['closeout_mm']:.2f} mm. March T_wg {rows[0]['march_T_wg_K']:.1f} K, "
          f"q {rows[0]['march_q_W_m2'] / 1e6:.3f} MW/m2, T_b {rows[0]['T_b_K']:.1f} K")
    _table(rows, ["depth_mm", "component", "s_mm", "reading_K", "reading_1d_K", "T_wg_K", "q_W_m2"])
    if a.reading is not None:
        inv = T.infer_single(res, a.x, a.depth[0], a.reading, a.angle, a.model)
        flags += [f for f in inv["flags"] if f not in flags]
        print(f"\ninferred from {a.reading:.1f} K at {a.depth[0]:g} mm: T_wg {inv['T_wg_K']:.1f} K, q {inv['q_W_m2'] / 1e6:.3f} MW/m2, "
              f"gas scale {inv['gas_scale']:.3f}")
    if a.pair:
        inv = T.infer_pair(res, a.x, *[a.pair[i] for i in (0, 1, 2, 3)])
        flags += [f for f in inv["flags"] if f not in flags]
        print(f"\ninferred from the pair: T_wg {inv['T_wg_K']:.1f} K, q {inv['q_W_m2'] / 1e6:.3f} MW/m2")
    if a.tau is not None:
        from bsep_sim.engine.analysis import transient
        from bsep_sim.engine.config import Transient
        tcfg = cfg.transient or Transient()
        if tcfg.closeout_thickness is None and cfg.structures is not None and cfg.structures.closeout_thickness:
            tcfg = tcfg.model_copy(update=dict(closeout_thickness=cfg.structures.closeout_thickness))
        run = transient(res, tcfg, keep_nodes=True)
        r = T.response(run, a.x, a.depth[0], a.tau, "closeout" if a.closeout_node else "liner")
        print(f"\njunction lag tau = {a.tau:g} s, {r['where']} at x = {r['x_mm']:.2f} mm: local peak {r['T_local_peak_K']:.1f} K, junction peak "
              f"{r['T_junction_peak_K']:.1f} K, largest difference {r['max_lag_error_K']:.1f} K, 90 % rise at {r['t90_local_s']:.2f} s "
              f"(local) and {r['t90_junction_s']:.2f} s (junction)")
        flags += [f for f in r["flags"] if f not in flags]
    _flags(flags)
    return 0


def _gas(a, cfg):
    from bsep_sim.thermochem import expansion
    r = expansion.products(cfg)
    _table([dict(station=s["name"], T_K=s["T_K"], p_bar=s["p_Pa"] / 1e5, mach=s["mach"]) for s in r["stations"]], ["station", "T_K", "p_bar", "mach"], fmt=".5g")
    rows = [dict(species=k, chamber=v[0], throat=v[1], exit=v[2]) for k, v in r["species"].items()]
    print(f"\nmole fractions, {r['basis']}")
    _table(rows, ["species", "chamber", "throat", "exit"], fmt=".5f")
    f = r["finite_area"]
    print(f"\nfinite-area combustor at contraction ratio {f['contraction']:g}: Mach {f['mach']:.4f} at the end of the cylinder, injector-end pressure / nozzle stagnation pressure "
          f"{f['pinj_over_pinf']:.5f}" + ("" if f["applied"] else " (not applied: set operating.finite_area)"))
    if a.freeze is not None:
        print()
        _table(expansion.freeze_table(cfg, a.freeze or (1.0, 1.5, 2.0, 3.0)), ["expansion", "isp_vac_s", "isp_amb_s", "T_exit_K"], fmt=".5g")
    if a.out:
        _write_csv(Path(a.out), rows)
        print(f"written to {a.out}")
    return 0


def _propellants(a):
    from bsep_sim.engine import io
    from bsep_sim.optimise import propellants as pr
    cfg = None
    if a.config:
        try:
            cfg = io.load(a.config)
        except (io.ConfigError, FileNotFoundError) as e:
            print(f"bsep propellants: {e}", file=sys.stderr)
            return EXIT_CONFIG
    o = cfg.operating if cfg else None
    try:
        r = pr.compare(a.pairs or pr.DEFAULT_PAIRS, pc=(a.pc * 1e5 if a.pc is not None else o.pc if o else 40e5), eps=a.eps if a.eps is not None else (cfg.chamber.eps if cfg else 6.0), p_amb=o.p_amb if o else 101325.0,
                       frozen=a.frozen, basis=a.basis, of=a.of, users=pr.user_pairs(cfg) if cfg else ())
    except ValueError as e:
        print(f"bsep propellants: {e}", file=sys.stderr)
        return EXIT_CONFIG
    ok = [x for x in r["rows"] if "error" not in x]
    if ok:
        _table(ok, ["pair"] + [k for k, _ in pr.COLUMNS], fmt=".4g")
    for x in r["rows"]:
        if "error" in x:
            print(f"{x['pair']}: {x['error']}")
    print("\n" + "\n".join(r["notes"]))
    if a.out:
        _write_csv(Path(a.out), r["rows"])
        print(f"written to {a.out}")
    return 0 if ok else EXIT_MODEL


def _handcalc(a):
    import yaml
    from bsep_sim.engine import io
    from bsep_sim.validation import handcalc as hc
    p = Path(a.config)
    if not p.is_file():
        print(f"bsep handcalc: {a.config}: no such file", file=sys.stderr)
        return EXIT_CONFIG
    from bsep_sim.textio import read_user_text
    data, skipped = yaml.safe_load(read_user_text(p)) if p.suffix in (".yaml", ".yml") else json.loads(read_user_text(p)), []
    if isinstance(data, dict) and "body" in data and "operating" not in data:      # an engine design has a `body` block too
        from bsep_sim.flight.config import FlightConfig
        try:
            checks = hc.flight_checks(io.load(p, FlightConfig))
        except io.ConfigError as e:
            print(f"bsep handcalc: {e}", file=sys.stderr)
            return EXIT_CONFIG
    else:
        try:
            cfg = io.load(p)
        except io.ConfigError as e:
            print(f"bsep handcalc: {e}", file=sys.stderr)
            return EXIT_CONFIG
        res = _analyze(cfg)
        checks = hc.engine_checks(res)
        skipped = res.handcalc_skipped
        if a.transient:
            from bsep_sim.engine.analysis import transient
            from bsep_sim.engine.config import Transient
            try:
                checks += hc.transient_checks(res, transient(res, cfg.transient or Transient(closeout_thickness=1e-3)))
                skipped = res.handcalc_skipped
            except ValueError as e:                 # the steady checks stay
                res.handcalc_skipped = [*res.handcalc_skipped, f"start and stop: {e}"]
            skipped = res.handcalc_skipped
    if a.cfd:
        more, left = hc.cfd_checks()
        checks, skipped = checks + more, [*skipped, *left]
    rows = hc.to_rows(checks)
    _table(rows, ["sim", "quantity", "hand", "sim_value", "unit", "ratio", "status"], fmt=".4g")
    n = hc.summarise(checks)
    print(f"\n{len(checks)} checks: {n['lines up']} line up, {n['explained difference']} explained difference, "
          f"{n['does not line up']} do not line up")
    for c in checks:
        if c.status == "does not line up":
            print(f"  does not line up: {c.quantity}: {c.note}")
    for s in skipped:
        print(f"  NOT CHECKED: {s}")
    if a.out:
        _write_csv(a.out, rows)
        print(f"written to {a.out}")
    return 0


def _stop(cmd, e) -> int:
    """Say why a command stopped and return its exit code: 2 for a file or an option that is not valid, 1 when the model cannot solve the case."""
    from pydantic import ValidationError

    from bsep_sim.engine.io import ConfigError, format_validation_error
    if isinstance(e, (ConfigError, ValidationError)):
        print(f"bsep {cmd}: " + (str(e) if isinstance(e, ConfigError) else f"not valid\n{format_validation_error(e)}"), file=sys.stderr)
        return EXIT_CONFIG
    print(f"bsep {cmd}: {type(e).__name__}: {e}\n(run with --debug for the traceback)", file=sys.stderr)
    return EXIT_MODEL


OPTIONAL = {**dict.fromkeys(("trimesh", "shapely", "rtree", "manifold3d"), ("the printable parts", "trimesh shapely rtree manifold3d")),
            **dict.fromkeys(("nicegui", "plotly"), ("the older interface", "nicegui plotly"))}


def main(argv=None):
    try:
        return _main(argv)
    except ModuleNotFoundError as e:                # a package of the optional groups in pyproject.toml
        what, packages = OPTIONAL.get((e.name or "").split(".")[0], (None, None))
        if what is None:
            raise
        print(f"bsep: {what} cannot start without the package {e.name}, which is not installed. Install it with: pip install {packages}", file=sys.stderr)
        return EXIT_MODEL


def _main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["--version"]:
        from bsep_sim.engine.provenance import version_text
        print("bsep " + version_text())
        return 0
    if argv[:1] == ["verify"]:
        return _verify(argv[1:])
    if argv[:1] == ["outside"]:
        from bsep_sim.validation.outside_cli import main as _outside
        return _outside(argv[1:])
    if argv[:1] == ["examples"]:
        from bsep_sim.validation.examples import main as _examples
        return _examples(argv[1:])
    if argv[:1] == ["cfd"]:
        from bsep_sim.cfd.__main__ import main as _cfd
        return _cfd(argv[1:])
    a = parser().parse_args(argv)
    if not a.debug:
        from bsep_sim import quiet
        quiet.known()
    if a.cmd == "propellants":
        return _propellants(a)
    if a.cmd == "handcalc":
        try:
            return _handcalc(a)
        except (ValueError, RuntimeError) as e:
            if a.debug:
                raise
            return _stop(a.cmd, e)
    if a.cmd == "schema":
        from bsep_sim.engine.config import EngineConfig
        print(json.dumps(EngineConfig.model_json_schema(), indent=2))
        return 0
    if a.cmd == "migrate":
        from bsep_sim.engine.migrate import migrate_file
        try:
            diff, changes, written = migrate_file(a.file, a.write)
        except ValueError as e:
            print(f"bsep migrate: {e}", file=sys.stderr)
            return EXIT_CONFIG
        if not changes:
            print(f"{a.file}: already at the current schema")
            return 0
        print("\n".join(f"- {c}" for c in changes))
        print(diff, end="")
        print("\nwritten" if written else "\nnot written (add --write)")
        return 0
    if a.cmd in ("fire", "envelope", "compare-fire", "plan", "extension"):
        from bsep_sim.engine.offdesign import cli_main
        try:
            return cli_main(a)
        except (ValueError, RuntimeError) as e:
            if a.debug:
                raise
            return _stop(a.cmd, e)
    from bsep_sim.stand.cli import CMDS as _STAND
    from bsep_sim.data.inverse_cli import CMDS as _INVERSE
    if a.cmd in _STAND or a.cmd in ("testdata", "asbuilt", "live", "clip", "printcheck", "readstl") or a.cmd in _INVERSE:
        if a.cmd == "testdata":
            from bsep_sim.data.daq_cli import cli_main as _stand
        elif a.cmd == "asbuilt":
            from bsep_sim.data.asbuilt_cli import cli_main as _stand
        elif a.cmd == "live":
            from bsep_sim.data.live_cli import cli_main as _stand
        elif a.cmd in ("printcheck", "readstl"):
            from bsep_sim.cad.stl_cli import cli_main as _stand
        elif a.cmd == "clip":
            from bsep_sim.data.camera_cli import cli_main as _stand
        elif a.cmd in _INVERSE:
            from bsep_sim.data.inverse_cli import cli_main as _stand
        else:
            from bsep_sim.stand.cli import cli_main as _stand
        try:
            return _stand(a)
        except (ValueError, RuntimeError) as e:
            if a.debug:
                raise
            return _stop(a.cmd, e)
    if a.cmd == "fires":
        from bsep_sim.validation.fires import cli_main as _fires
        return _fires(a)
    if a.cmd == "cad":
        from bsep_sim.cad.cli import cli_main as _cad
        return _cad(a)
    if a.cmd in ("flight", "vehicle", "apogee"):
        from bsep_sim.engine.io import ConfigError
        from bsep_sim.flight.cli import cli_main as _flight_main
        try:
            return _flight_main(a)
        except (ValueError, RuntimeError, OSError, ConfigError) as e:
            if a.debug:
                raise
            return _stop(a.cmd, e)
    if a.cmd == "jobs":
        from bsep_sim.server.job_list import cli_main as _jobs
        try:
            return _jobs(a)
        except (ValueError, RuntimeError, OSError) as e:
            if a.debug:
                raise
            print(f"bsep jobs: {e}", file=sys.stderr)
            return EXIT_MODEL if isinstance(e, RuntimeError) else EXIT_CONFIG
    if a.cmd in ("project", "versions"):
        from bsep_sim.engine.io import ConfigError
        from bsep_sim.project.cli import cli_main as _project
        from bsep_sim.project.bundle import ProjectError
        from bsep_sim.server.inputs import InputError
        try:
            return _project(a)
        except (ValueError, RuntimeError, OSError) as e:
            if a.debug:
                raise
            print(f"bsep {a.cmd}: {e}", file=sys.stderr)
            return EXIT_CONFIG if isinstance(e, (ConfigError, ProjectError, InputError, OSError)) else EXIT_MODEL
    if a.cmd in ("optimise", "trade"):
        return _study(a)
    if a.cmd == "preset":
        from bsep_sim.engine.presets import cli_main as _preset
        from bsep_sim.engine import io as _io
        try:
            return _preset(a)
        except (ValueError, RuntimeError, _io.ConfigError) as e:
            if a.debug:
                raise
            return _stop(a.cmd, e)
    if a.cmd == "orifice":
        from bsep_sim.injector.plain_orifice import run_cli
        try:
            return run_cli(a)
        except (ValueError, RuntimeError) as e:
            if a.debug:
                raise
            return _stop(a.cmd, e)
    if a.cmd in ("coldflow", "materials", "checks", "sector"):
        from importlib import import_module
        where = dict(coldflow="injector.cold_flow", materials="materials.library", checks="structures.checks", sector="structures.sector3d")
        try:
            return import_module("bsep_sim." + where[a.cmd]).run_cli(a)
        except (ValueError, RuntimeError) as e:
            if a.debug:
                raise
            return _stop(a.cmd, e)
    if a.cmd == "serve":
        from bsep_sim.server.app import serve
        if os.environ.pop("BSEP_APP_PIPE", None):
            from bsep_sim.desktop import end_with_parent
            end_with_parent()
        serve(port=a.port, workers=a.workers)
        return 0
    if a.cmd == "app":
        from bsep_sim.desktop import run
        return run(page=a.page, workers=a.workers)
    if a.cmd == "ui":
        from bsep_sim.ui.app import run
        run(port=a.port)
        return 0
    from bsep_sim.engine import io
    try:
        cfg = io.load(a.config)
        if a.cmd in RESULT_FOLDERS:
            end, inside = RESULT_FOLDERS[a.cmd]
            io.check_folder(a.out or f"runs/{cfg.name}{end}", *inside)
        for k in RESULT_FILES.get(a.cmd, ()):
            if getattr(a, k):
                io.check_file(getattr(a, k))
    except io.ConfigError as e:
        print(f"bsep {a.cmd}: {e}", file=sys.stderr)
        return EXIT_CONFIG
    try:
        return _dispatch(a, cfg)
    except (ValueError, RuntimeError) as e:
        if a.debug:
            raise
        return _stop(a.cmd, e)


RESULT_FOLDERS = {"run": ("", ()), "report": ("_report", ("data", "figures")), "transient": ("_transient", ()),
                  "feed": ("_feed", ()), "manifold": ("_manifold", ()), "igniter": ("_igniter", ())}     # end of the default name, folders inside
RESULT_FILES = {"joints": ("out",), "nozzle": ("out", "save")}     # the options that name a file


def _dispatch(a, cfg):
    from bsep_sim.engine import io
    if a.cmd == "check":
        return _check(a, cfg)
    if a.cmd == "run":
        res = _analyze(cfg, run_regen=not a.no_regen)
        out = io.write_run(res, a.out or f"runs/{cfg.name}")
        _print_kv(res.summary, 20)
        if "surv_creep_fraction_hotface" in res.summary:
            cr = res.survival["creep"]
            from bsep_sim.structures.checks import creep_row
            row, f = creep_row(cr), cr["liner_screen"]["fraction"]
            print(f"\nsurv_creep_fraction_*: creep life used by the general IN718 rupture curve alone, at one station (0.01 is 1 %).\n"
                  f"Creep life used as the app and the creep check judge it (rupture tests of the liner, highest along the engine, {cr['n_fires']} fires of {cr['burn_time']:g} s): "
                  + ("" if f is None or is_nan(f) else f"{100 * f:.2g} %, ") + row["status"] + (f" ({row['why']})" if row["why"] else ""))
        from bsep_sim.engine import supply
        print("\n" + "\n".join(supply.table(res)) if getattr(res, "feed_budget", None) else "")
        _flags(res.flags)
        print(f"\nwritten to {out}")
        from bsep_sim.report.collect import ReportData
        return table_code(ReportData(cfg, res), a.strict)
    elif a.cmd == "report":
        from bsep_sim.report import build
        from bsep_sim.report.document import write
        fmts = tuple(x.strip() for x in a.format.split(",") if x.strip())
        if a.pdf and "pdf" not in fmts:
            fmts += ("pdf",)
        bad = set(fmts) - {"html", "md", "pdf"}
        if bad or not fmts:
            raise io.ConfigError(f"--format: unknown {sorted(bad)} (html, md, pdf)")
        d = build(cfg, config_path=a.config, band=not (a.quick or a.no_band),
                  transient=not (a.quick or a.no_transient), sensitivity=not (a.quick or a.no_sensitivity), workers=a.workers,
                  progress=lambda s: print(f"  {s}", flush=True))
        paths = write(d, a.out or f"runs/{cfg.name}_report", formats=fmts)
        if a.datasheet:
            from bsep_sim.report import datasheet as _ds
            sheet = _ds.write(_ds.build(cfg, res=d.res, data=d, config_path=a.config, progress=lambda s: print(f"  {s}", flush=True)), Path(paths["dir"]) / "datasheet.pdf")
            print(f"\ndatasheet: {sheet['html']}\n           {sheet['pdf']}")
        print(f"\nreport: {paths.get('html') or paths.get('md') or paths.get('pdf')}" + (f"\npdf:    {paths['pdf']}" if "pdf" in paths else "") + f"\ndata:   {paths['data']}  "
              f"({d.timings['total_s']:.0f} s)")
        if a.zip:
            from bsep_sim.project import bundle
            folder = Path(paths["data"]).parent
            z = folder.with_name(folder.name + ".zip")
            try:
                z.write_bytes(bundle.zip_folder(folder))
                print(f"zip:    {z}")
            except (bundle.ProjectError, OSError) as e:          # the report itself is written, so its checks still count
                print(f"bsep report: no zip was written: {e}", file=sys.stderr)
                return table_code(d, a.strict) or EXIT_CONFIG
        return table_code(d, a.strict)
    elif a.cmd == "diff":
        from bsep_sim.report import diff as df
        b = io.load(a.other)
        ra, rb = _analyze(cfg), _analyze(b)
        rows = df.changed(cfg, b)
        print(f"A: {cfg.name}\nB: {b.name}\n\n{len(rows)} inputs differ")
        _table([dict(input=r["path"], A=r["a"], B=r["b"]) for r in rows], fmt=".7g") if rows else None
        print("\nresults, difference is B less A")
        _table([dict(quantity=q, unit=u, A="-" if x is None else x, B="-" if y is None else y, difference="-" if z is None else z) for q, u, x, y, z in df.results(ra, rb)], fmt=".5g")
        for side, r in (("A", ra), ("B", rb)):
            rows = df.open_checks(r)
            print("\n" + df.headline(f"{side}, {r.config.name}", rows))
            _table([dict(state=x["state"], check=x["check"], result=x["result"], limit=x["criterion"]) for x in rows]) if rows else None
        if a.out:
            print("".join(f"\n{k + ':':6s}{v}" for k, v in df.write(cfg, b, ra, rb, a.out, (a.config, a.other)).items()))
    elif a.cmd == "safety-case":
        from bsep_sim.report import safety_case as sc
        from bsep_sim.report.document import DECIDE
        s = sc.build(cfg, config_path=a.config, quick=a.quick, workers=a.workers, progress=lambda t: print(f"  {t}", flush=True))
        paths = sc.write(s, a.out or f"runs/{cfg.name}_safety_case")
        print(f"\n{sc.STATEMENT}\n\n{s.headline()}")
        for state, title in sc.STATES.items():
            print(f"\n{title} ({len(s.of(state))})")
            for r in s.of(state):
                print(f"  {r['check']}: {r['result']}. {r['criterion']}")
        print("\nNo check in the program\n" + "\n".join(f"  {x}: {why}" for x, why in sc.OUTSIDE))
        print("".join(f"\n{k + ':':6s}{v}" for k, v in paths.items()))
        return verdict_code([r["check"] for r in s.of(sc.FAILED)], [r["check"] for r in s.of(sc.OPEN) if r["status"] != "NOT RUN"], a.strict,
                            [f"{r['check']} ({r['status']})" for r in s.rows if r["status"] in DECIDE and r["section"] != "Verification"])
    elif a.cmd == "datasheet":
        from bsep_sim.report import datasheet as _ds
        ds = _ds.build(cfg, config_path=a.config, progress=lambda s: print(f"  {s}", flush=True))
        paths = _ds.write(ds, a.out or f"runs/{cfg.name}_datasheet.pdf")
        for r in ds.rows:
            print(f"{r.quantity[:62]:62s} {r.value:>16s}  {r.status:13s} {r.limit.splitlines()[0] if r.limit else ''}")
        print(f"\npdf:  {paths['pdf']}\nhtml: {paths['html']}")
        from bsep_sim.report.collect import ReportData
        return table_code(ReportData(cfg, ds.res), a.strict)            # the verdict of `bsep run` on the same design
    elif a.cmd == "uncertainty":
        return _uncertainty(a, cfg)
    elif a.cmd == "sensitivity":
        return _sensitivity(a, cfg)
    elif a.cmd == "global-sensitivity":
        return _global_sensitivity(a, cfg)
    elif a.cmd == "surrogate":
        return _surrogate(a, cfg)
    elif a.cmd == "transient":
        from bsep_sim.engine.analysis import startup_stress, transient
        from bsep_sim.engine.config import Transient
        if cfg.transient is None:
            print("bsep transient: no transient block. Using the schema-default ramp profile", file=sys.stderr)
        res = _analyze(cfg)
        tcfg = cfg.transient or Transient()
        if a.profile:
            from bsep_sim.engine import profile as _pf
            _pf.read_csv(a.profile)                                    # fail early with the reason
            keep = {k: v for k, v in tcfg.model_dump().items() if k not in ("profile", "table", "table_file", "ael_file", "burn")}
            tcfg = Transient(**keep, profile="table", table_file=str(Path(a.profile).resolve()))
        rec_note = []
        if a.recorded:
            from bsep_sim.data import daq, recorded
            if a.profile:
                raise ValueError("give --profile or --recorded")
            amb = None if a.p_amb is None else a.p_amb * 1e5
            if Path(a.recorded).suffix.lower() in (".h5", ".hdf5"):
                rec = recorded.stand_file(a.recorded, dict(kv.split("=", 1) for kv in (a.channels or "").split(",") if "=" in kv), amb)
            elif a.map:
                from bsep_sim.data.daq_cli import read_map
                rec = daq.load(a.recorded, read_map(a.map), amb)
            else:
                raise ValueError("a logger's file needs its channel map: --map MAP.yaml (bsep testdata FILE --propose MAP.yaml writes one)")
            d = recorded.profile(rec, a.window)
            keep = {k: v for k, v in tcfg.model_dump().items() if k not in ("profile", "table", "table_file", "ael_file", "burn")}
            tcfg = Transient(**keep, profile="table", table=d["columns"])
            rec_note = [recorded.note(rec, d, cfg)] + d["flags"]
        if a.soak is not None:
            tcfg = Transient(**{**tcfg.model_dump(), "soak_time": a.soak})
        run = transient(res, tcfg)
        out = io.write_transient(run, a.out or f"runs/{cfg.name}_transient", res.manifest)
        _print_kv(run.summary)
        b = run.boiling_check
        print(f"\nboiling: {b['status']}. {b['text']}" + (f"\n  {b['hold']}" if b["hold"] else ""))
        _flags(rec_note + run.flags)
        rows = None
        if a.stress:
            rows = startup_stress(res, run)
            _write_csv(Path(out) / "startup_stress.csv", rows)
            ok = [r for r in rows if r["status"] == "ok"]
            print(f"\nstart-up stress: {len(rows)} snapshots, {len(ok)} inside the material tables")
            if ok:
                w = min(ok, key=lambda r: r["min_sf_yield"])
                print(f"  min yield SF {w['min_sf_yield']:.3f} at t = {w['t']:.2f} s, x = {w['x_min_sf_mm']:.1f} mm. "
                      f"Max hot-face Melan {max(r['max_melan_hot'] for r in ok):.3f}")
        print(f"\nwritten to {out}")
        from bsep_sim.report.collect import ReportData
        return table_code(ReportData(cfg, res, run=run, stress=rows), a.strict, where="Transient")
    elif a.cmd == "mass":
        return _mass(a, cfg)
    elif a.cmd == "gas":
        return _gas(a, cfg)
    elif a.cmd == "tc":
        return _tc(a, cfg)
    elif a.cmd == "feed":
        from bsep_sim.feed.cli import cli_main as _feed
        return _feed(a, cfg)
    elif a.cmd == "manifold":
        from bsep_sim.feed.manifold_cli import cli_main as _manifold
        return _manifold(a, cfg)
    elif a.cmd == "nozzle":
        from bsep_sim.optimise.nozzle_cli import cli_main as _nozzle
        return _nozzle(a, cfg)
    elif a.cmd == "igniter":
        from bsep_sim.igniter.cli import cli_main as _igniter
        return _igniter(a, cfg)
    elif a.cmd == "joints":
        from bsep_sim.structures.joints import run_cli as _joints
        return _joints(a, cfg)
    elif a.cmd == "flaw":
        from bsep_sim.structures.crack import run_cli as _flaw
        return _flaw(a, cfg)
    elif a.cmd == "printstrain":
        from bsep_sim.structures.print_strain import run_cli as _print_strain
        return _print_strain(a, cfg)
    elif a.cmd == "ratchet":
        from bsep_sim.structures.ratchet import run_cli as _ratchet
        return _ratchet(a, cfg)
    elif a.cmd == "rules":
        from bsep_sim.engine import rules
        from bsep_sim.engine.analysis import analyze
        rows = rules.check(analyze(cfg.model_copy(update=dict(losses=None)), run_regen=False) if a.no_jacket else _analyze(cfg))
        _table([dict(r, low="" if r["low"] is None else f"{r['low']:.4g}", high="" if r["high"] is None else f"{r['high']:.4g}") for r in rows], ["check", "value", "unit", "low", "high", "status"], fmt=".4g")
        print()
        for r in rows:
            if r["status"] in ("below", "above"):
                print(f"{r['status']}: {r['check']} ({r['source']})" + (f". {r['note']}" if r["note"] else ""))
        print("ranges from design handbooks: a value outside one is a reason to look, and no failure")
        if a.out:
            _write_csv(Path(a.out), rows)
            print(f"written to {a.out}")
    elif a.cmd == "solve":
        from bsep_sim.optimise.solve_cli import cli_main as _solve
        return _solve(a, cfg)
    elif a.cmd == "view":
        from bsep_sim.engine.result_views import cli_main as _view
        return _view(a, cfg)
    elif a.cmd == "layer":
        from bsep_sim.heat.layer import run_cli as _layer
        return _layer(a, cfg)
    elif a.cmd == "uncooled":
        from bsep_sim.engine.analysis import analyze
        from bsep_sim.heat import uncooled as unc
        res = analyze(unc.without_jacket(cfg, concept=a.concept, thickness=None if a.thickness is None else a.thickness * 1e-3, material=a.material, burn=a.burn,
                                         emissivity=a.emissivity, T_limit=a.T_limit))
        _print_kv({k: v for k, v in res.summary.items() if k.startswith("unc_")})
        _flags([f for f in res.flags if f.startswith(("UNCOOLED", "FILM"))])
        if a.out:
            _write_csv(Path(a.out), unc.profile(res))
            print(f"written to {a.out}")
        return flag_code([f for f in res.flags if f.startswith(("UNCOOLED", "FILM"))], a.strict, unc.FAILS)
    elif a.cmd == "ring":
        from bsep_sim.optimise.ring_cli import cli_main as _ring
        return _ring(a, cfg)
    elif a.cmd == "shutdown":
        from bsep_sim.engine.analysis import shutdown_study
        res = _analyze(cfg)
        rows = shutdown_study(res, lags=a.lag, holds=[h * 1e5 for h in a.hold])
        _table(rows, [k for k in rows[0] if k != "flags"])
        out = Path(a.out or f"runs/{cfg.name}_shutdown.csv")
        out.parent.mkdir(parents=True, exist_ok=True)
        _write_csv(out, rows)
        print(f"\nwritten to {out}")
    elif a.cmd == "band":
        from bsep_sim.engine.band import residual_band
        res = _analyze(cfg)
        b = residual_band(cfg, base=res, workers=a.workers)
        print(f"held residuals: {b.source}")
        if not b.applicable:
            _flags(b.flags)
            return EXIT_MODEL
        _table(b.rows, ["residual", "pred_over_meas", "scale", "dT_coolant", "T_wg_max", "T_wc_max", "min_sf_yield",
                        "structures"])
        if b.needed:
            print("\n" + b.needed["note"] + (f": {b.needed['pred_over_meas_from']:.2f}-"
                                             f"{b.needed['pred_over_meas_to']:.2f}x" if "pred_over_meas_from" in
                                             b.needed else ""))
        if b.threshold:
            t0 = b.threshold
            print(f"threshold (steady T_wg max at the {t0['T_limit']:.0f} K tensile-data edge, gas scale "
                  f"interpolated): " + (f"{t0['pred_over_meas']:.2f}x" if t0["pred_over_meas"] == t0["pred_over_meas"]
                                       else t0["note"]) + "  (start-up overshoot: `bsep report`)")
        _flags(b.flags)
        out = Path(a.out or f"runs/{cfg.name}_band.csv")
        out.parent.mkdir(parents=True, exist_ok=True)
        _write_csv(out, b.rows)
        _write_csv(out.with_name(out.stem + "_grid.csv"), b.points)
        print(f"\nwritten to {out}")
    elif a.cmd == "injector":
        from bsep_sim.injector import design
        if cfg.injector is None and cfg.orifice_injector is None:
            raise ValueError("no injector block in the config (injector: n_elements and t_post, or orifice_injector: "
                             "hole counts and Cd, see `bsep schema`)")
        res = _analyze(cfg)
        cstar = None
        if a.cstar:
            from bsep_sim.injector import cstar_link
            cstar = cstar_link.compare(res)
        if cfg.orifice_injector is not None:
            d = design.size(res)
            _table(d["elements"], ["circuit", "n_holes", "d_hole_mm", "A_total_mm2", "Cd", "G_kg_m2s", "dp_design_bar",
                                   "p_inlet_bar", "mdot"])
            if "n2o_models" in d:
                print("N2O flux models at this state (the chosen one sets the area):")
                _table([dict(model=m, G_kg_m2s=v["G"], ratio_to_chosen=v.get("mdot_ratio_to_chosen"))
                        for m, v in d["n2o_models"].items()])
                print("  " + ", ".join(f"{k} {v:.4g}" for k, v in d["n2o_state"].items()))
            from bsep_sim.injector import geometry, spray
            spray.print_cli(d)
            geometry.print_cli(d)
            _flags(d["flags"])
            if cstar:
                cstar_link.print_cli(cstar)
                _flags(cstar["flags"])
                d["cstar"] = cstar
            out = Path(a.out or f"runs/{cfg.name}_injector.json")
            out.parent.mkdir(parents=True, exist_ok=True)
            from bsep_sim.report.document import _json_default
            out.write_text(dump_json(d, indent=1, default=_json_default), encoding="utf-8")
            print(f"\nwritten to {out}")
            _injector_svg(a.svg, {d["n_elements"]: d})
            return 0
        counts = a.elements or [cfg.injector.n_elements]
        out_all = design.element_count_scan(res, counts)
        for n, d in out_all.items():
            if d.get("kind"):
                from bsep_sim.injector import elements, geometry
                elements.print_cli(d)
                geometry.print_cli(d)
                continue
            print(f"\n{n} elements  (fuel {d['fluids']['T_fuel']:.1f} K, {d['fluids']['T_fuel_source']})")
            _table(d["elements"], ["circuit", "R_n_mm", "r_in_mm", "n_inlets", "Cd_inviscid", "Cd_friction",
                                   "dp_design_bar", "dp_friction_bar", "full_cone_deg"])
            if d.get("source"):
                print(f"finished injector, source: {d['source']}")
                _table(d["resized"], ["circuit", "R_n_mm", "r_in_mm", "n_inlets", "Cd_friction", "cd_measured", "dp_friction_bar",
                                      "full_cone_deg"])
            elif d["resized"]:
                print("re-sized to the friction model:")
                _table(d["resized"], ["circuit", "scale", "R_n_mm", "r_in_mm", "Cd_friction", "dp_friction_bar",
                                      "outer_air_core_minus_post_mm"])
            if d["residuals"]:
                print("held Cd residuals:")
                _table(d["residuals"])
            print(f"chug unconditionally stable: {d['chug']['unconditionally_stable']}")
            from bsep_sim.injector import geometry, spray
            spray.print_cli(d)
            geometry.print_cli(d)
        from bsep_sim.injector import wall_mixture
        from bsep_sim.stability import high_frequency
        for n, d in out_all.items():
            if len(out_all) == 1 or cfg.injector.layout is None or not cfg.injector.layout.rings:
                d["wall_gas"] = wall_mixture.analyse(res, d, cfg.injector.model_copy(update=dict(n_elements=n)))
            d["high_frequency"] = high_frequency.screen(res, d, cfg.injector)
        if len(out_all) == 1:
            high_frequency.print_cli(d["high_frequency"])
            _flags(d["high_frequency"]["flags"])
            wall_mixture.print_cli(next(iter(out_all.values()))["wall_gas"])
            _flags(next(iter(out_all.values()))["wall_gas"]["flags"])
        _flags(next(iter(out_all.values()))["flags"])
        if cstar:
            cstar_link.print_cli(cstar)
            _flags(cstar["flags"])
            for d in out_all.values():
                d["cstar"] = cstar
        out = Path(a.out or f"runs/{cfg.name}_injector.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        from bsep_sim.report.document import _json_default
        out.write_text(dump_json({str(k): v for k, v in out_all.items()}, indent=2, default=_json_default), encoding="utf-8")
        print(f"\nwritten to {out}")
        _injector_svg(a.svg, out_all)
    elif a.cmd == "throttle":
        from bsep_sim.engine.analysis import throttle_map
        rows = throttle_map(cfg, [p * 1e5 for p in a.pc], workers=a.workers)
        _table([{k: v for k, v in r.items() if k not in ("flags", "thrust_basis")} for r in rows],
               ["pc_bar", "thrust_sl_N", "mdot", "isp_sl_div", "isp_sl_delivered", "pe_over_psep", "T_wg_max_K",
                "T_wc_max_K", "coolant_T_out_K", "fuel_p_margin_Pa", "error"])
        for r in rows:
            if r.get("flags"):
                print(f"  Pc {r['pc_bar']:g} bar: {r['flags']}")
        if rows and rows[0].get("thrust_basis"):
            print(f"thrust basis: {rows[0]['thrust_basis']}")
        out = Path(a.out or f"runs/{cfg.name}_throttle.csv")
        out.parent.mkdir(parents=True, exist_ok=True)
        _write_csv(out, rows)
        print(f"\nwritten to {out}")
        if all(r.get("error") for r in rows):
            print("bsep throttle: none of these pressures could be solved", file=sys.stderr)
            return EXIT_MODEL
    elif a.cmd == "contour":
        from bsep_sim.engine.hardware import import_contour
        new = import_contour(cfg, a.file, a.unit)
        c, res = new.chamber, _analyze(new, run_regen=False)
        s = res.summary
        print(f"contour from {c.contour_file}: {len(c.contour_xr)} points")
        for k, v in (("throat diameter", f"{s['d_t_mm']:.3f} mm"), ("exit diameter", f"{2 * s['r_e_mm']:.3f} mm"), ("injector face to exit", f"{s['length_mm']:.2f} mm"),
                     ("area ratio", f"{c.eps:.4f}"), ("contraction ratio", f"{c.contraction:.4f}"), ("L*", f"{s['l_star_m']:.4f} m"),
                     ("upstream throat radius", f"{c.r1_over_rt:.3f} throat radii (fitted)"), ("thrust, sea level", f"{s['thrust_sl']:.0f} N"),
                     ("divergence efficiency", f"{s['lambda_div']:.4f}" if "lambda_div" in s else "NOT CHECKED")):
            print(f"  {k:<24} {v}")
        _flags(res.flags)
        if a.save:
            import yaml
            Path(a.save).parent.mkdir(parents=True, exist_ok=True)
            Path(a.save).write_text(yaml.safe_dump(new.model_dump(mode="json"), sort_keys=False), encoding="utf-8")
            print(f"\nsaved {a.save}")
    elif a.cmd == "exhaust":
        from bsep_sim.nozzle import exhaust
        plate = None
        if a.plate:
            v = [float(x) for x in a.plate.split(",")]
            if len(v) != 5:
                raise ValueError("--plate needs five numbers: thickness mm, conductivity, density, specific heat, highest temperature K")
            plate = dict(thickness=v[0] / 1e3, k=v[1], rho=v[2], cp=v[3], T_limit=v[4])
        r = exhaust.analyse(cfg, distance=a.distance, angle_deg=a.angle, shape=a.shape, plate=plate, target=a.target)
        f, h = r["force"], r["heat"]
        rows = [("distance", f"{r['x_over_d']:.1f} exit diameters, " + ("inside the core" if r["in_core"] else "past the core")), ("force along the jet", f"{f['along']:.0f} N"),
                ("force across the jet", f"{f['side']:.0f} N"), ("pressure on the plate", f"{r['p_peak'] / 1e5:.2f} bar(abs)")]
        if h:
            rows += [("film coefficient", f"{h['h_low']:.0f} to {h['h_max']:.0f} W/(m2 K)"), ("gas temperature at the wall", f"{h['T_recovery']:.0f} K"),
                     ("heat flux, wall at 300 K", f"{h['q_low'] / 1e6:.1f} to {h['q_max'] / 1e6:.1f} MW/m2")]
            if h["times"]:
                rows.append(("time to the highest temperature", " to ".join("never" if t is None else f"{t:.1f} s" for t in h["times"])))
        else:
            rows.append(("heat transfer", "NOT CHECKED"))
        if "radiation" in r:
            q = r["radiation"]
            rows += [(f"radiation, {n}", f"{q['low'][k] / 1e3:.2f} to {q['high'][k] / 1e3:.2f} kW/m2") for n, k in (("beside the plume", "beside"), ("in the exit plane", "base"))]
        for n, v in rows:
            print(f"  {n:<34} {v}")
        for n in r["notes"]:
            print("  " + n)
        print("  UNVALIDATED for small engines: no measured deflector or plume is held")
    elif a.cmd == "sideload":
        from bsep_sim.nozzle import sideload
        res = _analyze(cfg, run_regen=False)
        r = sideload.start_ramp(res.contour, cfg.operating.pc, a.p_amb * 1e5 if a.p_amb else cfg.operating.p_amb, res.perf.gamma_chamber)
        print(f"  {'Pc, bar':>9}{'screen, N':>12}{'ceiling, N':>12}")
        for x in r["rows"][:: max(1, len(r["rows"]) // 14)]:
            print(f"  {x['pc'] / 1e5:9.1f}{'-' if x['screen'] is None else format(x['screen'], '.0f'):>12}{x['ceiling']:12.0f}")
        print(f"flows full from {r['full_flow_pc'] / 1e5:.1f} bar" if r["full_flow_pc"] else "full-flow pressure: NOT CHECKED, above the range of the criterion")
        print(f"largest ceiling within the range {r['ceiling_peak']['ceiling']:.0f} N at {r['ceiling_peak']['pc'] / 1e5:.1f} bar. It still rises towards lower pressures: below {r['from_pc'] / 1e5:.1f} bar NOT CHECKED. Size mounts and gimbals below this only with a measured load")
        print("UNVALIDATED: the ceiling lies above every held reading of three small nozzles. " + sideload.SCREEN_NOTE[0].upper() + sideload.SCREEN_NOTE[1:])
    elif a.cmd == "print-limits":
        from bsep_sim.engine import print_limits as pl
        if a.save and not a.fit:
            raise ValueError("-o saves the design of --fit, so it needs --fit")
        if a.profile:
            cfg = cfg.model_copy(update=dict(limits_profile=a.profile))
        r = pl.fit(cfg) if a.fit else dict(before=pl.check(cfg))
        c = r.get("after") or r["before"]
        for i, x in enumerate(c["rows"]):
            now = r["before"]["rows"][i]
            print(f"  {x['label']:<36} " + (f"{now['value']:8.3f} to " if a.fit and x["value"] != now["value"] else " " * 12) + ("       -" if x["value"] is None else f"{x['value']:8.3f}")
                  + f" {x['unit']:<3}  at least {x['limit']:g}   " + ("NOT CHECKED" if x["ok"] is None else "met" if x["ok"] else "NOT MET"))
        for x in r.get("changes", []):
            print("  changed " + pl.say(x))
        if r.get("note"):
            print("  " + r["note"])
        if c["open"]:
            print(f"  NOT CHECKED, the design holds no limit: {', '.join(c['open'])}")
        if a.save:
            import yaml
            Path(a.save).parent.mkdir(parents=True, exist_ok=True)
            Path(a.save).write_text(yaml.safe_dump(r["config"].model_dump(mode="json"), sort_keys=False), encoding="utf-8")
            print(f"saved {a.save}. Run bsep run on it: the wall temperature and the pressures are those of new channels")
        return EXIT_FAILED if any(x["ok"] is False for x in c["rows"]) else 0
    elif a.cmd == "size":
        from bsep_sim.engine import size_limits as sl
        lim = {k: {side: v / 1e3} for k, side, v in (("throat_diameter", "min", a.min_throat), ("exit_diameter", "max", a.max_exit), ("length", "max", a.max_length)) if v is not None}
        r = sl.fit(cfg, lim)
        if not r["rows"]:
            raise ValueError("no size limit: give --min-throat, --max-exit or --max-length, or put them in the limits block of the design")
        for x in r["rows"]:
            print(f"  {x['label']:<24} {x['value'] * 1e3:9.2f} mm   {'at least' if x['side'] == 'min' else 'at most '} {x['limit'] * 1e3:9.2f} mm   {'fits' if x['ok'] else 'DOES NOT FIT'}")
        for t in sl.advice(r):
            print("  " + t)
        return verdict_code([x["label"] for x in r["rows"] if not x["ok"]], [], a.strict)
    elif a.cmd == "export":
        from bsep_sim.engine.analysis import _where, build_channels
        from bsep_sim.geometry import export
        res = _analyze(cfg, run_regen=a.displacement)
        out = Path(a.out or f"runs/{cfg.name}_export")
        out.mkdir(parents=True, exist_ok=True)
        for f in (*out.glob("channels_c[0-9].csv"), *(out / f"{n}.stl" for n in ("gas", "liner", "channels"))):          # of an earlier export
            f.unlink(missing_ok=True)
        if a.displacement:
            from bsep_sim.nozzle.losses import displaced_contour
            if getattr(res, "boundary_layer", None) is None:
                raise ValueError("--displacement needs a losses block with boundary_layer on, and a nozzle that flows full")
            s = res.summary
            print(f"boundary layer: displacement {s['bl_delta_star_throat_mm']:.3f} mm at the throat, {s['bl_delta_star_exit_mm']:.3f} mm at the exit. Without the "
                  f"allowance the area ratio {cfg.chamber.eps:.3f} works as {s['eps_effective']:.3f}")
            res.contour = displaced_contour(res.contour, res.boundary_layer)
        export.write_csv(out / "contour.csv", export.contour_rows(res.contour))
        chs = [build_channels(k, res.contour) for k in (cfg.cooling or [])]
        export.write_dxf(out / "contour.dxf", res.contour, chs[0] if chs else None, mirror=not a.no_mirror)
        for i, (k, ch) in enumerate(zip(cfg.cooling or [], chs)):
            export.write_csv(out / f"channels_c{i}.csv", export.channel_rows(
                res.contour, ch, *sorted((_where(k.x_from, res.contour), _where(k.x_to, res.contour)))))
        stl = []
        if not a.no_stl:
            from bsep_sim.cad.surfaces import export_stl
            stl = export_stl(cfg, out)
        print(f"written to {out}: contour.csv, contour.dxf" + "".join(f", channels_c{i}.csv" for i in range(len(chs))) + "".join(f", {r['file']}" for r in stl))
        for r in stl:
            print(f"  {r['file']:<13} {r['volume_mm3'] / 1000:9.2f} cm3  {r['what']}")
    elif a.cmd == "sweep":
        if a.kind != "grid":
            return _sweep_kind(a, cfg)
        from bsep_sim.engine.analysis import performance_sweep
        rows = performance_sweep(cfg, of=_vals(a.of), pc=[p * 1e5 for p in _vals(a.pc)] if a.pc else None, eps=_vals(a.eps))
        _table(rows, ["pc_bar", "of", "eps", "tc_K", "cstar_ideal", "isp_vac_ideal", "isp_amb_ideal"])
        out = Path(a.out or f"runs/{cfg.name}_sweep.csv")
        out.parent.mkdir(parents=True, exist_ok=True)
        _write_csv(out, rows)
        print(f"\nwritten to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
