# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Small faults of the app: names with spaces (issue 126), bounds of the design file (issue 133)."""
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from bsep_sim.engine.config import EngineConfig
from bsep_sim.server import inputs, store

ROOT = Path(__file__).resolve().parents[1]
DEMO = yaml.safe_load((ROOT / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))


def test_a_name_with_spaces_is_kept_as_it_is(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, "DESIGNS", tmp_path)
    monkeypatch.setattr(store, "DESIGNS", tmp_path)
    for n in ("my engine 2", "my_engine 2"):
        assert inputs.safe_child(tmp_path, n).name == n + ".yaml"
    for n in (" engine", "engine ", "a/b", "../a", "engine.", "", "a\n"):
        with pytest.raises(inputs.InputError):
            inputs.safe_name(n)
    js = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    label = js[js.index("const cmpLabel"):].split("\n")[0]
    assert "replace(/_/g" not in label      # "my_engine" and "my engine" are two designs


def changed(**kw):
    d = yaml.safe_load(yaml.safe_dump(DEMO))
    for k, v in kw.items():
        (d["chamber"] if k == "r1_over_rt" else d["cooling"][0] if isinstance(d["cooling"], list) else d["cooling"])[k] = v
    return EngineConfig.model_validate(d)


@pytest.mark.parametrize("patch,word", [(dict(r1_over_rt=0), "greater than 0"), (dict(n_channels=1), "greater than or equal to 2"), (dict(x_from="exit", x_to="injector"), "downstream of x_to"),
                                        (dict(x_from=0.02, x_to=-0.05), "downstream of x_to"), (dict(x_from="throat", x_to="injector"), "downstream of x_to")])
def test_the_design_file_refuses_what_failed_later_or_was_swapped(patch, word):
    with pytest.raises(ValidationError, match=word):
        changed(**patch)


def test_a_jacket_over_part_of_the_engine_is_still_accepted():
    for span in (("injector", "throat"), ("throat", "exit"), (-0.05, 0.02), (-0.05, "exit")):
        changed(x_from=span[0], x_to=span[1])


def test_a_value_that_does_not_exist_is_never_printed_as_nan(tmp_path, capsys):
    """Issue 134: n/a in printed tables, an empty cell in CSV files, null in JSON."""
    import json

    from bsep_sim import cli
    from bsep_sim.textio import no_nan
    nan = float("nan")
    cli._table([dict(z_m=30000.0, separated=nan)])
    cli._print_kv(dict(min_life=nan, T_wg_max=1164.0))
    said = capsys.readouterr().out
    assert "nan" not in said.lower() and said.count("n/a") == 2 and "1164" in said
    cli._write_csv(tmp_path / "a.csv", [dict(z_m=0.0, pe_over_psep=2.7), dict(z_m=30000.0, pe_over_psep=nan)])
    assert (tmp_path / "a.csv").read_text(encoding="utf-8").splitlines() == ["z_m,pe_over_psep", "0.0,2.7", "30000.0,"]
    assert json.dumps(no_nan(dict(a=nan, b=[1.0, nan], c=dict(d=nan))), allow_nan=False) == '{"a": null, "b": [1.0, null], "c": {"d": null}}'


def test_a_run_of_a_liner_without_life_data_writes_no_nan(tmp_path):
    from bsep_sim.engine import analysis, io
    d = yaml.safe_load(yaml.safe_dump(DEMO))
    d["liner"] = "Haynes282_wrought_twostepaged"
    res = analysis.analyze(EngineConfig.model_validate(d))
    io.write_run(res, tmp_path)
    assert res.summary["min_life"] != res.summary["min_life"]      # no life data for this liner
    for f in ("summary.json", "stations.csv"):
        assert "nan" not in (tmp_path / f).read_text(encoding="utf-8").lower(), f
