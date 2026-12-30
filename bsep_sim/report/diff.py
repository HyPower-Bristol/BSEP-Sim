# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Two designs side by side: every input that differs, and the main results (V05, docs/models/design-report.md#design-diff).

The inputs are compared after both files are read as configs, so a default that one file leaves out is compared as the number it is."""
from __future__ import annotations

from pathlib import Path

NOT_SET = "not set"
# summary key, label, unit, factor
RESULTS = (("thrust_sl", "Thrust at sea level, ideal", "N", 1.0), ("isp_sl", "Isp at sea level, ideal", "s", 1.0), ("isp_sl_delivered", "Isp at sea level, delivered", "s", 1.0), ("mdot", "Total flow", "kg/s", 1.0),
           ("d_t_mm", "Throat diameter", "mm", 1.0), ("length_mm", "Injector face to exit", "mm", 1.0), ("pe_over_psep", "Exit pressure over separation pressure", "-", 1.0), ("T_wg_max", "Peak hot wall", "K", 1.0),
           ("T_wc_max", "Peak coolant-side wall", "K", 1.0), ("q_max", "Peak heat flux", "MW/m2", 1e-6), ("Q_jacket", "Heat into the coolant", "kW", 1e-3), ("fuel_p_margin", "Fuel pressure to spare", "bar", 1e-5),
           ("ox_p_margin", "Oxidiser pressure to spare", "bar", 1e-5), ("min_sf_yield", "Lowest yield safety factor", "-", 1.0))


def flat(d, path=""):
    """{dotted path: value} of a config dict. An empty block and None are not set."""
    if isinstance(d, dict):
        out = {}
        for k, v in d.items():
            out.update(flat(v, f"{path}.{k}" if path else str(k)))
        return out
    if isinstance(d, (list, tuple)):
        out = {}
        for i, v in enumerate(d):
            out.update(flat(v, f"{path}.{i}"))
        return out
    return {} if d is None else {path: d}


def inputs(a, b):
    """[dict(path, a, b, changed)] of every input of two EngineConfigs, in the order of the first. The name and the file version are left out."""
    x, y = flat(a.model_dump(mode="json")), flat(b.model_dump(mode="json"))
    skip = ("name", "schema_version")
    return [dict(path=p, a=x.get(p, NOT_SET), b=y.get(p, NOT_SET), changed=p not in x or p not in y or x[p] != y[p]) for p in [*x, *(p for p in y if p not in x)] if p not in skip]


def changed(a, b):
    return [{k: r[k] for k in ("path", "a", "b")} for r in inputs(a, b) if r["changed"]]


def results(ra, rb):
    """[(label, unit, a, b, b - a)] of two EngineResults, None where a design does not give the number."""
    out = []
    for k, label, unit, f in RESULTS:
        v = [None if k not in r.summary or r.summary[k] != r.summary[k] else r.summary[k] * f for r in (ra, rb)]
        if v != [None, None]:
            out.append((label, unit, *v, None if None in v else v[1] - v[0]))
    return out


def open_checks(r):
    """The rows of the safety case of one EngineResult that failed, are not checked, need a decision or rest on an assumption, in this order (safety_case.py).
    The transient, the residual band, the injector and the registry are not run for a comparison, and their rows say so."""
    from bsep_sim.report import safety_case as sc
    from bsep_sim.report.collect import ReportData
    rows = sc.from_report(ReportData(r.config, r)).rows
    return [x for x in rows if x["state"] in (sc.FAILED, sc.OPEN, sc.REVIEW, sc.ASSUMED)]


def headline(name, rows):
    from collections import Counter

    from bsep_sim.report import safety_case as sc
    c = Counter(x["state"] for x in rows)
    return f"{name}: {c[sc.FAILED]} failed, {c[sc.OPEN]} not checked, {c[sc.REVIEW]} need a decision, {c[sc.ASSUMED]} rest on an assumption"


def layout(a, b, ra, rb):
    from bsep_sim.report.document import Doc, num
    doc, rows = Doc(), inputs(a, b)
    n = sum(r["changed"] for r in rows)
    doc.p(f"A is {a.name}. B is {b.name}. {n} of {len(rows)} inputs differ." if n else f"A is {a.name}. B is {b.name}. Every one of the {len(rows)} inputs is the same.")
    doc.h("Checks that failed, are open or need a decision", "checks")
    for side, cfg, r in (("A", a, ra), ("B", b, rb)):
        rows_ = open_checks(r)
        doc.h3(headline(f"{side}, {cfg.name}", rows_))
        if rows_:
            doc.table(["check", "result", "limit, or why it is open", "state"], [[x["check"], x["result"], x["criterion"], x["state"]] for x in rows_], status_col=3)
    doc.h("Inputs that differ", "changed")
    if n:
        doc.table(["input", "A", "B", "state"], [[r["path"], num(r["a"], 7), num(r["b"], 7), "CHANGED"] for r in rows if r["changed"]], status_col=3)
    else:
        doc.p("None.")
    doc.h("Results", "results")
    doc.p("Both designs analysed with the code of this version. The difference is B less A.")
    doc.table(["quantity", "unit", "A", "B", "difference"], [[label, u, num(x), num(y), num(z)] for label, u, x, y, z in results(ra, rb)], num_cols=[2, 3, 4])
    doc.h("All inputs", "all")
    doc.table(["input", "A", "B", "state"], [[r["path"], num(r["a"], 7), num(r["b"], 7), "CHANGED" if r["changed"] else "same"] for r in rows], status_col=3, cls="small")
    return doc


def write(a, b, ra, rb, out_dir, paths=("", "")) -> dict:
    """design_diff.html and .md in out_dir. Returns {kind: path}."""
    from types import SimpleNamespace
    from bsep_sim.report import document as dc
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    doc = layout(a, b, ra, rb)
    d = SimpleNamespace(cfg=a.model_copy(update=dict(name=f"{a.name} and {b.name}")), res=ra, config_path=" and ".join(Path(p).name for p in map(str, paths) if p) or None)
    got = dict(html=out / "design_diff.html", md=out / "design_diff.md")
    meta = "Two designs side by side"
    got["html"].write_text(dc.to_html(doc, d, "design comparison", "Results are UNVALIDATED for both engines.", meta), encoding="utf-8")
    got["md"].write_text(dc.to_markdown(doc, d, "design comparison", meta), encoding="utf-8")
    return got
