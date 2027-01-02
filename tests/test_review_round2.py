# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cases found in review of the second physics round: each one gave a wrong answer or none before."""
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from bsep_sim import cli
from bsep_sim.engine import analysis, rules
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import regen
from bsep_sim.thermochem import expansion

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"


def demo(**top):
    d = yaml.safe_load(DEMO.read_text(encoding="utf-8"))
    d.update(structures=None, transient=None, losses=None, injector=None)
    d.update(top)
    return d


# --- the friction floor of the fast refusal ---------------------------------------------------------------------

CURVED = [(0.537, 30.0, 324.5), (0.802, 60.0, 317.7)]          # channel width and height scale, helix, inlet pressure of the full march in bar


def curved(scale, helix):
    d = demo()
    k = d["cooling"][0]
    k.update(curvature="taylor", helix_deg=helix, **{n: {s: v * scale for s, v in k[n].items()} for n in ("width", "height")})
    return EngineConfig.model_validate(d)


@pytest.mark.parametrize("scale,helix,p_in", CURVED)
def test_floor_stays_below_the_drop_of_a_curved_channel(scale, helix, p_in):
    c = curved(scale, helix)
    res = analysis.analyze(c, run_regen=False)
    floor = analysis.jacket_dp_floor(res, c.cooling[0], 48e5 + 320e5)
    assert 0.0 < floor < (p_in - 48.0) * 1e5                 # the march needs p_in for 48 bar at the outlet


@pytest.mark.slow
@pytest.mark.parametrize("scale,helix,p_in", CURVED)
def test_curved_channels_that_the_march_accepts_are_not_refused(scale, helix, p_in):
    res = analysis.analyze(curved(scale, helix))
    assert res.circuits[0]["p_in"] / 1e5 == pytest.approx(p_in, abs=0.5)


class Wall:
    def __init__(self, r):
        self.r = r

    def radius(self, x):
        return self.r + 0.0 * np.asarray(x)


class Liquid:
    """Density falls with temperature and rises with pressure, as in a jacket."""

    def state_Tp(self, T, p):
        return regen.SimpleState(T=T, p=p, rho=800.0 - 0.9 * (T - 300.0) + 2e-7 * p, h=2500.0 * T, cp=2500.0, mu=4e-4, k=0.15)

    def state_ph(self, p, h):
        return self.state_Tp(h / 2500.0, p)


class Gas:
    def q(self, x, T):
        return 3000.0 * (2500.0 - T), None

    def t_drive(self, x):
        return 2500.0


def test_floor_bounds_the_march_in_random_channels_with_pressure_recovery():
    """400 channels that narrow, widen or both, plain or curved, 5 to 40 stations. Widening ones win dynamic pressure back: in some of them the pressure rises
    along the jacket. The floor stays below the march's own drop in every one."""
    rng = np.random.default_rng(7)
    recovered, tight = 0, 0.0
    for i in range(400):
        w = rng.uniform(0.6e-3, 2.5e-3, 4)
        h = rng.uniform(0.6e-3, 2.5e-3, 4)
        L = rng.uniform(0.01, 0.2)
        n, m = int(rng.integers(5, 41)), rng.uniform(0.05, 0.4)
        ch = regen.Channels(n=24, width=lambda x, w=w, L=L: float(np.interp(x, np.linspace(0, L, 4), w)), height=lambda x, h=h, L=L: float(np.interp(x, np.linspace(0, L, 4), h)),
                            wall=lambda x: 8e-4, roughness=float(rng.uniform(0, 5e-5)), curvature=(lambda x: 60.0) if i % 2 else None)
        con, xs = Wall(0.03), np.linspace(0.0, L, n)
        T0, p0 = 300.0, 2e8
        r = regen.march(con, ch, m, Liquid(), p0, T0, Gas(), regen.h_dittus_boelter, lambda T: 20.0, direction="co", n_stations=n, x_range=(0.0, L)).arrays()
        drop = float(r["p"][0] - r["p"][-1])
        floor = analysis.leg_dp_floor(ch, con, xs, m / 24, Liquid().state_Tp(T0, p0).rho)
        assert floor <= drop, (i, floor, drop)
        recovered += drop < 0
        tight = max(tight, floor / drop if drop > 0 else 0.0)
    assert recovered >= 5 and tight > 0.6          # the cases with recovery are really in the set, and the bound is of use


# --- imported contour ------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def imported():
    """The demo contour as an imported one, with chamber fields that contradict it: L* 3.0 m and contraction 2.0."""
    con = analysis.analyze(EngineConfig.model_validate(demo(cooling=None)), run_regen=False).contour
    x = np.unique(np.concatenate([np.linspace(con.x_injector, con.x_exit, 400), [0.0]]))
    d = demo(cooling=None)
    d["chamber"].update(contour_xr=[[float(a), float(con.radius(a))] for a in x], l_star=3.0, contraction=2.0, thrust=None, r_t=float(con.r_t))
    return EngineConfig.model_validate(d)


def test_rules_use_the_volume_of_an_imported_contour(imported):
    base = {r["check"]: r["value"] for r in rules.check(analysis.analyze(EngineConfig.model_validate(demo(cooling=None)), run_regen=False))}
    r = {r["check"]: r["value"] for r in rules.check(analysis.analyze(imported, run_regen=False))}
    assert r["Characteristic length L*"] == pytest.approx(1.1, rel=0.005) == r["Characteristic length L*, range used in practice"]
    assert r["Propellant stay time"] == pytest.approx(base["Propellant stay time"], rel=0.01)


def test_gas_uses_the_contraction_of_an_imported_contour(imported):
    f = expansion.products(imported)["finite_area"]
    assert f["contraction"] == pytest.approx(6.0, rel=0.005) and f["mach"] == pytest.approx(0.0991, abs=0.001)
    on = imported.model_copy(update=dict(operating=imported.operating.model_copy(update=dict(finite_area=True))))
    res = analysis.analyze(on, run_regen=False)
    assert res.summary["chamber_mach"] == pytest.approx(f["mach"], rel=1e-6)
    assert expansion.freeze_table(on, [1.0])[0]["isp_vac_s"] == pytest.approx(float(res.perf.isp_vac), rel=1e-6)


# --- inputs that are no number, and limits that are not reached --------------------------------------------------

@pytest.mark.parametrize("args", [["--of", "nan"], ["--of", "inf"], ["--of", "0"], ["--pc", "0"], ["--eps", "0"], ["--pc", "nan"], ["--eps", "inf"]])
def test_propellants_refuses_bad_numbers(args, capsys):
    assert cli.main(["propellants", "--pairs", "LOX/IPA", *args]) != 0
    o = capsys.readouterr()
    assert "isp_amb_s" not in o.out and o.err.strip()


@pytest.mark.parametrize("v", ["inf", "nan", "0.5"])
def test_gas_refuses_a_freeze_point_that_is_no_area_ratio(v, capsys):
    assert cli.main(["gas", str(DEMO), "--freeze", v]) != 0
    assert "frozen from area ratio" not in capsys.readouterr().out


def test_a_heat_sink_that_stays_below_its_limit_says_so(capsys):
    assert cli.main(["uncooled", str(DEMO), "--concept", "heat_sink", "--thickness", "20", "--burn", "0.2"]) == 0
    out = capsys.readouterr().out
    assert "nan" not in out and "unc_time_to_limit" not in out and "unc_limit_margin" in out and "below the limit of the material 1255 K" in out


def test_a_material_without_a_limit_reads_not_checked():
    from bsep_sim.engine import io
    from bsep_sim.heat import uncooled as U
    kw = dict(concept="heat_sink", thickness=0.02, burn=0.5, conductivity=100.0, cp=1700.0, density=1800.0)
    f = [x for x in analysis.analyze(U.without_jacket(io.load(DEMO), **kw)).flags if "NOT CHECKED" in x and x.startswith("UNCOOLED")]
    assert len(f) == 1
    assert not any("NOT CHECKED" in x and x.startswith("UNCOOLED") for x in analysis.analyze(U.without_jacket(io.load(DEMO), T_limit=2500.0, **kw)).flags)


def test_injector_face_names_the_range_of_its_data():
    d = demo(cooling=None, injector_face=dict(thickness=3e-3, h_back=5000.0))
    d["injector"] = yaml.safe_load(DEMO.read_text(encoding="utf-8"))["injector"]
    hit = lambda c: [f for f in analysis.analyze(EngineConfig.model_validate(c), run_regen=False).flags if "outside the range of the data" in f]          # noqa: E731
    assert len(hit(d)) == 1 and "7.2 to 8.3 bar" in hit(d)[0] and "40 bar" in hit(d)[0]
    d["injector_face"]["heat_flux"] = 2e6
    assert hit(d) == []                                            # a given flux uses no data


def test_laminar_constants_follow_from_two_exact_solutions():
    """Wedge flows u ~ x^m: f''' + f f'' + beta (1 - f'^2) = 0 and theta'' + Pr f theta' = 0 at Pr 0.7. The flat plate fixes C1 = Nu/(Re^0.5 Pr), the plane
    stagnation point then fixes C3 through (Nu_1/Nu_0)^2 = 1 + C3, and C2 = (C3 - 1)/2 makes the equation free of dimensions."""
    from scipy.integrate import solve_bvp
    from bsep_sim.heat import laminar as lam

    def nusselt(m, pr=0.7):
        b, e = 2 * m / (m + 1), np.linspace(0, 8, 200)
        y0 = np.vstack([e - 1 + np.exp(-e), 1 - np.exp(-e), np.exp(-e), 1 - np.exp(-e), np.exp(-e)])
        r = solve_bvp(lambda x, y: np.vstack([y[1], y[2], -y[0] * y[2] - b * (1 - y[1] ** 2), y[4], -pr * y[0] * y[4]]),
                      lambda a, z: np.array([a[0], a[1], z[1] - 1, a[3], z[3] - 1]), e, y0, tol=1e-9, max_nodes=100000)
        assert r.success
        return math.sqrt((m + 1) / 2) * r.sol(0)[4]
    n0, n1 = nusselt(0.0), nusselt(1.0)
    c3 = (n1 / n0) ** 2 - 1
    assert (lam.C1, lam.C2, lam.C3) == pytest.approx((n0 / 0.7, (c3 - 1) / 2, c3), abs=5e-4)
