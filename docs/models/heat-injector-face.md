---
stage: injector
facts:
  Predicts: Heat flux on the injector face and the steady temperature of the plate behind it
  features: [H20]
  Known error: Not known. The flux is a range of 0.30 to 0.78 of the barrel flux, from one engine
  Not covered: UNVALIDATED. The range comes from another propellant, element type and pressure (7 to 8 bar)
  Used in: "Off by default. Config `injector_face`, `bsep run`"
  Code: "`bsep_sim/heat/injector_face.py`, tests in `tests/test_heat_injector_face.py`"
---
# Injector face heat flux and face-plate temperature

Heat flux on the injector face and the steady temperature of the plate between the fuel gallery and the chamber.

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

In the app: Injector, Inputs, Face plate check. Results are on the Face plate card.

**Limit.** Each case is set against `T_limit`: fail above it or above the start of melting, and pass below it only when the case is inside the data. Outside the data means another propellant than N₂O₄/MMH, an O/F outside 1.65 to 2.23 or a chamber pressure outside the 7.2 to 8.3 bar of the face-flux data. The same holds for a plate above the end of its conductivity data, a Reynolds number below 10⁴ or a wetted side above the saturation temperature. Such a case reads "Outside the data" on the card, and the flag says NOT CHECKED with the reasons. No design here burns N₂O₄/MMH, so a plate can pass only with a flux given by the user (`heat_flux`), which does not need the face-flux data.

## Gas side

The face sees recirculating gas and spray, so the chamber-wall correlation does not apply to it. One measured law is held: the Aerojet platelet injector of the Space Shuttle orbital manoeuvring engine programme ([@aerojet_ome_platelet], Figure 106). Face temperatures were turned into fluxes with a 3-D conduction model there:

q_max / Pc = 0.0263 − 0.0075 (O/F), in Btu/(in² s) per psia, ±30 % (dashed lines of the figure). N₂O₄/MMH, 105 to 121 psia, core O/F 1.65 to 2.23.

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

One fuel passage and its share of the face form a round cell: an annulus from the passage radius to R_c = √(A_face/πn). It is solved as steady 2-D conduction (28 by 16 finite volumes) with k at the local temperature.

| Surface | Condition |
|---|---|
| Gas face | Fraction of Bartz at the local surface temperature, or the given flux |
| Back | Dittus-Boelter in the fuel gallery, with half of the fuel crossing the radius R/√2, or `h_back` |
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
| Plate without a passage against q (1/h + t/k) | 0.01 % |
| Very conductive plate against one lump | 0.1 K |
| Heat in against heat out with a flux that depends on the wall | 0.01 % |
| Grid doubled | Under 0.5 % |
| Hand calculation of the hottest point: thin annular fin in Bessel functions | Ratio 1.00 to 1.03, lines up |
| Hand calculation of the mean flux: Bartz at one mean temperature | Ratio 1.00, lines up |

The report was read at Table IV (page 77), section XI.F and Figures 105 and 106 (pages 267 to 269).

## References

<!-- references -->
