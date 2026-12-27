# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Wall, buckling, flange and seal checks of a nozzle extension and its material tables. Every formula has a hand calculation or an
independent derivation beside it (docs/models/nozzle-extension.md, section Structural checks)."""
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from bsep_sim.engine import io
from bsep_sim.engine.hardware import freeze
from bsep_sim.engine.offdesign import FireSetting
from bsep_sim.materials import extension as xm, registry
from bsep_sim.nozzle import extension as ex, extension_structure as es

ROOT = Path(__file__).resolve().parents[1]
JOINT = dict(seal_diameter=0.075, n_bolts=12, bolt_stress_area=14.2e-6, bolt_proof_strength=600e6, bolt_uts=800e6, gasket_load=2000.0,
             preload_stress=300e6, bolt_circle=0.085, outer_diameter=0.096, thickness=0.006, T_flange=600.0, T_bolt=500.0, T_seal_max=700.0)


class Cone:
    """Straight cone of radius r1 to r2 over the length L, joint at x = 0."""
    def __init__(self, r1, r2, L):
        self.r1, self.r2, self.L = r1, r2, L

    def radius(self, x):
        return self.r1 + (self.r2 - self.r1) * np.asarray(x) / self.L


# --- buckling -------------------------------------------------------------------------------------------------------------

def test_cone_buckling_hand_calculation():
    """SP-8019 eqs 1, 2, 5 to 8. E 100 GPa, nu 0.3, t 1 mm, r 50 to 100 mm, half-angle 20 deg."""
    a = math.radians(20.0)
    c = es.cone_buckling(100e9, 0.3, 1e-3, 0.05, 0.10, 0.05 / math.tan(a))
    # E t2 cos2(20) / sqrt(3 x 0.91) = 1e5 x 0.883022 / 1.652271 = 53443 N
    assert c["P"] == pytest.approx(0.33 * 2 * math.pi * 53443.0, rel=1e-4)
    assert c["M"] == pytest.approx(0.41 * math.pi * 0.05 * 53443.0, rel=1e-4)
    # rho = 0.075 / 0.939693 = 0.0798133 m, slant 0.05 / sin(20) = 0.146190 m, rho/t = 79.8133
    # p = 0.92 x 1e11 x 0.75 / (1.831650 x 79.8133^2.5 = 56910.5) = 0.6619 MPa
    assert c["p_with_ring"] == pytest.approx(0.6619e6, rel=1e-3)
    assert c["p"] == c["p_with_ring"] and (c["gamma_axial"], c["gamma_bending"]) == (0.33, 0.41)


def test_buckling_without_a_ring_is_the_long_tube_value():
    kw = dict(E=100e9, nu=0.3, t=1e-3, r1=0.05, r2=0.10, L=0.05 / math.tan(math.radians(20.0)))
    free = es.cone_buckling(exit_ring=False, **kw)
    # classical long tube: E / (4 (1 - nu2)) (t / r)^3 with r = 79.8133 mm = 54036 Pa, times the SP-8007 factor (at most 1)
    classical = 100e9 / (4 * 0.91) / 79.8133 ** 3
    assert 0.5 * classical < free["p"] <= classical * 1.001
    assert free["p"] < es.cone_buckling(**kw)["p"]


def test_shallow_cone_uses_the_equivalent_cylinder():
    c = es.cone_buckling(100e9, 0.3, 1e-3, 0.0995, 0.1005, 0.2)
    f = math.sqrt(100.0) / 16
    assert c["gamma_axial"] == pytest.approx(1 - 0.901 * (1 - math.exp(-f)), rel=1e-4)
    assert c["gamma_bending"] == pytest.approx(1 - 0.731 * (1 - math.exp(-f)), rel=1e-4)
    # and the classical cylinder load 2 pi E t2 / sqrt(3 (1 - nu2)) as the angle goes to zero
    assert c["P"] / c["gamma_axial"] == pytest.approx(2 * math.pi * 100e9 * 1e-6 / math.sqrt(3 * 0.91), rel=1e-4)


def test_buckling_ratio_adds_and_ignores_tension():
    crit = dict(P=100.0, M=10.0, p=5.0)
    assert es.buckling_ratio(crit, 20.0, -3.0, 1.0) == pytest.approx(0.2 + 0.3 + 0.2)
    assert es.buckling_ratio(crit, -20.0, 0.0, -1.0) == 0.0


# --- loads and stress -----------------------------------------------------------------------------------------------------

def test_wall_force_sign_and_balance_on_a_cone():
    """Uniform pressure on a cone pushes it forward with p pi (r2^2 - r1^2). Ambient above the wall pressure pulls it aft."""
    con, xs = Cone(0.05, 0.10, 0.2), np.linspace(0, 0.2, 400)
    A = math.pi * (0.10 ** 2 - 0.05 ** 2)
    _, F, _ = es.section_loads(con, xs, np.full(400, 2e5), 0.0)
    assert F[0] == pytest.approx(2e5 * A, rel=1e-6) and F[-1] == 0.0
    _, F, _ = es.section_loads(con, xs, np.full(400, 0.4e5), 1e5)
    assert F[0] == pytest.approx(-0.6e5 * A, rel=1e-6)
    _, _, M = es.section_loads(con, xs, np.zeros(400), 0.0, 50.0, 0.12)
    assert M[0] == pytest.approx(6.0) and M[-1] == 0.0


def test_wall_stress_against_closed_cylinder():
    """Cylinder r 50 mm, t 1 mm at 1 MPa: hoop p r / t = 50 MPa. A forward force of 1 kN: 1000 / (2 pi 0.05 0.001) = 3.183 MPa compression.
    A moment of 10 N m: 10 / (pi 0.05^2 0.001) = 1.273 MPa."""
    h, a, b = es.wall_stress(0.05, 1e-3, 1.0, 1e6, 1000.0, 10.0)
    assert (h, a, b) == (pytest.approx(50e6), pytest.approx(-1.9099e6, rel=1e-3), pytest.approx(-4.4563e6, rel=1e-3))


def test_strength_margins_ductile_and_brittle():
    m = xm.get("Ti6Al4V")
    ms, v, a, _ = es.strength_margin(m, 294.26, 100e6, -100e6, 0.0, 1.5)
    assert v == pytest.approx(math.sqrt(3) * 100e6) and a == pytest.approx(868.739e6, rel=1e-5)
    assert ms == pytest.approx(868.739 / (1.5 * 173.205) - 1, rel=1e-5)
    g = xm.get("Graphite_ATJS")                            # tension governs: 27.56 MPa against 90.3 MPa in compression
    ms, v, a, _ = es.strength_margin(g, 294.26, 10e6, -20e6, 0.0, 1.0)
    assert (v, ms) == (10e6, pytest.approx(1.75618, rel=1e-4))
    ms, *_ = es.strength_margin(m, 1000.0, 1e6, 0.0, 0.0, 1.0)
    assert ms is None                                      # beyond the held data: unknown


def test_the_outside_load_bends_the_flange_from_the_bore():
    """The pull of the shell reaches the flange at the bore, 6.5 mm from the bolts. The seal, 5 mm from them, holds only the preload."""
    s = es.ExtensionStructure(joint=JOINT)
    m, b = xm.get("Ti6Al4V"), registry.get("IN718")
    for F in (0.0, 500.0, 2e4):
        jt, _ = es.joint_checks(m, b, s, dict(vacuum=dict(axial_forward=-F, moment=0.0)), 0.036, 700.0, 0.0, 1e5)
        pre = 12 * 14.2e-6 * max(300e6, jt["preload_hot"])
        hand = es.flange_y(96 / 72) * (F * 0.0065 + pre * 0.005) / (0.006 ** 2 * 0.072)
        assert jt["bolt_total"] == pytest.approx(F + pre) and jt["flange_stress"] == pytest.approx(hand)
        old = es.flange_ring_stress(F + pre, 0.085, 0.075, 0.072, 0.096, 0.006)
        assert jt["flange_stress"] / old - 1 == pytest.approx(0.3 * F / (F + pre), abs=1e-9)          # what the seal alone left out


# --- flange ---------------------------------------------------------------------------------------------------------------

def _plate_y(K, nu=0.3):
    """Y of a loose ring from plate theory: annular plate, inner radius 1, outer K, moment per length at both edges adding up to the
    couple. w' = C1 r + C2 / r, Mr = -D [(1 + nu) C1 - (1 - nu) C2 / r^2], M_theta = -D [(1 + nu) C1 + (1 - nu) C2 / r^2]. A uniform twisting
    couple m per unit length of mean circumference enters as ring shear Q = m / (K - 1) between the edges."""
    # shear per length at radius r: V / (2 pi r) with V (K - 1) = M_total. Rotation phi solves phi'' + phi'/r - phi/r^2 = -Q0 / r (D = 1),
    # phi = C1 r + C2 / r - Q0 r ln(r) / 2, Q0 = V / (2 pi), both edges free of radial moment.
    Q0 = 1.0 / (2 * math.pi * (K - 1))
    mr = lambda r: ((1 + nu), -(1 - nu) / r ** 2, -Q0 / 2 * ((1 + nu) * math.log(r) + 1))
    A = np.array([mr(1.0)[:2], mr(K)[:2]])
    C1, C2 = np.linalg.solve(A, [-mr(1.0)[2], -mr(K)[2]])
    r = 1.0
    mt = (1 + nu) * C1 + (1 - nu) * C2 / r ** 2 - Q0 / 2 * nu
    return abs(6 * mt)                                     # stress 6 M_theta / h^2 for M_total = 1, bore diameter B = 2: Y = sigma h^2 B / M


@pytest.mark.parametrize("K,Y", [(1.2, 10.7496), (1.5, 4.961), (2.0, 2.9631)])
def test_flange_factor_from_plate_theory(K, Y):
    assert es.flange_y(K) == pytest.approx(Y, rel=1e-4)
    assert 2.0 * _plate_y(K) == pytest.approx(Y, rel=2e-3)


def test_bolt_tension_matches_the_bolt_by_bolt_sum():
    n, d, M, F = 12, 0.085, 7.0, 900.0
    y = d / 2 * np.cos(2 * math.pi * np.arange(n) / n)
    assert es.bolt_tension(F, M, n, d) == pytest.approx(F / n + M * y.max() / np.sum(y ** 2), rel=1e-12)


def test_joint_thermal_preload_and_separation():
    """Titanium flange and IN718 bolts: the preload changes by E_b (e_flange - e_bolt)."""
    s = es.ExtensionStructure(joint=JOINT)
    m, b = xm.get("Ti6Al4V"), registry.get("IN718")
    jt, rows = es.joint_checks(m, b, s, dict(vacuum=dict(axial_forward=-500.0, moment=3.0)), 0.036, 700.0, 0.0, 1e5)
    d = b.E(500.0) * (es.expansion(m, 600.0) - es.expansion(b, 500.0))
    assert jt["preload_change"] == pytest.approx(d)
    # by hand: titanium 9.08e-6 x 327 K = 2.97e-3, IN718 bolt about 13.4e-6 x 203 K = 2.7e-3, E about 187 GPa: a rise of about 50 MPa
    assert d == pytest.approx(50e6, rel=0.1)
    P = 500.0 / 12 + 4 * 3.0 / (12 * 0.085)                # 41.67 + 11.76 = 53.43 N, no wall pressure on the flange face
    assert jt["bolt_load"]["vacuum"] == pytest.approx(P) == pytest.approx(53.43, abs=0.01)
    r = {q["id"]: q for q in rows}
    assert r["bolt"]["value"] == pytest.approx(300e6 + d + P / 14.2e-6)
    assert r["separation"]["margin"] == pytest.approx(300e6 / ((12 * P + 2000.0) / (12 * 14.2e-6)) - 1)
    assert r["seal"]["margin"] == pytest.approx(700 / 600 - 1)
    with pytest.raises(ValueError, match="bore"):
        es.joint_checks(m, b, s, dict(vacuum=dict(axial_forward=0.0, moment=0.0)), 0.038, 700.0, 0.0, 1e5)


def test_known_failure_is_not_hidden_by_missing_data():
    m = xm.get("Ti6Al4V")
    con, xs = Cone(0.05, 0.10, 0.2), np.linspace(0, 0.2, 5)
    a = es.assess(m, es.ExtensionStructure(), contour=con, xs=xs, T_w=[900.0, 700.0, 600.0, 500.0, 400.0], t=1e-4, p_wall=np.full(5, 20e5), p_amb=0.0)
    q = [c for c in a["checks"] if c["id"] == "strength"][0]
    assert q["status"] == "fail" and a["status"] == "fail"
    a = es.assess(m, es.ExtensionStructure(), contour=con, xs=xs, T_w=[900.0, 700.0, 600.0, 500.0, 400.0], t=1e-3, p_wall=np.full(5, 1e4), p_amb=0.0)
    assert [c for c in a["checks"] if c["id"] == "strength"][0]["status"] == "unknown"


def test_missing_poisson_ratio_gives_the_lower_bound():
    con, xs = Cone(0.05, 0.10, 0.2), np.linspace(0, 0.2, 5)
    a = es.assess(xm.get("C103"), es.ExtensionStructure(exit_ring=True), contour=con, xs=xs, T_w=np.full(5, 1300.0), t=1e-3, p_wall=np.full(5, 1e4), p_amb=5e4)
    assert a["nu"] == 0.0 and a["critical"]["P"] < es.cone_buckling(a["E"], 0.3, 1e-3, 0.05, 0.10, 0.2)["P"]
    assert "lower bound" in [c for c in a["checks"] if c["id"] == "buckling"][0]["note"]


# --- material tables ------------------------------------------------------------------------------------------------------

def test_tables_reproduce_the_printed_values():
    c, t, g, q = (xm.get(n) for n in ("C103", "Ti6Al4V", "Graphite_ATJS", "CarbonCarbon"))
    assert c.value("yield", 1366.15) == 110 and c.value("k", 1386.15) == 40.7 and c.value("emissivity", 1473.15) == 0.40
    assert c.value("thermal_strain", 1366.15) == pytest.approx(7.9e-6 * 1073.0, rel=1e-4)
    assert t.value("yield", 294.26) == pytest.approx(126 * 6.894757, rel=1e-5) and t.value("k", 294.26 + 183.33) == pytest.approx(5.1 * 1.730735, rel=1e-3)
    assert g.value("uts", 294.26) == pytest.approx(np.mean([4070, 3920, 3950, 4050]) * 6.894757e-3, rel=1e-5)
    assert q.value("uts", 294.26) == pytest.approx(5.638 * 6.894757, rel=1e-5)
    # specific heat: Table 4 of TM-4787 against its fit. The report prints 0.041618 T, which gives 43 J/(g K) at 1093 K. With
    # 0.0041618 T the fit returns every row of the table.
    for T, v in zip(q.prop("cp").T, q.prop("cp").v):
        fit = -38.0528 + 0.0041618 * T + 741.254 / T - 0.707584 * math.sqrt(T) + 19.0915 * math.log10(T)
        assert v == pytest.approx(1000 * fit, abs=6.0)
    for m in (c, t, g, q):
        assert m.T_wg_limit and m.T_wg_limit_basis and m.name not in registry.NAMES
        with pytest.raises(ValueError):
            m.value("uts", m.T_wg_limit + 5.0)


def test_every_borrowed_table_says_so():
    assert set(xm.get("Graphite_ATJS").borrowed()) == {"k", "cp", "thermal_strain"}
    assert set(xm.get("CarbonCarbon").borrowed()) == {"k", "cp", "thermal_strain"}
    assert xm.get("C103").missing(("nu",)) == ["nu"] and xm.get("Ti6Al4V").missing(("emissivity",)) == ["emissivity"]


# --- whole chain ----------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def hw():
    return freeze(io.load(ROOT / "configs/demo_3kN_40bar.yaml"))


def test_extension_of_the_demo_engine_end_to_end(hw):
    s = FireSetting(pc=40e5, of=1.2, eta_cstar=0.93)
    ch = ex.NozzleChange(eps=15.0, cooling="radiation", material="CarbonCarbon", thickness=3e-3, structure=dict(exit_ring=True, joint=JOINT))
    d = ex.evaluate_extension(hw, ch, s, losses=False).to_dict()
    st = d["structure"]
    json.dumps(d, default=float)
    assert {c["id"] for c in st["checks"]} == {"temperature", "strength", "buckling", "bolt", "separation", "flange", "seal"}
    assert st["loads"]["vacuum"]["axial_forward"] == pytest.approx(d["loads"]["axial_force_vacuum"], rel=2e-3)
    assert st["loads"]["ambient"]["axial_forward"] < 0 < st["loads"]["vacuum"]["axial_forward"]
    # the held emissivity closes the wall heat balance at the hottest station
    cool = d["cooling"]
    assert cool["emissivity"] == 0.76
    assert cool["q"][0] == pytest.approx(5.670374419e-8 * 0.76 * (1 + cool["f_i"]) * cool["T_w"][0] ** 4, rel=1e-4)


@pytest.mark.parametrize("burn, status", [(1.2, "pass"), (3.5, "unknown")])
def test_in718_above_its_creep_data_is_not_checked(hw, burn, status):
    """A 3 mm heat sink passes 1,033 K during the longer burn and stays under its strength limit of 1,255 K."""
    ch = ex.NozzleChange(eps=7.0, cooling="heat_sink", material="IN718", thickness=3e-3, burn=burn)
    d = ex.evaluate_extension(hw, ch, FireSetting(pc=40e5, of=1.2, eta_cstar=0.93), losses=False).to_dict()
    T, row = d["cooling"]["T_w_max"], {c["id"]: c for c in d["structure"]["checks"]}
    assert row["temperature"]["status"] == "pass" and T < 1255.0 and row["creep"]["status"] == status and row["creep"]["limit"] == 1033.0
    said = [f for f in d["flags"] if f.startswith("CREEP AND FATIGUE NOT CHECKED")]
    if status == "pass":
        assert T < 1033.0 and not said and row["creep"]["margin"] == pytest.approx(1033.0 / T - 1.0)
    else:
        assert T > 1033.0 and said and f"{T - 1033.0:.0f} K hotter" in row["creep"]["note"] and d["structure"]["status"] == "unknown"
        assert 0 < d["cooling"]["t_to_caution"] < burn and d["cooling"]["t_to_limit"] is None


def test_command_line_options():
    s = ex.structure_from_strings("fs_buckling=1.4,exit_ring=yes", "n_bolts=12,bolt_circle_mm=86,bolt_stress_area_mm2=14.2,preload_stress_MPa=150")
    m = es.ExtensionStructure(fs_buckling=s["fs_buckling"], exit_ring=s["exit_ring"])
    assert m.fs_buckling == 1.4 and m.exit_ring is True
    assert s["joint"]["bolt_circle"] == pytest.approx(0.086) and s["joint"]["bolt_stress_area"] == pytest.approx(14.2e-6)
    assert s["joint"]["preload_stress"] == pytest.approx(150e6)


def test_material_list_for_the_app():
    from bsep_sim.server.materials_curves import extension_materials
    d = {m["name"]: m for m in extension_materials()}
    assert set(d) == {"IN718", "CuCrZr", *xm.NAMES}
    assert d["C103"]["emissivity"]["v"] == [0.28, 0.40] and d["IN718"]["emissivity"] is None and d["CarbonCarbon"]["brittle"]
    json.dumps(list(d.values()))
