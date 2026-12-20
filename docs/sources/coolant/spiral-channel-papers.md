# Spiral and optimised regen channel papers (added 2026-12-13)

PDFs: `data/external/coolant-channels/` (internal only, never commit). Review written by a delegated read of both papers; numbers are as printed in the papers, model-vs-model unless stated.

# Review: two cooling-channel papers vs the BSEP regen march

Reviewed 2026-12-13. Both PDFs read in full (Lv is an image-only scan; read by OCR plus page images, equations and key figures checked visually). Project files not modified. Sensitivity runs used the project's own analyze() path with a monkey-patched coolant h_c, run outside the project (nothing written into it).

Bottom line: neither paper supplies a curvature/Dean correlation or any measured data. Lv 2023 is the only one about spiral channels, and its 1-D "spiral model" is exactly what `regen.py` already does (velocity and path length scaled by 1/cos(theta)). Its useful content for E5 is (a) the coolant-side correlation form with a wall-property ratio, which BSEP's Dittus-Boelter lacks and which moves E5 T_wg by -85 to -135 K, and (b) a CFD cross-check of the spiral-vs-straight delta. Atefi/Naraghi 2019 is a straight-channel, LH2/Cu optimisation paper whose model equations are identical to BSEP's fin/wall network; it is useful as a figure idea and a closed-form solver check and adds no physics.

---

## 1. Paper summaries

### 1.1 Lv, Du, Jin, Li (2023) — spiral channels

**Citation.** Junjie Lv, Guanquan Du, Ping Jin, Ruizhi Li (School of Astronautics, Beihang University). "Heat Transfer Analysis and Structural Optimization for Spiral Channel Regenerative Cooling Thrust Chamber." International Journal of Aerospace Engineering (Hindawi/Wiley), vol. 2023, Article ID 8628107, 17 pp. DOI 10.1155/2023/8628107. Received 22 Nov 2022, published 14 Jun 2023. CC-BY. "Data Availability: No underlying data was collected or produced in this study."

**Engine.** Notional LOX/CH4 chamber for lab hot-run, O/F 3.6, Pc 3 MPa, throat dia 27.4 mm, contraction/expansion ratio 9/5.5 (Table 1 prints "915.5"), CuAgZr liner. Coolant is liquid N2 (lab substitute), 1.5 kg/s total (0.05 kg/s per channel x 30 in the 3D model; Table 1 and Sec 3.3.1 look inconsistent but reconcile this way), inlet 70 K, about 5 MPa; N2 goes supercritical at about x = 31 mm. Total coolant rise 71.4 K. Axial length about 112 mm (Fig 5). Hot gas from RPA Lite; coolant props from REFPROP.

**Channel geometry.**
- 30 spiral channels, rectangular, width 1.8 mm x height 3.5 mm, inner wall 1.0 mm. Aspect ratio 1.9.
- Spiral defined by Eq 17: y = f(x) cos(2 pi x/h'), z = f(x) sin(2 pi x/h'), constant axial pitch h' (axial advance per turn). So the helix angle varies: tan(theta) = 2 pi r/h', largest in the chamber, smallest at the throat. The baseline pitch is not stated anywhere.
- Back-inference (mine, not stated): coolant dP is 0.071 MPa spiral vs 0.044 MPa straight (ratio 1.61). If dP scales as 1/cos^3 (velocity squared times path length), the effective mean angle is about 31 deg from the axis.
- Optimisation bounds (Table 3): height 1.5-5.0 mm, width 0.8-3.0 mm, pitch 180-400 mm, wall 0.8-3.0 mm. For r_t = 13.7 mm, pitch 180 mm gives theta about 25.6 deg at the throat and about 55 deg at the chamber (r about 41 mm).
- One pass only, one material (CuAgZr), no multi-pass, no helix-angle sweep as such (pitch is the proxy).

**Methods.**
- 1-D march, 100 axial sections, Fortran. Gas: Bartz (Eq 3, sigma factor, Dt/R curvature terms), T_aw with recovery factor 0.90-0.98. Wall: flat-plate conduction q = lambda_w (Twg - Twf)/delta_w (not cylindrical; BSEP's cylindrical form is about 3.7 % less resistive at E5's r = 8.2 mm, t = 0.8 mm). Coolant: Eq 9 `Nu = 0.021 Re^0.8 Pr_f^0.43 (Pr_f/Pr_w)^0.25` (unnamed in the paper, cites Sun and Zhang 2016 textbook; it is the Mikheev form), Re on hydraulic diameter. Rib/fin: Eq 8 `eta_p = a/(a+b) + (2h/(a+b)) tanh(mh)/(mh)`, m = sqrt(2 h_c/(lambda_w b)). This is algebraically the same as BSEP's (w + 2 eta h)/pitch with an adiabatic tip.
- Spiral treatment (Eq 10-12): v_spiral = v_straight / cos(theta), nothing else. No Dean-number, curvature, roughness, entrance or property-evaluation corrections. Radiation, film, and heat loss through the outer wall ignored.
- 3D CHT: ANSYS Fluent, pressure-based coupled, standard k-epsilon, full 360-deg unstructured tetra mesh (8.45 M elements base grid; coarse/base/fine = 1/0.5/0.3 mm wall cells; fine vs base < 1 %). Wall treatment not stated. Hot-gas flow is a non-reacting, fully burnt CO2/H2O/CH4 mixture at 3449 K, 3 MPa.
- Optimisation: 200 Latin-hypercube samples of the 1-D model, second-order response surface, NLPQL.

**Key quantitative results.**
- Peak 1-D values (spiral): q about 39.5 MW/m2 (Fig 5a, near x = 43 mm, just upstream of throat at 47 mm), T_wg 835.5 K, T_wf 730.8 K, coolant dP 0.071 MPa. Coolant T 70 K at nozzle exit rising to about 141 K at the injector end.
- Straight, same dims: T_wg 913.9 K (1-D), dP 0.044 MPa. Spiral is 78.4 K (8.6 %) cooler in 1-D; 3D gives 686.6 K -> 609.7 K, i.e. -76.9 K. They quote 1.95 % agreement on the reduction (that is agreement on the delta only).
- The 1-D absolute T_wg is about 227 K (33 %) above the 3D value at the straight-channel peak. They attribute it to Bartz ignoring boundary-layer thickness effects. The peak q of 39.5 MW/m2 at only 3 MPa is also about 3x what Bartz scaling from the E5 point (24 MW/m2 at 60 bar, 16.4 mm throat) gives, so the gas side of this model is suspect; the delta is the only transferable number.
- 3D: T_wg max sits at the channel centre; steep radial gradient in the rib/liner junction; outer wall about 320 K; the 30 spiral tracks are periodic (spiral symmetry).
- Optimum (Table/Sec 4.2): height 5.0 mm, width 0.8 mm, pitch 180 mm, wall 0.8 mm; T_wg max 586.6 K vs 835.5 K (-29.8 %). All four variables sit on their bounds, so this is a bound-constrained corner optimum, and AR = 6.25 is outside anything LPBF IN718 allows at 0.8 mm. The text of Fig 11a says larger width and smaller height lower T, yet the optimum picks minimum width and maximum height; the paper does not reconcile this.
- Influence ranking (Fig 12): channel height and width dominate; pitch is weak; wall thickness is stronger than pitch.

**Held-out data usable?** No. No measurements anywhere. Fig 10 (1-D vs 3D T_wg(x), spiral and straight) and Fig 5 are model-vs-model, digitisable but only a code-to-code check. Do not enter these as validation points.

**Curvature / helical enhancement correlation.** None. The only spiral-specific physics is Eq 12.

### 1.2 Atefi and Naraghi (2019) — straight-channel dimension optimisation

**Citation.** Ehsan Atefi, Mohammad H. Naraghi (Manhattan College). "Optimization of Regeneratively Cooled Rocket Engines Cooling Channel Dimensions." AIAA Propulsion and Energy 2019 Forum, 19-22 Aug 2019, Indianapolis; AIAA 2019-3938; DOI 10.2514/6.2019-3938. (13 pp.)

**Engine.** NASA Glenn 89 kN (20 klbf) LH2/LOX test chamber (the Wadel and Meyer HARCC hardware): Pc 13.79 MPa (2000 psi), LH2 coolant 4.62 lb/s inlet 27.8 K, 29.99 MPa, 150 channels, copper wall with nickel closeout.

**Channel geometry.** Straight axial rectangular channels. Baseline (trial-and-error via RTE/TDK) piecewise dims; optimised: throat cw 0.3 mm x ch 3.5 mm (AR 11.7), chamber/converging inlet (11 cm upstream) 0.9 x 5.0 mm, 5 cm downstream of throat held at baseline 1.2 x 3.2 mm; fourth-order polynomial blend between stations. No helix, no passes.

**Methods.** 1-D thermal-resistance network per channel cell. Eq 1-3: R_fin = 1/(2 h_c eta_f c_h), eta_f = tanh(mL)/(mL) with adiabatic tip, R_base = 1/(h_c c_w), liner R_cond = ln(1+2t/D)/(2 k_w) per channel. Combined `R_th = 1/(n_c h_c (2 c_h eta_f + c_w)) + ln(1+2t/D)/(2 k_w)`. This is the same network as BSEP's `solve_station`. Coolant side is generic `Nu = g(Pr) Re^n` (Dittus-Boelter given as example, Eq 5-6, no curvature, no wall-property ratio); friction by Swamee-Jain explicit (Eq 9; BSEP uses Colebrook, agreement within a few percent). Optimiser: interior-point method (slack variable, log barrier, KKT, Newton, line search) minimising R_th at the throat subject to dP'/L <= limit; semi-preemptive second stage in the chamber minimising dP subject to T_wg within DeltaT_(t-c) of the throat. Final temperatures from RTE (3-D thermal code), not from the 1-D model.

**Key results.**
- R_th vs allowable throat dP' (Fig 6): falls 4.43 -> 2.73 cm K/kW as dP' goes 10 -> 500 kPa/cm; the authors pick 270 kPa/cm (about 90 % of the achievable reduction), R_th = 2.9 cm K/kW, AR 11.7 (they want AR < 12).
- Both extreme starting guesses (0.1 x 0.5 cm, 0.02 x 0.17 cm) converge to the same optimum (Fig 8).
- Chamber stage: DeltaT_(t-c) = 4.45 K.
- Peak T_wg 665 K -> 564 K (-101 K, -15 %); coolant dP 405 psi -> 385 psi (2792 -> 2654 kPa, -5 %). Continuous dimensions remove the baseline's step spikes (+/- sudden-contraction loss).
- Baseline claims they cite (not reproduced): Carlile and Quentmeyer, 30 % lower T_wg for HARCC at equal dP; Wadel and Meyer 1996, RTE-TDK vs hot-fire agreement.

**Held-out data usable?** No new test data. The temperatures in Fig 5 and 10 are RTE code output. The experimental data for this same chamber is Wadel and Meyer 1996 (NTRS 19960035853), already in the project; that is the proper check.

**Curvature correlation.** None (straight channels).

---

## 2. What is already in the project

Neither new paper is present. Searched `docs/sources/**`, `docs/references.bib`, `data/external/**/SOURCE.txt` and `data/text/**` for Atefi, Naraghi (as author of the 2019 paper), Lv, Junjie, Hindawi, 8628107, 2019-3938, Beihang, "spiral channel": no hits. The only Naraghi entries are "Dual regenerative cooling circuits" (bib key dualndcircuit) and citations inside other documents (Cavillon, Naraghi and Chen 2015 oval-vs-rectangular channels, appears only as a reference in NTRS 20230015433 / 20250009398 text; not held).

Cooling-channel/regen literature present (with note status):

| Item | Where | Relevance |
|---|---|---|
| Meyer 1997, aspect ratio and curvature enhancement (NTRS 19970012643) | docs/sources/coolant, image-checked partly | only curvature-factor source in project (Taylor, Niino, Kumakawa forms, Table 1) |
| Wadel and Meyer 1996 (19960035853), Wadel 1997 HARCC (19970024873), Carlile HARCC life (19920016715) | docs/sources/coolant | same 89 kN chamber Atefi optimises; model-vs-test 9/25/10 %; HARCC |
| Taylor 1968, 1970; Hendricks 1966/1971; Hess-Kunz 1965; Giovanetti 1984; Locke 2005; Spencer-Rousar 1977; Price 1980; Aerojet 1984; GFSSP v6; Driscoll 2004; Huzel 1971 | docs/sources/coolant | coolant Nu/f correlation set (no wall-viscosity-ratio form for liquids other than Taylor/Hendricks) |
| Lopata MIT supercritical ethanol, ethanol CHF, IPA pyrolysis | docs/sources/coolant | alcohol coolant data |
| Hannum and Price 1981 channel deformation (19810011648); Porowski life methods (19820013379, 19840011404) | docs/sources/structures | structural, not heat transfer |
| Bartz 1955/1957, hot-gas set | docs/sources/hotgas | gas side |
| R2S 2025/26 team notes (internal; other teams' data are not published) | not published | helical channels 15-45.7 deg, 40-70 channels, 1.5-3 mm; blind-validation inputs; no per-angle study |
| data/external, not yet extracted to docs/sources notes: Ligrani 1994 Dean vortex in curved rectangular channel (NTRS 19950005258); Meyer and Giuliani 1994 secondary-flow visualisation, AR 5, d_h/2Rc about 0.042, Re <= 5100, water (19940029435); Parris and Landrum 2005 tube geometry (20050209950); Petty 2023 Akron GRCop-42 regen TCA; Robinson 2012 LOX/CH4 regen; NASA 2018 AM regen hot-fire (20180005155); Gradl 2022 DED nozzles (20220014014); Pizzarelli PhD (Sapienza); Moser 2025 POLIMI (Prandtl effects in AM channels); Fancaria 2021 TU Delft (HyNOx regen channels); JAXA REGEN (Negishi, EUCASS); ISAE 4 kN LOX/ethanol (EUCASS 2023-035, 2025-505); WARR IAC 2024 abstract; CSU ethylene/N2O regen thesis; Pizzarelli 2021 throat heat-transfer dataset; Eter 2016 and Mouslim/Kline/Sears Ottawa supercritical-channel theses; historic NASA regen engines (NTRS 19670026338, 19660024054, 19660024052, 19710016325, 19690009327, 19680019986, Fastrac 20000112951) | data/external/** | candidates for curvature data (Ligrani, Meyer-Giuliani) and held-out regen tests; extraction status unknown, most have only SOURCE.txt and raw text |
| MISSING per coolant/MISSING.md | | Niino 1982, Kumakawa 1986, Ito 1959 (curvature), Taylor TN D-4332 primaries |

Gaps this exposes: no extracted note for Ligrani/Meyer-Giuliani/Pizzarelli on curved-channel secondary flow; no liquid-coolant (non-cryogenic) curvature data in the set; no helix-angle study with test data at all.

---

## 3. Gap analysis against `bsep_sim/heat/regen.py`

E5 reference numbers (from `runs/e5_60bar_2kN`, regenerated here): throat r_t = 8.2 mm, 9 channels, 1.5 mm normal width x 1.5 mm height, 0.8 mm liner, 65 deg helix, IPA u about 20.8 m/s, Re about 1.6e4-3.5e4 at the throat, fin eta about 0.47, built T_wg max about 1610-1630 K at gas-side scale 1.0 and about 1064 K at scale 0.25 (the project's "band" case). Alternative: 30 deg helix gives 18 channels at the same normal width/rib.

The model is run with a multiplier on `h_dittus_boelter` (everything else as built). Throat-region T_wg,max and T_wc,max, helix 65 deg / 9 ch unless noted. Station count is the tool default (50), so baseline differs from the released run by about 10 K.

### 3.1 Wall-property ratio on the coolant side (largest effect; found in Lv Eq 9)
Lv uses `Nu = 0.021 Re^0.8 Pr^0.43 (Pr_f/Pr_w)^0.25` (Mikheev form). BSEP's `h_dittus_boelter` takes bulk Re, Pr only: no property-ratio correction at all, although E5's IPA wall is 400-700 K hotter than the bulk. Published constants, no fitting (consistent with the predict-don't-fit rule). Tested three published variants at scale 0.25:

| Variant | 65 deg, 9 ch: T_wg / T_wc | 30 deg, 18 ch: T_wg / T_wc |
|---|---|---|
| As built (DB, bulk) | 1064 / 727 K | 1171 / 901 K |
| Mikheev full (0.021, Pr^0.43, (Pr_b/Pr_w)^0.25) | 979 / 577 K (-85 / -150) | 1037 / 681 K (-134 / -220) |
| DB x (Pr_b/Pr_w)^0.25 | 980 / 578 K | 1038 / 682 K |
| DB x (mu_b/mu_w)^0.14 (Sieder-Tate) | 996 / 608 K (-68 / -119) | 1072 / 742 K (-99 / -159) |

Caveats that must go with it: wall IPA properties above 323 K are UNVALIDATED in the project (conductivity by ethanol corresponding states); the wall is gas-like/supercritical at 60-80 bar, where liquid-derived ratio exponents are not established (Hendricks region IV warning already in the notes); Mikheev/Sieder-Tate were fit to Delta T_wall-bulk of order tens of K, not several hundred. So treat it as a sensitivity test only. It is the one change in this review whose size (tens to 100+ K) is comparable to the known scale-factor uncertainty on the gas side.

### 3.2 Curvature correction on h_c for helical channels (source: project's Meyer 1997 Table 1, not the new papers)
Geometry: a helix at angle alpha to the axis on a cylinder of radius r has radius of curvature R_c = r/sin^2(alpha), curving about the engine axis. The hot liner is the radially inner wall, i.e. the CONVEX wall of the bend, so enhancement goes to the closeout (concave) side and the hot wall is degraded.
Taylor form (Meyer Table 1): psi_c = [Re (d_h/2R_c)^2]^(+/-0.05), minus on the convex side.
- E5, 65 deg: R_c about 12-13 mm, d_h/2R_c about 0.058, Re (d_h/2R_c)^2 about 56-123, psi_convex about 0.79-0.82, psi_concave about 1.22-1.27. 2R_c/d_h about 17, about half the tightest case Meyer tested (33-58) and Re is 10-70x lower than Meyer's (2.5e5-1.6e6, GN2).
- 30 deg: R_c about 43 mm, psi_convex about 0.92-0.96 (inside Meyer's 2R_c/d_h range, outside his Re).

Applied to every wetted face (worst case, since the model has one h_c): at scale 1.0, T_wg +47 K (1612 -> 1659 K), T_wc +107 K; at scale 0.25, T_wg +34 K (1064 -> 1098 K), T_wc +58 K. 30 deg: +24 K / +13 K on T_wg, +46 / +20 K on T_wc. Concave factor gives the mirror (-40 / -31 K at 65 deg). Realistic effect is about half of the worst case because about 48 % of the E5 wetted area at the throat is rib side wall (eta 0.47: w + 2 eta h = 1.5 + 1.4 mm), which sees roughly neutral curvature; so expect +15-25 K T_wg and +30-55 K T_wc at 65 deg, <= +10 K at 30 deg. Uniform psi = 0.8 / 0.9 / 1.1 / 1.2 gives T_wg +42 / +19 / -16 / -30 K at 65 deg (scale 1.0).
Evidence quality: Meyer found Taylor and Niino over-predict at bend entry, Kumakawa best; AR no significant effect; fully developed helix is the Taylor limit. All evidence is gas N2 at high Re; none for liquid IPA at Re 2e4, and none from the two new papers. Lv's own CFD (standard k-epsilon, d_h/2R_c about 0.016-0.022) matches a velocity-only 1-D to 2 %, which says only that curvature effects are small at that gentle curvature. Recommend adding psi_c as an optional, flagged, UNVALIDATED switch for the hot-wall face only, and reporting E5 T_wg with +0 / -0 / +25 K bounds from it rather than a point value.

### 3.3 Curvature friction factor (not in either paper)
Curved-pipe friction rises as [Re (d/2R_c)^2]^0.05 (Ito 1959; from textbook memory, primary is MISSING in the project, verify before use). At E5 65 deg that is about 1.2-1.25x on jacket friction (Re(d_h/2R_c)^2 about 56-123). The built jacket dP is about 3.9 bar at 65 deg against a feed margin of about 5.1 bar (`e5_60bar_thrust_layouts.csv`), so a 20 % rise (+0.8 bar) eats about 15 % of the margin: a sensitivity line is warranted; no immediate model change. 30 deg: about 1.03-1.05x.

### 3.4 Fin model, wall conduction, helix kinematics: no change
- Lv Eq 8 and Atefi Eq 1-3 equal BSEP's adiabatic-tip rectangular fin with land width at the coolant face. Independent papers agree with the model; nothing to change. Atefi's land width approximation (pitch minus width at wall mid-radius) is slightly cruder than BSEP's pitch at the liner coolant face.
- Lv uses flat-plate conduction; BSEP's cylindrical form is right (3.7 % lower resistance at E5).
- Lv Eq 10-12: v = v_axial/cos(theta) is what BSEP gets from normal-section area plus the path factor; Lv's dP +61 % straight-to-spiral at about 31 deg is consistent with the 1/cos^3 scaling BSEP implements. At 65 deg E5 pays about 13x the straight-channel dP; Lv's range (about 25-55 deg) does not cover E5's regime.
- Candidate verification test (not validation): Lv's spiral-minus-straight delta T_wg is -78 K (1-D) / -77 K (CFD) at the peak, 8.6 %. A BSEP run on Lv's chamber with helix on/off should reproduce roughly -8 to -9 % if the Bartz-1-D offset cancels. Needs the baseline pitch, which Lv does not give (use about 31 deg mean).

### 3.5 Constant pitch vs constant angle
Lv holds the axial pitch constant, so the angle falls toward the throat (about 26 deg at r_t, about 55 deg in the chamber for pitch 180 mm): the least velocity boost where q peaks. BSEP's E5 holds the angle constant at 65 deg (axial pitch about 29 mm at the throat channel radius, growing with radius). Constant angle is the better choice for throat cooling; Lv's layout reflects manufacturing convenience. No change needed.

### 3.6 Roughness on h_c, rib shadow
Neither paper treats them (Atefi uses roughness in the Swamee-Jain friction only, which BSEP already does via Colebrook). Nothing to add from these sources.

### 3.7 Optimisation formulation (Atefi) — process, not physics
R_th minimisation at the throat subject to a dP' limit, then dP minimisation upstream subject to a T_wg ceiling relative to the throat. For E5 the manufacturing limits (width/height >= 1.5 mm, liner >= 0.8 mm) pin the throat at the 1.5 x 1.5 mm corner, so the Atefi optimum (0.3 x 3.5 mm) is infeasible; the transferable idea is the R_th-versus-dP' trade curve and the continuous dimension blend. Lv's result is also a bound-corner optimum. Neither suggests E5's helix angle or channel count is wrong.

---

## 4. Figures

**Styles.** Lv: Origin-style line plots with square/circle markers (black, red, blue, green), dash-dot hot-wall contour on a secondary right-hand axis (R in mm), dashed vertical line at the throat, stacked 4 panels (q; T_wg and T_wf; coolant T with a dotted horizontal supercritical-temperature line; coolant p) all against x in mm; 3D results as filled rainbow temperature contours: (a) the hot-gas wall unrolled/3-D showing 30 helical tracks, (b) radial cross-section slice (liner, rib, channel; colour range 200-600 K); 1-D vs 3D comparison as lines against a shaded band of all circumferential 3D samples with arrow annotations of "Decreased by 78.4 K" and "76.9 K"; grid-independence as three overlaid curves; response surfaces as 3D coloured surfaces (width x height, pitch x wall); influence-rate horizontal bar chart (blue positive, red negative); CAD cutaway of the spiral-channel chamber; flow chart of the iteration. Atefi: Excel-style charts with a blue frame, bold axis titles: contour + channel dims vs axial position (cm); T_wg and q vs x for baseline and optimised (showing spikes at dimension steps); monotone R_th vs dP' curve with a dashed vertical at the selected point; optimum width and AR vs dP'; design-space (cw, ch) iteration paths with the constraint curve and iso-R_th line; half-cell schematic with the thermal-resistance circuit.

**Eight figures to replicate for an E5 layout report** (project already has contour, wall_temperatures, flux_pressure, band, transient, startup_stress SVGs; the new ones are marked N):
1. T_wg(x) and T_wc(x) along the contour for helix 30/45/55/65 deg and a straight reference, contour on the right axis, dashed throat line, arrows annotating the throat DeltaT between curves (Lv Fig 10 layout, N).
2. Pareto: throat T_wg,max (y) vs jacket dP (x), one marker per layout (helix, channels, passes) labelled, vertical line at feed margin, horizontal line at the IN718 limit (Atefi Fig 6 / Lv Fig 12 intent, N; data exists in `e5_60bar_thrust_layouts.csv`).
3. Stacked four-panel march results vs x: q, h_c and fin eta, T_wg/T_wc/T_b with IPA pseudo-critical and decomposition lines, coolant p and velocity (Lv Fig 5, mostly done in flux_pressure/wall_temperatures; add eta and u).
4. Channel dimension profiles w_n(x), h(x), rib_n(x), helix(x), pitch(x) with the contour (Atefi Fig 9; CAD table exists, N as a figure).
5. Design-space map: (w, h) plane with iso-T_wg,max and iso-dP contours and the LPBF >= 1.5 mm and liner limits shaded, E5's point marked (Atefi Fig 8 plus Lv Fig 11a, N).
6. Sensitivity/influence bar chart of T_wg,max to wall, w, h, helix, channel count and the coolant-side correlation variant (Lv Fig 12 style, N; include the Mikheev and curvature variants from section 3 as bars).
7. 1-D march vs held-out reference as a band (Lv Fig 10 style) using the R2S 2026 coolant-pickup comparison, so over-prediction 1.3-3.1x shows as a shaded envelope rather than a table (N).
8. Throat cross-section temperature contour across one channel and its rib from the MATLAB PDE CHT (Lv Fig 8b), showing the hot-spot over the channel centre and the liner/rib junction gradient; with a 3-D cutaway render of the helical channels from the PicoGK/CAD model (Lv Fig 4b, N). A hot-wall unrolled map (x vs circumferential angle) showing the helical track (Lv Fig 8a) is the optional ninth.

Not worth copying: the interior-point iteration plot (Atefi Fig 8 path) and the flow chart.

---

## 5. Risks and mis-readings to avoid
- Do not quote Lv's absolute temperatures (1-D 835-914 K vs 3D 610-687 K, differing by about 230 K) or its 29.8 % optimum as validation; they are code outputs with a suspect gas side, bound-pinned optimum, and an unstated baseline pitch.
- Do not use Atefi Fig 5/10 as test data; they are RTE results. Use Wadel and Meyer 1996 for the same chamber.
- The curvature and wall-property effects above are sensitivities with published-form multipliers on one correlation; they are uncalibrated, and the project's no-fitting rule means they should be reported as bounds on T_wg.
- Neither paper states an uncertainty on any prediction; none is invented here.
