"""One element, several pressure drops: each row names its size and discharge coefficient (injector/drops.py)."""
import math

import pytest

from bsep_sim.engine import analysis
from bsep_sim.injector import design, drops
from test_injector_geometry import _config


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(_config())


def _rows(res, resize):
    d = design.size(res, res.config.injector.model_copy(update=dict(resize_to_friction=resize)))
    assert d["pressure_drops"] == drops.table(d)
    return d, {r["key"]: r for r in d["pressure_drops"]}


def test_every_drop_follows_from_its_size_and_coefficient(res):
    for resize in (True, False):
        d, by = _rows(res, resize)
        for key, rows in (("friction", d["resized"] or d["elements"]), ("inviscid", d["resized"] or d["elements"]), ("first", d["elements"])):
            if key not in by:
                continue
            for side, e in zip(("ox", "fuel"), rows):
                v = e["mdot_element"] / (by[key][f"cd_{side}"] * math.pi * (e["R_n_mm"] * 1e-3) ** 2)
                # the friction coefficient of a row is at the design drop, and changes slightly with the Reynolds number
                assert by[key][f"dp_{side}_bar"] == pytest.approx(v ** 2 / (2 * d["fluids"][f"rho_{side}"]) / 1e5, rel=0.02)


def test_resized_element_needs_the_design_value(res):
    d, by = _rows(res, True)
    for side in ("ox", "fuel"):
        assert by["friction"][f"dp_{side}_bar"] == pytest.approx(by["design"][f"dp_{side}_bar"], rel=1e-3)
        assert by["inviscid"][f"dp_{side}_bar"] < by["design"][f"dp_{side}_bar"] < by["first"][f"dp_{side}_bar"]
    assert not any("the element needs" in f for f in d["flags"])


def test_element_without_the_friction_size_is_flagged(res):
    d, by = _rows(res, False)
    assert "first" not in by and by["inviscid"]["dp_ox_bar"] == pytest.approx(by["design"]["dp_ox_bar"], rel=1e-6)
    f = [x for x in d["flags"] if "the element needs" in x]
    assert len(f) == 2 and f"{by['friction']['dp_ox_bar']:.1f} bar" in f[0] and f"{by['design']['dp_ox_bar']:.1f} bar" in f[0]


def test_issue_numbers_by_hand():
    """The LOx element of the issue: 12.0 bar without friction, Cd 0.1945 inviscid and 0.1631 with friction gives 17.1 bar."""
    assert 12.0 * (0.1945 / 0.1631) ** 2 == pytest.approx(17.1, abs=0.05)


def test_held_residual_rows_start_from_what_the_element_needs(res):
    margin = res.summary["fuel_p_margin"] / 1e5
    for resize in (True, False):
        d, by = _rows(res, resize)
        for r in d["residuals"]:
            assert r["dp_ox_bar"] == pytest.approx(by["friction"]["dp_ox_bar"] * (1 + r["cd_over_pct"] / 100) ** 2)
            assert r["fuel_margin_bar"] == pytest.approx(margin + by["design"]["dp_fuel_bar"] - r["dp_fuel_bar"])


def test_external_injector_shows_its_own_drop(res):
    e = dict(source="made-up drawing", ox=dict(nozzle_diameter=4.6e-3, cd=0.15), fuel=dict(nozzle_diameter=7.0e-3))
    inj = type(res.config.injector)(**{**res.config.injector.model_dump(), "external": e})
    d = design.size(res, inj)
    by = {r["key"]: r for r in d["pressure_drops"]}
    assert "first" not in by and by["friction"]["cd_ox"] == 0.15
    v = d["resized"][0]["mdot_element"] / (0.15 * math.pi * 2.3e-3 ** 2)
    assert by["friction"]["dp_ox_bar"] == pytest.approx(v ** 2 / (2 * d["fluids"]["rho_ox"]) / 1e5)
