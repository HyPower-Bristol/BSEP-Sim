# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""A gas-side wall from a CSV or DXF file analysed as the engine's own (docs/models/contour-import.md) and the size limits
(docs/models/size-limits.md)."""
import csv
import math
from pathlib import Path

import numpy as np
import pytest

from bsep_sim import cli
from bsep_sim.engine import io, size_limits as sl
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.engine.hardware import import_contour, read_contour_csv
from bsep_sim.geometry import bell_angles, contour as ct, export, moc, rao

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs/demo_3kN_40bar.yaml"


@pytest.fixture(scope="module")
def cfg():
    return io.load(DEMO).model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None))


@pytest.fixture(scope="module")
def drawn(cfg):
    return analyze(cfg, run_regen=False)


@pytest.fixture(scope="module")
def files(drawn, tmp_path_factory):
    d = tmp_path_factory.mktemp("contour")
    con = drawn.contour
    export.write_csv(d / "c.csv", export.contour_rows(con))
    export.write_dxf(d / "c.dxf", con)
    with open(d / "inch.csv", "w", encoding="utf-8") as f:
        f.write("x,r\n" + "".join(f"{a / 0.0254:.6f},{b / 0.0254:.6f}\n" for a, b in zip(con.x, con.r)))
    return d


@pytest.mark.parametrize("name,unit", [("c.csv", None), ("c.dxf", None), ("inch.csv", "in")])
def test_round_trip_through_a_file(cfg, drawn, files, name, unit):
    """The demo engine's own wall, written and read back, gives the same engine."""
    r = analyze(import_contour(cfg, files / name, unit), run_regen=False)
    assert r.config.chamber.contour_file == name
    for k in ("d_t_mm", "r_e_mm", "length_mm", "l_star_m", "thrust_sl"):
        assert r.summary[k] == pytest.approx(drawn.summary[k], rel=3e-4), k


def test_cone_by_hand(cfg, tmp_path):
    """Volume, area ratio and length of a chamber made of two cones, by hand."""
    rc, rt, re_, a1, a2 = 30.0, 12.0, 27.0, math.radians(30), math.radians(15)
    x1, x2 = (rc - rt) / math.tan(a1), (re_ - rt) / math.tan(a2)
    x = np.r_[np.linspace(-x1, 0, 200), np.linspace(0, x2, 200)[1:]]
    r = np.where(x < 0, rt - x * math.tan(a1), rt + x * math.tan(a2))
    p = tmp_path / "two.csv"
    p.write_text("x_mm,r_mm\n" + "".join(f"{a:.6f},{b:.6f}\n" for a, b in zip(x, r)), encoding="utf-8")
    c = import_contour(cfg, p).chamber
    assert c.eps == pytest.approx((27 / 12) ** 2, rel=1e-5) and c.contraction == pytest.approx(6.25, rel=1e-5)
    v = math.pi * x1 / 3 * (rc ** 2 + rc * rt + rt ** 2)
    assert c.l_star == pytest.approx(v / (math.pi * rt ** 2) / 1e3, rel=2e-4)


def test_a_wrong_unit_or_shape_is_refused(cfg, files, tmp_path):
    with pytest.raises(ValueError, match="unit of a CSV"):
        import_contour(cfg, files / "c.csv", "auto")
    with pytest.raises(ValueError, match="must be 'm'"):
        read_contour_csv(files / "c.csv", "ft")
    (tmp_path / "half.csv").write_text("x,r\n" + "".join(f"{i},{10 + i}\n" for i in range(20)), encoding="utf-8")
    with pytest.raises(ValueError, match="throat"):
        import_contour(cfg, tmp_path / "half.csv")
    d = import_contour(cfg, files / "c.csv").model_dump()
    d["chamber"]["eps"] = 8.0
    with pytest.raises(ValueError, match="does not match the imported contour"):
        EngineConfig.model_validate(d)


# --- flow along the imported wall -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("eps,lf,R2", [(6.0, 0.85, 0.8), (8.0, 0.8, 0.382), (20.0, 0.8, 0.382)])
def test_wall_flow_gives_back_the_optimum_bell(eps, lf, R2):
    """The optimum bell is found from a control surface. Following its finished wall from the throat gives the same thrust."""
    b = rao.bell(*rao.key(1.2115, 1.5, R2, eps, lf))
    w = rao.wall_flow_cached(1.2115, 1.5, tuple(b["x"]), tuple(b["r"]))
    assert w["lambda_div"] == pytest.approx(b["lambda_div"], abs=3e-4)
    assert abs(w["mass_err"]) < 1e-3 and abs(w["force_err"]) < 1e-3


def _wall(**k):
    c = ct.build(r_t=1.0, r_c=2.5, l_cyl=2.0, theta_conv=math.radians(30), r_cu=1.0, r1=1.5, n=300, **k)
    i = c.x > 0
    return tuple(np.r_[0, c.x[i]]), tuple(np.r_[1, c.r[i]])


def test_wall_flow_against_the_euler_record():
    """Stored 2-D Euler runs (tools/validate_wall_flow.py): parabolas and a cone. What cannot be followed is refused, never guessed."""
    rows = list(csv.DictReader(x for x in (ROOT / "data/validation/wall_flow_euler.csv").read_text(encoding="utf-8").splitlines() if x[0] != "#"))
    seen = 0
    for r in rows:
        eps, lf = float(r["area_ratio"]), float(r["length_fraction"])
        if r["wall"] == "cone":
            w = _wall(r2=0.8, eps=eps, divergent="cone", alpha=math.radians(15))
        else:
            tn, te = bell_angles.rao_chart(eps, lf)
            w = _wall(r2=0.382, eps=eps, divergent="parabola", theta_n=math.radians(tn), theta_e=math.radians(te), l_frac=lf)
        if not r["lambda_net"]:
            with pytest.raises(ValueError):
                rao.wall_flow_cached(1.2115, 1.5, *w)
            continue
        seen += 1
        assert rao.wall_flow_cached(1.2115, 1.5, *w)["lambda_div"] == pytest.approx(float(r["lambda_euler"]), abs=1e-3)
    assert seen >= 4


def test_cone_divergence_near_the_textbook_value():
    """(1 + cos 15 deg) / 2 = 0.9830 holds for source flow. A real throat gives a little more."""
    lam = rao.wall_flow_cached(1.2115, 1.5, *_wall(r2=0.8, eps=6.0, divergent="cone", alpha=math.radians(15)))["lambda_div"]
    assert 0 < lam - (1 + math.cos(math.radians(15))) / 2 < 0.003


def test_a_net_that_does_not_close_is_not_used(cfg, drawn, files, monkeypatch):
    c = import_contour(cfg, files / "c.csv")
    monkeypatch.setattr(rao, "wall_flow", lambda *a, **k: dict(lambda_div=0.99, mass_err=0.01, force_err=0.0))
    rao.wall_flow_cached.cache_clear()
    try:
        r = analyze(c, run_regen=False)
        assert "lambda_div" not in r.summary and any("not worked out" in f for f in r.flags)
    finally:
        rao.wall_flow_cached.cache_clear()


# --- size limits --------------------------------------------------------------------------------------------------------------------------------

LIM = dict(throat_diameter=dict(min=0.020), exit_diameter=dict(max=0.055), length=dict(max=0.250))


def test_fit_by_hand(cfg, drawn):
    """Thrust range: areas grow with thrust. Area ratio and pressure at the edge: the sized engine sits on the limit."""
    r = sl.fit(cfg, LIM)
    F, dt, de = 3000.0, drawn.summary["d_t_mm"], 2 * drawn.summary["r_e_mm"]
    assert [x["ok"] for x in r["rows"]] == [True, False, False] and not r["ok"]
    assert r["thrust_range"] == pytest.approx((F * (20 / dt) ** 2, F * (55 / de) ** 2), rel=1e-9)
    ch = cfg.chamber.model_copy(update=dict(eps=r["eps_max"]))
    g = sl.sizes(analyze(cfg.model_copy(update=dict(chamber=ch)), run_regen=False).contour)
    assert g["exit_diameter"] == pytest.approx(0.055, rel=1e-4) or g["length"] == pytest.approx(0.250, rel=1e-4)
    assert g["exit_diameter"] <= 0.055 * 1.0001 and g["length"] <= 0.250 * 1.0001
    p = cfg.operating.model_copy(update=dict(pc=r["pc_max"]))
    assert analyze(cfg.model_copy(update=dict(operating=p)), run_regen=False).summary["d_t_mm"] == pytest.approx(20.0, rel=1e-4)


def test_thrust_range_against_a_sized_engine(cfg):
    lo, _ = sl.fit(cfg, LIM)["thrust_range"]
    c = cfg.model_copy(update=dict(chamber=cfg.chamber.model_copy(update=dict(thrust=lo))))
    assert analyze(c, run_regen=False).summary["d_t_mm"] == pytest.approx(20.0, rel=1e-6)


def test_limits_travel_with_the_design(cfg):
    r = analyze(cfg.model_copy(update=dict(limits=LIM)), run_regen=False)
    assert sum(f.startswith("SIZE:") for f in r.flags) == 2
    from bsep_sim.server import compute
    t = compute.tier1(cfg.model_copy(update=dict(limits=LIM)))
    assert {x["name"]: x["ok"] for x in t["limits"]} == dict(throat_diameter=True, exit_diameter=False, length=False)
    assert not compute.tier1(cfg)["limits"]


def test_nothing_fits_is_said(cfg):
    r = sl.fit(cfg, dict(throat_diameter=dict(min=0.030), exit_diameter=dict(max=0.040)))
    assert any("No thrust meets both" in t for t in sl.advice(r))
    assert r["eps_max"] < (0.040 / 0.0252) ** 2 * 1.05


def test_command_line(files, tmp_path, capsys):
    y = tmp_path / "imp.yaml"
    assert cli.main(["contour", str(DEMO), str(files / "c.dxf"), "-o", str(y)]) == 0
    assert "divergence efficiency    0.98" in capsys.readouterr().out and io.load(y).chamber.contour_file == "c.dxf"
    assert cli.main(["size", str(y), "--max-exit", "55"]) == 0
    out = capsys.readouterr().out
    assert "DOES NOT FIT" in out and "comes from a file" in out
    assert cli.main(["size", str(DEMO)]) != 0
