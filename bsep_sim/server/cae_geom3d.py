# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier-3 task `geom3d` for the BSEP-Sim/CAE 3-D viewport (web/cae/js/view3d.js). Additive: reads the cooled result the server already
holds (compute.analyse_cooled, cached) and returns the true channel geometry along x so the browser can sweep it: hot-gas contour, liner
thickness, channel height and circumferential width, branches per station (9 channels splitting to 18 outside the split span), the exact
helix angle and the integrated channel phase, the slope-following roof facets, closeout thickness, the coolant-march station data and the
manifold dimensions when the circuit has them. Nothing here changes a solver number."""
from __future__ import annotations

import numpy as np

from bsep_sim.engine import print_limits
from bsep_sim.server import compute, prep


def _need(cfg):
    if cfg.cooling is None:
        raise ValueError("this task needs a cooling circuit in the config")


def geom3d(cfg, p, ctx):
    _need(cfg)
    ctx.progress(0.02, "cooling march")
    res, _, _ = compute.analyse_cooled(cfg)
    c0 = res.circuits[0]
    ch, con, k = c0["channels"], res.contour, c0["cfg"]
    nx = int(min(max(int(p.get("nx", 220)), 40), 500))
    x0, x1 = c0["x_range"]
    xs = np.linspace(x0, x1, nx)
    r = np.array([float(con.radius(x)) for x in xs])
    slope = np.gradient(r, xs)
    keys = ("w_circ", "w_n", "h", "t", "floor_n", "apex", "psi", "g1", "g2", "f", "br", "roof")
    a = {n: np.zeros(nx) for n in keys}
    for i, x in enumerate(xs):
        x = float(x)
        w_n, h, t, _pitch, _land, _area, _dh = ch.section(x, float(r[i]))
        g1, g2, f = ch.roof_facets(x)
        psi = float(ch.helix(x)) if ch.helix else 0.0
        a["w_circ"][i], a["w_n"][i], a["h"][i], a["t"][i] = float(ch.width(x)), w_n, h, t
        a["apex"][i] = ch.apex(x, h)
        a["floor_n"][i] = w_n - 0.5 * a["apex"][i]
        a["psi"][i], a["g1"][i], a["g2"][i], a["f"][i], a["br"][i] = psi, g1, g2, f, ch.branches(x)
        try:
            a["roof"][i] = print_limits.roof(ch, con, k, x, float(r[i]), w_n, h, t, _land)["roof_deg"]
        except (ValueError, KeyError):
            a["roof"][i] = float("nan")
    rc = r + a["t"] + 0.5 * a["h"]
    dth = np.tan(a["psi"]) * np.sqrt(1.0 + slope ** 2) / rc
    th = np.concatenate([[0.0], np.cumsum(0.5 * (dth[1:] + dth[:-1]) * np.diff(xs))])
    st = res.regen.arrays()
    o = np.argsort(st["x"])
    f_ = lambda key: np.interp(xs, st["x"][o], st[key][o])
    ctx.progress(0.8, "channel geometry")
    leg = c0["legs"][0]
    lx = np.asarray(leg.x)
    co, co_assumed = prep.closeout_thickness(res)
    man = getattr(k, "manifold", None)
    sk = (lambda v, s=1e3: np.round(np.asarray(v) * s, 4))
    return dict(
        task="geom3d", n_stations=nx, n_channels=int(k.n_channels), flow_dir=1 if lx[-1] > lx[0] else -1,
        x_mm=sk(xs), r_mm=sk(r), t_mm=sk(a["t"]), h_mm=sk(a["h"]), w_circ_mm=sk(a["w_circ"]), w_normal_mm=sk(a["w_n"]), floor_normal_mm=sk(a["floor_n"]),
        apex_mm=sk(a["apex"]), branches=a["br"].astype(int), helix_deg=np.round(np.degrees(a["psi"]), 4), phase_rad=np.round(th, 6),
        roof_g1_deg=np.round(np.degrees(a["g1"]), 3), roof_g2_deg=np.round(np.degrees(a["g2"]), 3), roof_apex_frac=np.round(a["f"], 5),
        roof_angle_deg=np.round(a["roof"], 3), fillet_mm=float(k.corner_fillet) * 1e3,
        closeout_mm=co * 1e3, closeout_assumed=bool(co_assumed), build=getattr(k, "build", None), roof_overhang_deg=getattr(k, "roof_overhang_deg", None),
        T_wg=np.round(f_("T_wg"), 1), T_wc=np.round(f_("T_wc"), 1), T_b=np.round(f_("T_b"), 1), q_MW_m2=np.round(f_("q") * 1e-6, 4), p_bar=np.round(f_("p") * 1e-5, 4),
        velocity=np.round(f_("velocity"), 3), liner=cfg.liner if hasattr(cfg, "liner") else None, coolant=k.coolant,
        contour_x_mm=sk(con.x), contour_r_mm=sk(con.r),
        manifold=None if man is None else dict(inlet_area_mm2=man.inlet_area * 1e6, outlet_area_mm2=man.outlet_area * 1e6,
                                              inlet_dh_mm=man.inlet_dh * 1e3, outlet_dh_mm=man.outlet_dh * 1e3, ports_in=man.ports_in, ports_out=man.ports_out),
        note="phase_rad: channel angle at x, d(theta)/dx = tan(helix) sqrt(1 + r'^2) / r_centre; widths circumferential, floor/apex in the plane normal to the channel")


TASKS = dict(geom3d=geom3d)
DESCRIPTIONS = dict(geom3d="3-D viewport geometry: contour, channel sections, helix phase, roof facets, branches, march data")
