---
stage: injector
---
# Ahn & Lee 2019 and Yoon & Ahn 2018: bi-swirl coaxial cold-flow data

Open-access primaries, copies and text in `data/verification/injector_cfd/papers/` (PDFs as downloaded from the publisher).

- Ahn, K., Lee, B. J., "Experimental Study on the Discharge Coefficient of Bi-Swirl Coaxial Injectors", J. Applied Fluid Mechanics 12(5):1439-1447, 2019. DOI 10.29252/jafm.12.05.29533. https://www.jafmonline.net/article_849_b93aea50821253aa53b4e707a4c0a0bf.pdf
- Yoon, W., Ahn, K., "Experimental and Theoretical Study on Spray Angles of Bi-Swirl Coaxial Injectors", J. Applied Fluid Mechanics 11(5):1377-1386, 2018. DOI 10.29252/jafm.11.05.28814. https://www.jafmonline.net/article_689_af8571b31ac55cbfcb965fe20446e74f.pdf

Topology: ox-centred liquid/liquid bi-swirl coaxial, inner closed-type (LOx simulant) and outer open-type swirler, as TC-A. Tap water about 285 K, 999.5 kg/m3, 1239.2 uPa s, 74.0 mN/m (Ahn & Lee Sec 2.1). Recess lengths 0-6 mm (recess number RN 0-1.77). Injectors: Inj#1 (Yoon & Ahn's injectors are the same Inj#1 hardware) and Inj#2, Table 1 of Ahn & Lee (mm): inner/outer K 0.98/16.48 and 0.91/2.50; holes 8/4 and 3/4; hole diameter 1.48/0.86 and 1.10/1.20; chamber diameter 6.7/7.5 and 3.5/4.5; nozzle diameter 3.5/7.5 and 1.5/4.5; arm radius 2.45/3.25 and 1.10/1.60. Passage and nozzle lengths are not given. Nominal flows (Table 2 / Sec 2.2): Inj#1 inner 162.21, outer 57.93 g/s; Inj#2 inner 28.92, outer 90.00 g/s; off-design plus/minus 20 %.

## What the papers give and what they do not

- Cd versus mass flow, single and bi-injection (Ahn & Lee Figs 5, 6), injection dP versus mass flow (Fig 4), conditions (Fig 3): plotted only.
- Spray FULL cone angle versus dP, by recess number (Yoon & Ahn Fig 7), Inj#1 only.
- Source-stated measurement statements: Cd across the data deviates by less than 3 % (Ahn & Lee Sec 3.1); the spray angle is the mean of 100 photographs and its standard deviation is 2 to 10 degrees depending on the condition (Yoon & Ahn Sec 4.1). No other measurement error is stated; none is added here.
- **Not measured: film thickness and air-core radius.** Neither paper reports either (Yoon & Ahn's introduction cites other work for film thickness).
- Model lines drawn on the plots (digitised below, not BSEP): Bazarov et al. 2004 (inner) and Ahn & Choi 2017b (outer, open-type) for Cd; Eq (8) and Eq (12) of Yoon & Ahn for the cone angle.

## Digitising method

All five figures are vector graphics, so marker coordinates are read exactly from the PDF (pdftocairo SVG, then a parser: `data/verification/injector_cfd/digitise/digitise_ahn_lee.py`, `digitise_yoon_ahn.py`, `svg_paths.py`). Nothing is read by eye. Each panel is calibrated by fitting the major tick marks to the printed axis labels (linear, least squares); the fit RMS below is the calibration residual in data units. A marker's position is its bounding-box centre; for a triangle that differs from its centroid by up to one sixth of the marker size, which is added to the quoted digitising residual (squares: none). The digitising residual of a value is therefore (axis fit RMS) + (marker size / 6 x data per pt), and it is the only error quoted on these data besides the two source statements above. Marker count per flow level is 15 (5 recess numbers x the 3 test conditions of Fig 3 that share that swirler's flow, in single injection); the Inj#1 inner lowest-flow level shows 13 because two markers are not distinguishable in the vector data (cause not established). Legend markers are removed as a column of five evenly stacked markers.

### Calibration: Ahn & Lee 2019, `data/extracted/injector/ahn_lee2019_axis_calibration.csv`

| Fig | Swirler / panel | Quantity | x labels | y labels | major ticks x/y | x fit RMS | y fit RMS | x per pt | y per pt |
|---|---|---|---|---|---|---|---|---|---|
| Fig5 | Inj1 inner | Cd_single | 120-200 | 0.3-0.4 | 9/6 | 6.2e-03 | 7.7e-06 | 0.6218 | 0.0008009 |
| Fig5 | Inj1 outer | Cd_single | 40-75 | 0.03-0.04 | 8/6 | 1.4e-03 | 7.7e-07 | 0.2721 | 8.009e-05 |
| Fig5 | Inj2 inner | Cd_single | 20-40 | 0.3-0.4 | 5/6 | 1.5e-03 | 6.3e-06 | 0.1554 | 0.0008009 |
| Fig5 | Inj2 outer | Cd_single | 60-120 | 0.1-0.2 | 7/6 | 4.9e-03 | 6.3e-06 | 0.4664 | 0.0008009 |
| Fig6 | Inj1 inner | Cd_bi | 120-200 | 0.3-0.4 | 9/6 | 6.5e-03 | 5.5e-06 | 0.6024 | 0.0007785 |
| Fig6 | Inj1 outer | Cd_bi | 40-75 | 0.03-0.04 | 8/6 | 1.7e-03 | 5.5e-07 | 0.2636 | 7.785e-05 |
| Fig3 | Inj1 cond | mdot_conditions | 120-200 | 40-75 | 9/8 | 2.1e-03 | 2.0e-03 | 0.6094 | 0.2933 |
| Fig3 | Inj2 cond | mdot_conditions | 20-38 | 60-120 | 10/7 | 2.6e-04 | 3.0e-03 | 0.1388 | 0.5028 |
| Fig4 | Inj1 inner | dP_single | 120-200 | 4-18 | 9/8 | 3.7e-03 | 1.2e-03 | 0.6072 | 0.1179 |
| Fig4 | Inj1 outer | dP_single | 40-75 | 2-14 | 8/7 | 2.2e-03 | 8.5e-04 | 0.2656 | 0.101 |
| Fig4 | Inj2 inner | dP_single | 20-40 | 4-16 | 5/7 | 7.0e-04 | 8.8e-04 | 0.1518 | 0.101 |
| Fig4 | Inj2 outer | dP_single | 60-120 | 2-12 | 7/6 | 4.5e-03 | 6.4e-04 | 0.4554 | 0.0842 |

Checks that the calibration holds: (1) Fig 3 markers digitised and compared with the nominal and off-design flows of Table 2: largest difference 0.017 g/s (Inj#1) and 0.005 g/s (Inj#2) in both axes. (2) Cd computed from the digitised Fig 4 dP and the digitised mass flow, with the paper's Eq 1 and 999.5 kg/m3, equals the digitised Fig 5 Cd at all twelve flow levels to 0.01 %: two independent figures agree, so the water density and the calibrations are consistent.

### Calibration: Yoon & Ahn 2018 Fig 7, `data/extracted/injector/yoon_ahn2018_axis_calibration.csv`

| Fig | Swirl | Swirler | x labels (bar) | y labels (deg) | major ticks x/y | x fit RMS | y fit RMS | x per pt | y per pt | legend order |
|---|---|---|---|---|---|---|---|---|---|---|
| Fig7a | co-swirl | inner | 4-18 | 10-70 | 8/7 | 1.9e-04 | 1.7e-02 | 0.1775 | 0.8429 | square,up,down,right,left |
| Fig7a | co-swirl | outer | 4-12 | 115-140 | 9/6 | 1.6e-03 | 6.2e-03 | 0.1039 | 0.3512 | square,up,down,right,left |
| Fig7b | counter-swirl | inner | 4-18 | 10-70 | 8/7 | 1.9e-04 | 1.4e-02 | 0.1775 | 0.8424 | square,down,left |
| Fig7b | counter-swirl | outer | 4-12 | 115-140 | 9/6 | 1.6e-03 | 6.2e-03 | 0.1039 | 0.3508 | square,down,left |

Legend order gives the marker-to-RN map (square RN 0.00; triangles up, down, right, left = RN 0.53, 1.00, 1.25, 1.66; counter-swirl panels square, down, left = RN 0.00, 1.00, 1.66). Panels (a) co-swirl, (b) counter-swirl; the outer swirler is the same hardware in both, so its two panels are repeat measurements, not independent data.

## Digitised values used for scoring

- `ahn_lee2019_fig4_fig5_summary_exact.csv`: per swirler and flow level, mean/min/max of dP (Fig 4) and Cd (Fig 5), pooled over recess numbers and repeats; the min and max are the data spread.
- `ahn_lee2019_markers_raw.csv`, `yoon_ahn2018_markers_raw.csv`: every marker.
- `yoon_ahn2018_fig7_spray_angle_summary_exact.csv`: full cone angle per RN.
- `*_reference_model_lines.csv`: the paper's own model lines. Ahn & Lee: Bazarov 2004 Cd 0.3650 (Inj#1 inner), 0.3821 (Inj#2 inner); Ahn & Choi 2017b 0.0332 (Inj#1 outer), 0.1598 (Inj#2 outer). Yoon & Ahn: Eq (8) 57.92 deg (inner), 121.41 deg (outer); Eq (12) 15.55 deg (inner, RN > 1).

Cone angles with RN >= 1.25 (inner sheet hits the outer nozzle wall: 26 and 14 degrees) are internal-mixing data and are not scored against a free single-swirler model; they are kept in the raw file.

## Scoring BSEP against these data

See `docs/verification/injector-cfd.md` (case A) and `tools/compare_injector_cfd.py`, which writes `data/verification/injector_cfd/caseA_cd_residuals.csv` and `caseA_cone_angle_residuals.csv`. The BSEP predictions were frozen first.
