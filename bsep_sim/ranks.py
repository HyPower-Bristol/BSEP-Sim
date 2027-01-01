# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Validation rank (1 not built to 5 validated) of every result the app and the report show.

The ranks are those of docs/status/features.csv. TOPIC gives the feature behind each wiki topic (web/js/wikimap.js): a table row, a card and
a chart in the app name their topic, so they get its rank. KEY gives the topic of each result key of the engine. INPUT marks values that are
entered or taken from a cited source, which have no rank. BELOW holds the results that the measurements behind their feature do not reach,
with the rank and the evidence they have of their own. A result that was not checked shows a dash. tests/test_ranks.py fails for a topic or a result key that is missing here."""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

_HERE = Path(__file__).resolve().parent
CSV = next((p for p in (_HERE.parent / "docs" / "status" / "features.csv", _HERE / "features.csv") if p.is_file()), _HERE / "features.csv")      # a clone, then the installed package
NAMES = {5: "Validated", 4: "Verified", 3: "Works, unchecked", 2: "Partial", 1: "Not built"}
INPUT = "input"

_BY_FEATURE = {
    "L01": "perf perf-valid", "L09": "prop-compare", "L17": "sens sens-table", "E20": "sens-tornado", "E04": "contour", "E06": "moc", "L13": "handcalc hand-performance hand-geometry hand-nozzle hand-stability hand-gas hand-cooling hand-structures hand-feed hand-injector hand-transient",
    "L02": "sweep", "E07": "delivered bl-loss kinetics", "E08": "separation", "E10": "throttle", "E14": "feed", "E17": "mass-volumes",
    "H01": "heat-flux wall-temp fig-stacked fig-wall-budget fig-heat-split fig-jacket-flow fig-gas-side fig-anim-section fig-anim-flow",
    "H02": "coolant-props prop-coolants fig-coolant-props", "H03": "cooling-layout fig-cool-sweep", "H04": "film", "H05": "radiation silica",
    "H06": "heat-load heat-valid fig-heat-cases", "H07": "channels", "H09": "fault", "H10": "transient fig-anim-startup", "H11": "profile-table engine-sequence",
    "H12": "boiling fig-coolant-margin", "H13": "ipa-decomp screens", "H15": "thermocouple tc-placement tc-model tc-lag", "H14": "tc-inverse", "H16": "mass-trapped mass-purge mass-fill",
    "H18": "tbc", "H19": "axial", "I01": "injector injector-friction injector-valid", "I02": "injector-count", "I05": "cold-flow", "I06": "cold-flow-reduction", "I07": "stability", "I08": "acoustics",
    "I09": "injector-types", "I10": "orifice-tool orifice n2o-eq n2o-feed", "I13": "injector-jets injector-coax", "K03": "injector-layout",
    "C14": "make-body", "C15": "make-mounting", "C16": "make-isogrid", "C17": "make-engraving", "C18": "make-fittings", "C19": "make-outlet", "C21": "print-check", "W39": "make-media", "W41": "make-build-up",
    "C20": "mount-strength", "H25": "split-compare", "X26": "mesh-check",
    "S01": "stress fig-stress-allow fig-bree fig-thick-window", "S03": "life fig-fatigue", "S04": "three-fires", "S10": "st-proof-burst", "S11": "st-buckling", "S12": "st-creep",
    "S13": "st-joints", "S14": "injector-plate", "S15": "st-trapped", "S16": "st-printed", "S17": "st-flaw", "S18": "st-pstrain", "E23": "st-throat-growth", "C01": "geo-export", "C03": "picogk", "C04": "cad-parts", "C05": "fig-printability print-limits",
    "C11": "stl-geometry", "C12": "stl-check", "C06": "contour-import contour-file", "C07": "as-built-file frozen-copy", "T01": "balance", "T04": "envelope", "T05": "test-plan", "T06": "after-fire fig-anim-playback", "T12": "nozzle-swap nozzle-ext nozzle-ext-structure fig-anim-separation",
    "T16": "prefire-sheet", "T18": "live-test", "T19": "sensors", "T07": "feed-burn", "T08": "feed-gas", "F08": "feed-line feed-venturi", "T15": "feed-start feed-hardstart",
    "E05": "bell-angles", "E09": "side-load", "E12": "size-limits", "D07": "exhaust-loads", "H17": "wall-section fig-xs-strip", "H08": "manifold-shape manifold-spread",
    "F02": "flight-history", "F03": "flight-spread", "F05": "flight-tanks", "F06": "flight-stages vehicle-import", "F07": "flight-apogee", "T14": "stand-library", "T03": "stand-readings", "T17": "stand-water",
    "T20": "sequence sequence-chill sequence-purge", "V10": "stand-hazard",
    "R08": "calibration calibration-inbox feed-calibration feed-calibration-test", "V01": "report", "V02": "report-pdf", "V03": "datasheet", "V04": "registry", "V08": "status", "V05": "design-diff", "V09": "test-safety safety-case", "F01": "flight",
    "O01": "optimise study-board", "O04": "study-pareto", "O02": "study-couple", "O03": "study-solve", "O11": "study-materials", "O07": "robust-ranges", "O08": "study-closest", "O12": "global-sensitivity", "O13": "uncertainty", "O14": "surrogate", "X06": "study-versions", "M01": "chip-states",
    "W13": "view-map2", "W20": "view-circuit", "W22": "view-wall-map", "W23": "view-heat-balance",
    "M03": "preset-resize", "M06": "preset-reuse", "D03": "cfd-runs", "D10": "cfd-videos", "D04": "cfd-gas cht fig-import-overlay", "V06": "fig-anim-export",
}
_INPUTS = ("rough-inputs wall-limit allowables liner liner-registry liner-borrowed liner-limit liner-extrap liner-oxygen stated-ranges stated-errors study-limits prop-cards prop-blend n2o-hazard stand-limits limit-defs "
           "rough-orient-sources material-library material-compare worked-examples "
           "sym-pc sym-pe sym-pinj sym-psat sym-of sym-mdot sym-cstar sym-isp sym-eps sym-tc sym-tr sym-gamma sym-dp sym-throat sym-lstar sym-gain sym-pdown sym-rho")          # definitions of symbols
# models with no row of their own in features.csv: the rank their wiki page states (UNVALIDATED models that run are rank 3)
_BY_RANK = {2: "cstar-model cstar-model-valid cstar-model-result injector-cstar",      # registry status FAILED: it does no better than a fixed value
            3: "high-frequency injector-wall rough rough-smooth gas-integral gas-integral-valid gas-integral-result gas-wall gas-wall-model gas-wall-valid gas-wall-validation gas-wall-hand gas-wall-limits "
               "cht-sector cht-sector-valid cht-sector-hand cht-sector-limits cht-jacket cht-curvature coupled-cht coupled-cht-result rough-orient rough-orient-angles rough-orient-result feed-trapped discharge "
               "curvature supercritical soak-back uncooled injector-face gas-products finite-area freeze-point sizing-rules head-end gas-layer "
               "plume-cfd coolant-range bl-displacement flow-lines igniter igniter-spark igniter-engine igniter-delay igniter-start "
               "bell-length test-data test-data-window test-data-results test-data-overlay as-built-import ring-optimise inverse-heat-flux inverse-resolution fire-filter camera-clip supply-losses fires "
               "material-whatif injector-boiling sector-3d flow-boiling st-checklist fuel-pressure"}

TOPIC = {t: f for f, ts in _BY_FEATURE.items() for t in ts.split()} | {t: r for r, ts in _BY_RANK.items() for t in ts.split()} | {t: INPUT for t in _INPUTS.split()}

# result -> (rank, evidence, why it is below its feature)
_COOLING = (4, "handcalc:docs/verification/hand-calcs.md#Cooling", "Agrees with a hand calculation. The measurements behind this feature are of heat flux, and no fired engine has given a wall temperature to compare with")
_GAS_SIDE = (4, "handcalc:docs/verification/hand-calcs.md#Hot gas side", "Agrees with a hand calculation. The measurements behind this feature are of heat flux, and this figure shows more than that")
BELOW = {
    **dict.fromkeys("wall-temp fig-stacked fig-wall-budget fig-jacket-flow fig-anim-section fig-anim-flow".split(), _COOLING),
    **dict.fromkeys("fig-gas-side fig-heat-split".split(), _GAS_SIDE),
    "injector-friction": (4, "test:tests/test_injector_swirl.py::test_kenny_bazarov_prediction_reproduced", "Agrees with one published calculation. The measurements behind this feature are of flow and cone angle, and no film thickness was compared"),
}

# result key (or its start, ending in *) of analysis.summary, tier 1 perf, the transient summary and the stress screen -> topic. The first match counts.
KEY = [(k, t) for t, ks in {
    "delivered": "isp_sl_delivered isp_sl_div isp_sl_nozzle isp_sl_kin cf_sl_delivered cf_sl_div lambda_div eta_div d_isp_* d_cf_* bl_* eta_kin* losses_pending thrust_sl_delivered",
    "moc": "moc_*",
    "separation": "pe_over_psep psep_over_pa nozzle_separated separated",
    "discharge": "cd_inviscid cd_throat",
    "n2o-feed": "n2o_*",
    "bell-angles": "bell_theta_*",
    "bl-displacement": "eps_effective",
    "coolant-range": "coolant_Re_* coolant_not_checked_* coolant_stations",
    "feed-trapped": "soak_*",
    "gas-wall": "wall_flow_*",
    "contour": "r_t_mm r_c_mm r_e_mm d_t_mm length_mm l_star_m eps",
    "perf": "chamber_mach p_inj_over_p_nozzle p_nozzle_stagnation isp_sl isp_vac* cstar cstar_ideal cf_amb cf_vac tc tc_ideal mw gamma mdot mdot_fuel mdot_ox pc of pe pe_over_pamb thrust thrust_sl",
    "limit-defs": "eta_cstar",
    "flow-boiling": "boil_*",
    "wall-section": "wall_judged_* wall2d_*",
    "boiling": "chf_* superheat_* bulk_boiling_*",
    "film": "film_* of_core",
    "radiation": "q_rad_*",
    "gas-integral": "integral_* gas_int_*",
    "rough": "gas_rough_*",
    "tbc": "tbc_*",
    "axial": "axial_*",
    "ipa-decomp": "ipa_decomp_*",
    "fault": "fault_*",
    "cooling-layout": "manifold_*",
    "heat-flux": "q_max",
    "wall-temp": "T_wg_max T_wc_max T0_gas Q_jacket u_max x_T_wg_max c?_*",
    "feed": "fuel_p_* ox_p_* fuel_jacket_dp_add_* ox_jacket_dp_add_* water_jacket_dp_add_*",
    "life": "min_life x_min_life",
    "st-trapped": "surv_trapped_* post_cutoff_*",
    "st-throat-growth": "surv_throat_growth_* surv_pc_change_* surv_thrust_change_*",
    "st-creep": "surv_creep_*",
    "st-buckling": "surv_MS_*",
    "st-proof-burst": "surv_*",
    "stress": "min_sf_* x_min_sf_* max_melan_* max_shakedown_* structures_*",
    "transient": "t_* Twg_* Tout_* closeout_mismatch_*",
}.items() for k in ks.split()]


NOT_SHOWN = "not shown"


@lru_cache(maxsize=1)
def features() -> dict:
    """{id: {rank, name, feature, evidence, notes}} from docs/status/features.csv, empty when the file is not beside the code."""
    if not CSV.is_file():
        return {}
    with open(CSV, encoding="utf-8", newline="") as f:
        return {r["id"]: dict(rank=int(r["rank"]), name=NAMES[int(r["rank"])], feature=r["feature"], evidence=r["evidence"], notes=r["notes"]) for r in csv.DictReader(f)}


def of_topic(topic):
    """Rank entry of a wiki topic: {rank, name, feature, ...}, {rank: "input"} for a held value, None when the topic is not known."""
    t = TOPIC.get(topic)
    if t is None:
        return None
    if t == INPUT:
        return dict(rank=INPUT, name="Input or held data")
    if isinstance(t, int):
        return dict(rank=t, name=NAMES[t])
    f = features().get(t)
    if f is None:
        return None
    if f["rank"] == 1:      # the row has not caught up with a result that is on the screen: it is at best partly checked
        return dict(f, id=t, rank=2, name=NAMES[2])
    if topic in BELOW:
        rank, evidence, why = BELOW[topic]
        return dict(f, id=t, rank=min(rank, f["rank"]), name=NAMES[min(rank, f["rank"])], evidence=evidence, notes=why)
    return dict(f, id=t)


def topic_of_key(key):
    from fnmatch import fnmatchcase
    return next((t for k, t in KEY if fnmatchcase(key, k)), None)


def of_key(key):
    t = topic_of_key(key)
    return None if t is None else of_topic(t)


def text(topic):
    """The words of the report column, for example "4 Verified". "not shown" when the table of the ranks is not in this installation."""
    r = of_topic(topic)
    if r is None and topic in TOPIC and not features():
        return NOT_SHOWN
    if r is None:
        raise KeyError(f"no validation rank for the topic {topic!r}: add it to bsep_sim/ranks.py")
    return "input" if r["rank"] == INPUT else f"{r['rank']} {r['name']}"


def unchecked(cells):
    """True for a table row that says it was not checked. No rank may stand beside it."""
    return any(c in ("NOT RUN", "NO DATA") or "NOT CHECKED" in str(c) for c in cells)


def table():
    return dict(names=NAMES, topics={t: of_topic(t) for t in TOPIC})
