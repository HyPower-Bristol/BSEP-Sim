# back-gier-massier1965 - Back, Massier and Gier, "Comparison of measured and predicted flows through conical supersonic nozzles, with emphasis on the transonic region", AIAA J. 3(9), September 1965, pp. 1606-1614

Author order as printed in the PDF byline and running heads is Back, Massier, Gier (the library folder and the task brief say Back-Gier-Massier; same paper).

DOI 10.2514/3.3216. Jet Propulsion Laboratory (JPL), Pasadena; received 8 Sep 1964, revised 17 May 1965. Contract NAS 7-100. (Page 9 of the PDF, printed p1614, carries the references and the start of an unrelated article.) Held: `data/external/library/back-gier-massier1965/back_gier_massier1965_aiaaj.pdf`, 9 PDF pp. (printed page = PDF page + 1605). Publisher copyright, internal use only. Extraction 2026-12-11; numbers checked against 130-400 dpi page images: yes. Data: `data/extracted/nozzle/back_gier_massier1965_{nozzle_geometry,Fig6_flow_coefficients_figure_digitised,Table1_sonic_line}.csv`. Feeds `cd_model_comparison_measured.csv`.

## Scope
Wall static-pressure surveys in conical nozzles with circular-arc throats, compared with one-dimensional isentropic flow and with Hall, Sauer and Oswatitsch-Rothstein predictions; also separation pressures, tap-size effects, flow coefficients, thrust ratios, sonic-line location and local mass flux (p1606-1613). Air; stagnation pressure 45-250 psia; stagnation temperature 530 R (uncooled) and 1500 R (cooled walls); data reported at 520-550 R and 1500 R (p1606). Products of methanol combustion used for the hot flow are treated as air: gamma 1.34 vs 1.35, molecular weight 28.6 vs 29.0 (p1607).

## Nozzles (CSV `back_gier_massier1965_nozzle_geometry.csv`; Figs 1-3 annotations)
| nozzle | conv / div half-angle | rth (in) | rc (in) | R = rc/rth | eps_c | eps_E | throat z (in) | Tt (R) | test pt (psia) | Source page |
|---|---|---|---|---|---|---|---|---|---|---|
| 30-15 | 30 / 15 | 0.902 | 1.800 | 2.0 | 7.90 | 2.66 | 3.573 | 1500 cooled, Tw/Tt 0.41-0.64, delta/R about 0.25, l/D 3.60 | 44.8-150.6 (Fig 1 legend) | Fig 1, p1608 |
| 45-15 | 45 / 15 | 0.800 | 0.500 | 0.625 | 9.76 | 6.63 | 2.554 | 1500 cooled, Tw/Tt 0.40-0.59, delta/R about 0.45, l/D 8.4 | 45.1-250.2 (Fig 3 legend) | Fig 3, p1610 |
| 2.51-1, 1.64-1, 4.02 family | convergent half-angle not stated / 15 | 0.775 | 1.55 | 2.0 | 4.02 / 2.51 / 1.64 | 3.02 / 2.51 / 3.78 (inset table) | not read | about 520 uncooled | 39-152 | Fig 2, p1609 |
Tangency positions printed agree with rth and rc (e.g. 45-15: 2.554 - rc sin 45 = 2.200; 2.554 + rc sin 15 = 2.683). The other nozzles (30-15 with 0.040-in. taps, 2.51-1 etc.) have the same R = 2 as the 30-15 nozzle. Static-pressure taps: 0.040, 0.020, 0.020 in. for the 30-15, 2.51-1 and 45-15 nozzles (p1607); static pressure accuracy (error) estimate "less than 1 percent" through the throat and divergent regions and most of the convergent region (p1607).

## Measured flow coefficients (c_d = mdot/mdot_1)
- Definition (p1612 Eq 4 and Fig 6): measured mass-flow rate over the one-dimensional isentropic flow, gamma = 1.35, Tt = 1500 R (cooled walls) (p1611-1612, "VII. Flow Coefficients"). Mass flow measured with an orifice (air) and a rotameter (methanol); total mass flow accuracy "estimated to be 1 percent at stagnation pressures above about 100 psia"; at lower pressure the readings are less accurate (p1607 col 1). Not stated whether 1 percent is a bound or 1 sigma. No measured C_d table is printed: the data exist only as Fig 6 (p1612, PDF p7).
- Text (p1612): at the lower stagnation pressures there is appreciable scatter, partly mass-flow errors; at higher pressures the scatter is less and for both nozzles c_d is "approximately between 0.98 and 1.0". Flow separation inside the nozzle occurs below about 75 psia (30-15) and below about 250 psia (45-15) (arrows in Fig 6; separated flow downstream of the throat does not by itself change throat mass flow but the paper marks it).
- Digitised from Fig 6: `back_gier_massier1965_Fig6_flow_coefficients_figure_digitised.csv` (32 circles 30-15; 28 triangles 45-15; resolution about +-0.003 in c_d, +-3 psia; overlapping triangle clusters at about 75, 150, 200, 250 psia estimated). Summary at pt >= 100 psia (the 1 percent accuracy regime): 30-15 n = 12, mean 0.9868, SD 0.0096, range 0.962-0.996; 45-15 n = 13, mean 0.9807, SD 0.0085, range 0.961-0.993. The 45-15 flow coefficient points at pt >= 150 psia lie at 0.975-0.993. A few low-pressure 30-15 points exceed 1.0 (up to about 1.005), above the 1 percent bound: attributed by the paper to flow-rate errors.
- Paper's own predictions drawn in Fig 6: Hall Eq (4) = 0.9943 for the 30-15 nozzle (text p1612: "in fair agreement"); for the 45-15 nozzle, Eq (4) with only the first term, dashed at 0.937 (checked: 1 - (1.35 + 1)/(96 x 0.625^2) = 0.9373), which the paper says is below the data and identical to the Sauer or Oswatitsch-Rothstein prediction (p1612 col 1). The note that "the Hall solution diverges for r_c/r_th < 1" is on p1609 and p1612.
- Eq (4) is Hall's axisymmetric mass-flow series as printed: c_d = 1 - (gamma+1)(rth/rc)^2 [ 1/96 - (8 gamma + 21)/4608 (rth/rc) + (754 gamma^2 + 1971 gamma + 2007)/552960 (rth/rc)^2 - ... ] (p1612 col 1; the leading bracket term is printed as "96", fraction bar lost in the print; read as 1/96, consistent with the dashed 0.937 line). This is an independent 1965 reprint of the Hall Eq 92 / JPL TR 32-654 coefficients (4608; 1971; 2007; 552960), supporting hall1962.md.

## Other measured quantities
- Wall static-pressure ratio distributions p/pt for all nozzles (Figs 1-4, 8): figure only, not digitised (many overlapping markers; the paper's curves a-e overlap the data). Paper's read: deviations from 1-d flow up to 30 percent (30-15) and 45 percent (45-15) below the 1-d pressure just downstream of the throat (p1608, p1611 and Conclusions 1, p1613).
- Static-hole size (Fig 4, p1611): 0.010-in. vs 0.040-in. taps differ most in the transonic region; smaller tap reads lower; unresolved true static pressure ("probably slightly higher than the true ones" wording refers to the plotted data, p1611). Axial-position uncertainty 0.002 in. changes the percentage difference by 0.1 at most.
- Sonic line (Table 1, p1613; CSV `back_gier_massier1965_Table1_sonic_line.csv`): axial distance xi upstream of the geometric throat of the sonic-line / boundary-layer-edge intersection, in throat radii. 30-15: experiment 0.15-0.16, Eq (6) 0.19, Hall 0.16. 45-15: experiment 0.13-0.14, Eq (6) 0.34, Hall not applicable. Experimental xi is taken where the Mach number from the measured wall pressure (gamma = 1.35) reaches 1.
- Mass flux ratio (Fig 8, p1613), thrust ratio (Fig 7, Eq 5, p1613): figure only; not digitised.
- Separation (Fig 5): ps/pa vs Ms, 30-15 and 45-15 nozzles, hot-flow cooled wall 5-10 percent below cold flow (p1611-1612). Not extracted here (see N-3).

## Comparison with Hall and other theories (as the paper states it)
- 30-15, R = 2: Hall (curve c) agrees well with the measured wall pressure in the throat vicinity and is inferior near the circular-arc/conical tangencies, where the boundary-condition requirement is not exactly met (p1609). Same for the other R = 2 nozzles (Fig 2): Hall's prediction depends only on throat configuration (R), not on inlet configuration.
- 45-15, R = 0.625: Hall's series diverges for R < 1, so its prediction is not applicable; the Sauer first-term prediction (Fig 3 curve d) is "considerably below the data"; Oswatitsch-Rothstein (curve e) also below the data (p1609-1611). 2-D flow predictions "adequate" for R = 2.0 but "inadequate" for R = 0.625 (Conclusions 1, p1613). Deviations from 1-d flow in the throat region: as large as 30 and 45 percent for R = 2.0 and 0.625.
- Sonic line: Eq (6) over-predicts xi for the 30-15 nozzle and by more than a factor of 2 for the 45-15; Hall agrees for the 30-15 (p1613 col 1).
- Mass flow: conclusion 7 (p1613): mass flow and thrust depend on the two-dimensionality of the transonic region, with boundary-layer effects relatively unimportant to expansion-area ratios of 6.6. Boundary-layer displacement thickness delta* became negative upstream of the throat for the cooled, accelerated flow (p1609).

## Errata found
- Eq (6) (p1613): printed xi/rth = [(gamma + 1)/2]^(1/2) (rth/rc)^(1/2) gives 0.77 (R = 2) and 1.37 (R = 0.625) at gamma = 1.35, but the tabulated Eq (6) values are 0.19 and 0.34, which are reproduced only by [(gamma + 1)/32 x rth/rc]^(1/2) (0.1916; 0.3428). Same (gamma+1)/2 vs (gamma+1)/32 discrepancy as in JPL TR 32-654 (conflict list item 2): Hall derivation (hall1962.md) gives /32. Table 1 is self-consistent with /32. Probable print erratum (image-checked at 400 dpi).
- Eq (4) leading term prints "96" for 1/96 (see above).
- Fig 2 inset table: eps_E vs the exit labels is ambiguous (see CSV note); not an erratum as such.

## Validity (as stated)
Air at about 520-550 R and 1500 R only; Tt 2000 R mentioned in the introduction (p1606) but data not reported; stagnation pressure 45-250 psia; conical divergence 15 deg; convergence half-angles 30 and 45 deg (and 2.51-1 family). The paper gives no uncertainty for the digitised c_d beyond the 1 percent mass-flow accuracy.

## Transcription doubts
- Fig 6 clusters of overlapping triangles: counts and individual values are estimated (see CSV header). Means at pt >= 100 psia depend on that reading at the +-0.002 level.
- Fig 2 inset table: three rows copied as printed; which exit label belongs to which nozzle is UNREADABLE.
- The 45-15 flow-coefficient data may overlap the 1969 note's 0.985 average (not stated).
