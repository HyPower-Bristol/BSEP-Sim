# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The list of held fires: nothing dropped, every claim about when a setting was fixed rests on a sentence in the repository (docs/verification/fires.md)."""
import csv
import io
import json
import re

import numpy as np
import pytest

from bsep_sim.validation import fires as fr
from bsep_sim.validation.registry import ROOT, read_csv

ROWS = fr.points()


def test_every_row_of_the_files_is_there():
    n = {k: sum(r["group"] == k for r in ROWS) for k in fr.GROUPS}
    rd = lambda f: read_csv(ROOT / fr.V / f)                                                                                      # noqa: E731
    s = rd("nozzle_separation_hotfire_residuals.csv")
    f = rd("film_cr171714_residuals.csv")
    assert n["gas_flux"] == len(rd("bartz_aerojet_ethanol_residuals.csv"))
    assert n["zoned_flux"] == len(rd("wall_mixture_tp2862.csv")) and n["wall_pressure"] == len(rd("nozzle_wallpressure_residuals.csv"))
    assert n["film_flux"] == len(f.drop_duplicates(["dataset", "test", "station"]))
    assert n["separation"] == ((s.criterion == "schmucker") & (s["mode"] == "full")).sum()
    assert n["cda"] == len(rd("injector_swirl_e4_cda.csv")) == 8 and n["eta_cstar"] == len(rd("injector_cstar_e4.csv")) == 4
    assert n["coolant_rise"] == 2 and n["film_cstar"] == 6 and n["side_load"] == 1 + rd("nozzle_sideload_readings.csv").case.str.contains("hot").sum() == 4 and n["acoustic"] == 7
    assert n["thrust_coefficient"] == len(rd("delivered_cf_cr171714.csv")) == 14
    assert n["throat_clean"] == n["throat_soot"] == len(rd("copper_calorimeter_residuals.csv")) == 8
    assert sum(n.values()) == len(ROWS)


def test_the_misses_are_in_the_list_like_the_rest():
    eta = [r for r in ROWS if r["group"] == "eta_cstar" and r["scored"]]
    assert len(eta) == 2 and all(r["ratio"] > 1.3 for r in eta)
    film = [r["ratio"] for r in ROWS if r["group"] == "film_flux" and r["before"] == "yes"]
    assert max(film) < 0.8
    assert {g["key"] for g in fr.groups(ROWS)} == set(fr.GROUPS)
    assert set(ROWS[0]) == set().union(*ROWS)                       # the same columns for all of them
    for r in ROWS:
        assert fr.SPAN[0] <= fr.off_scale(r) <= fr.SPAN[1]          # each has a place in the picture


def test_predictions_are_not_measurements():
    for r in ROWS:
        assert np.isfinite([r["predicted"], r["measured"]]).all()
        assert (r["ratio"] is None) == (r["measured"] <= 0)
        assert r["scored"] or r["why"], r


def test_when_the_settings_were_fixed_rests_on_a_sentence():
    flat = lambda t: re.sub(r"[\s*#]+", " ", t)                                                                                    # noqa: E731
    for k, (f, words) in fr.EVIDENCE.items():
        assert words in flat((ROOT / f).read_text(encoding="utf-8")), k
    for r in ROWS:
        assert (r["before"] == "unknown") == (r["basis"] == "")
    assert {r["before"] for r in ROWS if r["group"] == "separation" and not r["scored"]} == {"no"}
    for k, g in fr.GROUPS.items():
        text = flat((ROOT / g["doc"]).read_text(encoding="utf-8"))
        assert "verdict" not in g or g["verdict"][1] in text, k


def test_middle_and_spread_by_sorting():
    g = next(x for x in fr.groups(ROWS) if x["key"] == "zoned_flux")
    x = sorted(r["predicted"] / r["measured"] for r in ROWS if r["group"] == "zoned_flux")
    assert g["median"] == pytest.approx((x[5] + x[6]) / 2) and g["within"] == pytest.approx(sum(0.8 <= v <= 1.2 for v in x) / 12)
    film = next(x for x in fr.groups(ROWS) if x["key"] == "film_cstar")
    assert film["no_ratio"] == 2 and "median" not in film


def test_by_hand():
    for c in fr.checks():
        assert c["ratio"] == pytest.approx(1, abs=1e-3), c
    # the report's number and the constant typed here: 11.30 Btu/(in2 s) at the throat in test 156 after the film was shut off
    r = next(r for r in ROWS if r["fire"] == "test 156" and r["detail"] == "circuit D-1")
    assert r["measured"] == pytest.approx(11.30 * 1.63534, rel=1e-4)
    # wall mixture: the ratio printed in the figure of the report
    assert next(r for r in ROWS if r["group"] == "zoned_flux")["measured"] == 0.23


def test_no_data_of_other_teams():
    text = json.dumps(fr.result()).lower()
    for team in ("kepler", "leeds", "lura", "sulre", "susf", "ipsa"):
        assert team not in text


def test_command_line_and_server(tmp_path, capsys):
    from bsep_sim.cli import main
    from bsep_sim.server import tier3
    assert main(["fires", "--csv", str(tmp_path / "f.csv"), "--png", str(tmp_path / "f.png")]) == 0
    out = capsys.readouterr().out
    assert "Coolant temperature rise" in out and "Fails" in out
    rows = list(csv.DictReader(io.StringIO((tmp_path / "f.csv").read_text(encoding="utf-8"))))
    assert len(rows) == len(ROWS) and rows[0]["says_so"] == "tools/validate_bartz_aerojet.py" and (tmp_path / "f.png").stat().st_size > 10_000
    assert main(["fires", "--group", "eta_cstar"]) == 0 and "1.402" in capsys.readouterr().out
    d = tier3.TASKS["fires"](None, {}, None)
    assert len(d["rows"]) == len(ROWS) and json.dumps(d, allow_nan=False)
