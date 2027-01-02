---
stage: injector
facts:
  Predicts: Mixture ratio and temperature of the gas beside the wall, and how much the wall temperature changes
  features: [I14]
  Known error: Against 12 published points, the heat flux ratio was between 0.16 too low and 0.40 too high
  Not covered: UNVALIDATED for LOx and IPA. The cooling result does not change
  Used in: "Gas at the wall on the [Injector stage](../guide/injector.md), `bsep injector`"
  Code: "`bsep_sim/injector/wall_mixture.py`, tests in `tests/test_injector_wall_mixture.py`"
moved:
  assumptions-and-valid-range: [limits]
  validation: [held-test]
  verification: [hand-check]
---
# Gas at the wall

The [cooling march](regen-cooling.md) assumes that all the gas is mixed. In a real chamber the gas beside the wall comes from the outer elements. If those get more fuel, that gas is colder and the wall is cooler. This model estimates by how much.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="the-model"></a>
## Equations

Each ring of elements makes its own gas, and only the outer ring reaches the wall. With more or less flow in that ring its mixture ratio is

\[
(O/F)_{ring} = (O/F)_{engine} \, \frac{x_{ox}}{x_{fuel}} \tag{1}
\]

The heat flux over that of mixed gas is the ratio of the [Bartz equation](heat-gas-side.md) for the two gases at the same place.

\[
\frac{q}{q_{mixed}} = \frac{ \left[ \mu^{0.2} c_p Pr^{-0.6} (p_c / c^*)^{0.8} \sigma \, (T_0 - T_w) \right]_{ring} }{ \left[ \mu^{0.2} c_p Pr^{-0.6} (p_c / c^*)^{0.8} \sigma \, (T_0 - T_w) \right]_{mixed} } \tag{2}
\]

The new wall temperature uses the coolant and the wall resistance of the cooling march.

| Symbol | Meaning | Unit |
|---|---|---|
| \(x_{ox}, x_{fuel}\) | share of the oxidiser and of the fuel in the ring, over its share of the elements | none |
| \(T_0, T_w\) | gas temperature from CEA times the square of the c\* efficiency, and wall temperature | K |
| \(\mu, c_p, Pr\) | viscosity, heat capacity and Prandtl number of the gas | SI |
| \(p_c, c^*\) | chamber pressure, characteristic velocity | Pa, m/s |
| \(\sigma\) | correction for the boundary layer | none |

If you give the mixing efficiency \(E_m\) of one element, the outer ring splits into a stream with less and one with more oxidiser. For coaxial elements the fuel-rich one faces the wall. For other types take the hotter one.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| The rings do not mix | the effect on the wall may be too large |
| No recirculation at the face and no unburnt spray on the wall | the first few centimetres are not described |
| No soot | soot protects a wall behind fuel-rich gas |
| With a fuel film | the gas under the film is given, and no wall temperature |

## Use in the software

```yaml
injector:
  n_elements: 6
  t_post: 0.5e-3
  layout:
    rings:
    - {n: 1, radius: 0.0}
    - {n: 5, radius: 20.0e-3, fuel_scale: 1.2}
```

`ox_scale` and `fuel_scale` set the flow of an element in this ring over that in the others. The flows of the engine stay as they are. On the demo engine this layout gives

| | All elements equal | Outer five with 1.2 times the fuel |
|---|---:|---:|
| O/F at the wall | 1.200 | 1.167 |
| Gas temperature at the wall | 2,206 K | 2,135 K |
| Peak hot wall | 1,163 K | 1,133 K |

The sizes in the element table are those of the mean element. Size the outer ones for their own flow.

## Verification

**By hand.** The outer five get 6/7 of the fuel and 5/6 of the oxidiser. Their O/F is \(1.2 \times (5/6) / (6/7) = 1.167\), and that of the centre element is \(1.2 \times (1/6) / (1/7) = 1.400\).

## Validation

[@masters1988high] measured the heat flux at the throat with 61 LOx and RP-1 triplets, of which the outer 24 were fuel-rich. The settings of the model were fixed before the first run. The table gives the ratio to the flux with even mixing.

| Chamber pressure | Measured | Predicted | Mean difference | Range |
|---|---:|---:|---:|---:|
| 41 bar | 0.23 to 0.28 | 0.40 to 0.67 | +0.23 | +0.15 to +0.40 |
| 83 bar | 0.37 to 0.65 | 0.41 to 0.65 | −0.02 | −0.09 to +0.05 |
| 138 bar | 0.59 to 0.64 | 0.44 to 0.74 | −0.06 | −0.16 to +0.10 |

The direction is right every time, and the size can be far off. The prediction can also be too low, so it is no safe limit for the wall. The report does not give the wall temperature, and 556 K was assumed.

## References

<!-- references -->
