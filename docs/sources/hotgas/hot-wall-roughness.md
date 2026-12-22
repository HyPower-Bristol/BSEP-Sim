# Hot-gas-side wall roughness in nozzles and chambers: source notes

Downloads in `data/external/survival-2026-12/ntrs_19700024929/` and `eucass3996/`. Tables in `data/extracted/survival/roughness_heat_transfer.csv`. "PDF p." is the PDF page; both papers' printed pages are given where they differ. Nothing digitised. Numbers marked "mine" are arithmetic.

## 1. NASA TM X-52864 (NTRS 19700024929), Reshotko, Boldman, Ehlers, 1970

- "Effects of Roughness on Heat Transfer in Conical Nozzles", ASME WAM 1970, Lewis Research Center. 13 PDF pp. Heated air (stagnation 970 R, 30-300 psia), two water-cooled conical nozzles (60 and 30 degree convergence half-angle, 15 degree divergence), throat diameter 1.5 in (38.1 mm), contraction area ratio 18.8 (PDF p.3, image-checked). Reynolds number based on local diameter at the throat 6e5 to 5e6 (the text layer reads this as "10^5 to 10^6"; the image shows 6x10^5 to 5x10^6). Wall made rough by sand or grit blasting ("natural" roughness), measured with a roughness meter as rms in microinches: smooth, 55 (30 degree nozzle only), 120, 180, 325 uin rms (1.40, 3.05, 4.57, 8.26 um rms, conversion here). Heat flux meters accurate to about +/-10 % (PDF p.3-4).
- Result, turbulent regime, highest Reynolds number, 60 degree nozzle (PDF p.4 and p.5, printed 3 and 4, image-checked): +10 % (120 uin; at the first level the increase is called negligible, "less than 10 percent"), +17 % (180 uin), +30 % (325 uin) over smooth. In the laminarisation regime (low Re) the effect of roughness is negligible; roughness delays detransition to a lower Re. The 55 uin wall in the 30 degree nozzle gives the same heat transfer coefficient as smooth at almost all stations: "there is a specific roughness value below which a nozzle can be considered hydraulically smooth". 30 degree nozzle results are inconsistent station to station because of damaged thermocouples (PDF p.5). The adiabatic inlet raises St Pr^0.7 by 50 % (turbulent) and 25 % (laminarised) over the cooled inlet (PDF p.4) which is a thermal boundary layer effect unrelated to roughness.
- Threshold criterion (Eq.9, PDF p.5, image-checked): sublayer height y = y+ D (mu_w/mu_inf) / [ sqrt((Cf/2)_rough (T_inf/T_w)) Re_D ] with y+ < 20; "in the turbulent regime the heat transfer was not noticeably affected until the roughness height was in the region of or greater than the approximated sublayer height", with a caveat that the sublayer height is "not well defined" and the conclusion "should not be emphasized". Cf of the test nozzles is not printed, so k+ for the test data cannot be reconstructed from the paper. The conclusion (PDF p.6): roughness effect begins when roughness exceeds the approximate sublayer height; hydraulically smooth below that.
- Limits: air at low temperature, throat diameter 2.3x TC-A, cold wall ratio unknown, rms (not sand-grain) roughness, accelerated flow with strong laminarisation, no hot-gas combustion products. The authors say the ceramic coating roughness question motivated the work.

## 2. EUCASS 2013 paper 3996, Kniesner, Frey, Knab (Astrium)

- "Consideration of wall roughness effects in the prediction of heat transfer in rocket combustion chambers". 13 PDF pp. Copper-alloy chambers, H2/O2 (O/F about 6-8), Astrium Rocflam-II/RCFS-II with a sand-grain roughness model; the model is validated only against integral heat load from tests of aged chambers. All roughness data are from copper alloy; the paper limits itself to copper H2/O2 at O/F 4-8 (p.13).
- Integral heat load increase from roughness growth (image-checked pp.9-10): engine 1 predicted +12 % (600 s), +24 % (5000 s) against measured +20-25 %; engine 2 +12 % (610 s), +18 % (3000 s) predicted, +12-15 % measured, wall temperature up to about 200 K above the constant-roughness case in the final state (p.10, text); engine 3 +8 % predicted, +6-7 % measured (p.12, text). Wall temperature in the convergent part rises about 30 % for engine 1 (p.9). Local heat flux and wall temperature rise is larger than the integral one because roughness growth is localised.
- Where roughness grows: strongest from near the start of the converging section to just upstream of the throat; in and downstream of the throat measured roughness stays near manufactured values, attributed to high shear and falling temperature (pp.4-5, Fig.3 plot, image-checked p.4). Saturation by erosion; exponential growth with time constant 650 s in the Fig.4 formula. A temperature threshold below which no roughness growth occurs (Tlimit, Tlow, Fig.6) exists in non-dimensional form only, so no absolute value is available.
- Conversion: ks = alpha Rz (alpha not printed), Rz about 6 Ra; effective ks for heat transfer about half the momentum value, maximum ks about 32 um in the calibration (p.4, image-checked). A roughness increase of 100 % in ks raises cooling-channel pressure loss about 1.5 %.
- Not usable for TC-A numbers: copper alloy, H2/O2, 10-minute runs, throat roughness hard to measure. It says nothing about as-built LPBF hot walls.

## 3. As-built LPBF hot-wall evidence

None obtained. Search showed NASA MSFC reports (GRCop chambers, NTRS 20180005155, 20230006037, 20230003675, 20190030435 and others) noting that as-built surface roughness is a major feature of LPBF and that hot-wall finishing was used to cut heat load, and streaking/blanching on as-built hot walls; none was opened, so no number is recorded. Held elsewhere in `data/external/am-channel-roughness/` (Stimpson, Snyder, Kasperovich): coolant channel roughness only, not hot wall.

## 4. TC-A estimate (hand arithmetic from the TC-A inputs)

Inputs: Re_D = 6.5e5, D = 16.4 mm, mu = 9.3e-5 Pa s, Cf = 0.003, gas about 2500 K, 34 bar.

- ks+ = ks u_tau / nu = ks sqrt(Cf/2) (rho U / mu) = ks sqrt(Cf/2) Re_D / D (free-stream/throat gas properties; momentum thickness is not needed).
- sqrt(Cf/2) = sqrt(0.0015) = 0.03873. Re_D/D = 6.5e5 / 0.0164 m = 3.963e7 /m (rho U = Re_D mu / D = 6.5e5 x 9.3e-5 / 0.0164 = 3686 kg/m2 s; rho u_tau = 3686 x 0.03873 = 142.8 kg/m2 s). u_tau/nu = 142.8 / 9.3e-5 = 1.535e6 /m.
- ks = 10 um: ks+ = 10e-6 x 1.535e6 = 15.4. ks = 25 um: 38.4. ks = 50 um: 76.8.

| ks (um) | ks+ (free-stream basis) | regime (textbook Nikuradse limits: <5 hydraulically smooth, 5-70 transitionally rough, >70 fully rough) | vs TM X-52864 y+ < 20 criterion |
|---|---|---|---|
| 10 | 15.4 | transitionally rough | just below 20; threshold roughness is 13.0 um (20/1.535e6) |
| 25 | 38.4 | transitionally rough | above |
| 50 | 76.8 | fully rough (just above 70) | well above |

- Thresholds in um for TC-A (mine): ks+ = 5 at 3.3 um, y+ = 20 at 13.0 um, ks+ = 70 at 45.6 um. The 5 and 70 limits are the standard Nikuradse/Schlichting boundaries, quoted from general knowledge, not from a source I downloaded; TM X-52864 supplies only the y+ < 20 criterion and the "hydraulically smooth" statement.
- Sensitivity, assumption-labelled: Eq.(9) of TM X-52864 uses wall viscosity and the T_inf/T_w factor, so a cold wall raises ks+ by (mu_inf/mu_w) sqrt(T_inf/T_w). With an assumed T_w = 1300 K and mu proportional to T^0.7 (both mine, neither sourced), the factor is (2500/1300)^0.7 x (2500/1300)^0.5 = 2.19, giving ks+ = 33.6, 84.1, 168 for 10, 25, 50 um: all three then fall in or above transitional roughness and 25 and 50 um are fully rough. Which basis the rough-wall heat transfer correlation expects is not settled by these sources; the choice changes the regime of the 25 um case.
- No heat-transfer multiplier: no source here gives the heat transfer multiplier above the threshold for rocket conditions. TM X-52864 gives +10/+17/+30 % at 120/180/325 uin rms in air at the highest Re (their Re up to 5e6); with the same Cf = 0.003 and free-stream basis their k+ at Re 5e6 would be 15, 23, 42 for 3.05, 4.57, 8.26 um rms (mine, Cf not given in the paper, rms taken as k), which if anything suggests the TC-A ks+ values of 15-77 sit in the same range as the tests that produced 10-30 %. EUCASS gives +6 to +25 % integral heat load for aged copper chambers.
- TC-A Re_D 6.5e5 is at the bottom of the TM X-52864 throat range (6e5-5e6), where their smooth wall is in the transition/laminarising region; their finding that roughness does not matter in the laminarising regime might apply, but TC-A flow acceleration and wall-to-gas temperature ratio differ, so an assumption of no effect is unsupported.

## MISSING

- Measured heat transfer or heat load on as-built LPBF hot walls (any alloy); LPBF equivalent sand-grain roughness (ks vs Ra/Rz) for IN718 hot surfaces.
- Reshotko, Boldman, Ehlers NASA TN D-5887 (60 degree nozzle, full roughness data and Cf), Dirling 1973 (rough-wall heat transfer correlation, AIAA 73-763), Dipprey and Sabersky 1963, Nunner 1956: referenced in the papers. TN D-5887 has been obtained since (`boldman1970heat`), and its data are in `data/verification/external_benchmarks`. The others were not downloaded.
- Cf and Reynolds-number-resolved St data (Figs 4-6 of TM X-52864 are plots only).
- Absolute Tlimit for roughness growth in EUCASS Fig.6 and the alpha in ks = alpha Rz.
- Any roughness-growth data for IN718 or for LOX/IPA or LOX/hydrocarbon (oxidation roughening).
