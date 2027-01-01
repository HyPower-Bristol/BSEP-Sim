# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start values of the element types that pass the layout checks (injector/start.py)."""
from pathlib import Path

import pytest

from bsep_sim.engine import analysis, io
from bsep_sim.injector import start
from bsep_sim.server import tier3
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
CD = dict(cd_ox=0.7, cd_fuel=0.7)
JETS = dict(CD, included_angle_deg=60.0, free_length_over_d=6.0)


@pytest.fixture(scope="module")
def engines():
    out = {}
    for name in ("demo_3kN_40bar", "example_2kN_30bar_lox_methane", "example_2kN_30bar_n2o_ipa"):
        cfg = io.load(design_path(name)).model_copy(update=dict(losses=None, structures=None, transient=None))
        out[name] = cfg, analysis.analyze(cfg)
    return out


# the blocks the app opens with that did not fit: engine, type, elements, element block, what clears them
CASES = [("demo_3kN_40bar", dict(type="coax_swirl", n_elements=6, t_post=0.0005), {"rbar_in_fuel"}),
         ("demo_3kN_40bar", dict(type="like_triplet", n_elements=6, element=JETS), {"free_length_over_d"}),
         ("example_2kN_30bar_lox_methane", dict(type="like_doublet", n_elements=4, element=JETS), {"free_length_over_d"}),
         ("example_2kN_30bar_lox_methane", dict(type="like_triplet", n_elements=4, element=JETS), {"free_length_over_d"}),
         ("example_2kN_30bar_lox_methane", dict(type="unlike_doublet", n_elements=4, element=JETS), {"free_length_over_d"}),
         ("example_2kN_30bar_lox_methane", dict(type="unlike_pentad", n_elements=4, element=dict(JETS, outer="ox")), {"included_angle_deg"}),
         ("example_2kN_30bar_n2o_ipa", dict(type="like_triplet", n_elements=4, element=JETS), {"free_length_over_d"}),
         # 7 diameters: with 6 this one fits or fails by the N2O flow model that sizes the holes
         ("example_2kN_30bar_n2o_ipa", dict(type="unlike_doublet", n_elements=4, element=dict(JETS, free_length_over_d=7.0)), {"free_length_over_d"})]


@pytest.mark.parametrize("name, block, moved", CASES, ids=[f"{n[:12]}-{b['type']}" for n, b, _ in CASES])
def test_start_values_that_do_not_fit_are_moved_until_they_do(engines, name, block, moved):
    cfg, res = engines[name]
    before = start.failed(res, cfg, block)
    out = start.fit(res, cfg, block)
    assert before and out["failed"] == [] and out["cleared"] == [c["name"] for c in before]
    assert {c["input"] for c in out["changes"]} == moved and start.failed(res, cfg, out["block"]) == []
    assert all(c["old"] != c["new"] for c in out["changes"])
    assert out["block"]["n_elements"] == block["n_elements"]


def test_values_that_fit_are_left_alone(engines):
    cfg, res = engines["demo_3kN_40bar"]
    block = dict(type="showerhead", n_elements=4, element=dict(CD, n_holes_ox=2, n_holes_fuel=2))
    assert start.fit(res, cfg, block) == dict(block=block, changes=[], failed=[], cleared=[])


def test_a_block_that_cannot_fit_names_the_check_and_what_clears_it(engines):
    """Rings given by hand hold the element count, so nothing the search moves can put the elements inside the bore."""
    cfg, res = engines["demo_3kN_40bar"]
    block = dict(type="shear_coax", n_elements=4, element=CD, layout=dict(post_wall=0.0005, rings=[dict(n=4, radius=0.031)]))
    out = start.fit(res, cfg, block)
    assert out["block"] == block and out["changes"] == []
    assert [(c["name"], c["fix"]) for c in out["failed"]] == [("element body inside the chamber bore", "fewer elements or other ring radii")]


def test_server_task(engines):
    cfg, _ = engines["demo_3kN_40bar"]
    out = tier3.TASKS["injector_start"](cfg.model_copy(update=dict(injector=type(cfg.injector)(n_elements=6, t_post=0.0005))), {}, tier3.Ctx())
    assert out["changes"] == [dict(input="rbar_in_fuel", name="fuel inlet arm over nozzle radius", old=1.0, new=1.1)] and out["failed"] == []
