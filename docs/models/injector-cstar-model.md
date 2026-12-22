---
stage: injector
facts:
  Predicts: The c* efficiency of a swirl coaxial injector from drop size, evaporation and mixing
  features: [I12]
  Known error: Fails. It predicted 1.00 for the fired Engine 4 injector, which reached 0.70 and 0.73
  Not covered: UNVALIDATED for every injector. Keep the c* efficiency as an input
  Used in: "`bsep injector` prints it beside the input value. Nothing else uses it"
  Code: "`bsep_sim/injector/cstar_model.py`, tests in `tests/test_injector_cstar_model.py`"
---
# Predicted c\* efficiency

The c\* efficiency says how much of the ideal combustion performance an injector reaches. This model tries to predict it from the size of the drops and how well the two sprays mix. It failed on the one engine it could be tested on, by about 28 points. The page is kept so that nobody repeats the attempt without knowing the result.

<a id="what-it-does"></a>
## Equations

\[
\eta_{c^*} = \eta_{vap} \, \eta_{mix} \tag{1}
\]

**Drop size**, for a pressure-swirl spray into gas. This is the published form by Wang and Lefebvre. The original could not be read.

\[
SMD = 4.52 \left( \frac{\sigma \mu_L^2}{\rho_A \Delta p^2} \right)^{0.25} (t \cos \theta)^{0.25} + 0.39 \left( \frac{\sigma \rho_L}{\rho_A \Delta p} \right)^{0.25} (t \cos \theta)^{0.75} \tag{2}
\]

**Evaporation.** Drops of that one size shrink as they move with the gas, following the physics behind [@priem1960propellant].

\[
\frac{d(D^2)}{dt} = - \frac{8 k_g}{\rho_L c_{p,g}} \ln(1 + B) \left( 1 + 0.3 \, Re^{1/2} Pr^{1/3} \right) \tag{3}
\]

The share evaporated by the end of the chamber gives the mixture ratio of the gas and \(\eta_{vap}\).

**Mixing.** The gas is split into a lean stream at \(R \, E_m\) and a rich one at \(R / E_m\). \(\eta_{mix}\) is their mean \(c^*\) over that of the even mixture.

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(SMD\), \(D\) | mean drop size, drop diameter | m | Eqs. (2) and (3) |
| \(\sigma, \mu_L, \rho_L\) | surface tension, viscosity, density of the liquid | N/m, Pa s, kg/m³ | property modules |
| \(\rho_A\), \(k_g\), \(c_{p,g}\) | density, conductivity, heat capacity of the gas | SI | CEA |
| \(t, \theta\) | film thickness, half angle of the spray | m, rad | [swirl model](injector-swirl.md) |
| \(\Delta p\) | injector pressure drop | Pa | design |
| \(B\) | how strongly the hot gas drives evaporation | none | CEA, latent heat |
| \(R\) | mixture ratio | none | design |
| \(E_m\) | mixing efficiency, 0.945 by default | none | input. A water test of one element in [@hulka2010performance] |

## Assumptions and valid range

| Assumption | Consequence |
|---|---|
| A swirl spray into gas | the two sprays of a coaxial element collide and merge, which is what really makes the drops |
| All drops have the same size | the large ones, which burn last, are missing |
| Mixing within one element | the pattern across the face has no effect here |
| Above the critical pressure the latent heat is taken at 0.9 of it | evaporation is then slower than it really is |

## Use in the software

`bsep injector` prints the prediction under the element table. The efficiency used everywhere else is `operating.eta_cstar`, which you set. [Reported values](injector-swirl.md#reported-c-efficiencies) for good swirl elements run from 0.90 to 0.96.

<a id="hand-check"></a>
## Verification

A drop that keeps its starting speed evaporates 95 % of its mass within \(0.864 \, u_0 D_0^2 / K\), where \(K\) is the right-hand side of Eq. (3). The model lies between the values this gives with and without the effect of the gas speed. The mixing form keeps the total mixture ratio and equals that of the ROCCID program.

## Validation

BSEP Engine 4 burned LOx and IPA through five swirl elements. The chamber and injector sizes come from drawings.

| Fire | Chamber pressure | O/F | Measured | Predicted | Error, points | Scored |
|---|---:|---:|---:|---:|---:|---|
| 3 | 14.3 bar | 1.59 | 0.699 | 0.998 | +29.9 | yes |
| 4 | 19.8 bar | 2.24 | 0.729 | 1.000 | +27.0 | yes |
| 1 | 12.5 bar | 1.59 | 0.609 | 0.998 | +38.9 | no. The fuel meter leaked |
| 2 | 15.0 bar | 1.94 | 0.650 | 0.999 | +34.9 | no. The LOx flow surged |

The model has every drop gone within 28 mm of a 130 mm chamber, so it finds no loss at all. To match the measurement the drops would have to be four to five times larger, or the mixing far worse than any reported. The measured value may also be off, because the chamber pressure was taken at a wall tap.

<a id="limits"></a>
<a id="open"></a>
## What is missing

- A drop size measured on a liquid coaxial element
- A mixing efficiency for this type of element
- A second fired engine with a known injector

Measure the efficiency on your first fire and use that.

## References

<!-- references -->
