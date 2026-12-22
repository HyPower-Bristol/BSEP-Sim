# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Injection velocity, momentum ratio and spray angle of a sized injector (docs/models/injector-spray.md).

report(out) takes the dict of injector.design.size (swirl or orifice) and adds out["jets"].
Momentum ratio: (mdot V)_ox / (mdot V)_fuel (Huzel and Huang SP-125 Eq 4-42).
Swirl sheet: exit filling and angle of Yoon and Ahn 2018 Eqs 4-8 (the angle swirl.py reports as half_angle_exit_deg).
Resultant angle of two streams: momentum balance (SP-125 p. 129; Yoon and Ahn 2018 Eqs 13-14)."""
from __future__ import annotations

import math

from bsep_sim.injector import coax_swirl


def momentum_ratio(mdot_ox, v_ox, mdot_fuel, v_fuel):
    if v_ox is None or v_fuel is None:
        return None
    return (mdot_ox * v_ox) / (mdot_fuel * v_fuel)


def resultant_angle_deg(streams):
    """Angle from the axis of the combined momentum of streams given as (mdot, V_axial, V_radial)."""
    axial = sum(m * vx for m, vx, _ in streams)
    radial = sum(m * vr for m, _, vr in streams)
    return math.degrees(math.atan2(radial, axial))


def _sheet(s, dP):
    return dict(mdot=s["mdot"], velocity=math.hypot(s["U"], s["V"]), velocity_axial=s["U"], velocity_tangential=s["V"],
                velocity_ideal=math.sqrt(2.0 * dP / s["rho"]), half_angle_deg=s["half_deg"], film_mm=s["film"] * 1e3)


def sheet(geom, rho, dP, mu=None, model="friction"):
    """Velocities of the liquid leaving one swirl nozzle: axial over the exit film, tangential at the mass-averaged
    radius, their resultant and the half-angle they make with the axis."""
    return _sheet(coax_swirl.nozzle_state(geom, rho, dP, mu, model=model), dP)


def _pair(rows, rho):
    """Ratios between the two circuits (rows[0] oxidiser, rows[1] fuel; mdot is per element or per side)."""
    o, f = rows
    known = o["velocity"] is not None and f["velocity"] is not None
    axial = [r["velocity"] if r["velocity_axial"] is None else r["velocity_axial"] for r in rows]
    return dict(momentum_ratio_ox_fuel=momentum_ratio(o["mdot"], o["velocity"], f["mdot"], f["velocity"]),
                momentum_ratio_axial_ox_fuel=momentum_ratio(o["mdot"], axial[0], f["mdot"], axial[1]),
                momentum_flux_ratio_fuel_ox=rho[1] * f["velocity"] ** 2 / (rho[0] * o["velocity"] ** 2) if known else None,
                velocity_ratio_fuel_ox=f["velocity"] / o["velocity"] if known else None)


def _swirl(out):
    fl = out["fluids"]
    src = coax_swirl.design_rows(out)
    rows, states, rho = [], [], (fl["rho_ox"], fl["rho_fuel"])
    for e, rh, mu in zip(src, rho, (fl["mu_ox"], fl["mu_fuel"])):
        state = coax_swirl.sheet_of(e, rh, mu)
        s = _sheet(state, e["dp_friction_bar"] * 1e5)
        states.append(state)
        if state["withheld"]:
            s.update(velocity=None, velocity_axial=None, velocity_tangential=None, film_mm=None)
        s.update(circuit=e["circuit"], momentum_rate_N=None if state["withheld"] else s["mdot"] * s["velocity"],
                 full_cone_deg=2 * s.pop("half_angle_deg"), full_cone_surface_deg=e["full_cone_deg"])
        rows.append(s)
    jets = dict(kind="swirl", circuits=rows, **_pair(rows, rho))
    jets["combined_half_angle_deg"] = None if any(s["withheld"] for s in states) else resultant_angle_deg(
        [(r["mdot"], r["velocity_axial"], r["velocity_tangential"]) for r in rows])
    jets["flags"] = [
        "cone angle is the exit angle (Yoon and Ahn Eq 8); the wider free-surface angle used to size the element is "
        "listed beside it",
        "combined sheet angle: momentum balance of both sheets (Yoon and Ahn Eqs 13-14), which assumes they combine "
        "completely outside the injector; UNVALIDATED",
        "swirl velocities carry the swirl model's Cd over-prediction (docs/verification/injector-cfd.md)",
        "jet velocities and momentum ratios are not compared with measurements: UNVALIDATED"]
    for r, e, s in zip(rows, src, states):
        if "measured_cone_deg" in e:
            jets["flags"].append(f"{r['circuit']}: the cone angle is the measured one, for the exit and the free surface")
        if s["withheld"]:
            jets["flags"].append(coax_swirl.withheld_flag(r["circuit"], s))
        elif s["excess"] > 0:
            jets["flags"].append(f"{r['circuit']}: sheet velocity is {100 * s['excess']:.1f} % above the Bernoulli value: the "
                                 "sheet model does not conserve energy at the nozzle exit")
    return jets


def _orifice(out):
    rows, rho, flags = [], [], []
    for e in out["elements"]:
        area = e["A_total_mm2"] * 1e-6
        v = e["mdot"] / (e["rho"] * area)
        rows.append(dict(circuit=e["circuit"], mdot=e["mdot"], velocity=v, velocity_axial=v, velocity_tangential=0.0,
                         velocity_ideal=math.sqrt(2.0 * e["dp_design_bar"] * 1e5 / e["rho"]),
                         momentum_rate_N=e["mdot"] * v, full_cone_deg=None, full_cone_surface_deg=None, film_mm=None))
        rho.append(e["rho"])
        if e["rho"] < 200.0:
            flags.append(f"{e['circuit']}: gas-like density, the incompressible jet velocity does not hold")
    if out["elements"][0]["circuit"].startswith("N2O"):
        flags.append("N2O velocity uses the inlet liquid density: flashing in the hole raises the true exit velocity, "
                     "so this value and the momentum ratio are low")
    flags.append("jet velocity is the mean over the hole area; a contracted jet is faster than this")
    flags.append("jet velocities and momentum ratios are not compared with measurements: UNVALIDATED")
    flags.append("no cone angle for plain round jets: their spread by break-up is not modelled")
    return dict(kind="orifice", circuits=rows, combined_half_angle_deg=None, flags=flags, **_pair(rows, rho))


def report(out):
    """Add the jet table to an injector result and return it."""
    out["jets"] = _orifice(out) if out.get("kind") == "orifice" else _swirl(out)
    return out


def _n(v, digits):
    return "-" if v is None else f"{v:.{digits}f}"


def print_cli(out):
    j = out["jets"]
    print("jets:")
    for r in j["circuits"]:
        cone = "" if r["full_cone_deg"] is None else f", cone {r['full_cone_deg']:.1f} deg, film {_n(r['film_mm'], 3)} mm"
        print(f"  {r['circuit']:24s} V {_n(r['velocity'], 1)} m/s (axial {_n(r['velocity_axial'], 1)}), "
              f"momentum rate {_n(r['momentum_rate_N'], 3)} N{cone}")
    print(f"  momentum ratio ox/fuel {_n(j['momentum_ratio_ox_fuel'], 3)} (axial {_n(j['momentum_ratio_axial_ox_fuel'], 3)}), momentum "
          f"flux ratio fuel/ox {_n(j['momentum_flux_ratio_fuel_ox'], 3)}, velocity ratio fuel/ox {_n(j['velocity_ratio_fuel_ox'], 3)}"
          + ("" if j["combined_half_angle_deg"] is None else
             f", combined half-angle {j['combined_half_angle_deg']:.1f} deg (UNVALIDATED)"))
    for f in j["flags"]:
        print(f"  ! {f}")
