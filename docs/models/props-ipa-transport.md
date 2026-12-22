---
stage: cooling
about:
  Code: "`bsep_sim/props/chung.py` (generic method) and `bsep_sim/props/ipa_transport.py` (2-propanol inputs; density from [the IPA EOS](props-ipa.md))"
  Tests: "`tests/test_props_ipa_transport.py`"
  Scripts: "`tools/verify_chung.py`, `tools/validate_ipa_transport.py`, which writes `data/validation/ipa_transport_residuals.csv`"
---
# IPA (2-propanol) viscosity and thermal conductivity

Viscosity and thermal conductivity of 2-propanol (IPA) as a coolant.

## Status

| Property | Adopted function | Held-out error | UNVALIDATED |
|---|---|---|---|
| Viscosity | `viscosity_es`, PC-SAFT entropy scaling (Lötgering-Lin et al. 2018) | −17.5 to +7.9 %, mean absolute 6.9 %, on 51 liquid points at 273 to 403 K and 0.1 to 100 MPa | above 403 K, and in the vapour and supercritical states |
| Thermal conductivity | `conductivity_ethanol_cs`, ethanol mapped by corresponding states and anchored to one IPA point | +0.09 to +1.37 % on 6 points at 293 to 323 K and 0.1 MPa, within the 2 % measurement uncertainty | above 323 K |

Two other sets of functions are kept.

- `conductivity_gc` (Hopp & Gross 2019) is an alternative for conductivity. It is UNVALIDATED, because no separate 2-propanol data exist in the sources read. Against Ogiwara 1982, which is probably in its training data, it is −0.3 to +4.8 % and its slope with temperature is too flat. See [its section](#thermal-conductivity-hopp-gross-2019-group-contribution).
- The Chung 1988 functions fail held-out validation for liquid IPA and are kept for the record. Their conductivity is 26 % high on the Ogiwara data.

## Why this method

No reference transport correlation exists for 2-propanol: none was found in JPCRD or IJT (searched 2026-12-12), and the fluid has no CoolProp entry. The Kerscher et al. 2024 introduction also notes the lack of data above the normal boiling point.

Chung, Ajlan, Lee and Starling, *Ind. Eng. Chem. Res.* 27, 671-679 (1988), doi:10.1021/ie00076a024, is the standard predictive method that covers polar, associating, dense fluids from dilute gas to liquid in one formulation. Its coefficients were regressed on other fluids, so it is a genuine prediction for 2-propanol:

- 2-propanol appears in neither the paper's viscosity validation table (Table III) nor its conductivity table (Table V).
- The only 2-propanol-specific constant is the association factor κ in Table I. Chung, Lee and Starling 1984 (doi:10.1021/i100013a002) obtained it from four dilute-gas viscosity points at 393-573 K.

Local copies are in `data/external/library/chung1988-transport/` (publisher copyright, internal only).

## Model

Equation numbers below refer to the 1988 paper.

**Dilute gas.**
- Viscosity \(\eta_0\): Eqs. 1-7, using the Neufeld et al. 1972 collision integral (Eq. 2), \(\sigma = 0.809 \, V_c^{1/3}\), \(\varepsilon/k = T_c/1.2593\) and \(F_c = 1 - 0.2756 \, \omega + 0.059035 \, \mu_r^4 + \kappa\).
- Thermal conductivity \(\lambda_0\): Eq. 9, which uses the ideal-gas \(C_v\) and \(\beta = \eta/(\rho D)\).

**Dense fluid.**
- Viscosity: \(\eta = \eta_\kappa + \eta_p\), Eq. 10, with \(A_1\) to \(A_{10}\) from Table II.
- Thermal conductivity: \(\lambda = \lambda_\kappa + \lambda_p\), Eq. 12, with \(B_1\) to \(B_7\) from Table IV.
- Both are functions of \(Y = \rho V_c/6\).

All coefficients were transcribed from the scanned tables and re-read from 300-dpi crops.

The 2-propanol inputs below were fixed before any comparison with transport data:

| Input | Value | Source |
|---|---|---|
| \(T_{c}\), \(\rho_{c}\), M | 508.3 K, 271 kg/m³ (\(V_{c}\) = 221.76 cm³/mol), 60.096 g/mol | Gude & Teja 1995, as adopted in Scalabrin & Stringari 2009 Table 1 |
| ω | 0.667714 | Scalabrin & Stringari 2009 Table 1 |
| μ | 1.66 D | NSRDS-NBS 10 (Nelson, Lide & Maryott 1967), first entry, accuracy class B |
| κ | 0.143453 | Chung 1988 Table I |
| β | 0.8986 | Chung 1988 Eq. 9 correlation in ω. No fitted value is published for 2-propanol; the method prescribes the correlation in that case. |
| ideal-gas \(C_{v}\) | Scalabrin & Stringari 2009 Eq. 53, Table 15 | matches the EOS dilute limit to 1e-6 |
| ρ | Scalabrin & Stringari 2009 EOS | [IPA EOS](props-ipa.md) |

The same method is printed differently in Poling et al. (5th ed.), and the `chemicals` package follows that version. The \(\lambda_{p}\) prefactor and B₇ are rescaled in a way that cancels in the nonpolar terms. The κ column differs for B₆ (+65.529 against the paper's −65.5292) and in the \(\mu_{r}\) term of B₇. The primary paper is used here. Water discriminates the B₆ sign: thermal-conductivity AAD is 5.8 % with the paper's sign and 13.4 % with Poling's, against 8.33 % in Table V, which supports the paper. The B₇ difference is not isolated ([conflict T-9](../sources/conflicts.md)).

## Verification: implementation against the paper's own statistics

The paper's data points are not published, so `tools/verify_chung.py` compares against CoolProp's reference transport correlations over each fluid's T-p range from Tables III and V. A transcription error in Tables II or IV would show up as deviations of tens of percent.

| Fluid | AAD η % (this code) | AAD η % (Table III) | AAD λ % (this code) | AAD λ % (Table V) |
|---|---|---|---|---|
| methane | 2.51 | 2.40 | 4.05 | 2.90 |
| nitrogen | 0.97 | 1.24 | 4.98 | 7.30 |
| oxygen | 3.65 | 2.33 | 4.10 | 4.72 |
| water (κ = 0.075908, β from Chung 1984) | 3.88 | 3.08 | 5.84 | 8.33 |

The structure of \(\lambda_{\kappa}\) + \(\lambda_{p}\) also matches the independent `chemicals` 1.5.2 implementation to 0.035 %, on its own propylene example with its coefficients. This was a one-off check; `chemicals` is not a dependency.

## Validation: held-out 2-propanol data

Data are in `data/extracted/props/ipa_transport_exp.csv`, transcribed by hand. No source was used by Chung 1988 or by the EOS fit. Deviation is 100(calc − exp)/exp; "in U" is the share of points with |dev| ≤ the source's stated relative uncertainty.

| Property | Source | Method, state | n | T K | AAD % | Bias % | MAD % | In U |
|---|---|---|---|---|---|---|---|---|
| η | Kerscher et al. 2024 Table 3, doi 10.1007/s10765-023-03294-z | SLS, saturated liquid, U 1.5-1.9 % | 4 | 283-343 | 22.3 | −22.3 | −37.6 | 25 % |
| η | Kerscher 2024 Table 3, T < 280 K (EOS extrapolated) | | 1 | 273 | 44.0 | −44.0 | −44.0 | 0 % |
| η | Kerscher 2024 Table 4 | SLS under He, U 1.1-2.2 % | 6 | 303-403 | 6.0 | −4.9 | −21.6 | 33 % |
| η | Kerscher 2024 ESM Table S3 | capillary, 0.1 MPa, U 0.7-1.5 % | 7 | 303-353 | 8.0 | −7.7 | −22.1 | 29 % |
| η | Moreau et al. 2021 Table 8, doi 10.1016/j.molliq.2021.117744 | falling body, 0.1-50 MPa, U 3.5 % | 22 | 293-353 | 14.0 | −3.9 | −29.6 | 9 % |
| η | Moreau 2021, p > 50 MPa (EOS extrapolated) | 60-100 MPa | 11 | 293-353 | 38.8 | +36.6 | +79.9 | 9 % |
| λ | Ogiwara, Arai & Saito 1982 Table 1, doi 10.1252/jcej.15.335 | parallel plate, 1 atm, max U 2 % | 7 | 293-323 | 26.4 | +26.4 | +27.4 | 0 % |

The viscosity residuals (%) form a structured map, so the error is not scatter:

| p MPa \ T K | 293 | 313 | 333 | 353 |
|---|---|---|---|---|
| 0.1 | −29.6 | −15.9 | −7.2 | +0.8 (S3) |
| 10 | −26.1 | −9.9 | −1.1 | +4.1 |
| 20 | −22.7 | −4.5 | +6.0 | +12.1 |
| 40 | −15.9 | +5.8 | +20.7 | +28.7 |
| 80 | −2.8 | +25.4 | +50.6 | +62.8 |

Along saturation, Kerscher Table 4 gives +2.4 % at 363 K, +0.9 % at 383 K and −3.3 % at 403 K.

**Reading.**
1. **Temperature dependence.** The predicted temperature dependence of liquid viscosity is too weak. The prediction is about 30 % low at 293 K and crosses zero near 350 K at low pressure.
2. **Pressure dependence.** The predicted pressure dependence is several times too strong. At 353 K the measured viscosity rises 97 % from 10 to 100 MPa; the prediction rises 240 %.
3. **Thermal conductivity.** It is 26 % high with almost no temperature trend over 293-323 K, and outside the 2 % uncertainty at every point. For comparison, independent literature sets for 2-propanol differ from Ogiwara by 2-4 % (Mallan et al. 1972, as quoted by Ogiwara), which is far smaller than the 26 % error.
4. **Not an input problem.** None of the input-sensitivity variants (below) removes the structure.

**Input sensitivity.** These variants were not used to select inputs. Each value is the bias in %.

| Source | base | μ = 1.60 D | μ = 1.7 D (Reid 1977) | β of 1-propanol (1/1.43) | experimental instead of EOS density |
|---|---|---|---|---|---|
| Moreau 2021, ≤ 50 MPa | −3.9 | +11.0 | −13.0 | −3.9 | −3.7 |
| Kerscher 2024 S3 | −7.7 | +4.1 | −15.1 | −7.7 | −7.5 |
| Ogiwara 1982 (λ) | +26.4 | +31.3 | +23.0 | +26.2 | n/a |

The dipole moment alone moves viscosity by ±12 %. This sensitivity comes from the μ_r⁴ terms, whose Table II coefficients are large, and it is a property of the method for polar fluids. Replacing the EOS density with measured density changes the result by less than 0.4 %, so the failure is not caused by the EOS.

## What this means for the cooling model

**Liquid IPA, 280-403 K, ≤ 50 MPa.** Observed held-out residuals are −38 % to +29 % in viscosity and +26 % in thermal conductivity. These are larger than the scatter of typical heat-transfer correlations, so this model must not be used to size coolant passages.

**Above 403 K, supercritical and vapour states.** No held-out data exist; these states are UNVALIDATED. The only 2-propanol data the method has seen are the κ-fit dilute-gas points at 393-573 K (Chung 1984 Table II, AAD 0.20 %, in fit).

**Status.** IPA transport remains the main open property gap. Leads that were checked or remain open:
- Yang 2025, *ACS Omega* 10, 6124, doi 10.1021/acsomega.4c10815: residual-entropy scaling with a cubic EOS, with published parameters for the 151 REFPROP 10.0 fluids. The supporting-information zip (figshare 28376075, held in `data/external/library/res151-2025/`) confirms there is **no 2-propanol** entry; methanol, ethanol and ethylene glycol are covered. The paper's group-specific parameters could in principle carry over to 2-propanol, but each fluid also needs its own scaling factor ξ fitted to data, so that route is a fit, not a prediction.
- PC-SAFT group-contribution entropy scaling: Lötgering-Lin & Gross 2015 for viscosity, Hopp & Gross 2017 for conductivity.
- NIST TRC WTT critically evaluated data (subscription).
- A fit to the held-out data would contradict the predict-don't-fit directive unless a separate validation set is held back. With only three liquid sources, the remaining validation would be thin.

## Entropy scaling (adopted for viscosity)

**Method.** Lötgering-Lin, Fischer, Hopp and Gross, *Ind. Eng. Chem. Res.* 57 (2018) 4095, doi 10.1021/acs.iecr.7b04871.
- ln(η/η_CE) is a cubic in the PCP-SAFT residual entropy s*, with substance-specific coefficients A-D.
- The 2-propanol coefficients (SI Table S13) are A −0.8470, B −1.0735, C 0.2102, D −0.0624.
- The 2-propanol PCP-SAFT parameters (SI parameter table) are m 4.0249, σ 2.918 Å, ε/k 198.5953 K, \(\kappa_{AB}\) 0.03, ε_AB/k 1871.8788 K and μ 1.6608 D, with a 2B association scheme.
- Each value was checked against the SI PDF (`data/external/library/loetgeringlin2018-viscosity/`) and against the feos repository's `loetgeringlin2018.json` (copy in `data/external/feos-parameters/`). A test locks both checks.
- The authors fitted the coefficients to all 379 Dortmund Datenbank 2-propanol points and state AAD 7.24 % (median 2.37 %). Nothing was adjusted here.
- Evaluation uses feos 0.11 (`pyproject` dependency). Density is this parameter set's own PC-SAFT density, as the method defines; it is 0.2-1 % from the measured density in the validated span.

**Held-out test.** Script: `tools/validate_ipa_viscosity_es.py`; output: `data/validation/ipa_viscosity_es_residuals.csv`. Kerscher 2024 and Moreau 2021 post-date the 2018 fit, so they are held out.

| Source | State | n | AAD % | Bias % | Max abs % | Source U % |
|---|---|---|---|---|---|---|
| Kerscher 2024 Tables 3-4 | saturated liquid, or under He, 273-403 K | 11 | 4.4 | −2.3 | 11.0 | 1.1-2.2 |
| Kerscher 2024 S3 | 0.1 MPa, 303-353 K | 7 | 4.2 | −4.2 | 6.0 | 0.7-1.5 |
| Moreau 2021 | ≤ 10 MPa, 293-353 K | 10 | 4.8 | −4.7 | 12.5 | 3.5 |
| Moreau 2021 | 20-100 MPa, 293-353 K | 23 | 9.9 | −9.9 | 17.5 | 3.5 |

The residuals have structure: the deviation falls with temperature. Along saturation, Kerscher gives +7.9 % at 273 K, −0.2 % at 303 K, −4.9 % at 343 K and −11.0 % at 403 K. At 353 K, Moreau gives −12.5 % at 10 MPa and −17.5 % at 100 MPa. At 353 K and 0.1 MPa, Kerscher S3 gives −6.0 %. That point and Moreau's lowest-pressure point at the same temperature differ by about 5 %, which is more than the two stated uncertainties combined.

Compared with Chung 1988 on the same points (−44 % to +80 %), entropy scaling removes the wrong pressure dependence. A temperature trend of about −0.15 %/K remains. Extrapolated along that trend to the 450-500 K bulk temperatures of an IPA cooling jacket, the prediction would read low by roughly 15-25 %. This is a reading of the trend, not a band. In coolant terms, Nu ∝ Re^0.8 Pr^0.4 gives h ∝ μ^−0.4, so a −20 % viscosity error raises the predicted h by about 9 %, which is non-conservative.

**Group contribution (not adopted).** The Lötgering-Lin & Gross 2015 homosegmented GC (CH3 ×2, >CH, OH) was evaluated with the same script. It gives +43 % to +86 % bias.
- Its PC-SAFT liquid density for 2-propanol is 902 kg/m³ at 298 K against 781 kg/m³ measured (ethanol: 893 against 785). For hexane it gives 637 against 655, and its viscosity is within 1 %.
- The GC alcohol density is therefore the cause.
- A record hand-built from the primary Sauer et al. 2014 Tables 2-3 (Vijande mixing rules) gives exactly the same density as feos's GC builder, so the record assembly is not the cause. The error lies in the published homosegmented parameter set (its OH group was fitted to 1-alkanols) or in the association treatment; this was not resolved. Not used for viscosity.

**Hopp & Gross 2017 (superseded lead).** Hopp & Gross 2017 (*Ind. Eng. Chem. Res.* 56, 4527, doi 10.1021/acs.iecr.6b04289; SI read, `data/external/library/hopp-gross2017-conductivity/`) tabulates entropy-scaling conductivity parameters for 1-propanol but **not 2-propanol**. Using the 1-propanol values would be an assumption, so it is not done. 

## Thermal conductivity: ethanol corresponding states

**Basis.** Ethanol is assumed to behave like IPA where IPA data are missing. Absolute ethanol conductivity is 23-25 % above the IPA data at 293-323 K, so it is not used directly. Only its shape is borrowed:

\[
\lambda_{IPA}(T, p) = \lambda_{IPA}^{meas}(T_0, p_0) \; \frac{\lambda_{eth}\!\left( T \, \dfrac{T_{c,e}}{T_{c,i}}, \; p \, \dfrac{p_{c,e}}{p_{c,i}} \right)}{\lambda_{eth}\!\left( T_0 \, \dfrac{T_{c,e}}{T_{c,i}}, \; p_0 \, \dfrac{p_{c,e}}{p_{c,i}} \right)}
\]

- **Anchor:** \(T_0 = 293.18\) K, \(p_0 = 0.1\) MPa, \(\lambda = 0.1336\) W/(m K) (Ogiwara 1982 Table 1).
- **Critical constants:** ethanol 514.71 K and 6.268 MPa (CoolProp); IPA 508.3 K and 4.764 MPa (the EOS).
- **Ethanol conductivity:** the Assael et al. 2013 JPCRD reference correlation, as implemented in CoolProp.

**Held-out comparison** (the other six Ogiwara points): +0.38, +0.09, +0.50, +0.65, +0.89 and +1.37 %. All lie within the stated 2 % uncertainty.
- The residual rises with temperature: ethanol's relative slope is −3.4 % over 30 K against IPA's −4.6 %.
- Extrapolated, that trend would over-predict IPA conductivity above 323 K, the same unsafe direction as GC but less steep.

**Jacket conditions (8 MPa).** The model gives 0.130, 0.124, 0.117 and 0.111 W/m K at 350, 400, 450 and 500 K. GC gives 0.134, 0.131, 0.126 and 0.116. These values are UNVALIDATED.

`IPACoolant` uses this method.

## Thermal conductivity: Hopp & Gross 2019 group contribution

**Method.** Hopp & Gross, *Ind. Eng. Chem. Res.* 58, 20441 (2019), doi 10.1021/acs.iecr.9b04289. Paper and SI read: `data/external/library/hopp-gross2019-gc-conductivity/`.

- **Equation of state.** Homosegmented GC PCP-SAFT from Sauer, Stavrou & Gross 2014 (doi 10.1021/ie502203w; `data/external/library/sauer2014-gc-pcsaft/`).
  - 2-propanol = 2 CH3 + >CH + OH.
  - The CH3 and >CH values come from Table 2; OH, with its association parameters, from Table 3.
  - All three were checked against the paper and match feos `sauer2014_homo.json`.
- **Reference conductivity (Eq. 4).** \(\lambda_{ref} = \lambda_{CE} + e^{2 s^*} \lambda_{int}\), with \(\lambda_{int} = m^2 \sigma^3 \frac{\varepsilon}{k} \left( c_1 T^* + c_2 T^{*2} \right)\) and \(T^* = k T/(m \varepsilon)\).
- **Correlation (Eq. 5).** \(\ln(\lambda/\lambda_{ref}) = A + B s^* + C \left( 1 - e^{s^*} \right) + D s^{*2}\).
- **Group sums (Eq. 6).** A, B and C are summed over groups (SI Table S1, image-checked). \(D = n_t D_{OH} = 4 \times 0.0038\).
- **Resulting parameters.** A = 0.123889, B = −0.046502, C = 1.729278, D = 0.0152.
- **Evaluation.** feos 0.11 (`State.thermal_conductivity`). The test suite recomputes Eqs. 4-5 by hand from feos's residual entropy and matches to 1e-9.

**Conflict resolved.** The Chapman-Enskog prefactor printed in Eq. 4 (83.235 × 10⁻²⁰/10^{3/2}, with σ in m and M in kg/mol) gives dilute-gas conductivities 10³ too large. feos uses 0.083235 with σ in Å and M in g/mol, the standard Chapman-Enskog constant. That version gives 0.025 W/m K for 2-propanol vapour at 400 K, the right magnitude, and it is the one used.

**Why it is UNVALIDATED.**
- The source regressed the OH group to all alcohol data in the Dortmund Data Bank. Its own 2-propanol AAD (4.64 % over 396 points; SI Table S4) is therefore in-sample.
- The only local data, Ogiwara 1982, was very likely in that training set.
- No 2-propanol conductivity data published after 2019 was found (ThermoML holds none; searched 2026-12-12).

**Comparison with Ogiwara 1982** (`tools/validate_ipa_conductivity_gc.py`, `data/validation/ipa_conductivity_gc_residuals.csv`; not a held-out test):

| T K | 293.2 | 298.2 | 303.2 | 308.2 | 313.1 | 318.1 | 323.1 |
|---|---|---|---|---|---|---|---|
| GC dev % | −0.29 | +0.79 | +1.16 | +2.22 | +2.96 | +3.77 | +4.81 |
| Chung dev % | +27.4 | +27.4 | +26.5 | +26.4 | +26.0 | +25.6 | +25.5 |

**Slope bias.**
- The GC curve is almost flat (0.1332 to 0.1335 W/m K), while the data fall by 0.0002 W/m K per K.
- Continued to jacket temperatures (400-530 K), the bias would over-predict k, and with it \(h_{c}\). That is the unsafe direction for wall temperature.
- The cause is plausibly the GC equation of state's 2-propanol density error: 906 kg/m³ at 293 K against 785 measured.
- The method is adopted in `IPACoolant` only because it is far closer than Chung. Every result that uses it is UNVALIDATED on the coolant side.
