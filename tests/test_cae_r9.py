# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE round 9: thermocouple marks in the 3-D view."""
from pathlib import Path

CAE = Path(__file__).resolve().parents[1] / "bsep_sim" / "web" / "cae"


def _js(n):
    return (CAE / "js" / n).read_text(encoding="utf-8")


def test_planned_thermocouples_are_drawn_in_the_3d_view():
    v, t = _js("view3d.js"), _js("r8_tc.js")
    assert "VP.drawTC" in v and "this.drawTC(PL, m)" in v and "C.tcMarks3" in v and "Thermocouples (" in v
    assert "C.tcMarks3 =" in t and "angleMode" in t and "depths: depthList()" in t


def test_lag_follows_the_drawn_profile_table():
    import time
    from bsep_sim.engine import io
    from bsep_sim.server import sim_extra
    root = Path(__file__).resolve().parents[1]

    class Ctx:
        def progress(self, *a):
            pass

    cfg = io.load(str(root / "configs/demo_3kN_40bar.yaml"))

    def lag(dur):
        cols = {"t": [0, 0.3, dur, dur + 0.1, dur + 1], "pc": [0, 1, 1, 0, 0], "fuel": [0, 1, 1, 0, 0], "ox": [0, 1, 1, 0, 0]}
        p = {"x_mm": 0.0, "depth_mm": [0.5], "tau_s": 0.05, "columns": cols, "n_stations": 12}
        return sim_extra.tc(cfg, p, Ctx())["response"]

    t0 = time.time()
    hi, lo = lag(4.0), lag(0.8)
    assert hi["profile"] == lo["profile"] == "table"
    assert hi["t"][-1] > lo["t"][-1] + 2.0 and hi["T_junction_peak_K"] <= hi["T_local_peak_K"] + 1e-6   # the run is the drawn table, not the design's own
    assert time.time() - t0 < 600


def test_absolute_pressure_axes_say_so():
    from bsep_sim.optimise import sweeps, sensitivity
    assert sweeps.AXES["pc"][1] == sweeps.COLS["pe_bar"][1] == sweeps.COLS["p_amb_bar"][1] == "bar(abs)"
    assert sensitivity.INPUTS["pc"].unit == "bar(abs)"
    for f, bad in (("results.js", "unit: kk === 'T' ? ku('T') : kk === 'P' ? ku('P') :"), ("stages2.js", "unit: 'bar', sync"), ("stages.js", "unit: 'bar', dec: 1")):
        assert bad not in _js(f), (f, bad)


def test_contour_band_count_is_a_setting_not_twelve_everywhere():
    web = Path(__file__).resolve().parent.parent / "bsep_sim" / "web" / "cae" / "js"
    v3 = (web / "view3d.js").read_text(encoding="utf-8")
    assert "uNB" in v3 and "*12.0" not in v3 and "(b+0.5)/12.0" not in v3
    for name in ("view.js", "stages2.js"):
        assert "/ (hi - lo || 1) * 12" not in (web / name).read_text(encoding="utf-8") and "* 12)))]" not in (web / name).read_text(encoding="utf-8")
    assert "setNB" in (web / "chrome.js").read_text(encoding="utf-8")
    assert "nb: 256" in (web / "ui.js").read_text(encoding="utf-8")


def test_limit_check_ignores_float_round_off():
    from bsep_sim.server import compute
    out = compute.evaluate_limits({"l_star": 1.1999999999999997}, {"l_star": dict(min=1.2, unit="m")})
    assert out[0]["ok"] is True
    assert compute.evaluate_limits({"l_star": 1.1999}, {"l_star": dict(min=1.2, unit="m")})[0]["ok"] is False


def test_rib_at_the_roof_tip_is_a_normal_check_against_the_08_mm_floor():
    from bsep_sim.engine import io
    from bsep_sim.server import compute
    cfg = io.load("configs/demo_3kN_40bar.yaml").model_copy(update=dict(limits=None, limits_profile="lpbf_in718"))
    pr = compute.tier1(cfg)["circuits"][0]["printability"]
    tip = [c for c in pr["checks"] if c["name"] == "rib_tip_min"][0]
    assert tip["ok"] is True and 0.0018 < tip["value"] < 0.0022 and tip["min"] == 0.8e-3
    assert "typical LPBF" in tip["source"]
    assert pr["within_limits"] is True


def test_printed_height_is_checked_against_an_inline_limit():
    from bsep_sim.engine import io
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.server import compute
    d = io.load("configs/demo_3kN_40bar.yaml").model_dump(mode="json")
    for limit, ok in ((0.3, True), (0.2, False)):
        d["limits"]["print_height"] = dict(max=limit, unit="m", label="Printed height", source="test limit")
        pr = compute.tier1(EngineConfig.model_validate(d))["circuits"][0]["printability"]
        h = [c for c in pr["checks"] if c["name"] == "print_height"][0]
        assert h["ok"] is ok and h["max"] == limit and abs(h["value"] * 1e3 - pr["print_height_mm"]) < 1e-9
    assert abs(pr["print_height_mm"] - 259.8) < 0.1
