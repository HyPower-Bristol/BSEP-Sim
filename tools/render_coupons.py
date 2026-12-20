# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Review pictures of the test-print coupons in cad/print_coupons/: the half ring seen from its cut face, the section at the
bed, and a vertical section through the axis, from the 1:1 STLs. Writes cad/print_coupons/<stem>.png.
Usage: python tools/render_coupons.py [stem ...]   (default: every coupon with a 1:1 full ring)"""
import sys
from pathlib import Path

import manifold3d as mf
import matplotlib
import numpy as np
import trimesh

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "cad/print_coupons"
TITLES = {
    "e5_chamber_section": "Contraction 5: chamber section (barrel at the injector end), 18 channels, 45° gable roofs",
    "e5_throat_section": "Contraction 5: throat section, x = -20 to +20 mm, 9 channels, roofs follow the wall slope",
    "e5_split_section": "Contraction 5: channel split, x = -34 to -14 mm, 18 channels below the split, 9 above",
    "cfd_cht_window": "The CFD's exact channel, x = -20 to +18.75 mm, 9 channels, fixed 38.7° gable",
    "roof_ladder": "Roof ladder: plain, 35°, 45°, 55° roofs, 4 channels each (1 to 4 notches)",
    "e5c7_chamber_section": "Contraction 7 (280 mm basis): chamber section, 16 channels, 45° gable roofs",
    "e5c7_throat_section": "Contraction 7 (280 mm basis): throat section, x = -20 to +20 mm, 8 channels, 1.0 r_t throat curve",
    "e5c7_split_section": "Contraction 7 (280 mm basis): channel split, x = -35 to -15 mm, 16 channels below, 8 above",
}


def coarse(mesh, tol):
    """A lighter copy for the 3-D view only (matplotlib draws every face)."""
    m = mf.Manifold(mf.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32), tri_verts=np.asarray(mesh.faces, np.uint32)))
    g = m.simplify(tol).to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)


def section_polys(mesh, origin, normal, to2d):
    sec = mesh.section(plane_origin=origin, plane_normal=normal)
    if sec is None:
        return []
    return [np.asarray([to2d(p) for p in e.discrete(sec.vertices)]) for e in sec.entities]


def render(stem):
    full = trimesh.load(OUT / f"{stem}_full_1to1.stl")
    half = trimesh.load(OUT / f"{stem}_half_1to1.stl")
    fig = plt.figure(figsize=(21, 7.5))
    ax = fig.add_subplot(1, 3, 1, projection="3d")
    c = coarse(half, 0.01)
    tri = c.vertices[c.faces]
    nrm = c.face_normals
    light = np.array([-0.35, -0.8, 0.5]) / np.linalg.norm([-0.35, -0.8, 0.5])
    shade = 0.35 + 0.6 * np.clip(nrm @ light, 0, 1)
    cut = np.all(np.abs(tri[:, :, 1]) < 1e-4, axis=1)
    col = np.column_stack([0.62 * shade, 0.67 * shade, 0.74 * shade, np.ones(len(shade))])
    col[cut, :3] *= 0.62
    ax.add_collection3d(Poly3DCollection(tri, facecolors=col, edgecolors="none"))
    lo, hi = c.bounds
    span = (hi - lo).max() / 2
    mid = (hi + lo) / 2
    ax.set_xlim(mid[0] - span, mid[0] + span); ax.set_ylim(mid[1] - span, mid[1] + span); ax.set_zlim(mid[2] - span, mid[2] + span)
    ax.view_init(elev=18, azim=-90)
    ax.set_axis_off()
    ax.set_title("Half ring, cut face toward you, bed face down", fontsize=9)

    a1 = fig.add_subplot(1, 3, 2)
    loops = section_polys(full, [0, 0, 0.05], [0, 0, 1], lambda p: p[:2])
    polys = sorted((Polygon(lp).buffer(0) for lp in loops if len(lp) > 3), key=lambda p: -p.area)   # buffer(0): slice loops can self-touch
    shell = polys[0]
    for p in polys[1:]:
        if shell.contains(p.representative_point()):
            shell = shell.difference(p)
    geoms = getattr(shell, "geoms", [shell])
    for g in geoms:
        a1.fill(*g.exterior.xy, color="#9aa4b1", lw=0)
        for h in g.interiors:
            a1.fill(*h.xy, color="white", lw=0)
    for lp in loops:
        a1.plot(lp[:, 0], lp[:, 1], color="#2b2f36", lw=0.6)
    a1.set_aspect("equal"); a1.grid(alpha=0.2); a1.set_title("Section at the bed", fontsize=9)

    a2 = fig.add_subplot(1, 3, 3)
    sec = full.section(plane_origin=[0, 0, 0], plane_normal=[0, 1, 0])
    for e in sec.entities:
        p = e.discrete(sec.vertices)
        a2.plot(p[:, 0], p[:, 2], color="#2b2f36", lw=0.8)
    a2.set_aspect("equal"); a2.grid(alpha=0.2)
    a2.set_xlabel("mm"); a2.set_ylabel("height above bed, mm"); a2.set_title("Vertical section through the axis", fontsize=9)
    fig.suptitle(TITLES.get(stem, stem) + "  (1:1, mm, left-handed helix)", fontsize=11)
    fig.tight_layout()
    f = OUT / f"{stem}.png"
    fig.savefig(f, dpi=110)
    plt.close(fig)
    return f


if __name__ == "__main__":
    stems = sys.argv[1:] or sorted(p.name[: -len("_full_1to1.stl")] for p in OUT.glob("*_full_1to1.stl") if not p.name.startswith("opt_"))
    for s in stems:
        print(render(s))
