# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plain tube-to-male-thread connector and maker CAD fittings."""

import math
import os
import threading
from pathlib import Path

import numpy as np

SIZES = ("1/4", "3/8", "1/2", "3/4")
THREADS = ("NPT", "BSPP")

NPT_MAJOR = {"1/4": 13.716, "3/8": 17.145, "1/2": 21.336, "3/4": 26.670}
BSPP_MAJOR = {"1/4": 13.157, "3/8": 16.662, "1/2": 20.955, "3/4": 26.441}
TPI = {"NPT": (18, 18, 14, 14), "BSPP": (19, 19, 14, 14)}
TUBE_NUT_AF_IN = {"1/4": 9/16, "3/8": 11/16, "1/2": 7/8, "3/4": 1.125}
BODY_AF_IN = {"1/4": 9/16, "3/8": 11/16, "1/2": 7/8, "3/4": 1.0625}
SIZE_INCH = {"1/4": 0.25, "3/8": 0.375, "1/2": 0.5, "3/4": 0.75}

GMSH_LOCK = threading.Lock()


def _make_cyl(u0, u1, r, segs=48):
    verts, norms = [], []
    da = 2.0 * math.pi / segs
    for i in range(segs):
        a0, a1 = i * da, (i + 1) * da
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0, p1 = [u0, r * c0, r * s0], [u1, r * c0, r * s0]
        p2, p3 = [u1, r * c1, r * s1], [u0, r * c1, r * s1]
        n0, n1 = [0.0, c0, s0], [0.0, c1, s1]
        verts.extend([p0, p1, p2, p0, p2, p3])
        norms.extend([n0, n0, n1, n0, n1, n1])
    return verts, norms


def _make_hex(u0, u1, af):
    R = af / math.sqrt(3)
    verts, norms = [], []
    for i in range(6):
        a = i * math.pi / 3.0
        nx, ny = math.cos(a), math.sin(a)
        a0, a1 = a - math.pi / 6.0, a + math.pi / 6.0
        p0, p1 = [u0, R * math.cos(a0), R * math.sin(a0)], [u1, R * math.cos(a0), R * math.sin(a0)]
        p2, p3 = [u1, R * math.cos(a1), R * math.sin(a1)], [u0, R * math.cos(a1), R * math.sin(a1)]
        n = [0.0, nx, ny]
        verts.extend([p0, p1, p2, p0, p2, p3])
        norms.extend([n] * 6)
        for u, d in ((u0, -1.0), (u1, 1.0)):
            tri = [[u, 0.0, 0.0], [u, R * math.cos(a0), R * math.sin(a0)], [u, R * math.cos(a1), R * math.sin(a1)]]
            verts.extend(tri if d > 0 else tri[::-1])
            norms.extend([[d, 0.0, 0.0]] * 3)
    return verts, norms


def _make_disc(u, r0, r1, direction=1.0, segs=48):
    verts, norms = [], []
    da = 2.0 * math.pi / segs
    n = [direction, 0.0, 0.0]
    for i in range(segs):
        a0, a1 = i * da, (i + 1) * da
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        p0, p1 = [u, r0 * c0, r0 * s0], [u, r1 * c0, r1 * s0]
        p2, p3 = [u, r1 * c1, r1 * s1], [u, r0 * c1, r0 * s1]
        verts.extend([p0, p1, p2, p0, p2, p3] if direction > 0 else [p0, p2, p1, p0, p3, p2])
        norms.extend([n] * 6)
    return verts, norms


def plain(size, thread):
    if size not in SIZES or thread not in THREADS:
        raise ValueError(f"Unknown size {size} or thread {thread}")
    idx = SIZES.index(size)
    major_r = (NPT_MAJOR if thread == "NPT" else BSPP_MAJOR)[size] / 2.0
    pitch = 25.4 / TPI[thread][idx]
    tube_od = SIZE_INCH[size] * 25.4
    nut_af = TUBE_NUT_AF_IN[size] * 25.4
    body_af = BODY_AF_IN[size] * 25.4

    v, n = [], []

    def append(v_part, n_part):
        v.extend(v_part)
        n.extend(n_part)

    append(*_make_cyl(-8.0, 0.0, 0.6 * body_af))
    append(*_make_disc(-8.0, 0.0, 0.6 * body_af, -1.0))
    append(*_make_disc(0.0, major_r, 0.6 * body_af, 1.0))

    for i in range(6):
        u0, u1 = i * (3.0 * pitch / 6), (i + 1) * (3.0 * pitch / 6)
        r = major_r if i % 2 == 0 else major_r - 0.6 * pitch
        append(*_make_cyl(u0, u1, r))
        append(*_make_disc(u1, major_r - 0.6 * pitch, major_r, 1.0 if i % 2 == 0 else -1.0))

    u_curr = 3.0 * pitch
    if thread == "BSPP":
        append(*_make_cyl(u_curr, u_curr + 2.0, 0.6 * body_af))
        append(*_make_disc(u_curr, major_r - 0.6 * pitch, 0.6 * body_af, -1.0))
        u_curr += 2.0
        append(*_make_disc(u_curr, 0.0, 0.6 * body_af, 1.0))

    append(*_make_hex(u_curr, u_curr + 0.55 * body_af, body_af))
    u_curr += 0.55 * body_af
    append(*_make_cyl(u_curr, u_curr + 4.0, 0.42 * body_af))
    u_curr += 4.0
    append(*_make_hex(u_curr, u_curr + 0.8 * nut_af, nut_af))
    u_curr += 0.8 * nut_af
    append(*_make_cyl(u_curr, u_curr + 8.0, tube_od / 2.0))
    append(*_make_disc(u_curr + 8.0, 0.0, tube_od / 2.0, 1.0))

    pos = np.array(v, dtype=np.float32)
    norm = np.array(n, dtype=np.float32)
    return pos, norm


def folder() -> Path:
    d = os.environ.get("BSEP_FITTINGS_DIR")
    return Path(d) if d else Path.home() / ".bsep-sim" / "fittings"


def files() -> list[str]:
    p = folder()
    if not p.is_dir():
        return []
    exts = {".stl", ".stp", ".step"}
    return sorted([f.name for f in p.iterdir() if f.is_file() and f.suffix.lower() in exts])


def maker(name, size, thread):
    if size not in SIZES or thread not in THREADS:
        raise ValueError(f"Unknown size {size} or thread {thread}")
    if name not in files():
        raise ValueError(f"File {name} not found in fittings folder")
    path = folder() / name
    suf = path.suffix.lower()

    if suf == ".stl":
        import trimesh
        m = trimesh.load(path, force="mesh")
        tris = m.vertices[m.faces].astype(np.float32)
    else:
        import gmsh
        with GMSH_LOCK:
            gmsh.initialize(interruptible=False)
            try:
                gmsh.option.setNumber("General.Terminal", 0)
                gmsh.merge(str(path))
                gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 24)
                gmsh.option.setNumber("Mesh.MeshSizeMax", 3)
                gmsh.model.mesh.generate(2)
                node_tags, coords, _ = gmsh.model.mesh.getNodes()
                nodes = {tag: coords[i * 3 : (i + 1) * 3] for i, tag in enumerate(node_tags)}
                elem_types, _, elem_node_tags = gmsh.model.mesh.getElements(2)
                tris_list = []
                for etype, ntags in zip(elem_types, elem_node_tags):
                    if etype == 2:
                        for i in range(0, len(ntags), 3):
                            tris_list.append([nodes[ntags[i]], nodes[ntags[i + 1]], nodes[ntags[i + 2]]])
                tris = np.array(tris_list, dtype=np.float32)
            finally:
                gmsh.finalize()

    extents = tris.reshape(-1, 3).max(axis=0) - tris.reshape(-1, 3).min(axis=0)
    k = int(np.argmax(extents))
    tris = tris[:, :, [k, (k + 1) % 3, (k + 2) % 3]]

    all_v = tris.reshape(-1, 3)
    tris[:, :, 1] -= (all_v[:, 1].min() + all_v[:, 1].max()) / 2.0
    tris[:, :, 2] -= (all_v[:, 2].min() + all_v[:, 2].max()) / 2.0

    u_vals = tris[:, :, 0]
    u_min, u_max = u_vals.min(), u_vals.max()
    L = u_max - u_min
    r_vals = np.hypot(tris[:, :, 1], tris[:, :, 2])
    mask_low = u_vals <= (u_min + 0.25 * L)
    mask_high = u_vals >= (u_max - 0.25 * L)
    r_low = r_vals[mask_low].max() if np.any(mask_low) else 0.0
    r_high = r_vals[mask_high].max() if np.any(mask_high) else 0.0

    if r_high < r_low:
        tris[:, :, 0] = -tris[:, :, 0]
        tris[:, :, 1] = -tris[:, :, 1]

    u_vals = tris[:, :, 0]
    u_min, u_max = u_vals.min(), u_vals.max()
    L = u_max - u_min
    r_vals = np.hypot(tris[:, :, 1], tris[:, :, 2])
    major_r = (NPT_MAJOR if thread == "NPT" else BSPP_MAJOR)[size] / 2.0
    mask_seat = r_vals > 1.1 * major_r
    u_seat = u_vals[mask_seat].min() if np.any(mask_seat) else u_min + 0.3 * L
    tris[:, :, 0] -= u_seat

    pos = tris.reshape(-1, 3)
    v0, v1, v2 = tris[:, 0, :], tris[:, 1, :], tris[:, 2, :]
    n = np.cross(v1 - v0, v2 - v0)
    n_len = np.linalg.norm(n, axis=1, keepdims=True)
    n_len[n_len == 0] = 1.0
    normals = np.repeat(n / n_len, 3, axis=0).astype(np.float32)

    return pos, normals


def mesh(size, thread, file=None, flip=False):
    if file is None:
        pos, norm = plain(size, thread)
        src = "plain"
    else:
        pos, norm = maker(file, size, thread)
        src = "maker"

    if flip:
        pos = pos.copy()
        norm = norm.copy()
        u_mid = (pos[:, 0].min() + pos[:, 0].max()) / 2.0
        pos[:, 0] = 2.0 * u_mid - pos[:, 0]
        pos[:, 1] = -pos[:, 1]
        norm[:, 0] = -norm[:, 0]
        norm[:, 1] = -norm[:, 1]

    r = float(np.hypot(pos[:, 1], pos[:, 2]).max())
    return {
        "source": src,
        "positions": np.round(pos.ravel(), 3).tolist(),
        "normals": np.round(norm.ravel(), 3).tolist(),
        "radius_mm": r,
        "u_min_mm": float(pos[:, 0].min()),
        "u_max_mm": float(pos[:, 0].max()),
    }
