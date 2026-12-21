# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""CoolProp fluid names of the propellants and coolants (docs/models/propellants.md).

RP1 is a SURROGATE: n-dodecane (CoolProp, Lemmon & Huber 2004 EOS, Huber et al. 2004 transport), the usual single-component
stand-in for kerosene in regen-cooling work; real RP-1 properties differ and no held data bound the difference
(UNVALIDATED). Methane: Setzmann & Wagner 1991 EOS, Friend et al. 1989 / Quinones-Cisneros transport (CoolProp).
"""
COOLPROP = {"WATER": "Water", "ETHANOL": "Ethanol", "METHANE": "Methane", "RP1": "n-Dodecane", "N2O": "NitrousOxide",
            "N2": "Nitrogen"}
FUEL_COOLANTS = ("IPA", "ETHANOL", "METHANE", "RP1")
