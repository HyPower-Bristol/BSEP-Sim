---
stage: nozzle
facts:
  Predicts: The real mass flow through the throat as a fraction of the ideal 1-D flow
  features: [E01]
  Known error: Reads 0.004 to 0.007 above the measured value where the throat curvature is 2 throat radii or more
  Not covered: UNVALIDATED for a curvature between 0.6 and 2 throat radii, except at 0.625
  Used in: "The nozzle check of `bsep run`. The value is reported and does not change the throat size"
  Code: "`bsep_sim/nozzle/discharge.py`, tests in `tests/test_nozzle_discharge.py`"
moved:
  what-is-missing: [open]
---
# Throat discharge coefficient

Gas passing a curved throat does not all reach the speed of sound on the same plane, and a thin layer at the wall moves slowly. Less mass flows than 1-D theory says. The discharge coefficient \(C_d\) is the ratio of the two. It has a part from the curvature and a part from the boundary layer.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<figure markdown>
![Discharge coefficient against wall curvature with the measured points](../img/figures/discharge.svg){.diagram}
<figcaption>The model at γ = 1.4 against measurements, with the accuracy stated by their authors.</figcaption>
</figure>

<a id="model"></a>
## Equations

\[
C_d = C_{d,inv}(R, \gamma) - \Delta C_{d,visc}(Re^*), \qquad R = \frac{r_c}{r_t} \tag{1}
\]

### Curvature

The curvature part is a series solution for a circular-arc throat. This form uses \(1 + R\), which keeps it usable at tight throats.

\[
1 - C_{d,inv} = \frac{\gamma+1}{(1+R)^2} \left[ \frac{1}{96} - \frac{8\gamma - 27}{2304 (1+R)} + \frac{754 \gamma^2 - 909 \gamma + 3087}{276480 (1+R)^2} \right] \tag{2}
\]

The method is that of [@hall1962transonic] and [@kliegel1969transonic]. The third-order terms printed in both papers contain errors. Equation (2) comes from an independent symbolic derivation that reproduces their velocity terms. The [derivation](../sources/nozzle/transonic-series-derivation.md) and the [comparison of the printed forms](../sources/nozzle/kliegel-levine1969.md) are in the source notes. `cd_inviscid_forms` returns every printed form beside the corrected one.

### Boundary layer

The boundary-layer part is the laminar theory of [@tang1978discharge] for an adiabatic wall and \(Pr = 1\).

\[
\Delta C_{d,visc} = \left( \frac{\gamma+1}{2} \right)^{3/4} \left\{ \frac{8 (9 - 4\sqrt 6)}{3 (\gamma+1)} + \frac{4 \sqrt 6}{3} \right\} Re^{*\,-1/2} - \frac{2 \sqrt 2}{3} \, \frac{(\gamma-1)(\gamma+2)}{\sqrt{\gamma+1}} \, Re^{*\,-1} \tag{3}
\]

\[
Re^* = \frac{1}{\sqrt R} \, \frac{\rho^* u^* D}{\mu^*} \tag{4}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(C_d\) | real mass flow over ideal mass flow | none | result |
| \(r_c\), \(r_t\) | radius of curvature of the throat wall, throat radius | m | contour |
| \(\gamma\) | ratio of specific heats | none | CEA |
| \(\rho^*, u^*, \mu^*\) | density, speed and viscosity at the sonic state | kg/m³, m/s, Pa s | chamber conditions |
| \(D\) | throat diameter | m | contour |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Circular-arc throat | a throat of another shape needs its own solution |
| \(R\) of 0.6 or more | the series starts to diverge below about 0.66, and no value is given under 0.6. The engine still runs, and the discharge coefficient reads **not checked** |
| Laminar boundary layer | fired engines have a turbulent one, which takes away more flow |
| \(Re^*\) from 200 to 3.4 × 10⁴ | an engine is far above this. Using it there needs `allow_extrapolation=True`, and the result says so |
| The two parts add | an assumption of this model, tested below |

A printed throat is rough and may be out of round. The real flow area comes from measuring the part and from a cold-flow test, and no model replaces that.

## Use in the software

`bsep run` reports `cd_inviscid`. The demo engine has \(R\) between 0.6 and 2, so its value of 0.9946 is marked UNVALIDATED. The c\* efficiency measured on a fire already contains the effect of \(C_d\), so the two must not both be applied.

## Verification

Equation (2) agrees with the symbolic derivation in 15 tabulated cases, for all five forms, three printed and two derived, to 2 × 10⁻⁶. The leading coefficients of Eq. (3) are 2.727 at γ = 1.4 and 3.062 at γ = 5/3, as in the published table. The [2-D flow solver](fast-cfd.md#verification) gives the same curvature part within 7 × 10⁻⁵ for \(R\) of 1, 2 and 4.

## Validation

The measured points and the rule for scoring them were fixed before the model was run. Nothing was adjusted.

### Large nozzles

| Data | \(R\) | Points | Predicted less measured | Stated accuracy |
|---|---:|---:|---:|---:|
| [@cuffel1969transonic] | 0.625 | 1 | −0.0038 | none given |
| [@back1965prediction] | 0.625 | 1 | +0.0006 | ±0.01 |
| The same | 2.0 | 1 | +0.0073 | ±0.01 |
| [@szaniszlo1975experimental] | 2.29 | 5 | +0.0040 to +0.0062 | ±0.0025 |

The model is always high for \(R\) of 2 or more. Its laminar boundary layer is thinner than the turbulent one of the real flow. These are two nozzles, so the range is not an uncertainty band, and no correction is applied.

No measurement at a high Reynolds number exists between \(R\) of 0.625 and 2.

### Small laminar nozzles

| Model | Mean error | Mean absolute error | Inside the stated accuracy |
|---|---:|---:|---:|
| Curvature only | +0.044 | 0.044 | 13 of 54 |
| Boundary layer only, as the authors used it | −0.004 | 0.009 | 45 of 54 |
| Both, Eq. (1) | −0.016 | 0.016 | 33 of 54 |

On 54 points of [@tang1978discharge] the boundary layer alone does better than the sum. Adding the two parts is therefore wrong where the boundary layer is thick. In a large nozzle the boundary layer is worth only 0.001 to 0.002, so the error made there is small.

## What is missing

- A turbulent boundary layer from a primary source
- Gas whose heat capacity changes through the throat

## References

<!-- references -->
