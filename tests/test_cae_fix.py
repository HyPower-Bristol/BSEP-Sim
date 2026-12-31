# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim/CAE round 5 (independent review 5): one test per fix where it can run without a browser."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
FIXJS = ROOT / "bsep_sim" / "web" / "cae" / "js" / "fix5.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")


def _js(expr):
    code = f"const F=require({json.dumps(str(FIXJS))});console.log(JSON.stringify({expr}))"
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[:400]
    return json.loads(r.stdout)


def test_use_design_writes_only_study_variables():
    design = {"cooling": [{"wall": {"throat": 0.0009}, "n_channels": 9}], "gas_side": {"roughness": 1, "coating": "x"}, "transient": {"a": 1}, "chamber": {"r_t": 1}}
    patch = _js(f"F.studyPatch({json.dumps(design)}, ['cooling.0.wall.throat','cooling.0.n_channels'])")
    assert patch == {"cooling.0.wall.throat": 0.0009, "cooling.0.n_channels": 9}
    cfg = {"cooling": [{"wall": {"throat": 0.0008}, "n_channels": 9}]}
    assert _js(f"F.changed({json.dumps(cfg)}, {json.dumps(patch)})") == {"cooling.0.wall.throat": 0.0009}


def test_unknown_field_patch_is_refused_naming_the_field():
    """/api/validate applies the patch with inputs.apply_patch and checks it with inputs.validate; the same two calls, in process."""
    from bsep_sim.server import inputs, store
    base = store.get_preset("demo_3kN_40bar")
    cfg, errs = inputs.validate(inputs.apply_patch(base, {"gas_side.bogus_field": 1}))
    assert cfg is None and any("gas_side.bogus_field" in e["path"] and "unknown field" in e["message"] for e in errs)
    cfg, errs = inputs.validate(inputs.apply_patch(base, {"cooling.0.wall.throat": 0.0009}))
    assert cfg is not None, errs


def test_isp_chain_never_labels_partial_as_delivered():
    perf = dict(eta_cstar=0.94, isp_sl=260.29, isp_sl_div=259.35)
    part = _js(f"F.ispChain({json.dumps(perf)}, null)")
    assert part["delivered"] is None and not part["full"] and part["items"][-1]["l"] != "Delivered" and "only" in part["items"][-1]["l"]
    full = _js(f"F.ispChain({json.dumps(perf)}, {json.dumps(dict(isp_sl_delivered=254.87, d_isp_bl=3.62, d_isp_kin=0.86))})")
    assert full["delivered"] == 254.87 and full["items"][-1]["l"] == "Delivered"
    assert abs(full["items"][0]["v"] - 276.9) < 0.1


def test_every_fail_names_limit_value_and_required():
    t1 = dict(limits=[], within_limits=False, limit_defs=dict(T_wg_max=dict(max=1255.0)), perf={},
              circuits=[dict(printability=dict(checks=[dict(name="rib_min", label="Rib", value=0.00062, min=0.0008, max=None, unit="m", ok=False)], problems=[]))])
    t2 = dict(summary=dict(T_wg_max=1262.0, fuel_p_margin=1e5))
    r = _js(f"F.reasons({json.dumps(dict(t1=t1, t2=t2))})")
    assert any(x["text"] == "Rib 0.62 mm < 0.80 mm print limit" for x in r["make"])
    assert any(x["text"] == "Hot wall 1,262 K > 1,255 K limit" for x in r["cooling"])
    # a limit of another stage is said there and does not turn Combustion red. One that no stage names does
    assert "combustion" not in r
    assert _js(f"F.reasons({json.dumps(dict(t1=dict(within_limits=False, limits=[], perf={}, circuits=[])))})")["combustion"][0]["st"] == "fail"
    # GRCop-84: two failing margins make Structure fail
    sv = dict(assessed=True, min_MS_proof=-0.46, min_MS_burst=-0.49)
    r = _js(f"F.reasons({json.dumps(dict(surv=sv))})")
    assert [x["st"] for x in r["structure"]] == ["fail", "fail"]


def test_state_stage_takes_worst_row():
    S = ROOT / "bsep_sim" / "web" / "cae" / "js" / "state.js"
    code = f"""const S=require({json.dumps(str(S))});
const m={{cfg:{{liner:'IN718',cooling:[{{coolant:'IPA',n_channels:9}}],operating:{{}},chamber:{{eps:9}},injector:{{}},feed:{{}}}},valid:{{ok:true}},t1:{{within_limits:true,limits:[]}},t2:{{summary:{{T_wg_max:1}}}},stress:{{summary:{{min_sf_yield:1.2}}}},ran:{{}},sig:{{}},materials:[],
reasons:{{structure:[{{st:'fail',text:'Proof margin -0.46 < 0'}},{{st:'warn',text:'x'}}]}}}};
const o=S.computeState(m);console.log(JSON.stringify([o.stages.structure.status,o.stages.structure.why]));
m.cfg.cooling=null;const p=S.computeState(m);console.log(JSON.stringify([p.stages.cooling.status,p.stages.cooling.word]));"""
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, encoding="utf-8")
    a, b = r.stdout.strip().splitlines()
    assert json.loads(a) == ["fail", "Proof margin -0.46 < 0"]
    assert json.loads(b) == ["off", "Not cooled"]


def test_bad_numbers_are_refused_and_errors_are_plain():
    for txt in ("abc", "-5", "", "60.5.5"):
        assert not _js(f"F.checkNumber({json.dumps(txt)}, {{positive:true}})")["ok"]
    assert not _js("F.checkNumber('1e99',{hi:400})")["ok"]
    assert _js("F.checkNumber('60',{positive:true})")["ok"]
    assert "ValueError" not in _js("F.plain('ValueError: jacket cannot pass the flow with inlet <= Pc-req + 300 bar: IPA table covers 10-150 bar, got 392.0 bar')")
    assert "domain" not in _js("F.plain('Math domain error')").lower().replace("outside what", "")


def test_channel_profile_edit_sets_the_plateau():
    st = dict(chamber=3e-3, throat=1.5e-3, exit=3e-3, points=[[-40, 3e-3], [-2.7, 3e-3], [-1.5, 1.5e-3], [0.4, 1.5e-3], [1.6, 3e-3]])
    pts = _js(f"F.station.set({json.dumps(st)}, 'throat', 0.0016)")
    assert [p[1] for p in pts] == [3e-3, 3e-3, 1.6e-3, 1.6e-3, 3e-3]
    assert _js(f"F.station.get({json.dumps(st)}, 'throat')") == 1.5e-3


def test_new_engine_dialog_route_and_refusals():
    from bsep_sim.server import cae_fix, inputs
    c = cae_fix.new_engine(dict(oxidizer="N2O", fuel="ETHANOL", thrust_N=1500, pc_bar=25, of=4.0, cooled=False))
    assert "cooling" not in c and c["operating"]["oxidizer"] == "N2O" and c["name"].startswith("new_")
    cfg, errs = inputs.validate(c)
    assert cfg is not None, errs
    assert cae_fix.new_engine(dict(oxidizer="LOX", fuel="IPA", thrust_N=3000, pc_bar=40, of=1.4, cooled=True))["cooling"]
    for bad in (dict(thrust_N=-1), dict(pc_bar=1e9), dict(of="x")):
        with pytest.raises(inputs.InputError):
            cae_fix.new_engine(dict(dict(oxidizer="LOX", fuel="IPA", thrust_N=2000, pc_bar=30, of=1.5), **bad))
    with pytest.raises(inputs.InputError):
        cae_fix.new_engine(dict(oxidizer="LOX", fuel="ETHANOL", thrust_N=2000, pc_bar=30, of=1.5))


def test_files_are_linked_and_page_scrolls():
    t = (ROOT / "bsep_sim" / "web" / "cae" / "index.html").read_text(encoding="utf-8")
    assert "js/fix5.js" in t and "css/fix5.css" in t and 'id="foot"' in t
    css = (ROOT / "bsep_sim" / "web" / "cae" / "css" / "fix5.css").read_text(encoding="utf-8")
    assert "html{height:auto;overflow:auto}" in css and ".foot{position:sticky;bottom:0" in css


def test_new_engine_route_is_registered_and_answers():
    from fastapi.testclient import TestClient
    from bsep_sim.server.app import create_app
    with TestClient(create_app(workers=1)) as c:
        r = c.post("/api/cae/new_engine", json=dict(name="zz", oxidizer="N2O", fuel="ETHANOL", thrust_N=1500, pc_bar=25, of=3.0, cooled=False))
        assert r.status_code == 200 and r.json()["config"]["name"] == "zz", r.text
        r = c.post("/api/cae/new_engine", json=dict(name="zz", oxidizer="N2O", fuel="ETHANOL", thrust_N=-5, pc_bar=25, of=3.0))
        assert r.status_code == 422 and r.json()["error"]["errors"][0]["path"] == "thrust_N"


def test_altitude_chart_is_drawn_in_the_unit_of_its_axis():
    """The altitude sweep gives metres and the axis of the chart says km, so 40,000 m has to be drawn at 40."""
    import inspect
    from bsep_sim.optimise import sweeps
    assert "np.linspace(0.0, 40e3" in inspect.getsource(sweeps.sweep_altitude)
    src = (ROOT / "bsep_sim/web/cae/js/stages.js").read_text(encoding="utf-8")
    call = next(line for line in src.splitlines() if "'#ch-alt', ta" in line)
    series = src[src.index("function sweepSeries"):src.index("C.sweepSeries =")]
    swc = re.search(r"\n    swc\(.*?\n    \}", src, re.S)[0]
    code = """const isNum=v=>typeof v==='number',fmt=String,kd=(q,v)=>v,ku=()=>'',SCOL=['a'],engine={cfg:{name:'d'}},q=()=>({}),emptyMsg=()=>'',busyNote=()=>'',H=String;
let got;const C={chart:(h,o)=>{got=o}};const ta={d:{axes:[{key:'alt'}],rows:[{alt:0,pc_bar:40,isp_amb_eff:1},{alt:40000,pc_bar:40,isp_amb_eff:2}],current:{alt:20000,isp_amb_eff:1.5}}};
""" + series + "const o={" + swc + "};o.go=function(){" + call + "\n};o.go();console.log(JSON.stringify([got.series[0].x,got.marks[0].x,got.xlab]));"
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[:600]
    assert json.loads(r.stdout) == [[0, 40], 20, "altitude, km"]


def test_a_refused_design_is_noted_on_an_open_result_page():
    """The page was drawn before the refusal, so the note may not wait for a redraw. tests/ui (Refused) opens every result page."""
    code = f"""globalThis.window = undefined; const F = require({json.dumps(str(ROOT / "bsep_sim/web/cae/js/fix5.js"))});
console.log(JSON.stringify([{{t1: 1, t2: 1}}, {{blocked: 1, invalid: 'Contraction ratio: Input should be greater than 1', t1: 0, t2: 0}}, {{error: 'too hot', t1: 0, t2: 0}},
  {{error: 'too hot', t1: 1, t2: 0}}, {{error: null, t1: 0, t2: 0}}].map(F.refusal)));"""
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[:600]
    none, invalid, refused, cooling, running = json.loads(r.stdout)
    assert none == running == "" and "Contraction ratio" in invalid and refused.startswith("The design cannot be worked out") and cooling.startswith("The cooling march has no result")
    assert all("last good design" in t for t in (invalid, refused, cooling))
    main = (ROOT / "bsep_sim/web/cae/js/main.js").read_text(encoding="utf-8")
    refresh = main[main.index("const refresh = "):main.index("C.noteChange")]
    assert "if (A.emb) C.natNote();" in refresh and "C.natMount(); C.natNote();" in main
    assert "engine.on('validation', () => C.pageRefresh())" in main and re.search(r"engine\.on\('servererror'.*C\.pageRefresh\(true\)", main)


def test_a_datasheet_built_before_a_change_says_that_it_is_old():
    """After a change of the mixture ratio the page kept `inside by 91.5 K` of the old design, without a word."""
    d = dict(created="2026-12-23 11:29 UTC")
    said = _js(f"F.oldSheet({json.dumps(dict(d=d, old=True))})")
    assert "This sheet is old" in said and d["created"] in said and "Build it again" in said
    assert _js(f"[F.oldSheet({json.dumps(dict(d=d))}), F.oldSheet(null), F.oldSheet({json.dumps(dict(old=True, d=None))})]") == [None, None, None]
    page = (ROOT / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    assert "CAE_FIX.oldSheet(t)" in page[page.index("const pgDatasheet"):page.index("const pgReport")]


def test_no_strength_data_is_not_a_failure():
    """A metal without strength data was never assessed: amber and NOT CHECKED. A wall outside the tables of its metal still fails."""
    none = "Structures: no data for E, yield for liner GRCop42_LPBF_HIP: structures not assessed (the thermal result does not need them)"
    hot = "Structures: no allowable data (T = 1300 K outside the table span 293-1255 K); design outside the material tables"
    S = json.dumps(str(ROOT / "bsep_sim" / "web" / "cae" / "js" / "state.js"))
    for flag, state in ((none, "warn"), (none.replace("Structures", "STRUCTURES"), "warn"), (hot, "fail")):
        stress = dict(summary=dict(structures_ok=0), flags=[flag])
        rows = [r for r in _js(f"F.reasons({json.dumps(dict(stress=stress))})")["structure"] if "all screen" in r["text"]]
        assert [r["st"] for r in rows] == [state]
        assert ("NOT CHECKED: no data are held for the modulus, yield strength of GRCop42 LPBF HIP" in rows[0]["text"]) == (state == "warn")
        m = dict(cfg=dict(cooling=[dict(coolant="IPA", n_channels=9)], operating={}, chamber=dict(eps=9)), valid=dict(ok=True), t1=dict(within_limits=True, limits=[]),
                 t2=dict(summary=dict(T_wg_max=1)), stress=stress, ran={}, sig={}, materials=[], reasons={})
        assert _js(f"require({S}).computeState({json.dumps(m)}).stages.structure.status") == state
