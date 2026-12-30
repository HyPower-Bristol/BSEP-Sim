# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The way the fuel leaves the cooling jacket, as a shape for the 3-D view (mm, x along the engine axis, the injector towards -x).

manifold: a tapered ring on the outer wall at the injector end, with axial transfer passages through the flange into the injector.
The mesh is the inner fluid volume, closed, and is defined by r_in, x_head, side, side_end, blend and passages.
port: the line from an outlet fitting to behind the injector."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from bsep_sim.feed.manifold import Shape, port_offset

FLANGE_T = 8.0      # mm, as cad.params DEFAULTS flange_t
PASSAGES = 4
TAPER = 0.6
BLEND = 2.0         # mm
CORNER = 0.35       # corner radius of the ring section over its side
ROOF = 50.0          # deg from horizontal, the pointed roof of the printable section (as cad.params T_DEG)
TOPOLOGY = Path(__file__).resolve().parents[2] / "data/verification/collector_cfd/topology.npz"   # demo engine only


def sizes(area, n_channels, side=None, side_end=None, blend=None, passages=None, bore=None, angle=None, thick=FLANGE_T):
    """The sizes in use, mm (angle: deg). area: flow area of all channels at the injector end, mm2. Without `bore` a passage carries 1/passages of
    it at the channel speed. angle: half angle at which a passage opens towards the injector; d_exit is its diameter there."""
    if area <= 0 or n_channels < 1:
        raise ValueError("the jacket has no flow area")
    n = passages or PASSAGES
    d = bore or math.sqrt(4.0 * area / (math.pi * n))
    side = side or 1.25 * d
    side_end = min(side_end or TAPER * side, side)
    d = min(d, side)
    flare = min(BLEND if blend is None else blend, (side - d) / 2.0)
    a = angle or 0.0
    return dict(side=side, side_end=side_end, blend=flare, passages=n, d=d, angle=a, d_exit=d + 2.0 * thick * math.tan(math.radians(a)))


def ring_mesh(r_in, x0, side, corner, n_theta=180, n_sec=64):
    """Closed triangle mesh of a ring around the x axis with a rounded-square cross-section whose size varies around the ring."""
    thetas = np.linspace(0, 2 * np.pi, n_theta, endpoint=False)
    s = np.asarray(side(thetas), dtype=float)[:, None]
    rc = np.minimum(corner, s / 2.0)
    K = n_sec // 4
    phi0 = np.linspace(-np.pi / 2, 0, K)
    phi1 = np.linspace(0, np.pi / 2, K)
    phi2 = np.linspace(np.pi / 2, np.pi, K)
    phi3 = np.linspace(np.pi, 3 * np.pi / 2, K)
    x0_br = (x0 + s - rc) + rc * np.cos(phi0)
    r0_br = (r_in + rc) + rc * np.sin(phi0)
    x1_tr = (x0 + s - rc) + rc * np.cos(phi1)
    r1_tr = (r_in + s - rc) + rc * np.sin(phi1)
    x2_tl = (x0 + rc) + rc * np.cos(phi2)
    r2_tl = (r_in + s - rc) + rc * np.sin(phi2)
    x3_bl = (x0 + rc) + rc * np.cos(phi3)
    r3_bl = (r_in + rc) + rc * np.sin(phi3)
    x_2d = np.concatenate([x0_br, x1_tr, x2_tl, x3_bl], axis=1)
    r_2d = np.concatenate([r0_br, r1_tr, r2_tl, r3_bl], axis=1)
    th = thetas[:, None]
    X = x_2d
    Y = r_2d * np.cos(th)
    Z = r_2d * np.sin(th)
    V = np.stack([X, Y, Z], axis=-1).reshape(-1, 3)
    i_grid, j_grid = np.meshgrid(np.arange(n_theta), np.arange(n_sec), indexing="ij")
    i_next = (i_grid + 1) % n_theta
    j_next = (j_grid + 1) % n_sec
    v00 = i_grid * n_sec + j_grid
    v01 = i_grid * n_sec + j_next
    v11 = i_next * n_sec + j_next
    v10 = i_next * n_sec + j_grid
    t1 = np.stack([v00, v01, v11], axis=-1).reshape(-1, 3)
    t2 = np.stack([v00, v11, v10], axis=-1).reshape(-1, 3)
    F = np.empty((2 * n_theta * n_sec, 3), dtype=np.int64)
    F[0::2] = t1
    F[1::2] = t2
    return V, F


def section(s, wall=0.0):
    """(u, v) corners of the printable ring section, mm: u out from the jacket, v from the floor towards the nozzle. Flat floor, upright outer side and a
    roof that falls outward from the jacket at ROOF, so that nothing is bridged. Its area is s * s, as the square section of the same side. With `wall`
    the outline that far outside it. The corners on the jacket side reach a little into the closeout, so that no face is shared with it."""
    tn = math.tan(math.radians(ROOF))
    h = s * (1.0 - 0.5 * tn)                                  # outer side
    u0 = -0.15 if wall else -0.2
    top = lambda u: h + (s - u) * tn + wall / math.cos(math.radians(ROOF))
    u1 = s + wall
    return [(u0, -wall), (u1, -wall), (u1, top(u1)), (u0, top(u0))]


def gable_mesh(r_in, x0, side, wall=0.0, n_theta=360):
    """Closed triangle mesh of a ring around the x axis with section(side(theta)), its floor at x0."""
    th = np.linspace(0.0, 2.0 * math.pi, n_theta, endpoint=False)
    uv = np.array([section(s, wall) for s in np.asarray(side(th), float)])      # (n_theta, 4, 2)
    r, x = r_in + uv[:, :, 0], x0 + uv[:, :, 1]
    V = np.stack([x, r * np.cos(th)[:, None], r * np.sin(th)[:, None]], axis=-1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n_theta), np.arange(4), indexing="ij")
    a, b = i * 4 + j, i * 4 + (j + 1) % 4
    c, d = (i + 1) % n_theta * 4 + (j + 1) % 4, (i + 1) % n_theta * 4 + j
    F = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    t = V[F]
    if np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() < 0:
        F = F[:, ::-1]
    return V, F


def passage_mesh(d, length, flare, n_seg=48, n_flare=12, angle=0.0, x_cone=0.0):
    """Closed triangle mesh of a round passage along +x with a quarter-circle blend (fillet) flaring its entry. From x_cone on it opens at
    the half angle `angle` (deg)."""
    if d <= 0 or flare < 0 or length < flare or length <= 0:
        raise ValueError("Invalid parameters for passage_mesh geometry.")
    d = float(d)
    length = float(length)
    flare = float(flare)
    if flare == 0.0:
        x_profile = np.array([0.0, length], dtype=np.float64)
        r_profile = np.array([d / 2.0, d / 2.0], dtype=np.float64)
    else:
        u = np.linspace(0.0, np.pi / 2.0, n_flare + 1)
        x_flare = flare * (1.0 - np.cos(u))
        r_flare = d / 2.0 + flare * (1.0 - np.sin(u))
        x_flare[0] = 0.0
        r_flare[0] = d / 2.0 + flare
        x_flare[-1] = flare
        r_flare[-1] = d / 2.0
        if flare < length:
            x_profile = np.append(x_flare, length)
            r_profile = np.append(r_flare, d / 2.0)
        else:
            x_profile = x_flare
            r_profile = r_flare
    if angle:
        xs = np.union1d(x_profile, [min(x_cone, length)])
        r_profile = np.interp(xs, x_profile, r_profile) + math.tan(math.radians(angle)) * np.maximum(xs - x_cone, 0.0)
        x_profile = xs
    num_rings = len(x_profile)
    theta = np.linspace(0.0, 2.0 * np.pi, n_seg, endpoint=False)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)
    X = np.repeat(x_profile[:, np.newaxis], n_seg, axis=1)
    Y = r_profile[:, np.newaxis] * cos_t[np.newaxis, :]
    Z = r_profile[:, np.newaxis] * sin_t[np.newaxis, :]
    ring_verts = np.stack([X, Y, Z], axis=-1).reshape(-1, 3)
    v_entry_center = np.array([[0.0, 0.0, 0.0]], dtype=np.float64)
    v_exit_center = np.array([[length, 0.0, 0.0]], dtype=np.float64)
    V = np.vstack([ring_verts, v_entry_center, v_exit_center])
    idx_entry_center = num_rings * n_seg
    idx_exit_center = num_rings * n_seg + 1
    i_indices = np.arange(num_rings - 1)
    j_indices = np.arange(n_seg)
    I, J = np.meshgrid(i_indices, j_indices, indexing="ij")
    J_next = (J + 1) % n_seg
    v0 = I * n_seg + J
    v1 = I * n_seg + J_next
    v2 = (I + 1) * n_seg + J_next
    v3 = (I + 1) * n_seg + J
    tri1 = np.stack([v0, v1, v3], axis=-1).reshape(-1, 3)
    tri2 = np.stack([v1, v2, v3], axis=-1).reshape(-1, 3)
    j_cap = np.arange(n_seg)
    j_cap_next = (j_cap + 1) % n_seg
    entry_center_arr = np.full(n_seg, idx_entry_center, dtype=np.int64)
    tri_entry = np.stack([entry_center_arr, j_cap_next, j_cap], axis=-1)
    last_ring_start = (num_rings - 1) * n_seg
    j_exit_v0 = last_ring_start + j_cap
    j_exit_v1 = last_ring_start + j_cap_next
    exit_center_arr = np.full(n_seg, idx_exit_center, dtype=np.int64)
    tri_exit = np.stack([exit_center_arr, j_exit_v0, j_exit_v1], axis=-1)
    F = np.vstack([tri1, tri2, tri_entry, tri_exit])
    return V, F


def line_path(x0, r0, x1, r1, bend, n=8):
    """Centreline, in the (x, r) half plane, of a pipe that leaves radially outward, runs axially and comes back radially inward, with two 90 degree bends."""
    if bend <= 0:
        raise ValueError("bend must be positive")
    if abs(x1 - x0) < 2 * bend:
        raise ValueError("distance |x1 - x0| must be at least 2*bend")
    if r1 > r0:
        raise ValueError("r1 must be less than or equal to r0")
    s = 1 if x1 > x0 else -1
    c1_x = x0 + s * bend
    c1_r = r0
    angle1_start = np.arctan2(0, -s * bend)
    angle1_end = np.pi / 2
    theta1 = np.linspace(angle1_start, angle1_end, n + 1)
    bend1 = np.column_stack([
        c1_x + bend * np.cos(theta1),
        c1_r + bend * np.sin(theta1)
    ])
    c2_x = x1 - s * bend
    c2_r = r0
    angle2_start = np.pi / 2
    angle2_end = np.arctan2(0, s * bend)
    theta2 = np.linspace(angle2_start, angle2_end, n + 1)
    bend2 = np.column_stack([
        c2_x + bend * np.cos(theta2),
        c2_r + bend * np.sin(theta2)
    ])
    end_pt = np.array([[float(x1), float(r1)]])
    return np.vstack([bend1, bend2, end_pt])


def fluid(r_in, x_head, area, n_channels, printable=False, thick=FLANGE_T, **over):
    """(V, F, sizes, volume mm3) of the manifold's inner fluid volume. r_in: outer radius of the jacket at the injector end, x_head: its axial station.
    printable: the section the CAD builds (section), in place of the rounded square the CFD was run on. thick: length of a passage below the ring, mm."""
    import manifold3d as m3
    s = sizes(area, n_channels, thick=thick, **over)
    n = s["passages"]
    shape = Shape(s["side"], s["side_end"], n, r_in, port_offset(n_channels, n))
    solid = lambda V, F: m3.Manifold(m3.Mesh64(vert_properties=np.asarray(V, np.float64), tri_verts=np.asarray(F, np.uint64)))
    parts = [solid(*(gable_mesh(r_in, x_head, shape.side) if printable else ring_mesh(r_in, x_head, shape.side, CORNER * s["side"])))]
    inside = 0.25 * s["side_end"]                                                   # mm the passage starts inside the ring, so that the union has no coincident faces
    length = inside + thick
    V, F = passage_mesh(s["d"], length, min(s["blend"], length), angle=s["angle"], x_cone=inside)
    for k in range(n):
        th = shape.offset + 2.0 * math.pi * k / n
        r = float(shape.radius(th))
        # turned to run towards -x (the injector), then moved to the middle of the ring section at th
        P = np.column_stack([x_head + inside - V[:, 0], V[:, 1] + r * math.cos(th), -V[:, 2] + r * math.sin(th)])
        parts.append(solid(P, F))
    u = m3.Manifold.batch_boolean(parts, m3.OpType.Add)
    mesh = u.to_mesh64()
    return np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts, np.int64), s, float(u.volume())


def topology(path=TOPOLOGY):
    """(V, F, stored values) of the whole ring of a topology-optimised fluid volume (tools/collector_topology.py, mm), stored as the
    sector of one passage."""
    import manifold3d as m3
    z = np.load(path)
    n, n_ch = int(z["passages"]), int(z["n_channels"])
    V, F = z["V"] * 1e-3, z["F"]
    parts = []
    for k in range(n):
        th = port_offset(n_ch, n) + 2.0 * math.pi * k / n
        W = np.column_stack([V[:, 0], V[:, 1] * math.cos(th) - V[:, 2] * math.sin(th), V[:, 1] * math.sin(th) + V[:, 2] * math.cos(th)])
        parts.append(m3.Manifold(m3.Mesh64(vert_properties=W, tri_verts=np.asarray(F, np.uint64))))
    u = m3.Manifold.batch_boolean(parts, m3.OpType.Add)
    mesh = u.to_mesh64()
    return np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts, np.int64), {k: z[k].item() for k in z.files if z[k].ndim == 0}


def topology_at(r_in, x_head, n_channels):
    """The stored topology-optimised ring placed on a jacket, like fluid(). Raises ValueError for any other jacket than the one it was made for."""
    V, F, made = topology()
    if made["n_channels"] != n_channels or abs(made["r_in"] - r_in) > 1.0:
        raise ValueError("the topology-optimised shape was made for the demo engine's jacket. Another design needs its own run of tools/collector_topology.py")
    r = np.hypot(V[:, 1], V[:, 2])
    V = V * np.column_stack([np.ones(len(V)), *[1.0 + (r_in - made["r_in"]) / r] * 2])      # the preview's jacket radius can differ by the closeout
    t = V[F]
    volume = float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)
    return V + [x_head, 0.0, 0.0], F, dict(passages=made["passages"], d=made["d_out"]), volume


ROOF_DEG = 40.0     # a cavity roof flatter than this from the build plate counts as unsupported (the printed limit is 45, 5 deg tolerance)
SHELL = 1.0         # mm, wall round the ring for the metal estimate, as cad.params shell minimum


def measures(V, F, r_in, x_head):
    """Metal and print figures of a fluid volume, mm: the metal of a SHELL wall round the ring less the flange metal its passages take away
    (mm3), and the area of cavity roof flatter than ROOF_DEG, building from the injector towards the nozzle (mm2). Not sized for pressure."""
    import manifold3d as m3
    t = V[F]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    a = np.linalg.norm(n, axis=1) / 2
    n = n / np.maximum(2 * a, 1e-30)[:, None]
    mid = t.mean(1)
    ring = (mid[:, 0] > x_head + 0.05) & (np.hypot(mid[:, 1], mid[:, 2]) > r_in + 0.05)
    body = m3.Manifold(m3.Mesh64(vert_properties=np.asarray(V, np.float64), tri_verts=np.asarray(F, np.uint64)))
    flange = body.trim_by_plane((-1.0, 0.0, 0.0), -x_head).volume()
    return dict(metal=float(a[ring].sum() * SHELL - flange), roof=float(a[(n[:, 0] > math.cos(math.radians(ROOF_DEG))) & (mid[:, 0] > x_head + 0.05)].sum()))


# the settings the CFD screen chose, as multiples of the automatic passage diameter of four passages (demo engine: side 8, bore 6 mm)
TUNED = dict(bore=1.1663, side=1.5551, side_end=0.7776, blend=0.1944)


def tuned(n_channels, area):
    """The shape-tuned `collector` config values for a jacket with this flow area of all channels, mm2."""
    d = math.sqrt(4.0 * area / (math.pi * PASSAGES))
    return dict({k: round(v * d * 1e-3, 5) for k, v in TUNED.items()}, passages=PASSAGES)


def line(x0, r0, x1, r1, radius, th=0.0, bend=None, n_seg=24):
    """(V, F) of a round pipe along line_path in the half plane at angle th."""
    path = line_path(x0, r0, x1, r1, bend or max(min(2.5 * radius, abs(x1 - x0) / 2.0), radius), n=12)
    path = path[np.r_[True, np.linalg.norm(np.diff(path, axis=0), axis=1) > 1e-6]]
    d = np.diff(path, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    t = np.vstack([d[0], d[:-1] + d[1:], d[-1]])
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    a = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)[:, None, None]
    across = np.column_stack([-t[:, 1], t[:, 0]])                                   # in the (x, r) plane, square to the path
    off = radius * np.cos(a) * across[None, :, :]
    z = (radius * np.sin(a[:, :, 0]) * np.ones(len(path))).T
    q = path[:, None, :] + off.transpose(1, 0, 2)
    V = np.stack([q[:, :, 0], q[:, :, 1] * math.cos(th) - z * math.sin(th), q[:, :, 1] * math.sin(th) + z * math.cos(th)], axis=2).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(len(path) - 1), np.arange(n_seg), indexing="ij")
    k, k1 = i * n_seg + j, i * n_seg + (j + 1) % n_seg
    F = np.concatenate([np.stack([k, k + n_seg, k1 + n_seg], -1).reshape(-1, 3), np.stack([k, k1 + n_seg, k1], -1).reshape(-1, 3)])
    return V, F


def stl(V, F):
    """Binary STL of a triangle mesh."""
    t = V[F]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    rec = np.zeros(len(F), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, t
    return b"BSEP fluid volume, mm".ljust(80, b" ") + np.uint32(len(F)).tobytes() + rec.tobytes()
