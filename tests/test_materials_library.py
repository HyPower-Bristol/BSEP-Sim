"""Material library, comparison and what-if table (materials/library.py, docs/models/materials.md)."""
import csv
import json
from pathlib import Path

import pytest

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.materials import library as lib, registry as rg
from bsep_sim.server import cae_studies as cs, tier3

ROOT = Path(__file__).resolve().parents[1]
FILES = sorted(p.stem for p in (ROOT / "bsep_sim/tables/materials").glob("*.csv"))
JS = ROOT / "bsep_sim/web/cae/js"


@pytest.fixture(scope="module")
def demo():
    return io.load(ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml")


def test_every_table_and_liner_is_listed_with_a_source():
    e = lib.index()
    assert {x["name"] for x in e if x["kind"] == "table"} == set(FILES) and {x["name"] for x in e if x["kind"] == "liner"} == set(rg.NAMES)
    assert all(x["props"] and x["sources"] and x["family"] != "Other" for x in e)
    json.dumps(e, allow_nan=False)


def test_any_two_tables_can_be_plotted_together():
    """Every pair that shares a property gives two or more curves in one unit, with only the points of the files."""
    ids = ["table:" + n for n in FILES]
    for a, b in zip(ids, ids[1:] + ids[:1]):
        shared = set(lib.tables()[a[6:]]["props"]) & set(lib.tables()[b[6:]]["props"])
        for p in shared:
            d = lib.compare([a, b], p)
            assert {s["id"] for s in d["series"]} == {a, b} and not d["missing"] and d["unit"] == lib.UNITS[p]
            assert all(s["T"] == sorted(s["T"]) and len(s["T"]) == len(s["v"]) and s["source"] for s in d["series"])
    d = lib.compare(ids[:2] + ["liner:IN718"], "yield")
    assert "liner:IN718" in {s["id"] for s in d["series"]}


def test_units_of_different_files_become_one():
    cp = {s["id"]: s for s in lib.compare(["table:grcop42_lpbf_HIP_Chen2023", "table:narloyz_wrought_STA_EspositoZabora1975"], "cp")["series"]}
    assert cp["table:grcop42_lpbf_HIP_Chen2023"]["v"][0] == pytest.approx(384.0)                 # printed 0.384 J/(g K)
    assert cp["table:narloyz_wrought_STA_EspositoZabora1975"]["v"][0] == pytest.approx(374.6)
    e = lib.series("table:grcop84_wrought_extruded_Ellis2000_Minneci2021", "thermal_strain")[0]
    assert 0 < e["v"][-1] < 0.03                                                                     # printed in percent


def test_missing_and_wrong_requests_are_named():
    d = lib.compare(["liner:GRCop42_LPBF_HIP", "liner:IN718"], "yield")
    assert d["missing"] == ["liner:GRCop42_LPBF_HIP"]
    for bad in ((["liner:nope"], "k"), (["table:nope"], "k"), (["liner:IN718"], "colour"), ([], "k"), (["liner:" + n for n in rg.NAMES[:7]], "k")):
        with pytest.raises(ValueError):
            lib.compare(*bad)


def test_preview_never_extends_the_data():
    for T in (293.15, 600.0, 1200.0):
        for c in lib.cards(T)["liners"]:
            for r in c["props"]:
                if r["value"] is None:
                    assert r["why"]
                elif r["T_hi"] - r["T_lo"] > 1:
                    assert rg.get(c["liner"]).props[r["prop"]].inside(T)
    c = lib.card("GRCop42_wrought_extruded", 600.0)
    assert "GRCop-84" in next(r for r in c["props"] if r["prop"] == "E")["borrowed"]
    with pytest.raises(ValueError):
        lib.cards(-5.0)


def test_heat_flux_at_first_yield_by_hand():
    """GRCop-84 at 700 K with numbers read from its tables."""
    k, sy, E, nu, a = 304.3, 126.69e6, 74.719e9, 0.402, 19.0e-6
    assert lib.yield_flux("GRCop84_wrought", 700.0) == pytest.approx(2 * (1 - nu) * k * sy / (E * a), rel=2e-3)
    assert lib.yield_flux("GRCop84_wrought", 1000.0) is None and lib.yield_flux("GRCop42_LPBF_HIP", 700.0) is None


# ---------- the property sets added for issue 228 ----------
def _rows(name):
    with open(ROOT / f"bsep_sim/tables/materials/{name}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(q for q in f if not q.startswith("#")))


def test_added_sets_are_complete():
    for n in ("OFHC_annealed", "NARloyZ_wrought_STA", "GRCop42_wrought_extruded", "GRCop84_HIP_powder"):
        assert not rg.get(n).missing(("k", *rg.STRUCTURAL_REQUIRED, *rg.TRANSIENT_REQUIRED)), n
        assert rg.get(n).T_wg_limit and rg.get(n).T_wg_limit_basis
    assert rg.get("AlSi10Mg_LPBF_stressrelief350C").missing(rg.STRUCTURAL_REQUIRED) == ["nu"]


def test_figure_readings_agree_with_the_tables_of_the_same_report():
    """NASA CR-134806 pages 12 and 19 print room-temperature values beside the figures."""
    want = dict(OFHC_annealed=dict(k=390, rho=8913, E=114.5, **{"yield": 53}, uts=220.6), NARloyZ_wrought_STA=dict(k=295, cp=373, rho=9134, E=127.5, **{"yield": 192}, uts=314))
    for n, props in want.items():
        for p, v in props.items():
            assert rg.get(n).props[p].at(294.3) == pytest.approx(v, rel=0.015), (n, p)
        s = rg.get(n).props["thermal_strain"]
        assert (s.at(533.15) - s.at(294.3)) / (533.15 - 294.3) == pytest.approx(17.2e-6, rel=0.02)     # printed mean 70 to 500 F


def test_grcop84_equations_by_hand():
    m = rg.get("GRCop84_HIP_powder")
    assert m.tensile(773.15)["Sy"] == pytest.approx((155.3 + 0.0686 * 773.15 - 1.70e-4 * 773.15 ** 2) * 1e6, rel=1e-3)
    assert m.tensile(773.15)["Su"] == pytest.approx((454.4 - 0.420 * 773.15 + 3.33e-5 * 773.15 ** 2) * 1e6, rel=1e-3)


def test_strength_tables_are_physical():
    """Tensile strength is not below yield at any common temperature. 5 % is left for separate regressions that cross: those of extruded
    GRCop-84 give 100.2 and 96.2 MPa at 873 K, with standard errors of 11 and 22 MPa. The old reading of extruded GRCop-42 was 11 to 23 % off."""
    for n in FILES:
        x = lib.tables()[n]["props"]
        for lab, y in x.get("yield", {}).items():
            u = x.get("uts", {}).get(lab)
            for T, v in zip(y["T"], y["v"]):
                if u and T in u["T"] and y["T"].count(T) == 1:
                    assert u["v"][u["T"].index(T)] > v * 0.95, (n, lab, T)


# ---------- other liners in a design ----------
def test_what_if_table_says_what_was_not_checked(demo):
    own = demo.model_copy(update=dict(limits={k: v for k, v in demo.limits.items() if k != "T_wg_max"}))      # each liner held to its own limit
    d = cs.st_materials(own, dict(liners=["OFHC_annealed", "GRCop42_LPBF_HIP", "IN718_wrought_Haynes"]), tier3.Ctx())
    a, b, c = d["rows"]
    assert a["wall_margin_K"] < 0 and a["feasible"] is False and "beyond the held data" in a["stress_state"] and a["stress_ok"] is False
    assert b["stress_state"].startswith("NOT CHECKED: no data for") and b["stress_ok"] is None and b["feasible"] is None
    assert c["min_sf_yield"] == pytest.approx(0.0728, abs=1e-3)                                       # the value of the design itself
    bare = cs.st_materials(demo.model_copy(update=dict(structures=None)), dict(liners=["IN718"]), tier3.Ctx())["rows"][0]
    assert bare["stress_state"] == "NOT CHECKED: no structures block"


def test_command_line(tmp_path, capsys):
    out = tmp_path / "c.json"
    assert cli.main(["materials", "NARloyZ_wrought_STA", "cucrzr_wrought_coldworked44_ARIES", "--property", "yield", "-o", str(out)]) == 0
    assert "193.3" in capsys.readouterr().out and len(json.loads(out.read_text(encoding="utf-8"))["series"]) == 2
    assert cli.main(["materials", "OFHC_annealed", "--T", "1000"]) == 0
    assert "NOT HELD" in capsys.readouterr().out
    assert cli.main(["materials", "nope"]) != 0


def test_page_previews_before_it_assigns():
    s = (JS / "st_material.js").read_text(encoding="utf-8")
    pick = s[s.index("closest('tr[data-mpick]')"):]
    assert "engine.edit" not in pick[:pick.index("return;")] and "#matUse" in s and "NOT CHECKED: no limit held" in (JS.parents[2] / "server/cae_studies.py").read_text(encoding="utf-8")


def test_narloy_specific_heat_against_its_grid_lines():
    """Fig. 13 of CR-134806 is printed about 1 deg off level. Its curve meets the 418.6 J/(kg K) line between 700 and 811 K."""
    cp = rg.get("NARloyZ_wrought_STA").props["cp"]
    assert cp.at(700.0) < 418.6 < cp.at(800.0) and cp.at(400.0) == pytest.approx(388, abs=3)


def test_hiped_grcop84_limit_is_where_it_meets_the_stated_criterion():
    m = rg.get("GRCop84_HIP_powder")
    assert m.props["yield"].at(m.T_wg_limit) == pytest.approx(100.0, abs=1.0)


def test_a_copper_liner_is_not_held_to_a_limit_typed_for_in718(demo):
    assert demo.limits["T_wg_max"] == {"max": 1255} or demo.limits["T_wg_max"]["max"] == 1255
    d = cs.st_materials(demo, dict(liners=["OFHC_annealed", "NARloyZ_wrought_STA"]), tier3.Ctx())
    for r in d["rows"]:
        assert r["limit_K"] == rg.get(r["liner"]).T_wg_limit < r["T_wg_max_K"] and r["wall_state"] == "above the limit"
