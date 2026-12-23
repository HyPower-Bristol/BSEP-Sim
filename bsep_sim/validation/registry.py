# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verification / validation registry: one entry per cross-check, status read from the data files and test files.

Statuses: VERIFIED (solves its equations right: analytic / test-locked), VALIDATED-WITH-RESIDUAL (compared with measurement,
residual reported as the data give it), CROSS-CHECKED (agrees with an independent code), PENDING (files absent), BLOCKED,
FAILED (compared with measurement and does no better than a fixed assumed value, or a compared quantity is outside the limit written
before the comparison. The headline names it: that quantity is not for design use).
Nothing here computes physics or sets an uncertainty: headlines are statistics of residual columns already in the files.
`python -m bsep_sim.validation.registry [--csv PATH] [--md PATH]`.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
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


def _tests(root, rel, names, headline):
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
    return ("CROSS-CHECKED", f"max |dT| {dT.max():.2f} K, max |dMises| {dM.max():.2f} % (n={len(d)})",
            dict(max_abs_dT_K=float(dT.max()), max_abs_dMises_pct=float(dM.max()), n=len(d), per_station=per))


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
    return ("VERIFIED", f"slab {slab[1]} vs exact {slab[2]} K; mesh 24/48/96 {m[0]}/{m[1]}/{m[2]} K; plate {plate[1]} vs "
            f"{plate[2]} MPa (doc-cited, no test locks them)", det)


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
    return ("CROSS-CHECKED", f"thermochem max |diff| {t['diff'].abs().max():.3f} %; Bartz h/q max |diff| "
            f"{b['diff'].abs().max():.1f} % (RPA vs BSEP)",
            dict(thermochem_max_abs_pct=float(t["diff"].abs().max()), thermochem=dict(zip(t.quantity, t["diff"])),
                 bartz_max_abs_pct=float(b["diff"].abs().max()), bartz=dict(zip(b.quantity, b["diff"]))))


def bartz_jpl(root):
    f = "data/validation/bartz_bmg_TR32-415.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    for c in ("ratio", "region", "p_t_psia"):
        _col(d, c, f)
    d = d.dropna(subset=["ratio"])
    reg = d.groupby("region").ratio.agg(["median", "size"])
    band = pd.Series({n: d[(d.p_t_psia >= lo) & (d.p_t_psia < hi)].ratio.median() for n, lo, hi in P_BANDS})
    nb = {n: int(((d.p_t_psia >= lo) & (d.p_t_psia < hi)).sum()) for n, lo, hi in P_BANDS}
    grid = {rg: {n: float(g[(g.p_t_psia >= lo) & (g.p_t_psia < hi)].ratio.median()) for n, lo, hi in P_BANDS}
            for rg, g in d.groupby("region")}
    head = ("median q_pred/q_meas by region " + ", ".join(f"{k} {v:.2f}" for k, v in reg["median"].items())
            + "; by p_t (psia) " + ", ".join(f"{k} {v:.2f}" for k, v in band.items()) + f" (n={len(d)})")
    return ("VALIDATED-WITH-RESIDUAL", head,
            dict(median_by_region=reg["median"].to_dict(), n_by_region=reg["size"].to_dict(),
                 median_by_band=band.to_dict(), n_by_band=nb, median_region_x_band=grid, n=len(d)))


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
            f"; t90 pred/meas {(d.pred_t90 / d.meas_t90).min():.2f}-{(d.pred_t90 / d.meas_t90).max():.2f}")
    return "VALIDATED-WITH-RESIDUAL", head, dict(ratio_min=float(ratio.min()), ratio_max=float(ratio.max()), n=len(d),
                                                 by_t0_mode={k: dict(v) for k, v in by.to_dict("index").items()})


def transient_model(root):
    return _tests(root, "tests/test_transient.py",
                  ["test_flux_step_matches_slab_series", "test_steady_limit_matches_march", "test_energy_closure_steady"],
                  "tests: slab series, steady limit vs march, energy closure (test_flux_step_matches_slab_series, "
                  "test_steady_limit_matches_march, test_energy_closure_steady)")


def tca_steady_limit(root):
    f = "data/verification/tca_transient_steady_check.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    _col(d, "max_abs_dT_wg", f)
    last = d.sort_values("t").groupby("scale").tail(1)
    per = {float(s): dict(t=float(t), max_abs_dT_wg_K=float(v)) for s, t, v in zip(last.scale, last.t, last.max_abs_dT_wg)}
    return ("CROSS-CHECKED", "max |dT_wg| at last time: " + ", ".join(
        f"scale {s:g} {v['max_abs_dT_wg_K']:.2f} K (t={v['t']:g} s)" for s, v in per.items()), dict(per_scale=per))


def manifold_tests(root):
    return _tests(root, "tests/test_manifold.py",
                  ["test_large_headers_give_uniform_flow", "test_symmetric_ports_symmetric_flow",
                   "test_ring_walk_mirror_symmetry", "test_smaller_header_more_maldistribution", "test_ring_input_checks"],
                  "tests: uniform flow, symmetry, mirror symmetry, maldistribution trend, input checks")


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
        return "PENDING", head + "; fine mesh not yet returned, mesh change unknown", {"meshes": meshes}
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
        tail = (f"; pressure: CFD port-to-outlet total dp {min(r0, r1):+.1f} to {max(r0, r1):+.1f} % vs the blind BSEP run, which left out "
                f"the exit head (K_out 0 where a static-pressure outlet needs 1), {min(fix):+.1f} to {max(fix):+.1f} % with it. "
                f"{word} (hand/CFD {', '.join(f'{c.ratio:.3f}' for c in bare)}) left out the "
                "sharp-entry loss downstream of the inlet plane and the velocity-profile factor; with both, "
                f"{', '.join(f'{c.ratio:.3f}' for c in full)}. The CFD did not meet its convergence criterion")
    return "CROSS-CHECKED", head + f" (flow split){tail}; meshes {', '.join(meshes)}", det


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
    bartz = dict(SA=float(_col(band, "ratio_SA_T0", fs[1]).mean()), SST=float(_col(band, "ratio_SST_T0", fs[1]).mean()))
    part = "; ".join(f"{m} " + ", ".join(f"{g} {med[m, g]:+.0f} %" for g in ("convergent", "throat", "divergent")) for m in ("SA", "SST"))
    return ("VALIDATED-WITH-RESIDUAL", f"RANS vs JPL TR 32-415 heat flux, heated air, hold-out runs {', '.join(str(k) for k in sorted(q.run.unique()))}, coarse mesh, median by region: {part} "
            f"(n={n['SA']} each). Burnt gas has no measurement: TC-A barrel h/Bartz 1957 {bartz['SA']:.2f} (SA), {bartz['SST']:.2f} (SST). The runs before 2026-12-16 stay withdrawn",
            dict(median_pct={m: {g: float(med[m, g]) for g in ("convergent", "throat", "divergent")} for m in ("SA", "SST")}, n=int(n["SA"]), barrel_over_bartz=bartz))


def fast_nozzle(root):
    fs = ["data/verification/euler2d/jpl_wall_pressure.csv", "data/verification/euler2d/tca_vs_openfoam.csv"]
    r = _need(root, fs)
    if r:
        return r
    d, o = (read_csv(Path(root) / f) for f in fs)
    v = _col(d, "residual_same_z", fs[0]).dropna()
    rel = 100 * _col(o.set_index("quantity"), "fine_over_of_mean_minus_1", fs[1])
    rms = float((v ** 2).mean() ** 0.5)
    return ("VALIDATED-WITH-RESIDUAL", f"wall p/p_t vs JPL TR 32-415 taps, fine: rms {rms:.4f}, mean {v.mean():+.4f}, max {v.abs().max():.4f} (n={len(v)}); "
            f"vs OpenFOAM: mass flow {rel['mdot']:+.1f} %, vacuum thrust {rel['thrust_vac']:+.1f} %, mean exit pressure {rel['p_exit_mean']:+.1f} % (no boundary layer in the fast solver)",
            dict(rms=rms, mean=float(v.mean()), max=float(v.abs().max()), n=len(v), vs_openfoam_pct=rel.to_dict()))


def fast_gas_wall(root):
    fs = ["data/verification/gas_wall/jpl_stations.csv", "data/verification/gas_wall/b1_tca_summary.csv"]
    r = _need(root, fs)
    if r:
        return r
    d, b = (read_csv(Path(root) / f) for f in fs)
    v = 100 * _col(d, "diff_euler", fs[0]).dropna()
    region = v.groupby(d.region).mean()
    b = b[b.edge == "euler fast"].set_index(["band", "reference"]).mean_diff
    rans = {f"{band} {m}": float(100 * b[band, m]) for band in ("barrel", "all faces") for m in ("SA", "SST")}
    return ("VALIDATED-WITH-RESIDUAL", f"q_pred/q_meas - 1 vs JPL TR 32-415, heated air: mean {v.mean():+.0f} %, mean absolute {v.abs().mean():.0f} % (n={len(v)}), "
            + ", ".join(f"{k} {x:+.0f} %" for k, x in region.items())
            + f". Burnt gas has no measurement: vs archived RANS (SA / SST) barrel {rans['barrel SA']:+.0f} / {rans['barrel SST']:+.0f} %, "
              f"all faces {rans['all faces SA']:+.0f} / {rans['all faces SST']:+.0f} %",
            dict(mean_pct=float(v.mean()), mae_pct=float(v.abs().mean()), n=len(v), mean_pct_by_region=region.to_dict(), vs_rans_pct=rans))


def fast_cht_sector(root):
    f = "data/verification/cht_sector/scalars.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    dT = _col(d, "d_T_wg_max", f)
    q = 100 * (_col(d, "Q_hot_code", f) / _col(d, "Q_hot_cfd", f) - 1)
    dp, fl = _col(d, "d_dp_pct", f), _col(d, "d_T_floor_max", f)
    return ("CROSS-CHECKED", f"vs archived channel CHT ({len(d)} runs, same inputs, turbulent Prandtl number 0.85): peak hot wall {dT.min():+.0f} to {dT.max():+.0f} K, "
            f"hot-face heat {q.min():+.1f} to {q.max():+.1f} %, pressure drop {dp.min():+.1f} to {dp.max():+.1f} %; "
            f"highest channel floor {fl.min():+.0f} to {fl.max():+.0f} K is the weak part. No measurement",
            dict(d_T_wg_max_K=dT.tolist(), d_Q_hot_pct=q.tolist(), d_dp_pct=dp.tolist(), d_T_floor_max_K=fl.tolist(), cases=(d.case + " " + d.mesh).tolist()))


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
        return status, f"{len(have)}/{len(cases)} cases; " + "; ".join(parts), dict(cases=have, missing=sorted(set(cases) - set(have)))
    return fn


def abaqus(root):
    f = "data/verification/wall_cell_bsep_vs_abaqus.csv"
    r = _need(root, [f])
    if r:
        return ("BLOCKED", "no Abaqus result: decks in abaqus/wall_cell/ (run.bat on a licensed host)",
                {"decks": "abaqus/wall_cell/", "substitute": "wall_fe_matlab"})
    d = read_csv(Path(root) / f)
    dT, dm = _col(d, "dT_K", f).abs().max(), _col(d, "dMises_pct", f).abs().max()
    return ("CROSS-CHECKED", f"Abaqus 2026 HF5 (university engineering desktop) vs BSEP wall FE: max |dT| {dT:.2f} K, "
            f"max |dMises| {dm:.2f} % (n={len(d)}, 3 TC-A stations + plate)",
            {"max_abs_dT_K": float(dT), "max_abs_dMises_pct": float(dm), "n": int(len(d))})


def abaqus_3d(root):
    fs = ["data/verification/abaqus3d_sector_steady.csv", "data/verification/abaqus3d_sector_r2_fires.csv",
          "data/verification/wall_cell_bsep_vs_abaqus.csv"]
    r = _need(root, fs)
    if r:
        return r
    s, c, w = (read_csv(Path(root) / f) for f in fs)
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
    return ("CROSS-CHECKED",
            f"Abaqus 3-D sector vs 2-D cell at the throat hot face: dT {dT:+.1f} K, elastic Mises {dM:+.0f} %; "
            f"m vs f mesh max |dPEEQ| {mf:.1f} %. Corrected run (side faces tied), wide R2, fire 3 plastic strain range "
            f"{rng['channel_centre']:.2f} % (channel centre), {rng['worst_hot_face']:.2f} % (worst rib point); "
            f"net hoop drift {drift:+.3f} %/fire. No independent cyclic reference and no IN718 LCF data above 760 C",
            {"dT_K": dT, "dMises_pct": dM, "mesh_m_vs_f_max_pct": mf, "range_pct": rng, "worst_point_hoop_drift_pct_per_fire": drift})


def aerojet_bartz(root):
    f = "data/validation/bartz_aerojet_ethanol_residuals.csv"
    r = _need(root, [f])
    if r:
        return r
    d = read_csv(Path(root) / f)
    dev = _col(d, "dev_base", f).dropna()
    d = d.loc[dev.index]
    reg = d.groupby("region").dev_base.median()
    return ("VALIDATED-WITH-RESIDUAL", f"q_pred/q_meas - 1: median {dev.median():+.3f}, 10-90 % {dev.quantile(0.1):+.3f} to "
            f"{dev.quantile(0.9):+.3f}, full range {dev.min():+.3f} to {dev.max():+.2f} "
            f"({int((dev > 2).sum())} rows >+2, regions {sorted(d.region[dev > 2].unique())}, q_meas <= "
            f"{d.q_meas_MW_m2[dev > 2].max():.2f} MW/m2) (n={len(dev)}); median " + ", ".join(f"{k} {v:+.3f}" for k, v in reg.items()),
            dict(median=float(dev.median()), min=float(dev.min()), max=float(dev.max()), n=int(len(dev)),
                 median_by_region=reg.to_dict(), dataset=sorted(d.dataset.unique())))


def swirl_cd(root):
    fk, fa, fe = ("data/validation/injector_swirl_kenny_residuals.csv",
                  "data/verification/injector_cfd/caseA_cd_residuals.csv", "data/validation/injector_swirl_e4_cda.csv")
    r = _need(root, [fk, fa, fe])
    if r:
        return r
    k = read_csv(Path(root) / fk)
    k = k[(k.n == 3) & (k.Pc_MPa == k.Pc_MPa.min())]
    a = read_csv(Path(root) / fa).dropna(subset=["residual_pct"])
    e = read_csv(Path(root) / fe)
    e = e[e.scored.astype(str) == "True"]
    ai, af = a[a.model == "inviscid"].residual_pct, a[a.model == "friction"].residual_pct
    kf = float(_col(k, "Cd_resid_pct", fk)[k.model == "friction"].iloc[0])
    return ("VALIDATED-WITH-RESIDUAL",
            f"Cd over-predicted: Ahn & Lee inviscid {ai.min():+.0f} to {ai.max():+.0f} %, friction {af.min():+.0f} to "
            f"{af.max():+.0f} %; Kenny n=3 friction {kf:+.1f} %; E4 CdA friction mean {e.resid_friction_pct.mean():+.1f} % "
            f"(n={len(e)}); no fix (closed-swirler loss term not sourced)",
            dict(ahn_inviscid=ai.tolist(), ahn_friction=af.tolist(), kenny_friction=kf,
                 e4_friction=e.resid_friction_pct.tolist()))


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
    return ("VALIDATED-WITH-RESIDUAL",
            f"full cone angle, free-surface formula: Ahn & Lee {a.residual_deg.min():+.0f} to {a.residual_deg.max():+.0f} deg, "
            f"Kenny {k.angle_resid_deg:+.1f}; exit angle (Yoon & Ahn Eq 8): Ahn & Lee {a[ex[0]].min():+.1f} to "
            f"{a[ex[0]].max():+.1f}, Kenny {k.angle_exit_resid_deg:+.1f} (chosen after Ahn & Lee seen; not blind)",
            dict(ahn_free=a.residual_deg.tolist(), ahn_exit=a[ex[0]].tolist(), kenny_free=float(k.angle_resid_deg),
                 kenny_exit=float(k.angle_exit_resid_deg)))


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
            f"{d.eta_meas.min():.3f} to {d.eta_meas.max():.3f}, residual {res.min():+.1f} to {res.max():+.1f} points; a fixed "
            f"{ETA_ASSUMED:g} misses by {base.abs().mean():.1f}")
    return ("FAILED" if failed else "VALIDATED-WITH-RESIDUAL",
            head + ("; the model adds no information, not for design use" if failed else ""),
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
        status, head, det = self.fn(root)
        if status not in STATUSES:
            raise ValueError(f"{self.id}: bad status {status!r}")
        return status, head, det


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
            f"Line Ra, not the kind of Eq 9: {med['Ra_line']:.2f}. Laser powder DED channels, water", dict(median=med, n=len(built), below_limit=len(low)))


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


REGISTRY = (
    Check("wall_fe_matlab", "Wall FE vs MATLAB PDE Toolbox", "cross-code", ("data/verification/wall_cell_bsep_vs_matlab.csv",
          "data/verification/wall_cell_matlab_pde.csv"), wall_fe_vs_matlab),
    Check("wall_fe_solver", "Wall FE: exact slab, mesh convergence, plate", "verification",
          ("docs/verification/wall-2d-conduction.md", "tools/verify_wall2d.py", "tools/verify_wall_fea.py"), wall_fe_solver),
    Check("rpa", "TC-A thermochemistry and Bartz vs RPA", "cross-code", ("data/verification/tca_rpa_crosscheck.csv",),
          rpa_crosscheck),
    Check("bartz_jpl", "Bartz vs JPL TR 32-415 heated-air nozzle", "validation", ("data/validation/bartz_bmg_TR32-415.csv",),
          bartz_jpl),
    Check("printed_channel_friction", "Printed-channel friction vs measured water flow", "validation",
          ("data/validation/printed_channel_friction_residuals.csv", "docs/verification/printed-channel-friction.md"), printed_channel_friction),
    Check("copper_calorimeter", "Bartz vs NASA LOx/RP-1 copper calorimeter, throat", "validation",
          ("data/validation/copper_calorimeter_residuals.csv", "docs/verification/copper-chamber-tests.md"), copper_calorimeter),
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


def run_all(root=ROOT):
    """List of dicts: id, title, kind, status, headline, sources, details."""
    out = []
    for c in REGISTRY:
        s, h, d = c.compute(root)
        out.append(dict(id=c.id, title=c.title, kind=c.kind, status=s, headline=h, sources="; ".join(c.sources), details=d))
    return out + outside_rows(root)


def outside_rows(root=ROOT):
    """One row per comparison kept by `bsep outside --record`."""
    from bsep_sim.validation import outside
    out = []
    for p in sorted((Path(root) / outside.RECORDS).glob("*.json")):
        s, h, d = outside.registry_row(p)
        out.append(dict(id=f"outside_{one_line(p.stem, 60)}", title=f"Outside result: {one_line(d.get('kind', 'not readable'), 40)}, {one_line(p.stem, 60)}", kind="validation" if d.get("measured") else "cross-code", status=s, headline=h,
                        sources=f"{outside.RECORDS}/{p.name}", details=d))
    return out


NO_FILES = ("The checks compare with files that are in the repository and not in an installed wheel, so they are all PENDING here. "
            "Clone https://github.com/HyPower-Bristol/BSEP-Sim and run `bsep verify` there.")


def no_files(root=ROOT) -> bool:
    return not (Path(root) / "data/verification").is_dir()


def to_markdown(rows):
    lines = ["| id | title | kind | status | headline |", "|---|---|---|---|---|"]
    lines += ["| " + " | ".join(markdown_cell(r[k]) for k in ("id", "title", "kind", "status", "headline")) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def to_text(rows):
    w = max(len(r["id"]) for r in rows)
    ws = max(len(r["status"]) for r in rows)
    return "\n".join(f"{r['id']:<{w}}  {r['status']:<{ws}}  {r['headline']}" for r in rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bsep verify", description="Verification/validation registry.")
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--md", type=Path)
    a = ap.parse_args(argv)
    rows = run_all()
    print(to_text(rows))
    if no_files():
        print("\n" + NO_FILES)
    if a.csv:
        pd.DataFrame([{k: csv_cell(v) for k, v in r.items() if k != "details"} for r in rows]).to_csv(a.csv, index=False)
    if a.md:
        a.md.write_text(to_markdown(rows), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
