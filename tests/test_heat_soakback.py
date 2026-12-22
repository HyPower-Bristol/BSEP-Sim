# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heat soak-back and boil-off after cut-off (bsep_sim/heat/soakback.py, docs/models/heat-soak-back.md)."""
import json
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from pydantic import ValidationError

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig, Transient
from bsep_sim.heat import regen, soakback as sb, transient as tr

ROOT = Path(__file__).resolve().parents[1]
SHORT = dict(burn=1.0, n_stations=12, n_liner=3, t_after=0.4, closeout_thickness=1.5e-3)


class Tube:
    x_injector, x_exit = 0.0, 0.05

    def radius(self, x):
        return 0.02 + 0.0 * np.asarray(x)


def circuit(**kw):
    ch = regen.Channels(n=24, width=lambda x: 2e-3, height=lambda x: 2e-3, wall=lambda x: 0.8e-3)
    return tr.TransientCircuit(Tube(), ch, None, None, lambda T: 20.0, lambda T: 500.0, 8000.0, t_closeout=1.5e-3, n_stations=3, n_liner=3, **kw)


def metal(c, j=0):
    """(capacity J/K, metres) of one channel sector per metre at station j."""
    g = c.g[j]
    return 8000.0 * 500.0 * (g["Vn"].sum() + g["V_out"])


def test_cooper_and_zuber_check_values():
    # printed example of the package `ht`: water at 1 atm, 4.3 K excess temperature, h = 1558.14 W/(m2 K)
    pr = 101325.0 / 22048321.0
    q = (sb.h_cooper(1.0, pr, 18.02) * 4.3) ** (1 / 0.33)
    assert q / 4.3 == pytest.approx(1558.14, rel=1e-3)
    # Serth's example with the constant 0.149
    s = dict(rho_v=18.09, rho_l=567.0, sigma=8.2e-3, h_fg=272e3)
    assert sb.q_peak(s) * 0.149 / (math.pi / 24) == pytest.approx(444307.2, rel=1e-4)


def test_saturation_properties_against_handbook():
    s = sb.saturation(101325.0)
    assert s["T"] == pytest.approx(355.45, abs=0.5)                                 # CRC normal boiling point
    assert s["h_fg"] == pytest.approx(39850.0 / 60.096e-3, rel=0.02)                 # CRC heat of vaporisation at the boiling point
    for T in (293.15, 320.0, 350.0):                                                # Jasper 1972: 22.90 - 0.0789 t mN/m
        assert sb.surface_tension_ipa(T) == pytest.approx(1e-3 * (22.9 - 0.0789 * (T - 273.15)), rel=0.03)
    with pytest.raises(ValueError, match="outside"):
        sb.saturation(47e5)


def test_boiling_curve_bounds():
    s = sb.saturation(101325.0)
    fast, dTp, qp, qm = sb.boiling_curve(s, "fast")
    slow = sb.boiling_curve(s, "slow")[0]
    assert fast(-5.0) == 0.0 and fast(0.5 * dTp) == slow(0.5 * dTp) and fast(dTp) == pytest.approx(qp, rel=1e-9)
    assert fast(5 * dTp) == qp and slow(5 * dTp) == pytest.approx(qm) and qm < 0.1 * qp
    with pytest.raises(ValueError):
        sb.boiling_curve(s, "middle")


@pytest.mark.parametrize("bound", ["fast", "slow"])
def test_energy_balance_and_end_state(bound):
    c = circuit()
    T0 = np.full((3, 4), 700.0)
    r = sb.march(c, T0, np.full(3, 320.0), np.full(3, 330.0), 101325.0, 200.0, bound)
    q = r.summary()
    assert q["energy_residual"] < 1e-3 and np.all(np.diff(r.E_coolant) >= -1e-5 * r.E_coolant[-1])      # the absolute tolerance given to the integrator
    s, g = r.sat, c.g[0]
    m = sb._rho_liquid(330.0) * g["area"]
    cp = 8000.0 * 500.0
    heat = cp * (g["Vn"].sum() * 700.0 + g["V_out"] * 320.0)
    E = m * (s["h_l"] - np.interp(330.0, *s["h_of_T"]) + (1.0 - r.liquid[-1, 0]) * s["h_fg"])
    assert r.T_wc[-1, 0] == pytest.approx((heat - E) / metal(c), abs=1.0)            # closed-form end temperature
    assert r.liquid[-1].max() < 0.01 and r.T_closeout.max() > 400.0


def test_cool_metal_does_not_boil_the_coolant():
    c = circuit()
    r = sb.march(c, np.full((3, 4), 340.0), np.full(3, 300.0), np.full(3, 300.0), 101325.0, 100.0)
    assert np.all(r.liquid == 1.0) and np.isnan(r.summary()["boil_start_s"]) and r.summary()["boiled_g"] == pytest.approx(0.0, abs=1e-9)
    assert r.T_b[-1, 0] == pytest.approx(r.T_wc[-1, 0], abs=1.0) and 300.0 < r.T_b[-1, 0] < 340.0


def test_flash_when_the_pressure_has_fallen():
    c = circuit()
    r = sb.march(c, np.full((3, 4), 420.0), np.full(3, 420.0), np.full(3, 420.0), 101325.0, 1.0)
    s = r.sat
    x = (np.interp(420.0, *s["h_of_T"]) - s["h_l"]) / s["h_fg"]
    assert r.liquid[0, 0] == pytest.approx(1.0 - x, rel=1e-6) and 0.1 < x < 0.5


def test_rib_conduction_couples_liner_and_closeout_after_dry_out():
    """Two lumps joined by the rib alone: the temperature difference decays as exp(-t/tau), tau = C1 C2/(C1 + C2)/G."""
    c = circuit()
    n = c.nl + 1
    r = sb.march(c, np.full((3, n), 900.0), np.full(3, 900.0), np.full(3, 354.0), 101325.0, 60.0, "fast")
    d = r.T_wc[:, 0] - r.T_closeout[:, 0]
    i = np.flatnonzero(r.liquid[:, 0] <= 0.0)[0] + 20
    g = c.g[0]
    C1, C2 = 4e6 * g["Vn"].sum(), 4e6 * g["V_out"]
    tau = C1 * C2 / (C1 + C2) / (20.0 * g["land"] / g["h"])
    assert abs(d[-1]) < 0.5
    if abs(d[i]) > 1.0:
        k = np.flatnonzero(np.abs(d) > 0.2 * abs(d[i]))[-1]
        assert -(r.t[k] - r.t[i]) / math.log(d[k] / d[i]) == pytest.approx(tau, rel=0.25)


def _cfg(**t):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, injector=None, losses=None, transient={**SHORT, **t})
    d["cooling"][0]["n_stations"] = 40
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def demo():
    res = analysis.analyze(_cfg())
    return res, analysis.transient(res, Transient(**SHORT, soak_time=30.0))


def test_demo_soak_back(demo, tmp_path):
    from bsep_sim.engine import io
    from bsep_sim.validation import handcalc as H
    res, run = demo
    s = run.summary
    plain = analysis.transient(res, Transient(**SHORT))
    assert plain.soak is None and not any(k.startswith("soak_") for k in plain.summary)
    for k, v in plain.summary.items():                                              # the transient itself does not change
        assert s[k] == pytest.approx(v, nan_ok=True, abs=1e-9)
    assert s["soak_T_closeout_max_K"] > 400.0 and 0.0 < s["soak_boiled_min_g"] <= s["soak_boiled_max_g"] <= s["soak_coolant_g"]
    assert any(f.startswith("SOAK-BACK") and "UNVALIDATED" in f for f in run.flags)
    rows = [r for r in H.transient_checks(res, run) if "soak-back" in r.quantity or "Peak boiling" in r.quantity]
    assert len(rows) == 2 and all(r.status == "lines up" for r in rows), [(r.quantity, r.ratio) for r in rows]
    out = io.write_transient(run, tmp_path / "t")
    head = (out / "soak_back.csv").read_text(encoding="utf-8").splitlines()[0]
    assert "slow_liquid_fraction" in head and "soak_boiled_max_g" in json.loads((out / "transient_summary.json").read_text(encoding="utf-8"))




def test_held_flow_removes_the_heat_first(demo):
    res, run = demo
    cooled = analysis.transient(res, Transient(**{**SHORT, "t_after": 3.6}, fuel_lag=3.0, soak_time=30.0))
    assert cooled.summary["soak_T_wc_max_K"] < run.summary["soak_T_wc_max_K"] - 300.0
    assert cooled.summary["soak_boiled_max_g"] < 0.5 * run.summary["soak_boiled_max_g"]


def test_inputs(demo):
    with pytest.raises(ValidationError):
        Transient(soak_time=0.0)
    with pytest.raises(ValueError, match="do not stop"):
        analysis.transient(demo[0], Transient(**{**SHORT, "t_after": 0.1}, fuel_lag=1.0, soak_time=5.0))
    with pytest.raises(ValueError, match="duration"):
        sb.march(circuit(), np.full((3, 4), 400.0), np.full(3, 300.0), np.full(3, 300.0), 101325.0, 0.0)
