# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injection velocity, momentum ratio and spray angle (docs/models/injector-spray.md)."""
import json
import math
from pathlib import Path

import pytest

from bsep_sim.engine import io
from bsep_sim.injector import spray
from bsep_sim.injector import swirl as sw

ROOT = Path(__file__).resolve().parents[1]
LB, FT = 0.45359237, 0.3048


def test_momentum_ratio_of_the_printed_examples():
    # Huzel and Huang SP-125, Sample Calculation 4-8
    assert spray.momentum_ratio(1941 * LB, 121 * FT, 827 * LB, 144 * FT) == pytest.approx(1.97, abs=0.006)
    assert spray.momentum_ratio(285.2 * LB, 89.6 * FT, 54.5 * LB, 790 * FT) == pytest.approx(0.594, abs=0.001)


def test_orifice_report_from_areas():
    def row(name, mdot, rho, area):
        return dict(circuit=name, mdot=mdot * LB, rho=rho * LB / (FT / 12) ** 3 / 1.0, A_total_mm2=area * 645.16,
                    dp_design_bar=13.79, d_hole_mm=1.0)
    out = spray.report(dict(kind="orifice", elements=[row("LOx", 1941, 71.38 / 1728, 32.4),
                                                      row("fuel", 827, 50.45 / 1728, 16.4)]))
    j = out["jets"]
    assert j["circuits"][0]["velocity"] / FT == pytest.approx(121, rel=2e-3)
    assert j["circuits"][1]["velocity"] / FT == pytest.approx(144, rel=3e-3)
    assert j["momentum_ratio_ox_fuel"] == pytest.approx(1.97, rel=4e-3)
    assert j["velocity_ratio_fuel_ox"] == pytest.approx(144 / 121, rel=4e-3)
    assert j["combined_half_angle_deg"] is None and any("no cone angle" in f for f in j["flags"])


@pytest.mark.parametrize("n,r_in,R_in", [(2, 0.6e-3, 2.0e-3), (3, 0.45e-3, 3.1e-3), (4, 0.3e-3, 1.5e-3)])
def test_swirl_sheet_matches_angular_momentum_from_the_inlets(n, r_in, R_in):
    g = sw.SwirlGeometry(R_n=1.5e-3, R_in=R_in, r_in=r_in, n=n)
    rho, dP = 1000.0, 8e5
    s = spray.sheet(g, rho, dP, model="inviscid")
    res = sw.analyze(g, rho, dP)
    phi_e = res.phi / math.sqrt(3 - 2 * res.phi)
    r_ma = g.R_n * math.sqrt((2 - phi_e) / 2)
    v_in = s["mdot"] / (rho * n * math.pi * r_in ** 2)
    assert s["velocity_tangential"] == pytest.approx(v_in * R_in / r_ma, rel=1e-9)
    assert s["velocity_axial"] == pytest.approx(s["mdot"] / (rho * phi_e * math.pi * g.R_n ** 2))
    # the sheet model does not conserve energy at the exit: up to 3.5 % above Bernoulli for inviscid flow
    assert 0 < s["velocity"] < 1.036 * s["velocity_ideal"]


def test_resultant_angle():
    assert spray.resultant_angle_deg([(1.0, 10.0, 10.0)]) == pytest.approx(45.0)
    # an axial stream of equal axial momentum halves the tangent
    assert math.tan(math.radians(spray.resultant_angle_deg([(1.0, 10.0, 10.0), (2.0, 5.0, 0.0)]))) == pytest.approx(0.5)


@pytest.mark.parametrize("name", ["example_1kN_50bar", "example_2kN_30bar_n2o_ipa"])
def test_sized_injector_carries_the_jet_table(name):
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.injector import design
    cfg = io.load(ROOT / "configs" / f"{name}.yaml")
    out = design.size(analyze(cfg.model_copy(update=dict(structures=None, transient=None))))
    j = out["jets"]
    o, f = j["circuits"]
    assert j["momentum_ratio_ox_fuel"] == pytest.approx(o["mdot"] * o["velocity"] / (f["mdot"] * f["velocity"]))
    for r in j["circuits"]:
        assert 0 < r["velocity"] < r["velocity_ideal"] * 1.036
    if out.get("kind") == "orifice":
        e = out["elements"][0]
        assert o["velocity"] == pytest.approx(e["mdot"] / (e["rho"] * e["A_total_mm2"] * 1e-6))
        assert any("N2O velocity" in x for x in j["flags"])
    else:
        e = out["resized"][0] if out["resized"] else out["elements"][0]
        assert o["mdot"] == pytest.approx(e["mdot_element"], rel=1e-4)
        assert 0 < o["full_cone_deg"] < o["full_cone_surface_deg"] + 30
        assert 0 < j["combined_half_angle_deg"] < 90
    spray.print_cli(out)
    json.dumps(j, allow_nan=False)
