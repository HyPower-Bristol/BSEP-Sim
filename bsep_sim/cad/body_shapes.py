# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Geometry helpers of cad/body.py: surface mesh of a sampled signed distance, and the outlines of a lug, a rib and a flange scallop (mm)."""
import numpy as np

# Table mapping 4-bit tet mask (p0>0, p1>0, p2>0, p3>0) to local edge index triplets.
# All tetrahedra are oriented right-handed, so the triangle normal (v1-v0)x(v2-v0)
# points consistently towards the positive field side (out of the solid).
_TRI_TABLE = np.full((16, 2, 3), -1, dtype=np.int8)
_TRI_TABLE[1] = [[0, 2, 1], [-1, -1, -1]]
_TRI_TABLE[14] = [[0, 1, 2], [-1, -1, -1]]
_TRI_TABLE[2] = [[0, 3, 4], [-1, -1, -1]]
_TRI_TABLE[13] = [[0, 4, 3], [-1, -1, -1]]
_TRI_TABLE[4] = [[1, 5, 3], [-1, -1, -1]]
_TRI_TABLE[11] = [[1, 3, 5], [-1, -1, -1]]
_TRI_TABLE[8] = [[2, 4, 5], [-1, -1, -1]]
_TRI_TABLE[7] = [[2, 5, 4], [-1, -1, -1]]
_TRI_TABLE[3] = [[1, 4, 2], [1, 3, 4]]
_TRI_TABLE[12] = [[1, 2, 4], [1, 4, 3]]
_TRI_TABLE[5] = [[0, 2, 5], [0, 5, 3]]
_TRI_TABLE[10] = [[0, 5, 2], [0, 3, 5]]
_TRI_TABLE[6] = [[0, 1, 5], [0, 5, 4]]
_TRI_TABLE[9] = [[0, 5, 1], [0, 4, 5]]

_EDGE_PAIRS = np.array(
    [[0, 1], [0, 2], [0, 3], [1, 2], [1, 3], [2, 3]], dtype=np.int64
)

# 6 tetrahedra per cube splitting along diagonal (0,0,0) -> (1,1,1).
# Vertices of each tet are ordered so det([p1-p0, p2-p0, p3-p0]) > 0 (right-handed orientation).
# Local cube corner indices:
# 0:(0,0,0), 1:(1,0,0), 2:(0,1,0), 3:(1,1,0),
# 4:(0,0,1), 5:(1,0,1), 6:(0,1,1), 7:(1,1,1)
_TET_INDICES = np.array(
    [
        [0, 1, 3, 7],  # Tet 0
        [0, 5, 1, 7],  # Tet 1
        [0, 3, 2, 7],  # Tet 2
        [0, 2, 6, 7],  # Tet 3
        [0, 4, 5, 7],  # Tet 4
        [0, 6, 4, 7],  # Tet 5
    ],
    dtype=np.int64,
)


def mesh(field, origin, h):
    field = np.asarray(field, dtype=np.float64)
    origin = np.asarray(origin, dtype=np.float64)
    field = np.where(np.abs(field) < 1e-9, 1e-9, field)

    nx, ny, nz = field.shape

    # 1. Identify active cubes crossed by the isosurface
    c0 = field[:-1, :-1, :-1]
    c1 = field[1:, :-1, :-1]
    c2 = field[:-1, 1:, :-1]
    c3 = field[1:, 1:, :-1]
    c4 = field[:-1, :-1, 1:]
    c5 = field[1:, :-1, 1:]
    c6 = field[:-1, 1:, 1:]
    c7 = field[1:, 1:, 1:]

    min_f = np.minimum.reduce([c0, c1, c2, c3, c4, c5, c6, c7])
    max_f = np.maximum.reduce([c0, c1, c2, c3, c4, c5, c6, c7])
    active_mask = (min_f < 0) & (max_f > 0)

    ci, cj, ck = np.where(active_mask)
    if len(ci) == 0:
        return np.zeros((0, 3), dtype=np.float64), np.zeros(
            (0, 3), dtype=np.int64
        )

    # 2. Node indexing and Tetrahedra construction
    stride_x = ny * nz
    stride_y = nz
    stride_z = 1

    base_nodes = ci * stride_x + cj * stride_y + ck
    offsets = np.array(
        [
            0,
            stride_x,
            stride_y,
            stride_x + stride_y,
            stride_z,
            stride_x + stride_z,
            stride_y + stride_z,
            stride_x + stride_y + stride_z,
        ],
        dtype=np.int64,
    )

    cube_corners = base_nodes[:, None] + offsets
    tets_nodes = cube_corners[:, _TET_INDICES].reshape(-1, 4)

    # 3. Active tetrahedra filtering
    flat_field = field.ravel()
    tets_vals = flat_field[tets_nodes]

    tets_bits = (tets_vals > 0).astype(np.int8)
    tets_case = (
        tets_bits[:, 0]
        | (tets_bits[:, 1] << 1)
        | (tets_bits[:, 2] << 2)
        | (tets_bits[:, 3] << 3)
    )

    active_tets_mask = (tets_case != 0) & (tets_case != 15)
    if not np.any(active_tets_mask):
        return np.zeros((0, 3), dtype=np.float64), np.zeros(
            (0, 3), dtype=np.int64
        )

    tets_nodes = tets_nodes[active_tets_mask]
    tets_case = tets_case[active_tets_mask]

    # 4. Lookup surface triangles for active tetrahedra
    tris_local_edges = _TRI_TABLE[tets_case]
    valid_tri_mask = tris_local_edges[:, :, 0] != -1

    tri_tets_idx, tri_slot_idx = np.where(valid_tri_mask)
    tri_edges = tris_local_edges[tri_tets_idx, tri_slot_idx]

    # Map local tet edges to global grid node pairs
    v_a_local = _EDGE_PAIRS[tri_edges, 0]
    v_b_local = _EDGE_PAIRS[tri_edges, 1]

    nodes_for_tris = tets_nodes[tri_tets_idx]
    nodes_A = np.take_along_axis(nodes_for_tris, v_a_local, axis=1)
    nodes_B = np.take_along_axis(nodes_for_tris, v_b_local, axis=1)

    # Canonicalize edge node pairs for shared vertex lookup
    n_min = np.minimum(nodes_A, nodes_B)
    n_max = np.maximum(nodes_A, nodes_B)

    edge_keys = (n_min.astype(np.int64) << 32) | n_max.astype(np.int64)
    flat_keys = edge_keys.ravel()

    unique_keys, inverse_indices = np.unique(flat_keys, return_inverse=True)
    F = inverse_indices.reshape(-1, 3).astype(np.int64)

    # 5. Compute unique vertex positions via linear interpolation
    u_min = unique_keys >> 32
    u_max = unique_keys & 0xFFFFFFFF

    u_min_x = u_min // stride_x
    rem_min = u_min % stride_x
    u_min_y = rem_min // stride_y
    u_min_z = rem_min % stride_y

    u_max_x = u_max // stride_x
    rem_max = u_max % stride_x
    u_max_y = rem_max // stride_y
    u_max_z = rem_max % stride_y

    pos_min = np.stack([u_min_x, u_min_y, u_min_z], axis=-1).astype(np.float64)
    pos_max = np.stack([u_max_x, u_max_y, u_max_z], axis=-1).astype(np.float64)

    val_min = flat_field[u_min]
    val_max = flat_field[u_max]

    t = -val_min / (val_max - val_min)
    grid_pos = pos_min + t[:, None] * (pos_max - pos_min)
    V = origin + grid_pos * h

    return V, F


def _convex_hull(points):
    # Sort points lexicographically (first by u, then by r)
    idx = np.lexsort((points[:, 1], points[:, 0]))
    pts = points[idx]

    # Remove duplicates
    _, unique_idx = np.unique(pts, axis=0, return_index=True)
    pts = pts[np.sort(unique_idx)]

    if len(pts) <= 3:
        # If 3 or fewer unique points, ensure CCW order and return
        hull = pts
    else:
        # Andrew's monotone chain algorithm
        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

        # Build lower hull
        lower = []
        for p in pts:
            while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
                lower.pop()
            lower.append(p)

        # Build upper hull
        upper = []
        for p in reversed(pts):
            while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
                upper.pop()
            upper.append(p)

        # Concatenation of the lower and upper hulls gives the full convex hull.
        # Last point of each list is omitted because it is the same as the first
        # point of the other list.
        hull = np.array(lower[:-1] + upper[:-1])

    # Ensure counter-clockwise (CCW) orientation.
    # For a standard Cartesian plane (u horizontal, r vertical),
    # signed area > 0 corresponds to CCW.
    u = hull[:, 0]
    r = hull[:, 1]
    signed_area = np.sum(u[:-1] * r[1:] - u[1:] * r[:-1]) + (u[-1] * r[0] - u[0] * r[-1])

    if signed_area < 0:
        hull = hull[::-1]

    return hull


def lug_outline(prof_u, prof_r, uc, bore_d, reach, n_arc=48) -> np.ndarray:
    prof_u = np.asarray(prof_u, dtype=float)
    prof_r = np.asarray(prof_r, dtype=float)

    # Evaluate R(uc) via linear interpolation
    r_uc = np.interp(uc, prof_u, prof_r)

    # Define points A and B
    ua = max(uc - 3.0 * reach, prof_u[0])
    r_ua = np.interp(ua, prof_u, prof_r)
    A = np.array([ua, r_ua - 1.0])

    ub = min(uc + 1.5 * bore_d, prof_u[-1])
    r_ub = np.interp(ub, prof_u, prof_r)
    B = np.array([ub, r_ub - 1.0])

    # Define circular eye around the bore
    # Centre of the eye: (uc, R(uc) + reach)
    # Radius of the eye: bore_d (as specified: "The round eye around the bore has radius bore_d")
    eye_centre_u = uc
    eye_centre_r = r_uc + reach
    eye_radius = bore_d

    # n_arc points evenly spaced on the circle
    # Using linspace excluding the endpoint 2*pi to avoid duplication
    angles = np.linspace(0.0, 2.0 * np.pi, n_arc, endpoint=False)
    arc_u = eye_centre_u + eye_radius * np.cos(angles)
    arc_r = eye_centre_r + eye_radius * np.sin(angles)
    arc_points = np.column_stack((arc_u, arc_r))

    # Combine all points to find the convex hull
    all_points = np.vstack((A, B, arc_points))

    return _convex_hull(all_points)


def rib_outline(prof_u, prof_r, ua, ub, height, bridge=True, n=160):
    s = np.linspace(ua, ub, n)
    r_body = np.interp(s, prof_u, prof_r)

    # Lower edge
    r_lower = r_body - 1.0

    # Upper edge base
    r_upper = r_body + height

    # Bridge logic
    if bridge:
        r_ua = np.interp(ua, prof_u, prof_r) + height
        r_ub = np.interp(ub, prof_u, prof_r) + height
        r_line = r_ua + (r_ub - r_ua) * (s - ua) / (ub - ua)
        r_upper = np.maximum(r_upper, r_line)

    # 45-degree ramps at both ends (slope = 1 in u-r space)
    ramp_a = r_lower + (s - ua)
    ramp_b = r_lower + (ub - s)
    r_upper = np.minimum(r_upper, ramp_a)
    r_upper = np.minimum(r_upper, ramp_b)

    # Assemble outline: lower edge (u ascending), then upper edge (u descending)
    lower_pts = np.column_stack((s, r_lower))
    upper_pts = np.column_stack((s[::-1], r_upper[::-1]))

    return np.vstack((lower_pts, upper_pts))


def notch_sdf(u, y, z, t, r_out, depth, n, phase_deg):
    phase = np.radians(phase_deg)
    rho = np.hypot(y, z)
    theta = np.arctan2(z, y)

    # Scalloped rim radius function
    cos_term = np.cos(n * (theta - phase))
    rim = r_out - depth * (1.0 - cos_term) / 2.0

    # Region bounds for removal:
    # 1. rim(theta) < rho < r_out + 3  =>  rim - rho < 0 and rho - (r_out + 3) < 0
    # 2. -t - 2 < u < 2              =>  (-t - 2) - u < 0 and u - 2 < 0
    f1 = rim - rho
    f2 = rho - (r_out + 3.0)
    f3 = (-t - 2.0) - u
    f4 = u - 2.0

    # The region is defined as the intersection (max of SDFs) of these inequalities
    f = np.maximum(np.maximum(f1, f2), np.maximum(f3, f4))

    return f


def polygon_sdf(poly, px, py):
    """Distance from each point to the polygon's boundary, negative inside."""
    px, py = np.asarray(px, float), np.asarray(py, float)
    d = np.full(px.shape, np.inf)
    inside = np.zeros(px.shape, bool)
    for (ax, ay), (bx, by) in zip(poly, np.roll(poly, -1, axis=0)):
        ex, ey, wx, wy = bx - ax, by - ay, px - ax, py - ay
        t = np.clip((wx * ex + wy * ey) / max(ex * ex + ey * ey, 1e-30), 0.0, 1.0)
        d = np.minimum(d, np.hypot(wx - t * ex, wy - t * ey))
        if ey:
            inside ^= ((ay > py) != (by > py)) & (wx < ex * wy / ey)
    return np.where(inside, -d, d)
