---
stage: injector
facts:
  Gives: Your c* efficiency beside published values for the same type of element, and the mixing it asks for
  features: [I12]
  Known error: Not known for a new engine
  Not covered: UNVALIDATED. Nothing on this page changes the efficiency you entered
  Used in: "c* efficiency on the [Injector stage](../guide/injector.md), `bsep injector --cstar`"
  Code: "`bsep_sim/injector/cstar_link.py`, tests in `tests/test_injector_cstar_link.py`"
moved:
  verification: [hand-check]
  what-is-compared: [the-prediction]
---
# Is the c* efficiency realistic?

The c\* efficiency of a design is an input, and the specific impulse follows it directly. The injector decides most of it. No model here predicts it well enough, so this check puts your value beside what others have reached.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="what-is-compared"></a>
## What is compared

| Row | Meaning |
|---|---|
| Input | your `operating.eta_cstar`, which every result uses |
| Reported | published values for the same [type of element](injector-types.md) |
| Mixing needed | the mixing efficiency \(E_m\) that would give your value if all the propellant evaporated |
| Predicted | the [c\* model](injector-cstar-model.md), for LOx and IPA in coaxial swirl elements. It failed its test, and the error is shown beside it |

\(E_m\) splits the gas into two streams, at \(O/F \times E_m\) and at \(O/F / E_m\), as the ROCCID program does [@klem1990combustor]. The efficiency is

\[
\eta = \frac{x \, c^*(O/F \times E_m) + (1 - x) \, c^*(O/F / E_m)}{c^*(O/F)} \tag{1}
\]

with the share \(x\) that keeps the mean mixture ratio. A mixing test on water measures \(E_m\), so this row is a target for that test. If some propellant does not evaporate, the element has to mix better than shown.

<a id="reported-values"></a>
## Reported values

| Element | c\* efficiency | Source |
|---|---|---|
| `coax_swirl` | 0.70 to 0.73 | BSEP Engine 4, LOx and IPA, 14 to 20 bar, two fires with known feed faults |
| `single_swirl` | 0.90 to 0.96, one at 0.984 | [@hulka2010performance], LOx and methane |
| `shear_coax` | 0.941 to 0.971 | the same, one element with gaseous methane |
| `like_doublet` | 0.894 to 0.957 | [@pavli1979design], LOx with RP-1 and with natural gas, 41 bar. One value of 0.956 with methane is from [@hulka2010performance] |
| `unlike_triplet` | 0.918 to 1.008 | [@schoenman1983combustion], LOx and ethanol, 14 to 27 bar, an energy release efficiency from thrust. [@pavli1979design], LOx and RP-1, 41 bar, 0.991 to 1.004 |
| `pintle` | 0.83 to 0.95 | [@calvignac2003design], LOx and hydrogen, 13 bar |

For `coax_swirl` the program also lists the `single_swirl` values, because that is the nearest type with published data. Other types have no published value here. Apart from Engine 4 none of these is for LOx and IPA.

The demo engine is set to 0.93. That needs an \(E_m\) of at least 0.59 and lies within the values for swirl elements on methane. It is far above what Engine 4 reached.

## Verification

**By hand.** Take a made-up curve \(c^* = 1800 - 160 \, (O/F - 1.6)^2\), an O/F of 1.6 and \(E_m = 0.8\). The streams are at 1.28 and 2.0. The share is \(x = 2.28 / (1.8 \times 2.6) = 0.487\). The values of c\* are 1,783.6 and 1,774.4 m/s, so \(\eta = 1778.9 / 1800 = 0.9883\). The software gives back \(E_m = 0.800\).

## References

<!-- references -->
