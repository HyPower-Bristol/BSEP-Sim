# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import json
import math
from datetime import datetime, timezone

import h5py
import numpy as np
import pytest
import yaml

from bsep_sim.data.ambient import qnh_to_site, site_ambient
from bsep_sim.data.reduce import G0, igniter_off_time, longest_steady, moving_mean, n_effective, reduce_test

DT = 1e-3


TEMPLATE = {"name": "synthetic", "variables": [{"id": "ign_start", "default": -1.0}, {"id": "ign_duration", "default": 2.0}],
            "valves": [{"role": "V891", "run": [["{ign_start}", "{ign_start + ign_duration + 0.5}"]]}]}


def _write(path, chans, location="J1", template=TEMPLATE):
    with h5py.File(path, "w") as f:
        f.attrs["version"] = 2
        f.attrs["location"] = json.dumps(location)
        f.attrs["template"] = json.dumps(template)
        f.attrs["template_variables"] = json.dumps({"ign_duration": 2.0})
        g = f.create_group("channels")
        for cid, (name, units, t, d) in chans.items():
            c = g.create_group(cid)
            c.attrs["name"] = name
            c.attrs["units"] = units
            c.create_dataset("time", data=t)
            c.create_dataset("data", data=d)


def _profile(t, level, t_on=1.0, t_off=6.0, ramp=0.2):
    up = np.clip((t - t_on) / ramp, 0, 1)
    down = np.clip((t_off - t) / ramp, 0, 1)
    return level * np.minimum(up, down)


@pytest.fixture
def synthetic(tmp_path):
    t = np.arange(-2.0, 9.0, DT)
    rng = np.random.default_rng(0)
    pc_g = _profile(t, 19.0) + 0.05 * rng.standard_normal(len(t))
    mo = _profile(t, 1.6) + 0.005 * rng.standard_normal(len(t))
    mf = _profile(t, 1.0) + 0.005 * rng.standard_normal(len(t))
    mo[(t > -1.6) & (t < -1.5)] = 6.0          # pre-chill spike, no chamber pressure
    F = -120.0 + _profile(t, 4000.0) + 5 * rng.standard_normal(len(t))
    pc_g[5000] = np.nan                       # one dropout inside the window (t = 3.0 s)
    h5 = tmp_path / "x.h5"
    _write(h5, {"PTX1": ("PTX1 Chamber", "bar(g)", t, pc_g), "M730": ("M730 IPA Massflow", "kg/s", t, mf),
                "M801": ("M801 LOX Massflow", "kg/s", t, mo), "LC190": ("LC190 Thrust", "N", t, F)})
    cm = tmp_path / "x.yaml"
    cm.write_text(yaml.safe_dump({"test": "synthetic", "stand": "J1", "propellants": {"oxidiser": "LOx", "fuel": "IPA"},
                                  "channels": {"pc": {"id": "PTX1"}}}), encoding="utf-8")
    return h5, cm


def test_reduce_synthetic_recovers_inputs(synthetic):
    h5, cm = synthetic
    p_amb, d = 1.0e5, 0.05
    r = reduce_test(h5, cm, p_amb, 30.0, d)
    lo, hi = r["window_s"]
    assert r["igniter_off_s"] == pytest.approx(1.5)
    assert 1.5 <= lo < 1.7 and 5.4 < hi < 5.9
    q = {k: v["mean"] for k, v in r["quantities"].items()}
    At = math.pi * d * d / 4
    assert q["pc_abs_pa"] == pytest.approx(19e5 + p_amb, rel=2e-3)
    assert q["mdot"] == pytest.approx(2.6, rel=2e-3)
    assert q["of"] == pytest.approx(1.6, rel=3e-3)
    assert q["cstar_tap"] == pytest.approx((19e5 + p_amb) * At / 2.6, rel=3e-3)
    assert r["thrust_tare_N"] == pytest.approx(-120.0, abs=2.0)
    assert q["thrust_N"] == pytest.approx(4000.0, rel=2e-3)
    assert q["isp_s"] == pytest.approx(4000.0 / (2.6 * G0), rel=3e-3)
    assert r["dropout_samples_in_window"] == 1
    assert "isp_vac_s" not in q                       # no exit geometry in the map
    assert len(r["sensitivity_runs"]) == 4
    assert any(f.startswith("At basis not measured") for f in r["flags"])
    assert r["validation_use"]["cstar_tap"].startswith("tabulate only")
    assert all("instrument" in u for v in r["quantities"].values() for u in v["unknown"][:1])


def test_thrust_exclusion(synthetic):
    h5, cm = synthetic
    r = reduce_test(h5, cm, 1e5, 30.0, 0.05, {"thrust": "documented unusable"})
    assert "thrust_N" not in r["quantities"] and "cf" not in r["quantities"]


def test_transient_only(tmp_path):
    t = np.arange(-1.0, 4.0, DT)
    pc = np.where(t > 0, 10 + 8 * np.sin(2 * np.pi * 3 * t), 0.0)
    flow = np.where(t > 0, 1.0, 0.0)
    h5 = tmp_path / "y.h5"
    _write(h5, {"PTX1": ("c", "bar(g)", t, pc), "M730": ("f", "kg/s", t, flow), "M801": ("o", "kg/s", t, flow),
                "LC190": ("F", "N", t, pc * 100)})
    cm = tmp_path / "y.yaml"
    cm.write_text(yaml.safe_dump({"test": "y", "stand": "J1", "propellants": {"oxidiser": "LOx", "fuel": "IPA"},
                                  "channels": {"pc": {"id": "PTX1"}}}), encoding="utf-8")
    r = reduce_test(h5, cm, 1e5, 30.0, 0.05)
    assert any(f.startswith("transient_only") for f in r["flags"])


def test_moving_mean_ignores_nan():
    t = np.arange(0, 1, 0.01)
    x = np.ones_like(t)
    x[50] = np.nan
    m = moving_mean(t, x, 0.1)
    assert np.nanmax(np.abs(m - 1)) < 1e-12


def test_n_effective_white_and_correlated():
    rng = np.random.default_rng(1)
    w = rng.standard_normal(20000)
    assert n_effective(w) == pytest.approx(20000, rel=0.1)
    ar = np.zeros(20000)
    for i in range(1, len(ar)):
        ar[i] = 0.9 * ar[i - 1] + w[i]
    # AR(1), phi 0.9: n_eff/n = (1 - phi)/(1 + phi) = 0.0526
    assert n_effective(ar) / 20000 == pytest.approx(0.0526, rel=0.25)


def test_longest_steady_respects_band():
    t = np.arange(0, 10, 0.001)
    y = np.where(t < 5, 10.0, 10.5)
    cand = np.ones_like(t, bool)
    w = longest_steady(t, y, cand, 0.01)
    assert w is not None and w[1] - w[0] == pytest.approx(5.0, abs=0.02)


def test_qnh_to_site_and_metar(tmp_path):
    assert qnh_to_site(1013.25, 0.0) == pytest.approx(1013.25)
    assert qnh_to_site(1013.25, 1000.0) == pytest.approx(898.75, abs=0.05)   # ICAO standard atmosphere at 1000 m
    f = tmp_path / "m.csv"
    f.write_text("station,valid,lon,lat,elevation,metar,alti\n"
                 "EGXX,2026-10-29 14:50,0,0,0,EGXX 291450Z 00000KT Q1028,0\n"
                 "EGXX,2026-10-29 15:20,0,0,0,EGXX 291520Z 00000KT Q1029,0\n", encoding="utf-8")
    a = site_ambient([f], datetime(2026, 10, 29, 15, 0, tzinfo=timezone.utc), 0.0)
    assert a.p_pa == pytest.approx(102850.0)
    assert a.u_rounding_pa == pytest.approx(100 / math.sqrt(12))
    with pytest.raises(ValueError):
        site_ambient([f], datetime(2026, 10, 29, 12, 0, tzinfo=timezone.utc), 0.0)


def test_flow_sag_shortens_window(tmp_path):
    t = np.arange(-2.0, 9.0, DT)
    pc = _profile(t, 19.0)
    mo = _profile(t, 1.6)
    mf = _profile(t, 1.0) * np.where(t > 3.5, 1 - 0.1 * (t - 3.5), 1.0)   # fuel sags 10 %/s after 3.5 s
    h5 = tmp_path / "s.h5"
    _write(h5, {"PTX1": ("c", "bar(g)", t, pc), "M730": ("f", "kg/s", t, mf), "M801": ("o", "kg/s", t, mo),
                "LC190": ("F", "N", t, _profile(t, 4000.0))})
    cm = tmp_path / "s.yaml"
    cm.write_text(yaml.safe_dump({"test": "s", "stand": "J1", "propellants": {"oxidiser": "LOx", "fuel": "IPA"},
                                  "channels": {"pc": {"id": "PTX1"}}}), encoding="utf-8")
    r = reduce_test(h5, cm, 1e5, 30.0, 0.05)
    assert r["window_s"][1] < 4.3                     # Pc alone would allow the window to run to ~5.8 s


def test_igniter_off_from_variable_description():
    meta = {"template": {"variables": [{"id": "ign_duration", "description": "Time igniter stays on after T-1",
                                        "default": 2.0}]}, "template_variables": {"ign_duration": 2.5}}
    assert igniter_off_time(meta) == pytest.approx(1.5)
    assert igniter_off_time({"template": {"variables": []}}) is None


def test_n_effective_detrends():
    x = np.linspace(0, 1, 5000) + 1e-3 * np.random.default_rng(2).standard_normal(5000)
    assert n_effective(x) > 2000                      # trend removed before the autocorrelation
