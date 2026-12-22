---
stage: cooling
facts:
  Predicts: Thickness of the gas boundary layer along the wall, and where the flow accelerates enough to move it towards laminar
  features: [H06]
  Known error: Not known for combustion gas. The heat flux of the same layer model was compared with heated air
  Not covered: UNVALIDATED. The model is turbulent all the way, so it draws the layer too thick where the acceleration is high
  Used in: "`bsep layer`, the card Boundary layer on the wall on the Cooling stage"
  Code: "`bsep_sim/heat/layer.py`, tests in `tests/test_heat_layer.py`"
---
# Boundary layer on the wall

The gas next to the wall is slowed and cooled in a thin layer. It grows along the barrel, is squeezed to less than a millimetre at the throat and grows again behind it. This page draws it on the wall to scale and marks where the flow accelerates so strongly that the heat flux can fall below a turbulent prediction.

## Method

The thickness \(\delta\) comes from the [integral boundary-layer model](heat-gas-integral.md) on the wall temperatures of the cooling march, whatever gas side the march itself uses. Its profiles follow the 1/7 power of the distance from the wall.

The acceleration of the flow outside the layer is

\[
K = \frac{\mu}{\rho u^2} \frac{du}{dx} \tag{1}
\]

with the viscosity \(\mu\), density \(\rho\) and speed \(u\) at the edge. A layer keeps its history, so each place takes the largest \(K\) at or upstream of it. The colours follow the [comparison with measured heat flux](heat-laminarisation.md) on heated air:

| Largest K upstream | Colour | What was measured |
|---|---|---|
| below 3.3 × 10⁻⁶ | blue | the heat flux of a turbulent layer |
| up to 10⁻⁵ | orange | slightly less |
| above 10⁻⁵ | red | about midway between turbulent and laminar |
| behind the throat | grey | not compared |

Nothing switches at one of these values. The drawing therefore never calls a wall laminar.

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
| Largest K, 29 mm before the throat | 7.8 × 10⁻⁶ |
| Orange part | from 32 mm before the throat |

The barrel of this engine is 31 mm in radius, so the layer fills an eighth of it.

## Verification

| Check | Result |
|---|---|
| Growth along the barrel by hand: turbulent layer on a flat plate, \(\delta = 0.37 \, x \, Re_x^{-1/5}\) from the same start | within 20 % |
| K at the steepest place against Eq. (1) from the area and gas properties alone | within 3 % |
| K of the demo engine against the value on the [laminarisation page](heat-laminarisation.md), worked out by another script | 7.8 and 7.9 × 10⁻⁶ |

## Validation

None for the thickness. No measured layer in a rocket chamber is held.

## References

The model is described in [@bartz1965turbulent].

<!-- references -->
