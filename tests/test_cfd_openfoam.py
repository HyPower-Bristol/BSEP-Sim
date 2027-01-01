# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""OpenFOAM runner and case writers, tested without OpenFOAM: a small stand-in program plays the solver."""
import importlib.util
import json
import math
import re
import sys
import threading
from pathlib import Path

import pytest

from bsep_sim.cfd import cases, duct_case
from bsep_sim.cfd import manifold_case as mc
from bsep_sim.cfd import openfoam as of

FAKE = r'''
import re, sys, time
from pathlib import Path
app = [a for a in sys.argv[1:] if not a.startswith("-") and a not in ("mpirun", "2")][0]
if app == "boom":
    print("--> FOAM FATAL ERROR: bad"); sys.exit(1)
if app == "simpleFoam":
    t = max([int(p.name) for p in Path(".").iterdir() if p.name.isdigit()] + [0])
    ctl = lambda: Path("system/controlDict").read_text()
    end = int(re.search(r"endTime (\d+)", ctl()).group(1))
    while t < end:
        t += 1
        print(f"Time = {t}\n\nsmoothSolver:  Solving for Ux, Initial residual = {1/t}, Final residual = 0, No Iterations 1\nExecutionTime = {t} s\n", flush=True)
        time.sleep(0.02)
        if "stopAt writeNow" in ctl():
            break
    Path(str(t)).mkdir()
'''


@pytest.fixture
def fake(tmp_path):
    f = tmp_path / "fake.py"
    f.write_text(FAKE, encoding="utf-8")
    return of.Install([sys.executable, str(f)], "fake")


def small(end=40, stages=None):
    return of.Case("t", {"system/controlDict": f"stopAt endTime;\nendTime {end};\n"},
                   stages or [of.Stage(["blockMesh"]), of.Stage(["simpleFoam"], solver=True)], cells=1000, end=end)


def test_run_to_the_end(tmp_path, fake):
    d = of.write_case(small(5), tmp_path / "c")
    seen = []
    j = of.run(d, fake, progress=seen.append, poll=0.05)
    assert j["state"] == "finished" and j["time"] == 5 and j["residuals"]["Ux"] == pytest.approx(0.2)
    assert seen and of.status(d)["state"] == "finished"
    assert of.measured_rate(j) > 0


def test_stop_request_then_resume(tmp_path, fake):
    d = of.write_case(small(200), tmp_path / "c")
    threading.Timer(0.6, of.stop, [d]).start()
    j = of.run(d, fake, poll=0.05)
    assert j["state"] == "stopped" and 0 < j["time"] < 200 and j["stop_reason"] == "stop request"
    first = j["time"]
    (d / "system/controlDict").write_text((d / "system/controlDict").read_text(encoding="utf-8").replace("200", str(int(first) + 5)), encoding="utf-8")
    job = of.status(d)
    job["end"] = first + 5
    of._save(d, job)
    j = of.run(d, fake, poll=0.05)
    assert j["state"] == "finished" and j["time"] == first + 5
    assert (d / "log.simpleFoam").read_text(encoding="utf-8").count("Time = 1\n") == 1          # carried on, did not start again


def test_time_limit(tmp_path, fake):
    j = of.run(of.write_case(small(2000), tmp_path / "c"), fake, poll=0.05, time_limit=0.4)
    assert j["state"] == "stopped" and j["stop_reason"] == "time limit"


def test_failure_keeps_the_message(tmp_path, fake):
    d = of.write_case(small(5, [of.Stage(["boom"])]), tmp_path / "c")
    with pytest.raises(of.OpenFOAMError, match="FOAM FATAL ERROR: bad"):
        of.run(d, fake, poll=0.05)
    assert of.status(d)["state"] == "failed"


def test_refuses_without_memory(tmp_path, fake, monkeypatch):
    monkeypatch.setattr(of, "machine", lambda: dict(cores=4, total_gb=8.0, available_gb=1.0))
    d = of.write_case(small(5), tmp_path / "c")
    with pytest.raises(of.OpenFOAMError, match="Not started"):
        of.run(d, fake)
    assert not (d / "log.blockMesh").exists()


def test_estimate_scales():
    a, b = of.estimate(1e6, 1000, 1), of.estimate(2e6, 1000, 4)
    assert b["seconds"] == pytest.approx(a["seconds"] / 2) and b["memory_gb"] > a["memory_gb"]
    with pytest.raises(ValueError):
        of.estimate(0, 1, 1)


def test_machine_reads_memory():
    m = of.machine()
    assert 0 < m["available_gb"] <= m["total_gb"] and m["cores"] >= 1


def test_missing_openfoam_message(monkeypatch):
    monkeypatch.setattr(of.glob, "glob", lambda p: [])
    assert of.find_install({"PATH": ""}) is None
    monkeypatch.setattr(of, "find_install", lambda env=None: None)
    with pytest.raises(of.OpenFOAMError, match="openfoam.com"):
        of.require_install()


def test_install_from_the_environment():
    i = of.find_install({of.ENV: "docker exec -w {cwd} foam openfoam2606"})
    assert i.command(["blockMesh"], "/x/case") == ["docker", "exec", "-w", "/x/case", "foam", "openfoam2606", "blockMesh"]


def test_case_folder_is_protected(tmp_path):
    d = of.write_case(small(), tmp_path / "c")
    with pytest.raises(of.OpenFOAMError, match="not empty"):
        of.write_case(small(), d)
    with pytest.raises(of.OpenFOAMError, match="outside"):
        of.write_case(of.Case("x", {"../../y": ""}, [], 1, 1), tmp_path / "d")


def test_history_drops_overlapped_rows(tmp_path):
    for start, rows in (("0", "# t v\n10 (1 2 3)\n20 (4 5 6)\n30 (7 8 9)\n"), ("20", "# t v\n30 (0 0 1)\n")):
        p = tmp_path / "postProcessing/f" / start
        p.mkdir(parents=True)
        (p / "surfaceFieldValue.dat").write_text(rows, encoding="utf-8")
    assert of.history(tmp_path, "f") == [[10, 1, 2, 3], [20, 4, 5, 6], [30, 0, 0, 1]]


def test_square_duct_series():
    assert duct_case.exact_f_re() == pytest.approx(56.908, abs=1e-3)


# ------------------------------------------------------------ ring

def _vertices(text):
    body = text.split("vertices\n(\n")[1].split("\n);")[0]
    return [tuple(float(v) for v in line.strip(" ()").split()) for line in body.splitlines()]


def _blocks(text):
    out = []
    for line in text.split("blocks\n(\n")[1].split("\n);")[0].splitlines():
        ids, _, rest = line.split("hex (")[1].partition(")")
        n = rest.split("(")[1].split(")")[0].split()
        out.append(([int(i) for i in ids.split()], [int(i) for i in n], "porous" in rest))
    return out


def _hex_volume(p):
    """Signed volume with flat faces, from six tetrahedra."""
    v = 0.0
    for tet in ((0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6)):
        a, b, c, d = (p[i] for i in tet)
        u, w, x = ([q[i] - a[i] for i in range(3)] for q in (b, c, d))
        v += (u[0] * (w[1] * x[2] - w[2] * x[1]) - u[1] * (w[0] * x[2] - w[2] * x[0]) + u[2] * (w[0] * x[1] - w[1] * x[0])) / 6
    return v


@pytest.mark.parametrize("ring", [mc.SQUARE_RING, mc.RingCase(24, 10e-3, 40e-3, 7.5, 50e-3, 2.08e-3, 2e-3, 40e-3, 10e-3, 900.0,
                                                              790.0, 2.5e-3, 0.6),
                                  mc.RingCase(24, 10e-3, 40e-3, 7.5, 50e-3, 2.08e-3, 2e-3, 40e-3, 10e-3, 900.0, 790.0, 2.5e-3, 0.6, ports=2),
                                  mc.RingCase(24, 7e-3, 40e-3, 7.5, 50e-3, 2.08e-3, 2e-3, 40e-3, 10e-3, 900.0, 790.0, 2.5e-3, 0.6, ports=3)])
def test_ring_mesh(ring):
    text, cells = mc.block_mesh(ring, 0.4e-3)
    v, blocks = _vertices(text), _blocks(text)
    assert len(set(v)) == len(v)
    assert cells == sum(math.prod(n) for _, n, _ in blocks)
    assert all(_hex_volume([v[i] for i in ids]) > 0 for ids, _, _ in blocks)
    # stub volume is exact: straight walls on the drawn corners
    porous = sum(_hex_volume([v[i] for i in ids]) for ids, _, p in blocks if p)
    assert porous == pytest.approx(ring.n * ring.a_stub * (ring.L - ring.L_open), rel=1e-6)
    # the inlet patch holds one flat face of side x side for every port
    faces = [[v[int(i)] for i in f.split()] for f in re.findall(r"\((\d+ \d+ \d+ \d+)\)", text.split("inlet {")[1].split("}")[0])]
    area = sum(math.dist(f[0], f[1]) * math.dist(f[1], f[2]) for f in faces)
    assert area == pytest.approx(ring.ports * ring.side ** 2, rel=1e-6)
    centres = {round(math.degrees(math.atan2(sum(p[1] for p in f), sum(p[0] for p in f))) % (360 / ring.ports) / 5) for f in faces}
    assert max(centres) - min(centres) <= 3                 # every port at the same angle after a turn of one port pitch
    # blocks that share an edge must carry the same count along it
    count = {}
    for ids, n, _ in blocks:
        for axis, pairs in enumerate((((0, 1), (3, 2), (4, 5), (7, 6)), ((0, 3), (1, 2), (4, 7), (5, 6)),
                                      ((0, 4), (1, 5), (2, 6), (3, 7)))):
            for a, b in pairs:
                assert count.setdefault(frozenset((ids[a], ids[b])), n[axis]) == n[axis]


def test_branch_law_carries_the_exit_head():
    """Node to exit static drop = porous + friction + (K_in + 1) q for equal flows, and the exit head is absent at K_out 0."""
    c = mc.SQUARE_RING
    m0 = c.mdot / c.n
    base = c.porous_dp(m0) + c.friction_dp(m0) + 0.5 * c.q_stub
    with_head, without = mc.predict(c, K_out=1.0)[0], mc.predict(c, K_out=0.0)[0]
    assert with_head["node_minus_exit_static"] == pytest.approx(base + c.q_stub, rel=1e-3)
    assert without["node_minus_exit_static"] == pytest.approx(base, rel=1e-3)
    assert c.q_stub == pytest.approx(37948, rel=1e-4)
    assert with_head["port_total"] - without["port_total"] == pytest.approx(c.q_stub, rel=1e-3)


def test_hand_budget():
    """Worked by hand for the square ring: q_port 0.5 x 792 x 9.679^2 = 37.1 kPa, f 0.0246 over 30 / 6.4 port sides 4.28 kPa,
    porous 418.7, friction 25.1, entry 19.0 and exit head 37.9 kPa."""
    h = mc.hand_budget(mc.SQUARE_RING)
    assert h["port_to_node"] == pytest.approx(37.1e3 + 4.28e3, rel=1e-3)
    assert h["node_to_exit"] == pytest.approx((418.7 + 25.1 + 19.0 + 37.9) * 1e3, rel=1e-3)
    assert h["port_total"] == pytest.approx(542.1e3, rel=1e-3)


def test_ring_input_checks():
    with pytest.raises(ValueError, match="overlap"):
        mc.RingCase(200, 6.4e-3, 30e-3, 1.0, 30e-3, 1.5e-3, 3e-3, 40e-3, 10e-3, 300.0, 790.0, 2e-3, 0.3)
    with pytest.raises(ValueError, match="positive"):
        mc.RingCase(9, 6.4e-3, 30e-3, 1.0, 30e-3, 1.5e-3, 3e-3, 40e-3, 10e-3, 300.0, 790.0, 2e-3, 0.0)


def test_named_cases_build_and_unknown_is_refused(tmp_path):
    for name in ("duct_coarse", "square_ring_coarse"):
        of.write_case(cases.build(name), tmp_path / name)
        assert json.loads((tmp_path / name / "job.json").read_text(encoding="utf-8"))["name"] == name
    with pytest.raises(of.OpenFOAMError, match="unknown case"):
        cases.build("nope")
    assert cases.predict("square_ring_coarse")["cases"][0]["port_total"] == pytest.approx(526793, rel=1e-4)


def test_demo_ring_matches_the_recorded_prediction():
    rec = json.loads((Path(__file__).parents[1] / "data/verification/manifold_ring/demo_ring_prediction.json").read_text(encoding="utf-8"))
    ring = mc.from_config(cases.demo_cfg())
    assert ring.n == 24 and ring.side ** 2 == pytest.approx(24 * ring.a_stub, rel=1e-6)
    assert mc.predict(ring)[0]["port_total"] == pytest.approx(rec["cases"][0]["port_total"], rel=1e-3)


def test_ring_checks_apply_the_written_limits():
    """A result made of the 1-D values passes, and one without the exit head fails that check only."""
    c = mc.SQUARE_RING
    pred, m0 = mc.predict(c), c.mdot / c.n
    up = c.friction_dp(m0) * c.L_open / c.L
    res = dict(prediction=pred, swing_200=[5e-4] * c.n, flow_over_mean=pred[0]["flow"], port_total=pred[0]["port_total"],
               node_minus_open_static=1.5 * c.q_stub + up, open_static=[c.porous_dp(m0) + c.friction_dp(m0) - up] * c.n)
    out = mc.checks(res, c)
    assert out["exit_head_over_q"]["value"] == pytest.approx(1.0)
    assert out["port_total_over_1d"]["value"][0] == pytest.approx(0.0)
    assert all(v["ok"] for k, v in out.items() if k != "port_total_over_1d")
    out = mc.checks(dict(res, node_minus_open_static=0.5 * c.q_stub + up), c)
    assert [k for k, v in out.items() if v["ok"] is False] == ["exit_head_over_q"]


def test_recorded_ring_checks_follow_from_the_recorded_averages():
    """The checks stored with each CFD run, worked out again by a separate script from the plane averages and the 1-D records."""
    spec = importlib.util.spec_from_file_location("ring_table", Path(__file__).parents[1] / "tools/compare_manifold_ring.py")
    tab = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tab)
    names = [n for n in tab.ORDER if (tab.ROOT / f"cfd/{n}.json").exists()]
    assert len(names) == 13
    for n in names:
        rec, new = tab.load(f"cfd/{n}.json"), tab.compare(n)
        for k in ("exit_head_over_q", "open_to_exit_static", "stub_flow_worst"):
            assert new[k][0] == pytest.approx(rec["checks"][k]["value"], abs=2e-5), (n, k)
            assert new[k][1] == rec["checks"][k]["ok"], (n, k)
        assert new["port_total_over_1d"][0] == pytest.approx(rec["checks"]["port_total_over_1d"]["value"], abs=2e-5)
        assert new["settled"][1] == rec["flow_settled"]


def test_porous_block_with_slip_walls():
    """The block takes the drop of the porous zone and the wall friction of its length: 418.72 + 0.75 x 25.10 = 437.55 kPa. rho u^2 / 2 is 37.95 kPa over
    30 mm, so f = 437.55 / 37.95 / 0.03 = 384.3 per metre. Only the case with slip walls has the patch, and the ring it is of stays the same."""
    from bsep_sim.cfd import manifold_case as mc
    c = mc.SQUARE_RING
    assert mc.slip_block(c) == pytest.approx(437.55 / 37.948 / 0.03, rel=1e-4)
    a, b = mc.build(c, 0.6e-3), mc.build(c, 0.6e-3, slip=True)
    assert a.cells == b.cells and a.meta["ring"] == b.meta["ring"] and "block" not in a.meta and b.meta["block"] == "slip"
    assert "slip" not in "".join(a.files.values()) and "f (367.8 " in a.files["constant/fvOptions"] and "f (384.3" in b.files["constant/fvOptions"]
    faces = re.search(r"slip \{ type patch; faces \((.*)\); \}", b.files["system/blockMeshDict"])[1]
    assert faces.count("(") == 4 * b.files["system/blockMeshDict"].count(") porous (")
    assert all("slip {" in b.files[f] for f in ("0/U", "0/p", "0/k", "0/omega", "0/nut"))
    t = mc.build_time(c, 0.6e-3, slip=True)
    assert t.meta["kind"] == "manifold_ring_time" and t.meta["block"] == "slip"


def test_wall_layer_of_a_porous_passage():
    """By hand, tools/ring_branch_study.py: nu u'' = f/2 (u^2 - Uc^2) has the displacement 2 sqrt(3) (sqrt(3) - sqrt(2)) lengths of (nu / (f Uc))^0.5. Checked by solving it."""
    from scipy.integrate import quad
    from tools import ring_branch_study as b
    d, _ = quad(lambda u: (1 - u) / ((1 - u) * math.sqrt((u + 2) / 3)), 0, 1)
    assert d == pytest.approx(b.LAYER) == pytest.approx(1.1010, abs=1e-4)
    from bsep_sim.cfd import manifold_case as mc
    r = b.thin_layer(mc.SQUARE_RING)
    assert r["displacement"] == pytest.approx(28.3e-6, rel=2e-3) and r["drop"] == pytest.approx(470.5e3, rel=1e-3) and r["formula"] == pytest.approx(437.55e3, rel=1e-4)


def test_the_gap_of_the_ring_is_the_sum_of_its_parts():
    import json
    from tools import ring_branch_study as b
    for f in b.RUNS:
        p, gap = b.parts(json.loads((b.ROOT / f"data/verification/manifold_ring/cfd/{f}.json").read_text(encoding="utf-8")))
        assert sum(p.values()) == pytest.approx(gap, abs=20)                    # the stored numbers have six digits


def test_the_square_ring_with_slip_walls_still_misses_its_limit():
    """Port pressure over the 1-D model from the stored runs: 548.9 / 532.9 = 1.030, above the limit of 1.02. The meshes agree, and the parts add up to the gap within the rounding of the
    records, which keep six digits, or about 1 Pa for each pressure."""
    import importlib.util
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("ring_branch_study", root / "tools/ring_branch_study.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    r = {m: json.loads((root / f"data/verification/manifold_ring/cfd/square_ring_slip_{m}_time.json").read_text(encoding="utf-8")) for m in ("coarse", "medium")}
    for d in r.values():
        p, gap = tool.parts(d)
        assert sum(p.values()) == pytest.approx(gap, abs=5.0) and gap / (d["port_total"] - gap) == pytest.approx(0.030, abs=5e-4) and not d["not_checked"]
    assert abs(r["medium"]["port_total"] / r["coarse"]["port_total"] - 1) < 0.003
