# Injector domain, Phase 0b full-text extraction index

Target element: TC-A ox-centred coaxial swirl, LOx inner swirl / IPA outer swirl, liquid/liquid, Pc up to ~80 bar. E4 (same topology) reached eta_c* 0.61-0.73 at 12-20 bar.
CSVs: `data/extracted/injector/`. Protocol: the Phase 0b extraction protocol (internal, not published). Missing primaries: `MISSING.md`.

## What was extracted

| Source | Page | Items | Image-checked |
|---|---|---|---|
| 19650026240 Wenzel and Szuch TN D-3080 | [md](19650026240.md) | chug characteristic equation (22)-(32), erratum flag on (31) | eqs 22-32 yes; eqs 1-21 no (not needed) |
| 19720026079 SP-194 | [md](19720026079.md) | sensitive time lag: response, limit curves, correlations of n and tau, nozzle admittance, baffle and cavity rules | figures and equations used yes |
| 19750020175 SP-8113 | [md](19750020175.md) | cavity impedance and resistance, baffle rules, LM ascent engine cavity firings | Fig 29 and App A yes |
| 19760023196 SP-8089 | [md](19760023196.md) | dP/Pc chug rules, instability taxonomy, concentric-tube table, criteria 3.1.1.3, 3.1.2 | dP rules and Table II yes; rest OCR text only |
| Ahn & Lee 2019, Yoon & Ahn 2018 (JAFM, not NTRS) | [md](ahn-yoon-bi-swirl.md) | bi-swirl coax cold flow: Cd (Fig 5), dP (Fig 4), cone angle (Fig 7), exact vector digitisation with calibration residuals | vector figures read exactly; Fig 3 vs Table 2 and Fig 4 vs Fig 5 cross-checked |
| 20090001890 Kenny et al. back-pressure | [md](20090001890.md) | Cd, dP, spray angle, film thickness vs Pc (4 CSV) | figures yes; slide 11 table text only |
| 20100034924 Hulka and Jones | [md](20100034924.md) | Table I, c* by element, chug model use, HF modes, Hewitt d/V (3 CSV) | Table I, Fig 2, 25, slide 24 yes |
| 20030066110 Long, Bazarov, Anderson | [md](20030066110.md) | Bazarov eqs (8)-(20), baseline design point | eqs 8-20 and Tables 1-3 yes; eqs 2-7, 21 no |
| 20040075886 Pal et al. | [md](20040075886.md) | Table 1, c* 1.00-1.03, HF modes, dP/Pc 11-13 % | Table 1 yes |
| 19990100639 Strakey et al. | [md](19990100639.md) | spray-angle momentum-superposition eqs (4)-(8) | yes |
| 20050217144 Cohn et al. | [md](20050217144.md) | Mayer film-stripping t_r/t_b eqs (2)-(4), C1, R^2 | yes (paper p.6) |
| 19800004908 Pavli | [md](19800004908.md) | impinging LOx/HC vaporisation vs mixing limited | text only |
| 20060047749 Kenny et al. scaling | [md](20060047749.md) | test plan; no data | no |
| 20130014167, 20170000447, 20180005143 | [md](20130014167.md) [md](20170000447.md) [md](20180005143.md) | abstracts only (c* 95-97 %, 91-98 %) | n/a (1-page abstracts) |
| 20030067582 Calvignac et al. | [md](20030067582.md) | ox-centred liq-liq LOx/LH2 pintle c* 83-95 % | text only |
| 19720026079 SP-194 | [md](19720026079.md) | delta = (dP/Pc) L*, chug frequencies, coax statements | p.335 yes; rest text |
| 19710019929 Huzel and Huang | [md](19710019929.md) | dP rule 15-20 %, chug/buzz ranges | text only |
| 20020050537 Rocker (Fastrac) | [md](20020050537.md) | LOX/RP-1 chug: ΔP/Pc 0.19-0.20, 50 %-vaporisation lags (unit conflict) | p.7, Fig 8 yes |
| 19690020027 Szuch TN D-5303 | [md](19690020027.md) | LOX/GH2 mixing times 0.2 and 0.5 ms; vaporisation lag method | text only |
| 19720026079 SP-194 Sec 6.2.2 | [md](19720026079.md) | LOX/ethanol total combustion lag (3 points), supercritical lags | figures yes |
| 19840003251 Aerojet Vol. 1 | [md](19840003251.md) | summary only; swirled-fuel platelet LOx/ethanol | OCR text only |

Summary CSVs: `injector_eta_cstar_vs_element_summary.csv`, `injector_chug_and_hf_frequencies.csv`, `injector_dp_over_pc_rules.csv`.

## Answers to the extraction brief

1. Swirl hydraulic theory as used: Bazarov inviscid forms with phi and A = R_in R_n/(n r_in^2) in 20030066110 eqs (8)-(15) (A = (1-phi)sqrt2/(phi sqrt phi); mu = phi sqrt(phi/(2-phi)) implicit via eq 11-12). Doumas-Laster (empirical, friction included, no Pc dependence) appears only as a cited method. Viscous/loss-coefficient Bazarov variants and Khavkin NOT in the library. Measured Cd/angle/film vs back-pressure: one dataset (20090001890, one geometry, water/N2): Cd 0.380 -> 0.394, angle 53.6 -> 38.2 deg, film thickness +15-20 % over 0.1-4.8 MPa.
2. Mixing/vaporisation efficiency and eta_c*: see summary CSV. For liquid/liquid LOx-swirl-centre / LCH4-annulus coax (the only open ox-centred liq-liq hot-fire data located): c* 90-91 % (large fuel gap) -> 95-96 % (smaller gap), 40 elements, L' 21-25 in, vaporisation limited; Pc ~260-375 psia only. Cold-flow uni-element Em 94-95 % (cited, primary not in library). No dataset gives eta_c* vs recess, momentum ratio, element count or dP/Pc for liquid/liquid ox-centred swirl at > 26 bar. Recess effect data exist only for gas-fuel shear coax (Table I: +2.9 points) and gas-centred elements.
3. Chug models: Wenzel-Szuch equations transcribed (with the printed-vs-derived sign flag on eq 31); the sensitive time lag of SP-194 was read later (see the table above), the Priem-Heidmann vaporisation chapter was not. Criteria: dP/Pc chug rule 5-20 % (SP-8089), 15-20 % (Huzel); delta = (dP/Pc)L* in SP-194. Measured chug 150-250 Hz (LOx/LCH4 swirl coax, 28 el.), 200 Hz (gas-centred).
4. Hewitt correlation: constants and data NOT in any of these sources. Only application plots (20100034924 slide 24, coarse CSV) and the d definitions for swirl-coax. Predicted max sustainable frequency from d/V: 2700-3700 Hz (LOx film), 2000-3000 Hz (LCH4 annulus).
5. SP-8089: criteria with page refs in the md. No ox-centred liquid/liquid coax design correlation exists in it ("None").

## Ox-centred (LOx inner swirl) liquid/liquid coaxial data: inventory
- 20100034924 (LOx swirl centre, LCH4 axial annulus, 28 and 40 elements): the only open hot-fire data; fuel not swirled; LCH4 not IPA; Pc 18-26 bar; chug and 1T/gas-core HF modes recorded. Specific c* values and gap widths for individual tests were not recoverable from the pages (figures not digitised; 40-el. c* stated as ranges).
- 20030067582 (ox-centred liquid-liquid pintle, LOx/LH2, 12.8 bar): c* 83-95 %.
- 20130014167 (existing MSFC swirl coax with LOx/RP-1, c* 95-97 %): topology unknown from abstract.
- Russian bicentrifugal (both swirled) elements: only qualitative statements in 20030066110 p.3 (very high atomisation and mixing efficiency; high sensitivity to chamber pressure/velocity disturbances; poor injector-face thermal protection). No data.
No source in this group gives data for liquid/liquid, both-swirled, LOx/alcohol elements.

## Key conflicts (both versions retained)
1. Chug/buzz frequency bands: SP-8089 chug 50-250 Hz, buzz 100-900 Hz (PDF p. 43); Huzel and Huang chug below ~180 Hz, buzz 200-1000 Hz (PDF p. 155); Hulka and Jones measured chug 150-250 Hz.
2. Injector dP/Pc minimum: SP-8089 5-20 % (concentric ~5 %, unlike 10-15 %, like 15-25 %); Huzel 15-20 % rule of thumb; ORSC designs 10-15 % (Pal) and ~10 % (Long). Different element classes/propellant states; neither source gives its primary evidence.
3. Design predictions: Bazarov (Cd 0.463, 49 deg, 1.72 MPa) vs Doumas-Laster (0.414, 52 deg, 2.09 MPa) vs measured (Cd ~0.38, 53.6 deg at 0.1 MPa, ΔP ~2.44 MPa) for the same hardware (20090001890 slides 11, 17, 21). Slide 11 gives 52 deg and slide 21 line 54.5 deg for Doumas-Laster.
4. Wenzel-Szuch eq (31): printed form vs the corrected form used by Hulka and Jones (their correction not stated) vs this extractor's derived sign.
5. Fuel dP effect on chug depends on fuel state: liquid fuel, increase dP stabilises (Hulka and Jones); gaseous H2, decreasing dP can stabilise (Wenzel-Szuch 1965). Not a conflict but a class dependence for TC-A (both liquid -> increase both).

## Cautions for downstream use
- Hulka Table I c* are "without heat loss", and the authors flag high absolute values as suspect. Use relative ranking only.
- Everything open for ox-centred swirl coax is at <= 26 bar with LCH4; TC-A is up to 80 bar with IPA (no IPA data in any source). No extrapolation is justified by these data.
- Digitised values are labelled with reading resolution; coarse CSVs (fig25 chug, Hewitt slide 24) are indicative only.

## Other notes in this folder

- [bazarov-yang1998](bazarov-yang1998.md): Bazarov and Yang, "Liquid-Propellant Rocket Engine Injector Dynamics", J. Propulsion and Power 14(5), Sep-Oct 1998, pp. 797-806
