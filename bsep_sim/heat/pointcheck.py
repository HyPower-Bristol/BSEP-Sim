# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Points of a curve that sit off their neighbours, and the line without them. The thresholds are choices, not from a standard: UNVALIDATED."""
import numpy as np

FRACTION = 0.15          # of the value the neighbours give
SPREAD = 4.0             # times the median miss of the whole curve, so a curve that bends everywhere is not flagged everywhere


def off_points(x, y):
    """Indices of interior points further from the straight line between their neighbours than both thresholds. One at a time, worst
    first, so a single bad point does not also mark the two beside it. The end points have one neighbour and are never marked."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    keep, off = list(range(len(x))), []
    floor = None
    while len(keep) > 2:
        xk, yk = x[keep], y[keep]
        near = yk[:-2] + (yk[2:] - yk[:-2]) * (xk[1:-1] - xk[:-2]) / (xk[2:] - xk[:-2])
        miss = np.abs(yk[1:-1] - near)
        floor = SPREAD * float(np.median(miss)) if floor is None else floor
        score = miss / np.maximum(np.maximum(FRACTION * np.abs(near), floor), 1e-300)
        i = int(np.argmax(np.where(score > 1.0, miss, -1.0)))
        if score[i] <= 1.0 or len(off) >= len(x) // 4:
            break
        off.append(keep.pop(i + 1))
    return sorted(off)


def smooth_points(x, y):
    """y with each off point replaced by the straight line between the nearest points that are kept. Every other value is unchanged."""
    x, y = np.asarray(x, float), np.array(y, float)
    off = off_points(x, y)
    keep = np.setdiff1d(np.arange(len(x)), off)
    y[off] = np.interp(x[off], x[keep], y[keep])
    return y
