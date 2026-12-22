# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw the wiki's labelled diagrams in docs/img/diagrams/. Run from the repository root.

    python docs/tools/diagrams.py [NAME ...]

The engine, the channel and the injector element are drawn to scale from the demo engine, so run `bsep run configs/demo_3kN_40bar.yaml` and
`bsep injector configs/demo_3kN_40bar.yaml` first. Every colour is one of the app's variables, so a diagram follows the page into dark mode.
Links are written as `page.md` from docs/, and the build turns them into addresses and checks them."""
import csv
import json
import math
import sys
from pathlib import Path

import app_style

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "img" / "diagrams"
RUN = ROOT / "runs" / "demo_3kN_40bar"
T = app_style.tokens()


def v(name):
    """A colour of the app, with its light value for a viewer that has no variables."""
    val = T[name]
    while val.startswith("var("):
        val = T[val[6:-1]]
    return f"var(--{name},{val})"


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.b, self.title = w, h, [], title

    def add(self, s):
        self.b.append(s)
        return self

    def path(self, d, fill="none", stroke="none", w=1.0, dash="", op=1.0, extra=""):
        return self.add(f'<path d="{d}" style="fill:{v(fill) if fill in T else fill};stroke:{v(stroke) if stroke in T else stroke};stroke-width:{w:g}'
                        + (f";stroke-dasharray:{dash}" if dash else "") + (f";opacity:{op:g}" if op != 1 else "") + f'"{extra}/>')

    def line(self, x1, y1, x2, y2, stroke="ink2", w=1.0, dash="", extra=""):
        return self.path(f"M{x1:.1f},{y1:.1f}L{x2:.1f},{y2:.1f}", stroke=stroke, w=w, dash=dash, extra=extra)

    def rect(self, x, y, w, h, fill="surf", stroke="card-line", sw=1.0, op=1.0):
        return self.path(f"M{x:.1f},{y:.1f}h{w:.1f}v{h:.1f}h{-w:.1f}Z", fill, stroke, sw, op=op)

    def circle(self, x, y, r, fill="surf", stroke="ink", sw=1.0):
        return self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:g}" style="fill:{v(fill) if fill in T else fill};stroke:{v(stroke) if stroke in T else stroke};stroke-width:{sw:g}"/>')

    def text(self, x, y, s, fill="ink", size=12, anchor="start", weight=400, link=None):
        s = s.replace("&", "&amp;").replace("<", "&lt;") if "<tspan" not in s else s
        t = f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" style="fill:{v(fill)};font-size:{size:g}px;font-weight:{weight}">{s}</text>'
        return self.add(f'<a href="{link}">{t}</a>' if link else t)

    def dim(self, x1, y1, x2, y2, stroke="ink2"):
        """A dimension line with an arrow head at each end."""
        a, r = math.atan2(y2 - y1, x2 - x1), 6
        self.line(x1, y1, x2, y2, stroke)
        for x, y, s in ((x1, y1, 1), (x2, y2, -1)):
            p = [(x + s * r * math.cos(a + k), y + s * r * math.sin(a + k)) for k in (0.32, -0.32)]
            self.path(f"M{x:.1f},{y:.1f}L{p[0][0]:.1f},{p[0][1]:.1f}L{p[1][0]:.1f},{p[1][1]:.1f}Z", stroke)
        return self

    def icon(self, x, y, name, colour, size=16):
        return self.add(f'<g transform="translate({x:.1f} {y:.1f}) scale({size / 16:g})"><path d="{app_style.icons()[name]}" style="fill:none;stroke:{v(colour)};'
                        'stroke-width:1.3;stroke-linecap:round;stroke-linejoin:round"/></g>')

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{name}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" font-family="Helvetica Neue,Arial,sans-serif">'
                                         f'<title>{self.title}</title>\n' + "\n".join(self.b) + "\n</svg>\n", encoding="utf-8")


def sub(a, b):
    return f'{a}<tspan style="font-size:.78em" dy=".28em">{b}</tspan><tspan dy="-.22em">&#8203;</tspan>'


def contour():
    with open(RUN / "contour.csv", encoding="utf-8", newline="") as f:
        rows = [[float(c) for c in r] for r in list(csv.reader(f))[1:]]
    return [(r[0] * 1e3, r[1] * 1e3) for r in rows]


def curve(pts):
    return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def engine(s, x0, y0, k, wall=(0.8, 1.6, 1.5)):
    """The demo engine in section to scale: gas, liner, coolant channel and outer wall. Returns the map from mm to the drawing."""
    c = contour()
    X, Y = lambda x: x0 + (x - c[0][0]) * k, lambda r: y0 - r * k
    t = [sum(wall[:i]) for i in range(4)]
    for sg in (1, -1):
        for i, fill in ((0, "metal"), (1, "fluid"), (2, "metal")):
            a = [(X(x), Y(sg * (r + t[i]))) for x, r in c]
            b = [(X(x), Y(sg * (r + t[i + 1]))) for x, r in reversed(c)]
            s.path(curve(a + b) + "Z", fill, "ink2", 0.6)
    return X, Y, c


# ---- theory: where each model applies ----

def engine_map():
    s = Svg(860, 372, "Where each model applies on the engine")
    k, y0 = 1.62, 186
    X, Y, c = engine(s, 226, y0, k)
    xi, xe = X(c[0][0]), X(c[-1][0])
    r = c[0][1] * k
    s.path(curve([(X(x), Y(q)) for x, q in c]) + "L" + "L".join(f"{X(x):.1f},{Y(-q):.1f}" for x, q in reversed(c)) + "Z", "a-combustion", op=0.13)
    s.rect(xi - 22, y0 - r - 7, 22, 2 * r + 14, "metal", "ink2", 0.8)
    for i in range(-2, 3):
        s.path(f"M{xi:.1f},{y0 + i * 18:.1f}l20,-6v12Z", "a-injector", op=0.55)
    s.line(xi - 40, y0, xe + 60, y0, "axis", 1, "10 4 2 4")
    s.path(f"M{xe:.1f},{Y(-c[-1][1]) - 5:.1f}l74,12M{xe:.1f},{Y(c[-1][1]) + 5:.1f}l74,-12", stroke="a-combustion", w=1, dash="4 4")

    def label(x, y, stage, title, items, to, side):
        """title with its models under it, and a leader from the block to the point `to`."""
        name = {i: (n, ic) for i, n, _, ic in app_style.stages()}[stage]
        a = f"a-{stage}"
        s.icon(x, y - 12, name[1], a, 15)
        s.text(x + 20, y, title, a, 12.5, weight=600)
        for i, (t, link) in enumerate(items):
            s.text(x + 20, y + 17 + i * 16, t, "a-nozzle", 11.5, link=link)
        yb = y + 6 + len(items) * 16 + 4 if side == "top" else y - 17
        s.path(f"M{x + 7:.1f},{yb:.1f}L{x + 7:.1f},{(yb + to[1]) / 2:.1f}L{to[0]:.1f},{to[1]:.1f}" if x + 7 != to[0] else f"M{x + 7:.1f},{yb:.1f}V{to[1]:.1f}", stroke=a, w=1.1)
        s.circle(to[0], to[1], 3, a, "surf", 1)
    m = "models/"
    yw = lambda x, off: Y(min(c, key=lambda p: abs(p[0] - x))[1] + off)
    label(12, 34, "injector", "Injector", [("Swirl elements", m + "injector-swirl.md"), ("Chug and acoustics", m + "stability.md")], (xi - 11, y0 - r - 1), "top")
    label(196, 34, "combustion", "Gas", [("Ideal performance", m + "thermochem-cea.md"), ("Propellants", m + "propellants.md")], (X(-150), y0 - 22), "top")
    label(368, 34, "cooling", "Heat from the gas", [("Bartz", m + "heat-gas-side.md"), ("Integral boundary layer", m + "heat-gas-integral.md"), ("Radiation", m + "heat-radiation.md")], (X(-60), yw(-60, 0)), "top")
    label(560, 34, "nozzle", "Nozzle", [("Throat flow", m + "nozzle-discharge.md"), ("Bell shape", m + "nozzle-moc.md"), ("Separation", m + "nozzle-separation.md")], (X(22), yw(22, 0) + 4), "top")
    label(700, 34, "nozzle", "Exhaust", [("Delivered losses", m + "nozzle-losses.md"), ("2-D flow", m + "fast-cfd.md")], (xe + 32, y0 - 14), "top")
    label(12, 318, "vehicle", "Vehicle", [("Flight", m + "flight.md")], (xi - 34, y0 + 4), "bottom")
    label(196, 318, "cooling", "Coolant in the jacket", [("Cooling march", m + "regen-cooling.md"), ("Boiling limit", m + "heat-boiling.md"), ("Start and stop", m + "transient-regen.md")], (X(-120), 2 * y0 - yw(-120, 1.6)), "bottom")
    label(400, 318, "structure", "Wall", [("Stress and life", m + "structures-chamber.md"), ("Proof, burst, buckling", m + "structures-survival.md")], (X(-25), 2 * y0 - yw(-25, 0.4)), "bottom")
    label(610, 318, "make", "Built part", [("Mass and volumes", m + "mass-volumes.md"), ("Contour and channels", m + "geometry-export.md")], (X(38), 2 * y0 - yw(38, 3.2)), "bottom")
    s.save("engine-map")


# ---- guide: which stage uses which ----

def stage_links():
    st = [x for x in app_style.stages() if x[1]]
    deps = app_style.links()
    c, x0, y0 = 46, 172, 16
    s = Svg(x0 + c * 10 + 16, y0 + 34 * 10 + 14, "Which stages use the results of which")
    h = 34
    for i, (a, n, name, ic) in enumerate(st):
        y = y0 + i * h
        s.rect(x0, y, c * 10, h, "head" if i % 2 else "surf", "td-line", 1)
        s.icon(8, y + 9, ic, f"a-{a}")
        s.text(30, y + 21, f"{n} {name}", f"a-{a}", 12.5, weight=600)
    for i, (a, n, name, ic) in enumerate(st):
        y, x = y0 + i * h, x0 + i * c
        s.rect(x, y, c, h, f"a-{a}", f"a-{a}", 1)
        s.add(f'<g transform="translate({x + c / 2 - 8:.1f} {y + h / 2 - 8:.1f})"><path d="{app_style.icons()[ic]}" style="fill:none;stroke:{v("surf")};stroke-width:1.4;stroke-linecap:round;stroke-linejoin:round"/></g>')
        for j, (b, *_) in enumerate(st):
            if b in deps[a]:
                xx = x0 + j * c + c / 2
                s.path(f"M{x + c:.1f},{y + h / 2:.1f}H{xx:.1f}", stroke=f"a-{a}", w=1.4)
        for j, (b, *_) in enumerate(st):
            if b in deps[a]:
                xx = x0 + j * c + c / 2
                s.path(f"M{xx:.1f},{y + h / 2:.1f}V{y0 + j * h - 5:.1f}", stroke=f"a-{a}", w=1, dash="2 3", op=0.55)
    for i, (a, *_ ) in enumerate(st):
        for j, (b, *_) in enumerate(st):
            if b in deps[a]:
                s.circle(x0 + j * c + c / 2, y0 + i * h + h / 2, 5, f"a-{a}", "surf", 1.5)
    s.save("stage-links")


# ---- guide, nozzle: what the inputs mean ----

def nozzle_inputs():
    s = Svg(830, 392, "The inputs of the nozzle stage on the demo engine")
    k, y0 = 2.35, 196
    c = contour()
    X, Y = lambda x: 84 + (x - c[0][0]) * k, lambda r: y0 - r * k
    gas = curve([(X(x), Y(r)) for x, r in c]) + "L" + "L".join(f"{X(x):.1f},{Y(-r):.1f}" for x, r in reversed(c)) + "Z"
    s.path(gas, "head", "ink", 1.6)
    ch = [p for p in c if p[0] <= 0]
    s.path(curve([(X(x), Y(r)) for x, r in ch]) + "L" + "L".join(f"{X(x):.1f},{Y(-r):.1f}" for x, r in reversed(ch)) + "Z", "a-nozzle", op=0.13)
    xi, xt, xe, rt, re, rc = X(c[0][0]), X(0), X(c[-1][0]), 12.6055, c[-1][1], c[0][1]
    s.line(xi - 18, y0, xe + 24, y0, "axis", 1, "10 4 2 4")
    s.line(xt, Y(rt), xt, Y(-rt), "ink2", 1, "4 3")
    # chamber and exit
    s.dim(xi + 34, Y(rc), xi + 34, Y(-rc))
    s.text(xi + 42, y0 - 34, "chamber area", "ink", 12)
    s.text(xi + 42, y0 - 18, "Contraction × throat area", "a-nozzle", 12, weight=600)
    s.dim(xe + 16, Y(re), xe + 16, Y(-re))
    s.line(xe, Y(re), xe + 22, Y(re)), s.line(xe, Y(-re), xe + 22, Y(-re))
    s.text(xe + 24, y0 - 8, "exit area", "ink", 12)
    s.text(xe + 24, y0 + 9, "ε × throat", "a-nozzle", 12, weight=600)
    s.text(xi + 150, y0 + 28, sub("L* = shaded volume / A", "t"), "a-nozzle", 12, weight=600)
    # throat
    s.path(f"M{xt:.1f},{Y(-rt) + 2:.1f}V{y0 + 108}", stroke="ink2", w=1)
    s.text(xt, y0 + 122, sub("throat Ø", "t"), "ink", 12, "middle")
    s.text(xt, y0 + 138, "from the thrust", "ink3", 11.5, "middle")
    # angles, each at its own point of the wall
    def slope(x):
        i = min(range(1, len(c) - 1), key=lambda j: abs(c[j][0] - x))
        return c[i], math.atan2(c[i + 1][1] - c[i - 1][1], c[i + 1][0] - c[i - 1][0])
    pt = max((p for p in ((x, slope(x)[1]) for x, _ in c if 0 < x < 20)), key=lambda q: q[1])
    for x, name, lx, ly, sg, L in ((-22.0, "Convergent angle", -74, -118, -1, 58), (pt[0], "Bell start angle", 6, -132, 1, 66), (c[-3][0], "Bell exit angle", 6, -124, 1, 58)):
        (px, pr), a = slope(x)
        a = abs(a)
        ax, ay = X(px), Y(pr)
        d = -sg
        s.line(ax, ay, ax + sg * L, ay, "a-nozzle", 1, "4 3")
        s.line(ax, ay, ax + sg * L * math.cos(a), ay - L * math.sin(a), "a-nozzle", 1.4)
        q = L * 0.78
        s.path(f"M{ax + sg * q:.1f},{ay:.1f}A{q:.1f},{q:.1f} 0 0 {0 if sg > 0 else 1} {ax + sg * q * math.cos(a):.1f},{ay - q * math.sin(a):.1f}", stroke="a-nozzle", w=1.4)
        s.text(ax + lx, y0 + ly, name, "a-nozzle", 12, "middle" if x < 0 else "start", 600)
        s.line(ax + lx + (0 if x < 0 else 30), y0 + ly + 5, ax + sg * q * math.cos(a / 2), ay - q * math.sin(a / 2) - 2, "a-nozzle", 0.8)
        del d
    # bell length
    yb = y0 + 160
    s.line(xt, y0 + 144, xt, yb + 6), s.line(xe, Y(-re) + 3, xe, yb + 6)
    s.dim(xt, yb, xe, yb)
    s.text((xt + xe) / 2, yb + 18, "Bell length", "a-nozzle", 12, "middle", 600)
    s.text((xt + xe) / 2, yb + 33, "fraction of a 15° cone", "ink3", 11.5, "middle")
    s.dim(xi, yb, xt - 4, yb)
    s.text((xi + xt) / 2, yb + 18, "chamber length, solved from L* and the contraction", "ink", 12, "middle")
    s.save("nozzle-inputs")


# ---- guide, injector: one element ----

def injector_element():
    d = json.loads((ROOT / "runs" / "demo_3kN_40bar_injector.json").read_text(encoding="utf-8"))
    o, f = next(iter(d.values()))["resized"]          # keyed by element count
    tp = 0.5
    k, y0, xe = 26.0, 176, 330
    s = Svg(800, 384, "One injector element of the demo engine")
    Ro, Rf, co, cf = o["R_n_mm"], f["R_n_mm"], o["air_core_r_mm"], f["air_core_r_mm"]
    x1, xf, W = xe - o["l_n_mm"] * k, xe - 5.0 * k, 1.1
    for sg in (1, -1):
        Y = lambda r, sg=sg: y0 - sg * r * k
        s.path(f"M{xf:.1f},{Y(Rf):.1f}H{xe:.1f}V{Y(Rf + W):.1f}H{xf - 14:.1f}V{Y(Ro + tp):.1f}H{xf:.1f}Z", "metal", "ink2", 0.8)
        s.path(f"M{x1:.1f},{Y(Ro):.1f}H{xe:.1f}V{Y(Ro + tp):.1f}H{x1:.1f}Z", "metal", "ink2", 0.8)
        s.path(f"M{x1:.1f},{Y(Ro):.1f}H{xe:.1f}V{Y(co):.1f}H{x1:.1f}Z", "s1", op=0.75)
        s.path(f"M{xf:.1f},{Y(Rf):.1f}H{xe:.1f}V{Y(cf):.1f}H{xf:.1f}Z", "s2", op=0.75)
        for r0, h, cone, col, L in ((Ro, o["film_mm"], o["full_cone_deg"], "s1", 78), (Rf, f["film_mm"], f["full_cone_deg"], "s2", 70)):
            a = math.radians(cone / 2)
            dx, dy = L * math.cos(a), sg * L * math.sin(a)
            s.path(f"M{xe:.1f},{Y(r0):.1f}l{dx:.1f},{-dy:.1f}l{h * k * 0.9 * math.sin(a):.1f},{sg * h * k * 0.9 * math.cos(a):.1f}L{xe:.1f},{Y(r0 - h):.1f}Z", col, op=0.45)
    s.path(f"M{x1 - 12:.1f},{y0 - (Ro + tp) * k:.1f}h12V{y0 + (Ro + tp) * k:.1f}h-12Z", "metal", "ink2", 0.8)
    s.circle(x1 + o["r_in_mm"] * k, y0, 0.1, "surf", "none")
    for r, rin, x, col in ((o["R_in_mm"] - 0.0, o["r_in_mm"], x1 + 1.15 * o["r_in_mm"] * k, "s1"), (Rf, f["r_in_mm"], xf + 1.15 * f["r_in_mm"] * k, "s2")):
        yy = y0 - (r - rin) * k
        s.circle(x, yy, rin * k, "surf", col, 1.6)
        s.add(f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="2.4" style="fill:{v(col)}"/>')
    s.line(x1 - 30, y0, xe + 108, y0, "axis", 1, "10 4 2 4")
    # labels, left block
    s.text(16, 30, "Fuel inlets", "ink", 12, weight=600), s.text(16, 46, f"3 holes, Ø {2 * f['r_in_mm']:.2f} mm", "ink2", 11.5)
    s.path(f"M96,34H{xf + 1.15 * f['r_in_mm'] * k:.1f}V{y0 - (Rf - f['r_in_mm']) * k - f['r_in_mm'] * k - 2:.1f}", stroke="ink2")
    s.text(16, 322, "LOx inlets", "ink", 12, weight=600), s.text(16, 338, f"2 holes, Ø {2 * o['r_in_mm']:.2f} mm", "ink2", 11.5)
    s.path(f"M50,308V{y0 + 30:.1f}L{x1 + 0.35 * o['r_in_mm'] * k:.1f},{y0 - (Ro - 1.7 * o['r_in_mm']) * k:.1f}", stroke="ink2")
    s.text(16, y0 - 96, "LOx post wall", "a-injector", 12, weight=600), s.text(16, y0 - 80, "0.50 mm, an input", "ink2", 11.5)
    s.path(f"M60,{y0 - 74}V{y0 - 74 + 8:.1f}L{x1 + 40:.1f},{y0 - (Ro + tp / 2) * k:.1f}", stroke="ink2")
    s.text(150, 322, "Air core", "ink", 12, weight=600), s.text(150, 338, f"radius {co:.2f} mm inside the LOx film", "ink2", 11.5)
    s.line(172, 308, 172, y0 + 16), s.circle(172, y0 + 16, 2.4, "ink2", "none")
    # right block
    xr = 470
    s.text(xr, 36, "Fuel sheet", "ink", 12, weight=600), s.text(xr, 52, f"cone {f['full_cone_deg']:.1f}°, film {f['film_mm']:.2f} mm", "ink2", 11.5)
    s.line(xr - 6, 34, xe + 34, y0 - (Rf + 1.9) * k + 4)
    s.text(xr, 82, "LOx sheet", "ink", 12, weight=600), s.text(xr, 98, f"cone {o['full_cone_deg']:.1f}°, film {o['film_mm']:.2f} mm", "ink2", 11.5)
    s.line(xr - 6, 80, xe + 33, y0 - (Ro + 1.8) * k)
    # end view, looking along the element at the fuel inlets
    cx, cy, q = 668, 224, 20.0
    body = Rf + W
    s.text(cx, 374, "Section through the fuel inlets", "ink", 12, "middle", 600)
    s.circle(cx, cy, (Rf + W) * q, "metal", "ink2", 0.8)
    s.circle(cx, cy, Rf * q, "s2", "ink2", 0.8)
    for i in range(3):
        a = i * 120
        ri = f["r_in_mm"] * q
        s.add(f'<g transform="rotate({a} {cx} {cy})"><path d="M{cx:.1f},{cy - Rf * q:.1f}H{cx + math.sqrt(body**2 - Rf**2) * q:.1f}A{body * q:.1f},{body * q:.1f} 0 0 1 {cx + math.sqrt(body**2 - (Rf - 2 * f["r_in_mm"])**2) * q:.1f},{cy - Rf * q + 2 * ri:.1f}H{cx + math.sqrt(max(Rf**2 - (Rf - 2 * f["r_in_mm"])**2, 0)) * q:.1f}" style="fill:{v("s2")};stroke:{v("ink2")};stroke-width:.8"/>'
              f'<path d="M{cx + (Rf + W) * q + 20:.1f},{cy - Rf * q + ri:.1f}h-15m5,-4l-5,4l5,4" style="fill:none;stroke:{v("ink")};stroke-width:1.2"/></g>')
    s.circle(cx, cy, cf * q, "surf", "ink2", 0.8)
    s.circle(cx, cy, (Ro + tp) * q, "metal", "ink2", 0.8)
    s.circle(cx, cy, Ro * q, "s1", "ink2", 0.8)
    s.circle(cx, cy, co * q, "surf", "ink2", 0.8)
    s.text(cx, cy + 4, "air core", "ink2", 11.5, "middle")
    s.save("injector-element")


# ---- guide, cooling: one channel ----

def cooling_channel():
    s = Svg(800, 300, "One cooling channel at the throat of the demo engine")
    rt, w, h, tw, tc, n, hx = 12.6055, 1.4, 1.4, 0.8, 1.5, 24, math.radians(30)
    k = 62.0
    pitch = 2 * math.pi * (rt + tw) / n
    wa = w                                 # the width is given around the circumference, and this section is square to the engine axis
    x0, yg = 210, 236
    L = 1.5 * pitch * k
    y = lambda r: yg - r * k
    s.rect(x0, y(tw + h + tc), L, (tw + h + tc) * k, "metal", "ink2", 1)
    xs = [x0 + (0.42 + i) * pitch * k for i in range(2)]
    for x in xs:
        xe = min(x + wa * k / 2, x0 + L)
        s.path(f"M{x - wa * k / 2:.1f},{y(tw):.1f}H{xe:.1f}V{y(tw + h):.1f}H{x - wa * k / 2:.1f}Z", "fluid", "ink2", 1)
    s.rect(x0, yg, L, 5, "warn-fill", "ink2", 0.6)
    s.path(f"M{x0},{yg + 5}h{L:.1f}v40h{-L:.1f}Z", "a-combustion", op=0.16)
    s.text(x0 + L / 2, yg + 32, "combustion gas", "a-combustion", 12, "middle", 600)
    x = xs[0]
    s.text(x, y(tw + h / 2) + 4, "coolant", "ink", 12, "middle", 600)
    s.dim(x0 - 12, y(tw), x0 - 12, y(0)), s.text(x0 - 22, y(tw / 2) - 2, "Liner thickness", "a-cooling", 12, "end", 600), s.text(x0 - 22, y(tw / 2) + 14, "0.8 mm", "ink2", 11.5, "end")
    s.dim(x0 - 12, y(tw + h), x0 - 12, y(tw)), s.text(x0 - 22, y(tw + h / 2) - 2, "Height", "a-cooling", 12, "end", 600), s.text(x0 - 22, y(tw + h / 2) + 14, "1.4 mm", "ink2", 11.5, "end")
    for r in (0, tw, tw + h):
        s.line(x0 - 18, y(r), x0, y(r))
    s.dim(x - wa * k / 2, y(tw + h) - 12, x + wa * k / 2, y(tw + h) - 12)
    s.text(x, y(tw + h) - 36, "Width", "a-cooling", 12, "middle", 600), s.text(x, y(tw + h) - 20, f"1.4 mm, {w * math.cos(hx):.2f} mm across the flow", "ink2", 11.5, "middle")
    xr = xs[0] + wa * k / 2
    s.dim(xr, y(tw + h * 0.28), xs[1] - wa * k / 2, y(tw + h * 0.28)), s.text((xr + xs[1] - wa * k / 2) / 2, y(tw + h * 0.28) - 8, "rib", "ink", 12, "middle")
    q = x0 + L + 16
    for ya, yt, a, b in ((y(tw + h + tc / 2), 40, "Closeout", "1.5 mm, from the Structure stage"), (y(0.03), 172, "Hot wall", "the peak temperature is on this face"), (yg + 2.5, 230, "Silica layer", "25 µm, not to scale")):
        s.path(f"M{x0 + L - 8:.1f},{ya:.1f}L{q + 8:.1f},{yt - 4:.1f}", stroke="ink2")
        s.text(q + 12, yt, a, "a-cooling", 12, weight=600), s.text(q + 12, yt + 16, b, "ink2", 11.5)
    s.save("cooling-channel")


# ---- reference: files and commands ----

def files_flow():
    s = Svg(780, 262, "Files read and written by the commands")
    def box(x, y, w, title, rows, col="card-line", head="head"):
        h = 26 + 16 * len(rows) + 6
        s.rect(x, y, w, h, "surf", col), s.rect(x, y, w, 24, head, col)
        s.text(x + 9, y + 16, title, "ink", 12, weight=600)
        for i, r in enumerate(rows):
            s.text(x + 9, y + 41 + 16 * i, r, "ink2", 11.5)
        return h
    box(12, 92, 168, "Engine file", ["configs/NAME.yaml", "SI units", "saved by the app, too"])
    cmds = [("bsep run", "runs/NAME/", "summary.json, stations.csv, contour.csv, flags.txt, manifest.json"), ("bsep report", "runs/NAME_report/", "report.html, report.md and their data"),
            ("bsep injector", "runs/NAME_injector.json", "element sizes, chug screen"), ("bsep export", "runs/NAME_export/", "contour.csv, contour.dxf, channels_c0.csv for CAD")]
    for i, (c, f, d) in enumerate(cmds):
        y = 14 + i * 60
        s.path(f"M180,134H212V{y + 22:.1f}H238", stroke="ink2")
        s.path(f"M232,{y + 18:.1f}l8,4l-8,4Z", "ink2")
        s.rect(240, y + 6, 116, 32, "bt-lo", "bt-line")
        s.text(298, y + 26, c, "ink", 12, "middle", 600)
        s.path(f"M356,{y + 22:.1f}H384", stroke="ink2"), s.path(f"M380,{y + 18:.1f}l8,4l-8,4Z", "ink2")
        s.rect(388, y, 380, 44, "surf", "card-line")
        s.text(398, y + 18, f, "ink", 12, weight=600), s.text(398, y + 35, d, "ink2", 11.5)
    s.save("files-flow")


ALL = {"engine-map": engine_map, "stage-links": stage_links, "nozzle-inputs": nozzle_inputs, "injector-element": injector_element,
       "cooling-channel": cooling_channel, "files-flow": files_flow}

if __name__ == "__main__":
    for n in sys.argv[1:] or ALL:
        ALL[n]()
        print(n)
