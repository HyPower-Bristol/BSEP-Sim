# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ratcheting with nonlinear kinematic (Chaboche) hardening: published constants, the closed form for uniaxial cycles and the strain left per fire
(docs/models/structures-ratcheting.md). The finite elements are in cyclic.py (hardening 'chab'). SI units.

Constants: IN718 at 1200 F (922 K), Abdel-Kader, Eftis and Jones 1988 (NTRS 19880012118), Table 3, optimal values and Eq 37:
  back stress  dY = c (a de_p - Y dp), a = 30 ksi, c = 350                 isotropic part after softening  q = 50 ksi
  overstress   K (de_p/dt)^(1/n), K = 155 ksi s^(1/n), n = 5.1             rate-dependent first value of R  Eq 37
  recovery     g |Y|^m with g = 0.4e-10, m = 7 (ksi, s). It lowers the saturated back stress at slow rates (`saturated_back_stress`)
The recovery is left out of the finite elements, and so is the drift of R from its first value to q. The rate enters through one number, the elastic limit
k = q + K rate^(1/n) of the softened metal. No published constants are held at any other temperature."""
from __future__ import annotations

import math

import numpy as np

KSI = 6.894757e6
T_IN718 = 922.04
A, C_RATE, K_VISC, N_VISC, Q = 30.0 * KSI, 350.0, 155.0 * KSI, 5.1, 50.0 * KSI
E_IN718, NU_IN718 = 24.73e3 * KSI, 0.3356
RECOVERY = (0.4e-10, 7.0)
BETA = (48.88, 18.30, 2.767, 0.2082, 0.7813e-2, 0.1174e-3)          # Eq 37


def first_limit(rate):
    """R_0 of Eq 37, Pa: isotropic part before cyclic softening at a strain rate in 1/s."""
    x = math.log(rate)
    return Q * (1.0 + math.log(1.0 + math.exp(sum(b * x ** i for i, b in enumerate(BETA)))))


def saturated_back_stress(rate):
    """Back stress in steady flow, Pa: c (a - Y) rate = g Y^m."""
    from scipy.optimize import brentq
    return KSI * brentq(lambda y: C_RATE * (A / KSI - y) * rate - RECOVERY[0] * y ** RECOVERY[1], 0.0, A / KSI)


def in718(rate=1e-3):
    """Constants of cyclic.Material(hardening='chab') for softened IN718 at 922 K and a strain rate in 1/s."""
    return dict(T=[T_IN718], k=[Q + K_VISC * rate ** (1.0 / N_VISC)], a=[A], c=[C_RATE])


def uniaxial_drift(s_max, s_min, k, a, c):
    """Strain gained per steady cycle between two stresses: ln[(a^2 - (s_min + k)^2)/(a^2 - (s_max - k)^2)]/c. 0 when the cycle is elastic, inf when a stress is beyond k + a."""
    if s_max - k >= a or -(s_min + k) >= a:
        return math.inf if s_max + s_min > 0 else -math.inf
    if s_max - s_min <= 2.0 * k:
        return 0.0
    return math.log((a * a - (s_min + k) ** 2) / (a * a - (s_max - k) ** 2)) / c


def uniaxial_run(path, k, a, c):
    """Plastic strain after each stress of `path` (Pa), rate-independent, integrated exactly along each half cycle. -> array."""
    X = e = 0.0
    out = []
    for s in path:
        for sgn in (1.0, -1.0):
            Y = sgn * s - k                              # back stress needed, in the direction of flow
            if Y > sgn * X:
                if Y >= a:
                    raise ValueError("the stress is beyond the saturated strength k + a")
                e += sgn * math.log((a - sgn * X) / (a - Y)) / c
                X = sgn * Y
        out.append(e)
    return np.array(out)


# --- a wall section over several fires ----------------------------------------------------------------------------------

def fire_history(h_gas, T_gas, h_cool, T_cool, p_cool, p_gas, burn, ramp=0.25, T_amb=293.15, h_soak=500.0, t_soak=300.0, T_wall=None, coolant_first=0.0):
    """cyclic.FireBC of one fire: gas side and pressures rise and fall over `ramp` s, `burn` s in between, then a soak to T_amb. h_gas: number, or values at T_wall.
    coolant_first: seconds of full coolant flow before the gas starts (a cryogenic coolant then chills the wall)."""
    from bsep_sim.structures.cyclic import FireBC
    t = [np.linspace(0.0, max(coolant_first, 1e-3), 9)] if coolant_first else [np.array([0.0])]
    t0 = float(t[0][-1])
    t = np.unique(np.concatenate([*t, t0 + np.linspace(0, ramp, 9), t0 + ramp + np.linspace(0, burn, max(9, int(burn / 0.1))), t0 + ramp + burn + np.linspace(0, ramp, 9)]))
    f = np.interp(t, [t0, t0 + ramp, t0 + ramp + burn, t0 + 2 * ramp + burn], [0.0, 1.0, 1.0, 0.0])
    one = np.ones_like(t)
    c = one if coolant_first else np.maximum(f, 0.02)
    hs = np.atleast_1d(np.asarray(h_gas, float))
    Tw = np.atleast_1d(np.asarray(T_wall, float)) if T_wall is not None else np.array([300.0, 2000.0])
    return FireBC(t=t, fh=f, T0=T_gas * one, hc=h_cool * c, Tb=T_cool * one, pc=p_cool * (one if coolant_first else f), pg=p_gas * f, h_ss_T=Tw, h_ss=hs if len(hs) == len(Tw) else np.full(len(Tw), hs[0]),
                  T_amb=T_amb, h_soak=h_soak, t_soak=t_soak)


def run_section(w, land, t, h, closeout, bc, mat, thermal, fires=3, mesh=(6, 4, 6, 6, 3), start=None):
    """Fires of one wall section. -> dict(ok, T_peak, T_min, per_fire = [dict(thinning_um, bulge_um, range, drift_hoop)], slice). Thinning is the change of the wall
    thickness at the middle of the channel since the start, positive when it gets thinner. start: function of the depth from the hot face -> plastic strain (hoop, axial) before the
    first fire (print_strain.start_strain)."""
    from bsep_sim.structures import cyclic as cy
    s = cy.build_cell(w, land, t, h, closeout, mat, thermal, mesh=mesh)
    if start is not None:
        a, b = start(s.Nmat @ s.X[1])
        s.ep[:, 0], s.ep[:, 1], s.ep[:, 2] = a, -(a + b), b
    out = cy.run_fires(s, bc, nfires=fires)
    rows = [r for r in cy.fire_metrics(out, mat) if r["probe"] == "hc"] if mat.chaboche is None else None
    if rows is None:                                      # a material without an elongation has no ductility measure
        class M:
            fracture_strain = staticmethod(lambda T: 1.0)
        rows = [r for r in cy.fire_metrics(out, M) if r["probe"] == "hc"]
    T = [x for q in out["heat"][1::2] for x in q]
    per = [dict(fire=r["cycle"], thinning_um=-r["thinning_um"], bulge_um=r["bulge_um"], range=r["dEps_p_eq"], drift_hoop=r["drift_hoop"]) for r in rows]
    return dict(ok=bool(all(f["ok"] for f in out["fires"])), T_peak=float(max(x.max() for x in T)), T_min=float(min(x.min() for x in T)), per_fire=per, slice=s)


SHOWN_BURN = 5.0               # s, calculated when no fire length is given, as in the creep check
LAWS = ("kin", "epp", "chab")


def section(res, x=None, burn=None):
    """The hottest cooled station of an analysed engine, or the one nearest to x: (hot wall of the march, x, channel width, land, wall, height, closeout, cyclic.FireBC)."""
    from bsep_sim.engine.analysis import gas_static_pressure
    cfg, s = res.config, res.config.structures
    if s is None or s.closeout_thickness is None or not getattr(res, "circuits", None):
        raise ValueError("the ratchet run needs a cooling circuit and a structures block with closeout_thickness")
    every = [(c, leg.arrays()) for c in res.circuits for leg in c["legs"]]          # the hottest of all circuits and legs, or the nearest to x, the hotter one where two stand there
    c, a = max(every, key=lambda q: float(q[1]["T_wg"].max()) if x is None else (-round(float(np.abs(q[1]["x"] - x).min()), 9), float(q[1]["T_wg"][int(np.argmin(np.abs(q[1]["x"] - x)))])))
    i = int(np.argmax(a["T_wg"])) if x is None else int(np.argmin(np.abs(a["x"] - x)))
    xs = float(a["x"][i])
    w, h, t, _, land, _, _ = c["channels"].section(xs, float(res.contour.radius(xs)))
    T0, Tw = float(res.gas.t_drive(xs)), np.linspace(300.0, 1600.0, 9)
    bc = fire_history([res.gas.q(xs, float(T))[0] / (T0 - T) for T in Tw], T0, float(a["h_c"][i]), float(a["T_b"][i]), float(a["p"][i]), float(gas_static_pressure(res)(xs)),
                      burn or s.burn_time or SHOWN_BURN, T_wall=Tw, T_amb=s.T_start)
    return float(a["T_wg"][i]), xs, w, land, t, h, s.closeout_thickness, bc


def assess(res, fires=3, burn=None, rate=1e-3, x=None):
    """The hottest cooled station (or the one nearest to x) of an analysed engine over several fires with the three hardening laws. -> dict(status, why, x, laws)."""
    from bsep_sim.structures import cyclic as cy
    if fires < 2:
        raise ValueError("give at least 2 fires: the first one is not a steady cycle")
    cfg, s = res.config, res.config.structures
    T_run, xs, w, land, t, h, clo, bc = section(res, x, burn)
    ours = cfg.liner.startswith("IN718")
    thermal, laws = cy.liner_thermal_props(cfg.liner), {}
    for n in LAWS if ours else LAWS[:2]:
        m = cy.Material("chab", chaboche=in718(rate), T_ref=s.T_start) if n == "chab" else cy.Material(n, material=None if ours else cfg.liner, T_ref=s.T_start)
        o = run_section(w, land, t, h, clo, bc, m, thermal, fires)
        laws[n] = dict({k: o[k] for k in ("ok", "T_peak", "T_min", "per_fire")}, covered=m.covers(o["T_min"], o["T_peak"]) if n == "chab" else None)
    o = laws.get("chab")
    why = f"no published Chaboche constants are held for {cfg.liner}" if o is None else "the run with nonlinear hardening did not converge" if not o["ok"] else \
        "" if o["covered"] else f"the published constants are for {T_IN718:.0f} K and the wall goes from {o['T_min']:.0f} to {o['T_peak']:.0f} K, so the nonlinear law is an illustration here"
    if burn is None and s.burn_time is None:
        why = ". ".join([f"the length of a fire is not given (structures.burn_time). Shown for {SHOWN_BURN:g} s"] + ([why] if why else []))
    return dict(status="NOT CHECKED" if why else "DONE", why=why, x=xs, T_wg=T_run, wall=float(t), fires=fires, laws=laws)


def add_cli(sub):
    p = sub.add_parser("ratchet", help="thinning of the hot wall over several fires with three hardening laws (docs/models/structures-ratcheting.md)")
    p.add_argument("config", help="design file with cooling and structures.closeout_thickness")
    p.add_argument("--fires", type=int, default=3, help="number of fires")
    p.add_argument("--burn", type=float, default=None, help="length of each fire, s (default structures.burn_time)")
    p.add_argument("--x", type=float, default=None, help="station, mm from the throat (default the hottest)")


def run_cli(a, cfg):
    from bsep_sim.engine.analysis import analyze
    o = assess(analyze(cfg.model_copy(update=dict(transient=None, losses=None))), a.fires, a.burn, x=None if a.x is None else a.x * 1e-3)
    print(f"ratcheting at x = {1e3 * o['x']:.1f} mm, wall {1e3 * o['wall']:.2f} mm, steady hot wall {o['T_wg']:.0f} K")
    names = dict(kin="linear kinematic", epp="perfectly plastic", chab="nonlinear kinematic")
    print(f"  {'hardening':<20} {'thinner after the last fire, um':>32} {'in the last fire, um':>22} {'plastic strain range, %':>25}")
    for n, r in o["laws"].items():
        p = r["per_fire"]
        print(f"  {names[n]:<20} {p[-1]['thinning_um']:>32.2f} {p[-1]['thinning_um'] - p[-2]['thinning_um']:>22.3f} {100 * p[-1]['range']:>25.3f}" + ("" if r["ok"] else "   did not converge"))
    print(f"nonlinear law: {o['status']}" + (f", {o['why']}" if o["why"] else ""))
    print("UNVALIDATED: no measured thinning of an IN718 chamber is held")
    return 0
