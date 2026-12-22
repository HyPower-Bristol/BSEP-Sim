# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Wall materials of a nozzle extension that are no chamber liner: C-103, Ti-6Al-4V, ATJ-S graphite, 2-D carbon-carbon.

Same Material and Prop objects and the same rules as bsep_sim.materials.registry (one table per property, source and page per
row, nothing substituted). They stay out of registry.NAMES so that they are not offered as regeneratively cooled liners.
Extra properties: emissivity [-] (total) and ucs [MPa], the compressive strength of the two brittle materials.
Tables, sources and gaps: docs/sources/materials-extension.md. UNVALIDATED for any extension: no test of one is held.
"""
from __future__ import annotations

from dataclasses import dataclass

from bsep_sim.materials.registry import Material, _prop, _rows, _strain_from_cte


@dataclass
class ExtensionMaterial(Material):
    brittle: bool = False          # checked against ultimate strengths, no yield


_ATJ = "ATJ graphite (1720 kg/m3): no ATJ-S curve held"
_T300 = "T-300 carbon-carbon panel of NASA TM-4787: not measured on the plate whose strength is used"
_GRAPHITIC = "graphitic materials in general (NASA TM-4787 fit)"
_CARRY = "above the last test: value carried to 2200 K as a lower bound, NASA SP-8115 p.50 (strength improves with temperature)"
_SP8115 = "3500 F, lower end of the range to which carbon structural properties improve (NASA SP-8115 p.50); oxidation is not checked"


def _c103():
    fn, c = "c103_wrought_recrystallised_Materion2024.csv", "wrought C-103 sheet, recrystallised"
    p = {"k": _prop("k", "W/(m K)", fn, "thermal_conductivity", condition=c),
         "rho": _prop("rho", "kg/m3", fn, "density", condition=c),
         "cp": _prop("cp", "J/(kg K)", fn, "specific_heat", condition=c, how="single value", note="373 K value used at every temperature"),
         "E": _prop("E", "GPa", fn, "E", condition=c),
         "thermal_strain": _strain_from_cte(fn, "CTE_mean", scale=1e-6, T_ref=293.15, condition=c),
         "yield": _prop("yield", "MPa", fn, "yield_0.2", condition=c, note="two temperatures"),
         "uts": _prop("uts", "MPa", fn, "UTS", condition=c, note="two temperatures"),
         "emissivity": _prop("emissivity", "-", fn, "emissivity", condition="bare, smooth, not oxidised",
                             note="silicide coated: 0.70 at 1073 K, 0.82 at 1473 K")}
    return ExtensionMaterial("C103", "niobium alloy C-103 (Nb-10Hf-1Ti), recrystallised sheet, bare", p, T_melt=2623.0,
                             T_melt_kind="melting point (Materion)", T_wg_limit=p["yield"].span[1],
                             T_wg_limit_basis="end of the held strength data; an oxidation coating is needed in service and is not checked")


def _ti64():
    fn, c = "ti6al4v_wrought_annealed_NASA1972.csv", "annealed Ti-6Al-4V sheet up to 0.1875 in"
    p = {"k": _prop("k", "W/(m K)", fn, "thermal_conductivity", condition="annealed bar"),
         "rho": _prop("rho", "kg/m3", fn, "density", condition=c),
         "cp": _prop("cp", "J/(kg K)", fn, "specific_heat", condition=c),
         "E": _prop("E", "GPa", fn, "E", condition=c),
         "nu": _prop("nu", "-", fn, "poisson_ratio", condition=c, how="single value"),
         "thermal_strain": _strain_from_cte(fn, "CTE_mean", scale=1e-6, T_ref=273.15, condition=c),
         "yield": _prop("yield", "MPa", fn, "yield_0.2", condition=c),
         "uts": _prop("uts", "MPa", fn, "UTS", condition=c)}
    return ExtensionMaterial("Ti6Al4V", "titanium Ti-6Al-4V, annealed sheet", p, T_melt=1894.0, T_melt_kind="start of the melting range",
                             T_wg_limit=p["yield"].span[1], T_wg_limit_basis="end of the held strength data (1000 F)")


def _carried(fn, prop):
    return [(T, v) for T, v, _ in _rows(fn, prop + "_carried")]


def _graphite():
    fn, c = "graphite_atjs_MDAC1973_GE1972.csv", "ATJ-S graphite, across grain"
    p = {"k": _prop("k", "W/(m K)", fn, "thermal_conductivity_ATJ", condition="ATJ, across grain", borrowed=_ATJ),
         "rho": _prop("rho", "kg/m3", fn, "density", condition="ATJ-S"),
         "cp": _prop("cp", "J/(kg K)", fn, "specific_heat", condition=_GRAPHITIC, borrowed=_GRAPHITIC),
         "E": _prop("E", "GPa", fn, "E", condition=c, extra=_carried(fn, "E"), note=_CARRY),
         "nu": _prop("nu", "-", fn, "poisson_ratio", condition="ATJ-S", how="single value"),
         "thermal_strain": _prop("thermal_strain", "strain", fn, "thermal_strain_ATJ", condition="ATJ, with grain", borrowed=_ATJ, T_ref=300.0),
         "uts": _prop("uts", "MPa", fn, "UTS", condition=c, extra=_carried(fn, "UTS"), note=_CARRY),
         "ucs": _prop("ucs", "MPa", fn, "UCS", condition="ATJ-S, 45 degrees to the grain", extra=_carried(fn, "UCS"), note=_CARRY)}
    return ExtensionMaterial("Graphite_ATJS", "moulded graphite ATJ-S", p, T_wg_limit=p["uts"].span[1], T_wg_limit_basis=_SP8115, brittle=True)


def _carbon_carbon():
    fn, c = "carbon_carbon_2d_fabric_ADA257459_TM4787.csv", "2-D woven carbon-carbon plate, fill direction"
    p = {"k": _prop("k", "W/(m K)", fn, "thermal_conductivity_T300", condition="T-300 panel, through the thickness", borrowed=_T300),
         "rho": _prop("rho", "kg/m3", fn, "density", condition=c),
         "cp": _prop("cp", "J/(kg K)", fn, "specific_heat", condition=_GRAPHITIC, borrowed=_GRAPHITIC),
         "E": _prop("E", "GPa", fn, "E", condition=c, extra=_carried(fn, "E"), note=_CARRY),
         "nu": _prop("nu", "-", fn, "poisson_ratio", condition=c, how="single value"),
         "thermal_strain": _strain_from_cte(fn, "CTE_inplane_T300", scale=1e-6, T_ref=294.0, condition="T-300 carbon-carbon, in plane",
                                            borrowed=_T300, how="single value", note="811 to 1366 K coefficient used from room temperature"),
         "uts": _prop("uts", "MPa", fn, "UTS", condition=c, extra=_carried(fn, "UTS"), note=_CARRY),
         "ucs": _prop("ucs", "MPa", fn, "UCS", condition=c, extra=_carried(fn, "UCS"), note=_CARRY),
         "emissivity": _prop("emissivity", "-", fn, "emissivity", condition="uncoated carbon-carbon, total normal, 1350 to 2150 K",
                             how="single value")}
    return ExtensionMaterial("CarbonCarbon", "2-D woven carbon-carbon, uncoated", p, T_wg_limit=p["uts"].span[1], T_wg_limit_basis=_SP8115,
                             brittle=True)


_BUILD = {"C103": _c103, "Ti6Al4V": _ti64, "Graphite_ATJS": _graphite, "CarbonCarbon": _carbon_carbon}
NAMES = tuple(_BUILD)
_CACHE = {}


def get(name: str) -> ExtensionMaterial:
    if name not in _BUILD:
        raise ValueError(f"unknown extension material {name!r}; one of {NAMES}")
    if name not in _CACHE:
        _CACHE[name] = _BUILD[name]()
    return _CACHE[name]
