# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The solid engine of the full render: one closed solid that follows the design, and the meshes made of it."""
import copy
import sys

import numpy as np
import pytest
import yaml

from bsep_sim.cad import artwork, engraving, film, params, solid
from bsep_sim.engine.config import EngineConfig, Mark

pytest.importorskip("build123d")


def design(**more):
    with open("configs/demo_3kN_40bar.yaml", encoding="utf-8") as fh:
        return EngineConfig.model_validate(dict(yaml.safe_load(fh), **more))


@pytest.fixture(scope="module")
def built():
    cfg = design(mount=dict(type="lugs"), body=dict(bolts=8, flange_t=0.012, ring_ribs=20),
                 engraving=dict(marks=[dict(art="contour", place="exit_ring", size=0.008), dict(text="A", size=0.02), dict(art="rosette", place="lug", size=0.008), dict(text="B", place="exit", size=0.004), dict(text="C", place="flange", size=0.005, mode="cut")]))
    return solid.Model(params.build_params(cfg), cfg.model_dump(mode="json"))


@pytest.fixture(scope="module")
def meshes(built):
    return solid.collect(built, 0.1, 0.4, 3.0, pieces=True)


def test_one_closed_solid_with_every_blend(built):
    assert built.notes == []
    assert len(built.whole.solids()) == 1 and built.whole.is_valid


@pytest.mark.parametrize("name", ["demo_3kN_40bar", "example_1kN_50bar", "showcase_4kN"])
def test_the_flange_has_metal_round_its_bolts(name):
    P = params.build_params(f"configs/{name}.yaml")
    E = solid.Engine(P)
    assert E.lobe >= 1.5 * P["flange"]["bolt_d"]      # NASA-STD-5020: never under 1.5 diameters


def test_it_follows_the_design(built, meshes):
    E, w = built.E, built.E.P["wall"]
    box = built.whole.bounding_box()
    assert box.max.Z == pytest.approx(12.0) and box.min.Z == pytest.approx(-w["L"], abs=0.05)      # flange_t, then the wall
    assert E.bolts == 8 and E.ring_ribs == [20, 20]
    x, y, _ = solid._polar(E.pcd, E.phase)
    left = built.outside & solid._cylinder((x, y, -1), (x, y, 13), E.hole / 2 - 0.01)
    assert not getattr(left, "volume", 0)      # the bolt hole is open
    V = np.concatenate([m["V"] for k, m in meshes.items() if k.startswith("body-")])
    V = V[(V[:, 2] < -0.5) & (V[:, 2] > 0.5 - w["L"])]
    gap = np.hypot(V[:, 0], V[:, 1]) - np.interp(-V[:, 2], E.u, E.rg)      # the bore is the gas contour: nothing inside it, points on it
    assert gap.min() > -0.12 and np.ptp(V[gap < 0.12][:, 2]) > 0.3 * w["L"]      # the straight chamber has no points of its own


def test_the_pieces_cover_the_whole_solid(built, meshes):
    area = lambda m: np.linalg.norm(np.cross(m["V"][m["F"][:, 1]] - m["V"][m["F"][:, 0]], m["V"][m["F"][:, 2]] - m["V"][m["F"][:, 0]]), axis=1).sum() / 2
    assert sum(area(m) for k, m in meshes.items() if k.startswith("body-")) == pytest.approx(built.whole.area, rel=0.01)
    names = {k.removesuffix("-faced") for k in meshes}
    assert {"body-wall", "body-flange", "body-fins0", "body-lugs0", "body-lugs1", "body-ports-inlet", "body-ports-outlet", "build-inner", "build-outer", "channel-ribs", "ring-ribs-head", "fit-inlet-nut-thread"} <= names


def test_round_edges_seen_from_close_by_are_round(built, meshes):
    p = next(p for p in built.ports if p["name"] == "inlet")
    assert p["land"] > p["R"]      # a boss with six flats
    face = next(f for f in built.whole.faces() if np.linalg.norm(np.array(tuple(f.center())) - p["face"]) < 0.5 and abs(np.dot(tuple(f.normal_at()), p["d"])) > 0.999)
    rim = max(face.edges(), key=lambda e: e.length)
    assert rim.is_closed and rim.length == pytest.approx(2 * np.pi * (0.93 * p["land"] - 0.3), rel=1e-3)      # one circle: the flats do not cut into it
    V = meshes["channel-ribs"]["V"]
    end = np.hypot(*V[V[:, 2] > 0][:, :2].T)
    assert len(end) >= 10 * int(built.E.P["wall"]["n9"]) * int(built.E.P["wall"]["branches"][0])
    assert np.ptp(end[end > end.mean()]) < 1e-3 and np.ptp(end[end < end.mean()]) < 1e-3      # every point of a rib's end is on one of two circles


def test_every_mesh_can_be_drawn(meshes):
    for name, m in meshes.items():
        assert np.isfinite(m["V"]).all() and m["F"].max() < len(m["V"]) == len(m["N"]), name
        assert np.allclose(np.linalg.norm(m["N"], axis=1), 1, atol=1e-2), name


def test_marks_land_where_they_belong(built, meshes):
    E, r = built.E, lambda k: np.hypot(*meshes[k]["V"][:, :2].T)
    u = lambda k: -meshes[k]["V"][:, 2]
    assert u("mark0-raised").min() > E.exit.foot[0] and r("mark0-raised").max() <= E.exit.top + 0.6
    assert r("mark1-raised").max() == pytest.approx(E.Rc + 0.5, abs=0.05)
    assert r("mark2-raised").min() > E.Rc
    assert u("mark3-raised").max() == pytest.approx(E.L + 0.5, abs=0.05)
    assert meshes["mark4-cut"]["kind"] == "cut" and u("mark4-cut").max() < 0


def test_a_band_closes_round_the_flange_without_overlap(built):
    E = built.E
    round_ = np.hypot(*np.diff(np.vstack([E.rim, E.rim[:1]]), axis=0).T).sum()
    fit = round(round_ / (60 / 31.6 * 8.5))
    for copies, drawn in ((48, fit), (fit, fit), (4, 4)):
        cfg = design(engraving=dict(marks=[dict(art="band", place="flange", size=0.0085, copies=copies)]))
        P, E.notes = dict(E.P, engraving=params.build_params(cfg)["engraving"]), []
        E.P, old = P, E.P
        try:
            V, N, F = solid.marks(E, 3.0)[0][2]
        finally:
            E.P, notes, E.notes = old, E.notes, []
        assert len(notes) == (copies > drawn)
        one = V[:len(V) // drawn, :2]      # the first repeat, measured along the edge
        at = np.argmin(np.linalg.norm(E.rim[None] - one[:, None], axis=2), axis=1) / len(E.rim) * round_
        at = (at - at[0] + round_ / 2) % round_
        assert len(V) % drawn == 0
        assert np.ptp(at) == pytest.approx(round_ / drawn if copies >= fit else 60 / 31.6 * 8.5, abs=1.0)


def test_the_view_gets_shaded_meshes(built, monkeypatch):
    monkeypatch.setattr(solid, "Model", lambda P, config: built)
    made, notes = solid.view(built.E.P)
    assert notes == []
    for m in made:
        assert len(m["tint"]) == len(m["positions"]) and 0 <= m["tint"].min() and m["tint"].max() <= 1
        assert m["finish"] in ("body", "faced", "steel", "washer", "cut")
    wall = next(m for m in made if m["name"] == "body-wall")
    assert wall["positions"][:, 0].max() == pytest.approx(built.E.L, abs=0.05)      # x from the injector face


@pytest.mark.parametrize("name", artwork.NAMES)
def test_artwork_draws(name):
    x, y, d = engraving.field(*engraving.shapes(Mark(art=name).model_dump(), [("THRUST", "3 kN"), ("FUEL", "IPA")]), 0.1)
    assert (d < 0).any() and (d > 0).any()


def test_the_plate_reads_the_design():
    rows = dict(artwork.plate_rows(design()))
    assert rows["THRUST"] == "3 kN" and rows["CHAMBER"] == "40 bar"


def test_lettering_on_the_exit_reads_from_behind_the_engine(built):
    flat = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])      # across, up, height off the face
    p = solid._on_exit(built.E, dict(station=0.5), flat)
    assert np.cross(p[1] - p[0], p[2] - p[0])[2] < 0      # right-handed about the way out of the exit, so not mirrored


def test_a_crashed_kernel_is_run_again_without_the_rounding(monkeypatch):
    runs = []

    class Child:
        returncode = None

        def __init__(self, args, **_):
            self.tmp = solid.Path(args[-1])
            runs.append(solid.pickle.loads((self.tmp / "job").read_bytes())[3])

        def poll(self):
            if len(runs) == 1:
                (self.tmp / "log").write_text("fin root 1.6", encoding="utf-8")
                self.returncode = -11
            else:
                (self.tmp / "out").write_bytes(solid.pickle.dumps("made"))
                self.returncode = 0
            return self.returncode

        kill = wait = lambda self: None

    monkeypatch.setattr(solid.subprocess, "Popen", Child)
    assert solid.apart("view", {}) == "made" and runs == [set(), {"fin root 1.6"}]


def test_the_film_command_counts_only_the_frames_it_makes(capsys):
    film.run([sys.executable, "-c", "for k in range(1, 7): print('append frame', k)"], {2, 5})
    said = capsys.readouterr().out
    assert "frame 2, 1 of 2 made" in said and "frame 5, 2 of 2 made" in said and "frame 6" not in said


def test_a_spoiled_cut_is_tried_again_on_the_same_body():
    """The kernel's first cut of this engine fails and spoils what it was made from: every later try failed on it too."""
    M = solid.Model(params.build_params("configs/example_1kN_50bar.yaml"))
    assert M.notes == []
    assert M.outside.is_valid and M.whole.is_valid and len(M.whole.solids()) == 1


def test_a_collar_that_spoils_the_cuts_goes_on_in_one_union():
    """A collar added to this blended body left one that no port could be cut into, and the finished engine lacked parts. Apart: the kernel crashes on two of its roundings."""
    made, notes = solid.apart("view", params.build_params("configs/example_2kN_30bar_n2o_ethanol.yaml"))
    assert made and not any("could not be joined" in n for n in notes)


@pytest.mark.parametrize("valid", [True, False, None])      # None: the kernel raises
def test_one_union_is_taken_only_where_it_cuts_better(monkeypatch, valid):
    from types import SimpleNamespace as N

    def join(part, tools, notes):
        notes.append("new")
        if valid is None:
            raise RuntimeError("kernel")
        return "one"

    def cut(s, tools):
        M.outside = N(is_valid=valid)
        return 0.9

    monkeypatch.setattr(solid, "join_all", join)
    old = N(is_valid=False)
    M = N(E=N(notes=["said", "old"]), outside=old, _cut=cut)
    got = solid.Model._one_union(M, "s", 1.05, [], ("body", []), [], ["said"])
    if valid:
        assert got == ("one", 0.9) and M.outside.is_valid and M.E.notes == ["said", "new"]
    else:
        assert got == ("s", 1.05) and M.outside is old and M.E.notes == ["said", "old"]
