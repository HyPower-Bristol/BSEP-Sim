#!/usr/bin/env python3
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The written report, its verification table, its figures and the design comparison against answers from elsewhere
(docs/models/design-report.md#independent-checks), on the demo engine.

    python tools/validate_report.py            about 1 minute, writes data/validation/report_checks.csv

The files are read back with the csv, json, html and re modules and compared with hand arithmetic on CEA values, with the raw data files and with
each other. Tolerances are fixed here, before the comparison. A comparison outside its tolerance is written as FAIL."""
from __future__ import annotations

import csv
import html
import json
import math
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data/validation/report_checks.csv"
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
ROWS = []


def add(feature, check, reference, result, tol, how, unit=""):
    """Numbers: relative tolerance (0 = the same). Anything else must be equal."""
    if isinstance(reference, (int, float)) and isinstance(result, (int, float)):
        ok = abs(result - reference) <= tol * abs(reference) + 1e-12
        a, b = f"{reference:.8g}", f"{result:.8g}"
    else:
        ok, a, b = reference == result, str(reference), str(result)
    ROWS.append(dict(feature=feature, check=check, unit=unit, reference=a[:160], result=b[:160], tolerance=f"{tol:g} relative" if tol else "equal", status="PASS" if ok else "FAIL", reference_from=how))


def md_tables(text):
    """{first cells of the head: rows} of a Markdown file."""
    out, head = {}, None
    for line in text.splitlines():
        if not line.startswith("|"):
            head = None
            continue
        c = [re.sub(r"^\*\*(.*)\*\*$", r"\1", x.strip()).replace("\\|", "|") for x in re.split(r"(?<!\\)\|", line)[1:-1]]
        if head is None:
            head = tuple(c)
            out.setdefault(head, [])
        elif not set("".join(c)) <= set("-:"):
            out[head].append(c)
    return out


def html_cells(text):
    body = re.sub(r"<svg.*?</svg>", "", text, flags=re.S)
    return [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", body, flags=re.S)]


def rows_of(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(x for x in f if not x.startswith("#")))


def cea_by_hand():
    """Thrust, flow and throat of the demo engine from CEA values and the design file alone."""
    import yaml
    from bsep_sim.thermochem import cea
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    o = EngineConfig.model_validate(d).operating
    p = cea.performance(o.pc, o.of, 6.0, o.ipa_dfh_source, p_amb_pa=o.p_amb, fuel_T=o.fuel_T, **o.prop)
    isp = 0.93 * p.isp_amb
    mdot = 3000.0 / (9.80665 * isp)
    at = mdot * 0.93 * p.cstar / o.pc
    return dict(isp=isp, mdot=mdot, mf=mdot / 2.2, mo=mdot * 1.2 / 2.2, cstar=0.93 * p.cstar, tc=p.tc, rt=math.sqrt(at / math.pi), at=at)


# --- V01 ----------------------------------------------------------------------------------------------------------------------------------------------------------------------
def report(out):
    h, text = cea_by_hand(), (out / "report.md").read_text(encoding="utf-8")
    kv = {r[0]: r[1] for head, rows in md_tables(text).items() if head == ("quantity", "value", "unit") for r in rows}
    shown = lambda k: float(kv[k])
    how = "hand arithmetic on CEA values, four figures shown"
    for name, ref in (("Isp, sea level, ideal (CEA 1-D x c* efficiency)", h["isp"]), ("total mass flow", h["mdot"]), ("fuel flow", h["mf"]), ("oxidiser flow", h["mo"]), ("c* delivered", h["cstar"]),
                      ("Tc ideal", h["tc"]), ("throat radius", 1e3 * h["rt"])):
        add("V01", f"report, {name}", ref, shown(name), 5e-4, how)
    c = [(float(r["x_m"]), float(r["r_m"])) for r in rows_of(out / "data/contour.csv")]
    vol = sum(math.pi / 3 * (b[0] - a[0]) * (a[1] ** 2 + a[1] * b[1] + b[1] ** 2) for a, b in zip(c, c[1:]) if b[0] <= 0)
    add("V01", "L* from contour.csv", 1.1, vol / h["at"], 2e-3, "cones between the points of the file, over the throat area", "m")
    st = rows_of(out / "data/stations.csv")
    peak = max(float(r["T_wg"]) for r in st)
    checks = {r[0]: r for r in md_tables(text)[("check", "result", "criterion", "status", "section")]}
    add("V01", "peak hot wall of the checks table", peak, float(re.search(r"T_wg max (\d+)", checks["Hot-wall temperature"][1]).group(1)), 5e-4, "largest value in stations.csv", "K")
    feed = float(re.search(r"margin ([\d.]+) bar", checks["Fuel feed pressure"][1]).group(1))
    p = [float(r["p"]) for r in st]
    add("V01", "fuel margin of the checks table", (72e5 - 1.5e5 - max(p)) / 1e5, feed, 5e-3, "delivery less line loss less the highest pressure in stations.csv", "bar")
    md, ht = [x for rows in md_tables(text).values() for r in rows for x in r], html_cells((out / "report.html").read_text(encoding="utf-8"))
    order = lambda v: sorted(re.sub(r"\s+", " ", x) for x in v)
    add("V01", "table cells that differ between HTML and Markdown", 0, sum(a != b for a, b in zip(order(md), order(ht))) + abs(len(md) - len(ht)), 0, f"{len(ht)} cells read from both files")
    figs = re.findall(r"!\[[^\]]*\]\(figures/([^)]+)\)", text)
    add("V01", "figures named in the report without a file", 0, sum(not (out / "figures" / f).is_file() for f in figs), 0, f"{len(figs)} links")
    summary = json.loads((out / "data/summary.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, "-m", "bsep_sim.cli", "run", str(out / "config.yaml"), "-o", tmp], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        again = json.loads((Path(tmp) / "summary.json").read_text(encoding="utf-8")) if r.returncode in (0, 3) else {}
    same = [k for k in summary if again.get(k) == summary[k] or (summary[k] != summary[k] and again.get(k, 0) != again.get(k, 0))]
    add("V01", "summary values that change when config.yaml of the report is run again", 0, len(summary) - len(same), 0, f"{len(summary)} values, a new process")


# --- V04 ----------------------------------------------------------------------------------------------------------------------------------------------------------------------
def verification(out):
    t = md_tables((out / "report.md").read_text(encoding="utf-8"))
    head = next(h for h in t if h[:2] == ("id", "title"))
    rows = {r[0]: dict(zip(head, r)) for r in t[head]}
    r = subprocess.run([sys.executable, "-m", "bsep_sim.cli", "verify"], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    printed = dict(re.match(r"(\w+)\s+([A-Z][A-Z-]+)\s", x).groups() for x in r.stdout.splitlines() if re.match(r"(\w+)\s+([A-Z][A-Z-]+)\s\s", x))
    src = (ROOT / "bsep_sim/validation/registry.py").read_text(encoding="utf-8")
    ids = re.findall(r'^    Check\("(\w+)"', src, flags=re.M)
    add("V04", "checks of the registry", len(ids), len(rows), 0, "entries counted in the source file")
    add("V04", "rows whose status differs from bsep verify", 0, sum(printed.get(k) != v["status"] for k, v in rows.items()), 0, "output of the command in a new process")
    add("V04", "rows without a wiki page", 0, sum(not (ROOT / v.get("page", "-")).is_file() for v in rows.values()), 0, "the page is a file under docs/")
    num = lambda k, pat: float(re.search(pat, rows[k]["headline"].replace("−", "-")).group(1))
    raw = ROOT / "data/verification"
    dev = [float(x["dev_base"]) for x in rows_of(ROOT / "data/validation/bartz_aerojet_ethanol_residuals.csv") if x["dev_base"] not in ("", "nan")]
    add("V04", "aerojet_bartz, median", round(statistics.median(dev), 3), num("aerojet_bartz", r"median ([+-][\d.]+)"), 0, "median of the raw column")
    w = rows_of(raw / "wall_cell_bsep_vs_matlab.csv")
    dT = next(k for k in w[0] if k.lower().startswith("dt"))
    add("V04", "wall_fe_matlab, largest temperature difference", round(max(abs(float(x[dT])) for x in w), 2), num("wall_fe_matlab", r"max \|dT\| ([\d.]+)"), 0, f"largest of the raw column {dT}", "K")
    a = rows_of(raw / "wall_cell_bsep_vs_abaqus.csv")
    dA = next(k for k in a[0] if k.lower().startswith("dt"))
    add("V04", "abaqus, largest temperature difference", round(max(abs(float(x[dA])) for x in a if x[dA]), 2), num("abaqus", r"max \|dT\| ([\d.]+)"), 0, f"largest of the raw column {dA}", "K")
    b = rows_of(ROOT / "data/validation/injector_cstar_e4.csv")
    res = [float(x["resid_points"]) for x in b if x["scored"] == "True"]
    add("V04", "injector_cstar, largest residual", round(max(res), 1), float(re.search(r"residual \+[\d.]+ to \+([\d.]+)", rows["injector_cstar"]["headline"]).group(1)), 0, "largest scored row of the raw column", "points")
    gone = [k for k, x in rows.items() if x["headline"].startswith("files absent")]
    add("V04", "entries with absent files that are not PENDING", 0, sum(rows[k]["status"] != "PENDING" for k in gone), 0, f"{len(gone)} entries")


# --- V05 ----------------------------------------------------------------------------------------------------------------------------------------------------------------------
def diff(tmp):
    import yaml
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d["name"] = "demo_changed"
    d["operating"]["of"] = 1.3
    d["cooling"][0]["width"]["throat"] = 1.5e-3
    d["feed"]["mdot_fuel_max"] = 0.9
    del d["deposit"]
    d["operating"]["frozen"] = False                       # the default, written out: no change
    made = {"operating.of": ("1.2", "1.3"), "cooling.0.width.throat": ("0.0014", "0.0015"), "feed.mdot_fuel_max": ("not set", "0.9"), "deposit.thickness": ("2.5e-05", "not set"), "deposit.conductivity": ("0.62", "not set")}
    other = Path(tmp) / "b.yaml"
    other.write_text(yaml.safe_dump(d), encoding="utf-8")
    run = lambda a, b, o: subprocess.run([sys.executable, "-m", "bsep_sim.cli", "diff", str(a), str(b), "-o", str(o)], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    r = run(DEMO, other, Path(tmp) / "d")
    text = (Path(tmp) / "d/design_diff.md").read_text(encoding="utf-8")
    t = md_tables(text)
    allrows = [x for h, rows in t.items() if h == ("input", "A", "B", "state") for x in rows]
    marked = {x[0]: tuple(x[1:3]) for x in allrows if x[3] == "CHANGED"}
    fine = lambda v: v if v == "not set" else f"{float(v):g}"
    add("V05", "exit code of bsep diff", 0, r.returncode, 0, "command line")
    add("V05", "inputs marked as changed", str(sorted((k, *v) for k, v in made.items())), str(sorted((k, *map(fine, v)) for k, v in marked.items())), 0, "the five changes made to the file")
    page = (Path(tmp) / "d/design_diff.html").read_text(encoding="utf-8")
    add("V05", "changed inputs with the mark in the HTML", 2 * len(made), page.count('<span class="st warn">CHANGED</span>'), 0, "each one in the first and in the full table")
    res = {x[0]: x for x in t[("quantity", "unit", "A", "B", "difference")]}
    for k, name in (("T_wg_max", "Peak hot wall"), ("mdot", "Total flow")):
        with tempfile.TemporaryDirectory() as q:
            subprocess.run([sys.executable, "-m", "bsep_sim.cli", "run", str(other), "-o", q], capture_output=True, cwd=ROOT)
            add("V05", f"{name} of the changed design", json.loads((Path(q) / "summary.json").read_text(encoding="utf-8"))[k], float(res[name][3]), 5e-4, "bsep run of that file alone, four figures shown")
    run(DEMO, DEMO, Path(tmp) / "same")
    same = (Path(tmp) / "same/design_diff.md").read_text(encoding="utf-8")
    add("V05", "inputs marked when a design is compared with itself", 0, same.count("CHANGED"), 0, "the same file twice")


# --- V06 ----------------------------------------------------------------------------------------------------------------------------------------------------------------------
def figures(out):
    figs = sorted(p.stem for p in (out / "figures").glob("*.svg"))
    plots = [f for f in figs if "matplotlib" in (out / f"figures/{f}.svg").read_text(encoding="utf-8")]
    add("V06", "plots without a PNG or a CSV", 0, sum(not (out / f"figures/{f}.{x}").is_file() for f in plots for x in ("png", "csv")), 0, f"{len(plots)} plots in the folder")
    st = sorted(rows_of(out / "data/stations.csv"), key=lambda r: float(r["x"]))
    c = [r for r in rows_of(out / "figures/wall_temperatures.csv") if r["line"].startswith("T_wg")]
    x = "x from throat (mm)"
    c.sort(key=lambda r: float(r[x]))
    add("V06", "largest difference of the hot-wall line in the figure's CSV", 0.0, max(max(abs(float(a["y"]) - float(b["T_wg"])), abs(float(a[x]) - 1e3 * float(b["x"]))) for a, b in zip(c, st)) + abs(len(c) - len(st)), 0,
        "stations.csv of the same report", "K and mm")
    svg = (out / "figures/wall_temperatures.svg").read_text(encoding="utf-8")
    want = [(1e3 * float(r["x"]), float(r["T_wg"])) for r in st]
    worst = 1e9
    for d in re.findall(r'<path d="(M [^"]+?)"[^>]*style="fill: none; stroke: #', svg):
        pts = sorted((float(a), float(b)) for a, b in re.findall(r"[ML] ([-\d.]+) ([-\d.]+)", d))
        if len(pts) != len(want):
            continue
        (x0, _), (x1, _) = pts[0], pts[-1]
        kx = (x1 - x0) / (want[-1][0] - want[0][0])
        hot, cold = max(range(len(want)), key=lambda i: want[i][1]), min(range(len(want)), key=lambda i: want[i][1])
        ky = (pts[hot][1] - pts[cold][1]) / (want[hot][1] - want[cold][1])
        worst = min(worst, max(max(abs(x0 + kx * (w[0] - want[0][0]) - p[0]), abs(pts[cold][1] + ky * (w[1] - want[cold][1]) - p[1])) for p, w in zip(pts, want)))
    ROWS.append(dict(feature="V06", check="the hot-wall line drawn in the SVG, largest distance from the data", unit="points of 1/72 inch", reference="0", result=f"{worst:.3g}", tolerance="0.01", status="PASS" if worst <= 0.01 else "FAIL",
                     reference_from="stations.csv scaled to the two ends of the line"))
    from PIL import Image
    im = Image.open(out / "figures/wall_temperatures.png").convert("RGB")
    size = [float(v) for v in re.search(r'<svg[^>]*width="([\d.]+)pt" height="([\d.]+)pt"', svg).groups()] if 'pt"' in svg else [0, 0]
    add("V06", "width of the PNG at 300 dpi", size[0] / 72 * 300, im.width, 5e-3, "width of the SVG", "pixels")
    red = sum(1 for p in zip(*[iter(im.tobytes())] * 3) if abs(p[0] - 0xb3) < 12 and abs(p[1] - 0x26) < 12 and abs(p[2] - 0x1e) < 12)
    ROWS.append(dict(feature="V06", check="pixels of the hot-wall colour in the PNG", unit="", reference="2000", result=str(red), tolerance="at least", status="PASS" if red >= 2000 else "FAIL", reference_from="a line across the picture"))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "r"
        r = subprocess.run([sys.executable, "-m", "bsep_sim.cli", "report", str(DEMO), "--quick", "-o", str(out)], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
        if r.returncode not in (0, 3):
            raise SystemExit(f"bsep report stopped with code {r.returncode}: {r.stderr[-400:]}")
        report(out)
        verification(out)
        diff(tmp)
        figures(out)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        f.write("# Report, verification table, design comparison and figures of the demo engine against independent answers. Written by tools/validate_report.py.\n")
        w = csv.DictWriter(f, ROWS[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(ROWS)
    for x in ROWS:
        print(f"{x['status']:5s}{x['feature']} {x['check']}: {x['result']} against {x['reference']} {x['unit']} ({x['tolerance']}), {x['reference_from']}")
    bad = sum(x["status"] == "FAIL" for x in ROWS)
    print(f"{len(ROWS)} rows, {bad} failed. Written to {OUT.relative_to(ROOT)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
