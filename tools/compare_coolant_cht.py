# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Coolant CHT cross-check (OpenFOAM chtMultiRegionSimpleFoam, Windows) against the frozen BSEP-Sim predictions.

Reads data/verification/coolant_cht_results/{floorprofile,coolant_cht_scalars}_<case>_converged.csv and the frozen
data/verification/coolant_cht/bsep_predictions.csv, bsep_dp_window.csv. Writes
data/verification/coolant_cht_comparison.csv          per 1 mm bin, x = -25..+25 mm
data/verification/coolant_cht_comparison_scalars.csv  throat / peak / dp / Dean / mesh-to-mesh rows
docs/verification/img/coolant_cht/overlay_<case>.png

Like-for-like basis for the coolant side: q / (T_wc_floor_mean - T_b), with q = hot-face flux, on both sides.
BSEP's own tabulated h_c (Dittus-Boelter over the fin-weighted perimeter) is reported separately, labelled as a different basis.
Mesh-to-mesh change is a plain difference, never an error band. No GCI: two meshes give no observed order.
Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/compare_coolant_cht.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

PRED = ROOT / "data/verification/coolant_cht"
RES = ROOT / "data/verification/coolant_cht_results"
OUT = ROOT / "data/verification"
IMG = ROOT / "docs/verification/img/coolant_cht"
CASES = {"resid2p3": "residual_2.3x", "asbuilt": "as_built"}
XLO, XHI = -0.025, 0.025


def _load(case, mesh):
    fp = RES / f"floorprofile_{case}_{mesh}_converged.csv"
    sc = RES / f"coolant_cht_scalars_{case}_{mesh}_converged.csv"
    if not fp.exists() or not sc.exists():
        return None
    s = pd.read_csv(sc)
    return pd.read_csv(fp), dict(zip(s.quantity, s.value))


def _interp(bs, col, x):
    return np.interp(x, bs.x.values, bs[col].values)


def bin_table(case, mesh):
    got = _load(case, mesh)
    if got is None:
        return None, None
    fp, sc = got
    bs = pd.read_csv(PRED / "bsep_predictions.csv")
    bs = bs[bs.case == CASES[case]].sort_values("x")
    d = fp[(fp.x_m >= XLO) & (fp.x_m <= XHI)].copy()
    x = d.x_m.values
    out = pd.DataFrame({"x_m": x})
    out["case"] = case
    out["mesh"] = mesh
    for c, b in [("T_wg", "T_wg"), ("T_wc", "T_wc"), ("q", "q"), ("T_b", "T_b"), ("h_c", "h_c"), ("p", "p")]:
        out[f"bsep_{c}"] = _interp(bs, b, x)
    out["cfd_T_wg_K"] = d.T_wg_mean_K.values
    out["cfd_T_wc_floor_K"] = d.T_wc_floor_mean_K.values
    out["cfd_T_wc_floor_centre_K"] = d.T_wc_floor_centre_K.values
    out["cfd_q_hot_W_m2"] = d.q_hot_W_m2.values
    out["cfd_T_b_K"] = d.T_b_K.values
    out["cfd_h_c_floor_basis"] = d.h_c_floor_basis_W_m2K.values
    out["bsep_h_c_floor_basis"] = out.bsep_q / (out.bsep_T_wc - out.bsep_T_b)
    out["bsep_h_c_tabulated"] = out.bsep_h_c
    out["d_T_wg_K"] = out.cfd_T_wg_K - out.bsep_T_wg
    out["d_T_wc_floor_K"] = out.cfd_T_wc_floor_K - out.bsep_T_wc
    out["d_q_frac"] = out.cfd_q_hot_W_m2 / out.bsep_q - 1.0
    out["d_T_b_K"] = out.cfd_T_b_K - out.bsep_T_b
    out["h_c_ratio_floor_basis"] = out.cfd_h_c_floor_basis / out.bsep_h_c_floor_basis
    # path length from the CFD inlet (x=+30 mm, uniform plug). ds/dx from the CFD floor profile; the +28.5/+29.5 mm bins
    # are only partly filled by the oblique inlet cut, so the ds/dx measured at x <= +27.5 mm is held for x > +27.5 mm.
    f = fp.sort_values("x_m", ascending=False)
    pf = np.where(f.x_m > 0.0275, np.nan, f.path_factor_ds_dx)
    pf = pd.Series(pf).ffill().bfill().values
    s_in = np.zeros(len(f))
    s_in[1:] = np.cumsum(0.5 * (pf[1:] + pf[:-1]) * (f.x_m.values[:-1] - f.x_m.values[1:]))
    s_at = np.interp(x, f.x_m.values[::-1], (s_in + (0.030 - f.x_m.values[0]) * pf[0])[::-1])
    out["path_from_inlet_mm"] = s_at * 1e3
    out["path_from_inlet_Dh"] = out.path_from_inlet_mm / (_interp(bs, "dh_m", x) * 1e3)
    out["in_artefact_span"] = (out.x_m > -0.00075) & (out.x_m < 0.0015)
    return out, sc


def scalars(case, mesh, t, sc):
    bs = pd.read_csv(PRED / "bsep_predictions.csv")
    bs = bs[bs.case == CASES[case]].sort_values("x")
    dp = pd.read_csv(PRED / "bsep_dp_window.csv")
    dp = float(dp[dp.case == CASES[case]].dp_Pa.iloc[0])
    th = t.iloc[(t.x_m.abs()).argmin()]
    i = t.cfd_T_wg_K.idxmax()
    j = t.bsep_T_wg.idxmax()
    rows = [
        ("T_wg_peak_K", t.cfd_T_wg_K.max(), t.bsep_T_wg.max(), "K"),
        ("x_T_wg_peak_mm", t.x_m[i] * 1e3, t.x_m[j] * 1e3, "mm"),
        ("throat_bin_x_mm", th.x_m * 1e3, th.x_m * 1e3, "mm"),
        ("throat_q_hot_MW_m2", th.cfd_q_hot_W_m2 / 1e6, th.bsep_q / 1e6, "MW/m2"),
        ("throat_T_wg_K", th.cfd_T_wg_K, th.bsep_T_wg, "K"),
        ("throat_T_wc_floor_K", th.cfd_T_wc_floor_K, th.bsep_T_wc, "K"),
        ("throat_T_b_K", th.cfd_T_b_K, th.bsep_T_b, "K"),
        ("throat_h_c_floor_basis_W_m2K", th.cfd_h_c_floor_basis, th.bsep_h_c_floor_basis, "W/m2K"),
        ("throat_h_c_BSEP_tabulated_W_m2K", np.nan, th.bsep_h_c_tabulated, "W/m2K (different basis)"),
        ("window_dp_bar", sc["dp_window_Pa"] / 1e5, dp / 1e5, "bar (CFD +30 to -30 mm area-avg p; BSEP +28.0 to -29.8 mm)"),
        ("T_out_K_at_-30mm", sc["T_out_massavg_K"], float(np.interp(-0.030, bs.x.values, bs.T_b.values)), "K"),
        ("rms_d_T_wg_K", float(np.sqrt((t.d_T_wg_K ** 2).mean())), np.nan, "K, x=-25..+25 mm"),
        ("rms_d_T_wc_floor_K", float(np.sqrt((t.d_T_wc_floor_K ** 2).mean())), np.nan, "K, x=-25..+25 mm"),
        ("mean_d_q_frac", t.d_q_frac.mean(), np.nan, "-"),
        ("mean_h_c_ratio_floor_basis", t.h_c_ratio_floor_basis.mean(), np.nan, "-, x=-25..+25 mm"),
        ("mean_h_c_ratio_floor_basis_path_gt_20Dh", t[t.path_from_inlet_Dh > 20].h_c_ratio_floor_basis.mean(), np.nan, "-, bins more than 20 Dh of path from the uniform-plug inlet"),
        ("mean_h_c_ratio_floor_basis_path_lt_20Dh", t[t.path_from_inlet_Dh <= 20].h_c_ratio_floor_basis.mean(), np.nan, "-, bins within 20 Dh of the inlet (entry region, not quoted)"),
        ("x_at_20Dh_path_mm", float(np.interp(20, t.path_from_inlet_Dh.values, t.x_m.values) * 1e3), np.nan, "mm"),
        ("T_wg_peak_outside_geometry_artefact_K", t[~t.in_artefact_span].cfd_T_wg_K.max(), t[~t.in_artefact_span].bsep_T_wg.max(), "K; excludes x=-0.75..+1.5 mm (CFD width-correction transition)"),
        ("energy_balance_residual", sc["energy_balance_residual"], np.nan, "(mdot dh - Q_hot)/Q_hot"),
        ("wall_balance_residual", sc["wall_balance_residual"], np.nan, "(Q_cool - Q_hot)/Q_hot"),
        ("throat_T_wc_floor_spread_K", sc["throat_T_wc_floor_max_K"] - sc["throat_T_wc_floor_min_K"], np.nan, "K, circumferential, floor"),
    ]
    for tag, key in [("x+0mm", "+0mm"), ("x-20mm", "-20mm"), ("x+20mm", "+20mm")]:
        xm = float(key.replace("mm", "")) * 1e-3
        rows.append((f"Dean_{tag}", sc[f"Dean_x{key}"], float(np.interp(xm, bs.x.values, bs.dean.values)), "-"))
    r = pd.DataFrame(rows, columns=["quantity", "cfd", "bsep", "note"])
    r["case"], r["mesh"] = case, mesh
    return r


def mesh_change(case):
    a, b = bin_table(case, "coarse"), bin_table(case, "fine")
    if a[0] is None or b[0] is None:
        return None
    ta, tb = a[0], b[0]
    th = lambda t: t.iloc[(t.x_m.abs()).argmin()]
    ra, rb = th(ta), th(tb)
    rows = [
        ("T_wg_peak_K", ta.cfd_T_wg_K.max(), tb.cfd_T_wg_K.max()),
        ("throat_T_wg_K", ra.cfd_T_wg_K, rb.cfd_T_wg_K),
        ("throat_T_wc_floor_K", ra.cfd_T_wc_floor_K, rb.cfd_T_wc_floor_K),
        ("throat_h_c_floor_basis_W_m2K", ra.cfd_h_c_floor_basis, rb.cfd_h_c_floor_basis),
        ("throat_q_hot_W_m2", ra.cfd_q_hot_W_m2, rb.cfd_q_hot_W_m2),
        ("window_dp_Pa", a[1]["dp_window_Pa"], b[1]["dp_window_Pa"]),
        ("T_out_K", a[1]["T_out_massavg_K"], b[1]["T_out_massavg_K"]),
        ("rms_T_wg_diff_K", float(np.sqrt(((ta.cfd_T_wg_K.values - tb.cfd_T_wg_K.values) ** 2).mean())), np.nan),
        ("rms_T_wc_floor_diff_K", float(np.sqrt(((ta.cfd_T_wc_floor_K.values - tb.cfd_T_wc_floor_K.values) ** 2).mean())), np.nan),
    ]
    r = pd.DataFrame(rows, columns=["quantity", "coarse", "fine"])
    r["fine_minus_coarse"] = r.fine - r.coarse
    r["case"] = case
    return r


def plot(case, tables):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 2, figsize=(11, 7.5), dpi=200)
    sty = {"coarse": "-", "fine": "--"}
    for mesh, t in tables.items():
        x = t.x_m * 1e3
        ax[0, 0].plot(x, t.cfd_T_wg_K, sty[mesh], c="C3", label=f"CFD T_wg ({mesh})")
        ax[0, 0].plot(x, t.cfd_T_wc_floor_K, sty[mesh], c="C0", label=f"CFD T_wc floor mean ({mesh})")
        ax[0, 1].plot(x, t.cfd_q_hot_W_m2 / 1e6, sty[mesh], c="C3", label=f"CFD q_hot ({mesh})")
        ax[1, 0].plot(x, t.cfd_T_b_K, sty[mesh], c="C2", label=f"CFD T_b ({mesh})")
        ax[1, 1].plot(x, t.cfd_h_c_floor_basis / 1e3, sty[mesh], c="C3", label=f"CFD ({mesh})")
    t = next(iter(tables.values()))
    x = t.x_m * 1e3
    ax[0, 0].plot(x, t.bsep_T_wg, "k-", lw=1, label="BSEP T_wg (frozen)")
    ax[0, 0].plot(x, t.bsep_T_wc, "k:", lw=1.2, label="BSEP T_wc (frozen)")
    ax[0, 1].plot(x, t.bsep_q / 1e6, "k-", lw=1, label="BSEP q (frozen)")
    ax[1, 0].plot(x, t.bsep_T_b, "k-", lw=1, label="BSEP T_b (frozen)")
    ax[1, 1].plot(x, t.bsep_h_c_floor_basis / 1e3, "k-", lw=1, label="BSEP q/(T_wc-T_b)")
    ax[1, 1].plot(x, t.bsep_h_c_tabulated / 1e3, "k:", lw=1.2, label="BSEP tabulated h_c (other basis)")
    for a, yl in zip(ax.flat, ["T [K]", "q [MW/m2]", "T_b [K]", "h_c [kW/m2K]"]):
        a.set_xlabel("x from throat [mm] (coolant flows toward -x)")
        a.set_ylabel(yl)
        a.grid(alpha=0.3)
        a.legend(fontsize=7)
    fig.suptitle(f"Coolant CHT vs frozen BSEP-Sim predictions, case {case}", fontsize=10)
    fig.tight_layout()
    IMG.mkdir(parents=True, exist_ok=True)
    f = IMG / f"overlay_{case}.png"
    fig.savefig(f)
    plt.close(fig)
    return f


def main():
    bins, scal, mchg = [], [], []
    for case in CASES:
        tables = {}
        for mesh in ("coarse", "fine"):
            t, sc = bin_table(case, mesh)
            if t is None:
                continue
            tables[mesh] = t
            bins.append(t)
            scal.append(scalars(case, mesh, t, sc))
        if tables:
            print("figure:", plot(case, tables))
        m = mesh_change(case)
        if m is not None:
            mchg.append(m)
    if not bins:
        print("no converged CFD results found in", RES)
        return 1
    pd.concat(bins).to_csv(OUT / "coolant_cht_comparison.csv", index=False)
    s = pd.concat(scal)
    s.to_csv(OUT / "coolant_cht_comparison_scalars.csv", index=False)
    pd.set_option("display.width", 200, "display.max_rows", 100)
    print(s[["case", "mesh", "quantity", "cfd", "bsep", "note"]].to_string(index=False))
    if mchg:
        m = pd.concat(mchg)
        m.to_csv(OUT / "coolant_cht_mesh_change.csv", index=False)
        print(m.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
