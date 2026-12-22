# Injector face heat flux and face-plate temperature

Heat flux on the injector face and the steady temperature of the plate between the fuel gallery and the chamber.

**Code:** `bsep_sim/heat/injector_face.py`, run by `analyze` when the config has an `injector_face` block. **Tests:** `tests/test_heat_injector_face.py`. **Hand calculations:** `bsep handcalc CONFIG`, group "Injector face".

**Status: UNVALIDATED.** The flux range comes from another propellant, element type and pressure (7 to 8 bar). An engine outside that pressure gets a flag that says so. No face temperature of a LOx/alcohol engine is held.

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

## Gas side

The face sees recirculating gas and spray, so the chamber-wall correlation does not apply to it. One measured law is held: the Aerojet platelet injector of the Space Shuttle orbital manoeuvring engine programme (NTRS 19770020235, Figure 106). Face temperatures were turned into fluxes with a 3-D conduction model there:

q_max / Pc = 0.0263 − 0.0075 (O/F), in Btu/(in² s) per psia, ±30 % (dashed lines of the figure). N₂O₄/MMH, 105 to 121 psia, core O/F 1.65 to 2.23.

It is carried to another engine as a fraction of the Bartz flux on the barrel at the same wall temperature. For the 6000 lbf thruster (contraction ratio 2.05, wall 616 K) Bartz 1957 gives 4.4 MW/m² against 1.8 to 2.7 MW/m² on the face:

| | Fraction of the Bartz barrel flux |
|---|---|
| O/F 1.65 | 0.60 |
| O/F 2.23 | 0.42 |
| Middle | 0.51 |
| Range with the ±30 % | 0.30 to 0.78 |

A test derives these numbers from the figure's equation and CEA. The engine is run at 0.30, 0.51 and 0.78. O/F is not carried over, because the two propellants have different stoichiometry, and its effect is inside the range.

The contraction ratio of 2.05 is that of the subscale thruster in Table IV of the report. The full-scale value could not be read from the scan, and the throat area is taken as ten times the subscale one.

## Plate

One fuel passage and its share of the face form a round cell: an annulus from the passage radius to R_c = √(A_face/πn). It is solved as steady 2-D conduction (28 by 16 finite volumes) with k at the local temperature.

| Surface | Condition |
|---|---|
| Gas face | Fraction of Bartz at the local surface temperature, or the given flux |
| Back | Dittus-Boelter in the fuel gallery, with half of the fuel crossing the radius R/√2, or `h_back` |
| Passage | Dittus-Boelter for the fuel in the passage. A swirl element is taken as a film on the bore wall |
| Cell edge | Insulated |

The fuel is at the jacket outlet temperature when it cools the chamber. Number and size of the passages come from the injector sizing.

**Left out:** cooling by the oxidiser posts and by spray on the face (both lower the temperature), uneven element spacing and the rim beyond the outer row (both raise it), boiling behind the plate (flagged when the wetted side is above saturation), entry effects in short passages, and time. `face_time_constant` is the heat stored in the plate over the heat flow. A fire shorter than about three time constants does not reach the steady temperature.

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
| Plate without a passage against q (1/h + t/k) | 0.01 % |
| Very conductive plate against one lump | 0.1 K |
| Heat in against heat out with a flux that depends on the wall | 0.01 % |
| Grid doubled | Under 0.5 % |
| Hand calculation of the hottest point: thin annular fin in Bessel functions | Ratio 1.00 to 1.03, lines up |
| Hand calculation of the mean flux: Bartz at one mean temperature | Ratio 1.00, lines up |

## Source

Aerojet Liquid Rocket Company, *Space Shuttle Orbital Maneuvering Engine Platelet Injector Program*, final report 13133-F-1, NTRS 19770020235: Table IV (page 77), section XI.F and Figures 105 and 106 (pages 267 to 269).

## Head-end wall

**Code:** `bsep_sim/heat/head_end.py`. **Tests:** `tests/test_heat_head_end.py`. Config: `screens: {head_end: true}`. Off by default, and it changes no other result.

The chamber wall near the injector sees what the injector does, and Bartz knows nothing about that. NASA CR-171714 measured one water-cooled LOx/ethanol chamber with two injectors at 13 to 26 bar ([gas-side page](heat-gas-side.md)). Measured flux over Bartz 1957, lowest / middle / highest run:

| Distance from the face, chamber diameters | Triplet injector (4 runs) | Platelet injector (6 runs) |
|---|---|---|
| 0.15 | 0.68 / 0.93 / 1.06 | 0 / 0 / 0.06 |
| 0.59 | 1.03 / 1.06 / 1.12 | 0 / 0.10 / 0.36 |
| 1.18 | 0.96 / 1.03 / 1.17 | 0.20 / 0.36 / 0.45 |
| 1.76 | 0.97 / 1.03 / 1.06 | 0.51 / 0.58 / 0.70 |

Same chamber, same propellants: the injector alone moves the wall flux at half a diameter by a factor of ten. The source puts the low platelet values down to an oxidiser-rich, cold layer at the wall. A measured flux below zero counts as zero.

The screen multiplies these ratios by the engine's own Bartz flux at the march's wall temperature, over the first 1.76 diameters or to the end of the cylinder, and sets the result beside the march. Demo engine (3 kN, 40 bar, made up, with its silica layer and gas radiation):

| | Mean flux on the first 1.7 diameters | Change of the jacket heat |
|---|---|---|
| March | 4.4 MW/m² | 42 % of the jacket heat is taken here |
| Triplet data | 4.4 to 5.4 MW/m² | +5 % (middle value) |
| Platelet data | 0.7 to 1.8 MW/m² | −31 % (middle value) |

The march is close to the triplet case. The coolant temperature rise and the wall temperature near the injector depend on the injector to this extent, and only a test of that injector settles it.

**Limits.** Two injectors, neither of them a swirl element, ethanol, up to 26 bar. The ratios carry the regime of those runs, which laminarise at the throat by the SP-8124 criterion. The wall temperature stays that of the march. Hand calculation: Bartz at three stations times the printed ratios, within the 4 % band.

Summary keys: `head_x_end_mm`, `head_q_march`, `head_heat_share`, and for `triplet` and `platelet` `head_…_q_low`, `_q_mid`, `_q_high`, `_Q_change_mid`.
