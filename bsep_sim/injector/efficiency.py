# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Literature c* efficiency of swirl-coax and LOx/alcohol injectors: measured/reported ranges with sources. NO MODEL.

There is no first-principles or validated correlation for eta_c* of an ox-centred liquid/liquid swirl-coax element
(Hulka and Jones 2010 needed droplet-size x0.17 and atomisation-length x0.2 on the ROCCID/CICM model to match
their own data), and none is fitted here. This module only stores what held sources report, with locators, so a
design study can carry a cited range. Percentages are as printed. See docs/models/injector-swirl.md for the
evidence table, the definitions caveat (heat-loss correction, film flow, Cd) and the swirl-coax statement.

Records marked table were read from page images (data/extracted/injector/*, data/extracted/hotgas/*); text and abstract
are statements without tabulated points.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EtaRecord:
    source: str            # NTRS id
    locator: str           # page / table
    propellants: str
    element: str
    ox_centred_liqliq: bool
    swirl_coax: bool
    alcohol: bool
    pc_bar: tuple          # (low, high) or None
    eta_low: float         # percent
    eta_high: float
    basis: str             # table / text / abstract
    caveat: str


RECORDS = (
    EtaRecord("20100034924", "p.12-13 (Figs 20-22)", "LOx/LCH4", "40-element ox-centred swirl coax, large fuel gap",
              True, True, False, (18.0, 26.0), 90.0, 91.0, "text",
              "fuel film coolant included; Pc/MR not given for these tests; L' 21 and 25 in"),
    EtaRecord("20100034924", "p.12-13 (Figs 20-22)", "LOx/LCH4", "40-element ox-centred swirl coax, reduced fuel gap",
              True, True, False, (18.0, 26.0), 95.0, 96.0, "text",
              "gap reduction raised c* ~5 points; fuel gap values not given; vaporisation limited"),
    EtaRecord("20130014167", "abstract", "LOx/RP-1", "existing MSFC swirl-coax injector (topology not stated)",
              False, True, False, None, 95.0, 97.0, "abstract", "abstract only; Pc not stated"),
    EtaRecord("19840003250", "Table XVIII (PDF 207), 12 rows", "LOx/ethanol", "45-element PAT platelet (fuel vortex centre)",
              False, False, True, (13.4, 27.3), 94.2, 100.3, "table",
              "column printed 'eta_comb'; definition not stated in the pages read; 0-17 % fuel film; 100.3 as printed; "
              "water-cooled calorimeter chamber, L' 8.7 in"),
    EtaRecord("19840003250", "Table XIII (PDF 160), ERE column", "LOx/ethanol", "40-element OFO triplet (EDM)",
              False, False, True, (13.9, 27.0), 91.8, 100.8, "table",
              "energy release efficiency (thrust-based; distinct from c* efficiency); 24 rows, 0-14.6 % film; 100.8 is a film-off row (test 159)"),
    EtaRecord("20100034924", "Table I case 4", "LOx/GCH4", "single-element swirl coax, flush, LOx swirled",
              False, True, False, (70.1, 70.1), 98.4, 98.4, "table", "gaseous fuel; no heat-loss correction, authors call >98 % suspect"),
)


def select(ox_centred_liqliq=None, swirl_coax=None, alcohol=None, bases=("table", "text", "abstract")):
    out = [r for r in RECORDS
           if (ox_centred_liqliq is None or r.ox_centred_liqliq == ox_centred_liqliq)
           and (swirl_coax is None or r.swirl_coax == swirl_coax)
           and (alcohol is None or r.alcohol == alcohol) and r.basis in bases]
    return out


def literature_range(records):
    """(min, max, records) of reported eta_c* [percent] over the selected records; raises if none."""
    if not records:
        raise ValueError("no records selected")
    return min(r.eta_low for r in records), max(r.eta_high for r in records), tuple(records)


def swirl_coax_statement():
    """Cited eta_c* range for a well-designed LOx/liquid-hydrocarbon swirl-coax element (fraction, not percent).

    Built only from liquid-fuel swirl-coax records (ox-centred LOx/LCH4 40-element: 90-96 %; LOx/RP-1 MSFC swirl coax:
    95-97 %). LOx/alcohol evidence (Aerojet platelet/triplet, 94-100 %) is not swirl coax and is reported separately.
    UNVALIDATED for LOx/IPA ox-centred bi-swirl: no source has IPA or ox-centred alcohol data above ~27 bar.
    """
    swirl_liq = [r for r in RECORDS if r.swirl_coax and r.basis in ("text", "abstract", "table")
                 and r.propellants in ("LOx/LCH4", "LOx/RP-1")]
    lo, hi, recs = literature_range(swirl_liq)
    alc = literature_range([r for r in RECORDS if r.alcohol and r.basis == "table"])
    return dict(swirl_coax_liquid_fuel=(lo / 100.0, hi / 100.0), swirl_records=recs,
                lox_alcohol_other_injectors=(alc[0] / 100.0, alc[1] / 100.0), alcohol_records=alc[2],
                status="UNVALIDATED for LOx/IPA ox-centred bi-swirl above ~27 bar")
