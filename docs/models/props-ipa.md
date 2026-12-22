---
stage: cooling
facts:
  Predicts: Density, enthalpy, heat capacity and boiling point of isopropanol
  features: [H02]
  Known error: Density within 0.43 % and liquid heat capacity within 2.8 % of independent measurements
  Not covered: UNVALIDATED for heat capacity above 403 K. Unreliable within about 10 K of the critical point
  Used in: "[Cooling march](regen-cooling.md), [boiling check](heat-boiling.md), [trapped fuel](structures-survival.md#trapped-fuel)"
  Code: "`bsep_sim/props/ipa.py`, tests in `tests/test_props_ipa.py`"
moved:
  equations: [model]
  assumptions-and-valid-range: [what-this-means-for-the-cooling-model]
  use-in-the-software: [performance]
---
# IPA thermodynamic properties

The jacket heats liquid isopropanol from room temperature to beyond 400 K, at pressures around its critical one. Its density falls and its heat capacity rises on the way. The common property libraries do not contain IPA, so the software has its own version of the one published equation of state.

<a id="source"></a>
## Equations

The equation of [@scalabrin2009fundamental] gives the Helmholtz energy per mole, from which every other property follows by differentiation.

\[
a(T, \rho) = a^{ig}(T, \rho) + a^{R}_{PR} \left( \frac{T}{\theta(T, \rho)}, \; \rho \, \phi(T, \rho) \right) \tag{1}
\]

\(a^{ig}\) is the ideal gas. \(a^R_{PR}\) is the non-ideal part of the simple Peng-Robinson equation, evaluated at a shifted temperature and density. The shifts \(\theta\) and \(\phi\) come from a small neural network with 37 published weights.

| Quantity | Value |
|---|---|
| Critical temperature, pressure and density of this equation | 508.52 K, 4.746 MPa, 230.7 kg/m³ |
| Molar mass | 60.096 g/mol |
| Zero of enthalpy | 200 kJ/kg for the boiling liquid at 273.15 K |

From temperature and pressure the density is found by searching all roots of the equation and keeping the stable one. The boiling point is where liquid and vapour have equal pressure and Gibbs energy.

## Assumptions and valid range

| Limit | Value |
|---|---|
| Temperature | 280 to 600 K. The software also runs from 278.15 K, [with a flag](#cold-ipa) |
| Pressure | up to 50 MPa |
| Boiling point | up to 506.9 K |
| Near the critical point | the authors advise against it. Heat capacity errors reach 32 % there |

Outside these limits a request stops with an error unless `allow_extrapolation=True`.

For cooling this means that density can be trusted, and heat capacity can be trusted up to 403 K. Above that no independent data exist. A jacket whose fuel comes within 10 K of 508 K at close to 47 bar needs care.

## Use in the software

```python
from bsep_sim.props import ipa
s = ipa.state_Tp(350.0, 60e5)     # K, Pa. Gives rho, cp, h, w and more, per kg
Ts = ipa.t_sat(20e5)              # K
```

One full state takes about 13 ms. The cooling march can read from a table instead, which changes the wall temperature by about 0.1 K. `t_sat` is a fitted curve within 1 mK of the exact solution.

<a id="verification-implementation-against-the-papers-own-computed-tables"></a>
## Verification

| Check | Result |
|---|---|
| 2,058 values of the authors' table at 280 to 600 K and 0.1 to 50 MPa | 2,032 agree to the printed digit. The other 26 are thin vapour, where the printed values themselves scatter by 0.02 % |
| 114 boiling temperatures | pressure and all liquid properties agree to the printed digit |
| Relations between enthalpy, entropy and density | hold within 1 × 10⁻⁴ |

The equation has a small dip in the heat capacity of thin vapour near 326 K. It is in the published equation and does not touch the liquid.

<a id="cold-ipa"></a>
### Below 280 K

The software runs down to 278.15 K (5 °C), the lowest temperature with a measured liquid density held here, and refuses anything colder with a message. It uses the same equation, so there is no step at 280 K.

| Property | Lowest measurement held | Software against it |
|---|---|---|
| Density | 278.15 K, 797.37 kg/m³ at 0.1 MPa ([@kerscher2024viscosity]) | 798.37 kg/m³, +0.13 % |
| Viscosity | 273.15 K, 4.625 mPa s ([@kerscher2024viscosity]) | +7.9 % |
| Heat capacity | 313.15 K ([2013 set](https://doi.org/10.1016/j.fluid.2013.08.007)) | none held below, UNVALIDATED |
| Thermal conductivity | 293.18 K ([measured set](props-ipa-transport.md)) | none held below, UNVALIDATED |

- A result with IPA between 278.15 and 280 K carries the flag "IPA below 280 K" with these figures, in `bsep run`, fire, plan, envelope and the app.
- Colder fuel needs measured density, heat capacity, viscosity and conductivity from about 255 K. None is held here yet (#268).

<a id="validation-comparison-with-experimental-data"></a>
## Validation

These measurements were not used by the authors to make the equation.

| Data | Property | Points | Mean error | Largest |
|---|---|---:|---:|---:|
| [@moreau2021viscosities], 293 to 373 K, to 50 MPa | density | 48 | −0.02 % | 0.28 % |
| [@kerscher2024viscosity], 280 to 423 K, below 1 MPa | density | 23 | +0.01 % | 0.12 % |
| [2012 set](https://doi.org/10.1016/j.jct.2012.05.016) | density | 67 | +0.20 % | 0.43 % |
| [2013 set](https://doi.org/10.1016/j.fluid.2013.08.007) | density | 95 | +0.19 % | 0.42 % |
| The same | liquid heat capacity | 23 | −0.4 % | 2.8 % |
| [2019 set](https://doi.org/10.1016/j.jct.2019.03.023) | heat capacity at constant volume | 59 | +6.6 % | 17 % |
| The same, near the critical point | heat capacity at constant volume | 199 | −3.1 % | 32 % |

The density sets differ from each other by 0.2 %, so the small offset of two of them cannot be blamed on the equation. Above 50 MPa the error doubles to 0.4 %.

The last two rows disagree with older data that the authors did use, by more than either source allows for. The matter is open.

`tools/validate_ipa_eos.py` makes the comparison. [Viscosity and conductivity](props-ipa-transport.md) are on their own page.

## References

<!-- references -->
