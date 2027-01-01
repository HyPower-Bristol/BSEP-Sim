# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Wall heat flux near the injector from measured LOx/ethanol chambers (bsep_sim/heat/head_end.py, docs/models/heat-injector-face.md)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import head_end as he
from bsep_sim.validation import handcalc as H
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]


def test_ratios_are_those_of_the_held_data():
    d = pd.read_csv(ROOT / "data/validation/bartz_aerojet_ethanol_residuals.csv", comment="#")
    d["r"] = (d.q_meas_MW_m2 / d.q_pred_MW_m2).clip(lower=0.0)
    for name, set_ in (("triplet", "LOX/ethanol EDM OFO"), ("platelet", "LOX/ethanol PAT platelet"), ("gox", "GOX/ethanol")):
        for st, want in zip(("R", "A-3", "A-2", "A-1"), he.RATIO[name]):
            v = d[(d.dataset == set_) & (d.station == st)].r
            assert (v.min(), v.median(), v.max()) == pytest.approx(want, abs=0.0051), (name, st)
    assert set(d.dataset) == {"LOX/ethanol EDM OFO", "LOX/ethanol PAT platelet", "GOX/ethanol"} and len(he.RATIO) == 3          # no set of the file is left out
    top = d[d.station.isin(["R", "A-3", "A-2", "A-1"])].r.max()
    assert max(b[2] for v in he.RATIO.values() for b in v) == pytest.approx(top, abs=0.0051) == pytest.approx(1.32, abs=0.01)
    g = pd.read_csv(ROOT / "data/extracted/hotgas/19840003250_station_geometry.csv", comment="#").set_index("station")
    assert tuple(g.loc[["R", "A-3", "A-2", "A-1"], "axial_distance_printed"]) == he.STATIONS_IN and g.loc["R", "local_dia_in"] == he.CHAMBER_D_IN


def test_ratio_between_and_beyond_the_stations():
    assert he.ratio(0.0, "triplet")[1] == 0.93 and he.ratio(9.0, "platelet")[2] == 0.70
    assert he.ratio(3.0 / 3.4, "platelet")[1] == pytest.approx(0.23)


def _cfg(cool=None, base="demo_3kN_40bar", **over):
    d = io.load(design_path(base)).model_dump(mode="json")
    d.update(structures=None, transient=None, losses=None, injector=None, screens=dict(head_end=True))
    d["cooling"][0]["n_stations"] = 40
    d["cooling"][0].update(cool or {})
    for k, v in over.items():
        d[k] = dict(d.get(k) or {}, **v) if k == "gas_side" else v
    return EngineConfig.model_validate(d)


def _run(cool=None, **over):
    return analysis.analyze(_cfg(cool, **over))


@pytest.fixture(scope="module")
def demo():
    return _run()


PLAIN = dict(deposit=None, gas_side=dict(radiation=False))


def test_engine_run(demo):
    off, on = _run(screens=None), demo
    assert not any(k.startswith("head_") for k in off.summary)
    assert {k: v for k, v in on.summary.items() if not k.startswith("head_")} == pytest.approx(off.summary, nan_ok=True)          # nothing else moves
    s = on.summary
    assert s["head_platelet_q_low"] < s["head_platelet_q_mid"] < s["head_platelet_q_high"] < s["head_triplet_q_low"] < s["head_triplet_q_high"]
    d = on.head_end
    a = on.circuits[0]["legs"][0].arrays()
    o = np.argsort(a["x"])
    A = 2 * np.pi * on.contour.radius(a["x"][o])
    up = a["x"][o] <= s["head_x_end_mm"] * 1e-3 + 1e-9
    assert s["head_heat_share"] == pytest.approx(np.trapezoid((a["q"][o] * A)[up], a["x"][o][up]) / on.circuits[0]["Q"], rel=1e-6)
    assert d["x_over_d"][0] == 0.0 and s["head_x_over_d_start"] == 0.0 and s["head_x_over_d_end"] == pytest.approx(d["x_over_d"][-1])
    assert any(f.startswith("WALL NEAR INJECTOR") and "UNVALIDATED" in f for f in on.flags)
    row = [r for r in H.engine_checks(on) if r.quantity.startswith("Mean wall flux near the injector")]
    assert len(row) == 1 and row[0].status == "lines up", row[0].ratio


@pytest.mark.parametrize("over", [{}, PLAIN, dict(deposit=dict(thickness=100e-6)), dict(gas_side=dict(scale=0.5)), dict(coating=dict(thickness=100e-6, conductivity=0.9)),
                                  dict(gas_side=dict(roughness=dict(ks=25e-6))), dict(base="e4_like", film=dict(fraction=0.1, slot_height=0.3e-3, u_c=20.0))])
def test_a_ratio_of_one_gives_the_flux_of_the_march(over, monkeypatch):
    """The measured ratio changes the convection of the march and nothing else: silica, coating, radiation, film, roughness and scale stay."""
    monkeypatch.setattr(he, "RATIO", {k: ((1.0, 1.0, 1.0),) * 4 for k in he.RATIO})
    r = _run(**over)
    d, s = r.head_end, r.summary
    for k in he.RATIO:
        assert all(b == pytest.approx(d["q_march"], rel=1e-4) for b in d["bands"][k])
        assert s[f"head_{k}_Q_change_mid"] == pytest.approx(0.0, abs=1e-4)


def test_a_liquid_film_lasts_longer_under_less_convection():
    """The film length follows from the convection under it, so half the convection dries a film out later. The march's own film stays as it was."""
    from test_heat_film import gas_wrapper
    g = gas_wrapper(delta=1.0, extrapolate_fig_b1=True)
    L = g.model.liquid_length
    same, half = he.through_layers(g, lambda x: 1.0), he.through_layers(g, lambda x: 0.5)
    assert same.model.liquid_length == pytest.approx(L, rel=1e-9) and same.q(-0.1, 700.0)[0] == pytest.approx(g.q(-0.1, 700.0)[0], rel=1e-9)
    assert 1.8 * L < half.model.liquid_length < 2.5 * L and g.model.liquid_length == L


def test_the_change_of_heat_follows_the_ratio_and_not_the_layers():
    plain = _run(**PLAIN)
    d = plain.head_end
    i = int(np.argmin(np.abs(d["x_over_d"] - he.X_OVER_D[1])))
    assert d["bands"]["triplet"][2][i] == pytest.approx(he.ratio(d["x_over_d"][i], "triplet")[2] * d["q_march"][i], rel=1e-6)          # bare wall: ratio times the flux
    half = _run(deposit=None, gas_side=dict(radiation=False, scale=0.5))
    thick = _run(deposit=dict(thickness=100e-6))
    c0, c1, c2 = (r.summary["head_triplet_Q_change_mid"] for r in (plain, half, thick))
    assert 0 < c0 < 0.02 and c1 == pytest.approx(c0, abs=0.003) and 0 < c2 < c0            # 40 % and 25 % when a bare wall was set against the layers
    assert any("times the gas side of the march" in f and "x0.5" in f for f in half.flags)


def test_flux_through_silica_and_radiation_by_hand(demo):
    """Series resistance at one station: h f (T0 - Ts) = (Ts - Twg) k / d, with the radiation on top of the layer."""
    d = demo.head_end
    dep = demo.config.deposit
    i, T = 3, d["T_wg"][3]
    gas = demo.gas                                   # radiation on the layer on Bartz
    qr = gas.q_rad(d["x"][i])
    bare = gas.gas.gas
    f = he.ratio(d["x_over_d"][i], "platelet")[1]
    lo, hi = T, bare.t0
    for _ in range(80):
        ts = 0.5 * (lo + hi)
        lo, hi = (ts, hi) if f * bare.q(d["x"][i], ts)[0] > (ts - T) * dep.conductivity / dep.thickness else (lo, ts)
    assert d["bands"]["platelet"][1][i] == pytest.approx((lo - T) * dep.conductivity / dep.thickness + qr, rel=1e-5)


def test_the_stretch_is_named_when_the_jacket_starts_later():
    x0 = 0.5 * _run().contour.x_injector
    r = _run(cool=dict(x_from=x0))
    d, s = r.head_end, r.summary
    f = next(f for f in r.flags if f.startswith("WALL NEAR INJECTOR"))
    assert s["head_x_over_d_start"] == pytest.approx((x0 - r.contour.x_injector) / (2 * r.contour.r[0]), rel=1e-6) and s["head_x_over_d_start"] > 0.3
    assert f"{d['x_over_d'][0]:.2f} to {d['x_over_d'][-1]:.2f} chamber diameters" in f and "not covered" in f and "first" not in f


def test_the_highest_flux_at_one_place_is_named(demo):
    """Bare wall: 1.32 times the march at the first measured station. The mean of the same runs is only 1.1 times it, so the flag gives both."""
    r = _run(**PLAIN)
    s = r.summary
    assert s["head_worst_over_march"] == pytest.approx(1.32, abs=1e-6) and s["head_worst_x_mm"] * 1e-3 - r.contour.x_injector <= he.X_OVER_D[0] * 2 * r.contour.r[0] + 1e-9
    assert s["head_gox_q_high"] < 1.15 * s["head_q_march"] and 1.0 < demo.summary["head_worst_over_march"] < 1.32
    f = next(f for f in r.flags if f.startswith("WALL NEAR INJECTOR"))
    assert "1.32 times the march" in f and "GOx" in f


def _imported(l_star, keep=None):
    """The demo with its contour given as points, as a contour file would. keep(x, r): change the radii."""
    c = analysis.analyze(_cfg(chamber=dict(_cfg().model_dump(mode="json")["chamber"], l_star=l_star)))
    con = c.contour
    x = np.unique(np.concatenate([con.x[::4], [con.x[0], 0.0, con.x[-1]]]))
    r = np.array([float(con.radius(v)) for v in x])
    if keep:
        r = keep(x, r)
    return c, _cfg(chamber=dict(_cfg().model_dump(mode="json")["chamber"], l_star=l_star, contour_xr=[(float(a), float(b)) for a, b in zip(x, r)]))


@pytest.mark.parametrize("l_star", [0.45, 1.1])
def test_an_imported_contour_ends_at_its_cylinder(l_star):
    """Without a marked cylinder the ratios ran on to the throat of a short chamber. The end now follows from the radius."""
    a, cfg = _imported(l_star)
    b = analysis.analyze(cfg)
    assert b.contour.segments[0][0] == "imported contour" and a.contour.segments[0][0] == "cylinder"
    end = a.contour.segments[0][2] * 1e3
    R = a.contour.r[0] * 1e3
    assert b.summary["head_x_end_mm"] <= end + 0.15 * R and b.summary["head_x_end_mm"] < -0.5 * R
    assert he.cylinder_end(b.contour) == pytest.approx(he.cylinder_end(a.contour), abs=2e-5) and abs(he.cylinder_end(a.contour) * 1e3 - end) < 0.15 * R
    assert b.contour.radius(b.summary["head_x_end_mm"] * 1e-3) > 0.989 * b.contour.r[0]
    assert b.summary["head_worst_q"] == pytest.approx(a.summary["head_worst_q"], rel=0.02)


def test_an_imported_contour_without_a_cylinder_is_not_checked():
    def cone(x, r):                                  # straight from the injector to the throat
        rt = r[np.argmin(np.abs(x))]
        return np.where(x < 0, r[0] + (rt - r[0]) * (x - x[0]) / -x[0], r)
    _, cfg = _imported(1.1, cone)
    r = analysis.analyze(cfg)
    f = [f for f in r.flags if f.startswith("WALL NEAR INJECTOR")]
    assert len(f) == 1 and "NOT CHECKED" in f[0] and not any(k.startswith("head_") for k in r.summary)


def test_a_jacket_away_from_the_injector_does_not_stop_the_analysis():
    r = _run(cool=dict(x_from=-0.02))
    f = [f for f in r.flags if f.startswith("WALL NEAR INJECTOR")]
    assert len(f) == 1 and "NOT CHECKED" in f[0] and "two stations" in f[0]
    assert not any(k.startswith("head_") for k in r.summary) and r.circuits[0]["Q"] > 0 and getattr(r, "head_end", None) is None


def test_no_jacket_says_not_checked():
    r = _run(cooling=None)
    assert any(f.startswith("WALL NEAR INJECTOR") and "NOT CHECKED" in f and "cooling" in f for f in r.flags)
    from bsep_sim.server import compute
    assert not any("near injector" in f.lower() for f in compute.tier1(_cfg())["flags"])          # the live page strips the jacket for speed: no flag from that
