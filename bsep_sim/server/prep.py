# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Data preparation for the live server's tier-3 tasks (wall section, whole-engine section, gas-flow grid, 3-D wall paths,
CFD gallery). No UI framework, no plotting library: plain numpy in, plain arrays out. Copied from bsep_sim/ui (wallcell.py,
heatmaps.py) so that package can be retired; the old UI keeps its own copies until then.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

from bsep_sim.materials.registry import NoData

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "docs" / "verification" / "img"
DEFAULT_CONDITIONS = dict(tensile="wrought_Haynes_plate", modulus="wrought_SM_T4", expansion="wrought_Haynes")
# quantity -> (title, unit, scale factor from SI)
QUANTITIES = {"mach": ("Mach number", "", 1.0), "T": ("Static temperature", "K", 1.0),
              "p": ("Static pressure", "bar", 1e-5), "rho": ("Gas density", "kg/m3", 1.0), "speed": ("Gas speed", "m/s", 1.0)}
NO_CFD = "The 2-D gas-flow solver (bsep_sim/cfd/euler2d.py) is not available in this build."


def solve_flow(res, plume, quality, progress=None):
    """Worker: the Euler solve for the last run (module is imported here so a missing solver gives a clear error)."""
    try:
        from bsep_sim.cfd import euler2d
    except ImportError as ex:
        raise RuntimeError(NO_CFD) from ex
    if not hasattr(euler2d, "from_engine"):
        raise RuntimeError(NO_CFD)
    return euler2d.from_engine(res, plume=plume, quality=quality, p_amb=res.config.operating.p_amb, progress=progress)


def flow_grids(field, x_crop_mm=None, nx=420, nr=150):
    """All of mach, T, p, rho, speed on one regular grid (x, r in mm, r mirrored, NaN outside the flow) so the browser can switch
    quantity without a new solve. Values in display units (T K, p bar, rho kg/m3, speed m/s); x_crop_mm trims the plume."""
    from bsep_sim.cfd import euler2d
    out = {}
    x = r = None
    for q, (name, unit, f) in QUANTITIES.items():
        x, r, z = euler2d.to_grid(field, q, nx, nr, mirror=True)
        if x_crop_mm is not None and q == "mach":
            keep = x * 1e3 <= x_crop_mm
        out[q] = dict(name=name, unit=unit, z=np.asarray(z, float) * f)
    keep = np.ones(len(x), bool) if x_crop_mm is None else (x * 1e3 <= x_crop_mm)
    for q in out:
        out[q]["z"] = np.round(out[q]["z"][:, keep], 4)
    return dict(x=np.asarray(x)[keep] * 1e3, r=np.asarray(r) * 1e3, grids=out)


def _sig(v, n=5):
    """v with n significant digits, so that the JSON stays short and a near vacuum keeps its value."""
    v = np.asarray(v, float)
    k = 10.0 ** (n - 1 - np.floor(np.log10(np.maximum(np.abs(v), 1e-30))))
    return np.round(v * k) / k


def flow_mesh(field, x_crop_mm=None, r_crop_mm=None):
    """The mesh of the solver for the pictures (euler2d.mesh) in the units of flow_grids: x, r in mm (r >= 0), the four nodes of every cell and one
    value a node. The crops leave out the cells that lie wholly outside."""
    from bsep_sim.cfd import euler2d
    m = euler2d.mesh(field, tuple(QUANTITIES))
    x, r, t = m["x"] * 1e3, m["r"] * 1e3, m["quads"]
    if x_crop_mm is not None:
        t = t[x[t].min(1) < x_crop_mm]
    if r_crop_mm is not None:
        t = t[r[t].min(1) < r_crop_mm]
    used, t = np.unique(t, return_inverse=True)
    return dict(x=np.round(x[used], 4), r=np.round(r[used], 4), quads=t.ravel(),
                v={q: _sig(m["values"][q][used] * f) for q, (_, _, f) in QUANTITIES.items()})


def _tools():
    t = str(ROOT / "tools")
    if t not in sys.path:
        sys.path.insert(0, t)
    import verify_wall2d as w2
    import verify_wall_fea as fea
    return w2, fea


def channel_outline(w, h, gable_deg=0.0, fillet=0.0, n_arc=8, roof=None):
    """Closed outline (s, y) of the printed channel, floor at y = 0 (liner side), top at y = h (closeout side), in the
    plane normal to the channel. Same shape as regen.Channels: one side wall turned into a gable about its mid height
    (area-preserving: the floor narrows by h tan(gable) / 4), four corners rounded by `fillet`. Left wall at s = 0.
    roof = (apex stand-out, apex height), m: the slope-following roof of regen.Channels, replaces gable_deg."""
    d, ya = roof if roof is not None else (0.5 * h * math.tan(math.radians(gable_deg)), 0.5 * h)
    floor = w - 0.5 * d
    if floor - 2.0 * fillet <= 0:
        raise ValueError("gable and fillets leave no channel floor")
    corners = [(0.0, 0.0), (floor, 0.0), (floor + d, ya), (floor, h), (0.0, h)]
    round_idx = {0, 1, 3, 4}
    pts = []
    for i, v in enumerate(corners):
        if i not in round_idx or fillet <= 0:
            pts.append(np.array(v))
            continue
        v, a, b = np.array(v), np.array(corners[i - 1]), np.array(corners[(i + 1) % len(corners)])
        d1, d2 = (a - v) / np.linalg.norm(a - v), (b - v) / np.linalg.norm(b - v)
        th = math.acos(np.clip(d1 @ d2, -1, 1))
        L = fillet / math.tan(th / 2)
        bis = (d1 + d2) / np.linalg.norm(d1 + d2)
        c = v + bis * fillet / math.sin(th / 2)
        a0, a1 = np.arctan2(*(v + d1 * L - c)[::-1]), np.arctan2(*(v + d2 * L - c)[::-1])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        pts += [c + fillet * np.array([math.cos(a), math.sin(a)]) for a in a0 + da * np.linspace(0, 1, n_arc)]
    out = np.array(pts)
    return np.vstack([out, out[:1]])


def printed_differs(cfg_cool):
    return cfg_cool.roof_gable_deg > 0 or bool(cfg_cool.roof_overhang_deg) or cfg_cool.corner_fillet > 0


def nodal(m, ib, comp):
    """Values at the 2 x 2 Gauss points of the basis ib (intorder 3), carried to the corners of each cell and averaged at the nodes of m."""
    fit = lambda p: np.stack([np.ones(p.shape[1]), p[0], p[1], p[0] * p[1]], axis=1)                      # noqa: E731
    W = fit(m.refdom.p) @ np.linalg.inv(fit(ib.quadrature[0]))
    shared = np.bincount(m.t.ravel())
    return {k: np.bincount(m.t.ravel(), weights=(W @ np.asarray(s).T).ravel()) / shared for k, s in comp.items()}


def stress_fields(m, T1, E, nu, eth, w, b, t, h, dp):
    """Nodal (xx hoop, zz axial, vm) stresses in Pa, eps_z and the nodal displacements (2, nodes) in m of the generalized-plane-strain solve of
    verify_wall_fea.solve_elastic on the Q1 mesh m with nodal temperatures T1 . The stresses are read at the 2 x 2 Gauss points
    of each cell, carried to its corners and averaged at the nodes, which leaves no ripples beside the sharp channel corners."""
    from skfem import Basis, ElementQuad1, ElementQuad2, ElementVector, FacetBasis
    from skfem.helpers import sym_grad
    _, fea = _tools()
    ib_s = Basis(m, ElementVector(ElementQuad2()), intorder=3)
    ib_t = Basis(m, ElementQuad1(), intorder=3)
    eth_q = np.vectorize(eth)(np.asarray(ib_t.interpolate(T1)))
    eps = 1e-12
    f = m.facets_satisfying
    chan = np.concatenate([
        f(lambda X: (np.abs(X[1] - t) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True),
        f(lambda X: (np.abs(X[0] - 0.5 * w) < eps) & (X[1] > t - eps) & (X[1] < t + h + eps), boundaries_only=True),
        f(lambda X: (np.abs(X[1] - (t + h)) < eps) & (X[0] < 0.5 * w + eps), boundaries_only=True)])
    fb_p = FacetBasis(m, ElementVector(ElementQuad2()), facets=chan, intorder=4)
    u, ez, lam, mu = fea.solve_elastic(m, E, nu, eth_q, ib_s, fb_p, dp)
    G = sym_grad(ib_s.interpolate(u))
    tr = G[0, 0] + G[1, 1]
    th3 = (3 * lam + 2 * mu) * eth_q
    comp = {"xx": 2 * mu * G[0, 0] + lam * (tr + ez) - th3, "yy": 2 * mu * G[1, 1] + lam * (tr + ez) - th3,
            "xy": 2 * mu * G[0, 1], "zz": (lam + 2 * mu) * ez + lam * tr - th3}

    nod = nodal(m, ib_t, comp)
    vm = np.sqrt(0.5 * ((nod["xx"] - nod["yy"]) ** 2 + (nod["yy"] - nod["zz"]) ** 2 + (nod["zz"] - nod["xx"]) ** 2)
                 + 3 * nod["xy"] ** 2)
    return nod["xx"], nod["zz"], vm, float(ez), u[ib_s.nodal_dofs]


def _loads(res, x, r, w, b, t, Tb, pc, i, st):
    """(wall screen of the station, thermal strain from the start temperature, pressure over the gas, tensile, modulus and expansion condition)"""
    from bsep_sim.engine import analysis
    from bsep_sim.structures import allowables as al
    from bsep_sim.structures import chamber_wall as cw
    s = res.config.structures
    ten, mod, exp = al.liner_conditions(res.config.liner, s, (DEFAULT_CONDITIONS["tensile"], DEFAULT_CONDITIONS["modulus"],
                                                              DEFAULT_CONDITIONS["expansion"]))
    T_start = s.T_start if s is not None else al.T_REF
    pg = float(analysis.gas_static_pressure(res)(x))
    ws = cw.wall_stress(p_coolant=pc, p_gas=pg, T_wg=float(st["T_wg"][i]), T_wc=float(st["T_wc"][i]), t=t, ell=w, w=b,
                        r=r, T_closeout=Tb, T_start=T_start, tensile_condition=ten, modulus_condition=mod,
                        allow_extrapolation=True, expansion_condition=exp)
    return ws, lambda T_: al.thermal_strain(T_, True, exp) - al.thermal_strain(T_start, True, exp), pc - pg, ten, mod, exp


def _stress(res, m, T, x, r, w, b, t, h, Tb, pc, i, st):
    from bsep_sim.structures import allowables as al
    ws, strain, dp, ten, mod, exp = _loads(res, x, r, w, b, t, Tb, pc, i, st)
    hoop, axial, vm, ez, move = stress_fields(m, T, ws.E, ws.nu, strain, w, b, t, h, dp)
    sy = np.vectorize(lambda T_: al.yield_strength(T_, ten, True))(T)
    return dict(move=move, hoop=hoop / 1e6, axial=axial / 1e6, vm=vm / 1e6, sy=sy / 1e6, dp_bar=dp / 1e5, tensile=ten,
                expansion=exp, modulus=mod, T_end=float(al.range_K(ten)[1]))


def printed_cell(res, i, st, closeout, mesh=None):
    """The wall cell of station i of the march st with the channel as it is printed (structures.printed_cell): (mesh, T, stress like _stress or
    None, outline of the channel (points, 2) in m, facets by name). The stress is None without strength data for the liner."""
    from bsep_sim.structures import allowables as al
    from bsep_sim.structures import printed_cell as pc
    ch, x = res.channels, float(st["x"][i])
    r = float(res.contour.radius(x))
    w, h, t, _, b, _, _ = ch.section(x, r)
    hc, Tb, p, psi, half = float(st["h_c"][i]), float(st["T_b"][i]), float(st["p"][i]), float(st["psi_floor"][i]), 0.5 * (w + b)
    wall = pc.sides(w, h, ch.apex(x, h), ch.roof_facets(x)[2], ch.fillet, "parallelogram" if ch.roof_shape == "parallelogram" and ch.roof else "gable")
    m, num, grid = pc.mesh(w, b, t, h, closeout, wall, mesh or pc.MESH)
    edges = pc.edges(m, num, grid)
    T = pc.temperatures(m, edges, res.gas, x, res.liner.conductivity, w, half, t, hc, Tb, r, psi, float(st["boil"][i]) / psi)
    line = np.vstack([wall["floor"], wall["right"][1:], wall["lid"][::-1][1:], wall["left"][::-1][1:]]) + [0.0, t]
    try:
        ws, strain, dp, ten, _, _ = _loads(res, x, r, w, b, t, Tb, p, i, st)
        s = pc.stresses(m, edges, T, ws.E, ws.nu, strain, half, dp)
        sy = np.vectorize(lambda v: al.yield_strength(v, ten, True))(T)
        s = dict(move=s["move"], **{k: s[k] / 1e6 for k in ("hoop", "axial", "vm")}, sy=sy / 1e6, T_end=float(al.range_K(ten)[1]))
    except NoData:
        s = None
    return m, T, s, line, edges


POINTS = {"hot face, channel centre": ("hot_mid", 0.0, 0.0), "hot face, rib side": ("hot_root", 0.5, 0.0),
          "channel floor, centre": ("cold_mid", 0.0, 1.0), "channel floor, rib corner": ("cold_root", 0.5, 1.0)}


def points_table(m, T, stress, w, t):
    """Rows at the four screen points of the wall check (the corner read t/4 from the singular corner)."""
    rows = []
    P = m.p
    for name, (_, fx, fy) in POINTS.items():
        px, py = fx * w - (0.25 * t if (fx and fy) else 0.0), fy * t
        j = int(np.argmin((P[0] - px) ** 2 + (P[1] - py) ** 2))
        row = dict(point=name, T=float(T[j]))
        if stress is not None:
            row.update(hoop=float(stress["hoop"][j]), vm=float(stress["vm"][j]), beyond=bool(T[j] > stress["T_end"]),
                       sf=float(stress["sy"][j] / stress["vm"][j]) if stress["vm"][j] > 0 and T[j] <= stress["T_end"]
                       else None)
        rows.append(row)
    return rows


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
    `exaggerate`; the gas core radius is always true. `layers` has the edges of the layers (mm) and their temperatures along x,
    for a picture without a raster."""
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
    mm, K = (lambda v: np.round(v * 1e3, 4)), (lambda v: np.round(v, 1))       # noqa: E731
    layers = dict(r=mm(r), liner=mm(y1), channel=mm(y2), closeout=mm(y3), cooled=cooled, T_gas=K(gas_core_T(res, xs)) if show_gas else None, T_wg=K(Twg), T_wc=K(Twc), T_b=K(Tb))
    return dict(layers=layers, x=xs * 1e3, y=y * 1e3, z=np.round(Z, 0), grey=G, exaggerate=k, closeout_assumed=co_assumed,
                closeout_mm=co * 1e3, gas_core="1-D isentropic gas temperature" if show_gas else "hidden",
                zmin=float(np.nanmin(Z)), zmax=float(np.nanmax(Z)))


def channel_paths(res, xs, ci=0):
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
