import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from bsep_sim.cad import body, engraving, hero, params
from bsep_sim.engine.config import Engraving, EngineConfig
from bsep_sim.engine.io import load as load_config

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "configs" / "demo_3kN_40bar.yaml"
RING = '<svg><circle cx="50" cy="50" r="40" fill="none" stroke="black" stroke-width="8"/><path d="M50 22 L76 70 H24 Z"/></svg>'


@pytest.fixture(scope="module")
def cfg():
    return load_config(DEMO)


@pytest.fixture(scope="module")
def P(cfg):
    return params.build_params(cfg)


def spec(*marks, **kw):
    return Engraving(marks=list(marks), **kw).model_dump()


def closed(V, F):
    """Every edge is shared by two faces that run it in opposite directions."""
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    _, n = np.unique(np.sort(E, axis=1), axis=0, return_counts=True)
    return (n == 2).all() and len(np.unique(E, axis=0)) == len(E)


def volume(V, F):
    return np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6


@pytest.mark.parametrize("mark", [dict(text="Ag8 %", size=0.012), dict(svg=RING, size=0.03, mode="cut", copies=3),
                                  dict(text="No. 7", place="flange", size=0.006, mode="cut"), dict(text="X", place="nozzle", tilt=35)])
def test_marks_are_closed_solids(P, mark):
    [m] = engraving.build(P, spec(mark), h=0.2)
    assert "error" not in m
    assert closed(m["V"], m["F"]) and volume(m["V"], m["F"]) > 0


def test_a_mark_keeps_its_size_and_depth_on_the_curve(P):
    [m] = engraving.build(P, spec(dict(text="H", size=0.02, depth=0.001, angle=0)), h=0.2)
    V = m["V"]
    radius = np.hypot(V[:, 0], V[:, 1])
    R = P["wall"]["ro"][0]
    assert radius.max() == pytest.approx(R + 1.0, abs=0.01) and radius.min() == pytest.approx(R - engraving.OVERLAP, abs=0.01)
    top = V[radius > R + 0.99, 2]
    assert np.ptp(top) == pytest.approx(20.0, abs=0.05)
    slope = (np.ptp(V[:, 2]) - 20.0) / (1.0 + engraving.OVERLAP)
    assert 1.0 < slope < 1.3 and V[:, 2].min() < top.min() - 1.0      # the strokes stand on a slope on the injector side, so that they print


@pytest.mark.parametrize("mode", ("raised", "cut"))
def test_no_stroke_overhangs(P, mode):
    """The undersides of a mark, or the roofs of a cut one, are at least 45 degrees from the build plate (GitHub #350)."""
    from bsep_sim.cad.checks import overhang
    for place, size in (("chamber", 0.012), ("nozzle", 0.006)):
        for m in engraving.build(P, spec(dict(text="BSEP 3", size=size, depth=0.0006, place=place, mode=mode, angle=0, tilt=-90.0 if place == "chamber" else 0.0))):
            T = m["V"][m["F"]] if mode == "raised" else m["V"][m["F"][:, ::-1]]      # a cut is a hole: its faces look the other way
            r = np.hypot(T[..., 0], T[..., 1]).mean(1)
            on = np.interp(T[..., 2].mean(1) - P["frame"]["zc0"], P["wall"]["z"], P["wall"]["ro"])
            seen = (r > on + 0.02) if mode == "raised" else (r < on - 0.02)
            assert overhang(T[seen].astype("float32"), 45.0, bed_tol=-1e9)["significant_mm2"] < 0.1


def test_text_reads_from_outside_with_the_injector_up(P):
    # an L: its foot is further from the injector face than its top, and runs to the reader's right (towards smaller angles)
    [m] = engraving.build(P, spec(dict(text="L", size=0.02, angle=0)), h=0.2)
    u, th = m["V"][:, 2], np.arctan2(m["V"][:, 1], m["V"][:, 0])
    foot, top = u > u.max() - 1, u < u.min() + 5
    assert th[foot].min() < th[top].min() - 0.05 and th[foot].max() == pytest.approx(th[top].max(), abs=0.01)


def test_off_and_empty_draw_nothing(cfg, P):
    assert engraving.build(P, spec(dict(text="A", on=False))) == []
    off = EngineConfig.model_validate(dict(cfg.model_dump(), engraving=spec(dict(text="A", on=False))))
    assert "engraving" not in params.build_params(off)


def test_config_round_trip_and_refusals(cfg):
    one = EngineConfig.model_validate(dict(cfg.model_dump(), engraving=spec(dict(svg=RING))))
    assert EngineConfig.model_validate(one.model_dump()).engraving == one.engraving
    for bad in (dict(), dict(text=""), dict(text="A", size=1.0), dict(text="A", copies=-1)):
        with pytest.raises(ValueError):
            Engraving(marks=[bad])


@pytest.mark.parametrize("svg", ["<svg/>", "not xml", '<!DOCTYPE svg [<!ENTITY a "aaaa">]><svg>&a;</svg>', '<svg><path d="M0 0 B 3 4"/></svg>',
                                 '<svg><path d="M0 0 H9"/></svg>', '<svg><path d="M0 0 L1e99 1e99 L0 5 Z"/></svg>'])
def test_an_unusable_svg_says_so(P, svg):
    [m] = engraving.build(P, spec(dict(svg=svg)))
    assert m["error"] and "V" not in m


def test_svg_paths_arcs_and_transforms():
    svg = '<svg><g transform="translate(10 0) scale(2)"><path d="M0 0a5 5 0 0110 0q-5 9-10 0z"/><rect width="3" height="4"/></g></svg>'
    fills, _ = engraving.svg_shapes(svg)
    pts = np.vstack(fills)
    assert pts[:, 0].min() == pytest.approx(10) and pts[:, 0].max() == pytest.approx(30)
    assert pts[:, 1].max() == pytest.approx(10, abs=0.05)      # the arc rises 5, doubled, y flipped


def test_print_limits_and_the_wall_left_under_a_cut(P):
    def said(**mark):
        return " ".join(engraving.build(P, spec(dict(text="BSEP", **mark)), h=0.2)[0]["warnings"])

    assert said(size=0.012, mode="cut", depth=0.0005) == ""
    deep = said(size=0.012, mode="cut", depth=0.0009)      # 1.5 mm closeout, 0.8 mm minimum wall
    assert "0.60 mm over the cooling channels" in deep
    assert "over the cooling" not in said(size=0.012, mode="raised", depth=0.0009)
    assert "depth limit" in said(size=0.012, depth=0.0015)
    assert "strokes are thinner" in said(size=0.002)
    assert "runs off it" in said(size=0.012, place="flange")
    assert "overlaps itself" in said(size=0.012, copies=20)


def test_cad_files_join_the_body_features(cfg, tmp_path):
    both = EngineConfig.model_validate(dict(cfg.model_dump(), mount={}, engraving=spec(
        dict(text="UP"), dict(text="LOW", place="nozzle", mode="cut"), dict(text="RIM", place="flange", size=0.006, mode="cut"))))
    P = params.build_params(both)
    size = lambda f: 0 if f is None else f.stat().st_size
    got = {}
    for kind in ("assembly", "flange", "jacket_chamber", "jacket_nozzle", "plate"):
        d = tmp_path / kind
        d.mkdir()
        got[kind] = [size(f) for f in body.cad_files(P, kind, d, 0.3)]
    add, cut = got["assembly"]
    assert add > 0 and cut > 0
    assert got["flange"][0] == 0 and 0 < got["flange"][1] < cut
    assert got["jacket_chamber"][0] == add and got["jacket_chamber"][1] > 0      # the lugs, the chamber text and the cone above the throat
    assert got["jacket_nozzle"] == [0, 0]
    assert got["plate"] == [0, 0]
    assert [r[1] for r in engraving.check_rows(P)][:2] == [True, True]


def test_the_marks_of_the_showcase_are_inside_the_print_limits():
    """The six on the CAD parts pass. The four that only the full render draws are NOT CHECKED, no pass and no fail."""
    rows = engraving.check_rows(params.build_params(ROOT / "configs/showcase_4kN.yaml"))
    assert [ok for _, ok, _ in rows] == [True] * 6 + [None] * 4, rows
    assert all("full render only" in why for _, ok, why in rows if ok is None)


def test_the_render_gets_the_lettering_unmirrored(cfg):
    marked = EngineConfig.model_validate(dict(cfg.model_dump(), engraving=spec(dict(text="L", size=0.02), dict(text="R", place="flange", size=0.006))))
    P = params.build_params(marked)
    made, left = hero.marks(P)
    assert left == ["'R' on the flange edge"]
    assert list(made) == ["mark0-raised"]
    V, F = made["mark0-raised"]["V"], made["mark0-raised"]["F"]
    assert volume(V, F) > 0      # a turn, not a mirror
    assert V[:, 2].max() < 0 and V[:, 1].mean() < 0      # injector up, facing the camera


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_page_edits():
    js = ROOT / "bsep_sim" / "web" / "cae" / "js" / "engraving.js"
    code = """
    const E = require(%r), out = [];
    let b = E.edit(null, 'add', { text: '<A>' });
    out.push(b.marks.length, b.marks[0].angle);
    b = E.edit(b, '0.size', '500'); out.push(b.marks[0].size);
    b = E.edit(b, '0.depth', ''); out.push(b.marks[0].depth);
    b = E.edit(b, '0.station', '25'); out.push(b.marks[0].station);
    b = E.edit(b, '0.text', '  '); out.push(b.marks[0].text);
    for (let i = 0; i < 25; i++) b = E.edit(b, 'add', { text: 'x' });
    out.push(b.marks.length, E.html(b, null, [{ index: 0, warnings: ['<w>'] }]).includes('&lt;A&gt;'), E.html(b).includes('<A>'));
    while (b) b = E.edit(b, '0.remove');
    out.push(b);
    let a = E.edit(null, 'art', 'band'); out.push(a.marks[0]);
    a = E.edit(a, '0.copies', '90'); out.push(a.marks[0].copies);
    a = E.edit(a, '0.art', 'bridge'); out.push(a.marks[0].art, a.marks[0].size);
    a = E.edit(E.edit(null, 'add', { svg: '<svg/>' }), '0.art', 'plate'); out.push([a.marks[0].art, a.marks[0].svg, a.marks[0].text]);
    const h = E.html(a, null, [{ index: 0, warnings: ['Drawn in the full render only.'] }]);
    out.push(h.includes('data-eng="0.art"'), h.includes('data-eng="0.text"'), h.includes('Mount lug (full render only)'), h.includes('Warning: Drawn in the full render only.'));
    console.log(JSON.stringify(out));
    """ % str(js)
    got = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert got[:10] == [1, 90, 0.08, 0.0005, 0.25, "<A>", 20, True, False, None]
    band, copies, art, size, swapped, *shown = got[10:]
    assert (band["art"], band["size"], band["copies"], band["place"], band["text"], band["svg"]) == ("band", 0.0075, 0, "flange", None, None)
    assert (copies, art, size, swapped, shown) == (48, "bridge", 0.0075, ["plate", None, None], [True, False, True, True])
    assert Engraving.model_validate({"marks": [band]}).marks[0].art == "band"
    assert Engraving.model_validate({"marks": []}).marks == []


def test_a_mark_under_a_mount_lug_is_reported(P):
    from bsep_sim.cad import mounts
    from bsep_sim.engine.config import Mount
    held = dict(P, mount=Mount(angle=45.0).model_dump())
    at = mounts.layout(held, held["mount"])["uc"] / P["wall"]["L"]
    warned = lambda angle: any("lug" in w for w in engraving.build(held, spec(dict(text="I", angle=angle, station=at)))[0]["warnings"])
    assert warned(45.0) and not warned(135.0)


def test_repeats_fit_the_way_round(cfg):
    P = params.build_params(cfg)
    way = 2 * np.pi * P["flange"]["R"]
    band = dict(art="band", place="flange", size=0.0075)
    row = lambda **m: engraving.build(P, spec(m), h=0.25)[0]
    fit = round(way / (60 / 31.6 * 7.5))
    for asked, drawn in ((0, fit), (48, fit), (4, 4)):
        got = row(**band, copies=asked)
        assert got["copies"] == drawn and not any("overlaps itself" in w for w in got["warnings"])
        assert any(f"{asked} would overlap" in w for w in got["warnings"]) == (asked > drawn)
        V = np.split(got["V"], drawn)[0]
        wide = np.ptp(np.unwrap(np.arctan2(V[:, 1], V[:, 0]))) * P["flange"]["R"]
        assert wide == pytest.approx(way / drawn if asked != 4 else 60 / 31.6 * 7.5, abs=0.5)      # the repeats meet
    logo = row(text="UP", size=0.012, copies=0)
    assert logo["copies"] > 1 and not any("overlaps itself" in w for w in logo["warnings"])
    more = row(text="UP", size=0.012, copies=logo["copies"] + 3)
    assert more["copies"] == logo["copies"] + 3 and any("overlaps itself" in w for w in more["warnings"])      # only a band is cut to fit


def test_a_hairline_logo_is_refused_in_words(P):
    pytest.importorskip("manifold3d")
    hair = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M0 0L10 10" fill="none" stroke="black" stroke-width="0.001"/></svg>'
    row = engraving.build(P, spec(dict(svg=hair, size=0.03)))[0]
    assert "too fine" in row["error"]


@pytest.mark.parametrize("mark", [dict(text="AV"), dict(svg=RING), dict(text="AV", tilt=33.0)])
def test_as_many_as_fit_is_the_same_on_every_grid(mark):
    """The page draws on a 0.2 mm grid and the CAD parts on a 0.12 mm one: the count comes from the outline, so they agree to the last copy."""
    mark = spec(dict(mark, size=0.01, copies=0))["marks"][0]
    drawn = engraving.shapes(mark)
    wide, gap = engraving.width(*drawn), 0.5
    for h in (0.2, 0.12):
        x, _, d = engraving.field(*drawn, h)
        count = lambda way: engraving.repeats(mark, x, d, way, wide, gap)[0]
        assert (count(7 * (wide + gap) + 0.01), count(7 * (wide + gap) - 0.01)) == (7, 6)
        assert count(0.3 * wide) == 1 and count(500 * (wide + gap)) == 48      # never none, never more than 48
