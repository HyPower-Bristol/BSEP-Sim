"""Gas at the wall from the element layout (injector/wall_mixture.py, docs/models/injector-wall-mixture.md)."""
import csv
import importlib.util
import json
from pathlib import Path

import pytest

from bsep_sim.engine import analysis
from bsep_sim.injector import design, wall_mixture as wm
from test_injector_geometry import _config

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(_config().model_copy(update=dict(losses=None, structures=None, transient=None)))


def _run(res, **layout):
    inj = type(res.config.injector)(**{**res.config.injector.model_dump(), "layout": layout or None})
    return wm.analyse(res, design.size(res, inj), inj)


RINGS = [dict(n=1, radius=0.0), dict(n=5, radius=20e-3)]


def test_ring_mixture_ratios_by_hand(res):
    d = _run(res, rings=[RINGS[0], dict(RINGS[1], fuel_scale=1.2)])
    of = res.config.operating.of
    assert [r["of"] for r in d["rings"]] == pytest.approx([of * 7 / 6, of * 35 / 36])
    assert sum(r["fuel_share"] for r in d["rings"]) == pytest.approx(1) == sum(r["ox_share"] for r in d["rings"])
    assert any("different element flows" in f for f in d["flags"])
    json.dumps(d, allow_nan=False)


def test_equal_rings_change_nothing(res):
    d = _run(res, rings=RINGS)
    for w in d["wall"]:
        assert w["of"] == pytest.approx(d["of"]) and len(w["walls"]) == 3
        for s in w["walls"]:
            assert s["q_over_mixed"] == pytest.approx(1, abs=1e-9) and s["T_wall_K"] == pytest.approx(s["T_wall_mixed_K"])


def test_fuel_rich_edge_cools_the_wall_and_ox_rich_edge_heats_it(res):
    """The demo engine runs fuel-rich, so more fuel at the edge is cooler and more oxidiser is hotter."""
    cool = _run(res, rings=[RINGS[0], dict(RINGS[1], fuel_scale=1.5)])["wall"][0]
    hot = _run(res, rings=[RINGS[0], dict(RINGS[1], ox_scale=1.5)])["wall"][0]
    for c, h in zip(cool["walls"], hot["walls"]):
        assert c["T_wall_K"] < c["T_wall_mixed_K"] < h["T_wall_K"] and c["q_over_mixed"] < 1 < h["q_over_mixed"]


def test_mixing_efficiency_puts_the_fuel_rich_stream_at_the_wall(res):
    d = _run(res, rings=RINGS, mixing_efficiency=0.8)
    by = {w["name"]: w for w in d["wall"]}
    assert by["fuel-rich stream"]["of"] == pytest.approx(0.8 * d["of"]) and by["ox-rich stream"]["of"] == pytest.approx(d["of"] / 0.8)
    assert [w["name"] for w in d["wall"] if w["at_wall"]] == ["fuel-rich stream"]


def test_wall_temperature_by_hand():
    """q 10 MW/m2, wall 1000 K, gas 3000 K, coolant 400 K: h 5000, resistance 6e-5. New gas at 2500 K with 0.9 of h:
    4500 x 2100 / (1 + 4500 x 6e-5) = 7.4409 MW/m2 and 846.5 K."""
    q, t = wm.wall_temperature(10e6, 1000.0, 3000.0, 400.0, 0.9, 2500.0)
    assert q == pytest.approx(7.4409e6, rel=1e-4) and t == pytest.approx(846.46, abs=0.01)


def test_wrong_ring_count_is_reported(res):
    d = _run(res, rings=[dict(n=5, radius=20e-3)])
    assert d["wall"] is None and "element count" in d["flags"][0]


def test_held_test_is_reproduced():
    """The scored rows are what the code gives now, and the errors are those stated in the docs page."""
    spec = importlib.util.spec_from_file_location("validate_wall_mixture", ROOT / "tools/validate_wall_mixture.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    now = tool.rows()
    with open(tool.OUT, encoding="utf-8") as f:
        held = list(csv.DictReader(f))
    assert len(now) == len(held) == 12
    for a, b in zip(now, held):
        assert a["ratio_pred"] == pytest.approx(float(b["ratio_pred"]), abs=1e-3)
    means = {pc: sum(r["error"] for r in now if r["Pc_MPa"] == pc) / 4 for pc in (4.14, 8.3, 13.8)}
    assert means == pytest.approx({4.14: 0.23, 8.3: -0.02, 13.8: -0.06}, abs=0.006)


def test_server_and_cli_give_it(tmp_path, capsys):
    import yaml

    from bsep_sim import cli
    from bsep_sim.server import tier3
    cfg = _config()
    d = tier3.TASKS["injector"](cfg, {}, tier3.Ctx())
    assert d["wall_gas"]["wall"][0]["of"] == pytest.approx(cfg.operating.of)
    path = tmp_path / "e.yaml"
    path.write_text(yaml.safe_dump(cfg.model_dump(mode="json")), encoding="utf-8")
    assert not cli.main(["injector", str(path), "-o", str(tmp_path / "o.json")])
    assert "gas at the wall" in capsys.readouterr().out
