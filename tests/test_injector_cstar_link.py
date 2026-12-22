"""c* efficiency input against reported values and the prediction (injector/cstar_link.py, docs/models/injector-cstar-link.md)."""
import json

import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.injector import cstar_link, efficiency, types
from test_injector_geometry import _config as swirl_config
from test_injector_types import _config


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(swirl_config())


def test_mixing_efficiency_by_hand():
    """c* = 1800 - 160 (OF - 1.6)^2, OF 1.6, E_m 0.8: streams at 1.28 and 2.0, share 2.28/(1.8 x 2.6) = 0.4872,
    c* 1783.62 and 1774.40, mean 1778.89, efficiency 0.98827."""
    def cstar(of):
        return 1800.0 - 160.0 * (of - 1.6) ** 2
    assert cstar_link.mixing_for(0.98827, 1.6, cstar) == pytest.approx(0.8, abs=1e-3)
    assert cstar_link.mixing_for(1.0, 1.6, cstar) == 1.0
    assert cstar_link.mixing_for(0.2, 1.6, lambda of: 1800.0) is None       # a flat c* has no mixing loss to find


def test_bi_swirl_shows_the_prediction_with_its_failed_test(res):
    d = cstar_link.compare(res)
    json.dumps(d, allow_nan=False)
    t = d["model"]["held_test"]
    assert d["eta_input"] == res.config.operating.eta_cstar and d["model"]["eta_cstar"] > d["eta_input"]
    assert t["n"] == 2 and t["over_low_points"] > 20                         # the scored E4 fires
    assert any("FAILS" in f for f in d["flags"])
    e4 = d["literature"]["records"][0]
    assert e4["low"] == pytest.approx(0.699, abs=1e-3) and e4["high"] == pytest.approx(0.729, abs=1e-3)
    assert res.config.operating.eta_cstar == swirl_config().operating.eta_cstar        # the input is not touched


def test_other_types_have_no_prediction(res):
    d = cstar_link.compare(res, _config("pintle").injector)
    assert d["model"] is None and "coax_swirl" in d["model_missing"]
    assert (d["literature"]["low"], d["literature"]["high"]) == (0.83, 0.95)
    d = cstar_link.compare(res, _config("showerhead").injector)
    assert d["literature"] is None and any("no held source" in f for f in d["flags"])


def test_supercritical_fuel_is_named_and_not_a_crash():
    d = cstar_link.compare(analysis.analyze(swirl_config("example_1kN_50bar")))
    assert d["model"] is None and "critical temperature" in d["model_missing"] and d["mixing_efficiency_for_input"] < 1


def test_records_name_known_types():
    assert {t for r in efficiency.RECORDS for t in r.types} <= set(types.NAMES)
    assert all(0 < r.eta_low <= r.eta_high for r in efficiency.RECORDS)


def test_input_above_every_report_is_flagged(res):
    o = res.config.operating.model_copy(update=dict(eta_cstar=0.99))
    high = _config("pintle").model_copy(update=dict(operating=o))
    res2 = analysis.analyze(high)
    assert any("above every value reported" in f for f in cstar_link.compare(res2)["flags"])


def test_server_task_and_cli(tmp_path, capsys):
    from bsep_sim import cli
    from bsep_sim.server import tier3
    cfg = _config("like_doublet")
    d = tier3.TASKS["injector_cstar"](cfg, {}, tier3.Ctx())
    assert d["task"] == "injector_cstar" and d["literature"]["high"] == pytest.approx(0.956)
    path = tmp_path / "e.yaml"
    path.write_text(yaml.safe_dump(cfg.model_dump(mode="json")), encoding="utf-8")
    assert not cli.main(["injector", str(path), "--cstar", "-o", str(tmp_path / "o.json")])
    assert "c* efficiency: input" in capsys.readouterr().out
    assert json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["4"]["cstar"]["kind"] == "like_doublet"
