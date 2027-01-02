---
stage: injector
facts:
  Predicts: Heat flux on the injector face, the steady temperature of the plate behind it and the heat flux on the wall near the injector
  features: [H20]
  Known error: Not known. The flux is a range of 0.30 to 0.78 of the barrel flux, from one engine
  Not covered: UNVALIDATED. The range comes from another propellant, element type and pressure (7 to 8 bar)
  Used in: "Off by default. Config `injector_face` and `screens.head_end`, `bsep run`, the card Wall near the injector"
  Code: "`bsep_sim/heat/injector_face.py` and `bsep_sim/heat/head_end.py`, tests in `tests/test_heat_injector_face.py` and `tests/test_heat_head_end.py`"
---
# Injector face heat flux and face-plate temperature

The injector face sees hot gas on one side and fuel on the other. This model gives a range for the heat flux on it and the steady temperature of the plate between the fuel gallery and the chamber.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

An engine outside the pressure range of the data gets a flag that says so. No face temperature of a LOx and alcohol engine is held. The hand calculations are in `bsep handcalc CONFIG`, group "Injector face".

## Use

```yaml
injector_face:
  thickness: 3.0e-3         # plate between the fuel gallery and the chamber, m
  gallery_height: 3.0e-3    # or h_back, W/(m2 K)
  material: null            # null = the liner material
  heat_flux: null           # W/m2, null = range from the measured data below
  T_limit: null             # K, the user's limit
```

`bsep run CONFIG` prints the keys below. The app takes the block through the config form and returns the same keys with the cooling results. The block needs an `injector` or `orifice_injector` block and a `feed` block. Without the block nothing changes.

In the app: Injector, Inputs, Face plate check. Results are on the Face plate card of the Face plate branch.

**Limit.** Each case is set against `T_limit`: fail above it or above the start of melting, and pass below it only when the case is inside the data. Outside the data means another propellant than N₂O₄/MMH, an O/F outside 1.65 to 2.23 or a chamber pressure outside the 7.2 to 8.3 bar of the face-flux data. It also means a plate above the end of its conductivity data or above the hot-wall limit of its material in the library, which is 973 K for GRCop-84 and 1255 K for IN718. The same holds for a Reynolds number below 10⁴ or a wetted side above the saturation temperature of a liquid fuel. A `T_limit` above the limit of the material does not raise it, and the result says so. Such a case reads "Outside the data" on the card, and the flag says NOT CHECKED with the reasons. No design here burns N₂O₄/MMH, so a plate can pass only with a flux given by the user (`heat_flux`), which does not need the face-flux data.

## Gas side

The face sees recirculating gas and spray, so the chamber-wall correlation does not apply to it. One measured law is held: the Aerojet platelet injector of the Space Shuttle orbital manoeuvring engine programme ([@aerojet_ome_platelet], Figure 106). Face temperatures were turned into fluxes with a 3-D conduction model there:

\[
\frac{q_{max}}{p_c} = 0.0263 - 0.0075 \, (O/F) \tag{1}
\]

in Btu/(in² s) per psia, within ±30 % (the dashed lines of the figure). It holds for N₂O₄ and MMH at 105 to 121 psia and a core O/F of 1.65 to 2.23.

It is carried to another engine as a fraction of the Bartz flux on the barrel at the same wall temperature. For the 6000 lbf thruster (contraction ratio 2.05, wall 616 K) [@bartz1957simple] gives 4.4 MW/m² against 1.8 to 2.7 MW/m² on the face:

| | Fraction of the Bartz barrel flux |
|---|---|
| O/F 1.65 | 0.60 |
| O/F 2.23 | 0.42 |
| Middle | 0.51 |
| Range with the ±30 % | 0.30 to 0.78 |

A test derives these numbers from the figure's equation and CEA. The engine is run at 0.30, 0.51 and 0.78. O/F is not carried over, because the two propellants have different stoichiometry, and its effect is inside the range.

The contraction ratio of 2.05 is that of the subscale thruster in Table IV of the report. The full-scale value could not be read from the scan, and the throat area is taken as ten times the subscale one.

## Plate

One fuel passage and its share of the face form a round cell: an annulus from the passage radius to \(R_c = \sqrt{A_{face} / (\pi n)}\), with \(n\) passages on the face area \(A_{face}\). It is solved as steady 2-D conduction (28 by 16 finite volumes) with the conductivity at the local temperature.

| Surface | Condition |
|---|---|
| Gas face | Fraction of Bartz at the local surface temperature, or the given flux |
| Back | Dittus-Boelter in the fuel gallery, with half of the fuel crossing the radius \(R/\sqrt 2\), or `h_back` |
| Passage | Dittus-Boelter for the fuel in the passage. A swirl element is taken as a film on the bore wall |
| Cell edge | Insulated |

The fuel is at the jacket outlet temperature when it cools the chamber. Number and size of the passages come from the injector sizing.

The model leaves out cooling by the oxidiser posts and by spray on the face, which would lower the temperature. It also leaves out uneven element spacing and the rim beyond the outer row, which would raise it. Boiling behind the plate is flagged when the wetted side is above saturation. Entry effects in short passages and time are not modelled. `face_time_constant` is the heat stored in the plate over the heat flow. A fire shorter than about three time constants does not reach the steady temperature.

## Results on the demo engine

3 kN, 40 bar, made up, 6 swirl elements, fuel at 404 K. Hottest point for the three fractions:

| Plate | 0.30 | 0.51 | 0.78 | Time constant |
|---|---|---|---|---|
| IN718, 3 mm, gallery 3 mm | 984 K | 1174 K | 1338 K | 3.4 s |
| IN718, 1.5 mm, gallery 3 mm | 959 K | 1153 K | 1321 K | 1.9 s |
| IN718, 3 mm, gallery 1 mm | 833 K | 992 K | 1138 K | 1.8 s |
| CuCrZr, 3 mm, gallery 3 mm | 705 K | 852 K | 999 K | 1.8 s |

Six elements leave 9 mm of plate between passage and cell edge, so an IN718 plate depends on the flow behind it. A lower gallery cools it more than a thinner plate does. The CuCrZr rows above 623 K are outside its conductivity data.

## Summary keys

`face_low_T_max`, `face_mid_T_max`, `face_high_T_max` (or `face_given_T_max`), the same with `T_back_max`, `q_mean` and `Q`, and for the highest case `face_T_max`, `face_fuel_rise`, `face_bore_share`, `face_barrel_q`, `face_time_constant`. Coolant side: `face_T_coolant`, `face_h_back`, `face_h_bore`.

## Checks

| Check | Result |
|---|---|
| Plate without a passage against \(q \, (1/h + t/k)\) | 0.01 % |
| Very conductive plate against one lump | 0.1 K |
| Heat in against heat out with a flux that depends on the wall | 0.01 % |
| Grid doubled | Under 0.5 % |
| Hand calculation of the hottest point: thin annular fin in Bessel functions | Ratio 1.00 to 1.03, lines up |
| Hand calculation of the mean flux: Bartz at one mean temperature | Ratio 1.00, lines up |

The report was read at Table IV (page 77), section XI.F and Figures 105 and 106 (pages 267 to 269).

## Head-end wall

Set `screens: {head_end: true}`. It is off by default and changes no other result. `bsep run` prints the flag. In the app it is the card "Wall near the injector" on the Cooling stage, on the branch of the same name, switched on in the inputs of that branch.

The chamber wall near the injector sees what the injector does, and Bartz knows nothing about that. [@schoenman1983combustion] measured one water-cooled chamber with LOx/ethanol and two injectors at 13 to 26 bar, and with gaseous oxygen and ethanol at 10 to 21 bar ([gas-side page](heat-gas-side.md)). Measured flux over Bartz 1957, lowest / middle / highest run:

| Distance from the face, chamber diameters | Triplet injector, LOx (4 runs) | Platelet injector, LOx (6 runs) | Gaseous oxygen (6 runs) |
|---|---|---|---|
| 0.15 | 0.68 / 0.93 / 1.06 | 0 / 0 / 0.06 | 1.06 / 1.09 / 1.32 |
| 0.59 | 1.03 / 1.06 / 1.12 | 0 / 0.10 / 0.36 | 0.59 / 0.72 / 0.91 |
| 1.18 | 0.96 / 1.03 / 1.17 | 0.20 / 0.36 / 0.45 | 0.76 / 0.88 / 1.09 |
| 1.76 | 0.97 / 1.03 / 1.06 | 0.51 / 0.58 / 0.70 | 0.82 / 0.89 / 1.15 |

For the two LOx sets the chamber and the propellants were the same, so the injector alone moves the wall flux at half a diameter by a factor of ten. With gaseous oxygen every run was above Bartz at the first station and below it further on. This set stays in the range, because it is the highest next to the injector. The source puts the low platelet values down to an oxidiser-rich, cold layer at the wall. A measured flux below zero counts as zero.

The screen multiplies the convection of the march's own gas side by these ratios, over the first 1.76 diameters or to the end of the cylinder. For an imported contour the cylinder ends where the radius has changed by 1 %. The heat then passes the same silica, coating, film, roughness and gas radiation as in the march, at the metal temperature of the march. A ratio of 1 gives the flux of the march (tested for each layer). Demo engine (3 kN, 40 bar, made up, 25 μm silica, gas radiation, 120 stations):

| | Mean flux from 0 to 1.73 diameters, lowest / middle / highest | Change of the jacket heat, middle value |
|---|---|---|
| March | 4.38 MW/m² | 42 % of the jacket heat is taken here |
| Triplet data | 4.10 / 4.44 / 4.77 MW/m² | +0.6 % |
| Platelet data | 0.97 / 1.38 / 1.98 MW/m² | −29 % |
| Gaseous-oxygen data | 3.61 / 3.96 / 4.71 MW/m² | −4 % |

The mean hides the hottest place. The highest value anywhere is 5.48 MW/m² at the first measured station, 1.24 times the march there. Without silica and gas radiation it is 1.32 times.

The change depends little on the layers of the design:

| Demo engine with | March | Triplet data | Platelet data |
|---|---|---|---|
| no silica and no gas radiation | 4.71 MW/m² | +0.7 % | −31 % |
| 100 μm silica | 3.37 MW/m² | +0.4 % | −27 % |
| a 100 μm coating at 0.9 W/(m K) under the silica | 3.36 MW/m² | +0.4 % | −27 % |
| `gas_side.scale` 0.5 | 2.84 MW/m² | +0.6 % | −27 % |

The march is close to the triplet case. The coolant temperature rise and the wall temperature near the injector depend on the injector to this extent, and only a test of that injector settles it.

### A jacket that starts later

The flag gives the stretch that was compared, in chamber diameters from the injector, and says when the wall upstream of the jacket is not covered. With fewer than two stations on that stretch, or without a cooling block, the flag says NOT CHECKED, there are no numbers, and the rest of the analysis goes on.

### Limits of the comparison

The data come from one chamber, with no swirl element among its injectors and with ethanol at up to 26 bar. The ratios carry the regime of those runs, which laminarise at the throat by the SP-8124 criterion. The wall temperature stays that of the march, so a higher flux is slightly too high and a lower one slightly too low. The ratios were measured against Bartz 1957 with its own constant. With another constant, a scale, a ratio table or the integral model they multiply that gas side, which nothing has compared with these data, and the flag says so. The measured flux includes the gas radiation of the test chamber, so with `gas_side.radiation` on that part counts twice. Hand calculation: Bartz at three stations times the printed ratios, through the silica layer by bisection and with the radiation added, ratio 1.005 on the demo engine, 4 % band. It does not cover a film, a coating or the integral model.

Summary keys: `head_x_end_mm`, `head_x_over_d_start`, `head_x_over_d_end`, `head_q_march`, `head_heat_share`, `head_worst_q`, `head_worst_over_march`, `head_worst_x_mm` for the highest value at one place, and for `triplet`, `platelet` and `gox` `head_…_q_low`, `_q_mid`, `_q_high`, `_Q_change_mid`.

## References

<!-- references -->
