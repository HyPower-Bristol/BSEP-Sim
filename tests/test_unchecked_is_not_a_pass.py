# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Vehicle and nozzle extension stages: a check that was not worked out reads NOT CHECKED, and a value that cannot be used is refused with a message."""
import base64
import copy
import gzip
import io as sio
import json
import math
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.flight import config as fc, engine_history as eh, vehicle_import as vi
from bsep_sim.materials import extension as xm, registry
from bsep_sim.nozzle import extension as ex, extension_structure as es

ROOT = Path(__file__).resolve().parents[1]
RAW = dict(yaml.safe_load((ROOT / "configs/flight_example.yaml").read_text(encoding="utf-8")), mode="3dof")
ALL = dict(min_rail_exit_speed=20.0, min_static_margin=1.0, max_static_margin=8.0, max_acceleration=200.0, min_first_descent_rate=5.0, max_first_descent_rate=40.0,
           max_landing_speed=20.0, max_landing_distance=5000.0)
CHUTE = dict(name="main", diameter=3.0, cd=0.8)
BOOSTER = dict(name="lower", sections=[dict(length=0.8, radius=0.0762)], dry=[dict(mass=12.0, x_cg=4.4)], ox_tank=dict(x_outlet=4.35, length=0.3, radius=0.06, density=1141),
               fuel_tank=dict(x_outlet=4.7, length=0.3, radius=0.06, density=786), fins=[dict(RAW["fins"])],
               engine=dict(thrust_sl=4000.0, mdot=1.7, of=1.4, burn_time=2.0, exit_area=0.003, nozzle_station=4.8))


G = 4e6              # psi, about aluminium


def cfg(**kw):
    return fc.FlightConfig.model_validate(dict(copy.deepcopy(RAW), **kw))


def rows(c, **kw):
    f = fc.simulate_flight(c, rtol=1e-6, **kw)
    return {r["name"]: r for r in f.checks if not r["name"].startswith("Fin flutter")}, f


def flutter(c):
    return {r["name"]: r["status"] for r in fc.simulate_flight(c, rtol=1e-6).checks if r["name"].startswith("Fin flutter")}


# --- 1 and 2: every limit set has a row, for every part that comes down ---------------------------------------------------------------------------

@pytest.mark.parametrize("recovery", [[], [dict(CHUTE, delay=7000.0)]], ids=["no parachute", "delay of 7000 s"])
def test_every_limit_that_is_set_has_a_row(recovery):
    r, f = rows(cfg(checks=ALL, recovery=recovery))
    assert len(r) == 7                                                    # eight limits, two of them on one rate
    d = r["Descent rate under the first device"]
    assert d["status"] == "not_checked" and d["value"] is None and "no recovery device" in d["note"]
    assert r["Landing speed"]["status"] == "fail" and r["Landing speed"]["value"] > 50       # falls with the drag of its body
    assert any("drag of its body alone" in x for x in f.flags)


def test_limits_without_a_descent_or_a_rail_are_not_checked():
    r, _ = rows(cfg(checks=ALL, launch=dict(RAW["launch"], rail_length=0.0, elevation_deg=90.0), recovery=[CHUTE]), descent=False)
    assert len(r) == 7 and {n for n, q in r.items() if q["status"] == "not_checked"} == {
        "Speed leaving the rail", "Descent rate under the first device", "Landing speed", "Landing distance"}


def test_a_value_that_is_not_a_number_is_not_checked():
    out = []
    fc._check(out, "a", math.nan, None, 5.0, "m")
    fc._check(out, "b", None, 1.0, None, "m")
    fc._check(out, "c", 3.0, None, None, "m")
    assert [(q["name"], q["status"]) for q in out] == [("a", "not_checked"), ("b", "not_checked")]


def test_a_booster_without_a_parachute_is_checked():
    r, f = rows(cfg(boosters=[BOOSTER], checks=dict(max_landing_speed=20.0), recovery=[CHUTE]))
    assert r["Landing speed"]["status"] == "pass" and r["Landing speed, lower"]["status"] == "fail" and len(r) == 2
    assert f.dropped[0]["landing"]["speed"] > 20 and any(x.startswith("lower: no recovery device") for x in f.flags)


def test_a_descent_that_cannot_be_worked_out_is_not_checked(monkeypatch):
    from bsep_sim.flight import recovery
    monkeypatch.setattr(recovery, "descend", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no landing within 7200 s")))
    r, f = rows(cfg(boosters=[BOOSTER], checks=dict(max_landing_speed=20.0), recovery=[CHUTE]))
    assert [q["status"] for q in r.values()] == ["not_checked"] * 2 and f.dropped[0]["landing"] is None


def test_faults_of_the_vehicle_fail_without_a_limit():
    c = cfg(ox_tank=dict(RAW["ox_tank"], radius=0.2, length=0.3))
    r, _ = rows(c)
    assert r["Tank layout"]["status"] == "fail"
    f = lambda g, t=0.005: flutter(cfg(fins=dict(RAW["fins"], shear_modulus_psi=g, thickness=t)))["Fin flutter screen"]
    assert f(5e6) == "pass" and f(6e4, 0.003) == "fail" and f(5e2) == "not_checked"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_page_never_passes_an_unchecked_row():
    js = (ROOT / "bsep_sim/web/cae/js/st_vehicle.js").read_text(encoding="utf-8")
    fn = re.search(r"C\.vehicleVerdict = .*?\n  \};\n", js, re.S).group()
    q = lambda *s: [dict(name=f"n{i}", status=x, min=0, max=None) for i, x in enumerate(s)]
    free = [dict(name="Fin flutter screen", status="pass", min=None, max=None)]
    cases = [free, q("pass", "pass"), q("pass", "not_checked"), q("not_checked", "fail"), q("pass", "something new"), [], None]
    out = subprocess.run(["node", "-e", f"const C={{}};{fn}console.log(JSON.stringify({json.dumps(cases)}.map(c=>C.vehicleVerdict(c).status)))"], capture_output=True, text=True, encoding="utf-8")
    assert json.loads(out.stdout) == ["warn", "pass", "warn", "fail", "warn", "warn", "warn"]


def test_the_command_line_says_not_checked(tmp_path, capsys):
    p = tmp_path / "f.yaml"
    p.write_text(yaml.safe_dump(dict(RAW, checks=dict(max_first_descent_rate=30.0))), encoding="utf-8")
    assert cli.main(["flight", str(p)]) == 1
    assert "[NOT CHECKED] Descent rate under the first device" in capsys.readouterr().out


# --- 3: flange inputs left blank --------------------------------------------------------------------------------------------------------------------

JOINT = dict(seal_diameter=0.075, n_bolts=12, bolt_stress_area=14.2e-6, bolt_proof_strength=600e6, bolt_uts=800e6, gasket_load=2000.0, preload_stress=150e6, bolt_circle=0.085,
             outer_diameter=0.096, thickness=0.006, T_flange=600.0, T_bolt=500.0, T_seal_max=700.0)


def joint(**kw):
    s = es.ExtensionStructure(joint={k: v for k, v in dict(JOINT, **kw).items() if v is not None})
    r = es.joint_checks(xm.get("Ti6Al4V"), registry.get("IN718"), s, dict(vacuum=dict(axial_forward=-500.0, moment=3.0)), 0.036, 700.0, 0.0, 1e5)[1]
    return {q["id"]: q for q in r}


def test_blank_preload_and_seal_load_are_not_checked():
    full = joint()
    assert all(q["status"] == "pass" for q in full.values()) and 0 < full["bolt"]["margin"] < 5 and full["flange"]["margin"] < 5
    r = joint(preload_stress=None)
    assert [r[k]["status"] for k in ("bolt", "separation", "flange")] == ["unknown"] * 3 and all(r[k]["margin"] is None for k in ("bolt", "separation", "flange"))
    assert joint(gasket_load=None)["separation"]["status"] == "unknown" and joint(gasket_load=0.0)["separation"]["status"] == "pass"
    assert joint(T_seal_max=None)["seal"]["status"] == "unknown"


class Cone:
    def radius(self, x):
        return 0.05 + 0.05 * np.asarray(x) / 0.2


def assess(**kw):
    xs = np.linspace(0, 0.2, 5)
    return es.assess(xm.get("Ti6Al4V"), es.ExtensionStructure(**kw.pop("s", {})), contour=Cone(), xs=xs, T_w=np.full(5, 500.0), t=2e-3, p_wall=np.full(5, 5e4), p_amb=1e5, **kw)


def test_no_flange_and_missing_loads_are_not_a_pass():
    a = assess()
    assert a["status"] == "unknown" and [c["id"] for c in a["checks"] if c["status"] == "unknown"] == ["joint"]
    a = assess(gaps={"start-up": "side load not worked out: x"}, s=dict(joint=dict(JOINT, seal_diameter=0.11, bolt_circle=0.12, outer_diameter=0.13)))
    u = {(c["id"], c["case"]) for c in a["checks"] if c["status"] == "unknown"}
    assert {("strength", "start-up"), ("buckling", "start-up")} <= u and not any(c["status"] == "pass" for c in a["checks"] if c["id"] in ("bolt", "separation", "flange"))


def test_a_side_load_of_none_is_a_gap(monkeypatch):
    from types import SimpleNamespace as NS
    seen = {}
    monkeypatch.setattr(es, "assess", lambda *a, **k: seen.update(k) or {})
    new = NS(separation=lambda p: NS(separated=True, x_sep=0.1, psep_over_pa=0.3), pe=2e4, gamma=1.2)
    geo = NS(contour=NS(area_ratio=lambda x: 10.0))
    ch = NS(thickness=1e-3, material="Ti6Al4V", structure=es.ExtensionStructure())
    side = {"extended": dict(steady_N=None, steady_note="outside the range", start_peak_N=None, start_peak_note="no point")}
    ex._structure(NS(pc=40e5), geo, ch, dict(x=[0.0, 0.1], T_w=[500.0, 500.0]), new, side, 1e5)
    assert set(seen["gaps"]) == {"ambient", "start-up"} and "outside the range" in seen["gaps"]["ambient"]


# --- 4: numbers that are not finite ------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("path", ["launch.wind_east", "dry.0.x_cg", "body.nose_length", "engine.nozzle_station", "engine.test_ambient_pa", "checks.max_landing_speed", "fins.sweep_x"])
def test_a_number_that_is_not_finite_is_refused(path, bad):
    d = copy.deepcopy(RAW)
    d.setdefault("checks", {})
    *head, k = path.split(".")
    o = d
    for p in head:
        o = o[int(p)] if p.isdigit() else o[p]
    o[k] = bad
    with pytest.raises(ValueError):
        fc.FlightConfig.model_validate(d)


def test_histories_and_nozzle_changes_refuse_them_too():
    h = dict(t=[0, 1], thrust=[1, math.nan], mdot_ox=[1, 1], mdot_fuel=[1, 1])
    with pytest.raises(ValueError):
        fc.HistoryIn.model_validate(h)
    with pytest.raises(ValueError):
        fc.DragIn.model_validate(dict(mach=[0, 1], cd_power_off=[0.5, math.inf]))
    with pytest.raises(ValueError):
        ex.NozzleChange.model_validate(dict(kind="extend", eps=math.nan))


# --- 5 and import hardening ----------------------------------------------------------------------------------------------------------------------------

def ork(nose="<aftradius>0.05</aftradius>", inner=""):
    return ("<?xml version='1.0'?><openrocket><rocket><name>x</name><subcomponents><stage><name>Top</name><subcomponents><nosecone><length>0.3</length><thickness>0.002</thickness>"
            f"<shape>ogive</shape>{nose}</nosecone><bodytube><length>1.0</length><radius>0.05</radius><thickness>0.002</thickness>{inner}</bodytube></subcomponents></stage></subcomponents></rocket></openrocket>")


@pytest.mark.parametrize("nose", ["", "<aftradius>0</aftradius>", "<aftradius>0.0</aftradius>"])
def test_a_nose_without_a_radius_gives_a_message(nose, tmp_path, capsys):
    from bsep_sim.server import inputs, st_vehicle
    raw = ork(nose).encode()
    with pytest.raises(ValueError, match="aft radius above zero"):
        vi.loads(raw, "a.ork")
    p = tmp_path / "a.ork"
    p.write_bytes(raw)
    assert cli.main(["vehicle", str(p)]) not in (0, None) and "aft radius" in capsys.readouterr().err
    with pytest.raises(inputs.InputError):
        st_vehicle.import_vehicle(dict(name="a.ork", data=base64.b64encode(raw).decode(), flight=RAW))


def _zip(b):
    f = sio.BytesIO()
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("rocket.ork", b)
    return f.getvalue()


def test_outside_files_are_screened():
    deep = ork(inner="<subcomponents><innertube>" * 5000 + "</innertube></subcomponents>" * 5000)
    with pytest.raises(ValueError, match="nested more than"):
        vi.loads(deep.encode(), "deep.ork")
    laughs = "<?xml version='1.0' encoding='{}'?><!DOCTYPE openrocket [<!ENTITY a 'ha'><!ENTITY b '&a;&a;&a;&a;&a;&a;&a;&a;'>]><openrocket>&b;</openrocket>"
    for enc in ("utf-8", "utf-16"):                                        # the second encoding hides the words from a search of the bytes
        with pytest.raises(ValueError, match="entities"):
            vi.loads(laughs.format(enc).encode(enc), "e.ork")
    big = b"<openrocket>" + b" " * (vi.MAX_XML + 10) + b"</openrocket>"
    for packed in (_zip(big), gzip.compress(big)):
        assert len(packed) < 200_000
        with pytest.raises(ValueError, match="larger than"):
            vi.loads(packed, "big.ork")
    with pytest.raises(ValueError, match="elements"):
        vi.loads(b"<openrocket>" + b"<a/>" * (vi.MAX_ELEMENTS + 10) + b"</openrocket>", "many.ork")


def test_an_import_says_what_it_kept():
    d, notes = vi.merge(vi.loads(ork().encode(), "a.ork"), fc.FlightConfig.model_validate(dict(RAW, recovery=[CHUTE])).model_dump(mode="json"))
    t = " ".join(notes)
    assert "those of the flight config are kept" in t and "keep their stations" in t and d["recovery"][0]["name"] == "main"


# --- 6 and 7: server messages and the length of a burn -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("task,p,path", [
    ("flight", dict(thrust=dict(mode="steady", burn=5.0, ullage="5")), "thrust.ullage"), ("flight", dict(thrust=[1]), "thrust"), ("flight", dict(thrust="x"), "thrust"),
    ("flight", dict(thrust=dict(mode="steady", burn=math.inf)), "thrust.burn"), ("flight", dict(thrust=dict(mode="schedule", rows=[[0, math.nan], [1, 40]])), "thrust.rows"),
    ("flight_apogee", dict(of=[1, 2], ullage="x"), "ullage"), ("flight_apogee", dict(of=[1, 2], ullage=None), "ullage"), ("flight_apogee", dict(of=[1, 2], ullage=1.0), "ullage"),
    ("flight_apogee", dict(of=[1, 2], sigma_over_rho=1e5, tank_p_over_pc="x"), "tank_p_over_pc"), ("flight_apogee", dict(of=[1, 2], tank_p_over_pc="x"), "tank_p_over_pc"),
    ("flight_apogee", dict(of=[1, math.inf]), "of")])
def test_wrong_kinds_of_value_get_a_message(task, p, path):
    from bsep_sim.server import inputs, st_vehicle
    from types import SimpleNamespace as NS
    with pytest.raises(inputs.InputError) as e:
        st_vehicle.TASKS[task](io.load(ROOT / "configs/demo_3kN_40bar.yaml"), dict(flight=RAW, **p), NS(progress=lambda *a: None))
    assert path in json.dumps(e.value.errors if hasattr(e.value, "errors") else str(e.value))


def test_the_burn_time_has_a_bound():
    r = eh.analysed(io.load(ROOT / "configs/demo_3kN_40bar.yaml").model_copy(update=dict(cooling=None, losses=None, structures=None, injector=None, transient=None)))
    for burn in (1e9, math.inf, math.nan, 0.0):
        for f in (eh.steady, lambda q, b: eh.transient(q, burn=b)):
            with pytest.raises(ValueError, match="burn time"):
                f(r, burn)
    with pytest.raises(ValueError, match="burn time"):
        eh.schedule(r, [0, 1e9], [40e5, 40e5])
    with pytest.raises(ValueError):
        cfg(engine=dict(RAW["engine"], burn_time=1e9))


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_each_limit_row_shows_its_result_under_the_result_heading():
    js = (ROOT / "bsep_sim/web/cae/js/st_vehicle.js").read_text(encoding="utf-8")
    line = re.search(r"ch\.innerHTML = d\.checks\.length.*", js).group()
    pre = "const ch={},H=x=>x,fmt=(v)=>String(v),sig=v=>String(v),GL={pass:'',fail:'',warn:''},mx={table:(h,r)=>JSON.stringify([h,r])},d={checks:[" \
          "{name:'a',value:1,min:0,max:null,unit:'m',status:'pass'},{name:'b',value:null,min:null,max:3,unit:'m',status:'not_checked',note:'why'}]};"
    out = subprocess.run(["node", "-e", pre + line + "console.log(ch.innerHTML)"], capture_output=True, text=True, encoding="utf-8")
    head, body = json.loads(out.stdout)
    assert head == ["Limit", "Result", "Value", "Allowed"] and all(len(r) == 4 for r in body)
    assert "Pass" in body[0][1] and "NOT CHECKED" in body[1][1] and "why" in body[1][2] and body[1][3] == "to 3"


# --- second review ---------------------------------------------------------------------------------------------------------------------------------------

def test_flutter_without_a_stiffness_is_a_row_for_each_fin_set():
    c = cfg(boosters=[BOOSTER], more_fins=[RAW["fins"]], checks=dict(min_rail_exit_speed=1.0))
    assert flutter(c) == {"Fin flutter screen": "not_checked", "Fin flutter screen 2": "not_checked", "Fin flutter screen, lower": "not_checked"}
    assert flutter(cfg(fins=dict(RAW["fins"], shear_modulus_psi=G))) == {"Fin flutter screen": "pass"}


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_page_offers_the_stiffness_of_every_fin_set():
    js = (ROOT / "bsep_sim/web/cae/js/st_vehicle.js").read_text(encoding="utf-8")
    fn = re.search(r"  const rowsFor = .*?\n  \};\n", js, re.S).group()
    pre = "const E={mode:'table'},ENG=[],GRP={},LAB={shear_modulus_psi:'Fin shear modulus'},UN={},WKG={},SEL={},nameOf=String;"
    d = cfg(boosters=[BOOSTER], more_fins=[dict(RAW["fins"], shear_modulus_psi=G)]).model_dump(mode="json")
    for o in (d, cfg(boosters=[BOOSTER]).model_dump(mode="json", exclude_none=True)):
        out = subprocess.run(["node", "-e", f"{pre}{fn}console.log(JSON.stringify(rowsFor({json.dumps(o)},'',[],'').filter(r=>/shear/.test(r.p||''))))"], capture_output=True, text=True, encoding="utf-8")
        r = json.loads(out.stdout)
        assert [q["p"] for q in r] == ["fins.shear_modulus_psi"] + (["more_fins.0.shear_modulus_psi"] if o is d else []) + ["boosters.0.fins.0.shear_modulus_psi"]
        assert all(q["opt"] for q in r)


@pytest.mark.parametrize("tank,text", [
    (dict(x_outlet=4.55), "lower: the two tanks overlap by 100 mm"), (dict(radius=0.5), "lower: the fuel tank is wider than the body"),
    (dict(x_outlet=6.0), "lower: the fuel tank reaches outside the stage")])
def test_the_tanks_of_a_booster_are_checked(tank, text):
    ok = cfg(boosters=[BOOSTER])
    assert fc.layout_flags(ok) == []
    c = cfg(boosters=[dict(BOOSTER, fuel_tank=dict(BOOSTER["fuel_tank"], **tank))])
    assert text in fc.layout_flags(c)
    f = fc.simulate_flight(c, rtol=1e-6)
    assert text in [q["note"] for q in f.checks if q["name"] == "Tank layout" and q["status"] == "fail"] and text in f.flags


def test_a_booster_grain_and_a_narrow_section_are_checked():
    g = {k: v for k, v in BOOSTER.items() if k not in ("ox_tank", "fuel_tank")}
    e = dict(BOOSTER["engine"], of=None)
    at = lambda **kw: fc.layout_flags(cfg(boosters=[dict(g, engine=e, grain=dict(dict(mass=4.0, x_cg=4.4, length=0.5, radius=0.05), **kw))]))
    assert at() == [] and "wider" in at(radius=0.09)[0] and "outside the stage" in at(x_cg=3.9)[0]
    c = cfg(boosters=[dict(BOOSTER, sections=[dict(length=0.4, radius=0.0762), dict(length=0.1, radius=0.05), dict(length=0.3, radius=0.05)])])
    assert fc.layout_flags(c) == ["lower: the fuel tank is wider than the body"]


HUGE = 10 ** 400


@pytest.mark.parametrize("task,p", [
    ("flight", dict(thrust=dict(mode="schedule", rows=[[0, 40], [1, HUGE]]))), ("flight", dict(thrust=dict(mode="schedule", rows=[[0, 40], [HUGE, 40]]))),
    ("flight", dict(thrust=dict(mode="steady", burn=HUGE))), ("flight", dict(thrust=dict(mode="transient", burn=HUGE))),
    ("flight", dict(thrust=dict(mode="steady", burn=5.0, ullage=HUGE))), ("flight_apogee", dict(of=[1, HUGE])), ("flight_apogee", dict(of=[1, 2], tank_p_over_pc=HUGE))])
def test_an_integer_too_long_for_a_float_gets_a_message(task, p):
    from types import SimpleNamespace as NS
    from bsep_sim.server import inputs, st_vehicle
    with pytest.raises(inputs.InputError):
        st_vehicle.TASKS[task](io.load(ROOT / "configs/demo_3kN_40bar.yaml"), dict(flight=RAW, **p), NS(progress=lambda *a: None))


def test_long_integers_are_refused_outside_the_server_too():
    from types import SimpleNamespace as NS
    with pytest.raises(ValueError, match="burn time"):
        eh._burn(HUGE)
    with pytest.raises(ValueError, match="finite"):
        eh.schedule(NS(config=NS(operating=NS(of=1.2))), [0, 1], [40e5, HUGE])
    with pytest.raises(ValueError):
        cfg(engine=dict(RAW["engine"], burn_time=HUGE))


@pytest.mark.parametrize("k", ["t_after", "ox_lead", "shutdown_ramp", "fuel_lag", "pc_ramp", "burn"])
def test_the_parts_of_a_transient_have_a_bound(k):
    from bsep_sim.engine.config import Transient
    for v in (1e9, HUGE, 3601.0):
        with pytest.raises(ValueError):
            Transient.model_validate({k: v})
    assert getattr(Transient.model_validate({k: 20.0}), k) == 20.0


def test_a_transient_table_has_a_bound():
    from bsep_sim.engine import profile
    with pytest.raises(ValueError, match="longer than"):
        profile.check_columns(dict(t=[0.0, 1e9], pc=[1.0, 1.0]))


# --- a tank in the taper of the nose (#288) ----------------------------------------------------------------------------------------------------------------------

def test_a_tank_wider_than_the_nose_around_it_fails():
    """The case of the issue: radius 0.07 m, from 0.1 to 0.9 m, in a nose 0.6 m long."""
    c = cfg(ox_tank=dict(RAW["ox_tank"], radius=0.07, x_outlet=0.9, length=0.8))
    r, _ = rows(c)
    assert r["Tank layout"]["status"] == "fail" and r["Tank layout"]["note"] == "the oxidiser tank is wider than the nose around it"
    assert fc.layout_flags(cfg()) == []


@pytest.mark.parametrize("shape,k,front", [("cone", None, lambda f, L: f * L), ("ellipsoid", None, lambda f, L: L * (1 - math.sqrt(1 - f * f))),
                                           ("tangent_ogive", None, lambda f, L: _ogive(f, L)), ("power", 0.5, lambda f, L: L * f * f)])
def test_the_nose_profile_sets_how_far_forward_a_tank_may_reach(shape, k, front):
    """By hand: where the profile has the share f of the base radius. A tank fits when its front is behind that station."""
    f, b = 0.7, RAW["body"]
    x = front(f, b["nose_length"])
    at = lambda z: fc.layout_flags(cfg(body=dict(b, nose_shape=shape, nose_parameter=k), ox_tank=dict(RAW["ox_tank"], radius=f * b["radius"], x_outlet=0.9, length=0.9 - z)))
    assert at(x + 0.01) == [] and at(x - 0.01) == ["the oxidiser tank is wider than the nose around it"]


def _ogive(f, L):
    R = RAW["body"]["radius"]
    rho = (R * R + L * L) / (2 * R)
    return L - math.sqrt(rho ** 2 - (f * R + rho - R) ** 2)
