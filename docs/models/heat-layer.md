---
stage: cooling
facts:
  Predicts: Thickness of the gas boundary layer along the wall, and where the flow accelerates enough to move it towards laminar
  features: [H06]
  Known error: Not known for combustion gas. The heat flux of the same layer model was compared with heated air
  Not covered: UNVALIDATED. The model is turbulent all the way, so it draws the layer too thick where the acceleration is high
  Used in: "`bsep layer`, the card Boundary layer on the wall, on the Boundary layer branch of the Cooling stage"
  Code: "`bsep_sim/heat/layer.py`, tests in `tests/test_heat_layer.py`"
---
# Boundary layer on the wall

The gas next to the wall is slowed and cooled in a thin layer. It grows along the barrel, is squeezed to less than a millimetre at the throat and grows again behind it. This page draws it on the wall to scale and marks how strongly the flow has accelerated, with the heat flux that was measured there over the prediction of the same model.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Method

The thickness \(\delta\) comes from the [integral boundary-layer model](heat-gas-integral.md) on the wall temperatures of the cooling march, whatever gas side the march itself uses. Its profiles follow the 1/7 power of the distance from the wall.

The acceleration of the flow outside the layer is that of [@ewen1977liquid], equation 4:

\[
K = \frac{\mu}{\rho u} \left[ \frac{1}{u} \frac{du}{ds} + 0.4 \, \frac{1}{r} \frac{dr}{ds} \right] \tag{1}
\]

with the viscosity \(\mu\), density \(\rho\) and speed \(u\) at the edge, the radius \(r\) and the distance \(s\) along the contour. A layer keeps its history, so each place takes the largest \(K\) at or upstream of it. The colours follow the [comparison with measured heat flux](heat-laminarisation.md) on heated air:

| Largest K upstream | Colour | Measured heat flux over this turbulent model, median | Middle half |
|---|---|---:|---|
| 1.1 to 3.3 × 10⁻⁶ | blue | 1.13 | 0.98 to 1.23 |
| 3.3 to 5 × 10⁻⁶ | orange | 0.96 | 0.88 to 1.13 |
| 5 to 21 × 10⁻⁶ | red | 0.79 | 0.69 to 0.97 |
| other values, and behind the throat | grey | not compared | |

In the blue part the model was 11 % low, which is the unsafe side. The step at 3.3 × 10⁻⁶ is published. The one at 5 × 10⁻⁶ was chosen after the comparison. Nothing switches at one of these values. The drawing therefore never calls a wall laminar.

| Symbol | Meaning | Unit |
|---|---|---|
| \(\delta\) | thickness of the layer | m |
| \(K\) | acceleration parameter | none |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Turbulent model everywhere | in the orange and red parts the real layer is thinner than drawn |
| The layer starts at the injector face with a set size | the first centimetres depend on it. A real injector stirs the gas there |
| Flow outside the layer from the area alone | no effect of the wall curvature at the throat |
| A jacket over part of the wall | the layer is not drawn where there is no jacket, because no wall temperature is known there. For the layer further downstream it is assumed: the temperature of the nearest cooled station, or a straight line across a gap between two jackets. The result says so |
| No film cooling | refused, because the film lies between the layer and the wall |

The displacement thickness is negative over a strongly cooled wall: the cold gas in the layer is dense and takes less room than the flow it replaces.

## Use in the software

```bash
bsep layer configs/demo_3kN_40bar.yaml --svg layer.svg --csv layer.csv
```

The demo engine:

| Quantity | Value |
|---|---:|
| Largest thickness, at the end of the barrel | 3.86 mm |
| Thickness at the throat | 0.71 mm of 12.6 mm radius |
| Thickness at the exit | 2.92 mm |
| Largest K, 29 mm before the throat | 5.2 × 10⁻⁶ |
| Above 3.3 × 10⁻⁶ | from 32 mm before the throat |
| Above 5 × 10⁻⁶ | from 29 mm before the throat |

The barrel of this engine is 31 mm in radius, so the layer fills an eighth of it.

## Verification

| Check | Result |
|---|---|
| Growth along the barrel by hand: turbulent layer on a flat plate, \(\delta = 0.37 \, x \, Re_x^{-1/5}\) from the same start | within 20 % |
| K at the steepest place against Eq. (1) from the area and gas properties alone | within 3 % |
| Eq. (1) for flow into the point of a cone, by hand | within 0.1 % |

## Validation

None for the thickness. No measured layer in a rocket chamber is held.

## References

The model is described in [@bartz1965turbulent].

<!-- references -->
