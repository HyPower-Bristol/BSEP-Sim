"""Exact digitisation of Fig 7 of Yoon & Ahn 2018 (JAFM 11(5):1377), PDF page 6, from pdftocairo SVG (vector figure).
Spray FULL cone angle 2*alpha (deg) of the single-injection inner and outer swirlers vs injection dP, by recess number.
Calibration as in digitise_ahn_lee.py (major ticks vs printed labels). Marker shape -> recess number via the panel legend order.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import digitise_ahn_lee as d
import svg_paths as sp

HERE = Path(__file__).parent
# frame order from the page: (a) inner, (a) outer, (b) inner, (b) outer  [sorted by (y, x)]
PANELS = [
    ("Fig7a", "co-swirl", "inner", (4, 18, 2), (10, 70, 10), [0.00, 0.53, 1.00, 1.25, 1.66]),
    ("Fig7a", "co-swirl", "outer", (4, 12, 1), (115, 140, 5), [0.00, 0.53, 1.00, 1.25, 1.66]),
    ("Fig7b", "counter-swirl", "inner", (4, 18, 2), (10, 70, 10), [0.00, 1.00, 1.66]),
    ("Fig7b", "counter-swirl", "outer", (4, 12, 1), (115, 140, 5), [0.00, 1.00, 1.66]),
]


def shape(p):
    pts = p["pts"]
    if p["cmds"] == 5:
        return "square"
    v = pts[:3]
    for i in range(3):
        for j in range(i + 1, 3):
            k = 3 - i - j
            if abs(v[i][1] - v[j][1]) < 0.05:
                return "up" if v[k][1] < v[i][1] else "down"
            if abs(v[i][0] - v[j][0]) < 0.05:
                return "right" if v[k][0] > v[i][0] else "left"
    return "unknown"


def run():
    P = sp.paths(HERE / "yoon_p6.svg")
    fr = []
    for p in P:
        xs = [x for x, y in p["pts"]]; ys = [y for x, y in p["pts"]]
        if p["cmds"] >= 4 and 40 < max(xs) - min(xs) < 300 and 40 < max(ys) - min(ys) < 300:
            fr.append((round(min(xs), 2), round(max(xs), 2), round(min(ys), 2), round(max(ys), 2)))
    fr = sorted(set(fr), key=lambda f: (round(f[2] / 60), f[0]))
    rows, cal, lines = [], [], []
    for f, (fig, kind, sw_, xr, yr, rns) in zip(fr, PANELS):
        bt, lt = d.ticks(P, f)
        fx, rx, nx, _ = d.calibrate(bt, *xr, "x")
        fy, ry, ny, _ = d.calibrate(lt, *yr, "y")
        ux = abs(fx(f[1]) - fx(f[0])) / (f[1] - f[0]); uy = abs(fy(f[2]) - fy(f[3])) / (f[3] - f[2])
        cal.append(dict(fig=fig, swirl=kind, swirler=sw_, x_label_range=f"{xr[0]}-{xr[1]}", y_label_range=f"{yr[0]}-{yr[1]}",
                        n_major_ticks_x=nx, n_major_ticks_y=ny, x_fit_rms=rx, y_fit_rms=ry, x_unit_per_pt=ux, y_unit_per_pt=uy))
        mk = []
        seen = set()
        for p in P:
            if p["cmds"] not in (4, 5):
                continue
            if not (p["closed"] or (abs(p["pts"][0][0] - p["pts"][-1][0]) < 0.01 and abs(p["pts"][0][1] - p["pts"][-1][1]) < 0.01)):
                continue
            xs = [x for x, y in p["pts"]]; ys = [y for x, y in p["pts"]]
            w, h = max(xs) - min(xs), max(ys) - min(ys)
            cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
            if not (2.0 < w < 6.0 and 2.0 < h < 6.0 and f[0] < cx < f[1] and f[2] < cy < f[3]):
                continue
            key = (round(cx, 2), round(cy, 2))
            if key in seen:
                continue
            seen.add(key)
            mk.append((cx, cy, w, h, p["cmds"], shape(p)))
        # legend: column of len(rns) markers evenly stacked; order top->bottom gives RN list
        leg = []
        for m in mk:
            col = sorted([q for q in mk if abs(q[0] - m[0]) < 1.0], key=lambda q: q[1])
            chain = [col[0]]
            for q in col[1:]:
                dd = q[1] - chain[-1][1]
                if 4 <= dd <= 12:
                    chain.append(q)
                elif dd > 12 and len(chain) < len(rns):
                    chain = [q]
            if len(chain) >= len(rns) and m in chain:
                leg = chain[: len(rns)]
        order = [m[5] for m in leg]
        shape_rn = dict(zip(order, rns))
        for m in mk:
            if m in leg:
                continue
            rows.append(dict(fig=fig, swirl=kind, swirler=sw_, RN=shape_rn.get(m[5], np.nan), shape=m[5], dP_bar=fx(m[0]), full_angle_deg=fy(m[1]),
                             marker_w_pt=m[2], marker_h_pt=m[3]))
        for lv, n in d.dashed_levels(P, f, fy, 1.0):
            lines.append(dict(fig=fig, swirl=kind, swirler=sw_, level_deg=lv, n_dashes=n))
        cal[-1]["legend_shape_order"] = ",".join(order)
    return pd.DataFrame(rows), pd.DataFrame(cal), pd.DataFrame(lines)


if __name__ == "__main__":
    rows, cal, lines = run()
    rows.to_csv(HERE / "yoon_ahn_markers_raw.csv", index=False)
    cal.to_csv(HERE / "yoon_ahn_axis_calibration.csv", index=False)
    lines.to_csv(HERE / "yoon_ahn_reference_lines.csv", index=False)
    print(cal.round(5).to_string()); print(lines.round(3).to_string())
    g = rows.groupby(["fig", "swirler", "RN"]).full_angle_deg.agg(["count", "mean", "min", "max"])
    print(g.round(2).to_string())
