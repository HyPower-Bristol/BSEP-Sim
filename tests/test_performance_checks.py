# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent checks of the performance features (docs/verification/performance-checks.md). Each value is reached by another route than the code."""
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

from bsep_sim.engine import analysis
from bsep_sim.engine.config import EngineConfig
from bsep_sim.optimise import sweeps
from bsep_sim.validation import handcalc as H
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
G0 = 9.80665
# US Standard Atmosphere 1976 (NASA TM-X-74335), Table I, geopotential altitude H in m and pressure in mb, as read in tools/validate_flight_atmosphere.py
# from the page images. The sweep takes geometric altitude Z = r0 H/(r0 - H).
USSA = {6356766.0 * h / (6356766.0 - h): 100.0 * p for h, p in ((0, 1013.25), (11000, 226.32), (20000, 54.748), (32000, 8.6801))}


def cfg(chamber=None, cooling=None, **top):
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None)
    d["chamber"].update(chamber or {})
    d["cooling"][0]["n_stations"] = 40
    d["cooling"][0].update(cooling or {})
    d.update(top)
    return EngineConfig.model_validate(d)


def perfect_gas(tc, mw, g, eps, pa_pc):
    """c* and Cf of a perfect gas."""
    M = H.mach_from_eps(eps, g, True)
    return H.cstar_formula(g, 8314.462618 / mw, tc), H.cf_formula(g, eps, H.p_over_p0(M, g), pa_pc)


def test_pressure_sweep_against_a_perfect_gas():
    """L03: c*, Cf, thrust and flow at each Pc from Tc, M and gamma alone. The throat is sized for the thrust at every point."""
    c = cfg()
    r = sweeps.sweep_pc(c, pc=[15.0, 30.0, 45.0, 60.0])
    prev = 0.0
    for row in r.rows:
        cs, cf = perfect_gas(row["tc_K"], row["mw"], row["gamma"], row["eps"], 101325.0 / (row["pc_bar"] * 1e5))
        assert row["cstar_ideal"] == pytest.approx(cs, rel=0.01) and row["cf_amb"] == pytest.approx(cf, rel=0.02)
        at = 3000.0 / (row["pc_bar"] * 1e5 * cf)
        assert row["at_cm2"] == pytest.approx(at * 1e4, rel=0.02) and row["mdot"] == pytest.approx(row["pc_bar"] * 1e5 * at / (0.93 * cs), rel=0.03)
        assert row["isp_amb_eff"] > prev                     # sea-level Isp rises with Pc at a fixed area ratio while the flow stays attached
        prev = row["isp_amb_eff"]


def test_altitude_sweep_against_the_thrust_equation_and_the_standard_atmosphere():
    """L05 and E11: F = F_vac - p_a A_e with the printed pressures of the US Standard Atmosphere 1976."""
    c = cfg()
    r = sweeps.sweep_altitude(c, alt=list(USSA))
    a_e = r.rows[0]["at_cm2"] * 1e-4 * c.chamber.eps
    f_vac = 0.93 * r.rows[0]["isp_vac_ideal"] * G0 * r.rows[0]["mdot"]
    for row, (h, pa) in zip(r.rows, USSA.items()):
        assert row["p_amb_bar"] * 1e5 == pytest.approx(pa, rel=2e-3)
        assert row["thrust_N"] == pytest.approx(f_vac - pa * a_e, rel=1e-3)
        assert row["isp_amb_eff"] == pytest.approx((f_vac - pa * a_e) / (row["mdot"] * G0), rel=1e-3)
        assert row["mdot"] == pytest.approx(r.rows[0]["mdot"]) and row["r_t_mm"] == pytest.approx(r.rows[0]["r_t_mm"])      # the hardware stays the same
    assert r.rows[0]["thrust_N"] == pytest.approx(3000.0, rel=1e-6)


def test_thrust_sweep_scales_with_the_throat_area():
    """L07: at fixed Pc, O/F and area ratio the flow goes with thrust, the throat radius with its square root."""
    r = sweeps.sweep_throat(cfg(), thrust=[750.0, 3000.0, 6750.0]).rows
    assert [x["r_t_mm"] / r[1]["r_t_mm"] for x in r] == pytest.approx([0.5, 1.0, 1.5]) and [x["mdot"] / r[1]["mdot"] for x in r] == pytest.approx([0.25, 1.0, 2.25])
    assert r[1]["mdot_ox"] / r[1]["mdot_fuel"] == pytest.approx(1.2)
    for x, F in zip(r, (750.0, 3000.0, 6750.0)):                        # the sizes themselves, from the perfect gas: A_t = F / (Pc Cf), mdot = Pc A_t / (eta c*)
        cs, cf = perfect_gas(x["tc_K"], x["mw"], x["gamma"], x["eps"], 101325.0 / (x["pc_bar"] * 1e5))
        at = F / (x["pc_bar"] * 1e5 * cf)
        assert math.pi * (x["r_t_mm"] * 1e-3) ** 2 == pytest.approx(at, rel=0.02) and x["mdot"] == pytest.approx(x["pc_bar"] * 1e5 * at / (0.93 * cs), rel=0.03)


def test_design_from_a_throat_radius():
    """E02: the throat radius of the thrust design, given as input, returns the thrust. A radius 10 % larger gives 21 % more."""
    a = analysis.analyze(cfg(), run_regen=False)
    f = lambda k: analysis.analyze(cfg(dict(thrust=None, r_t=k * a.contour.r_t)), run_regen=False)          # noqa: E731
    b, c = f(1.0), f(1.1)
    assert b.thrust == pytest.approx(3000.0, rel=1e-9) and c.thrust == pytest.approx(1.21 * 3000.0, rel=1e-9)
    cs, cf = perfect_gas(b.perf.tc, b.perf.mw_chamber, b.perf.gamma_chamber, 6.0, 101325.0 / 40e5)
    assert b.thrust == pytest.approx(40e5 * math.pi * b.contour.r_t ** 2 * cf, rel=0.02) and b.mdot == pytest.approx(40e5 * math.pi * b.contour.r_t ** 2 / (0.93 * cs), rel=0.02)
    assert c.contour.r[0] / b.contour.r[0] == pytest.approx(1.1) and c.contour.x_exit / b.contour.x_exit == pytest.approx(1.1)


def test_delivered_thrust_coefficient_against_measured_lox_ethanol():
    """E07: CR-171714 PAT tests, written down in tools/validate_delivered_cf_ethanol.py before the comparison ran. Nothing is fitted."""
    d = pd.read_csv(ROOT / "data/validation/delivered_cf_cr171714.csv")
    dry = d[d.film_pct == 0]
    assert len(d) == 14 and len(dry) == 6
    assert dry.delivered_over_meas.between(1.005, 1.0105).all() and d.delivered_over_meas.between(0.98, 1.02).all()
    assert (d.ideal_over_meas > d.delivered_over_meas + 0.015).all()          # the loss models move the prediction towards the measurement


def test_low_cstar_efficiency_is_a_caution_on_thrust():
    """Issue 271. The limit is the lowest measured c* over CEA of those windows: test 166, 5124 ft/s at O/F 1.431 and 281 psia."""
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import validate_delivered_cf_ethanol as V
    res = analysis.analyze(V.config(281 * V.PSI, 1.431, (73 + 459.67) / 1.8, (-267 + 459.67) / 1.8), run_regen=False)
    assert 5124 * 0.3048 / res.perf.cstar == pytest.approx(analysis.CF_CHECKED_ETA, abs=5e-4)
    said = lambda eta: [f for f in analysis.analyze(cfg({}).model_copy(update=dict(operating=cfg({}).operating.model_copy(update=dict(eta_cstar=eta)))), run_regen=False).flags          # noqa: E731
                        if f.startswith("THRUST AND ISP")]
    assert len(said(0.70)) == len(said(0.90)) == 1 and not said(0.91) and not said(0.93)


def test_delivered_prediction_reproduces_the_file():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import validate_delivered_cf_ethanol as V
    r = pd.read_csv(ROOT / "data/validation/delivered_cf_cr171714.csv").iloc[2]
    p = V.predict(r.pc_psia * V.PSI, r.of, (76 + 459.67) / 1.8, (-277 + 459.67) / 1.8)
    assert p["cf_delivered"] == pytest.approx(r.cf_delivered, rel=2e-4) and p["length_in"] == pytest.approx(8.7, abs=0.2)


GEO = [dict(contraction=4.0), dict(contraction=9.0), dict(l_star=0.8), dict(l_star=1.4), dict(theta_conv_deg=25.0)]


def _geometry(g):
    res = analysis.analyze(cfg(g))
    circ, st = H._circuit(res), H._st(res)
    i = int(np.argmax(st["T_wg"]))
    b = H._station_balance(res, H._Gas(res), circ["cfg"], circ["cool"], st, i)
    dp = H._segments(res, circ["cfg"], st)[0]
    Q = H._heat_zones(res, H._Gas(res), st, 10)[0]
    return SimpleNamespace(g=g, res=res, T=b["Twg"], T_sim=float(st["T_wg"][i]), dp=dp, dp_sim=circ["p_in"] - circ["p_out"], Q=Q, Q_sim=circ["Q"])


@pytest.fixture(scope="module")
def trade():
    return [_geometry(g) for g in [{}, *GEO]]


def test_geometry_trade_changes_by_hand(trade):
    """E13: wall temperature, heat load and pressure drop of five geometries by hand, and their changes from the base geometry. The hand values use the
    same published equations with their own arithmetic, so the bands are narrow enough to see 5 % on either heat transfer coefficient."""
    base = trade[0]
    for t in trade:
        assert t.T == pytest.approx(t.T_sim, rel=0.003) and t.Q == pytest.approx(t.Q_sim, rel=0.01) and t.dp == pytest.approx(t.dp_sim, rel=0.05), t.g
    for t in trade[1:]:
        dq, dq_sim = t.Q / base.Q - 1, t.Q_sim / base.Q_sim - 1
        assert dq == pytest.approx(dq_sim, abs=0.005), t.g
        r, r_sim = t.dp / base.dp, t.dp_sim / base.dp_sim
        assert r == pytest.approx(r_sim, rel=0.03), (t.g, r, r_sim)


@pytest.mark.parametrize("module, name, seen", [("bartz", "h_gas", ("T", "Q")), ("coolant", "dittus_boelter", ("T",))])
@pytest.mark.parametrize("k", [0.95, 1.05])
def test_geometry_trade_notices_5_percent_on_a_heat_transfer_coefficient(monkeypatch, trade, module, name, seen, k):
    """E13: the bands above fail when the program's own coefficient is 5 % off."""
    import importlib
    import sys
    f = getattr(importlib.import_module(f"bsep_sim.heat.{module}"), name)
    for m in [m for n, m in sys.modules.items() if n.startswith("bsep_sim") and n != "bsep_sim.validation.handcalc"]:
        for q in [q for q, v in vars(m).items() if v is f]:
            monkeypatch.setattr(m, q, lambda *a, **kw: f(*a, **kw) * k)
    t = _geometry({})
    off = dict(T=abs(t.T / t.T_sim - 1) / 0.003, Q=abs(t.Q / t.Q_sim - 1) / 0.01)
    assert all(off[s] > 1.5 for s in seen), off


def test_geometry_trade_volumes(trade):
    """E13: chamber volume L* A_t, integrated from the contour, and the barrel radius from the contraction ratio."""
    for t in trade:
        con, c = t.res.contour, t.res.config.chamber
        x = np.linspace(con.x_injector, 0.0, 20001)
        v = np.trapezoid(math.pi * con.radius(x) ** 2, x)
        assert v == pytest.approx(c.l_star * math.pi * con.r_t ** 2, rel=2e-3) and (con.r[0] / con.r_t) ** 2 == pytest.approx(c.contraction, rel=1e-6)


def test_hot_throat_growth():
    """E23: free growth from the printed mean expansion of IN718, Pc at fixed flow from the area, thrust from the thrust equation."""
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d.update(transient=None, losses=None, injector=None)
    d["cooling"][0]["n_stations"] = 40
    res = analysis.analyze(EngineConfig.model_validate(d))
    g = res.survival["throat_growth"]
    assert g["eps_free"] == pytest.approx(17.2e-6 * (g["T_wg"] - 298.15), rel=0.05)          # Haynes H-3055, 25 to 900 C
    assert 0.0 < g["eps_ring"] < g["eps_free"]
    # the cooled ring: liner, rib and closeout share one strain, the mean of their free strains weighted by area. Mean expansion from 25 C printed by Haynes
    i = int(np.argmin(np.abs(np.asarray(H._st(res)["x"]))))
    Twg, Twc, Tb = (float(H._st(res)[k][i]) for k in ("T_wg", "T_wc", "T_b"))
    free = lambda T: np.interp(T - 273.15, (100, 200, 300, 400, 500, 600, 700, 800, 900), (12.8, 13.5, 13.8, 14.1, 14.3, 14.8, 15.5, 16.3, 17.2)) * 1e-6 * (T - 298.15)          # noqa: E731
    cos, r_t = math.cos(math.radians(30.0)), res.contour.r_t
    pitch, width = 2 * math.pi * (r_t + 0.8e-3) / 24 * cos, 1.4e-3 * cos                                   # 24 channels, 1.4 x 1.4 mm, on a 30 degree helix over 0.8 mm of liner
    area = np.array([0.8e-3 * pitch, 1.4e-3 * (pitch - width), 1.5e-3 * pitch])
    strain = np.array([free((Twg + Twc) / 2), free((Twc + Tb) / 2), free(Tb)]) - free(293.15)
    assert g["eps_ring"] == pytest.approx(float(area @ strain / area.sum()), rel=0.03)
    for tag, e in (("free", g["eps_free"]), ("ring", g["eps_ring"])):
        o = g[tag]
        assert o["dr"] == pytest.approx(e * res.contour.r_t) and o["dpc_frac"] == pytest.approx((1 + e) ** -2 - 1, rel=1e-6)
        assert o["dpc_frac"] == pytest.approx(-2 * e, rel=0.05)
        # same flow and c*: thrust changes through Cf only, by the perfect-gas Cf at the new Pc and area ratio
        gam, pc = res.perf.gamma_chamber, 40e5
        cf = lambda p, eps: perfect_gas(3000.0, 20.0, gam, eps, 101325.0 / p)[1]          # noqa: E731
        assert o["dthrust_frac"] == pytest.approx(cf(o["pc"], o["eps"]) / cf(pc, 6.0) - 1, abs=1.5e-3)


def test_hand_calculations_of_every_example_line_up_or_are_explained():
    """L13: the list itself. Each row has a formula, its inputs, a band and a finite ratio, and none is left unexplained on an engine without a jacket."""
    for f in ("example_2kN_30bar_n2o_ipa", "example_2kN_30bar_lox_rp1"):
        d = yaml.safe_load(design_path(f).read_text(encoding="utf-8"))
        d.update(cooling=None, structures=None, transient=None)
        rows = H.engine_checks(analysis.analyze(EngineConfig.model_validate(d)))
        assert len(rows) >= 12
        for r in rows:
            assert r.formula and r.inputs and r.expected and math.isfinite(r.ratio) and r.ratio == pytest.approx(r.hand / r.sim_value)
            assert r.status != "does not line up" and (r.status == "lines up" or r.note), (f, r.quantity, r.ratio)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_unit_switch_of_the_app():
    """L15: the unit table of the app against the exact definitions (inch 0.0254 m, pound 0.45359237 kg, g0 9.80665 m/s2), and back again."""
    src = (ROOT / "bsep_sim/web/js/core.js").read_text(encoding="utf-8")
    block = re.search(r"const UNITS = \{.*?\n\};\nconst U = .*?\n.*?const KIND = \{.*?\n\};", src, re.S).group(0)
    code = "const ls={get:(k,d)=>d};" + block + """
const out={};for(const [sel,opt] of [['p','psi'],['p','bar'],['t','C'],['t','K'],['l','in'],['l','mm'],['f','lbf'],['f','N'],['m','lb/s'],['m','kg/s']]){U[sel]=opt;
 for(const k in KIND){const v=KIND[k].to(4321.5);out[sel+opt+k]=[v,KIND[k].from(v),KIND[k].u()]}}console.log(JSON.stringify(out));"""
    r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    lbf = 0.45359237 * 9.80665
    want = dict(ppsiP=4321.5 / (lbf / 0.0254 ** 2), pbarP=4321.5e-5, tCT=4321.5 - 273.15, tKT=4321.5, tCdT=4321.5, linLmm=4321.5 / 0.0254, lmmLmm=4321.5e3, linLm=4321.5 / 0.0254,
                linLum=4321.5 / 0.0254 * 1e3, lmmLum=4321.5e6, flbfF=4321.5 / lbf, fNF=4321.5, **{"mlb/sM": 4321.5 / 0.45359237, "mkg/sM": 4321.5})
    for k, v in want.items():
        assert r[k][0] == pytest.approx(v, rel=1e-7), k
    assert all(abs(v[1] - 4321.5) < 1e-6 for v in r.values())
    assert r["ppsiP"][2] == "psi" and r["tCT"][2] == "°C" and r["linLum"][2] == "mil"
