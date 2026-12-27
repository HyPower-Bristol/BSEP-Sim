# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Subcooled-boiling limit for alcohol coolants below their critical pressure.

Meyer, Linne & Rousar 1998 (NASA TM-1998-206612, AIAA-98-1055), SDA-3C ethanol (95 % ethanol, 5 % IPA) in
electrically heated 304 SS tubes (ID 0.093 in):
  Eq 1  CHF(200 psia) = 0.1003 + 0.05264 sqrt(V dT_sub)      [Btu/in2 s; V dT_sub in degF ft/s]
  Eq 2  F_p = CHF(P)/CHF(200) = 1.17 - 8.56e-4 P             [P psia]
  Eq 3  CHF = CHF(200) F_p
(image-checked, printed p.5 and p.8). Source-stated: Eq 1 correlates its 200-psia data within +/-20 %; Eq 3 brings
"nearly all" data within +/-20 %, but "may not hold over the entire range". These are in-sample statements, not a
held-out band. Data span (Table III): 144-703 psia, 9.7-76.7 ft/s, V dT_sub 667-24230 degF ft/s.
Use for 2-propanol rests on treating ethanol as an IPA proxy; the test fluid itself held 5 % IPA.
Table III's printed V dT_sub column is not always V (T_sat - T_bulk) from its own columns (e.g. test 4: 796 printed,
369 recomputed); the footnote says p, T_bulk, V, T_sat are at the transition location. Scoring uses the printed
column (what the authors correlated); design use computes V dT_sub from the local state.
Above the coolant's critical pressure there is no boiling: use bsep_sim.heat.screening instead.
"""
import math

BTU_IN2_S = 1055.05585 / 0.0254 ** 2      # W/m2 per Btu/(in2 s)
PSIA = 6894.757293168
P_RANGE_PSIA = (144.0, 703.0)
V_RANGE_FTS = (9.7, 76.7)
VDT_RANGE = (667.0, 24230.0)


LIMIT, CAUTION = 1.0, 1.2          # critical over actual heat flux: dries out at 1, and Eq 1 and 2 scatter by 20 %, so less than 1.2 is no clear pass
ROUND = 1e-6                       # a floor held at the critical heat flux solves to a ratio of 1 within rounding


def reached(margin, limit=LIMIT):
    """Whether critical over actual heat flux is at or below its limit, or is not a number. The one test for flags, report, app, studies and fires."""
    return not margin > limit * (1.0 + ROUND)


def burnout(summary):
    """The critical heat flux check of a result summary, or None when nothing boils: dict(margin or None, status, text). status: FAIL, NOT CHECKED, REVIEW (less than
    CAUTION) or PASS. margin is the lowest of the alcohol screen (chf_margin_min) and of the boiling option (boil_chf_margin_min, heat.flow_boiling)."""
    m = min((summary[k] for k in ("chf_margin_min", "boil_chf_margin_min") if summary.get(k) is not None), default=None, key=lambda v: -math.inf if math.isnan(v) else v)
    n = int(summary.get("boil_not_checked_stations") or 0)
    if m is None and not n:
        return None
    head = "" if m is None else f"critical over actual heat flux {m:.2f}"
    if m is not None and reached(m):
        return dict(margin=m, status="FAIL", text=f"{head}: the wall dries out")
    if n:
        return dict(margin=m, status="NOT CHECKED", text=(head + ", " if head else "") + f"boiling NOT CHECKED at {n} of {int(summary['boil_total_stations'])} stations")
    if m < CAUTION:
        return dict(margin=m, status="REVIEW", text=f"{head}, less than the {CAUTION:g} that the scatter of the formula asks for")
    return dict(margin=m, status="PASS", text=head)


def chf_meyer1998(p_pa, velocity_ms, t_sat_K, t_bulk_K, allow_extrapolation=False):
    """Critical heat flux [W/m2] for a subcooled alcohol flow. Raises outside the Table III span unless allowed."""
    if t_bulk_K >= t_sat_K:
        raise ValueError("bulk not subcooled (t_bulk >= t_sat): correlation does not apply")
    p = p_pa / PSIA
    v = velocity_ms / 0.3048
    vdt = v * (t_sat_K - t_bulk_K) * 1.8
    out = [n for n, val, (lo, hi) in (("p", p, P_RANGE_PSIA), ("V", v, V_RANGE_FTS), ("V dTsub", vdt, VDT_RANGE))
           if not lo <= val <= hi]
    if out and not allow_extrapolation:
        raise ValueError(f"outside Meyer 1998 data span in {out}: p={p:.0f} psia, V={v:.1f} ft/s, VdT={vdt:.0f}")
    return chf_from_vdt(p, vdt)


def chf_from_vdt(p_psia, vdt_F_fts):
    """Eq 1 x Eq 2 in the source's own variables; returns W/m2."""
    return (0.1003 + 0.05264 * math.sqrt(vdt_F_fts)) * (1.17 - 8.56e-4 * p_psia) * BTU_IN2_S
