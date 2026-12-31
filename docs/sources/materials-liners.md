# Liner alloy property tables: sources, spans, gaps

Tables: `bsep_sim/tables/materials/<alloy>_<condition>_<source>.csv`, long format `property,T_K,value,unit,source,page_or_table,notes`.
Downloaded PDFs (internal only, gitignored): `data/external/materials/<alloy>/`.
Conditions are never blended: one file per alloy x process x heat treatment x source. Rows marked `EVALUATED` were computed from a
source-published fit equation inside its stated span (the equation row is also stored); rows marked `DIGITISED BY EYE` were read off a
plotted curve or bars (reading precision stated in the row; it is NOT source-stated uncertainty). Only source-stated scatter is quoted.
Room temperature is taken as 293.15 K (or 294.26 K where the source prints 70 F) unless the row says otherwise: an assumption.
"MISSING" means no open source held states it. Paywalled papers were not accessed or bypassed.

## Cross-cutting findings

<a id="liner-oxygen"></a>

- No source gives LPBF AlSi10Mg k(T) for the stress-relieved or T6 conditions over temperature. The only k(T) found for LPBF AlSi10Mg are
  Yang 2018 (as-built, then the same specimen after thermal cycling to 500 C) and Kim 2021 (as-built, 25-200 C). Heat-treated values exist
  only at room temperature (Van Cauwenbergh 2021, derived from electrical conductivity, not measured).
- The "k 105-221 W/mK" spread quoted by teams is explained by condition: as-built RT 90-125 W/mK, direct-aged/stress-relieved 150-170, LPBF
  with 200 C plate preheat 183 (Van Cauwenbergh), upper end 200+ only for solution/T6-type or cast/wrought references. Do not pick a
  single number: pick by the printed condition.
- As-built AlSi10Mg is not thermally stable in the temperature span a liner sees: Yang's first-heating run shows k collapsing to ~50 W/mK
  near 250 C (precipitation/Si coarsening exotherms) and recovering to ~160 after cycling; second-run k is ~165-179. First-run values above
  ~150 C are transient effective values, not material properties. A model run on as-built hardware must pick between the two files and say so.
- Strength of stress-relieved AlSi10Mg falls from 280 MPa UTS (RT) to 163 MPa (250 C) to 34 MPa (450 C) (Materials 2022): above ~250 C the
  alloy is useless as a pressure-bearing liner, whatever the conductivity.
- Poisson ratio (updated 2026-12-17): held for extruded GRCop-84 (0.402, measured, Lerch 2017: one temperature, high against the 0.34 of pure Cu), wrought Haynes 282 and 230 (vendor tables vs T) and CuCrZr (0.34, a secondary model input, no measurement). MISSING for GRCop-42, OFHC and every AlSi10Mg condition (Van Cauwenbergh Table A1 is in the paper's appendix, not in the held PDF; the Europe PMC copy of Sci Rep 11:6423 is not full text; lead only).
- Mean vs instantaneous CTE: stated per row. Chen 2023 gives both (mean referenced to 293 K); Yang gives a single mean RT-350 C value; Ellis & Keller (GRCop-84 wrought) give total thermal expansion (%) from which both follow.

## Added 2026-12-22: annealed OFHC copper, NARloy-Z, GRCop-84 handbook equations

| Condition (file) | Held | Source |
|---|---|---|
| OFHC annealed (`copper_ofhc_annealed_EspositoZabora1975`) | k, density, expansion, E, yield, UTS 294 to 807 K, nu and elongation at room temperature | NASA CR-134806 (NTRS 19750021165) pp. 19 to 22 |
| NARloy-Z solution treated and aged (`narloyz_wrought_STA_EspositoZabora1975`) | the same and specific heat | same, pp. 12 to 15 |
| GRCop-84 extruded and as-HIPed (`grcop84_extruded_asHIPed_tensile_Ellis2002`) | yield, UTS, elongation, evaluated at 293 to 1073 K | Aerospace Structural Materials Handbook Supplement GRCop-84 (NTRS 20020070630) Sect. 3.3.1 |

- The CR-134806 curves were read from the page pixels with the printed grid lines as the scale. At room temperature they agree with the report's own table: OFHC yield 52.6 against 53 MPa, NARloy-Z yield 193.3 against 192 MPa, modulus 127.3 against 127 GPa.
- **Misprints in CR-134806:** the OFHC modulus axis prints 113.0 GN/m2 beside 16e6 psi, which is 110.3. The table prints an OFHC tensile strength of 202 MN/m2 beside 32 ksi, which is 220.6. The psi and ksi values agree with the rest and are used. The OFHC specific heat figure reads 421 J/(kg K) at room temperature against 385 in the table, so it is not used.
- **Correction of 2026-12-22:** the UTS of extruded GRCop-42 had been read from Gradl 2019 Fig. 7 as if its axis started at -300 C. It starts at -400 C. The old values fell below the yield strength at 673 and 873 K. Both curves were read again. The GRCop-84 curves of the same figures, read the same way, agree with the handbook equations within 1 MPa. No model used the old values.
- The GRCop-84 yield and tensile regressions for extruded bar cross near 860 K (100.2 against 96.2 MPa at 873 K), within their standard errors of 11 and 22 MPa. `GRCop84_wrought` takes its tensile strength from the extruded regression since 2026-12-31 (see section 3).
- **Correction of 2026-12-31:** the tensile strength of `GRCop84_wrought` came from three values of a review (300, 773 and 923 K) and a straight line between them, 14 to 16 % above the regression at 673 to 773 K. It now follows UTS = 664.5 - 0.987 T + 3.85e-4 T² (MPa, K, NASA/TM-2012-217108 Eq. 3a), the lower of the two, from 473 K up. At 673 K it is 175 MPa where the old line gave 199, and at 773 K 132 where it gave 153. Yield is unchanged: it reads 12 to 16 % low, the safe side.
- NARloy-Z has no melting temperature in this source. No 316L set is held: NTRS has its conductivity and creep-fatigue behaviour, and no strength table was found on a site that could be reached.

## 1. AlSi10Mg, LPBF

| Condition (file) | k | E | alpha | YS / UTS / El | density | melting | notes |
|---|---|---|---|---|---|---|---|
| As-built, first heating, EOS M280 (`alsi10mg_lpbf_asbuilt_firstheating_Yang2018`) | X and Z, 223-773 K (eye-read) | MISSING | mean RT-350 C 23.5e-6 /K (after 1st cycle) | MISSING | 223-773 K (eye), RT 2671 +-1 | MISSING | transient values |
| Same specimen after 500 C cycle (`alsi10mg_lpbf_cycled500C_Yang2018`) | X and Z, 223-773 K (eye-read) | MISSING | as above | MISSING | 223-773 K (eye) | MISSING | annealed/transformed state, not as-built |
| As-built, EOS M290 (`..._asbuilt_Kim2021`) | 0/45/90 deg polar, 298, 323, 373, 473 K (bars, eye-read) | MISSING | MISSING (Fig.3 plot only, TMA 0-250 C, not tabulated) | MISSING | RT ~2643 | MISSING | |
| As-built, RT only (`..._asbuilt_RT_VanCauwenbergh2021`) | 124 +-2 (W-F derived) | 67.7 GPa (RUS) | MISSING | 250 / 435 MPa, XY and Z not separated in text | MISSING | MISSING | 3D Systems DMP Flex 350 |
| Direct age 170 C/6 h, RT only | 153 +-5 | 70.2 | | 295 / 440 | | | |
| Stress relief 270 C/2 h, RT only | 168 +-4 | 71.1 | | 210 / 335 | | | |
| 200 C plate preheat, no PHT, RT only | 183 +-3 | MISSING | | 160 / 310 | | | |
| Stress relief 350 C/2 h on plate, EOS M290, tensile RT-450 C (`..._stressrelief350C2h_Materials2022`) | MISSING | tensile-test E 72.0 (RT) to 46.9 (250 C); not determinable at 450 C | MISSING | YS, UTS, El at RT, 125, 250, 450 C, polar 0/45/90 deg, SD given | MISSING | MISSING | |
| T6 (LPBF) | MISSING | MISSING | MISSING | MISSING | MISSING | MISSING | only as-cast T6 appears (RT YS 180 / UTS 225, Van Cauwenbergh), not LPBF; not tabulated |

Sources:
- P. Yang et al., J. Mater. Res. 33(23) 4040-4052 (2018), doi 10.1557/jmr.2018.405. EOS M280, as-built 1 in. cube. k(T)=rho*Cp*alpha, laser flash (Netzsch LFA 467) 50-500 C per text, plotted -50 to 500 C. Source-stated: LFA calibration error 7 % (vs NIST iron), Cp 0.4 %, TMA < 1 %; density RT 2.671 +-0.001 g/cm3 (as-built), reference sample 2.646 +-0.002. k from Fig.5 p.4045, density Fig.3 p.4044, mean CTE RT-350 C = 23.5 ppm/K after the first cycle, p.4043 text. No Poisson, E, strengths. Specific-heat (DSC) curves and diffusivity (Fig.4) exist in the paper but were not tabulated.
- Kim, Materials 14(9):2410 (2021). EOS M290, 285 W, 1700 mm/s, 0.12 mm hatch, as-built with plate at 150 C. k at 25/50/100/200 C by LFA, polar angles 0/45/90 deg (Fig.6 p.8, bars read by eye; 25 C 90 deg value 174.2 stated in text). Source-stated: Cp calibration error < 0.6 %, TMA < 1 %, density SD <= 0.1 %; no uncertainty stated for k. Anisotropy: build-direction (90 deg) ~12 % above 0 deg.
- Van Cauwenbergh et al., Sci Rep 11:6423 (2021), doi 10.1038/s41598-021-85047-2, Table 2 and text. k derived by Wiedemann-Franz from RT four-point resistivity, not measured. E from resonant ultrasound (RUS), isotropic (anisotropy factor 1.04). Tensile values rounded as printed in text (Fig.1 chart not read).
- Materials 15(20):7386 (2022), doi 10.3390/ma15207386, Table A2 (appendix). Stress relieved 350 C/2 h on the build plate, 200 C platform, EOS M290, SLM Solutions powder, strain rate 1e-3/s; sample SDs reproduced in the notes. Note the paper prints 169.45 (Table 3) vs 169.25 (Table A2) for the turned-specimen YS; Table A2 used.
- Emanet et al., Materials 18(19):4468 (2025) CTE of LPBF AlSi10Mg (as-built vs 415 C/90 min annealed): NOT used. Its Fig.2 shows apparent CTE of 0-5 ppm/K at 50 C rising to 25 ppm/K at 250 C for as-built, which contradicts Yang's 23.5 ppm/K mean RT-350 C and is physically implausible at 50 C (probably a reference-temperature artefact). Source-stated SD +-0.3e-6 /K, plots only. Flagged, not tabulated.
- Fetni et al., arXiv:2407.11580 (2024) (as-built LPBF k, rho, Cp, 350-800 K, figure only): consistent with Yang but not tabulated, secondary use only.
- Azizi et al., Rapid Prototyping J. (2023) (NSF PAR 10398675): as-built RT k 117 (in-plane) to 136 +-2 W/mK (through-plane) at 50-59 J/mm3; RT only; not tabulated.

Gaps (paywalled or not found): Martinez-Maradiaga/Mishin/Engelbrecht, J. Mater. Eng. Perform. 29 (2020) 7125 (k 25-400 C, 99 and 99.5 % dense, heat-treated); "On the thermal conductivity of AlSi10Mg and lattice structures made by LPBF", Additive Manufacturing 2020 (as-built, annealed, solution, T6-like); "Effects of processing parameters and heat treatment on thermal conductivity of additively manufactured AlSi10Mg by SLM" (ScienceDirect S1044580321000759); EOS data sheet (403/HTML only). These are the likely sources of T6 k(T) and should be sought via the library proxy. Solidus/liquidus: MISSING (Yang and Van Cauwenbergh DSC figures exist; no value stated in held text). Max service temperature: MISSING (strength data above imply <~250 C).

## 2. CuCrZr (C18150)

| Condition (file) | k | E | alpha | YS / UTS / El | density | melting |
|---|---|---|---|---|---|---|
| Wrought SAA, ITER grade (`cucrzr_wrought_SAA_Zhang2019_Canillas2024`) | 318 / 345 / 347 at 20 / 250 / 350 C (secondary, via Canillas Table 1); RT 314-335 handbook | fit 20-? C, SD 5.35 GPa; 125/117/110 at 20/250/350 | MISSING as a table (interlab scatter ~3 % stated) | YS, UTS fits 20-700 C, SD 24.7 / 25.4 MPa; El at 20/250/350 | 8900 (handbook) | 1075 C single value (handbook) |
| Wrought SAcwA (`..._SAcwA_...`) | MISSING | fit, SD 1.81 GPa | MISSING | fits 20-700 C, SD 37.8 / 29.9 MPa; minimum values 20/250/350 | | |
| Wrought, cold-drawn, as-received Cu-1Cr-0.1Zr (`..._colddrawn_asreceived_deGroh2007`) | MISSING | MISSING | quadratic total thermal strain, +-1 %, tests to ~800 C | UTS/YS at 300, 773, 923 K (secondary) | | |
| Same after simulated braze 935 C (`..._after_braze935C_...`) | | | | UTS/YS at 300, 773, 923 K (secondary) | | |
| Cu-0.47Cr-0.19Zr 44 % cold worked (`..._coldworked44_ARIES`) | 300-1500 K but alloy-ambiguous | same | same | 20-750 C | | |
| LPBF, laser, RT only (`cucrzr_lpbf_asbuilt_and_aged_RT_...`) | AB 122, ST 192, SAT 311, DAT 327 at 25 C; AB 125 at 25 C and 172 at 400 C (98.5 % dense) | MISSING | MISSING | AB/ST/SAT/DAT RT | MISSING | MISSING |
| EB-PBF (electron beam, NOT laser) + HIP 450 C/3 h (`cucrzr_ebpbf_HIP450C_Canillas2024`) | 345-360 (T not stated) | 123.5 RT (impulse excitation) | MISSING | UTS/YS/El at RT, 250, 350 C (1-2 specimens per point) | | |

Sources: Zhang et al., Fusion Eng. Des. 144 (2019) 148-153 (EUROfusion/ITER MPH: average-curve fits through compiled literature, SD stated; Young's modulus from tensile curves because no dynamic measurement exists; Poisson ratio stated as missing from the database; HIP (SCA) condition only available at RT); Canillas et al. (CIEMAT/Ceit, Additive Manufacturing 2024, preprint PDF held from CIEMAT) Tables 1 and 5; Li & Zinkle, Comprehensive Nuclear Materials vol.4 (2012) Table 1 (handbook, RT, self-archived author copy); de Groh, Ellis, Loewenthal NASA Glenn (NTRS 20070026245) Table 5 and Figs.10-11; Minneci et al., Int. Mater. Rev. (2021) Tables 5, 6, 8 (review: secondary); Coatings 16(6):705 (2026), DiMetal-150, 500 W, tensile n = 3, +- stated; Metals 11(9):1410 (2021).

Gaps: ITER MPH itself and its k(T)/CTE(T) fits (only figures in Zhang, no equation printed for k); LPBF CuCrZr at any temperature other than RT (the 400 C point is for porous as-built material and not usable as an aged-liner property); k(T), E(T) for the LPBF-aged state; CTE for LPBF; Poisson ratio; solidus/liquidus range (1075 C handbook single value). The "ITER MPH" curves for k should be taken from the primary handbook via the library. Elongation from Table 1/5 is for uniform and total elongation.

## 3. GRCop-42 and GRCop-84

| Condition (file) | k | Cp | alpha | YS / UTS | notes |
|---|---|---|---|---|---|
| GRCop-42 LPBF + HIP (`grcop42_lpbf_HIP_Chen2023`) | eq.3 fit of 8 samples, 25-700 C (298-973 K); +-4 % sample scatter, 3 % LFA stated | calculated, NOT measured (Table 3) | thermal strain, mean CTE (eq.9, 13), 293 K ref, data to 900 C | MISSING at T | |
| GRCop-84 LPBF + HIP (`grcop84_lpbf_HIP_Chen2023`) | 2 samples, 25-700 C (eye-read), differ 7 % | as above | eq.10, 14 | MISSING | |
| GRCop-42 LPBF + HIP RT (`grcop42_lpbf_HIP_RT_Gradl2019`) | | | | RT: YS 173, UTS 358 (Concept M2); YS 172, UTS 355 (EOS M400); El 32-34 % | |
| GRCop-42 wrought extruded (`grcop42_wrought_extruded_Gradl2019`) | 346 (RT, secondary) | | | YS/UTS 20-800 C (curves, eye-read) | wrought, not LPBF |
| GRCop-84 wrought extruded (`grcop84_wrought_extruded_Ellis2000_Minneci2021`) | eq.15, 296-1173 K, lower 95 % bound eq.16 | measured regression | thermal expansion %, eq.22, to 1273 K | 300/773/923 K secondary | ~200 ppm Fe powder; lower-Fe powder gives ~7 % higher k at RT |

Sources: Chen et al., Mater. Today Commun. 36 (2023) 106665 (NSF PAR 10496372); Gradl, Protz, Cooper, Garcia, AIAA-2019-4228 (NTRS 20190030433); Ellis & Keller, NASA/CR-2000-210055 (NTRS 20000064095); Ellis, NASA/TM-2005-213566 (NTRS 20050123582); Minneci et al., Int. Mater. Rev. (2021) review (NSF PAR 10234873); NASA ICAM 2022 slides (NTRS 20220016247, no numbers: states typical tensile test temperatures -320 F to 1800 F and "Max. use temp 750 C" for the Cu family); Prasad et al., NTRS 20205008272 (DED vs L-PBF, RT only, not tabulated).

Key cautions:
- Chen's Cp is computed by rule of mixtures from elemental data because the measured Cp was rejected after window contamination; use as an estimate.
- Chen's thermal conductivity applies to HIPed L-PBF coupons; HIP schedule not in the held text. As-built (no HIP) k not measured.
- Solidus values (1040 C GRCop-42, 1080 C GRCop-84) are Thermo-Calc results quoted by Chen, not measurements.
- Wrought GRCop-42/84 YS/UTS are regression curves; an LPBF GRCop-42 tensile-vs-T dataset exists (NASA, AIAA book appendix; ASTM ICAM 2022) but is paywalled/not held: MISSING for LPBF YS/UTS/E at T. Gradl 2019 states as-built (no HIP) LPBF has higher strength and low elongation; no numbers extracted.
- E(T) and Poisson for GRCop: MISSING (E 112 GPa RT extruded GRCop-84 only, secondary). Chen 2023 also gives instantaneous CTE (eq.11, 12) not transcribed (high-order polynomials).

## 4. C106 / OFHC copper, wrought

File `copper_ofhc_C10100_C10200_wrought`. Held: RT k 391, E 117, density 8950, Tm 1083 C (Li & Zinkle Table 1, handbook); k(T) 200-775 K, eye-read from a NASA figure whose Cu source is not stated (Ellis 2005 Fig.10); Cp(T) 25-700 C (NIST via Chen Table 3); mean CTE 20-500 C 17.0e-6 /K and RT strengths (Kanthal vendor datasheet); quadratic thermal strain and sparse YS/UTS at 300, 773, 923 K (Minneci review, condition unknown, from trend lines).

Gaps: all of E(T), Poisson ratio, measured UTS/YS vs T for a stated temper, k(T) with a stated condition. NIST OFHC (trc.nist.gov) covers only 4-300 K (k, Cp, expansion) and is useless above 300 K. "C106" in BS EN 1652 is, as understood here, a phosphorus-deoxidised copper grade, not C10100/C10200 (this is from memory, not verified from a held source): its k at RT is typically lower than OFHC; no C106 data found. Confirm the Cambridge/Imperial ICSS actual grade before using these rows. ASM Handbook v2 / CDA / ITER MPH Cu-OF are the primary sources to get through the library.

## 5. Material registry and coverage (added 2026-12-17)

<a id="liner-registry"></a><a id="liner-borrowed"></a><a id="liner-limit"></a><a id="liner-extrap"></a>

Code: `bsep_sim/materials/registry.py` (one entry per liner condition; each property carries source, condition, how read, span). `structures/allowables.py`,
`chamber_wall.py`, `station.py`, `cyclic.Material(material=...)`, `cyclic.liner_thermal_props`, `liner.thermal_mass` and the engine's structures and transient steps read the
registry for every liner except the two IN718 entries, whose tables in `allowables.py` are untouched (TC-A results are bit-identical; check below). A property with no
held data raises `NoData` and the structures result says `no data for <property> for liner <name>`; nothing is taken from IN718.
Outside a property's span the end value is held and the call is counted (`Material.extrap`, `T_used`); the engine flags it, and for yield, UTS and E the flag says NON-CONSERVATIVE.

Coverage (K; `ev` = evaluated from a source-printed fit, `eye` = read from a figure by eye, `calc` = computed by the source (not measured), `sec` = secondary
compilation, `proxy` = other material used as a stated stand-in, `B` = borrowed from another condition, single number = room temperature only; `-` = nothing held):

| liner condition | k | rho | c_p | E | nu | CTE / strain | yield | UTS | elong | melt K | T_wg limit K |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `GRCop42_LPBF_HIP` | 298-973 ev | 293 B | 298-973 calc | - | - | 293-1173 ev | - | - | - | 1313 (CALPHAD) | - |
| `GRCop84_wrought` | 296-1173 ev | 300 calc | 296-1173 ev | 293-1073 | 293 | 299-1173 ev | 300-923 sec | 300-923 sec | 300 sec | 1353 (CALPHAD) | 973 (source) |
| `OFHC_wrought` | 200-775 eye | 295 | 298-973 sec | 295 | - | 300-900 ev | 300-923 sec | 300-773 sec | - | 1356 | - |
| `Haynes282_wrought_twostepaged` | 293-1273 | 293 | 293-1273 | 293-1273 (dynamic) | 293-1273 | 293-1273 | 293-1255 | 293-1255 | 293-1255 | 1573 | 1255 (data end) |
| `Haynes230_wrought_solutionannealed` | 293-1273 | 293 | 293-1273 | 293-1273 (dynamic) | 293-1173 | 298-1273 | 294-1366 | 294-1366 | 294-1366 | 1574 | 1273 (data end) |
| `AlSi10Mg_LPBF_asbuilt_0deg` / `_90deg` | 298-473 eye | 298 | - | - | - | - | - | - | - | - | - |
| `AlSi10Mg_LPBF_annealed500C` | 223-773 eye | 223-773 eye | - | - | - | 293-623 (one mean value) | - | - | - | - | - |
| `AlSi10Mg_LPBF_stressrelief270C_RT` | 293 | - | - | 293 | - | - | 293 | 293 | - | - | - |
| `CuCrZr_LPBF_asbuilt_RT` / `_solution_aged_RT` / `_direct_aged_RT` | 298 | 295 proxy B | 298-973 proxy B | - | 298 sec | - | 298 (AB, DAT) | 298 | 298 (ST, DAT) | 1348 | - |
| `CuCrZr_wrought_SAA` | 293-623 sec | 295 | 298-973 proxy B | 293-673 ev | 298 sec B | 293-1073 ev B | 293-973 ev | 293-973 ev | 293-623 sec | 1348 (single value) | 673 (data end) |
| `IN718_wrought_Haynes` / `IN718` | 298-1273 / 298-993 | 298 | 298-1400 | 294-1366 | 294-1366 | 373-1173 | 294-1255 | 294-1255 | 294-1255 | 1533 | 1255 (caution 1033) |
| `OFHC_annealed` | 294-807 eye | 294-807 eye | 298-973 B | 294-755 eye | 294 | 294-807 eye | 294-807 eye | 294-807 eye | 294 | 1356 | 755 |
| `NARloyZ_wrought_STA` | 294-807 eye | 294-807 eye | 294-807 eye | 294-807 eye | 294 | 294-807 eye | 294-807 eye | 294-807 eye | 294 | - | 807 |
| `GRCop42_wrought_extruded` | 298-973 B | 293 B | 298-973 B | 293-1073 B | 293 B | 293-1173 B | 294-1063 eye | 298-1063 eye | 294 | 1313 calc | 973 |
| `GRCop84_HIP_powder` | 298-973 B | 300 B | 298-973 B | 293-1073 B | 293 B | 299-1173 B | 293-1073 ev | 293-1073 ev | 293-1073 ev | 1353 calc | 973 |
| `AlSi10Mg_LPBF_stressrelief350C` | 223-773 B | 223-773 B | - | 293-523 | - | 293-623 B | 293-723 | 293-723 | 293-723 | - | 523 |

Full structural sets (E, nu, strain, yield, UTS all held): `GRCop84_wrought` (nu one RT value; yield and UTS secondary, 3 temperatures), `CuCrZr_wrought_SAA`
(with two borrowings, below), `Haynes282_wrought_twostepaged`, `Haynes230_wrought_solutionannealed` (both wrought vendor data, not LPBF), and IN718.
Partial: GRCop-42 LPBF (thermal complete; no E, nu, yield, UTS at any temperature), OFHC (no nu; yield condition unknown), all AlSi10Mg (no nu, no c_p; strength only for
stress relief 350 C in a different condition, `alsi10mg_lpbf_stressrelief350C2h_Materials2022.csv`, with no k(T)), CuCrZr LPBF (room temperature only, no E).
No condition has c_p measured for CuCrZr or AlSi10Mg; GRCop-42 and OFHC c_p are the NIST-element rule of mixtures quoted by Chen 2023.

Per-property notes
- GRCop-84 E: tensile loading modulus at ~1e-4 /s from Lerch, Arnold & Ellis, NASA/TM-2017-219119 Table III (one row per sample, registry averages samples at equal T; 20 C 105, 200 C 95, 400 C 75, 500 C 74.5, 600 C 63, 800 C 27 GPa). It is rate dependent and softer than the dynamic modulus (their Fig. 8, plot only, not read), so thermal stress from it is on the low side. nu 0.402 at 20 C (elastic regime, two samples). Held yield/UTS at 773 and 923 K are Minneci's secondary estimates from a figure.
- GRCop-42 thermal strain: Chen 2023 Eq. 9 evaluated every 100 K (`grcop42_lpbf_HIP_thermalstrain_Chen2023_eq9.csv`), referred to 293.15 K by subtracting the fit's own value there; the transcribed mean-CTE Eq. 13 is not used (gives 9.4 ppm/K at 373 K where Eq. 9 gives 15.9). Density is the extruded alloy's theoretical value (borrowed; no measured LPBF density held).
- Haynes 282 (H-3173F, Japanese edition, two-step aged, wrought plate/sheet) and Haynes 230 (H-3000, solution annealed): vendor typical tables, `haynes282_wrought_twostepaged_H3173F.csv`, `haynes230_wrought_solutionannealed_H3000.csv`; plate tensile data used. E is the dynamic modulus. The CTE tables are means from room temperature (282: reference not printed in the edition used, 293.15 K taken; 230: 25 C printed). Haynes 230 c_p at 800 C is printed as 5595 J/(kg K) (misprint), omitted, interpolated across 700-900 C. Start of the melting range stands in for the solidus. Haynes 282 creep-rupture and LCF tables exist in the downloaded brochure but are not extracted.
- CuCrZr_wrought_SAA borrowings (`registry.BORROWED`): thermal strain from de Groh 2007 (cold-drawn as-received Cu-1Cr-0.1Zr, the only measured CuCrZr expansion held) and nu 0.34 (Coatings 16:705 model input, secondary); c_p is the OFHC proxy. Removing the `borrowed=` lines in `registry._cucrzr` makes those properties missing (structures then report no data).
- OFHC strain: Minneci Table 8 quadratic evaluated 300-900 K, referred to 293.15 K.
- AlSi10Mg annealed500C thermal strain: Yang's single mean CTE (RT-350 C, 23.5e-6 /K) used as a constant mean, zero at 293.15 K, span 293-623 K; it is not a curve.

Maximum hot-wall temperature per material (`Material.T_wg_limit`, with `T_wg_limit_basis`; feeds `hardware.default_limits`, the UI wall limits and the report)
- source-stated: GRCop-84 973 K (yield strength 100 MPa criterion, Ellis & Keller NASA/CR-2000-210055 p.13).
- end of held strength and modulus data (a data end, NOT a service limit): CuCrZr wrought SAA 673 K (E fit end), Haynes 282 1255 K, Haynes 230 1273 K (E end; the yield data run to 1366 K). Same basis as the project's IN718 1255 K limit. Yield is already small at these ends.
- IN718: 1255 K (end of the three-fire analysis and strength data), caution 1033 K (top of the held creep/rupture/LCF data), unchanged.
- None: GRCop-42 LPBF, OFHC, all AlSi10Mg and LPBF CuCrZr (no strength data or room temperature only). The caution then stays the top of the held conductivity data.

Creep, rupture and LCF: held only for IN718 (and the NARloy-Z Norton constants, CR-168261 Table B-1, and OFHC / NARloy-Z cylinder cycle-life tests of NASA TM X-73665 and TM-79112, none for the conditions above). The structures result for any other liner says so and does not assess life (yield screen and shakedown ratio only).

Oxygen compatibility (held GOX promoted-combustion tables only, 0.32 cm rods in gaseous oxygen; NTRS 20100021068 Table 3, NTRS 20120015993 Table 4, NTRS 19920013202 Table 2; these are screening data, not LOX-wetted chamber qualification)
- IN718 burns from 2.8 MPa (400 psia); nearest held Ni superalloys: Waspaloy 6.9 MPa, Haynes 214 <= 6.9 MPa. Haynes 282 and 230 are not in the held tables.
- Copper 12200: no burn below 68.9 MPa; no GRCop, CuCrZr or OFHC test is held.
- Aluminium alloys: Aluminum 6061 burns at ambient pressure, 99.9 % Al from 0.17 MPa: AlSi10Mg is a flammability concern wherever oxygen contacts it (not in the held tables).
- Titanium: EXCLUDED. Ti-6Al-4V ignites from 0.007 MPa (about 1 psia) in the held table (NTRS 19920013202 Table 2); no titanium liner condition is offered.

Added sources (2026-12-17): Haynes International H-3173F (HAYNES 282) and H-3000 (HAYNES 230) brochures, Lerch, Arnold & Ellis NASA/TM-2017-219119 (NTRS 20170004516); all
logged in `data/download_log.tsv`. Not used: the English single-step-aged HAYNES 282 brochure (fetched, `data/external/materials/haynes282/h282_brochure_en.pdf`; it
describes a different aging, CTE differs by up to 0.2 ppm/K). Searched, not found open: LPBF GRCop-42 tensile, E, nu vs temperature (NASA ASTM ICAM 2022 deck states
they are not published yet; AIAA book appendix paywalled); an open CuCrZr CTE(T), E(T), nu table (ITER handbook G 74 MA 9 not public); AlSi10Mg Poisson ratio and c_p.
Not added: 316L and the HR-2 report (downloaded and discarded: NASA TP-20250006708 is about a different alloy).

## 6. What-if: TC-A with other liners

<a id="liner-whatif"></a>

This is a trade study of the suite and makes no proposal. `tools/liner_material_trade.py` runs the TC-A design config (60 bar, O/F 1.5, IPA jacket, 0.8 mm liner, 9 channels, 1 mm closeout, JPL clean-gas ratio table, 30 um silica deposit) once per liner
condition with ONLY the `liner` field replaced; geometry, channels, gas side and coolant are the design's, nothing is re-optimised.
Peak values are the steady 1-D march; structures are the first-yield station screen with the closeout restraint
(`structures/station.py`), UNVALIDATED, with life not assessed for any non-IN718 liner (no reduction-of-area or LCF data).

| liner condition | peak T_wg K | min wall T K | coolant out K | jacket dp bar | k data K / whole wall range inside | T_wg limit K / exceeded | min yield SF | max hot-face Melan | structures inside every property's data span |
|---|---|---|---|---|---|---|---|---|---|
| `IN718_wrought_Haynes` (TC-A as designed) | 1244.2 | 761.0 | 503.1 | 10.09 | 298-1273 / yes | 1255 / no | 0.044 | 1.62 | yes |
| `IN718` (Sweet k, to 993 K) | 1242.7 | 762.6 | 504.1 | 10.10 | 298-993 / NO | 1255 / no | 0.045 | 1.56 | yes (k held above 993 K) |
| `Haynes282_wrought_twostepaged` | 1216.9 | 760.1 | 505.8 | 10.12 | 293-1273 / yes | 1255 / no | 0.131 | 2.01 | yes |
| `Haynes230_wrought_solutionannealed` | 1238.5 | 764.0 | 503.3 | 10.09 | 293-1273 / yes | 1273 / no | 0.069 | 4.00 | yes |
| `GRCop84_wrought` | 767.1 | 651.0 | 536.1 | 10.75 | 296-1173 / yes | 973 / no | 0.212 | 1.75 | NO: nu is one RT value, held to 756 K |
| `CuCrZr_wrought_SAA` | 761.8 | 647.8 | 536.5 | 10.76 | 293-623 / NO | 673 / YES | 0.291 | 1.27 | NO: E data end 673 K (used to 752 K), nu RT only; thermal strain and nu borrowed |
| `GRCop42_LPBF_HIP` | 765.5 | 649.7 | 536.2 | 10.75 | 298-973 / yes | none held | no data for E, nu, yield, UTS | - | - |
| `OFHC_wrought` | 759.7 | 646.2 | 536.7 | 10.77 | 200-775 / yes | none held | no data for nu | - | - |
| `CuCrZr_LPBF_direct_aged_RT` | 764.1 | 649.2 | 536.3 | 10.76 | 298 only / NO | none held | no data for E, thermal strain, nu is secondary | - | - |
| `CuCrZr_LPBF_solution_aged_RT` | 766.1 | 650.4 | 536.1 | 10.75 | 298 only / NO | none held | as above | - | - |
| `CuCrZr_LPBF_asbuilt_RT` | 848.6 | 685.2 | 531.4 | 10.57 | 298 only / NO | none held | as above | - | - |
| `AlSi10Mg_LPBF_annealed500C` | 813.4 | 671.1 | 533.3 | 10.64 | 223-773 / NO | none held | no data for E, nu, yield, UTS | - | - |
| `AlSi10Mg_LPBF_asbuilt_0deg` / `_90deg` | 819.9 / 805.9 | 674.7 / 669.6 | 532.8 / 533.5 | 10.62 / 10.65 | 298-473 / NO | none held | no data for E, nu, strain, yield, UTS | - | - |
| `AlSi10Mg_LPBF_stressrelief270C_RT` | 808.0 | 670.3 | 533.4 | 10.65 | 293 only / NO | none held | no data for nu, thermal strain | - | - |

Reading it
- The liner conductivity decides the hot wall: every copper-base or aluminium liner lands near 760-850 K against 1244 K for IN718 at the same heat load, and the coolant leaves 28-33 K warmer because the copper wall passes more heat (303 vs 239 kW) and the jacket dp rises 0.7 bar. The k of the RT-only conditions is held at its room-temperature value at every wall temperature (flagged, extrapolated): their peak T_wg is a bound on the conduction only and no prediction, and the aluminium numbers sit above where AlSi10Mg keeps its strength (250 C).
- Haynes 282 and 230 (wrought data, not LPBF) are 5-30 K cooler at the hot face than IN718 and the first-yield screen is no better than IN718's (0.04 SF, Melan > 1.6 in every case): the screen says the thermal mismatch yields the liner at this heat flux for all of them, as it does for TC-A. Haynes 230's yield is lower than 282's and IN718's here.
- Copper liners cut the hot-wall temperature by ~480 K and move the screen to 0.2-0.3 SF; none of this is a design allowance. CuCrZr wrought SAA already exceeds its own 673 K data end at the hot wall (and strength falls with T), GRCop-84 stays below its 973 K limit.
- All structural entries for the copper alloys depend on room-temperature-only Poisson ratio (GRCop-84 0.402 measured, CuCrZr 0.34 secondary) and, for CuCrZr, on a borrowed expansion curve; GRCop-84 yield and UTS are Minneci's secondary estimates at three temperatures. Treat their margins as UNVALIDATED indications.
- Nothing here changes an TC-A result: the IN718 rows are identical to the committed TC-A design values (T_wg 1244.157 K, 150 station rows, all summary and flag lines bit-identical before and after the registry change).

## Source-stated scatter (the only quotable uncertainty)

- Yang 2018: LFA calibration 7 %, Cp 0.4 %, TMA < 1 %.
- Kim 2021: density SD <= 0.1 %, TMA < 1 %, Cp < 0.6 %; no k uncertainty.
- Van Cauwenbergh 2021: k +-2 / 5 / 4 / 3 W/mK for AB/DA/SR/PH (propagated from resistivity).
- Materials 2022: per-point sample SD in every row of Table A2.
- Chen 2023: sample-to-sample k up to +-4 % of mean (GRCop-42), 7 % between the two GRCop-84 samples; LFA 3 %; Cu/GRCop CTE fit half-widths in equations.
- Ellis & Keller: one-sided 95 % bounds (eq.16, 23).
- Zhang 2019: fit SDs (E 5.35/1.81 GPa; YS 24.7/37.8 MPa; UTS 25.4/29.9 MPa).
- Coatings 2026: +- values in rows. Emanet 2025: SD +-0.3e-6 /K (not tabulated).
- Lerch 2017, Haynes 282 and 230 brochures: none stated (vendor typical values; Lerch gives single samples). Chen 2023 Eq. 9 half-width 1.88e-4 x t on the thermal strain fit.
