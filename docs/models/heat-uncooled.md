---
stage: cooling
facts:
  Predicts: Wall temperature or char depth of a chamber without a jacket, for a short fire
  features: [E24]
  Known error: Not known. No wall temperature or char depth of a chamber near this size and pressure is held
  Not covered: UNVALIDATED. Start-up, thermal stress, oxidation and throat erosion are left out
  Command line: "`bsep uncooled`"
  Code: "`bsep_sim/heat/uncooled.py`, tests in `tests/test_heat_uncooled.py`"
---
# Chambers without a jacket for short fires

Heat-sink, radiation-cooled, ablative and film-only chambers on the same engine and gas side as the cooled design.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

The gas side carries the known errors of [Bartz](heat-gas-side.md). The hand calculations are in `bsep handcalc CONFIG`, group "Chamber without a jacket".

## Use

```
bsep uncooled CONFIG --concept heat_sink --thickness 15 --burn 3 --material OFHC_wrought
bsep uncooled CONFIG --concept radiation --thickness 1.5 --emissivity 0.8
bsep uncooled CONFIG --concept ablative --thickness 12 --burn 5
```

The command leaves out the jacket of the config. A config can also carry the block, in place of `cooling`:

```yaml
uncooled:
  concept: heat_sink            # heat_sink, radiation or ablative
  thickness: {chamber: 15.0e-3, throat: 15.0e-3, exit: 8.0e-3}
  material: OFHC_wrought        # or conductivity, cp and density of another material
  burn: 3.0
  emissivity: null              # outer surface, needed for radiation
  T_limit: null                 # null = the limit of the material
```

The app task is `uncooled_chamber`. A film-only chamber is the heat sink with a `film` block. The film credit is not supported by the held data ([film page](heat-film.md)).

In the app: Cooling, the Chamber without a jacket branch. It runs the same engine with a plain wall and leaves the design as it is. The form starts from the design's `uncooled` block when there is one, so its first run gives the result of `bsep uncooled CONFIG`. An emptied emissivity or limit is run as empty. The line above the results says what the run used.

## Models

| Concept | Model |
|---|---|
| Heat sink | Radial transient conduction at each station: 24 cylindrical finite volumes, with conductivity and heat capacity at the local temperature, implicit in time. The full heat flux acts from the first moment. The outer surface is insulated, or radiates when an emissivity is given |
| Radiation-cooled | Steady balance of the heat flux on the bore with the radiation of the outer surface, Eq. (1), with the temperature drop through the wall |
| Ablative | Char depth of silica-phenolic, [@huzel1967design] equation 4-36, with the constants of its sample calculation 4-6 |

\[
q = \varepsilon \, \sigma \left( T_o^4 - T_{amb}^4 \right) \tag{1}
\]

\[
a = c \left[ \frac{2 k t}{R_r R_v C_p \rho} \ln \left( 1 + \frac{R_r R_v C_p (T_{aw} - T_d)}{L_p} \right) \right]^{1/2} \left( \frac{p_c}{100 \text{ psia}} \right)^{0.4} \tag{2}
\]

| Symbol | Meaning | Value for silica-phenolic |
|---|---|---|
| \(a\), \(t\) | char depth and time | result, input |
| \(c\) | correction from fired chambers | 1.05 |
| \(R_r\), \(R_v\) | share of resin in the wall, and of the resin that turns to gas | 0.3, 0.41 |
| \(C_p\) | heat capacity of the gas from the resin | 0.38 Btu/(lb °F) |
| \(\rho\), \(k\) | density of the wall and conductivity of the char | 0.061 lb/in³, 9.8 × 10⁻⁶ Btu/(in² s °F/in) |
| \(L_p\), \(T_d\) | heat and temperature of decomposition | 686 Btu/lb, 1460 °R |
| \(T_{aw}\), \(p_c\) | adiabatic wall temperature and chamber pressure | from the engine |
| \(\varepsilon\), \(\sigma\) | emissivity of the outer surface, Stefan-Boltzmann constant | input, constant |

SP-125 found it to agree closely with firings of such chambers. It holds for the chamber and throat. The code uses it at every station.

The gas side must be Bartz. The integral model needs the wall temperatures of a cooling march and is refused.

These are left out: conduction along the wall, start-up, thermal stress, oxidation, erosion of the throat (SP-125 gives 1.3 to 13 μm/s below 150 psia, listed as `unc_erosion_low` and `_high`), other ablative materials, throat inserts.

## Results on the demo engine

3 kN, 40 bar, made up, with its silica layer and gas radiation:

| Concept | Result |
|---|---|
| Copper heat sink, 15 mm, 3 s | Throat bore 952 K, and past the end of the conductivity data (775 K) after 1.6 s. 793 K after the heat has spread |
| IN718 heat sink, 15 mm, 3 s | Throat bore 1558 K, past the data (1273 K) after 0.7 s. The outer face is still cold |
| Radiation-cooled IN718, 1.5 mm, ε 0.8 | 2119 K near the throat, 1915 K at the exit |
| Silica-phenolic, 5 s | 4.0 mm of char. 40 bar is 580 psia, above the 300 psia of most ablative chambers |

At this pressure a copper heat sink carries a fire of one to two seconds, a radiation-cooled metal wall is out of reach, and an ablative wall needs a throat insert or film by SP-125's own account.

## Limit

The hottest wall temperature gets one of three verdicts, on the card and in the flags.

| Hottest wall | Verdict |
|---|---|
| above the start of melting of the material, or above your `T_limit` | fails |
| above the limit of the material | NOT CHECKED, whatever your limit is, because no data reach there |
| below both | passes, with the margin to the lower of the two |

The limit of the material is the lower of its hot-wall limit in the material library and the end of its conductivity data. For IN718 that is 1255 K, and it melts from 1533 K on. A limit of yours above it does not raise it, and the flag says so. A material without a limit and without yours reads NOT CHECKED.

## Summary keys

`unc_T_max`, `unc_x_T_max_mm`, `unc_T_outer_max`, `unc_time_to_limit` when the bore reaches the lower of the two limits, `unc_limit_margin` only when the wall passes, `unc_T_equalised_max` (after the heat has spread through the wall without loss), `unc_heat_absorbed`, `unc_T_exit`, `unc_char_depth`, `unc_wall_min`, `unc_char_margin`.

## Checks

| Check | Result |
|---|---|
| SP-125 sample calculation 4-6 | 0.826 in against the printed 0.828 in. The printed steps themselves give 0.825 in |
| Thick wall against the exact solution of Carslaw and Jaeger, 0.5 to 3 s | Within 0.4 % |
| Thin wall against the exponential of one lump | Within 0.5 % |
| Heat taken in against heat stored | Within 0.1 % |
| Finer grid and time step | Within 0.4 % |
| Radiation balance | 10⁻⁶ |
| Hand calculation of the heat sink: plane-wall series with one factor for the cylinder | Ratio 1.07 for copper and 1.03 for IN718, inside the 8 % band |
| Hand calculation of the radiation-cooled wall and of the char depth in SI units | Ratio 1.00 and 1.00 |

Equation 4-36 is on printed pages 118 to 120 and was read from the page image.

## References

<!-- references -->
