---
stage: cooling
facts:
  Predicts: Heat transfer from a channel wall to oxygen above its critical pressure
  features: [H02]
  Known error: The adopted formula is within ±30 % on 95 % of the data it was fitted to. The other three fail on oxygen near the critical pressure
  Not covered: UNVALIDATED between 7.4 and 17 MPa, where a LOx jacket would run
  Used in: "Config `cooling.correlation: spencer_rousar` with `coolant: LOX`"
  Code: "`bsep_sim/heat/coolant.py`, `bsep_sim/heat/screening.py`, tests in `tests/test_heat_coolant.py`"
---
# Supercritical oxygen as a coolant

Oxygen can cool a chamber in place of the fuel. Above its critical pressure of 5.04 MPa it does not boil, but its density and heat capacity change steeply over a few kelvin. A formula made for water or cold hydrogen can then be wrong by a factor of three. This page compares four published formulas on measured oxygen data.

<a id="correlations"></a>
## Equations

All four give the Nusselt number, from which \(h = Nu_b \, k_b / D\).

| Name in the code | \(Nu_b\) | Made for |
|---|---|---|
| `spencer_rousar_eq7`, adopted | \(0.0025 \, Re_b Pr_b^{0.4} \left(\frac{\rho_b}{\rho_w}\right)^{-1/2} \left(\frac{k_b}{k_w}\right)^{1/2} \left(\frac{\bar c_p}{c_{p,b}}\right)^{2/3} \left(\frac{p}{p_{cr}}\right)^{-1/5} \left(1 + \frac{2}{l/d}\right)\) | oxygen, 1.75 to 34.6 MPa [@spencer1977supercritical] |
| `spencer_rousar_case21` | \(0.00905 \, Re_b^{0.95} Pr_b^{0.4} \left(\frac{\rho_b}{\rho_w}\right)^{-0.630} \left(\frac{k_b}{k_w}\right)^{0.694} \left(\frac{p}{p_{cr}}\right)^{-0.561} \left(1 + \frac{2}{l/d}\right)\) | oxygen, 17 to 34.5 MPa, same report |
| `taylor1968` | \(0.023 \, Re_b^{0.8} Pr_b^{0.4} \left(\frac{T_w}{T_b}\right)^{-(0.57 - 1.59/(x/D))}\) | hydrogen [@taylor1968method] |
| `dittus_boelter` | \(0.023 \, Re_b^{0.8} Pr_b^{0.4}\) | fluids with steady properties [@dittus1930heat] |

| Symbol | Meaning | Unit |
|---|---|---|
| \(Nu_b, Re_b, Pr_b\) | Nusselt, Reynolds and Prandtl numbers with properties at the bulk temperature | none |
| \(\rho, k, c_p\) | density, conductivity, heat capacity. Marked \(b\) in the bulk and \(w\) at the wall | kg/m³, W/(m K), J/(kg K) |
| \(\bar c_p\) | mean heat capacity from bulk to wall temperature | J/(kg K) |
| \(p\), \(p_{cr}\) | pressure, critical pressure | Pa |
| \(l/d\), \(x/D\) | distance from the inlet over the diameter | none |

Another report prints the first formula with a coefficient ten times larger and a different sign on the density term. A third [@price1980cooling] agrees with the form above, which is the one used.

## Assumptions and valid range

| Limit | Consequence |
|---|---|
| Straight tubes heated evenly all round | a cooling channel is heated from one side and curves |
| No data from 7.4 to 17 MPa | a jacket fed at 8 to 10 MPa falls in this gap |
| Heat flux up to 90 MW/m² | |

<a id="near-critical-screening"></a>
### Near-critical screening

[@hendricks1970survey] describes a region near the critical point where simple formulas fail and hot spots have been seen. `bsep run` warns when bulk oxygen is above 149 K, and when bulk IPA is above 495 K in a jacket that stays above the critical pressure. Other coolants get no warning.

The table gives the full conditions of the source. `bsep_sim/heat/screening.py` holds them for use from Python. For IPA the app draws \(T^*\) beside the wall and coolant temperatures.

| Region of the source | Condition |
|---|---|
| Near-critical region | pressure from 0.8 to 3 times critical, and coolant between the boiling temperature at 0.8 \(p_{cr}\) and \(T^*\) |
| Film straddles \(T^*\) | coolant colder and wall hotter than \(T^*\) |

\(T^*\) is the temperature at which the heat capacity peaks for that pressure.

| Pressure | \(T^*\) of oxygen | \(T^*\) of IPA |
|---:|---:|---:|
| 6 MPa | 159 K | 523 K |
| 8 MPa | 168 K | 540 K |
| 10 MPa | 174 K | 554 K |
| 12 MPa | 179 K | 564 K |

The region starts at 149 K for oxygen and 495 K for IPA. No data for heated IPA near its critical point are held, so the warning is all that the software can offer there.

## Use in the software

Set `correlation: spencer_rousar` on a circuit with `coolant: LOX`. The run carries an UNVALIDATED warning. Fuel circuits use Dittus-Boelter by default, see [the cooling march](regen-cooling.md).

<a id="data"></a>
<a id="results"></a>
## Verification

The report prints 644 rows of heated-tube data, of which 503 can be read in full. On these the adopted formula has a mean absolute error of 10.6 %, a mean error of +2.1 %, and 95.4 % of rows within ±30 %. The authors state "over 95 %". It was fitted to all of these data, so this checks only that it was entered correctly.

## Validation

The other formulas were not fitted to all of these rows, so the rest are a real test for them.

| Formula | Data | Rows | Mean error | Within ±30 % |
|---|---|---:|---:|---:|
| Case 21 | below 7.4 MPa | 67 | +87 % | 16 % |
| Case 21 | 33 to 34.5 MPa | 68 | +8 % | 90 % |
| Dittus-Boelter | all | 503 | +10 % | 58 % |
| Taylor | all | 503 | −35 % | 30 % |

Just above the critical pressure, at 5.5 to 7.4 MPa, the errors are larger still.

| Formula | Rows | Mean error | Within ±30 % |
|---|---:|---:|---:|
| Adopted formula, fitted to these rows | 43 | −0.5 % | 88 % |
| Case 21 | 43 | +80 % | 26 % |
| Dittus-Boelter | 43 | +113 % | 40 % |
| Taylor | 43 | +15 % | 63 % |

Where the near-critical warning applies, Dittus-Boelter gave 3.8 times the measured heat transfer. The warning therefore marks the right rows, although there are only 8 of them.

**Fired chambers.** [@price1980cooling] cooled copper chambers with LOx at 10 to 22 MPa. The adopted formula matched the rib temperatures at a chamber pressure of 4.1 MPa. At 8.2 MPa the coolant had to take 30 % more heat than predicted to match, on a chamber with a damaged injector. This is the only independent evidence, and it is one number.

## References

<!-- references -->
