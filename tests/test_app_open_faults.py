"""Small faults of the app that can come back: chart labels on curves, the words of a failed solve, the 2-D note of the hot wall margin,
the ranges listed before a run."""
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from bsep_sim.engine.config import EngineConfig
from bsep_sim.server import wiring

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "bsep_sim" / "web" / "cae" / "js"
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")


def _node(script: str) -> None:
    r = subprocess.run(["node", "-e", script, str(JS)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr


@needs_node
def test_a_chart_label_takes_a_place_clear_of_the_lines():
    _node("""
const assert = require('assert'), fs = require('fs'), w = { CAE: { A: {} } };
new Function('CAE', fs.readFileSync(process.argv[1] + '/chart.js', 'utf8'))(w.CAE);
const spot = w.CAE.clearSpot, places = [[100, 50, 'end'], [10, 50, 'start'], [10, 90, 'start']];
assert.strictEqual(spot([], 40, places), places[0]);
assert.strictEqual(spot([[[60, 45], [120, 45]]], 40, places), places[1]);
assert.strictEqual(spot([[[0, 45], [120, 45]]], 40, places), places[2]);
assert.strictEqual(spot([[[0, 45], null, [120, 45]]], 40, places), places[0]);      // a gap in a line is not a line
""")


@needs_node
def test_a_failed_solve_names_the_input_as_the_page_does():
    _node("""
const assert = require('assert'), F = require(process.argv[1] + '/fix5.js'), bar = v => (v / 1e5).toFixed(1) + ' bar';
assert.strictEqual(F.solveWhy('quantities: 500 is not reached for operating.pc between 3e+06 and 5e+06', 'operating.pc', 'Chamber pressure', bar),
  '500 is not reached for Chamber pressure between 30.0 bar and 50.0 bar');
assert.strictEqual(F.solveWhy("the analysis failed at {'operating.pc': np.float64(4000000.0)}: too large", 'operating.pc', 'Chamber pressure', bar),
  'the analysis failed at Chamber pressure = 40.0 bar: too large');
assert.strictEqual(F.solveWhy("Quantities: the analysis failed at {'cooling.0.helix_deg': np.float64(80.0)}: ValidationError: cooling.0.helix_deg: too large", 'cooling.0.helix_deg', 'Helix'),
  'the analysis failed at Helix = 80.0: Helix: too large');
""")


@needs_node
def test_the_hot_wall_margin_says_when_it_is_judged_on_the_2d_section():
    _node("""
const assert = require('assert'), src = require('fs').readFileSync(process.argv[1] + '/fix5.js', 'utf8');
const C = {}, kd = (k, v) => String(v), ku = () => 'K', engine = { s: {} };
const lines = src.split('\\n').filter(l => /^\\s*C\\.wallMargin(Row)? =/.test(l));
assert.strictEqual(lines.length, 2);
new Function('C', 'kd', 'ku', 'engine', lines.join('\\n'))(C, kd, ku, engine);
C.limitK = () => 1255; C.wallT = t => t.T;
for (const [n, said] of [[120, true], [0, false]]) {
  engine.s.t2 = { T: 1191, summary: { wall_judged_solved: n } };
  assert.strictEqual(C.wallMarginRow(C.wallMargin())[0].includes('judged on the 2-D section'), said);
}
for (const [T, said] of [[1327, true], [1298, false]]) {          // over the limit: the section, or the run where that is hotter
  engine.s.t2 = { T, summary: { wall_judged_solved: 1, T_wg_max: 1298 } };
  assert.strictEqual(C.wallMarginRow(C.wallMargin())[0].includes('judged on the 2-D section'), said);
}
""")


def test_the_stated_ranges_are_listed_before_a_run():
    cfg = EngineConfig(**yaml.safe_load((ROOT / "configs" / "demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
    r = wiring.global_sensitivity(cfg, {"list": True}, None)                  # no context: nothing is run
    assert r["inputs"] and all(i["source"] and i["lo"] < i["hi"] for i in r["inputs"])
    assert {n for n, why in r["held"]} >= {"pc", "of"}


def test_a_missing_value_with_no_box_is_named_in_words_and_trunnions_have_the_pin_clamp_box():
    web = ROOT / "bsep_sim" / "web" / "cae" / "js"
    assert "C.cap(k.split" not in (web / "body.js").read_text(encoding="utf-8")      # C.cap makes the head of a card
    assert "trunnion: LOADS + 'pin_clamp " in (web / "mounts.js").read_text(encoding="utf-8")
