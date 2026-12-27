# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verification / validation registry: one entry per cross-check, status read from the data files and test files.

Statuses: VERIFIED (solves its equations right: analytic / test-locked), VALIDATED-WITH-RESIDUAL (compared with measurement,
residual reported as the data give it), CROSS-CHECKED (compared with an independent code, the difference is stated and below its limit), PENDING (files
absent, or no numbers in them), BLOCKED, FAILED (a number is above its limit in LIMITS, a stated residual does not follow from its own row, the check
stopped on its data, a prediction does no better than a fixed assumed value, or a compared quantity is outside the limit written before the comparison.
The headline names it: that quantity is not for design use).
No uncertainty is set here. Headlines are statistics of residual columns already in the files. The two test-locked entries run a short case.
`python -m bsep_sim.validation.registry [--csv PATH] [--md PATH]`.
"""
from __future__ import annotations

import argparse
import functools
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

import numpy as np
import pandas as pd

from bsep_sim.validation.cells import csv_cell, markdown_cell, one_line
from bsep_sim.textio import private_data

ROOT = Path(__file__).resolve().parents[2]
STATUSES = ("VERIFIED", "VALIDATED-WITH-RESIDUAL", "CROSS-CHECKED", "PENDING", "BLOCKED", "FAILED")
KINDS = ("verification", "validation", "cross-code")
CFD_DIR = "data/verification/nozzle_cfd"
P_BANDS = (("<75", 0.0, 75.0), ("75-150", 75.0, 150.0), (">150", 150.0, np.inf))


def read_csv(path):
    """CSV with leading '#' comment lines skipped (a '#' inside a field is kept)."""
    path = Path(path)
    with path.open(encoding="utf-8") as f:
        n = 0
        for line in f:
            if not line.startswith("#"):
                break
            n += 1
    return pd.read_csv(path, skiprows=n)


def _missing(root, files):
    return [f for f in files if not (Path(root) / f).exists()]


def _need(root, files):
    miss = _missing(root, files)
    return None if not miss else ("PENDING", "files absent: " + ", ".join(miss), {"missing": miss})


def _col(df, name, path):
    if name not in df.columns:
        raise ValueError(f"{path}: column {name!r} not found (has {list(df.columns)})")
    return df[name]


# Largest value each check may reach and keep its status. docs/verification/registry.md says for each one how it was set: from the result held on
# 2026-12-22 rounded up, or by a reason given there. They catch a result that has changed. They are no accuracy requirement for a design.
LIMITS = dict(cell_dT_K=1.0, cell_dMises_pct=1.0, slab_K=0.5, mesh_K=1.0, plate_pct=0.5, thermochem_pct=0.1, rpa_bartz_pct=40.0, steady_dT_K=15.0,
              flow_split_pct=2.0, sector_dT_K=5.0, sector_dMises_pct=20.0, sector_mesh_pct=2.0, factor=5.0, cd_pct=70.0, angle_deg=40.0,
              series_pct=0.5, closure_pct=0.01, uniform=1e-4, symmetry=1e-6,
              gas_cfd_pct=40.0, barrel_pct=20.0, tap_rms=0.01, euler_pct=5.0, gas_wall_pct=30.0, gas_wall_rans_pct=40.0,
              sector_wall_K=35.0, sector_heat_pct=1.0, sector_dp_pct=10.0, sector_floor_K=55.0,
              second_cstar_pct=0.5, second_T_pct=1.0)
UNITS = dict(K="K", pct="%", deg="deg")


def _blanks(d, file, cols, may=None):
    """'' when every row of `d` holds a number in every one of `cols`, else how many do not. may(row): rows that are blank for a stated reason."""
    cols = [c for c in cols if c in d.columns]
    bad = d[~np.isfinite(d[cols].apply(_numbers).astype(float)).all(axis=1)]
    n = len(bad) if may is None else sum(not may(r) for _, r in bad.iterrows())
    return f"{n} of {len(d)} rows of {Path(file).name} lack a number" if n else ""


def judge(status, head, details, values, wrong=(), blanks=()):
    """(status, headline, details) of a check whose numbers may not support `status`. values: {name in LIMITS: number}. A number that is
    missing makes the check PENDING, and so does a row without its numbers (`blanks`), which max() and median() would leave out. One above its limit, or a stated residual that does not follow from its own row (`wrong`), makes it FAILED."""
    lost = [k for k, v in values.items() if v is None or not math.isfinite(v)]
    gaps = [b for b in blanks if b]
    if gaps:
        return "PENDING", "; ".join(gaps), dict(details, blank_rows=gaps)
    if lost:
        return "PENDING", "no number for " + ", ".join(k.replace("_", " ") for k in lost) + " in the files", dict(details, no_number=lost)
    over = [f"{k.rsplit('_', 1)[0].replace('_', ' ')} {v:.4g} is above {LIMITS[k]:g} {UNITS.get(k.rsplit('_', 1)[-1], '')}".rstrip()
            for k, v in values.items() if abs(v) > LIMITS[k]]
    bad = over + [w for w in wrong if w]
    return ("FAILED" if bad else status), head + (". FAILED: " + "; ".join(bad) if bad else ""), dict(details, limits={k: LIMITS[k] for k in values})


def _numbers(col):
    return pd.to_numeric(col, errors="coerce")


def _follows(d, name, needs, fn, tol):
    """'' when column `name` equals fn(d) to `tol` in every row that holds both, else what is wrong. '' too when the file lacks the raw columns."""
    if not set(needs) <= set(d.columns):
        return ""
    raw = {c: _numbers(d[c]) for c in needs}
    n = int(((_numbers(d[name]) - fn(raw)).abs() > tol).sum())
    return f"{name} does not follow from {' and '.join(needs)} in {n} of {len(d)} rows" if n else ""


def _blank_file(root, sources):
    """Name of the first CSV source that is present and holds no number, else None."""
    for s in sources:
        f = Path(root) / s
        f = f / "comparison.csv" if f.is_dir() else f
        if f.suffix == ".csv" and f.is_file():
            try:
                d = read_csv(f)
            except pd.errors.EmptyDataError:
                return f.name
            if not any(np.isfinite(_numbers(d[c]).astype(float)).any() for c in d.columns):
                return f.name
    return None


def _tests(root, rel, names, headline):
    """PENDING unless the named tests are in the test file. They are not run here, so VERIFIED also needs numbers worked out by the caller."""
    miss = _missing(root, [rel])
    if miss:
        return "PENDING", f"files absent: {rel}", {"missing": miss}
    text = (Path(root) / rel).read_text(encoding="utf-8")
    absent = [n for n in names if not re.search(rf"^def {n}\(", text, re.M)]
    if absent:
        return "PENDING", "test(s) absent: " + ", ".join(absent), {"missing_tests": absent}
    return "VERIFIED", headline, {"tests": names, "file": rel}


# --- entries ----------------------------------------------------------------------------------------------------
def wall_fe_vs_matlab(root):
    f = "data/verification/wall_cell_bsep_vs_matlab.csv"
    r = _need(root, [f])
    if r:
        return r
    d = pd.read_csv(Path(root) / f)
    dT = _col(d, "dT_K", f).abs()
    dM = _col(d, "dMises_pct", f).abs()
    per = {s: dict(max_abs_dT_K=float(g.dT_K.abs().max()), max_abs_dMises_pct=float(g.dMises_pct.abs().max()))
           for s, g in d.groupby("station")}
    wrong = [_follows(d, "dT_K", ("T_K_ml", "T_K_bsep"), lambda c: c["T_K_ml"] - c["T_K_bsep"], 1e-3)]
    raw = Path(root) / "data/verification/wall_cell_matlab_pde.csv"
    if raw.is_file() and "T_K_ml" in d:
        m = d.merge(read_csv(raw), on=["station", "point"])
        n = len(d) - int(((m.T_K_ml - _numbers(m.T_K)).abs() < 1e-3).sum())
        wrong.append(f"T_K_ml is not the value of {raw.name} in {n} of {len(d)} rows" if n else "")
    return judge("CROSS-CHECKED", f"max |dT| {dT.max():.2f} K, max |dMises| {dM.max():.2f} % (n={len(d)})",
                 dict(max_abs_dT_K=float(dT.max()), max_abs_dMises_pct=float(dM.max()), n=len(d), per_station=per),
                 dict(cell_dT_K=dT.max(skipna=False), cell_dMises_pct=dM.max(skipna=False)), wrong,
                 [_blanks(d, f, ("T_K_ml", "T_K_bsep", "dT_K", "Mises_MPa", "dMises_pct"))])


def wall_fe_solver(root):
    f = "docs/verification/wall-2d-conduction.md"
    r = _need(root, [f])
    if r:
        return r
    t = (Path(root) / f).read_text(encoding="utf-8")
    slab = re.search(r"FE T_wg ([\d.]+) K against an exact ([\d.]+) K", t)
    mesh = re.search(r"T_wg max ([\d.]+) / ([\d.]+) / ([\d.]+) K at 24 / 48 / 96", t)
    plate = re.search(r"FE hot-face hoop and axial stress (\S+) MPa against the exact \S+ = (\S+) MPa", t)
    if not (slab and mesh and plate):
        raise ValueError(f"{f}: solver-verification numbers not found (slab/mesh/plate)")
    m = [float(x) for x in mesh.groups()]
    det = dict(slab_fe_K=float(slab[1]), slab_exact_K=float(slab[2]), mesh_T_wg_K=m, mesh_96_minus_48_K=m[2] - m[1],
               plate_fe_MPa=plate[1], plate_exact_MPa=plate[2], source=f,
               locking_tests="none: numbers are from tools/verify_wall2d.py and tools/verify_wall_fea.py runs recorded in the doc")
    pl = [float(plate[i].replace("\u2212", "-").replace(",", "")) for i in (1, 2)]
    return judge("VERIFIED", f"slab {slab[1]} vs exact {slab[2]} K. Mesh 24/48/96 {m[0]}/{m[1]}/{m[2]} K. Plate {plate[1]} vs "
                 f"{plate[2]} MPa (doc-cited, no test locks them)", det,
                 dict(slab_K=float(slab[1]) - float(slab[2]), mesh_K=m[2] - m[1], plate_pct=100 * (pl[0] / pl[1] - 1)))


def rpa_crosscheck(root):
    f = "data/verification/tca_rpa_crosscheck.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    d["diff"] = pd.to_numeric(_col(d, "rpa_over_bsep_minus_1_pct", f), errors="coerce")
    thermo = ("Tc_injector", "gamma_chamber", "cstar_ideal", "Isp_vac_ideal", "Isp_SL_ideal", "Cf_vac_ideal")
    t = d[d.quantity.isin(thermo)]
    if len(t) != len(thermo):
        raise ValueError(f"{f}: thermochemistry rows missing: {sorted(set(thermo) - set(t.quantity))}")
    b = d[d.quantity.str.startswith(("h_g_", "q_"))].dropna(subset=["diff"])
    # the file holds the percentage to three digits and the two values to four or more
    wrong = _follows(d, "rpa_over_bsep_minus_1_pct", ("rpa", "bsep"), lambda c: 100 * (c["rpa"] / c["bsep"] - 1), 0.1)
    return judge("CROSS-CHECKED", f"thermochem max |diff| {t['diff'].abs().max():.3f} %. Bartz h and q differ by "
                 f"up to {b['diff'].abs().max():.1f} % (RPA vs BSEP), so only the thermochemistry agrees",
                 dict(thermochem_max_abs_pct=float(t["diff"].abs().max()), thermochem=dict(zip(t.quantity, t["diff"])),
                      bartz_max_abs_pct=float(b["diff"].abs().max()), bartz=dict(zip(b.quantity, b["diff"]))),
                 dict(thermochem_pct=t["diff"].abs().max(skipna=False), rpa_bartz_pct=b["diff"].abs().max()), [wrong],
                 [_blanks(d[d.quantity.isin(thermo) | d.quantity.str.startswith(("h_g_", "q_"))], f, ("rpa", "bsep", "rpa_over_bsep_minus_1_pct"))])


def bartz_jpl(root):
    f = "data/validation/bartz_bmg_TR32-415.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    for c in ("ratio", "region", "p_t_psia"):
        _col(d, c, f)
    raw = d
    d = d.dropna(subset=["ratio"])
    reg = d.groupby("region").ratio.agg(["median", "size"])
    band = pd.Series({n: d[(d.p_t_psia >= lo) & (d.p_t_psia < hi)].ratio.median() for n, lo, hi in P_BANDS})
    nb = {n: int(((d.p_t_psia >= lo) & (d.p_t_psia < hi)).sum()) for n, lo, hi in P_BANDS}
    grid = {rg: {n: float(g[(g.p_t_psia >= lo) & (g.p_t_psia < hi)].ratio.median()) for n, lo, hi in P_BANDS}
            for rg, g in d.groupby("region")}
    head = ("median q_pred/q_meas by region " + ", ".join(f"{k} {v:.2f}" for k, v in reg["median"].items())
            + ". By p_t (psia) " + ", ".join(f"{k} {v:.2f}" for k, v in band.items()) + f" (n={len(d)})")
    return judge("VALIDATED-WITH-RESIDUAL", head,
                 dict(median_by_region=reg["median"].to_dict(), n_by_region=reg["size"].to_dict(),
                      median_by_band=band.to_dict(), n_by_band=nb, median_region_x_band=grid, n=len(d)),
                 dict(factor=_factor(d.ratio.median())), [_follows(d, "ratio", ("q_pred", "q_meas"), lambda c: c["q_pred"] / c["q_meas"], 1e-3)],
                 [_blanks(raw, f, ("q_meas", "q_pred", "ratio"))] if {"q_meas", "q_pred"} <= set(d.columns) else [])


def _factor(r):
    """How many times too high or too low a predicted / measured ratio is."""
    return max(r, 1.0 / r) if r > 0 else float("nan")


def _private(root):
    """The folder holding validation/r2s26_*.csv: under `root` for a copy of the repository, else where BSEP_DATA_PRIVATE says."""
    return private_data() if Path(root) == ROOT else Path(root) / "data"


def r2s26_steady(root):
    files = sorted((_private(root) / "validation").glob("r2s26_*_blind.csv"))
    if not files:
        return "PENDING", "files absent: data/validation/r2s26_*_blind.csv", {"missing": ["r2s26_*_blind.csv"]}
    per, skipped, allr = {}, [], []
    for p in files:
        d = read_csv(p)
        if not {"dT_meas", "dT_pred", "status"} <= set(d.columns):
            skipped.append(p.name)
            continue
        r = (d[d.status == "ok"].dT_pred / d[d.status == "ok"].dT_meas).dropna()
        if len(r):
            per[p.name.removeprefix("r2s26_").removesuffix("_blind.csv")] = dict(min=float(r.min()), max=float(r.max()),
                                                                                  n=int(len(r)))
            allr.append(r)
    if not allr:
        return "PENDING", "no blind file has solved rows with dT_meas", {"skipped": skipped}
    a = pd.concat(allr)
    head = f"dT_pred/dT_meas {a.min():.2f}-{a.max():.2f} over {len(a)} solved rows, " + ", ".join(
        f"{k} {v['min']:.2f}-{v['max']:.2f}" for k, v in per.items())
    return "VALIDATED-WITH-RESIDUAL", head, dict(min=float(a.min()), max=float(a.max()), n=int(len(a)), per_team=per,
                                                  no_dT_meas_column=skipped)


def ipsa_transient(root):
    f = "data/validation/r2s26_ipsa_transient.csv"
    p = _private(root) / "validation/r2s26_ipsa_transient.csv"
    if not p.exists():
        return "PENDING", f"files absent: {f}", {"missing": [f]}
    d = read_csv(p)
    ratio = _col(d, "ratio", f)
    if d.empty:
        return "PENDING", "file present but empty", {}
    by = d.groupby("t0_mode").ratio.agg(["min", "max"])
    head = (f"pred/meas T-rise ratio {ratio.min():.2f}-{ratio.max():.2f} (n={len(d)}); " +
            ", ".join(f"{k} {v['min']:.2f}-{v['max']:.2f}" for k, v in by.iterrows()) +
            f", t90 pred/meas {(d.pred_t90 / d.meas_t90).min():.2f}-{(d.pred_t90 / d.meas_t90).max():.2f}")
    return "VALIDATED-WITH-RESIDUAL", head, dict(ratio_min=float(ratio.min()), ratio_max=float(ratio.max()), n=len(d),
                                                 by_t0_mode={k: dict(v) for k, v in by.to_dict("index").items()})


@functools.lru_cache(maxsize=1)
def transient_numbers():
    """(largest error against the exact series of a slab heated on one face, steady energy balance), both in percent: the transient model
    of this code run on a wall 1 mm thick (Carslaw and Jaeger series, the case of test_flux_step_matches_slab_series)."""
    from bsep_sim.heat import regen
    from bsep_sim.heat import transient as tr
    flat = SimpleNamespace(x_injector=0.0, x_exit=0.05, radius=lambda x: 2.0)
    ch = regen.Channels(n=2000, width=lambda x: 3e-3, height=lambda x: 2e-3, wall=lambda x: 1e-3)
    fluid = lambda T, p: dict(rho=1000.0, h=4000.0 * T, cp=4000.0, mu=1e-3, k=0.6, T=T, boil=False)                     # noqa: E731
    circuit = lambda n, h: tr.TransientCircuit(flat, ch, fluid, lambda ctx: h, lambda T: 20.0, lambda T: 500.0, 8000.0,  # noqa: E731
                                               t_closeout=1e-3, n_stations=3, n_liner=n)
    inputs = lambda m, q: tr.Inputs(mdot=lambda t: m, p_out=lambda t: 1e6, T_in=lambda t: 300.0, gas_q=lambda x, T, t: q)  # noqa: E731
    q, k, L, a = 2e6, 20.0, 1e-3, 20.0 / (8000.0 * 500.0)
    ts, c, n = np.array([0.02, 0.05, 0.1, 0.3]), circuit(24, 1e9), 2 * np.arange(200) + 1
    got = c.run(inputs(1e4, q), (0, 0.3), c.initial(300.0), ts, max_step=1e-3, rtol=1e-8, atol=1e-6).T_wg[:, 1]
    exact = np.array([300.0 + q * L / k * (1 - np.sum(8 / (n * math.pi) ** 2 * np.exp(-(n * math.pi / 2) ** 2 * a * t / L ** 2))) for t in ts])
    c = circuit(6, 2e4)
    r = c.run(inputs(50.0, 1e6), (0, 10.0), c.initial(300.0), np.array([10.0]))
    return float(100 * np.max(np.abs(got / exact - 1))), float(100 * abs(r.Q_coolant[-1] / r.Q_gas[-1] - 1))


def transient_model(root):
    s, h, d = _tests(root, "tests/test_transient.py",
                     ["test_flux_step_matches_slab_series", "test_steady_limit_matches_march", "test_energy_closure_steady"], "")
    if s != "VERIFIED":
        return s, h, d
    series, closure = transient_numbers()
    return judge("VERIFIED", f"run now: {series:.2f} % at most from the exact slab series, steady energy balance to {closure:.1e} %. "
                 "The steady limit against the march is locked by test_steady_limit_matches_march, which is not run here", d,
                 dict(series_pct=series, closure_pct=closure))


def tca_steady_limit(root):
    f = "data/verification/tca_transient_steady_check.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    _col(d, "max_abs_dT_wg", f)
    last = d.sort_values("t").groupby("scale").tail(1)
    per = {float(s): dict(t=float(t), max_abs_dT_wg_K=float(v)) for s, t, v in zip(last.scale, last.t, last.max_abs_dT_wg)}
    peaks = {"T_wg_max", "march_T_wg_max"} <= set(d.columns)          # the largest difference is at least the difference of the two peaks
    n = int(((_numbers(d.T_wg_max) - _numbers(d.march_T_wg_max)).abs() > d.max_abs_dT_wg + 1e-3).sum()) if peaks else 0
    return judge("CROSS-CHECKED", "max |dT_wg| at last time: " + ", ".join(
        f"scale {s:g} {v['max_abs_dT_wg_K']:.2f} K (t={v['t']:g} s)" for s, v in per.items()), dict(per_scale=per),
        dict(steady_dT_K=last.max_abs_dT_wg.max(skipna=False)), [f"max_abs_dT_wg is below the difference of the peaks in {n} rows" if n else ""],
        [_blanks(d, f, ("t", "scale", "max_abs_dT_wg", "T_wg_max", "march_T_wg_max"))])


@functools.lru_cache(maxsize=1)
def manifold_numbers():
    """(uneven flow with very large headers, difference between the two halves of a layout that repeats): the manifold model run on the
    cases of test_large_headers_give_uniform_flow and test_symmetric_ports_symmetric_flow. Both are zero in the exact solution."""
    from bsep_sim.heat import manifold as mf
    ring = lambda A, n: mf.Ring(area=A, dh=2 * math.sqrt(A / math.pi), radius=0.025, rho=780.0, mu=2e-3, n_ports=n, gamma=0.0)      # noqa: E731
    dp = lambda m: 4e5 * (m / 0.035) * abs(m / 0.035)                                                                              # noqa: E731
    even = mf.distribute(9, 0.315, ring(1e-2, 1), ring(1e-2, 1), dp, 4.5e-6, 780.0, 0.5, 1.0).nonuniformity
    m = mf.distribute(8, 0.3, ring(4e-6, 2), ring(4e-6, 2), dp, 4.5e-6, 780.0, 0.5, 1.0).m
    return float(even), float(np.max(np.abs(m[:4] / m[4:] - 1)))


def manifold_tests(root):
    s, h, d = _tests(root, "tests/test_manifold.py",
                  ["test_large_headers_give_uniform_flow", "test_symmetric_ports_symmetric_flow",
                   "test_ring_walk_mirror_symmetry", "test_smaller_header_more_maldistribution", "test_ring_input_checks"], "")
    if s != "VERIFIED":
        return s, h, d
    even, sym = manifold_numbers()
    return judge("VERIFIED", f"run now: uneven flow {even:.1e} with very large headers, {sym:.1e} between the halves of a layout that repeats. "
                 "Mirror symmetry, the trend with header size and the input checks are locked by tests, which are not run here", d,
                 dict(uniform=even, symmetry=sym))


def manifold_cfd(root):
    d = Path(root) / "data/verification/manifold_cfd"
    f = d / "comparison.csv"
    if not f.is_file():
        return "PENDING", "no comparison in data/verification/manifold_cfd/ (BSEP predictions only)", \
            {"missing": ["data/verification/manifold_cfd/comparison.csv"]}
    c = read_csv(f)
    meshes = sorted(c.mesh.unique())
    m = "fine" if "fine" in meshes else meshes[0]
    q = c[c.mesh == m].set_index("quantity")
    head = (f"{m} mesh: min/mean CFD {q.loc['min_over_mean', 'cfd']:.4f} vs BSEP {q.loc['min_over_mean', 'bsep_gamma0']:.4f}"
            f"/{q.loc['min_over_mean', 'bsep_gamma1']:.4f} (gamma 0/1)")
    if "fine" not in meshes:
        return "PENDING", head + ". Fine mesh not yet returned, mesh change unknown", {"meshes": meshes}
    tail = ""
    det = {"meshes": meshes}
    if "dp_total_port_to_outlet_Pa" in q.index:
        r0, r1 = q.loc["dp_total_port_to_outlet_Pa", "cfd_vs_bsep_gamma0_pct"], q.loc["dp_total_port_to_outlet_Pa", "cfd_vs_bsep_gamma1_pct"]
        from bsep_sim.validation import handcalc as hc
        ck = hc.manifold_cfd_checks(d)
        full = [c for c in ck if c.quantity.startswith("Stub loss with entry")]
        bare = [c for c in ck if c.quantity.startswith("Stub inlet total")]
        head_q = hc.MANIFOLD_CFD["q"]
        fix = [100.0 * (q.loc["dp_total_port_to_outlet_Pa", "cfd"] / (q.loc["dp_total_port_to_outlet_Pa", f"bsep_gamma{g}"] + head_q) - 1.0)
               for g in (0, 1)]
        ok = bool(full) and all(c.status == "lines up" for c in full)
        word = "EXPLAINED: the stub-loss hand checks" if ok else "NOT EXPLAINED: the stub-loss hand checks"
        det.update(stub_explained=ok, stub_ratio_bare=[c.ratio for c in bare], stub_ratio_full=[c.ratio for c in full], dp_vs_blind_pct=[r0, r1],
                   dp_vs_exit_head_added_pct=fix)
        tail = (f". Pressure: CFD port-to-outlet total dp {min(r0, r1):+.1f} to {max(r0, r1):+.1f} % vs the blind BSEP run, which left out "
                f"the exit head (K_out 0 where a static-pressure outlet needs 1), {min(fix):+.1f} to {max(fix):+.1f} % with it. "
                f"{word} (hand/CFD {', '.join(f'{c.ratio:.3f}' for c in bare)}) left out the "
                "sharp-entry loss downstream of the inlet plane and the velocity-profile factor. With both, "
                f"{', '.join(f'{c.ratio:.3f}' for c in full)}. The CFD did not meet its convergence criterion")
    r = q.loc["min_over_mean"]
    return judge("CROSS-CHECKED", head + f" (flow split){tail}. Meshes {', '.join(meshes)}", det,
                 dict(flow_split_pct=max(abs(100 * (r[f"bsep_gamma{g}"] / r["cfd"] - 1)) for g in (0, 1))),
                 blanks=[_blanks(q.loc[["min_over_mean", "max_over_mean", "dp_total_port_to_outlet_Pa"]] if "dp_total_port_to_outlet_Pa" in q.index else q.loc[["min_over_mean"]],
                                 f, ("cfd", "bsep_gamma0", "bsep_gamma1"))])


CHT_H_BAND = (0.91, 1.54)       # CFD over correlation at the throat, written before the runs (external-benchmark-checks.md section 6, used in 12 and 18)
CHT_RUNS = (("tca_split_2p3x", "fine", "a", "coolant_cht_tca_a/results/scalars_tca_split_fine.csv"),
            ("tca_b_r2_silica30", "fine", "b", "coolant_cht_tca_b/run_P2_fine/data/coolant_cht_scalars_tca_b_r2_silica30_fine.csv"),
            ("tca_split_jpl_silica30", "coarse", "a", "coolant_cht_tca_a/results/scalars_tca_split_jpl_silica30_coarse.csv"))


def coolant_cht(root):
    """1-D cooling march, frozen before the runs, against the corrected channel CHT with the same imposed gas side."""
    base = "data/verification/"
    pred = {c: f"{base}coolant_cht_tca_{c}/bsep_predictions_FROZEN.csv" for c in "ab"}
    r = _need(root, [base + f for *_, f in CHT_RUNS] + list(pred.values()))
    if r:
        return r
    rows = []
    for case, mesh, c, f in CHT_RUNS:
        s = read_csv(Path(root) / (base + f)).drop_duplicates("quantity").set_index("quantity").value.astype(float)
        m = read_csv(Path(root) / pred[c])
        m = m[_col(m, "case", pred[c]) == case]
        if m.empty:
            raise ValueError(f"{pred[c]}: no rows for {case}")
        t = m.iloc[int(m.x.abs().argmin())]
        rows.append(dict(case=case, mesh=mesh, dT_wg_max_K=float(m.T_wg.max() - s["T_wg_max_K"]),
                         dp_pct=float(100 * (abs(m.p.iloc[0] - m.p.iloc[-1]) / s["dp_window_Pa"] - 1)),
                         rise_pct=float(100 * ((m.T_b.max() - m.T_b.min()) / (s["T_out_massavg_K"] - s["T_in_massavg_K"]) - 1)),
                         # Dittus-Boelter gives the mean over the wetted wall. The floor value also holds the ribs: hot-face heat flux over floor minus bulk temperature
                         h_wetted_cfd_over_march=float(s["throat_h_c_W_m2K"] / t.h_c), h_floor_cfd_over_march=float(s["throat_h_c_floor_basis_W_m2K"] / (t.q / (t.T_wc - t.T_b))),
                         balance_pct=float(100 * max(abs(s["energy_balance_residual"]), abs(s["wall_balance_residual"])))))
    d = pd.DataFrame(rows)
    lo, hi = CHT_H_BAND
    out = [r["case"] for r in rows if not lo <= r["h_wetted_cfd_over_march"] <= hi]
    span = lambda c: f"{d[c].min():.2f} to {d[c].max():.2f}"  # noqa: E731
    head = (f"throat coolant coefficient over the wetted wall, the quantity of Dittus-Boelter: the CFD gives {span('h_wetted_cfd_over_march')} times the march, limit {lo} to {hi}, "
            + (f"outside for {len(out)} of {len(rows)} runs. " if out else "inside. ")
            + f"With the ribs, on the channel floor, both on the same basis: {span('h_floor_cfd_over_march')}. ")
    return ("FAILED" if out else "CROSS-CHECKED", head + f"1-D march, frozen before the runs, vs corrected channel CHT ({', '.join(d.case + ' ' + d.mesh)}): peak hot wall {d.dT_wg_max_K.min():+.0f} to {d.dT_wg_max_K.max():+.0f} K, "
            f"pressure drop {d.dp_pct.min():+.0f} to {d.dp_pct.max():+.0f} %, coolant temperature rise {d.rise_pct.min():+.1f} to {d.rise_pct.max():+.1f} %. "
            "Gas side imposed, IPA properties outside their data at the wall, no measurement. "
            "The runs before 2026-12-16 stay withdrawn", dict(runs=rows, h_c_outside=out))


def gas_side_cfd(root):
    """Gas-side RANS against measured heat flux in the three hold-out runs of the JPL nozzle, and its ratio to Bartz in the TC-A barrel."""
    fs = ["data/verification/external_benchmarks/a2_cfd_vs_measured_q.csv", "data/verification/external_benchmarks/tca_b1_barrel_ratio.csv"]
    r = _need(root, fs)
    if r:
        return r
    q, b = (read_csv(Path(root) / f) for f in fs)
    res = 100 * (_col(q, "cfd_over_meas", fs[0]) - 1)
    med = res.groupby([q.model, q.region]).median()
    n = q.groupby("model").size()
    band = b[b.x_mm.between(-230, -80)]
    if band.empty and _numbers(b.x_mm).notna().any():
        return "FAILED", f"{Path(fs[1]).name} holds no station of the barrel, x from -230 to -80 mm", {}
    bartz = dict(SA=float(_col(band, "ratio_SA_T0", fs[1]).mean()), SST=float(_col(band, "ratio_SST_T0", fs[1]).mean()))
    part = "; ".join(f"{m} " + ", ".join(f"{g} {med[m, g]:+.0f} %" for g in ("convergent", "throat", "divergent")) for m in ("SA", "SST"))
    return judge("VALIDATED-WITH-RESIDUAL", f"RANS vs JPL TR 32-415 heat flux, heated air, hold-out runs {', '.join(str(k) for k in sorted(q.run.unique()))}, coarse mesh, median by region: {part} "
            f"(n={n['SA']} each). Burnt gas has no measurement: TC-A barrel h/Bartz 1957 {bartz['SA']:.2f} (SA), {bartz['SST']:.2f} (SST). The runs before 2026-12-16 stay withdrawn",
            dict(median_pct={m: {g: float(med[m, g]) for g in ("convergent", "throat", "divergent")} for m in ("SA", "SST")}, n=int(n["SA"]), barrel_over_bartz=bartz),
            dict(gas_cfd_pct=med.abs().max(skipna=False), barrel_pct=100 * max(abs(v - 1) for v in bartz.values())), (),
            [_blanks(q, fs[0], ("cfd_over_meas",)), _blanks(band, fs[1], ("ratio_SA_T0", "ratio_SST_T0"))])


def fast_nozzle(root):
    fs = ["data/verification/euler2d/jpl_wall_pressure.csv", "data/verification/euler2d/tca_vs_openfoam.csv"]
    r = _need(root, fs)
    if r:
        return r
    d, o = (read_csv(Path(root) / f) for f in fs)
    v = _col(d, "residual_same_z", fs[0]).dropna()
    rel = 100 * _col(o.set_index("quantity"), "fine_over_of_mean_minus_1", fs[1])
    rms = float((v ** 2).mean() ** 0.5)
    return judge("VALIDATED-WITH-RESIDUAL", f"wall p/p_t vs JPL TR 32-415 taps, fine: rms {rms:.4f}, mean {v.mean():+.4f}, max {v.abs().max():.4f} (n={len(v)}); "
            f"vs OpenFOAM: mass flow {rel['mdot']:+.1f} %, vacuum thrust {rel['thrust_vac']:+.1f} %, mean exit pressure {rel['p_exit_mean']:+.1f} % (no boundary layer in the fast solver)",
            dict(rms=rms, mean=float(v.mean()), max=float(v.abs().max()), n=len(v), vs_openfoam_pct=rel.to_dict()),
            dict(tap_rms=rms, euler_pct=rel.abs().max(skipna=False)),
            [_follows(d, "residual_same_z", ("p_over_pt_cfd_same_z", "p_over_pt_data"), lambda c: c["p_over_pt_cfd_same_z"] - c["p_over_pt_data"], 1e-6)])


def fast_gas_wall(root):
    fs = ["data/verification/gas_wall/jpl_stations.csv", "data/verification/gas_wall/b1_tca_summary.csv"]
    r = _need(root, fs)
    if r:
        return r
    d, b = (read_csv(Path(root) / f) for f in fs)
    v = 100 * _col(d, "diff_euler", fs[0]).dropna()
    region = v.groupby(d.region).mean()
    b = b[b.edge == "euler fast"].set_index(["band", "reference"])
    middle = 100 * b.median_diff[["barrel", "all faces"]].abs().max(skipna=False) if "median_diff" in b else 0.0
    b = b.mean_diff
    rans = {f"{band} {m}": float(100 * b[band, m]) for band in ("barrel", "all faces") for m in ("SA", "SST")}
    return judge("VALIDATED-WITH-RESIDUAL", f"q_pred/q_meas - 1 vs JPL TR 32-415, heated air: mean {v.mean():+.0f} %, mean absolute {v.abs().mean():.0f} % (n={len(v)}), "
            + ", ".join(f"{k} {x:+.0f} %" for k, x in region.items())
            + f". Burnt gas has no measurement: vs archived RANS (SA / SST) barrel {rans['barrel SA']:+.0f} / {rans['barrel SST']:+.0f} %, "
              f"all faces {rans['all faces SA']:+.0f} / {rans['all faces SST']:+.0f} %",
            dict(mean_pct=float(v.mean()), mae_pct=float(v.abs().mean()), n=len(v), mean_pct_by_region=region.to_dict(), vs_rans_pct=rans),
            dict(gas_wall_pct=region.abs().max(skipna=False), gas_wall_rans_pct=max(middle, *map(abs, rans.values()))),
            [_follows(d, "diff_euler", ("q_euler", "q_meas"), lambda c: c["q_euler"] / c["q_meas"] - 1, 2e-5)])


def fast_cht_sector(root):
    f = "data/verification/cht_sector/scalars.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    dT = _col(d, "d_T_wg_max", f)
    q = 100 * (_col(d, "Q_hot_code", f) / _col(d, "Q_hot_cfd", f) - 1)
    dp, fl = _col(d, "d_dp_pct", f), _col(d, "d_T_floor_max", f)
    return judge("CROSS-CHECKED", f"vs archived channel CHT ({len(d)} runs, same inputs, turbulent Prandtl number 0.85): peak hot wall {dT.min():+.0f} to {dT.max():+.0f} K, "
            f"hot-face heat {q.min():+.1f} to {q.max():+.1f} %, pressure drop {dp.min():+.1f} to {dp.max():+.1f} %. "
            f"Highest channel floor {fl.min():+.0f} to {fl.max():+.0f} K is the weak part. No measurement",
            dict(d_T_wg_max_K=dT.tolist(), d_Q_hot_pct=q.tolist(), d_dp_pct=dp.tolist(), d_T_floor_max_K=fl.tolist(), cases=(d.case + " " + d.mesh).tolist()),
            dict(sector_wall_K=dT.abs().max(skipna=False), sector_heat_pct=q.abs().max(skipna=False), sector_dp_pct=dp.abs().max(skipna=False), sector_floor_K=fl.abs().max(skipna=False)))


def fast_coupled(root):
    f = "data/verification/cht_sector/coupled_tca_history.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    left = float(_col(d, "max_change_K", f).iloc[-1])
    return ("PENDING", f"no reference: no archived run solves the gas, the wall and the coolant together. The iteration closes to {left:.1f} K. "
            "Its two parts are fast_gas_wall and fast_cht_sector", dict(last_change_K=left, passes=len(d)))


def fast_plume(root):
    """First shock of 45 measured air jets against the limits written before the comparison (docs/verification/plume-cfd.md): 90 % of them within 10 %, none more than 20 % off."""
    base = "data/verification/plume/"
    fs = ["data/validation/plume_shock_residuals_large_block.csv", *(base + f for f in ("fast_solver_cone.csv", "demo_plume_medium.json", "jet_mach15_medium.json"))]
    r = _need(root, fs)
    if r:
        return r
    d = read_csv(Path(root) / fs[0])
    d = d[d.quality == "fine"]
    ratio = pd.to_numeric(d.ratio, errors="coerce")
    off = 100 * (ratio - 1)
    met, worst = 100 * float((off.abs() <= 10).mean()), float(off.abs().max()) if ratio.notna().all() else float("inf")          # a jet without a shock is a miss
    c = read_csv(Path(root) / fs[1])
    jet = json.loads((Path(root) / fs[3]).read_text(encoding="utf-8"))
    ref = 100 * (jet["shock_over_d"] / jet["measured_over_d"] - 1)
    ok = met >= 90 and worst <= 20
    return ("VALIDATED-WITH-RESIDUAL" if ok else "FAILED",
            f"First shock vs {len(d)} air jets of NASA TR R-6 at exit Mach numbers {d.jet_mach.min():g} to {d.jet_mach.max():g}, fine mesh: {met:.0f} % within 10 % (limit 90 %), largest difference {worst:.0f} % (limit 20 %). "
            f"OpenFOAM is itself {ref:+.0f} % off a measured jet at Mach 1.5 and fails its limit. Nozzle flow, thrust and wall pressure are not part of this",
            dict(n=len(d), within_10_pct=met, largest_pct=worst, median_ratio=float(ratio.median()), openfoam_vs_measured_pct=ref, mach15_fine_pct=(100 * (c.fine / c.measured - 1)).tolist()))


def _cfd_group(prefix):
    def fn(root):
        from bsep_sim.validation import cfd_ingest as ci
        cases = [c for c in ci.CASES if c.split("_")[0] == prefix]
        have = [c for c in cases if ci.available(c, Path(root) / CFD_DIR)]
        if not have:
            return "PENDING", f"no results in {CFD_DIR}/ for {', '.join(cases)}", {"missing": cases}
        df = ci.compare(Path(root) / CFD_DIR, root=root, cases=have)
        parts = []
        for col, lab in (("cfd_vs_bsep_pct", "vs BSEP"), ("cfd_vs_meas_pct", "vs measured")):
            v = df[col].abs().dropna()
            parts.append(f"|CFD {lab}| median {v.median():.2f} %, max {v.max():.2f} % (n={len(v)})" if len(v)
                         else f"no {lab} rows")
        status = "CROSS-CHECKED" if len(have) == len(cases) else "PENDING"
        return status, f"{len(have)}/{len(cases)} cases. " + "; ".join(parts), dict(cases=have, missing=sorted(set(cases) - set(have)))
    return fn


def abaqus(root):
    f = "data/verification/wall_cell_bsep_vs_abaqus.csv"
    r = _need(root, [f])
    if r:
        return ("BLOCKED", "no Abaqus result: decks in abaqus/wall_cell/ (run.bat on a licensed host)",
                {"decks": "abaqus/wall_cell/", "substitute": "wall_fe_matlab"})
    d = read_csv(Path(root) / f)
    dT, dm = _col(d, "dT_K", f).abs().max(), _col(d, "dMises_pct", f).abs().max()
    wrong = [_follows(d, "dT_K", ("T_K_abq", "T_K_bsep"), lambda c: c["T_K_abq"] - c["T_K_bsep"], 1e-3),
             _follows(d, "dMises_pct", ("Mises_MPa_abq", "Mises_MPa_bsep"), lambda c: 100 * (c["Mises_MPa_abq"] / c["Mises_MPa_bsep"] - 1), 1e-3)]
    return judge("CROSS-CHECKED", f"Abaqus 2026 HF5 (university engineering desktop) vs BSEP wall FE: max |dT| {dT:.2f} K, "
                 f"max |dMises| {dm:.2f} % (n={len(d)}, 3 TC-A stations + plate)",
                 {"max_abs_dT_K": float(dT), "max_abs_dMises_pct": float(dm), "n": int(len(d))}, dict(cell_dT_K=dT, cell_dMises_pct=dm), wrong,
                 [_blanks(d, f, ("T_K_abq", "T_K_bsep", "dT_K", "Mises_MPa_abq", "Mises_MPa_bsep", "dMises_pct"), lambda r: r.get("station") == "plate"),
                  _blanks(d, f, ("S11_MPa_abq", "S11_MPa_bsep", "dS11_pct", "Mises_MPa_abq"))])


def abaqus_3d(root):
    fs = ["data/verification/abaqus3d_sector_steady.csv", "data/verification/abaqus3d_sector_r2_fires.csv",
          "data/verification/wall_cell_bsep_vs_abaqus.csv"]
    r = _need(root, fs)
    if r:
        return r
    s, c, w = (read_csv(Path(root) / f) for f in fs)
    gaps = [_blanks(s, fs[0], ("T_K", "elastic_Mises_MPa", "ep_PEEQ")), _blanks(c, fs[1], ("fire", "Tpeak_K", "plastic_range_pct")),
            _blanks(c[(c["design"] == "R2_1.5rt") & (c["point"] == "worst_hot_face")], fs[1], ("PE22_net_pct",)),
            _blanks(w[w["station"] != "plate"], fs[2], ("T_K_abq", "Mises_MPa_abq"))]
    if any(gaps):                       # the rows below are looked up by their fire number
        return judge("PENDING", "", {}, {}, blanks=gaps)
    ref = w[(w["station"] == "max_q") & (w["point"] == "hot_mid")].iloc[0]
    m = s[(s["mesh"] == "m") & (s["probe"] == "hc_x0")].iloc[0]
    dT = float(m["T_K"] - ref["T_K_abq"])
    dM = float(100 * (m["elastic_Mises_MPa"] / ref["Mises_MPa_abq"] - 1))
    p = s.pivot(index="probe", columns="mesh", values="ep_PEEQ")
    mf = float((100 * (p["m"] / p["f"] - 1)).abs().max())
    w3 = c[(c["design"] == "R2_1.5rt") & (c["fire"] == 3)].set_index("point")
    rng = {"channel_centre": float(w3.loc["channel_centre", "plastic_range_pct"]),
           "worst_hot_face": float(w3.loc["worst_hot_face", "plastic_range_pct"])}
    d = c[(c["design"] == "R2_1.5rt") & (c["point"] == "worst_hot_face")].set_index("fire")
    drift = float(d.loc[3, "PE22_net_pct"] - d.loc[2, "PE22_net_pct"])
    return judge("CROSS-CHECKED",
            f"Abaqus 3-D sector vs 2-D cell at the throat hot face: dT {dT:+.1f} K, elastic Mises {dM:+.0f} %; "
            f"m vs f mesh max |dPEEQ| {mf:.1f} %. Corrected run (side faces tied), wide R2, fire 3 plastic strain range "
            f"{rng['channel_centre']:.2f} % (channel centre), {rng['worst_hot_face']:.2f} % (worst rib point); "
            f"net hoop drift {drift:+.3f} %/fire. No independent cyclic reference and no IN718 LCF data above 760 C",
            {"dT_K": dT, "dMises_pct": dM, "mesh_m_vs_f_max_pct": mf, "range_pct": rng, "worst_point_hoop_drift_pct_per_fire": drift},
            dict(sector_dT_K=dT, sector_dMises_pct=dM, sector_mesh_pct=mf))


def aerojet_bartz(root):
    f = "data/validation/bartz_aerojet_ethanol_residuals.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    # a gauge that read a heat flux below zero has no ratio
    gap = _blanks(d, f, ("q_meas_MW_m2", "q_pred_MW_m2", "dev_base"), lambda r: r["q_meas_MW_m2"] <= 0)
    dev = _col(d, "dev_base", f).dropna()
    d = d.loc[dev.index]
    reg = d.groupby("region").dev_base.median()
    return judge("VALIDATED-WITH-RESIDUAL", f"q_pred/q_meas - 1: median {dev.median():+.3f}, 10-90 % {dev.quantile(0.1):+.3f} to "
            f"{dev.quantile(0.9):+.3f}, full range {dev.min():+.3f} to {dev.max():+.2f} "
            f"({int((dev > 2).sum())} rows >+2, regions {sorted(d.region[dev > 2].unique())}, q_meas <= "
            f"{d.q_meas_MW_m2[dev > 2].max():.2f} MW/m2) (n={len(dev)}); median " + ", ".join(f"{k} {v:+.3f}" for k, v in reg.items()),
            dict(median=float(dev.median()), min=float(dev.min()), max=float(dev.max()), n=int(len(dev)),
                 median_by_region=reg.to_dict(), dataset=sorted(d.dataset.unique())), dict(factor=_factor(1 + dev.median())),
            [_follows(d, "dev_base", ("q_pred_MW_m2", "q_meas_MW_m2"), lambda c: c["q_pred_MW_m2"] / c["q_meas_MW_m2"] - 1, 1e-2)], [gap])


def swirl_cd(root):
    fk, fa, fe = ("data/validation/injector_swirl_kenny_residuals.csv",
                  "data/verification/injector_cfd/caseA_cd_residuals.csv", "data/validation/injector_swirl_e4_cda.csv")
    r = _need(root, [fk, fa, fe])
    if r:
        return r
    k = read_csv(Path(root) / fk)
    k = k[(k.n == 3) & (k.Pc_MPa == k.Pc_MPa.min())]
    a = read_csv(Path(root) / fa)
    gaps = [_blanks(a, fa, ("Cd_measured_mean",)), _blanks(a, fa, ("Cd_predicted", "residual_pct"), lambda r: str(r.get("re_range", "")).startswith("OUT OF RANGE")),
            _blanks(k, fk, ("Cd_meas", "Cd_model", "Cd_resid_pct"))]
    a = a.dropna(subset=["residual_pct"])
    e = read_csv(Path(root) / fe)
    e = e[e.scored.astype(str) == "True"]
    gaps.append(_blanks(e, fe, ("CdA_meas_mm2", "CdA_friction", "resid_friction_pct")))
    ai, af = a[a.model == "inviscid"].residual_pct, a[a.model == "friction"].residual_pct
    kf = float(_col(k, "Cd_resid_pct", fk)[k.model == "friction"].iloc[0])
    pct = lambda p, m: lambda c: 100 * (c[p] / c[m] - 1)                                                                    # noqa: E731
    wrong = [_follows(a, "residual_pct", ("Cd_predicted", "Cd_measured_mean"), pct("Cd_predicted", "Cd_measured_mean"), 1e-3),
             _follows(k, "Cd_resid_pct", ("Cd_model", "Cd_meas"), pct("Cd_model", "Cd_meas"), 1e-3),
             _follows(e, "resid_friction_pct", ("CdA_friction", "CdA_meas_mm2"), pct("CdA_friction", "CdA_meas_mm2"), 1e-3)]
    return judge("VALIDATED-WITH-RESIDUAL",
            f"Cd over-predicted: Ahn & Lee inviscid {ai.min():+.0f} to {ai.max():+.0f} %, friction {af.min():+.0f} to "
            f"{af.max():+.0f} %; Kenny n=3 friction {kf:+.1f} %; E4 CdA friction mean {e.resid_friction_pct.mean():+.1f} % "
            f"(n={len(e)}); no fix (closed-swirler loss term not sourced)",
            dict(ahn_inviscid=ai.tolist(), ahn_friction=af.tolist(), kenny_friction=kf,
                 e4_friction=e.resid_friction_pct.tolist()),
            dict(cd_pct=max(ai.abs().max(), af.abs().max(), abs(kf), e.resid_friction_pct.abs().max(), key=lambda v: math.inf if v != v else v)), wrong, gaps)


def swirl_angle(root):
    fk, fa = "data/validation/injector_swirl_kenny_residuals.csv", "data/verification/injector_cfd/caseA_cone_angle_residuals.csv"
    r = _need(root, [fk, fa])
    if r:
        return r
    k = read_csv(Path(root) / fk)
    k = k[(k.n == 3) & (k.Pc_MPa == k.Pc_MPa.min()) & (k.model == "inviscid")].iloc[0]
    a = read_csv(Path(root) / fa)
    a = a[a.model == "inviscid"]
    ex = [c for c in a.columns if c.startswith("exit_angle_residual")]
    if not ex:
        raise ValueError(f"{fa}: no exit_angle_residual column")
    off = lambda p, m: lambda c: c[p] - c[m]                                                                                # noqa: E731
    wrong = [_follows(a, "residual_deg", ("angle_predicted_full_deg", "angle_measured_full_deg"), off("angle_predicted_full_deg", "angle_measured_full_deg"), 1e-3),
             _follows(k.to_frame().T, "angle_resid_deg", ("angle_model", "angle_meas"), off("angle_model", "angle_meas"), 1e-3)]
    return judge("VALIDATED-WITH-RESIDUAL",
            f"full cone angle, free-surface formula: Ahn & Lee {a.residual_deg.min():+.0f} to {a.residual_deg.max():+.0f} deg, "
            f"Kenny {k.angle_resid_deg:+.1f}. Exit angle (Yoon & Ahn Eq 8): Ahn & Lee {a[ex[0]].min():+.1f} to "
            f"{a[ex[0]].max():+.1f}, Kenny {k.angle_exit_resid_deg:+.1f} (chosen after Ahn & Lee seen, not blind)",
            dict(ahn_free=a.residual_deg.tolist(), ahn_exit=a[ex[0]].tolist(), kenny_free=float(k.angle_resid_deg),
                 kenny_exit=float(k.angle_exit_resid_deg)),
            dict(angle_deg=max(a.residual_deg.abs().max(), abs(float(k.angle_resid_deg)), key=lambda v: math.inf if v != v else v)), wrong,
            [_blanks(a, fa, ("angle_measured_full_deg", "angle_predicted_full_deg", "residual_deg", ex[0])),
             _blanks(k.to_frame().T, fk, ("angle_meas", "angle_model", "angle_resid_deg", "angle_exit_resid_deg"))])


ETA_ASSUMED = 0.94      # the fixed c* efficiency a design would assume without the model


def injector_cstar(root):
    f = "data/validation/injector_cstar_e4.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    d = d[_col(d, "scored", f).astype(str) == "True"]
    if d.empty:
        return "PENDING", f"no scored fire in {f}", {}
    res = _col(d, "resid_points", f)
    base = 100.0 * (ETA_ASSUMED - _col(d, "eta_meas", f))
    failed = res.abs().mean() >= base.abs().mean()
    head = (f"held engine E4, n={len(d)} scored fires: predicted {d.eta_pred.min():.3f} to {d.eta_pred.max():.3f}, measured "
            f"{d.eta_meas.min():.3f} to {d.eta_meas.max():.3f}, residual {res.min():+.1f} to {res.max():+.1f} points. A fixed "
            f"{ETA_ASSUMED:g} misses by {base.abs().mean():.1f}")
    if not all(np.isfinite(_numbers(d[c])).all() for c in ("resid_points", "eta_meas", "eta_pred")):
        return "PENDING", f"a scored fire in {f} holds no number", {"n": len(d)}
    wrong = _follows(d, "resid_points", ("eta_pred", "eta_meas"), lambda c: 100 * (c["eta_pred"] - c["eta_meas"]), 1e-3)
    if wrong or not d[["eta_pred", "eta_meas"]].stack().between(0, 1.2).all():
        return "FAILED", head + ". FAILED: " + (wrong or "a c* efficiency is outside 0 to 1.2"), {"n": len(d)}
    return ("FAILED" if failed else "VALIDATED-WITH-RESIDUAL",
            head + (". The model adds no information, not for design use" if failed else ""),
            dict(residual_points=res.tolist(), fixed_value_residual_points=base.tolist(), n=len(d)))


def injector_cfd(root):
    d = Path(root) / "data/verification/injector_cfd"
    res = sorted(p.name for p in d.glob("cfd_*")) if d.is_dir() else []
    if not res:
        return "PENDING", "no injector CFD/SPH results yet (interFoam and FJSPH running)", {}
    return "PENDING", "injector CFD files present, comparison not yet run: " + ", ".join(res[:5]), {"files": res}


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    kind: str
    sources: tuple
    fn: Callable

    def compute(self, root=ROOT):
        blank = _blank_file(root, self.sources)
        if blank:
            return "PENDING", f"{blank} holds no numbers", {"blank": blank}
        status, head, det = self.fn(root)
        if status not in STATUSES:
            raise ValueError(f"{self.id}: bad status {status!r}")
        return status, head, det


def structures_checks(root):
    """Start-up stress and fatigue life against a finite-element section, printed strength against NASA's tests (docs/verification/structures-checks.md)."""
    fs = [f"data/verification/structures_checks_{n}.csv" for n in ("start", "life", "printed")]
    r = _need(root, fs)
    if r:
        return r
    s, n, p = (read_csv(Path(root) / f) for f in fs)
    # stated ratio, its two numbers, limits written before the first run
    held = [(s, "stress_ratio", "stress_program_MPa", "stress_fe_MPa", 0.75, 1.25), (n, "strain_ratio", "strain_program_pct", "strain_fe_pct", 0.70, 1.30),
            (p, "yield_ratio", "yield_program_MPa", "yield_test_MPa", 0.90, 1.10)]
    ok = all(bool(d.inside.all()) and _col(d, q, f).between(lo, hi).all() for f, (d, q, _, _, lo, hi) in zip(fs, held))
    raw = [_follows(d, q, (a, b), lambda c, a=a, b=b: c[a] / c[b], 1e-3) for d, q, a, b, _, _ in held]
    return judge("CROSS-CHECKED" if ok else "FAILED",
                 f"start-up stress over finite elements {s.stress_ratio.min():.2f} to {s.stress_ratio.max():.2f}, limit 0.75 to 1.25. Fatigue strain range {n.strain_ratio.min():.2f}, limit 0.70 to 1.30. "
                 f"Printed yield strength over NASA tests {p.yield_ratio.min():.2f} to {p.yield_ratio.max():.2f} in one heat treatment at room temperature, limit 0.90 to 1.10", dict(inside=ok), {}, raw,
                 [_blanks(d, f, (q, a, b)) for f, (d, q, a, b, _, _) in zip(fs, held)])


def copper_chamber_life(root):
    """NASA copper cylinders fired to failure against the cyclic wall section. A law passes when both metals are within a factor of 2 of the median of the tests."""
    f = "data/validation/copper_chamber_life.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    ok = [law for law, g in d.groupby("law") if g.inside.all() and g.order_right.all()]          # limit written before the comparison (docs/verification/copper-chamber-life.md)
    say = "; ".join(f"{m}: median of {g.tests.iloc[0]} tests {g.N_median.iloc[0]:.0f} fires, predicted " + " and ".join(f"{x.N_predicted:.0f} ({'perfectly plastic' if x.law == 'epp' else 'linear hardening'})" for x in g.itertuples())
                    for m, g in d.groupby("metal", sort=False))
    return judge("VALIDATED-WITH-RESIDUAL" if ok else "FAILED", say + ". Limit: a factor of 2 for both metals with one law. Nothing about IN718 follows",
                 dict(ratio={f"{x.metal}, {x.law}": x.ratio for x in d.itertuples()}), {}, [_follows(d, "ratio", ("N_predicted", "N_median"), lambda c: c["N_predicted"] / c["N_median"], 1e-3)],
                 [_blanks(d, f, ("N_predicted", "N_median", "ratio"))])


def ethanol_tube(root):
    """Dittus-Boelter as the cooling march uses it against the measured coefficient of a heated ethanol tube."""
    f = "data/validation/ethanol_tube_residuals.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    d = d[_col(d, "scored", f) == 1]
    q = _col(d, "march", f) / _col(d, "measured", f)
    dT = d.T_wall - d.T_bulk
    return ("VALIDATED-WITH-RESIDUAL" if abs(q.median() - 1) <= 0.25 else "FAILED",        # limit of the plan (docs/verification/ethanol-tube-check.md)
            f"coolant coefficient of the march over measured, supercritical ethanol in a 0.1 mm tube: median {q.median():.2f}, {q.min():.2f} to {q.max():.2f} (n={len(d)}), limit 0.75 to 1.25. "
            f"The wall is {dT.min():.0f} to {dT.max():.0f} K hotter than the coolant, more than Dittus-Boelter is meant for, as in the march. Too low a coefficient gives too hot a wall",
            dict(median=float(q.median()), min=float(q.min()), max=float(q.max()), n=len(d)))


def printed_channel_friction(root):
    """Roughness path of the cooling march (Stimpson Eq 9) against measured water flow. The roughness of Eq 9 had its waviness removed with an unstated
    cut-off, so it lies between Sa filtered and unfiltered. It passes only when both are inside the limit."""
    f = "data/validation/printed_channel_friction_residuals.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    built = d[_col(d, "surface", f) == "as built"]
    med = {c: float(_col(built, c, f).median()) for c in ("Sa_primary", "Sa_filtered", "Ra_line")}
    low = d.Sa_filtered[d.Sa_filtered < 0.8]
    ok = all(abs(med[c] - 1) <= 0.20 for c in ("Sa_primary", "Sa_filtered"))         # limit written before the comparison (docs/verification/printed-channel-friction.md)
    return ("VALIDATED-WITH-RESIDUAL" if ok else "FAILED",
            f"{'' if ok else 'an open question, read as a fail: '}predicted/measured pressure drop of {len(built)} as-built printed channels, median {med['Sa_primary']:.2f} with Sa unfiltered and {med['Sa_filtered']:.2f} with Sa filtered at 0.8 mm, limit 0.80 to 1.20. "
            f"The Ra of Eq 9 lies between them: waviness was removed, the cut-off is not given. With the filtered one {len(low)} of {len(d)} channels read below 0.8, down to {low.min():.2f}, the unsafe side for feed pressure. "
            f"Line Ra, which Eq 9 does not use: {med['Ra_line']:.2f}. Laser powder DED channels, water", dict(median=med, n=len(built), below_limit=len(low)))


def copper_calorimeter(root):
    """Bartz against the throat heat flux of a LOx/RP-1 copper calorimeter. The case with a soot layer has the limit written before the comparison."""
    f = "data/validation/copper_calorimeter_residuals.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    d = d[_col(d, "scored", f) == 1]
    clean, soot = (100 * (_col(d, c, f) / _col(d, "measured", f) - 1) for c in ("clean", "sooted"))
    ok = soot.min() >= -13 and soot.max() <= 35                     # docs/verification/copper-chamber-tests.md
    return ("VALIDATED-WITH-RESIDUAL" if ok else "FAILED",
            f"throat heat flux of NASA TP-2862, LOx/RP-1, {len(d)} runs. With a soot layer inferred on another chamber (NASA TM-88805) {soot.mean():+.0f} % in the mean, limit -13 to +35 %. "
            f"Clean wall, the default: {clean.mean():+.0f} % in the mean, {clean.min():+.0f} to {clean.max():+.0f} %, no limit was set. The real wall was sooted and its layer was not measured",
            dict(clean_mean_pct=float(clean.mean()), sooted_mean_pct=float(soot.mean()), n=len(d)))


def coolant_boiling(root):
    """Boiling coolant side against water and ethanol in heated tubes, with the limits written before the comparisons."""
    f, g = "data/validation/coolant_boiling_water.csv", "data/validation/coolant_boiling_ethanol.csv"
    r = _need(root, [f, g])
    if r:
        return r
    d = read_csv(Path(root) / f)
    d = d[d["left_out"].isna() & (d["group"] == "boiling")]
    if not len(d):
        return "PENDING", f"no boiling run in {f}", {"n": 0}
    e, s = (_col(d, c, f) - 1.0 for c in ("boiling_over_measured", "single_over_measured"))
    rms = lambda v: float((v ** 2).mean() ** 0.5)          # noqa: E731
    a = read_csv(Path(root) / g)
    a = a[a["group"] == "boiling"]
    ae, as_ = (_col(a, c, g) - 1.0 for c in ("boiling_over_measured", "single_over_measured"))
    ok = all(rms(x) <= 0.25 and abs(x.mean()) <= 0.15 and rms(x) < rms(y) for x, y in ((e, s), (ae, as_)))                     # docs/verification/coolant-boiling.md
    names = ("h_measured", "single_over_measured", "boiling_over_measured")
    raw = [_follows(v, "h_measured", ("q", "T_w", "T_b"), lambda c: c["q"] / (c["T_w"] - c["T_b"]), 1.0) for v in (d, a)]
    return judge("VALIDATED-WITH-RESIDUAL" if ok else "FAILED",
                 f"heat transfer coefficient of NASA TN D-1583, water in a 7.9 mm tube, {len(d)} runs with boiling: {100 * e.mean():+.1f} % in the mean, {100 * rms(e):.1f} % root mean square, limits 15 and 25 %. "
                 f"Single-phase formula on the same runs {100 * s.mean():+.0f} %. Water at 2.6 to 12.5 bar. Ethanol, two runs of NASA TM-1998-206612 at 14 and 35 bar, {len(a)} points: "
                 f"{100 * ae.mean():+.1f} % and {100 * rms(ae):.1f} %",
                 dict(mean_pct=float(100 * e.mean()), rms_pct=100 * rms(e), n=len(d), ethanol_mean_pct=float(100 * ae.mean()), ethanol_rms_pct=100 * rms(ae), ethanol_n=len(a)), {}, raw, [_blanks(v, p, names) for v, p in ((d, f), (a, g))])


def aerojet_nozzle(root):
    """Bartz against the throat heat flux of the Aerojet LOx/RP-1 calorimeter nozzle, clean wall. The limit on the mean was written before the first run."""
    f = "data/validation/aerojet_nozzle_residuals.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    e = 100 * (_col(d, "predicted", f) / _col(d, "measured", f) - 1)
    ok = -13 <= e.mean() <= 35                                      # docs/verification/copper-chamber-tests.md
    return ("VALIDATED-WITH-RESIDUAL" if ok else "FAILED",
            f"throat heat flux of a 13 mm nozzle at 67 to 105 bar, LOx/RP-1, {len(d)} tests, clean wall: {e.mean():+.0f} % in the mean, {e.min():+.0f} to {e.max():+.0f} %, limit -13 to +35 % on the mean. "
            "Low is the unsafe side. The c* efficiency is not given, and 0.95 in place of 1 would put the mean outside", dict(mean_pct=float(e.mean()), n=len(d)))


def roughness_by_angle(root):
    """Roughness curves by print angle against walls by directed energy deposition. Factor of 1.5 and the same rougher side, written before the values were read."""
    f = "data/validation/roughness_by_angle.csv"
    r = _need(root, [f])
    if r:
        return r
    q = _col(read_csv(Path(root) / f), "ratio", f)
    ok = q.min() >= 1 / 1.5 and q.max() <= 1.5                      # docs/verification/roughness-by-angle.md
    return ("VALIDATED-WITH-RESIDUAL" if ok else "FAILED",
            f"roughness curves for powder bed IN718 over measured roughness of walls by laser powder directed energy deposition: {q.min():.2f} to {q.max():.2f} over {len(q)} faces, limit 0.67 to 1.5. "
            "They must not be used for that process. Nothing follows for powder bed IN718, which stays UNVALIDATED", dict(low=float(q.min()), high=float(q.max()), n=len(q)))


def equilibrium(root):
    """CEA against a second equilibrium solver with the thermodynamic data of GRI-Mech 3.0: six propellant pairs and ten blends with water."""
    fs = [f"data/verification/equilibrium_{n}.csv" for n in ("pairs", "water")]
    r = _need(root, fs)
    if r:
        return r
    a, b = (read_csv(Path(root) / f) for f in fs)
    c, t = (100 * max(d[k].abs().max() for d in (a, b)) for k in ("cstar_error", "T_error"))
    raw = [_follows(d, k + "_error", (k, k + "_second"), lambda q, k=k: q[k] / q[k + "_second"] - 1, 2e-6) for d in (a, b) for k in ("cstar", "T")]
    return judge("CROSS-CHECKED" if a.inside.all() and b.inside.all() else "FAILED", f"{len(a)} propellant pairs and {len(b)} blends with water: c* within {c:.2f} %, limit 0.5 %, temperature within {t:.2f} %, limit 1 %",
            dict(cstar_pct=float(c), T_pct=float(t)), dict(second_cstar_pct=c, second_T_pct=t), raw,
            [_blanks(d, f, ("cstar", "cstar_second", "cstar_error", "T", "T_second", "T_error")) for d, f in zip((a, b), fs)])


REGISTRY = (
    Check("wall_fe_matlab", "Wall FE vs MATLAB PDE Toolbox", "cross-code", ("data/verification/wall_cell_bsep_vs_matlab.csv",
          "data/verification/wall_cell_matlab_pde.csv"), wall_fe_vs_matlab),
    Check("wall_fe_solver", "Wall FE: exact slab, mesh convergence, plate", "verification",
          ("docs/verification/wall-2d-conduction.md", "tools/verify_wall2d.py", "tools/verify_wall_fea.py"), wall_fe_solver),
    Check("rpa", "TC-A thermochemistry and Bartz vs RPA", "cross-code", ("data/verification/tca_rpa_crosscheck.csv",),
          rpa_crosscheck),
    Check("bartz_jpl", "Bartz vs JPL TR 32-415 heated-air nozzle", "validation", ("data/validation/bartz_bmg_TR32-415.csv",),
          bartz_jpl),
    Check("ethanol_tube", "Coolant coefficient vs heated ethanol tube (Lopata)", "validation",
          ("data/validation/ethanol_tube_residuals.csv", "docs/verification/ethanol-tube-check.md"), ethanol_tube),
    Check("printed_channel_friction", "Printed-channel friction vs measured water flow", "validation",
          ("data/validation/printed_channel_friction_residuals.csv", "docs/verification/printed-channel-friction.md"), printed_channel_friction),
    Check("coolant_boiling", "Boiling coolant side vs water and ethanol in heated tubes", "validation",
          ("data/validation/coolant_boiling_water.csv", "data/validation/coolant_boiling_ethanol.csv", "docs/verification/coolant-boiling.md"), coolant_boiling),
    Check("structures_checks", "Start-up stress, fatigue strain and printed strength vs finite elements and NASA tests", "cross-code",
          ("data/verification/structures_checks_start.csv", "data/verification/structures_checks_life.csv", "data/verification/structures_checks_printed.csv", "docs/verification/structures-checks.md"), structures_checks),
    Check("copper_chamber_life", "Cyclic wall section vs NASA copper chambers fired to failure", "validation",
          ("data/validation/copper_chamber_life.csv", "docs/verification/copper-chamber-life.md"), copper_chamber_life),
    Check("copper_calorimeter", "Bartz vs NASA LOx/RP-1 copper calorimeter, throat", "validation",
          ("data/validation/copper_calorimeter_residuals.csv", "docs/verification/copper-chamber-tests.md"), copper_calorimeter),
    Check("aerojet_nozzle", "Bartz vs Aerojet LOx/RP-1 calorimeter nozzle, 13 mm throat", "validation",
          ("data/validation/aerojet_nozzle_residuals.csv", "docs/verification/copper-chamber-tests.md"), aerojet_nozzle),
    Check("roughness_by_angle", "Roughness by print angle vs printed walls of another process", "validation",
          ("data/validation/roughness_by_angle.csv", "docs/verification/roughness-by-angle.md"), roughness_by_angle),
    Check("equilibrium", "Propellant pairs and fuel with water vs a second equilibrium solver", "cross-code",
          ("data/verification/equilibrium_pairs.csv", "docs/verification/equilibrium-second-opinion.md"), equilibrium),
    Check("r2s26_steady", "R2S-26 steady blind regen coolant dT", "validation", ("data/validation/r2s26_*_blind.csv",),
          r2s26_steady),
    Check("ipsa_transient", "IPSA transient blind (wall rise)", "validation", ("data/validation/r2s26_ipsa_transient.csv",),
          ipsa_transient),
    Check("transient_model", "Transient model: slab series, steady limit, energy closure", "verification",
          ("tests/test_transient.py",), transient_model),
    Check("tca_steady_limit", "TC-A transient steady limit vs march", "verification",
          ("data/verification/tca_transient_steady_check.csv",), tca_steady_limit),
    Check("manifold_tests", "Manifold network model", "verification", ("tests/test_manifold.py",), manifold_tests),
    Check("manifold_cfd", "Manifold OpenFOAM CFD", "cross-code", ("data/verification/manifold_cfd/",), manifold_cfd),
    Check("coolant_cht", "1-D cooling march vs channel conjugate CFD (TC-A)", "cross-code",
          ("data/verification/coolant_cht_tca_a/", "data/verification/coolant_cht_tca_b/"), coolant_cht),
    Check("gas_side_cfd", "Gas-side 2-D CFD vs JPL measured heat flux", "validation",
          ("data/verification/external_benchmarks/a2_cfd_vs_measured_q.csv", "data/verification/external_benchmarks/tca_b1_barrel_ratio.csv"), gas_side_cfd),
    Check("fast_nozzle", "Fast CFD, nozzle flow vs JPL wall pressures and OpenFOAM", "validation",
          ("data/verification/euler2d/jpl_wall_pressure.csv", "data/verification/euler2d/tca_vs_openfoam.csv"), fast_nozzle),
    Check("fast_gas_wall", "Fast gas-side heat flux vs JPL heated air and RANS", "validation",
          ("data/verification/gas_wall/jpl_stations.csv", "data/verification/gas_wall/b1_tca_summary.csv"), fast_gas_wall),
    Check("fast_cht_sector", "Fast conjugate channel solver vs OpenFOAM", "cross-code", ("data/verification/cht_sector/scalars.csv",), fast_cht_sector),
    Check("fast_coupled", "Fast coupled gas, wall and coolant solve", "cross-code", ("data/verification/cht_sector/coupled_tca_history.csv",), fast_coupled),
    Check("fast_plume", "Fast CFD, first shock of a plume", "validation",
          ("data/validation/plume_shock_residuals_large_block.csv", "data/verification/plume/fast_solver_cone.csv", "docs/verification/plume-cfd.md"), fast_plume),
    Check("nozzle_cfd_A", "Nozzle CFD case A (Cd, sonic line)", "cross-code", (CFD_DIR + "/A_*",), _cfd_group("A")),
    Check("nozzle_cfd_A2", "Nozzle CFD case A2 (JPL runs 275, 262)", "cross-code", (CFD_DIR + "/A2_*",), _cfd_group("A2")),
    Check("nozzle_cfd_B", "Nozzle CFD case B (performance, separation)", "cross-code", (CFD_DIR + "/B_*",), _cfd_group("B")),
    Check("abaqus", "Abaqus wall cell", "cross-code", ("abaqus/wall_cell/", "data/verification/wall_cell_bsep_vs_abaqus.csv"), abaqus),
    Check("abaqus_3d", "Abaqus 3-D sector, elastic-plastic thermal cycle", "cross-code",
          ("abaqus/sector3d/", "data/verification/abaqus3d_sector_steady.csv", "data/verification/abaqus3d_sector_r2_fires.csv"),
          abaqus_3d),
    Check("aerojet_bartz", "Bartz vs Aerojet LOX/ethanol calorimeter", "validation",
          ("data/validation/bartz_aerojet_ethanol_residuals.csv", "docs/models/heat-gas-side.md"), aerojet_bartz),
    Check("swirl_cd", "Swirl injector Cd vs Ahn & Lee, Kenny, E4", "validation",
          ("data/verification/injector_cfd/caseA_cd_residuals.csv", "data/validation/injector_swirl_kenny_residuals.csv",
           "data/validation/injector_swirl_e4_cda.csv"), swirl_cd),
    Check("swirl_angle", "Swirl spray cone angle vs Ahn & Lee, Kenny", "validation",
          ("data/verification/injector_cfd/caseA_cone_angle_residuals.csv",
           "data/validation/injector_swirl_kenny_residuals.csv"), swirl_angle),
    Check("injector_cstar", "Predicted c* efficiency of the swirl-coax injector vs E4", "validation",
          ("data/validation/injector_cstar_e4.csv",), injector_cstar),
    Check("injector_cfd", "Injector VOF CFD and FJSPH sheet", "cross-code", ("data/verification/injector_cfd/",),
          injector_cfd),
)


# wiki page of each check, under docs/
PAGES = {"wall_fe_matlab": "docs/verification/wall-2d-conduction.md", "wall_fe_solver": "docs/verification/wall-2d-conduction.md",
         "rpa": "docs/verification/tca-rpa-crosscheck.md", "bartz_jpl": "docs/models/heat-gas-side.md",
         "r2s26_steady": "docs/models/design-report.md", "ipsa_transient": "docs/verification/registry.md",
         "transient_model": "docs/models/transient-regen.md", "tca_steady_limit": "docs/models/transient-regen.md",
         "manifold_tests": "docs/verification/manifold-distribution.md", "manifold_cfd": "docs/verification/manifold-cfd-results.md",
         "coolant_cht": "docs/verification/coolant-cht.md", "gas_side_cfd": "docs/verification/gas-side-cfd.md",
         "nozzle_cfd_A": "docs/verification/nozzle-cfd.md", "nozzle_cfd_A2": "docs/verification/nozzle-cfd.md",
         "nozzle_cfd_B": "docs/verification/nozzle-cfd.md", "abaqus": "docs/verification/abaqus-wall-cell.md",
         "abaqus_3d": "docs/verification/abaqus-3d-sector.md", "aerojet_bartz": "docs/models/heat-gas-side.md",
         "swirl_cd": "docs/verification/injector-cfd.md", "swirl_angle": "docs/verification/injector-cfd.md",
         "injector_cstar": "docs/models/injector-cstar-model.md", "injector_cfd": "docs/verification/injector-cfd.md",
         "printed_channel_friction": "docs/verification/printed-channel-friction.md", "copper_calorimeter": "docs/verification/copper-chamber-tests.md",
         "ethanol_tube": "docs/verification/ethanol-tube-check.md", "coolant_boiling": "docs/verification/coolant-boiling.md",
         "structures_checks": "docs/verification/structures-checks.md", "copper_chamber_life": "docs/verification/copper-chamber-life.md",
         "fast_cht_sector": "docs/models/fast-cht-sector.md", "fast_coupled": "docs/models/fast-coupled.md", "fast_gas_wall": "docs/verification/gas-wall-validation.md",
         "fast_nozzle": "docs/models/fast-cfd.md", "fast_plume": "docs/verification/plume-cfd.md", "aerojet_nozzle": "docs/verification/copper-chamber-tests.md",
         "roughness_by_angle": "docs/verification/roughness-by-angle.md", "equilibrium": "docs/verification/equilibrium-second-opinion.md"}


def run_all(root=ROOT):
    """List of dicts: id, title, kind, status, headline, sources, doc, details. A check that stops on its data reads FAILED with the reason, and
    the other checks still run."""
    out = []
    for c in REGISTRY:
        try:
            s, h, d = c.compute(root)
        except Exception as e:  # noqa: BLE001  the row says what stopped it
            s, h, d = "FAILED", f"the check stopped: {type(e).__name__}: {e}", {"error": type(e).__name__}
        out.append(dict(id=c.id, title=c.title, kind=c.kind, status=s, headline=h, sources="; ".join(c.sources), doc=PAGES[c.id], details=d))
    return out + outside_rows(root)


def outside_rows(root=ROOT):
    """One row per comparison kept by `bsep outside --record`."""
    from bsep_sim.validation import outside
    out = []
    for p in sorted((Path(root) / outside.RECORDS).glob("*.json")):
        s, h, d = outside.registry_row(p)
        out.append(dict(id=f"outside_{one_line(p.stem, 60)}", title=f"Outside result: {one_line(d.get('kind', 'not readable'), 40)}, {one_line(p.stem, 60)}", kind="validation" if d.get("measured") else "cross-code", status=s, headline=h,
                        sources=f"{outside.RECORDS}/{p.name}", doc="docs/verification/outside-results.md", details=d))
    return out


NO_FILES = ("The checks compare with files that are in the repository and not in an installed wheel, so they are all PENDING here. "
            "Clone https://github.com/HyPower-Bristol/BSEP-Sim and run `bsep verify` there.")


def no_files(root=ROOT) -> bool:
    return not (Path(root) / "data/verification").is_dir()


def to_markdown(rows):
    lines = ["| id | title | kind | status | headline | page |", "|---|---|---|---|---|---|"]
    lines += ["| " + " | ".join(markdown_cell(r[k]) for k in ("id", "title", "kind", "status", "headline", "doc")) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def to_text(rows):
    w = max(len(r["id"]) for r in rows)
    ws = max(len(r["status"]) for r in rows)
    return "\n".join(f"{r['id']:<{w}}  {r['status']:<{ws}}  {r['headline']}" for r in rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bsep verify", description="Verification/validation registry.")
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--md", type=Path)
    ap.add_argument("--strict", action="store_true", help="exit 3 also when an entry is PENDING or BLOCKED")
    a = ap.parse_args(argv)
    rows = run_all()
    print(to_text(rows))
    if no_files():
        print("\n" + NO_FILES)
    if a.csv:
        pd.DataFrame([{k: csv_cell(v) for k, v in r.items() if k != "details"} for r in rows]).to_csv(a.csv, index=False)
    if a.md:
        a.md.write_text(to_markdown(rows), encoding="utf-8")
    from bsep_sim.cli import verdict_code
    return verdict_code([r["id"] for r in rows if r["status"] == "FAILED"], [r["id"] for r in rows if r["status"] in ("PENDING", "BLOCKED")], a.strict)


if __name__ == "__main__":
    raise SystemExit(main())
