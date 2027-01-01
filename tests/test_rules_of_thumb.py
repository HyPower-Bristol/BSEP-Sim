# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sizing checks against published rules of thumb (bsep_sim/engine/rules.py, docs/models/rules-of-thumb.md)."""
import math
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine import analysis, rules
from bsep_sim.engine.config import EngineConfig
from bsep_sim.validation.handcalc import mach_from_eps
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]


def cfg(name="demo_3kN_40bar", chamber=None, feed=None, **top):
    d = yaml.safe_load(design_path(name).read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None)
    if d.get("cooling"):
        d["cooling"][0]["n_stations"] = 40
    d["chamber"].update(chamber or {})
    d["feed"].update(feed or {})
    d.update(top)
    return EngineConfig.model_validate(d)


def rows(c, **kw):
    return {r["check"]: r for r in rules.check(analysis.analyze(c, **kw))}


def test_demo_rows_by_hand():
    c = cfg()
    res = analysis.analyze(c)
    r = {x["check"]: x for x in rules.check(res)}
    assert r["Characteristic length L*"]["low"] == pytest.approx(1.016) and r["Characteristic length L*"]["high"] == pytest.approx(1.27)
    assert "no row for LOX/IPA" in r["Characteristic length L*"]["note"]
    assert r["Contraction ratio"]["status"] == "above" and r["Contraction ratio"]["value"] == pytest.approx(6.0, rel=1e-3)
    # stay time = L* / (c*_eff Gamma^2) for an ideal gas: Vc rho / mdot with rho = pc/(R T), mdot = pc At/c*
    g, R, T = res.perf.gamma_chamber, 8314.46 / res.perf.mw_chamber, res.perf.tc * c.operating.eta_cstar ** 2
    assert r["Propellant stay time"]["value"] == pytest.approx(1e3 * 1.1 * res.cstar / (R * T), rel=1e-3)
    assert 0.0015 < 1.1 * res.cstar / (R * T) < 0.002 and r["Propellant stay time"]["status"] == "below"
    assert r["Mach number in the chamber cylinder"]["value"] == pytest.approx(mach_from_eps(6.0, g, False), rel=1e-4)
    assert r["Mach number in the chamber cylinder"]["status"] == "no range held"
    # Reynolds number of the coolant at the inlet station: 4 mdot / (n P mu)
    k = res.circuits[0]
    leg = k["legs"][0].arrays()
    i = 0
    x = float(leg["x"][i])
    *_, area, dh = k["channels"].section(x, float(res.contour.radius(x)))
    re = k["mdot"] / k["cfg"].n_channels / area * dh / k["cool"].state_Tp(float(leg["T_b"][i]), float(leg["p"][i])).mu
    low = r["Lowest coolant Reynolds number (circuit 1, IPA)"]
    assert low["value"] <= re * 1.001 and low["value"] > 0.3 * re and low["status"] == "below"


def test_status_moves_with_the_design():
    f = lambda v: rows(cfg(feed=dict(dp_inj_over_pc_fuel=v), cooling=None))["Injector pressure drop over chamber pressure, fuel"]["status"]          # noqa: E731
    assert [f(v) for v in (0.1, 0.15, 0.2, 0.3)] == ["below", "inside", "inside", "above"]
    r = rows(cfg(chamber=dict(theta_conv_deg=50.0, contraction=3.0, r_cu_over_rt=0.3, r1_over_rt=0.8), cooling=None))
    assert r["Convergent half angle"]["status"] == "above" and r["Contraction ratio"]["status"] == "inside"
    assert not any("coolant" in k for k in r)


def test_rp1_has_its_own_row_and_subcritical_coolant_gets_a_range():
    r = rows(cfg("example_2kN_30bar_lox_rp1", cooling=None))
    assert r["Characteristic length L*"]["note"] == ""
    assert all(v["source"] for v in r.values() if v["low"] is not None or v["high"] is not None)          # every range names its source


def test_cli_and_server_task(tmp_path, capsys):
    from bsep_sim import cli
    from bsep_sim.server import tier3
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(cfg().model_dump(mode="json")), encoding="utf-8")
    assert cli.main(["rules", str(p), "--no-jacket", "-o", str(tmp_path / "r.csv")]) == 0
    out = capsys.readouterr().out
    assert "above: Contraction ratio" in out and (tmp_path / "r.csv").read_text(encoding="utf-8").startswith("check,value")

    class Ctx:
        def progress(self, *a):
            pass
    t = tier3.TASKS["rules_of_thumb"](cfg(), {}, Ctx())
    assert any(math.isfinite(r["value"]) and r["check"].startswith("Lowest coolant Reynolds") for r in t["rows"]) and "rules_of_thumb" in tier3.DESCRIPTIONS
