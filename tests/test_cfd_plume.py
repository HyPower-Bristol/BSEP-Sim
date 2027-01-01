# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Free jet and nozzle plume case for OpenFOAM (bsep_sim/cfd/plume_case.py): mesh, start field, data and reading, without OpenFOAM."""
import math
import re

import numpy as np
import pytest

from bsep_sim.cfd import cases
from bsep_sim.cfd import openfoam as of
from bsep_sim.cfd import plume_case as pc
from bsep_sim.geometry import contour

AIR = dict(gamma=1.4, R=287.05)


def cone(eps=1.6, rt=0.01):
    return contour.build(rt, 2.5 * rt, 3 * rt, math.radians(30), rt, 1.5 * rt, 0.4 * rt, eps, divergent="cone", alpha=math.radians(10))


def blocks(text):
    v = [tuple(float(a) for a in line.strip(" ()").split()) for line in text.split("vertices\n(\n")[1].split("\n);")[0].splitlines()]
    out = []
    for line in text.split("blocks\n(\n")[1].split("\n);")[0].splitlines():
        ids = [int(i) for i in re.search(r"hex \(([^)]*)\)", line).group(1).split()]
        n = [int(i) for i in re.search(r"\) \((\d+ \d+ \d+)\)", line).group(1).split()]
        out.append(([v[i] for i in ids], n))
    return out


def test_measured_values_and_fit():
    assert pc.measured_shock(1.0, 9.8) == 2.9 and pc.measured_shock(1.5, 5.99) == 3.07 and pc.measured_shock(1.5, 3.46, 10) == 2.15
    assert pc.measured_shock(1.0, 60.0) is None and pc.measured_shock(2.0, 5.0) is None
    # by hand: 1.52 x 9.8^0.437 = 4.121, 1.55 x 0 = 0, last term 0.5 x (0 - 1) = -0.5
    assert pc.wavelength_fit(1.0, 9.8) == pytest.approx(3.621, abs=1e-3)
    # Mach 1.5, ratio 1: 1.55 b - 0.55 b = b = 1.118, the inviscid value
    assert pc.wavelength_fit(1.5, 1.0) == pytest.approx(math.sqrt(1.25))
    assert pc.wavelength_fit(1.5, 2.0) == pytest.approx(pc.wavelength_fit(1.5, 2.0 + 1e-9), abs=0.01)       # the two parts meet within 0.008


def test_exit_state():
    """Mach 1.5 from 300 K: T = 300 / 1.45 = 206.9 K, u = 1.5 (1.4 x 287.05 x 206.9)^0.5 = 432.5 m/s."""
    p, T, u = pc.Jet(1.5, 5.99).exit()
    assert (p, T, u) == pytest.approx((5.99 * 101325, 206.90, 432.5), rel=1e-3)
    with pytest.raises(ValueError):
        pc.Jet(0.5, 2.0)


@pytest.mark.parametrize("case", [lambda: pc.build_jet(pc.Jet(1.0, 9.8), 12), lambda: pc.build_nozzle(cone(), 2e6, 300.0, p_amb=1e5, cells=10, **AIR)])
def test_wedge_mesh_and_start(case):
    c = case()
    bs = blocks(c.files["system/blockMeshDict"])
    assert c.cells == sum(n[0] * n[1] * n[2] for _, n in bs)
    for v, _ in bs:                                     # right-handed, and thinner than nothing only on the axis
        a, b, d = (np.array(v[i]) - np.array(v[0]) for i in (1, 3, 7))
        assert np.dot(np.cross(a, b), d) > 0
    count = {}
    for v, n in bs:
        for axis, pairs in enumerate((((0, 1), (3, 2)), ((0, 3), (1, 2)))):
            for i, j in pairs:
                assert count.setdefault(frozenset((v[i], v[j])), n[axis]) == n[axis]
    for name in ("0/p", "0/T", "0/U"):
        assert int(c.files[name].split("List<")[1].split("\n")[1]) == c.cells
    assert "wedge" in c.files["system/blockMeshDict"] and set(re.findall(r"^  (\w+) \{ type", c.files["system/blockMeshDict"], re.M)) >= {"inlet", "plate", "outlet", "side"}


def test_nozzle_start_is_isentropic():
    """Exit of area ratio 1.6 in air: Mach 1.935 from the tables, p/p0 = 0.1413, T/T0 = 0.5718."""
    c = pc.build_nozzle(cone(), 2e6, 300.0, p_amb=1e5, cells=10, **AIR)
    p = np.array([float(v) for v in c.files["0/p"].split("(\n")[1].split("\n)")[0].splitlines()])
    T = np.array([float(v) for v in c.files["0/T"].split("(\n")[1].split("\n)")[0].splitlines()])
    hot = p < 1e5 * 10
    k = np.argmin(np.where(T < 299.9, T, 1e9))
    assert T[k] / 300 == pytest.approx(0.5718, rel=0.02) and (p[k] / 2e6) == pytest.approx(0.1413, rel=0.05) and hot.any()
    assert p[T < 299.9] / 2e6 == pytest.approx((T[T < 299.9] / 300) ** 3.5, rel=1e-3)
    # 1-D mass flow by hand: 0.6847 x p0 A / (R T0)^0.5 = 0.6847 x 2e6 x 3.1416e-4 / 293.45
    assert pc.predict(c)["mdot_1d"] == pytest.approx(0.6847 * 2e6 * math.pi * 1e-4 / math.sqrt(287.05 * 300), rel=1e-3)


def profile(x, at, low=0.05, high=3.0):
    return np.where(x < at, 5.0 * np.exp(-x * math.log(5.0 / low) / at), high * np.exp(-(x - at) / 4)) * 1e5


def test_shock_position():
    x = np.linspace(0.05, 9.95, 100)
    assert pc.shock_position(x, profile(x, 2.9), 0.0, 1e5) == pytest.approx(2.9, abs=0.1)
    assert pc.shock_position(x, 5e5 * np.exp(-x), 0.0, 1e5) is None
    wave = 1e5 * (1 + 0.2 * np.sin(x * 3))              # weak waves are no shock
    assert pc.shock_position(x, wave, 0.0, 1e5) is None


def test_the_weak_internal_shock_is_passed_over():
    """A conical nozzle sends a compression from the end of its throat arc to the axis ahead of the normal shock: here a factor of 2.1
    at 0.84 d, then the main shock, a factor of 15, at 1.9 d."""
    x = np.linspace(0.02, 5.98, 150)
    p = 1e5 * np.interp(x, [0, 0.8, 0.88, 1.88, 1.94, 3, 6], [3.8, 0.5, 1.05, 0.1, 1.5, 1.8, 1.0])
    assert pc.shock_position(x, p, 0.0, 1e5) == pytest.approx(1.91, abs=0.04)
    p = 1e5 * np.interp(x, [0, 0.8, 0.88, 6], [3.8, 0.35, 1.05, 0.9])        # with nothing stronger behind it, it is the first shock
    assert pc.shock_position(x, p, 0.0, 1e5) == pytest.approx(0.84, abs=0.04)


@pytest.mark.parametrize("quality, at, share", [("fast", 1.79, 0.49), ("fine", 0.49, 0.55)])
def test_a_close_choice_of_the_first_shock_is_said(quality, at, share):
    """Stored axis pressure of the demo plume. The first shock is at 0.47 to 0.49 d. At `fast` its rise is just under the rule and a later one is taken."""
    import json
    from pathlib import Path
    r = json.loads((Path(__file__).resolve().parents[1] / "data/verification/plume/demo_fast_solver.json").read_text(encoding="utf-8"))[quality]
    x, p = np.array(r["x"]), np.array(r["p"])
    assert pc.shock_position(x, p, 0.0, 1.0) == pytest.approx(at, abs=0.01) == pytest.approx(r["shock_over_d"], abs=0.01)
    why = pc.shock_doubt(x, p, 0.0, 1.0)
    assert f"{at:.2f} exit diameters was taken" in why and f"has {share:.2f}" in why and why.count("The rise at") == 1         # later rises are left out


def test_a_clear_first_shock_gives_no_warning():
    x = np.linspace(0.05, 9.95, 100)
    assert pc.shock_doubt(x, profile(x, 2.9), 0.0, 1.0) is None and pc.shock_doubt(x, 5e5 * np.exp(-x), 0.0, 1.0) is None
    assert pc.shock_position(x, profile(x, 2.9), 20.0, 1.0) is None and pc.shock_doubt(x, profile(x, 2.9), 20.0, 1.0) is None      # nothing behind the exit
    # by hand: ln 2 / ln 10 = 0.30 is clear of one half, ln 3 / ln 10 = 0.48 is not
    two = lambda k: np.interp(x, [0, 1.95, 2.05, 4.95, 5.05, 10], [1.0, 0.1, 0.1 * k, 0.05, 0.5, 0.4])  # noqa: E731
    assert pc.shock_doubt(x, two(2), 0.0, 1.0) is None and "has 0.48" in pc.shock_doubt(x, two(3), 0.0, 1.0)


def test_the_warning_covers_the_overlap_of_the_jets():
    """Stored rises of 12 jets. Internal shocks and first main shocks overlap in strength, and the warning has to mark the whole overlap."""
    import csv
    from pathlib import Path
    with open(Path(__file__).resolve().parents[1] / "data/validation/plume_shock_rise_shares.csv", encoding="utf-8") as fh:
        rows = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(fh)]
    jets = {tuple(r[k] for k in ("jet_mach", "nozzle_angle_deg", "pj_over_pinf")) for r in rows}
    late = (3.0, 5.0, 1.05)                    # here the main shock is passed over, at 1.85 d
    key = lambda r: (r["jet_mach"], r["nozzle_angle_deg"], r["pj_over_pinf"])  # noqa: E731
    inner = max(r["share_of_largest"] for r in rows if not r["taken"] and key(r) != late)
    main = max(r["share_of_largest"] for r in rows if not r["taken"] and key(r) == late)
    assert len(jets) == 12 and inner == pytest.approx(0.44, abs=0.005) and main == pytest.approx(0.39, abs=0.005) and 0.5 - pc.DOUBT < main < inner
    assert len({key(r) for r in rows if abs(r["share_of_largest"] - 0.5) <= pc.DOUBT}) == 5
    assert pc.DOUBT == 0.15


def run_folder(tmp_path, case, state="finished", at=lambda t: 2.9, bad=None, times=60, shape=None):
    d = of.write_case(case, tmp_path)
    m = case.meta
    x = np.linspace(0.05, 9.95, 100)
    for i in range(1, times + 1):
        t = case.end * i / times
        p = d / f"postProcessing/axis/{t:.6g}"
        p.mkdir(parents=True)
        q = shape(x, i) if shape else profile(x, at(i / times))
        if i == bad:
            q[5] = math.nan
        (p / "line_p.xy").write_text("".join(f"{m['x_exit'] + a * m['d_exit']:.9g} {b:.9g}\n" for a, b in zip(x, q)), encoding="utf-8")
    of._save(d, dict(of.status(d), state=state, time=case.end, solver_seconds=10.0, nprocs=1))
    return d


def test_read_a_jet(tmp_path):
    case = pc.build_jet(pc.Jet(1.0, 9.8), 12)
    r = cases.read(run_folder(tmp_path / "a", case))
    assert r["checks"]["shock_position"]["status"] == "pass" and r["shock_share"] == 1.0 and r["not_checked"] is None
    assert cases.monitor(tmp_path / "a")["series"][0]["values"][-1] == pytest.approx(2.9, abs=0.1)
    r = cases.read(run_folder(tmp_path / "b", case, at=lambda s: 3.3))
    assert r["checks"]["shock_position"]["status"] == "fail" and r["checks"]["averaged_long_enough"]["status"] == "pass"
    r = cases.read(run_folder(tmp_path / "c", case, at=lambda s: 2.0 + s))
    assert r["checks"]["averaged_long_enough"]["status"] == "fail"
    for name, k in (("d", dict(state="stopped")), ("e", dict(bad=50)), ("f", dict(times=20))):
        r = cases.read(run_folder(tmp_path / name, case, **k))
        assert r["not_checked"] and all(v["status"] == "NOT CHECKED" and v["ok"] is None for v in r["checks"].values()), name


def test_the_shock_is_followed_when_a_later_one_is_stronger_for_a_moment(tmp_path):
    """First shock a factor of 3 at 2 d. The second one at 5 d is a factor of 1.4, and a factor of 12 in every tenth sample. By the rule for one
    profile those samples would give 5 d and the average 2.3 d."""
    def two(x, i):
        low = 0.05 if i % 10 == 0 else 0.42
        return 1e5 * np.interp(x, [0, 1.95, 2.05, 4.95, 5.05, 10], [1.0, 0.2, 0.6, low, 0.6, 0.5])
    x = np.linspace(0.05, 9.95, 100)
    assert pc.shock_position(x, two(x, 10), 0.0, 1e5) == pytest.approx(5.0, abs=0.1)
    assert pc.shock_position(x, two(x, 10), 0.0, 1e5, near=2.0) == pytest.approx(2.0, abs=0.1)
    r = cases.read(run_folder(tmp_path, pc.build_jet(pc.Jet(1.0, 9.8), 12), shape=two))
    assert r["shock_over_d"] == pytest.approx(2.0, abs=0.1) and r["shock_swing"] < 0.11 and r["shock_share"] == 1.0


def exit_plane(folder, n, radius, p, u, T):
    """The sampled exit plane of a uniform stream, with five cells outside the exit."""
    d = folder / "postProcessing/exitRaw/1"
    d.mkdir(parents=True)
    r = (np.arange(n + 5) + 0.5) * radius / n
    for name, cols in (("p", [f"{p:.9g}"]), ("U", [f"{u:.9g}", "0", "0"]), ("T", [f"{T:.9g}"])):
        rows = "".join(" ".join([".1", f"{a:.9g}", "0", *cols]) + "\n" for a in r)
        (d / f"{name}_exit.raw").write_text(f"# {name} FACE_DATA {len(r)}\n# x y z\n" + rows, encoding="utf-8")


def test_exit_integrals_of_a_uniform_flow(tmp_path):
    """rho u A and (p + rho u^2) A of a uniform stream, 1 bar, 300 K, 500 m/s, radius 10 mm."""
    exit_plane(tmp_path, 20, 0.01, 1e5, 500, 300)
    m, f = pc.exit_integrals(tmp_path, AIR, 0.01, 20, 0.01)[0]
    rho, A = 1e5 / (287.05 * 300), math.pi * 1e-4
    assert m == pytest.approx(rho * 500 * A) and f == pytest.approx((1e5 + rho * 500 ** 2) * A)


def test_recorded_runs_give_the_verdicts_of_the_page():
    """The records in data/verification/plume with the limits written before the runs. The Mach 1.5 jet fails two of them, those at Mach 2 and 2.5 one each."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("compare_plume", Path(__file__).resolve().parents[1] / "tools/compare_plume.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    failed = {k for k, (_, _, ok) in tool.checks().items() if not ok}
    assert failed == {"jet_mach15 shock position, medium", "jet_mach15 shock position, coarse to medium", "jet_mach20 shock position, fine", "jet_mach25 shock position, fine"}
    # by hand: p0/p = 9.8 x 1.893 = 18.55, 0.67 x 4.307 = 2.886
    assert tool.mach_disc(1.0, 9.8) == pytest.approx(2.886, abs=1e-3)
    for name in ("jet_sonic", "jet_mach15"):
        r = tool.load(f"{name}_medium")
        assert pc.shock_position(np.array(r["axis_x_over_d"]), np.array(r["mean_axis_p"]), 0.0, 1.0) == pytest.approx(r["shock_over_d"], rel=0.02)


def test_a_shock_in_some_samples_only_does_not_pass(tmp_path):
    """The plan asks for a shock in every sample. Here two of three samples have none, and the rest sit on the measured value."""
    none = lambda x: 5e5 * np.exp(-x)  # noqa: E731
    r = cases.read(run_folder(tmp_path, pc.build_jet(pc.Jet(1.0, 9.8), 12), shape=lambda x, i: profile(x, 2.9) if i % 3 == 0 else none(x)))
    assert r["shock_share"] == pytest.approx(1 / 3, abs=0.03) and r["shock_over_d"] == pytest.approx(2.9, abs=0.1)
    assert r["checks"]["shock_in_every_sample"]["status"] == "fail" and r["checks"]["shock_position"]["status"] == "NOT CHECKED" and r["checks"]["shock_position"]["ok"] is None


def test_a_mean_that_still_moves_does_not_pass(tmp_path):
    """The shock moves by a fifth between the halves of the judged time and the mean happens to be the measured value."""
    r = cases.read(run_folder(tmp_path, pc.build_jet(pc.Jet(1.0, 9.8), 12), at=lambda s: 2.6 if s <= 0.75 else 3.2))
    assert abs(r["shock_over_d"] / 2.9 - 1) < 0.05 and r["halves_differ"] > 0.15
    assert r["checks"]["averaged_long_enough"]["status"] == "fail" and r["checks"]["shock_position"]["status"] == "NOT CHECKED"


def test_one_run_is_never_a_mesh_check(tmp_path):
    r = cases.read(run_folder(tmp_path, pc.build_jet(pc.Jet(1.0, 9.8), 12)))
    assert r["checks"]["shock_position"]["status"] == "pass" and r["checks"]["mesh_change"]["status"] == "NOT CHECKED" and "one mesh" in r["checks"]["mesh_change"]["why"]


def test_the_extra_run_is_no_evidence():
    import json
    from pathlib import Path
    r = json.loads((Path(__file__).resolve().parents[1] / "data/verification/plume/jet_mach15_68_cells.json").read_text(encoding="utf-8"))
    assert r["checks"]["shock_position"]["status"] == "NOT CHECKED" and r["checks"]["shock_position"]["ok"] is None and "not part of the plan" in r["note"]


@pytest.mark.parametrize("name", ["jet_sonic_coarse", "jet_sonic_medium", "jet_mach15_coarse", "jet_mach15_medium", "demo_plume_coarse", "demo_plume_medium",
                                  *(f"jet_mach{m}_{q}" for m in (20, 25, 30) for q in ("medium", "fine"))])
def test_stored_records_hold_every_check_of_the_reader(name):
    """Worked out from the numbers of the record itself, by the function that judges a run."""
    import json
    from pathlib import Path
    r = json.loads((Path(__file__).resolve().parents[1] / f"data/verification/plume/{name}.json").read_text(encoding="utf-8"))
    want = pc.checks(r)
    assert set(r["checks"]) == set(want) == {"shock_in_every_sample", "averaged_long_enough", "mesh_change"} | ({"shock_position"} if name.startswith("jet") else set())
    for k, c in want.items():
        got = r["checks"][k]
        assert {a: b for a, b in got.items() if a != "value"} == {a: b for a, b in c.items() if a != "value"}
        assert got["value"] is None if c["value"] is None else got["value"] == pytest.approx(c["value"], abs=4e-6)      # six digits are stored
    assert r["checks"]["mesh_change"]["status"] == "NOT CHECKED"


def test_wall_pressure_and_thrust_halves(tmp_path):
    """Made-up samples: the wall pressure is 2 bar less 1 bar over the length, 10 % higher in the first half of the run, which does not count."""
    d = tmp_path / "postProcessing/wallRaw"
    for i in range(1, 11):
        p = d / f"{i / 10}/p_wall.raw"
        p.parent.mkdir(parents=True)
        rows = [(x, 0.01, 0.0, (2e5 - 1e5 * x) * (1.1 if i <= 5 else 1.0)) for x in (0.6, 0.2, 0.4)]
        p.write_text("# p  FACE_DATA 3\n# x y z p\n" + "".join(" ".join(map(str, r)) + "\n" for r in rows), encoding="utf-8")
    x, p = pc.wall_pressure(tmp_path)
    assert x.tolist() == [0.2, 0.4, 0.6] and p == pytest.approx([1.8e5, 1.6e5, 1.4e5])
    assert pc.wall_pressure(tmp_path / "none") is None
    base = dict(shock_share=1.0, halves_differ=0.001, not_checked=None)
    assert "thrust_averaged_long_enough" not in pc.checks(base)
    for v, want in ((0.0005, "pass"), (0.002, "fail")):
        assert pc.checks(dict(base, thrust_halves=v))["thrust_averaged_long_enough"]["status"] == want


def test_every_kept_picture_exists_and_is_small():
    import re
    from pathlib import Path
    folder = Path(__file__).resolve().parents[1] / "docs/verification"
    shown = re.findall(r"\]\((img/cfd_runs/[^)]+)\)", (folder / "cfd-pictures.md").read_text(encoding="utf-8"))
    kept = list((folder / "img/cfd_runs").glob("*.png"))
    assert len(shown) == 14 and all((folder / s).is_file() for s in shown)
    assert len(kept) == 30 and max(p.stat().st_size for p in kept) < 40_000 and sum(p.stat().st_size for p in kept) < 600_000


def test_jets_are_drawn_with_absolute_pressure(monkeypatch):
    """The compressible solver holds absolute pressure, the ring solver pressure above the channel exits. The drawing gets the label of its own case."""
    from types import SimpleNamespace as N

    from bsep_sim.cfd import fields, manifold_case
    seen = []
    monkeypatch.setattr(fields, "load", lambda folder, plane, rho, absolute=False: seen.append(absolute))
    for module in (pc, manifold_case):
        monkeypatch.setattr(module, "planes", lambda folder: ([N(name="a")], 1.0))
        monkeypatch.setattr(cases, "_module", lambda folder, m=module: m)
        cases.field("x", "a")
    assert seen == [True, False]


def test_the_fast_solver_fails_the_shock_positions_at_mach_2_to_3():
    """The stored comparison with the 45 points of NASA TR R-6 Fig 8, counted again. The page has to say that it fails."""
    import csv
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    rows = [r for r in csv.DictReader(open(root / "data/validation/plume_shock_residuals.csv", encoding="utf-8")) if r["quality"] == "fine"]
    points = list(csv.DictReader(open(root / "data/extracted/nozzle/19980228067_Fig8cde_shock_position_figure_digitised.csv", encoding="utf-8")))
    assert [(r["jet_mach"], r["pj_over_pinf"], r["l_over_dj"]) for r in rows] == [(r["jet_mach"], r["pj_over_pinf"], r["l_over_dj"]) for r in points] and len(rows) == 45
    miss = [abs(float(r["calculated"]) / float(r["l_over_dj"]) - 1) for r in rows]
    assert sum(m <= 0.10 for m in miss) == 19 and max(miss) == pytest.approx(1.736, abs=1e-3)
    assert "42 % (19 of 45) **FAIL**" in (root / "docs/verification/plume-cfd.md").read_text(encoding="utf-8")


def test_the_turbulence_model_hides_the_normal_shock():
    """The search of the page: five changes one at a time. Only the run without turbulence model has slow flow on the axis, and only it comes within 5 %."""
    import json
    from pathlib import Path
    folder = Path(__file__).resolve().parents[1] / "data/verification/plume"
    shock = json.loads((folder / "normal_shock.json").read_text(encoding="utf-8"))
    run = {n: json.loads((folder / f"{n}.json").read_text(encoding="utf-8")) for n in shock}
    for n in ("coarse", "inlet", "domain", "minmod"):
        assert run[f"jet_mach20_{n}"]["shock_over_d"] / 2.95 > 1.14 and shock[f"jet_mach20_{n}"]["width"] == 0
    assert run["jet_mach20_laminar"]["checks"]["shock_position"]["status"] == "pass" and shock["jet_mach20_laminar"]["width"] == 0.5
    assert run["jet_mach25_laminar"]["checks"]["shock_position"]["status"] == "NOT CHECKED" and abs(run["jet_mach25_laminar"]["shock_over_d"] / 4.28 - 1) < 0.01
    assert run["jet_mach30_laminar"]["checks"]["shock_position"]["status"] == "fail"


def test_width_of_a_normal_shock_by_hand():
    """Slow flow out to 0.3 diameters behind station 2, and a slow layer at 0.8 that does not join the axis: width 0.6 there and nothing before it."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("normal_shock", Path(__file__).resolve().parents[1] / "tools/normal_shock.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    x, r = (a.ravel() for a in np.meshgrid(np.arange(1, 3.001, 0.05), np.arange(0, 1.001, 0.05)))
    speed = np.where(((x > 2.01) & (r < 0.31)) | (r > 0.79), 100.0, 600.0)
    w = tool.width(x, r, speed, 317.0, 0.05, stop=2.95)
    assert set(w) == {f"{c:.1f}" for c in np.arange(2.1, 2.95, 0.1)} and set(w.values()) == {0.6}


@pytest.mark.parametrize("name, changed", [("jet_mach20_laminar", "constant/turbulenceProperties"), ("jet_mach20_minmod", "system/fvSchemes")])
def test_a_search_run_changes_one_file(name, changed):
    a, b = cases.build("jet_mach20_coarse"), cases.build(name)
    assert {k for k in a.files if a.files[k] != b.files[k]} == {changed}


def test_the_plume_card_says_that_shock_positions_failed():
    """36 of 45 points within 10 % with the larger block, counted again from the list, in the message of the solver, on the page and on the card."""
    import csv
    from pathlib import Path
    from bsep_sim.cfd import euler2d
    root = Path(__file__).resolve().parents[1]
    with open(root / "data/validation/plume_shock_residuals_large_block.csv", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["quality"] == "fine"]
    miss = sorted(abs(float(r["calculated"]) / float(r["l_over_dj"]) - 1) for r in rows)
    assert len(miss) == 45 and sum(m <= 0.10 for m in miss) == 36 and miss[-2:] == pytest.approx([0.427, 2.848], abs=1e-3)
    assert "Of 45 measured" in euler2d.PLUME_SHOCKS and "36 are within 10 %" in euler2d.PLUME_SHOCKS and "up to 43 %" in euler2d.PLUME_SHOCKS and "FAILED" in euler2d.PLUME_SHOCKS
    assert "80 % (36 of 45) **FAIL**" in (root / "docs/verification/plume-cfd.md").read_text(encoding="utf-8")
    js = (root / "bsep_sim/web/cae/js/results.js").read_text(encoding="utf-8")
    assert "/^plume.shocks.failed/i.test(f)" in js and "Shock positions failed their check: they are not good to 10 %." in js and "bad.indexOf('Of 45')" in js


def test_the_cause_is_claimed_only_where_the_run_settled():
    """The run without a turbulence model settled at Mach 2 (halves within 2 %) and did not at Mach 2.5, so the page names the cause at Mach 2 alone."""
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    halves = {m: json.loads((root / f"data/verification/plume/jet_mach{m}_laminar.json").read_text(encoding="utf-8"))["halves_differ"] for m in ("20", "25")}
    page = (root / "docs/verification/plume-cfd.md").read_text(encoding="utf-8")
    assert halves["20"] < 0.02 < halves["25"] and "is the cause at Mach 2.**" in page and "cause there is **NOT CHECKED**" in page


def _own(**changes):
    """The stored medium run of the demo nozzle, as the run of a user's own nozzle would be: with the answers of the 2-D solver beside it."""
    import json
    from pathlib import Path
    r = json.loads((Path(__file__).resolve().parents[1] / "data/verification/nozzle_optimise/cfd/demo_plume_medium.json").read_text(encoding="utf-8"))
    return dict(r, mdot_1d=1.32719, mdot_2d=1.31931, thrust_vac_2d=3246.01, separated=False, **changes)


def test_own_nozzle_is_judged_against_the_2_d_solver():
    """By hand: 1.32210 / 1.31931 = 1.0021 and 3253.7 / 3246.0 = 1.0024, both within 1 %. The shocks of the plume are not judged."""
    r = _own()
    c = pc.checks(r)
    assert set(c) == {"mass_flow_averaged_long_enough", "thrust_averaged_long_enough", "mass_flow_against_2_d", "vacuum_thrust_against_2_d", "mesh_change"}
    assert c["mass_flow_against_2_d"]["value"] == pytest.approx(0.0021, abs=1e-4) and c["mass_flow_against_2_d"]["status"] == "pass"
    assert c["vacuum_thrust_against_2_d"]["value"] == pytest.approx(r["thrust_vac"] / 3246.01 - 1) and c["vacuum_thrust_against_2_d"]["status"] == "pass"
    assert pc.checks(dict(r, mdot_2d=1.30))["mass_flow_against_2_d"]["status"] == "fail"
    assert "again with more cells" in c["mesh_change"]["why"]          # tools/compare_plume.py knows the stored runs only


@pytest.mark.parametrize("change, word", [(dict(cells_across=60), "holds from 88 cells"), (dict(separated=True), "frictionless"), (dict(separated=None), "not known"),
                                          (dict(mdot_halves=0.002), "not averaged long enough"), (dict(thrust_vac_halves=0.002), "not averaged long enough"), (dict(not_checked="the run is stopped, it has not finished"), "has not finished")])
def test_own_nozzle_is_not_judged_when_it_cannot_be(change, word):
    c = pc.checks({**_own(), **change})
    for k in ("mass_flow_against_2_d", "vacuum_thrust_against_2_d"):
        assert c[k]["status"] == "NOT CHECKED" and c[k]["ok"] is None and word in c[k]["why"] and c[k]["value"] is not None


def test_case_of_an_own_nozzle():
    """The demo engine through the engine door gives the named medium case, with both answers written beside it. A choked throat by hand: 1.3272 kg/s."""
    from pathlib import Path
    demo = Path(__file__).resolve().parents[1] / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml"
    a, b = cases.build_engine(demo, "nozzle_plume"), cases.build("demo_plume_medium")
    assert a.cells == b.cells and a.files["system/blockMeshDict"] == b.files["system/blockMeshDict"] and a.meta["cells_across"] == 88 and a.meta["separated"] is False
    p = cases.predict_case(a)
    assert p["mdot_1d"] == pytest.approx(1.3272, abs=2e-4) and abs(p["mdot_2d"] / p["mdot_1d"] - 1) < 0.01 and 3200 < p["thrust_vac_2d"] < 3300
    assert cases.describe(a)["title"] == "Nozzle and plume of this engine" and set(cases.ENGINE_INPUTS) == set(cases.ENGINE_KINDS)


def test_nozzles_other_than_the_demo_give_the_verdicts_of_the_page():
    """Three engine files with the limits written before the runs. All pass. The page also has to say that the cone failed in the first reading."""
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("compare_plume", root / "tools/compare_plume.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    got = tool.own_nozzles()
    assert len(got) == 15 and all(ok for _, _, ok in got.values())
    assert got["aerojet_kee6_calorimeter mdot, 44 cells against 2-D"][0] == pytest.approx(0.788145 / 0.788113 - 1, abs=2e-6)
    page = (root / "docs/verification/plume-cfd.md").read_text(encoding="utf-8")
    assert "+1.77 % **FAIL**" in page and "+1.54 % **FAIL**" in page
    for n in tool.OWN:
        r = tool.load(f"{n}_44")
        assert 0.98 < r["mdot"] / r["mdot_1d"] < 1 and {k: c["status"] for k, c in pc.checks(r).items()} == {k: c["status"] for k, c in r["checks"].items()}
        for q in ("mdot", "thrust_vac"):
            v, _, ok = got[f"{n} {q}, 44 cells against 2-D"]
            assert f"{100 * v:+.2f} % **{'pass' if ok else 'FAIL'}**".replace("-", "\u2212") in page


@pytest.mark.parametrize("half_angle", [8.0, 25.0])
def test_exit_integrals_of_a_nozzle_that_still_opens(tmp_path, half_angle):
    """1-D flow of a known mass flow in a cone. The plane holds the values of the last cells, half a cell ahead of the exit, where the area is smaller.
    With the area of the exit the mass flow came out up to 2 % high, which failed a nozzle that was right."""
    from bsep_sim.cfd import euler2d
    k, R, p0, T0, rt, re, n = 1.2, 330.0, 100e5, 3700.0, 0.0065, 0.015, 44
    last = re - 0.75 * re / n * math.tan(math.radians(half_angle))          # cells are 1.5 times as long as high

    def flow(r):
        M = float(euler2d._mach_from_area((r / rt) ** 2, k, False))
        T = T0 / (1 + (k - 1) / 2 * M * M)
        return p0 * (T / T0) ** (k / (k - 1)), M * math.sqrt(k * R * T), T
    gas = dict(p0=p0, T0=T0, gamma=k, R=R)
    exit_plane(tmp_path, n, re, *flow(last))
    m, f = pc.exit_integrals(tmp_path, gas, re, n, last)[0]
    p, u, T = flow(re)
    A = math.pi * re ** 2
    assert m == pytest.approx(pc.mdot_1d(dict(gas=gas, r_throat=rt)), rel=1e-5) and f == pytest.approx((p + p / (R * T) * u * u) * A, rel=1e-4)


def test_the_case_keeps_the_radius_at_the_last_cells():
    """The demo bell opens by 9 degrees at the exit. By hand: 30.877 mm less 0.75 x 30.877 / 44 x tan(9.1) = 30.79 mm."""
    m = cases.build("demo_plume_medium").meta
    assert m["r_last"] == pytest.approx(0.03079, abs=1e-5) and m["r_last"] < m["d_exit"] / 2
