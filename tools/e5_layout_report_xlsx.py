# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build data/e5/E5_cooling_layouts.xlsx from data/e5/e5_layout_report.csv (tools/e5_layout_report.py).
Run with any off-drive venv that has pandas + openpyxl (the bsep-sim venv does not ship openpyxl), e.g.
    ~/.venvs/report-mode/bin/python tools/e5_layout_report_xlsx.py
Sheets: README, IN718, CuCrZr, IN718 vs CuCrZr, Chamber variants (IN718), RPA cross-check.
Delta and comparison columns are Excel formulas that reference the cells on the same sheet."""
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/e5/e5_layout_report.csv"
OUT = ROOT / "data/e5/E5_cooling_layouts.xlsx"
BASE = "65 deg, 1-pass"
F = "Arial"
HDR = PatternFill("solid", fgColor="1F3A5F")
SUB = PatternFill("solid", fgColor="D9E2F3")
GREY = PatternFill("solid", fgColor="F2F2F2")
RED = PatternFill("solid", fgColor="F8CBAD")
thin = Side(style="thin", color="BFBFBF")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)

COLS = [  # (header, csv column, number format, width)
    ("Layout", "layout", "@", 40), ("Group", "group", "@", 14), ("Coolant", "coolant", "@", 8),
    ("Helix (deg)", "helix_deg", "0", 7), ("Passes", "passes", "0", 7), ("Channels", "n_channels", "0", 8),
    ("Rib at throat (mm)", "rib_at_throat_mm", "0.00", 9), ("h far (mm)", "h_far_mm", "0.0", 7),
]
W23 = [("T_wg max (K)", "T_wg_max_K", "0", 9), ("dT_wg vs baseline (K)", None, "+0;-0;0", 10),
       ("T_wc max (K)", "T_wc_max_K", "0", 9), ("Throat T_wg (K)", "throat_T_wg_K", "0", 9),
       ("Throat h_c (kW/m2K)", "throat_h_c_kWm2K", "0.0", 9), ("Throat coolant u (m/s)", "throat_u_ms", "0.0", 9),
       ("Max coolant u (m/s)", "u_max_ms", "0.0", 9), ("q max (MW/m2)", "q_max_MWm2", "0.0", 8),
       ("Jacket heat (kW)", "Q_jacket_kW", "0.0", 8),
       ("Coolant T out (K)", "circ0_T_out_K", "0", 9), ("Jacket dP (bar)", "circ0_dp_bar", "0.00", 8),
       ("Fuel margin AEL (bar)", "fuel_margin_bar", "+0.0;-0.0;0.0", 9),
       ("Ox margin AEL (bar)", "ox_margin_bar", "+0.0;-0.0;0.0", 9)]
WAB = [("T_wg max (K)", "T_wg_max_K", "0", 9), ("dT_wg vs baseline (K)", "DELTA_AB", "+0;-0;0", 10),
       ("T_wc max (K)", "T_wc_max_K", "0", 9), ("Throat T_wg (K)", "throat_T_wg_K", "0", 9),
       ("Throat h_c (kW/m2K)", "throat_h_c_kWm2K", "0.0", 9), ("Max coolant u (m/s)", "u_max_ms", "0.0", 9),
       ("q max (MW/m2)", "q_max_MWm2", "0.0", 8), ("Jacket heat (kW)", "Q_jacket_kW", "0.0", 8),
       ("Coolant T out (K)", "circ0_T_out_K", "0", 9),
       ("Jacket dP (bar)", "circ0_dp_bar", "0.00", 8), ("Fuel margin AEL (bar)", "fuel_margin_bar", "+0.0;-0.0;0.0", 9),
       ("Ox margin AEL (bar)", "ox_margin_bar", "+0.0;-0.0;0.0", 9)]
WR = [("T_wg max (K)", "T_wg_max_K", "0", 9), ("dT_wg vs smooth (K)", "DELTA_SMOOTH", "+0;-0;0", 10),
      ("Throat h_c (kW/m2K)", "throat_h_c_kWm2K", "0.0", 9), ("q max (MW/m2)", "q_max_MWm2", "0.0", 8),
      ("Coolant T out (K)", "circ0_T_out_K", "0", 9), ("Jacket dP (bar)", "circ0_dp_bar", "0.00", 8),
      ("Fuel margin AEL (bar)", "fuel_margin_bar", "+0.0;-0.0;0.0", 9), ("Ox margin AEL (bar)", "ox_margin_bar", "+0.0;-0.0;0.0", 9)]
TAIL = [("2nd circuit (dual)", "circ1_coolant", "@", 8), ("2nd circ T out (K)", "circ1_T_out_K", "0", 9),
        ("2nd circ dP (bar)", "circ1_dp_bar", "0.00", 8), ("Notes / no-solution reason", "note", "@", 60)]


def font(**k):
    return Font(name=F, **k)


def layout_sheet(ws, d, liner, pdms_ref=None, d_ref=None):
    d.pivot_table(index="layout", columns="gas_scale", aggfunc="first")
    order = list(dict.fromkeys(d.layout))
    ws["A1"] = f"E5 cooling layouts, {liner} liner. Chamber L* 1.2 m, contraction 5, 60 bar, 2 kN, liner 0.8 mm, channel 1.5 mm normal width."
    ws["A1"].font = font(bold=True, size=12)
    ws["A2"] = "BSEP-Sim 1-D regen march (tools/e5_layout_report.py). 2.3x basis = gas-side scale 0.247 on every row (equal heat-flux model level); uncorrected = Bartz 1957 C = 0.026 as published (scale 1.0). See README."
    ws["A2"].font = font(italic=True, size=9)
    groups = [("Geometry", COLS), ("2.3x working basis (gas scale 0.247)", W23), ("Uncorrected: Bartz 1957 as published (gas scale 1.0)", WAB),
              ("Rough channels 60 um, 2.3x basis", WR), ("Rough channels 60 um, uncorrected Bartz", WR), ("Other", TAIL)]
    if pdms_ref:
        ws["A1"] = ws["A1"].value + " PDMS: 30 um SiO2 deposit, k 0.62 W/(m K), smooth channels."
        ws["A2"] = ("PDMS run: uniform 30 um silica deposit (low end of published 30-140 um; Agena porous k 0.62) as a gas-side series "
                    "resistance (bsep_sim.heat.deposit). dT columns = this sheet minus the no-PDMS sheet, same row (formula). "
                    "2.3x + PDMS double-counts if the R2S fires behind the 2.3x residual already had PDMS (state unrecorded); "
                    "uncorrected + PDMS is the physical alternative to the 2.3x basis. See the PDMS vs R2S data sheet.")
        cut = [("Peak heat flux cut by PDMS", "CUT_Q", "0.0%", 10), ("Total jacket heat cut by PDMS", "CUT_QJ", "0.0%", 10)]
        groups = [("Geometry", COLS), ("2.3x basis + PDMS", W23 + cut), ("Uncorrected Bartz + PDMS", WAB + cut), ("Other", TAIL)]
    c = 1
    for gname, cols in groups:
        ws.cell(row=3, column=c, value=gname).font = font(bold=True, color="FFFFFF")
        for j in range(len(cols)):
            ws.cell(row=3, column=c + j).fill = HDR
        for j, (h, _, _, w) in enumerate(cols):
            if pdms_ref and h.startswith("dT_wg vs baseline"):
                h = "dT_wg vs no PDMS (K)"
            cell = ws.cell(row=4, column=c + j, value=h)
            cell.font = font(bold=True, size=9)
            cell.fill = SUB
            cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
            cell.border = BOX
            ws.column_dimensions[get_column_letter(c + j)].width = w
        c += len(cols)
    ws.row_dimensions[4].height = 45
    ncol_geo, ncol_23 = len(COLS), len(W23)
    twg_col = get_column_letter(ncol_geo + 1)
    twg_ab = get_column_letter(ncol_geo + len(groups[1][1]) + 1)
    smooth_of = {0: twg_col, 1: twg_ab}
    base_row = 5 + order.index(BASE) if BASE in order else None
    for i, lay in enumerate(order):
        r = 5 + i
        g = d[(d.layout == lay)]
        sm = g.roughness_um == 0
        g23 = g[(g.gas_scale == 0.247) & sm]
        gab = g[(g.gas_scale == 1.0) & sm]
        gr23 = g[(g.gas_scale == 0.247) & ~sm]
        grab = g[(g.gas_scale == 1.0) & ~sm]
        first = (g23 if len(g23) else g).iloc[0]
        c = 1
        for h, k, fmt, _ in COLS:
            v = first.get(k)
            ws.cell(row=r, column=c, value=None if pd.isna(v) else v).number_format = fmt
            c += 1
        notes = []
        blocks = ((g23, W23), (gab, WAB)) if pdms_ref else ((g23, W23), (gab, WAB), (gr23, WR), (grab, WR))
        if pdms_ref:
            blocks = ((g23, groups[1][1]), (gab, groups[2][1]))
        for bi, (src, cols) in enumerate(blocks):
            c_block = c
            col_of = {k_: get_column_letter(c_block + j_) for j_, (_, k_, _, _) in enumerate(cols)}
            ref_start = ncol_geo + 1 + (0 if bi == 0 else ncol_23)          # same block on the no-PDMS sheet
            ref_of = {k_: get_column_letter(ref_start + j_) for j_, (_, k_, _, _) in enumerate(W23 if bi == 0 else WAB)}
            ok = len(src) and (str(src.iloc[0].get("error", "")) in ("", "nan"))
            for h, k, fmt, _ in cols:
                cell = ws.cell(row=r, column=c)
                if k in ("CUT_Q", "CUT_QJ"):
                    kq = "q_max_MWm2" if k == "CUT_Q" else "Q_jacket_kW"
                    if ok and pdms_ref:
                        sc_ = 0.247 if bi == 0 else 1.0
                        rr_ = d_ref[(d_ref.layout == lay) & (d_ref.gas_scale == sc_) & (d_ref.roughness_um == 0)]
                        if len(rr_) and str(rr_.iloc[0].get("error", "")) in ("", "nan"):
                            cell.value = f"=1-{col_of[kq]}{r}/'{pdms_ref}'!{ref_of[kq]}{r}"
                    cell.number_format = fmt
                    c += 1
                    continue
                if k == "DELTA_SMOOTH":
                    Ls = smooth_of[bi - 2]
                    if ok:
                        cell.value = f"={get_column_letter(c - 1)}{r}-{Ls}{r}"
                elif k in (None, "DELTA_AB"):  # delta vs baseline (or vs the no-PDMS sheet), formula
                    L = twg_col if k is None else twg_ab
                    if ok and pdms_ref:
                        sc_ = 0.247 if k is None else 1.0
                        rr_ = d_ref[(d_ref.layout == lay) & (d_ref.gas_scale == sc_) & (d_ref.roughness_um == 0)]
                        if len(rr_) and str(rr_.iloc[0].get("error", "")) in ("", "nan"):
                            cell.value = f"={col_of['T_wg_max_K']}{r}-'{pdms_ref}'!{ref_of['T_wg_max_K']}{r}"
                    elif ok and base_row:
                        cell.value = f"={L}{r}-{L}${base_row}"
                elif ok:
                    v = src.iloc[0].get(k)
                    cell.value = None if pd.isna(v) else float(v)
                cell.number_format = fmt
                c += 1
            if len(src) and not ok:
                notes.append(f"{('2.3x', 'uncorrected', 'rough 2.3x', 'rough uncorrected')[bi]}: no solution ({str(src.iloc[0]['error'])[:140]})")
            elif len(src) and isinstance(src.iloc[0].get("flags"), str) and src.iloc[0]["flags"]:
                notes.append(f"{('2.3x', 'uncorrected', 'rough 2.3x', 'rough uncorrected')[bi]}: {src.iloc[0]['flags'][:140]}")
        for h, k, fmt, _ in TAIL:
            if k == "note":
                v = " | ".join(notes)
                if liner == "CuCrZr" and len(g23) and first.get("liner_k_extrapolated_calls", 0) > 0:
                    v = ("k(T) held at its 623 K value above 623 K (wrought data end); " + v).strip(" |")
            else:
                v = g23.iloc[0].get(k) if len(g23) else None
                v = None if (v is None or (not isinstance(v, str) and pd.isna(v))) else v
            ws.cell(row=r, column=c, value=v).number_format = fmt
            c += 1
        for cc in range(1, c):
            cell = ws.cell(row=r, column=cc)
            cell.font = font(size=9, bold=(lay == BASE))
            cell.border = BOX
            if i % 2:
                cell.fill = GREY
    last = 4 + len(order)
    # conditional formats
    for L in (twg_col, twg_ab):
        ws.conditional_formatting.add(f"{L}5:{L}{last}", ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile",
                                                                        mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"))
    for col_name in ("Fuel margin AEL (bar)", "Ox margin AEL (bar)"):
        for c0 in range(1, ws.max_column + 1):
            if ws.cell(row=4, column=c0).value == col_name:
                L = get_column_letter(c0)
                ws.conditional_formatting.add(f"{L}5:{L}{last}", CellIsRule(operator="lessThan", formula=["0"], fill=RED))
    ws.freeze_panes = "B5"
    ws.cell(row=last + 2, column=1, value=f"Baseline row (bold) = {BASE}: the adopted layout. dT column = this row's 2.3x T_wg minus the baseline's (Excel formula).").font = font(italic=True, size=9)
    if liner == "IN718":
        ws.cell(row=last + 3, column=1, value="IN718 reference temperatures: 1033 K = end of the original tensile table; 1255 K = end of the Haynes H-3055D tensile data; solidus 1533 K.").font = font(italic=True, size=9)
    return order


def compare_sheet(ws, d):
    ws["A1"] = "IN718 vs CuCrZr, same layouts, 2.3x basis (gas scale 0.247) and uncorrected Bartz (scale 1.0)"
    ws["A1"].font = font(bold=True, size=12)
    hdr = ["Layout", "T_wg IN718 2.3x (K)", "T_wg CuCrZr 2.3x (K)", "Difference (K)", "T_wc IN718 2.3x (K)",
           "T_wc CuCrZr 2.3x (K)", "T_wg IN718 uncorrected (K)", "T_wg CuCrZr uncorrected (K)", "Difference uncorrected (K)",
           "Jacket dP IN718 2.3x (bar)", "Jacket dP CuCrZr 2.3x (bar)", "Jacket dP IN718 uncorrected (bar)",
           "Jacket dP CuCrZr uncorrected (bar)", "Fuel margin IN718 uncorrected (bar)", "Fuel margin CuCrZr uncorrected (bar)"]
    for j, h in enumerate(hdr, 1):
        cell = ws.cell(row=3, column=j, value=h)
        cell.font = font(bold=True, size=9, color="FFFFFF")
        cell.fill = HDR
        cell.alignment = Alignment(wrap_text=True, horizontal="center")
        ws.column_dimensions[get_column_letter(j)].width = 40 if j == 1 else 12
    ws.row_dimensions[3].height = 40
    ok = d[d.error.fillna("") == ""]
    order = list(dict.fromkeys(d.layout))
    for i, lay in enumerate(order):
        r = 4 + i
        def v(liner, sc, k):
            s = ok[(ok.layout == lay) & (ok.liner == liner) & (ok.gas_scale == sc)]
            return float(s.iloc[0][k]) if len(s) and not pd.isna(s.iloc[0][k]) else None
        vals = [lay, v("IN718", 0.247, "T_wg_max_K"), v("CuCrZr", 0.247, "T_wg_max_K"), None,
                v("IN718", 0.247, "T_wc_max_K"), v("CuCrZr", 0.247, "T_wc_max_K"), v("IN718", 1.0, "T_wg_max_K"),
                v("CuCrZr", 1.0, "T_wg_max_K"), None, v("IN718", 0.247, "circ0_dp_bar"),
                v("CuCrZr", 0.247, "circ0_dp_bar"), v("IN718", 1.0, "circ0_dp_bar"), v("CuCrZr", 1.0, "circ0_dp_bar"),
                v("IN718", 1.0, "fuel_margin_bar"), v("CuCrZr", 1.0, "fuel_margin_bar")]
        for j, x in enumerate(vals, 1):
            cell = ws.cell(row=r, column=j, value=x)
            cell.font = font(size=9, bold=(lay == BASE))
            cell.border = BOX
            cell.number_format = ("+0.0;-0.0;0.0" if j >= 14 else "0.00") if j >= 10 else "0"
        if vals[1] is not None and vals[2] is not None:
            ws.cell(row=r, column=4, value=f"=C{r}-B{r}").number_format = "+0;-0;0"
        if vals[6] is not None and vals[7] is not None:
            ws.cell(row=r, column=9, value=f"=H{r}-G{r}").number_format = "+0;-0;0"
    pick = ["0 deg, 1-pass", "30 deg, 1-pass", "30 deg, 2-pass", "65 deg, 1-pass"]
    rows = {lay: 4 + order.index(lay) for lay in pick if lay in order}
    if len(rows) == len(pick):
        r0 = 6 + len(order)
        ws.cell(row=r0, column=1, value="Layout sensitivity: how far T_wg max moves across 0 deg, 30 deg, 30 deg 2-pass and 65 deg (formulas on the rows above)").font = font(bold=True, size=11)
        hh = ["", "IN718 2.3x (K)", "CuCrZr 2.3x (K)", "", "", "", "IN718 uncorrected (K)", "CuCrZr uncorrected (K)"]
        for j, h in enumerate(hh, 1):
            if h:
                c = ws.cell(row=r0 + 1, column=j, value=h)
                c.font = font(bold=True, size=9)
                c.fill = SUB
        lines = [("0 deg -> 30 deg (1-pass)", pick[0], pick[1]), ("30 deg 1-pass -> 30 deg 2-pass", pick[1], pick[2]),
                 ("30 deg 2-pass -> 65 deg 1-pass", pick[2], pick[3]), ("0 deg -> 65 deg (total spread)", pick[0], pick[3])]
        for i, (lab, a, b) in enumerate(lines):
            rr = r0 + 2 + i
            ws.cell(row=rr, column=1, value=lab).font = font(size=9, bold=(i == 3))
            for col in ("B", "C", "G", "H"):
                c = ws[f"{col}{rr}"]
                c.value = f"={col}{rows[b]}-{col}{rows[a]}"
                c.number_format = "+0;-0;0"
                c.font = font(size=9, bold=(i == 3))
        rr = r0 + 6
        ws.cell(row=rr, column=1, value="Spread ratio, CuCrZr / IN718").font = font(size=9, italic=True)
        ws[f"C{rr}"] = f"=C{rr - 1}/B{rr - 1}"
        ws[f"H{rr}"] = f"=H{rr - 1}/G{rr - 1}"
        for col in ("C", "H"):
            ws[f"{col}{rr}"].number_format = "0.00"
            ws[f"{col}{rr}"].font = font(size=9, italic=True)
    ws.freeze_panes = "B4"


def readme(ws, d):
    lines = [
        ("E5 cooling-layout report (BSEP-Sim)", True),
        ("Generated by tools/e5_layout_report.py (results CSV data/e5/e5_layout_report.csv) and tools/e5_layout_report_xlsx.py.", False),
        ("", False),
        ("Fixed for every row", True),
        ("Pc 60 bar, O/F 1.5, thrust 2.0 kN, eta_c* 0.94, eps 9.07, L* 1.2 m, contraction 5, 30 deg convergent, parabolic bell 0.85.", False),
        ("Liner 0.8 mm; channel width 1.5 mm normal to the channel; height 1.5 mm at the throat rising to the 'h far' value; normal rib 1.1 mm unless stated.", False),
        ("Channel count = floor(2 pi (r_t + t) cos(helix) / (w + rib)), rounded down to a multiple of the pass count (tools/e5_stage_d_highpc.py make_config).", False),
        ("IPA coolant = full fuel flow 0.314 kg/s at 293 K, counter-flow (enters at the nozzle exit) unless 'co-flow'. LOx coolant = full ox flow 0.471 kg/s at 90 K.", False),
        ("Dual = LOx cools the throat and nozzle (x >= -2 r_t), IPA cools the chamber upstream.", False),
        ("Feed margins are against the 2024 ICD J1 delivery (81 bar IPA, 96 bar LOx) with injector dP/Pc 0.2 and NO manifold loss. Subtract about 0.6 bar (BSEP manifold model) to 1.7 bar (predicted real rings) from every fuel margin. Corrected 2026-12-16: this line earlier said the manifold loss was included.", False),
        ("Station grid: 50 stations. On the adopted layout this reads peak T_wg 11 K (2.3x) to 14 K (uncorrected) below the converged grid (100+ stations: 1070 / 1626 K).", False),
        ("", False),
        ("Two gas-side levels", True),
        ("Uncorrected (also called as built): Bartz 1957 (C = 0.026) driven by T0 eta_c*^2, with no correction.", False),
        ("Rough: 60 um sand-grain roughness in friction plus the Norris rough-wall factor on coolant h. PDMS: uniform 30 um silica layer, k 0.62 W/(m K).", False),
        ("2.3x basis: gas-side scale 0.247 applied to every row, the scale at which the adopted layout's coolant rise is 1/2.3 of the model (the IPSA-like residual, R2S 2026 blind fires). Rows are therefore compared at equal heat-flux model level; this is a residual band, not a correction or an uncertainty.", False),
        ("", False),
        ("Liners", True),
        ("IN718: Sweet et al. 1987 conductivity (repo default). Structural limits: see docs/e5/safety-case.md (1033 K end of the original tensile table, 1255 K end of the Haynes data, solidus 1533 K).", False),
        ("CuCrZr: wrought solution-annealed-aged (ITER grade), 293-623 K (data/extracted/materials). Above 623 K the conductivity is held at its 623 K value, flagged on each row. No LPBF CuCrZr conductivity above room temperature is held. No copper structural screen is run.", False),
        ("", False),
        ("Not modelled", True),
        ("Helical-channel curvature (Dean) enhancement of h_c, rib shadowing, 2-D/3-D wall conduction (the 2-D FE shows the 1-D march reads the throat about 44 K low on IN718). Teardrop (A-t) channels are bounded at +6-7 K separately.", False),
        ("Rows with 'no solution' did not converge: usually the coolant cannot pass the flow within the allowed inlet pressure (choke/two-phase), recorded in the notes column.", False),
        ("", False),
        ("RPA cross-check: see the 'RPA cross-check' sheet.", False),
    ]
    for i, (t, b) in enumerate(lines, 1):
        cell = ws.cell(row=i, column=1, value=t)
        cell.font = font(bold=b, size=12 if i == 1 else 10)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 140


def main():
    d = pd.read_csv(SRC)
    d["error"] = d["error"].fillna("")
    d["roughness_um"] = d["roughness_um"].fillna(0.0) if "roughness_um" in d else 0.0
    d["pdms_um"] = d["pdms_um"].fillna(0.0) if "pdms_um" in d else 0.0
    dp = d[d.pdms_um > 0]
    d = d[d.pdms_um == 0]
    wb = Workbook()
    readme(wb.active, d)
    wb.active.title = "README"
    for liner in ("IN718", "CuCrZr"):
        layout_sheet(wb.create_sheet(liner), d[d.liner == liner], liner)
    if len(dp):
        for liner in ("IN718", "CuCrZr"):
            layout_sheet(wb.create_sheet(f"{liner} PDMS"), dp[dp.liner == liner], liner, pdms_ref=liner,
                         d_ref=d[d.liner == liner])
    pc = ROOT / "data/validation/r2s26_pdms_check.csv"
    if pc.is_file():
        pdms_check_sheet(wb.create_sheet("PDMS vs R2S data"), pd.read_csv(pc))
    rsf = ROOT / "data/e5/e5_real_shapes.csv"
    if rsf.is_file():
        ws = wb.create_sheet("Printable shapes (IN718)")
        ws["A1"] = "IN718, printable channel shapes with measured print roughness (tools/e5_real_shapes.py, docs/e5/printable-channels.md). 100-station grid. Margins include 1.67 bar manifold loss."
        ws["A1"].font = font(bold=True)
        rs_ = pd.read_csv(rsf)
        H = [("Shape", "shape", "@", 40), ("Helix (deg)", "helix", "0", 9), ("Passes", "passes", "0", 8), ("Channels", "n_channels", "0", 9),
             ("Roof gable (deg)", "gable_deg", "0.0", 10), ("Ra (um)", "ra_um", "0.0", 8), ("Gas side", "gas", "@", 10), ("PDMS 30 um", "pdms", "@", 9),
             ("Roughness credit on coolant h", "h", "@", 14), ("T_wg max (K)", "T_wg_max", "0", 10), ("T_wc max (K)", "T_wc_max", "0", 10),
             ("Coolant T out (K)", "T_out", "0", 10), ("Jacket dP (bar)", "dp_bar", "0.0", 10), ("Margin at 80 bar(g)", "margin_81", "+0.0;-0.0", 11),
             ("Margin at 90 bar(g)", "margin_91", "+0.0;-0.0", 11)]
        for j, (h, k, f, w) in enumerate(H, 1):
            c = ws.cell(row=3, column=j, value=h)
            c.font, c.fill, c.alignment = font(bold=True, size=9, color="FFFFFF"), HDR, Alignment(wrap_text=True)
            ws.column_dimensions[get_column_letter(j)].width = w
            for i, v in enumerate(rs_[k]):
                v = {"DB": "none", "DS": "sand-grain (upper)"}.get(v, v) if k == "h" else (("yes" if v else "no") if k == "pdms" else v)
                c = ws.cell(row=4 + i, column=j, value=None if not isinstance(v, str) and pd.isna(v) else v)
                c.font, c.number_format = font(size=9), f
        ws.freeze_panes = "B4"
    compare_sheet(wb.create_sheet("IN718 vs CuCrZr"), d[d.roughness_um == 0])
    cv = ROOT / "data/e5/e5_geometry_summary_lstar12.csv"
    if cv.is_file():
        ws = wb.create_sheet("Chamber variants (IN718)")
        s = pd.read_csv(cv)
        s = s[s.variant.str.contains("contraction|baseline|theta|r_cu", regex=True)]
        ws["A1"] = "Chamber-shape variants at L* 1.2 m, 65 deg single pass, IN718 (data/e5/e5_geometry_summary_lstar12.csv). Not part of the fixed-contraction layout set."
        ws["A1"].font = font(bold=True)
        cols = ["variant", "contraction", "theta_conv_deg", "n_channels", "T_wg_built", "T_wg_at_2.3x",
                "needed_for_1033K", "fuel_p_margin_bar", "jacket_dp_bar"]
        for j, h in enumerate(cols, 1):
            ws.cell(row=3, column=j, value=h).font = font(bold=True, size=9)
            ws.column_dimensions[get_column_letter(j)].width = 34 if j == 1 else 13
        for i, (_, row) in enumerate(s[cols].iterrows()):
            for j, h in enumerate(cols, 1):
                ws.cell(row=4 + i, column=j, value=row[h]).font = font(size=9)
        ws.cell(row=5 + len(s), column=1, value="T_wg_at_2.3x here is residual-matched per variant (flatters chamber changes); the layout sheets use one fixed scale instead.").font = font(italic=True, size=9)
    figs = sorted(f for f in (ROOT / "docs/e5/img/layouts").glob("*.png") if not f.name.startswith("._"))
    if figs:
        from openpyxl.drawing.image import Image as XLImage
        wf = wb.create_sheet("Figures")
        wf["A1"] = "Figures (docs/e5/img/layouts/, tools/e5_layout_figures.py). 2.3x basis unless labelled."
        wf["A1"].font = font(bold=True)
        row = 3
        for f in figs:
            wf.cell(row=row, column=1, value=f.name).font = font(italic=True, size=9)
            img = XLImage(str(f))
            scale = 900 / img.width
            img.width, img.height = int(img.width * scale), int(img.height * scale)
            wf.add_image(img, f"A{row + 1}")
            row += int(img.height / 20) + 4
    ws = wb.create_sheet("RPA cross-check")
    ws["A1"] = "RPA 2.3.2 cross-check of the same setups"
    ws["A1"].font = font(bold=True, size=12)
    rp = ROOT / "data/e5/e5_layout_rpa.csv"
    bm = ROOT / "data/e5/e5_layout_bsep_rpa_match.csv"
    if rp.is_file() and bm.is_file():
        rpa_sheet(ws, pd.read_csv(rp), pd.read_csv(bm))
    else:
        ws["A3"] = "PENDING: RPA runs on the Windows host (rpas.exe)."
    wb.save(OUT)
    print("wrote", OUT)


RPA_NOTES = [
    "Source: RPA 2.3.2 Standard, run blind on the Windows host (abaqus_channel_xcheck/rpa/regen). "
    "Raw tables (sha256-verified against the Windows hashes): data/e5/rpa_regen/ (summary, T_wg, T_wc, T_coolant, NOTES.txt); e5_layout_rpa.csv is the summary. BSEP side: tools/e5_layout_report.py rpa -> data/e5/e5_layout_bsep_rpa_match.csv.",
    "Setup matched: 60 bar, O/F 1.5, contraction 5, L* 1.2 m, same coolant mass flows, 78.6 bar coolant inlet, counter-flow, liner 0.8 mm, "
    "1.5 mm normal width, height 1.5 mm at the throat to 3.0 mm, same channel counts. Not matched: RPA sizes its own chamber from thrust "
    "(Dt 16.72 vs 16.43 mm); RPA copper is a constant k = 320 W/m K (no CuCrZr); RPA IN718 k is iterated per segment.",
    "RPA helix model is not usable for E5: its angle is from the circumferential direction and at fixed width its velocity scales 1/sin(gamma), "
    "so the 65 deg rows (c1) carry 2.37x the physical velocity and about 13x the pressure drop; it rejects the width that would correct it. "
    "LOx at 65 deg fails in RPA for the same reason. Only the straight rows (c1s, c2s, c3, c4s) are compared.",
    "IPA: with the same gas-side basis (Bartz as published) RPA reads the IN718 throat 265-280 K hotter than BSEP (Ievlev 168-177 K hotter). "
    "Two effects compound: RPA's throat heat flux is 9-10 % higher (it uses the ideal combustion temperature for the adiabatic wall; BSEP uses "
    "T0 x eta_c*^2), and its wall-to-coolant conductance referred to the hot wall is about 8-10 % lower (15.6 against 17.2 kW/m2K, c1s IN718). "
    "The coolant film carries about 76-79 % of the wall-to-coolant drop, so both show almost entirely as hot wall. "
    "Revision 2026-12-14: the first RPA set had the throat arcs swapped (upstream throat 1.0 r_t instead of 4.0); corrected runs lower RPA's "
    "Bartz throat h_g about 12 % and its peak wall 50-70 K. Superseded files kept as *_SUPERSEDED_swapped_throat_arcs.",
    "Copper: RPA and BSEP agree on the effect. The IN718 liner drop is only about 360-400 K at the throat of these layouts (RPA); copper cuts it "
    "to 64-71 K, the flux rises as the wall cools, and the net gain is 200-275 K in both codes. Most of the resistance is the coolant film, not the liner.",
    "LOx: the codes disagree by a factor of 4-7 in coolant h. RPA uses Dittus-Boelter with bulk properties; BSEP uses Spencer-Rousar 1977 Eq 7, whose "
    "density-ratio penalty grows with wall temperature. Its development data reach a wall of 1000 K and rho_b/rho_w 24.9 (CR-135339). "
    "BSEP's LOx straight rows put the coolant-side wall at 1040-2190 K, outside that range, and the E5 pressure window (P/Pcr 1.6-2.0) is a data gap. "
    "The LOx 30 deg and 0 deg layout rows are therefore UNVALIDATED. LOx 65 deg at the 2.3x basis (coolant-side wall 461 K) is inside the data range.",
    "Neither code is validated against measured E5-class fires. BSEP already over-predicts the measured R2S26 coolant pickup 1.3-3.1x at the "
    "published Bartz constant (the reason for the 2.3x basis); RPA reads hotter still. Nothing here changes the layout ranking or the adopted design.",
]


def pdms_check_sheet(ws, c):
    ws["A1"] = "Does a PDMS silica deposit explain the R2S26 over-prediction? Predicted / measured coolant temperature rise, Bartz as published"
    ws["A1"].font = font(bold=True, size=12)
    ws["A2"] = ("tools/r2s26_pdms_check.py: blind marches of each fire with a uniform SiO2 deposit (k 0.62 W/(m K)) of 0, 30 and 140 um. "
                "Per-fire PDMS state is unrecorded for every team. Ratio > 1 = over-prediction. Cardiff T0*eta^2 rows have no solution "
                "(measured eta_c* > 1 or coolant boil-off). IPSA 103 = injector failure, not a valid point.")
    ws["A2"].font = font(italic=True, size=9)
    hdr = ["Team", "Fire", "T0", "Variant", "Measured dT (K)", "Pred dT no PDMS (K)", "Pred dT 30 um (K)", "Pred dT 140 um (K)",
           "Ratio no PDMS", "Ratio 30 um", "Ratio 140 um", "Heat-pickup cut by 30 um", "Heat-pickup cut by 140 um"]
    for j, h in enumerate(hdr, 1):
        cl = ws.cell(row=4, column=j, value=h)
        cl.font = font(bold=True, size=9, color="FFFFFF")
        cl.fill = HDR
        cl.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(j)].width = 12 if j > 4 else (16 if j != 4 else 34)
    ws.row_dimensions[4].height = 42
    for i, row in enumerate(c.itertuples(index=False)):
        rr = 5 + i
        g = row._asdict()
        vals = [g["team"], g["test"], g["t0_mode"], g["variant"], g.get("dT_meas"), g.get("dT_pred_0um"), g.get("dT_pred_30um"),
                g.get("dT_pred_140um")]
        for j, v in enumerate(vals, 1):
            ws.cell(row=rr, column=j, value=None if (not isinstance(v, str) and pd.isna(v)) else v).font = font(size=9)
        for j, (num, den) in enumerate((("F", "E"), ("G", "E"), ("H", "E")), 9):
            if not pd.isna(vals[ord(num) - 65]):
                ws.cell(row=rr, column=j, value=f"={num}{rr}/{den}{rr}").number_format = "0.00"
        for j, num in ((12, "G"), (13, "H")):
            if not pd.isna(vals[5]) and not pd.isna(vals[ord(num) - 65]):
                ws.cell(row=rr, column=j, value=f"=1-{num}{rr}/F{rr}").number_format = "0%"
        for j in range(5, 9):
            ws.cell(row=rr, column=j).number_format = "0.0"
        for j in range(1, 14):
            ws.cell(row=rr, column=j).border = BOX
            ws.cell(row=rr, column=j).font = font(size=9)
    ws.freeze_panes = "E5"


def rpa_sheet(ws, r, b):
    r = r[r.status == "OK"].set_index("case")
    rows = [("c1s", "IPA", "IN718", "in718", "RPA match c1s: straight 9 ch IPA"), ("c2s", "IPA", "IN718", "in718", "RPA match c2s: straight 18 ch IPA"),
            ("c3", "IPA", "IN718", "in718", "RPA match c3: straight 21 ch IPA"), ("c4s", "LOx", "IN718", "in718", "RPA match c4s: straight 9 ch LOX"),
            ("c1s", "IPA", "Cu", "cu", "RPA match c1s: straight 9 ch IPA"), ("c2s", "IPA", "Cu", "cu", "RPA match c2s: straight 18 ch IPA"),
            ("c3", "IPA", "Cu", "cu", "RPA match c3: straight 21 ch IPA"), ("c4s", "LOx", "Cu", "cu", "RPA match c4s: straight 9 ch LOX")]
    hdr = ["RPA case", "Coolant", "Channels", "Liner (RPA / BSEP)", "RPA Bartz T_wg throat (K)", "RPA Ievlev T_wg throat (K)",
           "BSEP T_wg throat, Bartz as published (K)", "BSEP T_wg throat, 2.3x basis (K)", "RPA Bartz - BSEP (K)", "RPA Ievlev - BSEP (K)",
           "RPA q throat, Bartz (MW/m2)", "BSEP q max (MW/m2)", "RPA Bartz / BSEP q", "RPA T_wc throat (K)", "BSEP T_wc throat (K)",
           "RPA coolant out (K)", "BSEP coolant out (K)", "RPA dP (bar)", "BSEP dP (bar)", "RPA hc_eff, hot-wall ref. (kW/m2K)", "BSEP h_c (kW/m2K)"]
    ws["A2"] = "Straight-channel cases, matched setup. Delta columns are formulas. RPA values are Bartz unless stated."
    ws["A2"].font = font(italic=True, size=9)
    for j, h in enumerate(hdr, 1):
        c = ws.cell(row=4, column=j, value=h)
        c.font = font(bold=True, size=9, color="FFFFFF")
        c.fill = HDR
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(j)].width = 13 if j > 1 else 10
    ws.row_dimensions[4].height = 54
    for i, (tag, cool, liner, k, lay) in enumerate(rows):
        rr = 5 + i
        bl = "IN718" if liner == "IN718" else "CuCrZr"
        b1 = b[(b.layout == lay) & (b.liner == bl) & (b.gas_scale == 1.0)].iloc[0]
        b2 = b[(b.layout == lay) & (b.liner == bl) & (b.gas_scale != 1.0)].iloc[0]
        rb, ri = r.loc[f"{tag}_{k}_bartz"], r.loc[f"{tag}_{k}_ievlev"]
        vals = [tag, cool, int(b1.n_channels), "IN718 / IN718" if liner == "IN718" else "Cu k=320 / CuCrZr",
                rb.Twg_throat_K, ri.Twg_throat_K, b1.throat_T_wg_K, b2.throat_T_wg_K, f"=E{rr}-G{rr}", f"=F{rr}-G{rr}",
                rb.q_throat_MW_m2, b1.q_max_MWm2, f"=K{rr}/L{rr}", rb.Twc_throat_K, b1.throat_T_wc_K, rb.Tcool_out_K, b1.circ0_T_out_K,
                rb.dP_bar, b1.circ0_dp_bar, rb.hc_eff_throat_W_m2K / 1e3, b1.throat_h_c_kWm2K]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=rr, column=j, value=v)
            c.font = font(size=9)
            c.border = BOX
            c.number_format = "0.00" if j == 13 else ("0.0" if j in (11, 12, 18, 19, 20, 21) else "0")
            if cool == "LOx":
                c.fill = GREY
    ws.cell(row=13, column=1, value="Grey rows: LOx, coolant-side correlations disagree (see note 6); BSEP LOx wall temperatures are UNVALIDATED.").font = font(italic=True, size=8)
    ws.cell(row=15, column=1, value="Reading").font = font(bold=True, size=11)
    for i, t in enumerate(RPA_NOTES):
        c = ws.cell(row=16 + i, column=1, value=f"{i + 1}. {t}")
        c.font = font(size=9)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=16 + i, start_column=1, end_row=16 + i, end_column=21)
        ws.row_dimensions[16 + i].height = 15 * (1 + len(t) // 220)
    r0 = 18 + len(RPA_NOTES)
    ws.cell(row=r0, column=1, value="All RPA runs as delivered (helix rows c1/c2 use RPA's helix model, not physical for E5)").font = font(bold=True, size=11)
    raw = pd.read_csv(ROOT / "data/e5/e5_layout_rpa.csv")
    for j, h in enumerate(raw.columns, 1):
        c = ws.cell(row=r0 + 1, column=j, value=h)
        c.font = font(bold=True, size=8)
        c.fill = SUB
    for i, row in enumerate(raw.itertuples(index=False)):
        for j, v in enumerate(row, 1):
            ws.cell(row=r0 + 2 + i, column=j, value=None if pd.isna(v) else v).font = font(size=8)


if __name__ == "__main__":
    sys.exit(main())
