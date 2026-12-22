---
stage: cooling
facts:
  Predicts: Wall temperature around one channel with the gas side and the metal solved together
  features: [H23]
  Known error: Not known
  Not covered: UNVALIDATED. Radiation is left out
  Used in: "Coupled run on the [Cooling stage](../guide/cooling.md)"
  Code: "`bsep_sim/cfd/coupled.py`, tests in `tests/test_cfd_cht_sector.py`"
moved:
  how-it-works: [what-it-does]
  use-in-the-software: [task-coupled_cht]
  assumptions-and-valid-range: [limits]
---
# Gas and wall together

The [channel in 3-D](fast-cht-sector.md) takes the heat from the gas as given, and the [wall heat flux](fast-gas-wall.md) takes the wall temperature as given. This model runs both in turn until they agree.

## How it works

1. The 2-D flow is solved once. The heat flux is worked out with the wall temperature of the cooling march.
2. The metal around the channel is solved with that heat.
3. The mean hot-wall temperature goes back to the gas side, moved by 0.7 of the change, and the boundary layer is marched again.
4. Steps 2 and 3 repeat until the wall changes by less than 1 K.

The heat flux on each point of the hot face is

\[
q = h (T_{aw} - T_w) \tag{1}
\]

where \(h\) in W/(m² K) and the temperature of an uncooled wall \(T_{aw}\) in K follow the engine, and \(T_w\) varies around the channel. A silica layer or a coating is added as a resistance. The method for the boundary layer is that of [@bartz1965turbulent].

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Radiation from the gas is left out | the heat flux is a little low |
| The coolant enters the stretch as in the cooling march | a change upstream is not carried in |
| One stretch without a division of the channels | the whole jacket is not coupled |
| The limits of both models apply | see their pages |

## Use in the software

```python
from bsep_sim.cfd import coupled

gas, wall, passes = coupled.coupled_solve(result, window_mm=(-22.5, 20.5))    # result from analyze()
wall.summary["T_wg_max"], len(passes)
```

Around the throat of the demo engine it settles in five passes.

| Pass | Largest change | Peak hot wall | Heat into one channel |
|---:|---:|---:|---:|
| 1 | 615 K | 1,001 K | 1,141 W |
| 2 | 200 K | 1,017 K | 1,184 W |
| 3 | 20 K | 1,012 K | 1,176 W |
| 4 | 2.4 K | 1,013 K | 1,176 W |
| 5 | 0.4 K | 1,013 K | 1,176 W |

With the heat flux of the cooling march the same stretch reaches 1,140 K and takes 1,680 W. The difference comes from the gas side. The boundary-layer model gives less heat than the Bartz equation, as it does [on its own](heat-gas-integral.md). Design with the higher value.

## Verification

At the end the heat into the metal equals the heat into the coolant to 1 part in 10⁷. The parts are checked on their own pages.

## Validation

None.

## References

<!-- references -->
