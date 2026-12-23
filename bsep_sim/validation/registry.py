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
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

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


def coolant_cht(root):
    f = Path(root) / "data/verification/coolant_cht_comparison_scalars.csv"
    if not f.is_file():
        return "PENDING", "no comparison in data/verification/coolant_cht_comparison_scalars.csv", \
            {"missing": ["data/verification/coolant_cht_comparison_scalars.csv"]}
    c = read_csv(f)
    have = sorted(set(zip(c.case, c.mesh)))
    parts = []
    for case, label in (("resid2p3", "2.3x"), ("asbuilt", "as built")):
        sub = c[(c.case == case) & (c.mesh == "fine")].set_index("quantity")
        if sub.empty:
            return "PENDING", f"{label} fine-mesh CFD not yet in the comparison; have {have}", {"cases": have}
        r = sub.loc["throat_h_c_floor_basis_W_m2K"]
        parts.append(f"{label} fine: throat h_c (floor basis) CFD/BSEP {r.cfd / r.bsep:.2f}, "
                     f"peak T_wg {sub.loc['T_wg_peak_K', 'cfd']:.0f} vs {sub.loc['T_wg_peak_K', 'bsep']:.0f} K")
    return "PENDING", ("withdrawn 2026-12-16, corrected runs queued: the CFD created heat at the coolant wall (p/rho term in the tabulated fluid) and ran "
                       "a turbulent Prandtl number of 1.0 (0.85 applies). Withdrawn numbers: " + "; ".join(parts)), {"cases": have}


def gas_side_cfd(root):
    d = Path(root) / "data/verification/gas_side_2d"
    if not (d / "comparison.csv").is_file() or not (d / "march_with_cfd_hg.csv").is_file():
        return "PENDING", "no comparison in data/verification/gas_side_2d/ (tools/compare_gas_side.py)", {"missing": ["comparison.csv"]}
    c, m = read_csv(d / "comparison.csv"), read_csv(d / "march_with_cfd_hg.csv").set_index("case")
    t, b = c[c.x_mm.between(-3, 0)], c[c.x_mm.between(-200, -40)]
    s, a = m.loc["CFD gas side, SST"], m.loc["CFD gas side, SA"]
    return "PENDING", (
        "withdrawn 2026-12-16, rerun queued: turbulent Prandtl number was 1.0 (0.85 applies; heat transfer too low) and the gas constant was wrong. "
        f"Withdrawn numbers: 2-D RANS, burnt gas, no combustion: h/Bartz throat {t.SST_over_bartz.mean():.2f} (SST), {t.SA_over_bartz.mean():.2f} (SA), "
        f"barrel {b.SST_over_bartz.mean():.2f}, {b.SA_over_bartz.mean():.2f}; march on it: peak T_wg {s.T_wg_max_K:.0f} / {a.T_wg_max_K:.0f} K, "
        f"coolant rise only {s.bartz_dT_over_this:.2f}x below Bartz (R2S fires 1.3-3.1x); model vs model, flow-corrected for a spec error"), \
        {"cases": ["SST", "SA"]}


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


def structures_checks(root):
    """Start-up stress and fatigue life against a finite-element section, printed strength against NASA's tests (docs/verification/structures-checks.md)."""
    fs = [f"data/verification/structures_checks_{n}.csv" for n in ("start", "life", "printed")]
    r = _need(root, fs)
    if r:
        return r
    s, n, p = (read_csv(Path(root) / f) for f in fs)
    ok = all(bool(d.inside.all()) for d in (s, n, p))          # limits written before the first run
    return ("CROSS-CHECKED" if ok else "FAILED",
            f"start-up stress over finite elements {s.stress_ratio.min():.2f} to {s.stress_ratio.max():.2f}, limit 0.75 to 1.25. Fatigue strain range {n.strain_ratio.min():.2f}, limit 0.70 to 1.30. "
            f"Printed yield strength over NASA tests {p.yield_ratio.min():.2f} to {p.yield_ratio.max():.2f} in one heat treatment at room temperature, limit 0.90 to 1.10", dict(inside=ok))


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
    return ("VALIDATED-WITH-RESIDUAL" if ok else "FAILED", say + ". Limit: a factor of 2 for both metals with one law. Nothing about IN718 follows", dict(ratio={f"{x.metal}, {x.law}": x.ratio for x in d.itertuples()}))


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


def coolant_boiling(root):
    """Boiling coolant side against water and ethanol in heated tubes, with the limits written before the comparisons."""
    f, g = "data/validation/coolant_boiling_water.csv", "data/validation/coolant_boiling_ethanol.csv"
    r = _need(root, [f, g])
    if r:
        return r
    d = read_csv(Path(root) / f)
    d = d[d["left_out"].isna() & (d["group"] == "boiling")]
    e, s = (_col(d, c, f) - 1.0 for c in ("boiling_over_measured", "single_over_measured"))
    rms = lambda v: float((v ** 2).mean() ** 0.5)          # noqa: E731
    a = read_csv(Path(root) / g)
    a = a[a["group"] == "boiling"]
    ae, as_ = (_col(a, c, g) - 1.0 for c in ("boiling_over_measured", "single_over_measured"))
    ok = all(rms(x) <= 0.25 and abs(x.mean()) <= 0.15 and rms(x) < rms(y) for x, y in ((e, s), (ae, as_)))                     # docs/verification/coolant-boiling.md
    return ("VALIDATED-WITH-RESIDUAL" if ok else "FAILED",
            f"heat transfer coefficient of NASA TN D-1583, water in a 7.9 mm tube, {len(d)} runs with boiling: {100 * e.mean():+.1f} % in the mean, {100 * rms(e):.1f} % root mean square, limits 15 and 25 %. "
            f"Single-phase formula on the same runs {100 * s.mean():+.0f} %. Water at 2.6 to 12.5 bar. Ethanol, two runs of NASA TM-1998-206612 at 14 and 35 bar, {len(a)} points: "
            f"{100 * ae.mean():+.1f} % and {100 * rms(ae):.1f} %",
            dict(mean_pct=float(100 * e.mean()), rms_pct=100 * rms(e), n=len(d), ethanol_mean_pct=float(100 * ae.mean()), ethanol_rms_pct=100 * rms(ae), ethanol_n=len(a)))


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
    Check("coolant_boiling", "Boiling coolant side vs water and ethanol in heated tubes", "validation",
          ("data/validation/coolant_boiling_water.csv", "data/validation/coolant_boiling_ethanol.csv", "docs/verification/coolant-boiling.md"), coolant_boiling),
    Check("structures_checks", "Start-up stress, fatigue strain and printed strength vs finite elements and NASA tests", "cross-code",
          ("data/verification/structures_checks_start.csv", "docs/verification/structures-checks.md"), structures_checks),
    Check("copper_chamber_life", "Cyclic wall section vs NASA copper chambers fired to failure", "validation",
          ("data/validation/copper_chamber_life.csv", "docs/verification/copper-chamber-life.md"), copper_chamber_life),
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
    Check("coolant_cht", "TC-A coolant conjugate CFD (one channel)", "cross-code",
          ("data/verification/coolant_cht_comparison_scalars.csv",), coolant_cht),
    Check("gas_side_cfd", "TC-A gas-side 2-D CFD vs Bartz", "cross-code",
          ("data/verification/gas_side_2d/comparison.csv",), gas_side_cfd),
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
    return out


NO_FILES = ("The checks compare with files that are in the repository and not in an installed wheel, so they are all PENDING here. "
            "Clone https://github.com/HyPower-Bristol/BSEP-Sim and run `bsep verify` there.")


def no_files(root=ROOT) -> bool:
    return not (Path(root) / "data/verification").is_dir()


def to_markdown(rows):
    lines = ["| id | title | kind | status | headline |", "|---|---|---|---|---|"]
    lines += [f"| {r['id']} | {r['title']} | {r['kind']} | {r['status']} | {r['headline'].replace('|', '/')} |" for r in rows]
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
        pd.DataFrame(rows).drop(columns="details").to_csv(a.csv, index=False)
    if a.md:
        a.md.write_text(to_markdown(rows), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
