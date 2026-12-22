---
stage: cooling
about:
  Code: "`bsep_sim/heat/coolant.py`"
  Tests: "`tests/test_heat_coolant.py`"
  Screening: "`bsep_sim/heat/screening.py`; check script `tools/screen_sc_oxygen.py`"
  Scripts: "`tools/validate_sc_oxygen.py`, which writes `data/validation/sc_oxygen_spencer_residuals.csv`"
---
# Coolant-side heat transfer: supercritical oxygen

Four published correlations for the heat transfer coefficient of supercritical oxygen in a heated channel.

## Status

- Spencer-Rousar Eq. 7 is VERIFIED. The code reproduces the report's stated fit. It has no held-out validation in the open data held here, and its only independent check is Price 1980 (below).
- Dittus-Boelter, Taylor 1968 and Spencer-Rousar Case 21 were tested on oxygen data they were not fitted to. They fail in the window just above the critical pressure, 5 to 12 MPa.
- LOx-coolant heat transfer in an engine is therefore UNVALIDATED. Its in-sample spread is given below and labelled as in-sample.

## Correlations

All are written in groups based on the bulk state, \(Nu_b = h D / k_b\), \(Re_b = G D / \mu_b\) and \(Pr_b\). They take the property ratios carried on a heated-tube data card, so the same functions run on tabulated data or on property-model output.

| Function | Source | Form | Basis |
|---|---|---|---|
| `spencer_rousar_eq7` | Spencer & Rousar, NASA CR-135339 (1977) Eq. 7, image-checked | \(0.0025 \, Re_b Pr_b^{0.4} \left(\frac{\rho_b}{\rho_w}\right)^{-1/2} \left(\frac{k_b}{k_w}\right)^{1/2} \left(\frac{\bar c_p}{c_{p,b}}\right)^{2/3} \left(\frac{P}{P_{cr}}\right)^{-1/5} \left(1 + \frac{2}{l/d}\right)\) | Supercritical O2, 1.75-34.6 MPa, q to 90 MW/m² (Table V ranges in `RANGE_SR7`); stated "over 95 % within ±30 %" of its own data |
| `spencer_rousar_case21` | same report, Case 21 (Fig. 15) | \(0.00905 \, Re_b^{0.95} Pr_b^{0.4} \left(\frac{\rho_b}{\rho_w}\right)^{-0.630} \left(\frac{k_b}{k_w}\right)^{0.694} \left(\frac{P}{P_{cr}}\right)^{-0.561} \left(1 + \frac{2}{l/d}\right)\) | Fitted to the 1977 investigation's 17-34.5 MPa data only |
| `taylor1968` | Taylor, NASA TM X-52437 (1968) Eq. (1) | \(0.023 \, Re_b^{0.8} Pr_b^{0.4} \left(\frac{T_w}{T_b}\right)^{-(0.57 - 1.59/(x/D))}\) | Hydrogen, 4622 points |
| `dittus_boelter` | heating form, McAdams constant | \(0.023 \, Re_b^{0.8} Pr_b^{0.4}\) | Constant-property baseline |

Price (NASA TM-81503, 1980) prints Eq. 7 with every constant identical. The Aerojet CR-171713 version (coefficient 0.025, density ratio to +½) conflicts with it and is not used ([sources/coolant/19780009399](../sources/coolant/19780009399.md)).

## Data

Spencer & Rousar CR-135339 Table VII, cards 1-714, transcribed with per-cell flags. Of 644 printed rows, 503 have every needed cell readable. Each card carries \(Re_{b}\), \(Pr_{b}\), \(Nu_{b}\) and the property ratios as the authors computed them with their 1977 oxygen properties; Nu uses \(h = q / (T_{wall,inner} - T_{bulk})\), checked against the report's Table II printout.

These printed groups are used directly. The test therefore does not depend on `props/oxygen.py`, whose EOS validity ends at 300 K, below most of these wall temperatures. \(P_{cr}\) = 5.043 MPa (the report's value is not stated in the pages read).

The cards come in three blocks:

- **Cards 1-81:** Powell, JPL 1956, at 1.75-7.4 MPa.
- **Cards 82-212:** Rousar-Miller Aerojet IR&D, at 32.7-34.5 MPa.
- **Cards 213 and above:** the 1977 investigation, at 17-34.5 MPa.

Roles, fixed before running:

- Eq. 7 was fitted to all blocks, so comparing it here is **verification**.
- Case 21 was fitted to cards 213 and above, so cards 1-212 are **held out** for it.
- Dittus-Boelter and Taylor 1968 were developed on other fluids, so all cards are **held out** for them.

## Results

The deviation is \(Nu_{pred}/Nu_{meas} - 1\).

| Correlation | Block | n | AAD % | Bias % | Within ±30 % | Role |
|---|---|---|---|---|---|---|
| Eq. 7 | all | 503 | 10.6 | +2.1 | 95.4 % | verification (report: >95 %) |
| Case 21 | Powell 1956 (low P) | 67 | 86.7 | +86.7 | 16 % | held out |
| Case 21 | Rousar-Miller (33-34.5 MPa) | 68 | 13.6 | +7.7 | 90 % | held out |
| Dittus-Boelter | all | 503 | 38.4 | +10.3 | 58 % | held out |
| Taylor 1968 | all | 503 | 39.5 | −34.7 | 30 % | held out |

By pressure, for the window nearest TC-A: 5.04-12 MPa, which contains only Powell cards at 5.45-7.41 MPa (P/P_cr 1.08-1.47, \(T_{b}\) 106-566 K, \(T_{w}\) 333-1000 K, q ≤ 14.2 MW/m², G ≤ 27×10³ kg m⁻² s⁻¹):

| Correlation | n | AAD % | Bias % | Median % | Within ±30 % |
|---|---|---|---|---|---|
| Eq. 7 (in-sample) | 43 | 13.4 | −0.5 | −4.0 | 88 % |
| Case 21 (held out) | 43 | 80.0 | +80.0 | +52.8 | 26 % |
| Dittus-Boelter (held out) | 43 | 116 | +113 | +77 | 40 % |
| Taylor 1968 (held out) | 43 | 39.5 | +14.9 | −2.4 | 63 % |

**Reading.**

- No correlation fitted elsewhere predicts this O2 data to within ±30 % for most points.
- The constant-property baseline over-predicts by about 2x near the critical pressure.
- Case 21 does not extrapolate in pressure: its (P/P_cr)^−0.561 term fitted at 17-34.5 MPa gives +87 % at low pressure.
- The H2-derived Taylor form is biased −35 % overall.

**Independent check of Eq. 7: Price 1980.** LOx-cooled H2/O2 chambers, copper liner, coolant 10-22 MPa. At Pc 4.14 MPa the predicted rib temperature followed the measured one. At Pc 8.1-8.3 MPa the coolant h had to be raised about 30 % to match the rib thermocouples, so Eq. 7 was conservative there. That second chamber had a damaged injector. This is the only held-out evidence. It is a model-inferred single factor, not a residual set, so no uncertainty is derived from it.

## Implications for TC-A

- At 80-100 bar delivery, LOx coolant sits at P/P_cr 1.6-2.0. This falls in the gap between the Powell data (≤ 7.4 MPa) and the 17-34.5 MPa data.
- Eq. 7 is the only formula with O2 data on both sides of that gap. Its accuracy in the gap is in-sample only: 88 % within ±30 % at 5.5-7.4 MPa, and 95-98 % at 17-34.5 MPa.
- The one independent hot-fire check (Price) says it under-predicts h, which is conservative for wall temperature.
- LOx-coolant wall temperatures for the TC-A trade can be computed with Eq. 7, but must carry the UNVALIDATED flag until held-out data in the 6-17 MPa band are found.

## Near-critical screening

`bsep_sim/heat/screening.py` raises flags; it does not predict. It is based on Hendricks, Simoneau & Smith (NTRS 19710003560, printed pp. 18-19).

**Region IV** is the near-critical region: 0.8 < P/P_cr < 3, with bulk temperature from T_sat(0.8 \(P_{cr}\)) up to about T*. T* is the transposed critical temperature, where \(c_{p}\) peaks on the isobar (`t_pseudocritical`).
- In this region Dittus-Boelter-type forms "do not correlate", and wall-temperature spikes were reported (Powell, LOX).
- The boundaries were drawn for hydrogen; the source calls them "probably reasonable" for other fluids.

**Second flag (`film_straddles`):** \(T_{b}\) < T* < \(T_{w}\), i.e. the Eckert parameter lies in (0, 1).

**Check on the O2 cards.** Script: `tools/screen_sc_oxygen.py`. The screen was defined before the split was examined. For O2, T_sat(0.8 \(P_{cr}\)) = 148.87 K.

| Subset | n | Eq. 7 (in-sample): bias %, within ±30 % | Dittus-Boelter: bias %, within ±30 % | Taylor 1968: bias %, within ±30 % |
|---|---|---|---|---|
| Region IV (bulk) | 8 | +0.9, 75 % | **+279, 0 %** | +90, 0 % |
| Film straddles T*, P/P_cr < 3 | 22 | −2.7, 86 % | **+141, 23 %** | +27, 55 % |
| P/P_cr < 3, not flagged | 45 | +7.5, 84 % | +44, 58 % | −13, 62 % |
| Film straddles T*, P/P_cr ≥ 3 | 353 | +1.3, 98 % | +5.7, 57 % | −41, 21 % |
| P/P_cr ≥ 3, not straddling | 83 | +3.5, 92 % | −23, 76 % | −35, 42 % |

**Reading.**
- The flags mark where a correlation without property ratios fails. In region IV the measured h is about 1/3.8 of the constant-property value.
- Above P/P_cr = 3, straddling T* no longer matters for Dittus-Boelter. This is consistent with Hendricks' upper bound.
- Eq. 7 keeps its in-sample accuracy inside the flagged subsets, but the region-IV subset has only 8 cards.

**TC-A coolant states** (T* from the EOS, `t_pseudocritical`):

| p MPa | O2: P/P_cr | O2: T* K | IPA: P/P_cr | IPA: T* K |
|---|---|---|---|---|
| 6 | 1.19 | 159.3 | 1.26 | 522.7 |
| 8 | 1.59 | 167.6 | 1.68 | 540.4 |
| 10 | 1.98 | 174.1 | 2.10 | 554.3 |
| 12 | 2.38 | 179.3 | 2.52 | 563.8 |

At 80-100 bar delivery, both coolants sit inside Hendricks' pressure band.
- **LOx:** it enters near 90-100 K and region IV begins at a bulk temperature of 148.9 K. A LOx jacket that heats the oxygen past about 149 K is in region IV, where only Eq. 7 has any O2 support, and that support is in-sample.
- **IPA:** T_sat(0.8 \(P_{cr}\)) = 495.1 K (Scalabrin ancillary), so region IV begins at a bulk temperature of 495 K. Any wall hotter than 540-554 K straddles T*.
- No IPA heated-tube data in the near-critical band are held, so an IPA-cooled design must keep \(T_{w}\) below T* or carry the flag.
