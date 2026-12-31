# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tube fittings at the coolant ports (config `fittings`): the tapped port each size needs, a plain shape or a maker's model, and their place and checks on the printed parts."""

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


# Hole for the tap, mm. NPT: the usual drills for tapping without a reamer (7/16, 37/64, 23/32 and 59/64 inch). BSPP: the usual ISO 228 tapping drills.
TAP_DRILL = {"NPT": (11.11, 14.68, 18.26, 23.42), "BSPP": (11.8, 15.25, 19.0, 24.5)}
HAND_TIGHT_IN = (0.228, 0.240, 0.320, 0.339)      # NPT hand-tight engagement L1, ASME B1.20.1
BOSS_WALL = 1.0225      # mm of boss round the thread, and
DEPTH_PITCHES = 16.0 / 1.814      # drill depth in thread pitches: both as the G 1/2 port these parts had before a fitting could be chosen (ASSUMPTION for the others)
TUBE_WALL = 1.6         # mm (ASSUMPTION), for the bore of a fitting
PLAIN = "1/2"           # size of a port with no fitting chosen, unless the engine is small:
PLAIN_SPEED = 12.0      # m/s (ASSUMPTION), then it is the smallest G size whose bore keeps the coolant below this
FACETS = 72


def major(size, thread):
    return (NPT_MAJOR if thread == "NPT" else BSPP_MAJOR)[size]


def label(size, thread):
    return f"G {size}" if thread == "BSPP" else f"{size} NPT"


def bore(size):
    """Bore of a plain fitting, mm: the inside of its tube."""
    return 25.4 * SIZE_INCH[size] - 2.0 * TUBE_WALL


def plain_size(flow):
    """Size of a port with no fitting chosen, never above PLAIN. flow: coolant volume flow, m3/s."""
    return next((s for s in SIZES[:SIZES.index(PLAIN)] if flow / (math.pi / 4 * (1e-3 * bore(s)) ** 2) <= PLAIN_SPEED), PLAIN)


def port(size, thread):
    """Sizes of the tapped port that takes a fitting, mm: hole for the tap, its depth, boss radius, thread pitch and major diameter."""
    if size not in SIZES or thread not in THREADS:
        raise ValueError(f"Unknown size {size} or thread {thread}")
    i = SIZES.index(size)
    pitch = 25.4 / TPI[thread][i]
    return dict(tap_d=TAP_DRILL[thread][i], depth=round(DEPTH_PITCHES * pitch, 2), boss_R=round(major(size, thread) / 2 + BOSS_WALL, 3), pitch=round(pitch, 4), major=major(size, thread))


def solid(size, thread):
    """(V, F) of the plain fitting as one closed body, mm: u along its axis with 0 at the face of the boss, then the two cross axes. The thread inside the boss is drawn at
    the size of the tapping drill, so that it does not overlap the printed part. The length outside is our own proportion (ASSUMPTION), as is a male NPT thread standing out
    by one and a half pitches when it is tight."""
    q, i = port(size, thread), SIZES.index(size)
    pitch, r_tap, r_major, r_bore = q["pitch"], q["tap_d"] / 2, q["major"] / 2, bore(size) / 2
    body, nut, tube = 25.4 * BODY_AF_IN[size], 25.4 * TUBE_NUT_AF_IN[size], 12.7 * SIZE_INCH[size]
    a = 2.0 * math.pi * np.arange(FACETS) / FACETS
    to_flat = np.cos((a + math.pi / 6) % (math.pi / 3) - math.pi / 6)      # corners at 30 degrees and every 60 on, which are points of the grid
    rings = []

    def bar(u0, u1, r, ch=0.0):      # a round bar with broken edges
        rings.extend([(u0, r - ch), (u0 + ch, r), (u1 - ch, r), (u1, r - ch)] if ch else [(u0, r), (u1, r)])

    def hexagon(u0, u1, af):      # the corners are turned off at both ends, as a real nut's are
        flat, c = af / 2 / to_flat, 0.04 * af
        rings.extend([(u0, np.minimum(flat, 0.49 * af)), (u0 + c, flat), (u1 - c, flat), (u1, np.minimum(flat, 0.49 * af))])
    engaged = 25.4 * HAND_TIGHT_IN[i] + 2.0 * pitch if thread == "NPT" else q["depth"] - 1.5 * pitch      # hand tight and two turns of the spanner
    bar(-engaged, 0.0, r_tap - 0.02, 0.5)
    if thread == "NPT":
        root = r_major - 0.8 * pitch
        rings.extend([(0.0, root), (0.25 * pitch, r_major), (0.5 * pitch, r_major), (pitch, root), (1.25 * pitch, r_major), (1.5 * pitch, r_major)])
        u = 1.5 * pitch
    else:
        u = 2.0      # seal washer
        bar(0.0, u, 0.47 * body)
    for af, length, neck in ((body, 0.55 * body, (4.0, 0.42 * body)), (nut, 0.8 * nut, (8.0, tube))):
        hexagon(u, u + length, af)
        u += length
        bar(u, u + neck[0], neck[1])
        u += neck[0]
    rings.extend([(u, r_bore), (-engaged, r_bore)])      # back through the bore
    n = len(rings)
    r = np.array([np.broadcast_to(x, FACETS) for _, x in rings])
    V = np.stack([np.repeat([[z] for z, _ in rings], FACETS, 1), r * np.cos(a), r * np.sin(a)], -1).reshape(-1, 3)
    j, k = np.meshgrid(np.arange(n), np.arange(FACETS), indexing="ij")
    at = lambda dj, dk: (((j + dj) % n) * FACETS + (k + dk) % FACETS).ravel()
    return V, np.concatenate([np.c_[at(0, 0), at(1, 1), at(1, 0)], np.c_[at(0, 0), at(0, 1), at(1, 1)]])


def plain(size, thread):
    from bsep_sim.cad.body import corner_normals
    V, F = solid(size, thread)
    return V[F].reshape(-1, 3).astype(np.float32), corner_normals(V, F).reshape(-1, 3).astype(np.float32)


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
    major_r = major(size, thread) / 2.0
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


def frame(axis):
    """Rows: the port's axis and two directions across it, right-handed."""
    d = np.asarray(axis, float) / np.linalg.norm(axis)
    e = np.cross(d, [0.0, 0.0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0.0, 0.0])
    e /= np.linalg.norm(e)
    return np.stack([d, e, np.cross(d, e)])


def ports(P):
    """[(ring, port)] of the tapped ports that a fitting is chosen for, from the parameters of the CAD parts."""
    return [(k, P["parts"][k]["port"]) for k in ("exit_ring", "head_ring") if P["parts"][k]["port"].get("fitting")]


def placed(P):
    """[(coolant port, V, F)] of the chosen fittings, screwed into the ports of the printed parts (build frame, mm)."""
    out = []
    for _, q in ports(P):
        f = q["fitting"]
        if f["file"]:
            V = np.asarray(mesh(f["size"], f["thread"], f["file"], f["flip"])["positions"], float).reshape(-1, 3)
            F = np.arange(len(V)).reshape(-1, 3)
        else:
            V, F = solid(f["size"], f["thread"])
        out.append((f["port"], q["face"] + V @ frame(q["axis"]), F))
    return out


def _envelope(P, ring):
    """The outside of the engine as a solid, with its ribs, rib pattern and lugs, without the boss of `ring`."""
    import manifold3d as m3
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    w, zc0, f = P["wall"], P["frame"]["zc0"], P["flange"]
    turn = lambda pts: m3.Manifold.revolve(m3.CrossSection([np.asarray(orient(Polygon(pts)).exterior.coords)[:-1]]), 180)
    m = turn([(0.0, 0.0), *zip(w["ro"][::20], w["z"][::20]), (w["ro"][-1], w["L"]), (0.0, w["L"])])
    for k in ("head_ring", "exit_ring"):
        m += turn(P["parts"][k]["shell"])
    m = m.translate((0.0, 0.0, zc0)) + m3.Manifold.cylinder(zc0, f["R"], f["R"], 180)
    other = {"head_ring": "exit_ring", "exit_ring": "head_ring"}[ring]
    from bsep_sim.cad import body, isogrid, mounts, outlet
    for c in P["parts"][other].get("solids") or []:
        m += outlet.bar(c)
    iso, spec, mount = P.get("isogrid"), P.get("body"), P.get("mount")
    if iso:
        lo, hi = isogrid.extent(P, iso)
        z = np.linspace(lo, hi, 80)
        top = np.interp(z, w["z"], w["ro"]) + 1e3 * (iso["skin"] + iso["rib_h"])
        m += turn([(0.0, lo), *zip(top, z), (0.0, hi)]).translate((0.0, 0.0, zc0))
    for _, V, F, _ in (body.features(P, spec, 0.8)[0] if spec else []) + (mounts.printed(P, mount, 0.8)[0] if mount else []):
        m += m3.Manifold(m3.Mesh64(np.asarray(V, float), np.asarray(F, np.uint64)))
    return m


def rows(P):
    """Check rows of the chosen fittings and their ports."""
    from bsep_sim.cad import checks, outlet
    out, limit = [], P["limits"]["min_wall"]
    for ring, q in ports(P):
        f = q["fitting"]
        name, wall = f["port"], q["boss_R"] - q["major"] / 2
        out.append(checks.row(f"{name} boss wall round the thread mm", round(wall, 2), limit, bool(wall >= limit - 1e-9),
                              f"{label(f['size'], f['thread'])} tapped {q['tap_d']:g} mm, {q['depth']:g} mm deep. From the parameters. The stress of the pressure and of a tightened thread is NOT CHECKED"))
        a = np.asarray(q["face"], float)
        V = np.asarray(mesh(f["size"], f["thread"], f["file"], f["flip"])["u_max_mm"]) if f["file"] else solid(f["size"], f["thread"])[0][:, 0].max()
        swept = outlet.bar(dict(a=a + 0.5 * np.asarray(q["axis"]), b=a + float(V) * np.asarray(q["axis"]), r=q["sweep_r"]))
        gap = swept.min_gap(_envelope(P, ring), 50.0)
        out.append(checks.row(f"{name} spanner room to the engine mm", round(gap, 2), 0.0, bool(gap > 0),
                              f"a spanner turning any nut of the fitting sweeps {q['sweep_r']:.1f} mm round it. Ribs, isogrid and mounts are counted"))
        out.append(checks.row(f"speed in the {name} fitting m/s", f["speed"], None, True,
                              f"estimate, UNVALIDATED: the coolant at its density entering the jacket, in a {bore(f['size']):.1f} mm bore. One velocity head is {f['head_bar']:g} bar. The loss of the fitting is not part of the solved jacket drop"))
    return out
