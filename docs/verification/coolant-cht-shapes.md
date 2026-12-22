---
stage: cooling
---
# Coolant CHT on printable channel shapes (OpenFOAM) against BSEP-Sim

!!! warning "SETUP ERROR FOUND 2026-12-16: numbers on this page are superseded, do not use for calibration"
    The CFD team found that every coolant CHT run (this page, the rectangular runs and the shape runs) carries a spurious heat source: OpenFOAM's tabulated-density fluid (icoTabulated) adds p/rho(T) to the enthalpy with no matching term in cp. At 73 bar this raises the effective heat capacity by 0.4-0.5 % in bulk coolant and by up to 11 % in near-wall coolant around 560 K (7-8 % at 650-700 K). Heat is created at the coolant wall: on the 58 deg coarse case the metal loses 2278 W to the coolant wall while the solver books 2391 W into the coolant. The enthalpy gap quoted below (2-5 %) is this error; no cause was found in the model. Likely effect: coolant h_c too high near the throat and wall temperatures too low, size not yet measured. Fix under test: 1 bar outlet level with the 76 bar property tables (density depends on temperature only here). Corrected reruns will replace the tables; until then the CFD-vs-BSEP differences below are not a basis for any BSEP change. (Reported by the CFD host; not yet reproduced on the BSEP side.) A second setup error was found the same day: the turbulent Prandtl number in the flow was 1.0, not the 0.85 stated in the READMEs (OpenFOAM reads Pr_t from the turbulence model coefficient block and defaults to 1.0; 0.85 had been set only in the alphat wall condition, which does nothing on a wall-resolved mesh). Heat transfer is too low from this error, size not yet measured; in the coolant it acts against the p/rho error. Treat all numbers here as Pr_t = 1.0 results.

STATUS: in progress. Finished: hx65_teardrop_2p3x, tca_d_teardrop_2p3x, hx45_square_2p3x and tca_d_teardrop_cleanSA and hx45_square_cleanSA, coarse mesh, converged, developed inlet (all five coarse cases). Running: the tca_d_teardrop_2p3x fine mesh (1.9 M cells). Everything here is model against model on one IPA table; IPA properties above 403 K (viscosity) and 323 K (conductivity) are extrapolated, and the wall layer sits there. UNVALIDATED at those wall temperatures.

## What was run

The converged 2.3x coolant CHT setup (see [coolant-cht.md](coolant-cht.md)) with only the channel section, helix, channel count and hot-face table changed. Walls smooth, 1.5 mm true width normal to the channel, 0.2 mm corner radii, liner 0.8 mm, closeout 1.0 mm, flow area matched to the BSEP channel area. Hot face is BSEP's own gas side, so the gas side is identical by construction. The run was blind: the CFD team had the inputs in `data/verification/coolant_cht_shapes/send/`, never the predictions (`bsep_predictions_FROZEN.csv`, frozen before any result existed).

| case | helix | channels | section | mass flow per channel |
|---|---|---|---|---|
| hx65_teardrop_2p3x | 65 deg | 9 | area-preserving pentagon, gable 38.72 deg toward the injector | 0.03486 kg/s |
| tca_d_teardrop_2p3x | 58 deg | 11 | same pentagon, gable 33.51 deg | 0.02853 kg/s |
| hx45_square_2p3x | 45 deg | 15 | rectangle | 0.02092 kg/s |

Mesh: 748,664 cells (coarse), first cell 0.3 um, floor y+ max 1.73 (teardrop) and 1.05 (square). Each run first ran with a uniform inlet, then its own field at x = +17.5 mm was mapped onto the inlet (velocity scaled to the case mass flow, bulk T set to the case inlet T, temperature profile scaled by the hot-face h_g ratio, 0.6445 teardrop and 0.6434 square). This tests sensitivity to the inlet condition and gives no independent entry solution. Iterations 4370 (65), 4159 (58) and 4397 (45); the 58 deg inlet scaling was 0.6440 and its floor y+ max 1.39.

The CFD team reports the section heights as measured along the hot-wall normal in the meridional plane (smoothed over 3 mm), the same convention as the rectangular 65 deg run. Teardrop width measured along the side wall's own normal is 1.5-2 % under nominal from x = 0 to +3 mm (65 deg 0.978-0.985, 58 deg 0.984-0.986; flow area within 0.5 %); the square stays within 0.5 %. The CFD team attributes this to section shearing where the contour curves, an untested explanation.

## Basis

Both sides use h_c = q_hot / (T_wc,floor - T_b). The CFD floor is the liner-side channel faces from mid-fillet to mid-fillet, selected by height above the liner (the CFD team's earlier rule selected by direction and would count the teardrop's sloped roof downstream of the throat, reading the floor about 65 K too cool at +0.5 mm). For BSEP the frozen q, T_wc and T_b columns are used. Numbers below are 1 mm bin means about the quoted x, so the peak is a bin value (raw CFD peaks: 1047.6 K at +0.51 mm teardrop, 1130.4 K at +0.36 mm square). Differences are plain differences; no error bands are given. Comparison script: `tools/compare_coolant_cht_shapes.py`.

![overlay](img/coolant_cht_shapes/overlay_shapes_2p3x.png)

## Results

| quantity | CFD 65 tear | BSEP 65 tear | CFD 58 tear | BSEP 58 tear | CFD 45 sq | BSEP 45 sq |
|---|---|---|---|---|---|---|
| T_wg, bin -2.5 mm (K) | 1003 | 1085 | 1037 | 1115 | 1086 | 1152 |
| T_wg, bin +0.5 mm (K) | 1041 | 1084 | 1075 | 1114 | 1121 | 1152 |
| T_wg peak, bins (K) | 1041 at +0.5 | 1089 at -0.5 | 1075 at +0.5 | 1119 at -0.5 | 1121 at +0.5 | 1157 at -0.5 |
| T_wg peak outside x = -0.75..+1.5 mm (K) | 1009 | 1088 | 1042 | 1118 | 1093 | 1156 |
| floor T_wc, bin -2.5 mm (K) | 627 | 760 | 684 | 809 | 769 | 869 |
| floor T_wc, bin +0.5 mm (K) | 663 | 760 | 724 | 810 | 816 | 871 |
| floor h_c, bin -2.5 mm (kW/m2K) | 31.9 | 21.3 | 26.3 | 18.7 | 20.5 | 16.1 |
| floor h_c, bin +0.5 mm (kW/m2K) | 27.7 | 21.1 | 23.0 | 18.5 | 18.1 | 16.0 |
| h_c ratio CFD/BSEP, window mean x = -25..+25 | 1.43 | | 1.42 | | 1.35 | |
| h_c ratio, x = -10.5..-1.5 mm | 1.47 | | 1.42 | | 1.26 | |
| h_c ratio, x = +5..+15 mm | 1.59 | | 1.52 | | 1.39 | |
| window dp (bar, +30 to -30 mm) | 1.96 | 2.01 | 0.98 | 1.11 | 0.34 | 0.51 |
| T_out (K) | 330.5 | 329.3 | 330.0 | 328.5 | 329.4 | 327.5 |

CFD floor T_wc circumferential spread at the +0.5 mm bin (max minus min over the floor): 86 K (65 teardrop), 98 K (58 teardrop), 79 K (square); raw CFD peaks 1047.6, 1079.8 and 1130.4 K. Mean hot-face flux CFD/BSEP: 1.023, 1.029 and 1.034. Bulk temperature within 0.5 K of BSEP on average. Coolant enthalpy rise is +2.3 % (65), +2.9 % (58) and +3.9 % (square) above the hot-face heat, wall heat +2.6 %, +3.6 % and +4.4 %; the earlier rectangular runs showed 3 to 5 %, cause not established.

### Change between shapes

| | CFD | BSEP |
|---|---|---|
| T_wg 58 minus 65, bin -2.5 / +0.5 mm (K) | +34 / +34 | +30 / +30 |
| T_wg square minus 58, bin -2.5 / +0.5 mm (K) | +49 / +46 | +38 / +38 |
| floor T_wc 58 minus 65, bin +0.5 mm (K) | +61 | +50 |
| floor T_wc square minus 58, bin +0.5 mm (K) | +92 | +60 |
| floor h_c 58 / 65, bin +0.5 mm | 0.83 | 0.88 |
| floor h_c square / 58, bin +0.5 mm | 0.79 | 0.86 |
| window dp 58 / 65 | 0.50 | 0.55 |

Against the earlier rectangular 65 deg 2.3x run (coarse mesh, developed inlet), CFD, 1 mm bins at -2.5 / +0.5 mm: 65 teardrop T_wg +4 / +11 K, floor T_wc +4 K at +0.5, floor h_c ratio 0.99; 58 teardrop +37 / +45 K, floor T_wc +65 K, h_c ratio 0.82; square +86 / +91 K, floor T_wc +157 K, h_c ratio 0.65. The rectangular mesh was rougher (y+ up to 3.3, sharp corners, a width-correction table), so differences of about 10 K between it and the 65 teardrop are not resolved.

![65 deg teardrop sections](img/coolant_cht_shapes/hx65_teardrop_2p3x_coarse_converged_sections_T.png)
![58 deg teardrop sections](img/coolant_cht_shapes/tca_d_teardrop_2p3x_coarse_converged_sections_T.png)
![45 deg square sections](img/coolant_cht_shapes/hx45_square_2p3x_coarse_converged_sections_T.png)

## Clean-gas cases, tca_d_teardrop_cleanSA and hx45_square_cleanSA

Same channels as the 2.3x cases, the clean-gas hot-face table (higher h_g, inlet 308 K, 7.45 MPa). tca_d converged at 3987 iterations (plug inlet to 2025, inlet scaling 0.6391), floor y+ max 1.46; hx45 square at 4594 iterations, floor y+ max 1.03. INDICATIVE ONLY: IPA properties are far outside their data at these wall temperatures (wall to 1470 K), and IN718 k(T) is linearly extrapolated above 1300 K, where the hot wall sits. No metal strength or melting limit is modelled.

![overlay clean gas](img/coolant_cht_shapes/overlay_shapes_cleanSA.png)
![58 deg teardrop clean-gas sections](img/coolant_cht_shapes/tca_d_teardrop_cleanSA_coarse_converged_sections_T.png)

| quantity | CFD | BSEP |
|---|---|---|
| T_wg peak, bins (K) | 1464 at -13.5 mm (raw 1470.7) | 1460 at -12.5 mm |
| T_wg, bin -2.5 / +0.5 mm (K) | 1398 / 1309 | 1442 / 1297 |
| floor T_wc, bin -2.5 / +0.5 mm (K) | 964 / 903 | 1029 / 919 |
| floor h_c, bin -2.5 / +0.5 mm (kW/m2K) | 26.4 / 22.6 | 23.2 / 22.3 |
| h_c ratio CFD/BSEP: window mean, -10.5..-1.5 mm, +5..+15 mm | 1.13, 1.11, 1.21 | |
| window dp (bar) | 0.72 | 1.03 |
| T_out (K) | 361.0 | 359.0 |

hx45_square_cleanSA, same basis:

| quantity | CFD | BSEP |
|---|---|---|
| T_wg peak, bins (K) | 1512 at -13.5 mm (raw 1520.4 at -12.8) | 1507 at -12.5 mm |
| T_wg, bin -2.5 / +0.5 mm (K) | 1466 / 1369 | 1485 / 1336 |
| floor T_wc, bin -2.5 / +0.5 mm (K) | 1098 / 1028 | 1109 / 990 |
| floor h_c, bin -2.5 / +0.5 mm (kW/m2K) | 20.5 / 17.6 | 19.9 / 19.2 |
| h_c ratio CFD/BSEP: window mean, -10.5..-1.5 mm, +5..+15 mm | 1.07, 0.99, 1.14 | |
| window dp (bar) | 0.23 | 0.47 |
| T_out (K) | 358.8 | 356.5 |

Square: mean hot-face flux CFD/BSEP 1.013, coolant enthalpy rise +3.9 % above the hot-face heat, circumferential floor T_wc spread at +0.5 mm 138 K, channel floor up to 1246 K (CFD). The peak agrees within 5 K, 1 mm apart in the bins.

tca_d: mean hot-face flux CFD/BSEP 1.013, coolant enthalpy rise +3.2 % above the hot-face heat (walls +4.2 %), circumferential floor T_wc spread at +0.5 mm 144 K. The peak value agrees within 4 K; its location differs by 1 mm (bins).

For tca_d, the difference T_wg(CFD) - T_wg(BSEP) changes sign along the channel (1 mm bins, coolant flows toward -x):

| x (mm) | -24.5 | -22.5 | -20.5 | -17.5 | -14.5 | -12.5 | -10.5 | -8.5 | +2.5 | +10.5 | +24.5 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CFD - BSEP, T_wg (K) | +36 | +46 | +43 | +30 | +15 | +1 | -12 | -23 | -27 | -38 | -62 |

So the CFD wall is hotter than BSEP by up to 46 K from about x = -13 to -25 mm, the coolant exit end, and cooler by 27 to 62 K from the throat region through the divergent section (the +0.5 and +1.5 mm bins, +12 and +19 K, are in the throat step span). Floor T_wc shows the same crossover (CFD hotter by up to 40 K at x = -17.5 to -22.5 mm). Upstream the CFD hot-face flux is 2 to 3 % below BSEP's and the floor-basis h_c ratio falls to 0.92 to 0.94 at x = -17.5 to -22.5 mm, against 1.1 to 1.2 in the rest of the window, so the hotter CFD wall there comes from a lower coolant-side h_c; the heat is not higher. BSEP is therefore not conservative in that region for this case, by up to 46 K on the hot wall. The cause is not established; one hypothesis is the property extrapolation in the hot near-wall layer where bulk temperature is highest, which this run cannot separate from a correlation error. Coarse mesh, one case: not a mesh-resolved or validated number.

The 45 deg square shows the same sign pattern, smaller: CFD minus BSEP T_wg is +5 K at -24.5 mm, +18 at -22.5, +24 at -20.5, +20 at -17.5, +12 at -14.5, +5 at -12.5, about 0 from -10.5 to -8.5, -19 at -2.5, -9 at +2.5, -46 at +10.5 and -85 at +24.5 (the +0.5 mm bin, +33 K, is in the throat step span). Its upstream floor-basis h_c ratio is 0.96 to 0.98 rather than 0.92 to 0.94. Coarse mesh, one case each; no mesh-resolved or validated number.

## What this says and does not say

- The CFD ranks the shapes the way BSEP does, monotonically in helix angle: 65 teardrop, then 58 teardrop, then 45 square, each hotter at the hot wall and floor and lower in floor h_c and dp. The 65 teardrop is close to the rectangular 65 deg channel. The CFD steps are +34 K (65 to 58) and +46 to +49 K (58 to 45), BSEP's +30 K and +38 K, so BSEP understates each step slightly. Floor h_c ratios, 58/65 and 45/58: CFD 0.83 and 0.79, BSEP 0.88 and 0.86.
- In absolute terms BSEP's hot wall runs hotter than the CFD at the floor and at the hot wall (outside the step span the CFD is 79 K lower for the 65 teardrop, 76 K for the 58 teardrop and 63 K for the square), and its floor-basis h_c is 1.2 to 1.6 times lower than the CFD for the teardrops. The rectangular 2.3x run showed the same sign (window-mean ratio 1.34). Hypothesis (untested here): the correlation under-predicts h_c in the strongly heated near-wall layer. The square's throat-region ratio (1.26) is closer to 1 than the teardrop's (1.47).
- Both CFD hot-wall profiles carry the throat step at x = 0 to +1 mm seen in the rectangular runs; the BSEP peak sits at -0.5 mm. The step is not reproduced by BSEP, and the cause (candidate: the throat contour curvature jump) is untested.
- The window dp is close for the 65 teardrop (1.96 against 2.01 bar), 0.98 against 1.11 bar for the 58 teardrop and 0.34 against 0.51 bar for the square.
- Coarse mesh only. There is no mesh-change number for these cases yet (the fine mesh is planned for tca_d_teardrop_2p3x only and runs last).
- The BSEP teardrop and the earlier BSEP rectangular predictions come from different frozen packs; their inputs have not been checked for equality, so no a BSEP rectangle-to-teardrop change.

## Files

- `data/verification/coolant_cht_shapes_results/`: results (floor profile, hot wall, scalars, throat section, README, key numbers).
- `data/verification/coolant_cht_shapes_comparison.csv`, `coolant_cht_shapes_comparison_scalars.csv`: this comparison.
- `data/verification/coolant_cht_shapes/bsep_predictions_FROZEN.csv`: frozen BSEP predictions.
- `tools/compare_coolant_cht_shapes.py`: reproduces the tables and figure.
