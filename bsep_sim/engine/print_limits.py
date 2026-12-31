# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Print limits of the cooling channels (docs/models/print-limits.md): the smallest rib, rib tip, liner, channel and closeout and the shallowest roof of a
design, the limits it holds for them (`limits` and `limits_profile`), and the change of channels that meets them. The optimiser, the list of fixes and the
Cooling and Make pages all use these functions."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from bsep_sim.engine import analysis as an

# limit in the design -> [(measured value, label, metric of the optimiser, factor to its unit, its unit)]
PRINTED = dict(
    rib_min=[("rib", "Rib between channels", "rib_min_mm", 1e3, "mm"), ("rib_tip", "Rib at the roof tip", "rib_tip_min_mm", 1e3, "mm")],
    liner_min=[("liner", "Liner thickness", "liner_min_mm", 1e3, "mm")],
    channel_min=[("channel", "Smallest channel dimension", "channel_min_mm", 1e3, "mm")],
    roof_min=[("roof", "Channel roof angle from horizontal", "roof_min_deg", 1.0, "deg")],
    closeout_min=[("closeout", "Closeout thickness", "closeout_mm", 1e3, "mm")])
SHORT = dict(rib_min="rib", liner_min="liner", channel_min="channel size", roof_min="roof angle", closeout_min="closeout")
_REL = 1e-9        # float round-off only
MESH_MM = 0.2      # step of the 3-D surface at the throat. The demo engine reads the same rib and 0.01 deg less roof than with 0.1
TOL = dict(rib=5e-6, channel=5e-6, closeout=5e-6, roof=0.1)          # what the mesh alone can read low, m and deg: the closeout of a straight wall reads 4 um low


def roof(ch, con, k, x, r, w, h, t, land):
    """Roof apex of one section, thinnest metal beside it, and the roof's shallowest angle from horizontal as printed (vertical build)."""
    g1, g2, f = ch.roof_facets(x)
    d = ch.apex(x, h)
    e = 1e-5
    b = math.atan((float(con.radius(min(x + e, con.x_exit))) - float(con.radius(max(x - e, con.x_injector)))) / (min(x + e, con.x_exit) - max(x - e, con.x_injector)))
    un = (math.sin(ch.helix(x)) if ch.helix else 0.0) * math.cos(b)
    ur = math.sin(b) * (-1.0 if k.build == "nozzle_up" else 1.0)
    dot = max(([un * math.cos(g1) - ur * math.sin(g1)] if f > 0 else []) + ([un * math.cos(g2) + ur * math.sin(g2)] if f < 1 else []))
    return dict(apex=d, apex_y=f * h, rib_tip=(w + land) * (r + t + f * h) / (r + t) - w - 0.5 * d, roof_deg=math.degrees(math.acos(min(1.0, dot))))


def section_arrays(res, k, n):
    con = res.contour
    ch = an.build_channels(k, con)
    x0, x1 = sorted((an._where(k.x_from, con), an._where(k.x_to, con)))
    xs = np.linspace(x0, x1, n)
    cols = {c: [] for c in ("r", "width", "height", "wall", "pitch", "rib", "area", "dh", "n_channels", "helix_deg", "apex", "apex_y", "rib_tip", "roof_deg")}
    problems = []
    for x in xs:
        r = float(con.radius(x))
        try:
            w, h, t, pitch, land, area, dh = ch.section(float(x), r)
            c = 1.0 / ch.path_factor(float(x))
            vals = dict(r=r, width=w, height=h, wall=t, pitch=pitch, rib=land, area=area, dh=dh,
                        n_channels=ch.n_wall * ch.branches(float(x)),
                        helix_deg=math.degrees(math.acos(c)) if ch.helix else 0.0, **roof(ch, con, k, float(x), r, w, h, t, land))
        except ValueError as e:
            problems.append(dict(x_mm=float(x) * 1e3, message=str(e)))
            vals = {c_: float("nan") for c_ in cols}
            vals["r"] = r
        for c_ in cols:
            cols[c_].append(vals[c_])
    return xs, cols, problems


def closeout(cfg):
    """Closeout thickness of the design, m, or None when it gives none."""
    for b in (cfg.structures, cfg.transient):
        if getattr(b, "closeout_thickness", None) is not None:
            return float(b.closeout_thickness)
    return None


def _lowest(f, xs, v):
    """Smallest value of f near the lowest sample, by golden section between its neighbours."""
    i = int(np.nanargmin(v))
    a, b, best = float(xs[max(i - 1, 0)]), float(xs[min(i + 1, len(xs) - 1)]), (float(v[i]), float(xs[i]))
    g = 0.5 * (math.sqrt(5.0) - 1.0)
    for _ in range(14):
        c, d = b - g * (b - a), a + g * (b - a)
        fc, fd = f(c), f(d)
        best = min(best, (fc, c), (fd, d))
        a, b = (a, d) if fc <= fd else (c, b)
    return best


def measure(res, n=200, solid=True, tc=None) -> dict:
    """{rib, rib_tip, liner, channel, roof, closeout: (value, x)} in metres and degrees: the lowest of every circuit over its whole length.
    The sections alone take one wall slope and one helix angle at each station. On the printed channel the helix grows with radius and the wall
    curves, so ribs are thinner and roofs shallower than the sections say. With `solid` the rib, channel width, roof and closeout are therefore also measured on the 3-D surface
    (geometry.printcheck) and the lower value counts.
    The rib is that of a channel with its configured width: a channel drawn too narrow leaves a rib that looks thick enough. tc: closeout thickness, m. ValueError where a section has no solution. No cooling march is needed."""
    from bsep_sim.geometry.printcheck import print_check
    con, out = res.contour, {}
    if tc is None:
        tc = closeout(res.config)
    for i, k in enumerate(res.config.cooling or []):
        ch = an.build_channels(k, con)
        xs, cols, bad = section_arrays(res, k, n)
        if bad:
            raise ValueError(f"{bad[0]['message']} (x = {bad[0]['x_mm']:.1f} mm)")

        def at(x):
            r = float(con.radius(x))
            w, h, t, _, land = ch.section(x, r)[:5]
            q = roof(ch, con, k, x, r, w, h, t, land)
            return dict(rib=land, rib_tip=q["rib_tip"], liner=t, channel=min(w, h), roof=q["roof_deg"])
        have = dict(rib=cols["rib"], rib_tip=cols["rib_tip"], liner=cols["wall"], channel=np.minimum(cols["width"], cols["height"]), roof=cols["roof_deg"])
        for m, v in have.items():
            low = _lowest(lambda x, m=m: at(x)[m], xs, np.asarray(v, float))
            out[m] = min(out.get(m, low), low)
        if tc is not None:
            out.setdefault("closeout", (tc, None))
        if solid:
            x0, x1 = sorted((an._where(k.x_from, con), an._where(k.x_to, con)))
            r = print_check(res, circuit=i, x_from=x0, x_to=x1, dx_mm=MESH_MM, closeout_mm=None if tc is None else tc * 1e3)
            m_ = lambda key: np.nan if r[key] is None else 1e-3 * r[key]          # noqa: E731  a stretch too short to measure keeps the value of its sections
            for m, v, x in (("rib", m_("rib_full_width_mm"), None), ("roof", r["roof_deg"], 1e-3 * r["roof_x_mm"]),
                            ("channel", m_("width_min_mm"), m_("width_min_x_mm")), ("closeout", 1e-3 * r["closeout_min_mm"], None)):
                if m in out and v < out[m][0] - TOL[m]:
                    out[m] = (float(v), x)
    return out


_DONE = {}


def measured(res, solid=True, tc=None) -> dict:
    """`measure`, kept for the last few channel sets: the cases of one design and a page that is drawn again have the same channels."""
    c, con = res.config, res.contour
    key = (solid, tc, con.x.tobytes(), con.r.tobytes(), str([k.model_dump(exclude={"ra", "roughness", "T_in", "p_in", "n_stations"}) for k in c.cooling or []]),
           str(c.structures and c.structures.closeout_thickness))
    if key not in _DONE:
        if len(_DONE) > 8:      # only the oldest goes: emptying it all would drop the set measured a moment ago
            _DONE.pop(next(iter(_DONE), None), None)
        _DONE[key] = measure(res, solid=solid, tc=tc)
    return _DONE[key]


def held(base) -> dict:
    """{limit name: dict(min, source)} of the print limits that a design holds. base: an EngineConfig or its dict."""
    from bsep_sim.server.compute import merged_limits
    if isinstance(base, dict):
        base = SimpleNamespace(**{k: base.get(k) for k in ("limits", "limits_profile", "cooling")}, liner=base.get("liner", "IN718"))
    lim = merged_limits(None, base)
    return {k: lim[k] for k in PRINTED if (lim.get(k) or {}).get("min") is not None}


def rows(values, limits) -> list[dict]:
    """The measured values against the limits: name, label, value, limit, unit, x, ok. ok is None where the design gives no value (NOT CHECKED)."""
    out = []
    for k, lim in limits.items():
        for m, label, _, f, unit in PRINTED[k]:
            v, x = values.get(m) or (None, None)
            lo = float(lim["min"])
            out.append(dict(limit_name=k, name=m, label=label, value=None if v is None else v * f, limit=lo * f, unit=unit, x_mm=None if x is None else x * 1e3,
                            ok=None if v is None else bool(v >= lo - _REL * max(1.0, abs(lo))), source=lim.get("source", "")))
    return out


def _values(cfg, solid=True):
    bare = cfg.model_copy(update=dict(losses=None, structures=None, transient=None, injector=None, feed=None, film=None))
    return measure(an.analyze(bare, run_regen=False), tc=closeout(cfg), solid=solid)


def check(cfg) -> dict:
    """rows, ok (None when nothing failed and something was not checked) and `open`: the limits that the design does not hold."""
    if not cfg.cooling:
        raise ValueError("the design has no cooling channels")
    lim = held(cfg)
    r = rows(_values(cfg), lim)
    missing = [SHORT[k] for k in PRINTED if k not in lim]
    return dict(rows=r, open=missing, ok=False if any(q["ok"] is False for q in r) else None if missing or any(q["ok"] is None for q in r) else True)


def constraints(base, tc=None) -> list[dict]:
    """The held print limits as constraints of a study. The closeout is left out when its thickness is not known."""
    return [dict(metric=m, op=">=", limit=float(lim["min"]) * f, label=f"{label} (print limit)")
            for k, lim in held(base).items() for _, label, m, f, _u in PRINTED[k] if k != "closeout_min" or tc is not None]


def _up(st, lo):
    """A station block (chamber, throat, exit, points) with every value at least lo, and whether that changed it."""
    new = st.model_copy(update={**{a: max(getattr(st, a), lo) for a in ("chamber", "throat", "exit")},
                                **(dict(points=[(x, max(v, lo)) for x, v in st.points]) if st.points else {})})
    return new, new != st


def fit(cfg) -> dict:
    """Channels that meet the print limits held by the design: liner, channel size and closeout raised to their limit, the roof bent to its limit, then the
    channel count lowered until the rib fits. Nothing is changed that meets its limit. -> dict(before, after (rows), changes, config, ok, note)"""
    lim, now = held(cfg), check(cfg)
    if not any(r["ok"] is False for r in now["rows"]):
        return dict(before=now, after=now, changes=[], config=cfg, ok=now["ok"], note=None)
    lo = {k: float(v["min"]) for k, v in lim.items()}
    changes, circuits, note = [], [], None

    def log(path, was, to, why):
        old = next((c_ for c_ in changes if c_["path"] == path), None)
        if old:
            old["to"] = to
        else:
            changes.append(dict(path=path, was=was, to=to, why=why))
    for i, k in enumerate(cfg.cooling):
        p = f"cooling.{i}."
        for name, key, m in (("wall", "liner_min", 1.0), ("height", "channel_min", 1.0), ("width", "channel_min", None)):
            if key not in lo:
                continue
            if m is None:                          # the width is along the circumference, the limit is across the channel
                top = max([k.helix_deg] if not k.helix_points else [a for _, a in k.helix_points])
                m = 1.0 / math.cos(math.radians(top))
            new, moved = _up(getattr(k, name), lo[key] * m)
            if moved:
                for a in ("chamber", "throat", "exit"):
                    if getattr(new, a) != getattr(getattr(k, name), a):
                        log(f"{p}{name}.{a}", getattr(getattr(k, name), a), getattr(new, a), key)
                if new.points != getattr(k, name).points:
                    log(f"{p}{name}.points", [list(q) for q in getattr(k, name).points], [list(q) for q in new.points], key)
                k = k.model_copy(update={name: new})
        circuits.append(k)
    c = cfg.model_copy(update=dict(cooling=circuits))
    if "closeout_min" in lo and (closeout(cfg) or lo["closeout_min"]) < lo["closeout_min"]:
        for b in ("structures", "transient"):
            q = getattr(c, b)
            if getattr(q, "closeout_thickness", None) is not None and q.closeout_thickness < lo["closeout_min"]:
                log(f"{b}.closeout_thickness", q.closeout_thickness, lo["closeout_min"], "closeout_min")
                c = c.model_copy(update={b: q.model_copy(update=dict(closeout_thickness=lo["closeout_min"]))})

    def one(i, k):
        """The print values of circuit i alone, or None where a section has no solution."""
        try:
            return _values(c.model_copy(update=dict(cooling=[k])))
        except ValueError:
            return None

    def low(v, m, key):
        return v is None or v[m][0] < lo[key] - _REL
    for i, k in enumerate(c.cooling):
        p = f"cooling.{i}."
        for _ in range(3):                                     # the roof changes the drawn width and the width the roof
            v = one(i, k)
            if "channel_min" in lo and low(v, "channel", "channel_min"):
                q = k                                          # the drawn channel is narrower than its sections where the wall curves
                for _ in range(8):
                    v = one(i, q)
                    if v is None or not low(v, "channel", "channel_min"):
                        break
                    least = min(q.width.chamber, q.width.throat, q.width.exit, *(x[1] for x in q.width.points or []))
                    q = q.model_copy(update=dict(width=_up(q.width, least * lo["channel_min"] / v["channel"][0] * (1 + 1e-4))[0]))
                for a in ("chamber", "throat", "exit", "points"):
                    was, to = getattr(k.width, a), getattr(q.width, a)
                    if was != to:
                        log(f"{p}width.{a}", [list(x) for x in was] if a == "points" else was, [list(x) for x in to] if a == "points" else to, "channel_min")
                k = q
            if "roof_min" in lo and low(one(i, k), "roof", "roof_min"):
                note = None
                for more in range(0, 21, 2):                   # the roof is asked for steeper than its limit until the 3-D surface meets it
                    q = k.model_copy(update=dict(roof_overhang_deg=min(lo["roof_min"] + more, 79.0), roof_overhang_points=None, roof_gable_deg=0.0, roof_helix_at="closeout"))
                    if not low(one(i, q), "roof", "roof_min"):
                        for a in ("roof_overhang_deg", "roof_overhang_points", "roof_gable_deg", "roof_helix_at"):
                            if getattr(k, a) != getattr(q, a):
                                log(p + a, getattr(k, a), getattr(q, a), "roof_min")
                        k = q
                        break
                else:
                    note = f"circuit {i}: no roof shape gives {lo['roof_min']:g} deg on the 3-D channel at this helix angle and height"
                    break
            else:
                break
        if "rib_min" in lo:
            bad = lambda n, k=k, i=i: (lambda v: low(v, "rib", "rib_min") or low(v, "rib_tip", "rib_min"))(one(i, k.model_copy(update=dict(n_channels=n))))
            legs = k.n_legs
            if bad(k.n_channels):
                a, b = max(1, -(-3 // legs)), k.n_channels // legs        # three channels or more, in turns of `legs`: a fits, b does not
                if bad(a * legs):
                    note = f"circuit {i}: no channel count gives the rib of {lo['rib_min'] * 1e3:g} mm at this width"
                else:
                    while b - a > 1:
                        m = (a + b) // 2
                        a, b = (a, m) if bad(m * legs) else (m, b)
                    log(p + "n_channels", k.n_channels, a * legs, "rib_min")
                    k = k.model_copy(update=dict(n_channels=a * legs))
        circuits[i] = k
    c = type(cfg).model_validate(c.model_copy(update=dict(cooling=circuits)).model_dump())
    after = check(c)
    return dict(before=now, after=after, changes=changes, config=c, ok=after["ok"], note=note)


def say(ch) -> str:
    """One change of `fit` in words."""
    f = lambda v: "none" if v is None else v if isinstance(v, str) else f"{len(v)} points" if isinstance(v, list) else f"{v:g}" if any(s in ch["path"] for s in ("n_channels", "_deg")) else f"{v * 1e3:.4g} mm"
    return f"{ch['path']}: {f(ch['was'])} to {f(ch['to'])} ({SHORT[ch['why']]})"
