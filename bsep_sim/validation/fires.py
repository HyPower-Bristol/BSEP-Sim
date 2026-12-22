# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prediction against every fire that the repository holds, one row per measured value (docs/verification/fires.md).

The rows are read from the comparison files in data/validation, which tools/validate_*.py write. Nothing is fitted, dropped or averaged here: a value that the
model misses is in the same list as one that it meets. Each row says whether the model's settings were written down before the comparison was run, on the evidence
of a sentence in the repository (`EVIDENCE`, checked by the tests), and whether the comparison was scored.
`bsep fires [--group KEY] [--csv PATH] [--png PATH]`.
"""
from __future__ import annotations

import csv
import io
import math
from pathlib import Path

import numpy as np

from bsep_sim.validation.registry import ROOT, read_csv

V = "data/validation/"
WITHIN = 0.20                                  # the share of rows within 20 % is given for reading only. It is no pass mark
BEFORE = {"yes": "Fixed before the comparison", "no": "Chosen or added after seeing data", "unknown": "Not recorded"}

# group -> label, unit of the values, page, what the page concludes (first words, with the phrase that says so)
GROUPS = dict(
    gas_flux=dict(label="Gas-side heat flux, no film", unit="MW/m2", doc="docs/models/heat-gas-side.md", source="Aerojet LOX and GOX/ethanol calorimeter, NASA CR-171714",
                  inputs="measured chamber pressure, O/F, flow and c*. Wall at 1000 R, assumed by the source"),
    zoned_flux=dict(label="Throat heat flux, zoned over uniform", unit="", doc="docs/models/injector-wall-mixture.md", source="NASA TP-2862, LOX/RP-1", inputs="O/F, zone areas and c* efficiency of the report"),
    film_flux=dict(label="Heat flux with film over without", unit="", doc="docs/models/heat-film.md", source="Aerojet LOX/ethanol calorimeter, NASA CR-171714", inputs="film flow and O/F. The bar is the span of the published constants, the point its middle",
                   verdict=("Fails", "It failed its test against measured heat flux")),
    film_cstar=dict(label="c* efficiency lost to the film", unit="points", doc="docs/models/heat-film.md", source="Aerojet LOX/ethanol, NASA CR-171714", inputs="film flow and O/F. The prediction is the bound without any mixing"),
    separation=dict(label="Separation pressure over ambient", unit="", doc="docs/models/nozzle-separation.md", source="Schmucker's list of hot fires, NASA TM X-64890", inputs="chamber over ambient pressure. The criterion was drawn through an earlier list with some of these engines"),
    wall_pressure=dict(label="Wall pressure far down the nozzle", unit="kPa", doc="docs/models/nozzle-separation.md", source="NASA TP-1999-208522, GH2/LOX, area ratio 100 to 1000", inputs="measured chamber pressure and O/F",
                       verdict=("42 to 71 % low", "42 to 71 % too low")),
    side_load=dict(label="Side load", unit="N", doc="docs/models/nozzle-separation.md", source="Stark 2010, LOX/GH2 CALO nozzle", inputs="contour rebuilt from the printed angles. The published screen at the pressure ratio of each reading, and its largest value over a start",
                   verdict=("Fails", "The published screen, Eq. (4), failed this comparison")),
    thrust_coefficient=dict(label="Delivered thrust coefficient", unit="", doc="docs/verification/performance-checks.md", source="Aerojet LOX/ethanol, NASA CR-171714", inputs="chamber pressure and O/F of each window. The exit diameter is read from a drawing"),
    throat_clean=dict(label="Throat heat flux, clean wall", unit="MW/m2", doc="docs/verification/copper-chamber-tests.md", source="NASA TP-2862 calorimeter, LOX/RP-1", inputs="O/F, mean chamber pressure. Wall at 555 K, assumed. The real wall was sooted"),
    throat_soot=dict(label="Throat heat flux, published soot layer", unit="MW/m2", doc="docs/verification/copper-chamber-tests.md", source="NASA TP-2862 calorimeter, LOX/RP-1", inputs="as the clean wall, with the soot layer inferred on the chamber of NASA TM-88805",
                     verdict=("Fails", "fails the limit written beforehand")),
    acoustic=dict(label="Chamber frequency", unit="Hz", doc="docs/models/stability.md", source="Pal 2004, Hulka and Jones 2010, Bristol E4", inputs="chamber size, pressure and O/F"),
    cda=dict(label="Injector CdA, swirl element", unit="mm2", doc="docs/models/injector-swirl.md", source="Bristol E4, LOX/IPA", inputs="drawing dimensions, measured pressure drop. The passage length is assumed"),
    eta_cstar=dict(label="c* efficiency", unit="", doc="docs/models/injector-cstar-model.md", source="Bristol E4, LOX/IPA", inputs="measured flows and pressures", verdict=("Fails", "It failed on the one engine it could be")),
    coolant_rise=dict(label="Coolant temperature rise", unit="K", doc="docs/models/regen-cooling.md", source="Bristol E4, LOX/IPA", inputs="measured flows. The bar reaches to the gas temperature without the c* correction",
                      verdict=("Cannot validate the march", "it does not validate the march")),
)

# what a row of `before` rests on: (file, words that must stand in it)
EVIDENCE = dict(
    gas_flux=("tools/validate_bartz_aerojet.py", "fixed before any comparison was run"), zoned_flux=("tools/validate_wall_mixture.py", "Settings fixed before the first run"),
    film_flux=("tools/validate_film_cr171714.py", "written before the first film comparison was run"), film_post=("docs/models/heat-film.md", "This set was added after the first result had been seen"),
    separation=("tools/validate_nozzle_separation.py", "written before any residual was computed"), selection=("tools/validate_nozzle_separation.py", "lowest AAD of full-test p_i/p_a on SELECTION"),
    wall_pressure=("tools/validate_nozzle_wallpressure.py", "PRE-REGISTRATION (before running)"),
    thrust_coefficient=("tools/validate_delivered_cf_ethanol.py", "Written before the comparison was run"), throat=("docs/verification/copper-chamber-tests.md", "Plan, written before the comparison"))

# comparisons that are not in the list, and why
LEFT_OUT = (
    ("JPL TR 32-415, nozzle heat transfer", "heated air, nothing burns"),
    ("Kenny, Ahn and Lee, Yoon and Ahn, swirl injectors", "cold flow"),
    ("Lawrence, Stark cold nozzle, separation", "cold flow"),
    ("LaBotz test 084, throat heat flux", "the report gives neither the wall temperature nor the throat radius, so there is no single prediction"),
    ("Masters, c* efficiency with a zoned injector", "the report gives one value for all O/F ratios"),
    ("Bristol R2S-25 fires", "only the channel map is in the repository, no reduced fire"),
    ("R2S fires of other teams", "their data are not public"),
)


def _row(group, engine, fire, detail, predicted, measured, before, basis, *, scored=True, why="", lo=None, hi=None):
    p, m = float(predicted), float(measured)
    return dict(group=group, engine=engine, fire=str(fire), detail=detail, predicted=p, measured=m, lo=None if lo is None else float(lo), hi=None if hi is None else float(hi),
                ratio=p / m if m > 0 and p > 0 else None, before=before, basis=basis, scored=bool(scored), why=why)


def points(root=ROOT):
    """Every row, in the order of GROUPS."""
    root, out = Path(root), []
    rd = lambda f: read_csv(root / V / f)                                                                                          # noqa: E731
    for r in rd("bartz_aerojet_ethanol_residuals.csv").itertuples():
        nozzle = r.region == "nozzle"
        out.append(_row("gas_flux", r.dataset, f"test {r.run}", f"circuit {r.station}", r.q_pred_MW_m2, r.q_meas_MW_m2, "yes", "gas_flux", scored=nozzle, why="" if nozzle else "barrel circuit, listed and not scored"))
    for r in rd("wall_mixture_tp2862.csv").itertuples():
        out.append(_row("zoned_flux", "NASA triplet", f"injector {r.injector}, {r.Pc_MPa:g} MPa", f"O/F {r.OF:g}", r.ratio_pred, r.ratio_meas, "yes", "zoned_flux"))
    f = rd("film_cr171714_residuals.csv")
    f = f[~f.variant.str.startswith("react")]
    for (ds, test, st), g in f.groupby(["dataset", "test", "station"], sort=False):
        late = "post-hoc" in ds
        lo, hi = g.ratio_pred.min(), g.ratio_pred.max()
        ok = bool(g.scored.astype(str).eq("True").all())
        out.append(_row("film_flux", "LOX/ethanol " + ("EDM OFO" if late else "PAT platelet"), f"test {test}", f"circuit {st}, film {g.film_pct.iloc[0]:g} %", (lo + hi) / 2, g.ratio_meas.iloc[0], "no" if late else "yes",
                        "film_post" if late else "film_flux", lo=lo, hi=hi, scored=ok, why="" if ok else "flux without film too low to divide by"))
    for r in rd("film_performance_checks.csv").itertuples():
        if r.case.startswith("CR171714"):
            out.append(_row("film_cstar", "LOX/ethanol PAT platelet", r.case.split(" ", 1)[1], "", 100 - r.pred_eta_cstar_pct, -r.d_etaCstar_meas_pct, "yes", "film_flux", scored=False, why="a bound, listed and not scored"))
    s = rd("nozzle_separation_hotfire_residuals.csv")
    for r in s[(s.criterion == "schmucker") & (s["mode"] == "full")].itertuples():
        chose = r.stratum == "selection"
        out.append(_row("separation", r.engine, f"table {r.table}", f"pc/pa {r.pc_over_pa:.4g}", r.pi_pa_pred, r.pi_pa_meas, "no" if chose else "yes", "selection" if chose else "separation", scored=not chose,
                        why="used to choose the criterion" if chose else ""))
    for r in rd("nozzle_wallpressure_residuals.csv").itertuples():
        out.append(_row("wall_pressure", "NASA GH2/LOX", f"reading {r.reading}", f"area ratio {r.eps:g}", r.Ps_meas_kPa * (1 + r.gamma_eq), r.Ps_meas_kPa, "yes", "wall_pressure"))
    for r in rd("nozzle_sideload_stark_check.csv").itertuples():
        if "hot" in r.case:
            out.append(_row("side_load", "CALO config C", "hot", "largest over a start", r.peak_force_N, r.meas_peak_N, "unknown", "", scored=False, why="contour and ambient pressure assumed"))
    for r in rd("nozzle_sideload_readings.csv").itertuples():
        if "hot" in r.case:
            out.append(_row("side_load", "CALO config C", "hot", f"at pc/pa {r.pc_over_pa:g}", r.screen_N, r.measured_N, "unknown", ""))
    for r in rd("delivered_cf_cr171714.csv").itertuples():
        out.append(_row("thrust_coefficient", "LOX/ethanol PAT platelet", f"test {r.test}", f"{r.window_s} s, film {r.film_pct:g} %", r.cf_delivered, r.cf_meas, "yes", "thrust_coefficient"))
    for k, col in (("throat_clean", "clean"), ("throat_soot", "sooted")):
        for r in rd("copper_calorimeter_residuals.csv").itertuples():
            out.append(_row(k, "NASA calorimeter", "injector 1", f"O/F {r.of:g}", getattr(r, col) / 1e6, r.measured / 1e6, "yes", "throat", scored=r.scored == 1, why="" if r.scored == 1 else "the chamber burned through after one second"))
    for r in rd("stability_acoustic_modes.csv").itertuples():
        if r.case.startswith(("Pal", "Hulka")) and r.f_meas == r.f_meas:
            out.append(_row("acoustic", r.case.split(" (")[0], "", f"mode {r.mode}", r.f_pred, r.f_meas, "unknown", ""))
        elif r.mode == "1L" and "ideal L=180" in r.case:
            out.append(_row("acoustic", "Bristol E4", r.case[3:9], "mode 1L", r.f_pred, r.f_meas, "unknown", "", scored=False, why="which mode the measured line belongs to is not known"))
    yes = lambda r: str(r.scored) == "True"                                                                                       # noqa: E731
    for r in rd("injector_swirl_e4_cda.csv").itertuples():
        out.append(_row("cda", "Bristol E4", r.fire, r.circuit, r.CdA_friction, r.CdA_meas_mm2, "unknown", "", scored=yes(r), why="" if yes(r) else str(r.flag)))
    for r in rd("injector_cstar_e4.csv").itertuples():
        out.append(_row("eta_cstar", "Bristol E4", r.fire, "", r.eta_pred, r.eta_meas, "unknown", "", scored=yes(r), why="" if yes(r) else str(r.flag)))
    e = rd("e4_regen_case.csv")
    for fire, g in e.groupby("fire", sort=False):
        g = g.set_index("t0_mode")
        a, b = g.loc["eta2", "dT_A2_pred_K"], g.loc["ideal", "dT_A2_pred_K"]
        out.append(_row("coolant_rise", "Bristol E4", fire, f"inlet to A2, measured {g.dT_A2_end_of_burn_K.iloc[0]:g} K at the end and still rising", a, g.dT_A2_fit_asymptote_K.iloc[0], "unknown", "", lo=a, hi=b, scored=False,
                        why="a fuel-rich wall, silica on the wall and an unsure probe depth are not in the model"))
    return out


def outcomes(root=ROOT):
    """Fires whose answer is yes or no: [{what, engine, fire, predicted, observed, agrees}]."""
    root, out = Path(root), []
    for r in read_csv(root / V / "nozzle_separation_atmospheric_fullflow_check.csv").itertuples():
        out.append(dict(what="Nozzle runs full at sea level", engine="NASA GH2/LOX", fire=f"reading {r.reading}", predicted=str(r.schmucker), observed="full"))
    for r in read_csv(root / V / "stability_chug_screen.csv").itertuples():
        if r.case.startswith("E4 Fire"):
            out.append(dict(what="Chugging does not grow", engine="Bristol E4", fire=r.case[3:], predicted="steady" if str(r.unconditionally_stable) == "True" else "not known", observed="steady"))
    for o in out:
        o["agrees"] = o["predicted"] == o["observed"]
    return out


def _ratios(rows):
    return np.array([r["ratio"] for r in rows if r["ratio"] is not None])


def groups(rows):
    """Per group: how many rows, how many were fixed before, and the spread of predicted over measured of the scored rows (of all rows when none is scored)."""
    out = []
    for k, g in GROUPS.items():
        mine = [r for r in rows if r["group"] == k]
        if not mine:
            continue
        scored = [r for r in mine if r["scored"]]
        x = _ratios(scored or mine)
        d = dict(key=k, label=g["label"], unit=g["unit"], source=g["source"], inputs=g["inputs"], doc=g["doc"], verdict=g.get("verdict", ("",))[0], n=len(mine), scored=len(scored), no_ratio=sum(r["ratio"] is None for r in mine),
                 before={b: sum(r["before"] == b for r in mine) for b in BEFORE})
        if len(x) and len(x) >= 0.75 * len(scored or mine):                              # a middle value of the few rows that divide would hide the rest
            d.update(median=float(np.median(x)), p10=float(np.percentile(x, 10)), p90=float(np.percentile(x, 90)), least=float(x.min()), most=float(x.max()), within=float(np.mean(np.abs(x - 1) <= WITHIN)))
        out.append(d)
    return out


# --- a second route -------------------------------------------------------------------------------------------------------------

def _mach(area, g):
    """Supersonic Mach number at an area ratio, by halving the interval."""
    f = lambda M: (2 / (g + 1) * (1 + (g - 1) / 2 * M * M)) ** ((g + 1) / (2 * (g - 1))) / M - area                                 # noqa: E731
    a, b = 1.0, 50.0
    for _ in range(100):
        c = (a + b) / 2
        a, b = (c, b) if f(c) < 0 else (a, c)
    return a


def checks(root=ROOT):
    """One value of each group from the source's printed number and a formula written out here: [{quantity, sim, hand, unit, ratio, method}]."""
    root, out = Path(root), []
    rows = points(root)

    def add(name, sim, hand, unit, method):
        out.append(dict(quantity=name, sim=float(sim), hand=float(hand), unit=unit, ratio=float(hand / sim), method=method))

    pick = lambda g, **k: next(r for r in rows if r["group"] == g and all(r[a] == b for a, b in k.items()))                        # noqa: E731
    btu = 1055.056 / 0.0254 ** 2 / 1e6                                                                                             # Btu/(in2 s) in MW/m2
    raw = read_csv(root / "data/extracted/hotgas/19840003250_tableXIV_ethanol_OFO_flux.csv")
    t = raw[(raw.test == 156) & (raw.FFC_pct_fuel == 0)].iloc[0]                                                                      # the row after the film was shut off
    r = pick("gas_flux", fire="test 156", detail="circuit D-1")
    b = read_csv(root / V / "bartz_aerojet_ethanol_residuals.csv")
    b = b[(b.run == 156) & (b.station == "D-1")].iloc[0]
    add("Measured throat flux, test 156", r["measured"], t.q_D1_Btu_in2_s * btu, "MW/m2", "the report's Btu/(in2 s) times 1055.056/0.0254^2")
    add("Predicted throat flux, test 156", r["predicted"], b.h_W_m2K * (b.T0_K - 1000 / 1.8) / 1e6, "MW/m2", "coefficient times the gas temperature less 1000 R")
    w = read_csv(root / V / "nozzle_wallpressure_residuals.csv").iloc[0]
    M, g = _mach(w.eps, w.gamma_eq_value), w.gamma_eq_value
    r = pick("wall_pressure", fire=f"reading {w.reading:.0f}", detail=f"area ratio {w.eps:g}")
    add("Wall pressure, reading 569", r["predicted"], w.Pce_MPa * 1e3 * (1 + (g - 1) / 2 * M * M) ** (-g / (g - 1)), "kPa", "isentropic expansion to the area ratio, by halving the interval")
    s = read_csv(root / V / "nozzle_separation_hotfire_residuals.csv")
    s = s[(s.criterion == "schmucker") & (s["mode"] == "full")].iloc[0]
    a, c, g = 1.6, 10.0, s.gamma
    for _ in range(100):
        M = (a + c) / 2
        a, c = (M, c) if s.pc_over_pa * (1 + (g - 1) / 2 * M * M) ** (-g / (g - 1)) > (1.88 * M - 1) ** -0.64 else (a, M)
    add("Separation pressure, first row of table A-1", pick("separation")["predicted"], (1.88 * M - 1) ** -0.64, "", "where the isentropic wall pressure meets (1.88 M - 1)^-0.64")
    q = read_csv(root / V / "stability_acoustic_modes.csv").iloc[0]
    add("Pal, first lengthwise mode", pick("acoustic")["predicted"], q.a_ms / (2 * 11.75 * 0.0254), "Hz", "speed of sound over twice 11.75 in")
    c4 = read_csv(root / V / "injector_cstar_e4.csv").set_index("fire").loc["Fire 4"]
    add("c* efficiency, E4 fire 4", pick("eta_cstar", fire="Fire 4")["measured"], c4.cstar_meas / c4.cstar_ideal_bsep, "", "measured c* over the ideal one")
    d4 = read_csv(root / V / "injector_swirl_e4_cda.csv").set_index(["fire", "circuit"])
    of = [d4.loc[("Fire 4", k)] for k in ("LOX", "IPA")]
    flow = [x.CdA_meas_mm2 * math.sqrt(x.rho * x.dP_bar) for x in of]
    x = read_csv(root / "data/extracted/hotgas/19840003250_tableXV_XVIII_ethanol_PAT_performance.csv")
    x = x[(x.test == 163) & (x.FFC_pct == 0) & x.cstar_XVIII.notna() & x.Isp_vac_XVIII.notna()].iloc[0]
    add("Measured thrust coefficient, test 163 without film", pick("thrust_coefficient", fire="test 163", detail=f"{x.window_s} s, film 0 %")["measured"], x.Isp_vac_XVIII * 32.174 / x.cstar_XVIII, "", "the report's vacuum impulse times 32.174 over its c*")
    G, D = 8.394 / (math.pi * 0.03295 ** 2), 0.0659                                                                                   # flow over the throat area
    h = 0.026 / D ** 0.2 * 1.127e-4 ** 0.2 * 1994.5 / 0.6547 ** 0.6 * G ** 0.8 * 2 ** 0.1 * 1.433
    add("Throat flux with a clean wall, O/F 2.8", pick("throat_clean", detail="O/F 2.795")["predicted"], h * (3592.5 - 555) / 1e6, "MW/m2", "Bartz 1957 with the gas properties of CEA typed in")
    add("O/F from the two CdA, E4 fire 4", c4.of, flow[0] / flow[1], "", "both flows from CdA (2 rho dP)^1/2, against the flowmeters")
    return out


# --- output ---------------------------------------------------------------------------------------------------------------------

COLUMNS = ("group", "engine", "fire", "detail", "predicted", "measured", "unit", "ratio", "low", "high", "before_the_comparison", "says_so", "scored", "why_not_scored", "page")


def to_csv(rows) -> str:
    from bsep_sim.textio import csv_cell
    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(COLUMNS)
    for r in rows:
        g = GROUPS[r["group"]]
        w.writerow([csv_cell(x) for x in (g["label"], r["engine"], r["fire"], r["detail"], r["predicted"], r["measured"], g["unit"], r["ratio"], r["lo"], r["hi"], BEFORE[r["before"]], EVIDENCE[r["basis"]][0] if r["basis"] else "",
                                          "yes" if r["scored"] else "no", r["why"], g["doc"])])
    return f.getvalue()


def result(root=ROOT):
    """All of it for the app: rows, groups, outcomes, checks, what is left out."""
    rows = points(root)
    return dict(rows=rows, groups=groups(rows), outcomes=outcomes(root), checks=checks(root), left_out=[dict(what=a, why=b) for a, b in LEFT_OUT], before=BEFORE,
                evidence={k: dict(file=f, words=w) for k, (f, w) in EVIDENCE.items()}, within=WITHIN)


SPAN = (0.1, 10.0)


def off_scale(r):
    """The ratio as it is drawn: a row beyond the scale, or with a measured value at zero or below, stands at the edge."""
    if r["ratio"] is None:
        return SPAN[1] if r["predicted"] > r["measured"] else SPAN[0]
    return min(SPAN[1], max(SPAN[0], r["ratio"]))


def draw(rows, path):
    """Predicted over measured of every row, one line per group, to an image file."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    ks = [k for k in GROUPS if any(r["group"] == k for r in rows)]
    fig = Figure(figsize=(9, 1.4 + 0.5 * len(ks)), dpi=150)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot()
    color = dict(yes="#1f5fa8", no="#b8860b", unknown="#7a7a7a")
    for i, k in enumerate(ks):
        mine = [r for r in rows if r["group"] == k]
        for j, r in enumerate(mine):
            y = i + 0.5 * ((j * 0.618) % 1 - 0.5)
            x = off_scale(r)
            ax.plot(x, y, "o" if SPAN[0] < x < SPAN[1] else "<" if x == SPAN[0] else ">", ms=4, mec=color[r["before"]], mfc=color[r["before"]] if r["scored"] else "none", mew=1)
    for b, c in color.items():
        ax.plot([], [], "o", ms=4, color=c, label=BEFORE[b])
    ax.plot([], [], "o", ms=4, mec="k", mfc="none", label="Not scored")
    ax.axvline(1, color="k", lw=0.8)
    ax.set_xscale("log")
    ax.set_xlim(SPAN[0] / 1.1, SPAN[1] * 1.1)
    ax.set_xticks([0.2, 0.5, 1, 2, 5, 10], ["0.2", "0.5", "1", "2", "5", "10"])
    ax.set_yticks(range(len(ks)), [GROUPS[k]["label"] for k in ks])
    ax.invert_yaxis()
    ax.minorticks_off()
    ax.set_xlabel("Predicted over measured. An arrow at the edge: off the scale, or measured at zero or below")
    fig.legend(loc="lower center", ncol=4, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path)


def add_cli(sub):
    p = sub.add_parser("fires", help="prediction against every fire that is held, the misses included")
    p.add_argument("--group", choices=list(GROUPS), default=None, help="list the rows of one quantity")
    p.add_argument("--csv", default=None, metavar="PATH", help="write every row")
    p.add_argument("--png", default=None, metavar="PATH", help="draw predicted over measured for every row")


def cli_main(a) -> int:
    from bsep_sim.cli import _table
    d = result()
    if a.group:
        g, mine = GROUPS[a.group], [r for r in d["rows"] if r["group"] == a.group]
        print(f"{g['label']}{', ' + g['unit'] if g['unit'] else ''}. {g['source']}\n")
        _table([dict(engine=r["engine"], fire=r["fire"], detail=r["detail"], predicted=r["predicted"], measured=r["measured"], ratio=r["ratio"] if r["ratio"] else "none", before=r["before"], scored="yes" if r["scored"] else f"no: {r['why']}") for r in mine])
    else:
        _table([dict(quantity=g["label"], rows=g["n"], scored=g["scored"], before=f"{g['before']['yes']}/{g['before']['no']}/{g['before']['unknown']}", median=g.get("median", "-"), p10=g.get("p10", "-"), p90=g.get("p90", "-"),
                     within_20=f"{100 * g['within']:.0f} %" if "within" in g else "-", page_says=g["verdict"]) for g in d["groups"]])
        print("\nbefore: settings fixed before the comparison / chosen after seeing data / not recorded. Ratios are predicted over measured, of the scored rows or of all when none is scored\n")
        _table([dict(outcome=w, fires=len(o), agree=sum(x["agrees"] for x in o)) for w in dict.fromkeys(x["what"] for x in d["outcomes"]) for o in [[x for x in d["outcomes"] if x["what"] == w]]])
        print("\nchecks:")
        _table(d["checks"], ["quantity", "sim", "hand", "unit", "ratio", "method"])
        print("\nnot in the list:")
        _table(d["left_out"])
    rows = [r for r in d["rows"] if a.group in (None, r["group"])]
    if a.csv:
        Path(a.csv).write_text(to_csv(rows), encoding="utf-8")
        print(f"\nwritten to {a.csv}")
    if a.png:
        draw(rows, a.png)
        print(f"\ndrawn in {a.png}")
    return 0
