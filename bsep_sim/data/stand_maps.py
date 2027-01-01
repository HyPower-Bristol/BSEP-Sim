# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Canonical quantity -> AEL J1 stand channel ID.

Evidence: channel IDs, names, units and channel groups as recorded in all 30 J1
files of the R2S-25 campaign (data/h5_index/*.json, location "J1"); each entry
lists the recorded channel name. Team "experiment" channels (PTX1xx, TCX1xx) are
not stand channels: they are mapped per test from each team's documentation.

This map says which channel a quantity comes from, nothing about its accuracy:
the J1 instrument configuration is redacted in every J1 file.
"""

J1 = {
    # quantity: (channel id, recorded name, recorded units)
    "thrust_axial": ("LC190", "LC190 Thrust", "N"),
    # LC191-196 are absent from some R2S-26 J1 files (Swansea 20260709-104..106): optional
    "force_x": ("LC191", "LC191 Force X", "N"),
    "force_y": ("LC192", "LC192 Force Y", "N"),
    "force_z": ("LC193", "LC193 Force Z", "N"),
    "moment_x": ("LC194", "LC194 Moment X", "Nm"),
    "moment_y": ("LC195", "LC195 Moment Y", "Nm"),
    "moment_z": ("LC196", "LC196 Moment Z", "Nm"),
    # p_baro ("Barometric Pressure", bar(a)) is present in all 30 J1 files but reads
    # exactly 0.0 throughout, so it is not a measurement and is deliberately unmapped.
    "mdot_ipa": ("M730", "M730 IPA Massflow", "kg/s"),
    "rho_ipa": ("DT730", "DT730 IPA Density", "kg/m3"),
    "p_ipa_tank": ("PT730", "PT730 IPA Tank", "bar(g)"),
    "p_ipa_delivery": ("PT732", "PT732 IPA Delivery", "bar(g)"),
    "T_ipa_delivery": ("TC732", "TC732 IPA Delivery", "degC"),
    "mdot_lox": ("M801", "M801 LOX Massflow", "kg/s"),
    "rho_lox": ("DT801", "DT801 LOX Density", "kg/m3"),
    "p_lox_run_tank": ("PT803", "PT803 LOX Run Tank", "bar(g)"),
    "p_lox_delivery": ("PT815", "PT815 LOX Delivery", "bar(g)"),
    "T_lox_delivery": ("TC815", "TC815 LOX Delivery", "degC"),
    "mdot_n2o": ("M850", "M850 N2O Massflow", "kg/s"),
    "rho_n2o": ("DT850", "DT850 N2O Density", "kg/m3"),
    "p_n2o_delivery": ("PT852", "PT852 N2O Delivery", "bar(g)"),
    "T_n2o_delivery": ("TC852", "TC852 N2O Delivery", "degC"),
    "p_water_supply": ("PT140", "PT140 Water Supply", "bar(g)"),
    "T_water_supply": ("TC140", "TC140 Water Supply", "degC"),
    "T_water_return": ("TC141", "TC141 Water Return", "degC"),
}

# Evidence: all 17 J2 files of the R2S-25 campaign (location "J2"), same method as J1.
J2 = {
    "thrust_axial": ("LC600", "LC600 Thrust", "N"),
    "mdot_ipa": ("M730", "M730 IPA Massflow", "kg/s"),
    "rho_ipa": ("DT730", "DT730 IPA Density", "kg/m3"),
    "p_ipa_tank": ("PT730", "PT730 IPA Tank", "bar(g)"),
    "p_ipa_delivery": ("PT732", "PT732 IPA Delivery", "bar(g)"),
    "T_ipa_delivery": ("TC732", "TC732 IPA Delivery", "degC"),
    "mdot_n2o": ("M850", "M850 N2O Massflow", "kg/s"),
    "rho_n2o": ("DT850", "DT850 N2O Density", "kg/m3"),
    "p_n2o_tank": ("PT850", "PT850 N2O Tank", "bar(g)"),
    "p_n2o_delivery": ("PT852", "PT852 N2O Delivery", "bar(g)"),
    "T_n2o_delivery": ("TC852", "TC852 N2O Delivery", "degC"),
}

STANDS = {"J1": J1, "J2": J2}


def fire_channels(location=None, oxidizer="LOX") -> dict[str, str]:
    """Channels that the stand itself records in a fire: name in engine.offdesign.Measured -> channel id. location: the one in the file, J1 when it is not
    a stand above. N2O has its own flowmeter and delivery sensors, and J1 files hold the idle LOx ones as well."""
    stand, ox = STANDS.get(str(location or "").strip('" '), J1), "n2o" if oxidizer == "N2O" else "lox"
    want = dict(mdot_ox=f"mdot_{ox}", mdot_fuel="mdot_ipa", thrust="thrust_axial", p_fuel_delivery="p_ipa_delivery", p_ox_delivery=f"p_{ox}_delivery",
                T_fuel_delivery="T_ipa_delivery", T_ox_delivery=f"T_{ox}_delivery")
    return {k: stand[q][0] for k, q in want.items() if q in stand}


def check(f, stand=J1) -> dict[str, str]:
    """Compare a file against the stand map. Returns quantity -> problem for every
    mapped channel that is absent or whose recorded name/units differ."""
    problems = {}
    ids = set(f.channel_ids)
    for q, (cid, name, units) in stand.items():
        if cid not in ids:
            problems[q] = "absent"
            continue
        i = f.info(cid)
        if i["name"] != name or i["units"] != units:
            problems[q] = f"recorded as {i['name']!r} [{i['units']}]"
    return problems
