# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed / Solve / Range / Target / Limit on every input that offers them (issue #8).

The chip logic runs in node exactly as the app runs it (web/js/states.js, cae/js/chips.js); each set it produces goes through the
server's state solver and calculation, and the result has to move the way the chip says."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from bsep_sim.server import compute, inputs, store, tier3  # noqa: E402
from bsep_sim.server.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STATES_JS = ROOT / "bsep_sim" / "web" / "js" / "states.js"
CHIPS_JS = ROOT / "bsep_sim" / "web" / "cae" / "js" / "chips.js"
INPUTS_JS = ROOT / "bsep_sim" / "web" / "cae" / "js" / "inputs.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

CORE = ("thrust", "d_t", "mdot", "pc", "of", "eps", "pe")


def offered():
    """The modes each core chip offers, read from the front end so a new mode cannot go untested."""
    block = re.search(r"const CORE_STATES = \{(.*?)\};", INPUTS_JS.read_text(encoding="utf-8")).group(1)
    return {k: re.findall(r"'(\w+)'", v) for k, v in re.findall(r"(\w+): \[(.*?)\]", block)}


def node(script, *args):
    r = subprocess.run([NODE, "-e", script, *args], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


def repair(design, states, now, key, spec):
    ch, op = design["chamber"], design["operating"]
    cfg = dict(pc=op["pc"], of=op["of"], eps=ch["eps"], thrust=ch.get("thrust"), r_t=ch.get("r_t"))
    return node("const S = require(process.argv[1]); const a = JSON.parse(process.argv[2]);"
                "console.log(JSON.stringify(S.repair(a.cfg, a.states, k => a.now[k], a.key, a.spec)));",
                str(STATES_JS), json.dumps(dict(cfg=cfg, states=states, now=now, key=key, spec=spec)))


class Design:
    """The client's side of engine.setQ: the config and states held, and the live values the server returns."""

    def __init__(self, client):
        self.client = client
        self.cfg = inputs.normalise(yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
        self.cfg.pop("cooling", None)           # the core set does not depend on the jacket, and the march is slow
        self.cfg.pop("losses", None)
        self.states = {}
        self.run()

    def run(self):
        r = self.client.post("/api/tier1", json=dict(config=self.cfg, states=self.states))
        assert r.status_code == 200, r.json()
        t1 = r.json()
        p, g = t1["perf"], t1["geometry"]
        self.now = dict(thrust=p["thrust"], d_t=g["d_t"], mdot=p["mdot"], pc=p["pc"], of=p["of"], eps=p["eps"], pe=p["pe"])
        return self.now

    def set(self, key, mode, value=None):
        spec = None if mode is None else dict(state=mode, **({} if value is None else dict(value=value)))
        out = repair(self.cfg, self.states, self.now, key, spec)
        self.states = out["states"]
        for path, v in out["patch"].items():
            inputs.set_path(self.cfg, path, v)
        return self.run()


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(workers=1, warm=False), base_url="http://127.0.0.1") as c:
        yield c


def close(a, b, rel=1e-4):
    return abs(a - b) <= rel * abs(b)


# the quantity that is given while `key` is solved, and so must move it when it changes
DRIVER = dict(pc=("thrust", 1.08), of=("mdot", 1.005), eps=("pe", 0.9), thrust=("d_t", 1.05), d_t=("thrust", 1.08), mdot=("thrust", 1.08), pe=("eps", 1.1))
STEP = dict(thrust=1.1, d_t=1.05, mdot=1.1, pc=1.1, of=1.1, eps=1.15, pe=0.9)


def test_every_core_chip_is_covered():
    assert set(offered()) == set(CORE)
    for modes in offered().values():
        assert set(modes) <= {"fixed", "solve", "target", "range"}


@pytest.mark.parametrize("key,mode", [(k, m) for k, ms in offered().items() for m in ms if m != "range"])
def test_core_chip(client, key, mode):
    d = Design(client)
    before = dict(d.now)
    if mode in ("fixed", "target"):
        want = before[key] * STEP[key]
        now = d.set(key, mode, want)
        assert close(now[key], want), (key, now[key], want)
        moved = [k for k in CORE if k != key and not close(now[k], before[k])]
        assert moved, "nothing else responded"
    else:
        same = d.set(key, "solve")
        assert close(same[key], before[key]), "choosing Solve alone must not move the design"
        driver, factor = DRIVER[key]
        now = d.set(driver, "fixed", d.now[driver] * factor)
        assert close(now[driver], before[driver] * factor)
        assert not close(now[key], before[key], 1e-3), (key, now[key], before[key])
        state = d.states.get(key, {}).get("state", "solve")
        assert state == "solve", d.states
    back = d.set(key, None)           # Fixed again, at the present value
    assert close(back[key], d.now[key])


@pytest.mark.parametrize("first", ["pc", "of", "eps"])
def test_core_chips_one_after_another(client, first):
    """Any chip after any other leaves a set the server can solve."""
    for second, modes in offered().items():
        for mode in modes:
            if mode == "range":
                continue
            d = Design(client)
            d.set(first, "solve")
            d.set(second, mode, d.now[second] if mode != "solve" else None)


def test_range_values_and_limit_check():
    out = node("const P = require(process.argv[1]); console.log(JSON.stringify([P.rangeValues(1, 2, 5), P.rangeValues(30, 33, 5, true),"
               "P.outside(1.0, 1.1, null), P.outside(1.2, 1.1, 1.3), P.outside(1.4, 1.1, 1.3), P.outside(1.1, 1.1, 1.3), P.outside(null, 1, 2)]));", str(CHIPS_JS))
    assert out == [[1, 1.25, 1.5, 1.75, 2], [30, 31, 32, 33], True, False, True, False, False]


# every input whose chip offers Range: the stage page it is on, two or three values, and a result that must move with it.
# `also` holds what has to be set for the input to act on this design.
RANGE = {
    "operating.pc": ("combustion", [3.0e6, 4.0e6, 5.0e6], "d_t"), "operating.of": ("combustion", [1.0, 1.2, 1.4], "isp"),
    "operating.eta_cstar": ("combustion", [0.9, 0.93, 0.96], "isp"), "operating.fuel": ("combustion", ["IPA", "ETHANOL"], "isp"),
    "operating.fuel_T": ("combustion", [283.0, 293.15, 303.0], "T_wg"),
    "chamber.eps": ("nozzle", [4.0, 6.0, 8.0], "isp"), "chamber.l_star": ("nozzle", [1.0, 1.1, 1.2], "length"), "chamber.contraction": ("nozzle", [5.0, 6.0, 7.0], "length"),
    "operating.p_amb": ("nozzle", [8e4, 101325.0], "isp"), "operating.freeze_eps": ("nozzle", [1.5, 3.0], "isp"), "chamber.divergent": ("nozzle", ["parabola", "tic"], "T_wg"), "chamber.theta_n_deg": ("nozzle", [22.0, 26.0], "T_wg"),
    "chamber.theta_e_deg": ("nozzle", [8.0, 10.0], "T_wg"), "chamber.l_frac": ("nozzle", [0.8, 0.9], "length"), "chamber.theta_conv_deg": ("nozzle", [30.0, 40.0], "length"),
    "chamber.alpha_deg": ("nozzle", [12.0, 15.0, 18.0], "length"), "chamber.r_cu_over_rt": ("nozzle", [0.5, 1.0, 2.0], "length"), "chamber.r1_over_rt": ("nozzle", [1.0, 1.5, 2.0], "cd"), "chamber.r2_over_rt": ("nozzle", [0.4, 0.8, 1.2], "length"),
    "liner": ("material", ["IN718_wrought_Haynes", "AlSi10Mg_LPBF_asbuilt_0deg"], "T_wg"),
    "cooling.0.T_in": ("cooling", [283.0, 293.15, 303.0], "T_wg"), "cooling.0.n_channels": ("cooling", [20, 24, 28], "jacket_dp"), "cooling.0.helix_deg": ("cooling", [20.0, 30.0], "T_wg"),
    "cooling.0.wall.throat": ("cooling", [0.8e-3, 1.0e-3], "T_wg"), "deposit.thickness": ("cooling", [2e-5, 3e-5], "T_wg"), "cooling.0.ra": ("cooling", [8e-6, 1.2e-5], "jacket_dp"),
    "gas_side.scale": ("cooling", [0.9, 1.0], "T_wg"), "cooling.0.roof_overhang_deg": ("make", [61.0, 63.0], "roof"),
    "structures.meop_g": ("structure", [6e6, 7e6], "ms_proof"), "structures.proof_factor": ("structure", [1.25, 1.5], "ms_proof"), "structures.burst_factor": ("structure", [2.0, 2.5], "ms_burst"),
    "structures.printed": ("structure", ["wrought", "lpbf_AB_Li2024"], "ms_proof"), "structures.n_fires": ("structure", [3, 300], "creep"), "structures.burn_time": ("structure", [5.0, 500.0], "creep"),
    "structures.closeout_thickness": ("structure", [1.5e-3, 2.0e-3], "ms_proof"), "structures.T_start": ("structure", [293.15, 303.0], "sf_yield"),
    "injector.n_elements": ("injector", [6, 7, 8], "bore_ox"), "feed.dp_inj_over_pc_fuel": ("injector", [0.2, 0.25], "bore_fuel"), "feed.dp_inj_over_pc_ox": ("injector", [0.2, 0.25], "bore_ox"),
    "injector.t_post": ("injector", [0.5e-3, 0.6e-3], "bore_fuel"), "injector.cone_ox_deg": ("injector", [110.0, 120.7], "bore_ox"), "injector.n_inlets_ox": ("injector", [2, 3], "dp_ox"),
    "injector.layout.recess": ("injector", [1e-3, 2e-3], "recess_no"), "injector.layout.post_wall": ("injector", [0.3e-3, 0.4e-3], "post_gap"), "injector.layout.tolerance": ("injector", [2e-5, 5e-5], "of_low"),
    "injector.layout.plate_outer_diameter": ("injector", [0.10, 0.12], "plate_cover"), "injector.layout.mixing_efficiency": ("injector", [0.7, 0.9], "T_wall_gas"),
    "injector.n_inlets_fuel": ("injector", [3, 4], "dp_fuel"), "injector.rbar_in_ox": ("injector", [1.0, 1.2], "dp_ox"), "injector.rbar_in_fuel": ("injector", [1.0, 1.2], "dp_fuel"),
    "feed.p_fuel_delivery": ("feed", [7.2e6, 7.5e6], "fuel_spare"), "feed.p_ox_delivery": ("feed", [7.2e6, 7.5e6], "ox_spare"), "feed.dp_lines_fuel": ("feed", [1e5, 2e5], "fuel_spare"),
    "feed.dp_lines_ox": ("feed", [1e5, 2e5], "ox_spare"), "feed.dp_orifice_fuel": ("feed", [1e5, 2e5], "fuel_spare"), "feed.dp_orifice_ox": ("feed", [1e5, 2e5], "ox_spare"),
    "feed.mdot_fuel_max": ("feed", [0.7, 0.8], "fuel_flow_spare"), "feed.mdot_ox_max": ("feed", [0.8, 0.9], "ox_flow_spare"),
    "cooling.0.roof_gable_deg": ("make", [30.0, 45.0], "roof"), "cooling.0.corner_fillet": ("make", [1e-4, 2e-4], "jacket_dp"),
    "orifice_injector.n_holes_ox": ("injector", [24, 30], "hole_ox"), "orifice_injector.n_holes_fuel": ("injector", [24, 30], "hole_fuel"), "orifice_injector.cd_ox": ("injector", [0.6, 0.66], "hole_ox"),
    "orifice_injector.cd_fuel": ("injector", [0.65, 0.7], "hole_fuel"), "orifice_injector.n2o_model": ("injector", ["nhne", "hem"], "hole_ox"),
}
ALSO = {"cooling.0.build": {"cooling.0.roof_overhang_deg": 62.0},        # the print direction acts on a shaped roof
        "chamber.alpha_deg": {"chamber.divergent": "cone", "chamber.alpha_deg": 15.0}}
RANGE["cooling.0.build"] = ("make", ["nozzle_up", "nozzle_down"], "rib_tip")
# one other choice of these two cannot run on the demo engine: the row says why (N2O needs a tank temperature, a coolant other than the fuel its own supply)
CHOICE_WITH_REASON = {"cooling.0.coolant": ["IPA", "WATER"]}
FREE_TEXT = {"structures.tensile_condition", "structures.modulus_condition", "structures.expansion_condition"}       # no list of options, so the chip offers Fixed only


def rows_offering_range():
    """Input rows of the front end that offer Range, by config path (rules of studies.js rowAllowed)."""
    out = {"operating.pc", "operating.of", "chamber.eps"}
    for f in CHIPS_JS.parent.glob("*.js"):
        text = f.read_text(encoding="utf-8")
        out |= {p for p, o in re.findall(r"\bR\('\w+',.*?'((?:\w+\.)+\w+)'(?:, \{([^{}]*)\})?", text) if "noVar" not in o}
        for row in re.findall(r"\{ k: '\w+',[^{}]*?(?:path: '|multi: \[)[^{}]*\}", text):
            if any(w in row for w in ("asLimit", "get:", "pick:", "plain:", "noVar")):
                continue
            multi = re.search(r"multi: \['[\w.]+', '([\w.]+)'", row)
            out.add(multi.group(1) if multi else re.search(r"path: '([\w.]+)'", row).group(1))
    return out


def test_every_input_offering_range_is_covered():
    assert rows_offering_range() == set(RANGE) | set(CHOICE_WITH_REASON) | {"operating.oxidizer"} | FREE_TEXT | {"structures.required_cycles", "structures.required_sf_yield"}


def test_a_range_the_optimiser_may_not_use_is_named_before_the_run():
    """The optimiser refuses assumptions and stand limits. The page says so with the name of the input, not its path in the file."""
    from bsep_sim.optimise.spec import BLOCKED
    js = (CHIPS_JS.parent / "studies.js").read_text(encoding="utf-8")
    caught = [re.compile(x.replace("\\/", "/")) for x in re.findall(r"(?:const held = vars\.find|assumed = vars\.filter)\(v => /(.+?)/\.test", js)]
    assert len(caught) == 2
    refused = [p for p in rows_offering_range() if p != "liner" and any(re.match(b, p) for b, _ in BLOCKED)]
    assert "operating.eta_cstar" in refused and [p for p in refused if not any(c.search(p) for c in caught)] == []


def test_a_label_that_changes_no_result_offers_no_range():
    """How the roughness was measured changes the flag and no number, so a study over it would show the same row three times."""
    text = (CHIPS_JS.parent / "studies.js").read_text(encoding="utf-8")
    assert "r.type === 'choice') return C.choicesFor(r).length > 1 && !r.noVar ?" in text
    assert re.search(r"path: 'cooling\.0\.ra_kind'[^{}]*noVar: 1", (CHIPS_JS.parent / "inputs.js").read_text(encoding="utf-8"))


def demo(also=None, preset="demo_3kN_40bar"):
    d = inputs.normalise(yaml.safe_load(next(p for p in (ROOT / f"tests/data/designs-before-alpha-2/{preset}.yaml", ROOT / f"configs/{preset}.yaml") if p.is_file()).read_text(encoding="utf-8")))
    for path, v in (also or {}).items():
        inputs.set_path(d, path, v)
    cfg, errs = inputs.validate(d)
    assert cfg is not None, errs
    cfg.cooling[0].n_stations = 40
    return cfg


@pytest.mark.parametrize("path", sorted(RANGE))
def test_range_gives_a_result_per_value(path):
    stage, values, moves = RANGE[path]
    paths = ["cooling.0.wall.chamber", path, "cooling.0.wall.exit"] if path == "cooling.0.wall.throat" else [path]
    out = tier3.run_task("st_range", demo(ALSO.get(path), "example_2kN_30bar_n2o_ethanol" if path.startswith("orifice") else "demo_3kN_40bar"), dict(paths=paths, values=values, stage=stage))
    assert [r["x"] for r in out["rows"]] == values
    assert not [r for r in out["rows"] if "error" in r], out["rows"]
    assert moves in [c["key"] for c in out["columns"]]
    got = [r[moves] for r in out["rows"]]
    assert len({float(f"{v:.6g}") for v in got}) == len(values), (moves, got)


@pytest.mark.parametrize("path", sorted(CHOICE_WITH_REASON))
def test_range_over_a_choice_that_cannot_run_gives_the_reason(path):
    out = tier3.run_task("st_range", demo(), dict(paths=[path], values=CHOICE_WITH_REASON[path], stage="combustion"))
    assert out["rows"][0]["isp"] > 0 and len(out["rows"][1]["error"]) > 10


def test_range_over_the_oxidiser_takes_what_goes_with_it():
    """N2O needs its tank temperature and an injector the model holds for it: the Range sets both."""
    rows = tier3.run_task("st_range", demo(), dict(paths=["operating.oxidizer"], values=["LOX", "N2O"], stage="combustion"))["rows"]
    assert all("error" not in r and r["isp"] > 0 for r in rows) and rows[0]["isp"] > rows[1]["isp"]


def test_range_numbers_match_the_pages():
    """The range table at the design value is the number the stage page shows."""
    cfg = demo()
    s = tier3.run_task("st_range", cfg, dict(paths=["structures.closeout_thickness"], values=[cfg.structures.closeout_thickness], stage="structure"))["rows"][0]
    assert s["sf_yield"] == pytest.approx(tier3.run_task("stress", cfg, {})["summary"]["min_sf_yield"])
    assert s["ms_burst"] == pytest.approx(tier3.run_task("survival", cfg, {})["min_MS_burst"])
    i = tier3.run_task("st_range", cfg, dict(paths=["injector.n_elements"], values=[cfg.injector.n_elements], stage="injector"))["rows"][0]
    assert i["bore_ox"] == pytest.approx(2e-3 * tier3.run_task("injector", cfg, {})["elements"][0]["R_n_mm"])


def test_range_point_with_no_solution_is_reported_not_raised():
    cfg, _ = inputs.validate(yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
    cfg.cooling[0].n_stations = 40
    out = tier3.run_task("st_range", cfg, dict(paths=["cooling.0.n_channels"], values=[40, 100000]))
    assert "error" not in out["rows"][0] and out["rows"][1]["error"]
    for bad in (dict(paths=[], values=[1]), dict(paths=["operating.pc"], values=[]), dict(paths=["operating.pc"], values=[4e6], stage="nowhere")):
        with pytest.raises(inputs.InputError):
            tier3.run_task("st_range", cfg, bad)


# the inputs of the injector element types, the machining limits and the high-frequency screen. Each is run on a type that shows it.
CD = {"cd_ox": 0.75, "cd_fuel": 0.75, "l_over_d_ox": 6.0, "l_over_d_fuel": 6.0}
TYPES = {
    "like_doublet": dict(n_elements=4, element=CD), "unlike_doublet": dict(n_elements=4, element=CD), "unlike_triplet": dict(n_elements=6, element=CD),
    "showerhead": dict(n_elements=6, element=dict(CD, n_holes_ox=4, n_holes_fuel=2)), "shear_coax": dict(n_elements=6, element=dict(cd_ox=0.75, cd_fuel=0.75, annulus_length=10e-3), layout=dict(post_wall=0.5e-3, recess=2e-3)),
    "simplex_swirl": dict(n_elements=3, element=dict(cone_fuel_deg=90.0)),
    "pintle": dict(n_elements=1, element=dict(cd_ox=0.7, cd_fuel=0.7, pintle_diameter=16e-3, n_ports=12, blockage=0.4, pintle_wall=2e-3, skip_distance=16e-3)),
}
HIGH = dict(n=0.5, tau=2e-4, cavity=dict(area_fraction=0.05, depth=0.012, sound_speed=900.0), baffle=dict(blades=3, length=0.02))
TYPE_RANGE = {
    "element.cd_ox": ("like_doublet", [0.7, 0.8], "hole_ox"), "element.cd_fuel": ("like_doublet", [0.7, 0.8], "hole_fuel"), "element.l_over_d_ox": ("like_doublet", [5.0, 7.0], "hole_len_ox"),
    "element.l_over_d_fuel": ("like_doublet", [5.0, 7.0], "hole_len_fuel"), "element.included_angle_deg": ("like_doublet", [50.0, 60.0, 70.0], "body_d"), "element.free_length_over_d": ("like_doublet", [5.0, 7.0], "body_d"),
    "element.cant_deg": ("like_doublet", [5.0, 20.0], "body_d"), "element.spacing": ("like_doublet", [9e-3, 11e-3], "body_d"), "element.angle_ox_deg": ("unlike_doublet", [25.0, 35.0], "spray"),
    "element.outer": ("unlike_triplet", ["ox", "fuel"], "hole_ox"), "element.n_holes_ox": ("showerhead", [4, 5], "hole_ox"), "element.n_holes_fuel": ("showerhead", [2, 3], "hole_fuel"),
    "element.annulus_length": ("shear_coax", [10e-3, 12e-3], "annulus_len"), "element.center": ("shear_coax", ["ox", "fuel"], "body_d"), "element.cone_fuel_deg": ("simplex_swirl", [85.0, 95.0], "jet_fuel"),
    "element.pintle_diameter": ("pintle", [16e-3, 18e-3], "body_d"), "element.pintle_wall": ("pintle", [2e-3, 2.4e-3], "pintle_bore"), "element.n_ports": ("pintle", [12, 14], "port_w"),
    "element.blockage": ("pintle", [0.4, 0.5], "port_w"), "element.port_angle_deg": ("pintle", [70.0, 90.0], "spray"), "element.skip_distance": ("pintle", [14e-3, 16e-3], "skip_d"),
    "layout.min_hole": ("like_doublet", [0.5e-3, 1e-3], "hole_spare"), "layout.recess": ("shear_coax", [2e-3, 3e-3], "recess_d"), "layout.post_wall": ("shear_coax", [0.5e-3, 0.7e-3], "body_d"),
    "layout.tolerance": ("shear_coax", [2e-5, 5e-5], "of_low"), "layout.plate_outer_diameter": ("shear_coax", [0.10, 0.12], "plate_cover"),
    "high_frequency.n": ("shear_coax", [0.5, 0.6], "hf_share"), "high_frequency.tau": ("shear_coax", [2e-4, 3e-4], "hf_share"), "high_frequency.cavity.area_fraction": ("shear_coax", [0.05, 0.1], "cav_damp"),
    "high_frequency.cavity.depth": ("shear_coax", [0.012, 0.02], "cav_damp"), "high_frequency.cavity.sound_speed": ("shear_coax", [800.0, 900.0], "cav_damp"), "high_frequency.baffle.blades": ("shear_coax", [3, 5], "baffle_hz"),
    "high_frequency.baffle.length": ("shear_coax", [0.02, 0.03], "baffle_len"),
}


def test_every_input_of_the_element_types_is_covered():
    """st_inj.js builds these rows with E (injector.element), L (injector.layout) and F (injector.high_frequency)."""
    text = (CHIPS_JS.parent / "st_inj.js").read_text(encoding="utf-8")
    where = dict(E="element.", L="layout.", F="high_frequency.")
    rows = {where[f] + path for f, path, o in re.findall(r"\b([ELF])\('\w+', [^,]+(?:\([^()]*\)[^,]*)?, '([\w.]+)'(?:, \{([^{}]*)\})?", text) if "noVar" not in o}
    assert "element.cd_ox" in rows and "layout.min_hole" in rows and "high_frequency.cavity.depth" in rows
    # the plate thickness moves no result, the port shape and the N2O model are choices of a pintle and of an N2O engine (below)
    assert rows - {"element.port", "element.n2o_model"} == set(TYPE_RANGE)


def _typed(kind, **more):
    d = inputs.normalise(yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8")))
    block = json.loads(json.dumps(dict(TYPES[kind], type=kind, high_frequency=HIGH)))
    for k, v in more.items():
        block["element"][k] = v
    d.update(injector=block, cooling=None, structures=None)
    cfg, errs = inputs.validate(d)
    assert cfg is not None, errs
    return cfg


@pytest.mark.parametrize("path", sorted(TYPE_RANGE))
def test_range_of_an_element_input_gives_a_result_per_value(path):
    kind, values, moves = TYPE_RANGE[path]
    out = tier3.run_task("st_range", _typed(kind), dict(paths=["injector." + path], values=values, stage="injector"))
    assert not [r for r in out["rows"] if "error" in r], out["rows"]
    got = [r[moves] for r in out["rows"]]
    assert None not in got and len({float(f"{v:.6g}") for v in got}) == len(values), (moves, got)


def test_range_over_the_pintle_port_shape_gives_a_result_or_the_reason():
    """A slot needs its blockage and a round hole has none, so one of the two cannot run on a given pintle."""
    out = tier3.run_task("st_range", _typed("pintle"), dict(paths=["injector.element.port"], values=["slot", "hole"], stage="injector"))
    assert out["rows"][0]["port_w"] > 0 and "blockage" in out["rows"][1]["error"]


def test_a_chip_has_no_value_while_the_march_runs_or_after_it_was_refused():
    """The card kept "Now 1155, Within" of the design before when the march refused an edit, and an old Fail stayed the same way."""
    out = node("""const P = require(process.argv[1]), s = {t1: {perf: {isp: 250}, circuits: [{printability: {min_rib: 1e-3}}]}, t2: {summary: {T_wg_max: 1155, jacket_dp: 7e5}}};
      const m = (k, r, a, b) => P.measured(k, r, s, a, b, () => 40e5);
      console.log(JSON.stringify([m('limit:T_wg_max', {}, true, true), m('limit:T_wg_max', {}, true, false), m('solved:jacket_dp', {}, true, false), m('limit:rib_min', {}, true, false), m('limit:rib_min', {}, false, false),
        m('perf:isp', {perf: 'isp'}, false, false), m('operating.pc', {}, false, false), P.outside(m('limit:T_wg_max', {}, true, false), null, 1000)]));""", str(CHIPS_JS))
    assert out == [1155, None, None, 1e-3, None, None, 40e5, False]


def test_a_refused_march_drops_the_fails_of_the_design_before():
    m = dict(t1=dict(limit_defs=dict(T_wg_max=dict(max=900))), t2=dict(summary=dict(T_wg_max=1155, fuel_p_margin=-1e5)), stress=dict(summary=dict(min_sf_yield=0.5), conditions={}))
    js = f"const F = require({json.dumps(str(CHIPS_JS.parent / 'fix5.js'))}), m = {json.dumps(m)}; console.log(JSON.stringify([F.reasons(m), F.reasons(Object.assign({{refused: true}}, m))]));"
    now, refused = node(js)
    assert now["cooling"] and now["structure"] and refused == {}


@pytest.mark.parametrize("preset,also,says", [("example_2kN_30bar_lox_methane", {}, "K outside the tabulated range"), ("demo_3kN_40bar", {"structures": None}, "no structures block")])
def test_range_on_structure_gives_the_reason_when_the_wall_screen_did_not_run(preset, also, says):
    """Every column was dropped and the page said that no result depends on the input."""
    out = tier3.run_task("st_range", demo(also, preset), dict(paths=["operating.pc"], values=[2.5e6, 3.0e6], stage="structure"))
    assert [c["key"] for c in out["columns"]] == ["T_wg"]
    assert all(says in r["notes"][0] for r in out["rows"])
    if preset == "example_2kN_30bar_lox_methane":          # at 25 bar the run alone is under the limit, the wall with sideways heat is not
        assert len(out["rows"][0]["notes"]) == 2 and "2-D wall section" in out["rows"][0]["notes"][1] and out["rows"][0]["T_wg"] < out["rows"][0]["limit_K"] and out["rows"][0]["wall"] == "limit"
    notes = node("const P = require(process.argv[1]); console.log(JSON.stringify(P.rangeNotes(JSON.parse(process.argv[2]))));", str(CHIPS_JS), json.dumps(out["rows"], default=float))
    assert notes[0]["all"] and says in notes[0]["text"] and len(notes) == max(len(r["notes"]) for r in out["rows"])
    src = CHIPS_JS.read_text(encoding="utf-8")
    assert "flat && d.columns.length && !notes ? 'No listed result depends" in src


def test_range_marks_a_wall_above_the_strength_data_and_above_melting():
    """Most designs set no hot-wall limit, so a wall above melting stood in the table as a plain number."""
    cfg = demo({"limits": None, "limits_profile": None, "deposit": None}, "demo_3kN_40bar")
    out = tier3.run_task("st_range", cfg, dict(paths=["gas_side.scale"], values=[0.5, 1.2, 3.0], stage="cooling"))
    rows = out["rows"]
    want = compute.study_limit_defaults(cfg, compute.merged_limits(None, cfg))
    assert all(r["limit_K"] == want["limits"][0]["limit"] and r["melt_K"] == want["melting"]["limit"] for r in rows) and out["limit_K"] == rows[0]["limit_K"]
    assert [r["wall"] for r in rows] == [None if r["T_wg"] <= r["limit_K"] else "melting" if r["T_wg"] > r["melt_K"] else "limit" for r in rows]
    assert rows[0]["wall"] is None and rows[-1]["wall"] == "melting"
    liners = tier3.run_task("st_range", cfg, dict(paths=["liner"], values=["IN718_wrought_Haynes", "CuCrZr_wrought_SAA", "AlSi10Mg_LPBF_asbuilt_0deg"], stage="material"))["rows"]
    assert liners[1]["limit_K"] < liners[0]["limit_K"] and liners[1]["wall"] in ("limit", "melting")      # each liner against its own data
    assert liners[2]["limit_K"] is None and liners[2]["wall"] is None and any("not checked" in n for n in liners[2]["notes"])


def test_saving_keeps_the_chips():
    """Save emits load, which cleared every Limit, so a failing one and its Fail disappeared."""
    web = CHIPS_JS.parents[2]
    src = (CHIPS_JS.parent / "studies.js").read_text(encoding="utf-8")
    handler = src[src.index("  engine.on('load', ") + len("  engine.on('load', "):]
    handler = handler[:handler.index("\n\n")].rstrip().removesuffix(");")
    save = re.search(r"async save\(name, over\) \{.*?\n.*?\n", (web / "js" / "engine.js").read_text(encoding="utf-8"))[0].rstrip().rstrip(",")
    js = (web / "js" / "engine.js").read_text(encoding="utf-8")
    modes = js[js.index("  const coreAt = "):js.index("\n", js.index("  const takeModes = "))]
    out = node(f"""const A = {{}}, S = {{board: {{}}}}, STG = [], addVersion = () => 0, seen = [], load = {handler}, isNum = x => typeof x === 'number', clone = x => JSON.parse(JSON.stringify(x));
      const L = {{modes: () => A.vars}}, E = {{cfg: {{}}, states: {{pc: {{state: 'solve'}}}}}}; let file; {modes}
      const whole = () => '', normalise = x => x, key = () => '', send = () => 0, api = async (m, u, b) => (file = b.config), emit = (e, d) => {{ if (e === 'load') load(d); seen.push(e); }}, api_ = {{resolved: async () => ({{operating: {{pc: 4e6}}}}), {save}}};
      (async () => {{ A.vars = {{k: {{state: 'limit', max: 1}}}}; await api_.save('n'); const hand = clone(file); hand.operating.pc = 5e6;
        console.log(JSON.stringify([A.vars, E.states, 'modes' in E.cfg, takeModes(clone(file)), takeModes(hand), seen])); }})();""")
    chips, core = {"k": {"state": "limit", "max": 1}}, {"pc": {"state": "solve"}}
    assert out == [chips, core, False, {"inputs": chips, "core": core}, {"inputs": chips, "core": {}}, ["load", "saved"]]      # a pressure changed by hand in the file is not solved again
