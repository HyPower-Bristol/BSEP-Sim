# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw the wiki's data figures in docs/img/figures/ from the repository's own files. Run from the repository root.

    python docs/tools/figures.py [NAME ...]

The charts follow the app's own (`cae/js/chart.js`): 1 px rules, the unit above the axis, line names at the line ends, colours from the app's
variables. One file serves light and dark. `regen-demo` and `nozzle-area-ratio` read runs/demo_3kN_40bar/, so run `bsep run
configs/demo_3kN_40bar.yaml` first. `tornado` reads runs/demo_3kN_40bar_sensitivity.csv from `bsep sensitivity configs/demo_3kN_40bar.yaml
--ipa-table`. `validation` also prints the table that stands under it on docs/verification/index.md."""
import math
import sys
from pathlib import Path

import pandas as pd

import app_style
import diagrams
from diagrams import Svg

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "img" / "figures"


def save(s, name):
    diagrams.OUT = OUT
    s.save(name)


class Chart:
    """Axes in the app's style. `series` draws a line with its name at the right-hand end."""

    def __init__(self, title, xlab, unit, x, y, xt, yt, w=760, h=300, r=130, left=54, fmt="{:g}"):
        self.s, self.x, self.y, self.w, self.h, self.r, self.m = Svg(w, h, title), x, y, w, h, r, left
        self.top, self.bot, self.ends, self.key = 26, h - 40, [], []
        for t in yt:
            self.s.line(left, self.sy(t), w - r, self.sy(t), "grid")
            self.s.text(left - 8, self.sy(t) + 4, fmt.format(t), "ink2", 11, "end")
        self.s.line(left, self.bot, w - r, self.bot, "axis")
        for t in xt:
            self.s.line(self.sx(t), self.bot, self.sx(t), self.bot + 4, "axis")
            self.s.text(self.sx(t), self.bot + 17, f"{t:g}".replace("-", "−"), "ink2", 11, "middle")
        self.s.text(left + (w - r - left) / 2, h - 5, xlab, "ink2", 11.5, "middle")
        self.s.text(2, 12, unit, "ink2", 11.5)

    def sx(self, v):
        return self.m + (v - self.x[0]) / (self.x[1] - self.x[0]) * (self.w - self.r - self.m)

    def sy(self, v):
        return self.top + (self.y[1] - v) / (self.y[1] - self.y[0]) * (self.bot - self.top)

    def series(self, xs, ys, name, c, op=1.0, dots=False, w=1.75, key=False):
        p = [(self.sx(a), self.sy(b)) for a, b in zip(xs, ys)]
        self.s.path("M" + "L".join(f"{a:.1f},{b:.1f}" for a, b in p), stroke=c, w=w, op=op, extra=' stroke-linejoin="round"')
        for a, b in p if dots else p[-1:]:
            self.s.circle(a, b, 3, c, "surf", 1)
        self.key.append((name, c)) if key else self.ends.append([p[-1][0], p[-1][1], name])

    def level(self, y, label, c="crit", x=None, below=False):
        self.s.line(self.m, self.sy(y), self.w - self.r, self.sy(y), c, 1.25, "5 4")
        self.s.text(self.m + 6 if x is None else self.sx(x), self.sy(y) + (15 if below else -6), label, "ink2", 11.5)

    def save(self, name):
        self.ends.sort(key=lambda e: e[1])
        for a, b in zip(self.ends, self.ends[1:]):
            b[1] = max(b[1], a[1] + 15)
        for i, (n, c) in enumerate(self.key):          # lines that end together get a key beside the plot
            x, y = self.w - self.r + 14, self.top + 12 + i * 19
            self.s.line(x, y - 4, x + 16, y - 4, c, 1.75), self.s.circle(x + 8, y - 4, 3, c, "surf", 1), self.s.text(x + 23, y, n, "ink", 11.5)
        for x, y, n in self.ends:
            self.s.text(x + 9, y + 4, n, "ink", 11.5)
        save(self.s, name)


def bartz_jpl():
    d = pd.read_csv(ROOT / "data/validation/bartz_bmg_TR32-415.csv")
    c = Chart("Median ratio of predicted to measured heat flux along the nozzle, by pressure", "Axial position, fraction of the nozzle length", "Predicted / measured heat flux",
              (0.1, 0.96), (0.5, 3), (0.2, 0.4, 0.6, 0.8), (0.5, 1, 1.5, 2, 2.5, 3))
    for lo, hi, name, col in ((0, 75, "below 75 psia", "s1"), (75, 150, "75 to 150 psia", "s2"), (150, 1e9, "above 150 psia", "s3")):
        g = d[(d.p_t_psia >= lo) & (d.p_t_psia < hi)].groupby("z_over_L").ratio.median()
        c.series(g.index, g.values, name, col, dots=True, key=True)
    c.level(1, "prediction equals measurement", "ink2", below=True)
    c.save("bartz-jpl")


def regen_demo():
    d = pd.read_csv(ROOT / "runs/demo_3kN_40bar/stations.csv").sort_values("x")
    x = d.x * 1e3
    c = Chart("Wall and coolant temperature along the demo engine", "Distance from the throat, mm", "K", (x.iloc[0], x.iloc[-1]), (200, 1400), (-150, -100, -50, 0, 50), range(200, 1401, 200))
    for k, name, col in (("T_wg", "hot wall", "s2"), ("T_wc", "coolant-side wall", "s3"), ("T_b", "coolant", "s1")):
        c.series(x, d[k], name, col)
    c.level(1255, "1,255 K, end of the held IN718 tensile data")
    c.save("regen-demo")


def cea_of():
    from bsep_sim.thermochem import cea
    ofs = [1.0 + 0.1 * i for i in range(16)]
    c = Chart("Ideal sea-level specific impulse against mixture ratio", "Mixture ratio O/F", "Ideal sea-level Isp, s", (1.0, 2.5), (200, 300), (1, 1.25, 1.5, 1.75, 2, 2.25, 2.5), range(200, 301, 20))
    for (pc, eps), op in zip(((20, 3.92), (40, 6.60), (60, 9.07), (80, 11.38)), (0.4, 0.6, 0.8, 1)):
        c.series(ofs, [cea.performance(pc * 1e5, of, eps, "chao_rossini_1965", p_amb_pa=101325.0).isp_amb for of in ofs], f"{pc} bar, ε {eps:g}", "s1", op)
    c.save("cea-of")


def separation():
    from bsep_sim.nozzle import separation as sp
    d = pd.read_csv(ROOT / "data/validation/nozzle_separation_hotfire_residuals.csv")
    d = d[(d.criterion == "schmucker") & (d["mode"] == "direct")]
    c = Chart("Wall pressure at separation over ambient pressure against Mach number, three criteria and fired nozzles", "Mach number at the wall where the flow separates", "Separation pressure over ambient pressure",
              (2.6, 5), (0, 0.6), (3, 3.5, 4, 4.5, 5), (0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6), h=330, r=170)
    model = d.table.isin(["A-7", "A-10"])
    for m, col in ((d.stratum == "cone", "ink3"), (d.stratum.ne("cone") & ~model, "a-nozzle"), (model, "s2")):
        for a, b in zip(d.M_i[m], d.pi_pa_meas[m]):
            c.s.circle(c.sx(a), c.sy(b), 3, "none" if col == "ink3" else col, col if col == "ink3" else "surf", 1)
    xs = [2.6 + 0.04 * i for i in range(61)]
    c.series(xs, [(1.88 * x - 1) ** -0.64 for x in xs], "Schmucker", "s1")
    c.series(xs, [1 / x for x in xs], "Stark", "s3")
    c.series([2.84, 3.36], [0.4, 0.4], "", "s5")
    c.ends.pop(), c.s.text(c.sx(3.1), c.sy(0.4) - 8, "Summerfield", "ink", 11.5, "middle")
    for i, (n, f, k) in enumerate((("cone", "none", "ink3"), ("bell, full size", "a-nozzle", "surf"), ("bell, small model", "s2", "surf"))):
        c.s.circle(c.w - 150, 44 + i * 19, 3.4, f, k, 1), c.s.text(c.w - 140, 48 + i * 19, n, "ink", 11.5)
    c.save("separation")


def mach():
    """Mach number of the demo engine from the 2-D solver, drawn as bands of one colour."""
    import warnings
    import numpy as np
    import yaml
    from matplotlib.figure import Figure
    from bsep_sim.cfd import from_engine, to_grid
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    warnings.filterwarnings("ignore")
    f = from_engine(analyze(EngineConfig(**yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8")))))
    x, r, m = to_grid(f, "mach", 900, 240)
    x, r = np.asarray(x) * 1e3, np.asarray(r) * 1e3
    bl = [b for b in f.blocks if b["name"] in ("chamber_fill", "nozzle")]
    wall = sorted({(float(a) * 1e3, float(b) * 1e3) for q in bl for a, b in zip(np.asarray(q["x"])[:, -1], np.asarray(q["r"])[:, -1])})
    lo, hi, k, x0, y0 = -60.0, wall[-1][0], 6.2, 44, 232
    s = Svg(830, 474, "Mach number in the demo engine")
    X, Y = lambda v: x0 + (v - lo) * k, lambda v: y0 - v * k
    levels = [0, 0.25, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]
    mm = np.ma.masked_invalid(m)
    xx, rr = (x, r) if np.ndim(x) == 2 else np.meshgrid(x, r, indexing="ij" if mm.shape[0] == len(x) else "xy")
    cs = Figure().subplots().contourf(xx, rr, mm, levels=levels)
    for i, path in enumerate(cs.get_paths()):
        d = ""
        for poly in path.to_polygons(closed_only=True):
            pts = np.clip(poly, (lo, -1e9), (hi, 1e9))
            d += "M" + "L".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in pts[::2]) + "Z"
        if d:
            s.path(d, "s1", op=0.08 + 0.92 * i / (len(levels) - 2))
    for v in range(-60, 61, 20):
        s.text(X(v), 446, str(v), "ink2", 11, "middle")
    for sg in (1, -1):
        s.path("M" + "L".join(f"{X(a):.1f},{Y(sg * b):.1f}" for a, b in wall if a >= lo), None, "ink", 2)
    s.text(X(0), 466, "distance from the throat, mm", "ink2", 11.5, "middle")
    for i in range(len(levels) - 1):
        s.path(f"M{x0 + 90 * i},14h22v12h-22Z", "s1", op=0.08 + 0.92 * i / (len(levels) - 2))
        s.text(x0 + 90 * i + 27, 24, f"{levels[i]:g} to {levels[i + 1]:g}", "ink2", 11)
    save(s, "mach")


def discharge():
    from bsep_sim.nozzle import discharge as dc
    d = pd.read_csv(ROOT / "data/validation/nozzle_discharge_residuals.csv")
    d = d[d.set.isin(["declared", "supplementary"])]
    xs = [0.6 + 0.04 * i for i in range(86)]
    c = Chart("Throat discharge coefficient against wall curvature", "Throat wall radius of curvature over throat radius", "Discharge coefficient", (0.5, 4), (0.97, 1.0), (0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4), (0.97, 0.98, 0.99, 1.0), h=300, r=190, fmt="{:.2f}")
    inv = [dc.cd_inviscid_toroidal(x, 1.4) for x in xs]
    inv = [getattr(v, "cd", v) for v in inv]
    vis = [dc.viscous_deficit_tang_fenn(dc.reynolds_star(2.05e6, x), 1.4, allow_extrapolation=True) for x in xs]       # sonic Reynolds number of the R = 2 test
    c.series(xs, inv, "curvature only", "s1"), c.series(xs, [a - b for a, b in zip(inv, vis)], "with the boundary layer", "s2")
    for r in d.itertuples():
        if r.unc == r.unc:
            c.s.line(c.sx(r.R), c.sy(min(r.cd + r.unc, 1)), c.sx(r.R), c.sy(max(r.cd - r.unc, 0.97)), "ink2", 1.2)
        c.s.circle(c.sx(r.R), c.sy(r.cd), 3.6, "surf", "ink", 1.6)
    c.s.circle(c.w - 170, 150, 3.6, "surf", "ink", 1.6), c.s.text(c.w - 158, 154, "measured", "ink", 11.5)
    c.save("discharge")


def liner_strength():
    from bsep_sim.materials import registry
    c = Chart("Yield strength of the liner materials against temperature", "Temperature, K", "Yield strength, MPa", (300, 1300), (0, 1200), range(300, 1301, 200), range(0, 1201, 200), h=330)
    for name, label, col, at, dy in (("IN718_wrought_Haynes", "IN718", "s1", 700, -9), ("Haynes282_wrought_twostepaged", "Haynes 282", "s2", 760, -9),
                                     ("Haynes230_wrought_solutionannealed", "Haynes 230", "s3", 960, -9), ("CuCrZr_wrought_SAA", "CuCrZr", "s4", 400, 16), ("GRCop84_wrought", "GRCop-84", "s5", 560, 18)):
        m = registry.get(name)
        a, b = m.props["yield"].span
        T = [300 + (min(b, 1300) - 300) * i / 80 for i in range(81)]
        c.series(T, [m.value("yield", max(q, a)) for q in T], "", col)
        c.ends.pop()
        c.s.text(c.sx(at), c.sy(m.value("yield", at)) + dy, label, "ink", 11.5, "middle", 600)
        lim = m.T_wg_limit
        c.s.circle(c.sx(lim), c.sy(m.value("yield", min(lim, b))), 5.5, "none", col, 1.8)
    c.s.circle(c.w - c.r + 22, 40, 5.5, "none", "ink2", 1.8), c.s.text(c.w - c.r + 34, 44, "hot-wall limit", "ink2", 11.5)
    c.s.line(c.sx(1164), c.top, c.sx(1164), c.bot, "ink2", 1, "4 3"), c.s.text(c.sx(1164) - 6, c.top + 10, "demo engine, 1,164 K", "ink2", 11.5, "end")
    c.save("liner-strength")


def extension():
    from bsep_sim.engine import hardware, io
    from bsep_sim.nozzle import extension as ex
    hw = hardware.freeze(io.load(str(ROOT / "configs/demo_3kN_40bar.yaml")))
    o = {"existing": None} | {f"ext{e}": ex.spec_from_string(f"eps={e}", "extend") for e in (8, 12, 20)}
    m = ex.family_models(hw, o, 40e5, 1.2, 0.93, losses=True)
    alt = [0.25 * i for i in range(81)]
    m = m[0] if isinstance(m, tuple) else m
    c = Chart("Specific impulse against altitude for the demo engine and three extensions", "Altitude, km", "Delivered Isp, s", (0, 20), (200, 265), range(0, 21, 5), range(200, 261, 10), h=320, r=170)
    rows = ex.altitude_table(m, [a * 1e3 for a in alt])
    for (k, name), col in zip((("existing", "as built, ε 6"), ("ext8", "extended to 8"), ("ext12", "extended to 12"), ("ext20", "extended to 20")), ("s1", "s2", "s3", "s5")):
        q = rows[k][:len(alt)]
        ys, sep = [r["isp"] for r in q], [bool(r["separated"]) for r in q]
        n = sum(sep)
        if n:
            c.s.path("M" + "L".join(f"{c.sx(a):.1f},{c.sy(y):.1f}" for a, y in zip(alt[:n + 1], ys[:n + 1])), stroke=col, w=1.75, dash="4 4")
        c.series(alt[n:], ys[n:], name, col)
    c.s.line(c.w - 156, c.bot - 8, c.w - 128, c.bot - 8, "ink2", 1.75, "4 4"), c.s.text(c.w - 120, c.bot - 4, "flow separated", "ink2", 11.5)
    c.save("extension")


def tornado():
    d = pd.read_csv(ROOT / "runs/demo_3kN_40bar_sensitivity.csv", comment="#")
    names = {"eta_cstar": "c* efficiency", "of": "O/F", "gas_scale": "heat-load scale", "liner_thickness": "liner thickness", "pc": "chamber pressure", "channel_height": "channel height",
             "channel_width": "channel width", "n_channels": "channel count, ±1", "roughness": "roughness Ra", "delivery_pressure": "delivery pressure", "coolant_T_in": "coolant inlet"}
    s = Svg(830, 246, "Change of the peak hot wall and the jacket pressure drop for a 5 % step of each input")
    for x0, out, title, k in ((0, "T_wg_max_K", "Peak hot wall, K", 1.0), (430, "jacket_dp_bar", "Jacket pressure drop, bar", 1.0)):
        g = d[d.output == out].copy()
        g["swing"] = (g.y_hi - g.y_lo).abs()
        g = g.dropna(subset=["swing"]).sort_values("swing", ascending=False).head(7)
        m = max((g.y_hi - g.y0).abs().max(), (g.y_lo - g.y0).abs().max())
        c, w = x0 + 262, 92
        s.text(x0 + 4, 14, title, "ink", 12, weight=600)
        s.text(c, 34, f"{g.y0.iloc[0]:,.0f}" if out[0] == "T" else f"{g.y0.iloc[0]:.1f}", "ink2", 11.5, "middle")
        for i, r in enumerate(g.itertuples()):
            y = 44 + i * 25
            s.text(x0 + 134, y + 13, names.get(r.input, r.input), "ink", 11.5, "end")
            for v, col in ((r.y_lo, "s1"), (r.y_hi, "s2")):
                q = (v - r.y0) / m * w
                s.rect(min(c, c + q), y + 3, abs(q), 14, col, "surf", 0.5)
                if abs(q) > 5 or i < 3:
                    t = f"{v - r.y0:+.0f}" if out[0] == "T" else f"{v - r.y0:+.1f}"
                    s.text(c + q + (4 if q > 0 else -4), y + 14, t.replace("-", "−"), "ink2", 11, "start" if q > 0 else "end")
        s.line(c, 40, c, 44 + 25 * len(g), "ink2")
    s.rect(4, 228, 12, 12, "s1", "surf", 0.5), s.text(21, 238, "input 5 % lower", "ink2", 11.5), s.rect(134, 228, 12, 12, "s2", "surf", 0.5), s.text(151, 238, "input 5 % higher", "ink2", 11.5)
    save(s, "tornado")


def _fire(job):
    from bsep_sim.engine import hardware, io, offdesign as od
    orifice, pc, of = job
    cfg = io.load(str(ROOT / "configs/demo_3kN_40bar.yaml"))
    cfg.feed.dp_orifice_fuel = orifice
    try:
        p = od.predict_fire(hardware.freeze(cfg), od.FireSetting(pc=pc * 1e5, of=of, eta_cstar=0.93), fast=True, suggest_backpressure=False)
    except (ValueError, RuntimeError):
        return pc, of, "none"
    if not p.ok:
        return pc, of, "none"
    bad = [c.name for c in p.checks if c.status == "fail"]
    kinds = (("boil", "heat flux"), ("wall", "hot wall"), ("feed", "delivery"), ("rated", "chamber pressure"))
    if bad and not any(w in b for _, w in kinds for b in bad):
        raise SystemExit(f"envelope: no colour for the limit {bad} at {pc} bar, O/F {of}")
    return pc, of, next((k for k, w in kinds if any(w in b for b in bad)), "caution" if any(c.status == "caution" for c in p.checks) else "ok")


def envelope():
    """Every cell is its own predicted fire, a few minutes in all. They are kept in runs/ and read back until that file is deleted."""
    import json
    from concurrent.futures import ProcessPoolExecutor
    keep = ROOT / "runs" / "demo_3kN_40bar_envelope.json"
    X, Y = list(range(25, 46, 2)), [1.0, 1.1, 1.2, 1.3, 1.4, 1.5]
    s = Svg(830, 340, "Where the demo engine can run, without and with an orifice after the jacket")
    look = {"ok": ("st-ok", 0.3, "allowed"), "caution": ("st-warn", 0.3, "close to a limit"), "boil": ("s1", 0.55, "fuel can boil"), "wall": ("crit", 0.5, "hot wall over 1,255 K"),
            "feed": ("s4", 0.65, "not enough fuel pressure"), "rated": ("s5", 0.45, "over the rated pressure"), "none": ("ink3", 0.45, "cannot run")}
    seen = set()
    if not keep.is_file():
        with ProcessPoolExecutor(4) as ex:
            keep.write_text(json.dumps({str(dp): list(ex.map(_fire, [(dp, a, b) for a in X for b in Y])) for dp in (0.0, 13e5)}))
    fires = json.loads(keep.read_text())
    for x0, dp, title in ((44, 0.0, "as designed"), (444, 13e5, "with an orifice of 13 bar after the jacket")):
        cell = {(a, b): k for a, b, k in fires[str(dp)]}
        w, h, y0 = 31, 36, 34
        s.text(x0, 18, title, "ink", 12, weight=600)
        for i, a in enumerate(X):
            for j, b in enumerate(Y):
                k = cell[a, b]
                seen.add(k)
                s.path(f"M{x0 + i * w},{y0 + (len(Y) - 1 - j) * h}h{w}v{h}h{-w}Z", look[k][0], "surf", 1.2, op=look[k][1])
        for i, a in enumerate(X):
            s.text(x0 + (i + 0.5) * w, y0 + len(Y) * h + 15, str(a), "ink2", 11, "middle")
        for j, b in enumerate(Y):
            s.text(x0 - 7, y0 + (len(Y) - 0.5 - j) * h + 4, f"{b:.1f}", "ink2", 11, "end")
        s.text(x0 + len(X) * w / 2, y0 + len(Y) * h + 32, "Chamber pressure, bar", "ink2", 11.5, "middle")
        cx, cy = x0 + (40 - X[0] + 1) / 2 * w, y0 + (len(Y) - 0.5 - Y.index(1.2)) * h
        s.circle(cx, cy, 5, "surf", "ink", 2)
    s.text(2, 18, "O/F", "ink2", 11.5)
    x, y = 44, 302
    for k, (c, op, n) in look.items():
        if k in seen:
            if k == "feed":
                x, y = 44, 322
            s.path(f"M{x},{y}h12v12h-12Z", c, op=op), s.text(x + 17, y + 10, n, "ink2", 11.5)
            x += 36 + len(n) * 5.8
    s.circle(x + 5, y + 6, 5, "surf", "ink", 2), s.text(x + 15, y + 10, "design", "ink2", 11.5)
    save(s, "envelope")


# ---- predicted against measured, every held case ----

def cases():
    """(stage id, quantity, data, model page, ratios or (low, high), failed[, points]). A pair is a range already published where the points are not
    public. `points` is given where each measured point was compared with several variants of the model."""
    r = lambda n, d="validation": pd.read_csv(ROOT / "data" / d / f"{n}.csv", comment="#")
    air, eth, gw, e4 = r("bartz_bmg_TR32-415"), r("bartz_aerojet_ethanol_residuals"), r("jpl_stations", "verification/gas_wall"), r("e4_regen_case")
    film, ox = r("film_cr171714_residuals"), r("sc_oxygen_spencer_residuals")
    ox = ox[(ox.P >= 5.04e6) & (ox.P <= 12e6)]
    f = lambda ds: (lambda x: x.ratio_pred / x.ratio_meas)(film[film.scored & film.dataset.str.startswith(ds) & film.variant.isin(["psiL0.025_d1.0", "psiL0.06_d1.0"])])
    cd, sep, wp = r("nozzle_discharge_residuals"), r("nozzle_separation_hotfire_residuals"), r("nozzle_wallpressure_residuals")
    cd = cd[(cd.R >= 2) & cd.set.isin(["declared", "supplementary"])]
    sep = sep[(sep.criterion == "schmucker") & (sep["mode"] == "full") & (sep.stratum == "test")]
    sw, ang, ken, ecda, cs = r("caseA_cd_residuals", "verification/injector_cfd"), r("caseA_cone_angle_residuals", "verification/injector_cfd"), r("injector_swirl_kenny_residuals"), r("injector_swirl_e4_cda"), r("injector_cstar_e4")
    sw, ken = sw[(sw.model == "friction") & sw.residual_pct.notna()], ken[(ken.model == "friction") & (ken.n == 3)]
    ang = ang[ang.model == "inviscid"]
    ac = r("stability_acoustic_modes")
    ac = ac[ac.f_meas.notna() & ~ac.case.str.startswith("E4")]
    fat, cu = r("structures_mus_in718_residuals"), r("structures_porowski_cu_residuals")
    visc, cond, eos = r("ipa_viscosity_es_residuals"), r("ipa_conductivity_gc_residuals"), r("ipa_eos_residuals")
    fl = r("flight_aero_arcas_residuals")
    cp, ca = fl[(fl.quantity == "xcp_pct") & fl.regime.isin(["subsonic_valid", "supersonic"])], fl[fl.quantity == "CA_corr"]
    M, V = "models/", "verification/"
    return [
        ("cooling", "Coolant temperature rise", "four 2026 engines, blind", M + "regen-cooling.md", (1.31, 3.10), 0),
        ("cooling", "Coolant temperature rise", "Engine 4 hot fires", V + "e4-regen.md", e4.dT_A2_pred_K / e4.dT_A2_fit_asymptote_K, 0),
        ("cooling", "Temperature rise at start-up", "five cases, blind", M + "transient-regen.md", (1.15, 1.91), 0),
        ("cooling", "Wall heat flux, Bartz", "heated air", M + "heat-gas-side.md", air.ratio, 0),
        ("cooling", "Wall heat flux, Bartz", "LOx and GOX with ethanol", V + "bartz-calorimeter.md", 1 + eth.dev_base, 0),
        ("cooling", "Wall heat flux, 2-D edge", "heated air", V + "gas-wall-validation.md", 1 + gw.diff_euler, 0),
        ("cooling", "Effect of a fuel film", "platelet injector", M + "heat-film.md", f("PAT"), 1, 41),
        ("cooling", "Effect of a fuel film", "triplet injector", M + "heat-film.md", f("EDM"), 1, 28),
        ("cooling", "LOx coolant, Dittus-Boelter", "heated tubes", M + "heat-coolant-oxygen.md", 1 + ox.dev_DB, 1),
        ("cooling", "LOx coolant, Case 21", "heated tubes", M + "heat-coolant-oxygen.md", 1 + ox.dev_Case21, 1),
        ("cooling", "LOx coolant, Taylor", "heated tubes", M + "heat-coolant-oxygen.md", 1 + ox.dev_Taylor1968, 1),
        ("cooling", "IPA viscosity", "273 to 403 K", M + "props-ipa-transport.md", 1 + visc.dev_LL2018, 0),
        ("cooling", "IPA conductivity", "293 to 323 K", M + "props-ipa-transport.md", 1 + cond[~cond.anchor].dev_eth_cs_pct / 100, 0),
        ("nozzle", "Throat discharge coefficient", "throat curvature 2 or more", M + "nozzle-discharge.md", cd.cd_combined / cd.cd, 0),
        ("nozzle", "Separation pressure", "bell nozzles, hot fire", M + "nozzle-separation.md", 1 + sep.rel_resid_pi, 0),
        ("nozzle", "Wall pressure, 1-D", "area ratio 100 to 1,000", M + "nozzle-separation.md", 1 + wp.cea_shifting, 0),
        ("structure", "Fatigue life, IN718", "wrought bar at 300 K", M + "structures-chamber.md", 10 ** fat[fat.T_K == 300].log10_ratio, 0),
        ("structure", "Chamber life, copper", "fired cylinders", M + "structures-chamber.md", 10 ** cu.log10_ratio, 0),
        ("injector", "Discharge coefficient", "water, three elements", M + "injector-swirl.md", 1 + sw.residual_pct / 100, 0, sw.swirler.nunique()),
        ("injector", "Discharge coefficient", "water, inlet count not published", M + "injector-swirl.md", 1 + ken.Cd_resid_pct / 100, 1),
        ("injector", "Flow area", "Engine 4 hot fires", M + "injector-swirl.md", 1 + ecda[ecda.scored].resid_friction_pct / 100, 0),
        ("injector", "Spray angle, free surface", "water, atmospheric", M + "injector-swirl.md", list(ang.angle_predicted_full_deg / ang.angle_measured_full_deg) + list((ken.angle_model / ken.angle_meas)[:1]), 1),
        ("injector", "Spray angle, exit", "water, atmospheric", M + "injector-swirl.md", list(ang.exit_angle_full_deg_added_20261212 / ang.angle_measured_full_deg) + list((ken.angle_exit_model / ken.angle_meas)[:1]), 0),
        ("injector", "c* efficiency", "Engine 4 hot fires", M + "injector-cstar-model.md", (cs.eta_pred / cs.eta_meas)[cs.scored], 1),
        ("injector", "Acoustic frequencies", "published test chambers", M + "stability.md", ac.f_pred / ac.f_meas, 0),
        ("vehicle", "Centre of pressure", "wind tunnel, sounding rocket", M + "flight.md", cp.pred_alpha0 / cp.data, 0),
        ("vehicle", "Axial force", "wind tunnel, sounding rocket", M + "flight.md", ca.pred_alpha0 / ca.data, 0),
    ]


def summary():
    """The rows of `cases` with n, low, middle and high. The bar is the 10th to 90th percentile from 20 points up and the full range below that."""
    for stage, what, data, page, x, bad, *n in cases():
        if isinstance(x, tuple):
            yield stage, what, data, page, None, x[0], None, x[1], bad
            continue
        x = pd.Series(list(x), dtype=float).dropna()
        q = (0.1, 0.9) if len(x) >= 20 else (0, 1)
        yield stage, what, data, page, n[0] if n else len(x), x.quantile(q[0]), x.median(), x.quantile(q[1]), bad


def validation():
    rows, st = list(summary()), {i: (n, name, ic) for i, n, name, ic in app_style.stages()}
    groups = [g for g in st if any(r[0] == g for r in rows)]
    x0, x1, rh, gh = 418, 768, 23, 30
    h = 40 + len(rows) * rh + len(groups) * gh + 42
    s = Svg(860, h, "Predicted divided by measured for every model with test data")
    lo, hi = math.log10(0.11), math.log10(8)
    sx = lambda v: x0 + (math.log10(v) - lo) / (hi - lo) * (x1 - x0)
    fmt = lambda v: f"{v:.2f}"
    yb = h - 40
    for t in (0.125, 0.25, 0.5, 1, 2, 4, 8):
        s.line(sx(t), 34, sx(t), yb, "ink2" if t == 1 else "grid", 1.25 if t == 1 else 1)
        s.text(sx(t), 28, f"{t:g}", "ink" if t == 1 else "ink2", 11.5, "middle", 600 if t == 1 else 400)
        s.text(sx(t), yb + 16, f"{t:g}", "ink2", 11.5, "middle")
    s.text(sx(1), 12, "equal", "ink", 11.5, "middle", 600), s.text(sx(0.125) - 8, 12, "predicts too low", "ink2", 11.5), s.text(x1, 12, "predicts too high", "ink2", 11.5, "end")
    s.text(852, 28, "median", "ink2", 11.5, "end")
    y = 40
    for g in groups:
        n, name, ic = st[g]
        s.line(0, y + 4, 860, y + 4, "card-line")
        s.icon(8, y + 11, ic, f"a-{g}", 15), s.text(30, y + 23, f"{n} {name}", f"a-{g}", 12.5, weight=600)
        y += gh
        for stage, what, data, page, cnt, a, m, b, bad in rows:
            if stage != g:
                continue
            c, yy = "crit" if bad else f"a-{g}", y + rh / 2
            if bad:
                s.path(f"M{x0 - 398 - 8:.1f},{yy - 4:.1f}l8,8m0,-8l-8,8", stroke="crit", w=1.8)
            s.text(30, yy + 4, what, "ink", 12, link=page)
            s.text(x0 - 14, yy + 4, data, "ink2", 11, "end")
            s.path(f"M{sx(a):.1f},{yy:.1f}H{max(sx(b), sx(a) + 3):.1f}", stroke=c, w=7, op=0.38)
            s.path(f"M{sx(a):.1f},{yy - 3.5:.1f}v7M{max(sx(b), sx(a) + 3):.1f},{yy - 3.5:.1f}v7", stroke=c, w=1.2)
            if m is not None:
                s.circle(sx(m), yy, 4.2, c, "surf", 1.4)
            s.text(852, yy + 4, fmt(m) if m is not None else "", "ink2", 11.5, "end")
            y += rh
    s.text((x0 + x1) / 2, h - 3, "Predicted / measured, logarithmic scale", "ink2", 11.5, "middle")
    save(s, "validation")
    print("| Stage | Result | Test data | Points | Low | Median | High |\n|---|---|---|---:|---:|---:|---:|")
    for stage, what, data, page, cnt, a, m, b, bad in rows:
        rel = page[13:] if page.startswith("verification/") else "../" + page
        print(f"| {':mark-fail: ' if bad else ''}{st[stage][1]} | [{what}]({rel}) | {data} | {cnt or ''} | {fmt(a)} | {fmt(m) if m is not None else ''} | {fmt(b)} |".replace("c* ", r"c\* "))


def jpl_pressure():
    d = pd.read_csv(ROOT / "data/verification/euler2d/jpl_wall_pressure.csv").sort_values("z_over_L")
    z = d.z_over_L * 5.925 - 3.573                     # inches from the throat: nozzle length and throat station of the report
    c = Chart("Wall pressure along the JPL nozzle, 283 measured taps and the solver", "Distance from the throat, inches", "Wall pressure over chamber pressure", (-3.6, 2.4), (0, 1), (-3, -2, -1, 0, 1, 2),
              (0, 0.2, 0.4, 0.6, 0.8, 1), h=320)
    g = d.groupby(z.round(3)).p_over_pt_cfd_same_z.mean()
    c.series(g.index, g.values, "solver, at the taps", "s1", w=2)
    c.s.line(c.sx(0), c.top, c.sx(0), c.bot, "ink3", 1, "3 4"), c.s.text(c.sx(0) + 6, c.top + 12, "throat", "ink2", 11.5)
    for a, b in zip(z, d.p_over_pt_data):
        c.s.circle(c.sx(a), c.sy(b), 2.6, "none", "s2", 1.1)
    c.s.circle(c.w - 116, c.top + 60, 3, "none", "s2", 1.2), c.s.text(c.w - 107, c.top + 64, "measured, 9 runs", "ink", 11.5)
    c.save("jpl-wall-pressure")


def bree():
    d = pd.read_csv(ROOT / "data/verification/cyclic_fea/v2b_bree.csv")
    c = Chart("Limits of the Bree diagram, exact and from the finite-element model", "Constant load X, stress over yield strength", "Thermal stress range Y, over yield strength", (0, 1), (0, 8), (0, 0.2, 0.4, 0.6, 0.8, 1), (0, 2, 4, 6, 8), h=330, r=150)
    xs = [0.125 + 0.0125 * i for i in range(71)]
    c.series(xs, [1 / x if x <= 0.5 else 4 * (1 - x) for x in xs], "", "s2", w=2)
    c.series([0, 1], [1, 0], "", "s1", w=2)
    c.series([0, 0.5], [2, 2], "", "s3", w=2)
    c.ends = []
    for k, col in (("ratchet", "s2"), ("elastic", "s1"), ("reverse", "s3")):
        for a, b in zip(d.X, d[f"Y_{k}_fe"]):
            if b == b:
                c.s.circle(c.sx(a), c.sy(b), 4, col, "surf", 1.4)
    for x, y, t in ((0.62, 4.6, "grows with every cycle"), (0.07, 3.1, "yields back and forth"), (0.17, 1.28, "yields once, then elastic"), (0.05, 0.32, "stays elastic")):
        c.s.text(c.sx(x), c.sy(y), t, "ink2", 11.5)
    c.s.circle(c.w - 134, c.top + 8, 4, "ink3", "surf", 1.4), c.s.text(c.w - 124, c.top + 12, "model", "ink", 11.5)
    c.s.line(c.w - 142, c.top + 27, c.w - 128, c.top + 27, "ink3", 2), c.s.text(c.w - 124, c.top + 31, "exact limit", "ink", 11.5)
    c.save("bree")


def bell_net():
    """Characteristics of the cut ideal bell and the optimum bell at the size of the demo engine's nozzle."""
    import numpy as np
    from bsep_sim.geometry import moc, rao
    g, r1, r2, eps, lf = 1.2115, 1.5, 0.8, 6.0, 0.85
    x, r, _, M, th, _, lam = moc.tic(g, r2, eps, lf, r1)
    key = rao.key(g, r1, r2, eps, lf)
    b = rao.bell(*key)
    w, k, x0 = 760, 138.0, 56
    s, y0 = Svg(w, 812, "Characteristic nets of the cut ideal bell and of the optimum bell"), 372
    t = np.linspace(0, 1, 800)
    fine = lambda q: np.column_stack([np.interp(t, np.linspace(0, 1, len(q)), np.asarray(q)[:, i]) for i in (0, 1)])          # noqa: E731
    for (kern, turn, mk), wx, wr, title, end in ((moc.net(g, r2, round(M, 6), R1=r1), x, r, f"Ideal bell, cut. Throat arc to {math.degrees(th):.1f}°, divergence efficiency {lam:.4f}", "A"),
                                                 (rao.net(*key), b["x"], b["r"], f"Optimum bell. Throat arc to {math.degrees(b['theta_n']):.1f}°, divergence efficiency {b['lambda_div']:.4f}", "D")):
        X, Y = (lambda q: x0 + q * k), (lambda q, y0=y0: y0 - q * k)
        inside = lambda q: (q[:, 1] <= np.interp(q[:, 0], wx, wr) + 1e-6) & (q[:, 0] <= wx[-1])          # noqa: E731
        s.text(2, Y(2.55), title, "ink", 12.5, weight=600)
        for n in (0, 1, 2):
            s.line(x0 - 4, Y(n), X(wx[-1]), Y(n), "grid"), s.text(x0 - 9, Y(n) + 4, f"{n}", "ink2", 11, "end")
        for n in range(5):
            s.line(X(n), Y(0), X(n), Y(0) + 4, "axis"), s.text(X(n), Y(0) + 17, f"{n}", "ink2", 11, "middle")
        for lines, col in ((kern, "ink3"), (turn, "s1")):
            for q in map(fine, lines):
                q = q[inside(q)][::8]
                if len(q) > 1:
                    s.path("M" + "L".join(f"{X(a):.1f},{Y(c):.1f}" for a, c in q), stroke=col, w=0.8)
        q = fine(mk["ae"])
        q = q[inside(q)][::8]
        s.path("M" + "L".join(f"{X(a):.1f},{Y(c):.1f}" for a, c in q), stroke="s2", w=2, dash="6 4")
        s.path("M" + "L".join(f"{X(a):.1f},{Y(c):.1f}" for a, c in zip(wx[::4], wr[::4])) + f"L{X(wx[-1]):.1f},{Y(wr[-1]):.1f}", stroke="ink", w=2.2)
        s.line(x0, Y(0), X(wx[-1]), Y(0), "ink2", 1, "9 3 2 3")
        for p, lab in ((mk["T"], "T"), (mk["A"], end)):
            s.circle(X(p[0]), Y(p[1]), 4.2, "surf", "ink", 1.4), s.text(X(p[0]) + 7, Y(p[1]) - 7, lab, "ink", 12.5, weight=600)
        y0 += 396
    s.text(x0 + 2 * k, 806, "Distance along the axis and from it, in throat radii", "ink2", 11.5, "middle")
    save(s, "bell-net")


def extension_study():
    """Gain with altitude and margin against separation for extensions to 10, 15 and 25 (tools/plot_nozzle_extension.py works out the numbers)."""
    import numpy as np
    sys.path.insert(0, str(ROOT / "tools"))
    import plot_nozzle_extension as px
    alt, gain, pcs, margin = px.numbers()
    c = Chart("Isp gain of an extension against altitude", "Altitude, km", "Gain over the nozzle as built, s", (0, 40), (-20, 25), (0, 10, 20, 30, 40), (-20, -10, 0, 10, 20), h=320)
    c.level(0, "", "ink2")
    for (e, y), col in zip(gain.items(), ("s1", "s2", "s3")):
        c.series(alt / 1e3, y, f"area ratio {e:g}", col)
    c.save("extension-gain")
    c = Chart("Separation margin on the stand against chamber pressure", "Chamber pressure, bar", "Exit pressure over separation pressure, sea level", (15, 60), (0, 3), (20, 30, 40, 50, 60), (0, 1, 2, 3), h=320, r=165)
    c.s.rect(c.m, c.sy(1), c.w - c.r - c.m, c.bot - c.sy(1), "crit", "none", 0, op=0.07), c.level(1, "", "crit"), c.s.text(c.w - c.r - 8, c.bot - 8, "the flow separates", "ink2", 11.5, "end")
    for (e, y), col in zip(margin.items(), ("s5", "s1", "s2", "s3")):
        k = np.isfinite(y)
        c.series(np.asarray(pcs)[k], np.asarray(y)[k], f"area ratio {e:.0f}" + (", as built" if e < 7 else ""), col)
    c.save("extension-separation")


FIGS = {"jpl-wall-pressure": jpl_pressure, "bree": bree, "bell-net": bell_net, "extension-study": extension_study, "bartz-jpl": bartz_jpl, "regen-demo": regen_demo, "cea-of": cea_of, "validation": validation, "separation": separation, "discharge": discharge, "liner-strength": liner_strength, "extension": extension, "tornado": tornado, "envelope": envelope, "mach": mach}

if __name__ == "__main__":
    for name in sys.argv[1:] or FIGS:
        FIGS[name]()
