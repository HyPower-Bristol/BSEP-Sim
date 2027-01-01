import json
import math
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("manifold3d")
trimesh = pytest.importorskip("trimesh")

from bsep_sim.cfd import cases, collector_case as cc  # noqa: E402
from bsep_sim.cfd import openfoam as of  # noqa: E402
from bsep_sim.server import cfd_jobs  # noqa: E402

RING = cc.Collector(n=24, r_in=0.035, area=3.46e-6, side=6.4e-3, side_end=3.9e-3, blend=0.6e-3, passages=4, hole_d=2.1e-3,
                    mdot=0.6, rho=672.0, mu=2e-4, dp_ch=7.4e5, exponent=1.92)


def test_hand_numbers():
    d = RING.d_passage
    assert d == pytest.approx(math.sqrt(4 * 24 * 3.46e-6 / (math.pi * 4)))
    assert RING.v_passage == pytest.approx(0.6 / 4 / (672 * math.pi * d * d / 4))
    p = cc.predict(RING)
    f = (p["passage"] / RING.q_passage - 1.5) / (8e-3 / d)          # entry 0.5, exit 1.0, the rest friction
    assert 0.01 < f < 0.025
    for row in p["cases"]:
        assert row["dp"] == pytest.approx(p["passage"] + row["ring"])
        assert 0 < row["spread"] < 0.02


def test_fluid_volume_and_patches():
    V, F, names = cc.solid(RING)
    m = trimesh.Trimesh(V, F, process=False)
    assert m.is_watertight and m.is_winding_consistent
    assert set(names) == {"walls", *(f"in{j}" for j in range(24)), *(f"out{k}" for k in range(4))}
    area = lambda n: m.area_faces[names == n].sum()  # noqa: E731
    assert area("in5") == pytest.approx(math.pi * 2.1 ** 2 / 4, rel=0.02)
    assert area("out2") == pytest.approx(math.pi * (RING.d_passage * 1e3) ** 2 / 4, rel=0.02)


def test_case_and_study_names():
    case = cc.build(RING, 0.5e-3)
    assert [s.argv[0] for s in case.stages][:2] == ["blockMesh", "snappyHexMesh"] and case.meta["ring"]["passages"] == 4
    assert case.end >= (cc.START + 2 * cc.HALF) * case.meta["fill_time"]
    assert cases.COLLECTOR.fullmatch("demo_collector_c400_s80_e50_b10_h25_p3")
    assert not cases.COLLECTOR.fullmatch("demo_collector_c40")
    other = cases.build("demo_collector_c500_s80_p3")
    assert other.meta["ring"]["side"] == pytest.approx(8e-3) and other.meta["ring"]["passages"] == 3
    with pytest.raises(of.OpenFOAMError):
        cases.build("demo_collector_c500_x1")
    with pytest.raises(ValueError):
        cc.scaled(RING, hole_d=5e-3)


def result(**over):
    from dataclasses import asdict
    r = dict(ring=asdict(RING), cells=100_000, settled=True, spread=0.009, dp=66000.0, dead=0.09)
    return dict(r, **over)


def test_compare_and_verdict():
    assert cc.compare(result(), result(dp=68000.0))["ok"]
    assert not cc.compare(result(), result(dp=72000.0))["ok"]
    assert not cc.compare(result(), result(spread=0.013))["ok"]
    assert not cc.compare(result(settled=False), result())["ok"]
    assert not cc.compare(result(dead=math.nan), result())["ok"]
    ok = cc.compare(result(), result())
    good = cc.verdict(result(), ok, 0.02)
    assert "within" in good[0] and good[-1].startswith("UNVALIDATED")
    assert "above" in cc.verdict(result(spread=0.05), ok, 0.02)[0]
    assert cc.verdict(result(), None, 0.02)[0].startswith("NOT CHECKED: one mesh size")
    assert "do not agree" in cc.verdict(result(), dict(ok=False), 0.02)[0]


def test_stored_result_is_matched_by_shape(tmp_path, monkeypatch):
    class NoJobs:
        def list(self):
            return []
    stored = tmp_path / "result.json"
    stored.write_text(json.dumps(dict(coarse=result(), medium=result(cells=300_000))), encoding="utf-8")
    monkeypatch.setattr(cfd_jobs, "STORED", stored)
    got = cfd_jobs.collector_result(NoJobs(), result()["ring"], 0.02)
    assert got["agreement"]["ok"] and got["result"]["cells"] == 300_000
    assert cfd_jobs.collector_result(NoJobs(), dict(result()["ring"], side=7e-3), 0.02)["result"] is None


def test_stored_demo_run_is_the_demo_manifold():
    """The stored run goes with the demo engine before alpha 2, and its two mesh sizes are what the verdict says of them."""
    s = json.loads(Path(cfd_jobs.STORED).read_text(encoding="utf-8"))
    c = cc.from_config(cases.demo_cfg())
    from dataclasses import asdict
    for r in (s["coarse"], s["medium"]):
        assert cc.same_shape(r["ring"], asdict(c))
        assert np.ptp(r["flow_over_mean"]) == pytest.approx(r["spread"])
        assert r["sum_over_total"] == pytest.approx(1.0, abs=1e-3)
