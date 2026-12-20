# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ingest and compare the nozzle CFD results returned by the Windows OpenFOAM runs.

Schema: docs/verification/nozzle-cfd.md. Files in data/verification/nozzle_cfd/ per case: {case}_wall.csv,
{case}_scalars.csv, {case}_centreline.csv. `compare()` joins the scalars and wall profiles with the blind BSEP predictions
(data/verification/nozzle_cfd_bsep_predictions.csv) and the JPL TR 32-415 measurements, and writes
data/verification/nozzle_cfd_comparison.csv. Mesh change is reported, never converted to an uncertainty.
`python -m bsep_sim.validation.cfd_ingest [--dir DIR] [--out PATH]`.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

from bsep_sim.validation.registry import read_csv

ROOT = Path(__file__).resolve().parents[2]
CFD_DIR = ROOT / "data" / "verification" / "nozzle_cfd"
PRED = "data/verification/nozzle_cfd_bsep_predictions.csv"
JPL = "data/extracted/hotgas/back_massier_gier1965_TR32-415_"
OUT = "data/verification/nozzle_cfd_comparison.csv"
MESHES = ("coarse", "fine")
CASES = ("A_250psia", "A_75psia", "A2_run275", "A2_run262", "B_eq_adiabatic", "B_eq_isothermal", "B_fr_adiabatic",
         "B_sweep_10bar", "B_sweep_20bar", "B_sweep_30bar", "B_sweep_40bar")
UNITS = {"Cd": ("-",), "sonic_line_xi_over_rth": ("-",), "mdot_kg_s": ("kg/s",), "thrust_N": ("N",), "Cf": ("-",),
         "Isp_s": ("s",), "x_sep_m": ("m",), "p_sep_over_pa": ("-",), "mach_disk_x_over_De": ("-",),
         "mach_disk_d_over_De": ("-",), "first_cell_length_over_De": ("-",), "x_u50_over_De": ("-",),
         "theta_in": ("m", "in"), "delta_star_in": ("m", "in")}
WALL = (("x_m", "p_over_p0"), ("q_w_W_m2", "T_w_K"))
CENTRE = ("x_m", "mach", "p_Pa", "T_K")
# CFD case -> (prediction case, condition in the predictions file); A2 has no blind BSEP prediction
PRED_CASE = {"A_250psia": ("A", "p_t 250 psia"), "A_75psia": ("A", "p_t 75 psia"),
             **{c: ("B", "p0 59.35 bar") for c in ("B_eq_adiabatic", "B_eq_isothermal")},
             "B_fr_adiabatic": ("B", "p0 59.35 bar frozen"),
             **{f"B_sweep_{n}bar": ("B", f"p0 {n}.00 bar") for n in (10, 20, 30, 40)}}
# CFD scalar -> [(row label, prediction quantity)]
PRED_Q = {"Cd": [("Cd", "Cd")], "sonic_line_xi_over_rth": [("sonic_line_xi_over_rth", "sonic_line_offset_xi_over_rth")],
          "mdot_kg_s": [("mdot_kg_s", "mdot_ideal_kg_s")],
          "Cf": [("Cf", "Cf_full_flow_1D"), ("Cf|x_lambda", "Cf_full_flow_x_lambda")],
          "Isp_s": [("Isp_s", "Isp_full_flow_1D_s")]}
COLS = ["case", "quantity", "cfd_fine", "cfd_coarse", "mesh_change_pct", "bsep", "measured", "cfd_vs_bsep_pct",
        "cfd_vs_meas_pct"]
BTU_S_IN2_TO_W_M2 = 1055.05585262 / 0.0254 ** 2
IN = 0.0254


def _check_case(case):
    if case not in CASES:
        raise ValueError(f"unknown case {case!r}; expected one of {CASES}")


def _path(case, kind, cfd_dir):
    _check_case(case)
    return Path(cfd_dir) / f"{case}_{kind}.csv"


def _read(path, required, optional=()):
    d = read_csv(path)
    d = d.rename(columns=lambda c: str(c).strip())
    miss = [c for c in required if c not in d.columns]
    extra = [c for c in d.columns if c not in (*required, *optional)]
    if miss or extra:
        raise ValueError(f"{path}: missing columns {miss}, unexpected columns {extra}; expected {list(required)} "
                         f"(+ optional {list(optional)})")
    if d.empty:
        raise ValueError(f"{path}: no rows")
    return d


def _numeric(d, cols, path, optional=()):
    for c in cols:
        d[c] = pd.to_numeric(d[c], errors="raise")
        if c not in optional and not np.isfinite(d[c]).all():
            raise ValueError(f"{path}: column {c!r} has non-finite values")
        if c in optional and np.isinf(d[c]).any():
            raise ValueError(f"{path}: column {c!r} has infinite values")


def _increasing(d, path):
    if not (np.diff(d["x_m"].to_numpy()) > 0).all():
        raise ValueError(f"{path}: x_m must be strictly increasing")


def available(case, cfd_dir=CFD_DIR):
    """True if any of the case's three files exists."""
    return any(_path(case, k, cfd_dir).exists() for k in ("wall", "scalars", "centreline"))


def load_scalars(case, cfd_dir=CFD_DIR):
    p = _path(case, "scalars", cfd_dir)
    d = _read(p, ("quantity", "value", "unit", "mesh"))
    for c in ("quantity", "unit", "mesh"):
        d[c] = d[c].astype(str).str.strip()
    bad = sorted(set(d.quantity) - set(UNITS))
    if bad:
        raise ValueError(f"{p}: unknown quantity {bad}; expected {sorted(UNITS)}")
    bad = sorted(set(d.mesh) - set(MESHES))
    if bad:
        raise ValueError(f"{p}: mesh must be one of {MESHES}, got {bad}")
    _numeric(d, ["value"], p)
    for q, u in zip(d.quantity, d.unit):
        if u not in UNITS[q]:
            raise ValueError(f"{p}: {q} unit {u!r}, expected one of {UNITS[q]}")
    dup = d[d.duplicated(["quantity", "mesh"], keep=False)]
    if len(dup):
        raise ValueError(f"{p}: duplicate (quantity, mesh): {sorted(set(zip(dup.quantity, dup.mesh)))}")
    return d


def load_wall(case, cfd_dir=CFD_DIR):
    p = _path(case, "wall", cfd_dir)
    d = _read(p, WALL[0], WALL[1])
    _numeric(d, [*WALL[0], *[c for c in WALL[1] if c in d.columns]], p, optional=WALL[1])
    _increasing(d, p)
    if (d.p_over_p0 <= 0).any():
        raise ValueError(f"{p}: p_over_p0 must be > 0")
    return d


def load_centreline(case, cfd_dir=CFD_DIR):
    p = _path(case, "centreline", cfd_dir)
    d = _read(p, CENTRE)
    _numeric(d, list(CENTRE), p)
    _increasing(d, p)
    if (d.mach < 0).any() or (d.p_Pa <= 0).any() or (d.T_K <= 0).any():
        raise ValueError(f"{p}: need mach >= 0, p_Pa > 0, T_K > 0")
    return d


def _pct(a, b):
    return 100.0 * (a / b - 1.0) if np.isfinite(a) and np.isfinite(b) and b != 0 else np.nan


def _row(case, quantity, fine=np.nan, coarse=np.nan, bsep=np.nan, measured=np.nan):
    return dict(case=case, quantity=quantity, cfd_fine=fine, cfd_coarse=coarse, mesh_change_pct=_pct(fine, coarse),
                bsep=bsep, measured=measured, cfd_vs_bsep_pct=_pct(fine, bsep), cfd_vs_meas_pct=_pct(fine, measured))


def _predictions(root):
    p = Path(root) / PRED
    d = read_csv(p)
    need = {"case", "quantity", "condition", "value", "note"}
    if not need <= set(d.columns):
        raise ValueError(f"{p}: expected columns {sorted(need)}")
    return d


def _bsep(pred, case):
    """{prediction quantity: (value, note)} for the case's condition; empty when no blind prediction exists."""
    if case not in PRED_CASE:
        return {}
    pc, cond = PRED_CASE[case]
    s = pred[(pred.case == pc) & (pred.condition == cond)]
    return {q: (float(v), str(n)) for q, v, n in zip(s.quantity, s.value, s.note)}


def _scalar_rows(case, d, bsep):
    out = []
    for q in d.quantity.unique():
        g = d[d.quantity == q].set_index("mesh").value
        fine, coarse = g.get("fine", np.nan), g.get("coarse", np.nan)
        if q in PRED_Q:
            for lab, pq in PRED_Q[q]:
                out.append(_row(case, lab, fine, coarse, bsep.get(pq, (np.nan,))[0]))
        elif q in ("x_sep_m", "p_sep_over_pa"):
            for pq, (v, note) in bsep.items():
                if not pq.startswith("separation_"):
                    continue
                crit = pq.removeprefix("separation_")
                if q == "x_sep_m":
                    b = v / 1e3
                else:
                    m = re.search(r"p_sep/p_a ([\d.]+)", note)
                    b = float(m[1]) if m and np.isfinite(v) else np.nan
                out.append(_row(case, f"{q}|{crit}", fine, coarse, b))
        else:
            out.append(_row(case, q, fine, coarse))
    return out


def _jpl_wall_rows(case, w, root):
    m = re.fullmatch(r"A2_run(\d+)", case)
    if not m:
        return []
    run = int(m[1])
    geo = pd.read_csv(Path(root) / (JPL + "geometry.csv"), comment="#")
    geo = geo[geo["section"] == "scalar"].set_index("quantity")["value"]
    L, zt = float(geo["axial_length_L"]), float(geo["throat_axial_station_derived"])
    x = lambda zl: (zl * L - zt) * IN
    xs = w.x_m.to_numpy()
    out = []
    pw = read_csv(Path(root) / (JPL + "wall_pressure.csv"))
    for _, r in pw[pw.run == run].dropna(subset=["p_over_pt"]).iterrows():
        xm = x(r.z_over_L)
        if xs[0] <= xm <= xs[-1]:
            out.append(_row(case, f"p_over_p0@tap{int(r.tap)}", float(np.interp(xm, xs, w.p_over_p0)),
                            measured=float(r.p_over_pt)))
    if "q_w_W_m2" in w and w.q_w_W_m2.notna().any():
        ht = read_csv(Path(root) / (JPL + "heat_transfer.csv"))
        wq = w.dropna(subset=["q_w_W_m2"])
        for _, r in ht[ht.run == run].dropna(subset=["q_w_BTU_per_sec_in2"]).iterrows():
            xm = x(r.z_over_L)
            if wq.x_m.iloc[0] <= xm <= wq.x_m.iloc[-1]:
                out.append(_row(case, f"q_w@{r.plug}", float(np.interp(xm, wq.x_m, wq.q_w_W_m2)),
                                measured=float(r.q_w_BTU_per_sec_in2) * BTU_S_IN2_TO_W_M2))
    return out


def compare(cfd_dir=CFD_DIR, root=ROOT, cases=None):
    """Comparison table for every case with files in cfd_dir (or the given cases). Case files that are absent are skipped;
    files that are present and malformed raise."""
    pred = _predictions(root)
    rows = []
    for case in cases or CASES:
        if not available(case, cfd_dir):
            continue
        if _path(case, "scalars", cfd_dir).exists():
            rows += _scalar_rows(case, load_scalars(case, cfd_dir), _bsep(pred, case))
        if _path(case, "wall", cfd_dir).exists():
            rows += _jpl_wall_rows(case, load_wall(case, cfd_dir), root)
        if _path(case, "centreline", cfd_dir).exists():
            load_centreline(case, cfd_dir)
    return pd.DataFrame(rows, columns=COLS)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate and compare nozzle CFD results.")
    ap.add_argument("--dir", type=Path, default=CFD_DIR)
    ap.add_argument("--out", type=Path, default=ROOT / OUT)
    a = ap.parse_args(argv)
    df = compare(a.dir)
    df.to_csv(a.out, index=False)
    print(f"{len(df)} rows, {df.case.nunique()} cases -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
