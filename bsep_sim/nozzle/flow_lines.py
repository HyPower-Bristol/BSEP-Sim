# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Streamlines and the sonic line of a solved 2-D gas field (docs/models/flow-lines.md).

A streamline of steady axisymmetric flow is a line inside which the same share of the mass flow passes. The mass flow is summed outwards
from the axis across every radial grid line of the solution, so no path is integrated and a line cannot drift. The sonic line is where the
Mach number first reaches 1 along each lengthwise grid line."""
from __future__ import annotations

import numpy as np


def _faces(q):
    """Cell values to the grid lines i = const: mean of the two neighbours, one-sided at the ends."""
    return np.vstack([q[:1], 0.5 * (q[1:] + q[:-1]), q[-1:]])


def _nozzle(field) -> dict:
    """The solved nozzle block. The straight chamber ahead of it is a uniform fill and carries nothing new, the plume is left out."""
    return next(b for b in field.blocks if b.get("name", "nozzle") == "nozzle")


def mass_share(block) -> tuple[np.ndarray, np.ndarray]:
    """Share of the mass flow inside each node of the block, and the mass flow through each radial grid line [kg/s]."""
    x, r = np.asarray(block["x"]), np.asarray(block["r"])
    gx, gr = _faces(block["rho"] * block["u"]), _faces(block["rho"] * block["v"])
    d = 2 * np.pi * 0.5 * (r[:, 1:] + r[:, :-1]) * (gx * np.diff(r, axis=1) - gr * np.diff(x, axis=1))
    m = np.hstack([np.zeros((len(x), 1)), np.cumsum(d, axis=1)])
    return m / m[:, -1:], m[:, -1]


def streamlines(field, shares=(0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 0.95)) -> list[dict]:
    """[{share, x, r}] in metres through the nozzle block."""
    b = _nozzle(field)
    f, _ = mass_share(b)
    out = []
    for s in shares:
        # inside a cell the share grows with r^2, so interpolate in r^2
        r = [np.sqrt(np.interp(s, f[i], b["r"][i] ** 2)) for i in range(len(f))]
        x = [np.interp(r[i], b["r"][i], b["x"][i]) for i in range(len(f))]
        for q in field.blocks:
            if q.get("name") == "chamber_fill":               # straight on through the constant-area chamber
                x, r = [float(q["x"].min())] + x, [r[0]] + r
        out.append(dict(share=float(s), x=np.array(x), r=np.array(r)))
    return out


def sonic_line(field) -> dict | None:
    """{x, r} in metres from the axis to the wall, None when the flow has no sonic line on every grid line."""
    b = _nozzle(field)
    x, r, M = np.asarray(b["x"]), np.asarray(b["r"]), np.asarray(b["mach"])
    xc, rc = 0.25 * (x[1:, 1:] + x[:-1, 1:] + x[1:, :-1] + x[:-1, :-1]), 0.25 * (r[1:, 1:] + r[:-1, 1:] + r[1:, :-1] + r[:-1, :-1])
    X, R = [], []
    for j in range(M.shape[1]):
        k = np.flatnonzero((M[1:, j] >= 1) & (M[:-1, j] < 1))
        if not len(k):
            return None
        k = k[0]
        t = (1 - M[k, j]) / (M[k + 1, j] - M[k, j])
        X.append(xc[k, j] + t * (xc[k + 1, j] - xc[k, j]))
        R.append(rc[k, j] + t * (rc[k + 1, j] - rc[k, j]))
    X, R = np.array(X), np.array(R)
    # from the outermost cell centres to the axis (flat there by symmetry) and to the wall
    xw = X[-1]
    for _ in range(20):
        rw = np.interp(xw, x[:, -1], r[:, -1])
        xw = X[-1] + (X[-1] - X[-2]) / (R[-1] - R[-2]) * (rw - R[-1])
    c = (X[1] - X[0]) / (R[1] ** 2 - R[0] ** 2)
    return dict(x=np.concatenate([[X[0] - c * R[0] ** 2], X, [xw]]), r=np.concatenate([[0.0], R, [rw]]))


def lines(field) -> dict:
    """Both, with what they show about the throat. x_axis and x_wall of the sonic line are measured from the throat plane."""
    s, (_, m) = sonic_line(field), mass_share(_nozzle(field))
    out = dict(streamlines=streamlines(field), sonic=s, mass_drift=float(np.ptp(m) / np.mean(m)))
    if s:
        out.update(x_axis=float(s["x"][0]), x_wall=float(s["x"][-1]))
    return out
