# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CFD videos: the start-up case, the video data made from its field pictures, the stored demo and the page's own arithmetic."""
import base64
import gzip
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.cfd import cases, movie
from bsep_sim.cfd import openfoam as of

JS = Path(__file__).resolve().parents[1] / "bsep_sim" / "web" / "cae" / "js" / "cfd_video.js"


@pytest.fixture(scope="module")
def startup():
    return cases.build("demo_startup")


def test_a_start_up_begins_with_still_gas_and_ramps_the_inlet(startup):
    ramp, end, frames = cases.STARTUP
    assert startup.meta["kind"] == "nozzle_plume" and startup.end == pytest.approx(end, rel=1e-3)
    assert "p0 table ((0 101325) (0.0008 4000000))" in startup.files["0/p"] and "type totalTemperature; T0 uniform" in startup.files["0/T"]
    assert "(0 0 0)\n(0 0 0)" in startup.files["0/U"]                     # nothing moves at the start
    steps = round(startup.end / startup.dt)
    assert f"writeInterval {steps // frames};" in startup.files["system/controlDict"]
    assert cases.build_engine(cases.DEMO, "nozzle_startup").meta["startup"]["ramp"] == ramp


def test_the_ordinary_plume_case_has_no_ramp_and_no_frames():
    c = cases.build("demo_plume_coarse")
    assert "startup" not in c.meta and "movie" not in c.files["system/controlDict"] and "uniformTotalPressure" not in c.files["0/p"]


def test_a_ramp_as_long_as_the_run_is_refused():
    with pytest.raises(of.OpenFOAMError, match="ramp"):
        cases.plume_case.from_config(cases.DEMO, 10, startup=(1e-3, 1.5e-3, 50))


def _run(folder, case, n, p_of_frame):
    """A finished run whose field pictures are made up: one pressure for each frame, everywhere."""
    of.write_case(case, folder)
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    job.update(state="finished", time=case.end)
    (folder / "job.json").write_text(json.dumps(job), encoding="utf-8")
    x, r = np.meshgrid(np.linspace(case.meta["x_start"], case.meta["x_exit"] + 0.4, 40), np.linspace(0.001, 0.1, 20))
    xy = np.column_stack((x.ravel(), r.ravel(), 0 * x.ravel()))
    for i in range(n):
        d = folder / "postProcessing/movie" / f"{(i + 1) * 1e-4:g}"
        d.mkdir(parents=True)
        for name, v in (("p", [p_of_frame(i)]), ("T", [1000.0]), ("U", [300.0, 0.0, 0.0])):
            rows = np.column_stack((xy, np.tile(v, (len(xy), 1))))
            (d / f"{name}_cut.raw").write_text(f"# {name}  FACE_DATA {len(xy)}\n#  x y z\n" + "".join(" ".join(map(str, q)) + "\n" for q in rows), encoding="utf-8")


def test_the_video_data_holds_every_frame_and_the_mean_of_the_last(tmp_path, startup):
    _run(tmp_path / "r", startup, 20, lambda i: 1e5 * (i + 1))
    m = json.loads(gzip.decompress(movie.packed(tmp_path / "r")))
    assert len(m["frames"]) == len(m["times"]) == 20          # a run with frames this far apart keeps them all
    q = m["quantities"]["p"]
    byte = movie.undiff(m["steady"]["fields"]["p"], m["nr"])[0, 0]
    assert np.exp(np.log(q["lo"]) + byte / 255 * np.log(q["hi"] / q["lo"])) == pytest.approx(18.5, rel=0.02)   # frames 17 to 20 bar
    assert m["steady"]["change"] == pytest.approx(2 / 18.5, rel=1e-3)     # 19.5 against 17.5 bar: not settled, and it says so
    fluid = np.frombuffer(base64.b64decode(m["fluid"]), np.uint8).reshape(m["nr"], m["nx"])
    assert fluid[0, 0] == 1 and fluid[-1, 0] == 0                         # on the axis inside, above the chamber wall outside


def test_too_few_frames_and_an_ordinary_run_are_refused(tmp_path, startup):
    _run(tmp_path / "few", startup, 3, lambda i: 1e5)
    with pytest.raises(of.OpenFOAMError, match="at least 10"):
        movie.build(tmp_path / "few")
    of.write_case(cases.build("demo_plume_coarse"), tmp_path / "plain")
    with pytest.raises(of.OpenFOAMError, match="only a start-up"):
        movie.build(tmp_path / "plain")


def test_the_stored_demo_run_is_complete():
    m = json.loads(gzip.decompress(movie.DEMO.read_bytes()))
    assert m["state"] == "finished" and len(m["frames"]) >= 80 and m["end"] == pytest.approx(cases.STARTUP_FINE[1], rel=1e-2)
    assert movie.undiff(m["frames"][-1]["mach"], m["nr"]).shape == (m["nr"], m["nx"])
    gaps = np.diff([t for t in m["times"] if t <= movie.EARLY])
    assert gaps.max() < 4.1e-6                                 # close enough in time that a moving shock glides
    assert np.diff(m["times"]).max() < 1.1 * movie.LATE


def test_a_field_comes_back_from_its_text_in_python_and_in_the_page():
    rng = np.random.default_rng(1)
    a = np.vstack((np.zeros(9), np.full(9, 255.0), rng.uniform(-20, 300, (4, 9))))       # jumps over the whole range, and values off the scale
    s, want = movie._diff(a, 0.0, 255.0), np.clip(np.round(a), 0, 255).astype(np.uint8)
    assert (movie.undiff(s, 6) == want).all()
    if shutil.which("node"):
        js = f"const P = require({json.dumps(str(JS))}); console.log(JSON.stringify([...P.undiff({json.dumps(s)}, 9)]));"
        assert json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout) == want.ravel().tolist()


def test_the_time_between_kept_frames_grows_without_a_jump():
    t = np.arange(1, 1000) * 4.002e-6
    k = t[movie._kept(t)]
    d = np.diff(k)
    assert d[k[1:] <= movie.EARLY].max() < 4.1e-6 and k[-1] == t[-1] and d.max() < 1.1 * movie.LATE
    assert np.diff(d[:-1]).max() < 4.1e-6                       # one step of the run at a time


def test_the_stored_manifold_streamlines_run_from_the_holes_to_the_passages():
    m = json.loads(gzip.decompress(movie.MANIFOLD.read_bytes()))
    assert m["kind"] == "manifold" and m["channels"] == 24 and m["passages"] == 4 and m["settled"]
    ends = np.array([line[-1][:3] for line in m["lines"]])
    assert len(ends) > 100 and np.median(ends[:, 0]) < -4      # most leave the ring, along -x, through a passage
    assert len(m["surface"]["triangles"]) % 3 == 0


def test_an_ordinary_nozzle_run_has_no_manifold_streamlines(tmp_path):
    of.write_case(cases.build("demo_plume_coarse"), tmp_path / "plain")
    with pytest.raises((of.OpenFOAMError, KeyError, ValueError)):
        movie.manifold(tmp_path / "plain")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_a_streamline_follows_the_flow_and_stops_at_the_edge():
    js = f"""const P = require({json.dumps(str(JS))});
      const n = 11, m = {{ x0: 0, x1: 1, r1: 1, nx: n, nr: n }}, s = {{ u: new Uint8Array(n * n).fill(255), v: new Uint8Array(n * n).fill(128), umax: 100, fluid: new Uint8Array(n * n).fill(1) }};
      console.log(JSON.stringify([P.stream(m, s, 0, 0.5, 0.05), P.value({{ lo: 1, hi: 100, log: true }}, 127.5), P.velocity(m, s, 2, 0)]));"""
    line, mid, outside = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert outside is None and mid == pytest.approx(10)
    assert line[-1][0] == pytest.approx(1.0, abs=0.06) and line[-1][1] == pytest.approx(0.5, abs=0.02)
    assert line[-1][2] == pytest.approx(line[-1][0] / 100, rel=0.01)      # time of flight at 100 m/s


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_start_of_the_video_runs_slower():
    js = f"const P = require({json.dumps(str(JS))}), t = [0.4e-3, 0.8e-3, 1.1e-3], u = [4e-6, 8e-6, 12e-6]; console.log(JSON.stringify([P.schedule(t), P.rate(t, 1, 30), P.schedule(u)]));"
    order, rate, fine = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert order == [0, 0, 0, 1, 1, 1, 2] and rate == pytest.approx(0.4e-3 * 30 / 3) and fine == [0, 1, 2]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_the_field_fades_outside_the_jet_and_stays_whole_in_the_nozzle():
    js = f"""const P = require({json.dumps(str(JS))}), m = {{ x0: -0.1, x1: 0.4, r1: 0.08, x_exit: 0.05, d_exit: 0.06 }};
      console.log(JSON.stringify([P.fade(m, 0, 0.03), P.fade(m, 0.15, 0.0), P.fade(m, 0.15, 0.08), P.fade(m, 0.4, 0.0), P.glow(300, 0, 1, 3000), P.glow(3000, 3, 2, 3000), P.still(0), P.still(1), P.closeup(0), P.closeup(0.7), P.closeup(1)]));"""
    inside, axis, side, end, cold, hot, rest, moving, start, held, last = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert (inside, axis, side, end) == (1, 1, 0, 0) and cold[3] == 0 and hot[3] == 1 and (rest, moving) == (0, 1) and (start, held, last) == (0, 1, 0)


def test_a_field_is_read_between_cells_and_at_the_nearest_cell_outside():
    x, y = (a.ravel() for a in np.meshgrid(np.linspace(0, 1, 6), np.linspace(0, 1, 5)))
    y[3] += 1e-16                                            # a cell a hair off the edge of the mesh, as in real runs
    cells, w = movie._weights(np.column_stack((x, y)), np.array([[0.33, 0.41], [1.0, 1.0], [2.0, 0.5]]))
    assert ((2 * x + 3 * y)[cells] * w).sum(1) == pytest.approx([0.66 + 1.23, 5.0, 2.0 + 1.5])
