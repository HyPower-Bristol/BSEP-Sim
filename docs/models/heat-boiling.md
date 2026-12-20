# Subcooled boiling and critical heat flux (alcohol coolants)

Status: **in-sample only.** The correlation is scored against its own data. No held-out alcohol CHF data are held.

Code: `bsep_sim/heat/boiling.py`. Engine screen: `_screen_ipa` in `bsep_sim/engine/analysis.py`.

## Source

Meyer, Linne and Rousar 1998 (NASA TM-1998-206612 / AIAA-98-1055) measured CHF in electrically heated 304 SS tubes (ID 0.093 in). The fluid was SDA-3C ethanol: 95 wt% ethanol, 5 wt% IPA, about 0.5 % water. The equations below were checked against the page images (printed p. 5 and p. 8):

- Eq 1: CHF(200 psia) = 0.1003 + 0.05264 √(V ΔT_sub), with CHF in Btu/in² s and V ΔT_sub in °F ft/s.
- Eq 2: F_p = CHF(P)/CHF(200) = 1.17 − 8.56×10⁻⁴ P, with P in psia.
- Eq 3: CHF = CHF(200) · F_p.

The authors say Eq 1 fits the near-200 psia data within ±20 %, and that Eq 3 brings "nearly all" the data within ±20 %. They also say the pressure factor may not hold over the whole range tested.

Data span (Table III): 144-703 psia, 9.7-76.7 ft/s, V ΔT_sub 667-24230 °F ft/s. The function raises outside this span unless `allow_extrapolation=True`.

## Scoring (in-sample)

All 38 Table III rows were scored using the printed V ΔT_sub column:

- AAD 9.5 %, bias +1.4 %, range −30.2 to +30.9 %.
- 92 % of rows fall within ±20 % (`tests/test_heat_boiling.py`).

Some printed V ΔT_sub values do not equal V (T_sat − T_bulk) from the table's own columns (test 4: 796 printed, 369 recomputed). The source footnote says that p, T_bulk, V and T_sat are taken at the transition location. Design use computes V ΔT_sub from the local state.

## Use for IPA

Using this for IPA rests on the user's ethanol ≈ IPA decision (2026-12-12; memory `ethanol-ipa-proxy`). The test fluid itself contained 5 % IPA. The correlation applies only below the IPA critical pressure (47.64 bar). Above it, the engine screen reports "no boiling" and the near-critical screen applies instead.

The engine screen compares the coolant-side heat flux (channel floor plus fins) with CHF wherever T_wc > T_sat(p) and the bulk is subcooled, and reports the minimum CHF/q.
