# Coolant CHT cross-check (OpenFOAM) against BSEP-Sim

!!! note "Withdrawal"
    The warning below stands: coolant CFD values were produced with a setup error. Corrected runs are item A7 on the GitHub issue tracker; a coarse run on the final channel at 2.3 times less heat is in, and BSEP came out 32 K hot (safe) and 6 % low on pressure drop ([60 bar design](../e5/survival-60bar.md#not-settled)).

!!! warning "SETUP ERROR FOUND 2026-12-16: numbers on this page are superseded, do not use for calibration"
    Windows found that every coolant CHT run (this page, the rectangular runs and the shape runs) carries a spurious heat source: OpenFOAM's tabulated-density fluid (icoTabulated) adds p/rho(T) to the enthalpy with no matching term in cp. At 73 bar this raises the effective heat capacity by 0.4-0.5 % in bulk coolant and by up to 11 % in near-wall coolant around 560 K (7-8 % at 650-700 K). Heat is created at the coolant wall: on the 58 deg coarse case the metal loses 2278 W to the coolant wall while the solver books 2391 W into the coolant. The enthalpy gap quoted below (2-5 %) is this error; no cause was found in the model. Likely effect: coolant h_c too high near the throat and wall temperatures too low, size not yet measured. Fix under test: 1 bar outlet level with the 76 bar property tables (density depends on temperature only here). Corrected reruns will replace the tables; until then the CFD-vs-BSEP differences below are not a basis for any BSEP change. (Reported by the Windows host; not yet reproduced on the Mac.) A second setup error was found the same day: the turbulent Prandtl number in the flow was 1.0, not the 0.85 stated in the Windows READMEs (OpenFOAM reads Pr_t from the turbulence model coefficient block and defaults to 1.0; 0.85 had been set only in the alphat wall condition, which does nothing on a wall-resolved mesh). Heat transfer is too low from this error, size not yet measured; in the coolant it acts against the p/rho error. Treat all numbers here as Pr_t = 1.0 results.

STATUS: all CHT runs converged. 2.3x residual on coarse and fine meshes, as built on the fine mesh only (no coarse mesh, so no mesh change for as built), and one combined rerun (smoothed width correction plus developed inlet, coarse mesh). Results are model against model on one IPA table; the IPA properties are far outside their validated range at as-built wall temperatures.

## What was run and what it tests

One E5 helical coolant channel (9 channels, 65 deg hot-wall helix, 40 deg periodic sector), x = -25 to +25 mm about the throat, coolant (IPA, isobaric 76 bar table) entering at x = +30 mm. Solver: chtMultiRegionSimpleFoam, OpenFOAM v2312, k-omega SST wall-resolved on the coolant side (floor y+ mean 1.9, max 3.4; floor first cell 0.59-1.15 um), IN718 k(T) in the liner. Run by the Windows host; the run was blind (it received only `data/verification/coolant_cht/` inputs, never the predictions).

The hot face carries BSEP's own gas side, q = h_g (T0 - T_wg), with h_g(x) and T0 = 2772.71 K read from `gas_side_profile_<case>.csv`, so the gas side is identical by construction. The test is therefore the liner conduction and the coolant side only: BSEP's 1-D conduction plus Dittus-Boelter/curvature structure against a 3-D conjugate solution **on the same property table**. It is model against model; no real IPA data is involved. IPA properties above 403 K (viscosity) and 323 K (conductivity) are extrapolated in the table, and the wall layer sits there. The 2.3x case uses gas scale 0.247 on the re-baselined E5 (L* 1.2 m, CR 5); predictions are frozen v2 (`data/verification/coolant_cht/bsep_predictions.csv`).

## Numerical settings and history that matter

- Solid cp is held constant at 500 J/kg K. OpenFOAM's solid solves enthalpy, and the mixed hot-face condition is converted to enthalpy, so a temperature-dependent cp inflated the applied flux by 1.25-1.30x in the first runs. Constant cp makes the conversion exact and changes nothing in steady state. This is a numerical setting and no tuned model parameter. Applied against table h_g after the fix: 0.993-1.008 at six stations.
- The same conversion acts at the fluid-solid interface, where IPA cp varies strongly. It shows up as +5.4 % more heat into the coolant than through the hot face (Q_hot 2888 W, Q_coolant 3043 W, mdot dh 3009 W; the fluid closes on itself to -1.1 %). So coolant-side fluxes and the outlet temperature read about 5 % high relative to the hot face. This is a bound on that effect and is no correction.
- Earlier runs used a mesh whose flow area was 0.80x nominal at the throat, and a first hot-face BC with the cp error; both were discarded. The comparison below is from the corrected meshes (flow area within 0.3 % rms of 1.5 mm x h(x)) and the corrected BC.
- Converged on residuals 1e-6 to 1e-7, outlet T within 0.03 K, heat integrals and dp within 1e-3 over successive 500-iteration windows (6669 iterations).

## Basis for the coolant-side comparison

Both sides use h_c = q_hot / (T_wc,floor - T_b), with T_wc,floor the area-mean coolant-side temperature of the floor faces directly opposite the hot wall. For BSEP this uses its frozen q, T_wc and T_b columns. BSEP's own tabulated h_c (Dittus-Boelter over the fin-weighted perimeter) is on a different basis and is shown separately. Mesh-to-mesh differences will be reported as plain numbers without error bands; no GCI is quoted because two meshes give no observed order.

## Results, 2.3x residual, coarse and fine meshes

![overlay](img/coolant_cht/overlay_resid2p3.png)

| quantity (x = -25..+25 mm window) | CFD coarse | CFD fine | BSEP (frozen) |
|---|---|---|---|
| T_wg at throat bin (+0.5 mm; inside the CFD geometry artefact span) | 1029 K | 1026 K | 1057 K |
| peak T_wg, raw (0.25 mm data: coarse 1032 K, fine 1028 K) | 1029 K at +0.5 mm | 1026 K at +0.5 mm | 1068 K at -1.5 mm |
| peak T_wg outside the artefact span (x = -0.75 to +1.5 mm excluded) | 1002 K | 999 K | 1068 K |
| q_hot at throat bin | 9.60 MW/m2 | 9.63 MW/m2 | 9.38 MW/m2 |
| T_wc floor mean at throat bin | 658 K (circumferential min/max 624/695) | 647 K (609/682 at x = 0) | 725 K |
| T_b at throat bin | 314.4 K | 314.4 K | 314.5 K |
| h_c, floor basis, throat bin | 27.9 kW/m2K | 29.0 kW/m2K | 22.9 kW/m2K |
| BSEP tabulated h_c (other basis) | - | - | 19.0 kW/m2K |
| outlet T at x = -30 mm | 331.2 K | 331.0 K | 329.6 K |
| window dp | 2.14 bar | 2.21 bar | 1.88 bar (+28.0 to -29.8 mm; CFD +30 to -30 mm) |
| Dean at x = 0 / -20 / +20 mm | 3751 / 3974 / 2080 | 3749 / 3953 / 2083 | 4316 / 3758 / 2095 |

RMS over the window of the bin-wise difference (CFD minus BSEP), coarse / fine: T_wg 40 / 43 K, T_wc floor 86 / 94 K. The mean ratio of floor-basis h_c, CFD over BSEP, is 1.34 / 1.39 over the window, and 1.31 / 1.37 over x = -1.5 to -10.5 mm (the throat region outside the artefact span); bin-wise it runs from about 1.5 on the divergent side (x = +10 to +25 mm) to about 1.3 at the throat and about 1.05 at x = -20 mm. Per-bin values are in `data/verification/coolant_cht_comparison.csv`, scalars in `coolant_cht_comparison_scalars.csv`.

What the comparison shows, restricted to this one coarse case:

- The hot-face flux agrees within about 4 % over the window (mean +1.7 %), expected since the gas side is shared; this check confirms the BC is applied correctly and says nothing on whether BSEP's gas side is right.
- Coolant bulk temperature agrees within about 1-2 K, so the energy picked up by the coolant is consistent (the CFD carries the +5 % interface excess noted above).
- The CFD hot wall is cooler than BSEP's by 30-55 K on the divergent side and at the throat, and the floor-wall temperature is cooler by about 90-115 K for x > -5 mm (65 K at -10 mm, 18 K at -20 mm). The like-for-like coolant-side coefficient is higher in the CFD, by about 1.3 at the throat; the ratio away from the throat (about 1.5 at x = +10 to +25 mm, 1.05 at -20 mm) is not quoted as a result until the open checks below are answered.
- Secondary flow at the throat reaches 0.65 of the bulk velocity (mean 0.23); the circumferential spread of floor T_wc at the throat is 70 K, which BSEP's 1-D model does not represent.

Hypotheses (untested here): BSEP omits the coolant wall-property effect (IPA viscosity falling sharply at the hot wall raises h_c over a bulk-property Dittus-Boelter; an earlier review estimated about -70 to -85 K on the hot wall at 65 deg) and applies a curvature enhancement of about +15 to +25 K; the CFD carries both inherently. A net -60 K at the throat is in the range of those two. This explains nothing until the fine mesh is converged.

The dp comparison is not like for like: the CFD value spans +30 to -30 mm including the inlet and outlet stubs, BSEP's spans +28.0 to -29.8 mm, and the Dean numbers differ partly because the CFD uses its own local centreline helix angle (69.9 deg at x = 0, 67.8 at -20 mm) and curvature radius.

### Mesh-to-mesh change (coarse to fine; plain differences, not error bands)

| quantity | coarse | fine | fine minus coarse |
|---|---|---|---|
| peak T_wg (1 mm bins) | 1029.2 K | 1025.9 K | -3.2 K |
| throat T_wc floor mean | 658.2 K | 646.8 K | -11.4 K |
| throat h_c, floor basis | 27.93 kW/m2K | 28.96 kW/m2K | +1.03 (+3.7 %) |
| throat q_hot | 9.603 MW/m2 | 9.626 MW/m2 | +0.02 |
| window dp | 2.142 bar | 2.214 bar | +0.072 (+3.4 %) |
| outlet T | 331.20 K | 330.96 K | -0.24 K |
| rms bin-wise difference over the window | | | T_wg 5.3 K, T_wc floor 12.0 K |
| energy residual (mdot dh - Q_hot)/Q_hot | +0.042 | +0.030 | |
| interface excess (Q_cool - Q_hot)/Q_hot | +5.4 % | +4.3 % | |
| floor y+ min / mean / max, window | 0.027 / 1.89 / 3.45 | 0.009 / 1.00 / 1.76 | |

The CFD-to-BSEP differences (T_wg 30-65 K, T_wc 90-125 K, h_c ratio 1.3-1.5) are larger than the mesh change. The step at x = 0 to +1 mm is the same size and in the same place on both meshes. The one 70.3 deg non-orthogonal solid face on the fine mesh sits in the adiabatic closeout away from the channel and hot face; the coarse mesh has no such face and the coarse-to-fine changes above bound any effect it has.

## Results, as built (fine mesh, converged at iteration 18923)

Restarted from the 2.3x fine field at iteration 5000 with inlet T 313.764 K and outlet 76.118 bar; the six-station hot-face h_g check gave a ratio 0.994-1.010. Frozen BSEP window dp is 1.614 bar; the as-built coolant is 0.03486 kg/s per channel as before.

| quantity (x = -25..+25 mm window) | CFD fine | BSEP (frozen) |
|---|---|---|
| peak T_wg, raw (peak at +0.5 mm; Windows' 0.25 mm profile 1694 K at +0.39 mm) | 1673 K | 1623 K at -1.5 mm |
| peak T_wg outside the step span (x = -0.75 to +1.5 mm excluded) | 1637 K | 1623 K |
| T_wg at throat bin (+0.5 mm) | 1673 K | 1611 K |
| q_hot at throat bin | 22.2 MW/m2 | 23.3 MW/m2 |
| T_wc floor mean at throat bin (circumferential min/max 1105/1269 K at x = 0) | 1186 K | 1063 K |
| h_c, floor basis, throat bin | 26.5 kW/m2K | 32.5 kW/m2K |
| BSEP tabulated h_c (other basis) | - | 27.2 kW/m2K |
| T_b at throat bin | 346.4 K | 346.6 K |
| outlet T at x = -30 mm | 381.16 K | 381.16 K |
| window dp | 1.568 bar | 1.614 bar (+28.0 to -29.8 mm; CFD +30 to -30 mm) |
| Dean at x = 0 / -20 / +20 mm | 8424 / 10836 / 3506 | 9741 / 10411 / 3589 |

Over the window: rms T_wg difference 53 K, rms T_wc floor 95 K, mean q difference -2.2 %. The floor-basis h_c ratio (CFD over BSEP) is 0.81 at the throat bin, 0.89 over x = -1.5 to -10.5 mm, 0.73 at x = -20 mm, 1.00 at x = +4.5 mm, 1.06 over x = +5 to +15 mm and 1.25 at x = +24.5 mm; the window mean is 0.95. T_wg is hotter in the CFD on the convergent side (+14 K at x = -1.5 and -4.5 mm, +45 K at -10.5 mm, +113 K at -20.5 mm; +62 K at the throat bin, inside the step span) and within 10 K or cooler on the divergent side (+0.4 K at +4.5 mm, -8 K at +14.5 mm, -27 K at +24.5 mm). Energy: Q_hot 7436 W, Q_coolant 7677 W, mdot dh 7578 W (residual +1.9 %, interface excess +3.2 %); floor y+ in the window 0.002 / 0.39 / 0.63 (min / mean / max), sides 0.003 / 0.73 / 1.80.

What this says and does not say:
- The sign of the coolant-side h_c difference is not the same as at 2.3x. At 2.3x the CFD h_c is 1.05-1.5 times BSEP's everywhere; as built it is 0.73-1.25, below BSEP on the convergent side and at the throat. The two cases differ chiefly in wall temperature: the floor-wall temperature is 840-1190 K in the window against 500-660 K at 2.3x, with bulk 300-380 K, so the wall-to-bulk temperature ratio reaches 3.4 at the throat. Hypothesis (untested here): the difference follows the wall-to-bulk property-ratio treatment (BSEP's wall-temperature correction against the CFD's resolved property variation); the CFD was not run with a constant-property variant, so this cannot be separated from a curvature or entry effect.
- Both the BSEP and the CFD IPA property tables are extrapolated far beyond their validated range at these wall temperatures (viscosity validated to 403 K, conductivity to 323 K), and the table has no decomposition or coking physics. The as-built h_c values from both models are UNVALIDATED; what the comparison shows is how two treatments of the same extrapolated table differ.
- The CFD peak T_wg (1673 K raw, 1694 K on the 0.25 mm profile) and BSEP's 1623 K are both above the IN718 solidus per the Windows README; the CFD treats the liner as an ideal solid there, with no melting, loss of strength or oxide.
- The throat step is present on this case as well (T_wg 1636 K at x = -1.5 mm, 1676 K at +0.5, 1632 K at +1.5, Windows' 0.25 mm profile). Peak T_wg is quoted with and without the span.
- One mesh only, and the 2.3x mesh change (a few K, +3.7 % in h_c) is the only guide to the as-built mesh sensitivity.

## Combined rerun: smoothed width correction plus developed inlet (2.3x, coarse mesh)

Two changes were bundled in one coarse run (case `resid_coarse_m`, converged at iteration 6876): the width correction smoothed over 5 mm, and a developed inlet profile mapped onto the x = +30 mm inlet. Attribution between the two is not separable from this run alone, but the two effects show up in different places (inlet: the first 4 Dh; step: the throat), so they are read separately below. Files: `*_coarse_mapped_s5.csv`, `hc_ratio_vs_path_resid2p3_coarse_mapped_s5.csv`, `inletmap_report_resid2p3_coarse_mapped_s5.txt`, `wcorr_s5.csv`, `cht_mesh_geometry_coarse_s5.csv`.

The inlet profile is static, taken from the converged baseline coarse field at x = +17.5 mm (about 17 Dh), so it is not independent of the baseline run. The wall-to-bulk temperature deviation is scaled by 0.682 (the ratio of q_hot at the inlet to q_hot at the sample section) and shifted so that the inlet bulk is 300.826 K; mass flow is 0.034860 kg/s. The 0.682 is a judgement. The remapped coarse mesh has channel area 3.4 % low at the throat (A/(1.5 h) = 0.966 at x = -0.25 mm), 0.97 % rms and 3.9 % max over the window, so the channel velocity there is slightly high.

| quantity | baseline coarse | rerun |
|---|---|---|
| peak T_wg, no exclusion (1 mm bins) | 1029.2 K at +0.5 mm | 1029.8 K at +0.5 mm |
| peak T_wg, Windows' 0.25 mm profile | 1038.5 K at +0.49 mm | 1038.4 K at +0.49 mm |
| throat T_wc floor mean / centre | 658.2 / 680.8 K | 658.7 / 679.7 K |
| throat h_c, floor basis | 27.93 kW/m2K | 27.89 kW/m2K |
| outlet T | 331.20 K | 331.41 K |
| window dp | 2.142 bar | 2.092 bar |
| iterations to convergence | 6669 | 6876 |

Throat step: unchanged. On the 0.25 mm profile T_wg is 1001.5 / 1011.8 / 1024.2 / 1032.3 / 1026.2 / 1004.0 K at x = -1.5 / -0.5 / 0 / +0.5 / +1.0 / +1.5 mm against 1002.1 / 1010.9 / 1023.5 / 1031.8 / 1025.0 / 1003.2 K in the baseline. The floor lateral extent now narrows more gradually (1.36 to 1.32 to 1.30 mm against 1.40 to 1.34 to 1.29 over the same span) and the step keeps its height, shape and place. That rules out the width-correction transition as the cause. Hypothesis (untested): the throat contour itself (curvature jump from the upstream throat arc R1 = 4.0 rt to the downstream arc R2 = 0.382 rt at the throat; the Windows README says 1.0 rt upstream, which is wrong: the CHT hot-wall radius follows the BSEP contour to within 5 um except 26 um at x = +0.75 mm, and its local radius of curvature is 4.0 rt from x = -10 to -3 mm, then 1.3, 0.84, 0.68, 0.85 rt at x = -0.75, -0.25, +0.25, +1.25 mm; the h_g profile peak and fall are in the same span, 5692 at -0.88 mm, 5355 at +1.18 mm, 4371 at +3.25 W/m2K). The step is therefore not removed as a CFD artefact of the width correction, and the "peak outside the artefact span" figure above is still a CFD-side exclusion and no corrected number.

Developed inlet: inside the window the floor-basis h_c ratio rerun over baseline is 0.969 to 1.021 (mean 0.995, my check from the floor profiles), and T_wg differs by 2.4 K at most. The change is confined to the first 4 Dh of path: ratio 0.63 / 0.85 / 0.95 / 0.98 at path/Dh 0.45 / 1.47 / 2.71 / 4.09, which is the entrance peak of the uniform plug. So the entrance effect from the plug does not reach the window, and it does not explain the CFD-over-BSEP h_c ratio. Against BSEP's floor-basis h_c, the window-mean ratio is 1.34 baseline and 1.33 rerun; x = -1.5 to -10.5 mm gives 1.31 in both; x = +5 to +15 mm gives 1.50 and 1.48. The divergent-side ratio therefore stays about 1.5 with the developed inlet, so it is not caused by the uniform-plug entry. The developed profile is taken from the CFD's own solution, so this run tests sensitivity to the inlet condition and gives no agreement check with an independent entry solution.

## Checks on the coarse result

**Inlet.** The CFD inlet at x = +30 mm is a uniform plug (0.03486 kg/s) with uniform T (no developed profile). The path from the inlet to the window edge (x = +25 mm) is about 13 mm, about 7 Dh. The wall-averaged h_c entrance transient is over by about x = +27.5 mm (the +28.5 and +29.5 mm bins are partly filled by the oblique inlet cut and are not used). The thermal entry with a varying wall flux can run 10-20 Dh, so a residual entry effect on the divergent side is not excluded. What the data show, with path distance from the inlet computed from the CFD's own ds/dx and BSEP's Dh (`path_from_inlet_Dh` in the comparison CSV): the floor-basis h_c ratio is flat at about 1.5 from 8 to 34 Dh of path (x = +23 to about +5 mm), then falls to 1.2-1.3 downstream of the throat and about 1.05 at -20 mm. A decaying entry effect would give a monotonic fall from the inlet, which is not what the divergent side shows, but this does not settle the question. Mean ratio: 1.53 for bins within 20 Dh of the inlet (x > +16.4 mm), 1.30 for bins beyond 20 Dh. Only the throat-region value (about 1.3) is quoted as a result; the developed-inlet rerun (section above) found the window changes by 1 % or less, so the divergent-side 1.5 is not an uniform-plug entry effect; it is still not quoted as a result because the cause (property-ratio and curvature treatment in BSEP, versus CFD model) is untested.

**Step at x = 0 to +1 mm.** T_wg and floor T_wc rise by about 30 K between x = -0.75 and +0.5 mm and fall back by +1.5 mm, across the whole channel width, on both meshes at the same x. It is not a mesh block interface (the mesh is one block along the flow, with uniform axial spacing). The width-correction transition was the first suspect, and the combined rerun with a 5 mm-smoothed correction left the step unchanged (see the rerun section), so that is ruled out; the throat contour's curvature jump (R1 = 4.0 rt to R2 = 0.382 rt) is the remaining candidate, untested. For the BSEP comparison the peak is quoted both with and without the span, and the span is a CFD-side exclusion and no corrected number: the CFD peak T_wg is quoted both ways, 1032 K raw at +0.5 mm and 1002 K outside x = -0.75 to +1.5 mm (against BSEP 1068 K). The throat-bin values at +0.5 mm sit inside the artefact span; the floor-basis h_c dips about 10 % there.

## Caveats

- Two meshes for 2.3x only, so that mesh change is a difference and gives no convergence order. As built is fine mesh only; the 2.3x mesh change (a few K, +3.7 % h_c) is the only guide to its mesh sensitivity.
- Interface enthalpy artefact: about +5 % heat into the coolant, as above.
- IPA properties extrapolated beyond their validated ranges in the wall layer; isobaric 76 bar table in both models while the real window is 73-78 bar.
- Model against model on one property table. It says nothing about real IPA.
- Results come from the Windows host as files and images (private artifact), not rerun here. The final write of the fine run (iteration 11846) is not a multiple of the monitor interval, so its wallHeatFlux and y+ come from a serial post-process pass on the same field.

## Files

`data/verification/coolant_cht_results/` (Windows outputs: floor profile, 1 mm line profile, scalars, 0.25 mm throat profiles, README per delivery), `data/verification/coolant_cht_comparison*.csv`, `tools/compare_coolant_cht.py`, `docs/verification/img/coolant_cht/`. Frozen predictions: `data/verification/coolant_cht/`.
