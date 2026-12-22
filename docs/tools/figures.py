# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw the wiki's data figures in docs/img/figures/ from the repository's own files. Run from the repository root.

    python docs/tools/figures.py [NAME ...]

The charts follow the app's own (`cae/js/chart.js`): 1 px rules, the unit above the axis, line names at the line ends, colours from the app's
variables. One file serves light and dark. `regen-demo` and `nozzle-area-ratio` read runs/demo_3kN_40bar/, so run `bsep run
configs/demo_3kN_40bar.yaml` first. `tornado` reads runs/demo_3kN_40bar_sensitivity.csv from `bsep sensitivity configs/demo_3kN_40bar.yaml
--ipa-table`, and `envelope` two maps from `bsep envelope` (the options are on docs/models/test-day.md). `validation` also prints the table that stands under it on docs/verification/index.md."""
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
             "channel_width": "channel width", "n_channels": "channel count, ±1", "roughness": "roughness Ra", "delivery_pressure": "delivery pressure"}
    s = Svg(830, 246, "Change of the peak hot wall and the jacket pressure drop for a 5 % step of each input")
    for x0, out, title, k in ((0, "T_wg_max_K", "Peak hot wall, K", 1.0), (430, "jacket_dp_bar", "Jacket pressure drop, bar", 1.0)):
        g = d[d.output == out].copy()
        g["swing"] = (g.y_hi - g.y_lo).abs()
        g = g.dropna(subset=["swing"]).sort_values("swing", ascending=False).head(7)
        m = max((g.y_hi - g.y0).abs().max(), (g.y_lo - g.y0).abs().max())
        c, w = x0 + 254, 100
        s.text(x0 + 4, 14, title, "ink", 12, weight=600)
        s.text(c, 34, f"{g.y0.iloc[0]:,.0f}" if out[0] == "T" else f"{g.y0.iloc[0]:.1f}", "ink2", 11.5, "middle")
        for i, r in enumerate(g.itertuples()):
            y = 44 + i * 25
            s.text(x0 + 142, y + 13, names.get(r.input, r.input), "ink", 11.5, "end")
            for v, col in ((r.y_lo, "s1"), (r.y_hi, "s2")):
                q = (v - r.y0) / m * w
                s.rect(min(c, c + q), y + 3, abs(q), 14, col, "surf", 0.5)
                if abs(q) > 5 or i < 3:
                    t = f"{v - r.y0:+.0f}" if out[0] == "T" else f"{v - r.y0:+.1f}"
                    s.text(c + q + (4 if q > 0 else -4), y + 14, t.replace("-", "−"), "ink2", 11, "start" if q > 0 else "end")
        s.line(c, 40, c, 44 + 25 * len(g), "ink2")
    s.rect(4, 228, 12, 12, "s1", "surf", 0.5), s.text(21, 238, "input 5 % lower", "ink2", 11.5), s.rect(134, 228, 12, 12, "s2", "surf", 0.5), s.text(151, 238, "input 5 % higher", "ink2", 11.5)
    save(s, "tornado")


def envelope():
    s = Svg(830, 326, "Where the demo engine can run, without and with an orifice after the jacket")
    for x0, f, title in ((44, "", "as designed"), (444, "_orifice", "orifice of 14 mm² after the jacket")):
        d = pd.read_csv(ROOT / f"runs/demo_3kN_40bar_envelope{f}.csv")
        X, Y = sorted(d.pc_bar.unique()), sorted(d["of"].unique())
        w, h, y0 = 340, 226, 34
        sx, sy = lambda v: x0 + (v - X[0]) / (X[-1] - X[0]) * w, lambda v: y0 + h - (v - Y[0]) / (Y[-1] - Y[0]) * h
        dx, dy = w / (len(X) - 1), h / (len(Y) - 1)
        kind = {"critical heat flux margin": ("s1", 0.55), "hot wall temperature": ("crit", 0.5), "fuel delivery pressure": ("s4", 0.6)}
        for of in Y:                                   # runs of equal state in each row, clipped to the frame
            row = d[d["of"] == of].sort_values("pc_bar")
            st = [("ok" if a == "ok" else "caution" if a == "caution" else b) for a, b in zip(row.status, row.limiting)]
            i = 0
            while i < len(st):
                j = i
                while j + 1 < len(st) and st[j + 1] == st[i]:
                    j += 1
                a, b = max(sx(X[i]) - dx / 2, x0), min(sx(X[j]) + dx / 2, x0 + w)
                t, q = max(sy(of) - dy / 2, y0), min(sy(of) + dy / 2, y0 + h)
                col, op = ("st-ok", 0.28) if st[i] == "ok" else ("st-warn", 0.3) if st[i] == "caution" else kind.get(st[i], ("ink3", 0.5))
                s.path(f"M{a:.1f},{t:.1f}H{b:.1f}V{q + 0.3:.1f}H{a:.1f}Z", col, op=op)
                i = j + 1
        s.path(f"M{x0},{y0}h{w}v{h}h{-w}Z", stroke="card-line")
        s.text(x0, 18, title, "ink", 12, weight=600)
        for v in range(25, 46, 5):
            s.line(sx(v), y0 + h, sx(v), y0 + h + 4, "axis"), s.text(sx(v), y0 + h + 17, str(v), "ink2", 11, "middle")
        for v in (1.0, 1.2, 1.4, 1.6):
            s.text(x0 - 7, sy(v) + 4, f"{v:g}", "ink2", 11, "end")
        s.text(x0 + w / 2, y0 + h + 33, "Chamber pressure, bar", "ink2", 11.5, "middle")
        s.circle(sx(40), sy(1.2), 5, "surf", "ink", 2), s.text(sx(40) + 9, sy(1.2) + 4, "design", "ink", 11.5, weight=600)
    s.text(2, 18, "O/F", "ink2", 11.5)
    x = 44
    for c, op, n, wd in (("st-ok", 0.28, "allowed", 82), ("st-warn", 0.3, "close to a limit", 118), ("s1", 0.55, "fuel can boil", 106), ("crit", 0.5, "hot wall over 1,255 K", 156), ("s4", 0.6, "not enough fuel pressure", 170)):
        s.path(f"M{x},309h12v12h-12Z", c, "card-line", 0.6, op=op), s.text(x + 18, 319, n, "ink2", 11.5)
        x += wd + 20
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
        ("injector", "c* efficiency", "Engine 4 hot fires", M + "injector-cstar-model.md", cs.eta_pred / cs.eta_meas, 1),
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


FIGS = {"bartz-jpl": bartz_jpl, "regen-demo": regen_demo, "cea-of": cea_of, "validation": validation, "liner-strength": liner_strength, "extension": extension, "tornado": tornado, "envelope": envelope}

if __name__ == "__main__":
    for name in sys.argv[1:] or FIGS:
        FIGS[name]()
