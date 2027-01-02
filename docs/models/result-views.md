---
stage: cooling
no_source: "the page describes four views of a finished result. The models behind them have their own pages"
facts:
  Predicts: Nothing new. Four views of a finished result
  features: [W13, W20, W22, W23]
  Known error: Wall map within 1 K of the app's second wall solver on the demo engine. Heat balance of the demo engine closes to 0.01 % steady and 0.2 % over a whole fire
  Not covered: No measured wall map or heat balance is held. The models behind the views keep their own limits
  Command line: "`bsep view CONFIG wall-map`, `heat-balance`, `circuit`, `map`"
  Code: "`bsep_sim/engine/result_views.py`, `bsep_sim/server/result_view_tasks.py`, tests in `tests/test_result_views.py`"
no_source: "the page describes four views of a finished result"
---
# Views of a result

In the app: Results, then Wall map, Heat balance, Cooling circuit or Map over two inputs. Every page saves its numbers as CSV.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

```
bsep view CONFIG wall-map -o wall.csv
bsep view CONFIG heat-balance --fire
bsep view CONFIG circuit -o circuit.csv
bsep view CONFIG map --x of 1.0 1.6 7 --y pc 30 60 7 --result isp
```

## Wall temperature map

The temperature of the hot face along the engine, and across one channel pitch from rib to rib. It is the hot face of the [2-D wall section](heat-wall-section.md) at 40 stations and at the hottest one of the march, about 3 s.

- The position across is a share of the pitch. The dashed lines are the channel walls.
- A red line is drawn where the wall reaches the limit of the design.
- The limits of the section apply: rectangular channels in a single pass. For other channels the page says why there is no map.

On the demo engine the hottest point is 1191 K over a rib at the throat, 28 K above the one-dimensional march. In the barrel the wall over a rib is 169 K hotter than over a channel.

## Heat balance

Heat from the gas on one side, heat into the coolant and heat kept by the wall on the other.

| Row | From |
|---|---|
| Convection, radiation | flux at the stations, joined by a smooth curve and integrated over the wall of the contour in steps eight times shorter than those of the march |
| Coolant | mass flow times the rise in enthalpy |
| Kept by the wall | zero in steady firing. For a whole fire: node temperatures of the metal and its heat capacity |
| Not closed | what is left |

In steady firing the open part comes from the station spacing. On the demo engine it is 0.148 % with 30 stations, 0.042 % with 60, 0.012 % with 120 and 0.003 % with 240.

A whole fire runs the [transient](transient-regen.md) of the design with its shutdown, about 10 s. On the demo engine the wall holds 182 kJ at most, 17 % of the heat from the gas. Six seconds later it still holds 154 kJ. 0.2 % stays open.

A part of the engine without a jacket is left out, and the page gives its length.

## Cooling circuit

The circuit in the direction of flow, with pressure and temperature at both ends and the share of the pressure drop in the chamber, the throat and the nozzle. The throat part reaches one throat radius to each side.

The table has one row for each station: channel size, coolant speed, Reynolds number, pressure, share of the drop, coolant and wall temperature. The drop between two stations belongs to the later one, so the column adds up to the drop of the jacket. The page shows about 25 rows, and the CSV has all of them.

## Map over two inputs

One result over two inputs. Every point is the design with only those two inputs changed, worked out by the same code as the design itself.

| | Choices |
|---|---|
| Inputs | chamber pressure, O/F, area ratio, L\*, contraction ratio, helix angle, channel height and width at the throat, liner thickness |
| Results | sea-level Isp, thrust, peak hot-wall temperature, jacket pressure drop, coolant outlet temperature |

- A line is drawn where each limit of the design is reached. The hatched side is outside.
- The limits are those of the app: hot wall, melting, feed pressure and the printing limits of the design.
- A dot marks a point inside the limits where something is not checked: the hot wall comes close to its limit and could not be solved in 2-D, the critical heat flux is not a clear pass, or the coolant is below the Reynolds number of its correlation. Such a point does not count as the best one.
- A grey area has no solution. The reason is given below the map.
- Lines are straight between points, so a coarse map places them roughly.
- The mapped hot wall is the one-dimensional value, which can read low. Its limit line counts the heat that [spreads sideways](heat-wall-section.md#the-hot-wall-against-its-limit).

A cooled design takes about a second for each point.

## Checks

| Check | Result |
|---|---|
| Hot face against the app's wall cell, a second solver with its own mesh, four stations of the demo engine | within 0.7 K |
| Heat into the coolant against m c_p ΔT | within 1 % |
| Heat kept by the wall against mass times 470 J/(kg K) times mean rise | within 15 % |
| Coolant speed against flow over open area | within 0.2 % |
| Map points against the design run on its own | equal |

## Limits

- Nothing here is compared with a measurement.
- The heat balance shares the gas side of the march, so it cannot show an error in the heat flux itself.
