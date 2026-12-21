# IPA (2-propanol) and LOx thermochemical source extraction

Phase 0b, domain `thermochem`. Extraction date 2026-12-11. Machine-readable values: `data/extracted/thermochem/ipa_lox_values.csv` (same source keys). Paywalled or unavailable primaries: `docs/sources/thermochem/MISSING_ipa_lox.md`.

Rules applied: no invented values; "via WB" means the primary paper was NOT read and the value/attributes come only from the NIST WebBook listing; "derived" means computed by the extractor, not a source value; "image checked" means the cell was compared against a rendered page image. Quotes kept under 15 words.

## 0. What was read directly vs. through a compiler

| Key | Document | Read how |
|---|---|---|
| WB_IPA_M1/M2/M4 | NIST Chemistry WebBook SRD 69, 2-propanol (C67630), Mask=1 (gas), 2 (condensed), 4 (phase change), `https://webbook.nist.gov/cgi/cbook.cgi?ID=C67630&Units=SI&Mask=N` | raw HTML fetched and table-parsed 2026-12-11 (no image) |
| WB_O2_M1/M4 | same, oxygen (C7782447) | same |
| WB_FLUID_O2 | NIST WebBook fluid page oxygen, `https://webbook.nist.gov/cgi/fluid.cgi?ID=C7782447` (isobar/isotherm tables, 6 digits) | raw HTML, Schmidt-Wagner EOS |
| CHAO86 | Chao, Hall, Marsh, Wilhoit, J. Phys. Chem. Ref. Data 15(4), 1369 (1986), doi 10.1063/1.555769 (NIST SRD reprint PDF, 69 pp) | full text read; Tables 7, A-25, A-26 image checked |
| ALBERTY87 | Alberty, Chung, Flood, J. Phys. Chem. Ref. Data 16(3), 391 (1987), doi 10.1063/1.555804 (SRD reprint, 28 pp) | Table 12 image checked |
| DOMALSKI96 | Domalski, Hearing, J. Phys. Chem. Ref. Data 25(1), 1 (1996), doi 10.1063/1.555985 (SRD reprint, 524 pp) | pp 80-81 image checked |
| STEWART91 | Stewart, Jacobsen, Wagner, J. Phys. Chem. Ref. Data 20(5), 917 (1991), doi 10.1063/1.555897 (SRD reprint, 106 pp) | Tables 9, 10, 11 and Sec 2.5, 2.6, 3, 4, 7 image checked (100-130 dpi) |
| KERSCHER24 | Kerscher et al., Int. J. Thermophys. 45, 8 (2024), doi 10.1007/s10765-023-03294-z (open access) | Table 1, 2 image checked |
| POLIKHRONIDI19_TML | Polikhronidi, Batyrova, Magee, Abdulagatov, J. Chem. Thermodyn. 135, 155-174 (2019); NIST TRC ThermoML XML `https://trc.nist.gov/ThermoML/10.1016/j.jct.2019.03.023.xml` | XML numeric fields only; paper itself not read |
| BURCAT | Burcat & Ruscic Third Millennium thermodynamic database, `https://respecth.hu/burcat/BURCAT.THR` (header: species last added 3 Jan 2023) | text; entry at file lines 12267-12271 (2-propanol) and 31972-31976 (O2 gas) |
| TP2002 | McBride, Zehe, Gordon, NASA/TP-2002-211556 (`data/literature/ntrs/20020085330.pdf`) | image checked |
| TM4513 | McBride, Gordon, Reno, NASA TM-4513 (19940013151) | image checked at 250 dpi (fax quality) |
| RP1311 | Gordon, McBride, NASA RP-1311 Part II (19960044559; reference 19960044559 is "McBride & Gordon 1996" cited by TP-2002 for O2(L)) | image checked |
| COOLPROP_O2 | CoolProp `dev/fluids/Oxygen.json` (GitHub master) | JSON; used only for provenance keys |

Note: Wiberg et al. were not located (no entry in the WebBook for 2-propanol; no search result). ATcT website returned HTTP 403; the only ATcT value seen is quoted inside the Burcat entry. CoolProp has no isopropanol fluid file (404). NIST WebBook fluid-property tables do not exist for 2-propanol.

CHAO86 title: "Thermodynamic Properties of Key Organic Oxygen Compounds in the Carbon Range C1 to C4. Part 2. Ideal Gas Properties" (authors Jing Chao, Kenneth R. Hall, Kenneth N. Marsh, Randolph C. Wilhoit; Thermodynamics Research Center, Texas A&M).

## 1. 2-Propanol, standard enthalpy of formation, liquid, 298.15 K

All three are from the WebBook condensed-phase page (Mask=2), method code Ccb (combustion calorimetry). Unit kJ/mol.

| Value | Unc. | Method | Primary (not read) | WebBook locator |
|---|---|---|---|---|
| -317.0 | 0.3 | Ccb | Chao & Rossini, J. Chem. Eng. Data 10, 374-379 (1965) ("see Rossini 1934" = J. Res. NBS 13, 189-197) | Mask=2, dfH liquid |
| -318.2 | 0.71 | Ccb | Snelson & Skinner, Trans. Faraday Soc. 57, 2125-2131 (1961) | Mask=2, dfH liquid |
| -318.7 | none | Ccb | Parks, Mosley, Peterson, J. Chem. Phys. 18, 152 (1950) ("see Parks & Moore 1939", J. Chem. Phys. 7, 1066-1067) | Mask=2, dfH liquid |

Enthalpy of combustion, liquid (Mask=2): -2006.9 +/- 0.2 (Chao & Rossini 1965), -2005.8 +/- 0.4 (Snelson & Skinner 1961), -2005.1 (Parks et al. 1950). NIST notes its simple recalculation of dfH(l) from these without Washburn corrections gives -316.9, -318.1, -318.7 respectively. Calorimetry details (sample purity, bomb conditions) unavailable: primaries not read.

## 2. 2-Propanol, standard enthalpy of formation, gas, 298.15 K

| Value (kJ/mol) | Unc. | Method | Source | Locator |
|---|---|---|---|---|
| -272.8 | none | Eqk (equilibrium, secondary alcohol + H2 + ketone) | Buckley & Herington, Trans. Faraday Soc. 61, 1618-1625 (1965), via WB | WB Mask=1 |
| -271.1 | none | NIST-computed | Chao & Rossini 1965 liquid (-317.0) + dvapH 45.9 (Snelson & Skinner), via WB | WB Mask=1 comment |
| -272.3 | 0.92 | Ccb | Snelson & Skinner 1961, via WB | WB Mask=1 |
| -272.8 | none | NIST-computed | Parks et al. 1950 liquid (-318.7) + 45.9, via WB | WB Mask=1 comment |
| -272.59 | not stated in table | Benson-type isomer-group evaluation, ideal gas | Alberty, Chung, Flood 1987 | Table 12, PDF p20 (journal p409), row 2-propanol, 298.15 K column; image checked: yes |
| -272.7 | not stated | evaluation | TRC (6/87) as quoted in Burcat entry | BURCAT lines 12267-12271 |
| -272.8 | 0.35 | ATcT (version not stated) | quoted in the same Burcat entry; ATcT not accessed | same |
| -274.5 | 8 | G3B3 computation | quoted in the same Burcat entry | same |

Burcat entry also gives HF0 = -248.59 kJ/mol (TRC 6/87), Cp polynomial basis "CHAO et al. JPCRD 15 (1986), 1369", and 200-6000 K fit error 0.56% in Cp at 200 K.

### NASA CEA data for C3H8O,2propanol

NASA/TP-2002-211556 (image checked: yes):
- Table B1 (continued), PDF p24 (printed p16): MW 60.09502; H(0) -289.965 kJ/mol; DfH(0) -248.592 kJ/mol; DfH(298.15) -272.700 kJ/mol; Cp(298.15) 89.596 J/(K mol); H(T)-H(0) 17.265 kJ/mol; S(298.15) 309.226 J/(K mol).
- Appendix D thermo.inp listing, PDF p103 (printed p95): comment line "Hf:TRC(6/87) w5030. Chao,1986."; entry header `2 g 2/00 C 3.00H 8.00O 1.00 ... 60.0950200 -272700.000` (J/mol; entry date 2/00). NASA-9 format, exponents -2.0 -1.0 0.0 1.0 2.0 3.0 4.0 0.0, H298-H0 field 17264.775 J/mol in both ranges.

Range 200.000-1000.000 K coefficients (a1..a7 then b1, b2):
`-3.386510240D+05 6.106048000D+03 -3.791418040D+01 1.530494531D-01 -1.864354461D-04 1.213257738D-07 -3.220433490D-11 | -6.279959350D+04 2.334322610D+02`

Range 1000.000-6000.000 K:
`6.001074750D+06 -2.505876830D+04 4.622096120D+01 -4.272466310D-03 7.693678770D-07 -7.450584840D-11 2.998959935D-15 | 1.148518732D+05 -2.796132222D+02`

NASA TM-4513 (1993), Table II, PDF p26 (printed p22): entry `C3H8O,2propanol L 9/88 C 3.H 8.O 1.` 200-6000 K, MW as printed 60.09592 (differs from 60.09502 in TP-2002; likely a print/OCR digit, image not conclusive), source tags "Chao (1986)" and "TRC(6/87) w-5030", last line item -3.27980843E+04 (= Hf/R in K; times 8.31434 gives -272.7 kJ/mol). The seven NASA-7 coefficients printed in TM-4513 are not transcribed because individual digits are ambiguous at 250 dpi.

Nothing in TM-4513 or TP-2002 gives a liquid IPA entry. TP-2002 has no liquid IPA reactant; TM-4513 has no O2(L).

## 3. Enthalpy of vaporisation

At 298.15 K:

| Value (kJ/mol) | Unc. | Source | Locator | Note |
|---|---|---|---|---|
| 45.9 | not stated | Snelson & Skinner 1961, implicit in WB comments | WB Mask=1 | equals -272.3 - (-318.2) |
| 45.50 | none | Chao 1986 (values selected by Majer unless noted; Part III "in preparation") | Table A-26, journal p1436, PDF p69; image checked: yes | |
| 45.39 | n/a | DERIVED by extractor from Majer & Svoboda 1985 correlation as listed on WB | WB Mask=4: A=53.38 kJ/mol, alpha=-0.708, beta=0.6538, Tc=508.3 K, 298-380 K | assumed form A exp(-alpha Tr)(1-Tr)^beta; reproduces experimental 39.85 at 355.4 K as 39.93 |
| 45 | 3 | average of 11 values | WB Mask=4 dvapH(standard conditions) | temperature unstated |

At and near the normal boiling point (355.4-355.5 K), from WB Mask=4 (all via WB, primaries not read): 39.85 (355.4 K, Majer & Svoboda 1985); 39.8 (355 K, Wormald & Vine 2000); 39.8 +/- 0.1 (355 K, Berman, Larkam, McKetta 1964, calorimetric); 39.8 (355 K, Hales, Cox, Lees 1963); 42.0 (355 K, Stephenson & Malanowski 1987, from 347-368 K vapour-pressure fit). Other rows in the CSV: 45.7 at 288 K (Wilhoit & Zwolinski 1973); 43.40 +/- 0.08 at 324.11 K (Williamson & Harrison 1957); 43.2 at 324 K, 41.7 at 339 K (Hales et al.); 42.7/41.0/39.8/38.9 (+/-0.1) at 330/346/355/363 K (Berman et al.); 29.7, 23.7, 16.5, 10.5 at 423, 453, 483, 503 K (Wormald & Vine 2000).

Vaporisation-enthalpy closure (liquid dfH = gas dfH - dvapH; arithmetic by extractor, no source chooses among them):

| gas dfH | with dvapH 45.9 | with 45.50 | with 45.39 |
|---|---|---|---|
| -272.7 (TRC 6/87, CEA, Burcat) | -318.6 | -318.2 | -318.09 |
| -272.59 (Alberty) | -318.49 | -318.09 | -317.98 |
| -272.3 (Snelson & Skinner) | -318.2 | -317.8 | -317.69 |
| -272.8 (Buckley & Herington; ATcT quote) | -318.7 | -318.3 | -318.19 |
| Chao & Rossini liquid -317.0 implies gas | -271.1 | -271.5 | -271.6 |

The gas values -272.3 to -272.8 close with the Snelson & Skinner and Parks liquid values (-318.2, -318.7) within about 0.5 kJ/mol for any dvapH in the 45.4-45.9 range. The Chao & Rossini liquid value (-317.0) closes with none of the gas values (needs gas near -271.1 to -271.6).

## 4. Liquid heat capacity, 2-propanol

WB Mask=2 table with evaluation grades from Domalski & Hearing 1996 (pp 80-81, PDF p81-82, image checked: yes). Cp,liquid in J/(mol K); no uncertainties are given by WB or Domalski entries.

| Cp | T (K) | Primary | Domalski grade / note |
|---|---|---|---|
| 154.43 | 298.15 | Andon, Counsell, Martin, Trans. Faraday Soc. 59, 1555 (1963); 10-330 K | A |
| 149.75 | 292.84 | Kelley, J. Am. Chem. Soc. 51, 1145 (1929); 16-298 K, unsmoothed | A |
| 154.0 | 298 | Ginnings & Corruccini, Ind. Eng. Chem. 40, 1990 (1948); 0-200 C | B |
| 154.75 | 298.15 | Brown & Ziegler, J. Chem. Eng. Data 24, 319 (1979); 185-304 K, equation only | B |
| 161.2 | 298.15 | Roux et al., J. Solution Chem. 9, 629 (1980) | B |
| 162.8 | 298.2 | Katayama, Kagaku Kogaku 26, 361 (1962); 10-60 C | B |
| 163.6 | 298 | Trew & Watkins, Trans. Faraday Soc. 29, 1310 (1933) | B |
| 159.99 | 298.04 | Zhdanov, Zhur. Obshch. Khim. 15, 895 (1945); unsmoothed | C |
| 172.4 | 303.2 | Phillip, Proc. Indian Acad. Sci. A9, 109 (1939) | C |
| 169.9 | 303 | Williams & Daniels, J. Am. Chem. Soc. 46, 903 (1924); 303-323 K, equation only | C |
| 180.3 | 324 | Swietoslawski & Zielenkiewicz, Bull. Acad. Pol. Sci. 6, 367 (1958); mean 21-81 C | C |
| 180.3 | 298.1 | Parks, Kelley, Huffman, J. Am. Chem. Soc. 51, 1969 (1929); extrapolated | C |
| 151.0 / 152.3 | 293.1 | Parks & Kelley 1928 / 1925; 71-293 K, unsmoothed | B (Cp), C (S) |
| 165.6 | 311.6 | Grigor'ev, Yanin, Rastorguev, Tr. GIAP 54, 57 (1979); 311-453 K, p=0.98 bar (title as printed by WB: "Thermophysical parameters of alcohols") | not in Domalski pp 80-81 |

Liquid Cp above about 330 K and up to near-critical: only the Grigor'ev point (165.6 at 311.6 K, range reaches 453 K but "results" for the range not in WB) is listed. Higher-T sources existing but not accessed: Ginnings & Corruccini 1948 (0-200 C enthalpy), Wormald & Vine 2000 (enthalpy increments to 563.2 K, 11.3 MPa), Polikhronidi et al. 2019 (isochoric Cv, 317-525 K, ThermoML holds 741 Cv points, not extracted), Scalabrin & Stringari 2009 EoS. See MISSING file.

Gas Cp at 298.15 K: 89.32 +/- 0.15 J/(mol K) (WB Mask=1, TRC 1997; Chao 1986 Table 7, journal p1382), CEA TP-2002 89.596 (see Conflicts). Chao Table 7 also: H(298.15)-H(0) = 17266 (45) J/mol, S(298.15)-S(0) = 309.20 (0.34) J/(mol K), Cp 46.04(0.24) at 100 K ... 190.97(0.15) at 1000 K.

## 5. Combustion, see Section 1.

## 6. Critical properties, normal boiling point, fusion

| Quantity | Value | Unc. | Source | Locator |
|---|---|---|---|---|
| Tboil | 355.5 K | 0.4 | average of 102/118 values | WB Mask=4 |
| Tfus | 185.75 K / 185.35 K | 0.5 (TRC) / none | Ogimachi et al. 1961 / API RP50 1958, via WB | WB Mask=4 |
| Ttriple | 184.9 K | 0.6 | average of 6 values | WB Mask=4 |
| dfusH | 5.410 kJ/mol at 185.20 K | none | Andon et al. 1963 (Domalski grade A) | WB Mask=4, Domalski p81 |
| Tc | 509 K | 2 | average of 19/20 values | WB Mask=4 |
| Tc | 508.3 K | none | Gude & Teja 1995 (as cited in Kerscher 2024 Table 1, PDF p3); same Tc in Majer-Svoboda equation | KERSCHER24 Table 1; WB Mask=4 |
| Tc | 508.72 K | 0.51 (expanded, 95%) | Polikhronidi et al. 2019, derived from PVT data | ThermoML no.1 |
| Pc | 49 bar | 5 | average of 10 values | WB Mask=4 |
| Vc | 0.222 l/mol | none | Gude & Teja 1995 | WB Mask=4 |
| Vc | 0.223 l/mol | 0.003 (TRC) | Ambrose, Counsell, Lawrenson, Lewis 1978 | WB Mask=4 |
| rho_c | 4.51 mol/l | 0.02 | Gude & Teja 1995 | WB Mask=4 |
| rho_c | 4.54 mol/l | none | Teja et al. 1989 | WB Mask=4 |
| rho_c | 4.538 mol/l | none | Ambrose & Townsend 1963 | WB Mask=4 |
| rho_c | 268.82 kg/m3 | 5.35 (expanded, 95%) | Polikhronidi et al. 2019, from PVT data | ThermoML no.2 |

No critical pressure from a single primary source was obtained (only the 49 +/- 5 bar average); Gude & Teja 1995 and Ambrose & Townsend 1963 are the likely sources but are not accessible.

## 7. Liquid density versus T

Kerscher et al. 2024 (vibrating-tube densimetry, liquid close to saturation, 278-423 K), Eq. 3 and Table 2 (image checked: yes), T in K:

rho_L = rho0 + rho1 T + rho2 T^2 + rho3 T^3, with rho0 = 1161.73 kg/m3, rho1 = -2.5804 kg m^-3 K^-1, rho2 = 7.2987e-3 kg m^-3 K^-2, rho3 = -9.8196e-6 kg m^-3 K^-3; AARD of the fit 0.006%.

Instrument uncertainty (k=2): 0.02% (DMA 5000 M, T <= 353 K, 0.1 MPa), 0.1% (DMA 4200 M, above 353 K, pressure slightly above vapour pressure); T uncertainty 0.01 K / 0.03 K. Derived evaluations by the extractor (not source values): 797.48 (278 K), 780.94 (298.15 K), 758.68 (323.15 K), 725.63 (355.5 K), 632.95 kg/m3 (423 K). The paper compares against the Scalabrin & Stringari JPCRD 38, 127 (2009) EoS but does not tabulate it. No density source covering 423 K to critical, and no compressed-liquid density vs p, was obtained. Saturated liquid/vapour densities near the critical point exist in Polikhronidi 2019 (ThermoML numeric data exist but were not extracted).

## 8. Vapour pressure

WB Mask=4 Antoine form log10(P/bar) = A - B/(T/K + C), coefficients "calculated by NIST from author data":
- Ambrose & Townsend 1963 (J. Chem. Soc. 3614): 395.1-508.24 K, A = 4.57795, B = 1221.423, C = -87.474.
- Biddiscombe et al. 1963 (J. Chem. Soc. 1954): 329.92-362.41 K, A = 4.8610, B = 1357.427, C = -75.814.
Chao 1986 Table A-26 lists 0.0602 in the column headed P^c at 298.15 K (journal p1436); column meaning is not defined there; interpreted (INTERPRETATION) as vapour pressure at 298.15 K in bar. No source gives the vapour pressure from 298 to 330 K or a full-range equation (Ambrose, Counsell, Davenport 1970 Chebyshev representation not accessed).

## 9. Liquid oxygen

### 9.1 CEA liquid-oxygen reactant

| Item | Value | Source | Locator |
|---|---|---|---|
| Assigned enthalpy of O2(L) | -12.979 kJ/mol (-12979.000 J/mol) at 90.17 K, MW 31.99880 | TP-2002-211556 | Table B3 (concluded), PDF p49 (printed 41); Appendix D reactants, PDF p288 (printed 280); image checked: yes |
| Source note in TP-2002 | "Oxygen. McBride,1996 pp85,93." entry code `0 g 6/96` | TP-2002 | PDF p288 |
| Source note in RP-1311 Part II | "Hvap: TRC m-10, 12/63. JANAF Prop.Ser.D, 3/66." entry code `0 1 4/95`, value -12979.000 at 90.17 | RP-1311 | Table C.2 (concluded), PDF p95 (printed 89); image checked: yes |
| Build-up | boiling point 90.17 K; assigned enthalpy -12.979; H298.15 - H_bp (gas) 6.065; H_bp - H_bp,real 0.094 (header as printed); dHvap 6.820 kJ/mol; liquid density 1.149 g/cm3 | RP-1311 | Table C.1 (concluded), PDF p91 (printed 85); image checked: yes |

Arithmetic check by extractor: -(6.065 + 0.094 + 6.820) = -12.979. The meaning of the 0.094 column (gas non-ideality at the boiling point) is an interpretation. There is no heat-capacity polynomial for O2(L): RP-1311 p59 (text, "only one enthalpy value is given") and TP-2002 give one enthalpy at one T. CEA therefore carries no subcooling or pressure dependence for LOx; liquid cp and density must come from the EOS below. TP-2002 gives no density for LOx; RP-1311 gives 1.149 g/cm3.

### 9.2 Equation of state and sources

NIST WebBook fluid page (oxygen): equation of state Schmidt & Wagner, Fluid Phase Equilib. 19, 175-200 (1985), doi 10.1016/0378-3812(85)87016-3, "also published in" Stewart, Jacobsen, Wagner, J. Phys. Chem. Ref. Data 20(5), 917-1021 (1991). Stated uncertainties (WB): 0.15% vapour pressure, 0.1% density, 2% heat capacity, 1% speed of sound, except in the critical region. Auxiliary ideal-gas Cp0 refit by R. Span to include electronic contribution to 2000 K (WB note). CoolProp Oxygen.json cites keys Schmidt-FPE-1985 and Stewart-JPCRD-1991, T_max 2000 K in file.

Stewart et al. 1991 (read in full-text reprint): fundamental equation valid from the freezing line to 300 K, pressures to 80 MPa (Sec 7, PDF p22, journal p937); density +/-0.1%, Cv +/-2%, sound speed +/-1% outside the critical region; saturated-liquid Cp within 1% of Goodwin & Weber derived values (Sec 7). The tables use the Schmidt-Wagner equation; the Stewart-Jacobsen formulation is the comparison alternative. Ideal-gas enthalpy and entropy reference values from "CODATA Bulletin No. 28" (Sec 5, PDF p30; digit of the Bulletin number read from OCR text layer, not image-checked).

Fixed points (Stewart Sec 2.5, 2.6): Tc = 154.581 K (IPTS-68, corrected from Weber's 154.576 K IPTS-48), Pc = 5.043 MPa, rho_c = 13.63 mol/dm3, triple point 54.361 K and 146.33 Pa. WB fluid page: Pc 50.430 bar, Dc 436.1 kg/m3, acentric factor 0.0222, normal boiling point 90.1878 K. WB Mask=4: Tboil 90.2 K (Streng 1971); Tc 154.58 +/- 0.0015 K (Pentermann & Wagner 1978, Wagner et al. 1976), 155.15 K (Cardoso 1915); Pc 50.43 bar (Wagner et al. 1976); rho_c 13.60 mol/l (Pentermann & Wagner 1978); Antoine A/B/C 3.85845/325.675/-5.667 (54.36-100.16 K) and 3.9523/340.024/-4.144 (54.36-154.33 K) (Brower & Thodos 1968), same form as IPA.

Ancillary equations (Stewart Sec 3, image checked: yes), tau = (Tc - T)/Tc, Tc = 154.581 K, Pc = 5.0430 MPa, rho_c = 13.63 mol/dm3:
- Eq. 7 (vapour pressure, Wagner et al. 1976): ln(P/Pc) = (Tc/T)(n1 tau + n2 tau^1.5 + n3 tau^3 + n4 tau^7 + n5 tau^9), n1 = -6.043938, n2 = 1.175627, n3 = -0.994086, n4 = -3.456781, n5 = 3.361499 (PDF p10, journal p925).
- Eq. 8 (saturated vapour density, Ewers): ln(rho''/rho_c) = n1 tau^(1/3) + n2 tau^(2/3) + n3 tau + n4 tau^(5/3) + n5 tau^4 + n6 tau^9, n1 = -1.498431, n2 = -2.116826, n3 = -0.905713, n4 = -5.659990, n5 = -18.90964, n6 = -53.780774 (journal p925). Applies 69-149 K per p924.
- Eq. 10 (saturated liquid density, Schmidt): rho'/rho_c = 1 + n1 tau^(1/3) + n2 tau^(2/3) + n3 tau^3, n1 = 1.507678, n2 = 0.85810805, n3 = 0.19035504, triple point to 149 K per p924 (PDF p11, journal p926).
- Ideal-gas Cp0 (Eq. 11, journal p926): Cp0/R = N1 T^-1.5 + N2 + N3 T^2 + N4 u^2 e^u/(e^u-1)^2 + N5 (2/3) eta^2 e^-eta / [1 + (2/3) e^-eta]^2, u = N6/T, eta = N7/T, N1 = 1.06778, N2 = 3.50042, N3 = 0.166961e-7, N4 = 1.01258, N5 = 0.944365, N6 = 2242.45, N7 = 11580.4. The Eq. 12 alternate (Stewart-Jacobsen) is not transcribed. The Table 4 fundamental-equation coefficients (journal p928) are not transcribed.

### 9.3 Saturated liquid oxygen at 90 K (Stewart Table 10, PDF p35, journal p950; image checked: yes)

p 0.09935 MPa; liquid: rho' 35.692 mol/dm3, h' -4275.8 J/mol, s' 94.02 J/(mol K), Cv 29.75, Cp 54.36 J/(mol K), sound speed 905 m/s; vapour: rho'' 0.13710 mol/dm3, h'' 2547.5 J/mol, s'' 169.83 J/(mol K). Enthalpy datum: ideal gas Table 9 gives H0(300 K) = 8736.4 J/mol, Cp0(300 K) = 29.385 (PDF p33, journal p948, not image-checked at cell level). Table 10 covers 54.3618-154.581 K.

NIST WebBook fluid (Schmidt-Wagner), RefState=DEF, 1.01325 bar, 90.1878 K: liquid rho 35.6630 mol/l, h -4.26761 kJ/mol, Cp 54.3776, Cv 29.7228 J/(mol K), sound 904.347 m/s, viscosity 194.672 uPa s, conductivity 0.150847 W/(m K); vapour h 2.54993 kJ/mol, rho 0.139602 mol/l (hvap 6.81754 kJ/mol, derived). At 90.18 K saturation (1.01242 bar): liquid h -4.26803 kJ/mol, rho 35.6642 mol/l. Ideal gas at 298.15 K, 0.001 bar: h 8.67999 kJ/mol (DEF datum). Derived by extractor: h(sat liq 90.18 K) - h(ideal gas 298.15 K) = -12.94802 kJ/mol. From Stewart tables: -4275.8 - 8682.04 (H0(298.15) interpolated from 8736.4 using Cp0) = -12957.8 J/mol at 90 K (about -12948 at 90.18 K after adding ~9 J for 0.18 K). The WB DEF datum sits about 2.0 J/mol below Stewart's (compare -4268.03 vs -4266.1 expected).

### 9.4 Compressed (subcooled) liquid oxygen, Stewart Table 11 (image checked: yes)

Columns: density (mol/dm3), enthalpy (J/mol), Cp, Cv (J/(mol K)). Pages: 1.0 MPa PDF p66 (journal p981); 5.0 MPa PDF p76-77 (p991-992); 10.0 MPa PDF p85-86 (p1000-1001). Full table covers pressures from 0.02 to 50 MPa (and beyond) at 2 K steps in the liquid; only 60-100 K at 1/5/10 MPa transcribed. Further isobars exist (e.g. 15-80 MPa up to the tabulated range).

| T (K) | rho 1 MPa | h 1 MPa | Cp 1 MPa | Cv 1 MPa | rho 5 MPa | h 5 MPa | Cp 5 MPa | Cv 5 MPa | rho 10 MPa | h 10 MPa | Cp 10 MPa | Cv 10 MPa |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 60 | 40.102 | -5872.0 | 53.48 | 34.85 | 40.250 | -5792.6 | 53.20 | 34.89 | 40.430 | -5693.2 | 52.89 | 34.95 |
| 70 | 38.701 | -5336.1 | 53.63 | 32.59 | 38.878 | -5259.2 | 53.38 | 32.80 | 39.091 | -5162.5 | 53.10 | 33.06 |
| 80 | 37.257 | -4799.6 | 53.71 | 31.09 | 37.472 | -4725.7 | 53.34 | 31.34 | 37.728 | -4632.4 | 52.94 | 31.63 |
| 90 | 35.754 | -4260.5 | 54.22 | 29.80 | 36.021 | -4191.3 | 53.63 | 30.06 | 36.333 | -4102.9 | 53.02 | 30.36 |
| 100 | 34.158 | -3713.1 | 55.40 | 28.68 | 34.497 | -3651.3 | 54.46 | 28.93 | 34.885 | -3570.6 | 53.52 | 29.24 |

Spot check (extractor): NIST fluid page at 10 bar gives density 40.1017, 38.7012, 37.2569, 35.7543, 34.1579 mol/l and Cp 53.476, 53.6296, 53.7101, 54.2155, 55.3993 at 60..100 K; at 100 bar 40.4300, 39.0912, 37.7281, 36.3331, 34.8853 mol/l and Cp 52.8908, 53.0992, 52.9367, 53.0188, 53.5164. All agree with the Stewart table rounded values; the WB enthalpies are offset by about +2.0 J/mol relative to Stewart (reference state).

NIST fluid page at 90.18 K for 1.01242 (sat), 34, 67, 100 bar liquid: rho 35.6642, 35.8889, 36.1030, 36.3076 mol/l; Cp 54.3769, 53.8646, 53.4174, 53.0238 J/(mol K).

Densities in kg/m3 from NIST fluid page (1 bar isobar, liquid): 60 K 1282.1, 70 K 1237.1, 80 K 1190.6, 90 K 1142.1 (Cp 1.6732, 1.6779, 1.6814, 1.6989 J/(g K)).

## Conflicts (recorded, not resolved)

1. dfH(liquid IPA): -317.0 +/- 0.3 (Chao & Rossini 1965) versus -318.2 +/- 0.71 (Snelson & Skinner 1961) versus -318.7 (Parks et al. 1950). The first two differ by 1.2 kJ/mol, more than the first's stated 0.3. Different corrections (Washburn) may contribute (NIST's naive recalculation of Chao & Rossini gives -316.9); not determinable without the primaries.
2. dfH(gas IPA): -271.1 (NIST-derived from Chao & Rossini) versus -272.3 (S&S) / -272.59 (Alberty) / -272.7 (TRC 6/87, CEA, Burcat) / -272.8 (Buckley & Herington, Parks-derived, ATcT quote) / -274.5 +/- 8 (G3B3, computational). Chao 1986 and CEA data chain: CEA's -272.7 comes from TRC (6/87), which is a compilation of unknown underlying data.
3. dvapH(298.15) 45.9 (Snelson & Skinner) versus 45.50 (Chao 1986, Majer selection) versus 45.39 (extractor evaluation of Majer correlation) versus WB average 45 +/- 3; closure effect up to 0.5 kJ/mol in liquid dfH (Section 3 table).
4. Liquid Cp at 298 K: 149.75-154.75 (Domalski grades A/B: Kelley, Andon, Ginnings, Brown & Ziegler) versus 160-163.6 (Roux, Zhdanov, Katayama, Trew & Watkins) versus 169.9-180.3 (older/mean-value entries). Spread about 20%; Domalski grades A are 154.43 (Andon) and 149.75 (Kelley, at 292.84 K).
5. Gas Cp(298.15): 89.32 +/- 0.15 (Chao 1986 / TRC) versus 89.596 (CEA TP-2002 Table B1, fit of TRC data). Difference 0.28 J/(mol K), 0.3%.
6. Critical point: Tc 508.3 (Gude & Teja) / 508.72 +/- 0.51 (Polikhronidi 2019) / 509 +/- 2 (WB average). rho_c 4.51 / 4.54 / 4.538 mol/l (= 271.0 / 272.8 / 272.7 kg/m3) versus 268.82 +/- 5.35 kg/m3 (= 4.473 mol/l). Vc 0.222 versus 0.223 l/mol (4.484 vs 4.505 mol/l by 1/V) versus the rho_c values above (note internal inconsistency of 1/Vc and rho_c in the WB list, e.g. 1/0.222 = 4.505 against 4.51 +/- 0.02 and 1/0.223 = 4.484 against 4.538). Pc only the 49 +/- 5 bar average.
7. LOx dfH(liquid): CEA -12.979 kJ/mol at 90.17 K versus -12.948 kJ/mol (derived, NIST EOS, 90.18 K) versus about -12.958 kJ/mol at 90 K (derived, Stewart Table 10 and Table 9). Spread 0.03 kJ/mol; CEA's own build-up uses dHvap 6.820 kJ/mol and a 0.094 correction, EOS gives hvap 6.8175 kJ/mol at 1.01325 bar.
8. LOx density at NBP: RP-1311 Table C.1 1.149 g/cm3 versus EOS 1.1412 g/cm3 (35.6642 mol/l x 31.9988 g/mol, derived), 0.7% apart; EOS stated uncertainty 0.1%.
9. LOx triple-point pressure: 146.33 Pa (Stewart Sec 2.6) versus 146.28 Pa (EOS-computed, CoolProp JSON 146.2776 Pa; NIST sat table 0.00146278 bar). Minor.
10. LOx boiling temperature labels: 90.17 K (CEA), 90.1878 K (EOS at 1.01325 bar), 90.2 K (Streng 1971, WB Mask=4).
11. TM-4513 prints MW 60.09592 for C3H8O entries versus 60.09502 in TP-2002; likely print/transcription artefact (not resolved).

## Not accessed

See `MISSING_ipa_lox.md` for the list with reasons. Short form: all IPA calorimetric and phase-change primaries (Snelson & Skinner 1961, Chao & Rossini 1965, Parks et al. 1950, Rossini 1934, Parks & Moore 1939, Buckley & Herington 1965, Majer & Svoboda 1985, Ambrose et al. 1978, Ambrose & Townsend 1963, Gude & Teja 1995, Ginnings & Corruccini 1948, Andon et al. 1963, Hales et al. 1963, Berman et al. 1964, Williamson & Harrison 1957, Wormald & Vine 2000, Scalabrin & Stringari 2009, Pedley et al., Cox & Pilcher, Wiberg et al.); ATcT website (HTTP 403); Chao 1986 Part I and Part III; Schmidt & Wagner 1985 original and Wagner/Pentermann papers; McBride 1996 appears as RP-1311 and was read.
