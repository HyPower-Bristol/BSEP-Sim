# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Material registry: one place that maps a liner CONDITION (the names of bsep_sim.materials.liner.LINERS) to its
property functions, each with its source, condition, how it was read and its temperature span.

Properties (SI): k [W/(m K)], rho [kg/m3], cp [J/(kg K)], E [Pa], nu [-], thermal_strain [-] (free total linear thermal
strain relative to the table's own reference temperature; only differences are used), yield and uts [Pa],
elongation [percent]. Scalars: T_melt (with its kind) and the sourced maximum hot-wall temperature T_wg_limit.

Rules (docs/sources/materials-liners.md): every Prop is one table of one condition read from one CSV in
bsep_sim/tables/materials/ (condition, how read, source in its '#' header and per row). Between points a property is
linear in T; outside its span the END VALUE IS HELD and the call is counted as extrapolated (Material.extrap /
T_used), so the caller can flag it. A property with no held data raises NoData("no data for <prop> for liner <name>"):
nothing is ever substituted from IN718.

A Prop with `borrowed` set comes from a different condition or alloy form than the liner name (the reason is the
string). They are listed by Material.borrowed() and must be shown to the user; remove an entry from BORROWED to
turn the borrowing off (the property is then simply missing).

IN718 is a legacy entry: its structural allowables stay in structures/allowables.py (named conditions chosen by the
config) and are untouched; the Props listed here are read from those same tables for the coverage report only.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field

import numpy as np

from bsep_sim.fastinterp import interp as _interp
from bsep_sim.materials import liner as lm
from bsep_sim.textio import TABLES

_DIR = TABLES / "materials"
ROOM_BAND_K = (283.15, 311.15)       # ASTM E8 room temperature band, as in structures/allowables.py
STRUCTURAL_REQUIRED = ("E", "nu", "thermal_strain", "yield", "uts")
TRANSIENT_REQUIRED = ("rho", "cp")


class NoData(ValueError):
    """A property has no held data for this liner condition."""


@dataclass
class Prop:
    name: str
    unit: str                      # unit of the stored values T/v (SI conversion in Material)
    T: np.ndarray
    v: np.ndarray
    source: str
    condition: str
    how: str                       # table | evaluated | eye | calculated | secondary | proxy | single value
    borrowed: str | None = None    # reason, if from another condition/alloy form
    note: str = ""
    T_ref: float | None = None     # reference temperature of a thermal_strain table

    @property
    def span(self):
        return float(self.T[0]), float(self.T[-1])

    def inside(self, T):
        lo, hi = self.span
        if lo - 1e-9 <= T <= hi + 1e-9:
            return True
        return (ROOM_BAND_K[0] <= T < lo and ROOM_BAND_K[0] <= lo <= ROOM_BAND_K[1]) or \
               (hi < T <= ROOM_BAND_K[1] and ROOM_BAND_K[0] <= hi <= ROOM_BAND_K[1])

    def at(self, T):
        return float(_interp(T, self.T, self.v))


@dataclass
class Material:
    name: str
    description: str
    props: dict
    T_melt: float | None = None
    T_melt_kind: str = ""
    T_wg_limit: float | None = None
    T_wg_limit_basis: str = "no source held: UNVALIDATED"
    T_wg_caution: float | None = None
    oxygen_note: str = ""
    legacy: bool = False
    extrap: dict = field(default_factory=dict)
    T_used: dict = field(default_factory=dict)

    def reset(self):
        self.extrap.clear()
        self.T_used.clear()

    def has(self, p):
        return p in self.props

    def prop(self, p):
        if p not in self.props:
            raise NoData(f"no data for {p} for liner {self.name}")
        return self.props[p]

    def missing(self, required):
        return [p for p in required if p not in self.props]

    def borrowed(self):
        return {p: v.borrowed for p, v in self.props.items() if v.borrowed}

    def value(self, p, T, allow_extrapolation=False):
        """Value of property p at T [K] in the unit of the Prop (use the SI helpers below for structures)."""
        pr = self.prop(p)
        self.T_used[p] = max(self.T_used.get(p, T), T)
        if not pr.inside(T):
            lo, hi = pr.span
            if not allow_extrapolation:
                raise ValueError(f"{p} {self.name}: T = {T:.1f} K outside the held data {lo:.1f}-{hi:.1f} K")
            self.extrap[p] = self.extrap.get(p, 0) + 1
        return pr.at(T)

    # --- SI helpers used by structures/allowables.py -------------------------------------------------------------
    def E(self, T, ae=False):
        return self.value("E", T, ae) * 1e9

    def nu(self, T, ae=False):
        return self.value("nu", T, ae)

    def strain(self, T, ae=False):
        return self.value("thermal_strain", T, ae)

    def alpha_mean(self, T, ae=False):
        """Secant expansion coefficient from the table's reference temperature (local slope within 1 K of it)."""
        pr = self.prop("thermal_strain")
        t0 = pr.T_ref if pr.T_ref is not None else float(pr.T[0])
        if abs(T - t0) < 1.0:
            i = 1 if len(pr.T) > 1 else 0
            j = i - 1 if i else 0
            return float((pr.v[i] - pr.v[j]) / (pr.T[i] - pr.T[j])) if i != j else float("nan")
        return (self.strain(T, ae) - float(np.interp(t0, pr.T, pr.v))) / (T - t0)

    def tensile(self, T, ae=False):
        sy = self.value("yield", T, ae) * 1e6
        su = self.value("uts", T, ae) * 1e6
        el = self.props["elongation"].at(T) if self.has("elongation") else float("nan")   # informational: no screen uses it
        return dict(Su=su, Sy=sy, elong_pct=el, RA_pct=None)

    def yield_range(self):
        return self.prop("yield").span

    def report(self):
        """One row per property: coverage for the docs and the app."""
        rows = []
        for p, pr in self.props.items():
            lo, hi = pr.span
            rows.append(dict(material=self.name, property=p, unit=pr.unit, T_lo=lo, T_hi=hi, n=len(pr.T), how=pr.how,
                             condition=pr.condition, source=pr.source, borrowed=pr.borrowed or ""))
        return rows


# --- CSV reading -----------------------------------------------------------------------------------------------
def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _rows(fn, prop, src=None, page=None, where=None):
    out = []
    with open(_DIR / fn, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(l for l in f if not l.startswith("#")):
            if r["property"] != prop:
                continue
            T, v = _num(r["T_K"]), _num(r["value"])
            if T is None or v is None:
                continue
            if src and src not in r["source"]:
                continue
            if page and page not in r["page_or_table"]:
                continue
            if where and not where(r):
                continue
            out.append((T, v, r))
    return out


def _how(r):
    s = (r["page_or_table"] + " " + r["notes"]).lower()
    for key, h in (("digitised", "eye"), ("evaluated", "evaluated"), ("calculated", "calculated"),
                   ("secondary", "secondary")):
        if key in s:
            return h
    return "table"


def _prop(name, unit, fn, prop, *, scale=1.0, src=None, page=None, where=None, condition, borrowed=None, how=None,
          agg=None, note="", T_ref=None, extra=None):
    rows = _rows(fn, prop, src, page, where)
    if not rows:
        raise ValueError(f"{fn}: no numeric {prop} rows (src={src!r}, page={page!r})")
    acc = {}
    for T, v, r in rows:
        acc.setdefault(T, []).append(v * scale)
    if any(len(x) > 1 for x in acc.values()) and agg != "mean":
        raise ValueError(f"{fn}: duplicate temperatures in {prop}; pick one series or agg='mean'")
    Ts = sorted(acc)
    vs = [float(np.mean(acc[T])) for T in Ts]
    if extra:
        for T, v in extra:
            if T not in acc:
                Ts.append(T), vs.append(v)
        o = np.argsort(Ts)
        Ts, vs = [Ts[i] for i in o], [vs[i] for i in o]
    r0 = rows[0][2]
    return Prop(name, unit, np.array(Ts), np.array(vs), f"{r0['source']}; {r0['page_or_table']}", condition,
                how or _how(r0), borrowed, note + (" (mean of samples at equal T)" if agg == "mean" else ""), T_ref)


def _strain_from_cte(fn, prop, *, scale, T_ref, **kw):
    """thermal_strain from a MEAN-from-T_ref coefficient table: alpha_mean(T) (T - T_ref), with the definitional
    zero at T_ref added."""
    p = _prop("thermal_strain", "-", fn, prop, scale=scale, **kw)
    eps = p.v * (p.T - T_ref)
    T = np.concatenate([[T_ref], p.T[p.T > T_ref]])
    v = np.concatenate([[0.0], eps[p.T > T_ref]])
    p.T, p.v, p.T_ref = T, v, T_ref
    p.unit = "strain"
    p.note = (p.note + f" strain = mean alpha x (T - {T_ref} K); zero at {T_ref} K added by definition").strip()
    return p


# --- the entries ------------------------------------------------------------------------------------------------
def _k_prop(name):
    fn, prop, desc, *src = lm.TABLES[name]
    p = _prop("k", "W/(m K)", fn, prop, where=(lambda r: src[0] in r["source"] + r["page_or_table"]) if src else None,
              condition=desc)
    return p


def _chen_cp(fn, condition, how):
    return _prop("cp", "J/(kg K)", fn, "specific_heat", scale=1000.0, src="Chen", condition=condition, how=how)


def _cu_cp_proxy(condition):
    return _prop("cp", "J/(kg K)", "copper_ofhc_C10100_C10200_wrought.csv", "specific_heat", scale=1000.0, src="Chen",
                 condition=condition, how="proxy",
                 borrowed="OFHC copper c_p (NIST elemental data as quoted by Chen 2023 Table 3), no CuCrZr c_p held",
                 note="alloy c_p differs from pure Cu by a few percent (not quantified): UNVALIDATED")


def _single(name, unit, value, T, source, condition, how="table", borrowed=None, note=""):
    return Prop(name, unit, np.array([T]), np.array([value]), source, condition, how, borrowed, note)


_MIN = "Minneci et al. Int Mater Rev 66 (2021) review (NSF PAR 10234873)"

# Different-condition borrowings that are deliberate, listed here in one place (see module docstring).
BORROWED = {
    "CuCrZr_wrought_SAA": dict(
        thermal_strain="de Groh 2007 (NASA, NTRS 20070026245) cold-drawn as-received Cu-1Cr-0.1Zr rod: the only measured "
                       "CuCrZr expansion held; the SAA condition's own expansion curve is a plot in Zhang 2019 "
                       "(untabulated)",
        nu="Coatings 16:705 (2026) model input 0.34, secondary; the ITER handbook paper states Poisson's ratio is "
           "missing from the CuCrZr database"),
    "GRCop42_wrought_extruded": dict(
        k="LPBF + HIP GRCop-42 (Chen 2023 eq. 3). Extruded GRCop-42 is quoted at 346 W/(m K) at room temperature, 5 % higher",
        cp="LPBF + HIP GRCop-42, calculated by the source from the elements",
        rho="theoretical density of the powder composition",
        thermal_strain="LPBF + HIP GRCop-42 (Chen 2023 eq. 9)",
        E="extruded GRCop-84 (Lerch 2017), which has twice the Cr2Nb in the same copper matrix. No GRCop-42 modulus is held",
        nu="extruded GRCop-84 (Lerch 2017). No GRCop-42 value is held"),
    "GRCop84_HIP_powder": dict(
        k="LPBF + HIP GRCop-84, the lower of the two samples of Chen 2023",
        cp="LPBF + HIP GRCop-84, calculated by the source from the elements",
        rho="theoretical density of the powder composition",
        thermal_strain="extruded GRCop-84 (Ellis and Keller 2000 eq. 22)",
        E="extruded GRCop-84 (Lerch 2017)", nu="extruded GRCop-84 (Lerch 2017)"),
    "AlSi10Mg_LPBF_stressrelief350C": dict(
        k="as-built alloy after one cycle to 500 C (Yang 2018), a softer condition with coarser silicon",
        rho="as-built alloy after one cycle to 500 C (Yang 2018)",
        thermal_strain="as-built alloy after its first thermal cycle (Yang 2018), one mean coefficient from room temperature to 350 C"),
    "NARloyZ_wrought_STA": {},
    "OFHC_annealed": dict(cp="pure copper (NIST elemental data as quoted by Chen 2023). The specific-heat figure of the strength source "
                             "contradicts its own table by 9 %"),
}


def _in718(name):
    from bsep_sim.structures import allowables as al
    L = lm.get(name)
    props = {"k": Prop("k", "W/(m K)", L.T, np.array([L.conductivity(T) for T in L.T]), L.description, L.description,
                       "table", None, "")}
    # Haynes table values are plain; "IN718" (Sweet) evaluates in718.conductivity at its two end temperatures only
    T4 = np.array([al.F2K(f) for f in al._SM_T4_F])
    props["E"] = Prop("E", "GPa", T4, np.array(al._SM_T4_E_MSI) * 6.894757,
                      "Special Metals INCONEL 718 (SMC-045) Table 4", "wrought, SM Table 4 hot-rolled flat aged", "table")
    props["nu"] = Prop("nu", "-", T4, np.array(al._SM_T4_NU), "Special Metals INCONEL 718 Table 4",
                       "wrought, SM Table 4", "table")
    hT, _ = al._haynes()["cte"]
    props["thermal_strain"] = Prop("thermal_strain", "strain", np.array(hT),
                                   np.array([al.thermal_strain(T, True, "wrought_Haynes") for T in hT]),
                                   "Haynes H-3055D p.3 mean expansion", "wrought_Haynes", "table", None, "", al.T_REF_HAY)
    tab = al._haynes()["tensile"]["wrought_Haynes_plate"]
    Tt = np.array([r[0] for r in tab])
    props["yield"] = Prop("yield", "MPa", Tt, np.array([r[2] for r in tab]) / 1e6, "Haynes H-3055D tensile, plate",
                          "wrought_Haynes_plate", "table")
    props["uts"] = Prop("uts", "MPa", Tt, np.array([r[1] for r in tab]) / 1e6, "Haynes H-3055D tensile, plate",
                        "wrought_Haynes_plate", "table")
    props["elongation"] = Prop("elongation", "percent", Tt, np.array([r[3] for r in tab]), "Haynes H-3055D tensile, plate",
                               "wrought_Haynes_plate", "table")
    cpT = np.array(lm._CP_IN718_T)
    props["cp"] = Prop("cp", "J/(kg K)", cpT, np.array(lm._CP_IN718), "Agazhanov 2019 Table 2", "bar IN718, heat treatment "
                       "not stated", "table", None, "no values at 800-1100 K (transformation); linear across the gap")
    props["rho"] = _single("rho", "kg/m3", lm.RHO_IN718, 298.0, "Agazhanov 2019", "bar IN718", note="constant")
    return Material(
        name, L.description, props, T_melt=1533.0, T_melt_kind="solidus (structures/cyclic.py T_SOLIDUS)",
        T_wg_limit=1255.0, T_wg_caution=1033.0,
        T_wg_limit_basis="1255 K end of the held IN718 tensile data; 1033 K caution "
                         "= top of the held IN718 creep/rupture/LCF data (docs/sources/structures/in718-failure-data-2026-12-16.md)",
        oxygen_note="GOX promoted combustion: Inconel 718 burns from 2.8 MPa (400 psia), no burn at 2.1 MPa "
                    "(NTRS 20100021068 Table 3; NTRS 19920013202 Table 2: threshold 6.9 MPa). 0.32 cm rods, GOX; no LOX-wetted chamber data",
        legacy=True)


def _grcop42():
    f42, c = "grcop42_lpbf_HIP_Chen2023.csv", "LPBF GRCop-42 + HIP (Chen 2023)"
    props = {
        "k": _k_prop("GRCop42_LPBF_HIP"),
        "cp": _chen_cp(f42, c, "calculated"),
        "rho": _single("rho", "kg/m3", 8885.0, 293.15, f"{_MIN} Table 5 (extruded GRCop-42, theoretical 8.88-8.89 g/cm3 from "
                       "powder composition)", "theoretical, extruded GRCop-42", "single value",
                       "theoretical density of the extruded alloy, midpoint of the printed range 8880-8890; no LPBF measured density held"),
        "thermal_strain": _prop("thermal_strain", "strain", "grcop42_lpbf_HIP_thermalstrain_Chen2023_eq9.csv", "thermal_strain_ref293K",
                                condition=c, T_ref=293.15),
    }
    props["rho"].borrowed = "extruded GRCop-42 theoretical density (same composition; measured LPBF density not held)"
    return Material("GRCop42_LPBF_HIP", lm.TABLES["GRCop42_LPBF_HIP"][2], props, T_melt=1313.15,
                    T_melt_kind="solidus, CALPHAD computed (Chen 2023 Sec.4.1); no measurement",
                    T_wg_caution=973.15,
                    T_wg_limit_basis="no source held: no LPBF GRCop-42 strength or modulus vs temperature is held; the "
                                     "conductivity data end at 973 K",
                    oxygen_note="Copper alloys are rated low-hazard in GOX promoted combustion (Copper 12200: no burn below "
                                "68.9 MPa, NTRS 20120015993 Table 4; Cu is 'oxygen-compatible' in NASA practice): alloy-family "
                                "note, GRCop itself not in the held tables")


def _grcop84():
    fn, c = "grcop84_wrought_extruded_Ellis2000_Minneci2021.csv", "extruded GRCop-84"
    props = {
        "k": _k_prop("GRCop84_wrought"),
        "cp": _prop("cp", "J/(kg K)", fn, "specific_heat", scale=1000.0, condition=c, how="evaluated"),
        "rho": _prop("rho", "kg/m3", fn, "density", condition=c, how="calculated",
                     note="theoretical 8.81-8.83 g/cm3 from powder composition; measured not available"),
        "thermal_strain": _prop("thermal_strain", "strain", fn, "thermal_expansion_percent", scale=0.01, condition=c,
                                T_ref=299.0, how="evaluated",
                                note="Eq.22 total expansion, reference temperature not stated (about 293 K)"),
        "E": _prop("E", "GPa", "grcop84_wrought_extruded_E_nu_Lerch2017.csv", "E_tensile_1e-4_per_s", agg="mean",
                   condition="extruded GRCop-84, tensile loading modulus at ~1e-4 1/s (rate dependent)"),
        "nu": _prop("nu", "-", "grcop84_wrought_extruded_E_nu_Lerch2017.csv", "poisson_ratio",
                    condition="extruded GRCop-84, 20 C, elastic regime, measured on 2 samples",
                    note="0.40 is high against the 0.34 of pure Cu; stated as measured; one temperature"),
        "yield": _prop("yield", "MPa", fn, "yield_0.2", condition=c, how="secondary"),
        "uts": _prop("uts", "MPa", fn, "UTS", condition=c, how="secondary"),
        "elongation": _prop("elongation", "percent", fn, "elongation", condition=c, how="secondary"),
    }
    props["thermal_strain"].T_ref = 299.0
    return Material("GRCop84_wrought", lm.TABLES["GRCop84_wrought"][2], props, T_melt=1353.15,
                    T_melt_kind="solidus, CALPHAD computed for the GRCop-84 composition (Chen 2023 Sec.4.1); no measurement",
                    T_wg_limit=973.0,
                    T_wg_limit_basis="source-stated: yield strength 100 MPa criterion gives 973 K for GRCop-84 (Ellis & Keller "
                                     "NASA/CR-2000-210055 p.13)",
                    T_wg_caution=973.0,
                    oxygen_note="copper alloy family: see GRCop-42 note")


def _cucrzr(name):
    fnL = "cucrzr_lpbf_asbuilt_and_aged_RT_Coatings2026_Metals2021.csv"
    fnW = "cucrzr_wrought_SAA_Zhang2019_Canillas2024.csv"
    desc = lm.TABLES[name][2]
    props = {"k": _k_prop(name), "cp": _cu_cp_proxy(desc)}
    if name == "CuCrZr_wrought_SAA":
        cw = "wrought ITER-grade CuCrZr, solution annealed + aged (SAA)"
        props["rho"] = _prop("rho", "kg/m3", fnW, "density", condition=cw, how="table",
                             note="Li & Zinkle 2012 Table 1, PH CuCrZr handbook value at RT")
        props["k"] = _prop("k", "W/(m K)", fnW, "thermal_conductivity", src="Canillas", condition=cw, how="secondary")
        props["E"] = _prop("E", "GPa", fnW, "E", page="Eq.(1)", condition=cw, how="evaluated")
        props["yield"] = _prop("yield", "MPa", fnW, "yield_0.2", page="Eq.(3)", condition=cw, how="evaluated")
        props["uts"] = _prop("uts", "MPa", fnW, "UTS", page="Eq.(5)", condition=cw, how="evaluated")
        props["elongation"] = _prop("elongation", "percent", fnW, "elongation_total", src="Canillas", condition=cw,
                                    how="secondary")
        props["thermal_strain"] = _prop("thermal_strain", "strain", "cucrzr_wrought_colddrawn_asreceived_deGroh2007.csv",
                                        "thermal_strain", condition="cold-drawn as-received Cu-1Cr-0.1Zr rod",
                                        borrowed=BORROWED[name]["thermal_strain"], T_ref=293.15,
                                        note="reference temperature not stated in the source; only differences are used")
        props["nu"] = _prop("nu", "-", "cucrzr_poisson_modelinput_Coatings2026.csv", "poisson_ratio",
                            condition="not stated (model input)", borrowed=BORROWED[name]["nu"], how="secondary")
        return Material(name, desc, props, T_melt=1348.15,
                        T_melt_kind="single handbook melting point 1075 C (Li & Zinkle 2012 Table 1); no solidus stated",
                        T_wg_limit=min(props["E"].span[1], props["yield"].span[1]),
                        T_wg_limit_basis="end of the held modulus data (Zhang 2019 Eq.1 evaluated to 673 K; yield fit to 973 K, "
                                         "Eq.3); no service limit stated",
                        T_wg_caution=props["k"].span[1],
                        oxygen_note="copper alloy family: see GRCop-42 note")
    # LPBF conditions: RT-only tables
    tag = {"CuCrZr_LPBF_asbuilt_RT": "AB", "CuCrZr_LPBF_solution_aged_RT": "SAT", "CuCrZr_LPBF_direct_aged_RT": "DAT"}[name]
    props["rho"] = _single("rho", "kg/m3", 8900.0, 295.0, "Li & Zinkle 2012 Table 1 (PH CuCrZr, wrought handbook value)",
                           "wrought PH CuCrZr", "proxy",
                           "wrought handbook density used for the LPBF condition (no LPBF density held)")
    for key, label in (("UTS", "uts"), ("yield_0.2", "yield"), ("elongation", "elongation")):
        rows = _rows(fnL, f"{key}_{tag}")
        if rows:
            props[label] = _prop(label, "MPa" if label != "elongation" else "percent", fnL, f"{key}_{tag}", condition=desc)
    props["nu"] = _prop("nu", "-", "cucrzr_poisson_modelinput_Coatings2026.csv", "poisson_ratio",
                        condition="model input quoted by the LPBF CuCrZr paper", how="secondary")
    return Material(name, desc, props, T_melt=1348.15,
                    T_melt_kind="single handbook melting point 1075 C (Li & Zinkle 2012 Table 1) for PH CuCrZr",
                    T_wg_caution=props["k"].span[1],
                    T_wg_limit_basis="no source held: LPBF CuCrZr properties are room temperature only",
                    oxygen_note="copper alloy family: see GRCop-42 note")


def _alsi(name):
    desc = lm.TABLES[name][2]
    props = {"k": _k_prop(name)}
    note = ("Aluminium alloys burn in GOX at low pressure (Aluminum 6061: promoted ignition at ambient; 99.9 % Al 0.17 MPa; "
            "NTRS 19920013202 Table 2, NTRS 20120015993 Table 4); AlSi10Mg is not in the held tables")
    if name.startswith("AlSi10Mg_LPBF_asbuilt"):
        props["rho"] = _prop("rho", "kg/m3", "alsi10mg_lpbf_asbuilt_Kim2021.csv", "density", condition=desc)
    elif name == "AlSi10Mg_LPBF_annealed500C":
        fn = "alsi10mg_lpbf_cycled500C_Yang2018.csv"
        props["rho"] = _prop("rho", "kg/m3", fn, "density", condition=desc, how="eye")
        with open(_DIR / fn, encoding="utf-8", newline="") as f:
            a = [float(r["value"]) for r in csv.DictReader(l for l in f if not l.startswith("#"))
                 if r["property"] == "CTE_mean_RT_to_350C"][0]
        props["thermal_strain"] = Prop(
            "thermal_strain", "strain", np.array([293.15, 623.15]), np.array([0.0, a * 330.0]),
            "Yang et al. J Mater Res 33(23):4040 (2018) p.4043 text", desc, "single value", None,
            "ONE mean CTE RT-350 C (23.5e-6 /K, after the first thermal cycle) applied as a constant mean: strain = "
            "alpha (T - 293.15 K); no curve", 293.15)
    elif name == "AlSi10Mg_LPBF_stressrelief270C_RT":
        fn = "alsi10mg_lpbf_stressrelief270C2h_RT_VanCauwenbergh2021.csv"
        props["E"] = _prop("E", "GPa", fn, "E", condition=desc, how="table", note="resonant ultrasound, RT only")
        props["yield"] = _prop("yield", "MPa", fn, "yield_0.2", condition=desc)
        props["uts"] = _prop("uts", "MPa", fn, "UTS", condition=desc)
    return Material(name, desc, props, T_wg_caution=props["k"].span[1],
                    T_wg_limit_basis="no source held (stress-relieved AlSi10Mg loses most strength by 250-450 C: UTS 280 MPa "
                                     "RT, 163 at 250 C, 34 at 450 C, Materials 2022, which is a different condition than any "
                                     "held k(T) table)", oxygen_note=note)


def _ofhc():
    fn, desc = "copper_ofhc_C10100_C10200_wrought.csv", lm.TABLES["OFHC_wrought"][2]
    props = {
        "k": _k_prop("OFHC_wrought"),
        "cp": _prop("cp", "J/(kg K)", fn, "specific_heat", scale=1000.0, src="Chen", condition="pure Cu (NIST via Chen 2023)",
                    how="secondary"),
        "rho": _prop("rho", "kg/m3", fn, "density", src="Li & Zinkle", condition="pure Cu handbook", how="single value"),
        "E": _prop("E", "GPa", fn, "E", condition="pure Cu handbook, RT", how="single value"),
        "thermal_strain": _prop("thermal_strain", "strain", "copper_pure_thermalstrain_Minneci2021_quadratic.csv",
                                "thermal_strain_ref293K", condition="pure Cu, recommended average literature", T_ref=293.15),
        "yield": _prop("yield", "MPa", fn, "yield_0.2", condition="OFHC, condition unknown (secondary)", how="secondary"),
        "uts": _prop("uts", "MPa", fn, "UTS", src="Minneci", where=lambda r: "Table 6" in r["page_or_table"],
                     condition="OFHC, condition unknown (secondary)", how="secondary"),
    }
    return Material("OFHC_wrought", desc, props, T_melt=1356.15, T_melt_kind="pure-Cu melting point 1083 C (Li & Zinkle 2012)",
                    T_wg_caution=props["k"].span[1],
                    T_wg_limit_basis="no source held (Kanthal sheet: continuous service about 200 C, unverified)",
                    oxygen_note="Copper 12200 (nearest held): no burn below 68.9 MPa GOX (NTRS 20120015993 Table 4)")


def _lend(name, donor, *props):
    """Properties of `donor` for condition `name`, each marked with the reason in BORROWED."""
    from copy import copy
    src, out = _BUILD[donor](), {}
    for p in props:
        out[p] = copy(src.props[p])
        out[p].borrowed = BORROWED[name][p]
    return out


def _esposito(name, fn, donor=()):
    """Annealed OFHC copper and NARloy-Z of NASA CR-134806: typical curves read from the figures."""
    desc = lm.TABLES[name][2]
    kw = dict(condition=desc, how="eye")
    props = {"k": _k_prop(name), "rho": _prop("rho", "kg/m3", fn, "density", **kw), "E": _prop("E", "GPa", fn, "E", **kw),
             "nu": _prop("nu", "-", fn, "poisson_ratio", condition=desc, how="single value"),
             "thermal_strain": _prop("thermal_strain", "strain", fn, "thermal_strain", T_ref=294.3, **kw),
             "yield": _prop("yield", "MPa", fn, "yield_0.2", **kw), "uts": _prop("uts", "MPa", fn, "UTS", **kw),
             "elongation": _prop("elongation", "percent", fn, "elongation", condition=desc, how="single value")}
    props["k"].how = "eye"
    if donor:
        props.update(_lend(name, *donor))
    else:
        props["cp"] = _prop("cp", "J/(kg K)", fn, "specific_heat", **kw)
    copper = name.startswith("OFHC")
    return Material(name, desc, props, T_melt=1356.15 if copper else None,
                    T_melt_kind="pure-Cu melting point 1083 C (Li & Zinkle 2012)" if copper else "no melting temperature held",
                    T_wg_limit=min(props["yield"].span[1], props["E"].span[1]),
                    T_wg_limit_basis="end of the held strength and modulus data (NASA CR-134806); no service limit stated",
                    T_wg_caution=props["E"].span[1], oxygen_note="copper alloy family: see GRCop-42 note")


def _grcop42_extruded():
    name = "GRCop42_wrought_extruded"
    fn, desc = "grcop42_wrought_extruded_Gradl2019.csv", lm.TABLES[name][2]
    fig = dict(condition="wrought extruded GRCop-42, regression curve of Gradl 2019", how="eye", where=lambda r: "Fig." in r["page_or_table"])
    props = {**_lend(name, "GRCop42_LPBF_HIP", "k", "cp", "rho", "thermal_strain"), **_lend(name, "GRCop84_wrought", "E", "nu"),
             "yield": _prop("yield", "MPa", fn, "yield_0.2", extra=[(294.26, 199.9)], note="294 K: printed in Table 3. LPBF + HIP GRCop-42 yields at 172 to 173 MPa at room temperature "
                            "against 195 to 200 here (Gradl 2019 Table 3): this curve is not conservative for a printed liner", **fig),
             "uts": _prop("uts", "MPa", fn, "UTS", **fig),
             "elongation": _prop("elongation", "percent", fn, "elongation", condition="wrought extruded GRCop-42")}
    return Material(name, desc, props, T_melt=1313.15, T_melt_kind="solidus, CALPHAD computed (Chen 2023 Sec.4.1); no measurement",
                    T_wg_limit=973.15, T_wg_caution=973.15,
                    T_wg_limit_basis="end of the held conductivity data (Chen 2023); strength is held to 1063 K",
                    oxygen_note="copper alloy family: see GRCop-42 note")


def _grcop84_hip():
    name = "GRCop84_HIP_powder"
    fn, desc = "grcop84_extruded_asHIPed_tensile_Ellis2002.csv", lm.TABLES[name][2]
    kw = dict(condition="GRCop-84 powder consolidated by HIP (Ellis 2002)", how="evaluated")
    c = "LPBF + HIP GRCop-84 (Chen 2023)"
    props = {"k": _k_prop(name), "cp": _chen_cp("grcop84_lpbf_HIP_Chen2023.csv", c, "calculated"),
             **_lend(name, "GRCop84_wrought", "rho", "thermal_strain", "E", "nu"),
             "yield": _prop("yield", "MPa", fn, "yield_0.2_asHIPed", **kw), "uts": _prop("uts", "MPa", fn, "UTS_asHIPed", **kw),
             "elongation": _prop("elongation", "percent", fn, "elongation_asHIPed", **kw)}
    for p in ("k", "cp"):
        props[p].borrowed = BORROWED[name][p]
    return Material(name, desc, props, T_melt=1353.15, T_melt_kind="solidus, CALPHAD computed for the GRCop-84 composition (Chen 2023 "
                    "Sec.4.1); no measurement", T_wg_limit=805.0, T_wg_caution=805.0,
                    T_wg_limit_basis="the 100 MPa yield criterion stated for GRCop-84 (Ellis & Keller NASA/CR-2000-210055 p.13), which this condition "
                                     "reaches at 805 K (Ellis 2002). Extruded GRCop-84 reaches it at 973 K", oxygen_note="copper alloy family: see GRCop-42 note")


def _alsi_sr350():
    name = "AlSi10Mg_LPBF_stressrelief350C"
    fn, desc = "alsi10mg_lpbf_stressrelief350C2h_Materials2022.csv", lm.TABLES[name][2]
    kw = dict(condition="LPBF AlSi10Mg, stress-relieved 350 C 2 h on the plate, load across the build direction", agg="mean")
    props = {**_lend(name, "AlSi10Mg_LPBF_annealed500C", "k", "rho", "thermal_strain"), "E": _prop("E", "GPa", fn, "E_polar0", **kw),
             "yield": _prop("yield", "MPa", fn, "yield_0.2_polar0", **kw), "uts": _prop("uts", "MPa", fn, "UTS_polar0", **kw),
             "elongation": _prop("elongation", "percent", fn, "elongation_polar0", **kw)}
    return Material(name, desc, props, T_wg_limit=523.15, T_wg_caution=398.15,
                    T_wg_limit_basis="end of the held modulus data; yield falls from 133 MPa at 523 K to 33 MPa at 723 K (16 MPa along the build)",
                    oxygen_note=_alsi("AlSi10Mg_LPBF_annealed500C").oxygen_note)


def _haynes(name, fn, tag, ref, melt_kind, ox):
    desc = lm.TABLES[name][2]
    c = {"Haynes282": "wrought HAYNES 282 plate/sheet, solution annealed + two-step aged (Haynes H-3173F)",
         "Haynes230": "wrought HAYNES 230 plate/sheet, solution annealed (Haynes H-3000)"}[tag]
    props = {
        "k": _k_prop(name),
        "cp": _prop("cp", "J/(kg K)", fn, "specific_heat", condition=c),
        "rho": _prop("rho", "kg/m3", fn, "density", condition=c, how="single value"),
        "E": _prop("E", "GPa", fn, "E_dynamic", condition=c, note="dynamic modulus"),
        "nu": _prop("nu", "-", fn, "poisson_ratio", condition=c),
        "thermal_strain": _strain_from_cte(fn, "CTE_mean", scale=1e-6, T_ref=ref, condition=c),
        "yield": _prop("yield", "MPa", fn, "yield_0.2_plate", condition=c + ", plate"),
        "uts": _prop("uts", "MPa", fn, "UTS_plate", condition=c + ", plate"),
        "elongation": _prop("elongation", "percent", fn, "elongation_plate", condition=c + ", plate"),
    }
    Tm = _rows(fn, "solidus_melting_range_start")[0][1] + 273.15
    return Material(name, desc, props, T_melt=Tm, T_melt_kind=melt_kind,
                    T_wg_limit=min(props["yield"].span[1], props["E"].span[1]),
                    T_wg_limit_basis="end of the held tensile and modulus data (vendor table), the same basis as the IN718 "
                                     "1255 K limit; no service limit stated (yield is already low at the end)",
                    T_wg_caution=props["k"].span[1], oxygen_note=ox)


_NI_OX = ("Not in the held GOX promoted-combustion tables; nearest nickel superalloys there: Waspaloy burns from 6.9 MPa, "
          "Inconel 718 from 2.8 MPa, Haynes 214 <=6.9 MPa (NTRS 20100021068 Table 3). Test before any LOX-wetted use")

_BUILD = {
    "GRCop42_LPBF_HIP": _grcop42,
    "GRCop84_wrought": _grcop84,
    "OFHC_wrought": _ofhc,
    "Haynes282_wrought_twostepaged": lambda: _haynes(
        "Haynes282_wrought_twostepaged", "haynes282_wrought_twostepaged_H3173F.csv", "Haynes282", 293.15,
        "start of the printed melting range 1300-1375 C (not labelled solidus)", _NI_OX),
    "Haynes230_wrought_solutionannealed": lambda: _haynes(
        "Haynes230_wrought_solutionannealed", "haynes230_wrought_solutionannealed_H3000.csv", "Haynes230", 298.15,
        "start of the printed melting range 1301-1371 C (not labelled solidus)", _NI_OX),
    "OFHC_annealed": lambda: _esposito("OFHC_annealed", "copper_ofhc_annealed_EspositoZabora1975.csv", ("OFHC_wrought", "cp")),
    "NARloyZ_wrought_STA": lambda: _esposito("NARloyZ_wrought_STA", "narloyz_wrought_STA_EspositoZabora1975.csv"),
    "GRCop42_wrought_extruded": _grcop42_extruded,
    "GRCop84_HIP_powder": _grcop84_hip,
    "AlSi10Mg_LPBF_stressrelief350C": _alsi_sr350,
}
for _n in lm.TABLES:
    if _n.startswith("CuCrZr"):
        _BUILD[_n] = (lambda n=_n: _cucrzr(n))
    elif _n.startswith("AlSi10Mg") and _n not in _BUILD:
        _BUILD[_n] = (lambda n=_n: _alsi(n))
for _n in ("IN718", "IN718_wrought_Haynes"):
    _BUILD[_n] = (lambda n=_n: _in718(n))

NAMES = tuple(_BUILD)
_CACHE = {}


def get(name: str) -> Material:
    if name not in _BUILD:
        raise ValueError(f"unknown liner {name!r}; one of {NAMES}")
    if name not in _CACHE:
        _CACHE[name] = _BUILD[name]()
    return _CACHE[name]


def structural(name):
    """The Material whose properties the structures modules should read for `name`, or None for the legacy IN718
    entries and for anything that is not a registry condition (those use the named IN718 conditions)."""
    if name in _BUILD:
        m = get(name)
        return None if m.legacy else m
    return None


def coverage():
    """Rows of Material.report() for every entry (docs, app)."""
    out = []
    for n in NAMES:
        out += get(n).report()
    return out


def wall_limit(cfg):
    """(K, what it is) of the hot-wall limit an analysis holds a design to: the lowest of the held limit of its liner, the end of the strength data its structures
    block uses, and the design's own limit where one of the others is held. None when nothing is held for the liner."""
    v = [(float(x), what) for x, what in ((strength_end(cfg), "the end of the strength data that the structures block names"), (get(cfg.liner).T_wg_limit, "the limit held for the liner")) if x is not None]
    own = (getattr(cfg, "limits", None) or {}).get("T_wg_max")
    if v and isinstance(own, dict) and own.get("max") is not None:
        v.append((float(own["max"]), "the design's own limit"))
    return min(v, key=lambda p: p[0]) if v else None


def strength_end(cfg):
    """Top of the held yield-strength data of the config's structures table (IN718: the named tensile condition; any
    other liner: its registry yield data) in K, or None if there is no structures block or no yield data."""
    if cfg.structures is None:
        return None
    from bsep_sim.structures import allowables as al
    m = structural(cfg.liner)
    if m is None:
        if not cfg.liner.startswith("IN718"):
            return None
        try:
            return float(al.range_K(cfg.structures.tensile_condition)[1])
        except ValueError:
            return None
    return float(m.yield_range()[1]) if m.has("yield") else None
