# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""IPA below 280 K: flagged, and refused below 255 K (docs/models/props-ipa.md, #268)."""
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import analysis as an
from bsep_sim.engine import hardware
from bsep_sim.engine import offdesign as od
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import regen
from bsep_sim.props import ipa

ROOT = Path(__file__).resolve().parents[1]
BAR = 1e5
FLAG = "IPA below 280 K"


def config(T=293.15, fuel_T=None):
    d = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None)
    d["cooling"][0].update(n_stations=30, T_in=T)
    if fuel_T:
        d["operating"]["fuel_T"] = fuel_T
    return EngineConfig.model_validate(d)


@pytest.fixture(scope="module")
def hw():
    return hardware.freeze(config())


def test_no_step_at_280_K():
    c, t = regen.IPACoolant(), od.IPATableWide()
    for model in (c, t):
        a, b = model.state_Tp(279.999, 60 * BAR), model.state_Tp(280.001, 60 * BAR)
        for k in ("rho", "h", "cp", "mu", "k"):
            assert getattr(a, k) == pytest.approx(getattr(b, k), rel=1e-4), k
    for T in (255.0, 264.0, 279.7):                                                      # the table against the direct model, halfway in a 5 K cell the error is the largest
        d, s = c.state_Tp(T, 62 * BAR), t.state_Tp(T, 62 * BAR)
        assert s.rho == pytest.approx(d.rho, rel=1e-5) and s.cp == pytest.approx(d.cp, rel=2e-4) and s.mu == pytest.approx(d.mu, rel=5e-3) and s.k == pytest.approx(d.k, rel=1e-4)
        assert t.state_ph(62 * BAR, s.h).T == pytest.approx(T, abs=1e-6)


@pytest.mark.parametrize("call", [
    lambda: ipa.state_Tp(250.0, 1e5), lambda: ipa.density(250.0, 1e5), lambda: regen.IPACoolant().state_Tp(250.0, 60e5), lambda: od.IPATableWide().state_Tp(250.0, 60e5),
    lambda: hardware.density("IPA", 250.0, 1e5), lambda: an.analyze(config(250.0)), lambda: an.analyze(config(250.0), ipa_table=True), lambda: an.analyze(config(fuel_T=250.0), run_regen=False)])
def test_colder_is_refused_in_plain_words(call):
    with pytest.raises(ValueError, match=r"IPA at 250.00 K \(-23.1 degC\) is colder than the property data held here, which start at 255 K \(-18.15 degC\). Warm the fuel"):
        call()


def test_a_fire_at_5_degC(hw, capsys, tmp_path):
    S = od.FireSetting(pc=40 * BAR, of=1.2, fuel_T=278.15)
    p, warm = od.predict_fire(hw, S, fast=True), od.predict_fire(hw, S.model_copy(update=dict(fuel_T=293.15)), fast=True)
    assert p.ok and any(f.startswith(FLAG) for f in p.flags) and not any(f.startswith(FLAG) for f in warm.flags)
    assert p.coolant["T_in"] == 278.15 and p.coolant["T_out"] < warm.coolant["T_out"]
    f = tmp_path / "e.yaml"
    d = config().model_dump(mode="json")
    f.write_text(yaml.safe_dump(d), encoding="utf-8")
    assert cli.main(["fire", str(f), "--pc", "40", "--of", "1.2", "--fuel-T-c", "-20", "--fast"]) != 0
    out = capsys.readouterr()
    assert "colder than the property data held" in out.out + out.err and "Traceback" not in out.err


def test_the_app_says_it():
    from bsep_sim.server import compute
    t = compute.tier2(config(279.0), dict(hand_checks=False))
    assert t["properties"]["table"] and sum(f.startswith(FLAG) for f in t["flags"]) == 1
    with pytest.raises(ValueError, match="colder than the property data held"):
        compute.tier2(config(250.0), dict(hand_checks=False))


def test_the_start_up_table_reaches_the_same_temperature():
    from bsep_sim.heat import transient as tr
    t = tr.IPATable(regen.IPACoolant(), p=np.array([40.0, 60.0]) * BAR)
    c = regen.IPACoolant().state_Tp(264.0, 50 * BAR)
    s = t(264.0, 50 * BAR)
    assert t.clamped == 0 and s["T"] == 264.0 and s["rho"] == pytest.approx(c.rho, rel=1e-4)
