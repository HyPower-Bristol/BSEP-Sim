# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent hand calculation of every injector element type (docs/models/injector-types.md#hand-calculation).

The hand side uses only the flows, densities, pressure drops and element inputs listed in HAND and the textbook forms
written out below. It imports nothing from bsep_sim.injector. main() sizes the same elements with BSEP-Sim and prints both.

    python tools/injector_types_handcalc.py"""
from __future__ import annotations

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CD, WALL, PINTLE = 0.75, 0.5e-3, 16e-3
BLOCKS = dict(
    like_doublet=dict(n_elements=4, element=dict(cd_ox=CD, cd_fuel=CD)),
    like_triplet=dict(n_elements=6, element=dict(cd_ox=CD, cd_fuel=CD)),
    unlike_doublet=dict(n_elements=4, element=dict(cd_ox=CD, cd_fuel=CD)),
    unlike_triplet=dict(n_elements=6, element=dict(cd_ox=CD, cd_fuel=CD, outer="ox")),
    unlike_pentad=dict(n_elements=4, element=dict(cd_ox=CD, cd_fuel=CD, outer="ox")),
    showerhead=dict(n_elements=6, element=dict(cd_ox=CD, cd_fuel=CD, n_holes_ox=4, n_holes_fuel=2)),
    shear_coax=dict(n_elements=6, element=dict(cd_ox=CD, cd_fuel=CD), layout=dict(post_wall=WALL)),
    single_swirl=dict(n_elements=6, element=dict(cd_fuel=CD), layout=dict(post_wall=WALL)),
    simplex_swirl=dict(n_elements=6, element=dict(cone_fuel_deg=90.0)),
    pintle=dict(n_elements=1, element=dict(cd_ox=CD, cd_fuel=CD, pintle_diameter=PINTLE, n_ports=12, blockage=0.4)))


def hole(mdot, rho, dp, n):
    """Diameter [mm] of n equal holes: mdot = Cd n pi d^2/4 sqrt(2 rho dP)."""
    return 1e3 * math.sqrt(4 * mdot / (n * math.pi * CD * math.sqrt(2 * rho * dp)))


def hand(mo, mf, ro, rf, dp, swirl):
    """{type: [(quantity, value)]} for flows [kg/s], densities [kg/m3] and one pressure drop [Pa] on both sides. swirl
    holds what the swirl model supplies: bore [mm], axial and tangential velocity [m/s] of the single swirl's LOx nozzle."""
    vo, vf = CD * math.sqrt(2 * dp / ro), CD * math.sqrt(2 * dp / rf)
    ao, af = mo / (ro * vo) * 1e6, mf / (rf * vf) * 1e6                 # total areas, mm2
    out = dict(like_doublet=[("LOx hole, mm", hole(mo, ro, dp, 8)), ("fuel hole, mm", hole(mf, rf, dp, 8)),
                             ("impingement distance of the LOx jets, mm", 6 * hole(mo, ro, dp, 8) * math.cos(math.radians(30)))],
               like_triplet=[("LOx hole, mm", hole(mo, ro, dp, 18)), ("fuel hole, mm", hole(mf, rf, dp, 18))])
    do, df = hole(mo, ro, dp, 4), hole(mf, rf, dp, 4)
    s = math.sin(math.radians(60)), math.cos(math.radians(60))
    out["unlike_doublet"] = [("LOx hole, mm", do), ("fuel hole, mm", df), ("mixing criterion over its best value", do / df),
                             ("LOx jet angle for an axial spray, deg", math.degrees(math.atan(mf * vf * s[0] / (mo * vo + mf * vf * s[1]))))]
    d1, d2 = hole(mo, ro, dp, 12), hole(mf, rf, dp, 6)
    out["unlike_triplet"] = [("LOx hole, mm", d1), ("fuel hole, mm", d2), ("mixing criterion over its best value", (ao / af) ** 0.25 / 0.66),
                             ("best centre over outer diameter", math.sqrt(2 * (0.66 * (mf / mo) ** 2 * ro / rf) ** (1 / 1.75)))]
    d1, d2 = hole(mo, ro, dp, 16), hole(mf, rf, dp, 4)
    out["unlike_pentad"] = [("LOx hole, mm", d1), ("fuel hole, mm", d2), ("mixing criterion over its best value", (ao / af) ** 0.75 / 2.90),
                            ("best centre over outer diameter", math.sqrt(4 * (2.90 * (mf / mo) ** 2 * ro / rf) ** (1 / 1.25)))]
    out["showerhead"] = [("LOx hole, mm", hole(mo, ro, dp, 24)), ("fuel hole, mm", hole(mf, rf, dp, 12)),
                         ("momentum ratio, ox over fuel", mo * vo / (mf * vf))]
    d = hole(mo, ro, dp, 6)
    post = d + 2e3 * WALL
    out["shear_coax"] = [("LOx bore, mm", d), ("annulus outer diameter, mm", math.sqrt(post ** 2 + 4 * af / 6 / math.pi)),
                         ("velocity ratio, fuel over ox", math.sqrt(ro / rf))]
    post = swirl["bore"] + 2e3 * WALL
    out["single_swirl"] = [("annulus outer diameter, mm", math.sqrt(post ** 2 + 4 * af / 6 / math.pi)),
                           ("combined half-angle, deg", math.degrees(math.atan(mo * swirl["tangential"] / (mo * swirl["axial"] + mf * vf))))]
    out["simplex_swirl"] = [("LOx bore, mm (the bi-swirl element's inner nozzle)", swirl["bore"])]
    slot = 0.4 * math.pi * PINTLE * 1e3 / 12
    out["pintle"] = [("slot width, mm", slot), ("slot height, mm", ao / (12 * slot)),
                     ("annulus outer diameter, mm", math.sqrt((PINTLE * 1e3) ** 2 + 4 * af / math.pi)),
                     ("spray half-angle, deg", math.degrees(math.atan(mo * vo / (mf * vf))))]
    return out


def compare():
    """[(type, quantity, hand, BSEP-Sim)] for the demo engine."""
    import yaml

    from bsep_sim.engine import analysis
    from bsep_sim.engine.config import EngineConfig
    from bsep_sim.injector import design
    d = yaml.safe_load((ROOT / "tests/data/designs-before-alpha-2/demo_3kN_40bar.yaml").read_text(encoding="utf-8"))
    cfg = EngineConfig.model_validate(d)
    res = analysis.analyze(cfg)
    sized = {k: design.size(res, EngineConfig.model_validate(dict(d, injector=dict(type=k, **b))).injector) for k, b in BLOCKS.items()}
    bi = design.size(res)
    fl, one = bi["fluids"], sized["single_swirl"]["jets"]["circuits"][0]
    by_hand = hand(res.mdot_ox, res.mdot_fuel, fl["rho_ox"], fl["rho_fuel"], fl["dp_ox"], dict(
        bore=2 * bi["resized"][0]["R_n_mm"], axial=one["velocity_axial"], tangential=one["velocity_tangential"]))
    sim = {}
    for k, out in sized.items():
        e, j = out["geometry"]["element"], out["jets"]
        holes = [e["ox"].get("hole_d_mm"), e["fuel"].get("hole_d_mm")]
        m = j["mixing"].get("elverum_morey") or {}
        sim[k] = dict(
            like_doublet=[*holes, e.get("impingement_distance_mm")], like_triplet=holes,
            unlike_doublet=[*holes, m.get("ratio"), e["ox"]["holes"][0]["angle_deg"] if "holes" in e["ox"] else None],
            unlike_triplet=[*holes, m.get("ratio"), m.get("diameter_ratio_best")],
            unlike_pentad=[*holes, m.get("ratio"), m.get("diameter_ratio_best")],
            showerhead=[*holes, j["momentum_ratio_ox_fuel"]],
            shear_coax=[holes[0], e["fuel"].get("outer_d_mm"), j["velocity_ratio_fuel_ox"]],
            single_swirl=[e["fuel"].get("outer_d_mm"), j["combined_half_angle_deg"]],
            simplex_swirl=[e["ox"].get("nozzle_bore_d_mm")],
            pintle=[e["ox"].get("port_width_mm"), e["ox"].get("port_height_mm"), e["fuel"].get("outer_d_mm"),
                    j["combined_half_angle_deg"]])[k]
    inputs = dict(mdot_ox=res.mdot_ox, mdot_fuel=res.mdot_fuel, rho_ox=fl["rho_ox"], rho_fuel=fl["rho_fuel"], dp_bar=fl["dp_ox"] / 1e5)
    return inputs, [(k, q, v, s) for k, rows in by_hand.items() for (q, v), s in zip(rows, sim[k], strict=True)]


def main():
    inputs, rows = compare()
    print(", ".join(f"{k} {v:.5g}" for k, v in inputs.items()))
    for k, q, v, s in rows:
        print(f"| {k} | {q} | {v:.4g} | {s:.4g} | {100 * (v / s - 1):+.2f} % |")


if __name__ == "__main__":
    main()
