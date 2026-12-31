# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verification of bsep_sim.heat.regen against closed-form limits (constant properties and coefficients)."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from bsep_sim.heat import regen

CP, RHO, MU, K = 2000.0, 800.0, 1e-3, 0.15


class Ideal:
    """Constant-property incompressible coolant, h = cp T."""
    def state_Tp(self, T, p):
        return SimpleNamespace(T=T, p=p, rho=RHO, h=CP * T, cp=CP, mu=MU, k=K)

    def state_ph(self, p, h):
        return self.state_Tp(h / CP, p)


class ConstGas:
    def __init__(self, hg, td):
        self.hg, self.td = hg, td

    def q(self, x, Twg):
        return self.hg * (self.td - Twg), None

    def t_drive(self, x):
        return self.td


R, L = 0.03, 0.2
CONTOUR = SimpleNamespace(x_injector=-L, x_exit=0.0, radius=lambda x: np.full_like(np.asarray(x, float), R))
N, W, H, T = 40, 1.5e-3, 3e-3, 1e-3
CH = regen.Channels(n=N, width=lambda x: W, height=lambda x: H, wall=lambda x: T, roughness=0.0)
HG, TD, HC, KW, TIN, MDOT = 3000.0, 3000.0, 20000.0, 20.0, 300.0, 1.0


def _run(n_st=101, hg=HG):
    return regen.march(CONTOUR, CH, MDOT, Ideal(), 5e6, TIN, ConstGas(hg, TD), lambda c: HC, lambda T: KW,
                       direction="co", n_stations=n_st)


def test_analytic_exponential_bulk_temperature():
    res = _run()
    pitch = 2 * math.pi * (R + T) / N
    eta = regen.fin_efficiency(HC, KW, pitch - W, H)
    ua = 1.0 / (1.0 / (HG * 2 * math.pi * R / N) + N * math.log((R + T) / R) / (2 * math.pi * KW)
                + 1.0 / (HC * (W + 2 * eta * H)))
    s = np.asarray(res.s)
    exact = TD - (TD - TIN) * np.exp(-ua * s / (MDOT / N * CP))
    assert np.max(np.abs(np.asarray(res.T_b) - exact)) < 1e-4 * (exact[-1] - TIN)


def test_second_order_convergence():
    e = []
    for n in (21, 41, 81):
        r = _run(n)
        e.append(r.T_b[-1])
    ref = _run(321).T_b[-1]
    e1, e2, e3 = (abs(v - ref) for v in e)
    assert e1 / e2 == pytest.approx(4.0, rel=0.15) and e2 / e3 == pytest.approx(4.0, rel=0.15)


def test_energy_closure():
    res = _run()
    q_int = N * np.trapezoid(res.Qp, res.s)
    assert q_int == pytest.approx(MDOT * (res.H_out - res.H_in), rel=1e-12)
    assert res.Q_total == pytest.approx(MDOT * (res.H_out - res.H_in), rel=1e-12)


def test_wall_temperatures_consistent():
    res = _run()
    i = 50
    Qp = res.Qp[i]
    assert Qp == pytest.approx(HG * (TD - res.T_wg[i]) * 2 * math.pi * R / N, rel=1e-9)
    assert res.T_wg[i] - res.T_wc[i] == pytest.approx(Qp * N * math.log((R + T) / R) / (2 * math.pi * KW), rel=1e-9)


def test_colebrook_moody_values():
    # Colebrook equation residual is zero; and smooth-pipe value at Re 1e5 near the Moody chart (0.018)
    f = regen.colebrook(1e5, 0.0)
    assert 1 / math.sqrt(f) == pytest.approx(-2 * math.log10(2.51 / (1e5 * math.sqrt(f))), rel=1e-10)
    assert f == pytest.approx(0.0180, abs=0.0003)


def test_pressure_drop_incompressible():
    res = _run(hg=1e-6)
    dh = 4 * W * H / (2 * (W + H))
    G = MDOT / N / (W * H)
    f = regen.colebrook(G * dh / MU, 0.0)
    dp = f * L / dh * G * G / (2 * RHO)
    assert res.p[0] - res.p[-1] == pytest.approx(dp, rel=1e-6)


def test_bartz_adapter_matches_bartz():
    from bsep_sim.geometry import contour as ct
    from bsep_sim.heat import bartz
    c = ct.build(r_t=0.016, r_c=0.032, l_cyl=0.1, theta_conv=math.radians(30), r_cu=0.016, r1=0.024, r2=0.006,
                 eps=5.0, divergent="cone", alpha=math.radians(15), n=400)
    g = regen.BartzGas(c, 3200.0, 1.15, 2200.0, 1.0e-4, 0.65, 1.9, 0.024)
    x = 0.02
    eps = float(c.area_ratio(x))
    m = bartz.mach_from_area_ratio(eps, 1.15, True)
    h = bartz.h_gas(0.032, 0.024, 1.0e-4, 2200.0, 0.65, 1.9 / (math.pi * 0.016 ** 2), eps, m, 1.15, 800.0 / 3200.0)
    assert g.q(x, 800.0)[0] == pytest.approx(h * 2400.0, rel=1e-12)


def test_spencer_rousar_adapter():
    from bsep_sim.heat import coolant as cl
    b = SimpleNamespace(T=120.0, h=-1e5, rho=1000.0, k=0.12, cp=1800.0)
    w = SimpleNamespace(T=300.0, h=2.0e5, rho=100.0, k=0.03)
    ctx = dict(bulk=b, wall=w, Re=5e5, Pr=2.0, Dh=2e-3, l_from_inlet=0.1, p=9e6)
    cpbar = 3.0e5 / 180.0
    nu = cl.spencer_rousar_eq7(5e5, 2.0, 10.0, 4.0, cpbar / 1800.0, 9e6 / cl.P_CRIT_O2, 50.0)
    assert regen.h_spencer_rousar(ctx) == pytest.approx(nu * 0.12 / 2e-3, rel=1e-12)


def test_ipa_adapter_matches_eos():
    from bsep_sim.props import ipa
    c = regen.IPACoolant()
    c.state_Tp(440.0, 8e6)
    s1, s2 = c.state_Tp(450.0, 8e6), ipa.state_Tp(450.0, 8e6)   # second call takes the Newton path
    assert s1.rho == pytest.approx(s2.rho, rel=1e-10) and s1.h == pytest.approx(s2.h, rel=1e-10)
    assert c.state_ph(8e6, s1.h).T == pytest.approx(450.0, abs=1e-6)


ALPHA = math.radians(35.0)
CH_HELIX = regen.Channels(n=N, width=lambda x: W, height=lambda x: H, wall=lambda x: T, helix=lambda x: ALPHA)


def _run_helix(hg=HG, n_st=101):
    return regen.march(CONTOUR, CH_HELIX, MDOT, Ideal(), 5e6, TIN, ConstGas(hg, TD), lambda c: HC, lambda T: KW,
                       direction="co", n_stations=n_st)


def test_helix_pressure_drop_and_bulk_temperature():
    c = math.cos(ALPHA)
    wn, bn = W * c, (2 * math.pi * (R + T) / N - W) * c
    dh = 4 * wn * H / (2 * (wn + H))
    G = MDOT / N / (wn * H)
    f = regen.colebrook(G * dh / MU, 0.0)
    assert _run_helix(hg=1e-6).p[0] - _run_helix(hg=1e-6).p[-1] == pytest.approx(f * (L / c) / dh * G * G / (2 * RHO), rel=1e-6)
    res = _run_helix()
    eta = regen.fin_efficiency(HC, KW, bn, H)
    ua = 1.0 / (1.0 / (HG * 2 * math.pi * R / N) + N * math.log((R + T) / R) / (2 * math.pi * KW)
                + 1.0 / (HC * (wn + 2 * eta * H) / c))
    s = np.asarray(res.s)
    exact = TD - (TD - TIN) * np.exp(-ua * s / (MDOT / N * CP))
    assert np.max(np.abs(np.asarray(res.T_b) - exact)) < 1e-4 * (exact[-1] - TIN)


@pytest.mark.needs_data
def test_e4_cad_table_matches_cdr_table3():
    import csv, pathlib
    p = pathlib.Path(__file__).resolve().parents[1] / "data/extracted/r2s/e4_cad_channels.csv"
    rows = [r for r in csv.DictReader(l for l in open(p, encoding="utf-8") if not l.startswith("#")) if r["n_channels"] == "48"]
    y = np.array([float(r["y_mm"]) for r in rows])
    w = np.array([float(r["w_circ_mm"]) for r in rows])
    h = np.array([float(r["r_shell_mm"]) - float(r["r_floor_mm"]) for r in rows])
    rh = np.array([float(r["r_hot_mm"]) for r in rows])
    assert w[y > -60].mean() == pytest.approx(4.0, abs=0.2)        # CDR a1 4.00 mm (circumferential)
    assert w[np.argmin(rh)] == pytest.approx(2.0, abs=0.2)          # CDR amin 2.00 mm
    assert np.all(np.abs(h[y > -60] - 2.0) < 0.1)                   # CDR hc 2.00 mm under the closeout


def test_interleaved_leg_strip_analytic():
    """n_circ: a leg of n/2 channels carrying the whole flow, each heating a 2 pi r / n strip, follows the exponential
    with the per-channel conductance of the full-count pitch and twice the per-channel flow."""
    ch = regen.Channels(n=N // 2, width=lambda x: W, height=lambda x: H, wall=lambda x: T, n_circ=N)
    res = regen.march(CONTOUR, ch, MDOT, Ideal(), 5e6, TIN, ConstGas(HG, TD), lambda c: HC, lambda T: KW,
                      direction="co", n_stations=101)
    pitch = 2 * math.pi * (R + T) / N
    eta = regen.fin_efficiency(HC, KW, pitch - W, H)
    ua = 1.0 / (1.0 / (HG * 2 * math.pi * R / N) + N * math.log((R + T) / R) / (2 * math.pi * KW)
                + 1.0 / (HC * (W + 2 * eta * H)))
    s = np.asarray(res.s)
    exact = TD - (TD - TIN) * np.exp(-ua * s / (MDOT / (N // 2) * CP))
    assert np.max(np.abs(np.asarray(res.T_b) - exact)) < 1e-4 * (exact[-1] - TIN)
    assert res.Q_total == pytest.approx(MDOT * (res.H_out - res.H_in), rel=1e-12)


def test_deposit_series_resistance():
    from bsep_sim.heat.deposit import DepositGas

    class G:
        def q(self, x, t):
            return 5000.0 * (3000.0 - t), None

        def t_drive(self, x):
            return 3000.0

    d = DepositGas(G(), 50e-6, 0.62)
    q, _ = d.q(0.0, 900.0)
    R = 50e-6 / 0.62
    assert abs(q - (3000.0 - 900.0) / (1 / 5000.0 + R)) < 1e-6 * q
    assert DepositGas(G(), 0.0).q(0.0, 900.0)[0] == G().q(0.0, 900.0)[0]


def test_gable_and_fillet_section():
    """Gabled channel against an explicit polygon; fillets against the exact rounded rectangle; zero gives the rectangle."""
    import numpy as np
    w, h, g = 1.5e-3, 1.5e-3, math.radians(39.0)
    mk = lambda **k: regen.Channels(n=9, width=lambda x: w, height=lambda x: h, wall=lambda x: 0.8e-3, **k)
    _, _, _, _, _, a0, d0 = mk().section(0.0, 8.2e-3)
    assert a0 == pytest.approx(w * h) and d0 == pytest.approx(2 * w * h / (w + h))
    k = 0.25 * h * math.tan(g)
    p = np.array([(0, 0), (h, 0), (h, w - k), (h / 2, w + k), (0, w - k)])
    q = np.roll(p, -1, axis=0)
    area = 0.5 * abs(np.sum(p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]))
    per = np.hypot(*(q - p).T).sum()
    *_, a, d = mk(gable_deg=39.0).section(0.0, 8.2e-3)
    assert a == pytest.approx(area) and d == pytest.approx(4 * area / per)
    r = 0.2e-3
    *_, a, d = mk(fillet=r).section(0.0, 8.2e-3)
    ar, pr = w * h - (4 - math.pi) * r * r, 2 * (w + h) - (8 - 2 * math.pi) * r
    assert a == pytest.approx(ar) and d == pytest.approx(4 * ar / pr)


@pytest.mark.parametrize("up", [True, False])
def test_roof_follows_slope(up):
    """Both roof facets clear the overhang limit on cylinder and cones; explicit 3-D normals against the build direction."""
    hx, lim = math.radians(65.0), math.radians(40.0)
    assert regen.roof_angles(hx, 0.0, lim)[0] == pytest.approx(regen.roof_angles(hx, 0.0, lim)[1])
    for slope in (-math.tan(math.radians(30)), -0.2, 0.0, 0.15, 0.4):
        g1, g2 = regen.roof_angles(hx, slope, lim, up)
        b = math.atan(slope)
        gen, out = (math.cos(b), math.sin(b)), (-math.sin(b), math.cos(b))            # (axial, radial) unit vectors: along the wall, off the wall
        sgn = 1.0 if up else -1.0
        across_up = math.sin(hx) * gen[0]                                             # the side wall that is the roof faces along +build
        for nx, nr in ((math.cos(g1), -math.sin(g1)), (math.cos(g2), math.sin(g2))):
            dot = nx * across_up + nr * sgn * out[0]
            assert dot <= math.cos(lim) + 1e-12
        assert min(abs(math.cos(a) * across_up + s_ * math.sin(a) * sgn * out[0] - math.cos(lim)) for a, s_ in ((g1, -1), (g2, 1))) < 1e-12 or g1 == g2 == 0.0
    w, h = 1.5e-3, 3e-3
    c = regen.Channels(n=9, width=lambda x: w, height=lambda x: h, wall=lambda x: 0.8e-3, roof=lambda x: regen.roof_angles(hx, -0.2, lim, up))
    g1, g2, f = c.roof_facets(0.0)
    d, fl = c.apex(0.0, h), c.heat_widths(w, h)[0]
    assert fl * h + 0.5 * d * h == pytest.approx(w * h) and f * h * math.tan(g1) == pytest.approx((1 - f) * h * math.tan(g2))


def test_stimpson_roughness():
    c = regen.Channels(n=9, width=lambda x: W, height=lambda x: H, wall=lambda x: T, ra=10.9e-6)
    assert c.rel_roughness(1.275e-3) == pytest.approx(18 * 10.9e-6 / 1.275e-3 - 0.05)     # coupon L-2x-In
    assert regen.Channels(n=9, width=lambda x: W, height=lambda x: H, wall=lambda x: T, ra=1e-6).rel_roughness(1.3e-3) == 0.0


def test_split_channels_match_doubled_count_and_conserve_energy():
    """A channel split in two everywhere equals a design with twice the channels; a partial split still closes the energy balance."""
    import copy
    import yaml
    from pathlib import Path
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load((Path(__file__).resolve().parents[1] / "configs/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    d["structures"] = None
    d["gas_side"] = {"scale": 0.247}
    c = d["cooling"][0]
    c.update(helix_deg=30.0, n_channels=8, n_stations=24, width=dict(chamber=1.5e-3, throat=1.5e-3, exit=1.5e-3))
    twice, split, part = (copy.deepcopy(d) for _ in range(3))
    twice["cooling"][0]["n_channels"] = 16
    split["cooling"][0]["split_outside"] = [-1e-9, 1e-9]
    part["cooling"][0]["split_outside"] = [-4.0, 2.0]
    rt, rs, rp = (analyze(EngineConfig.model_validate(v)) for v in (twice, split, part))
    assert rs.summary["T_wg_max"] == pytest.approx(rt.summary["T_wg_max"], rel=1e-9)
    assert rs.circuits[0]["p_in"] == pytest.approx(rt.circuits[0]["p_in"], rel=1e-9)
    q = rp.circuits[0]
    leg = q["legs"][0]
    assert q["Q"] == pytest.approx(rp.mdot_fuel * (leg.H_out - leg.H_in), rel=1e-6)


def test_split_loss_by_hand():
    """GFSSP v6 Eqs 38-41 on the upstream velocity head. Twice the channels of the same size double the flow area: a split is an
    expansion with area ratio 1/2, a merge a contraction with ratio 2, where both forms of Eq 39 agree."""
    f = 0.03
    assert regen.split_loss(0.5, 5e4, f) == pytest.approx((1 + 0.8 * f) * 0.25)
    assert regen.split_loss(2.0, 5e4, f) == pytest.approx((0.6 + 0.48 * f) * 2.0)
    assert regen.split_loss(0.5, 3000.0, f) == pytest.approx(2 * 0.75)
    assert regen.split_loss(2.0, 2000.0, f) == pytest.approx((1.2 + 160 / 2000) * 3)
    assert regen.split_loss(1.0, 5e4, f) == 0.0


def test_march_takes_one_loss_per_split_and_merge(monkeypatch):
    """A constant-area tube, incompressible: one split in the flow direction. The ideal pressure recovery of the doubled area is
    G1^2/(2 rho) (1 - 1/4), and the loss of Eq 41 comes off it."""
    rho, G = 1000.0, 2000.0
    ch = regen.Channels(n=8, width=lambda x: 2e-3, height=lambda x: 2e-3, wall=lambda x: 1e-3, branch=lambda x: 2 if x > 0.05 else 1)
    con = SimpleNamespace(x_injector=0.0, x_exit=0.1, radius=lambda x: np.full_like(np.asarray(x, float), 0.05))
    water = SimpleNamespace(state_Tp=lambda T, p: SimpleNamespace(T=T, p=p, rho=rho, h=4e3 * T, cp=4e3, mu=1e-3, k=0.6),
                            state_ph=lambda p, h: SimpleNamespace(T=h / 4e3, p=p, rho=rho, h=h, cp=4e3, mu=1e-3, k=0.6))
    cold = SimpleNamespace(q=lambda x, T: (0.0, None), t_drive=lambda x: 301.0)
    go = lambda: regen.march(con, ch, G * 4e-6 * 8, water, 5e6, 300.0, cold, lambda c: 1e4, lambda T: 20.0, direction="co", n_stations=11)
    with_loss = go()
    (x, dp), = with_loss.splits
    f = regen.colebrook(G * ch.section(0.0, 0.05)[6] / 1e-3, 0.0)
    assert 0.0 < x < 0.1 and dp == pytest.approx((1 + 0.8 * f) * 0.25 * G * G / (2 * rho), rel=1e-6)
    monkeypatch.setattr(regen, "split_loss", lambda *a: 0.0)
    assert go().p[-1] - with_loss.p[-1] == pytest.approx(dp, rel=1e-3)


def test_colebrook_closed_form_satisfies_the_equation_at_any_reynolds_number():
    """Residual of 1/sqrt(f) + 2 log10(rr/3.7 + 2.51/(Re sqrt f)) from Re 0.1 to 1e8, and a Moody-chart value."""
    for re in (0.1, 3.0, 50.0, 2e3, 1e4, 1e6, 1e8):
        for rr in (0.0, 1e-5, 1e-2, 0.2):
            x = 1.0 / math.sqrt(regen.colebrook(re, rr))
            assert x + 2.0 * math.log10(rr / 3.7 + 2.51 * x / re) == pytest.approx(0.0, abs=1e-8 * x)
    assert regen.colebrook(1e5, 1e-3) == pytest.approx(0.0222, abs=1e-4)
