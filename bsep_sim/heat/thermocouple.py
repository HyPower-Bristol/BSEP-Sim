# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Thermocouple placement: what a TC at depth d from the hot wall reads against the hot-wall temperature and heat flux, the
inverse (T_wg and q from one or two readings) and the lag of the junction in a start-up (docs/models/thermocouple.md). SI units
in the functions; the CLI and the server take mm.

Forward model, two levels at one station of circuit 0 (x in m from the throat, nearest march station):
  "2d"  the planar half-cell finite-element conduction of tools/verify_wall2d.py (the model behind the app's wall sections: liner,
        rib and closeout, closeout cooled on its channel face, outer face adiabatic, h_g(T) Bartz on the hot face, the march's
        h_c and T_b on every wetted face). The reading is the nodal field interpolated at (s, d): s the distance from the channel
        centreline across the pitch (a TC at angle a from a channel centreline: s = a (r + t) cos(helix), in the plane normal to
        the channel), d the depth from the hot wall.
  "1d"  radial conduction through the liner with the march's own wall model (heat/regen._wall_cold_side), the rib as a straight
        fin from T_wc with an adiabatic tip (the closeout then sits at the tip temperature); no spreading, so it cannot tell a
        TC over a channel from one over a rib. The fallback where the 2-D tool is not importable.
"auto" uses 2-D if it imports. The gas side can be scaled by a factor f on h_g (the held 2.3x residual is an f; see the throat
thermocouple screens) to invert a reading.

Inverse: from a pair of liner readings (T1 at d1, T2 at d2, same x, same angle) the 1-D steady cylindrical Kirchhoff relation
  int_{T2}^{T1} k dT = q r_0 ln((r_0 + d2)/(r_0 + d1)),   int_{T1}^{T_wg} k dT = q r_0 ln((r_0 + d1)/r_0)
gives q and T_wg exactly for 1-D radial conduction with k(T); heat spreading into a rib biases it (the forward 2-D model shows by
how much). From one reading: the forward model at a set of gas scales is interpolated for the reading (monotone in f).

Junction lag: dT_j/dt = (T_local - T_j)/tau, T_local from the transient's liner nodes (run with keep_nodes), exact for the
piecewise-linear T_local between output times. tau is an INPUT (a stated response time, or lumped_tau from a bead and a contact
coefficient that you supply): no value is assumed here.
"""
from __future__ import annotations

import math

import numpy as np

from bsep_sim.heat import regen

CLOSEOUT_DEFAULT = 1.0e-3        # as ui/wallcell.py: used only when the config states none (flagged)


class _Scaled:
    """Gas object with h_g multiplied by f (q = f q_bartz): what a 2.3x-style residual does."""

    def __init__(self, gas, f):
        self.g, self.f, self.t0 = gas, f, gas.t0

    def q(self, x, T):
        q, fl = self.g.q(x, T)
        return self.f * q, fl

    def t_drive(self, x):
        return self.g.t_drive(x)


def _w2():
    try:
        from bsep_sim.ui import wallcell
        return wallcell._tools()[0]
    except Exception:                       # tools/ or scikit-fem not importable: 1-D fallback
        return None


def station(res, x_mm):
    """The circuit-0 march station nearest x_mm [mm from the throat]: geometry and the march's own values there."""
    if res.regen is None or getattr(res, "gas", None) is None:
        raise ValueError("thermocouple: needs the cooling march (add a cooling circuit and analyse first)")
    st = res.regen.arrays()
    lo, hi = float(st["x"].min()), float(st["x"].max())
    if not lo - 1e-3 <= x_mm * 1e-3 <= hi + 1e-3:
        raise ValueError(f"thermocouple: x = {x_mm:g} mm is outside the cooled length ({lo * 1e3:.1f} to {hi * 1e3:.1f} mm from the throat)")
    i = int(np.argmin(np.abs(st["x"] - x_mm * 1e-3)))
    x = float(st["x"][i])
    r = float(res.contour.radius(x))
    w, h, t, pitch, b, area, dh = res.channels.section(x, r)
    s = res.config.structures
    clo = s.closeout_thickness if s is not None and s.closeout_thickness else None
    if clo is None and res.config.transient is not None:
        clo = res.config.transient.closeout_thickness
    return dict(x=x, r=r, w=w, h=h, t=t, pitch_n=w + b, b=b, hc=float(st["h_c"][i]), psi=float(st["psi_floor"][i]), lid=float(st["boil"][i] / st["psi_floor"][i]), Tb=float(st["T_b"][i]),
                p=float(st["p"][i]), T_wg=float(st["T_wg"][i]), T_wc=float(st["T_wc"][i]), q=float(st["q"][i]),
                closeout=clo, closeout_assumed=clo is None, n_wall=res.channels.n_wall * res.channels.branches(x),
                cos_helix=1.0 / res.channels.path_factor(x), index=i)


def locate(sd, depth, angle_deg=None):
    """Where a TC at `depth` [m] from the hot wall and `angle_deg` from a channel centreline (None = rib centreline) sits in the
    half cell: (s_n, component). Raises if the point is in the coolant, or beyond the closeout's outer face."""
    t, h, w, hp = sd["t"], sd["h"], sd["w"], 0.5 * sd["pitch_n"]
    clo = sd["closeout"] if sd["closeout"] else CLOSEOUT_DEFAULT
    if not 0.0 <= depth <= t + h + clo + 1e-12:
        raise ValueError(f"thermocouple: depth {depth * 1e3:.3f} mm is outside the wall ({0.0:.1f} to {(t + h + clo) * 1e3:.3f} mm "
                         f"from the hot face: liner {t * 1e3:.2f}, channel layer {h * 1e3:.2f}, closeout {clo * 1e3:.2f})")
    if angle_deg is None:
        s = hp
    else:
        pa = 360.0 / sd["n_wall"]
        a = abs(((angle_deg + pa / 2.0) % pa) - pa / 2.0)
        s = math.radians(a) * (sd["r"] + t) * sd["cos_helix"]
        s = min(s, hp)
    if depth <= t + 1e-12:
        comp = "liner"
    elif depth <= t + h + 1e-12:
        comp = "rib"
        if s < 0.5 * w - 1e-12:
            raise ValueError(f"thermocouple: depth {depth * 1e3:.2f} mm at {s * 1e3:.2f} mm from the channel centreline is in the "
                             f"coolant (channel half width {0.5 * w * 1e3:.2f} mm): move into the rib "
                             f"(angle >= {math.degrees(0.5 * w / ((sd['r'] + t) * sd['cos_helix'])):.1f} deg) or the closeout")
    else:
        comp = "closeout"
    return s, comp


def _k1d(res, sd, f):
    """1-D forward: hot-wall T and flux at gas scale f from the march's h_c and T_b (the march's own wall balance)."""
    from scipy.optimize import brentq
    ch, gas, k = res.channels, res.gas, res.liner.conductivity
    x, r, h, t = sd["x"], sd["r"], sd["h"], sd["t"]
    w, _, _, _, land, _, _ = ch.section(x, r)
    nw = sd["n_wall"]
    pg = 2.0 * math.pi * r / nw
    floor, sides = ch.heat_widths(w, h, x)
    pf = ch.path_factor(x)

    def balance(Twg):
        qg = f * gas.q(x, Twg)[0]
        Qp = qg * pg
        Twc = regen._wall_cold_side(Twg, Qp, r, t, nw, k)
        eta = regen.fin_efficiency(sd["hc"], k(Twc), land, h)
        return Qp - sd["hc"] * (Twc - sd["Tb"]) * (sd["psi"] * floor + eta * sides) * pf, Twc, qg, land

    Twg = brentq(lambda T: balance(T)[0], sd["Tb"], gas.t_drive(x) - 1e-9, xtol=1e-9, rtol=1e-13)
    _, Twc, q, land = balance(Twg)
    return Twg, Twc, q, land


def depth_profile_1d(res, sd, Twg, q, depth, land, Twc):
    """T at `depth` in the liner (radial Kirchhoff march from the hot face) or, below the liner, the straight-fin rib centreline
    (adiabatic tip); the closeout is at the fin-tip temperature (it carries no heat in steady firing)."""
    from scipy.integrate import solve_ivp
    k, r0, t, h = res.liner.conductivity, sd["r"], sd["t"], sd["h"]
    if depth <= t:
        if depth == 0.0:
            return Twg
        sol = solve_ivp(lambda d, T: [-q * r0 / (k(T[0]) * (r0 + d))], (0.0, depth), [Twg], rtol=1e-10, atol=1e-8)
        return float(sol.y[0, -1])
    m = math.sqrt(2.0 * sd["hc"] / (k(Twc) * land))
    y = min(depth - t, h)                                         # height above the channel floor
    return sd["Tb"] + (Twc - sd["Tb"]) * math.cosh(m * (h - y)) / math.cosh(m * h)


def forward(res, x_mm, depth_mm, angle_deg=None, gas_scale=1.0, model="auto", closeout=None):
    """Reading of a TC at `depth_mm` from the hot wall at `x_mm` from the throat (nearest station) and `angle_deg` from a
    channel centreline (None = rib centreline), on gas side scaled by `gas_scale`. Returns a dict with the reading, the hot-wall
    T and flux under the TC, the component it sits in, the model used and the march's unscaled values for reference."""
    sd = station(res, x_mm)
    if closeout is not None:
        sd["closeout"], sd["closeout_assumed"] = closeout, False
    d = depth_mm * 1e-3
    s, comp = locate(sd, d, angle_deg)
    w2 = _w2() if model in ("auto", "2d") else None
    if model == "2d" and w2 is None:
        raise ValueError("thermocouple: the 2-D wall cell (tools/verify_wall2d.py, scikit-fem) is not available here")
    use2d = w2 is not None
    flags = []
    if sd["closeout_assumed"]:
        flags.append(f"closeout thickness not set: {CLOSEOUT_DEFAULT * 1e3:g} mm assumed (as the wall-section view)")
    if use2d:
        clo = sd["closeout"] or CLOSEOUT_DEFAULT
        out, T, m = w2.solve_cell(_Scaled(res.gas, gas_scale), sd["x"], res.liner.conductivity, sd["w"], sd["b"], sd["t"], sd["h"],
                                  sd["hc"], sd["Tb"], clo, sd["r"], psi=sd["psi"], lid=sd["lid"])
        from skfem import Basis, ElementQuad1
        ip = Basis(m, ElementQuad1()).interpolator(T)
        hp = 0.5 * sd["pitch_n"]
        eps = 1e-9 * hp

        def at(sx, yy):
            sx = min(max(sx, eps), hp - eps)
            return float(ip(np.array([[sx], [min(max(yy, eps), sd["t"] + sd["h"] + clo - eps)]]))[0])
        reading, Twg_loc = at(s, d), at(s, 0.0)
        q_loc = float(_Scaled(res.gas, gas_scale).q(sd["x"], Twg_loc)[0])
        res_ = dict(reading_K=reading, T_wg_K=Twg_loc, q_W_m2=q_loc, T_wg_mean_K=out["T_wg_mean"], q_mean_W_m2=out["q_mean"],
                    model="2d")
        try:
            Twg1, Twc1, q1, land = _k1d(res, sd, gas_scale)
            res_["reading_1d_K"] = depth_profile_1d(res, sd, Twg1, q1, d, land, Twc1)
        except Exception as e:                                       # 1-D comparison is a bonus
            flags.append(f"1-D comparison not computed: {e}")
    else:
        Twg1, Twc1, q1, land = _k1d(res, sd, gas_scale)
        res_ = dict(reading_K=depth_profile_1d(res, sd, Twg1, q1, d, land, Twc1), T_wg_K=Twg1, q_W_m2=q1, model="1d")
        flags.append("1-D radial conduction: no spreading into the rib, so the angle makes no difference. Rib readings are the "
                     "fin-centreline temperature and the closeout the fin-tip temperature")
    res_.update(x_mm=sd["x"] * 1e3, depth_mm=depth_mm, component=comp, s_mm=s * 1e3, half_pitch_mm=0.5 * sd["pitch_n"] * 1e3,
                gas_scale=gas_scale, march_T_wg_K=sd["T_wg"], march_T_wc_K=sd["T_wc"], march_q_W_m2=sd["q"], T_b_K=sd["Tb"],
                h_c=sd["hc"], liner_mm=sd["t"] * 1e3, channel_height_mm=sd["h"] * 1e3, closeout_mm=(sd["closeout"] or CLOSEOUT_DEFAULT) * 1e3,
                flags=flags)
    if gas_scale != 1.0:
        res_["flags"].append(f"gas side scaled by {gas_scale:g} on h_g (a scenario of the inversion. Do not use it as a design value)")
    return res_


def infer_pair(res, x_mm, d1_mm, T1, d2_mm, T2):
    """T_wg and q from two liner readings (d1 < d2) by the 1-D steady cylindrical Kirchhoff relation (module docstring)."""
    from scipy.optimize import brentq
    sd = station(res, x_mm)
    d1, d2 = d1_mm * 1e-3, d2_mm * 1e-3
    if not 0.0 <= d1 < d2 <= sd["t"] + 1e-12:
        raise ValueError(f"thermocouple pair: needs 0 <= d1 < d2 <= liner thickness {sd['t'] * 1e3:.3f} mm (1-D inference is for "
                         "the liner, the rib and closeout need the forward model)")
    if not T1 > T2:
        raise ValueError("thermocouple pair: the reading nearer the hot face must be the hotter (T1 > T2)")
    k = res.liner.conductivity
    r0 = sd["r"]

    def phi(Ta, Tb_):                         # int k dT, Simpson on 64 intervals
        TT = np.linspace(Ta, Tb_, 65)
        kk = np.array([k(T) for T in TT])
        return float(np.trapezoid(kk, TT))
    q = phi(T2, T1) / (r0 * math.log((r0 + d2) / (r0 + d1)))
    target = q * r0 * math.log((r0 + d1) / r0)
    Twg = T1 if d1 == 0.0 else brentq(lambda T: phi(T1, T) - target, T1, T1 + 3000.0)
    return dict(T_wg_K=Twg, q_W_m2=q, x_mm=sd["x"] * 1e3, flags=["1-D radial steady conduction under the TC pair, k(T) of the "
                "liner. Heat spreading into ribs and any depth error are not in it: on the demo engine spreading makes q 7 % low under a rib and 3 % high under a channel"])


def infer_single(res, x_mm, depth_mm, reading_K, angle_deg=None, model="auto", scales=(0.25, 0.5, 0.75, 1.0, 1.25, 1.5)):
    """T_wg and q from one reading: the gas scale at which the forward model gives the reading, found between the two
    neighbouring `scales`. The reading must fall inside the range of the scaled forward readings."""
    from scipy.optimize import brentq
    rows = [forward(res, x_mm, depth_mm, angle_deg, f, model) for f in scales]
    R = np.array([r["reading_K"] for r in rows])
    if not np.all(np.diff(R) > 0):
        raise ValueError("thermocouple: the reading is not monotone in the gas scale here. Cannot invert")
    if not R[0] <= reading_K <= R[-1]:
        raise ValueError(f"thermocouple: reading {reading_K:.1f} K is outside the {R[0]:.1f}-{R[-1]:.1f} K the forward model gives "
                         f"for gas scales {scales[0]:g}-{scales[-1]:g}")
    i = min(int(np.searchsorted(R, reading_K, side="right")) - 1, len(R) - 2)
    at = lambda f: forward(res, x_mm, depth_mm, angle_deg, f, model)          # noqa: E731
    f = brentq(lambda f: at(f)["reading_K"] - reading_K, scales[i], scales[i + 1], xtol=1e-5)
    hit = at(f)
    out = dict(T_wg_K=hit["T_wg_K"], q_W_m2=hit["q_W_m2"], gas_scale=f, model=rows[0]["model"], component=rows[0]["component"],
               table=[dict(gas_scale=f, reading_K=r["reading_K"], T_wg_K=r["T_wg_K"], q_W_m2=r["q_W_m2"]) for f, r in zip(scales, rows)],
               flags=[f for f in rows[0]["flags"] if not f.startswith("gas side scaled")])
    return out


def lumped_tau(rho, cp, d_bead, h_contact):
    """Time constant of a spherical junction of diameter d_bead (rho c V / (h A) = rho c d / (6 h)); h_contact is the caller's."""
    if not (rho > 0 and cp > 0 and d_bead > 0 and h_contact > 0):
        raise ValueError("lumped_tau: rho, cp, d_bead and h_contact must be > 0")
    return rho * cp * d_bead / (6.0 * h_contact)


def lag(t, T_local, tau, T0=None):
    """First-order junction lag of a sampled local temperature: dT_j/dt = (T_local - T_j)/tau, exact for T_local linear between
    samples. T_j starts at T0 (default T_local[0])."""
    if not tau > 0:
        raise ValueError("lag: tau must be > 0")
    t, T = np.asarray(t, float), np.asarray(T_local, float)
    Tj = np.empty_like(T)
    Tj[0] = T[0] if T0 is None else T0
    for i in range(1, len(t)):
        dt = t[i] - t[i - 1]
        e = math.exp(-dt / tau)
        s = (T[i] - T[i - 1]) / dt                                # local ramp rate
        # solution of dTj/dt = (T_{i-1} + s u - Tj)/tau over u in [0, dt]
        Tj[i] = T[i] - s * tau + (Tj[i - 1] - T[i - 1] + s * tau) * e
    return Tj


def response(run, x_mm, depth_mm, tau, component="liner"):
    """Reading of a lagged junction at depth_mm in the liner (or the closeout node, component="closeout") through a transient run
    made with keep_nodes=True. Returns arrays and the lag summary. The transient resolves the liner in n_liner nodes and the
    closeout as one lumped node; the rib is not resolved (no reading there)."""
    r = run.result
    if component == "closeout":
        j = int(np.argmin(np.abs(r.x - x_mm * 1e-3)))
        Tl = r.T_closeout[:, j]
        where = "closeout node (lumped)"
    else:
        if r.T_nodes is None:
            raise ValueError("thermocouple response: run the transient with keep_nodes=True")
        j = int(np.argmin(np.abs(r.x - x_mm * 1e-3)))
        g = run.circuit.g[j]
        if depth_mm * 1e-3 > g["t"] + 1e-12:
            raise ValueError(f"thermocouple response: depth {depth_mm} mm is beyond the liner ({g['t'] * 1e3:.3f} mm): the transient "
                             "does not resolve the rib. Use component='closeout' for the closeout node")
        dn = g["t"] * np.arange(run.circuit.nl + 1) / run.circuit.nl
        Tl = np.array([np.interp(depth_mm * 1e-3, dn, row) for row in r.T_nodes[:, j, :]])
        where = f"liner at {depth_mm:g} mm (linear between the {run.circuit.nl + 1} nodes)"
    Tj = lag(r.t, Tl, tau)
    i_pk = int(np.argmax(Tl))
    thr = Tl[0] + 0.9 * (Tl.max() - Tl[0])
    hit_l, hit_j = np.nonzero(Tl >= thr)[0], np.nonzero(Tj >= thr)[0]
    return dict(t=r.t, T_local=Tl, T_junction=Tj, x_mm=float(r.x[j]) * 1e3, where=where, tau=tau,
                T_local_peak_K=float(Tl.max()), T_junction_peak_K=float(Tj.max()), t_peak_s=float(r.t[i_pk]),
                max_lag_error_K=float(np.max(np.abs(Tl - Tj))),
                t90_local_s=float(r.t[hit_l[0]]) if len(hit_l) else float("nan"),
                t90_junction_s=float(r.t[hit_j[0]]) if len(hit_j) else float("nan"),
                flags=["1-D radial liner nodes of the transient: no rib spreading, hole disturbance or contact resistance. "
                       "Tau is the caller's input"])
