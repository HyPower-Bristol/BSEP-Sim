# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every pressure drop the injector stage gives for one swirl element, with the size and the discharge coefficient behind
it (docs/models/injector-coax-swirl.md, Pressure drop and discharge coefficient). All rows are at the design flow."""
from __future__ import annotations

import math

SIDES = ("ox", "fuel")


def _dp_bar(row, cd, rho):
    """Pressure drop [bar] of an element row at its flow for discharge coefficient cd: (mdot / (Cd A))^2 / (2 rho)."""
    area = math.pi * (row["R_n_mm"] * 1e-3) ** 2
    return (row["mdot_element"] / (cd * area)) ** 2 / (2 * rho) / 1e5


def table(d):
    """Rows [dict(key, name, note, cd_ox, cd_fuel, dp_ox_bar, dp_fuel_bar)] of a coaxial swirl result, sized or external."""
    from bsep_sim.injector.coax_swirl import design_rows
    rho, listed, given = (d["fluids"]["rho_ox"], d["fluids"]["rho_fuel"]), design_rows(d), "sized" in d
    met = all(abs(r["dp_friction_bar"] / r["dp_design_bar"] - 1) < 0.005 for r in listed)

    def row(key, name, note, rows, cd, dp):
        c = [None if cd is None else r[cd] for r in rows]
        p = [r[dp] if isinstance(dp, str) else dp(r, r[cd], x) for r, x in zip(rows, rho)]
        return dict(key=key, name=name, note=note, cd_ox=c[0], cd_fuel=c[1], dp_ox_bar=p[0], dp_fuel_bar=p[1])
    what = "with its given or modelled Cd" if given else "with friction"
    out = [row("design", "Design value", "input, pressure drop over chamber pressure. The feed budget, the stability stage and cold flow use it",
               listed, None, "dp_design_bar"),
           row("friction", f"Listed element, {what}", "what the listed element needs" + (", equal to the design value" if met else ""),
               listed, "Cd_friction", "dp_friction_bar"),
           row("inviscid", "Listed element, no friction", "lower limit of the swirl theory", listed, "Cd_inviscid", _dp_bar)]
    if d["resized"] and not given:
        out.append(row("first", "First size, with friction", "the smaller size before it was scaled for friction. It is not the listed element",
                       d["elements"], "Cd_friction", "dp_friction_bar"))
    return out


def shortfall(rows, limit=0.02):
    """Flags for a circuit whose listed element needs more than the design pressure drop."""
    by = {r["key"]: r for r in rows}
    return [f"{'LOx' if s == 'ox' else 'fuel'} side: the element needs {by['friction'][f'dp_{s}_bar']:.1f} bar at the design flow, the feed "
            f"budget and the stability stage use {by['design'][f'dp_{s}_bar']:.1f} bar"
            for s in SIDES if by["friction"][f"dp_{s}_bar"] > by["design"][f"dp_{s}_bar"] * (1 + limit)]


def apply(d):
    """Add 'pressure_drops' and, for a sized element, its flags. A finished injector has the flags of external.feed_flags."""
    rows = d["pressure_drops"] = table(d)
    if "sized" not in d:
        d["flags"] += shortfall(rows)
    return d
