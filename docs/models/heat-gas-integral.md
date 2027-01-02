---
stage: cooling
facts:
  Predicts: Convective heat flux to the wall from a boundary layer that grows along the chamber
  features: [H06]
  Known error: Mean absolute error 21 % on heated-air nozzle data, against 74 % for Bartz on the same points
  Not covered: UNVALIDATED for combustion gas, where it may read low at the throat. No laminar flow and no injector effect
  Used in: "[Cooling stage](../guide/cooling.md), heat-load basis Integral boundary layer. Config `gas_side.model: integral`"
  Code: "`bsep_sim/heat/gas_integral.py`, tests in `tests/test_heat_gas_integral.py`"
moved:
  validation: [does-it-reproduce-the-lower-flux-in-the-convergent]
  verification: [hand-checks]
  assumptions-and-valid-range: [limits]
---
# Integral boundary layer

[Bartz](heat-gas-side.md) gives the heat flux at a station from the area there and nothing else. A real boundary layer remembers what happened upstream. This model follows the layer from the injector to the exit, so it responds to the acceleration of the gas, the length of the chamber and the wall temperature further up. It is an alternative heat-load basis, and Bartz stays the default.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="what-it-does"></a>
<a id="model"></a>
## Equations

Two thicknesses are followed along the wall, \(\theta\) for the missing momentum and \(\varphi\) for the missing energy. With \(\sec = \sqrt{1 + r'^2}\) and \(H = \delta^*/\theta\),

\[
\frac{d\theta}{dx} = \sec \, \frac{C_f}{2} - \theta \left[ -\frac{r'}{r} + (1 + H) \frac{U'}{U} \right] \tag{1}
\]

\[
\frac{d\varphi}{dx} = \sec \, St + \varphi \left[ \frac{r'}{r} - \frac{1}{\Delta T} \frac{d \Delta T}{dx} \right], \qquad \Delta T = T_{aw} - T_w(x) \tag{2}
\]

\[
q = St \, \rho_e U_e c_p (T_{aw} - T_w) \tag{3}
\]

Friction and heat transfer follow from the thicknesses [@bartz1965turbulent].

\[
C_f = 0.0256 \, Re_\theta^{-1/4} \left( \frac{T^*}{T} \right)^{-0.6} \tag{4}
\]

\[
St = \frac{(\varphi/\theta)^n \, C_f(Re_\varphi)/2}{1 + 5 \sqrt{C_f(Re_\varphi)/2} \left[ Pr - 1 + \ln \frac{5 Pr + 1}{6} \right]}, \qquad n = 0.1 \tag{5}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(q\) | heat flux into the wall | W/m² | result |
| \(\theta, \varphi, \delta^*\) | momentum, energy and displacement thickness | m | Eqs. (1) and (2) |
| \(r\), \(r'\) | wall radius and its slope | m, none | contour |
| \(U, \rho_e, T\) | speed, density and temperature of the gas outside the layer | m/s, kg/m³, K | 1-D flow |
| \(T_{aw}\) | adiabatic wall temperature, with recovery factor \(Pr^{1/3}\) | K | 1-D flow |
| \(T_w\) | wall temperature | K | [cooling march](regen-cooling.md) |
| \(T^*\) | temperature at which the properties are taken, \(T_{aw}\) by default | K | |
| \(C_f\), \(St\) | friction coefficient, Stanton number | none | Eqs. (4) and (5) |
| \(Re_\theta\), \(Re_\varphi\) | Reynolds numbers on the two thicknesses | none | |

The velocity and temperature in the layer follow a 1/7-power curve, from which \(H\) is worked out. In a cold, strongly accelerating layer \(H\) becomes negative. The source finds the same, and the value is kept.

The wall temperature and the layer depend on each other. The cooling march is repeated with the new wall until it changes by less than 1 K, which takes about four passes.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| The layer is turbulent everywhere | at low pressure the gas can become laminar as it speeds up, and the model then reads too high. The [laminar flow page](heat-laminarisation.md) compares the measured points with a laminar prediction |
| The layer starts at the injector face with \(Re_\theta = 425\) | no source gives the start of a layer at an injector. It sets the heat flux over the first few centimetres |
| \(Re_\theta\) of 400 to 15,000 | the source states 10 % for Eq. (4) in this range. The run warns below 600, where measured layers stopped being fully turbulent |
| 1-D gas outside the layer | [the Euler version](fast-gas-wall.md) replaces it with 2-D flow |
| Even gas at the wall | nothing here knows about the injector, a film or fuel at the wall |
| The original report could not be read | the method follows Bartz's own later description of it and that of [@back1965convective] |

## Use in the software

<a id="inputs"></a>

| Config field | Default | Meaning |
|---|---|---|
| `gas_side.model` | `bartz` | `integral` selects this model |
| `gas_side.integral_re_theta0` | 425 | \(Re_\theta\) at the injector face |
| `gas_side.integral_n` | 0.1 | exponent \(n\) in Eq. (5). The source gives 0 and 0.25 as its limits |
| `gas_side.integral_cf` | `adiabatic` | temperature for the properties, or `film` |

Radiation, a silica layer and hot-wall roughness are added on top as they are with Bartz. A measured heat-flux ratio table must not be used with this model, because it would correct the same error twice. The run warns if both are set.

The two models give different walls on the demo engine.

| Model and setting | Peak hot wall | Peak heat flux | Heat into the jacket |
|---|---:|---:|---:|
| Bartz | 1,163 K | 10.2 MW/m² | 216 kW |
| Integral, as set by default | 1,041 K | 8.0 MW/m² | 167 kW |
| \(Re_\theta\) of 100 at the face | 1,045 K | 8.1 MW/m² | 173 kW |
| \(Re_\theta\) of 1,500 | 1,026 K | 7.8 MW/m² | 154 kW |
| \(n\) of 0 | 1,005 K | 7.5 MW/m² | 163 kW |
| Properties at the film temperature | 1,067 K | 8.5 MW/m² | 189 kW |

The integral model gives the cooler wall here. Design with Bartz, which has over-predicted the heat on the engines compared so far, and use this one to see how much depends on the choice.

## Verification

| Check | Result |
|---|---|
| Shape of the layer at constant density | \(\theta/\delta = 7/72\), \(\delta^*/\delta = 1/8\), \(H = 9/7\), to 1 × 10⁻⁹ |
| Friction on a flat plate | within 1.5 % of \(0.0293 \, Re_x^{-0.2}\), which follows by hand from Eq. (4) |
| Heat transfer on a flat plate | equal to Eq. (5) worked out by hand, and 0.88 to 0.90 of the Colburn formula |
| Throat of the sample nozzle in the 1955 paper | 0.61 of the value printed there, or 0.75 with film temperature |

The last row matters. The model gives much less heat at the throat than Bartz's own earlier solution did for a combustion gas. He revised the method downwards by about 15 % in 1965, which explains part of it. Nothing held here shows which is right for combustion gas.

## Validation

The model was run blind on the JPL nozzle with heated air [@back1965convective], at 700 stations from 36 runs. Every setting came from the sources and was fixed before the comparison. The authors compared their own version of the method with these data, so the data are independent of this code and not of the method.

| Part of the nozzle | Stations | Error, integral | Error, Bartz | Median ratio, integral | Median ratio, Bartz |
|---|---:|---:|---:|---:|---:|
| Convergent | 282 | 21 % | 49 % | 1.02 | 1.33 |
| Throat | 107 | 32 % | 104 % | 1.19 | 1.87 |
| Divergent | 311 | 17 % | 86 % | 0.96 | 1.82 |
| **All** | **700** | **21 %** | **74 %** | **1.03** | **1.70** |

The error is the mean absolute one, and the ratio is predicted over measured. The authors state up to 21 % error in the measurement. 65 % of the integral predictions are inside that, against 13 % for Bartz.

In the convergent part the error falls with pressure, from 38 % below 75 psia to 13 % above 150 psia. At low pressure the gas partly loses its turbulence, which this model cannot show.

Other published settings were tried and are reported without being used. An exponent of 0 gave 21 %, 0.25 gave 33 %, and film temperature gave 37 %.

On air the integral model is clearly better than Bartz. For combustion gas there is no such test, and the comparison with the 1955 solution says that it may be low at the throat. Do not take its lower wall temperature as spare margin. Run both.

## References

<!-- references -->
