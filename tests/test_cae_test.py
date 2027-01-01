# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CAE Test mode server side: frozen copies with a SHA-256 hash, the Calibration inbox, stand limits and safety items."""
import json
import re
from pathlib import Path

import pytest

from bsep_sim.engine.hardware import FUEL_HOLD_MIN
from bsep_sim.server import cae_test, inputs

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"


@pytest.fixture()
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, "DATA", tmp_path)
    return tmp_path


def test_freeze_is_hashed_listed_and_idempotent(data):
    cfg = dict(name="demo", operating=dict(pc=6e6))
    a = cae_test.save_frozen(dict(config=cfg, name="demo"))
    assert not a["existing"] and len(a["sha256"]) == 64 and a["file"] == f"demo-{a['sha256'][:16]}.yaml"
    assert (data / "uploads" / "frozen" / a["file"]).is_file()
    assert cae_test.save_frozen(dict(config=cfg, name="demo"))["existing"]
    assert cae_test.save_frozen(dict(config=dict(cfg, name="e6"), name="e6"))["file"] != a["file"]
    assert len(cae_test.list_frozen()["frozen"]) == 2
    g = cae_test.get_frozen(a["file"])
    assert g["config"] == cfg and g["sha256"] == a["sha256"]


def test_as_built_update_keeps_the_hash(data):
    a = cae_test.save_frozen(dict(config=dict(name="x", v=1)))
    u = cae_test.update_frozen(a["file"], dict(as_built=dict(throat_diameter=0.0165), hardware="upload:x"))
    assert u["sha256"] == a["sha256"] and u["as_built"]["throat_diameter"] == 0.0165 and u["hardware"] == "upload:x"


def test_bad_input_is_refused(data):
    with pytest.raises(inputs.InputError):
        cae_test.save_frozen(dict(config={}))
    with pytest.raises(inputs.InputError):
        cae_test.get_frozen("../../etc/passwd")
    with pytest.raises(inputs.InputError):
        cae_test.post_inbox(dict(items=[dict(kind="nope", value=1)]))
    with pytest.raises(inputs.InputError):
        cae_test.post_inbox(dict(items=[dict(kind="eta_cstar", value=-1)]))


def test_inbox_accept_reject_once(data):
    r = cae_test.post_inbox(dict(items=[dict(kind="eta_cstar", value=0.96, label="c* efficiency"), dict(kind="heat_factor", value=0.3)]))["items"]
    assert [i["status"] for i in r] == ["pending", "pending"] and r[0]["uncertainty"] == "UNVALIDATED"
    assert cae_test.decide_inbox(r[0]["id"], "accept")["status"] == "accepted"
    assert cae_test.decide_inbox(r[1]["id"], "reject")["status"] == "rejected"
    with pytest.raises(inputs.InputError):
        cae_test.decide_inbox(r[0]["id"], "reject")
    assert [i["status"] for i in cae_test.inbox()["items"]] == ["accepted", "rejected"]


def test_stand_and_safety_items():
    s = cae_test.stand()
    assert s["stand"]["p_fuel_max"] == pytest.approx(90e5 + 101325) and "AEDN-1904" in s["stand"]["source"]["p_fuel_max"]
    assert s["safety"]["proof_bar_g"] == 135 and s["safety"]["fuel_hold_min_s"] == FUEL_HOLD_MIN == 2
    assert not re.search(r"\d+(\.\d+)? K", " ".join(i["text"] for i in s["safety"]["items"]))          # the heating that a design can take comes from its own prediction
    plan = (JS / "test_plan.js").read_text(encoding="utf-8")
    assert f"const HOLD = {FUEL_HOLD_MIN:g};" in plan and "fuel_lag: HOLD" in plan
    assert any("Never close the fuel jacket" in i["text"] for i in s["safety"]["items"])


def test_test_mode_has_no_iframe_embeds():
    st = (JS / "state.js").read_text(encoding="utf-8")
    assert not re.search(r"T\('T\d', '[^']+', \{ emb", st)
    for n in ("test_mode", "test_fire", "test_plan", "test_after"):
        assert "iframe" not in (JS / f"{n}.js").read_text(encoding="utf-8")


def test_a_design_without_a_cooling_result_is_not_frozen():
    """Channels wider than their pitch have no cooling result. A copy of that design would hold channels of zero width."""
    import yaml
    cfg = yaml.safe_load((Path(__file__).resolve().parents[1] / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    cae_test.check_frozen(cfg)
    bad = json.loads(json.dumps(cfg))
    c = bad["cooling"][0] if isinstance(bad["cooling"], list) else bad["cooling"]
    c["width"]["throat"] = 3.6e-3
    with pytest.raises(inputs.InputError, match="no result"):
        cae_test.check_frozen(bad)
