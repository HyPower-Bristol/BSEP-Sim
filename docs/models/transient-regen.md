---
stage: cooling
facts:
  Predicts: Wall and coolant temperatures through start-up, the fire and the time after shutdown
  features: [H10]
  Known error: Over-predicted the rise of coolant temperature at start-up by 1.15 to 1.91 times on four engines
  Not covered: Boiling. The timing is UNVALIDATED
  Used in: "`bsep transient`, `bsep shutdown`, Start and stop on the [Cooling stage](../guide/cooling.md)"
  Code: "`bsep_sim/heat/transient.py`, tests in `tests/test_transient.py`"
moved:
  equations: [why-it-exists, model]
  verification: [verification-teststest_transientpy]
  validation: [blind-check-against-r2s-2026-fires]
---
# Start-up and shutdown

The [cooling march](regen-cooling.md) gives a steady state. This model follows the same wall through time. It answers three questions.

- How long must a fire last before a temperature reading is steady?
- Does the wall get hotter than its steady value while the engine starts?
- Does the fuel left in the jacket boil after the engine stops?

## Equations

The liner is divided into thin rings at each station. Heat conducts between them and is stored in them.

\[
\rho_w c_p V_i \frac{dT_i}{dt} = \frac{2 \pi k}{N} \left( \frac{T_{i-1} - T_i}{\ln(r_i / r_{i-1})} - \frac{T_i - T_{i+1}}{\ln(r_{i+1} / r_i)} \right) \tag{1}
\]

The first ring takes the heat from the gas. The last one gives heat to the coolant through the channel floor and the ribs, as in the steady march. Half of the rib metal belongs to it. The other half belongs to the closeout, which is one temperature at each station.

The coolant carries its heat along the channel.

\[
\rho_c A \frac{\partial h_c}{\partial t} + \dot m \frac{\partial h_c}{\partial s} = q' \tag{2}
\]

The heat transfer of the gas follows the chamber pressure and the mixture ratio.

\[
\frac{h_g}{h_{g,0}} = \left( \frac{p_c}{p_{c,0}} \, \frac{c^*_0}{c^*} \right)^{0.8} \tag{3}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(T_i, r_i, V_i\) | temperature, radius and volume of ring \(i\) | K, m, m³/m |
| \(\rho_w, c_p, k\) | density, heat capacity and conductivity of the liner | SI |
| \(N\) | number of channels | none |
| \(\rho_c, h_c, A, \dot m\) | density, enthalpy, flow area and flow of the coolant in one channel | kg/m³, J/kg, m², kg/s |
| \(q'\) | heat from the wall per length of channel | W/m |

Below a Reynolds number of 10,000 the coolant uses the correlation of Gnielinski, and below 2,300 the laminar value for a rectangular channel. The heat capacity of IN718 is a published measurement with a stated error of 2 to 3 %. Between 800 and 1,100 K the source has no values and a straight line is used.

## Stations

The stations are closer together where the area of the gas passage or of the channels changes, and one of them is at the throat. Every interval holds the same share of

\[
1 + r_{min} \left( \left| \frac{d \ln A_g}{dx} \right| + \left| \frac{d \ln A_c}{dx} \right| \right) \tag{4}
\]

with the gas area \(A_g\), the channel area \(A_c\) and the smallest radius \(r_{min}\). An unknown of the coolant is the temperature that leaves its cell, half a cell past the station. The heat transfer takes the temperature at the station, between what enters and what leaves. The pressure uses the mean of the friction at both ends of each interval.

Earlier versions used even stations, took the coolant leaving the cell as the one at the station and took the friction from the downstream end of each interval. The table shows how the demo engine changed.

| Demo engine | 40 stations before | 160 before | 320 before | 40 now | 160 now |
|---|---:|---:|---:|---:|---:|
| Highest hot wall while starting, K | 1170.8 | 1173.1 | 1173.5 | 1173.6 | 1173.6 |
| Hottest coolant-side wall after the fire, K | 1047.1 | 1061.0 | 1063.2 | 1065.4 | 1065.4 |
| Largest error of the coolant film coefficient | +5.4 % | +1.4 % | | -0.2 % | |
| Time to 1255 K after 10 % of the coolant is lost, s | never | 0.55 | | 0.52 | |

The errors are at the stations, 4 s into the fire, against 160 stations of the present version. With half the coolant lost the wall reaches 1255 K in 0.07 s with any of these grids. The flag `TRANSIENT GRID` appears when the stations next to the throat are more than 0.6 throat radii apart.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| No boiling | the coolant is held just below its boiling point and the run is marked `BOILING`. Results after that mark are not valid |
| No natural convection once the flow stops | the fuel left in the jacket heats evenly at each station. Set `soak_time` to follow it further, with boiling and dry-out, on the [heat after shutdown](heat-soak-back.md) page |
| The outside of the closeout loses no heat | the closeout cools too slowly after the fire |
| Eq. (3) and the start sequence are assumptions | set the sequence to the one your stand uses |
| IPA in one pass through the jacket | other layouts are refused |

## Use in the software

```bash
bsep transient configs/demo_3kN_40bar.yaml -o my_start
bsep shutdown configs/demo_3kN_40bar.yaml --lag 0 0.5 1 2 4 --hold 1.01325 20 40
```

The sequence is set in the `transient` block, described in [Transient and manifold settings](engine-sequence-api.md).

### Start-up of the demo engine

LOx opens 0.5 s before the chamber pressure rises, which takes 0.25 s.

| Result | Value |
|---|---:|
| Hot wall within 5 % of its steady rise | 0.5 s |
| Coolant outlet within 5 % of its steady rise | 2.0 s |
| Highest hot wall while starting | 1,173 K |
| Steady hot wall | 1,164 K |

A fire of one second is long enough to see the peak wall temperature. It is too short for the coolant temperature, so use at least three seconds if you want to compare that with the software.

### Shutdown of the demo engine

After the fire the hot metal warms the fuel that is still in the jacket. The table gives the time after shutdown at which it reaches its boiling point. The fire ends at 5 s.

| Fuel kept flowing for | Jacket open to the air | Held at 20 bar | Held at 40 bar |
|---|---:|---:|---:|
| 0 s | 0.1 s | 1.5 s | 2.8 s |
| 0.5 s | 1.2 s | 4.1 s | 5.5 s |
| 1 s | 2.3 s | 6.2 s | 8.7 s |
| 2 s | 4.3 s | none | none |
| 3 s | 7.7 s | none | none |
| 4 s | none | none | none |

"None" covers the 60 s that were calculated for this table with `transient.t_after: 60`. The default is 6 s, which is too short here. With 1 s of flow at 20 bar it stops 0.2 s before the coolant boils and shows no boiling. Set `t_after` to 30 s or more before you rely on a shutdown.

Let the fuel run on after the LOx closes, or push it out with nitrogen.

## Verification

| Check | Result |
|---|---|
| Sudden heating of a slab against the exact series | within 0.5 % |
| Steady state against the cooling march with 401 stations, 25 stations here | wall within 0.5 K |
| Demo engine at the end of a 5 s fire against the cooling march, both fully turbulent (`re_turb: 2301`) | coolant outlet within 0.3 K, hottest wall within 0.5 K |
| The same with the default `re_turb` of 10,000, which weakens the film coefficient below it | coolant outlet 1.2 K lower |
| Coolant temperature at the stations for an even heat flux, with 5, 9 and 17 stations | within 0.2 % of the rise |
| Heat into the coolant against heat from the gas | 1 part in 10,000 |

## Validation

The model was run blind on fires of four engines built in 2026 by university teams. It over-predicted the rise of the coolant temperature by 1.15 to 1.91 times, as the steady march does. The predicted rise came a few tenths of a second before the measured one. The sensors have a delay of their own that is not known, so the timing is neither confirmed nor contradicted.

Those measurements belong to other teams, so only the range is published.

## References

The gas side follows [@bartz1957simple] and the fully turbulent coolant side [@dittus1930heat].

<!-- references -->
