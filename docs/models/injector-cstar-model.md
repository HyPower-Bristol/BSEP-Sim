---
stage: injector
facts:
  Predicts: The c* efficiency of a swirl coaxial injector from drop size, evaporation and mixing
  features: [I12]
  Known error: Fails. It predicted 0.98 and 0.99 for the fired Engine 4 injector, which reached 0.70 and 0.73
  Not covered: UNVALIDATED for every injector. Keep the c* efficiency as an input
  Used in: "`bsep injector` with `--cstar` and the c* efficiency branch of the Injector stage show it beside the input value. No other result uses it"
  Code: "`bsep_sim/injector/cstar_model.py`, tests in `tests/test_injector_cstar_model.py`"
---
# Predicted c\* efficiency

The c\* efficiency says how much of the ideal combustion performance an injector reaches. This model tries to predict it from the size of the drops and how well the two sprays mix. It failed on the one engine it could be tested on, by 26 to 28 points. A fixed value of 0.94 would have missed by less. The page is kept so that nobody repeats the attempt without knowing the result.

<a id="what-it-does"></a>
## Equations

\[
\eta_{c^*} = \eta_{vap} \, \eta_{mix} \tag{1}
\]

**Drop size**, for a pressure-swirl spray into gas. This is the published form by Wang and Lefebvre. The original could not be read.

\[
SMD = 4.52 \left( \frac{\sigma \mu_L^2}{\rho_A \Delta p^2} \right)^{0.25} (t \cos \theta)^{0.25} + 0.39 \left( \frac{\sigma \rho_L}{\rho_A \Delta p} \right)^{0.25} (t \cos \theta)^{0.75} \tag{2}
\]

**Evaporation.** Each spray is five drop sizes with a fifth of the mass each, taken from a log-normal spread with a geometric standard deviation of 2.3. That spread and the drop equations follow the sprays of [@priem1958propellant].

\[
D_{mm} = SMD \, e^{\frac{1}{2} \ln^2 \sigma_g}, \qquad \frac{d(D^2)}{dt} = - \frac{8 k}{\rho_L c_p} \ln(1 + B) \left( 1 + 0.3 \, Re^{1/2} Pr^{1/3} \right) \tag{3}
\]

\[
\frac{dv}{dt} = \frac{3}{4} \frac{C_D \, \rho \, u^2}{\rho_L D}, \qquad C_D = 27 \, Re^{-0.84} \tag{4}
\]

The share evaporated by the end of the chamber gives the mixture ratio of the gas and \(\eta_{vap}\).

**Mixing.** The gas is split into a lean stream at \(R \, E_m\) and a rich one at \(R / E_m\). \(\eta_{mix}\) is their mean \(c^*\) over that of the even mixture.

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(SMD\), \(D_{mm}\), \(D\) | mean drop size by area, by mass, and diameter of one size | m | Eqs. (2) and (3) |
| \(\sigma_g\) | geometric standard deviation of the drop sizes, 2.3 | none | the same report |
| \(\sigma, \mu_L, \rho_L\) | surface tension, viscosity, density of the liquid | N/m, Pa s, kg/m³ | property modules |
| \(\rho_A\) | density of the chamber gas | kg/m³ | CEA |
| \(\rho, k, c_p\) | gas around the drop, at the mean of gas and drop temperature | SI | CEA with the fits of the same report |
| \(v, u, C_D\) | speed of the drop, its speed through the gas, drag coefficient | m/s, m/s, none | Eq. (4) |
| \(t, \theta\) | film thickness, half angle of the spray | m, rad | [swirl model](injector-swirl.md) |
| \(\Delta p\) | injector pressure drop | Pa | design |
| \(B\) | how strongly the hot gas drives evaporation | none | CEA, latent heat |
| \(R\) | mixture ratio | none | design |
| \(E_m\) | mixing efficiency, 0.945 by default | none | input. A water test of one element in [@hulka2010performance] |

## Assumptions and valid range

| Assumption | Consequence |
|---|---|
| A swirl spray into gas | the two sprays of a coaxial element collide and merge, which is what really makes the drops |
| The spread of drop sizes comes from cold sprays of other elements | the largest drops burn last and decide the loss |
| Mixing within one element | the pattern across the face has no effect here |
| Above the critical pressure the latent heat is taken at 0.9 of it | evaporation is then slower than it really is |

## Use in the software

`bsep injector --cstar` prints the prediction after the injector results, with a warning that the model failed its test. The efficiency used everywhere else is `operating.eta_cstar`, which you set. [Reported values](injector-swirl.md#reported-c-efficiencies) for good swirl elements run from 0.90 to 0.96.

<a id="hand-check"></a>
## Verification

The evaporation part reproduces a published curve for oxygen sprays in [@priem1958propellant]. A single drop at rest lives for the time that follows by hand from Eq. (3). The mixing form keeps the total mixture ratio and equals that of the ROCCID program.

## Validation

BSEP Engine 4 burned LOx and IPA through five swirl elements. The chamber and injector sizes come from drawings.

| Fire | Chamber pressure | O/F | Measured | Predicted | Error, points | Scored |
|---|---:|---:|---:|---:|---:|---|
| 3 | 14.3 bar | 1.59 | 0.699 | 0.980 | +28.1 | yes |
| 4 | 19.8 bar | 2.24 | 0.729 | 0.992 | +26.3 | yes |
| 1 | 12.5 bar | 1.59 | 0.609 | 0.976 | +36.7 | no. The fuel meter leaked |
| 2 | 15.0 bar | 1.94 | 0.650 | 0.992 | +34.2 | no. The LOx flow surged |

The model has 95 % of the spray gone within 84 to 101 mm of a 130 mm chamber, so it finds almost no loss. The verification registry marks it **FAILED**, because a fixed guess of 0.94 is closer to the two scored fires than the model. The measured value may also be off, because the chamber pressure was taken at a wall tap.

<a id="limits"></a>
<a id="open"></a>
## What is missing

- A drop size measured on a liquid coaxial element
- A mixing efficiency for this type of element
- A second fired engine with a known injector

Measure the efficiency on your first fire and use that.

## References

<!-- references -->
