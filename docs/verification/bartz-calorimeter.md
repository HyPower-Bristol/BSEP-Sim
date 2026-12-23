---
stage: cooling
facts:
  Compares: "The [Bartz equation](../models/heat-gas-side.md) with two water-cooled chambers"
  Result: In the nozzle 18 % high with one injector and 61 % high with another
  Code: "`tools/validate_bartz_aerojet.py`"
---
# Bartz against calorimeter data

Measured wall heat flux from two water-cooled test chambers, compared with the [gas-side convection model](../models/heat-gas-side.md). This page holds the protocol and the full tables. The model page has the summary. No value from these data was used to set an input of the model.

## LOx and ethanol calorimeter

### Data

[@schoenman1983combustion] describes the tests. The chamber is a water-cooled copper calorimeter with nine circuits, 8.7 in long, with a contraction ratio of about 4 and a throat area of 2.20 in². Series V used a 40-element EDM OFO triplet injector. Series VI used a 45-element platelet injector (PAT). Tests with gaseous oxygen (GOX) and ethanol used the same chamber. The [extraction notes](../sources/hotgas/19840003250.md) list the pages read.

### Choices made before the first run

These were written into the header of `tools/validate_bartz_aerojet.py` before it was run.

| Item | Choice |
|---|---|
| Throat diameter | 1.674 in, from the stated 2.20 in². The report's c* uses the same area. |
| Throat radius of curvature | 0.850 in, read from the chamber drawing (Fig. 34, sheet 2). The scan is poor and ".850 R" could be read as ".550 R". Closing the contour with the legible dimensions gives 0.87 to 0.89 in, which supports 0.850. A value of 0.55 would raise h by 4.5 %. |
| Area ratio at each station | the source's printed circuit-mean diameters. C-2, C-1 and D-1 use the subsonic branch, D-2 and D-3 the supersonic branch. Aerojet's tabulated gas temperature puts D-1 on the subsonic side. |
| Operating point | measured chamber pressure at the injector face, engine mixture ratio and total flow, with \(G^* = \dot m / A^*\) |
| Stagnation temperature | \(T_{c,CEA} (c^*_{meas} / c^*_{CEA})^2\) with \(c^*_{meas} = p_c A^* / \dot m\), which is Bartz's own practice |
| Gas properties | CEA2 built-in reactant cards (O2(L) at 90.18 K or O2 gas at 298.15 K, C2H5OH(L) at −66370 cal/mol), frozen chamber transport and the chamber isentropic exponent |
| Wall temperature | 1000 °R, the source's stated assumption. It was not measured. |
| Rows left out | film-cooled rows, and GOX tests 141 and 142. Those two had cold propellant outside the card set, and liner damage was reported at test 141. |
| Scored region | nozzle circuits C-2 to D-3. Barrel and resonator circuits are reported and left unscored, because the equation has no injector or boundary-layer history. The platelet injector's head-end flux is close to zero. |

### Results

Deviation is \(q_{pred}/q_{meas} - 1\) for the default model.

| Data set | Region | Points | Mean absolute % | Mean % | Range % |
|---|---|---|---|---|---|
| LOx and ethanol, OFO triplet | nozzle | 20 | 20.8 | +18.0 | −12.8 to +42.7 |
| LOx and ethanol, platelet | nozzle | 30 | 60.6 | +60.6 | +0.5 to +111.7 |
| GOX and ethanol, 5.9 to 19.9 bar | nozzle | 30 | 38.9 | +38.5 | −6.0 to +96.5 |
| LOx and ethanol, OFO triplet | barrel and head | 16 | 9.2 | +0.7 | −14.2 to +47.1 |
| LOx and ethanol, platelet | barrel and head | 19 | 860 | +860 | head-end flux near zero |
| GOX and ethanol | barrel and head | 24 | 19.6 | +10.6 | −24.3 to +70.4 |

Mean deviation in the nozzle by station, in percent.

| Station | OFO triplet | Platelet | GOX |
|---|---|---|---|
| C-2, convergent entry | +20.5 | +90.7 | +26.1 |
| C-1 | +11.5 | +44.5 | +27.5 |
| D-1, throat circuit | −7.0 | +15.0 | +36.5 |
| D-2, just supersonic | +28.9 | +71.4 | +55.8 |
| D-3 | +36.3 | +81.3 | +46.8 |

### Reading the results

#### Along the nozzle

At D-1 the equation is within −13 to +35 % for LOx and ethanol. Elsewhere it is high, most of all just downstream of the throat. The measured ratio of D-2 to D-1 flux is 0.49 to 0.65 and the equation gives 0.84.

#### Injector

At matched pressure and mixture ratio in the same chamber (triplet run 158 against platelet runs 163 and 169), the platelet flux is 19 to 27 % lower from C-1 to D-3 and 34 to 52 % lower at C-2 and A-1.

#### Flow regime

The throat acceleration parameter \(K\) is 3.0 × 10⁻⁶ to 5.7 × 10⁻⁶ for the LOx runs and 3.9 × 10⁻⁶ to 12.8 × 10⁻⁶ for the GOX runs. Only platelet run 168, at 26 bar, is below the laminarisation threshold of 3.3 × 10⁻⁶ from [@ewen1977liquid]. Within the platelet series the error at D-1 falls as \(K\) falls.

| Run | Chamber pressure, bar | \(K\) | Error at D-1 |
|---|---|---|---|
| 167 | 13.4 | 5.7 × 10⁻⁶ | +35 % |
| 163, 169 | 19.7 | 3.9 × 10⁻⁶ | +12 %, +17 % |
| 168 | 26.0 | 3.0 × 10⁻⁶ | +1.5 % |

The GOX runs at 10.2 bar and below are 29 to 70 % high at D-1. This agrees with the statement in the same reference that laminarisation lowers the Stanton number, and with an annotation in the report's own Fig. 15. The grouping by \(K\) was added after the first run had shown the trend with pressure. It uses the published threshold and adjusts nothing.

#### Coverage

One run with nine circuits tests the equation in the turbulent flow it was written for.

### Sensitivity to published alternatives

Mean deviation in the nozzle, in percent. These runs are for information and were not used to choose a model.

| Variant | OFO triplet | Platelet | GOX |
|---|---|---|---|
| Default (\(C\) = 0.026, \(T_0\) driving, corrected \(T_0\), frozen properties) | +18.0 | +60.6 | +38.5 |
| \(C\) = 0.0225, [@bartz1965turbulent] | +2.1 | +38.9 | +19.9 |
| Adiabatic-wall driving temperature, [@huzel1971design] | +16.5 | +58.8 | +36.8 |
| \(T_0\) from CEA without the c* correction | +40.9 | +85.5 | +60.3 |
| CEA equilibrium \(c_p\) and \(Pr\) | +275 | +525 | +437 |

The smaller constant lowers the mean error and leaves the shape along the nozzle unchanged. Most of the remaining error is in the shape.

## JPL nozzle on heated air

### Data

[@back1965convective] measured a nozzle with no injector and no film. The air is heated by burning methanol upstream and is treated as air. The nozzle is conical, 30° convergent and 15° divergent, water-cooled, with a throat diameter of 1.803 in, \(r_c/r_t\) of 2.0 and a contraction ratio of 7.75. There are 44 runs at 30 to 254 psia (2.1 to 17.5 bar) and 1030, 1500 and 2000 °R, with 21 heat-flux plugs. The authors state an error in \(h\) of about ±8 % at most in the throat region at the higher pressures and temperatures, and up to ±21 % in the worst case (p. 28). They call the boundary layer turbulent above about 75 psia and partly laminarised below it.

### Method

`tools/validate_bartz_bmg.py` evaluates Eq. 7 with \(C\) = 0.026 and \(q = h (T_0 - T_w)\) at the measured wall temperature, CoolProp air transport at the stagnation state, the report's isentropic exponent and the measured mass flux, at 814 stations with attached flow. Nothing is fitted. The rows are in `data/validation/bartz_bmg_TR32-415.csv`.

### Results

Median of predicted over measured flux.

| Stagnation pressure | Convergent | Throat | Divergent |
|---|---|---|---|
| Below 75 psia, partly laminarised | 1.95 | 2.90 | 2.09 |
| 75 to 150 psia | 1.40 | 1.82 | 1.81 |
| Above 150 psia, turbulent | 1.20 | 1.81 | 1.78 |

The ratio at the throat peak of each run is 1.37 to 3.77, with a median of 1.68. The runs near 75 psia, where \(K\) is about 1.6 × 10⁻⁶, give 1.6 to 1.8 at the throat. The report finds the same of its own closed-form comparison, which is up to 80 % above the data at the throat.

The over-prediction appears in a nozzle with no injector and no cooling march, so it comes from the closed form itself. It is in the same direction as the coolant heating of the engines on the [regenerative cooling](../models/regen-cooling.md#validation) page. The constant has not been refitted.

### What this comparison does not cover

- The data are for air at 2 to 17 bar. Combustion gas at higher pressure is not covered.
- The wall is at 0.4 to 0.8 of the stagnation temperature. A cooled chamber is colder, about 0.35 at the throat.
- The divergent is conical. A bell is not covered.

<a id="leads-for-turbulent-regime-validation"></a>
## Other data in the turbulent regime

Test 084 of [@labotz1980high] was checked and does not settle the question. The case is LOx and RP-1 at 13.65 MPa and O/F 2.58 with a 6.25 cm throat. The measured throat flux is 108.7 MW/m² on the figure's Btu axis and 64.3 MW/m² on its printed W/cm² axis, a conflict of 1.69 times that has not been resolved. The source gives neither the wall temperature nor the throat radius of curvature. Over 500 to 1100 K and \(r_c/r_t\) of 0.75 to 2 the equation gives 87 to 130 MW/m², which brackets the first reading and is 36 to 101 % above the second. With equilibrium properties it gives 282 to 419 MW/m², 2.6 to 6.5 times either reading, so equilibrium properties are ruled out at these conditions. The source also names a mixing-limited injector with a fuel-rich wall, possible soot roughness, and a throat flux about 70 % above the contractor's own prediction. The calculation is in `tools/labotz_throat_bracket.py`.

The following data could be used once the missing inputs are found.

| Source | Conditions | What is missing |
|---|---|---|
| Remaining tests in [@labotz1980high] | LOx and RP-1, 136 bar, flux profiles digitised | propellant flow, throat radius, contour, and the axis conflict above |
| May and Burkhardt 1991 | LOx and RP-1, 67 to 105 bar, 0.51 in throat | throat radius and film-coolant rate |
| Smith 1970, NASA TM X-61900 | AP and PBAA solid motor, 15 to 51 bar | the thesis finds 1.3 to 5 times over-prediction, strongly time dependent |
| Engine 4 hot fires | LOx and IPA, 12 to 20 bar | see [Engine 4 hot fires](e4-regen.md), where incomplete combustion dominates |

## References

<!-- references -->
