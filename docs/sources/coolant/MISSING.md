# Missing primary sources (coolant domain)

Obtained since this list was made, with a record in `docs/references.bib` and no note yet: NASA TN D-4332 (`taylor1968correlation`), NASA TR R-267 (`taylor1967correlation`), NASA TN D-7207 (`schacht1973coolant`).

Not in data/literature/ntrs; cited by the extracted documents or named in the task. Equations from these appear only second-hand (page-exact citation of the secondary is in the per-source md).

| Primary | Needed for | Cited by |
|---|---|---|
| Gnielinski 1976, Int. Chem. Eng. 16(2) | turbulent Nu and f validity (Re 2300-5e6, Pr 0.5-2000) | none of the extracted docs; named in task |
| Petukhov 1970, Adv. Heat Transfer 6 | Nu and f for variable property | none; named in task |
| Dipprey and Sabersky 1963, Int. J. Heat Mass Transfer 6 | roughness Nu/f | none; named in task |
| Niino 1982, AIAA-82-1107 | curvature factor | Meyer 19970012643 Table 1 (b = 1/3 read from figures only) |
| Kumakawa 1986 (LE-7 type curvature) | curvature factor | Meyer 19970012643 |
| Taylor 1968 NASA TN D-4332, and the heated-tube report TR R-267 (Taylor 1968 is 19680014393 = the NERVA/Phoebus paper; confirm which) | original DB-form with Tw/Tb exponent | Locke 20050210090 Eq 8, Hendricks 19710003560 Eq 9 |
| Hess and Kunz 1965 (ASME paper, H2) | Hess-Kunz coefficient 0.0208 vs 0.021 | **held: data/external/library/hess-kunz1965/** (extracted: docs/sources/coolant/hess-kunz1965.md; primary prints 0.0208, Eq 22; conflict closed) |
| Miller, Seader, Trebes 1965 (Adv. Cryogenic Eng.) | reference temperature T0.4 form | 20050210090 Eq 6-7 (printed form T_s + 0.4(T_s - T_b) looks like a typo) |
| McCarthy and Wolf 1960 (Rocketdyne RR 60-12) | 0.025 / -0.55 constants | 20050210090, 19660011645, 19710003560 |
| Schacht and Quentmeyer 1973, NASA TN D-7207 | integral-property DB | 20050210090 Eq 9-10 |
| Spencer and Rousar 1974, Aerojet CR (printed '135193'; OCR unverified). The 1977 CR-135339 is now held (19780009399) and resolves the coefficient conflict; the 1974 report is still needed only to settle the citation | supercritical O2 regression | Price 19800014876 Ref 2; 19840003251 Ref 6 (coefficient conflict 0.0025 vs 0.025) |
| Stiegemeier, Meyer, Taghavi AIAA 2002-3873 and Stiegemeier thesis | RP-1 Nu regression constants | Driscoll 20040076962 (constants not in that document) |
| Beech and Ziebland, UK Min. Tech. report (kerosene supercritical) | kerosene Nu, St Pr^0.6 = 0.0034 | Hendricks 19710003560 Table IV |
| Sterman 1964 (ethanol CHF) and Rousar 1966 thesis | Eq basis of ethanol CHF | Celata/ethanol paper 19980017166 |
| Celata et al. 1994 | CHF validity, data range of the modified Tong relation used for water | 19980017166 |
| Liu and Winterton 1991, Int. J. Heat Mass Transfer 34 | data range of the flow boiling correlation | 19980058800 (equations printed there) |
| Cooper 1984 | data range of the pool boiling part | 19980058800 (equation printed there) |
| Ito 1959 (Trans ASME) | curvature [Re (r/R)^2]^+-0.05 | Taylor 19700016315, Meyer 19970012643 |
| Perkins and Worsoe-Schmidt | wall-temperature correction | cited, not read |
| Churchill 1977 (friction f) | smooth-wall f | 19910014989 (used, not defined) |
| Roncace and Quentmeyer NASA TM (RP-1/Cu coking rates) | coking threshold | cited in several |
| Spadaccini or other IPA/ethanol heated-tube coking data | alcohol coking limit | no document in the set has IPA/ethanol deposit data: GAP. Gas-phase IPA decomposition rates (Trenwith 1975, Heyne 2015, abstracts only) now held in ipa-pyrolysis; no deposition rate, no wall-catalysis rate on IN718 |
| LPBF (L-PBF) Inconel 718 channel roughness papers (as-built Ra, Nu/f penalty vs Ra) | roughness corrections for TC-A | none in set: GAP |
| LOX as regenerative coolant for hydrocarbon engines, leak ignition beyond Price 1980 and Armstrong 1989 | LOX cooling | GAP: no IN718 or LPBF data |
| GFSSP v6 Appendices B, C and conjugate-heat-transfer inputs | solver detail | in 20160005401 but not extracted |
| Powell JPL PR 20-285 (1956); Rousar and Miller AIAA 75-1248; Hendricks ASME 77-HT-9 | data in Spencer-Rousar Table VII, N2 comparison | 19780009399 |
| Kakac (single-phase convective HT handbook); Valyuzhinich et al.; Hines and Wolf; Kalbaliev and Verdiev | Lopata Eq 1.4.4/1.4.5 origin, oscillation data | lopata-mit |
| Ethanol property tables used by Lopata (to about 560 K) | reproducing his Nu | lopata-mit |
