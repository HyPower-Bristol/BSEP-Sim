# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Our own artwork for the engraving page (config `engraving.marks[].art`), drawn by formula: (closed polygons, [(polyline, width)]), y up, any size.
The data plate carries the numbers of the open design."""
import math

import numpy as np

NAMES = dict(streams="Flow lines with rolled-up eddies", band="Band of shock diamonds", bridge="Suspension bridge", plate="Data plate of this design",
             contour="Nozzle with shock diamonds", rosette="Injector rosette")


def _curl(at, start, size, hand, turns=1.15, n=44):
    """A spiral that a flow line rolls up into: leaves `at` in direction `start` (rad)."""
    t = np.linspace(0, 1, n)
    r = size * (1 - 0.72 * t) / 2
    a = start - hand * math.pi / 2 + hand * 2 * math.pi * turns * t
    c = np.asarray(at) - r[0] * np.array([math.cos(a[0]), math.sin(a[0])])
    return c + np.c_[r * np.cos(a), r * np.sin(a)]


def _line(x0, x1, y0, amp, wave, phase, n=70):
    x = np.linspace(x0, x1, n)
    grow = np.clip((x - x0) / (x1 - x0), 0, 1)
    return np.c_[x, y0 + amp * (0.25 + grow) * np.sin(2 * math.pi * x / wave + phase)]


def streams():
    """A vortex street: lines that run smooth, wave, and roll up in turn above and below."""
    out = []
    rows = ((0, 96, 30, 3.2, 1, 19, 0.0), (6, 74, 22, 3.0, -1, 14, 0.5), (0, 112, 13, 3.0, 1, 15, 1.1), (10, 62, 4, 2.4, -1, 13, 1.4), (2, 88, -5, 3.0, 1, 15, 2.0), (16, 120, -14, 2.6, -1, 16, 2.4), (4, 70, -23, 2.4, 1, 14, 3.0))
    for k, (x0, x1, y, amp, hand, size, phase) in enumerate(rows):
        p = _line(x0, x1, y, amp, 46 + 3 * k, phase)
        d = p[-1] - p[-2]
        out.append((np.vstack([p, _curl(p[-1], math.atan2(d[1], d[0]), size, hand)[1:]]), 1.9 if k % 2 else 2.5))
    for x0, x1, y, phase in ((104, 134, 31, 0.0), (84, 116, 23, 2.0), (98, 138, 2, 1.0), (128, 150, -12, 0.4), (84, 122, -24, 2.6), (122, 146, 14, 3.0)):
        out.append((_line(x0, x1, y, 1.7, 30, phase, 40), 1.7))
    return [], out


def band():
    """One stretch of a rim band: two rules, shock diamonds and dots between them."""
    fills, strokes = [], [(np.array([[0, 0], [60, 0]], float), 1.6), (np.array([[0, 30], [60, 30]], float), 1.6)]
    ring = lambda x, y, w, h: np.array([[x - w, y], [x, y - h], [x + w, y], [x, y + h], [x - w, y]], float)
    strokes += [(ring(18, 15, 13, 9.5), 1.7), (ring(46, 15, 9, 6.5), 1.7)]
    fills += [ring(18, 15, 5.5, 4)[:-1], ring(46, 15, 3.2, 2.4)[:-1]]
    a = np.linspace(0, 2 * math.pi, 21)[:-1]
    fills += [np.c_[x + 1.5 * np.cos(a), y + 1.5 * np.sin(a)] for x, y in ((33, 23), (33, 7), (58, 23), (58, 7))]
    return fills, strokes


def bridge():
    """A chain suspension bridge over a gorge, two towers with arched openings, hangers and water."""
    fills, strokes = [], []
    deck, foot, top = 24.0, 4.0, 62.0
    for x in (38.0, 112.0):
        for s in (-1, 1):
            strokes.append((np.array([[x + 5.5 * s, foot], [x + 4.2 * s, top]]), 3.0))
        strokes += [(np.array([[x - 6.5, top + 1], [x + 6.5, top + 1]]), 3.0), (np.array([[x - 4.5, deck + 17], [x + 4.5, deck + 17]]), 2.0)]
        a = np.linspace(0, math.pi, 17)
        strokes.append((np.c_[x + 3.0 * np.cos(a), deck + 26 + 3.4 * np.sin(a)], 1.4))
        fills.append(np.array([[x - 11, -4], [x + 11, -4], [x + 7.5, foot + 1], [x - 7.5, foot + 1]]))
    strokes += [(np.array([[0, deck], [150, deck]], float), 2.6), (np.array([[0, deck - 4], [150, deck - 4]], float), 1.4)]
    x = np.linspace(38, 112, 50)
    chain = lambda q: deck + 5 + (top - deck - 5) * ((q - 75) / 37) ** 2
    strokes.append((np.c_[x, chain(x)], 2.0))
    for x0, x1 in ((38, 0), (112, 150)):
        strokes.append((np.array([[x0, top], [x1, deck]], float), 2.0))
        strokes += [(np.array([[q, deck], [q, top - (top - deck) * abs(q - x0) / 38]]), 1.1) for q in np.linspace(x0, x1, 8)[1:-1]]
    strokes += [(np.array([[q, deck], [q, chain(q)]]), 1.1) for q in np.linspace(38, 112, 16)[1:-1]]
    for k, y in enumerate((-6.0, -13.0, -20.0)):
        strokes.append((_line(20 + 9 * k, 130 - 9 * k, y, 1.6, 21, k, 80), 1.6))
    return fills, strokes


def contour():
    """A nozzle in section with the shock diamonds of its plume."""
    x = np.linspace(0, 58, 90)
    r = np.where(x < 24, 15.0, np.where(x < 36, 15 - 9.5 * (0.5 - 0.5 * np.cos(math.pi * np.clip((x - 24) / 12, 0, 1))), 5.5 + 9 * np.sqrt(np.clip((x - 36) / 22, 0, 1)) ** 1.4))
    strokes = [(np.c_[x, s * r], 2.6) for s in (1, -1)] + [(np.array([[0, -17.5], [0, 17.5]], float), 3.0)]
    fills, at, w, h = [], 60.0, 13.0, 12.0
    for _ in range(4):
        strokes.append((np.array([[at, h], [at + w, 0], [at, -h]], float), 1.6))
        fills.append(np.array([[at + w, 0], [at + 1.45 * w, 0.42 * h], [at + 1.9 * w, 0], [at + 1.45 * w, -0.42 * h]]))
        at, w, h = at + 1.55 * w, 0.86 * w, 0.84 * h
    return fills, strokes


def rosette():
    """The face of an injector: circles of elements round one in the middle."""
    a = np.linspace(0, 2 * math.pi, 49)
    disc = lambda x, y, r: np.c_[x + r * np.cos(a), y + r * np.sin(a)]
    strokes = [(disc(0, 0, 50), 2.6), (disc(0, 0, 44), 1.3)]
    fills = [disc(0, 0, 4)[:-1]]
    strokes.append((disc(0, 0, 8), 1.6))
    for n, r, size in ((6, 19, 5.5), (12, 35, 5.5)):
        for k in range(n):
            t = 2 * math.pi * (k + 0.5 * (n == 12)) / n
            strokes.append((disc(r * math.cos(t), r * math.sin(t), size), 1.6))
            fills.append(disc(r * math.cos(t), r * math.sin(t), 1.9)[:-1])
    return fills, strokes


def plate(rows, text_shapes):
    """The numbers of the design in ruled rows: [(name, value)]."""
    fills, high, pitch, edge = [], 10.0, 23.0, 11.0
    width = 0.0
    laid = []
    for k, (name, value) in enumerate(rows):
        for what, text in (("name", name), ("value", value)):
            polys = text_shapes(text)[0]
            ext = np.vstack(polys)
            size = high / 73.0      # capitals are 73 of 100 high
            laid.append((k, what, [p * size for p in polys], ext[:, 0].max() * size))
    left = max(w for _, what, _, w in laid if what == "name")
    right = max(w for _, what, _, w in laid if what == "value")
    width = left + right + 2 * edge + 16
    for k, what, polys, w in laid:
        x = edge if what == "name" else width - edge - w
        fills += [p + [x, -k * pitch] for p in polys]
    top, low = high + 9.0, -(len(rows) - 1) * pitch - 9.0
    strokes = [(np.array([[0, top], [width, top], [width, low], [0, low], [0, top]]), 2.2)]
    strokes += [(np.array([[0, -k * pitch - 6.5], [width, -k * pitch - 6.5]]), 1.0) for k in range(len(rows) - 1)]
    return fills, strokes


def draw(name, data, text_shapes):
    if name == "plate":
        return plate(data or [("ENGINE", "BSEP-SIM")], text_shapes)
    return dict(streams=streams, band=band, bridge=bridge, contour=contour, rosette=rosette)[name]()


def plate_rows(cfg):
    """[(name, value)] of the data plate, from the design file: what was asked for, not what was measured."""
    op, ch, out = cfg.operating, cfg.chamber, [("ENGINE", str(cfg.name).replace("_", " ").upper()[:18])]
    fuel = getattr(op, "fuel", None)
    thrust = getattr(ch, "thrust", None)
    if thrust:
        out.append(("THRUST", f"{thrust / 1e3:g} kN"))
    out.append(("CHAMBER", f"{op.pc / 1e5:g} bar"))
    if getattr(op, "of", None):
        out.append(("O/F", f"{op.of:g}"))
    if isinstance(fuel, str):
        out.append(("FUEL", fuel.upper()[:12]))
    if getattr(ch, "eps", None):
        out.append(("AREA RATIO", f"{ch.eps:g}"))
    return out
