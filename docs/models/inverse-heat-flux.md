---
stage: cooling
facts:
  Predicts: Heat flux at the hot wall from thermocouples in the wall, and flows and c\* efficiency through a burn
  features: [H15, R10]
  Known error: Printed with each result from the noise of its own readings. A made-up heat flux comes back within it
  Not covered: UNVALIDATED. No measured heat flux has been compared with this method here
  Used in: "Test data in Test mode, `bsep heatflux`, `bsep firefilter`"
  Code: "`bsep_sim/data/inverse.py`, `bsep_sim/data/kalman.py`, tests in `tests/test_data_inverse.py`"
---
# Heat flux from wall thermocouples, and a filter for the burn

A thermocouple in the wall answers late and softened. This page works back from its reading to the heat flux at the hot wall, and says how fast a change it can still see. A second part follows the flows and the c\* efficiency through a burn.

Code in `bsep_sim`: `data/inverse.py`, `data/kalman.py`, `data/inverse_cli.py`. In the app: the cards **Heat flux at the hot wall** and **Flows and c\* efficiency through the burn** of T9 Test data. Both work on a file that is read through a [channel map](test-data.md).

```bash
bsep heatflux fire.csv --map map.yaml --p-amb 1.002 --material IN718 --tc "Wall 1:0.2:1.5" --tc "Wall 2:0.6:1.5" -o flux.csv
bsep heatflux fire.csv --map map.yaml --p-amb 1.002 --material IN718 --tc "Wall 1:0.2" --thickness-mm 0.8 --far 20000:330
bsep firefilter fire.csv configs/demo_3kN_40bar.yaml --map map.yaml --p-amb 1.002 --throat-mm 25.21 --injector
```

`--tc` takes the name in the map, the depth from the hot wall in mm and the time constant of the junction in ms. `--far` takes `insulated`, or the coefficient of the coolant and its temperature.

<a id="method"></a>
## Method

Beck's sequential function specification [@williams1977surface]. At each step the heat flux is taken as constant over the next \(r\) steps. The readings of those steps are predicted with the flux of the step before, and the change of the flux follows by least squares:

\[ \Delta q = \frac{\sum_{i=1}^{r} X_i\,(Y_i - T_i)}{\sum_{i=1}^{r} X_i^2} \]

\(Y\) is the reading, \(T\) the prediction, \(X\) the reading's answer to a unit flux. The wall is then advanced by one step.

- One-dimensional conduction in a flat or a round wall, with \(k(T)\) and \(c_p(T)\) of the materials library. Implicit steps, four inside each step.
- The lag of a junction is part of the model when its time constant is given.
- With two thermocouples the flux that leaves past the deeper one is a second unknown, so nothing has to be known about the coolant.
- A difference between the thermocouples before the heating is taken off.

## What the thermocouples have to fix

There is no result, and the reason is given, when

| Case | Why |
|---|---|
| one thermocouple, far side not known | many pairs of heat flux and cooling give the same reading |
| two at the same depth, or at two places along the wall | they fix one temperature and no gradient |
| the stretch starts in a warm wall | the temperature inside is not known |
| a gap in a reading | the method needs each step |
| the noise leaves more than 5 % of the peak open at every speed | too deep, too close together, or too noisy |
| more than 2 % of a steady flux would be missing at the speeds where the noise is low enough | two thermocouples that almost touch follow each quick change and lose the slow part |
| the lowest time constant is over a fifth of the stretch | the wall is too slow for this burn |

Not checked, and said so: ribs, the hole of the thermocouple, a flux that changes along the wall, a junction without a time constant, a wall hotter than its conductivity data, and a reading that the model cannot follow.

<a id="resolution"></a>
## How fast a change can be

More future steps make the answer calmer and slower. The program takes the smallest \(r\) for which twice the standard deviation of the heat flux is below 5 % of its peak and at least 98 % of a steady flux comes back. The 5 % and the 98 % are choices of this code. The noise comes from the record itself, from its second differences.

The **lowest time constant** is that of a first-order change which the method still returns with \(1/\sqrt2\) of its size. It is worked out for each run, from the answer to a pulse of heat flux with the properties at the middle temperature. A change three times slower comes back almost whole, one three times faster is lost.

| Thermocouples in a wall like IN718 | Noise | Step | Future steps | Lowest time constant |
|---|---|---|---|---|
| 0.3 and 0.8 mm deep | 0.3 K | 1 ms | 6 | 2.8 ms |
| 0.3 and 0.8 mm deep | 1 K | 1 ms | 9 | 4.7 ms |
| 1 and 2 mm deep | 0.3 K | 4 ms | 7 | 10 ms |
| 1 and 2 mm deep | 1 K | 4 ms | 10 | 16 ms |

8 MW/m², 1000 samples per second, junction without lag. A real junction of a sheathed thermocouple is often slower than this, and then it sets the limit.

<a id="filter"></a>
## Filter for the burn

An extended Kalman filter with a backward pass. Oxidiser flow, fuel flow and c\* efficiency each walk at random. The readings are the chamber pressure, \( p_c = \eta\, c^*(p_c, O/F)\, \dot m / A_t \), the two flowmeters, and on request the pressure ahead of the injector, \( p_c + (\dot m / C_dA)^2 / 2\rho \).

- The noise of each reading comes from its own record. How fast the flows and the efficiency may walk is what makes the record most likely.
- A flow without a flowmeter needs the injector pressure with a CdA. Otherwise there is no result.
- The band holds the noise of the record only. Errors of the instruments, of the throat area and of the ideal c\* are not in it.
- When the surprises of the filter are not as large as it expects, the bands read NOT CHECKED.
- The filling of the chamber is left out.

## Verification

`tests/test_data_inverse.py`. The readings come from exact solutions or from another model, with noise added.

| Check | Agreement |
|---|---|
| Known flux of 8 MW/m² in a wall without end, noise 0, 0.3 and 1 K | mean within 0.6 %, scatter within 10 % of the stated band |
| A wave of the flux at the lowest time constant, exact solution | returns 0.69 to 0.71 of its size, stated 0.707 |
| NASA TM-58204, 5.08 cm of aluminium, 2 s steps, one to three steps | on the points of its figure 1, read to 0.3 Btu/(ft² s) |
| Pairs from 1 mm to 0.005 mm apart, noise 0.1 to 5 K | each is within 3 % or refused |
| Insulated slab, thermocouple on the back, exact series | 1 % |
| Round wall with a coolant at rest, by the logarithm formula | 0.3 % |
| IN718 with \(k(T)\) and \(c_p(T)\), readings from the start-up model of the jacket, demo engine before alpha 2 | flux 1 %, hot wall 8 K. On the cooler demo engine of now the flux reads 1.0 % low without noise |
| Junction of 50 ms | error in the rise under 6 % with the time constant, over 15 % without |
| The flux at the calmest moment, by hand from the gradient or the warming rate | 2 to 3 %, shown with each result |
| Filter, known flows and efficiency | the truth is inside the band for more than 80 % of the time |

The table of the NASA report prints an "average error" for the same runs that does not follow from its own figure: one point alone misses by 4 Btu/(ft² s), which gives a root mean square of 0.8 where 0.23 is printed. The points of the figure are used.

## Validation

UNVALIDATED: no measured heat flux has been compared with this method here.

## References

<!-- references -->
