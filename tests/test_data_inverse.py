# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heat flux from thermocouples in the wall, and the filter for flows and c* efficiency (docs/models/inverse-heat-flux.md). The readings come from exact solutions of the heat
equation, from the start-up model of the cooling jacket, or from a published case."""
import json
import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from scipy.signal import fftconvolve
from scipy.special import erfc

from bsep_sim.data import example_log as X, inverse as iv, kalman as kf
from designs_before import design_path

ROOT = Path(__file__).resolve().parents[1]
K, RHO, CP = 20.0, 8170.0, 500.0
A = K / RHO / CP
FINE = 2e-4


def const(v):
    return lambda T: np.full(np.shape(T), float(v))


WALL = iv.Wall(const(K), const(CP), RHO)


def deep_wall(x, q, step=FINE):
    """Temperature rise at depth x of a wall without end for a flux q on fine steps: the exact answer to a step of flux (Carslaw and Jaeger), summed over the changes."""
    t = np.arange(1, len(q) + 1) * step
    s = (2 * np.sqrt(A * t / np.pi) * np.exp(-x * x / 4 / A / t) - x * erfc(x / 2 / np.sqrt(A * t))) / K
    return fftconvolve(q, np.diff(np.concatenate([[0.0], s])))[:len(q)]


def readings(q, depths, noise=0.0, rate=1000, seed=0):
    f = (np.arange(len(q)) + 1) * FINE
    t = np.arange(int(f[-1] * rate)) / rate
    rng = np.random.default_rng(seed)
    return t, [300 + np.interp(t, f, deep_wall(x, q)) + noise * rng.standard_normal(len(t)) for x in depths]


def burn(on=1.0, tau=0.1, end=5.0, q0=8e6):
    f = np.arange(int(end / FINE)) * FINE
    return f, np.where(f > on, q0 * (1 - np.exp(-(f - on) / tau)), 0.0)


@pytest.mark.parametrize("noise", [0.0, 0.3, 1.0])
def test_a_known_flux_comes_back(noise):
    f, q = burn()
    d = [3e-4, 8e-4]
    t, y = readings(q, d, noise)
    r = iv.solve(t, y, d, WALL, lag=[0, 0])
    true = np.interp(r.t, f, q)
    late = r.t > 2.0
    err = (r.q - true)[late]
    assert abs(err.mean()) < 0.006 * 8e6
    if noise:
        assert np.std(err) == pytest.approx(r.sigma, rel=0.1) and 2 * r.sigma <= iv.SHARE * np.nanmax(r.q)         # the band that is stated is the scatter that is there
        assert r.noise == pytest.approx([noise, noise], rel=0.12)
    else:
        assert np.abs(err).max() < 1e-3 * 8e6
    hot = 300 + np.interp(r.t, f + FINE, deep_wall(0.0, q))
    assert np.sqrt(np.mean((r.T_hot - hot)[late] ** 2)) < 0.5 + 3 * noise
    h = iv.by_hand(r, t, y, d, WALL)
    assert h["ratio"] == pytest.approx(1, abs=0.02)


@pytest.mark.parametrize("depths,noise", [((3e-4, 8e-4), 0.3), ((1e-3, 2e-3), 1.0)])
def test_the_lowest_time_constant_is_what_it_says(depths, noise):
    """A wave of the heat flux with that time constant comes back with 1/sqrt(2) of its size, one three times slower almost whole, one three times faster hardly."""
    f, q = burn(tau=0.3, end=8.0)
    t, y = readings(q, depths, noise)
    r0 = iv.solve(t, y, list(depths), WALL, lag=[0, 0])
    for m, lo, hi in ((1.0, 0.66, 0.76), (3.0, 0.94, 1.05), (1 / 3, 0.0, 0.2)):
        w = 1 / (m * r0.tau)
        t, y = readings(q * (1 + 0.3 * np.sin(w * f)), depths)
        r = iv.solve(t, y, list(depths), WALL, lag=[0, 0], r=r0.r)
        z = r.t > 3
        M = np.column_stack([np.sin(w * r.t[z]), np.cos(w * r.t[z]), np.ones(z.sum())])
        c = np.linalg.lstsq(M, r.q[z] / 8e6 - 1, rcond=None)[0]
        assert lo < math.hypot(c[0], c[1]) / 0.3 < hi, m


def test_published_case_of_beck_method():
    """NASA TM-58204 (1977), pages 9, 10 and figure 1: 5.08 cm of aluminium, thermocouple on the back, a triangle of heat flux, steps of 2 s. The points are read from the
    figure to 0.3 Btu/(ft2 s). With one future step the flux is met exactly, as in the report."""
    L, rho, cp, k, B = 0.0508, 2851.29, 836.80, 145.28, 1.1348931e4
    wall = iv.Wall(const(k), const(cp), rho, thickness=L, far="insulated")
    te = 2.0 * np.arange(1, 45)
    flux = 5 * np.where(te <= 24, te / 2, np.where(te <= 48, 24 - te / 2, 0.0))
    g = iv._Grid([L], L, None)
    P, R = g.operator(np.full(len(g.x) - 1, k), np.full(len(g.x), rho * cp), 2.0, 0.0)
    T, y = np.full(len(g.x), 294.44), []
    for q in flux:
        T = P @ T + R[:, 0] * q * B
        y.append([T[-1]])
    run = lambda r: iv._sweep(np.array(y), g, wall, 2.0, r, np.full(len(g.x), 294.44), [0.0], sub=1)[0] / B                               # noqa: E731
    assert run(1)[:30] == pytest.approx(flux[:30], abs=1e-3)
    printed = {2: {2: 6.2, 4: 9.5, 24: 57.7, 26: 55.9, 28: 51.1, 46: 5.0, 48: 1.2}, 3: {2: 7.5, 4: 10.4, 24: 55.8, 26: 54.6, 48: 2.1}}
    for r, pts in printed.items():
        q = run(r)
        for t, v in pts.items():
            assert q[t // 2 - 1] == pytest.approx(v, abs=0.3), (r, t)


def test_one_thermocouple_on_an_insulated_wall():
    """Exact series for a slab with a flux on one side and nothing through the other."""
    L, q0 = 2e-3, 3e6
    t = np.arange(3000) / 1000.0
    s = np.maximum(t - 0.5, 0.0)
    n = np.arange(1, 60)[:, None]
    x = L                                                                       # on the back
    y = 300 + q0 * L / K * (A * s / L ** 2 + (3 * (L - x) ** 2 - L ** 2) / (6 * L ** 2) - 2 / np.pi ** 2 * np.sum((-1.0) ** n / n ** 2 * np.exp(-n ** 2 * np.pi ** 2 * A * s / L ** 2) * np.cos(n * np.pi * (L - x) / L), axis=0)) * (s > 0)
    wall = iv.Wall(const(K), const(CP), RHO, thickness=L, far="insulated")
    r = iv.solve(t, [y + 0.1 * np.random.default_rng(2).standard_normal(len(t))], [L], wall, lag=[0])
    late = (r.t > 0.5 + 4 * r.tau) & (r.t < 2.8)
    assert np.mean(r.q[late]) == pytest.approx(q0, rel=0.01) and np.std(r.q[late]) == pytest.approx(r.sigma, rel=0.35)
    assert iv.by_hand(r, t, [y], [L], wall)["ratio"] == pytest.approx(1, abs=0.03)


def test_round_wall_with_a_coolant_at_rest():
    """Steady: q r0 ln(r2/r0)/k through a round wall and q r0/r2 into the coolant."""
    r0, L, h, Tc, q0 = 12e-3, 1.5e-3, 25e3, 320.0, 9e6
    d = 0.4e-3
    wall = iv.Wall(const(K), const(CP), RHO, thickness=L, radius=r0, far=(h, Tc))
    t = np.arange(7000) / 1000.0
    y = iv.simulate(t, np.where(t > 0.5, q0, 0.0), [d], wall, Tc)[:, 0]
    exact = Tc + q0 * r0 / (r0 + L) / h + q0 * r0 / K * math.log((r0 + L) / (r0 + d))
    assert y[-1] == pytest.approx(exact, abs=0.3)
    r = iv.solve(t, [np.where(t > 6.0, exact, y)], [d], wall, lag=[0])
    assert np.mean(r.q[r.t > 6.3]) == pytest.approx(q0, rel=0.003)
    flat = iv.solve(t, [y], [d], iv.Wall(const(K), const(CP), RHO, thickness=L, far=(h, Tc)), lag=[0])
    assert np.mean(flat.q[flat.t > 6.3]) < 0.97 * q0                                 # the round shape matters here


@pytest.mark.slow
def test_changing_properties_against_the_startup_model():
    """Readings from the start-up model of the jacket, which has its own equations and time steps, in IN718 with k(T) and cp(T)."""
    from scipy.interpolate import PchipInterpolator

    from bsep_sim.engine import analysis
    from bsep_sim.engine.config import EngineConfig
    d = yaml.safe_load(design_path("demo_3kN_40bar").read_text(encoding="utf-8"))
    d["transient"]["closeout_thickness"] = 1e-3
    run = analysis.transient(analysis.analyze(EngineConfig.model_validate(dict(d, structures=None, losses=None))), keep_nodes=True)
    R = run.result
    j = int(np.argmin(np.abs(R.x)))
    depth = run.circuit.g[j]["t"] * np.arange(run.circuit.nl + 1) / run.circuit.nl
    t = np.arange(R.t[0], R.t[-1], 2e-3)
    rng = np.random.default_rng(0)
    k, cp, rho, span = iv.material("IN718")
    y = [PchipInterpolator(R.t, R.T_nodes[:, j, n])(t) + 0.5 * rng.standard_normal(len(t)) for n in (1, 4)]
    r = iv.solve(t, y, [depth[1], depth[4]], iv.Wall(k, cp, rho), lag=[0, 0], k_range=span)
    s = (r.t > 1.5) & (r.t < 4.5)
    assert np.mean(r.q[s]) == pytest.approx(np.mean(np.interp(r.t[s], R.t, R.q[:, j])), rel=0.01)
    assert np.interp(3.0, r.t, r.T_hot) == pytest.approx(np.interp(3.0, R.t, R.T_wg[:, j]), abs=8)
    assert any("outside the 298 to 993 K" in f for f in r.flags)


def test_the_lag_of_a_junction():
    f, q = burn(tau=0.05, end=3.0)
    d, tau = [3e-4, 8e-4], 0.05
    t, y = readings(q, d)
    e = math.exp(-1e-3 / tau)
    slow = []
    for v in y:
        j = v.copy()
        for i in range(1, len(v)):
            j[i] = e * j[i - 1] + (1 - e) * v[i]
        slow.append(j + 0.05 * np.random.default_rng(3).standard_normal(len(v)))
    known = iv.solve(t, slow, d, WALL, lag=[tau, tau])
    blind = iv.solve(t, slow, d, WALL)
    at = (known.t > 1.05) & (known.t < 1.25)
    miss = lambda r: np.sqrt(np.mean((np.interp(known.t[at], r.t, r.q) - np.interp(known.t[at], f, q)) ** 2)) / 8e6                              # noqa: E731
    assert miss(known) < 0.06 < 0.15 < miss(blind)
    assert any("time constant of a junction is not entered" in x for x in blind.flags) and not any("not entered" in x for x in known.flags)


def test_no_answer_where_the_readings_do_not_fix_one():
    f, q = burn(end=3.0)
    d = [3e-4, 8e-4]
    t, y = readings(q, d, 0.3)
    no = lambda words, *a, **k: pytest.raises(iv.NotDetermined, match=words)                                                              # noqa: E731
    with no("one thermocouple does not fix"):
        iv.solve(t, y[:1], d[:1], WALL)
    with no("no wall thermocouple"):
        iv.solve(t, [], [], WALL)
    with no("same depth"):
        iv.solve(t, y, [3e-4, 3e-4], WALL)
    with no("already warming"):
        iv.solve(t, y[:1], d[:1], iv.Wall(const(K), const(CP), RHO, thickness=2e-3, far="insulated"), start=1.05)
    with no("differ by"):
        iv.solve(t, y, d, WALL, start=2.0)
    with no("no reading at"):
        iv.solve(t, [np.where(np.abs(t - 2) < 0.1, np.nan, y[0]), y[1]], d, WALL)
    with no("too close together"):                                                    # 0.02 mm apart with 3 K of noise
        t2, y2 = readings(q, [8e-4, 8.2e-4], 3.0)
        iv.solve(t2, y2, [8e-4, 8.2e-4], WALL)
    with no("lowest time constant|noise of the readings|too deep"):                                # 20 mm down: two seconds are nothing
        t2, y2 = readings(q, [20e-3], 0.3)
        iv.solve(t2, y2, [20e-3], iv.Wall(const(K), const(CP), RHO, thickness=25e-3, far="insulated"))
    with pytest.raises(ValueError, match="outside the wall"):
        iv.solve(t, y, d, iv.Wall(const(K), const(CP), RHO, thickness=5e-4, far="insulated"))
    wrong = iv.solve(t, y, d, iv.Wall(const(K), const(CP), RHO, thickness=8e-4, far="insulated"), lag=[0, 0])       # a wall that is not the one it was
    assert any("the wall is not as described" in x for x in wrong.flags)


def test_a_result_is_right_or_refused():
    """Pairs from wide apart to almost touching: whatever is given back has the steady flux within its band and 3 %."""
    f, q = burn(end=3.0)
    given = refused = 0
    for gap in (1e-3, 3e-4, 1e-4, 5e-5, 2e-5, 5e-6):
        for noise in (0.1, 1.0, 5.0):
            d = [5e-4, 5e-4 + gap]
            t, y = readings(q, d, noise)
            try:
                r = iv.solve(t, y, d, WALL, lag=[0, 0])
            except iv.NotDetermined:
                refused += 1
                continue
            given += 1
            assert np.mean(r.q[r.t > 2.0]) == pytest.approx(8e6, rel=0.03), (gap, noise)
    assert given >= 5 and refused >= 5


# --- filter ---------------------------------------------------------------------------------------------------------------------------------

AT = 5e-4


def cstar(p, of):
    return 1650 - 60 * (of - 1.2) ** 2 + 8 * math.log(p / 4e6)


def fire(seed, noise=1.0):
    rng, t = np.random.default_rng(seed), np.arange(0, 5, 4e-3)
    mo, mf, eta = 0.72 * (1 + 0.05 * np.sin(1.1 * t)), 0.60 * (1 - 0.03 * np.clip(t - 2, 0, 1)), 0.90 + 0.03 * (1 - np.exp(-t))
    p = np.full(len(t), 4e6)
    for _ in range(4):
        p = np.array([e * cstar(x, a / b) * (a + b) / AT for a, b, e, x in zip(mo, mf, eta, p)])
    n = lambda v, s: v + noise * s * rng.standard_normal(len(t))                                                                    # noqa: E731
    k = 1 / (2 * 680 * 18.3e-6 ** 2)
    return t, np.column_stack([mo, mf, eta]), dict(pc=n(p, 2e4), mdot_ox=n(mo, 0.015), mdot_fuel=n(mf, 0.015), p_fuel_manifold=n(p + k * mf ** 2, 2e4))


def test_filter_bands_hold_the_truth():
    for seed in (0, 1):
        t, true, y = fire(seed)
        for use, kw in ((("pc", "mdot_ox", "mdot_fuel"), {}), (("pc", "mdot_ox", "p_fuel_manifold"), dict(cda=dict(fuel=18.3e-6), rho=dict(fuel=680.0)))):
            r = kf.track(t, {k: y[k] for k in use}, AT, cstar, **kw)
            e = (r.x - np.column_stack([np.interp(r.t, t, true[:, i]) for i in range(3)]))[40:-40]
            assert np.all(np.mean(np.abs(e) < 2 * r.sd[40:-40], axis=0) > 0.8) and r.whiteness == pytest.approx(1, abs=0.15)
            raw = np.interp(r.t, t, y["mdot_ox"])[40:-40] - np.interp(r.t, t, true[:, 0])[40:-40]
            assert np.std(e[:, 0]) < 0.35 * np.std(raw)                             # far calmer than the meter
            assert np.sqrt(np.mean(e[:, 2] ** 2)) < 0.004
    assert r.checks == [] and kf.track(t, {k: y[k] for k in ("pc", "mdot_ox", "mdot_fuel")}, AT, cstar).checks[0]["ratio"] == pytest.approx(1, abs=2e-3)


def test_filter_refuses_what_nothing_fixes():
    t, _, y = fire(0)
    with pytest.raises(iv.NotDetermined, match="nothing fixes the fuel flow"):
        kf.track(t, dict(pc=y["pc"], mdot_ox=y["mdot_ox"]), AT, cstar)
    with pytest.raises(iv.NotDetermined, match="nothing fixes the fuel flow"):
        kf.track(t, dict(pc=y["pc"], mdot_ox=y["mdot_ox"], p_fuel_manifold=y["p_fuel_manifold"]), AT, cstar)         # a pressure without a CdA says nothing
    with pytest.raises(iv.NotDetermined, match="chamber pressure is needed"):
        kf.track(t, dict(mdot_ox=y["mdot_ox"], mdot_fuel=y["mdot_fuel"]), AT, cstar)


# --- file, command, app -------------------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("inv")
    (d / X.NAME).write_text(X.text(), encoding="utf-8")
    (d / "map.yaml").write_text(yaml.safe_dump(dict(X.MAP, tare_window=list(X.MAP["tare_window"]))), encoding="utf-8")
    return d


def test_command_line(files, capsys):
    from bsep_sim.cli import main
    base = ["heatflux", str(files / X.NAME), "--map", str(files / "map.yaml"), "--p-amb", "1.002", "--material", "IN718"]
    assert main(base + ["--tc", "Wall 1:0.2:0", "--tc", "Wall 2:0.6:0", "-o", str(files / "q.csv")]) == 0
    out = capsys.readouterr().out
    assert "lowest time constant" in out and "UNVALIDATED" in out
    rows = np.genfromtxt(files / "q.csv", delimiter=",", names=True, dtype=float, skip_header=2, encoding="utf-8")
    b = (rows["t_s"] > 4) & (rows["t_s"] < 7)
    assert rows["heat_flux_Wm2"][b].mean() == pytest.approx(X.WALL["flux"], rel=0.005)
    assert main(base + ["--tc", "Wall 1:0.2:0"]) == 1 and "does not fix the heat flux" in capsys.readouterr().err
    assert main(base + ["--tc", "Wall 1:0.2:0", "--far", "20000:293.15", "--thickness-mm", "0.8"]) == 0
    assert main(["firefilter", str(files / X.NAME), str(ROOT / "configs/demo_3kN_40bar.yaml"), "--map", str(files / "map.yaml"), "--p-amb", "1.002", "--throat-mm", "25.21"]) == 0
    assert "c* efficiency, middle half" in capsys.readouterr().out


def test_tasks_and_page(tmp_path, monkeypatch):
    from bsep_sim.server import inputs, tier3
    monkeypatch.setattr(inputs, "ROOT", tmp_path)
    monkeypatch.setattr(inputs, "DATA", tmp_path / "data")
    monkeypatch.setenv("BSEP_DATA_PRIVATE", str(tmp_path / "data"))

    class Ctx:
        def progress(self, *a): pass
    (tmp_path / "data").mkdir()
    ex = tier3.TASKS["testdata_example"](None, {}, Ctx())
    p = dict(path=ex["path"], map=ex["map"], p_amb=ex["p_amb"], material=ex["wall"]["material"], tcs=[dict(name=k, depth=v, lag=0.0) for k, v in ex["wall"]["depths"].items()])
    o = tier3.TASKS["testdata_heatflux"](None, p, Ctx())
    assert json.dumps(o, allow_nan=False) and len(o["t"]) <= 3000 and np.median([q for t, q in zip(o["t"], o["q"]) if 4 < t < 7]) == pytest.approx(X.WALL["flux"], rel=0.01)
    for bad in (dict(tcs=p["tcs"][:1]), dict(tcs=[]), dict(material="cheese"), dict(far=[1, True]), dict(far="round"), dict(thickness=-1), dict(tcs=[dict(name="nobody", depth=1e-3)])):
        with pytest.raises(inputs.InputError):
            tier3.TASKS["testdata_heatflux"](None, dict(p, **bad), Ctx())
    web = ROOT / "bsep_sim/web"
    assert "test_inverse.js" in (web / "cae/index.html").read_text(encoding="utf-8")
    wiki = (web / "js/wikimap.js").read_text(encoding="utf-8")
    page = (ROOT / "docs/models/inverse-heat-flux.md").read_text(encoding="utf-8")
    for a in ("method", "resolution", "filter"):
        assert f"inverse-heat-flux/#{a}" in wiki and f'<a id="{a}">' in page


def test_a_long_file_stays_small_in_memory(tmp_path):
    """Read in pieces: the text of the whole file is never held. 200 000 rows of 12 columns."""
    import tracemalloc

    from bsep_sim.data import daq
    n = 200_000
    row = ",".join(["12.34567"] * 11)
    f = tmp_path / "long.csv"
    with open(f, "w", encoding="utf-8") as h:
        h.write("t," + ",".join(f"c{i}" for i in range(11)) + "\n")
        h.writelines(f"{i / 10000:.4f},{row}\n" for i in range(n))
    tracemalloc.start()
    r = daq.load(f, daq.ChannelMap(time="t", channels=dict(pc=dict(column="c0", unit="bar(a)"))))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert len(r.t) == n and r.si["pc"][-1] == pytest.approx(12.34567e5) and peak < 4 * f.stat().st_size, peak / f.stat().st_size
