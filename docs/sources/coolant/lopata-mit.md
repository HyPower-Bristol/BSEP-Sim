# Lopata, MIT SM thesis 1998: heat transfer in supercritical ethanol in micro-tubes

Full ref: Jacob Brian Lopata, "Characterization of Heat Transfer Rates in Supercritical Ethanol for Micro-Rocket Engine Regenerative Cooling", S.M. thesis, Dept of Aeronautics and Astronautics, MIT, Sept 1998 (supervisors A. H. Epstein, J. L. Kerrebrock; NASA Lewis support, S. Schneider). File: data/external/manual/MIT__lopata-supercritical-ethanol/lopata_mit_thesis.pdf (105 PDF pages; printed page = PDF page for pp 9-93; scanned, OCR text under data/text/external/manual/MIT__lopata-supercritical-ethanol/). Source: https://dspace.mit.edu/handle/1721.1/9601.

Image-checked (200 dpi or 130 dpi): Table 3-3 (PDF 41), Tables D-1 to D-9 (PDF 87-91), Eq 1.4.3-1.4.8 (PDF 22-23), Eq 4.1-4.5 (PDF 71). NOT image-checked: Table 3-1, Table 3-2 (OCR garbled, values below from OCR text only), all figures, Eq 1.4.9 text (identical to Eq 4.5, checked there), Appendix A-C equations (OCR text only, not used for design).

RELEVANCE WARNING for TC-A: micro-scale. ID about 95 to 100 micrometre, heated length 4 mm, 304 stainless, film Re 500 to >100000, laminar/transitional/entry-length dominated, heat flux 3 to 125 MW/m2, ethanol (not IPA). It is the only supercritical-alcohol heated-tube dataset in the library, but the geometry is 20 to 50 times smaller than TC-A channels (mm scale), so use it for qualitative behaviour near the pseudo-critical point and for coking evidence, not as a validation of a turbulent channel correlation.

## Test rig
Ethanol pressurised from a run cylinder by regulated helium (6000 psi supply), Coriolis mass flow meter (Micro Motion D6), check valve, solenoid, 2 micrometre filter, test section, non-conducting G10 fitting, discharge to atmosphere through a fixed laser-drilled orifice (PDF 26). Test section: silver-soldered type 304 stainless hypodermic tube, about 4 mm heated length, about 300 micrometre OD, about 95 micrometre ID (sections 010, 021: 95 micrometre per Table D-5 header; section 017: SEM-measured about 100 micrometre, PDF 59), protruding 3 mm into larger tubes at each end (about 1 cm total). Wall about 33% of OD (PDF 36). Resistive (Joule) DC heating, resistance about 40 milliohm at 300 K, voltage regulated by sense leads, current from a 1 A/mV shunt. Three K-type thermocouples spot-welded on the outer wall (bead about 100 micrometre; OCR reads "100,s", unit presumed micrometre) at x/d = 7.5, 20 (100 atm) or 16 (300 atm), 35 (100 atm) or 30 (300 atm). Inside-wall temperature from the 1-D radial conduction solution with volumetric heating (Eq A.3 / 3.2.3, OCR only). Bulk temperature from the energy balance with tabulated ethanol enthalpy at constant pressure, linear in x (uniform flux assumed). Ethanol properties tabulated only to about 287 C (560 K), which truncates correlation comparisons at high film temperature (PDF 72). Source of ethanol property tables not stated in the pages read.

## Ranges
Pressure 100 atm and 300 atm line pressure (about 1500 and 4400 psig). Reduced pressure stated 1.62 and 4.86 (abstract, PDF 41), Pc = 63 atm and Tc = 516 K stated (PDF 18). CONFLICT inside the source: 100/63 = 1.59 and 300/63 = 4.76, the stated reduced pressures imply Pc of about 61.7 atm. Real ethanol Pc is about 61 bar (not checked here against a primary). Flagged, not resolved.
Mass flow 36 to 255 mg/s (Table 3-3), inlet bulk Re 300 to 2500 (370 to 2500 in runs). Mass flux (computed here, not in source): G = mdot/(pi d^2/4): 36 mg/s through 95 micrometre = 5.1e3 kg/m2-s; 255 mg/s through 100 micrometre = 3.2e4 kg/m2-s.
Heat flux 3 to 125 W/mm2 (= MW/m2); max 125 W/mm2 and 770 C outer wall in run 4017 (PDF 59). Highest recorded wall about 900 K (PDF 29) stated as the test-section design/worst-case figure. Film Re about 500 near inlet to more than 100000 at outlet (PDF 17); measured bulk Nu from 15 to near 400 (PDF 75). Tr: bulk inlet about 300 K/516 K = 0.58 (computed); wall to 770 C/516 K = 2.0 (computed); not stated by source. Thermal and hydrodynamic entry lengths present throughout (Eq 1.3.3: Xth/D = 0.05 Re Pr, Xhyd/D = 0.05 Re; at Re 2500 Xth about 20 cm, Re 300 Xth about 2.3 cm, inlet Pr about 16).
Wall: type 304 stainless (drawn tube, higher hot strength than annealed handbook values, PDF 78-79). Orientation of tube: not stated (buoyancy criterion Eq 1.4.3 written for horizontal tubes; Gr/Re^2 < 1e-3 criterion, value about 1e-4 for these tubes).

## Run matrix (Table 3-3, PDF 41, image-checked; CSV lopata_table3-3_test_conditions.csv)
100 atm: 1010 (68 mg/s, Re 700, 3-20 W/mm2), 3010 (36, 370, 3-24), 4010 (76, 780, 3-37), 5010 and 6010 (57, 590, 3-30 and 3-31), 1021 (60, 670, 4-19). 300 atm: 1017 (102, 1000, 3-24), 2017 (121, 1180, 3-38), 3017 (71, 700, 3-41), 4017 (255, 2500, 3-125).

## Correlations
All images checked (PDF 22, 23, 71).
Design correlation (Krasnoshchekov-Protopopov via Kakac, Eq 1.4.4):

$$\frac{Nu_b}{Nu_{cp}}=\left(\frac{\rho_w}{\rho_b}\right)^{0.3}\left(\frac{\bar c_p}{c_{p,b}}\right)^{n},\quad Nu_{cp}=\frac{(f/2)Re_bPr_b}{12.7(f/2)^{1/2}(Pr_b^{2/3}-1)+1.07},\quad f=\frac{1}{(3.64\log Re_b-3.28)^2},\quad \bar c_p=\frac{i_w-i_b}{T_w-T_b}$$

n is "a function of Tw, Tb and the pseudo-critical temperature" (expression not given in the thesis). Validity: not stated.
Entry-region correlation (Valyuzhinich et al., Eq 1.4.5; stated satisfactory for non-isothermal entrance, Pr_reduced >= 1.05):

$$\frac{Nu}{Nu_{cp}}=\varepsilon_l\frac{(T_w/T_b)^{-n}}{0.6+0.4\frac{\bar c_p(T_w-T_b)}{i_w-i_b}+0.4\exp(1-T_w/T_{pc})\,\beta(T_w-T_b)\,Pr^{-0.6}(T_w/T_b)^{-n}}$$

with n = 0.5 [1 - 0.8 (d/x)^0.8] / exp(0.04 x/d) and eps_l = 0.86 + 0.54 (d/x)^0.4. beta (thermal expansion coefficient, presumably) is not defined in the pages read; Pr here is not stated as bulk or film.
Author's modified entrance correlation (Eq 4.1-4.5 = 1.4.6-1.4.9): same form as Eq 1.4.5 with Nu_cp replaced by Nu_f:

$$Nu_f=0.023\,Re_f^{0.95}Pr_f^{0.1},\quad n=5.68\times10^{-2}\,(x/d)$$

$$\varepsilon_l=-1.1\times10^{-3}(x/d)^2+0.1738\,(x/d)-0.3896\quad(Re_{b,i}>2300,\ Re_f>10000,\ x/d<30)$$

$$\varepsilon_l=0.1607\,(x/d)-1.4714\quad(Re_{b,i}<2300,\ 16<x/d<30)$$

Film properties at (Tw+Tb)/2. Note the exponent on Pr_f is 0.1 (not the usual 0.4); the OCR text layer garbled it. Stated agreement: within +-20% for almost all 300 atm data (Fig 4-10); including 100 atm data within +30% and -50% (Fig 4-11) (PDF 71). Stated limits: only for x/d > 16 when inlet Re < 2300 (so no upstream-station values for runs below 255 mg/s), accuracy not verifiable above x/d = 30, best at 300 atm. The abstract/summary phrase it as "inlet Re > 2300, film Re > 10000, x/d <= 30" only (PDF 3, 75), which is narrower than the Fig 4-10 comparison that also uses Eq 4.5; internal inconsistency flagged, not resolved. The established correlations (Eq 1.4.4, 1.4.5) are stated to agree with data only at low heat flux (PDF 70). Fit constants were derived by the author on the same data (no held-out set).

## Measurement uncertainty as stated
Current shunt +-1%. Mass flow meter: advertised zero stability about 3.3 mg/s, potentially up to 20% of rate at low flow; verified better than 8% of rate over 12 to 120 mg/s by orifice flow test (PDF 27); advertised 0.2% of rate at high flow. Outer wall temperature: conduction (lead) loss error under 2% (Appendix C: about 18 K at 900 K surface, PDF 86), K-type thermocouple standard accuracy +-2.2 C; thermocouples uncalibrated, checked for mutual agreement; heating-current pick-up of up to about 130 C/V corrected by a linear voltage correction (PDF 35). Resistance model error 3.4% (high flux) and 0.2% (low flux); thermal conductivity model about 5%; ID uncertainty (Table 3-1 OCR shows +-1.2%, not image-checked; Case 2 of Table 3-2 uses a 5% ID reduction). Radiative loss under 1% of power at 15 W/mm2 (75 mW), free convection 67 mW, axial conduction negligible (>2 orders), contact-resistance check: measured vs calculated resistance differed 20% at low flux to under 2% at high flux (PDF 31). Accumulated error on bulk Nu, film Re and fluid temperature from Table 3-2 (baseline run 4017, two points): values OCR-garbled, not transcribed; the thesis plots error bars equal to the largest of four values per column. Resistance model is known to bias inside-wall temperature low and Nu high at high flux (PDF 36).

## Observed behaviour
100 atm (reduced pressure 1.62): "severely degraded and enhanced" heat transfer driven by the pseudo-critical temperature; wall temperature at one station rose then dropped abruptly as power increased, bulk Nu jumped up to about 300% (in two cases an order of magnitude) after the transition; low-frequency pressure oscillations observed, transition mechanism unexplained (laminar to partly turbulent suspected, PDF 46-48). Run 4010 held the wall at about T_pc over a range of flux then rose near 25 W/mm2. 300 atm (reduced pressure 4.86): pseudo-critical point had no significant role, smooth laminar to turbulent transition, Nu strongly position (x/d) and film-Re dependent, collapse at fully turbulent/downstream; transition near film Re 10000. At many conditions at 300 atm bulk Nu exceeded the engine's anticipated values by about a factor of four (PDF 75). Buoyancy judged negligible at this scale.

## Coking and deterioration
Residence time in the tube about 1e-4 s (OCR "10^-4", PDF 58; literature quoted: products H2, CO, CH4, acetaldehyde at similar T but residence seconds). Test section 017 (after final run 4017, 770 C, 125 W/mm2, tube buckled from thermal stress) was cut by wire EDM and examined by SEM, backscatter and EDS: inside wall spectrum Fe, Cr, Ni with trace others, identical to the cross-section; detector cannot see carbon (elements heavier than Na only) and the beam penetrates about 1 micrometre, so the thesis states there was "no direct evidence for or against" carbon and concludes carbon deposition in appreciable amount is unlikely (PDF 58-60). Backscatter result inconclusive (viewing-angle artefact). This is absence of detection by a method blind to carbon, at residence times far shorter than a rocket regen channel, so it is weak evidence for IPA/ethanol coking at TC-A residence times. Thermal stress analysis (App A, OCR only): calculated stress exceeded handbook 304 strength at the heat fluxes achieved; attributed to cold-worked tube strength; heat flux limited to 125 W/mm2 for that reason (PDF 17, 78).

## Data tables (CSV, all image-checked, per-row consistency checks pass)
Raw measured data, not reduced Nu: voltage, current, power, resistance, thermocouple temperatures, heat flux. No bulk Nu, film Re or bulk temperature table is printed. Nu and Re exist only in figures (Fig 3-9 to 3-23), not digitised.
- data/extracted/coolant/lopata_table3-3_test_conditions.csv (10 runs)
- lopata_tableD1_run3017.csv (38 rows, 300 atm, 71 mg/s, test section 017, 100 micrometre ID)
- lopata_tableD2_run1017.csv (25 rows, 300 atm, 102 mg/s)
- lopata_tableD3_run4017.csv (28 rows, 300 atm, about 255 mg/s, per-row measured mass flow, to 125 W/mm2)
- lopata_tableD4_run2017.csv (34 rows, 300 atm, 121 mg/s)
- lopata_tableD5_run1010.csv (19 rows, 100 atm, 68 mg/s, section 010, 95 micrometre ID, includes T5 corrected)
- lopata_tableD6_run3010.csv (19 rows, 100 atm, 36 mg/s; row 7 T5corr and flux UNREADABLE, damaged glyph)
- lopata_tableD7_run4010.csv (29 rows, 100 atm, 76 mg/s)
- lopata_tableD8_run5017.csv (27 rows, 100 atm, 57 mg/s; run label inconsistent, probably run 5010 or 6010)
- lopata_tableD9_run1021.csv (14 rows, 100 atm, 60 mg/s, section 021)
Checks per row: R = V/I, P = I^2 R_calc, R_diff = R - R_calc. Other notes in each CSV header (T5 = 89 on D-3 row 3 as printed; "correction for T4" column meaning undefined in thesis).
Not transcribed: Table 3-1 and 3-2 (see above), Appendix E correlation plots, all figures.

## Errata and flags
1. Table D-8 caption "run #5017" with 1500 psig and section 010: should be a 100 atm run (5010 or 6010 in Table 3-3).
2. Reduced pressure stated vs Pc = 63 atm inconsistent (see Ranges).
3. Eq 1.4.6 OCR text reads Pr_f exponent unclear; image shows 0.1.
4. Valid-range statement of the modified correlation differs between Eq 4.4/4.5 and the summary.
5. Missing primaries cited: Kakac (Handbook of Single-Phase Convective Heat Transfer) as source of Eq 1.4.4, Valyuzhinich et al. (Eq 1.4.5), Hines and Wolf, Kalbaliev and Verdiev (oscillations): not in library; ethanol property source table not identified.
