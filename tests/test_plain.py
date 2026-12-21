# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
from bsep_sim.plain import plain
from bsep_sim.server.jsonio import clean


def test_plain_keeps_meaning_and_acronyms():
    s = plain("STRUCTURES: LCF life not assessed: tensile wrought_Haynes_plate has no reduction of area")
    assert s == "Structures: LCF life not assessed: tensile wrought plate (Haynes) has no reduction of area"
    assert plain("PDMS on: uniform silica layer is an ASSUMPTION (UNVALIDATED, grows)") == "PDMS on: uniform silica layer is an assumption (unvalidated, grows)"
    assert plain("POSITIVITY_FIX_3_CELL_UPDATES") == "Positivity fix 3 cell updates"


def test_a_designs_own_words_are_not_changed():
    d = clean(dict(flags=["FEED: short"], config=dict(source="MY NOTE", notes=["FEED"])))
    assert d == dict(flags=["Feed: short"], config=dict(source="MY NOTE", notes=["FEED"]))
