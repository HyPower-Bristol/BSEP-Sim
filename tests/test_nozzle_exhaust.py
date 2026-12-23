# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exhaust on a deflector and plume radiation (docs/models/exhaust-loads.md). Published checks: NASA TN D-1275 Figs 1, 2, 8 to 10 and 19, NACA
Report 1135 for the oblique shock."""
import csv
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.special import erfcx

from bsep_sim import cli
from bsep_sim.engine import io
from bsep_sim.nozzle import exhaust as ex

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"
R = math.radians


# --- jet and plate -------------------------------------------------------------------------------------------------------------------------

def test_axis_velocity_is_on_the_high_side_of_two_measured_engines():
    rows = list(csv.DictReader(x for x in (ROOT / "bsep_sim/tables/nozzle/19630004149_Fig1-2_exhaust_axis_velocity.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#"))
    assert len(rows) == 10
    for r in rows:
        xd = float(r["distance_ft"]) * 12 / float(r["exit_diameter_in"])
        assert ex.axis_velocity(xd) >= float(r["velocity_ft_s"]) / float(r["exit_velocity_ft_s"]) - 1e-9
    assert ex.axis_velocity(5) == 1.0 and ex.axis_velocity(30) == pytest.approx(10 ** 0.79 / 30)


def test_plate_forces_by_hand():
    """1000 N at 30 degrees. Plate: 250 along, 433 across. With the curve behind it the jet leaves at right angles: 1000 along, 866 across."""
    p, b, w = (ex.plate_force(1000.0, R(30), s) for s in ("plate", "bucket", "wedge"))
    assert (p["along"], p["side"], p["normal"]) == pytest.approx((250.0, 433.0127, 500.0))
    assert (b["along"], b["side"]) == pytest.approx((1000.0, 866.0254))
    assert (w["along"], w["side"]) == pytest.approx((250.0, 0.0))
    assert ex.plate_force(1000.0, R(90))["along"] == pytest.approx(1000.0)
    for bad in (0.0, R(100)):
        with pytest.raises(ValueError):
            ex.plate_force(1.0, bad)


def test_oblique_shock_against_naca_1135():
    """Mach 3, 20 degrees, gamma 1.4: shock 37.76 deg, p2/p1 3.771, M2 1.994."""
    s = ex.oblique_shock(3.0, 1.4, R(20))
    assert (math.degrees(s["beta"]), s["p"], s["mach"]) == pytest.approx((37.76, 3.771, 1.994), rel=5e-4)
    assert ex.oblique_shock(3.0, 1.4, R(35)) is None and ex.pitot(3.0, 1.4) == pytest.approx(12.06, rel=1e-3)


def test_the_published_saturn_deflector():
    """TN D-1275, Mach 3.12, gamma 1.2, 30 degrees, 9.3 psia, 3260 R. Points marked on Figs 8 to 10: M2 1.87, 50.5 psia, 4750 R."""
    s = ex.oblique_shock(3.12, 1.2, R(30))
    assert s["mach"] == pytest.approx(1.87, abs=0.02) and s["p"] * 9.3 == pytest.approx(50.5, rel=0.03) and s["T"] * 3260 == pytest.approx(4750, rel=0.01)


def test_slab_against_the_semi_infinite_solution():
    """A thick plate heats like a half space: (T - Ti) / (Tg - Ti) = 1 - exp(b2) erfc(b), b = h sqrt(a t) / k."""
    h, k, rho, cp = 4000.0, 45.0, 7850.0, 490.0
    t = ex.slab_time(h, 3000.0, 300.0, 1500.0, 0.2, k, rho, cp)
    b = h * math.sqrt(k / (rho * cp) * t) / k
    assert 1 - erfcx(b) == pytest.approx(1200 / 2700, rel=1e-3)
    thin = ex.slab_time(50.0, 3000.0, 300.0, 1500.0, 0.001, k, rho, cp)                # Bi 0.001: a lump
    assert thin == pytest.approx(rho * cp * 0.001 / 50 * math.log(2700 / 1500), rel=2e-3)
    assert ex.slab_time(50.0, 1000.0, 300.0, 1500.0, 0.001, k, rho, cp) is None


def test_plate_time_is_shorter_than_the_published_saturn_chart():
    """TN D-1275 Fig 19: 700 BTU/(hr ft2 F), 6254 R. Thick steel reaches 90 % of melting at 4.45 s, 1 in at 4.3 s. Room-temperature steel properties give 3.2 to
    3.6 s here, 20 to 28 % less, on the safe side."""
    t = ex.slab_time(700 * 5.678263, 6254 / 1.8, 288.7, 0.9 * 1755, 0.0254, 45.0, 7850.0, 490.0)
    assert 0.65 < t / 4.3 < 0.95


# --- radiation -----------------------------------------------------------------------------------------------------------------------------------

def test_view_of_a_long_plume_by_hand():
    """A surface facing an endless cylinder sees r / s."""
    assert ex.view_beside(1.0, 4000.0, 5.0, 2000.0) == pytest.approx(0.2, rel=1e-3)


@pytest.mark.parametrize("which", ["beside", "base"])
def test_views_against_counted_rays(which):
    """Rays leaving the surface with a cosine distribution, counted when they hit the cylinder."""
    r, L, s, n = 1.0, 8.0, 2.5, 400_000
    u = np.random.default_rng(1).random((2, n))
    q, a = np.sqrt(u[0]), 2 * math.pi * u[1]
    t1, t2, nn = q * np.cos(a), q * np.sin(a), np.sqrt(1 - u[0])
    dx, dy, dz, z0 = (-nn, t1, t2, 3.0) if which == "beside" else (t1, t2, nn, 0.0)
    A, B, C = dx ** 2 + dy ** 2, 2 * s * dx, s * s - r * r
    D = B * B - 4 * A * C
    t = np.where(D > 0, (-B - np.sqrt(np.maximum(D, 0))) / (2 * A), -1)
    z = z0 + t * dz
    hit = np.mean((t > 0) & (z >= 0) & (z <= L))
    assert (ex.view_beside(r, L, s, 3.0) if which == "beside" else ex.view_base(r, L, s)) == pytest.approx(hit, rel=0.02)


def test_water_emissivity_chart():
    assert ex.water_emissivity(1500, 10) == pytest.approx(0.105, abs=0.002) and ex.water_emissivity(2000, 100) == pytest.approx(0.299, abs=0.005)
    assert ex.water_emissivity(1500, 0.05) == pytest.approx(0.5 * ex.water_emissivity(1500, 0.1))
    for bad in ((400, 1), (3100, 1), (1500, 2000)):
        with pytest.raises(ValueError):
            ex.water_emissivity(*bad)


# --- engine --------------------------------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def r():
    return ex.analyse(io.load(DEMO), distance=0.5, angle_deg=30, target=0.5, plate=dict(thickness=0.025, k=45, rho=7850, cp=490, T_limit=1600))


def test_exit_state_gives_the_thrust(r):
    """Flow x velocity plus the pressure term, from the exit state, against the thrust of the engine."""
    g, A = r["gas"], math.pi * r["exit_diameter"] ** 2 / 4
    assert g["rho"] * g["V"] ** 2 * A + (g["p"] - 101325) * A == pytest.approx(r["thrust"], rel=0.02)


def test_engine_on_a_plate(r):
    assert r["in_core"] and r["attached"] and r["force"]["along"] == pytest.approx(r["thrust"] / 4)
    assert 101325 < r["p_peak"] < r["p_stagnation"]
    h = r["heat"]
    assert h["h_low"] < h["h_max"] and r["gas"]["T"] < h["T_recovery"] < r["gas"]["T_chamber"] and h["times"][0] < h["times"][1]
    q = r["radiation"]
    assert 0 < q["low"]["beside"] < q["high"]["beside"] < 5.67e-8 * 2206 ** 4 * q["view"]["beside"]


def test_flat_on_says_the_heat_is_not_checked():
    q = ex.analyse(io.load(DEMO), distance=1.5, angle_deg=90)
    assert q["heat"] is None and not q["in_core"] and "NOT CHECKED" in " ".join(q["notes"]) and "radiation" not in q
    assert q["force"]["along"] == pytest.approx(q["thrust"])


def test_command_and_server_task(capsys):
    assert cli.main(["exhaust", str(DEMO), "--distance", "1", "--angle", "90"]) == 0
    assert "NOT CHECKED" in capsys.readouterr().out
    from bsep_sim.server import inputs, wiring
    assert wiring.exhaust(io.load(DEMO), dict(distance=0.5, angle_deg=30), None)["force"]["side"] > 0
    for bad in (dict(distance=0.5), dict(distance=0.5, angle_deg=30, thickness=0.01)):
        with pytest.raises(inputs.InputError):
            wiring.exhaust(io.load(DEMO), bad, None)


def test_the_speed_of_a_small_engine_misses_the_planned_limits():
    """Highest and lowest axis speed of the two OpenFOAM runs, read again from the stored line. The page has to give them as they are."""
    import json
    folder = DEMO.parents[1] / "data/verification/exhaust"
    page = (DEMO.parents[1] / "docs/models/exhaust-loads.md").read_text(encoding="utf-8")
    for name, high, low in (("demo_plume_medium", 1.075, 0.781), ("demo_bell_medium", 1.107, 0.841)):
        d = json.loads((folder / f"{name}_axis.json").read_text(encoding="utf-8"))
        u = [v for x, v in zip(d["x_over_d"], d["speed_ratio"]) if x >= 1]
        assert (max(u), min(u)) == (high, low) and max(u) > 1.05 and d["x_over_d"][-1] < 6.7
        assert f"{max(u):.2f} at" in page or f"{max(u) + 1e-6:.2f} at" in page
    assert "**NOT CHECKED**" in page


def test_the_missed_speed_limits_are_shown_where_the_loads_are(capsys):
    """The command, the card, the summary of the page, the list of failed models and the feature list all say failed, with the numbers of the stored runs."""
    import json
    folder = DEMO.parents[1] / "data/verification/exhaust"
    u, p = [], []
    for f in sorted(folder.glob("*_axis.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        u += [v for x, v in zip(d["x_over_d"], d["speed_ratio"]) if x >= 1]
        p += [v for x, v in zip(d["x_over_d"], d["p_bar"]) if x >= 1]
    assert f"{min(u):.2f} to {max(u):.2f} times" in ex.SPEED_CHECK and f"{min(p):.1f} to {max(p):.1f} bar" in ex.SPEED_CHECK and "FAILED" in ex.SPEED_CHECK
    assert cli.main(["exhaust", str(DEMO), "--distance", "0.5", "--angle", "30"]) == 0 and "FAILED its check" in capsys.readouterr().out
    assert "d.speed_check ? '<div class=\"banner bad\">'" in (ROOT / "bsep_sim/web/cae/js/stages.js").read_text(encoding="utf-8")
    page = (ROOT / "docs/models/exhaust-loads.md").read_text(encoding="utf-8")
    assert "**failed**" in page.split("---")[1] and "0.78 to 1.11" in page.split("---")[1]
    fails = (ROOT / "docs/verification/index.md").read_text(encoding="utf-8").split("### Models that failed")[1].split("## ")[0]
    assert "exhaust-loads.md#small-engine" in fails
    row = next(r for r in (ROOT / "docs/status/features.csv").read_text(encoding="utf-8").splitlines() if r.startswith("D07,"))
    assert ",2,Partial," in row and "failed its check" in row


def test_the_speed_before_the_checked_range_is_named():
    """The line of the starting nozzle has its highest speed at 0.45 exit diameters, before the check starts at 1. The page gives it."""
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    d = json.loads((root / "data/verification/exhaust/demo_plume_medium_axis.json").read_text(encoding="utf-8"))
    pairs = list(zip(d["speed_ratio"], d["x_over_d"]))
    near, checked = max(p for p in pairs if p[1] < 1), max(p for p in pairs if p[1] >= 1)
    assert (near[0], checked[0]) == (1.137, 1.075) and (round(near[1], 2), round(checked[1], 2)) == (0.45, 1.73)
    page = (root / "docs/models/exhaust-loads.md").read_text(encoding="utf-8")
    assert "1.14 times the exit speed at 0.45 exit diameters" in page and "1.08 at 1.73" in page
