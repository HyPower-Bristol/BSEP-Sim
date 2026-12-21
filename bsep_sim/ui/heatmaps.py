# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Data prep and figures for the Heatmaps tab (no NiceGUI here, so it is unit-testable):
gas-flow maps from bsep_sim.cfd.euler2d, the whole-engine temperature picture, the 3-D wall surface, the CFD gallery.
Maps are sent to the browser as resampled grids, never as the solver mesh."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import plotly.graph_objects as go

from bsep_sim.ui import theme as th

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "docs" / "verification" / "img"

# quantity -> (title, unit, colour ramp, scale factor from SI)
QUANTITIES = {"mach": ("Mach number", "", th.RAMP_FLOW, 1.0), "T": ("Static temperature", "K", th.RAMP_TEMPERATURE, 1.0),
              "p": ("Static pressure", "bar", th.RAMP_FLOW, 1e-5), "speed": ("Gas speed", "m/s", th.RAMP_FLOW, 1.0)}
NO_CFD = "The 2-D gas-flow solver (bsep_sim/cfd/euler2d.py) is not available in this build."


# --- gas flow -----------------------------------------------------------------------------------------------------
def flow_key(res, plume, quality):
    """Cache key: the config that produced res plus the solver switches."""
    return json.dumps(res.config.model_dump(mode="json"), sort_keys=True, default=str) + f"|{plume}|{quality}"


def solve_flow(res, plume, quality, progress=None):
    """Worker: the Euler solve for the last run (module is imported here so a missing solver gives a clear error)."""
    try:
        from bsep_sim.cfd import euler2d
    except ImportError as ex:
        raise RuntimeError(NO_CFD) from ex
    if not hasattr(euler2d, "from_engine"):
        raise RuntimeError(NO_CFD)
    return euler2d.from_engine(res, plume=plume, quality=quality, p_amb=res.config.operating.p_amb, progress=progress)


def flow_grid(field, quantity, nx=560, nr=200):
    """{x [mm], r [mm] (mirrored), z (display units; log10 for pressure), name, unit, log} from euler2d.to_grid."""
    from bsep_sim.cfd import euler2d
    out = euler2d.to_grid(field, quantity, nx, nr, mirror=True)
    x, r, z = out if isinstance(out, (tuple, list)) else (out["x"], out["r"], out["z"])
    name, unit, _, f = QUANTITIES[quantity]
    z = np.asarray(z, float) * f
    log = quantity == "p"
    if log:
        z = np.log10(np.where(z > 0, z, np.nan))
    return dict(x=np.asarray(x) * 1e3, r=np.asarray(r) * 1e3, z=np.round(z, 3), name=name, unit=unit, log=log,
                quantity=quantity)


def _log_ticks(z):
    lo, hi = math.floor(np.nanmin(z)), math.ceil(np.nanmax(z))
    vals = list(range(lo, hi + 1))
    return vals, [f"{10.0 ** v:g}" for v in vals]


def wall_traces(con, color=th.MAP_WALL_LINE):
    x = np.asarray(con.x) * 1e3
    r = np.asarray(con.r) * 1e3
    return [go.Scatter(x=x, y=s * r, mode="lines", line=dict(color=color, width=1.5), hoverinfo="skip",
                       showlegend=False) for s in (1, -1)]


def flow_figure(g, con):
    cb = dict(title=dict(text=g["unit"] or g["name"]), thickness=14, len=0.9)
    if g["log"]:
        cb["tickvals"], cb["ticktext"] = _log_ticks(g["z"])
    fig = go.Figure(go.Heatmap(x=g["x"], y=g["r"], z=g["z"], colorscale=QUANTITIES[g["quantity"]][2], zsmooth="best",
                               colorbar=cb, hovertemplate="x %{x:.0f} mm, r %{y:.1f} mm<br>%{z:.4g}<extra></extra>"))
    for t in wall_traces(con):
        fig.add_trace(t)
    fig.update_layout(title=f"{g['name']}" + (f" [{g['unit']}]" if g["unit"] else ""), plot_bgcolor=th.MAP_DARK,
                      paper_bgcolor="white", font=th.MAP_FONT, height=360, margin=th.MAP_MARGIN, hovermode="closest",
                      xaxis=dict(title="x from the throat (mm)", constrain="domain", showgrid=False, zeroline=False),
                      yaxis=dict(title="radius (mm)", scaleanchor="x", scaleratio=1, showgrid=False, zeroline=False))
    return fig


def flow_kpis(field, res):
    """[(label, value, unit, colour, hint)] for the KPI row: 2-D solution against the 1-D result."""
    s, r1 = field.summary, res.summary

    def vs(v, ref, fmt):
        return f"1-D {ref:{fmt}} ({100 * (v - ref) / ref:+.1f} %)"
    out = [("Thrust, 2-D", f"{s['thrust_amb']:.0f}", "N", None, vs(s["thrust_amb"], res.thrust, ".0f")),
           ("Mass flow, 2-D", f"{s['mdot']:.3f}", "kg/s", None, vs(s["mdot"], res.mdot, ".3f"))]
    if "cd_inviscid" in r1:
        out.append(("Throat Cd, 2-D", f"{s['cd']:.4f}", "", None, vs(s["cd"], r1["cd_inviscid"], ".4f")))
    out.append(("Vacuum Isp, 2-D", f"{s['isp_vac']:.1f}", "s", None, None))
    out.append(("Converged", "yes" if s.get("converged") else "no", "", None if s.get("converged") else "negative",
                f"{s.get('iterations', '?')} iterations, {s.get('seconds', 0):.1f} s"))
    return out


# --- whole-engine temperature -------------------------------------------------------------------------------------
def gas_core_T(res, x):
    """Static gas temperature on the axis from 1-D isentropic flow at the chamber gamma and T0 of the march."""
    from bsep_sim.heat import bartz
    g, t0, rt = res.perf.gamma_chamber, res.summary["T0_gas"], res.contour.r_t
    r = np.interp(x, res.contour.x, res.contour.r)
    M = np.array([bartz.mach_from_area_ratio(max((ri / rt) ** 2, 1.0), g, supersonic=xi > 0) for xi, ri in zip(x, r)])
    return t0 / (1 + 0.5 * (g - 1) * M ** 2)


def closeout_thickness(res):
    s = res.config.structures
    if s is not None and s.closeout_thickness:
        return s.closeout_thickness, False
    return 1.0e-3, True


def engine_section(res, exaggerate=1.0, show_gas=True, nx=480, ny=420):
    """Raster of the upper+lower half section of the engine. Layers outward from the axis: gas core, liner
    (T_wg to T_wc), coolant channel (T_b), closeout (grey), uncooled wall (light grey). Layer thicknesses scaled by
    `exaggerate`; the gas core radius is always true."""
    if res.regen is None:
        raise ValueError("no cooling result: add a cooling circuit and analyse first")
    con, ch, c0 = res.contour, res.channels, res.circuits[0]
    xs = np.linspace(con.x_injector, con.x_exit, nx)
    r = np.interp(xs, con.x, con.r)
    t = np.array([ch.wall(x) for x in xs])
    h = np.array([ch.height(x) for x in xs])
    co, co_assumed = closeout_thickness(res)
    x0, x1 = c0["x_range"]
    cooled = (xs >= x0) & (xs <= x1)
    st = res.regen.arrays()
    o = np.argsort(st["x"])
    f = lambda k: np.interp(xs, st["x"][o], st[k][o])
    Twg, Twc, Tb = f("T_wg"), f("T_wc"), f("T_b")
    k = float(exaggerate)
    y1, y2, y3 = r + k * t, r + k * (t + h), r + k * (t + h + co)
    ymax = float(np.where(cooled, y3, y1).max())
    y = np.linspace(-ymax, ymax, ny)
    Y = np.abs(y)[:, None]
    Z = np.full((ny, nx), np.nan)
    G = np.full((ny, nx), np.nan)
    gas = Y < r[None, :]
    if show_gas:
        Z[gas] = np.broadcast_to(gas_core_T(res, xs)[None, :], gas.shape)[gas]
    B = lambda v: np.broadcast_to(v, gas.shape)
    liner = (Y >= r) & (Y < y1) & cooled
    frac = (Y - r[None, :]) / np.maximum(y1 - r, 1e-12)[None, :]
    Z[liner] = (B(Twg) + B(Twc - Twg) * frac)[liner]
    chan = (Y >= y1) & (Y < y2) & cooled
    Z[chan] = B(Tb)[chan]
    G[(Y >= y2) & (Y < y3) & cooled] = 1.0
    G[(Y >= r) & (Y < y1) & ~cooled] = 2.0
    return dict(x=xs * 1e3, y=y * 1e3, z=np.round(Z, 0), grey=G, exaggerate=k, closeout_assumed=co_assumed,
                closeout_mm=co * 1e3, gas_core="1-D isentropic gas temperature" if show_gas else "hidden",
                zmin=float(np.nanmin(Z)), zmax=float(np.nanmax(Z)))


def section_figure(g, T_limits=()):
    fig = go.Figure()
    fig.add_trace(go.Heatmap(x=g["x"], y=g["y"], z=g["grey"], colorscale=[[0, th.MAP_CLOSEOUT], [1, th.MAP_UNCOOLED]], zmin=1,
                             zmax=2, showscale=False, hoverinfo="skip"))
    fig.add_trace(go.Heatmap(x=g["x"], y=g["y"], z=g["z"], colorscale=th.RAMP_TEMPERATURE, zmin=g["zmin"], zmax=g["zmax"],
                             colorbar=dict(title=dict(text="K"), thickness=14, len=0.9), zsmooth=False,
                             hovertemplate="x %{x:.0f} mm, y %{y:.1f} mm<br>%{z:.0f} K<extra></extra>"))
    k = g["exaggerate"]
    fig.update_layout(title=("True scale" if k == 1 else f"Wall layers drawn {k:g} times thicker than true")
                      + f"; gas core: {g['gas_core']}", plot_bgcolor="white", font=th.MAP_FONT,
                      height=420, margin=th.MAP_MARGIN, hovermode="closest",
                      xaxis=dict(title="x from the throat (mm)", constrain="domain", showgrid=False),
                      yaxis=dict(title="radius (mm)", scaleanchor="x", scaleratio=1, showgrid=False))
    return fig


# --- 3-D surface ------------------------------------------------------------------------------------------------
SURF = {"T_wg": ("Hot-wall temperature", "K", 1.0), "q": ("Heat flux", "MW/m2", 1e-6),
        "T_b": ("Coolant bulk temperature", "K", 1.0)}


def channel_paths(res, xs, ci=0, n_theta_max=64):
    """(x, y, z) polylines (None-separated) of every channel of circuit ci on its channel-centre radius, spiralling by
    dtheta/dx = tan(helix) / r with the model's own helix function; straight lines when the circuit has no helix."""
    c = res.circuits[ci]
    ch, n = c["channels"], c["cfg"].n_channels
    r = np.interp(xs, res.contour.x, res.contour.r)
    rc = r + np.array([ch.wall(x) + 0.5 * ch.height(x) for x in xs])
    dth = np.array([math.tan(ch.helix(x)) if ch.helix else 0.0 for x in xs]) / r
    th = np.concatenate([[0.0], np.cumsum(0.5 * (dth[1:] + dth[:-1]) * np.diff(xs))])
    X, Y, Z = [], [], []
    for i in range(n):
        a = th + 2 * math.pi * i / n
        X += list(xs * 1e3) + [None]
        Y += list(rc * np.cos(a) * 1e3) + [None]
        Z += list(rc * np.sin(a) * 1e3) + [None]
    return X, Y, Z


def surface_figure(res, quantity="T_wg", nx=140, nth=72):
    if res.regen is None:
        raise ValueError("no cooling result: add a cooling circuit and analyse first")
    name, unit, f = SURF[quantity]
    c0 = res.circuits[0]
    x0, x1 = c0["x_range"]
    xs = np.linspace(x0, x1, nx)
    st = res.regen.arrays()
    o = np.argsort(st["x"])
    v = np.interp(xs, st["x"][o], st[quantity][o]) * f
    r = np.interp(xs, res.contour.x, res.contour.r)
    ang = np.linspace(0, 2 * math.pi, nth)
    X = np.tile(xs * 1e3, (nth, 1))
    Y = np.outer(np.cos(ang), r) * 1e3
    Z = np.outer(np.sin(ang), r) * 1e3
    fig = go.Figure(go.Surface(x=X, y=Y, z=Z, surfacecolor=np.tile(v, (nth, 1)), colorscale=th.RAMP_SURFACE,
                               colorbar=dict(title=dict(text=unit), thickness=14, len=0.7),
                               hovertemplate="x %{x:.0f} mm<br>%{surfacecolor:.4g} " + unit + "<extra></extra>"))
    for i, cc in enumerate(res.circuits):
        px, py, pz = channel_paths(res, np.linspace(cc["x_range"][0], cc["x_range"][1], nx), i)
        fig.add_trace(go.Scatter3d(x=px, y=py, z=pz, mode="lines", line=dict(color=th.MAP_WALL_LINE, width=2),
                                   hoverinfo="skip", name=f"circuit {i} channels"))
    fig.update_layout(title=f"{name}, with the coolant channels", height=560, showlegend=False,
                      margin=dict(l=0, r=0, t=50, b=0), font=th.MAP_FONT,
                      scene=dict(aspectmode="data", xaxis_title="x (mm)", yaxis_title="y (mm)", zaxis_title="z (mm)",
                                 camera=dict(eye=dict(x=1.0, y=-1.8, z=0.8))))
    return fig


# --- CFD gallery ------------------------------------------------------------------------------------------------
WITHDRAWN_TAG = "Withdrawn, corrected run queued"
WITHDRAWN_GAS = ("Every run used a turbulent Prandtl number of 1.0 (0.85 applies), so the CFD heat transfer is too low "
                 "(by an amount not yet measured).")
WITHDRAWN_COOLANT = ("Turbulent Prandtl number 1.0 (0.85 applies) upstream, and the coolant runs created heat at the "
                     "coolant wall (spurious enthalpy term of the tabulated-density fluid); numbers are superseded.")
WITHDRAWN = {"gas-side-cfd.md": WITHDRAWN_GAS, "coolant-cht-shapes.md": WITHDRAWN_COOLANT, "coolant-cht.md": WITHDRAWN_COOLANT}
GALLERY = [
    ("Gas side (OpenFOAM, burnt gas through the test-case contour, no combustion, injector, film or PDMS)", "gas-side-cfd.md", [
        ("gas_side/map_T.png", "Gas temperature field, SST and SA turbulence models, full CFD result."),
        ("gas_side/map_Mach.png", "Mach number field through the nozzle, full CFD result."),
        ("gas_side/map_rho.png", "Gas density field, full CFD result."),
        ("gas_side/near_wall_T.png", "Gas temperature within 2.5 mm of the wall at the throat, with the boundary-layer edge."),
        ("gas_side/profiles_iso.png", "Temperature, speed and density against wall distance at six stations, two meshes."),
        ("gas_side/h_g.png", "Gas-side heat-transfer coefficient along the wall from the CFD."),
        ("gas_side/q_wall.png", "Wall heat flux along the engine from the CFD, SST and SA, coarse and fine mesh."),
        ("gas_side/overlay.png", "CFD against Bartz and the 2.3x basis: coefficient, BSEP hot wall and coolant temperature.")]),
    ("Coolant channel shapes (OpenFOAM conjugate heat transfer, IPA in IN718)", "coolant-cht-shapes.md", [
        ("coolant_cht_shapes/hx65_teardrop_2p3x_coarse_converged_sections_T.png", "65 deg teardrop channel, temperature sections, 2.3x gas side."),
        ("coolant_cht_shapes/tca_d_teardrop_2p3x_coarse_converged_sections_T.png", "58 deg teardrop channel, temperature sections, 2.3x gas side."),
        ("coolant_cht_shapes/hx45_square_2p3x_coarse_converged_sections_T.png", "45 deg square channel, temperature sections, 2.3x gas side."),
        ("coolant_cht_shapes/tca_d_teardrop_cleanSA_coarse_converged_sections_T.png", "58 deg teardrop channel on the clean-gas SA heat load."),
        ("coolant_cht_shapes/hx45_square_cleanSA_coarse_converged_sections_T.png", "45 deg square channel on the clean-gas SA heat load."),
        ("coolant_cht_shapes/overlay_shapes_2p3x.png", "CFD against BSEP along the engine for the three shapes, 2.3x gas side."),
        ("coolant_cht_shapes/overlay_shapes_cleanSA.png", "CFD against BSEP for the shapes on the clean-gas SA heat load.")]),
    ("Coolant channel, as-built 65 deg rectangular (OpenFOAM conjugate heat transfer)", "coolant-cht.md", [
        ("coolant_cht/resid2p3_fine_converged_longitudinal_section_T.png", "Temperature along one channel, fine mesh, 2.3x residual case."),
        ("coolant_cht/resid2p3_fine_converged_throat_section_T_full.png", "Temperature across one channel at the throat, fine mesh."),
        ("coolant_cht/resid2p3_fine_converged_3d_hotwall_T.png", "Hot-wall temperature on the 3-D channel model, fine mesh."),
        ("coolant_cht/resid2p3_coarse_converged_3d_streamlines_U.png", "Coolant streamlines coloured by speed, coarse mesh."),
        ("coolant_cht/asbuilt_fine_converged_3d_hotwall_q.png", "Hot-wall heat flux, as-built geometry, fine mesh."),
        ("coolant_cht/overlay_resid2p3.png", "CFD against BSEP, 2.3x residual case.")]),
    ("Inlet manifold (OpenFOAM RANS of the ring header, coarse mesh)", "manifold-cfd-results.md", [
        ("manifold_cfd/ring_midplane_p.png", "Static pressure in the ring header mid-plane."),
        ("manifold_cfd/ring_midplane_U.png", "Speed in the ring header mid-plane: the port jet strikes the inner wall."),
        ("manifold_cfd/stub0_axial_plane_p.png", "Static pressure along the first branch stub."),
        ("manifold_cfd/stub0_axial_plane_U.png", "Speed along the first branch stub.")]),
]


def gallery():
    """[(group title, doc page, [(url under /cfdimg, caption)], withdrawn reason or None)] for the files that exist."""
    out = []
    for title, page, items in GALLERY:
        have = [(f"/cfdimg/{p}", c) for p, c in items if (IMG / p).exists()]
        if have:
            out.append((title, page, have, WITHDRAWN.get(page)))
    return out
