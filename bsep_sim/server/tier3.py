# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tier 3: the heavy tasks, run on request in a worker process. Each task is `fn(cfg, params, ctx) -> dict`.

A task whose backing module is missing or has no public API yet raises NotAvailable ("not available in this build").
"""
from __future__ import annotations

import copy
import json
import logging
import math
import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np

from bsep_sim.engine import analysis as an
from bsep_sim.materials.registry import NoData
from bsep_sim.report.document import part_rows
from bsep_sim.server import compute, inputs, prep
from bsep_sim.textio import data_name, in_data, input_file, private_data

log = logging.getLogger(__name__)


class NotAvailable(RuntimeError):
    """The feature is not in this build (module missing or not yet exposing a public API)."""


class Ctx:
    """Progress and cancellation hooks (the worker replaces these)."""

    def progress(self, frac=None, msg=""):
        pass

    def check(self):
        pass

    def cancelled(self):
        return False

    def own_progress(self):
        """The task reports its own progress: the march's station count is no longer sent."""


def _res(cfg, ctx):
    ctx.progress(0.02, "cooling march")
    res, used, note = compute.analyse_cooled(cfg)
    return res


def _need_cooling(cfg):
    if cfg.cooling is None:
        raise ValueError("this task needs a cooling circuit in the config")


# --- wall sections, whole-engine and gas-flow heatmaps, 3-D surface -----------------------------------------------------
def wall2d(cfg, p, ctx):
    """2-D conduction (and elastic stress for IN718) in the wall at one or more stations: the half-cell mesh, nodal
    temperature and von Mises stress, the four screen points. Ring section, rectangular channel (docs/models/heat-wall-section.md). The
    stress is solved on the unrolled section with the temperatures of the ring."""
    _need_cooling(cfg)
    res = _res(cfg, ctx)
    st = res.regen.arrays()
    xs = p.get("x_mm") or [float(st["x"][int(np.argmax(st["T_wg"]))]) * 1e3]
    if not isinstance(xs, list) or len(xs) > 6:
        raise inputs.InputError([dict(path="x_mm", message="give 1 to 6 stations [mm from the throat]")])
    w2, _ = prep._tools()
    out, note = [], None
    for n, xmm in enumerate(xs):
        ctx.progress(0.1 + 0.8 * n / len(xs), f"wall section at x = {float(xmm):.1f} mm")
        i = int(np.argmin(np.abs(st["x"] - float(xmm) * 1e-3)))
        x = float(st["x"][i])
        r = float(res.contour.radius(x))
        w, h, t, pitch, b, _a, _dh = res.channels.section(x, r)
        hc, Tb, pc = float(st["h_c"][i]), float(st["T_b"][i]), float(st["p"][i])
        s = cfg.structures
        closeout = s.closeout_thickness if s is not None and s.closeout_thickness else w2.CLOSEOUT
        fe, T, m = w2.solve_cell(res.gas, x, res.liner.conductivity, w, b, t, h, hc, Tb, closeout, r, psi=float(st["psi_floor"][i]), lid=float(st["boil"][i] / st["psi_floor"][i]))
        try:
            stress = prep._stress(res, m, T, x, r, w, b, t, h, Tb, pc, i, st)
        except NoData as e:
            stress, note = None, str(e)
        tri = np.hstack([m.t[[0, 1, 2]], m.t[[0, 2, 3]]]).T
        differs, real, why = prep.printed_differs(cfg.cooling[0]), None, None
        if differs:
            try:
                real = _printed(prep.printed_cell(res, i, st, closeout))
            except ValueError as e:
                why = f"NOT CHECKED with the printed channel shape: {e}"
        out.append(dict(x_mm=x * 1e3, width_mm=w * 1e3, rib_mm=b * 1e3, liner_mm=t * 1e3, height_mm=h * 1e3, closeout_mm=closeout * 1e3,
                        pitch_mm=(w + b) * 1e3, closeout_assumed=not (s is not None and s.closeout_thickness),
                        march=dict(T_wg=float(st["T_wg"][i]), T_wc=float(st["T_wc"][i]), q_MW_m2=float(st["q"][i]) * 1e-6, T_b=Tb),
                        fe=fe, points=prep.points_table(m, T, stress, w, t),
                        mesh=dict(x_mm=m.p[0] * 1e3, depth_mm=m.p[1] * 1e3, triangles=tri, **_cell_fields(m, T, stress),
                                  note="half cell about the channel centre line (x = 0), mirror for the full cell. Hot gas at depth 0. Conduction is solved on the ring and drawn unrolled, x = arc at the channel floor"),
                        outline_mm=prep.channel_outline(w, h, cfg.cooling[0].roof_gable_deg, cfg.cooling[0].corner_fillet,
                                                         roof=(res.channels.apex(x, h), res.channels.roof_facets(x)[2] * h))
                        if differs else None, printed=real, printed_note=why))
    return dict(task="wall2d", stations=out, stress_note=note)


def _cell_fields(m, T, s):
    """The fields of a wall cell as plain numbers for the page."""
    return dict(T=T, **({k: None for k in ("vm_MPa", "hoop_MPa", "axial_MPa", "use", "move_um")} if s is None else dict(
        vm_MPa=s["vm"], hoop_MPa=s["hoop"], axial_MPa=s["axial"], move_um=s["move"] * 1e6, use=[float(v / y) if q <= s["T_end"] else None for v, y, q in zip(s["vm"], s["sy"], T)])))


def _printed(cell):
    """The cell with the printed channel shape: its mesh over one whole pitch, and the highest values on the hot face and on the channel wall."""
    m, T, s, line, edges = cell
    hot, wet = np.unique(m.facets[:, edges["hot"]]), np.unique(m.facets[:, np.concatenate([edges[k] for k in ("floor", "sides", "lid")])])
    hot = hot[np.argsort(m.p[0, hot])]
    at = None if s is None else int(wet[np.argmax(s["vm"][wet])])
    return dict(T_wg_max=float(T[hot].max()), T_wg_mean=float(np.trapezoid(T[hot], m.p[0, hot]) / np.ptp(m.p[0, hot])),
                vm_hot=None if s is None else float(s["vm"][hot].max()), vm_wet=None if s is None else float(s["vm"][at]), wet_mm=None if s is None else (m.p[:, at] * 1e3).tolist(), outline_mm=line * 1e3,
                mesh=dict(x_mm=m.p[0] * 1e3, depth_mm=m.p[1] * 1e3, triangles=np.hstack([m.t[[0, 1, 2]], m.t[[0, 2, 3]]]).T, whole=True, **_cell_fields(m, T, s)))


def wall_line(cfg, p, ctx):
    """Temperature and stress of the wall at many stations along the first cooled leg, each from its own 2-D cell with the printed channel shape: the values through the
    wall at the middle of a rib, and under hot the largest across the hot face. The page draws straight lines between the stations."""
    from bsep_sim.structures import printed_cell as pc
    _need_cooling(cfg)
    n = p.get("n", 40)
    if isinstance(n, bool) or not isinstance(n, int) or not 2 <= n <= 120:
        raise inputs.InputError([dict(path="n", message="2 to 120 stations")])
    res = _res(cfg, ctx)
    st, s = res.regen.arrays(), cfg.structures
    w2, _ = prep._tools()
    closeout = s.closeout_thickness if s is not None and s.closeout_thickness else w2.CLOSEOUT
    o = np.argsort(st["x"])
    xs = st["x"][o]
    rs = np.array([float(res.contour.radius(float(x))) for x in xs])
    close = np.cumsum(0.3 + (rs.min() / rs) ** 2)                        # the stations lie closer together round the throat
    near = np.searchsorted(close, np.linspace(close[0], close[-1], min(n, len(o)))).clip(0, len(o) - 1)
    at = sorted({int(np.argmax(st["T_wg"])), *o[near].tolist()}, key=lambda i: st["x"][i])
    rows, skipped = [], []
    for k, i in enumerate(at):
        ctx.check()
        x = float(st["x"][i])
        ctx.progress(0.05 + 0.93 * k / len(at), f"wall cell {k + 1} of {len(at)}, x = {x * 1e3:.0f} mm")
        try:
            m, T, f, _, edges = prep.printed_cell(res, i, st, closeout, pc.LIGHT)
        except ValueError as e:
            skipped.append(dict(x_mm=x * 1e3, why=str(e)))
            continue
        rib = np.nonzero(m.p[0] >= m.p[0].max() - 1e-12)[0]
        rib = rib[np.argsort(m.p[1, rib])]
        hot = np.unique(m.facets[:, edges["hot"]])
        v = _cell_fields(m, T, f)
        top = {q: None if v[q] is None or any(v[q][j] is None for j in hot) else float(max((v[q][j] for j in hot), key=abs)) for q in ("T", "vm_MPa", "hoop_MPa", "axial_MPa", "use")}
        rows.append(dict(x_mm=x * 1e3, r_mm=float(res.contour.radius(x)) * 1e3, depth_mm=m.p[1, rib] * 1e3, hot=top,
                         **{q: None if v[q] is None else [v[q][j] for j in rib] for q in ("T", "vm_MPa", "hoop_MPa", "axial_MPa", "use")}))
    return dict(task="wall_line", stations=rows, skipped=skipped, x_mm=xs * 1e3, r_mm=rs * 1e3, circuits=len(res.circuits), printed=prep.printed_differs(cfg.cooling[0]))


def engine_section(cfg, p, ctx):
    """Whole-engine half section raster: gas core (1-D isentropic temperature), liner, coolant, closeout."""
    _need_cooling(cfg)
    res = _res(cfg, ctx)
    g = prep.engine_section(res, exaggerate=float(p.get("exaggerate", 1.0)), show_gas=bool(p.get("show_gas", True)),
                                nx=int(min(p.get("nx", 480), 900)), ny=int(min(p.get("ny", 420), 700)))
    return dict(task="engine_section", unit="K", **{k: v for k, v in g.items() if k != "grey"}, grey=g["grey"],
                grey_legend={"1": "closeout", "2": "uncooled wall"})


def _plume_point(cfg, p):
    """The design at another chamber pressure (params pc_bar, throat and contour held) and at an altitude (params alt_km, US76)."""
    o = {}
    pc, alt = p.get("pc_bar"), p.get("alt_km")
    if pc is not None:
        if not (isinstance(pc, (int, float)) and math.isfinite(pc) and pc > 0):
            raise inputs.InputError([dict(path="pc_bar", message="a chamber pressure above 0 bar")])
        if not cfg.chamber.contour_xr:       # a thrust-sized throat is sized once, at the design chamber pressure
            r_t = an.analyze(cfg).contour.r_t
            cfg = cfg.model_copy(update=dict(chamber=cfg.chamber.model_copy(update=dict(thrust=None, r_t=r_t))))
        o["pc"] = pc * 1e5
    if alt is not None:
        from bsep_sim.flight import atmosphere
        if not (isinstance(alt, (int, float)) and 0 <= alt <= 86):
            raise inputs.InputError([dict(path="alt_km", message="an altitude from 0 to 86 km")])
        o["p_amb"] = atmosphere.pressure(alt * 1e3)
    return cfg.model_copy(update=dict(operating=cfg.operating.model_copy(update=o))) if o else cfg


def flow(cfg, p, ctx):
    """Gas-flow field (2-D Euler, bsep_sim.cfd.euler2d, inviscid, no wall heat flux) for the nozzle, optionally with the plume
    (indicative only: PLUME_NOT_STEADY), resampled to a grid for every quantity at once. alt_km and pc_bar move the operating point,
    crop_d is the length of plume kept behind the exit and crop_r the half width, both in exit diameters."""
    try:
        from bsep_sim.cfd import euler2d
    except ImportError as e:
        raise NotAvailable(f"gas-flow solver not available in this build ({e})") from e
    if not hasattr(euler2d, "from_engine"):
        raise NotAvailable("gas-flow solver not available in this build (cfd.euler2d.from_engine missing)")
    plume = bool(p.get("plume", False))
    quality = p.get("quality", "fast")
    if quality not in ("fast", "fine"):
        raise inputs.InputError([dict(path="quality", message="fast or fine")])
    cfg = _plume_point(cfg.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None, injector_face=None, screens=None)), p)
    res = an.analyze(cfg)
    ctx.progress(0.05, "gas-flow solve" + (" with plume" if plume else ""))
    def step(frac, msg=""):
        ctx.check()
        ctx.progress(0.05 + 0.85 * frac, msg)
    field = prep.solve_flow(res, plume, quality, progress=step)
    ctx.progress(0.9, "resampling")
    d_e = 2 * float(res.contour.r[-1]) * 1e3
    g = prep.flow_grids(field, x_crop_mm=(res.contour.x_exit * 1e3 + float(p.get("crop_d", 4.7)) * d_e) if plume else None, nx=int(min(p.get("nx", 420), 700)),
                        nr=int(min(p.get("nr", 150), 300)))
    if p.get("crop_r"):                         # the plume view: rows within crop_r exit diameters of the axis, and the quantities it draws
        keep = np.abs(g["r"]) <= float(p["crop_r"]) * d_e
        g["r"], g["grids"] = g["r"][keep], {k: dict(v, z=v["z"][keep]) for k, v in g["grids"].items() if k in ("mach", "T", "p")}
    from bsep_sim.nozzle import flow_lines
    L = flow_lines.lines(field)
    mm = lambda q: dict(x=np.round(np.asarray(q["x"]) * 1e3, 3), r=np.round(np.asarray(q["r"]) * 1e3, 3))
    lines = dict(streamlines=[dict(share=s["share"], **mm(s)) for s in L["streamlines"]], sonic=mm(L["sonic"]) if L["sonic"] else None,
                 sonic_axis_mm=L["x_axis"] * 1e3 if L["sonic"] else None, sonic_wall_mm=L["x_wall"] * 1e3 if L["sonic"] else None)
    return dict(task="flow", lines=lines, plume=plume, quality=quality, flags=field.flags, summary=field.summary, one_d=dict(
        thrust_amb=res.thrust, mdot=res.mdot, cd=res.summary.get("cd_inviscid"), pc=cfg.operating.pc, p_amb=cfg.operating.p_amb,
        separated=res.summary.get("nozzle_separated"), pe_over_psep=res.summary.get("pe_over_psep")), **g)


def surface(cfg, p, ctx):
    """3-D wall surface data: quantity along x on a body of revolution plus the channel centre lines."""
    _need_cooling(cfg)
    q = p.get("quantity", "T_wg")
    if q not in ("T_wg", "q", "T_b", "T_wc", "p"):
        raise inputs.InputError([dict(path="quantity", message="one of T_wg, T_wc, T_b, q, p")])
    res = _res(cfg, ctx)
    c0 = res.circuits[0]
    nx, nth = int(min(p.get("nx", 140), 400)), int(min(p.get("nth", 72), 180))
    xs = np.linspace(*c0["x_range"], nx)
    a = res.regen.arrays()
    o = np.argsort(a["x"])
    scale = {"q": 1e-6, "p": 1e-5}.get(q, 1.0)
    unit = {"q": "MW/m2", "p": "bar(abs)"}.get(q, "K")
    v = np.interp(xs, a["x"][o], a[q][o]) * scale
    r = np.interp(xs, res.contour.x, res.contour.r)
    paths = []
    for i, c in enumerate(res.circuits):
        px, py, pz = prep.channel_paths(res, np.linspace(c["x_range"][0], c["x_range"][1], nx), i)
        paths.append(dict(circuit=i, x_mm=px, y_mm=py, z_mm=pz, note="None separates channels"))
    return dict(task="surface", quantity=q, unit=unit, x_mm=xs * 1e3, r_mm=r * 1e3, value=v, n_theta=nth,
                note="surface of revolution: point (x, r cos a, r sin a), a = 0..2 pi in n_theta steps, colour = value(x)",
                channel_paths=paths)


# --- transient, throttle, stress, three-fire ----------------------------------------------------------------------------
def transient(cfg, p, ctx):
    _need_cooling(cfg)
    from bsep_sim.engine.config import Transient
    res = _res(cfg, ctx)
    tc = cfg.transient or Transient()
    if tc.closeout_thickness is None and cfg.structures is not None and cfg.structures.closeout_thickness:
        tc = tc.model_copy(update=dict(closeout_thickness=cfg.structures.closeout_thickness))
    ctx.progress(0.3, "transient")
    run = an.transient(res, tc)
    r = run.result
    step = max(1, len(r.t) // 600)
    out = dict(task="transient", summary=run.summary, boiling_check=run.boiling_check, flags=run.flags, t=r.t[::step], T_wg_max=r.T_wg.max(axis=1)[::step],
               T_wc_max=r.T_wc.max(axis=1)[::step], T_b_out=r.T_b[:, -1][::step], p_in=r.p[:, 0][::step],
               Q_gas=r.Q_gas[::step], Q_coolant=r.Q_coolant[::step], pc_n=run.inputs["pc_n"][::step],
               mdot=run.inputs["mdot"][::step])
    from bsep_sim.server import figures
    out["frames"] = figures.transient_frames(run)
    out["cases"] = figures.transient_cases(run)
    if run.soak is not None:                       # soak-back after the flow has stopped (transient.soak_time), both boiling bounds
        out["soak"] = {b: dict(t=v.t, T_wc_max=v.T_wc.max(axis=1), T_closeout_max=v.T_closeout.max(axis=1), T_b_max=v.T_b.max(axis=1),
                               liquid_fraction=v.liquid @ v.m0 / v.m0.sum(), summary=v.summary()) for b, v in run.soak.items()}
    if p.get("stress"):
        ctx.progress(0.8, "start-up stress")
        r2 = copy.copy(res)
        r2.config = cfg
        out["startup_stress"] = an.startup_stress(r2, run)
    return out


def throttle(cfg, p, ctx):
    _need_cooling(cfg)
    pcs = p.get("pc_bar")
    if not isinstance(pcs, list) or not 1 <= len(pcs) <= 12 or not all(isinstance(v, (int, float)) and v > 0 for v in pcs):
        raise inputs.InputError([dict(path="pc_bar", message="a list of 1 to 12 chamber pressures [bar]")])
    ctx.progress(0.05, "throttle map")
    rows = an.throttle_map(cfg, [v * 1e5 for v in pcs], workers=1)
    return dict(task="throttle", rows=rows)


def stress(cfg, p, ctx):
    """Wall margin screen on the cooled result (cyclic life, yield, shakedown): the structures block must be present."""
    _need_cooling(cfg)
    if cfg.structures is None:
        raise ValueError("no structures block in the config")
    res = _res(cfg, ctx)
    r = copy.copy(res)
    r.summary, r.flags, r.config = dict(res.summary), [], cfg
    ctx.progress(0.3, "structures screen")
    an._structures(r)
    an._survival(r)
    keep = {k: v for k, v in r.summary.items() if k not in res.summary or res.summary[k] != v}
    rows = sorted(getattr(r, "structures", None) or [], key=lambda s: s.x)
    cols = {}
    if rows:
        cols = dict(x_mm=[s.x * 1e3 for s in rows], T_wg=[s.T_wg for s in rows], T_wc=[s.T_wc for s in rows], dp_bar=[s.dp * 1e-5 for s in rows],
                    sf_yield=[s.sf_yield for s in rows], sf_yield_tube=[s.sf_yield_tube for s in rows], sf_rib=[s.sf_rib for s in rows],
                    shakedown_ratio=[s.shakedown_ratio for s in rows], melan_hot=[s.stress.melan_hot for s in rows],
                    life_cycles=[s.life_cycles for s in rows], eps_mismatch=[s.eps_mismatch for s in rows])
    st = cfg.structures
    keep.update({k: r.summary[k] for k in ("structures_ok", "structures_extrapolated_props", "structures_beyond_data") if k in r.summary})
    if getattr(r, "structures_missing", None):
        keep["structures_missing"] = list(r.structures_missing)
    from bsep_sim.structures import checks
    pressure = [dict(check=q[0], value=q[1], limit=q[2], status=q[3]) for q in part_rows(r)[1:]]
    return dict(task="stress", summary=keep, flags=[f for f in r.flags if not f.startswith("SURVIVAL")], pressure=pressure, stations=cols, fatigue=checks.fatigue_row(r),
                conditions=dict(tensile=st.tensile_condition, modulus=st.modulus_condition, expansion=st.expansion_condition,
                                required_sf_yield=st.required_sf_yield, required_cycles=st.required_cycles))


THREE_FIRES_TOOL = "bsep_sim/structures/three_fires.py"
NO_THREE_FIRES = ("The three-fire check is not part of this version, so the wall is not checked for repeated fires. Its solver is not in this copy. The yield, shakedown, life, proof, burst, buckling and creep checks on this page do not need it.")


def unavailable() -> dict:
    """{task: reason} of the tasks whose code this copy does not hold. The pages show the reason in place of the run button."""
    return {} if (prep.ROOT / THREE_FIRES_TOOL).is_file() else {"three_fires": NO_THREE_FIRES}


def three_fires(cfg, p, ctx):
    """Three-fire survival check of an IN718 wall (structures/three_fires.py): a 2-D cyclic elastic-plastic slice at the throat and at the
    hottest station, five failure modes, a verdict per property bracket. About 2 minutes. The rows stay on disk for three_fires_cycles."""
    if "three_fires" in unavailable():
        raise NotAvailable(NO_THREE_FIRES)
    import pandas as pd
    from bsep_sim.server import st_tasks
    from bsep_sim.structures import three_fires as tf
    case = p.get("case", "asis")
    if case not in tf.CASES:
        raise inputs.InputError([dict(path="case", message="one of " + ", ".join(tf.CASES))])
    rows, per, notes = tf.run(cfg, case, progress=ctx.progress)
    out = st_tasks.three_fires_file(cfg, case)
    out.parent.mkdir(exist_ok=True)
    pd.DataFrame(per).to_csv(out.with_name(out.stem + "_perfire.csv"), index=False)
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    return dict(task="three_fires", case=case, rows=df.to_dict("records"), file=out.name, limits=notes + ["A 2-D slice cannot see the 3-D hot spot past the throat (docs/models/structures-chamber.md): this verdict covers the 2-D slice only"])


def fire(cfg, p, ctx):
    """One fire on the design frozen as hardware (engine.hardware.freeze, engine.offdesign.predict_fire): the crew sets two of
    chamber pressure, O/F, flows or delivery pressures; the answer is the performance, feed, wall and limit checks with sources."""
    try:
        from bsep_sim.engine import hardware as hw
        from bsep_sim.engine import offdesign as od
    except ImportError as e:
        raise NotAvailable(f"fixed-hardware check not available in this build ({e})") from e
    from pydantic import ValidationError
    try:
        S = od.FireSetting.model_validate(p.get("setting") or {})
    except ValidationError as e:
        raise inputs.InputError([dict(path=".".join(str(a) for a in x["loc"]) or "setting", message=x["msg"].removeprefix("Value error, ")) for x in e.errors()]) from e
    ctx.progress(0.1, "freezing the design as hardware")
    h = _hardware(cfg, p)
    ctx.own_progress()          # the solve repeats the cooling march several times: the one-march count would read as "taking longer than estimated"
    ctx.progress(None, "predicting the fire: several cooling marches, about 20 s")
    pred = od.predict_fire(h, S)
    pred.trapped = od.jacket_closed_in(h, pred)
    return dict(task="fire", hardware=h.name, **pred.to_dict())


def envelope(cfg, p, ctx):
    """Allowed region of the fixed hardware on a (chamber pressure, O/F) map: a coarse grid of predictions (cached on disk by the
    hardware's fingerprint; the first run takes minutes on one core) interpolated to a fine grid, with every held limit applied.
    Limits, burn time and the plotted axis change the map in milliseconds once the grid exists."""
    try:
        from bsep_sim.engine import hardware as hw
        from bsep_sim.engine import offdesign as od
    except ImportError as e:
        raise NotAvailable(f"fixed-hardware check not available in this build ({e})") from e
    import numpy as np
    pcr, ofr = p.get("pc_bar") or [None, None], p.get("of") or [None, None]
    o = cfg.operating
    pc_lo, pc_hi = (pcr[0] if pcr[0] else o.pc / 1e5 * 0.5), (pcr[1] if pcr[1] else o.pc / 1e5 * 1.25)
    of_lo, of_hi = (ofr[0] if ofr[0] else o.of * 0.75), (ofr[1] if ofr[1] else o.of * 1.35)
    n_pc, n_of = int(min(max(p.get("n_pc_nodes", 6), 2), 12)), int(min(max(p.get("n_of_nodes", 5), 2), 10))
    if not (0 < pc_lo < pc_hi and 0 < of_lo < of_hi):
        raise inputs.InputError([dict(path="pc_bar", message="lowest must be below highest, both positive")])
    ctx.progress(0.05, f"freezing the design. {n_pc * n_of} fixed-hardware points (cached after the first run)")
    h = _hardware(cfg, p)
    g = od.envelope_grid(h, od.grid_line(pc_lo * 1e5, pc_hi * 1e5, n_pc, o.pc), od.grid_line(of_lo, of_hi, n_of, o.of), workers=1, cache=True)
    ctx.progress(0.95, "applying the limits")
    burn = p.get("burn")
    m = od.envelope_map(g, h, n_pc=int(min(p.get("n_pc", 50), 120)), n_of=int(min(p.get("n_of", 40), 100)), axis=p.get("axis", "pc"), burn=burn)
    d = m.to_dict()
    d.update(task="envelope", hardware=h.name, grid_seconds=g.seconds, nodes=[int(len(g.pc)), int(len(g.of))], node_unsolved=int((~g.ok).sum()),
             node_reasons=sorted({str(r) for r in g.reason.ravel() if r})[:8])
    return d


def _hardware(cfg, p=None):
    """The design frozen as hardware, or a saved as-built hardware file (configs/hardware/<name>.hardware.yaml) named by params.hardware."""
    from bsep_sim.engine import hardware as hw
    name = (p or {}).get("hardware")
    if name and str(name).startswith("upload:"):
        from bsep_sim.server import wiring
        return hw.Hardware.load(wiring.hardware_path(name))
    if name:
        f = inputs.safe_child(inputs.CONFIGS / "hardware", str(name), suffix=".hardware.yaml")
        if not f.is_file():
            raise inputs.InputError([dict(path="hardware", message=f"no hardware file {name!r} in configs/hardware")])
        return hw.Hardware.load(f)
    _need_cooling(cfg)
    return hw.freeze(cfg)


def hardware_files(cfg, p, ctx):
    d = inputs.CONFIGS / "hardware"
    from bsep_sim.server import wiring
    return dict(task="hardware_files", files=([f.name[:-len(".hardware.yaml")] for f in sorted(d.glob("*.hardware.yaml")) if not f.name.startswith(".")] if d.is_dir() else []) + wiring.hardware_names())


_SETTING_WORDS = dict(pc="chamber pressure", of="mixture ratio (O/F)", mdot_ox="oxidiser flow", mdot_fuel="fuel flow", mdot_total="total flow",
                      p_ox_delivery="oxidiser delivery pressure", p_fuel_delivery="fuel delivery pressure", p_ox_supply="oxidiser supply pressure",
                      p_fuel_supply="fuel supply pressure", valve_cda_ox="oxidiser valve flow area", valve_cda_fuel="fuel valve flow area",
                      fuel_T="fuel temperature", ox_T="oxidiser temperature", p_amb="ambient pressure", eta_cstar="c* efficiency", cd_throat="throat discharge coefficient",
                      burn="burn time", heat_factor="heat-load factor", p_jacket_out="held jacket outlet pressure", jacket_orifice_cda="restrictor flow area",
                      silica_thickness="silica thickness", coolant_fraction="coolant fraction")


def plain_setting_error(z, path="setting"):
    """One pydantic error of a FireSetting as a plain sentence: no field codes, no library wording."""
    loc = [str(a) for a in z.get("loc", ()) if a not in ("function-after", "function-plain")]
    name = _SETTING_WORDS.get(loc[-1], loc[-1].replace("_", " ")) if loc else "this setting"
    t, ctx, msg = z.get("type", ""), z.get("ctx") or {}, z.get("msg", "")
    if t == "greater_than":
        text = f"The {name} must be above zero."
    elif t == "less_than_equal":
        text = f"The {name} must be at most {ctx.get('le')}."
    elif t in ("float_parsing", "float_type", "missing"):
        text = f"The {name} must be a number."
    elif "give exactly two" in msg:
        n = msg.split("(got ")[1].split(":")[0] if "(got " in msg else "a different number"
        text = ("Give exactly two of: chamber pressure, mixture ratio (O/F), oxidiser flow, fuel flow, total flow, oxidiser delivery pressure, "
                f"fuel delivery pressure. {n} were given.")
    elif "valve_cda" in msg or "p_" in msg and "supply" in msg:
        text = "A supply pressure and its valve flow area go together, and neither goes with a delivery pressure for the same propellant."
    else:
        text = msg.removeprefix("Value error, ")
        for k, v in sorted(_SETTING_WORDS.items(), key=lambda kv: -len(kv[0])):
            text = text.replace(k, v)
        text = text[:1].upper() + text[1:]
    return dict(path=path, message=text)


def _setting(od, d, path="setting"):
    from pydantic import ValidationError
    try:
        return od.FireSetting.model_validate(d or {})
    except ValidationError as e:
        raise inputs.InputError([plain_setting_error(z, path) for z in e.errors()]) from e


PLAN_S = {False: 27, True: 15}      # s for one fire at one heat load, by fast mode. Measured: 27 s in full, 2 to 13 s fast with the computer idle and 16 s on a laptop running other calculations


def plan(cfg, p, ctx):
    """Test plan: each planned fire predicted at every heat-load factor of the spread, with settings, expected sensor ranges, abort limits
    and the go / stop rule against the previous fire (engine.offdesign.plan_fires). Slow: PLAN_S seconds for one fire at one heat load, as most heat loads take several predictions to match."""
    from bsep_sim.engine import offdesign as od
    fires = p.get("fires")
    if not isinstance(fires, list) or not 1 <= len(fires) <= 6:
        raise inputs.InputError([dict(path="fires", message="give 1 to 6 planned fires")])
    ctx.own_progress()
    ctx.progress(0.05, "freezing the design as hardware")
    h = _hardware(cfg, p)
    fs = [_setting(od, f, f"fires.{i}") for i, f in enumerate(fires)]
    minutes = math.ceil(len(fs) * 4 * PLAN_S[bool(p.get("fast", False))] / 60)
    ctx.progress(0.1, f"{len(fs)} fire(s) at 4 heat loads each, about {max(2, minutes)} minutes in all")
    nf = len(od.DEFAULT_SPREAD)
    done = [0]
    t0 = time.monotonic()
    orig = od._plan_job

    def counted(job):
        k = done[0]
        left = f", about {(time.monotonic() - t0) / k * (len(fs) * nf - k) / 60:.1f} minutes left at this rate" if k >= 2 else ""
        ctx.progress(0.1 + 0.85 * k / (len(fs) * nf), f"fire {k // nf + 1} of {len(fs)}, heat load {k % nf + 1} of {nf}{left}")
        ctx.check()
        r = orig(job)
        done[0] += 1
        return r

    od._plan_job = counted      # workers=1 runs the jobs in this process, one after the other: this gives the page a real count
    try:
        tp = od.plan_fires(h, fs, workers=1, startup=bool(p.get("startup", False)), fast=bool(p.get("fast", False)))
    finally:
        od._plan_job = orig
    ctx.progress(0.97, "tabulating the plan")
    lims = []
    try:
        for name, key, limit, caution, kind, _s, source, offset in od._limit_defs(h, None):
            lims.append(dict(name=name, key=key, limit=limit, caution=caution, kind=kind, source=source, offset=offset))
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError) as e:      # NoData is a ValueError. The plan itself must still come back
        log.exception("red-line limit table of the test plan")
        lims = []
        tp.notes = list(tp.notes) + [f"The red-line limit table could not be built: {type(e).__name__}: {e}"]
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        tp.to_html(Path(td) / "plan.html")
        sheet = (Path(td) / "plan.html").read_text(encoding="utf-8")
    return dict(task="plan", hardware=h.name, rows=tp.rows(), spread=tp.spread, notes=tp.notes, real_limits=lims, p_amb=h.config.operating.p_amb, html=sheet)


def delivered(cfg, p, ctx):
    """Delivered thrust and Isp of one design (divergence, boundary layer, kinetics); needs a losses block."""
    if cfg.losses is None:
        raise NotAvailable("this design has no losses block")
    return dict(task="delivered", **compute.delivered_losses(cfg))


def restrictor(cfg, p, ctx):
    """A jacket-outlet restrictor for a fire whose fuel boils in the jacket: the largest orifice that keeps the fuel liquid when it is
    fitted (engine.offdesign.largest_outlet_orifice) and the jacket outlet pressure it gives. With `p_jacket_out_bar` the pressure is given
    and the orifice that holds it is sized."""
    from bsep_sim.engine import offdesign as od
    h = _hardware(cfg, p)
    S = _setting(od, p.get("setting")).model_copy(update=dict(p_jacket_out=None, jacket_orifice_cda=None))
    given = p.get("p_jacket_out_bar")
    if given is not None and not (isinstance(given, (int, float)) and 1 < given < 400):
        raise inputs.InputError([dict(path="p_jacket_out_bar", message="a pressure between 1 and 400 bar")])
    try:
        if given is None:
            ctx.progress(0.1, "finding the largest restrictor that keeps the fuel liquid")
            cda = od.largest_outlet_orifice(h, S)
            none = "Either this fire needs no restrictor, or none keeps its fuel liquid."
        else:
            ctx.progress(0.5, "sizing the orifice")
            cda = od.size_outlet_orifice(h, S, float(given) * 1e5)
            none = "The natural jacket outlet pressure is already at or above that pressure: no restrictor is needed for it."
        if not cda:
            return dict(task="restrictor", ok=False, message=none)
        cda = math.floor(cda * 1e7) / 1e7           # whole 0.1 mm2, rounded to the safe side
        ctx.progress(0.9, "checking the fire with the restrictor fitted")
        pr = od.predict_fire(h, S.model_copy(update=dict(jacket_orifice_cda=cda)), fast=True, suggest_backpressure=False)
        if not pr.ok:
            return dict(task="restrictor", ok=False, message=f"With that restrictor ({cda * 1e6:.1f} mm2) fitted the fire still does not solve: {pr.infeasible}. Hold a higher pressure.")
    except (ValueError, RuntimeError) as e:
        return dict(task="restrictor", ok=False, message=str(e))
    return dict(task="restrictor", ok=True, p_jacket_out=pr.performance["pc"] + pr.injector["dp_fuel"] + pr.injector["dp_orifice_fuel"], cda=cda, edge=given is None, hardware=h.name)


def _fire_series(f, ch, p_amb, window, n=360):
    """Measured traces of one AEL fire for the After-the-fire plot: time and SI values of a few channels, thinned to about n points.
    Data preparation only; None when the file is not AEL or a channel is missing."""
    import numpy as np
    from bsep_sim.data import ael, stand_maps
    J1 = stand_maps.J1
    want = {"pc": ch.get("pc"), "thrust": ch.get("thrust") or J1["thrust_axial"][0], "T_jacket_out": ch.get("T_jacket_out"),
            "p_fuel_delivery": J1["p_ipa_delivery"][0], "mdot_ox": ch.get("mdot_ox") or J1["mdot_lox"][0], "mdot_fuel": ch.get("mdot_fuel") or J1["mdot_ipa"][0]}
    out = {}
    try:
        with ael.AELFile(f) as a:
            for k, cid in want.items():
                if not cid or cid not in a.channel_ids:
                    continue
                c = a.channel(cid)
                t = np.asarray(c.time, float)
                v = np.asarray(ael.to_si(c.data, c.units, p_atm_pa=p_amb), float)
                lo, hi = (window[0] - 2.0, window[1] + 2.0) if window else (t[0], t[-1])
                sel = (t >= lo) & (t <= hi)
                t, v = t[sel], v[sel]
                step = max(1, len(t) // n)
                out[k] = (t[::step], v[::step])
    except Exception:       # noqa: BLE001 - the plot is optional
        return None
    if not out:
        return None
    return dict(series={k: dict(t=[round(float(x), 4) for x in tt], v=[float(x) for x in vv]) for k, (tt, vv) in out.items()}, window=list(window) if window else None)


def after_fire(cfg, p, ctx):
    """Load a measured fire (reduced CSV, one row of a reduced-tests CSV, or AEL HDF5; files under data/ only), compare it with the
    prediction and infer what it says (engine.offdesign.compare_fire); with `next`, re-predict a planned fire with the inferred values.
    A text file of another logger comes with its channel `map` and may come with its steady `window` (data/daq.py)."""
    from bsep_sim.engine import offdesign as od
    rel = str(p.get("path") or "")
    f = input_file(rel, working_dir=False)
    mapped = None
    if p.get("map"):
        from bsep_sim.data import daq
        mapped, read = _testdata_tasks._analyse(p)
        if mapped.p_amb is None:
            raise inputs.InputError([dict(path="p_amb", message="give the ambient pressure of the day: the predicted thrust depends on it")])
    elif not in_data(f) or not f.is_file() or f.suffix.lower() not in (".csv", ".h5", ".hdf5"):
        raise inputs.InputError([dict(path="path", message="choose a .csv or .h5 file inside the data/ folder")])
    p_amb = 101325.0 if p.get("p_amb") is None else float(p["p_amb"])
    label = str(p.get("label") or f.stem)[:80]
    h = _hardware(cfg, p)
    ctx.progress(0.1, "reading the fire")
    if mapped is not None:
        try:
            m = daq.measured(mapped, read["window"], label)
        except ValueError as e:
            raise inputs.InputError([dict(path="window", message=str(e))]) from e
    elif f.suffix.lower() == ".csv":
        m = od.load_measured_row(f, p["test_id"], p_amb, label=label) if p.get("test_id") else od.load_measured_csv(f, p_amb, label=label)
    else:
        ch = p.get("channels") or {}
        if not isinstance(ch, dict) or not ch:
            raise inputs.InputError([dict(path="channels", message="an HDF5 file needs the channel ids of this engine's instruments, e.g. pc: PTX101")])
        m = od.load_measured_h5(f, p_amb, {str(k): str(v) for k, v in ch.items()}, label=label)
    ctx.progress(0.3, "comparing with the prediction and inferring")
    c = od.compare_fire(h, m, fire_label=label)
    out = dict(task="after_fire", hardware=h.name, **c.to_dict())
    if mapped is not None:
        lo, hi = max(read["window"][0] - 2.0, float(mapped.t[0])), min(read["window"][1] + 2.0, float(mapped.t[-1]))
        out["trace"] = dict(series={k: dict(t=[t for t, x in zip(v["t"], v["v"]) if x is not None], v=[x for x in v["v"] if x is not None]) for k, v in daq.series(mapped, 180, lo, hi).items()}, window=read["window"], events=read["events"])
    if f.suffix.lower() in (".h5", ".hdf5"):
        out["trace"] = _fire_series(f, {str(k): str(v) for k, v in (p.get("channels") or {}).items()}, p_amb, getattr(m, "window", None))
    if p.get("next"):
        ctx.progress(0.8, "predicting the next fire with the inferred values")
        out["next"] = od.repredict(h, _setting(od, p["next"], "next"), c.inferred).to_dict()
    return out


def ael_channels(cfg, p, ctx):
    """The channels of one AEL HDF5 file under data/ (id, recorded name, units, samples per second), for the channel-mapping step of After the fire."""
    from bsep_sim.data import ael
    rel = str(p.get("path") or "")
    f = input_file(rel, working_dir=False)
    if not in_data(f) or not f.is_file() or f.suffix.lower() not in (".h5", ".hdf5"):
        raise inputs.InputError([dict(path="path", message="choose an .h5 file inside the data/ folder")])
    try:
        with ael.AELFile(f) as a:
            ch = [dict(a.info(c), **a.timing(c)) for c in a.channel_ids]
            summary = str(a.meta.get("summary") or "")
    except Exception as e:      # noqa: BLE001
        raise inputs.InputError([dict(path="path", message=f"could not read this file as AEL data: {e}")])
    return dict(task="ael_channels", path=rel, summary=summary, channels=[{k: c[k] for k in ("id", "name", "units", "samples", "rate", "even")} for c in ch])


def datafiles(cfg, p, ctx):
    """Reduced-fire CSV and AEL HDF5 files under data/ (at most 400), for the After-the-fire picker."""
    import os
    q = str(p.get("q") or "").lower()
    out = []
    if p.get("fires"):          # the measured fires themselves: AEL files of the team test days and the reduced test tables
        for root, dirs, files in os.walk(private_data() / "r2s_drive"):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            here = [os.path.join(root, fn) for fn in files if not fn.startswith(".") and fn.lower().endswith((".h5", ".hdf5"))]
            out += [data_name(f) for f in here if in_data(f)]           # a link that leads out of the folder is left out
        for val in {inputs.DATA / "validation", private_data() / "validation"}:
            out += [data_name(val / fn) for fn in (os.listdir(val) if val.is_dir() else []) if fn.endswith("_tests.csv") and not fn.startswith(".") and in_data(val / fn)]
        return dict(task="datafiles", files=sorted(set(out)))
    for root, dirs, files in os.walk(inputs.DATA):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("literature", "extracted", "external", "h5_index", "gas_side", "ntrs")]
        for fn in files:
            if fn.startswith(".") or not fn.lower().endswith((".csv", ".h5", ".hdf5", ".txt", ".tsv", ".dat", ".xlsx", ".xlsm")):
                continue
            rel = os.path.relpath(os.path.join(root, fn), inputs.ROOT).replace(os.sep, "/")
            if q in rel.lower():
                out.append(rel)
        if len(out) >= 400:
            break
    return dict(task="datafiles", files=sorted(out)[:400])


def problem(cfg, p, ctx):
    """Fixed / solve / range / target / limit on any config path or optimiser metric (bsep_sim.optimise.problem.Problem). Core-only problems are
    instant; others run the full analysis per point (tens of seconds). Returns the solved values and the patch that applies them."""
    from bsep_sim.optimise import problem as pb
    q = p.get("quantities")
    if not isinstance(q, dict) or not 1 <= len(q) <= 12:
        raise inputs.InputError([dict(path="quantities", message="give 1 to 12 quantities with their states")])
    c2 = cfg.model_copy(update=dict(structures=None, transient=None, injector=None, injector_face=None)) if cfg.cooling else cfg
    try:
        pr = pb.Problem(c2, q)
        d = pr.dof()
        if not d.get("ok"):
            raise inputs.InputError([dict(path="quantities", message=d.get("message") or "the states cannot be solved as given")])
        ctx.progress(0.05, f"solving {len(d['unknown'])} unknown(s) against {len(d['equations'])} equation(s)")
        r = pr.solve(progress=lambda *a, **k: ctx.check(), cancel=lambda: ctx.cancelled())
    except pb.StateError as e:
        raise inputs.InputError([dict(path="quantities", message=str(e))]) from e
    return dict(task="problem", dof=d, **r)


def cold_flow(cfg, p, ctx):
    """Predicted cold-flow table: injector flow of each circuit against pressure drop, and jacket plus injector flow, for water or the
    propellant (engine.offdesign.cold_flow). Compare with the stand's cold-flow test before the first hot fire."""
    from bsep_sim.engine import offdesign as od
    h = _hardware(cfg, p)
    fl = [str(f).upper() for f in (p.get("fuel_fluid", "WATER"), p.get("ox_fluid", "WATER"))]
    if any(f not in ("WATER", "IPA", "LOX", "ETHANOL", "METHANE", "RP1") for f in fl):
        raise inputs.InputError([dict(path="fluid", message="one of water, IPA, LOX, ethanol, methane, RP1")])
    dps = p.get("dp_bar") or [4, 6, 8, 10, 12, 16, 20]
    if not isinstance(dps, list) or not 1 <= len(dps) <= 20 or not all(isinstance(v, (int, float)) and 0 < v < 400 for v in dps):
        raise inputs.InputError([dict(path="dp_bar", message="1 to 20 pressure drops between 0 and 400 bar")])
    T = float(p.get("T", 293.15))
    rows = od.cold_flow(h, fl[0], fl[1], T, [float(v) * 1e5 for v in dps])
    return dict(task="cold_flow", jacket_dp_note=od.jacket_dp_text(h) or None, hardware=h.name, fluids=fl, T=T, rows=rows, injector_cda=dict(fuel=h.effective_cda("fuel")[0], ox=h.effective_cda("ox")[0]),
                flags=h.old_n2o_area(), note="Each circuit alone, discharging to ambient. A water CdA is carried to the propellant by the held factor (1.000 to 1.003); no hot-flow effects.")


def heat_spread(cfg, p, ctx):
    """Peak hot-wall temperature of this design under each published heat load (and without the silica layer), so the headline is never one
    number. Each case is a cooling march (cached by the server)."""
    import json
    from bsep_sim.server import catalog
    _need_cooling(cfg)
    base = json.loads(cfg.model_dump_json())
    loads = [h for h in catalog.heat_loads() if not h.get("withdrawn") and not h["label"].startswith("Bartz")]
    cases = [(h["label"], h, True) for h in loads]
    if base.get("deposit"):
        cur = base.get("gas_side") or {}
        cases += [(h["label"] + ", no silica layer", h, False) for h in loads if (h.get("ratio_table") or None) == (cur.get("ratio_table") or None) and
                  abs((h.get("scale") or 1.0) - (cur.get("scale") if cur.get("scale") is not None else 1.0)) < 1e-9]
        if not any(c[2] is False for c in cases):
            cases.append(("this heat load, no silica layer", None, False))
    out = []
    for i, (label, h, keep_dep) in enumerate(cases):
        ctx.progress(i / max(len(cases), 1), f"heat load {i + 1} of {len(cases)}")
        d = json.loads(json.dumps(base))
        if h is not None:
            d["gas_side"] = dict(d.get("gas_side") or {}, scale=h.get("scale") or 1.0, ratio_table=h.get("ratio_table"))
        if not keep_dep:
            d["deposit"] = None
        c2, errs = inputs.validate(d)
        if c2 is None:
            out.append(dict(label=label, error=errs[0]["message"] if errs else "invalid", silica=keep_dep and bool(base.get("deposit"))))
            continue
        try:
            res, _, _ = compute.analyse_cooled(c2)
            jd = compute.judge_wall(res, c2, (compute.merged_limits(None, c2).get("T_wg_max") or {}).get("max"), n=12)          # with the heat that spreads sideways
            out.append(dict(label=label, T_wg_max=float(res.summary["T_wg_max"]) if jd is None else jd.T_wall, silica=bool(keep_dep and base.get("deposit"))))
        except (ValueError, RuntimeError) as e:
            out.append(dict(label=label, error=str(e)[:120], silica=bool(keep_dep and base.get("deposit"))))
    return dict(task="heat_spread", cases=out)


def nozzle(cfg, p, ctx):
    """An extension, cut-back or swap of the nozzle on the frozen hardware (nozzle.extension): thrust and Isp against altitude, separation,
    joint, cooling, mass and loads. Refusals (a continued parabola cannot pass its own limit, for example) come back as plain messages."""
    from pydantic import ValidationError
    from bsep_sim.engine import offdesign as od
    from bsep_sim.nozzle import extension as ex
    mode = p.get("mode")
    if mode not in ("extend", "cut", "swap"):
        raise inputs.InputError([dict(path="mode", message="one of extend, cut, swap")])
    h = _hardware(cfg, p)
    S = _setting(od, p.get("setting"))
    cls = ex.NozzleSwap if mode == "swap" else ex.NozzleChange
    try:
        ch = cls.model_validate(dict(p.get("change") or {}, **({} if mode == "swap" else dict(kind=mode))))
    except ValidationError as e:
        raise inputs.InputError([dict(path="change." + ".".join(str(a) for a in z["loc"]), message=z["msg"].removeprefix("Value error, ")) for z in e.errors()]) from e
    ctx.progress(0.1, "solving the engine and the new nozzle")
    if mode == "swap":
        r = ex.swap_nozzle(h, ch, S)
        return dict(task="nozzle", mode=mode, **{k: v for k, v in r.items() if k != "hardware"})
    r = ex.evaluate_extension(h, ch, S, losses=bool(p.get("losses", True)))
    return dict(task="nozzle", mode=mode, **r.to_dict())


# --- optimiser, sweeps, report ------------------------------------------------------------------------------------------
def _thin(df, objs, keep=40, tol=0.01):
    """Pareto points for display: drop near-duplicates (within tol of the range of every objective) and cap the count."""
    if df is None or not len(df) or not objs:
        return []
    cols = [c for c in (f"obj:{o.metric}@{o.case}" for o in objs) if c in df.columns]
    if not cols:
        return [int(i) for i in df["id"].head(keep)]
    rng = {c: (float(df[c].max() - df[c].min()) or 1.0) for c in cols}
    out, last = [], None
    for _, r in df.sort_values(cols[0]).iterrows():
        pt = [float(r[c]) for c in cols]
        if last is None or any(abs(pt[i] - last[i]) > tol * rng[c] for i, c in enumerate(cols)):
            out.append(int(r["id"]))
            last = pt
    if len(out) > keep:
        out = [out[int(round(i * (len(out) - 1) / (keep - 1)))] for i in range(keep)]
    return out


def _study_engine(r):
    """Name of the engine design a study was run on (its stored base config), or None when the study did not keep one."""
    b = r.base if isinstance(r.base, dict) else (r.spec.base if isinstance(r.spec.base, dict) else None)
    n = (b or {}).get("name")
    return str(n) if n else None


def stopped_early(r):
    """True for a saved study of the versions whose differential evolution stopped after one generation while no design was feasible
    (they do not store the code version). It may have ended too early."""
    d = r.designs
    if r.info.get("method") != "de" or r.info.get("code") or not len(d) or not {"tag", "feasible"} <= set(d.columns):
        return False
    m = r.spec.method
    first = d[d["tag"].astype(str).str.startswith("de")].head(max(5, m.popsize * len(r.spec.variables)))
    return bool(len(first)) and not first["feasible"].astype(bool).any()


def study_payload(r, name=None, mtime=None):
    """Plain-JSON view of a StudyResult for the browser: designs table, thinned front, sensitivity, configs to load."""
    import pandas as pd
    sp, df = r.spec, r.designs
    shown = df.head(1500)
    recs = shown.where(pd.notna(shown), None).to_dict("records")
    thin = _thin(r.pareto, sp.objectives)
    info, best_id = dict(r.info), r.best_id
    md = compute.melting_data(((r.base if isinstance(r.base, dict) else None) or (sp.base if isinstance(sp.base, dict) else None) or {}).get("liner", "IN718"))
    wall_cols = [c for c in df.columns if str(c).startswith(("T_wg_max_K@", "obj:T_wg_max_K", "con:T_wg_max_K"))]
    melted = set()
    if md and wall_cols:
        for rec in recs:     # a design above melting is never feasible, whatever limits the study carried (older saved studies had none)
            top = max((rec[c] for c in wall_cols if isinstance(rec.get(c), (int, float))), default=None)
            if rec.get("feasible") and top is not None and top > md[0]:
                was = "n_not_checked" if rec.get("status") == "not checked" else "n_ok"
                info[was] = max(0, int(info.get(was, 0)) - 1)
                rec.update(feasible=False, status="infeasible", reason=f"peak hot wall {top:,.0f} K is above melting ({md[0]:,.0f} K)")
                melted.add(rec["id"])
        if melted:
            info["n_infeasible"] = int(info.get("n_infeasible", 0)) + len(melted)
            if best_id is not None and int(best_id) in melted:
                best_id = None
        thin = [i for i in thin if i not in melted]
    ids = set(thin) | ({int(best_id)} if best_id is not None else set())
    near = info.get("closest") or {}
    if near.get("state") == "found" and near["id"] not in melted:
        ids.add(int(near["id"]))
    configs = {}
    for i in sorted(ids):
        try:
            configs[str(i)] = r.apply(i)
        except Exception as e:      # noqa: BLE001 - one bad design must not hide the rest
            configs[str(i)] = dict(error=str(e))
    try:
        not_checked = r.not_checked()
    except ValueError as e:                             # the stored base no longer loads
        not_checked = [f"NOT CHECKED: the base design of this study does not load, so what its pressure limits leave out is not known ({str(e).splitlines()[0]})"]
    return dict(name=name or sp.name, description=sp.description, mtime=mtime, not_checked=not_checked, engine=_study_engine(r), guard_label=compute.MELT_GUARD_LABEL, info=info, best_id=None if best_id is None else int(best_id),
                melted_ids=sorted(int(i) for i in melted), melting_K=None if not md else md[0],
                variables=[dict(path=v.path, label=v.title, unit=v.unit, scale=v.scale, low=v.low, high=v.high, kind=v.kind) for v in sp.variables],
                objectives=[dict(metric=o.metric, sense=o.sense, case=o.case, label=o.label or o.metric, col=f"obj:{o.metric}@{o.case}") for o in sp.objectives],
                constraints=[dict(metric=c.metric, op=c.op, limit=c.limit, label=c.label or c.metric, case=c.case, col=f"con:{c.metric}@{c.case}") for c in sp.constraints],
                cases=list(sp.cases), designs=recs, pareto_ids=thin, n_pareto=int(len(r.pareto)), sensitivity=r.sensitivity.where(pd.notna(r.sensitivity), None).to_dict("records"),
                verified=r.verified, stopped_early=stopped_early(r), configs=configs, truncated=len(df) > len(shown))


# a study started from the page: the most of each setting, the designs it may ask for in all, and how long and how large it may grow
STUDY_LIMITS = dict(designs=3000, minutes=60, memory_mb=1500, variables=12, objectives=4, constraints=20, cases=5, maxiter=200, popsize=50, generations=200, samples=1000, levels=50,
                    refine_evals=500, closest_evals=300, sweep_points=5000)


def study_limits_check(sp):
    """InputError that names the limit when a study asks for more than STUDY_LIMITS."""
    from bsep_sim.optimise.study import planned
    L, m = STUDY_LIMITS, sp.method
    used = dict(maxiter=m.name == "de", popsize=m.name in ("de", "nsga2"), generations=m.name == "nsga2", samples=m.name == "lhs", levels=m.name == "grid", refine_evals=bool(m.refine) or m.name == "refine", closest_evals=True)
    ask = {**{k: len(getattr(sp, k)) for k in ("variables", "objectives", "constraints", "cases")}, **{k: getattr(m, k) for k, on in used.items() if on}}
    if m.name == "grid":
        ask["levels"] = max([m.levels, *(v.levels or len(v.choices or ()) for v in sp.variables)])
    over = [f"{k.replace('_', ' ')} {v}, the limit is {L[k]}" for k, v in ask.items() if v > L[k]]
    if not over and planned(sp) > L["designs"]:
        over = [f"{planned(sp):,} designs, the limit is {L['designs']:,}"]
    if over:
        raise inputs.InputError([dict(path="spec.method", message="The study is too large for the page: " + ". ".join(over) + ". Make it smaller, or run it with bsep optimise.")])


def _memory_mb():
    """Present memory of this process in MB, None where the system does not give it (Windows)."""
    try:
        with open("/proc/self/status", encoding="ascii", errors="replace") as f:
            return next(int(x.split()[1]) / 1e3 for x in f if x.startswith("VmRSS:"))
    except (OSError, ValueError, StopIteration):
        pass
    if os.name != "posix":
        return None
    try:                                                                        # macOS
        r = subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True, encoding="ascii", errors="replace", timeout=5)
        return int(r.stdout) / 1e3
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


class Stopper:
    """Ends a study of the page when the user stops it, or at the time or memory limit. The memory is what the run has added since it began, so
    an earlier task of the same process does not count. `why` holds the limit that was met."""

    def __init__(self, ctx, limits=None, clock=time.monotonic, memory=_memory_mb):
        self.ctx, self.L, self.clock, self.memory, self.t0, self.why = ctx, limits or STUDY_LIMITS, clock, memory, clock(), ""
        self.m0 = memory()

    def __call__(self):
        if self.clock() - self.t0 > 60 * self.L["minutes"]:
            self.why = f"the time limit of {self.L['minutes']} minutes"
        elif self.m0 is not None and (self.memory() or 0) - self.m0 > self.L["memory_mb"]:
            self.why = f"the memory limit of {self.L['memory_mb'] / 1000:g} GB"
        return bool(self.why) or self.ctx.cancelled()


def _unfinished(spec, keep=12):
    """Where the designs of an unfinished app study are kept. The newest `keep` stay."""
    import hashlib
    from bsep_sim.server.workers import code_stamp
    d = inputs.RUNS / "studies" / ".unfinished"
    for f in sorted(d.glob("*.csv"), key=lambda q: q.stat().st_mtime, reverse=True)[keep:] if d.is_dir() else []:
        f.unlink(missing_ok=True)
    return d / (hashlib.sha1(f"{code_stamp()} {spec.model_dump_json()}".encode()).hexdigest()[:20] + ".csv")


def optimise(cfg, p, ctx):
    """Runs bsep_sim.optimise.Study on the given spec (StudySpec as JSON; base defaults to the current config). One worker.
    A stopped run is picked up again by the same study. `saved_only` gives what a stopped run has so far and runs nothing.
    Returns every design tried (infeasible and failed ones with their reason), the thinned front and the configs of the best, the nearest
    feasible and the front points, so the browser can load one."""
    try:
        from bsep_sim.optimise import Study, StudySpec
        from bsep_sim.optimise.study import StoredDesigns, read_designs
    except ImportError as e:
        raise NotAvailable(f"optimiser not available in this build ({e})") from e
    spec = dict(p.get("spec") or {})
    if not spec:
        raise inputs.InputError([dict(path="spec", message="give a study spec (see docs/models/optimise.md)")])
    spec.setdefault("name", "study")
    spec.setdefault("base", cfg.model_dump(mode="json"))
    if isinstance(spec.get("base"), str):
        raise inputs.InputError([dict(path="spec.base", message="a file name is not accepted here. Omit it to use the current config")])
    guard = compute.study_melt_guard(spec["base"], spec.get("constraints"))
    if guard:
        spec["constraints"] = list(spec.get("constraints") or []) + [guard]
    try:
        sp = StudySpec.model_validate(spec)
    except Exception as e:      # noqa: BLE001 - report as an input problem, in plain words
        errs = getattr(e, "errors", None)
        msg = "; ".join(f"{' '.join(str(a) for a in z['loc'])}: {z['msg'].removeprefix('Value error, ')}" for z in errs()) if callable(errs) else str(e)
        raise inputs.InputError([dict(path="spec", message="The study set-up was refused. " + msg[:500])]) from e

    study_limits_check(sp)
    ctx.own_progress()

    def prog(d):
        ctx.progress(d["frac"], f"{d['phase']}: {d['done']} of at most {d['total']} designs, {d['n_feasible']} feasible" + ("" if d["best"] is None else f", best {d['best']:.5g}"))
        ctx.check()

    # a stopped run leaves its designs in a file named after the study and the code, and the same study goes on from it
    saved, only = _unfinished(sp), bool(p.get("saved_only"))
    stop, note = Stopper(ctx), ""

    def go(warm):
        st = Study(sp, workers=1, progress=prog, cancel=(lambda: True) if only else stop, warm=warm, checkpoint=None if only else saved)
        st.checkpoint_s = 0.0
        return st.run()
    try:
        r = go(read_designs(saved) if saved.is_file() else None)
    except StoredDesigns as e:
        note = f"The designs of the stopped run could not be used, so the study began again ({str(e).removeprefix(f'{saved}: ').split('. Start again')[0]})."
        r = go(None)
    if r.info["status"] == "done":
        saved.unlink(missing_ok=True)
    r.info.update(stopped_by=stop.why, note=note)
    wall = [float(c["limit"]) for c in spec.get("constraints") or [] if c.get("metric") == "T_wg_max_K" and c.get("op") == "<=" and c.get("limit") is not None]
    return dict(task="optimise", wall_note="; ".join(v for v in (compute.study_wall_note(spec["base"], min(wall)), "a design that meets the limit is solved in 2-D at every station near it, and the hottest temperature of a refused design is an ESTIMATE from some of them") if v) if wall else None, melt_guard=guard and dict(guard, source=compute.melting_data(spec["base"].get("liner", "IN718"))[1]), **study_payload(r))


def _saved_study_engine(folder):
    """Engine name of a saved study from its stored base config (base.yaml), None when it has none."""
    import yaml
    try:
        b = yaml.safe_load((folder / "base.yaml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None
    n = b.get("name") if isinstance(b, dict) else None
    return str(n) if n else None


def studies(cfg, p, ctx):
    """Saved studies in runs/studies/: list (no params) or one loaded by `name`."""
    import datetime
    from bsep_sim.optimise import StudyResult
    root = inputs.RUNS / "studies"
    name = p.get("name")
    if name is None:
        out = []
        for d in sorted(root.iterdir()) if root.is_dir() else []:
            if d.is_dir() and not d.name.startswith(".") and (d / "result.json").is_file():
                m = (d / "result.json").stat().st_mtime
                out.append(dict(name=d.name, date=datetime.date.fromtimestamp(m).isoformat(), mtime=m, engine=_saved_study_engine(d)))
        return dict(task="studies", studies=out)
    d = inputs.safe_child(root, name, suffix="")
    if not (d / "result.json").is_file():
        raise inputs.InputError([dict(path="name", message=f"no saved study {name!r}")])
    r = StudyResult.load(d)
    return dict(task="studies", base=r.base if isinstance(r.base, dict) else None, **study_payload(r, name, (d / "result.json").stat().st_mtime))


def sweep(cfg, p, ctx):
    """Standard sweep: name in of, pc, eps, altitude, lstar, throat, burn (bsep_sim.optimise.sweeps), values as in its
    signature; or `axes` for a custom nested sweep."""
    try:
        from bsep_sim.optimise import sweeps
    except ImportError as e:
        raise NotAvailable(f"sweeps not available in this build ({e})") from e
    kind = p.get("name", "of")
    kw = {k: v for k, v in (p.get("values") or {}).items() if isinstance(k, str)}
    fn = {"of": sweeps.sweep_of, "pc": sweeps.sweep_pc, "eps": sweeps.sweep_eps, "altitude": sweeps.sweep_altitude,
          "lstar": sweeps.sweep_lstar, "throat": sweeps.sweep_throat, "burn": sweeps.sweep_burn}.get(kind)
    if p.get("axes"):
        n = math.prod(len(v) if isinstance(v, list) else 1 for v in p["axes"].values()) if isinstance(p["axes"], dict) else 0
        if n > STUDY_LIMITS["sweep_points"]:
            raise inputs.InputError([dict(path="axes", message=f"The sweep has {n:,} points, the limit is {STUDY_LIMITS['sweep_points']:,}. Use fewer values.")])
        return dict(task="sweep", **sweeps.sweep(cfg, p["axes"], optimum=[tuple(o) for o in p.get("optimum", [])],
                                                  columns=p.get("columns"), geometry=bool(p.get("geometry"))).to_dict())
    if fn is None:
        raise inputs.InputError([dict(path="name", message="one of of, pc, eps, altitude, lstar, throat, burn")])
    return dict(task="sweep", **fn(cfg, **kw).to_dict())


def report(cfg, p, ctx):
    """Design report (HTML + Markdown + data) into runs/<name>_report; returns the file names (served at /files/runs/...)."""
    from bsep_sim.report import build
    from bsep_sim.report.document import fuller, write
    name = re.sub(r"[^A-Za-z0-9._-]", "_", cfg.name)[:60]
    out = inputs.RUNS / f"{name}_report"
    ctx.own_progress()          # the stages are named here: the count of the cooling march would run to the end and start again
    say = lambda s: (ctx.check(), ctx.progress(None, s))          # noqa: E731
    d = build(cfg, band=bool(p.get("band", False)), transient=bool(p.get("transient", False)), sensitivity=bool(p.get("sensitivity", False)), workers=1,
              progress=say)
    kept = fuller(out, d)
    if kept:            # a shorter report does not write over a fuller one, made here or on the command line
        note = f"The report in {out.relative_to(inputs.ROOT)} also has {' and '.join(kept)}, so it was kept and this one is beside it."
        out = out.with_name(out.name + "_short")
    paths = write(d, out, formats=("html", "md", "pdf") if p.get("pdf") else ("html", "md"), progress=say)
    return dict(task="report", note=note if kept else None, files={k: str(Path(v).relative_to(inputs.RUNS)) for k, v in paths.items()}, folder=str(out.relative_to(inputs.ROOT)),
                seconds=d.timings.get("total_s"))


def handcalc(cfg, p, ctx):
    res = _res(cfg, ctx) if cfg.cooling is not None else an.analyze(cfg.model_copy(update=dict(losses=None)))
    return dict(task="handcalc", **compute.hand_checks(res, cfg))


def verify(cfg, p, ctx):
    from bsep_sim.validation import registry
    rows = registry.run_all()
    for r in rows:
        r.pop("details", None)
    return dict(task="verify", rows=rows)


def fires(cfg, p, ctx):
    """Prediction against every fire that is held (validation/fires.py). Does not depend on the design."""
    from bsep_sim.validation import fires as fr
    return dict(task="fires", **fr.result())


def examples(cfg, p, ctx):
    """Worked examples from books and reports, each with its printed answer and the program's own."""
    from bsep_sim.validation import examples as ex
    return dict(task="examples", rows=[dict(ex.to_dict(e), source_text=ex.source_text(e.source)) for e in ex.run_all()])


def table_check(cfg, p, ctx):
    return dict(task="table_check", **compute.verify_ipa_table(int(min(p.get("n", 60), 300))))


# --- injector, stability, flight, gallery ---------------------------------------------------------------------------------
def injector(cfg, p, ctx):
    """Injector sizing at the design point (injector.design.size) for the config's element type and count, with its drawings,
    or a list of counts."""
    if cfg.injector is None and cfg.orifice_injector is None:
        raise ValueError("no injector block in the config (add the number of elements and the LOx post wall, or orifice_injector for N2O, methane and RP1)")
    from bsep_sim.injector import design
    res = _res(cfg, ctx) if cfg.cooling is not None else an.analyze(cfg.model_copy(update=dict(losses=None, structures=None, transient=None)))
    counts = p.get("elements")
    if counts is not None:
        if not isinstance(counts, list) or not 1 <= len(counts) <= 8 or not all(isinstance(n, int) and 1 <= n <= 200 for n in counts):
            raise inputs.InputError([dict(path="elements", message="a list of 1 to 8 whole element counts")])
        return dict(task="injector", scan={str(n): d for n, d in design.element_count_scan(res, counts).items()})
    from bsep_sim.injector import drawing, wall_mixture
    from bsep_sim.stability import high_frequency
    out = design.size(res)
    if cfg.injector is not None:
        out["wall_gas"] = wall_mixture.analyse(res, out, cfg.injector)
        out["high_frequency"] = high_frequency.screen(res, out, cfg.injector)
    return dict(task="injector", drawing=drawing.views(out["geometry"]), **out)


def stability(cfg, p, ctx):
    """Chug gains and the unconditional-stability test for the feed pressure drops, the gain map against dP/Pc, and the
    chamber's acoustic modes. Dead times are not held for LOx/IPA, so there is no stability limit here, only the screen."""
    import math
    from bsep_sim.stability import acoustics, chug
    from bsep_sim.thermochem import cea
    if cfg.feed is None:
        raise ValueError("no feed block in the config: the injector pressure drops (dP / Pc) set the chug gains")
    res = an.analyze(cfg.model_copy(update=dict(cooling=None, losses=None, structures=None, transient=None, injector=None, injector_face=None, screens=None)))
    o, f, pf = cfg.operating, cfg.feed, res.perf
    nu = chug.dlncstar_dlnR(o.of, lambda of: cea.performance(o.pc, of, cfg.chamber.eps, o.ipa_dfh_source, frozen=o.frozen, fuel_T=o.fuel_T,
                                                          **o.prop).cstar)
    g = chug.gains(f.dp_inj_over_pc_ox, f.dp_inj_over_pc_fuel, o.of, nu)
    out = dict(task="stability", nu=nu, A_o=g.A_o, B_f=g.B_f, gain_sum=abs(g.A_o) + abs(g.B_f), K=g.A_o + g.B_f,
               dp_ox_over_pc=f.dp_inj_over_pc_ox, dp_fuel_over_pc=f.dp_inj_over_pc_fuel, unconditionally_stable=bool(chug.unconditionally_stable(g)))
    theta = chug.gas_residence_time_gamma(res.contour.l_star(), res.cstar, pf.gamma_chamber)
    out["theta_g_ms"] = theta * 1e3
    lo, hi = chug.MATTHEWS_LOX_ETHANOL[0][0], chug.MATTHEWS_LOX_ETHANOL[-1][0]
    if not out["unconditionally_stable"] and lo <= o.pc <= hi:
        tau = chug.total_lag_matthews(o.pc)
        stable, tc = chug.stable_for_total_lag(g, theta, tau)
        same, about = chug.lag_match(o.oxidizer, o.fuel, o.fuel_water, None if cfg.injector is None else cfg.injector.type)
        out["lag"] = dict(tau_ms=tau * 1e3, tau_crit_ms=None if math.isinf(tc) else tc * 1e3, stable=bool(stable), applies=same, source=about)
    elif not out["unconditionally_stable"]:
        out["lag"] = None
    xs = [0.05 + 0.01 * i for i in range(0, 61)]
    curve = []
    for x in xs:
        gg = chug.gains(x, x, o.of, nu)
        curve.append(dict(dp_over_pc=x, gain_sum=abs(gg.A_o) + abs(gg.B_f), K=gg.A_o + gg.B_f))
    out["gain_map"] = curve
    c = acoustics.sound_speed_gamma(pf.gamma_chamber, pf.mw_chamber * 1e-3, pf.tc)
    D, L = 2 * float(res.contour.r[0]), float(-res.contour.x_injector)
    out["acoustics"] = dict(c=c, D_mm=D * 1e3, L_mm=L * 1e3, modes=acoustics.all_modes(c, D, L),
                            note="gas at the ideal chamber temperature. The length is injector face to throat")
    out["flags"] = ["screening check: no dead time is held for LOX/IPA or for a swirl element (stability/chug.py)"]
    return out


def gallery(cfg, p, ctx):
    return dict(task="gallery", groups=[dict(title=t, doc=d, images=[dict(url=u, caption=c) for u, c in im], withdrawn=w)
                                       for t, d, im, w in prep.gallery()], tag=prep.WITHDRAWN_TAG)


FIX_VARS = [("operating.of", "Mixture ratio (O/F)", "", 1.0, "float", 0.6, 1.4), ("operating.pc", "Chamber pressure", "bar", 1e5, "float", 0.6, 1.2),
            ("cooling.0.n_channels", "Number of channels", "", 1.0, "int", 0.6, 1.8), ("cooling.0.width.throat", "Channel width at the throat", "mm", 1e-3, "float", 0.5, 1.5),
            ("cooling.0.height.throat", "Channel height at the throat", "mm", 1e-3, "float", 0.6, 1.8), ("cooling.0.wall.throat", "Liner thickness at the throat", "mm", 1e-3, "float", 0.5, 1.5)]


def fixes(cfg, p, ctx):
    """What would fix a failing quantity: every candidate input moved alone to each end of its range (full cooling marches through the
    optimiser's own evaluator, coarse stations and tabulated IPA), and for the ones whose end reaches the limit the value that just
    reaches it, by bisection. Nothing is estimated: every number is a solved design. Side effects (ideal Isp, thrust, fuel pressure to spare)
    come from the same evaluations."""
    from bsep_sim.engine import print_limits
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.optimise import StudySpec
    from bsep_sim.optimise.evaluate import Problem
    from bsep_sim.optimise.spec import get_path
    _need_cooling(cfg)
    tg = p.get("target") or {}
    metric, op, limit = tg.get("metric"), tg.get("op"), tg.get("limit")
    if op not in ("<=", ">=") or not isinstance(limit, (int, float)) or not isinstance(metric, str):
        raise inputs.InputError([dict(path="target", message="give metric, op (<= or >=) and limit")])
    base = json.loads(cfg.model_dump_json())
    lm = float((compute.DEFAULT_LIMITS.get("liner_min") or {}).get("min", 0.8e-3))
    vs = []
    for path, label, unit, scale, kind, lo_f, hi_f in FIX_VARS:
        try:
            cur = get_path(base, path)
        except (KeyError, IndexError, TypeError):
            continue
        if not isinstance(cur, (int, float)) or cur <= 0:
            continue
        lo, hi = cur * lo_f / scale, cur * hi_f / scale
        if path.endswith("wall.throat"):
            lo = max(lo, lm / scale)
        if kind == "int":
            lo, hi = float(max(2, round(lo))), float(round(hi))
        if lo < hi:
            vs.append(dict(path=path, label=label, unit=unit, scale=scale, kind=kind, low=lo, high=hi))
    if not vs:
        raise inputs.InputError([dict(path="target", message="no input that can be varied was found in this design")])
    side = [m for m in ("isp_ideal_s", "thrust_N", "pressure_margin_bar") if m != metric]
    try:
        spec = StudySpec.model_validate(dict(name="fixes", base=base, variables=vs, objectives=[dict(metric=metric, sense="min" if op == "<=" else "max")], record=side,
                                             constraints=[dict(metric=metric, op=op, limit=limit)],
                                             ipa_table=True, set={"cooling.0.n_stations": 40, "structures": None, "transient": None, "injector": None, "injector_face": None}))
        pr = Problem(spec)
    except Exception as e:      # noqa: BLE001 - reported as an input problem
        raise inputs.InputError([dict(path="target", message=str(e)[:400])]) from e
    start, notes, open_wall, low, dry = pr.start(), [], [], [], []

    def ev(over):
        ctx.check()
        v = dict(start)
        v.update(over)
        rec = pr.evaluate(v)
        if rec["status"] != "ok":
            return None
        notes.extend((rec.get("checks") or {}).values())
        if rec.get("not_checked"):
            notes.append(rec["not_checked"])
        low.extend(rec["jacket_dp_low"][:1] if rec.get("jacket_dp_low") else [])
        out = {k.split("@")[0]: x for k, x in rec["metrics"].items()}
        if rec.get("burnout"):          # a coolant past its critical heat flux fixes nothing
            out["_dry"] = True
            dry.append(rec["burnout"][1])
        for w in (rec.get("wall") or {}).get("base", {}).values():          # the hot wall with the heat that spreads sideways
            out["_wall"] = w
            if w["state"].startswith("above"):
                out[metric] = max(out[metric], w["T"])
            elif w["state"] == "check":
                open_wall.append(w["note"])
        return out

    ctx.own_progress()
    ctx.progress(0.02, "this design")
    b0 = ev({})
    if b0 is None or metric not in b0:
        raise inputs.InputError([dict(path="target", message="the design could not be evaluated for that quantity")])
    meets = lambda m: not m.get("_dry") and (m[metric] <= limit if op == "<=" else m[metric] >= limit)          # noqa: E731
    lim_p, unprinted = print_limits.held(cfg), {}

    def misses(over):
        """Print limits that the design misses with this input changed."""
        try:
            c = EngineConfig.model_validate({**pr.design({**start, **over}), "limits": None})
            q = print_limits.rows({**print_limits.measure(analyze(c, run_regen=False))}, {k: v for k, v in lim_p.items() if k != "closeout_min"})
        except ValueError as e:
            return {str(e)[:120]}
        return {x["label"] for x in q if not x["ok"]}

    def printable_end(path, cur, e, kind):
        """The furthest value from `cur` towards `e` that breaks no print limit which the design itself meets."""
        new = misses({path: e}) - was if lim_p else set()
        if not new:
            return e
        good, bad = cur, e
        for _ in range(8):
            mid = 0.5 * (good + bad)
            mid = float(round(mid)) if kind == "int" else mid
            if mid in (good, bad):
                break
            good, bad = (good, mid) if misses({path: mid}) - was else (mid, bad)
        unprinted[path] = sorted(misses({path: bad}) - was or new)
        return good
    was = misses({}) if lim_p else set()
    rows = []
    for i, v in enumerate(vs):
        ctx.progress(0.05 + 0.45 * i / len(vs), f"{v['label']}: a 10 % step and the end of its range")
        cur = start[v["path"]]
        row = dict(path=v["path"], label=v["label"], unit=v["unit"], scale=v["scale"], kind=v["kind"], current=cur, ok=False)
        step = float(max(1, round(0.1 * cur))) if v["kind"] == "int" else 0.1 * cur
        pr1 = min(cur + step, v["high"])
        if pr1 <= cur:
            pr1, step = max(cur - step, v["low"]), -step
        m1 = ev({v["path"]: pr1})
        if m1 is None or not isinstance(m1.get(metric), (int, float)) or m1[metric] != m1[metric]:
            row["note"] = "the design could not be solved with this input changed"
            rows.append(row)
            continue
        dm = m1[metric] - b0[metric]
        row["per10"] = dm / (pr1 - cur) * 0.1 * cur
        if abs(dm) < 1e-6 * max(1.0, abs(b0[metric])):
            row["note"] = "no effect on this quantity"
            rows.append(row)
            continue
        improves_up = (dm < 0) == (op == "<=")
        up = (pr1 > cur) == improves_up
        e = printable_end(v["path"], cur, v["high"] if up else v["low"], v["kind"])
        if v["path"] in unprinted:
            row["print_limit"] = "range ends at a print limit: " + ", ".join(unprinted[v["path"]]).lower()
        if e == cur:
            row["note"] = row.get("print_limit") or "already at the end of its allowed range"
            rows.append(row)
            continue
        m = ev({v["path"]: e}) if e != pr1 else m1
        if m is None or not isinstance(m.get(metric), (int, float)):
            row["note"] = "the design could not be solved at the end of its range"
            rows.append(row)
            continue
        row.update(ok=True, end=e, end_metric=m[metric], reaches=bool(meets(m)), side={k: dict(was=b0.get(k), at_end=m.get(k)) for k in side})
        rows.append(row)
    cand = sorted([r for r in rows if r["ok"] and r["reaches"]], key=lambda r: abs(r["end"] - r["current"]) / max(abs(r["current"]), 1e-12))[:2]
    for j, r in enumerate(cand):
        ctx.progress(0.55 + 0.4 * j / max(len(cand), 1), f"{r['label']}: the value that just reaches the limit")
        good, bad = r["end"], r["current"]
        gm = None
        for _ in range(5):
            mid = 0.5 * (good + bad)
            if r["kind"] == "int":
                mid = float(round(mid))
                if mid in (good, bad):
                    break
            m = ev({r["path"]: mid})
            if m is None or not isinstance(m.get(metric), (int, float)):
                break
            if meets(m):
                good, gm = mid, m
            else:
                bad = mid
        if gm is None:
            gm = ev({r["path"]: good})
        r["needed"], r["needed_metric"] = good, (gm or {}).get(metric)
        r["needed_side"] = {k: dict(was=b0.get(k), at=(gm or {}).get(k)) for k in side}
    return dict(task="fixes", wall_1d_note=None if metric != "T_wg_max_K" or op != "<=" else ((f"{compute.an.SOOT_TEXT}. " if compute.an.soot_layer(cfg) else "") + "Hot wall: every value below was judged with the heat that spreads sideways in the wall, by the 2-D wall section at some of the "
                                                                                      "stations that come near the limit. That is an estimate: apply the change to solve all of them. A value that just reaches the limit has no margin left." + (f" Not a clear pass: {open_wall[0]}." if open_wall else "")), coolant_note="; ".join(dry[:1] + notes[:1]) or None, jacket_dp_note=low[0] if low else None, wall_note=compute.study_wall_note(dict(liner=cfg.liner), limit) if metric == "T_wg_max_K" and op == "<=" else None, metric=metric, op=op, limit=limit, now=b0[metric], rows=rows, side=side,
                basis="Each row is a set of full cooling marches (40 stations, tabulated IPA) of this design with that one input changed. Nothing is extrapolated.")


TASKS = dict(wall2d=wall2d, wall_line=wall_line, engine_section=engine_section, flow=flow, surface=surface, transient=transient, throttle=throttle,
             stress=stress, three_fires=three_fires, fire=fire, envelope=envelope, plan=plan, restrictor=restrictor, delivered=delivered, fixes=fixes, after_fire=after_fire, ael_channels=ael_channels, datafiles=datafiles, hardware_files=hardware_files, problem=problem, cold_flow=cold_flow, heat_spread=heat_spread, nozzle=nozzle, optimise=optimise, studies=studies, sweep=sweep, report=report,
             handcalc=handcalc, verify=verify, fires=fires, examples=examples, table_check=table_check, injector=injector, stability=stability,
             gallery=gallery)
DESCRIPTIONS = {
    "wall2d": "2-D wall sections (temperature, stress) at chosen stations", "wall_line": "temperature and stress of the wall along the engine, one 2-D cell to a station", "engine_section": "whole-engine temperature section grid",
    "flow": "gas-flow field grid (Mach, T, p, speed)", "surface": "3-D wall surface data with channel paths",
    "transient": "start-up, firing and shutdown of circuit 0 (stress optional)", "throttle": "fixed hardware at other chamber pressures",
    "stress": "wall margin screen (yield, shakedown, life)", "three_fires": "three-fire survival check of the IN718 wall (limit load, creep, fatigue, ratchet, melting)",
    "envelope": "allowed (Pc, O/F) region of the fixed hardware", "plan": "test plan: predicted fires with sensor ranges and abort limits", "restrictor": "jacket outlet restrictor that keeps the fuel liquid in one fire", "fixes": "what would fix a failing quantity: one-input-at-a-time solves", "after_fire": "compare a measured fire with the prediction and infer", "ael_channels": "channels recorded in one AEL file, for mapping to this engine's instruments", "datafiles": "measured-fire files under data/", "hardware_files": "saved as-built hardware files", "nozzle": "nozzle extension, cut-back or swap on frozen hardware", "heat_spread": "peak wall under each published heat load and without the silica layer", "cold_flow": "predicted cold-flow table of the injectors and jacket", "problem": "solve for any input against any target (fixed, solve, range, target, limit)", "fire": "one fire on fixed hardware: performance, feed, wall and limit checks", "optimise": "optimiser study on the current design", "studies": "saved optimiser studies in runs/studies",
    "sweep": "standard sweeps (O/F, Pc, eps, altitude, L*, throat, burn)", "report": "design report files into runs/",
    "handcalc": "hand calculation next to every simulation quantity", "verify": "verification registry", "fires": "prediction against every fire that is held", "examples": "worked examples with printed answers",
    "table_check": "IPA property table against the direct model", "injector": "injector sizing and drawings at the design point, every element type",
    "stability": "chug gains, gain map and acoustic modes", "gallery": "CFD gallery with withdrawn tags"}


from bsep_sim.server import figures as _figures  # noqa: E402  (figure tasks: additive)
from bsep_sim.server import wiring as _wiring  # noqa: E402  (wiring round: sensitivity, presets, datasheet, contour and as-built files)
from bsep_sim.injector import plain_orifice as _orifice  # noqa: E402  (orifice sizing)
from bsep_sim.injector import cstar_link as _cstar_link  # noqa: E402  (c* efficiency beside the injector)
from bsep_sim.injector import cold_flow as _cold_flow  # noqa: E402  (cold-flow test reduction)
from bsep_sim.injector import start as _inj_start  # noqa: E402  (start values that pass the layout checks)
from bsep_sim.injector import plate as _inj_plate  # noqa: E402  (face plate and dome stress)
TASKS.update(_wiring.TASKS)
DESCRIPTIONS.update(_wiring.DESCRIPTIONS)
TASKS.update(_orifice.TASKS)
DESCRIPTIONS.update(_orifice.DESCRIPTIONS)
TASKS.update(_cstar_link.TASKS)
DESCRIPTIONS.update(_cstar_link.DESCRIPTIONS)
TASKS.update(_cold_flow.TASKS)
DESCRIPTIONS.update(_cold_flow.DESCRIPTIONS)
TASKS.update(_inj_start.TASKS)
DESCRIPTIONS.update(_inj_start.DESCRIPTIONS)
from bsep_sim.heat import layer as _layer  # noqa: E402  (gas boundary layer along the wall)
TASKS.update(_layer.TASKS)
DESCRIPTIONS.update(_layer.DESCRIPTIONS)
TASKS.update(_inj_plate.TASKS)
DESCRIPTIONS.update(_inj_plate.DESCRIPTIONS)
TASKS.update(_figures.FIG_TASKS)
DESCRIPTIONS.update(_figures.FIG_DESCRIPTIONS)
from bsep_sim.server import st_tasks as _st_tasks  # noqa: E402  (Structure stage of the CAE front end: survival checks, printed conditions, per-fire rows)
TASKS.update(_st_tasks.TASKS)
from bsep_sim.server import meshcheck as _meshcheck  # noqa: E402  (a mesh-dependent result again on finer meshes)
TASKS.update(_meshcheck.TASKS)
DESCRIPTIONS.update(_meshcheck.DESCRIPTIONS)
DESCRIPTIONS.update(_st_tasks.DESCRIPTIONS)
from bsep_sim.server import st_vehicle as _st_vehicle  # noqa: E402  (Vehicle stage: flight, apogee study)
TASKS.update(_st_vehicle.TASKS)
DESCRIPTIONS.update(_st_vehicle.DESCRIPTIONS)
from bsep_sim.server import cae_studies as _cae_studies  # noqa: E402  (BSEP-Sim/CAE Studies tab: additive)
TASKS.update(_cae_studies.TASKS)
DESCRIPTIONS.update(_cae_studies.DESCRIPTIONS)
from bsep_sim.server import cae_geom3d as _cae_geom3d  # noqa: E402  (BSEP-Sim/CAE 3-D viewport geometry: additive)
TASKS.update(_cae_geom3d.TASKS)
DESCRIPTIONS.update(_cae_geom3d.DESCRIPTIONS)
from bsep_sim.server import cae_opts as _cae_opts  # noqa: E402  (BSEP-Sim/CAE: options results and the channel-fault what-if: additive)
TASKS.update(_cae_opts.TASKS)
DESCRIPTIONS.update(_cae_opts.DESCRIPTIONS)
from bsep_sim.server import sim_extra as _sim_extra  # noqa: E402  (mass and volumes, thermocouple, transient profile table: additive)
TASKS.update(_sim_extra.TASKS); DESCRIPTIONS.update(_sim_extra.DESCRIPTIONS)
from bsep_sim.server import cfd_tasks as _cfd_tasks  # noqa: E402  (fast built-in CFD: conjugate channel sector, gas-side wall heat flux; additive)
TASKS.update(_cfd_tasks.TASKS); DESCRIPTIONS.update(_cfd_tasks.DESCRIPTIONS)
from bsep_sim.server import cad_tasks as _cad_tasks  # noqa: E402  (printable CAD from the config: PicoGK parts and checks, additive)
TASKS.update(_cad_tasks.TASKS); DESCRIPTIONS.update(_cad_tasks.DESCRIPTIONS)
from bsep_sim.server import feed_tasks as _feed_tasks  # noqa: E402  (Feed stage: line budget, part sizes, tank blowdown)
TASKS.update(_feed_tasks.TASKS); DESCRIPTIONS.update(_feed_tasks.DESCRIPTIONS)
from bsep_sim.server import manifold_tasks as _manifold_tasks  # noqa: E402  (Feed stage: shape of the ring inlet manifold)
TASKS.update(_manifold_tasks.TASKS); DESCRIPTIONS.update(_manifold_tasks.DESCRIPTIONS)
from bsep_sim.server import stl_tasks as _stl_tasks  # noqa: E402  (Make stage: an STL file of the user)
TASKS.update(_stl_tasks.TASKS); DESCRIPTIONS.update(_stl_tasks.DESCRIPTIONS)
from bsep_sim.server import outside_tasks as _outside_tasks  # noqa: E402  (outside CFD, FE and test results beside the prediction)
TASKS.update(_outside_tasks.TASKS); DESCRIPTIONS.update(_outside_tasks.DESCRIPTIONS)
from bsep_sim.server import igniter_tasks as _igniter_tasks  # noqa: E402  (Igniter stage: torch size, spark margin, start timing)
TASKS.update(_igniter_tasks.TASKS); DESCRIPTIONS.update(_igniter_tasks.DESCRIPTIONS)
from bsep_sim.server import stand_tasks as _stand_tasks  # noqa: E402  (test stand: records, limits, expected readings)
TASKS.update(_stand_tasks.TASKS); DESCRIPTIONS.update(_stand_tasks.DESCRIPTIONS)
from bsep_sim.server import nozzle_tasks as _nozzle_tasks  # noqa: E402  (shape of the bell inside a length)
TASKS.update(_nozzle_tasks.TASKS); DESCRIPTIONS.update(_nozzle_tasks.DESCRIPTIONS)
from bsep_sim.server import testdata_tasks as _testdata_tasks  # noqa: E402  (test data of any logger: channel map, steady window, export)
TASKS.update(_testdata_tasks.TASKS); DESCRIPTIONS.update(_testdata_tasks.DESCRIPTIONS)

from bsep_sim.server import propellant_tasks as _propellant_tasks  # noqa: E402  (data of the held propellants)
TASKS.update(_propellant_tasks.TASKS); DESCRIPTIONS.update(_propellant_tasks.DESCRIPTIONS)
from bsep_sim.server import result_view_tasks as _result_view_tasks  # noqa: E402  (wall map, heat balance, cooling circuit, map over two inputs)
TASKS.update(_result_view_tasks.TASKS); DESCRIPTIONS.update(_result_view_tasks.DESCRIPTIONS)


def run_task(name, cfg, params, ctx=None):
    if name not in TASKS:
        raise inputs.InputError([dict(path="task", message=f"unknown task {name!r}. One of {sorted(TASKS)}")])
    ctx = ctx or Ctx()
    t0 = time.perf_counter()
    out = TASKS[name](cfg, params or {}, ctx)
    out["timing_ms"] = round((time.perf_counter() - t0) * 1e3, 1)
    return out


def rules_of_thumb(cfg, p, ctx):
    """Sizing checks against published rules of thumb (engine/rules.py), with the coolant rows when the design has a jacket."""
    from bsep_sim.engine import rules
    res = _res(cfg, ctx) if cfg.cooling is not None else an.analyze(cfg)
    return dict(task="rules_of_thumb", rows=rules.check(res))


TASKS["rules_of_thumb"] = rules_of_thumb
DESCRIPTIONS["rules_of_thumb"] = "sizing checks against published rules of thumb"
