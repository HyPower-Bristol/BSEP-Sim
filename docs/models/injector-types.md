# Injector element types

**Code:** `bsep_sim/injector/types.py`, `bsep_sim/injector/elements.py`, `bsep_sim/injector/drawing.py`. **Tests:** `tests/test_injector_types.py`, `tests/test_injector_drawing.py`. **Hand calculation:** `tools/injector_types_handcalc.py`.

`injector.type` chooses the element. `coax_swirl`, the bi-swirl coaxial element, is the default and has [its own page](injector-swirl.md).

| Type | Oxidiser passage | Fuel passage |
|---|---|---|
| `like_doublet`, `like_triplet` | 2 or 3 round holes on one point | 2 or 3 round holes on a second point |
| `unlike_doublet` | 1 round hole | 1 round hole, both on one point |
| `unlike_triplet`, `unlike_pentad` | 2 or 4 outer holes round 1 centre hole. `outer` names the propellant outside | the other |
| `showerhead` | straight round holes | straight round holes |
| `shear_coax` | round bore, or the annulus with `center: fuel` | annulus, or the bore |
| `single_swirl` | swirl nozzle | plain annulus round the post |
| `simplex_swirl` | swirl nozzle | a second swirl nozzle beside it |
| `pintle` | radial slots, holes or one gap, or the annulus with `center: fuel` | annulus, or the ports |

```yaml
injector:
  type: unlike_triplet
  n_elements: 6
  element: {cd_ox: 0.75, cd_fuel: 0.75, outer: ox, included_angle_deg: 60, free_length_over_d: 6}
  layout: {min_web: 1.0e-3}
```

`bsep injector CONFIG --svg out.svg` prints the sizing and draws the element. The Injector page of the app has a type list. A type opens with start values, such as a Cd of 0.7 and a pintle diameter of a quarter of the chamber bore. The page names the ones still in use until they are changed.

## Sizing

Each circuit passes its design flow at the pressure drop of the feed block.

| Passage | Form | Source |
|---|---|---|
| Liquid through a hole, slot or annulus | mdot = Cd A sqrt(2 rho dP) | Huzel and Huang SP-125 (`huzel1971design`) Eqs 4-39, 4-40 |
| Gas | isentropic flow with real-gas properties, choked where it applies | [plain orifice](injector-orifice.md) |
| N2O | SPI, NHNE or HEM flux | [orifices and N2O](injector-n2o.md) |
| Swirl nozzle | friction model of the bi-swirl element | [swirl hydraulics](injector-swirl.md) |

Cd is an input. For round holes `l_over_d_ox` and `l_over_d_fuel` can replace it, with the square-edged [orifice correlation](injector-orifice.md). No Cd relation is held for slots and annuli, so theirs must be given.

Some states cannot be sized and stop with a message: a swirl nozzle fed with N2O or a gas, for which the swirl model does not hold, and an alcohol above its critical temperature, for which no gas model is held. The `example_1kN_50bar` config is in the second group, because its jacket heats the IPA to 512 K.

## Mixing

| Element | Relation | Best value | Source |
|---|---|---|---|
| Unlike doublet | (rho1 V1² / rho2 V2²) (A1/A2)^0.5 | 1 | Elverum and Morey 1959 (`elverum1959criteria`) Eq 4 |
| Unlike triplet | (rho1 V1² / rho2 V2²) (2 A1/A2)^0.25 | 0.66 at 60°, 0.42 at 90° | same, Eqs 6 and 7 |
| Unlike pentad | (rho1 V1² / rho2 V2²) (4 A1/A2)^0.75 | 2.90 at 60°, 2.75 at 90° | same, Eq 9 |
| All unlike, second opinion | (dc/do)² = M [rho_o/rho_c (w_c/w_o)²]^0.7, M = 1.0, 1.6, 9.4 | - | SP-8089 (`gill1976liquid`) Eq 1, 60° |
| Slotted pintle | rho_f V_f² (gap w + 2 h C) / (rho_o V_o² w h) = 1 | - | SP-8089 Eq 5 |
| Shear coaxial, gas annulus | (rho_g V_g)² / (MR V_l) | - | Burick 1972 (`burick1972space`) |

Stream 1 is the outer jets and stream 2 the centre jet. The result gives the criterion over its best value, the mixture ratio at which the sized holes mix best, and the fuel dP/Pc that meets the criterion at the design flow.

- **Like-impinging:** each propellant atomises itself. No relation for mixing between the two fans is used. SP-8089 found the best mixing at a 41° angle between them.
- **Showerhead:** SP-8089 holds no relation between hole layout and mixing.
- **Pintle:** the length C is the distance beside a slot over which the annulus still acts. SP-8089 takes it from a report that could not be read, so the code gives the C that would balance the sized element and sets no target for it.

## Spray

| Quantity | Relation | Source |
|---|---|---|
| Resultant angle of an unlike doublet | tan b = sum(mdot V sin a) / sum(mdot V cos a) | SP-125 Eq 4-41 |
| Jet angles of an unlike doublet | split so that the resultant is axial, unless `angle_ox_deg` is given | same |
| Drop size, like doublet | D = 1.6e5 d^0.57 / V × K × (1.44 - 0.00734 theta) | SP-8089 Eqs 4, 7 |
| Fuel drop size, unlike doublet, 60° | D = 2.9e4 V_f^-0.766 d_f^0.293 (rho_f V_f² / rho_o V_o²)^0.165 (d_o/d_f)^0.023 K | SP-8089 Eq 2 |
| Property factor | K = [(mu sigma / rho) / (mu sigma / rho)_wax]^0.25 | SP-8089 Eq 3 |
| Single swirl cone | swirl sheet and annulus combined by momentum | Strakey et al. 1999 (`strakey1999mixing`) Eqs 7, 8 |
| Pintle spray half-angle | tan a = M_ports sin(phi) / (M_annulus + M_ports cos(phi)) | momentum balance |

Drop sizes are mass medians in micrometres with V in ft/s and d in inches. They come from hot-wax tests with a flat jet profile, whose exponents were checked against the test report (`zajac1972correlation`). A positive resultant leans to the fuel side.

The drop sizes, the single swirl cone and the pintle angle have no held data to score them for these propellants. They are UNVALIDATED.

## Limits of validity

The result carries a flag when an element leaves the tested range.

| Quantity | Range | Source |
|---|---|---|
| Density ratio in the mixing tests | 0.54 to 1.85 | Elverum and Morey |
| Centre over total outer area | triplet 0.3 to 1.0, pentad 0.25 to 0.75 | Elverum and Morey |
| Doublet diameter ratio | up to 1.5, best at d_o/d_f 1.22 | SP-8089 |
| Included angle | 60° recommended. Above 90° the face heat flux was high | SP-8089 |
| Free jet length | no more than 5 to 7 diameters | SP-8089 |
| Post recess, coaxial | no more than one post bore | SP-8089 |
| Burick group | 50 to 20 000 lbm²/(ft⁵ s). Below about 6000 one bore of recess mixed better | Burick |
| dP/Pc against chugging | like 15 to 25 %, unlike 10 to 15 %, coaxial 5 % | SP-8089 |

The mixing tests used fully developed turbulent jets about 20 diameters long. Short drilled holes differ. The criteria hold for two liquids and are left out when one stream is a gas. The coaxial relations hold for a gas annulus and are left out for a liquid one.

## Orientation on the face

Each element has a local x axis that points radially outward. The oxidiser holes sit at negative x and the fuel holes at positive x, towards the wall. This fixes the drawing. It is not a heat-transfer recommendation: SP-8089 does not recommend unlike-impinging elements next to the wall at all.

The type's own checks are listed under [face layout](injector-layout.md#element-types).

## Hand calculation

`python tools/injector_types_handcalc.py` works every type by hand from the flows, densities and pressure drops, without using the injector code, and prints both columns. Demo engine, LOx 0.72188 kg/s at 1151.4 kg/m³, IPA 0.60157 kg/s at 672.56 kg/m³, 8 bar on both sides, Cd 0.75.

Unlike doublet, 4 elements:

- LOx hole: d = sqrt(4 × 0.18047 / (pi × 0.75 × sqrt(2 × 1151.4 × 8e5))) = 2.672 mm
- fuel hole: d = sqrt(4 × 0.15039 / (pi × 0.75 × sqrt(2 × 672.56 × 8e5))) = 2.790 mm
- rho V² is the same on both sides, so the criterion is d_o/d_f = 0.958
- LOx jet angle: tan a = M_f sin 60 / (M_o + M_f cos 60), M_o/M_f = 0.917, a = 31.4°

| Type | Quantity | By hand | BSEP-Sim |
|---|---|---|---|
| `like_doublet`, 4 | holes, mm | 1.889, 1.973 | 1.889, 1.973 |
| `like_triplet`, 6 | holes, mm | 1.259, 1.315 | 1.259, 1.315 |
| `unlike_doublet`, 4 | criterion over best | 0.958 | 0.958 |
| `unlike_triplet`, 6 | holes, mm | 1.543, 2.278 | 1.543, 2.278 |
| | criterion over best | 1.483 | 1.483 |
| `unlike_pentad`, 4 | holes, mm | 1.336, 2.790 | 1.336, 2.790 |
| | criterion over best | 0.323 | 0.323 |
| `showerhead`, 6 | momentum ratio | 0.917 | 0.917 |
| `shear_coax`, 6 | bore and annulus outer diameter, mm | 2.181, 3.913 | 2.181, 3.913 |
| `single_swirl`, 6 | annulus outer diameter, mm | 6.094 | 6.094 |
| | combined half-angle | 23.1° | 23.1° |
| `simplex_swirl`, 6 | LOx bore, mm | 4.652 | 4.652 |
| `pintle`, 16 mm, 12 slots | slot width and height, mm | 1.676, 1.115 | 1.676, 1.115 |
| | annulus outer diameter, mm | 16.94 | 16.94 |
| | spray half-angle | 42.5° | 42.5° |

The swirl rows take the nozzle bore and sheet velocities from the swirl model, whose own checks are on [its page](injector-swirl.md).

SP-125 Sample Calculation 4-8 prints an impinging injector (1941 lb/s LOx, 827 lb/s fuel, 200 psi, Cd 0.75, 1400 holes each): holes of 0.172 and 0.122 in, 121 and 144 ft/s, momentum ratio 1.97. The same relations give those values within 1 %. The two forms of the triplet criterion in Elverum and Morey, and their doublet against SP-8089 Eq 1 (within 5 %), are also held by tests.

These checks show the relations are applied as published. They do not show how well a real element mixes. Cold-flow it before use.

## Two checks to know

- With `resize_to_friction: false` a swirl nozzle keeps the size of the inviscid model. It then needs more pressure drop than the design value, and a flag gives the amount and the feed value to enter.
- The post of `single_swirl` is as long as its oxidiser nozzle. An `annulus_length` that reaches back over the swirl chamber fails the build check, unless the chamber and its inlets fit inside the annulus.

## Not covered

- mixing efficiency, vaporisation and c* of these types. The [c* model](injector-cstar-model.md) is for `coax_swirl` only and refuses the others
- a published pintle spray-angle correlation, and jet spread before impingement
- heat flux to the face
- water blends, for which no density is held
- the CAD export, which still draws the bi-swirl element only
