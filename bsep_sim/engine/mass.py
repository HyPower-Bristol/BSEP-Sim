# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Engine dry mass, metal and coolant volumes, trapped coolant, jacket fill and purge time, from the geometry
(docs/models/mass-volumes.md). SI units; the report dict also carries mm / cm3 / g keys named with their unit.

Geometry convention (the one heat/regen.py and heat/transient.py already use): at axial station x the hot-wall radius is r(x);
the liner is the radial layer r..r+t, the channel layer is r+t..r+t+h (channels and ribs), the closeout is the layer
r+t+h..r+t+h+t_c. A radial layer a..b of a surface of revolution has volume pi (b^2 - a^2) per unit x (exact for the
piecewise-linear contour table; for a thin layer 2 pi r t dx). In the channel layer the n_wall x branches(x) channels remove
n_phys area(x) path_factor(x) per unit x (area = normal width x height less the corner-fillet cut, path factor 1/cos helix:
the config width is circumferential, so w_n h / cos(helix) = w h); the rest is rib metal. Everything is integrated over the
circuit's x range only: outside it no wall thickness is defined and nothing is counted (flagged).

Not in the geometry, so not counted unless supplied through `extras`: inlet and outlet rings, ports, fittings, bolts, flange
bodies (config Flange has no thickness), the injector body behind the plate, seals, instrumentation. The result is the mass of
the regeneratively cooled shell (liner + ribs + closeout) plus whatever plate or extras are named: a lower bound on a built
engine, not a weighed mass.

Densities come from the material registry per part (materials.liner.thermal_mass: IN718 conditions 8170 kg/m3, others from
the held tables; a proxy density is flagged). Coolant density from the circuit's own property model at the stated state.
"""
from __future__ import annotations

import math

import numpy as np

from bsep_sim.materials import liner as liner_mod

N_X = 1001


def _rho(material):
    rho = liner_mod.thermal_mass(material)[1]
    return float(rho)


def _borrowed_flag(material, part, flags):
    if material.startswith("IN718") or material == "CuCrZr":
        if material == "CuCrZr":
            flags.append(f"{part}: bare CuCrZr density is the OFHC copper proxy: UNVALIDATED")
        return
    from bsep_sim.materials import registry
    why = registry.get(material).borrowed().get("rho")
    if why:
        flags.append(f"{part}: {material} density is a flagged proxy ({why}): UNVALIDATED")


def layers(ch, con, xs, t_closeout=None):
    """Per-unit-x areas [m2] of each layer of the wall at stations xs: liner, channel layer, rib metal, channel void
    (all physical channels), closeout, plus the per-leg channel count n_leg(x)."""
    n = len(xs)
    a = {k: np.zeros(n) for k in ("liner", "layer", "void", "rib", "closeout", "n_phys", "n_leg", "area", "pf")}
    for i, x in enumerate(xs):
        r = float(con.radius(x))
        w, h, t, pitch, land, area, dh = ch.section(float(x), r)
        nb = ch.branches(float(x))
        pf = ch.path_factor(float(x))
        r1 = r + t
        a["liner"][i] = math.pi * (r1 ** 2 - r ** 2)
        a["layer"][i] = math.pi * ((r1 + h) ** 2 - r1 ** 2)
        a["n_phys"][i] = ch.n_wall * nb
        a["n_leg"][i] = ch.n * nb
        a["area"][i], a["pf"][i] = area, pf
        a["void"][i] = ch.n_wall * nb * area * pf
        a["rib"][i] = a["layer"][i] - a["void"][i]
        if t_closeout:
            a["closeout"][i] = math.pi * ((r1 + h + t_closeout) ** 2 - (r1 + h) ** 2)
    return a


def _trapz(y, x):
    return float(np.trapezoid(y, x))


def hot_trapped(res, c, cool):
    """Coolant mass held in the jacket at the design flow state: sum over legs of the integral of rho(T_b, p) n_leg area pf dx
    at the march's own bulk temperature and pressure at each station."""
    ch, con = c["channels"], res.contour
    m, V = 0.0, 0.0
    for leg in c["legs"]:
        a = leg.arrays()
        o = np.argsort(a["x"])
        xs, Tb, p = a["x"][o], a["T_b"][o], a["p"][o]
        lay = layers(ch, con, xs)
        rho = np.array([float(cool.state_Tp(float(T), float(pp)).rho) for T, pp in zip(Tb, p)])
        vleg = lay["n_leg"] * lay["area"] * lay["pf"]
        m += _trapz(rho * vleg, xs)
        V += _trapz(vleg, xs)
    return m, V


def n2_density(T, p):
    from bsep_sim.engine.hardware import density
    return density("N2", T, p)


def mass_report(res, *, materials=None, closeout=None, purge=None, extras=None, plate_material=None, n_x=N_X):
    """Mass and volumes of an analysed engine (analysis.analyze with a cooling block).

    materials       {"liner": name, "rib": name, "closeout": name, "injector_plate": name}: registry condition per part; default
                    the config's liner for all (the printed shell is one alloy; the plate defaults to it too, flagged)
    closeout        closeout thickness, m (default structures.closeout_thickness, else transient.closeout_thickness, else
                    none: closeout mass not counted, flagged)
    purge           {"mdot": kg/s, "p": Pa abs, "T": K, "n_volumes": 1}: N2 supply and the jacket state during the purge
    extras          [{"name", "volume_m3" or "mass_kg", "material"}]: further parts, e.g. a measured injector body or the rings
    """
    cfg = res.config
    if not getattr(res, "circuits", None):
        raise ValueError("mass: needs an analysed cooling circuit (cooling block, run_regen)")
    mat = dict(liner=cfg.liner, rib=cfg.liner, closeout=cfg.liner, injector_plate=cfg.liner)
    mat.update(materials or {})
    flags: list[str] = []
    for part in ("liner", "rib", "closeout"):
        _borrowed_flag(mat[part], part, flags)
    for v in mat.values():
        _rho(v)                      # NoData now, not half-way through
    t_co = closeout
    if t_co is None and cfg.structures is not None:
        t_co = cfg.structures.closeout_thickness
    if t_co is None and cfg.transient is not None:
        t_co = cfg.transient.closeout_thickness
    if not t_co:
        flags.append("closeout: no thickness set (structures.closeout_thickness or transient.closeout_thickness): closeout "
                     "mass and volume not counted")
    con = res.contour
    parts, circuits = [], []
    spans = []
    tot = dict(liner=0.0, rib=0.0, closeout=0.0, jacket=0.0, hot=0.0, cold=0.0)
    for ic, c in enumerate(res.circuits):
        k, ch = c["cfg"], c["channels"]
        x0, x1 = c["x_range"]
        spans.append((x0, x1))
        xs = np.linspace(x0, x1, n_x)
        lay = layers(ch, con, xs, t_co)
        V = {p: _trapz(lay[p], xs) for p in ("liner", "rib", "closeout", "void", "layer")}
        cool = c["cool"]
        T_in, p_in = k.T_in, c["p_in"]
        rho_in = float(cool.state_Tp(T_in, p_in).rho)
        m_hot, V_leg = hot_trapped(res, c, cool)
        m_cold = rho_in * V["void"]
        q_design = c["mdot"] / rho_in
        row = dict(circuit=ic, coolant=k.coolant, x_from_mm=x0 * 1e3, x_to_mm=x1 * 1e3, n_channels=int(ch.n_wall),
                   metal_liner_cm3=V["liner"] * 1e6, metal_rib_cm3=V["rib"] * 1e6, metal_closeout_cm3=V["closeout"] * 1e6,
                   jacket_volume_mL=V["void"] * 1e6, trapped_cold_g=m_cold * 1e3, trapped_design_g=m_hot * 1e3,
                   density_inlet=rho_in, T_in=T_in, p_in=p_in, mdot=c["mdot"], flow_L_s=q_design * 1e3,
                   fill_time_s=V["void"] / q_design, transit_time_s=m_hot / c["mdot"],
                   path_length_mm=_trapz(lay["pf"], xs) * 1e3)
        circuits.append(row)
        tot["liner"] += V["liner"]
        tot["rib"] += V["rib"]
        tot["closeout"] += V["closeout"]
        tot["jacket"] += V["void"]
        tot["hot"] += m_hot
        tot["cold"] += m_cold
        if V_leg and abs(V_leg / V["void"] - 1.0) > 0.01:
            flags.append(f"circuit {ic}: leg stations integrate to {V_leg * 1e6:.3f} mL against {V['void'] * 1e6:.3f} mL on the "
                         "fine grid (station spacing)")
    spans_sorted = sorted(spans)
    for (a0, a1), (b0, b1) in zip(spans_sorted, spans_sorted[1:]):
        if b0 < a1 - 1e-9:
            flags.append("circuits overlap in x: their wall metal is counted twice")
    lo, hi = min(s[0] for s in spans), max(s[1] for s in spans)
    unc = (lo - con.x_injector) + (con.x_exit - hi)
    if unc > 1e-6:
        flags.append(f"{unc * 1e3:.1f} mm of the contour length lies outside the cooled span: no wall there is counted")

    def add(name, volume, material, source):
        parts.append(dict(part=name, volume_cm3=volume * 1e6, material=material, density=_rho(material),
                          mass_kg=volume * _rho(material), source=source))

    add("liner", tot["liner"], mat["liner"], "radial layer r..r+t over the cooled span")
    add("ribs", tot["rib"], mat["rib"], "channel layer less the channels")
    if t_co:
        add("closeout", tot["closeout"], mat["closeout"], "radial layer over the channel layer, thickness t_c")
    st = cfg.structures
    if st is not None and st.injector_plate is not None:
        pl = st.injector_plate
        pm = plate_material or (None if "injector_plate" in (materials or {}) else pl.material) or mat["injector_plate"]
        if "injector_plate" not in (materials or {}) and plate_material is None and pl.material is None:
            flags.append(f"injector plate: material not set, {pm} (the liner) assumed: pass materials={{'injector_plate': ...}}")
        _borrowed_flag(pm, "injector plate", flags)
        add("injector plate", math.pi * pl.radius ** 2 * pl.thickness, pm, "disc pi R^2 t (structures.injector_plate)")
    if st is not None and st.flange is not None:
        flags.append("flange: config Flange has no thickness or outer diameter, so its body mass is not counted (bolts and seal "
                     "are loads, not geometry): pass it in extras")
    for e in extras or []:
        m_ = e.get("material", mat["liner"])
        if "volume_m3" in e:
            v = float(e["volume_m3"])
            parts.append(dict(part=e["name"], volume_cm3=v * 1e6, material=m_, density=_rho(m_), mass_kg=v * _rho(m_),
                              source="user extra (volume)"))
        elif "mass_kg" in e:
            parts.append(dict(part=e["name"], volume_cm3=float("nan"), material=m_, density=float("nan"),
                              mass_kg=float(e["mass_kg"]), source="user extra (mass)"))
        else:
            raise ValueError(f"extras: {e.get('name')!r} needs volume_m3 or mass_kg")
    dry = sum(p["mass_kg"] for p in parts)
    metal_cm3 = sum(p["volume_cm3"] for p in parts if p["volume_cm3"] == p["volume_cm3"])
    s = dict(mass_dry_kg=dry, mass_shell_kg=sum(p["mass_kg"] for p in parts if p["part"] in ("liner", "ribs", "closeout")),
             metal_volume_cm3=metal_cm3, mass_liner_kg=parts[0]["mass_kg"], mass_ribs_kg=parts[1]["mass_kg"],
             jacket_volume_mL=tot["jacket"] * 1e6, trapped_coolant_design_g=tot["hot"] * 1e3,
             trapped_coolant_cold_g=tot["cold"] * 1e3, jacket_fill_time_s=circuits[0]["fill_time_s"],
             jacket_transit_time_s=circuits[0]["transit_time_s"])
    if t_co:
        s["mass_closeout_kg"] = parts[2]["mass_kg"]
    out = dict(summary=s, parts=parts, circuits=circuits, flags=flags)
    if purge:
        out["purge"] = purge_estimate(tot["jacket"], **purge)
        s["purge_time_s"] = out["purge"]["t_displace_s"]
        s["purge_n2_fill_g"] = out["purge"]["n2_fill_g"]
        flags += out["purge"]["flags"]
    flags.append("mass: geometry of the cooled shell only (rings, ports, fittings, injector body, bolts, seals not included "
                 "unless in extras): a lower bound on a built engine")
    return out


def purge_estimate(volume_m3, mdot, p, T=293.15, n_volumes=1.0):
    """N2 purge of a liquid-full jacket of volume V. The gas pushes the liquid out as an ideal piston, so one jacket volume
    is displaced in t = V rho_N2(p, T) / mdot, with rho_N2 the CoolProp real-gas density at the stated jacket state during
    the purge; `n_volumes` > 1 is the time to pass that many jacket volumes of gas (a sweep for film and droplets). It
    is a lower bound on the time to dry the jacket: liquid left as films and in dead volume, and gas bypass through the
    first channels to clear, are not modelled. N2 mass to fill the jacket with gas at that state is rho V."""
    if not (mdot > 0 and p > 0 and T > 0 and volume_m3 > 0 and n_volumes > 0):
        raise ValueError("purge: mdot, p, T, n_volumes and the volume must all be > 0")
    rho = float(n2_density(T, p))
    q = mdot / rho
    return dict(mdot=mdot, p=p, T=T, n_volumes=n_volumes, rho_n2=rho, flow_m3_s=q, t_displace_s=volume_m3 / q,
                t_sweep_s=n_volumes * volume_m3 / q, n2_fill_g=rho * volume_m3 * 1e3,
                flags=["purge: ideal-piston displacement of one jacket volume at the stated N2 state: a lower bound. Stand "
                       "supply flow, line losses and the jacket pressure drop during the purge are not modelled"])


# --- hand calc ---------------------------------------------------------------------------------------------------

def hand_checks(res):
    """Independent hand calcs (validation.handcalc.HandCheck rows): the liner shell as a sum of conical frusta on the contour
    table's own nodes (not the uniform grid of mass_report), and the jacket volume as n w h L with the config's circumferential
    width. Bands are fixed in the source before the comparison."""
    from bsep_sim.validation import handcalc as H
    rep = mass_report(res)
    c = res.circuits[0]
    k, con = c["cfg"], res.contour
    x0, x1 = c["x_range"]
    m = (con.x >= x0 - 1e-12) & (con.x <= x1 + 1e-12)
    xn = np.unique(np.concatenate([[x0], con.x[m], [x1]]))
    rn = np.array([float(con.radius(x)) for x in xn])
    tn = np.array([H._stat(k.wall, con, float(x)) for x in xn])
    hn = np.array([H._stat(k.height, con, float(x)) for x in xn])
    wn = np.array([H._stat(k.width, con, float(x)) for x in xn])
    L = np.diff(xn)
    r1, r2, t1, t2 = rn[:-1], rn[1:], tn[:-1], tn[1:]
    # exact for r and t linear in x on each section: int (2 r t + t^2) dx
    V_liner = math.pi * float(np.sum(L * ((r1 * t1 + r2 * t2) / 3.0 + (r1 * t2 + r2 * t1) / 6.0) * 2.0
                                     + L * (t1 ** 2 + t1 * t2 + t2 ** 2) / 3.0))
    sec = H.section
    nb = np.array([c["channels"].branches(float(x)) for x in xn])
    # channel volume by hand: n_phys w h dx with the circumferential width (helix cancels), trapezoid on the table nodes, less fillets
    f = k.corner_fillet
    a_fil = (4.0 - math.pi) * f * f
    pf = np.array([sec(k, con, float(x))["pf"] for x in xn])
    vol_x = k.n_channels * nb * (wn * hn - a_fil * pf)
    V_jack = float(np.sum(0.5 * (vol_x[:-1] + vol_x[1:]) * L))
    S = "Mass and volumes"
    s = rep["summary"]
    out = [
        H._mk(S, "Liner metal volume, sectioned shell",
               "V = sum over contour nodes of pi L [ 2 (r1 t1/3 + r2 t2/3 + r1 t2/6 + r2 t1/6) + (t1^2 + t1 t2 + t2^2)/3 ] "
               "(frusta of radial thickness t(x))",
               {"cooled span": H._v((x1 - x0) * 1e3, "mm"), "sections": str(len(L))}, V_liner * 1e6,
               rep["parts"][0]["volume_cm3"], "cm3",
               "Within 0.3 %: the same table, summed section by section in closed form against a 1001-point trapezoid.",
               (0.997, 1.003)),
        H._mk(S, "Jacket (coolant) volume",
               "V = sum n_phys (w h - (4 - pi) r_f^2 / cos(helix)) dx on the contour nodes. Config width is circumferential",
               {"channels": str(k.n_channels), "fillet": H._v(f * 1e3, "mm")}, V_jack * 1e6, s["jacket_volume_mL"], "mL",
               "Within 0.5 %: same channel dimensions, trapezoid on the contour nodes instead of 1001 uniform points.",
               (0.995, 1.005)),
    ]
    # trapped mass at the inlet state: handbook density (2-propanol 785.5 kg/m3 at 293.15 K, 0.1 MPa; CRC Handbook) carried to the
    # jacket pressure with the isothermal compressibility of liquid 2-propanol, about 1.0e-9 1/Pa (order of magnitude from
    # handbook values at 293 K; not a held table): rho = rho0 / (1 - kappa dp)
    if k.coolant == "IPA":
        rho_h = 785.5 / (1.0 - 1.0e-9 * (c["p_in"] - 101325.0))
        out.append(H._mk(
            S, "Trapped IPA mass at the inlet state (cold, jacket full)", "m = rho(293 K, p_in) V,  rho = rho0 / (1 - kappa dp)",
            {"rho0": "785.5 kg/m3", "kappa": "1.0e-9 1/Pa", "dp": H._v((c["p_in"] - 101325.0) * 1e-5, "bar"),
             "V": H._v(V_jack * 1e6, "mL")}, rho_h * V_jack * 1e3, s["trapped_coolant_cold_g"], "g",
            "Within 1.5 %: handbook density at 1 atm plus an order-of-magnitude compressibility (it is 0.8 % at 82 bar) against "
            "the Scalabrin-Stringari EOS. The volume term repeats the jacket check.", (0.985, 1.015)))
    return out


def purge_hand_check(volume_m3, mdot, p, T, sim):
    """Ideal-gas N2: t = V p M / (R T mdot); the sim uses the CoolProp real-gas density."""
    from bsep_sim.validation import handcalc as H
    t = volume_m3 * p * 0.0280134 / (8.314462618 * T * mdot)
    return H._mk("Mass and volumes", "Purge time, one jacket volume displaced", "t = V rho / mdot,  rho = p M / (R T)",
                 {"V": H._v(volume_m3 * 1e6, "mL"), "mdot": H._v(mdot * 1e3, "g/s"), "p": H._v(p * 1e-5, "bar"),
                  "T": H._v(T, "K")}, t, sim["t_displace_s"], "s",
                 "Within 0.5 %: ideal gas against the real-gas density of N2 (Z = 0.998 at 5 bar, 293 K).", (0.995, 1.005))
