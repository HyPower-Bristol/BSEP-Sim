# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sizing of the element types other than the bi-swirl coaxial one: impinging, showerhead, shear coaxial, single swirl,
simplex swirl and pintle (docs/models/injector-types.md).

Flow     mdot = Cd A sqrt(2 rho dP) for liquids, isentropic flow for gases, bsep_sim.injector.n2o for N2O. Holes, slots
         and annuli are sized at the feed block's pressure drops, swirl nozzles by bsep_sim.injector.swirl.
Mixing   Elverum and Morey 1959 (elverum1959criteria) Eqs 4, 6, 7 and 9 for unlike elements, SP-8089 (gill1976liquid)
         Eq 1 beside them, SP-8089 Eq 5 for a slotted pintle, Burick 1972 (burick1972space) for a gas annulus.
Spray    resultant of the stream momenta (SP-125 Eq 4-41), drop size of impinging jets from SP-8089 Eqs 2, 3, 4 and 7.
"""
from __future__ import annotations

import math

from scipy.optimize import brentq

from bsep_sim.injector import plain_orifice as po
from bsep_sim.injector import swirl as sw
from bsep_sim.injector import types as ty

LB, FT, IN = 0.45359237, 0.3048, 0.0254
KEYS = ("ox", "fuel")

# Elverum and Morey: (rho1 v1^2 / rho2 v2^2) (n A1 / A2)^p = target, 1 the n outer jets, 2 the centre jet
EM_EXPONENT = {1: 0.50, 2: 0.25, 4: 0.75}
EM_TARGET = {1: {60.0: 1.0}, 2: {60.0: 0.66, 90.0: 0.42}, 4: {60.0: 2.90, 90.0: 2.75}}
EM_DENSITY_RATIO = (0.54, 1.85)
EM_AREA_RATIO = {2: (0.3, 1.0), 4: (0.25, 0.75)}                 # A2 / (n A1) covered by the tests
SP8089_M = {1: 1.0, 2: 1.6, 3: 3.5, 4: 9.4, 5: 27.5}             # SP-8089 Table IV
FREE_LENGTH_MAX = 7.0                                            # SP-8089 3.1.1.1.4, free length over diameter
DP_OVER_PC = dict(like=(0.15, 0.25), unlike=(0.10, 0.15), coaxial=(0.05, 0.05))     # SP-8089 2.1.1.3
SHELLWAX = (2.69e-3, 17.0, 47.7)                                 # mu lbm/(ft s), sigma dyn/cm, rho lbm/ft3
BURICK_RANGE = (50.0, 20000.0)


# ---------- published relations ----------
def mixing_value(n, rho1, v1, a1, rho2, v2, a2):
    """Left side of the Elverum-Morey criterion for n outer jets (area a1 each) on one centre jet (area a2)."""
    return rho1 * v1 ** 2 / (rho2 * v2 ** 2) * (n * a1 / a2) ** EM_EXPONENT[n]


def mixing_target(n, angle_deg):
    """Value of mixing_value for the most uniform mixture ratio, and whether the tests covered this angle."""
    t = EM_TARGET[n]
    if n == 1:
        return 1.0, True                                         # independent of the impingement angle
    near = min(t, key=lambda a: abs(a - angle_deg))
    return t[near], abs(near - angle_deg) < 1e-9


def optimum_area_ratio(n, target, w1, w2, rho1, rho2):
    """A2 / (n A1) that meets the criterion at flows w1 (all outer jets) and w2: Elverum and Morey Eqs 4, 6 and 9."""
    return (target * (w2 / w1) ** 2 * rho1 / rho2) ** (1.0 / (2.0 - EM_EXPONENT[n]))


def sp8089_diameter_ratio(n, w_center, w_outer, rho_center, rho_outer):
    """Centre over outer hole diameter for the best mixing, SP-8089 Eq 1 (60 deg)."""
    return math.sqrt(SP8089_M[n] * (rho_outer / rho_center * (w_center / w_outer) ** 2) ** 0.7)


def axial_split(angle_deg, m_ox, m_fuel):
    """Angle of the oxidiser jet from the axis that makes the resultant of two jets axial. m is mdot V of each jet."""
    a = math.radians(angle_deg)
    return math.degrees(math.atan2(m_fuel * math.sin(a), m_ox + m_fuel * math.cos(a)))


def property_factor(rho, mu, sigma):
    """SP-8089 Eq 3: drop-size correction from the wax of the tests to another liquid (SI inputs)."""
    m, s, r = SHELLWAX
    return ((mu / (LB / FT) * sigma * 1e3 / (rho / (LB / FT ** 3))) / (m * s / r)) ** 0.25


def drop_like(v, d, rho, mu, sigma, angle_deg=60.0):
    """Mass median drop size [m] of a like doublet, SP-8089 Eqs 4 and 7, flat jet velocity profile."""
    return 1e-6 * 1.6e5 / (v / FT) * (d / IN) ** 0.57 * property_factor(rho, mu, sigma) * (1.44 - 0.00734 * angle_deg)


def drop_unlike_fuel(v_f, d_f, d_o, rho_f, rho_o, v_o, mu, sigma):
    """Mass median fuel drop size [m] of an unlike doublet at 60 deg, SP-8089 Eq 2, flat jet velocity profile."""
    p = rho_f * v_f ** 2 / (rho_o * v_o ** 2)
    return (1e-6 * 2.9e4 * (v_f / FT) ** -0.766 * (d_f / IN) ** 0.293 * p ** 0.165 * (d_o / d_f) ** 0.023
            * property_factor(rho_f, mu, sigma))


def burick_parameter(rho_g, v_g, of, v_l):
    """(rho_g V_g)^2 / (MR V_L) in lbm^2/(ft^5 s), the group that orders coaxial gas-liquid mixing (Burick 1972)."""
    return (rho_g * v_g / (LB / FT ** 2)) ** 2 / (of * v_l / FT)


# ---------- propellant streams ----------
class Stream:
    """One propellant at the injector: state at an upstream pressure, Cd = 1 mass flux to the chamber, exit density."""

    def __init__(self, res, key, T, n2o_model):
        o = res.config.operating
        self.name = o.oxidizer if key == "ox" else o.fuel
        self.T, self.pc, self.model = T, o.pc, n2o_model
        self.n2o = self.name == "N2O"

    def state(self, p):
        if self.n2o:
            from bsep_sim.injector import n2o
            a = n2o.all_models(self.T, p, self.pc)
            return dict(rho=a["rho1"], mu=None, p_vap=a["p_sat"], kind="N2O", kappa=None)
        st = po.properties(self.name, self.T, p)
        if self.name == "LOX" and st["kind"] == "liquid":
            from bsep_sim.props import oxygen
            s = oxygen.state_Tp(self.T, p, allow_extrapolation=True)
            st.update(rho=float(s.rho), mu=float(s.mu))
        return st

    def flux(self, dp):
        """Cd = 1 mass flux at pressure drop dp and the density the exit velocity is taken at."""
        p, st = self.pc + dp, self.state(self.pc + dp)
        if self.n2o:
            from bsep_sim.injector import n2o
            return float(n2o.flux(self.model, self.T, p, self.pc, boil=True)), st["rho"]
        if st["kind"] == "gas":
            if st["kappa"] is None:
                raise ValueError(f"no gas model is held for {self.name} at this state")
            flux, _, _, rho, _ = po.real_gas_flux(po.gas_name(self.name), self.T, p, self.pc)
            return flux, rho
        return math.sqrt(2.0 * st["rho"] * dp), st["rho"]

    def dp_for(self, mdot, cda):
        """Pressure drop that passes mdot through the effective area cda."""
        def f(dp):
            return cda * self.flux(dp)[0] - mdot
        if f(1e2) > 0:
            raise ValueError(f"injector: the given {self.name} passages are far too large, they pass the design flow below 0.001 bar")
        if f(5e7) < 0:
            raise ValueError(f"injector: the given {self.name} passages cannot pass the design flow below 500 bar")
        return brentq(f, 1e2, 5e7, xtol=1.0, rtol=1e-10)

    def sigma(self):
        """Surface tension [N/m], None where none is held or the liquid is above its critical temperature."""
        try:
            if self.name == "IPA":
                from bsep_sim.heat.film import IPAFilmCoolant
                v = float(IPAFilmCoolant().sigma(self.T))
            else:
                import CoolProp.CoolProp as CP

                from bsep_sim.props.fluids import COOLPROP
                name = {"LOX": "Oxygen", "N2O": "NitrousOxide"}.get(self.name) or COOLPROP[self.name]
                v = float(CP.PropsSI("I", "T", self.T, "Q", 0, name))
        except (ValueError, KeyError, TypeError):
            return None
        return v if math.isfinite(v) and v > 0 else None


def _temperatures(res):
    from bsep_sim.injector.orifice import T_LOX_CEA
    o = res.config.operating
    for c in getattr(res, "circuits", None) or []:
        if c["cfg"].coolant == o.fuel:
            return o.ox_T or T_LOX_CEA, float(c["T_out"]), "jacket outlet (fuel-cooled)"
    return o.ox_T or T_LOX_CEA, o.fuel_T, "operating.fuel_T"


# ---------- sizing ----------
def _ext(x, key, field):
    return None if x is None else getattr(getattr(x, key), field)


def _swirl_stage(inj, key, cone, st, mdot, dp):
    """One swirl nozzle at the design flow, re-sized to the friction model as in design.size."""
    from bsep_sim.injector import design, layout
    n, rbar = getattr(inj, "n_inlets_" + key), getattr(inj, "rbar_in_" + key)
    g0, r = sw.size(mdot, dp, st["rho"], cone / 2, n, rbar)
    web, scale = (inj.layout or layout.Layout()).min_web, None
    g = design._fit(g0, 1.0, web)
    if inj.resize_to_friction:
        g, scale = design.to_friction(g0, st["rho"], st["mu"], mdot, dp, web)
        r = sw.analyze(g, st["rho"], dp, st["mu"], model="inviscid")
    row = design._row(key, g, r, mdot, st["rho"], st["mu"], dp)
    row["scale"] = scale or 1.0
    row["resized"] = scale is not None
    design.lengthened(row, g0, scale)
    if inj.external is not None:
        from bsep_sim.injector import external
        row = external._row(row, getattr(inj.external, key), st["rho"], st["mu"])
    return row


def _size_circuit(inj, e, key, stream, mdot, dp, n_el, inner_d, flags):
    """Passage of one circuit in one element. Returns dict(shape, area, cd, dp, V, dims in metres)."""
    kind, x = inj.type, inj.external
    s, st = ty.shape(kind, key, e.center), stream.state(stream.pc + dp)
    m = mdot / n_el
    if s == "swirl":
        if st["kind"] != "liquid" or st["mu"] is None:
            raise ValueError(f"{kind}: the swirl model needs a liquid with a viscosity, {stream.name} is not one here")
        cone = inj.cone_ox_deg if key == "ox" else e.cone_fuel_deg
        row = _swirl_stage(inj, key, cone, st, m, dp)
        return dict(shape=s, row=row, cd=row["Cd_friction"], dp=row["dp_friction_bar"] * 1e5, dp_design=dp, m=m,
                    area=math.pi * (row["R_n_mm"] * 1e-3) ** 2, rho=st["rho"], mu=st["mu"], kind=st["kind"])
    cd_in, cd_meas = getattr(e, "cd_" + key), _ext(x, key, "cd")          # sized with the first, the second is of what was made
    ld = getattr(e, "l_over_d_" + key) if s == "round" else None
    n = 1
    if s == "round":
        n = {"showerhead": getattr(e, "n_holes_" + key), "like_doublet": 2, "like_triplet": 3}.get(kind, 1)
        if kind in ty.OUTER and key == e.outer:
            n = ty.OUTER[kind]
    elif s == "port":
        n = _ext(x, key, "hole_count") or e.n_ports or 1

    def sized(cd):
        return po.size_orifice(stream.pc + dp, stream.pc, mdot=mdot, n=n * n_el if s == "round" else 1, cd=cd,
                               l_over_d=ld if cd is None else None, n2o_model=stream.model,
                               **(dict(rho=st["rho"], mu=st["mu"], p_vap=st["p_vap"]) if st["kind"] == "liquid"
                                  else dict(fluid=stream.name, T=stream.T)))

    for _ in range(30):
        q = sized(cd_in)
        length, old = _ext(x, key, "hole_length") if s == "round" else None, ld
        if length is None or cd_in is not None or cd_meas is not None:
            break
        ld = length / (_ext(x, key, "hole_diameter") or q["d_hole"])       # the correlation at the given hole's own l/d
        if abs(ld / old - 1) < 1e-6:
            break
    flags += [f"{'LOx' if stream.name == 'LOX' else stream.name}: {f}" for f in (q if cd_meas is None else sized(cd_meas))["flags"] if not f.startswith("NOT CHECKED")]
    cd, area = cd_meas or q["Cd"], q["area_total"] / n_el
    c = dict(shape=s, n=n, cd=cd, m=m, mu=st["mu"], kind=st["kind"], K=q["K"], dp_design=dp, length=None)
    given = False
    if s == "round":
        d = _ext(x, key, "hole_diameter")
        given = d is not None
        c["d"] = d or math.sqrt(4 * area / (n * math.pi))
        c["length"] = _ext(x, key, "hole_length") or (ld * c["d"] if ld else None)
        area = n * math.pi * c["d"] ** 2 / 4
    elif s == "annulus":
        di, do = _ext(x, key, "annulus_inner_diameter"), _ext(x, key, "annulus_outer_diameter")
        given = do is not None
        di = di or inner_d
        c.update(di=di, do=do or math.sqrt(di * di + 4 * area / math.pi), length=e.annulus_length)
        area = math.pi * (c["do"] ** 2 - di ** 2) / 4
        if not area > 0:
            raise ValueError(f"injector: the {stream.name} annulus has no flow area")
    else:
        D, w, h, d = inner_d, _ext(x, key, "slot_width"), _ext(x, key, "slot_height"), _ext(x, key, "hole_diameter")
        given = h is not None or d is not None
        counted = e.n_ports is not None or _ext(x, key, "hole_count") is not None
        if d is not None or (e.port == "hole" and counted and w is None):
            c.update(port="hole", d=d or math.sqrt(4 * area / (n * math.pi)))
            area, c["blockage"] = n * math.pi * c["d"] ** 2 / 4, n * c["d"] / (math.pi * D)
        elif not counted and w is None:
            c.update(port="gap", h=h or area / (math.pi * D), blockage=1.0)
            area, c["n"] = c["h"] * math.pi * D, 1
        else:
            w = w or e.blockage * math.pi * D / n
            c.update(port="slot", w=w, h=h or area / (n * w), blockage=n * w / (math.pi * D))
            area = n * w * c["h"]
    if given or cd_meas is not None:
        dp = stream.dp_for(m, cd * area)
    c.update(area=area, dp=dp, rho=stream.state(stream.pc + dp)["rho"], V=m / (stream.flux(dp)[1] * area),
             cd_measured=cd_meas is not None)
    return c


def _hole(key, x, y, d, dx, dy, dz):
    """A round hole at the face: centre, diameter, direction of flow (unit vector, z into the chamber)."""
    return dict(circuit=key, x=x, y=y, d=d, dir=(dx, dy, dz))


def _impinging(inj, e, c, web):
    """Hole positions, impingement points and momentum resultant of an impinging element."""
    kind, half = inj.type, math.radians(e.included_angle_deg / 2)
    z_in = None if inj.external is None else inj.external.impingement_distance
    holes, points, out = [], [], {}
    if kind in ty.LIKE:
        cant = math.radians(e.cant_deg / 2)
        reach = {k: (z_in or e.free_length_over_d * c[k]["d"] * math.cos(half) * math.cos(cant)) for k in KEYS}
        r_edge = {k: c[k]["d"] / 2 / math.cos(half) for k in KEYS}
        gap = sum(r_edge.values()) + web
        if kind == "like_triplet":
            gap += sum(reach[k] * math.tan(half) for k in KEYS)
        s = e.spacing or gap
        for k, side in (("ox", -1.0), ("fuel", 1.0)):
            z = reach[k]
            points.append(dict(circuit=k, x=side * s / 2, y=0.0, z=z))
            for i in range(c[k]["n"]):
                a = math.pi / 2 + 2 * math.pi * i / c[k]["n"]
                ux, uy, uz = -math.sin(half) * math.cos(a), -math.sin(half) * math.sin(a), math.cos(half)
                b = -side * cant                                      # tilt of the whole group towards the other fan
                ux, uz = ux * math.cos(b) + uz * math.sin(b), -ux * math.sin(b) + uz * math.cos(b)
                holes.append(_hole(k, side * s / 2 - z * ux / uz, -z * uy / uz, c[k]["d"], ux, uy, uz))
        out.update(spacing=s, cant_deg=e.cant_deg, fans_meet=None if cant == 0 else s / 2 / math.tan(cant),
                   resultant_deg=0.0)
    elif kind == "unlike_doublet":
        m = {k: c[k]["m"] * c[k]["V"] for k in KEYS}
        a_o = e.angle_ox_deg if e.angle_ox_deg is not None else axial_split(e.included_angle_deg, m["ox"], m["fuel"])
        a = dict(ox=math.radians(a_o), fuel=math.radians(e.included_angle_deg - a_o))
        z = z_in or e.free_length_over_d * min(c["ox"]["d"], c["fuel"]["d"]) * math.cos(half)
        points.append(dict(circuit=None, x=0.0, y=0.0, z=z))
        for k, side in (("ox", -1.0), ("fuel", 1.0)):
            holes.append(_hole(k, side * z * math.tan(a[k]), 0.0, c[k]["d"], -side * math.sin(a[k]), 0.0, math.cos(a[k])))
        out["resultant_deg"] = math.degrees(math.atan2(m["ox"] * math.sin(a["ox"]) - m["fuel"] * math.sin(a["fuel"]),
                                                       m["ox"] * math.cos(a["ox"]) + m["fuel"] * math.cos(a["fuel"])))
    else:
        k1, k2 = e.outer, "fuel" if e.outer == "ox" else "ox"
        n = c[k1]["n"]
        z = z_in or e.free_length_over_d * min(c[k1]["d"], c[k2]["d"]) * math.cos(half)
        points.append(dict(circuit=None, x=0.0, y=0.0, z=z))
        holes.append(_hole(k2, 0.0, 0.0, c[k2]["d"], 0.0, 0.0, 1.0))
        for i in range(n):
            a = 2 * math.pi * i / n
            holes.append(_hole(k1, z * math.tan(half) * math.cos(a), z * math.tan(half) * math.sin(a), c[k1]["d"],
                               -math.sin(half) * math.cos(a), -math.sin(half) * math.sin(a), math.cos(half)))
        out["resultant_deg"] = 0.0
    out["free_length_over_d"] = max(math.dist((h["x"], h["y"], 0), (p["x"], p["y"], p["z"])) / h["d"] for h in holes
                                    for p in points if p["circuit"] in (None, h["circuit"]))
    return holes, points, out


def _unlike_mixing(inj, e, c, pc, flags):
    """Elverum-Morey criterion for a sized unlike element, and what would meet it."""
    n = {"unlike_doublet": 1}.get(inj.type) or ty.OUTER[inj.type]
    k1 = "ox" if n == 1 else e.outer
    k2 = "fuel" if k1 == "ox" else "ox"
    o, i = c[k1], c[k2]
    a1, a2 = o["area"] / n, i["area"]
    if "liquid" != o["kind"] or "liquid" != i["kind"]:
        flags.append("mixing criterion left out: Elverum and Morey tested liquids on liquids")
        return None
    value = mixing_value(n, o["rho"], o["V"], a1, i["rho"], i["V"], a2)
    target, covered = mixing_target(n, e.included_angle_deg)
    ratio = value / target
    of = c["ox"]["m"] / c["fuel"]["m"]
    factor = math.sqrt(1.0 / ratio)                              # value goes with (w1/w2)^2 on fixed holes
    best = optimum_area_ratio(n, target, o["m"], i["m"], o["rho"], i["rho"])
    a_f = c["ox"]["area"] / best if k1 == "fuel" else c["ox"]["area"] * best
    dp_f = c["fuel"]["dp"] * (c["fuel"]["area"] / a_f) ** 2
    d2_d1 = i["d"] / o["d"]
    if not covered:
        flags.append(f"mixing constant taken at the nearest tested included angle, not at {e.included_angle_deg:g} deg")
    dens = i["rho"] / o["rho"]
    if not EM_DENSITY_RATIO[0] <= dens <= EM_DENSITY_RATIO[1]:
        flags.append(f"density ratio {dens:.2f} is outside the 0.54 to 1.85 of the mixing tests")
    if n == 1:
        r = max(d2_d1, 1 / d2_d1)
        if r > 1.5:
            flags.append(f"hole diameter ratio {r:.2f} is above 1.5, the range SP-8089 gives for the doublet criterion")
        do_df = c["ox"]["d"] / c["fuel"]["d"]
        if abs(do_df - 1.22) > 0.3:
            flags.append(f"SP-8089: doublet mixing falls off away from an oxidiser over fuel hole diameter of 1.22, here {do_df:.2f}")
    else:
        lo, hi = EM_AREA_RATIO[n]
        if not lo <= a2 / (n * a1) <= hi:
            flags.append(f"centre over total outer area {a2 / (n * a1):.2f} is outside the tested {lo} to {hi}")
        if n == 2 and abs(d2_d1 - 0.79) > 0.25:
            flags.append(f"Elverum and Morey: do not use the triplet criterion far from a centre over outer hole diameter of 0.79, here "
                         f"{d2_d1:.2f}")
    if not 0.8 <= ratio <= 1.25:
        flags.append(f"mixing criterion {ratio:.2f} (1 is best): on these holes the most uniform spray is at O/F "
                     f"{of * (factor if k1 == 'ox' else 1 / factor):.2f}. A fuel dP/Pc of {dp_f / pc:.3f} meets it at the "
                     "design flow")
    return dict(value=value, target=target, ratio=ratio, best_of=of * (factor if k1 == "ox" else 1 / factor),
                best_dp_fuel_over_pc=dp_f / pc, diameter_ratio_center_outer=d2_d1,
                diameter_ratio_best=math.sqrt(best * n),
                diameter_ratio_best_sp8089=sp8089_diameter_ratio(n, i["m"], o["m"], i["rho"], o["rho"]))


def _tolerance(c, tol, of):
    """Flow change of each non-swirl circuit for tol [m] on every diameter, slot width and slot height."""
    out, err = [], {}
    for k in KEYS:
        p = c[k]
        if p["shape"] == "swirl":
            from bsep_sim.injector import coax_swirl
            g = coax_swirl.geometry_of(p["row"])
            e = sum(abs(s) * tol for s in coax_swirl.flow_sensitivity(
                g, p["rho"], p["row"].get("dp_model_bar", p["dp"] / 1e5) * 1e5, p["mu"]).values())
        elif p["shape"] == "annulus":
            e = math.pi * (p["do"] + p["di"]) * tol / 2 / p["area"]
        elif "d" in p:
            e = 2 * tol / p["d"]
        else:
            e = tol / p["h"] + (tol / p["w"] if "w" in p else 0.0)
        if e >= 1.0:
            raise ValueError("injector tolerance: the flow error reaches 100 %, the tolerance is too large for the element")
        err[k] = e
        out.append(dict(circuit=k, flow_pct=100 * e, dp_low_bar=p["dp"] / (1 + e) ** 2 / 1e5,
                        dp_high_bar=p["dp"] / (1 - e) ** 2 / 1e5))
    return dict(tolerance_mm=tol * 1e3, circuits=out, of_low=of * (1 - err["ox"]) / (1 + err["fuel"]),
                of_high=of * (1 + err["ox"]) / (1 - err["fuel"]))


def size(res, inj, root=None):
    """Sized injector of any type but coax_swirl, before the layout and geometry block (geometry.report adds them)."""
    from bsep_sim.injector import design, layout, spray
    o, f, e, lay, x = res.config.operating, res.config.feed, inj.element or ty.Element(), inj.layout, inj.external
    lay = lay or layout.Layout()
    if o.fuel_water:
        raise ValueError("injector sizing needs the fuel density: none is held for water blends (docs/models/propellants.md)")
    if f is None:
        raise ValueError("injector sizing needs a feed block (dp_inj_over_pc_ox/fuel)")
    pc, kind, n_el, web = o.pc, inj.type, inj.n_elements, lay.min_web
    T_o, T_f, src = _temperatures(res)
    mf = res.mdot_fuel * (1 - res.config.film.fraction) if res.config.film is not None else res.mdot_fuel
    mdot = dict(ox=res.mdot_ox, fuel=mf)
    dp = dict(ox=f.dp_inj_over_pc_ox * pc, fuel=f.dp_inj_over_pc_fuel * pc)
    stream = dict(ox=Stream(res, "ox", T_o, e.n2o_model), fuel=Stream(res, "fuel", T_f, e.n2o_model))
    label = dict(ox="LOx" if o.oxidizer == "LOX" else o.oxidizer, fuel=f"fuel ({o.fuel})")
    flags = []
    if x is not None:
        flags.append(f"external injector in place of the sized one, source: {x.source}")
        if x.measured_fluid and (x.ox.cd or x.fuel.cd):
            flags.append(f"discharge coefficient measured with {x.measured_fluid} and applied to the propellant: "
                         "differences in viscosity and density are not corrected for")

    # the middle passage first: the annulus is built round it
    order = ("ox", "fuel") if kind not in ("shear_coax", "pintle") or e.center == "ox" else ("fuel", "ox")
    c, inner_d, post = {}, None, None
    if kind == "pintle":
        inner_d = (x and x.pintle_diameter) or e.pintle_diameter
    for k in order:
        c[k] = _size_circuit(inj, e, k, stream[k], mdot[k], dp[k], n_el, inner_d, flags)
        if kind in ty.COAXIAL and post is None:
            wall = (x and x.post_wall) or lay.post_wall
            bore = c[k]["d"] if c[k]["shape"] == "round" else 2 * c[k]["row"]["R_n_mm"] * 1e-3
            post = dict(bore=bore, wall=wall, outer=bore + 2 * wall)
            inner_d = post["outer"]
    if kind in ty.COAXIAL:
        k2 = order[1]
        if c[k2]["di"] < post["outer"] - 1e-9:
            flags.append("the given annulus inner diameter is smaller than the post outer diameter")

    # spray
    recess = (x.recess if x is not None and x.recess is not None else lay.recess) if kind in ty.COAXIAL else None
    holes, points, el, mixing, swirl_jets = [], [], {}, {}, {}
    for k in KEYS:
        if c[k]["shape"] == "swirl":
            from bsep_sim.injector import coax_swirl
            row = c[k]["row"]
            s = coax_swirl.sheet_of(row, c[k]["rho"], c[k]["mu"])
            c[k]["V"], swirl_jets[k] = math.hypot(s["U"], s["V"]), s
    M = {k: c[k]["m"] * c[k]["V"] for k in KEYS}
    withheld = [k for k, s in swirl_jets.items() if s["withheld"]]          # a sheet the measured Cd cannot give: no figure from it
    flags += [coax_swirl.withheld_flag(label[k], swirl_jets[k]) for k in withheld]
    if kind in ty.IMPINGING:
        holes, points, el = _impinging(inj, e, c, web)
        el["included_angle_deg"] = e.included_angle_deg
        if kind in ty.UNLIKE:
            mixing["elverum_morey"] = _unlike_mixing(inj, e, c, pc, flags)
        if el["free_length_over_d"] > FREE_LENGTH_MAX + 1e-6:
            flags.append(f"free jet length is {el['free_length_over_d']:.1f} diameters: SP-8089 gives no more than 5 to 7")
        if e.included_angle_deg > 90:
            flags.append("SP-8089: included angles above 90 deg gave high heat flux to the injector face")
        elif e.included_angle_deg > 60:
            flags.append("SP-8089 recommends 60 deg: check backsplash in cold flow above it")
        if kind in ty.LIKE and e.cant_deg > 41:
            flags.append("SP-8089: mixing got worse beyond a 41 deg cant between the fans")
        if kind in ty.UNLIKE:
            flags.append("SP-8089 does not recommend unlike-impinging elements next to the chamber wall")
    elif kind == "showerhead":
        n = c["ox"]["n"] + c["fuel"]["n"]
        big = max(c["ox"]["d"], c["fuel"]["d"])
        s = e.spacing or big + web
        r = s / 2 if n == 2 else s / (2 * math.sin(math.pi / n))
        few, many = sorted(KEYS, key=lambda k: c[k]["n"])
        seats = {round(i * n / c[few]["n"]) for i in range(c[few]["n"])}
        for i in range(n):
            a, k = math.pi + 2 * math.pi * i / n, few if i in seats else many
            holes.append(_hole(k, r * math.cos(a), r * math.sin(a), c[k]["d"], 0.0, 0.0, 1.0))
        el = dict(spacing=s)
        flags.append("showerhead: SP-8089 holds no relation between hole layout and mixing. The streams mix by chamber "
                     "turbulence and need a long chamber")
    elif kind == "simplex_swirl":
        body = {k: layout.envelope_radius(c[k]["row"]) * 1e-3 for k in KEYS}
        el = dict(spacing=e.spacing or sum(body.values()) + web)
        flags.append("simplex swirl: mixing between the two cones is not modelled")
    if kind in ty.COAXIAL:
        g, m = order[1], order[0]                                # annulus, middle
        el = dict(post_outer=post["outer"], post_wall=post["wall"], recess=recess)
        rel = c[g]["V"] - c[m]["V"] if m not in swirl_jets else None
        sig = stream[m].sigma()
        mixing["coaxial"] = dict(
            velocity_ratio=c[g]["V"] / c[m]["V"], momentum_flux_ratio=c[g]["rho"] * c[g]["V"] ** 2 / (c[m]["rho"] * c[m]["V"] ** 2),
            weber=None if sig is None or rel is None else c[g]["rho"] * rel ** 2 * c[m]["d"] / sig,
            gap_over_bore=(c[g]["do"] - c[g]["di"]) / 2 / post["bore"], recess_over_bore=None if recess is None else recess / post["bore"],
            burick=None)
        if withheld:
            mixing["coaxial"].update(velocity_ratio=None, momentum_flux_ratio=None)
        if kind == "shear_coax" and c[g]["kind"] == "gas" and m == "ox":
            rho_e = c[g]["m"] / (c[g]["V"] * c[g]["area"])
            b = mixing["coaxial"]["burick"] = burick_parameter(rho_e, c[g]["V"], c["ox"]["m"] / c["fuel"]["m"], c[m]["V"])
            if not BURICK_RANGE[0] <= b <= BURICK_RANGE[1]:
                flags.append(f"Burick mixing group {b:.0f} is outside the tested 50 to 20000 lbm2/(ft5 s)")
            else:
                flags.append("Burick 1972: one bore of post recess mixed better than a flush post below about 6000 "
                             f"lbm2/(ft5 s), here {b:.0f}")
        elif c[g]["kind"] != "gas":
            flags.append("liquid in the annulus: the published coaxial mixing and drop-size relations are for a gas annulus "
                         "and are left out")
        if recess is not None and recess > post["bore"] * (1 + 1e-9):
            flags.append("SP-8089: keep the post recess within one post bore diameter")
        if kind == "single_swirl":
            flags.append("single swirl: the axial annulus narrows the cone, from the momentum balance of both streams")
    if kind == "pintle":
        m, g = order
        phi = math.radians(e.port_angle_deg)
        tmr = M[m] / M[g]
        spray_half = math.degrees(math.atan2(M[m] * math.sin(phi), M[g] + M[m] * math.cos(phi)))
        gap = (c[g]["do"] - c[g]["di"]) / 2
        el = dict(center=m, pintle_d=inner_d, pintle_wall=e.pintle_wall, port_angle_deg=e.port_angle_deg,
                  skip=(x.skip_distance if x is not None and x.skip_distance is not None else e.skip_distance))
        mixing["pintle"] = dict(total_momentum_ratio=tmr, blockage=c[m]["blockage"], spray_half_angle_deg=spray_half,
                                skip_over_diameter=None if el["skip"] is None else el["skip"] / inner_d,
                                slot_balance=None, cross_influence_mm=None)
        if c[m]["port"] == "slot":
            flux = c[g]["rho"] * c[g]["V"] ** 2 / (c[m]["rho"] * c[m]["V"] ** 2)
            mixing["pintle"].update(slot_balance=flux * gap / c[m]["h"],
                                    cross_influence_mm=1e3 * (c[m]["w"] * c[m]["h"] / flux - gap * c[m]["w"]) / (2 * c[m]["h"]))
        if not 0.5 <= tmr <= 2.0:
            flags.append(f"total momentum ratio {tmr:.2f}: SP-8089 finds the best mixing where the two streams balance")
        flags.append("pintle spray angle from the momentum balance of the two streams: UNVALIDATED")
        flags.append("SP-8089 does not recommend a pintle's spray near the chamber wall without a cold-flow check")

    # drop sizes of impinging jets
    for k in KEYS:
        p = c[k]
        p["sigma"] = stream[k].sigma() if p["kind"] == "liquid" else None
        p["drop"] = None
        if p["sigma"] is None or not p["mu"]:
            continue
        if kind == "like_doublet":
            p["drop"] = drop_like(p["V"], p["d"], p["rho"], p["mu"], p["sigma"], e.included_angle_deg)
        elif kind == "unlike_doublet" and k == "fuel" and c["ox"]["kind"] == "liquid":
            q = c["ox"]
            p["drop"] = drop_unlike_fuel(p["V"], p["d"], q["d"], p["rho"], q["rho"], q["V"], p["mu"], p["sigma"])
    flags.append("jet velocities, momentum ratios and discharge coefficients that are not measured are UNVALIDATED")
    if any(c[k]["drop"] for k in KEYS):
        flags.append("drop size is the wax correlation of SP-8089 Eqs 2 to 7 with its property correction and a flat jet "
                     "profile: UNVALIDATED for these propellants")
    for k in KEYS:
        if c[k].get("d") and c[k]["d"] > 0 and c[k]["kind"] == "gas" and kind in ty.IMPINGING:
            flags.append(f"{label[k]} is a gas: the impinging-jet relations here are for liquids")
    group = "like" if kind in ty.LIKE else "unlike" if kind in ty.UNLIKE else "coaxial" if kind in ty.COAXIAL else None
    if group:
        lo, hi = DP_OVER_PC[group]
        for k in KEYS:
            if c[k]["dp"] / pc < lo:
                flags.append(f"{label[k]} dP/Pc {c[k]['dp'] / pc:.3f} is below the {100 * lo:.0f}"
                             + (f" to {100 * hi:.0f}" if hi > lo else "") + " % SP-8089 gives against chugging for this type")

    rows, jets = [], []
    for k in KEYS:
        p = c[k]
        rows.append(dict(circuit=label[k], key=k, passage=p["shape"], n_holes=p.get("n", 1) * n_el,
                         d_hole_mm=p["d"] * 1e3 if "d" in p else None, A_total_mm2=p["area"] * n_el * 1e6, Cd=p["cd"],
                         G_kg_m2s=mdot[k] / (p["area"] * n_el), dp_design_bar=p["dp_design"] / 1e5, dp_bar=p["dp"] / 1e5,
                         p_inlet_bar=(pc + p["dp"]) / 1e5, mdot=mdot[k], mdot_element=p["m"], rho=p["rho"],
                         cd_measured=bool(p.get("cd_measured") or p.get("row", {}).get("cd_measured"))))
        s, known = swirl_jets.get(k), k not in withheld
        jets.append(dict(circuit=label[k], mdot=p["m"], velocity=p["V"] if known else None,
                         velocity_axial=s["U"] if s and known else None, velocity_tangential=s["V"] if s and known else None,
                         velocity_ideal=math.sqrt(2 * p["dp"] / p["rho"]) if p["kind"] != "gas" else stream[k].flux(p["dp"])[0]
                         / stream[k].flux(p["dp"])[1], momentum_rate_N=M[k] if known else None, full_cone_deg=2 * s["half_deg"] if s else None,
                         full_cone_surface_deg=2 * s["free_half_deg"] if s else None, film_mm=s["film"] * 1e3 if s and known else None,
                         drop_mass_median_um=None if p["drop"] is None else p["drop"] * 1e6,
                         reynolds=p["m"] / p.get("n", 1) / (math.pi * p["d"] ** 2 / 4) * p["d"] / p["mu"]
                         if p.get("mu") and "d" in p else None))
    combined = None
    if kind == "single_swirl":
        s = swirl_jets["ox"]
        combined = None if withheld else spray.resultant_angle_deg([(c["ox"]["m"], s["U"], s["V"]), (c["fuel"]["m"], c["fuel"]["V"], 0.0)])
        flags.append("combined cone from the momentum balance (Strakey et al. 1999 Eqs 7 and 8, written for a gas annulus): UNVALIDATED")
    elif kind == "pintle":
        combined = mixing["pintle"]["spray_half_angle_deg"]
    if inj.type in ("single_swirl", "simplex_swirl"):
        flags.append("the swirl model over-predicts Cd on held swirlers (docs/verification/injector-cfd.md)")
    rho = [c[k]["rho"] for k in KEYS]
    jets_out = dict(kind=kind, circuits=jets, combined_half_angle_deg=combined,
                    resultant_angle_deg=el.get("resultant_deg"), mixing=mixing, flags=[], **spray._pair(jets, rho))
    fl = dict(pc=pc, dp_ox=dp["ox"], dp_fuel=dp["fuel"], T_ox=T_o, T_fuel=T_f, T_fuel_source=src, rho_ox=rho[0],
              rho_fuel=rho[1], mu_ox=c["ox"]["mu"], mu_fuel=c["fuel"]["mu"])
    modelled = [k for k in swirl_jets if not c[k]["row"].get("cd_measured")]
    residuals = design.held_cd_residuals(root) if modelled else {}
    margin = res.summary.get("fuel_p_margin")               # the feed budget holds the design drop
    margin = None if margin is None else (margin + dp["fuel"] - c["fuel"]["dp"]) / 1e5
    swirls = [c[k]["row"] for k in KEYS if "row" in c[k]]
    flags += design.wall_flags(swirls, web)
    if x is None and inj.resize_to_friction:
        flags += [f"{label[k]}: friction pressure drop not bracketed by a scale 0.7-1.6; not re-sized" for k in KEYS
                  if not c[k].get("row", {}).get("resized", True)]
    from bsep_sim.injector import external
    flags += external.feed_flags([(label[k], c[k]["dp"] / 1e5, dp[k] / 1e5) for k in KEYS], pc)
    out = dict(kind=kind, name=ty.NAMES[kind], n_elements=n_el, fluids=fl, elements=rows, resized=[], residuals=[
        dict(residual=r, cd_over_pct=100 * v, **{f"dp_{k}_bar": c[k]["dp"] * (1 + v) ** 2 / 1e5 if k in modelled else
                                                 c[k]["dp"] / 1e5 for k in KEYS}) for r, v in residuals.items()],
        chug=design.chug_screen(res, c["ox"]["dp"] / pc, c["fuel"]["dp"] / pc, flags), jets=jets_out,
        fuel_margin_bar=margin, tolerance=_tolerance(c, lay.tolerance, o.of) if lay.tolerance is not None else None, flags=flags)
    if x is not None:
        out["source"] = x.source
    from bsep_sim.injector import boiling
    boiling.apply(out, res, as_gas=[k for k in KEYS if c[k]["kind"] == "gas"])
    out["_design"] = dict(circuits=c, holes=holes, points=points, element=el, order=order, swirl=swirl_jets,
                          residuals=residuals)          # metres, taken out again by geometry.report
    return out


def print_cli(d):
    """The sized passages, jets and mixing figures, as text."""
    from bsep_sim.injector import spray
    print(f"\n{d['n_elements']} x {d['name']}  (fuel {d['fluids']['T_fuel']:.1f} K, {d['fluids']['T_fuel_source']})")
    for r, j in zip(d["elements"], d["jets"]["circuits"]):
        hole = "" if r["d_hole_mm"] is None else f", {r['n_holes']} holes of {r['d_hole_mm']:.3f} mm"
        drop = "" if j["drop_mass_median_um"] is None else f", mass median drop {j['drop_mass_median_um']:.0f} um (UNVALIDATED)"
        cone = "" if j["full_cone_deg"] is None else f", cone {j['full_cone_deg']:.1f} deg"
        print(f"  {r['circuit']:14s} {r['passage']:8s} A {r['A_total_mm2']:.2f} mm2, Cd {r['Cd']:.3f}, dP {r['dp_bar']:.2f} bar, "
              f"V {spray._n(j['velocity'], 1)} m/s{hole}{cone}{drop}")
    j = d["jets"]
    print(f"  momentum ratio ox/fuel {spray._n(j['momentum_ratio_ox_fuel'], 3)}, momentum flux ratio fuel/ox "
          f"{spray._n(j['momentum_flux_ratio_fuel_ox'], 3)}, velocity ratio fuel/ox {spray._n(j['velocity_ratio_fuel_ox'], 3)}")
    for name, m in j["mixing"].items():
        if m:
            print(f"  {name}: " + ", ".join(f"{k} {v:.4g}" for k, v in m.items() if v is not None))
    if j["combined_half_angle_deg"] is not None:
        print(f"  combined spray half-angle {j['combined_half_angle_deg']:.1f} deg (UNVALIDATED)")
    if j["resultant_angle_deg"] is not None:
        print(f"  resultant of the jets {j['resultant_angle_deg']:.1f} deg from the axis, positive towards the fuel side")
    t = d["tolerance"]
    if t:
        for w in t["circuits"]:
            print(f"  tolerance {t['tolerance_mm']:.3f} mm, {w['circuit']}: flow within {w['flow_pct']:.1f} %, dP "
                  f"{w['dp_low_bar']:.2f} to {w['dp_high_bar']:.2f} bar")
    print(f"chug unconditionally stable: {d['chug']['unconditionally_stable']}")
