# Missing primaries: IPA and LOx thermochemistry

Obtained since this list was made, with a record in `docs/references.bib` and no note yet: Rossini 1934 (`rossini1934heats`), Goodwin and Weber 1969 (`goodwin1969specific` and `goodwin1969specifica`).

Obtained since and noted: [Scalabrin and Stringari 2009, which the software uses](../short-notes.md#fluid-properties).

Not obtained (paywalled, no open copy found, or access refused). Each is cited by the WebBook, Burcat, CEA or a read paper. All values attributed to these in `ipa-lox-thermochem.md` are "via WB" or "via compiler" only.

## 2-Propanol

| Reference | Why it matters | Status |
|---|---|---|
| Snelson, A.; Skinner, H.A., Trans. Faraday Soc. 57, 2125-2131 (1961), "Heats of combustion: sec-propanol, 1,4-dioxan, 1,3-dioxan and tetrahydropyran" | dfH(l) -318.2 +/- 0.71, dfH(g) -272.3 +/- 0.92, source of dvapH 45.9; combustion -2005.8 +/- 0.4 | **held: data/external/library/snelson-skinner1961/** (docs/sources/thermochem/snelson-skinner1961.md) |
| Chao, J.; Rossini, F.D., J. Chem. Eng. Data 10, 374-379 (1965), "Heats of combustion, formation, and isomerization of nineteen alkanols" | dfH(l) -317.0 +/- 0.3: the outlier that drives the main conflict (needs Washburn-correction detail and sample purity) | **held: data/external/library/chao-rossini1965/** (docs/sources/thermochem/chao-rossini1965.md; Washburn correction and purity now recorded) |
| Rossini, F.D., J. Res. NBS 13, 189-197 (1934) | basis of Chao & Rossini value | NIST nvlpubs may hold it; not searched further |
| Parks, G.S.; Mosley, J.R.; Peterson, P.V., Jr., J. Chem. Phys. 18, 152 (1950); Parks & Moore, J. Chem. Phys. 7, 1066-1067 (1939) | dfH(l) -318.7 and combustion -2005.1 | 1950 paper **held: data/external/library/parks-mosley-peterson1950/** (docs/sources/thermochem/parks-mosley-peterson1950.md); Parks and Moore 1939 still not held |
| Buckley, E.; Herington, E.F.G., Trans. Faraday Soc. 61, 1618-1625 (1965) | independent equilibrium dfH(g) -272.8 (no uncertainty in WB) | RSC paywall |
| Wiberg, K.B. et al. (calorimetry on alcohols/ketone-alcohol hydrogenation; exact paper not identified) | named in the task as a possible dfH source; not listed in WebBook 2-propanol pages | not located |
| Pedley, J.B.; Naylor, R.D.; Kirby, S.P., Thermochemical Data of Organic Compounds, 2nd ed., Chapman and Hall (1986) | likely compiled recommendation with uncertainty for dfH(l), dfH(g), dvapH | book, not available |
| Cox, J.D.; Pilcher, G., Thermochemistry of Organic and Organometallic Compounds, Academic Press (1970) | classical recommended dfH and dvapH | book, not available |
| Active Thermochemical Tables (atct.anl.gov), 2-propanol entry | would give a network-consistent dfH(g) with uncertainty and version; only the Burcat quote (-272.8 +/- 0.35, version not stated) is known | site returned HTTP 403 to automated fetch |
| TRC, Selected Values of Properties of Chemical Compounds / TRC Thermodynamic Tables (6/87 evaluation) | origin of the CEA/Burcat value -272.7 (and HF0 -248.59); underlying data unknown | subscription |
| Majer, V.; Svoboda, V., Enthalpies of Vaporization of Organic Compounds: A Critical Review and Data Compilation, Blackwell (1985) | dvapH(T) correlation parameters and recommended 298.15 K value (only WB-listed coefficients used here) | book |
| Chao, J. et al., Thermodynamic Properties of Key Organic Oxygen Compounds in the Carbon Range C1 to C4, Part I (condensed phases) and Part III (in preparation per Part 2) | basis of liquid S(298.15)=181.07 and dvapH 45.50 | Part 1 not located; Part III not located |
| Ambrose, D.; Counsell, J.F.; Lawrenson, I.J.; Lewis, G.B., J. Chem. Thermodyn. 10, 1033-1043 (1978) (propan-2-ol PVT and thermodynamic properties) | critical volume 0.223 +/- 0.003 l/mol; PVT; probably saturated liquid density and Cp near critical | Elsevier paywall |
| Ambrose, D.; Townsend, R., J. Chem. Soc. 3614-3625 (1963) | critical constants and vapour pressure 395-508 K (Antoine coefficients in WB) | RSC site returned HTTP 403; abstract only |
| Gude, M.; Teja, A.S., J. Chem. Eng. Data 40, 1025-1036 (1995) | Pc, Vc 0.222, rho_c 4.51 +/- 0.02 mol/l, Tc 508.3 K | ACS paywall |
| Biddiscombe, D.P. et al., J. Chem. Soc. 1954-1957 (1963) | vapour pressure 330-362 K | RSC |
| Scalabrin, G.; Stringari, P., J. Phys. Chem. Ref. Data 38, 127 (2009) (EoS for 2-propanol, as cited by Kerscher 2024; title not read) | the only identified full EoS for IPA: would give saturated liquid density, Cp(T,p), vapour pressure, hvap, to near-critical and compressed liquid, plus the reference state | AIP paywall |
| Polikhronidi, N.G.; Batyrova, R.G.; Magee, J.W.; Abdulagatov, I.M., J. Chem. Thermodyn. 135, 155-174 (2019) | near-critical Cv, saturated densities, Tc 508.72 K, rho_c 268.82 kg/m3 (numeric ThermoML data exist at trc.nist.gov but only the critical scalars were extracted) | paper paywalled; 741 Cv and 12 isochore data points left unextracted |
| Ginnings, D.C.; Corruccini, R.J., Ind. Eng. Chem. 40, 1990-1991 (1948) | liquid enthalpy/Cp 0-200 C, best available liquid Cp above 330 K besides Wormald | ACS paywall |
| Wormald, C.J.; Vine, M.D., J. Chem. Thermodyn. 32, 659-669 (2000) | enthalpy increments to 563 K / 11.3 MPa: liquid Cp up to near-critical, dvapH 355-503 K | Elsevier paywall |
| Andon, R.J.L.; Counsell, J.F.; Martin, J.F., Trans. Faraday Soc. 59, 1555-1558 (1963) | Domalski grade A liquid Cp 10-330 K, S 180.58, dfusH | RSC |
| Kelley, K.K., J. Am. Chem. Soc. 51, 1145-1150 (1929) | grade A liquid Cp 16-298 K | ACS |
| Hales, J.L.; Cox, J.D.; Lees, E.B., Trans. Faraday Soc. 59, 1544 (1963); Berman, N.S. et al., J. Chem. Eng. Data 9, 218 (1964); Williamson, K.D.; Harrison, R.H., J. Chem. Phys. 26, 1409 (1957) | calorimetric dvapH values near 324-363 K (incl. 43.40 +/- 0.08 at 324.11 K) | paywalled |
| Green, J.H.S., Trans. Faraday Soc. 59, 1559 (1963); Stromsoe, E., J. Chem. Eng. Data 15, 286 (1970) | gas Cp cross-checks to Chao | paywalled |
| Wilhoit, R.C.; Zwolinski, B.J., J. Phys. Chem. Ref. Data Suppl. 1 No. 2 (1973) | physical/thermodynamic properties of aliphatic alcohols (vapour pressure, density) | not located in library |
| Open-access density primaries for IPA 273-500 K with pressure dependence (compressed liquid) | the only liquid density source obtained is Kerscher 2024 (278-423 K, near saturation) | no source for T > 423 K or p dependence |

## Liquid oxygen

| Reference | Why it matters | Status |
|---|---|---|
| Schmidt, R.; Wagner, W., Fluid Phase Equilib. 19, 175-200 (1985), doi 10.1016/0378-3812(85)87016-3 | the EOS coefficients (Stewart 1991 Table 4 holds them but they were not transcribed) | Elsevier paywall; coefficients available in Stewart 1991 (read) |
| Wagner, W.; Ewers, J.; Pentermann, W., J. Chem. Thermodyn. 8, 1049 (1976); Pentermann, W.; Wagner, W., J. Chem. Thermodyn. 10, 1161 (1978) | vapour-pressure and saturated density equations | not fetched |
| JANAF Thermochemical Tables Prop. Ser. D (3/66) and TRC m-10 (12/63) | the CEA basis for the O2(L) hvap and enthalpy (stated in RP-1311 Table C.2) | not located |
| Goodwin, R.D.; Weber, L.A. (isochoric heat capacity of liquid O2, NBS 1969) and Weber (1970) | experimental basis for liquid Cp/Cv and critical point; cited in Stewart 1991 | not fetched |
| Stewart & Jacobsen alternative formulation (J. Phys. Chem. Ref. Data and NBS reports, ref 5/10/77 in Stewart 1991) | alternate EOS for comparison | not fetched |
| Gordon & McBride, NASA RP-1311 Part I (19950013764) | present in library, not read for O2(L) (Part II was read) | in library, unread |
| Stewart 1991 Table 4 and Appendix A functions | needed to implement the EOS (only ancillaries Eq. 7, 8, 10, 11 transcribed) | in the read reprint (journal p928, p945); not transcribed |
