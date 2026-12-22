# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Separation distances for a stand holding liquid oxygen and a fuel, and the size of an oxygen spill (docs/models/stand.md#hazard).

Tables and factors: NASA NSS 1740.15 (1996), NTRS 19960021046, section 706 and Tables 7-1 to 7-5, taken there from DOD 6055.9 (1992). They are guidance for
the first layout of a site. The site's own safety authority decides.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

LB, FT = 0.45359237, 0.3048
SOURCE = "NASA NSS 1740.15 (1996)"
EQUIVALENT = dict(H2=0.60, LH2=0.60, HYDROGEN=0.60)                 # Table 7-2, static test stands
EQUIVALENT.update({k: 0.10 for k in ("IPA", "ETHANOL", "METHANOL", "RP1", "RP-1", "METHANE", "CH4", "PROPANE")})   # LOX/RP-1, note d: alcohols and other hydrocarbons
FRAGMENT = ((100.0, 670.0), (30000.0, 1250.0))                      # Table 7-3: (up to lb of equivalent, distance to buildings in ft)
ROAD = 0.6                                                          # Table 7-3 note d
O2_AIR, O2_LIMIT = 0.2095, 0.235                                    # dry air; section 5 of the standard: free entrance between 19.5 and 23.5 %
GUIDE_LB = 100.0                                                    # Tables 7-2 note f and 7-3 note e: up to here the distance is set case by case
STORE_LB = 500.0                                                    # Table 7-1 note e: only for more than one shipping container, 55 gal or 500 lb
AUTHORITY = "the site's safety authority"
TABLE = Path(__file__).resolve().parents[2] / "data" / "extracted" / "stand" / "19960021046_table7_1_lox_storage.csv"


class Site(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    ox_mass: float | None = Field(None, gt=0, description="all liquid oxygen on the stand, kg")
    fuel_mass: float | None = Field(None, gt=0, description="all fuel on the stand, kg")
    fragments: bool = Field(True, description="tanks or a chamber can throw fragments. Off only for propellants held by thin casings or none")
    barricade: bool = Field(False, description="a barricade built to the standard stands between this stand and the next")
    people: float | None = Field(None, gt=0, description="distance to the nearest unprotected person or building in use, m")
    road: float | None = Field(None, gt=0, description="distance to the nearest public road or path, m")
    store: float | None = Field(None, gt=0, description="distance to the next stand or store that holds propellants, m")
    spill: float | None = Field(None, gt=0, description="liquid oxygen spilt, kg")
    T_air: float = Field(288.15, gt=200, lt=340, description="K")
    p_air: float = Field(101325.0, gt=3e4, lt=1.2e5, description="Pa abs")

    @model_validator(mode="after")
    def _ok(self):
        if self.spill is not None and self.ox_mass is not None and self.spill > self.ox_mass:
            raise ValueError("the spill is more than all the oxygen on the stand")
        return self


EXAMPLE = dict(ox_mass=90.0, fuel_mass=25.0, people=250.0, road=150.0, store=60.0, spill=10.0)


def blast(W_lb):
    """Distance to buildings in use for blast alone, ft (Table 7-4)."""
    if W_lb <= 1e5:
        return 40.0 * W_lb ** (1 / 3)
    if W_lb <= 2.5e5:
        return 2.42 * W_lb ** 0.577
    if W_lb <= 1e6:
        return 50.0 * W_lb ** (1 / 3)
    raise ValueError("more than 1 000 000 lb of explosive equivalent is outside the table")


def _lox_table():
    with open(TABLE, encoding="utf-8", newline="") as f:
        return [tuple(float(x) for x in r) for r in list(csv.reader(l for l in f if not l.startswith("#")))[1:]]


def lox_store(kg):
    """Distance of an oxygen store to buildings, roads and other propellants, m: the next larger entry of Table 7-1."""
    for lb, ft, _ in _lox_table():
        if kg / LB <= lb:
            return ft * FT
    raise ValueError("more liquid oxygen than the table held here covers (100 000 lb)")


def spill(kg, T, p):
    """Gas from a spill, and the ball of air it can bring to the limit of 23.5 % oxygen when mixed evenly."""
    import CoolProp.CoolProp as CP
    V = kg / CP.PropsSI("D", "T", T, "P", p, "Oxygen")
    mixed = V * (1 - O2_AIR) / (O2_LIMIT - O2_AIR)                   # V + O2_AIR (mixed - V) = O2_LIMIT mixed
    return dict(gas=V, mixed=mixed, radius=(3 * mixed / (2 * math.pi)) ** (1 / 3))


def distances(oxidiser, fuel, s: Site):
    flags, rows, out = [], [], dict(source=SOURCE, oxidiser=oxidiser, fuel=fuel, factor=None, total=None, equivalent=None, blast=None, fragment=None, spill=None, decides=None)

    def add(key, name, need, have, why, guide=False, what=""):
        """guide: the standard gives no distance for this amount, `need` is what its table shows for more."""
        st = "not checked" if guide or need is None or have is None else "ok" if have >= need else "fail"
        rows.append(dict(key=key, name=name, need=need, have=have, status=st, rule=why))
        close = guide and need is not None and have is not None and have < need
        rows[-1].update(guide=guide, close=close)
        if close:
            flags.append(f"WARNING {name}: {have:g} m is closer than the {need:.0f} m of the standard's table for {what}. The authority may set another distance, but this one is not safe by the table")
        if st == "fail":
            flags.append(f"DISTANCE {name}: {have:.0f} m is less than the {need:.0f} m of the table")
        elif have is None:
            flags.append(f"NOT CHECKED {name}: no distance is entered")

    lox = oxidiser == "LOX"
    f = EQUIVALENT.get(str(fuel).upper()) if lox else None
    if not lox:
        flags.append(f"NOT CHECKED: the table covers liquid oxygen only, so no distance is given for {oxidiser}")
    elif f is None:
        flags.append(f"NOT CHECKED: the table has no explosive equivalent for {fuel}")
    gone = [n for n, v in (("oxygen", s.ox_mass), ("fuel", s.fuel_mass)) if v is None]
    if gone:
        flags.append("NOT CHECKED: the mass of " + " and of ".join(gone) + " on the stand is not entered. Count everything in the tanks and lines, more than one burn takes")
    build = road = store = None
    small = False
    if f is not None and not gone:
        total = s.ox_mass + s.fuel_mass
        W = f * total / LB
        b = blast(W)
        frag = next((d for lim, d in FRAGMENT if W <= lim), 0.0) if s.fragments else None
        build = max(b, frag or 0.0) * FT
        road, store = ROAD * build, (9.0 if s.barricade else 18.0) * W ** (1 / 3) * FT
        out.update(factor=f, total=total, equivalent=W * LB, blast=b * FT, fragment=None if not frag else frag * FT)
        small = W <= GUIDE_LB
        if small:
            out["decides"] = AUTHORITY
            flags.append(f"NOT CHECKED: {W * LB:.1f} kg of explosive equivalent is not above 45 kg (100 lb). For such amounts the standard gives no distance: it has to be set for this site by {AUTHORITY} "
                         "(Table 7-2 note f, Table 7-3 note e). The table values are shown as a guide")
        if not s.fragments:
            flags.append("Fragments are left out, which the standard allows only for propellants held by thin casings or by none. A pressurised tank or a chamber does throw fragments")
        if str(fuel).upper() in ("METHANE", "CH4"):
            flags.append("The factor for methane is that of hydrocarbons in general. Large tests with oxygen and methane are recent and are not in this standard")
    why = "blast" if not s.fragments else "the larger of blast and fragments"
    add("people", "people without shelter and buildings in use", build, s.people, why, small, "blast" if not s.fragments else "fragments and blast up to 45 kg of equivalent")
    add("road", "public road or path", road, s.road, "60 % of the distance to buildings", small, "fragments and blast at a public road")
    add("store", "next stand or propellant store", store, s.store, ("9" if s.barricade else "18") + " W^(1/3) ft, against an explosion passed on by blast. People at this distance can be badly hurt", small, "an explosion passed on to the next store")
    if lox and s.ox_mass is not None:
        need, given = lox_store(s.ox_mass), [x for x in (s.people, s.road, s.store) if x is not None]
        near = min(given, default=None)
        if len(given) < 3 and near is not None and near >= need:
            near = None                                         # one of the three is blank, so the nearest is not known
        few = s.ox_mass / LB <= STORE_LB
        if few:
            flags.append(f"NOT CHECKED: {s.ox_mass:g} kg of oxygen is out of range of the storage table, which holds for more than one 55 gal drum or 227 kg (500 lb) cylinder (Table 7-1 note e). "
                         f"How a smaller amount is stored is for {AUTHORITY} to say")
        add("lox", "oxygen alone, to buildings, roads and fuel", need, near, "Table 7-1, for storage with the fuel elsewhere. Needs all three distances", few, "stored liquid oxygen, whose smallest entry is 45 kg")
    if s.spill is None:
        flags.append("NOT CHECKED: no oxygen spill is entered")
    elif lox:
        out["spill"] = dict(mass=s.spill, **spill(s.spill, s.T_air, s.p_air))
        if s.ox_mass is not None and s.spill < s.ox_mass:
            flags.append(f"The spill is {s.spill:g} kg of the {s.ox_mass:g} kg on the stand")
        flags.append("NOT CHECKED: where the cloud goes. Cold oxygen stays low and drifts with the wind, so the enriched air can reach further than the even mixture shown. A dispersion study is needed for a large spill")
    flags.append("Not covered: heat from a fire, the burst of gas bottles and pressurant tanks, noise, toxic products. The edition used is of 1992 and 1996, so the rules in force at the site come first")
    verdict = "fail" if any(r["status"] == "fail" for r in rows) else "not checked" if any(r["status"] == "not checked" for r in rows) else "ok"
    return dict(out, rows=rows, verdict=verdict, checks=_checks(s, out, rows), flags=flags)


def _checks(s, out, rows):
    """Against distances printed elsewhere in the standard, scaled with the cube root of the mass, and the oxygen balance of the mixed air."""
    c = []
    if out["equivalent"] is not None and out["equivalent"] / LB <= 1e5:
        W = out["equivalent"] / LB
        store = next(x for x in rows if x["key"] == "store")["need"]
        for name, sim, lb, ft in (("Blast distance to buildings", out["blast"], 5e4, 1475.0), ("Distance to the next store", store, 1e4, 195.0 if s.barricade else 390.0)):
            hand = ft * FT * (W / lb) ** (1 / 3)
            c.append(dict(quantity=name, sim=sim, hand=hand, unit="m", ratio=hand / sim, method=f"printed distance at {lb:g} lb, {ft:g} ft (Table {'7-3' if lb > 2e4 else '7-5'}), scaled with the cube root of the mass"))
    if out["spill"]:
        q = out["spill"]
        n = q["mass"] / 31.998e-3
        gas = n * 8.314462 * s.T_air / s.p_air
        vol = 2 / 3 * math.pi * q["radius"] ** 3
        c.append(dict(quantity="Gas from the spill", sim=q["gas"], hand=gas, unit="m3", ratio=gas / q["gas"], method="ideal gas"))
        x = (gas + O2_AIR * (vol - gas)) / vol
        c.append(dict(quantity="Oxygen in the mixed air", sim=O2_LIMIT, hand=x, unit="", ratio=x / O2_LIMIT, method="oxygen balance in the half ball"))
    return c
