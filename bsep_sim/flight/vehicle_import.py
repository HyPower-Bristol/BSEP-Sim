# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Airframe, dry mass and recovery devices from an OpenRocket (.ork) or RASAero II (.CDX1) file (docs/models/vehicle-import.md).

The motors in the file are not taken: the engine, its tanks and the launch block come from the flight config the airframe is put into
(`merge`). What has no counterpart in the flight model is left out and named in `notes`.

Formats, from the published OpenRocket 24.12 core sources: element names and SI units of its savers, axial position methods
(rocketcomponent/position/AxialMethod), roughness (ExternalComponent.Finish), profile shapes (Transition.Shape) and, for RASAero, the tag
names, inches, pounds and feet of file/rasaero. OpenRocket masses are rebuilt here from the material density and the shape of each part.
"""
from __future__ import annotations

import gzip
import io
import math
import re
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from xml.parsers import expat

import numpy as np

IN, FT, LB, MPH = 0.0254, 0.3048, 0.45359237, 0.44704
MAX_BYTES = 50_000_000
MAX_XML, MAX_ELEMENTS, MAX_DEPTH = 20_000_000, 300_000, 200      # a file comes from outside: unpacked size, parts and nesting it may have
FINISH = dict(rough=500e-6, roughunfinished=250e-6, unfinished=150e-6, normal=60e-6, smooth=20e-6, optimum=5e-6, polished=2e-6,
              finishpolished=0.5e-6, mirror=0.0)
RASAERO_FINISH = {"Smooth (Zero Roughness)": "mirror", "Polished": "finishpolished", "Sheet Metal": "optimum", "Smooth Paint": "optimum",
                  "Camouflage Paint": "smooth", "Rough Camouflage Paint": "normal", "Galvanized Metal": "unfinished", "Cast Iron (Very Rough)": "roughunfinished"}
FIN_VOLUME = dict(square=1.0, rounded=0.99, airfoil=0.85)           # OpenRocket FinSet.CrossSection, share of the full plate
PROFILE = dict(square="rectangular", rounded="rounded", airfoil="airfoil")
CLUSTER = {"single": 1, "double": 2, "3-row": 3, "4-row": 4, "3-ring": 3, "4-ring": 4, "5-ring": 5, "6-ring": 6, "3-star": 4, "4-star": 5,
           "5-star": 6, "6-star": 7, "9-grid": 9, "9-star": 9}
DEFAULT_CD = dict(parachute=0.8, streamer=0.6)                       # OpenRocket's value where the file says auto


@dataclass
class Stage:
    name: str
    parts: list = field(default_factory=list)       # (length, fore radius, aft radius), after the nose for the top stage
    fins: list = field(default_factory=list)        # config.Fins dicts with x_te, the root trailing edge from the nose tip
    lumps: list = field(default_factory=list)       # (mass, x_cg, i_axial, i_transverse about its own centre)
    recovery: list = field(default_factory=list)
    separation_delay: float = 0.0
    motor: str = ""
    x_aft: float = 0.0


@dataclass
class Imported:
    source: str
    name: str
    nose: dict
    roughness: float | None
    stages: list                                    # top stage first
    launch: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def dry(self, k=0):
        """(mass, x_cg, axial inertia, transverse inertia) of stage k without motors, or None when the file holds no masses."""
        return combine(self.stages[k].lumps) if self.stages[k].lumps else None


def combine(lumps):
    m = sum(l[0] for l in lumps)
    if m <= 0:
        return None
    x = sum(l[0] * l[1] for l in lumps) / m
    return m, x, sum(l[2] for l in lumps), sum(l[3] + l[0] * (l[1] - x) ** 2 for l in lumps)


def read(path) -> Imported:
    return loads(Path(path).read_bytes(), Path(path).name)


def _unpack(data):
    """The XML inside a zip or gzip file, or the data as given."""
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [i for i in z.infolist() if i.filename.lower().endswith(".ork")]
            if not names:
                raise ValueError("the zip file holds no rocket.ork")
            entry = next((i for i in names if i.filename.lower().endswith("rocket.ork")), names[0])
            with z.open(entry) as f:
                data = f.read(MAX_XML + 1)
    elif data[:2] == b"\x1f\x8b":
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as g:
            data = g.read(MAX_XML + 1)
    if len(data) > MAX_XML:
        raise ValueError(f"the design inside the file is larger than {MAX_XML // 1_000_000} MB")
    return data


def _screen(data):
    """Refuse document types and entities in any encoding, and files with too many or too deeply nested parts, before a tree is built."""
    p, depth, n = expat.ParserCreate(), 0, 0

    def no(*_):
        raise ValueError("files with a document type or entities are not read")

    def start(*_):
        nonlocal depth, n
        depth, n = depth + 1, n + 1
        if depth > MAX_DEPTH:
            raise ValueError(f"the parts of the file are nested more than {MAX_DEPTH} deep")
        if n > MAX_ELEMENTS:
            raise ValueError(f"the file has more than {MAX_ELEMENTS} elements")

    def end(*_):
        nonlocal depth
        depth -= 1
    p.StartDoctypeDeclHandler = p.EntityDeclHandler = no
    p.StartElementHandler, p.EndElementHandler = start, end
    p.Parse(data, True)


def loads(data: bytes, name: str = "") -> Imported:
    """Contents of a .ork (zip, gzip or plain XML) or .CDX1 file."""
    import xml.etree.ElementTree as ET
    if len(data) > MAX_BYTES:
        raise ValueError("the file is larger than 50 MB")
    try:
        data = _unpack(data)
    except (zipfile.BadZipFile, EOFError, OSError, zlib.error, NotImplementedError, RuntimeError) as e:
        raise ValueError(f"the file is damaged ({e})") from None
    try:
        _screen(data)
        root = ET.fromstring(data)
    except (ET.ParseError, expat.ExpatError, LookupError) as e:
        raise ValueError(f"{name or 'file'}: not an OpenRocket or RASAero file ({e})") from None
    reader = {"openrocket": _openrocket, "RASAeroDocument": _rasaero}.get(root.tag)
    if reader:
        try:
            return reader(root, name)
        except (ArithmeticError, LookupError, TypeError, AttributeError, RecursionError) as e:
            raise ValueError(f"{name or 'file'}: a part has a missing or impossible value ({type(e).__name__})") from None
    raise ValueError(f"{name or 'file'}: root element {root.tag!r} is neither openrocket nor RASAeroDocument")


# ---- OpenRocket ----------------------------------------------------------------------------------------------------------------

def _num(el, tag, default=None):
    t = el.findtext(tag)
    if t is None:
        return default
    m = re.search(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", t)
    return float(m.group()) if m else default


def _txt(el, tag, default=""):
    return (el.findtext(tag) or default).strip().lower()


def _density(el, tag="material"):
    m = el.find(tag)
    return float(m.get("density", 0.0)) if m is not None else 0.0


def _kids(el):
    s = el.find("subcomponents")
    return list(s) if s is not None else []


def _position(el, length, parent_length):
    """Front of a part from the front of its parent, m (AxialMethod: top, middle, bottom, positive aft)."""
    p = el.find("axialoffset")
    how = p.get("method", "top") if p is not None else None
    if p is None:
        p = el.find("position")
        how = p.get("type", "top") if p is not None else None
    if p is None:
        return 0.0
    v = float(p.text)
    return {"top": v, "absolute": v, "middle": v + 0.5 * (parent_length - length), "bottom": v + parent_length - length,
            "after": v + parent_length}.get(how.lower(), v)


def profile_radius(shape, k, x):
    """r / R of a nose or transition profile at x / L (Niskanen 2013 App. A, OpenRocket Transition.Shape)."""
    x = np.asarray(x, float)
    if shape == "ellipsoid":
        return np.sqrt(np.maximum(1 - (1 - x) ** 2, 0))
    if shape == "power":
        return x ** k
    if shape == "parabolic":
        return (2 * x - k * x * x) / (2 - k)
    if shape == "haack":
        th = np.arccos(np.clip(1 - 2 * x, -1, 1))
        return np.sqrt(np.maximum(th - np.sin(2 * th) / 2 + k * np.sin(th) ** 3, 0) / math.pi)
    return x


def _shell(length, r, thickness, rho):
    """Lump of a wall of revolution with the given outer radius r(x), thickness normal to the wall. None = solid."""
    x = np.linspace(0, length, 401)
    ro = np.asarray(r(x), float)
    if thickness is None:
        ri = np.zeros_like(ro)
    else:
        slope = np.gradient(ro, x) if length > 0 else 0 * ro
        ri = np.maximum(ro - thickness * np.sqrt(1 + np.minimum(slope ** 2, 1e4)), 0)
    a = rho * math.pi * (ro ** 2 - ri ** 2)
    m = float(np.trapezoid(a, x))
    if m <= 0:
        return 0.0, 0.5 * length, 0.0, 0.0
    c = float(np.trapezoid(a * x, x)) / m
    ia = float(np.trapezoid(0.5 * a * (ro ** 2 + ri ** 2), x))
    return m, c, ia, float(np.trapezoid(a * (0.25 * (ro ** 2 + ri ** 2) + (x - c) ** 2), x))


def _ring(ro, ri, length, rho, x0=0.0):
    m = rho * math.pi * max(ro ** 2 - ri ** 2, 0.0) * length
    return m, x0 + 0.5 * length, 0.5 * m * (ro ** 2 + ri ** 2), m * (3 * (ro ** 2 + ri ** 2) + length ** 2) / 12


def fin_planform(points):
    """(root chord, tip chord, semispan, sweep) of the trapezoid with the span, area and centroid of a fin outline. Root on y = 0."""
    p = np.asarray(points, float)
    s = float(p[:, 1].max())
    x0, x1 = float(p[0, 0]), float(p[-1, 0])
    q = np.vstack([p, p[:1]])
    cr_ = q[:-1, 0] * q[1:, 1] - q[1:, 0] * q[:-1, 1]
    A = 0.5 * cr_.sum()
    if abs(A) < 1e-12 or s <= 0:
        raise ValueError("a fin outline has no area")
    xc = float(((q[:-1, 0] + q[1:, 0]) * cr_).sum() / (6 * A)) - x0
    A, root = abs(A), x1 - x0
    tip = 2 * A / s - root
    if tip < 0:
        root, tip = 2 * A / s, 0.0
    sweep = (3 * xc * (root + tip) - root ** 2 - tip ** 2 - root * tip) / (root + 2 * tip)
    return root, tip, s, float(sweep)


class _Ork:
    def __init__(self, config):
        self.config, self.notes, self.finish = config, [], []

    def note(self, s):
        if s not in self.notes:
            self.notes.append(s)

    def for_config(self, el, tag):
        """The child block of the default motor configuration, or the element itself."""
        return next((c for c in el.findall(tag) if c.get("configid") == self.config), el)

    def wall(self, el, rho, r, length):
        """Lumps of a nose, tube or transition with its shoulders."""
        t = el.findtext("thickness") or "0"
        th = None if t.strip().lower() == "filled" else float(t)
        out = [_shell(length, r, th, rho)]
        for side in ("fore", "aft"):
            sl, sr, st = (_num(el, f"{side}shoulder{k}", 0.0) for k in ("length", "radius", "thickness"))
            if sl > 0 and sr > 0:
                x = -sl if side == "fore" else length
                out.append(_ring(sr, max(sr - st, 0.0), sl, rho, x))
                if _txt(el, f"{side}shouldercapped") == "true" and st > 0:
                    out.append(_ring(max(sr - st, 0.0), 0.0, st, rho, -sl if side == "fore" else length + sl - st))
        return out

    def own(self, el, parent):
        """(length, lumps from the front of the part) of a part that is not a nose, tube or transition of the body."""
        tag, rho = el.tag, _density(el)
        L = _num(el, "length", 0.0)
        if tag in ("tubecoupler", "innertube", "centeringring", "bulkhead", "engineblock"):
            ro = _num(el, "outerradius")
            ro = parent.get("ri", 0.0) if ro is None else ro
            if tag == "bulkhead":
                ri = 0.0
            elif el.find("innerradius") is not None:
                ri = _num(el, "innerradius")
                if ri is None:
                    ri = max([t for a, b, t in parent.get("tubes", []) if a <= parent["x"] <= b], default=0.0)
            else:
                ri = max(ro - _num(el, "thickness", 0.0), 0.0)
            self.ri, self.ro = ri, ro
            return L, [_ring(ro, ri, L, rho)]
        if tag == "launchlug":
            ro = _num(el, "radius", 0.0)
            return L, [_ring(ro, ro - _num(el, "thickness", 0.0), L, rho)]
        if tag == "railbutton":
            do, di, h, b, f, w = (_num(el, k, 0.0) for k in ("outerdiameter", "innerdiameter", "height", "baseheight", "flangeheight", "screwheight"))
            v = math.pi / 4 * (do ** 2 * (f + b) + di ** 2 * max(h - f - b, 0.0)) + 2 / 3 * math.pi * (do / 2) ** 2 * w
            return 0.0, [(rho * v, 0.0, 0.0, 0.0)]
        Lp, r = _num(el, "packedlength", 0.0), _num(el, "packedradius", 0.0)
        if tag == "masscomponent":
            m = _num(el, "mass", 0.0)
        elif tag == "parachute":
            m = math.pi / 4 * _num(el, "diameter", 0.0) ** 2 * rho
            line = _num(el, "linelength", _num(el, "diameter", 0.0))
            m += _num(el, "linecount", 0.0) * line * _density(el, "linematerial")
        elif tag == "streamer":
            m = _num(el, "striplength", 0.0) * _num(el, "stripwidth", 0.0) * rho
        elif tag == "shockcord":
            m = _num(el, "cordlength", 0.0) * rho
        else:
            self.note(f"{tag} left out")
            return None, []
        return Lp, [(m, 0.5 * Lp, 0.5 * m * r * r, m * (3 * r * r + Lp * Lp) / 12)]

    def fins(self, el, parent_length, r_body, x_parent):
        """(length, lumps, config.Fins dict or None)."""
        n = int(_num(el, "instancecount", _num(el, "fincount", 1)))
        t, sec = _num(el, "thickness", 0.0), _txt(el, "crosssection", "square")
        if el.tag == "trapezoidfinset":
            cr, ct, sw, s = (_num(el, k, 0.0) for k in ("rootchord", "tipchord", "sweeplength", "height"))
            pts, trap = [(0, 0), (sw, s), (sw + ct, s), (cr, 0)], (cr, ct, s, sw)
        elif el.tag == "ellipticalfinset":
            cr, s = _num(el, "rootchord", 0.0), _num(el, "height", 0.0)
            th = np.linspace(math.pi, 0, 61)
            pts = [(0.5 * cr * (1 + math.cos(a)), s * math.sin(a)) for a in th]
            trap = fin_planform(pts)
            self.note("elliptical fins replaced by the trapezoid of equal span, area and centroid")
        else:
            pts = [(float(p.get("x")), float(p.get("y"))) for p in el.find("finpoints")]
            cr = pts[-1][0] - pts[0][0]
            trap = fin_planform(pts)
            self.note("free-form fins replaced by the trapezoid of equal span, area and centroid")
        p = np.asarray(pts)
        q = np.vstack([p, p[:1]])
        c = q[:-1, 0] * q[1:, 1] - q[1:, 0] * q[:-1, 1]
        A = abs(c.sum()) / 2
        xc, yc = (abs(((q[:-1, k] + q[1:, k]) * c).sum()) / (6 * A) if A else 0.0 for k in (0, 1))
        rho = _density(el)
        m = n * A * t * FIN_VOLUME.get(sec, 1.0) * rho
        rad = r_body + yc
        lumps = [(m, xc, m * rad ** 2, 0.5 * m * rad ** 2 + m * cr ** 2 / 18)]
        th, tl = _num(el, "tabheight", 0.0), _num(el, "tablength", 0.0)
        if th > 0 and tl > 0:
            pos = next((e for e in el.findall("tabposition") if e.get("relativeto") in ("top", "middle", "bottom")), el.find("tabposition"))
            off, rel = (float(pos.text), pos.get("relativeto")) if pos is not None else (0.0, "center")
            x = {"top": 0, "front": 0, "middle": 0.5, "center": 0.5, "bottom": 1, "end": 1}.get(rel, 0) * (cr - tl) + off
            mt = n * th * tl * t * rho
            lumps.append((mt, x + tl / 2, mt * r_body ** 2, 0.5 * mt * r_body ** 2 + mt * tl ** 2 / 12))
        rf = _num(el, "filletradius", 0.0)
        if rf > 0 and r_body > 0:
            h = rf + r_body
            a, b = math.asin(rf / h), math.acos(rf / h)
            area = 2 * (math.tan(b) * rf ** 2 / 2 - b * rf ** 2 / 2 - a * r_body ** 2 / 2)
            mf = n * area * cr * _density(el, "filletmaterial")
            lumps.append((mf, cr / 2, mf * r_body ** 2, 0.5 * mf * r_body ** 2 + mf * cr ** 2 / 12))
        if abs(_num(el, "cant", 0.0)) > 1e-9:
            self.note("fin cant left out")
        x = x_parent + _position(el, cr, parent_length)
        out = None
        if n < 3:
            self.note(f"a set of {n} fin(s) left out of the aerodynamics (three or more needed)")
        else:
            root, tip, s, sweep = trap
            if sweep < 0:
                self.note("a forward-swept fin is taken with zero sweep")
            out = dict(n=n, root_chord=root, tip_chord=tip, semispan=s, sweep_x=max(sweep, 0.0), thickness=t, profile=PROFILE.get(sec, "rectangular"),
                       x_te=x + (pts[0][0] if el.tag == "freeformfinset" else 0.0) + root)
        return cr, lumps, out

    def device(self, el, stage):
        kind = el.tag
        c = self.for_config(el, "deploymentconfiguration")
        ev, name = _txt(c, "deployevent", "ejection"), (el.findtext("name") or kind).strip()
        cd = _num(el, "cd")
        if cd is None:
            cd = DEFAULT_CD[kind]
            self.note(f"{name}: drag coefficient set to automatic in the file, {cd:g} used")
        d = _num(el, "diameter", 0.0) if kind == "parachute" else math.sqrt(4 / math.pi * _num(el, "striplength", 0.0) * _num(el, "stripwidth", 0.0))
        if ev in ("never", "launch") or d <= 0:
            self.note(f"{name} left out (event {ev})")
            return
        event = ev if ev in ("apogee", "altitude") else "separation" if ev == "lowerstageseparation" else "apogee"
        if ev == "ejection":
            self.note(f"{name}: opened by the motor ejection charge in the file, taken at apogee")
        stage.recovery.append(dict(name=name, diameter=d, cd=cd, event=event, altitude=_num(c, "deployaltitude", 0.0) if event == "altitude" else 0.0,
                                   delay=_num(c, "deploydelay", 0.0)))

    def subtree(self, el, x, length, own, ctx, stage):
        """Lumps of a part and everything inside it, from the nose tip, with the overrides of the file applied. x = front of the part."""
        n = max(int(_num(el, "instancecount", 1)), 1) if el.tag not in ("trapezoidfinset", "ellipticalfinset", "freeformfinset") else 1
        shift = 0.5 * (n - 1) * _num(el, "instanceseparation", 0.0)
        k = CLUSTER.get(_txt(el, "clusterconfiguration", "single"))
        if k is None:
            k = 1
            self.note("an unknown motor cluster is taken as one tube")
        mult = n * k
        mine = [(l[0] * mult, x + l[1] + shift, l[2] * mult, l[3] * mult) for l in own]
        if el.find("motormount") is not None:
            mm = el.find("motormount")
            mo = next((m for m in mm.findall("motor") if m.get("configid") == self.config), mm.find("motor"))
            if mo is not None:
                stage.motor = ", ".join(a for a in (stage.motor, f"{(mo.findtext('designation') or '').strip()}" + (f" x{k}" if k > 1 else "")) if a)
        kids = []
        tubes = []
        for c in _kids(el):
            if c.tag == "innertube":
                Lc, ro = _num(c, "length", 0.0), _num(c, "outerradius")
                x0 = _position(c, Lc, length)
                tubes.append((x0, x0 + Lc, ro or 0.0))
        for c in _kids(el):
            if c.tag in ("podset", "parallelstage"):
                self.note(f"{c.tag} left out")
                continue
            if c.tag == "tubefinset":
                self.note("tube fins left out")
                continue
            if c.tag in ("trapezoidfinset", "ellipticalfinset", "freeformfinset"):
                Lc, lumps, fin = self.fins(c, length, ctx.get("ro", 0.0), x)
                if fin:
                    stage.fins.append(fin)
                kids += self.subtree(c, x + _position(c, Lc, length), Lc, lumps, {}, stage)
                continue
            if c.tag in ("parachute", "streamer"):
                self.device(c, stage)
            Lc = _num(c, "length", _num(c, "packedlength", 0.0)) or 0.0
            xc = _position(c, Lc, length)
            self.ri = self.ro = 0.0
            L2, lumps = self.own(c, dict(ri=ctx.get("ri", 0.0), tubes=tubes, x=xc + Lc / 2))
            if L2 is None:
                continue
            kids += self.subtree(c, x + xc, Lc, lumps, dict(ri=self.ri, ro=self.ro), stage)
        if k > 1:
            kids = [(l[0] * k, l[1], l[2] * k, l[3] * k) for l in kids]
        return self.override(el, mine, kids, x)

    def override(self, el, mine, kids, x):
        old = _txt(el, "overridesubcomponents")
        if el.find("overridecd") is not None:
            self.note("a drag coefficient override is left out")
        m, cg = _num(el, "overridemass"), _num(el, "overridecg")
        sub_m, sub_c = (_txt(el, f"overridesubcomponents{s}", old) == "true" for s in ("mass", "cg"))

        def scale(ls, total):
            s = sum(l[0] for l in ls)
            return [tuple([l[0] * total / s, l[1], l[2] * total / s, l[3] * total / s]) for l in ls] if s > 0 else [(total, x, 0.0, 0.0)]

        def move(ls, to):
            c = combine(ls)
            return ls if c is None else [(l[0], l[1] + to - c[1], l[2], l[3]) for l in ls]
        if m is not None and not sub_m:
            mine = scale(mine, m)
        if cg is not None and not sub_c:
            mine = move(mine, x + cg)
        out = mine + kids
        if m is not None and sub_m:
            out = scale(out, m)
        if cg is not None and sub_c:
            out = move(out, x + cg)
        return out


def _openrocket(root, name):
    rk = root.find("rocket")
    if rk is None:
        raise ValueError("the file holds no rocket")
    confs = rk.findall("motorconfiguration")
    conf = next((c for c in confs if c.get("default") == "true"), confs[0] if confs else None)
    W = _Ork(conf.get("configid") if conf is not None else None)
    stages, nose, x, r_prev = [], None, 0.0, None
    for sel in [s for s in _kids(rk) if s.tag == "stage"]:
        st = Stage((sel.findtext("name") or f"stage {len(stages) + 1}").strip())
        sc = W.for_config(sel, "separationconfiguration")
        ev = _txt(sc, "separationevent")
        if stages:
            st.separation_delay = _num(sc, "separationdelay", 0.0)
            if ev not in ("", "burnout", "upperignition", "ejection"):
                W.note(f"{st.name}: separation event {ev} taken as burnout")
        lumps, x_stage = [], x
        for c in _kids(sel):
            if c.tag not in ("nosecone", "bodytube", "transition"):
                W.note(f"{c.tag} left out")
                continue
            L = _num(c, "length", 0.0)
            if c.tag == "bodytube":
                r1 = _num(c, "radius")
                r1 = r_prev if r1 is None else r1
                r0, prof = r1, (lambda s, r=r1: np.full_like(np.asarray(s, float), r))
            else:
                r1 = _num(c, "aftradius")
                r0 = 0.0 if c.tag == "nosecone" else _num(c, "foreradius")
                r0 = r_prev if r0 is None else r0
                r1 = r0 if r1 is None else r1
                shape = {"conical": "cone", "ogive": "tangent_ogive"}.get(_txt(c, "shape", "ogive"), _txt(c, "shape"))
                k = _num(c, "shapeparameter", {"haack": 0.0, "power": 0.5}.get(shape, 1.0))
                if c.tag == "nosecone":
                    if nose is not None:
                        W.note("a second nose cone left out")
                        continue
                    if _txt(c, "isflipped") == "true":
                        raise ValueError("a flipped nose cone cannot be used as the nose")
                    if not r1 or r1 <= 0 or L <= 0:
                        raise ValueError("the nose cone needs a length and an aft radius above zero")
                    if shape == "tangent_ogive" and k < 0.999:
                        W.note("secant ogive nose taken as a tangent ogive")
                    nose = dict(nose_shape=shape, nose_length=L, radius=r1, nose_parameter=k if shape in ("haack", "power", "parabolic") else None)
                    if shape == "tangent_ogive":
                        rt = (r1 ** 2 + L ** 2) / (2 * r1)
                        prof = lambda s, rt=rt, L=L, R=r1: np.sqrt(np.maximum(rt ** 2 - (L - s) ** 2, 0)) + R - rt
                    else:
                        prof = lambda s, sh=shape, k=k, L=L, R=r1: R * profile_radius(sh, k, np.asarray(s) / L)
                else:
                    if shape != "cone":
                        W.note("curved transitions taken as cones")
                    prof = lambda s, a=r0, b=r1, L=L: a + (b - a) * np.asarray(s) / L
            if nose is None:
                raise ValueError("the first body part is not a nose cone")
            if L <= 0:
                continue
            t = (c.findtext("thickness") or "0").strip().lower()
            ri = 0.0 if t == "filled" else max(r1 - float(t), 0.0)
            lumps += W.subtree(c, x, L, W.wall(c, _density(c), prof, L), dict(ro=r1, ri=ri), st)
            if _txt(c, "finish") in FINISH:
                W.finish.append((L * (r0 + r1), FINISH[_txt(c, "finish")]))
            if c.tag != "nosecone":
                st.parts.append((L, r0, r1))
            x += L
            r_prev = r1
        st.lumps = [l for l in W.override(sel, lumps, [], x_stage) if l[0] > 0]
        st.x_aft = x
        stages.append(st)
    if nose is None:
        raise ValueError("the file holds no nose cone")
    rough = None
    if W.finish:
        rough = sum(a * f for a, f in W.finish) / sum(a for a, _ in W.finish)
        if len({f for _, f in W.finish}) > 1:
            W.note("surface roughness averaged over the body area")
    motors = [f"{s.name}: {s.motor}" for s in stages if s.motor]
    if motors:
        W.note("motors not imported (" + ", ".join(motors) + ")")
    return Imported("OpenRocket", (rk.findtext("name") or name).strip(), nose, rough, stages, {}, W.notes)


# ---- RASAero ---------------------------------------------------------------------------------------------------------------------

def _rasaero(root, name):
    notes, d = [], root.find("RocketDesign")
    if d is None:
        raise ValueError("the file holds no RocketDesign")
    v = lambda el, tag, default=0.0: float((el.findtext(tag) or str(default)).replace(",", ".").strip() or default)
    shapes = {"Conical": ("cone", None), "Conic": ("cone", None), "Tangent Ogive": ("tangent_ogive", None), "Ogive": ("tangent_ogive", None),
              "Von Karman Ogive": ("haack", 0.0), "LV-Haack": ("haack", 1 / 3), "Parabolic": ("power", 0.5), "Elliptical": ("ellipsoid", None)}
    nose, x, r, top, boosters = None, 0.0, None, Stage("sustainer"), []

    def fins(el, st, x_front, L):
        for f in el.findall("Fin"):
            n, cr = int(v(f, "Count")), v(f, "Chord") * IN
            if n < 3 or cr <= 0:
                notes.append(f"a set of {n} fin(s) left out of the aerodynamics (three or more needed)")
                continue
            # Location: fin leading edge forward of the aft end of its tube
            sec = (f.findtext("AirfoilSection") or "Square").strip()
            prof = {"Square": "rectangular", "Rounded": "rounded", "Round": "rounded"}.get(sec, "airfoil")
            if sec not in ("Square", "Rounded", "Round", "Subsonic NACA"):
                notes.append(f"fin section {sec} taken as an airfoil")
            sweep = v(f, "SweepDistance") * IN
            if sweep < 0:
                notes.append("a forward-swept fin is taken with zero sweep")
            st.fins.append(dict(n=n, root_chord=cr, tip_chord=v(f, "TipChord") * IN, semispan=v(f, "Span") * IN, sweep_x=max(sweep, 0.0),
                                thickness=v(f, "Thickness") * IN, profile=prof, x_te=x_front + L - v(f, "Location") * IN + cr))
    for el in d:
        st = boosters[-1] if boosters else top
        if el.tag == "NoseCone":
            sh = (el.findtext("Shape") or "Tangent Ogive").strip()
            shape, k = ("power", v(el, "PowerLaw", 0.5)) if sh == "Power Law" else shapes.get(sh, (None, None))
            if shape is None:
                raise ValueError(f"nose cone shape {sh!r} is not known")
            if v(el, "BluntRadius") > 0:
                notes.append("nose tip radius left out")
            r, L = v(el, "Diameter") * IN / 2, v(el, "Length") * IN
            nose = dict(nose_shape=shape, nose_length=L, radius=r, nose_parameter=k)
            x += L
        elif el.tag in ("BodyTube", "Booster", "Transition", "BoatTail"):
            if nose is None:
                raise ValueError("the first body part is not a nose cone")
            if el.tag == "Booster":
                st = Stage(f"booster {len(boosters) + 1}")
                boosters.append(st)
            L, r1 = v(el, "Length") * IN, v(el, "Diameter") * IN / 2
            r2 = v(el, "RearDiameter") * IN / 2 if el.tag in ("Transition", "BoatTail") else r1
            sh = v(el, "ShoulderLength") * IN if el.tag == "Booster" else 0.0
            if sh > 0:
                st.parts.append((sh, r, r1))
                x += sh
            fins(el, st, x, L)
            st.parts.append((L, r1, r2))
            x, r = x + L, r2
            if el.tag == "Booster" and v(el, "BoattailLength") > 0 and v(el, "BoattailRearDiameter") > 0:
                L2, r3 = v(el, "BoattailLength") * IN, v(el, "BoattailRearDiameter") * IN / 2
                st.parts.append((L2, r, r3))
                x, r = x + L2, r3
        elif el.tag == "FinCan":
            notes.append("fin can left out")
        if el.tag in ("BodyTube", "Booster", "Transition", "BoatTail"):
            st.x_aft = x
            if any(v(el, k) > 0 for k in ("LaunchLugDiameter", "RailGuideDiameter", "LaunchShoeArea")):
                notes.append("launch lug, rail guide and shoe drag left out")
    if nose is None:
        raise ValueError("the file holds no nose cone")
    rough = FINISH.get(RASAERO_FINISH.get((d.findtext("Surface") or "").strip(), ""))
    rec = root.find("Recovery")
    for i in ("1", "2") if rec is not None else ():
        if (rec.findtext("Event" + i) or "").strip().lower() != "true":
            continue
        ev, kind = (rec.findtext("EventType" + i) or "None").strip(), (rec.findtext("DeviceType" + i) or "None").strip()
        if ev not in ("Apogee", "Altitude") or kind != "Parachute" or v(rec, "Size" + i) <= 0:
            notes.append(f"recovery event {i} left out ({ev}, {kind})")
            continue
        top.recovery.append(dict(name=f"parachute {i}", diameter=v(rec, "Size" + i) * IN, cd=v(rec, "CD" + i, 0.8), event=ev.lower(),
                                 altitude=v(rec, "Altitude" + i) * FT if ev == "Altitude" else 0.0, delay=0.0))
    launch, ls = {}, root.find("LaunchSite")
    if ls is not None:
        launch = dict(site_altitude=max(v(ls, "Altitude") * FT, 0.0), rail_length=v(ls, "RodLength") * FT, elevation_deg=90.0 - abs(v(ls, "RodAngle")),
                      wind_speed=v(ls, "WindSpeed") * MPH)
    sim = root.find("SimulationList/Simulation")
    if sim is not None:
        w = v(sim, "SustainerLaunchWt") * LB
        if w > 0:
            notes.append(f"dry masses are not in the file. The first simulation has a sustainer launch mass of {w:.2f} kg with its motor and a centre of gravity "
                         f"{v(sim, 'SustainerCG') * IN:.3f} m from the nose")
        for i, b in enumerate(boosters, 1):
            b.separation_delay = v(sim, "Booster1SeparationDelay" if i == 1 else "Booster2Delay")
    else:
        notes.append("the file holds no masses")
    return Imported("RASAero", Path(name).stem or "RASAero vehicle", nose, rough, [top, *boosters], launch, list(dict.fromkeys(notes)))


# ---- into a flight config ----------------------------------------------------------------------------------------------------------

STEP = 1e-3          # a sudden change of radius becomes a cone this long: the aerodynamic model needs a continuous body


def _sections(parts, r, notes):
    out = []
    for L, r0, r1 in parts:
        if abs(r0 - r) > 1e-9:
            notes.append(f"a step in radius from {r * 1e3:.1f} to {r0 * 1e3:.1f} mm is taken as a cone {STEP * 1e3:g} mm long")
            out.append(dict(length=STEP, radius=r0))
            L -= STEP
        out.append(dict(length=L, radius=r1))
        r = r1
    return out, r


def _fin_dicts(st):
    return [{**{k: v for k, v in f.items() if k != "x_te"}, "root_te_from_tail": max(st.x_aft - f["x_te"], 0.0)} for f in st.fins]


def _lump(st):
    m, x, ia, it = combine(st.lumps)
    return dict(name=f"{st.name} airframe", mass=m, x_cg=x, i_axial=ia, i_transverse=it)


def merge(imp: Imported, base: dict) -> tuple[dict, list]:
    """(flight config dict, notes): the airframe, dry mass and recovery of the file with the engine, tanks and launch of `base`.

    The dry lumps of `base` named `engine` or `tanks` are kept beside the imported airframe. Lower stages are taken when `base` has a
    `boosters` entry for each of them, which gives their engine, propellant and delays."""
    d, notes = dict(base), list(imp.notes)
    top = imp.stages[0]
    body = dict(imp.nose, roughness=imp.roughness if imp.roughness is not None else base["body"].get("roughness", 0.0))
    parts = list(top.parts)
    r = body["radius"]
    if parts and abs(parts[0][1] - r) < 1e-9 and abs(parts[0][2] - r) < 1e-9:
        body["body_length"] = parts.pop(0)[0]
    else:
        body["body_length"] = 0.0
    body["sections"], r = _sections(parts, r, notes)
    fins = _fin_dicts(top)
    d.update(name=imp.name, body=body, fins=fins[0] if fins else None, more_fins=fins[1:], recovery=top.recovery or base.get("recovery") or [], drag=None)
    if top.lumps:
        d["dry"] = [_lump(top)] + [l for l in base.get("dry", []) if str(l.get("name", "")).lower() in ("engine", "tanks")]
    else:
        notes.append("dry masses kept from the flight config")
    if not top.recovery:
        notes.append("the file holds no recovery device for the top stage" + (": those of the flight config are kept" if base.get("recovery") else ""))
    d["engine"] = dict(base["engine"], nozzle_station=top.x_aft)
    if abs(base["engine"]["nozzle_station"] - top.x_aft) > 1e-6:
        notes.append(f"the nozzle exit is put at the aft end of the airframe, {top.x_aft:.3f} m. The tanks and the engine and tank dry masses keep their stations: check them")
    low, have = imp.stages[1:], base.get("boosters") or []
    if low and len(have) != len(low):
        notes.append(f"{len(low)} lower stage(s) left out: the flight config has {len(have)} booster entries to take their engines from")
        low = []
    d["boosters"] = []
    for st, b in zip(low, have):
        sec, r = _sections(st.parts, r, notes)
        q = dict(b, name=st.name, sections=sec, fins=_fin_dicts(st), engine=dict(b["engine"], nozzle_station=st.x_aft), recovery=st.recovery or b.get("recovery") or [],
                 separation_delay=st.separation_delay)
        if not st.recovery:
            notes.append(f"the file holds no recovery device for {st.name}" + (": those of the flight config are kept" if b.get("recovery") else ""))
        if st.lumps:
            q["dry"] = [_lump(st)]
        d["boosters"].append(q)
    if imp.launch:
        w = imp.launch
        d["launch"] = dict(base["launch"], **{k: w[k] for k in ("site_altitude", "rail_length", "elevation_deg") if w.get(k)})
    return d, notes
