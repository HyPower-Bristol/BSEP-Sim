---
stage: cooling
facts:
  Predicts: Viscosity and thermal conductivity of isopropanol
  features: [H02]
  Known error: "Viscosity −18 to +8 %, mean absolute 6.9 %, on 51 liquid points. Conductivity +0.1 to +1.4 % on 6 points"
  Not covered: UNVALIDATED above 403 K for viscosity and above 323 K for conductivity. A jacket passes both
  Used in: "[Cooling march](regen-cooling.md)"
  Code: "`bsep_sim/props/ipa_transport.py`, `bsep_sim/props/chung.py`, tests in `tests/test_props_ipa_transport.py`"
moved:
  equations: [why-this-method, model]
  assumptions-and-valid-range: [what-this-means-for-the-cooling-model]
  methods-that-were-not-adopted: [verification-implementation-against-the-papers-own-statistics]
  validation: [validation-held-out-2-propanol-data]
---
# IPA viscosity and conductivity

How well the fuel takes heat from the wall depends on its viscosity and thermal conductivity. No reference equation for either exists for isopropanol. The software uses one published method for viscosity and borrows the behaviour of ethanol for conductivity. Both were tested on measurements that had no part in making them.

## Equations

<a id="entropy-scaling-adopted-for-viscosity"></a>
### Viscosity

The method of [@loetgeringlin2018viscosity] ties viscosity to the residual entropy \(s^*\) of the liquid.

\[
\ln \frac{\eta}{\eta_{CE}} = A + B s^* + C s^{*2} + D s^{*3} \tag{1}
\]

\(\eta_{CE}\) is the viscosity of the thin gas and \(s^*\) comes from the PC-SAFT equation of state. For isopropanol the authors give \(A = -0.8470\), \(B = -1.0735\), \(C = 0.2102\) and \(D = -0.0624\), fitted to 379 measurements up to 2018.

<a id="thermal-conductivity-ethanol-corresponding-states"></a>
### Thermal conductivity

Ethanol and isopropanol are taken to change in the same way when temperature and pressure are divided by their critical values. One measured point sets the level.

\[
\lambda_{IPA}(T, p) = \lambda_0 \; \frac{\lambda_{eth}\!\left( T \, T_{c,e}/T_{c,i}, \; p \, p_{c,e}/p_{c,i} \right)}{\lambda_{eth}\!\left( T_0 \, T_{c,e}/T_{c,i}, \; p_0 \, p_{c,e}/p_{c,i} \right)} \tag{2}
\]

| Symbol | Value | Source |
|---|---|---|
| \(\lambda_0\) at \(T_0\), \(p_0\) | 0.1336 W/(m K) at 293.18 K and 0.1 MPa | [@ogiwara1982thermal] |
| \(T_{c,e}\), \(p_{c,e}\) | 514.71 K, 6.268 MPa for ethanol | CoolProp |
| \(T_{c,i}\), \(p_{c,i}\) | 508.3 K, 4.764 MPa for isopropanol | [@scalabrin2009fundamental] |
| \(\lambda_{eth}\) | reference equation for ethanol | CoolProp |

## Assumptions and valid range

| Limit | Consequence |
|---|---|
| Viscosity tested from 273 to 403 K | the error falls steadily with temperature, from +8 % at 273 K to −11 % at 403 K. Carried on, it would be about −20 % at 475 K |
| Conductivity tested from 293 to 323 K, at 1 atm | the error grows with temperature. Above 323 K the conductivity is probably too high |

Both trends make the predicted cooling too good. A viscosity 20 % too low raises the heat transfer coefficient by about 9 %. The run marks a coolant above either temperature as UNVALIDATED.

## Use in the software

The cooling march, the injector and the feed lines use these two functions. From Python they are `liquid_viscosity(T, p)` and `liquid_conductivity(T, p)` in `bsep_sim.props.ipa_transport`. Below 280 K they follow [handbook equations](props-ipa.md#cold-fuel).

## Verification

The coefficients were compared with the authors' printed tables and with the file in the `feos` library, and a test locks both. At the anchor Eq. (2) returns the measured value.

## Validation

### Viscosity

| Data, all newer than the method | Points | Mean error | Largest | Error of the measurement |
|---|---:|---:|---:|---:|
| [@kerscher2024viscosity], boiling liquid and under helium, 273 to 403 K | 11 | −2.3 % | 11 % | 1.1 to 2.2 % |
| The same, 1 atm, 303 to 353 K | 7 | −4.2 % | 6.0 % | 0.7 to 1.5 % |
| [@moreau2021viscosities], up to 10 MPa, 293 to 353 K | 10 | −4.7 % | 12.5 % | 3.5 % |
| The same, 20 to 100 MPa | 23 | −9.9 % | 17.5 % | 3.5 % |

### Thermal conductivity

| Data | Points | Error | Error of the measurement |
|---|---:|---|---:|
| [@ogiwara1982thermal], 298 to 323 K, 1 atm, without the anchor | 6 | +0.1 to +1.4 % | 2 % |

The points come from the same paper as the anchor, so this tests only the slope.

<a id="thermal-conductivity-hopp-gross-2019-group-contribution"></a>
## Methods that were not adopted

| Method | Function | Result |
|---|---|---|
| [@chung1988generalized], a general method for fluids | `viscosity`, `conductivity` | fails. Viscosity −44 to +80 %, conductivity +26 % |
| [@hopp2019gc], built from molecular groups | `conductivity_gc` | −0.3 to +4.8 % on data it was probably fitted to, with too flat a slope |
| [@loetgeringlin2015gc], viscosity from groups | | +43 to +86 % |

The Chung method was entered correctly. On methane, nitrogen, oxygen and water it gives errors like those its authors print. It is wrong for isopropanol because the liquid is strongly bonded.

`tools/validate_ipa_transport.py`, `validate_ipa_viscosity_es.py` and `validate_ipa_conductivity_gc.py` make the comparisons.

## References

<!-- references -->
