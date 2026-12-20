# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 cooling-channel optimisation on the real printed 3-D channel (docs/e5/channel-optimisation.md).

A design is a plain dict of channel variables (SPACE): count and split, normal width, depth and helix angle as profiles along the axis,
roof shape, corner radius, throat liner and closeout thickness, downstream throat radius. `make_config` turns it into a config dict;
`fit_roof` sizes the roof angle along the axis on the real 3-D channel (bsep_sim.geometry.printcheck) until every down-facing surface is
at least 45 deg in both channel constructions; `geometry` and `thermal` run the print check and the 1-D march; `evaluate` does all of it.

Fixed (E5 design limits): IN718, 60 bar, about 2 kN, liner >= 0.8 mm normal everywhere, ribs >= 0.8 mm, L* >= 1.2 m, roofs >= 45 deg, no film,
AEL feed as is (90 bar(g)), hot wall <= 1255 K with the finished hot wall (the base config's gas_side and deposit are kept as they are).
Fuel spare is taken at the worst sourced roof roughness: Kasperovich et al. 2021, 57.7 um at 135 deg (cooling.roughness_orientation).
"""
from __future__ import annotations

import copy
import math

import numpy as np
import yaml

from bsep_sim.geometry import printcheck as pk

LIMIT_T = 1255.0
RA_CURVE = "worst"               # roughness basis evaluate() uses: "worst" (Kasperovich LSM unoptimised 57.7 um at the roof) or "composite"
WORST_RA_UM = 57.7
STATIONS = [-40.0, -6.0, -4.5, -3.5, -3.0, -2.5, -2.0, -1.5, -1.0, -0.6, -0.3, -0.1, 0.1, 0.3, 0.6, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0]   # x / r_t
FRAMES = ("wall",)          # "wall" = section warped onto the wall, floor at a constant normal offset (the construction of the fixed throat coupon and the real part, 18 Dec); "tangent" = rigid sweep on the tangent plane (first pass)

# name: (low, high, default = the E5 design). Lengths mm, angles deg, x in r_t.
SPACE = {
    "n": (7, 12, 9), "split": (0, 1, 1), "split_x1": (-4.5, -1.5, -2.9),
    "w_b": (1.5, 2.4, 1.5), "w_t": (1.5, 2.4, 1.5), "w_e": (1.5, 2.4, 1.5),
    "h_b": (2.0, 4.5, 3.0), "h_t": (1.5, 3.0, 1.5), "h_e": (1.5, 4.0, 3.0),
    "t_t": (0.8, 1.3, 0.8),
    "x_a": (-4.0, -2.0, -2.7), "d_ab": (0.4, 2.0, 1.2), "x_c": (0.0, 1.5, 0.4), "d_cd": (0.5, 2.5, 1.2),
    "beta_b": (50.0, 70.0, 65.0), "beta_t": (40.0, 70.0, 65.0), "beta_e": (40.0, 70.0, 65.0),
    "fillet": (0.2, 0.6, 0.2), "clo": (0.8, 1.5, 1.0), "r2": (0.382, 1.2, 0.382),
}
CHOICES = {"shape": ("gable", "parallelogram")}
INTS = ("n", "split")


def default():
    return {**{k: v[2] for k, v in SPACE.items()}, "shape": "gable"}


def decode(u):
    """unit-cube vector (len SPACE + 1, shape last) -> design dict."""
    v = {}
    for ui, (k, (lo, hi, _)) in zip(u, SPACE.items()):
        x = lo + float(np.clip(ui, 0, 1)) * (hi - lo)
        v[k] = int(round(x)) if k in INTS else x
    v["shape"] = CHOICES["shape"][int(u[len(SPACE)] >= 0.5)]
    return v


def encode(v):
    u = [(v[k] - lo) / (hi - lo) for k, (lo, hi, _) in SPACE.items()]
    return np.array(u + [0.75 if v["shape"] == "parallelogram" else 0.25])


def complexity(v, roof_points=None):
    """Count of features that depart from the simplest channel (one angle, one width, one depth, no split, plain section). Lower is simpler."""
    c = 0.0
    c += 1.0 if abs(v["beta_b"] - v["beta_t"]) > 0.5 or abs(v["beta_b"] - v["beta_e"]) > 0.5 else 0.0
    c += 1.0 if abs(v["w_b"] - v["w_t"]) > 0.02 or abs(v["w_b"] - v["w_e"]) > 0.02 else 0.0
    c += 1.0 if abs(v["h_b"] - v["h_t"]) > 0.02 or abs(v["h_b"] - v["h_e"]) > 0.02 else 0.0
    c += 1.0 if v["split"] else 0.0
    c += 1.0 if v["t_t"] > 0.801 else 0.0
    c += 0.5 if v["fillet"] > 0.21 else 0.0
    c += 0.5 if abs(v["clo"] - 1.0) > 0.01 else 0.0
    c += 2.0 if v["r2"] > 0.383 else 0.0
    if roof_points:
        ov = [p[1] for p in roof_points]
        c += 1.0 if max(ov) - min(ov) > 3.0 else 0.0
    return c


def make_config(base, v, roof_points=None, ra_curve="worst", roof_floor_deg=45.0):
    """Config dict of design v on the base config dict. roof_points: [[x/r_t, deg]] from fit_roof (None: flat roof_floor_deg)."""
    d = copy.deepcopy(base)
    k = d["cooling"][0]
    xa, xb = v["x_a"], v["x_a"] + v["d_ab"]
    xc, xd = v["x_c"], v["x_c"] + v["d_cd"]
    if xb > xc - 0.2:
        raise ValueError("throat ramp overlaps the downstream ramp")
    xs = [-40.0, xa, xb, xc, xd, 10.0]

    def prof(b, t, e):
        return [b, b, t, t, e, e]
    beta = prof(v["beta_b"], v["beta_t"], v["beta_e"])
    k["n_channels"] = int(v["n"])
    if v["split"]:
        k["split_outside"] = [v["split_x1"], 7.5]
    else:
        k.pop("split_outside", None)
    k["helix_deg"] = float(v["beta_b"])
    k["helix_points"] = [[x, b] for x, b in zip(xs, beta)]
    wn = prof(v["w_b"], v["w_t"], v["w_e"])
    k["width"]["points"] = [[x, w * 1e-3 / math.cos(math.radians(b))] for x, w, b in zip(xs, wn, beta)]
    k["width"].update(chamber=k["width"]["points"][0][1], throat=k["width"]["points"][2][1], exit=k["width"]["points"][-1][1])
    hh = prof(v["h_b"], v["h_t"], v["h_e"])
    k["height"]["points"] = [[x, h * 1e-3] for x, h in zip(xs, hh)]
    k["height"].update(chamber=v["h_b"] * 1e-3, throat=v["h_t"] * 1e-3, exit=v["h_e"] * 1e-3)
    tt = prof(0.8, v["t_t"], v["t_t"])
    k["wall"] = dict(chamber=0.8e-3, throat=v["t_t"] * 1e-3, exit=v["t_t"] * 1e-3, points=[[x, t * 1e-3] for x, t in zip(xs, tt)])
    k["corner_fillet"] = v["fillet"] * 1e-3
    k["roof_overhang_deg"] = roof_floor_deg
    k["roof_shape"] = v["shape"]
    k["roof_helix_at"] = "closeout"
    k["build"] = "nozzle_up"
    if roof_points:
        k["roof_overhang_points"] = [[float(a), float(b)] for a, b in roof_points]
    else:
        k.pop("roof_overhang_points", None)
    if ra_curve == "worst":
        k["roughness_orientation"] = dict(points=[[0.0, 0.0], [180.0, 0.0]])        # replaced below
        from bsep_sim.heat.roughness_orientation import COMPOSITE
        pts = [[a, r * 1e-6] for a, r in COMPOSITE if a < 135.0] + [[135.0, WORST_RA_UM * 1e-6], [180.0, WORST_RA_UM * 1e-6]]
        k["roughness_orientation"] = dict(points=pts)
    elif ra_curve == "composite":
        k["roughness_orientation"] = {}
    d["structures"]["closeout_thickness"] = v["clo"] * 1e-3
    d["chamber"]["r2_over_rt"] = float(v["r2"])
    return d


DX_MM = 0.05                    # axial grid of the print check in the search; the throat-arc patch is narrow and a 0.1 mm grid overstates the rib / overhang margins


def _frames_check(cfgd, frames=FRAMES, dx_mm=None):
    dx_mm = DX_MM if dx_mm is None else dx_mm
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    res = analyze(EngineConfig.model_validate(cfgd), run_regen=False)
    return {f: pk.print_check(res, frame=f, dx_mm=dx_mm) for f in frames}, res


def fit_roof(base, v, target=45.2, iters=5, ov_max=75.0, start=45.0, frames=None, dx_mm=None, pts0=None):
    """Roof overhang limit along the axis that makes every down-facing face of the real 3-D channel >= `target` deg in both channel
    constructions. Returns (roof_points, checks, converged). The shape of the roof comes from heat.regen.roof_angles with this limit."""
    pts = [list(p) for p in pts0] if pts0 else [[x, start] for x in STATIONS]
    checks = None
    for it in range(iters + 1):
        cfgd = make_config(base, v, pts)
        checks, res = _frames_check(cfgd, frames or FRAMES, dx_mm)
        rt = res.contour.r_t * 1e3
        fs = list(checks)
        xs = checks[fs[0]]["profile_x_mm"]
        ang = np.min([checks[f]["profile_deg"] for f in fs], axis=0)
        deficit = np.maximum(target - ang, 0.0)
        if deficit.max() < 0.3:
            return pts, checks, True
        if it == iters:
            break
        st = np.array(STATIONS) * rt
        edges = np.concatenate([[-1e9], 0.5 * (st[1:] + st[:-1]), [1e9]])
        new = []
        for i, (x, ov) in enumerate(pts):
            m = (xs >= edges[i]) & (xs < edges[i + 1])
            dv = float(deficit[m].max()) if m.any() else 0.0
            new.append([x, min(ov + dv, ov_max)])
        if all(abs(a[1] - b[1]) < 1e-6 for a, b in zip(new, pts)):
            break
        pts = new
    return pts, checks, False


def geometry(base, v):
    """Roof fit and print check of design v. Returns a record dict (ok, violations, per-frame minima, roof_points)."""
    try:
        pts, checks, conv = fit_roof(base, v)
    except Exception as e:                      # a config the sim itself rejects (channel wider than its pitch, no floor left, ...)
        return dict(ok=False, error=f"{type(e).__name__}: {e}", violations=[f"{type(e).__name__}: {e}"])
    rec = dict(roof_points=pts, roof_converged=conv, roof_max_deg=max(p[1] for p in pts), complexity=complexity(v, pts))
    viol = []
    for f, c in checks.items():
        rec.update({f"{f}_min_overhang_deg": c["min_overhang_deg"], f"{f}_overhang_x_mm": c["min_overhang_x_mm"], f"{f}_liner_mm": c["liner_min_mm"],
                    f"{f}_rib_mm": c["rib_min_mm"], f"{f}_closeout_mm": c["closeout_min_mm"], f"{f}_area_under_mm2": c["area_under_limit_mm2"],
                    f"{f}_folds": c["channel_folds"]})
        viol += [f"[{f}] {m}" for m in c["violations"]]
    rec["min_overhang_deg"] = min(c["min_overhang_deg"] for c in checks.values())
    rec["liner_mm"] = min(c["liner_min_mm"] for c in checks.values())
    rec["rib_mm"] = min(c["rib_min_mm"] for c in checks.values())
    rec["closeout_mm"] = min(c["closeout_min_mm"] for c in checks.values())
    rec["outer_offset_folds"] = any(c["outer_offset_folds"] for c in checks.values())
    rec["violations"], rec["ok"] = viol, not viol
    return rec


X2D_MM = (-187.0, -175.0, -150.0, -16.0, -14.0, -12.0, -10.0, -8.0, -6.0, -4.5, -3.0, -1.5, 0.1, 2.0, 4.0, 6.0, 8.0, 10.0, 20.6, 22.2, 25.0)   # the ramp from the barrel to the throat section (-12 to -8 mm) is hot in the cell


import os
N_OUTLINE = int(os.environ.get("BSEP_N_OUTLINE", 5))   # stations, taken from the hottest of the established cell's, where the real-outline cell is run (0: not run)


def wall2d_stations(res, xs_mm=X2D_MM):
    """Established 2-D cell (tools/verify_wall2d.solve_cell: rectangular w x h channel, half cell, 1.0 mm cooled closeout, the march's h_c and T_b at the station;
    the check of tools/e5_roughness_study.py wall2d) at the stations nearest xs_mm. Returns a list of (x mm, hot-face maximum K)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import verify_wall2d as w2
    q = res.circuits[0]
    a, chn = q["legs"][0].arrays(), q["channels"]
    out = []
    for xm in xs_mm:
        i = int(abs(a["x"] - xm * 1e-3).argmin())
        x = float(a["x"][i])
        w, h, t, _, b, *_ = chn.section(x, float(res.contour.radius(x)))
        o, *_ = w2.solve_cell(res.gas, x, res.liner.conductivity, w, b, t, h, float(a["h_c"][i]), float(a["T_b"][i]), 1.0e-3)
        out.append((x * 1e3, float(o["T_wg_max"])))
    return out


def wall2d_max(res, xs_mm=X2D_MM):
    """Hot-wall maximum of the established 2-D cell over the stations nearest xs_mm. Returns (max K, x mm)."""
    t, x = max(((t, x) for x, t in wall2d_stations(res, xs_mm)))
    return t, x


def outline2d_max(res, xs_mm):
    """Maximum of the real-outline 2-D cell (tools/e5_channel_2d.py: gable roof and fillets, full pitch, same boundary conditions) over the stations nearest xs_mm. Returns (max K, x mm)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import e5_channel_2d as c2
    best = (0.0, 0.0)
    for xm in xs_mm:
        r = c2.cell(res, xm * 1e-3, closeout=1.0e-3)
        if r["T_max"] > best[0]:
            best = (float(r["T_max"]), r["x_mm"])
    return best


def thermal(base, v, roof_points, ra_curve="worst"):
    """1-D march with the real roof angles. Returns T peak, fuel spare, jacket dp, structure screen."""
    from bsep_sim.engine.analysis import analyze, stations
    from bsep_sim.engine.config import EngineConfig
    cfgd = make_config(base, v, roof_points, ra_curve=ra_curve)
    res = analyze(EngineConfig.model_validate(cfgd), ipa_table=True)
    s = res.summary
    st = stations(res)
    i = int(np.argmax(st["T_wg"]))
    est = wall2d_stations(res)
    t2d, x2d = max((t, x) for x, t in est)
    top = [x for x, t in sorted(est, key=lambda e: -e[1])[:N_OUTLINE]]
    t2o, x2o = outline2d_max(res, top) if top else (None, None)
    return dict(T2d_max_K=t2d, T2d_x_mm=x2d, T2d_margin_K=LIMIT_T - t2d, T2o_max_K=t2o, T2o_x_mm=x2o, T2o_margin_K=None if t2o is None else LIMIT_T - t2o, T_peak_K=float(st["T_wg"][i]), T_peak_x_mm=float(st["x"][i] * 1e3), T_margin_K=LIMIT_T - float(st["T_wg"][i]),
                dp_bar=s["c0_IPA_dp"] / 1e5, spare_bar=s["fuel_p_margin"] / 1e5, T_out_K=s["c0_IPA_T_out"], isp_sl=s["isp_sl_div"],
                structures_ok=bool(s.get("structures_ok", 0.0)), min_MS_proof=s.get("surv_min_MS_proof"), min_MS_burst=s.get("surv_min_MS_burst"),
                MS_buckle=s.get("surv_MS_buckle_steady"), shakedown=s.get("max_shakedown_ratio"), min_sf_rib=s.get("min_sf_rib"),
                min_sf_yield=s.get("min_sf_yield"), l_star=s.get("l_star_m"), thrust=s.get("thrust_sl"), v_max=s.get("u_max"))


def evaluate(args):
    """(base dict, design dict) -> record. Picklable for a process pool. Thermal runs only for designs that pass the print check."""
    base, v = args
    rec = dict(design=v)
    try:
        g = geometry(base, v)
        rec.update(g)
        if g.get("ok"):
            rec.update(thermal(base, v, g["roof_points"], ra_curve=RA_CURVE))
            rec["feasible"] = (rec["T_margin_K"] >= 0 and rec["spare_bar"] > 0 and rec["structures_ok"])
        else:
            rec["feasible"] = False
    except Exception as e:
        rec.update(ok=False, feasible=False, error=f"{type(e).__name__}: {e}")
    return rec


def load_base(path):
    return yaml.safe_load(open(path))
