# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Channel-shape coolant CHT (OpenFOAM, CFD) against the frozen BSEP-Sim predictions.

Reads data/verification/coolant_cht_shapes_results/{floorprofile,coolant_cht_scalars}_<case>_<mesh>_converged.csv and
data/verification/coolant_cht_shapes/bsep_predictions_FROZEN.csv. The rectangular 65 deg 2.3x developed-inlet coarse run
(data/verification/coolant_cht_results/*_resid2p3_coarse_mapped_s5.csv) is the reference shape.
Writes
data/verification/coolant_cht_shapes_comparison.csv          per 1 mm bin, x = -25..+25 mm
data/verification/coolant_cht_shapes_comparison_scalars.csv  headline rows per case
docs/verification/img/coolant_cht_shapes/overlay_<case>.png

Floor basis on both sides: h_c = q_hot / (T_wc_floor - T_b). CFD floor = liner-side faces, mid-fillet to mid-fillet, by height above the liner.
Differences are plain differences / ratios, never an error band.
Run: PYTHONPATH=. ~/.venvs/bsep-sim/bin/python tools/compare_coolant_cht_shapes.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

PRED = ROOT / "data/verification/coolant_cht_shapes/bsep_predictions_FROZEN.csv"
RES = ROOT / "data/verification/coolant_cht_shapes_results"
REF = ROOT / "data/verification/coolant_cht_results"
OUT = ROOT / "data/verification"
IMG = ROOT / "docs/verification/img/coolant_cht_shapes"
CASES = [("hx65_teardrop_2p3x", "coarse"), ("tca_d_teardrop_2p3x", "coarse"), ("hx45_square_2p3x", "coarse"),
         ("tca_d_teardrop_cleanSA", "coarse"), ("hx45_square_cleanSA", "coarse"), ("tca_d_teardrop_2p3x", "fine")]
XLO, XHI = -0.025, 0.025
STEP = (-0.00075, 0.0015)  # throat step span seen in the rectangular run


def _bsep(case):
    b = pd.read_csv(PRED)
    return b[b.case == case].sort_values("x")


def _load(case, mesh):
    fp = RES / f"floorprofile_{case}_{mesh}_converged.csv"
    sc = RES / f"coolant_cht_scalars_{case}_{mesh}_converged.csv"
    if not (fp.exists() and sc.exists()):
        return None
    s = pd.read_csv(sc)
    return pd.read_csv(fp), dict(zip(s.quantity, s.value))


def bin_table(case, mesh):
    got = _load(case, mesh)
    if got is None:
        return None, None
    fp, sc = got
    bs = _bsep(case)
    d = fp[(fp.x_m >= XLO) & (fp.x_m <= XHI)]
    x = d.x_m.values
    ip = lambda c: np.interp(x, bs.x.values, bs[c].values)
    o = pd.DataFrame({"case": case, "mesh": mesh, "x_m": x})
    o["cfd_T_wg_K"] = d.T_wg_mean_K.values
    o["bsep_T_wg_K"] = ip("T_wg")
    o["cfd_T_wc_floor_K"] = d.T_wc_floor_mean_K.values
    o["cfd_T_wc_floor_min_K"] = d.T_wc_floor_min_K.values
    o["cfd_T_wc_floor_max_K"] = d.T_wc_floor_max_K.values
    o["bsep_T_wc_K"] = ip("T_wc")
    o["cfd_q_W_m2"] = d.q_hot_W_m2.values
    o["bsep_q_W_m2"] = ip("q")
    o["cfd_T_b_K"] = d.T_b_K.values
    o["bsep_T_b_K"] = ip("T_b")
    o["cfd_h_c_floor"] = d.h_c_floor_basis_W_m2K.values
    o["bsep_h_c_floor"] = o.bsep_q_W_m2 / (o.bsep_T_wc_K - o.bsep_T_b_K)
    o["bsep_h_c_tabulated"] = ip("h_c")
    o["h_c_ratio"] = o.cfd_h_c_floor / o.bsep_h_c_floor
    o["d_T_wg_K"] = o.cfd_T_wg_K - o.bsep_T_wg_K
    o["d_T_wc_floor_K"] = o.cfd_T_wc_floor_K - o.bsep_T_wc_K
    o["in_step_span"] = (o.x_m > STEP[0]) & (o.x_m < STEP[1])
    return o, sc


def ref_table():
    fp = pd.read_csv(REF / "floorprofile_resid2p3_coarse_mapped_s5.csv")
    d = fp[(fp.x_m >= XLO) & (fp.x_m <= XHI)]
    return pd.DataFrame({"x_m": d.x_m.values, "T_wg": d.T_wg_mean_K.values, "T_wc": d.T_wc_floor_mean_K.values,
                         "h_c": d.h_c_floor_basis_W_m2K.values})


def _at(t, col, xm):
    return float(t.iloc[(t.x_m - xm * 1e-3).abs().argmin()][col])


def scalars(case, mesh, t, sc, ref):
    bs = _bsep(case)
    p = lambda x: np.interp(x, bs.x.values, bs.p.values)
    i, j = t.cfd_T_wg_K.idxmax(), t.bsep_T_wg_K.idxmax()
    out = t[~t.in_step_span]
    rows = [
        ("T_wg_peak_K", t.cfd_T_wg_K.max(), t.bsep_T_wg_K.max()),
        ("x_T_wg_peak_mm", t.x_m[i] * 1e3, t.x_m[j] * 1e3),
        ("T_wg_peak_outside_step_span_K", out.cfd_T_wg_K.max(), out.bsep_T_wg_K.max()),
        ("T_wg_bin_-2.5mm_K", _at(t, "cfd_T_wg_K", -2.5), _at(t, "bsep_T_wg_K", -2.5)),
        ("T_wg_bin_+0.5mm_K", _at(t, "cfd_T_wg_K", 0.5), _at(t, "bsep_T_wg_K", 0.5)),
        ("T_wc_floor_bin_-2.5mm_K", _at(t, "cfd_T_wc_floor_K", -2.5), _at(t, "bsep_T_wc_K", -2.5)),
        ("T_wc_floor_bin_+0.5mm_K", _at(t, "cfd_T_wc_floor_K", 0.5), _at(t, "bsep_T_wc_K", 0.5)),
        ("T_wc_floor_spread_bin_+0.5mm_K(circumferential_max-min)", _at(t, "cfd_T_wc_floor_max_K", 0.5) - _at(t, "cfd_T_wc_floor_min_K", 0.5), np.nan),
        ("h_c_floor_bin_-2.5mm", _at(t, "cfd_h_c_floor", -2.5), _at(t, "bsep_h_c_floor", -2.5)),
        ("h_c_floor_bin_+0.5mm", _at(t, "cfd_h_c_floor", 0.5), _at(t, "bsep_h_c_floor", 0.5)),
        ("h_c_ratio_mean_x-25..+25", t.h_c_ratio.mean(), np.nan),
        ("h_c_ratio_mean_x-10.5..-1.5", t[(t.x_m < -0.0014) & (t.x_m > -0.011)].h_c_ratio.mean(), np.nan),
        ("h_c_ratio_mean_x+5..+15", t[(t.x_m > 0.0049) & (t.x_m < 0.0151)].h_c_ratio.mean(), np.nan),
        ("q_ratio_mean", (t.cfd_q_W_m2 / t.bsep_q_W_m2).mean(), np.nan),
        ("d_T_b_mean_K", (t.cfd_T_b_K - t.bsep_T_b_K).mean(), np.nan),
        ("rms_d_T_wg_K", float(np.sqrt((t.d_T_wg_K ** 2).mean())), np.nan),
        ("rms_d_T_wc_floor_K", float(np.sqrt((t.d_T_wc_floor_K ** 2).mean())), np.nan),
        ("dp_window_bar(+30..-30mm)", sc["dp_window_Pa"] / 1e5, float(p(0.030) - p(-0.030)) / 1e5),
        ("T_out_K", sc["T_out_massavg_K"], float(np.interp(-0.030, bs.x.values, bs.T_b.values))),
        ("energy_balance_residual", sc["energy_balance_residual"], np.nan),
        ("wall_balance_residual", sc["wall_balance_residual"], np.nan),
        ("y_plus_max", sc["y_plus_max"], np.nan),
    ]
    # change from the rectangular 65 deg 2.3x coarse developed-inlet run (CFD only; 2.3x cases only)
    r = ref
    if "cleanSA" not in case:
      rows += [
        ("ref_rect65_T_wg_bin_+0.5mm_K", _at(r.rename(columns={}), "T_wg", 0.5), np.nan),
        ("d_T_wg_bin_+0.5mm_vs_rect65_K", _at(t, "cfd_T_wg_K", 0.5) - _at(r, "T_wg", 0.5), np.nan),
        ("d_T_wg_bin_-2.5mm_vs_rect65_K", _at(t, "cfd_T_wg_K", -2.5) - _at(r, "T_wg", -2.5), np.nan),
        ("d_T_wc_floor_bin_+0.5mm_vs_rect65_K", _at(t, "cfd_T_wc_floor_K", 0.5) - _at(r, "T_wc", 0.5), np.nan),
        ("h_c_ratio_to_rect65_bin_+0.5mm", _at(t, "cfd_h_c_floor", 0.5) / _at(r, "h_c", 0.5), np.nan),
    ]
    df = pd.DataFrame(rows, columns=["quantity", "cfd", "bsep"])
    df["case"], df["mesh"] = case, mesh
    return df


def mesh_change(case, tabs, scs):
    """Plain coarse-to-fine differences, no error band, no GCI."""
    a, b = tabs.get((case, "coarse")), tabs.get((case, "fine"))
    if a is None or b is None:
        return None
    sa, sb = scs[(case, "coarse")], scs[(case, "fine")]
    rows = [
        ("T_wg_peak_bins_K", a.cfd_T_wg_K.max(), b.cfd_T_wg_K.max()),
        ("T_wg_peak_outside_step_span_K", a[~a.in_step_span].cfd_T_wg_K.max(), b[~b.in_step_span].cfd_T_wg_K.max()),
    ]
    for xm in (-2.5, 0.5):
        rows += [(f"T_wg_bin_{xm:+}mm_K", _at(a, "cfd_T_wg_K", xm), _at(b, "cfd_T_wg_K", xm)),
                 (f"T_wc_floor_bin_{xm:+}mm_K", _at(a, "cfd_T_wc_floor_K", xm), _at(b, "cfd_T_wc_floor_K", xm)),
                 (f"h_c_floor_bin_{xm:+}mm", _at(a, "cfd_h_c_floor", xm), _at(b, "cfd_h_c_floor", xm))]
    rows += [("dp_window_Pa", sa["dp_window_Pa"], sb["dp_window_Pa"]),
             ("T_out_K", sa["T_out_massavg_K"], sb["T_out_massavg_K"]),
             ("enthalpy_gap_Q_mdot_dh_vs_hot", sa["energy_balance_residual"], sb["energy_balance_residual"]),
             ("wall_gap_Q_walls_vs_hot", sa["wall_balance_residual"], sb["wall_balance_residual"]),
             ("rms_T_wg_diff_K", float(np.sqrt(((a.cfd_T_wg_K.values - b.cfd_T_wg_K.values) ** 2).mean())), np.nan),
             ("rms_T_wc_floor_diff_K", float(np.sqrt(((a.cfd_T_wc_floor_K.values - b.cfd_T_wc_floor_K.values) ** 2).mean())), np.nan)]
    r = pd.DataFrame(rows, columns=["quantity", "coarse", "fine"])
    r["fine_minus_coarse"] = r.fine - r.coarse
    r["case"] = case
    return r


def plot(tabs, ref, name, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), dpi=200)
    col = {"hx65_teardrop_2p3x": "C3", "tca_d_teardrop_2p3x": "C2", "hx45_square_2p3x": "C0", "tca_d_teardrop_cleanSA": "C2", "hx45_square_cleanSA": "C0"}
    for case, t in tabs.items():
        x = t.x_m * 1e3
        c = col[case]
        ax[0].plot(x, t.cfd_T_wg_K, "-", c=c, label=f"CFD {case}")
        ax[0].plot(x, t.bsep_T_wg_K, "--", c=c, lw=1, label=f"BSEP {case}")
        ax[1].plot(x, t.cfd_T_wc_floor_K, "-", c=c, label=f"CFD {case}")
        ax[1].plot(x, t.bsep_T_wc_K, "--", c=c, lw=1, label=f"BSEP {case}")
        ax[2].plot(x, t.cfd_h_c_floor / 1e3, "-", c=c, label=f"CFD {case}")
        ax[2].plot(x, t.bsep_h_c_floor / 1e3, "--", c=c, lw=1, label=f"BSEP {case}")
    if ref is not None:
        xr = ref.x_m * 1e3
        ax[0].plot(xr, ref.T_wg, ":", c="k", label="CFD rect 65 (coarse, developed inlet)")
        ax[1].plot(xr, ref.T_wc, ":", c="k", label="CFD rect 65")
        ax[2].plot(xr, ref.h_c / 1e3, ":", c="k", label="CFD rect 65")
    for a, yl in zip(ax, ["hot-wall T_wg [K]", "floor T_wc [K]", "floor-basis h_c [kW/m2K]"]):
        a.set_xlabel("x from throat [mm] (coolant flows toward -x)")
        a.set_ylabel(yl)
        a.grid(alpha=0.3)
        a.legend(fontsize=6)
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    IMG.mkdir(parents=True, exist_ok=True)
    f = IMG / name
    fig.savefig(f)
    plt.close(fig)
    return f


def main():
    ref = ref_table()
    bins, scal, tabs, tm, sm = [], [], {}, {}, {}
    for case, mesh in CASES:
        t, sc = bin_table(case, mesh)
        if t is None:
            print("missing", case, mesh)
            continue
        bins.append(t)
        tm[(case, mesh)], sm[(case, mesh)] = t, sc
        if mesh == "coarse":
            tabs[case] = t
        scal.append(scalars(case, mesh, t, sc, ref))
    if not bins:
        sys.exit("no channel-shape results found")
    pd.concat(bins).to_csv(OUT / "coolant_cht_shapes_comparison.csv", index=False)
    s = pd.concat(scal)
    s.to_csv(OUT / "coolant_cht_shapes_comparison_scalars.csv", index=False)
    t23 = {k: v for k, v in tabs.items() if "2p3x" in k}
    tcl = {k: v for k, v in tabs.items() if "cleanSA" in k}
    mc = mesh_change("tca_d_teardrop_2p3x", tm, sm) if ("tca_d_teardrop_2p3x", "coarse") in tm else None
    if mc is not None:
        mc.to_csv(OUT / "coolant_cht_shapes_mesh_change.csv", index=False)
        print(mc.round(4).to_string(index=False))
    print("figure:", plot(t23, ref, "overlay_shapes_2p3x.png", "Channel shapes at 2.3x, coarse mesh: CFD (solid) vs frozen BSEP (dashed)"))
    if tcl:
        print("figure:", plot(tcl, None, "overlay_shapes_cleanSA.png", "Clean-gas cases, coarse mesh: CFD (solid) vs frozen BSEP (dashed). IPA properties far outside their data."))
    pd.set_option("display.width", 200)
    print(s.pivot_table(index="quantity", columns=["case", "mesh"], values=["cfd", "bsep"], sort=False).round(3).to_string())


if __name__ == "__main__":
    main()
