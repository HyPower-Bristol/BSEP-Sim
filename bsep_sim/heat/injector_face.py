# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Heat flux on the injector face and steady temperature of the face plate (docs/models/heat-injector-face.md). SI units.

Gas side. The face sees recirculating gas and spray, and no correlation for LOx/alcohol elements is held. The one measured face-flux
law held is that of the Aerojet OMS platelet injector (N2O4/MMH, 105-121 psia, core O/F 1.65-2.23, NASA CR, NTRS 19770020235,
Figure 106): q_max/Pc = 0.0263 - 0.0075 O/F in Btu/(in2 s) per psia, +-30 %. It is carried to this engine as a fraction of the Bartz flux
that the same chamber's barrel would take at the same wall temperature:
    fraction = q_face,max (Figure 106) / q_Bartz,barrel (Bartz 1957, 6000 lbf thruster, contraction 2.05, wall 616 K).
The fraction runs from 0.60 at O/F 1.65 to 0.42 at 2.23. With the +-30 % the range is 0.30 to 0.78. All three values are reported.

Plate. One propellant passage and its share of the face form a round cell: an annulus of plate from the passage radius to the cell radius
R_c = sqrt(A_face/(pi n)), heated on the gas face, cooled on the back by the propellant in the manifold and in the bore by the propellant
that passes through. 2-D (r, z) finite volumes, steady, k(T) at the local temperature. The outer edge of the cell is insulated.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve

BTU_IN2_S = 1055.05585 / 0.0254 ** 2
PSIA = 6894.757293168
OMS_A, OMS_B, OMS_SCATTER = 0.0263, 0.0075, 0.30          # Figure 106
OMS_PROPELLANTS = "N2O4/MMH"
OMS_OF, OMS_PC = (1.65, 2.23), (105.0 * PSIA, 121.0 * PSIA)
FRACTION = dict(low=0.30, mid=0.51, high=0.78)            # tests/test_heat_injector_face.py derives them from Figure 106


def oms_face_flux(pc, of):
    """Largest face heat flux of the OMS platelet injector, W/m2, at chamber pressure pc [Pa] and core O/F (N2O4/MMH)."""
    return (OMS_A - OMS_B * of) * pc / PSIA * BTU_IN2_S


def h_dittus_boelter(mdot, area, dh, s):
    """Dittus-Boelter (heating) for a passage of the given flow area and hydraulic diameter. Returns (h, Re, u)."""
    G = mdot / area
    re, pr = G * dh / s.mu, s.cp * s.mu / s.k
    return float(0.023 * re ** 0.8 * pr ** 0.4 * s.k / dh), float(re), float(G / s.rho)


@dataclass
class Cell:
    r: np.ndarray
    z: np.ndarray            # 0 at the gas face
    T: np.ndarray            # (n_z, n_r) cell-centred
    T_face: np.ndarray       # (n_r,) gas-face surface
    T_back: np.ndarray
    T_bore: np.ndarray       # (n_z,)
    Q: float                 # W per passage
    Q_back: float
    Q_bore: float


def solve_cell(r_hole, r_cell, t, q_gas, h_back, h_bore, T_cool, k_of_T, nr=28, nz=16, tol=1e-4):
    """Steady plate cell. q_gas(T_surface) -> W/m2 on the gas face. Picard on k and on the secant of the gas flux."""
    if not 0 <= r_hole < r_cell or not t > 0:
        raise ValueError("face plate: need 0 <= passage radius < cell radius and a thickness above 0")
    if not (h_back > 0 or h_bore > 0):
        raise ValueError("face plate: no cooling on the back or in the passage")
    re, ze = np.linspace(r_hole, r_cell, nr + 1), np.linspace(0.0, t, nz + 1)
    r, z = 0.5 * (re[1:] + re[:-1]), 0.5 * (ze[1:] + ze[:-1])
    dr, dz = re[1] - re[0], ze[1] - ze[0]
    A = math.pi * (re[1:] ** 2 - re[:-1] ** 2)
    T = np.full((nz, nr), T_cool + 50.0)
    Ts = T[0].copy()
    idx = lambda i, j: i * nr + j          # noqa: E731
    for it in range(200):
        k = np.vectorize(k_of_T)(T)
        M, b = lil_matrix((nz * nr, nz * nr)), np.zeros(nz * nr)
        q0 = np.array([q_gas(v) for v in Ts])
        q1 = np.array([q_gas(v + 1.0) for v in Ts])
        slope = np.minimum(q1 - q0, 0.0)                              # linearised flux on the surface temperature
        gs = A / (0.5 * dz / k[0])                                   # surface to first cell centre
        # surface node eliminated: (q0 + slope (Ts - Ts0)) A = gs (Ts - T0)
        den = gs - slope * A
        src, cof = gs * (q0 - slope * Ts) * A / den, gs * (-slope * A) / den
        gb = A / (0.5 * dz / k[-1] + 1.0 / h_back) if h_back > 0 else np.zeros(nr)
        gh = 2 * math.pi * r_hole * dz / (0.5 * dr / k[:, 0] + 1.0 / h_bore) if h_bore > 0 and r_hole > 0 else np.zeros(nz)
        for i in range(nz):
            for j in range(nr):
                p = idx(i, j)
                for ii, jj, g in ((i, j + 1, None), (i + 1, j, None)):
                    if ii < nz and jj < nr:
                        km = 2 * k[i, j] * k[ii, jj] / (k[i, j] + k[ii, jj])
                        g = km * (2 * math.pi * re[j + 1] * dz / dr if jj > j else A[j] / dz)
                        n = idx(ii, jj)
                        M[p, p] += g
                        M[n, n] += g
                        M[p, n] -= g
                        M[n, p] -= g
        for j in range(nr):
            M[idx(0, j), idx(0, j)] += cof[j]
            b[idx(0, j)] += src[j]
            M[idx(nz - 1, j), idx(nz - 1, j)] += gb[j]
            b[idx(nz - 1, j)] += gb[j] * T_cool
        for i in range(nz):
            M[idx(i, 0), idx(i, 0)] += gh[i]
            b[idx(i, 0)] += gh[i] * T_cool
        new = spsolve(M.tocsr(), b).reshape(nz, nr)
        Ts_new = (gs * new[0] + (q0 - slope * Ts) * A) / den
        err = max(float(np.max(np.abs(new - T))), float(np.max(np.abs(Ts_new - Ts))))
        T, Ts = new, Ts_new
        if err < tol:
            break
    else:
        raise RuntimeError("face plate: the temperature iteration did not converge")
    qb = gb * (T[-1] - T_cool)
    qh = gh * (T[:, 0] - T_cool)
    T_back = T[-1] - qb / A * 0.5 * dz / k[-1]
    T_bore = T_cool + qh / (2 * math.pi * max(r_hole, 1e-12) * dz * h_bore) if h_bore > 0 and r_hole > 0 else T[:, 0]
    return Cell(r, z, T, Ts, T_back, T_bore, float(np.sum(qb) + np.sum(qh)), float(np.sum(qb)), float(np.sum(qh)))


def barrel_gas(res):
    """Plain Bartz 1957 on the barrel of this engine: q(T_wall) at the injector end, W/m2."""
    from bsep_sim.heat import bartz, regen
    from bsep_sim.thermochem import cea
    o, c, con = res.config.operating, res.config.chamber, res.contour
    of = o.of / (1 - res.config.film.fraction) if res.config.film is not None else o.of
    tr = cea.chamber_transport(o.pc, of, c.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    pf = res.perf if res.config.film is None else cea.performance(o.pc, of, c.eps, o.ipa_dfh_source, frozen=o.frozen, fuel_T=o.fuel_T, **o.prop)
    g = regen.BartzGas(con, pf.tc * o.eta_cstar ** 2, pf.gamma_chamber, tr.cp, tr.mu, tr.pr, res.mdot, r_curv=c.r1_over_rt * con.r_t, C=bartz.C_BARTZ_1957)
    return lambda T: float(g.q(con.x_injector, T)[0]), g.t0


def _fuel(res, p):
    from bsep_sim.engine.analysis import COOLPROP
    from bsep_sim.heat import regen
    o = res.config.operating
    if o.fuel_water:
        raise ValueError("injector face: no transport properties for a fuel and water blend")
    cool = regen.IPACoolant() if o.fuel == "IPA" else regen.CoolPropCoolant(COOLPROP[o.fuel])
    T = o.fuel_T
    for c in getattr(res, "circuits", None) or []:
        if c["cfg"].coolant == o.fuel:
            T = float(c["T_out"])
            break
    return cool, T, cool.state_Tp(T, p)


def passages(res):
    """(n, bore radius, flow area, hydraulic diameter) of the fuel passages through the plate, from the injector block."""
    from bsep_sim.injector import design
    cfg = res.config
    d = design.size(res)
    if cfg.injector is not None:
        row = next((r for r in d["resized"] if r["circuit"].startswith("fuel")), None) or d["elements"][1]
        rn, core = row["R_n_mm"] * 1e-3, row["air_core_r_mm"] * 1e-3
        return cfg.injector.n_elements, rn, math.pi * (rn ** 2 - core ** 2), 4.0 * (rn - core)
    f = d["elements"][1]
    dh = f["d_hole_mm"] * 1e-3
    return f["n_holes"], 0.5 * dh, 0.25 * math.pi * dh ** 2, dh


def beyond_the_flux_data(cfg):
    """What lies outside the face-flux data (N2O4/MMH, core O/F 1.65 to 2.23, 7.2 to 8.3 bar) for an engine that takes its flux from them."""
    o, (a, b), (lo, hi), names = cfg.operating, OMS_OF, OMS_PC, dict(LOX="LOx", RP1="RP-1", ETHANOL="ethanol", METHANE="methane")
    ox, fuel = (f"the user's {n}" if v == "USER" else names.get(v, v) for v, n in ((o.oxidizer, "oxidiser"), (o.fuel, "fuel")))
    out = [f"the face-flux data are for {OMS_PROPELLANTS} and this engine burns {ox} and {fuel}"]          # no propellant of the config is N2O4 or MMH
    if not a <= o.of <= b:
        out.append(f"the face-flux data are for O/F {a:g} to {b:g} and this engine runs at {o.of:g}")
    if not lo <= o.pc <= hi:
        out.append(f"the face-flux data are from {lo / 1e5:.1f} to {hi / 1e5:.1f} bar and this engine runs at {o.pc / 1e5:.0f} bar")
    return out


def verdict(T, limit, k_max, outside=(), T_melt=None, T_use=None):
    """Status of one case against the plate limit: pass, fail (above the limit or above melting), outside (below the limit, with data that do not reach this case) or no limit, with what is
    outside. T: hottest plate temperature, k_max: end of the conductivity data, T_use: the material's own hot-wall limit (above it nothing passes, whatever
    the user's limit is, as in heat.uncooled), outside: what else lies outside its data."""
    out = list(outside)
    if T > k_max:
        out.append(f"the plate reaches {T:.0f} K and its conductivity data end at {k_max:.0f} K")
    if T_use is not None and T > T_use:
        out.append(f"the plate reaches {T:.0f} K, above the limit of the material, {T_use:.0f} K")
    if T_melt is not None and T >= T_melt:
        return dict(status="fail", outside=out + [f"the plate reaches {T:.0f} K and melts from {T_melt:.0f} K on"])
    status = "no limit" if limit is None else "fail" if T > limit else "outside" if out else "pass"
    return dict(status=status, outside=out)


def run(res):
    """Evaluate the block `injector_face` of an analysed engine: summary keys face_*, res.injector_face, flags."""
    from bsep_sim.materials import liner as lm
    cfg = res.config
    fc = cfg.injector_face
    if cfg.injector is None and cfg.orifice_injector is None:
        raise ValueError("injector face: needs an injector or orifice_injector block (number and size of the passages)")
    if cfg.feed is None:
        raise ValueError("injector face: needs a feed block (fuel pressure behind the plate)")
    name = fc.material or cfg.liner
    mat = lm.get(name)
    p = cfg.operating.pc * (1.0 + cfg.feed.dp_inj_over_pc_fuel)
    cool, Tb, s = _fuel(res, p)
    n, rh, area, dh = passages(res)
    mf = res.mdot_fuel * (1 - cfg.film.fraction) if cfg.film is not None else res.mdot_fuel
    R = float(res.contour.radius(res.contour.x_injector))
    A_face = math.pi * R * R
    rc = math.sqrt(A_face / (math.pi * n))
    if rh >= rc:
        raise ValueError(f"injector face: {n} passages of radius {rh * 1e3:.2f} mm do not fit on a face of radius {R * 1e3:.1f} mm")
    if cfg.injector is not None:
        dh = 4.0 * area / (2.0 * math.pi * rh)                      # wetted perimeter of the bore film: the bore wall
    h_bore, re_bore, u_bore = h_dittus_boelter(mf / n, area, dh, s)
    if fc.h_back is not None:
        h_back, re_back = fc.h_back, float("nan")
    else:
        # the fuel crosses the gallery between the rim and the axis: half of it passes the radius R/sqrt(2)
        gap = fc.gallery_height
        h_back, re_back, _ = h_dittus_boelter(0.5 * mf, 2.0 * math.pi * R / math.sqrt(2.0) * gap, 2.0 * gap, s)
    qb, T0 = barrel_gas(res)
    ncall = mat.extrapolated_calls
    cells = {}
    for tag, frac in ({"given": None} if fc.heat_flux is not None else FRACTION).items():
        q = (lambda T: fc.heat_flux) if frac is None else (lambda T, frac=frac: frac * qb(T) if T < T0 else 0.0)
        cells[tag] = solve_cell(rh, rc, fc.thickness, q, h_back, h_bore, Tb, mat.conductivity)
    main = cells.get("given") or cells["high"]
    solid = math.pi * (rc ** 2 - rh ** 2)
    S = res.summary
    for tag, c in cells.items():
        S.update({f"face_{tag}_T_max": float(c.T_face.max()), f"face_{tag}_T_back_max": float(c.T_back.max()), f"face_{tag}_q_mean": c.Q / solid, f"face_{tag}_Q": c.Q * n})
    S.update(face_T_max=float(main.T_face.max()), face_T_coolant=Tb, face_fuel_rise=float(main.Q * n / (mf * s.cp)), face_h_back=h_back, face_h_bore=h_bore,
             face_bore_share=main.Q_bore / main.Q, face_barrel_q=qb(float(main.T_face.max())))
    try:
        cp, rho = lm.thermal_mass(name)
        S["face_time_constant"] = rho * cp(0.5 * (float(main.T.mean()) + Tb)) * fc.thickness * solid * (float(main.T.mean()) - Tb) / main.Q
    except (ValueError, KeyError):
        pass
    res.injector_face = dict(cells=cells, n=n, r_hole=rh, r_cell=rc, h_back=h_back, h_bore=h_bore, T_cool=Tb, state=s, material=name, q_barrel=qb, T0=T0, Re_bore=re_bore,
                             Re_back=re_back, u_bore=u_bore, solid=solid, mdot=mf)
    F = res.flags
    rng = (f"{S['face_low_T_max']:.0f} to {S['face_high_T_max']:.0f} K for 0.30 to 0.78 of the Bartz barrel flux (N2O4/MMH platelet injector data carried over)"
           if fc.heat_flux is None else f"{S['face_T_max']:.0f} K at the given {fc.heat_flux / 1e6:.3g} MW/m2")
    F.append(f"INJECTOR FACE: hottest steady plate temperature {rng}; {name}, {fc.thickness * 1e3:.3g} mm, {n} fuel passages. UNVALIDATED for this injector (docs/models/heat-injector-face.md)")
    beyond = beyond_the_flux_data(cfg) if fc.heat_flux is None else []
    if beyond:
        F.append("INJECTOR FACE: outside the range of the data: " + ", ".join(beyond))
    ts = getattr(cool, "t_sat", lambda _: None)(p)
    if ts is not None and Tb >= ts:
        ts = None                                                   # the fuel is a gas already: nothing is left to boil
    if ts is not None and max(float(main.T_back.max()), float(main.T_bore.max())) > ts:
        F.append(f"INJECTOR FACE: the wetted side of the plate reaches {max(float(main.T_back.max()), float(main.T_bore.max())):.0f} K, above the fuel's saturation temperature {ts:.0f} K: "
                 "boiling at the wall is not modelled")
    hi = mat.T_range[1]
    if float(main.T_face.max()) > hi:
        F.append(f"INJECTOR FACE: plate above the conductivity data of {name} ({hi:.0f} K)")
    beyond += [f"the {nm} Reynolds number {re:.0f} is below 10^4, the start of the Dittus-Boelter range" for nm, re in (("passage", re_bore), ("gallery", re_back)) if re < 1.0e4]
    from bsep_sim.materials import registry
    held = registry.get(name)
    verdicts, melt, use = {}, held.T_melt, held.T_wg_limit
    for tag, c in cells.items():
        wet = max(float(c.T_back.max()), float(c.T_bore.max()))
        boil = [f"the wetted side reaches {wet:.0f} K, above the saturation temperature {ts:.0f} K, and boiling is not modelled"] if ts is not None and wet > ts else []
        verdicts[tag] = verdict(float(c.T_face.max()), fc.T_limit, hi, beyond + boil, melt, use)
    res.injector_face["verdicts"] = verdicts
    own = min(v for v in (use, hi) if v is not None)
    if fc.T_limit is not None and fc.T_limit > own:
        res.injector_face["limit_note"] = f"the user limit {fc.T_limit:g} K is above the limit of {name}, {own:.0f} K, so {own:.0f} K applies"
        F.append("INJECTOR FACE: " + res.injector_face["limit_note"])
    unsure = [t for t, v in verdicts.items() if v["status"] == "outside"]
    if unsure:
        why = list(dict.fromkeys(w for t in unsure for w in verdicts[t]["outside"]))
        F.append(f"INJECTOR FACE: NOT CHECKED against the user limit {fc.T_limit:g} K for the {', '.join(unsure)} case: " + ", ".join(why))
    if melt is not None and float(main.T_face.max()) >= melt:
        F.append(f"INJECTOR FACE: {float(main.T_face.max()):.0f} K is above the start of melting of {name}, {melt:.0f} K")
    if fc.T_limit is not None and float(main.T_face.max()) > fc.T_limit:
        F.append(f"INJECTOR FACE: {float(main.T_face.max()):.0f} K is above the user limit {fc.T_limit:g} K")
    for nm, re in (("passage", re_bore), ("gallery", re_back)):
        if re < 1.0e4:
            F.append(f"INJECTOR FACE: {nm} Reynolds number {re:.0f} is below 10^4, outside the range of Dittus-Boelter (the coefficient is too high there)")
    mat.extrapolated_calls = ncall
    return res.injector_face
