"""Wall round the swirl chambers, swapped cold-flow circuits and element counts (issues 256, 252 and 249)."""
import json
import math
from pathlib import Path

import pytest
from pydantic import ValidationError

from bsep_sim import cli
from bsep_sim.engine import analysis, io
from bsep_sim.engine.config import EngineConfig
from bsep_sim.injector import cold_flow as cf, cstar_model as cm, design, layout, swirl as sw
from test_injector_geometry import _config as coax
from test_injector_types import _config

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


@pytest.fixture(scope="module")
def res():
    return analysis.analyze(io.load(DEMO).model_copy(update=dict(losses=None, structures=None, transient=None)))


def _walls(g):
    """Metal round each swirl chamber of a geometry block, worked out from its dimensions."""
    out = {}
    for k in ("ox", "fuel"):
        p = g["element"][k]
        if "swirl_chamber_d_mm" in p:
            out[k] = math.hypot(p["inlet_arm_radius_mm"] + p["inlet_hole_d_mm"] / 2, p["inlet_length_mm"]) - p["swirl_chamber_d_mm"] / 2
    return out


def _wall_rows(g):
    return [c for c in g["checks"] if c["name"].endswith("wall round the swirl chamber")]


# ---------- 256: the wall the inlets start in ----------
def test_sized_inlets_keep_the_web(res):
    """The case of the issue: 0.46 and 0.48 mm were left against 1.0 mm."""
    d = design.size(res)
    assert _walls(d["geometry"]) == pytest.approx(dict(ox=1.0, fuel=1.0), abs=1e-6)
    assert [c["ok"] for c in _wall_rows(d["geometry"])] == [True, True]
    for r in d["resized"]:
        assert r["dp_friction_bar"] == pytest.approx(r["dp_design_bar"], rel=1e-5)          # the longer inlets are in the pressure drop
        assert r["l_in_mm"] > r["inlet_usual_length_mm"]
    assert sum("inlets lengthened from" in f for f in d["flags"]) == 2


def test_inlet_length_by_hand():
    """R_vc 3 mm and a web of 1 mm: the corner must lie at 4 mm, so l = sqrt(16 - 9) = 2.6458 mm."""
    assert design.wall_length(3e-3, 1e-3) == pytest.approx(math.sqrt(7) * 1e-3)


def test_usual_length_stays_when_it_leaves_enough(res):
    inj = coax(layout=dict(min_web=0.3e-3)).injector
    d = design.size(res, inj)
    assert not any("lengthened" in f for f in d["flags"]) and all(v > 0.3 for v in _walls(d["geometry"]).values())
    ox, fuel = d["resized"]
    assert ox["l_in_mm"] == pytest.approx(2 * ox["r_in_mm"]) and fuel["l_in_mm"] == pytest.approx(3 * fuel["r_in_mm"])


@pytest.mark.parametrize("web", [0.5e-3, 1e-3, 2e-3, 4e-3])
def test_web_is_kept_in_every_swirl_type(res, web):
    for inj in (coax(layout=dict(min_web=web)).injector, _config("single_swirl", layout=dict(min_web=web)).injector,
                _config("simplex_swirl", layout=dict(min_web=web)).injector, coax(layout=dict(min_web=web), resize_to_friction=False).injector):
        g = design.size(res, inj)["geometry"]
        assert min(_walls(g).values()) >= web * 1e3 - 1e-6 and all(c["ok"] for c in _wall_rows(g))


def test_finished_injector_with_a_thin_wall_fails_the_check(res):
    """Nothing given is changed. The check says how long the inlets would have to be."""
    ext = dict(source="made up", ox=dict(nozzle_diameter=4.6e-3, arm_radius=2.3e-3, inlet_diameter=1.8e-3, inlet_length=1.8e-3))
    g = design.size(res, coax(external=ext).injector)["geometry"]
    row = next(c for c in _wall_rows(g) if c["name"].startswith("LOx"))
    assert g["element"]["ox"]["inlet_length_mm"] == pytest.approx(1.8)
    assert row["value"] == pytest.approx(math.hypot(3.2, 1.8) - 3.2) and not row["ok"] and not g["buildable"]
    assert f"{math.sqrt(4.2 ** 2 - 3.2 ** 2):.2f} mm long" in row["fix"]


def test_cstar_model_uses_the_same_element(res):
    _, gi, go, _, _ = cm.element_geometries(res)
    for g, r in zip((gi, go), design.size(res)["resized"]):
        assert (g.R_n * 1e3, g.r_in * 1e3, g.l_in * 1e3) == pytest.approx((r["R_n_mm"], r["r_in_mm"], r["l_in_mm"]), rel=1e-9)


def test_a_stage_that_cannot_be_resized_says_so(res, monkeypatch):
    monkeypatch.setattr(design, "to_friction", lambda g, rho, mu, mdot, dp, web: (design._fit(g, 1.0, web), None))
    for inj in (res.config.injector, _config("single_swirl").injector):
        d = design.size(res, inj)
        assert any("Not re-sized" in f for f in d["flags"]) and any("this injector needs" in f for f in d["flags"])


def test_friction_model_accepts_the_longer_inlet(res):
    d = design.size(res)
    fl, r = d["fluids"], d["resized"][0]
    g = sw.SwirlGeometry(R_n=r["R_n_mm"] * 1e-3, R_in=r["R_in_mm"] * 1e-3, r_in=r["r_in_mm"] * 1e-3, n=r["n_inlets"], l_in=r["l_in_mm"] * 1e-3,
                         l_n=r["l_n_mm"] * 1e-3, R_vc=(r["R_in_mm"] + r["r_in_mm"]) * 1e-3)
    assert sw.analyze(g, fl["rho_ox"], fl["dp_ox"], fl["mu_ox"], model="friction").mdot == pytest.approx(r["mdot_element"], rel=1e-5)


# ---------- 252: swapped circuits ----------
def _pair(out, ox, fuel, swapped=False):
    """Perfect water readings at 8 bar of an injector that flows ox and fuel times its design CdA, labelled right or the wrong way round."""
    fl, rows = out["fluids"], []
    for key, i, scale in (("ox", 0, ox), ("fuel", 1, fuel)):
        cda = scale * out["elements"][i]["mdot_element"] * out["n_elements"] / math.sqrt(2 * fl["rho_" + key] * fl["dp_" + key])
        label = {"ox": "fuel", "fuel": "ox"}[key] if swapped else key
        rows.append(f"{label},test,8,{cda * math.sqrt(2 * 998.4 * 8e5):.6f}")
    return "circuit,kind,p_up_bar,mdot_kg_s\n" + "\n".join(rows)


def test_swap_with_a_common_error_is_named(res, tmp_path, capsys):
    """The case of the issue: both readings 5 % low as well, which gave 1.036 and 0.871 and was written into the design."""
    out = design.size(res)
    text = _pair(out, 0.95, 0.95, swapped=True)
    d = cf.run(res.config, text)
    assert (d["circuits"]["ox"]["ratio"], d["circuits"]["fuel"]["ratio"]) == pytest.approx((1.036, 0.871), abs=2e-3)
    assert len(d["refused"]) == 1 and "not swapped" in d["refused"][0]
    f, new = tmp_path / "p.csv", tmp_path / "new.yaml"
    f.write_text(text, encoding="utf-8")
    assert cli.main(["coldflow", str(DEMO), str(f), "-o", str(tmp_path / "o.json"), "--write-config", str(new)]) != 0 and not new.exists()
    assert "swapped" in capsys.readouterr().err


@pytest.mark.parametrize("both", [0.75, 0.95, 1.0, 1.05, 1.3])
def test_a_common_error_does_not_hide_or_invent_a_swap(res, both):
    out = design.size(res)
    assert cf.run(res.config, _pair(out, both, both, swapped=True))["refused"]
    assert cf.run(res.config, _pair(out, both, both))["refused"] == []


def test_equal_circuits_say_that_a_swap_cannot_be_seen():
    c = lambda cda, d: dict(cda_mm2=cda, design_cda_mm2=d, ratio=cda / d, cd=0.2)                              # noqa: E731
    assert cf.swap_check(dict(ox=c(10.5, 10.0), fuel=c(9.8, 10.1)))["state"] == "not checked"
    assert cf.swap_check(dict(ox=c(12.0, 10.0), fuel=c(10.0, 10.0)))["state"] == "not checked"                 # equal designs, 20 % apart: neither order fits
    assert cf.swap_check(dict(ox=c(12.0, 10.0), fuel=c(10.0, 12.0)))["state"] == "swapped"
    assert cf.swap_check(dict(ox=c(12.0, 10.0))) is None


# ---------- 270: a right reading refused as a swap, and the flag of lengthened inlets ----------
def _circuit(ratio, design):
    return dict(cda_mm2=ratio * design, design_cda_mm2=design, ratio=ratio, cd=0.2)


def test_designs_close_together_are_not_refused_as_a_swap():
    """The first case of the issue: designs 2.5 % apart, readings of 1.03 and 1.00."""
    c = dict(ox=_circuit(1.03, 10.0), fuel=_circuit(1.0, 10.25))
    d = cf.swap_check(c)
    assert d["state"] == "not checked" and "one coaxial swirl injector in two fires" in d["text"]
    assert cf.swap_check(dict(ox=_circuit(1.0, 10.0), fuel=_circuit(1.0, 11.0))) == dict(state="ok", text="")


def test_a_swap_never_passes_without_a_word():
    """Every pair of designs up to 40 % apart and every injector within the limit: swapped labels are named or NOT CHECKED, right ones are never refused."""
    seen = set()
    for limit in (cf.PAIR_FRICTION, cf.PAIR_PLAIN):
        for apart in (-0.4, -0.2, -0.09, -0.05, -0.01, 0.0, 0.01, 0.025, 0.05, 0.09, 0.15, 0.25, 0.4):
            for part in (-0.999, -0.6, -0.3, 0.0, 0.3, 0.6, 0.999):
                off, d = (1 + limit) ** part, (10.0, 10.0 * math.exp(apart))                  # design CdA, and ox over fuel of the real injector
                right = dict(ox=_circuit(off, d[0]), fuel=_circuit(1.0, d[1]))
                wrong = dict(ox=_circuit(d[1] / d[0], d[0]), fuel=_circuit(off * d[0] / d[1], d[1]))
                r, w = (cf.swap_check(c, limit)["state"] for c in (right, wrong))
                assert w != "ok" and r != "swapped", (limit, apart, part, r, w)
                seen |= {r, w}
    assert seen == {"ok", "swapped", "not checked"}


def test_designs_5_percent_apart_with_an_injector_5_percent_off():
    """Swapped labels: 1.05 x 1 / 1.05 on one circuit. It was accepted without a word."""
    d = cf.swap_check(dict(ox=_circuit(1.05, 10.0), fuel=_circuit(1.05 / 1.05, 10.5)))
    assert d["state"] == "not checked" and "Check the labels" in d["text"]


def test_an_injector_sized_without_friction_has_the_wider_limit(res):
    """The demo engine sized without friction. The published pair is 14.8 % apart against that size: right labels were refused and swapped ones passed."""
    cfg = res.config.model_copy(update=dict(injector=type(res.config.injector).model_validate(dict(res.config.injector.model_dump(exclude_unset=True), resize_to_friction=False))))
    out = design.size(analysis.analyze(cfg))
    assert cf.pair_limit(design.size(res))[0] == cf.PAIR_FRICTION and cf.pair_limit(out)[0] == cf.PAIR_PLAIN
    for swapped in (False, True):
        d = cf.run(cfg, _pair(out, 1.147, 1.0, swapped=swapped))
        assert d["swap"] == "not checked" and d["refused"] == [] and any("swapped circuits: NOT CHECKED" in f and "without friction" in f for f in d["flags"])
    d = cf.run(cfg, _pair(out, 1.0, 1.0, swapped=True))
    assert d["swap"] == "swapped" and len(d["refused"]) == 1


def test_holes_say_that_no_pair_is_held():
    limit, basis = cf.pair_limit(dict(elements=[dict(A_total_mm2=1.0), dict(A_total_mm2=1.0)], resized=[]))
    assert limit == cf.PAIR_PLAIN and "Nothing is held for this kind" in basis


def test_the_scored_fires_give_the_largest_difference_between_circuits():
    import csv
    rows = [r for r in csv.DictReader((ROOT / "data/validation/injector_swirl_e4_cda.csv").open(encoding="utf-8")) if r["scored"] == "True"]
    for held, column in ((cf.PAIR_FRICTION, "resid_friction_pct"), (cf.PAIR_PLAIN, "resid_inviscid_pct")):
        q = {(r["fire"], r["circuit"]): 1 + float(r[column]) / 100 for r in rows}
        pairs = [q[f, "IPA"] / q[f, "LOX"] - 1 for f in {r["fire"] for r in rows}]
        assert len(pairs) == 2 and max(pairs) <= held == pytest.approx(max(pairs), abs=1e-5)


def test_a_swap_refusal_says_that_it_can_be_wrong(res):
    """The second case: right labels on the demo engine, 1.10 and 1.00 times the design."""
    d = cf.run(res.config, _pair(design.size(res), 1.10, 1.00))
    assert len(d["refused"]) == 1 and "This check can be wrong" in d["refused"][0] and "9." in d["refused"][0]
    d = cf.run(res.config, _pair(design.size(res), 1.03, 1.00))
    assert d["refused"] == [] and not any("swapped" in f for f in d["flags"])


def test_lengthened_inlets_stay_named_beside_a_measured_coefficient(res):
    raw = dict(res.config.injector.model_dump(exclude_unset=True), layout=dict(min_web=0.0015))
    named = lambda ext: [f for f in design.size(res, type(res.config.injector).model_validate(dict(raw, external=ext)))["flags"] if "inlets lengthened" in f]      # noqa: E731
    assert len(named(None)) == 2
    assert len(named(dict(source="water test", ox=dict(cd=0.25)))) == 2
    assert len(named(dict(source="drawing", ox=dict(inlet_length=0.004)))) == 1


# ---------- 252: element counts ----------
def test_rings_are_bounded_together():
    with pytest.raises(ValidationError, match="rings hold 1001 elements together, at most 1000"):
        layout.Layout(rings=[dict(n=1000, radius=0.02), dict(n=1, radius=0.0)])
    assert len(layout.Layout(rings=[dict(n=5, radius=0.01 + 1e-4 * i) for i in range(200)]).rings) == 200


@pytest.mark.parametrize("n", ["0", "1001", "100000"])
def test_elements_option_has_the_limit_of_the_config(n, tmp_path, capsys):
    assert cli.main(["injector", str(DEMO), "--elements", "4", n, "-o", str(tmp_path / "o.json")]) != 0
    err = capsys.readouterr().err
    assert f"{n} elements, the count must be 1 to 1000" in err and "Traceback" not in err and not (tmp_path / "o.json").exists()


# ---------- 249: what was left ----------
@pytest.mark.parametrize("where, key", [("orifice_injector", "cd_ox"), ("orifice_injector", "cd_fuel")])
def test_tiny_coefficients_are_refused_by_name(where, key):
    d = io.load(ROOT / "tests/data/designs-before-alpha-2/example_2kN_30bar_lox_rp1.yaml").model_dump(mode="json")
    d[where][key] = 1e-300
    with pytest.raises(ValidationError, match=f"{key}[\\s\\S]*greater than or equal to 0.001"):
        EngineConfig.model_validate(d)


@pytest.mark.parametrize("text", ["circuit,kind,p_up_bar,mdot_kg_s\nox,test,1e308,0.5", "circuit,kind,p_up_bar,mdot_kg_s\nox,test,4,1e-300",
                                  "circuit,kind,p_up_bar,p_up_bar,mdot_kg_s\nox,test,4,5,0.5", "circuit,kind,p_up_bar,mdot_kg_s\nox,zero,-5,\nox,test,4,0.5"])
def test_cold_flow_slips_are_messages_on_the_command_line(text, tmp_path, capsys):
    f = tmp_path / "p.csv"
    f.write_text(text, encoding="utf-8")
    assert cli.main(["coldflow", str(DEMO), str(f), "-o", str(tmp_path / "o.json")]) != 0
    err = capsys.readouterr().err
    assert "cold-flow table" in err and "Traceback" not in err


def test_result_is_plain_json(res):
    json.dumps(design.size(res), allow_nan=False)
