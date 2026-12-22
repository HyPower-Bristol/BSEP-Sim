# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Liner thermal conductivity by named material CONDITION (conditions are never blended).

IN718 uses bsep_sim.materials.in718 (Sweet 1987). Every other entry reads one conductivity series from one source
table in data/extracted/materials/ (sources, spans and caveats in docs/sources/materials-liners.md). Between table
points k is linear in T; outside the tabulated span the end value is held and the call is counted as extrapolated,
so the caller can flag it. Room-temperature-only conditions therefore return a constant k at every T and are
always extrapolated above room temperature.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from bsep_sim.fastinterp import interp as _interp
from bsep_sim.materials import in718

_DIR = Path(__file__).resolve().parents[2] / "data" / "extracted" / "materials"

# name: (csv file, conductivity property label, description incl. condition and span[, source substring filter])
TABLES = {
    "IN718_wrought_Haynes": ("in718_wrought_Haynes_H3055D.csv", "thermal_conductivity",
                             "wrought IN718, Haynes H-3055D p.3 metric column, vendor typical, heat treatment not stated "
                             "(298-1273 K)"),
    "AlSi10Mg_LPBF_asbuilt_0deg": ("alsi10mg_lpbf_asbuilt_Kim2021.csv", "thermal_conductivity_polar0deg",
                                   "LPBF AlSi10Mg as-built, 0 deg build angle, Kim 2021 (298-473 K)"),
    "AlSi10Mg_LPBF_asbuilt_90deg": ("alsi10mg_lpbf_asbuilt_Kim2021.csv", "thermal_conductivity_polar90deg",
                                    "LPBF AlSi10Mg as-built, 90 deg build angle, Kim 2021 (298-473 K)"),
    "AlSi10Mg_LPBF_annealed500C": ("alsi10mg_lpbf_cycled500C_Yang2018.csv", "thermal_conductivity_X_inplane",
                                   "LPBF AlSi10Mg after a 500 C cycle, in-plane, Yang 2018 (223-773 K)"),
    "AlSi10Mg_LPBF_stressrelief270C_RT": ("alsi10mg_lpbf_stressrelief270C2h_RT_VanCauwenbergh2021.csv",
                                          "thermal_conductivity", "LPBF AlSi10Mg stress-relieved 270 C 2 h, RT only "
                                          "(Wiedemann-Franz), Van Cauwenbergh 2021"),
    "CuCrZr_LPBF_asbuilt_RT": ("cucrzr_lpbf_asbuilt_and_aged_RT_Coatings2026_Metals2021.csv",
                               "thermal_conductivity_AB", "LPBF CuCrZr as-built, RT only (Coatings 2026)"),
    "CuCrZr_LPBF_solution_aged_RT": ("cucrzr_lpbf_asbuilt_and_aged_RT_Coatings2026_Metals2021.csv",
                                     "thermal_conductivity_SAT", "LPBF CuCrZr 980 C solution + 490 C age, RT only"),
    "CuCrZr_LPBF_direct_aged_RT": ("cucrzr_lpbf_asbuilt_and_aged_RT_Coatings2026_Metals2021.csv",
                                   "thermal_conductivity_DAT", "LPBF CuCrZr direct-aged 490 C, RT only"),
    "CuCrZr_wrought_SAA": ("cucrzr_wrought_SAA_Zhang2019_Canillas2024.csv", "thermal_conductivity",
                           "wrought CuCrZr solution-annealed-aged (ITER grade), 293-623 K, secondary"),
    "GRCop42_LPBF_HIP": ("grcop42_lpbf_HIP_Chen2023.csv", "thermal_conductivity",
                         "LPBF GRCop-42 + HIP, Chen 2023 eq. 3 evaluated (298-973 K)"),
    "GRCop84_wrought": ("grcop84_wrought_extruded_Ellis2000_Minneci2021.csv", "thermal_conductivity",
                        "extruded GRCop-84, Ellis 2000 eq. 15 evaluated (296-1173 K)"),
    "Haynes282_wrought_twostepaged": ("haynes282_wrought_twostepaged_H3173F.csv", "thermal_conductivity",
                                      "wrought HAYNES 282 solution annealed + two-step aged, Haynes H-3173F vendor typical "
                                      "(293-1273 K); wrought condition only"),
    "Haynes230_wrought_solutionannealed": ("haynes230_wrought_solutionannealed_H3000.csv", "thermal_conductivity",
                                           "wrought HAYNES 230 solution annealed, Haynes H-3000 vendor typical (293-1273 K); "
                                           "wrought condition only"),
    "OFHC_wrought": ("copper_ofhc_C10100_C10200_wrought.csv", "thermal_conductivity",
                     "wrought OFHC copper, NASA/TM-2005-213566 Fig. 10 read by eye (200-775 K), condition not stated",
                     "NASA/TM-2005-213566"),
    "OFHC_annealed": ("copper_ofhc_annealed_EspositoZabora1975.csv", "thermal_conductivity",
                      "annealed OFHC copper, Esposito and Zabora 1975 (NASA CR-134806) typical curves, 294-807 K"),
    "NARloyZ_wrought_STA": ("narloyz_wrought_STA_EspositoZabora1975.csv", "thermal_conductivity",
                            "NARloy-Z (Cu-3Ag-0.5Zr) solution treated and aged, Esposito and Zabora 1975 (NASA CR-134806) typical "
                            "curves, 294-807 K"),
    "GRCop42_wrought_extruded": ("grcop42_lpbf_HIP_Chen2023.csv", "thermal_conductivity",
                                 "extruded GRCop-42: strength of Gradl 2019 (298-1063 K), conductivity of the LPBF + HIP alloy"),
    "GRCop84_HIP_powder": ("grcop84_lpbf_HIP_Chen2023.csv", "thermal_conductivity_sample84-2 (EOS M290 vendor H)",
                           "GRCop-84 powder consolidated by HIP: strength of Ellis 2002 (293-1073 K), conductivity of the LPBF + HIP alloy, "
                           "the lower of two samples"),
    "AlSi10Mg_LPBF_stressrelief350C": ("alsi10mg_lpbf_cycled500C_Yang2018.csv", "thermal_conductivity_X_inplane",
                                       "LPBF AlSi10Mg stress-relieved 350 C 2 h: strength of Materials 2022 (293-723 K), conductivity of the "
                                       "alloy after a 500 C cycle"),
}
LINERS = ("IN718", *TABLES)


def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


@dataclass
class Liner:
    name: str
    description: str
    T: np.ndarray
    k: np.ndarray
    extrapolated_calls: int = field(default=0)

    @property
    def T_range(self):
        return float(self.T[0]), float(self.T[-1])

    def conductivity(self, T):
        if self.name == "IN718":
            lo, hi = self.T_range
            if not lo <= T <= hi:
                self.extrapolated_calls += 1
            return in718.conductivity(min(max(T, lo), hi))
        if not self.T[0] <= T <= self.T[-1]:
            self.extrapolated_calls += 1
        return float(_interp(T, self.T, self.k))


def get(name: str) -> Liner:
    if name == "IN718":
        lo, hi = in718.T_RANGE_C
        T = np.array([lo, hi]) + 273.15
        return Liner(name, "wrought aged IN718, Sweet et al. 1987 (298-993 K)", T, np.full(2, np.nan))
    if name not in TABLES:
        raise ValueError(f"unknown liner {name!r}; one of {LINERS}")
    fn, prop, desc, *src = TABLES[name]
    rows = []
    with open(_DIR / fn, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(l for l in f if not l.startswith("#")):
            T, v = _num(r["T_K"]), _num(r["value"])
            if src and src[0] not in r["source"] + r["page_or_table"]:
                continue
            if r["property"] == prop and T is not None and v is not None:
                rows.append((T, v))
    if not rows:
        raise ValueError(f"{fn}: no numeric {prop} rows")
    rows.sort()
    T, k = map(np.array, zip(*rows))
    if len(set(T)) != len(T):
        raise ValueError(f"{fn}: duplicate temperatures in {prop}; pick a single series")
    return Liner(name, desc, T, k)


# --- IN718 specific heat and density for transient conduction --------------------------------------------------
# Agazhanov, Samoshkin & Kozlovskii, J. Phys.: Conf. Ser. 1382 (2019) 012175, Table 2: 'recommended' values, bar
# IN718 (heat treatment not stated), DSC, stated error 2-3 %. No values printed at 800-1100 K (solid-state
# transformation region): c_p is taken linear across that gap and the transformation enthalpy is not included
# (UNVALIDATED there). Outside 298-1400 K the end value is held. Density 8170 kg/m3 (same source, 298 K).
_CP_IN718_T = (298.0, 400.0, 500.0, 600.0, 700.0, 800.0, 1100.0, 1200.0, 1300.0, 1400.0)
_CP_IN718 = (425.0, 447.0, 468.0, 489.0, 510.0, 531.0, 635.0, 635.0, 635.0, 634.0)
_CP_IN718_T_A, _CP_IN718_A = np.array(_CP_IN718_T), np.array(_CP_IN718)
RHO_IN718 = 8170.0
CP_IN718_GAP_K = (800.0, 1100.0)


def in718_cp(T):
    """c_p [J/(kg K)] of IN718 at T [K] (Agazhanov 2019; linear across the 800-1100 K gap)."""
    return float(_interp(T, _CP_IN718_T_A, _CP_IN718_A))


# --- specific heat and density per liner condition (transient conduction) ---------------------------------------
# CuCrZr: no c_p of CuCrZr is held. Proxy: OFHC copper c_p, Chen et al., Mater. Today Commun. 36 (2023) 106665,
# Table 3 (NIST elemental data as quoted; secondary), 298-973 K, end values held outside; density 8900 kg/m3
# (Li & Zinkle 2012; pure Cu). The alloy's c_p differs from pure Cu by a few percent (not quantified here): flagged
# proxy, UNVALIDATED. Other conditions: bsep_sim.materials.registry (a missing c_p or density raises NoData).
RHO_CUCRZR_PROXY = 8900.0
_CU_CSV = _DIR / "copper_ofhc_C10100_C10200_wrought.csv"


def _cu_cp_chen():
    rows = []
    with open(_CU_CSV, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            T, v = _num(r["T_K"]), _num(r["value"])
            if r["property"] == "specific_heat" and "Chen" in r["source"] and T is not None and v is not None:
                if r["unit"] != "J/(g K)":
                    raise ValueError(f"{_CU_CSV.name}: Chen specific_heat unit {r['unit']!r}, expected J/(g K)")
                rows.append((T, v * 1000.0))
    if not rows:
        raise ValueError(f"{_CU_CSV.name}: no Chen specific_heat rows")
    rows.sort()
    return tuple(map(np.array, zip(*rows)))


def thermal_mass(name: str):
    """(cp(T) [J/(kg K)] callable, density [kg/m3]) for a liner condition. IN718 conditions: Agazhanov 2019
    (in718_cp, RHO_IN718). The bare name "CuCrZr": OFHC copper proxy (see above). Every other condition: the registry
    (bsep_sim.materials.registry); a condition without a held c_p or density raises NoData ("no data for cp ...")."""
    if name.startswith("IN718"):
        return in718_cp, RHO_IN718
    if name == "CuCrZr":
        T, cp = _cu_cp_chen()
        return (lambda t: float(np.interp(t, T, cp))), RHO_CUCRZR_PROXY
    from bsep_sim.materials import registry
    m = registry.get(name)
    cp, rho = m.prop("cp"), m.prop("rho")
    return cp.at, float(rho.v[0])
