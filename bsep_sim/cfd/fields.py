# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pressure and speed on the cutting planes a run has written (function object `pictures`, raw format), as triangles for the
app and as PNG files. Values are the solver's own cell values at the cut faces, nothing is smoothed or filled in."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import openfoam as of


@dataclass
class Plane:
    name: str                   # surface name in the case
    title: str
    cols: tuple                 # coordinate columns drawn across and up
    labels: tuple
    inside: Callable | None     # (across, up) in mm -> True where there is fluid
    read: Callable | None = None        # gives the picture itself, where it is not one of the `pictures` files


QUANTITIES = {"p": ("static pressure above the exits", "bar"), "speed": ("speed", "m/s")}


def surfaces(names_points, every="writeControl writeTime"):
    """The `pictures` function object: one cutting plane per (name, point, normal)."""
    v = "({:.9g} {:.9g} {:.9g})".format
    planes = " ".join(f"{n} {{ type cuttingPlane; point {v(*p)}; normal {v(*d)}; interpolate false; }}" for n, p, d in names_points)
    return (f"  pictures {{ type surfaces; libs (sampling); {every}; surfaceFormat raw; interpolationScheme cell; "
            f"fields (p U); surfaces {{ {planes} }} }}")


def _raw(path, columns):
    """Rows of a raw surface file, or None while it is missing or half written. The first line states the face count."""
    try:
        text = path.read_text(encoding="utf-8")
        rows = np.array([line.split() for line in text.splitlines()[2:]], float)
        ok = text.endswith("\n") and rows.shape == (int(text.split("\n", 1)[0].split()[-1]), columns)
    except (FileNotFoundError, ValueError, IndexError):
        return None
    return rows if ok else None


def _latest(folder, name):
    """(iteration, p rows, U rows) of the newest complete pair."""
    base = Path(folder) / "postProcessing/pictures"
    for d in sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p: -float(p.name)) if base.is_dir() else ():
        p, u = _raw(d / f"p_{name}.raw", 4), _raw(d / f"U_{name}.raw", 6)
        if p is not None and u is not None and len(p) == len(u):
            return float(d.name), p, u
    raise of.OpenFOAMError(f"no field pictures in {folder} yet: they are written every few hundred iterations and at the end")


def load(folder, plane, rho, absolute=False):
    """One plane of the last written time: dict(plane, title, labels, iteration, x, y (mm), triangles, p (bar), speed (m/s)).
    absolute: the solver works with absolute pressure, as the compressible one does."""
    from matplotlib.tri import Triangulation

    if plane.read:
        return dict(plane=plane.name, title=plane.title, labels=list(plane.labels), **plane.read())
    t, p, u = _latest(folder, plane.name)
    a, b = p[:, plane.cols[0]] * 1e3, p[:, plane.cols[1]] * 1e3
    tri = Triangulation(a, b).triangles
    x, y = a[tri], b[tri]
    side = np.max(np.hypot(x - np.roll(x, 1, 1), y - np.roll(y, 1, 1)), axis=1)
    height = abs((x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])) / side
    # not across holes, outside the walls, or along a curved wall (thin triangles that would cut its corner)
    keep = plane.inside(x.mean(1), y.mean(1)) & (side <= 8 * np.median(side)) & (height > 0.1 * side)
    tri = tri[keep]
    used, tri = np.unique(tri, return_inverse=True)
    return dict(plane=plane.name, title=plane.title, labels=list(plane.labels), iteration=t, x=a[used], y=b[used],
                triangles=tri.reshape(-1, 3), p=p[used, 3] * rho / 1e5, speed=np.linalg.norm(u[used, 3:6], axis=1),
                quantities={k: dict(label="static pressure, absolute" if absolute and k == "p" else v[0], unit=v[1]) for k, v in QUANTITIES.items()})


def png(f, out):
    """Draw a loaded plane, its quantities beside each other, to `out` (path or binary file)."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib import rc_context
    from matplotlib.figure import Figure
    from matplotlib.tri import Triangulation

    tri = Triangulation(f["x"], f["y"], f["triangles"])
    qs, wide = f["quantities"], np.ptp(f["x"]) / max(np.ptp(f["y"]), 1e-9)
    stacked = len(qs) > 1 and wide > 2.5                        # wide pictures go under each other
    side = min(max(5.2 * wide + 1.6, 3.6), 11)
    fig = Figure(figsize=(11, len(qs) * min(max(9.2 / wide + 1, 2.4), 5)) if stacked else (len(qs) * side, 5.8 if wide < 1.8 else 9.2 / wide + 1.2), dpi=200, layout="constrained")
    FigureCanvasAgg(fig)
    with rc_context({"font.family": ["Arial", "DejaVu Sans"]}):
        for i, (k, q) in enumerate(qs.items()):
            ax = fig.add_subplot(len(qs) if stacked else 1, 1 if stacked else len(qs), i + 1)
            lo, hi = q.get("range", (None, None))
            m = ax.tripcolor(tri, f[k], shading="gouraud", cmap="inferno" if k == "temperature" else "viridis", vmin=lo, vmax=hi, rasterized=True)
            fig.colorbar(m, ax=ax, label=f"{q['label'][0].upper()}{q['label'][1:]} [{q['unit']}]")
            ax.locator_params(axis="x", nbins=4 if wide < 0.6 else 7)
            ax.spines[["top", "right"]].set_visible(False)
            ax.set(aspect="equal", xlabel=f["labels"][0].replace(", mm", " [mm]"), ylabel=f["labels"][1].replace(", mm", " [mm]"))
        fig.suptitle(f["title"], fontweight="bold")
        fig.supxlabel("UNVALIDATED", fontsize=9, ha="right", x=0.99, color="#8a5a00")
        fig.savefig(out, format="png")
    return out
