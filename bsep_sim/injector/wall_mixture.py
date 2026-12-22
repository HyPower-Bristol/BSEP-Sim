# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Mixture ratio of the gas at the chamber wall, from the element layout (docs/models/injector-wall-mixture.md).

Stream tubes: each ring of elements makes its own gas, and the gas at the wall is that of the outer ring, unmixed with the
rings inside it. An element whose mixing efficiency E_m is known splits again into a fuel-rich stream at O/F E_m and an
ox-rich stream at O/F / E_m (the two-stream form of cstar_model.two_stream).

The heat flux beside that gas over the flux beside fully mixed gas follows from the property group of Bartz's closed form
at the same pressure and place: h ~ mu^0.2 cp Pr^-0.6 (pc / c*)^0.8 sigma, driven by T0 - T_wall with T0 = Tc eta_c*^2.
Nothing here is fitted. Held test: tools/validate_wall_mixture.py."""
from __future__ import annotations

import math

FUEL_OUTSIDE = ("coax_swirl", "shear_coax", "single_swirl")        # element types whose fuel surrounds the oxidiser


def ring_flows(rings, n_elements):
    """[(n, radius, share of the oxidiser flow, share of the fuel flow)] of rings [(n, radius, ox_scale, fuel_scale)]:
    the scales are element flows relative to each other, and the shares add up to 1."""
    if sum(r[0] for r in rings) != n_elements:
        raise ValueError("the rings do not hold the element count")
    ox, fu = (sum(r[0] * r[i] for r in rings) for i in (2, 3))
    return [(n, rad, n * a / ox, n * b / fu) for n, rad, a, b in rings]


class Gas:
    """Combustion gas at one mixture ratio, with what Bartz's closed form needs."""

    def __init__(self, pc, of, eps, eta, dfh_source, fuel_T, frozen, prop):
        from bsep_sim.thermochem import cea
        p = cea.performance(pc, of, eps, dfh_source, frozen=frozen, fuel_T=fuel_T, **prop)
        t = cea.chamber_transport(pc, of, eps, dfh_source, frozen=True, fuel_T=fuel_T, **prop)
        self.of, self.t0, self.flux = of, p.tc * eta ** 2, pc / (p.cstar * eta)
        self.mu, self.cp, self.pr, self.gamma = t.mu, t.cp, t.pr, p.gamma_chamber

    def h_group(self, t_wall, mach=1.0):
        """h without the lengths and the area ratio, which are the same for two gases at one place."""
        s = 1 + (self.gamma - 1) / 2 * mach ** 2
        sigma = (0.5 * t_wall / self.t0 * s + 0.5) ** -0.68 * s ** -0.12
        return self.mu ** 0.2 * self.cp * self.pr ** -0.6 * self.flux ** 0.8 * sigma

    def flux_over(self, other, t_wall, mach=1.0):
        """Heat flux to a wall at t_wall from this gas over the flux from the other gas."""
        return self.h_group(t_wall, mach) * (self.t0 - t_wall) / (other.h_group(t_wall, mach) * (other.t0 - t_wall))


def wall_temperature(q, t_wall, t_drive, t_coolant, h_ratio, t0_ratio_drive):
    """(flux, wall temperature) when the gas beside the wall changes: h scales by h_ratio and the driving temperature becomes
    t0_ratio_drive. The resistance from the wall to the coolant and the coolant temperature stay as they were."""
    h, r = q / (t_drive - t_wall), (t_wall - t_coolant) / q
    new = h * h_ratio * (t0_ratio_drive - t_coolant) / (1 + h * h_ratio * r)
    return new, t_coolant + new * r


def _hottest(res):
    """[(place, dict(x, q, T_wg, T_b, mach))]: injector end, throat and the hottest station of the cooling march."""
    from bsep_sim.engine.analysis import stations
    if not getattr(res, "circuits", None):
        return []
    s = stations(res)
    idx = {"injector end": min(range(len(s["x"])), key=lambda i: s["x"][i]), "throat": min(range(len(s["x"])), key=lambda i: abs(s["x"][i])),
           "hottest": max(range(len(s["x"])), key=lambda i: s["T_wg"][i])}
    return [(k, {f: float(s[f][i]) for f in ("x", "q", "T_wg", "T_b")}) for k, i in idx.items()]


def _mach(con, x, gamma):
    from scipy.optimize import brentq
    eps = float(con.radius(x)) ** 2 / con.r_t ** 2
    if eps <= 1.0 + 1e-9:
        return 1.0

    def f(m):
        return (2 / (gamma + 1) * (1 + (gamma - 1) / 2 * m * m)) ** ((gamma + 1) / (2 * (gamma - 1))) / m - eps
    return brentq(f, 1e-6, 1.0) if x < 0 else brentq(f, 1.0, 50.0)


def analyse(res, out, inj):
    """The 'wall_gas' block of a sized injector: ring mixture ratios, the gas at the wall, and what it does to the wall."""
    cfg, o = res.config, res.config.operating
    lay = inj.layout
    given = lay.rings if lay is not None else None
    rings = [(r["n"], r["radius_mm"]) for r in out["face"]["rings"]]
    scale = [(r.ox_scale, r.fuel_scale) for r in given] if given else [(1.0, 1.0)] * len(rings)
    flags = ["stream tubes: the outer ring's gas reaches the wall unmixed with the rings inside it. UNVALIDATED for this engine, "
             "against a zoned LOx/RP-1 injector its heat flux ratio was 0.16 too low to 0.40 too high"]
    of = o.of / (1 - cfg.film.fraction) if cfg.film is not None else o.of              # what the elements run at: the film flow bypasses them
    try:
        shares = ring_flows([(n, rad, a, b) for (n, rad), (a, b) in zip(rings, scale)], out["n_elements"])
    except ValueError as e:
        return dict(rings=[], wall=None, flags=[str(e)])
    rows = [dict(n=n, radius_mm=rad, ox_share=a, fuel_share=b, of=of * a / b) for n, rad, a, b in shares]
    edge = max(rows, key=lambda r: r["radius_mm"])
    em = lay.mixing_efficiency if lay is not None else None
    streams = [("outer ring, mean", edge["of"])]
    if em is not None:
        streams += [("fuel-rich stream", edge["of"] * em), ("ox-rich stream", edge["of"] / em)]
    side = "fuel-rich stream" if inj.type in FUEL_OUTSIDE else None
    args = (o.pc, cfg.chamber.eps, o.eta_cstar, o.ipa_dfh_source, o.fuel_T, o.frozen, o.prop)
    mixed = Gas(args[0], of, *args[1:])
    spots = [] if cfg.film is not None else _hottest(res)
    found = []
    for name, q_of in streams:
        try:
            gas = Gas(args[0], q_of, *args[1:])
        except Exception as e:                                     # outside the range the thermochemistry covers
            found.append(dict(name=name, of=q_of, error=str(e)))
            continue
        walls = []
        for place, s in spots:
            m = _mach(res.contour, s["x"], mixed.gamma)
            q, t = wall_temperature(s["q"], s["T_wg"], mixed.t0, s["T_b"], gas.h_group(s["T_wg"], m) / mixed.h_group(s["T_wg"], m), gas.t0)
            walls.append(dict(place=place, x_mm=s["x"] * 1e3, q_over_mixed=q / s["q"], T_wall_mixed_K=s["T_wg"], T_wall_K=t))
        found.append(dict(name=name, of=q_of, T_gas_K=gas.t0, at_wall=name == side, walls=walls))
    if em is None:
        flags.append("no element mixing efficiency given: the split inside one element is not shown")
    elif side is None:
        flags.append("this element type does not fix which stream faces the wall: take the hotter one")
    if len(rings) == 1 and em is None:
        flags.append("one ring of equal elements: the gas at the wall is taken at the engine mixture ratio")
    if any(s != (1.0, 1.0) for s in scale):
        flags.append("the rings have different element flows: the element table and drawing show the mean element, so size each ring's "
                     "passages for its own flow")
    if cfg.film is not None:
        flags.append(f"film cooling is on: the elements run at O/F {of:.3f} with the fuel film left out, the engine at {o.of:.3f}. The gas "
                     "here is that of the elements, under the film. Wall temperatures are not estimated")
    elif not spots:
        flags.append("no cooling march: wall temperatures are not estimated")
    return dict(of=of, T_gas_mixed_K=mixed.t0, mixing_efficiency=em, rings=rows, wall=found, flags=flags)


def print_cli(d):
    if d["wall"] is None:
        return print("gas at the wall: " + d["flags"][0])
    print("\ngas at the wall (stream tubes, UNVALIDATED for this engine)")
    for r in d["rings"]:
        print(f"  ring of {r['n']} at {r['radius_mm']:.1f} mm: O/F {r['of']:.3f}")
    for w in d["wall"]:
        if "error" in w:
            print(f"  {w['name']}: O/F {w['of']:.3f}, not computed ({w['error']})")
            continue
        print(f"  {w['name']}: O/F {w['of']:.3f}, gas {w['T_gas_K']:.0f} K (mixed {d['T_gas_mixed_K']:.0f} K)" + (", at the wall" if w["at_wall"] else ""))
        for s in w["walls"]:
            print(f"    {s['place']} (x {s['x_mm']:.0f} mm): heat flux x{s['q_over_mixed']:.2f}, wall {s['T_wall_mixed_K']:.0f} to {s['T_wall_K']:.0f} K")
