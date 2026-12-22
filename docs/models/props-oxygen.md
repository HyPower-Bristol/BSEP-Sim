---
stage: injector
facts:
  Predicts: Density, enthalpy, heat capacity, viscosity and conductivity of oxygen
  features: [H02]
  Known error: Stated by the sources as 0.1 % in density, 2 % in heat capacity and 5 % in viscosity and conductivity
  Not covered: UNVALIDATED above 300 K, where a LOx coolant would end up
  Used in: "[Injector stage](../guide/injector.md), [oxygen as a coolant](heat-coolant-oxygen.md)"
  Code: "`bsep_sim/props/oxygen.py`, tests in `tests/test_props_oxygen.py`"
---
# Oxygen properties

Oxygen is well measured, so this page uses the reference equations as they are in the CoolProp library. The software adds a check that they are not used outside their range.

## Sources

| Property | Equation | Range |
|---|---|---|
| Density, enthalpy, entropy, heat capacity, speed of sound | [@schmidt1985oxygen], assessed in [@stewart1991oxygen] | from freezing to 300 K, up to 80 MPa |
| Viscosity, thermal conductivity | [@lemmon2004viscosity] | all liquid and gas states |

| Property | Error stated by the authors |
|---|---|
| Density | 0.1 % |
| Heat capacity | 2 % |
| Speed of sound | 1 % |
| Viscosity of the liquid and dense gas | 5 %, and more in the liquid near freezing |
| Viscosity of thin gas | 1 % above 200 K, 5 % below |
| Thermal conductivity | 5 %, or 3 % between 270 and 300 K |
| Either, near the critical point | larger |

<a id="guard"></a>
## Assumptions and valid range

CoolProp gives values up to 2,000 K without a warning. Here a request above 300 K or 80 MPa stops with an error, unless `allow_extrapolation=True` is set. The result is then marked as extrapolated.

A LOx cooling jacket would pass 300 K. The few measurements of dense oxygen there differ from the viscosity equation by 4 to 13 % on average.

## Use in the software

```python
from bsep_sim.props import oxygen
s = oxygen.state_Tp(95.0, 60e5)
```

The [Injector stage](../guide/injector.md) takes the density and viscosity of the LOx from here. Without a LOx temperature in the design, it uses 90.17 K.

## Verification

| Check | Result |
|---|---|
| 3,027 rows of Table 11 in [@stewart1991oxygen] | at least 99 % of values equal the printed ones to the last digit, for every property |
| Boiling at 90 K | pressure and density equal the printed ones |
| Six check values in [@lemmon2004viscosity] | equal, with one near the critical point within 1.2 × 10⁻⁵ |

The table was read by machine from a scan. The remaining differences are misread digits and rows on the boiling line.

## Validation

The authors compared their equations with the measurements that they were fitted to, and that work is not repeated here. No newer measurement of LOx at 90 to 130 K up to 10 MPa, or of dense oxygen from 155 to 600 K, has been compared.

## References

<!-- references -->
