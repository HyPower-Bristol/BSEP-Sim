---
stage: cooling
facts:
  Compares: "The heat flux from the [2-D flow and boundary layer](../models/fast-gas-wall.md) with measurements on heated air"
  Result: Mean error +1.8 %, mean absolute error 19 %, 700 points
  Code: "`tools/validate_gas_wall.py`, results in `data/verification/gas_wall/`"
moved:
  heat-flux: [2-jpl-tr-32-415-measured-heat-flux]
  what-remains-open: [4-what-cannot-be-judged, 3-hand-calculation]
---
# Wall heat flux on heated air

The model was run on 36 runs of the JPL nozzle with heated air [@back1965convective], at 700 stations. The state of the boundary layer at the entrance and the wall temperatures were taken from the measurements. Nothing was adjusted.

Two versions are compared. They have the same boundary layer. One takes the flow at its edge from the 2-D solver, the other from the area ratio.

## Heat flux

Error of the heat flux, predicted over measured less 1.

| Points | Number | Mean, 2-D edge | Mean, area ratio | Mean absolute, 2-D edge | Mean absolute, area ratio |
|---|---:|---:|---:|---:|---:|
| All | 700 | +1.8 % | +8.3 % | 19.0 % | 21.0 % |
| Before the throat | 282 | +4.1 % | +9.1 % | 22.1 % | 21.6 % |
| Throat | 107 | +20.5 % | +27.9 % | 25.3 % | 31.3 % |
| After the throat | 311 | −6.7 % | +0.7 % | 14.1 % | 17.0 % |
| Below 5 bar | 160 | +26.7 % | +34.8 % | 36.6 % | 41.1 % |
| 5 to 10 bar | 268 | −5.5 % | +0.3 % | 14.4 % | 15.3 % |
| Above 10 bar | 272 | −5.7 % | +0.5 % | 13.3 % | 14.8 % |

The measured values have an error of about 8 % at the throat and up to 21 % elsewhere. The two versions differ by less than that, so the heat flux cannot say which is better.

## Wall pressure

Error of the wall pressure as a share of the chamber pressure, at 283 taps.

| Part | Number | Rms, 2-D edge | Rms, area ratio |
|---|---:|---:|---:|
| Before the throat | 81 | 1.0 % | 1.2 % |
| Throat | 35 | 1.1 % | 7.6 % |
| After the throat | 167 | 0.4 % | 2.4 % |
| All | 283 | 0.8 % | 3.3 % |

Here the 2-D edge is clearly better, above all at the throat.

## What remains open

- No heat flux measured with combustion gas is part of this comparison.
- The start of the layer at a real injector is assumed.
- No measurement resolves the few millimetres after a sharp throat, where the result also depends on the grid.

## References

<!-- references -->
