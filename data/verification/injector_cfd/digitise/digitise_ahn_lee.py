"""Exact digitisation of the vector figures of Ahn & Lee 2019 (JAFM 12(5):1439), pages 4-5 of the PDF, from pdftocairo SVG.
Axis calibration: tick marks (short stroked segments on the frame) are matched to the printed axis labels; the fit
residual is reported. Markers are stroked closed polygons; their centre is the bounding-box centre.
Run:  python digitise_ahn_lee.py   (writes ../../extracted/injector/ahn_lee2019_*.csv via the compare tool inputs)
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import svg_paths as sp

HERE = Path(__file__).parent

# panel frames (page pt) are found automatically: large closed rectangles; axis ranges/labels from the printed figure
PANELS = {
    "p5": [  # Fig 5 and Fig 6, order = sorted by (y, x) of the frame
        ("Fig5", "Inj1", "inner", "Cd_single", (120, 200, 10), (0.30, 0.40, 0.02)),
        ("Fig5", "Inj1", "outer", "Cd_single", (40, 75, 5), (0.030, 0.040, 0.002)),
        ("Fig5", "Inj2", "inner", "Cd_single", (20, 40, 5), (0.30, 0.40, 0.02)),
        ("Fig5", "Inj2", "outer", "Cd_single", (60, 120, 10), (0.10, 0.20, 0.02)),
        ("Fig6", "Inj1", "inner", "Cd_bi", (120, 200, 10), (0.30, 0.40, 0.02)),
        ("Fig6", "Inj1", "outer", "Cd_bi", (40, 75, 5), (0.030, 0.040, 0.002)),
    ],
    "p4": [  # Fig 3 (conditions) then Fig 4 (dP single injection)
        ("Fig3", "Inj1", "cond", "mdot_conditions", (120, 200, 10), (40, 75, 5)),
        ("Fig3", "Inj2", "cond", "mdot_conditions", (20, 38, 2), (60, 120, 10)),
        ("Fig4", "Inj1", "inner", "dP_single", (120, 200, 10), (4, 18, 2)),
        ("Fig4", "Inj1", "outer", "dP_single", (40, 75, 5), (2, 14, 2)),
        ("Fig4", "Inj2", "inner", "dP_single", (20, 40, 5), (4, 16, 2)),
        ("Fig4", "Inj2", "outer", "dP_single", (60, 120, 10), (2, 12, 2)),
    ],
}


def frames(P):
    out = []
    for p in P:
        xs = [x for x, y in p["pts"]]; ys = [y for x, y in p["pts"]]
        if p["cmds"] >= 4 and (max(xs) - min(xs)) > 80 and (max(ys) - min(ys)) > 80:
            out.append((min(xs), max(xs), min(ys), max(ys)))
    out = sorted(set(tuple(round(v, 2) for v in f) for f in out), key=lambda f: (round(f[2] / 60), f[0]))
    return out


def ticks(P, fr):
    x0, x1, y0, y1 = fr
    bot, left = [], []
    for p in P:
        if p["cmds"] != 2:
            continue
        (xa, ya), (xb, yb) = p["pts"]
        if abs(xa - xb) < 0.02 and abs(yb - ya) > 0.5 and abs(max(ya, yb) - y1) < 3 and x0 - 0.8 <= xa <= x1 + 0.8:
            bot.append((xa, abs(yb - ya)))
        if abs(ya - yb) < 0.02 and abs(xb - xa) > 0.5 and max(xa, xb) < x0 + 6 and min(xa, xb) >= x0 - 0.2 and y0 - 0.8 <= ya <= y1 + 0.8:
            left.append((ya, abs(xb - xa)))
    return sorted(set((round(a, 3), round(l, 3)) for a, l in bot)), sorted(set((round(a, 3), round(l, 3)) for a, l in left))


def calibrate(tk, lo, hi, step, axis):
    """Match the major ticks (the longest group) to the printed labels lo..hi by step. Returns a function page->value,
    the fit RMS residual in data units, and the number of ticks used. axis 'x': value rises with page x; 'y': value rises
    as page y falls."""
    tk = [t for t in tk if t[1] < 20]
    L = max(l for _, l in tk)
    pos = np.array(sorted(a for a, l in tk if l > 0.8 * L))
    vals = np.arange(lo, hi + step / 2, step)
    if len(pos) != len(vals):
        raise RuntimeError(f"{len(pos)} major ticks for {len(vals)} labels")
    if axis == "y":
        pos = pos[::-1]
    A = np.vstack([pos, np.ones_like(pos)]).T
    (a, b), *_ = np.linalg.lstsq(A, vals, rcond=None)
    res = vals - (a * pos + b)
    return (lambda p: a * p + b), float(np.sqrt(np.mean(res ** 2))), len(pos), float(abs(1 / a))


def markers(P, fr):
    x0, x1, y0, y1 = fr
    seen, out = set(), []
    for p in P:
        if p["cmds"] not in (4, 5):
            continue
        if not (p["closed"] or (abs(p["pts"][0][0] - p["pts"][-1][0]) < 0.01 and abs(p["pts"][0][1] - p["pts"][-1][1]) < 0.01)):
            continue
        xs = [x for x, y in p["pts"]]; ys = [y for x, y in p["pts"]]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if not (3.0 < w < 8.0 and 3.0 < h < 8.0):
            continue
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        if not (x0 < cx < x1 and y0 < cy < y1):
            continue
        key = (round(cx, 2), round(cy, 2), round(w, 1))
        if key in seen:
            continue
        seen.add(key)
        out.append((cx, cy, w, h, p["cmds"]))
    return out


def dashed_levels(P, fr, fy, min_len=1.5):
    """Values of horizontal dashed reference lines (model curves) inside the frame."""
    x0, x1, y0, y1 = fr
    lev = {}
    for p in P:
        if p["cmds"] != 2:
            continue
        (xa, ya), (xb, yb) = p["pts"]
        if abs(ya - yb) < 0.02 and min_len < abs(xb - xa) < 12 and x0 + 8 < min(xa, xb) and max(xa, xb) < x1 - 1 and y0 + 1 < ya < y1 - 1:
            lev.setdefault(round(ya, 2), 0)
            lev[round(ya, 2)] += 1
    return sorted((fy(k), n) for k, n in lev.items() if n >= 8)


def split_legend(mk):
    """Legend markers: a column (x within 1.2 pt) of five markers evenly stacked 6-20 pt apart."""
    leg = set()
    for m in mk:
        col = sorted([q for q in mk if abs(q[0] - m[0]) < 1.2], key=lambda q: q[1])
        chain = [col[0]]
        for q in col[1:]:
            d = q[1] - chain[-1][1]
            if 6 <= d <= 20:
                chain.append(q)
            elif d > 20 and len(chain) < 5:
                chain = [q]
        if len(chain) >= 5 and m in chain:
            leg.update(chain)
    data = [m for m in mk if m not in leg]
    return data, list(leg)


def cluster_x(vals, gap):
    vals = sorted(vals)
    groups, cur = [], [vals[0]]
    for v in vals[1:]:
        if v - cur[-1] > gap:
            groups.append(cur); cur = [v]
        else:
            cur.append(v)
    groups.append(cur)
    return groups


def run():
    import csv
    rows, cal, lines = [], [], []
    for pg in ("p5", "p4"):
        P = sp.paths(HERE / f"ahn_{pg}.svg")
        for f, pan in zip(frames(P), PANELS[pg]):
            fig, inj, sw_, kind, xr, yr = pan
            bt, lt = ticks(P, f)
            fx, rx, nx, _ = calibrate(bt, *xr, "x")
            fy, ry, ny, _ = calibrate(lt, *yr, "y")
            ux = abs(fx(f[1]) - fx(f[0])) / (f[1] - f[0])     # data units per page pt
            uy = abs(fy(f[2]) - fy(f[3])) / (f[3] - f[2])
            cal.append(dict(fig=fig, injector=inj, swirler=sw_, quantity=kind, x_label_range=f"{xr[0]}-{xr[1]}",
                            y_label_range=f"{yr[0]}-{yr[1]}", n_major_ticks_x=nx, n_major_ticks_y=ny, x_fit_rms=rx, y_fit_rms=ry,
                            x_unit_per_pt=ux, y_unit_per_pt=uy, frame_pt=f"{f[0]:.2f},{f[1]:.2f},{f[2]:.2f},{f[3]:.2f}"))
            mk = markers(P, f)
            data, leg = split_legend(mk)
            for m in data:
                rows.append(dict(fig=fig, injector=inj, swirler=sw_, quantity=kind, x=fx(m[0]), y=fy(m[1]), marker_w_pt=m[2], marker_h_pt=m[3],
                                 n_vertices=m[4], x_pt=m[0], y_pt=m[1]))
            for lv, n in dashed_levels(P, f, fy):
                lines.append(dict(fig=fig, injector=inj, swirler=sw_, quantity=kind, level=lv, n_dashes=n, y_unit_per_pt=uy))
    return rows, cal, lines


if __name__ == "__main__":
    import pandas as pd
    rows, cal, lines = run()
    out = HERE.parent.parent.parent / "extracted/injector"
    pd.DataFrame(rows).to_csv(HERE / "ahn_lee_markers_raw.csv", index=False)
    pd.DataFrame(cal).to_csv(HERE / "ahn_lee_axis_calibration.csv", index=False)
    pd.DataFrame(lines).to_csv(HERE / "ahn_lee_reference_lines.csv", index=False)
    print(pd.DataFrame(cal).round(5).to_string())
    print(pd.DataFrame(lines).round(5).to_string())


def summarise():
    """Cluster the single-injection markers (Fig 4 dP, Fig 5 Cd) by flow level; pooled over recess lengths and repeats."""
    import math
    import pandas as pd
    raw = pd.read_csv(HERE / "ahn_lee_markers_raw.csv")
    cal = pd.read_csv(HERE / "ahn_lee_axis_calibration.csv")
    out = []
    for (fig, inj, sw_), g in raw[raw.fig.isin(["Fig4", "Fig5"])].groupby(["fig", "injector", "swirler"]):
        c = cal[(cal.fig == fig) & (cal.injector == inj) & (cal.swirler == sw_)].iloc[0]
        gap = 12 * c.x_unit_per_pt
        xs = g.x.values
        for grp in cluster_x(list(xs), gap):
            sel = g[(g.x >= min(grp)) & (g.x <= max(grp))]
            # centre ambiguity of a triangular marker: w/6 along each axis (bbox centre vs centroid)
            dig_x = c.x_fit_rms + sel.marker_w_pt.mean() / 6 * c.x_unit_per_pt
            dig_y = c.y_fit_rms + sel.marker_h_pt.mean() / 6 * c.y_unit_per_pt
            out.append(dict(fig=fig, injector=inj, swirler=sw_, n_markers=len(sel), mdot_g_s_mean=sel.x.mean(), mdot_g_s_min=sel.x.min(),
                            mdot_g_s_max=sel.x.max(), y_mean=sel.y.mean(), y_min=sel.y.min(), y_max=sel.y.max(),
                            digitising_residual_x=dig_x, digitising_residual_y=dig_y,
                            y_quantity="Cd" if fig == "Fig5" else "dP_bar"))
    return pd.DataFrame(out)


if __name__ == "__main__":
    s = summarise()
    s.to_csv(HERE.parent.parent.parent / "extracted/injector/ahn_lee2019_fig4_fig5_summary_exact.csv", index=False)
    print(s.round(5).to_string())
