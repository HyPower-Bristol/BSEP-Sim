# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Faults found by changing every setting through the page, the parts that hold outside a browser."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.engine import analysis as an, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.optimise.macros import apply_macros
from bsep_sim.optimise.sweeps import sweep
from bsep_sim.server import store, tier3
from bsep_sim.server.cae_fix import new_engine
from designs_before import design_path


def test_the_rib_after_a_split_is_the_one_asked_for_where_the_channel_widens():
    """The width of the throat was taken for the whole engine, so wider channels away from it left ribs of less than the minimum."""
    d = EngineConfig.model_validate(store.get_preset("demo_3kN_40bar")).model_dump()
    apply_macros(d, {"split": {"min_rib": 0.8e-3}}, {})
    cfg = EngineConfig.model_validate(d)
    k = cfg.cooling[0]
    con = an.analyze(cfg.model_copy(update=dict(cooling=None, losses=None, structures=None)), run_regen=False).contour
    ch, c = an.build_channels(k, con), np.cos(np.radians(k.helix_deg))
    rib = lambda x: np.pi * (con.radius(x) + ch.wall(x)) * c / k.n_channels - ch.width(x) * c          # noqa: E731
    lo, hi = (v * con.r_t for v in k.split_outside)
    assert min(rib(x) for x in np.linspace(con.x_injector, lo, 300)) == pytest.approx(0.8e-3, abs=2e-6)
    assert min(rib(x) for x in np.linspace(hi, con.x_exit, 300)) == pytest.approx(0.8e-3, abs=2e-6)


def test_the_best_mixture_of_the_design_lies_on_its_own_sweep():
    """Fuel that leaves the jacket hot gives more Isp than fuel from the tank, so the best point lay 3 s below the curve of a methane engine."""
    cfg = EngineConfig.model_validate(new_engine(dict(name="x", fuel="METHANE", oxidizer="LOX", thrust_N=2000, pc_bar=30, of=2.1, cooled=True)))
    best = tier3.run_task("propellant_compare", cfg, dict(pairs=["LOX/METHANE"], own=True))["rows"][0]
    lo, mid, hi = (r["isp_amb_ideal"] for r in sweep(cfg, {"of": [best["of"] - 0.1, best["of"], best["of"] + 0.1]}, [("isp_amb_eff", "max")]).rows)
    assert mid == pytest.approx(best["isp_amb_s"], abs=0.1) and mid > max(lo, hi)


def test_the_face_plate_inputs_have_an_entry_range():
    """A thickness of -7 mm was taken into the design, which could then not be saved."""
    from bsep_sim.server.schema import _range
    assert _range("injector_face.thickness", {"gt": 0, "le": 0.1}) == [1e-4, 0.1]
    assert _range("injector_face.gallery_height", {"gt": 0}) == [1e-4, 0.1] and _range("injector_face.T_limit", {"gt": 0}) == [300.0, 3000.0]


def test_a_goal_that_the_design_cannot_run_is_marked_with_its_reason():
    from starlette.testclient import TestClient

    from bsep_sim.server.app import create_app
    c = TestClient(create_app())
    cfg = c.get("/api/presets/demo_3kN_40bar").json()["config"]
    goals = {m["name"]: m for m in c.post("/api/metrics", json={"config": cfg}).json()["optimiser"]}
    assert goals["isp_ideal_s"]["available"]
    assert not goals["mdot_fuel_margin_kg_s"]["available"] and "mdot_fuel_max" in goals["mdot_fuel_margin_kg_s"]["why"]
    cfg["feed"]["mdot_fuel_max"] = 2.0
    goals = {m["name"]: m for m in c.post("/api/metrics", json={"config": cfg}).json()["optimiser"]}
    assert goals["mdot_fuel_margin_kg_s"]["available"]


def _pair(ox, fuel, **jacket):
    d = new_engine(dict(name="x", fuel=fuel, oxidizer=ox, thrust_N=3000, pc_bar=30, of=3.3, cooled=True))
    d["cooling"][0].update(helix_deg=30, curvature="taylor", **jacket)
    return d


def test_the_hand_checks_run_with_a_coating_and_the_curvature_factor_together():
    """The two together stopped the hand checks with an AttributeError, so the whole cooling run failed."""
    from bsep_sim.validation import handcalc
    res = an.analyze(EngineConfig.model_validate(dict(_pair("N2O", "IPA"), coating=dict(thickness=5e-5, conductivity=1.0))))
    assert len(handcalc._fault_and_coating(res)) == 2


def test_the_integral_gas_side_raises_the_inlet_pressure_of_a_jacket_that_needs_it():
    """Its first guess of the inlet pressure let the pressure fall below zero in a three-pass jacket, which the other gas-side model solves."""
    d = _pair("N2O", "ETHANOL", layout="multi_pass", passes=3)
    k = d["cooling"][0]
    k["n_channels"] = k["n_channels"] // 6 * 6
    res = an.analyze(EngineConfig.model_validate(dict(d, gas_side=dict(model="integral"))))
    assert res.circuits[0]["p_in"] > 1.3 * res.circuits[0]["p_out"]


def test_a_jacket_that_chokes_at_a_low_inlet_pressure_finds_the_one_that_works():
    """The search for the inlet pressure stepped from 116 down to 72 bar, where this methane jacket chokes, and gave up. It works at 90 bar."""
    d = new_engine(dict(name="x", fuel="METHANE", oxidizer="LOX", thrust_N=3000, pc_bar=30, of=2.6, cooled=True))
    d["cooling"][0].update(helix_deg=30, curvature="taylor", roof_overhang_deg=45, roof_shape="parallelogram", roof_helix_at="closeout", build="nozzle_down", ra_kind="areal_filtered",
                           roughness_orientation=dict(curve="kasperovich2021_lsm_opt", mix="ra"))
    d["chamber"].update(divergent="cone", alpha_deg=15)
    d.update(liner="GRCop42_LPBF_HIP", gas_side=dict(d.get("gas_side") or {}, model="integral"))
    c = an.analyze(EngineConfig.model_validate(d)).circuits[0]
    assert abs(c["converged_err_Pa"]) < 5e3


def test_oxygen_in_the_channels_is_never_judged_with_the_formula_its_data_reject():
    """Dittus-Boelter put the wall of the demo before alpha 2 at 976 K with oxygen in the channels, a pass. Spencer-Rousar, which is for oxygen, gives 1,614 K."""
    cfg = io.load(design_path("demo_3kN_40bar"))
    d = cfg.model_dump()
    d["cooling"][0].update(coolant="LOX", T_in=90.17)
    res = an.analyze(EngineConfig.model_validate(d))
    assert res.summary["coolant_not_checked_stations"] == res.summary["coolant_stations"] and res.summary["coolant_not_checked_at_hottest"]
    assert any(f.startswith("COOLANT SIDE: NOT CHECKED at all") for f in res.flags)
    lox = next(r for r in tier3.run_task("st_coolants", cfg, {})["rows"] if r["coolant"] == "LOX")
    assert lox["patch"]["cooling.0.correlation"] == "spencer_rousar" and lox["T_wg_max_K"] > 1500 and lox["wall_ok"] is False


EDIT = """
const isNum=v=>typeof v==='number'&&Number.isFinite(v),clone=o=>o===undefined?undefined:JSON.parse(JSON.stringify(o)),log=()=>{},api=async()=>({});
global.WebSocket=function(){};global.location={host:'x'};
const getPath=(o,p)=>p.split('.').reduce((c,s)=>c==null?undefined:c[s],o),setPath=(o,p,v)=>{const s=p.split('.');let c=o;for(const k of s.slice(0,-1)){if(c[k]==null)c[k]={};c=c[k]}c[s[s.length-1]]=v};
%s
engine.load({operating:{pc:4e6,of:1.2},chamber:{eps:6},liner:'IN718',cooling:[{coolant:'IPA',T_in:300,correlation:'liu_winterton'}]},{kind:'new'});
engine.s.t2={circuits:[{mdot:.7,p_in:6e6}]};
const out={},k=()=>{const c=engine.cfg.cooling[0];return [c.T_in,c.correlation,c.mdot==null?null:c.mdot,c.p_in==null?null:c.p_in]};
for(const c of ['LOX','WATER','IPA']){engine.edit('cooling.0.coolant',c);out[c]=k()}
engine.edit('cooling.0.correlation','liu_winterton');engine.edit({'operating.fuel':'METHANE'});out.METHANE=k();
console.log(JSON.stringify(out));process.exit(0)
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_a_coolant_brings_its_temperature_supply_and_formula():
    """Water could be picked but asked for a flow that no box held, and oxygen kept the formula its data reject."""
    src = (Path(__file__).parents[1] / "bsep_sim/web/js/engine.js").read_text(encoding="utf-8")
    r = subprocess.run(["node", "-e", EDIT.replace("%s", src)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["LOX"] == [90.17, "spencer_rousar", None, None]
    assert out["WATER"] == [293.15, "dittus_boelter", 0.7, 6e6]
    assert out["IPA"] == [293.15, "dittus_boelter", None, None]
    assert out["METHANE"] == [111, "dittus_boelter", None, None]


def test_modes_of_the_inputs_travel_in_the_file_and_change_no_result():
    """Range, Limit and Target of an input are kept for the app: the design, its hash and its comparison stay the same, and a mode that is none is refused."""
    import pytest
    from pydantic import ValidationError

    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.engine.provenance import manifest
    from bsep_sim.project import history
    from bsep_sim.server import store
    plain = store.opened("preset", "demo_3kN_40bar")["config"]
    modes = dict(inputs={"cooling.0.n_channels": dict(state="range", stage="cooling", k="n", min=20, max=30, n=5), "limit:T_wg_max": dict(state="target", value=1100.0)},
                 core=dict(pc=dict(state="solve")), at=dict(pc=4e6))
    a, b = EngineConfig.model_validate(plain), EngineConfig.model_validate(dict(plain, modes=modes))
    assert manifest(a)["config_sha256"] == manifest(b)["config_sha256"] and "modes" not in manifest(b)["config"]
    assert history.diff(plain, dict(plain, modes=modes)) == []
    assert EngineConfig.model_validate(b.model_dump()).modes == b.modes
    with pytest.raises(ValidationError):
        EngineConfig.model_validate(dict(plain, modes=dict(inputs=dict(x=dict(state='"><img src=x>')))))


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_the_end_of_an_allowed_range_can_be_typed_as_it_is_shown():
    """1 bar came out as 99,999.99999999999 Pa, so "Between 1 and 1000 bar" refused 1, and 14.5 psi for 14.504."""
    src = (Path(__file__).parents[1] / "bsep_sim/web/js/fields.js").read_text(encoding="utf-8")
    fn = next(x for x in src.splitlines() if x.startswith("function rangeError"))
    js = ("const KIND={P:{to:v=>v*1e-5,from:v=>v/1e-5}},sig=(v,n)=>String(+v.toPrecision(n)),m={range:[1e5,1e8],k:'P',unitTxt:'bar'};" + fn
          + "console.log(JSON.stringify([rangeError(m,1/1e-5),rangeError(m,1000/1e-5),rangeError(m,14.5*6894.757293),rangeError(m,0.99e5),rangeError(m,1.01e8),rangeError({range:[0,1]},1.001)]))")
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out[:3] == ["", "", ""] and all(out[3:])
