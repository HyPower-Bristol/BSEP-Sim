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
    types: tuple = ()      # injector.type values this element is an example of


RECORDS = (
    EtaRecord("20100034924", "p.12-13 (Figs 20-22)", "LOx/LCH4", "40-element ox-centred swirl coax, large fuel gap",
              True, True, False, (18.0, 26.0), 90.0, 91.0, "text",
              "fuel film coolant included. Pc/MR not given for these tests. L' 21 and 25 in", ("single_swirl",)),
    EtaRecord("20100034924", "p.12-13 (Figs 20-22)", "LOx/LCH4", "40-element ox-centred swirl coax, reduced fuel gap",
              True, True, False, (18.0, 26.0), 95.0, 96.0, "text",
              "gap reduction raised c* ~5 points. Fuel gap values not given. Vaporisation limited", ("single_swirl",)),
    EtaRecord("20130014167", "abstract", "LOx/RP-1", "existing MSFC swirl-coax injector (topology not stated)",
              False, True, False, None, 95.0, 97.0, "abstract", "abstract only. Pc not stated"),
    EtaRecord("19840003250", "Table XVIII (PDF 207), 12 rows", "LOx/ethanol", "45-element PAT platelet (fuel vortex centre)",
              False, False, True, (13.4, 27.3), 94.2, 100.3, "table",
              "column printed 'eta_comb'. Definition not stated in the pages read. 0-17 % fuel film. 100.3 as printed. "
              "Water-cooled calorimeter chamber, L' 8.7 in"),
    EtaRecord("19840003250", "Table XIII (PDF 160), ERE column", "LOx/ethanol", "40-element OFO triplet (EDM)",
              False, False, True, (13.9, 27.0), 91.8, 100.8, "table",
              "energy release efficiency (thrust-based; distinct from c* efficiency); 24 rows, 0-14.6 % film; 100.8 is a film-off row (test 159)",
              ("unlike_triplet",)),
    EtaRecord("20100034924", "Table I case 4", "LOx/GCH4", "single-element swirl coax, flush, LOx swirled",
              False, True, False, (70.1, 70.1), 98.4, 98.4, "table", "gaseous fuel. No heat-loss correction, authors call >98 % suspect",
              ("single_swirl",)),
    EtaRecord("20100034924", "Table I cases 1 to 3, 9 to 12", "LOx/GCH4", "single-element shear coax, flush and recessed",
              False, False, False, (20.1, 82.7), 94.1, 97.1, "table",
              "gaseous fuel. One element in a 1 in chamber. No heat-loss correction. Recess of 0.225 in gave about 3 points",
              ("shear_coax",)),
    EtaRecord("20100034924", "p. 11", "LOx/LCH4", "like-on-like doublet, multi-element", False, False, False, None, 95.6, 95.6,
              "text", "one value. Pc, mixture ratio and chamber length not given in the pages read", ("like_doublet",)),
    EtaRecord("19800004908", "Table III (PDF 12), 7 rows", "LOx/RP-1", "37-element O-F-O unlike triplet", False, False, False,
              (41.4, 41.4), 99.1, 100.4, "table", "chamber length 25 to 43 cm. Measured to about 0.5 points", ("unlike_triplet",)),
    EtaRecord("19800004908", "Table III (PDF 12), 5 rows", "LOx/RP-1", "37-element like-on-like doublet", False, False, False,
              (41.4, 41.4), 93.4, 95.7, "table", "chamber length 36 to 57 cm. Limited by mixing. Measured to about 0.5 points",
              ("like_doublet",)),
    EtaRecord("19800004908", "Table III (PDF 12), 2 rows", "LOx/LNG", "37-element like-on-like doublet", False, False, False,
              (41.4, 41.4), 89.4, 91.0, "table", "chamber length 22 and 34 cm. Limited by mixing. Measured to about 0.5 points",
              ("like_doublet",)),
    EtaRecord("20030067582", "p. 2, 3 and 8", "LOx/LH2", "ox-centred liquid-liquid coaxial pintle, 7 configurations",
              False, False, False, (12.8, 12.8), 83.0, 95.0, "text",
              "hydrogen fuel. Which configuration gave which value was not read", ("pintle",)),
)


def select(ox_centred_liqliq=None, swirl_coax=None, alcohol=None, bases=("table", "text", "abstract")):
    out = [r for r in RECORDS
           if (ox_centred_liqliq is None or r.ox_centred_liqliq == ox_centred_liqliq)
           and (swirl_coax is None or r.swirl_coax == swirl_coax)
           and (alcohol is None or r.alcohol == alcohol) and r.basis in bases]
    return out


def for_type(kind):
    """Records of the same element type as injector.type `kind`. Empty when no held source has one."""
    return [r for r in RECORDS if kind in r.types]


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
