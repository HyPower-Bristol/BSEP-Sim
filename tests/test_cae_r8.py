# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE round 8: mass and volume card, thermocouple planning, transient profile option, wiki links, and the transient_profile ramp/ael/stress additions."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAE = ROOT / "bsep_sim" / "web" / "cae"
NEW = ("r8_mass.js", "r8_tc.js", "r8_profile.js")


def _js(n):
    return (CAE / "js" / n).read_text(encoding="utf-8")


def test_new_and_changed_js_parses_and_is_loaded():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    for n in NEW + ("cases.js", "fix5.js", "st_make.js", "stages2.js", "test_plan.js", "st_structure.js", "state.js", "test_mode.js"):
        subprocess.run([node, "--check", str(CAE / "js" / n)], check=True)
    subprocess.run([node, "--check", str(ROOT / "bsep_sim/web/js/wikimap.js")], check=True)
    html = (CAE / "index.html").read_text(encoding="utf-8")
    for n in NEW:
        assert f"/cae/js/{n}" in html
    assert "/cae/css/r8.css" in html


def test_wiki_ids_resolve_to_docs_anchors():
    src = (ROOT / "bsep_sim/web/js/wikimap.js").read_text(encoding="utf-8")
    for k in ("mass-volumes", "mass-trapped", "mass-purge", "mass-fill", "thermocouple", "tc-placement", "tc-model", "tc-inverse", "tc-lag", "profile-table"):
        assert f"'{k}': [" in src, k
    for f, ids in (("mass-volumes.md", ("mass-trapped", "mass-purge", "mass-fill")), ("thermocouple.md", ("tc-model",))):
        t = (ROOT / "docs/models" / f).read_text(encoding="utf-8")
        for i in ids:
            assert f'<a id="{i}"></a>' in t


def test_tree_and_cards_are_wired():
    assert "sec-mass" in _js("state.js") and "Thermocouple planning" in _js("state.js")
    assert "id=\"massBox\"" in _js("st_make.js") and "id=\"tcCool\"" in _js("stages2.js") and "id=\"tcT3\"" in _js("test_plan.js")
    assert "'T1.6', 'Profile', 'sec-prof'" in _js("test_mode.js")
    plan = _js("test_plan.js")
    assert "t3Trap" in plan and "C.massR8.trapped()" in plan


def test_tau_has_no_default_and_purge_inputs_are_blank():
    tc = _js("r8_tc.js")
    assert "tau: ''" in tc and "Tau has no default" in tc and "placeholder=\"required\"" in tc
    m = _js("r8_mass.js")
    assert "mdot: null, p: null" in m and "No stand value is assumed" in m


def test_profile_never_sends_a_path_of_the_design_file():
    """A table goes as text. A recorded fire goes by its place in the data folder, and the server refuses any other."""
    p = _js("r8_profile.js")
    assert "csv: s.csv" in p and "FileReader" in p and "readAsText" in p
    assert "table_file" not in p and not re.search(r"ael_file\s*:", p)
    assert set(re.findall(r"\{ path: ([\w.]+)", p)) == {"r.path"} and "engine.run('transient_profile', { recorded: rec })" in p
    from bsep_sim.server import inputs, sim_extra
    for bad in ("/etc/hosts.csv", "../secret.csv", "configs/demo_3kN_40bar.yaml", "data/../README.md", "data/uploads/none.h5"):
        with pytest.raises(inputs.InputError, match="inside the data folder"):
            sim_extra.TASKS["transient_profile"](None, dict(recorded=dict(path=bad, channels=dict(pc="a"), map=dict(time="t", channels=dict(pc=dict(column="p", unit="bar(a)"))))), None)
    c = _js("cases.js")
    assert "transient_profile" in c and "cs.params()" in c


def test_transient_profile_ramp_and_error_paths():
    from bsep_sim.engine import io
    from bsep_sim.server import inputs, sim_extra

    class Ctx:
        def progress(self, *a):
            pass

    cfg = io.load(str(ROOT / "configs/demo_3kN_40bar.yaml"))
    out = sim_extra.transient_profile(cfg, {"csv": "t,pc\n0,0\n1,1\n2,1\n"}, Ctx())
    assert out["columns"]["pc"] == [0.0, 1.0, 1.0] and "run" not in out
    with pytest.raises(inputs.InputError):
        sim_extra.transient_profile(cfg, {"profile": "bogus"}, Ctx())
    with pytest.raises(inputs.InputError):
        sim_extra.transient_profile(cfg, {"profile": "ramp", "run": True, "n_stations": 2}, Ctx())
    nofile = cfg.model_copy(update=dict(transient=cfg.transient.model_copy(update=dict(ael_file=None))))
    with pytest.raises(ValueError, match="AEL file"):
        sim_extra.transient_profile(nofile, {"profile": "ael", "run": True}, Ctx())
