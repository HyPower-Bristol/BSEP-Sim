---
stage: cooling
facts:
  Predicts: Heat radiated from hot water vapour and carbon dioxide to the chamber wall
  features: [H05]
  Known error: Not known. The source states no accuracy
  Not covered: UNVALIDATED. Soot is left out, and it can radiate as much as the gas
  Used in: "[Cooling stage](../guide/cooling.md). Config `gas_side.radiation: true`"
  Code: "`bsep_sim/heat/radiation.py`, tests in `tests/test_heat_radiation.py`"
---
# Gas radiation

Water vapour and carbon dioxide at 2,000 K and above radiate enough heat to matter in the chamber, where the gas is dense and slow. At the throat the gas is thin, and convection is far larger. This model adds the radiated heat to the [convective heat flux](heat-gas-side.md). It is off unless the design switches it on, and the demo engine does.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="what-it-does"></a>
## Equations

\[
q_{rad} = \left[ 5.74 \, (p_{H_2O} \, r)^{0.3} + 4 \, (p_{CO_2} \, r)^{0.3} \right] \left( \frac{T_g}{100} \right)^{3.5} \tag{1}
\]

The relation is by [@kirchberger2008prediction], as printed in [@koehler2020am].

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(q_{rad}\) | radiated heat flux | W/m² | result |
| \(p_{H_2O}\), \(p_{CO_2}\) | partial pressures, from the chamber composition and the local pressure | bar | CEA, 1-D flow |
| \(r\) | radius of the chamber at the station | m | contour |
| \(T_g\) | gas temperature at the station | K | 1-D flow, with the c\* efficiency included |

<a id="source-and-validity"></a>
<a id="not-validated-not-modelled"></a>
## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Fitted on chambers of 20 to 37 mm bore with kerosene and oxygen gas, at 30 and 60 bar | the demo engine has a bore of 62 mm, which is outside |
| The original paper could not be read | the equation is from later theses that quote it |
| The unit of \(r\) is not printed | metres reproduce the share of 3 to 8 % that the source quotes. Centimetres would give four times more |
| Made for chambers | its use in the convergent, throat and bell is an extrapolation |
| Composition fixed at the chamber value | |
| The wall does not radiate back | the net heat into the wall is a little lower than the model says |
| No soot | a fuel-rich flame may radiate more |

With a film or a silica layer the radiation is added in full. Neither is assumed to block it.

<a id="hand-calculation-demo-engine-injector-end-m-about-0"></a>
## Verification

By hand, at the injector end of the demo engine:

| Step | Value |
|---|---|
| \(p_{H_2O} = 0.295 \times 40\) bar, \(r = 0.0309\) m | \((p r)^{0.3} = 0.737\) |
| \(p_{CO_2} = 0.062 \times 40\) bar | \((p r)^{0.3} = 0.462\) |
| \(T_g = 2206\) K | \((T_g/100)^{3.5} = 5.04 \times 10^4\) |
| \(q_{rad}\) | \((5.74 \times 0.737 + 4 \times 0.462) \times 5.04 \times 10^4 = 0.307\) MW/m² |

The software gives 0.305 MW/m² at the slightly lower temperature of the moving gas.

<a id="demo-engine-result-configsdemo_3kn_40baryaml-radiation-off-then-on"></a>
## Use in the software

| Demo engine | Radiation off | Radiation on |
|---|---:|---:|
| Heat flux in the chamber, 100 mm before the throat | 4.11 MW/m² | 4.33 MW/m² |
| Heat flux at the throat | 10.08 MW/m² | 10.16 MW/m² |
| Wall temperature in the chamber | 902 K | 924 K |
| Peak wall temperature, at the throat | 1,158 K | 1,164 K |
| Coolant outlet | 401 K | 404 K |

Radiation adds 5.4 % to the heat flux in the chamber and 0.8 % at the throat.

## Validation

None. The share of 5.4 % lies in the 3 to 8 % that the source gives for its own engines.

## References

<!-- references -->
