---
stage: cooling
facts:
  Predicts: Wall and coolant temperatures through start-up, the fire and the time after shutdown
  features: [H10]
  Known error: Over-predicted the rise of coolant temperature at start-up by 1.15 to 1.91 times on four engines
  Not covered: Boiling. The timing is UNVALIDATED
  Used in: "`bsep transient`, `bsep shutdown`, Start-up and shutdown on the [Cooling stage](../guide/cooling.md)"
  Code: "`bsep_sim/heat/transient.py`, tests in `tests/test_transient.py`"
moved:
  equations: [why-it-exists, model]
  verification: [verification-teststest_transientpy]
  validation: [blind-check-against-r2s-2026-fires]
---
# Start-up and shutdown

The [cooling march](regen-cooling.md) gives a steady state. This model follows the same wall through time. It answers three questions.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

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

Below a Reynolds number of 2,300 the coolant takes the laminar value for a rectangular channel. From there to 10,000 the value moves in a straight line to that of Dittus-Boelter at 10,000, a rule given by Gnielinski in 2013. The paper is not held. The heat capacity of IN718 is a published measurement with a stated error of 2 to 3 %. Between 800 and 1,100 K the source has no values and a straight line is used.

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
| Time to 1255 K after 10 % of the coolant is lost, s | never | 0.55 | | 0.52 | 0.52 |

The errors are at the stations, 4 s into the fire, against 160 stations of the present version. The time counts from the start of the loss, which takes 0.1 s, and is read between the time steps. The first step above 1255 K comes a little later. With half the coolant lost the wall reaches 1255 K in 0.07 s with any of these grids.

The flag `TRANSIENT GRID` appears when the stations next to the throat are more than one throat radius apart. Four example engines were run with 8 to 40 stations against 160, with 2 s of fire:

| Widest spacing next to the throat, throat radii | Hottest wall in the fire | Hottest coolant-side wall after it |
|---|---|---|
| up to 0.65 | 0 to 1.5 K low | 0 to 6.2 K low |
| 0.65 to 1 | 0 to 2.5 K low | 0 to 5.0 K low |
| 1 to 1.6 | 0 to 12 K low | 0 to 14 K low |
| 1.9 to 2.4 | 0 to 13 K low | 0 to 18 K low |

With the default 40 stations the four engines are at 0.29 to 0.64 radii and within 0.5 K in the fire and 4 K after it. With 8 stations the smallest engine is at 5.3 radii and 56 K low.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| No boiling | the coolant is carried on as a liquid above its boiling point and the run is marked `BULK BOILING`. Results after that mark are not valid |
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

"None" means that the coolant peaked below its boiling point. The run goes on until that is certain, as described [below](#shutdown-window). A run that stops 6 s after the fire ends 0.2 s before the coolant boils in the case with 1 s of flow at 20 bar.

Let the fuel run on after the LOx closes, or push it out with nitrogen.

<a id="shutdown-window"></a>
### How long the run goes on after the fire

The coolant left in the jacket heats for longer than the wall takes to cool. A run that stops while it still heats says nothing about boiling. With `transient.t_after` not set, the run therefore goes on until no station can get hotter.

- It covers at least 6 s and at most 60 s after the fire.
- It goes on until the coolant flow and the pressure at the jacket outlet have their last values. That pressure sets the boiling point.
- A station is settled when the heat left in its liner and ribs cannot take its coolant to the boiling point, nor past the highest temperature seen. This is an energy balance in which the metal and the coolant come to one temperature. While coolant flows, the heat of the stations upstream is added. It is an upper bound, so it can only make the run longer.
- A `t_after` that you set is kept, with the same rule for the verdict. Above 60 s it is cut to 60 s, and the result says so.

| Boiling check | When |
|---|---|
| PASS | no boiling, and no station can get hotter |
| FAIL | the coolant reaches its boiling point, with the time and the place |
| NOT CHECKED | the run ends before that is settled, with the temperature, its rate and the margin to boiling. Also when the integrator stops, and when the design has a second cooling circuit, because only the first one is run |

`TransientRun.boiling_check` holds the result. The server returns it under the same name, `bsep transient` prints it, `bsep shutdown` has it as a column and the report shows it in the check table.

**Near the critical pressure.** IPA boils up to its [critical point](props-ipa.md) at 47.6 bar and 508 K. A held pressure up to there is judged against the boiling line. Above it there is no boiling, but the properties change fast near 508 K, and the result says so. Within about 10 K of the critical point they are UNVALIDATED.

**The held pressure is an assumption.** `p_hold` is a floor on the pressure at the jacket outlet, and the result says so. It needs hardware that is not modelled. A relief valve alone does not do it. The outlet runs above the held pressure during the fire, and afterwards the jacket drains through the injector.

## Verification

| Check | Result |
|---|---|
| Sudden heating of a slab against the exact series | within 0.5 % |
| Steady state against the cooling march with 401 stations, 25 stations here | wall within 0.5 K |
| Demo engine at the end of a 5 s fire against the cooling march, both fully turbulent (`re_turb: 2301`) | coolant outlet within 0.3 K, hottest wall within 0.5 K |
| The same with the default `re_turb` of 10,000 | coolant outlet 1.2 K lower. The weaker film coefficient below 10,000 takes 1.0 K of it, 0.1 K is a fire that has not settled after 5 s, and 0.2 K stays with any length of fire. With a closeout of 1.5 mm in place of 1 mm it is 1.4 K, because the wall settles more slowly |
| Coolant temperature at the stations for an even heat flux, with 5, 9 and 17 stations | within 0.2 % of the rise |
| Heat into the coolant against heat from the gas | 1 part in 10,000 |
| Steps of 0.01 s to the end against the longer steps used after the first 6 s, at 20 bar with 1 or 2 s of flow | coolant within 0.02 K, wall within 0.005 K, same time of boiling |
| Bound on the coolant temperature, two stations with 500 J/K of metal at 600 K and 2,000 J/K of coolant at 300 K, by hand | 360 K each without flow, 360 and 408 K with flow, same |
| Heat left in the wall against the rise of the coolant at one station, by hand | hand over software 0.96 |

The hand calculation takes the station at x = 46 mm with 1 s of flow at 20 bar, from 6.20 s to 15.15 s. Per metre and channel the liner gives 1,306 J and half the rib 1,151 J, and the closeout with the other half of the rib takes 763 J. The coolant, 4.31 mm² at 701 kg/m³ and 3,597 J/(kg K), rises by 156 K. The software gives 163 K. `bsep handcalc --transient` prints this check for any run.

Natural convection in the standing coolant would raise the heat transfer. With 2, 5 and 20 times the coefficient after the flow has stopped, at 20 bar with 2 s of flow, the highest temperature is 445.6, 445.0 and 442.1 K against 445.8 K, because the closeout takes the heat faster too.

## Validation

The model was run blind on fires of four engines built in 2026 by university teams. It over-predicted the rise of the coolant temperature by 1.15 to 1.91 times, as the steady march does. The predicted rise came a few tenths of a second before the measured one. The sensors have a delay of their own that is not known, so the timing is neither confirmed nor contradicted.

Those measurements belong to other teams, so only the range is published.

## References

The gas side follows [@bartz1957simple] and the fully turbulent coolant side [@dittus1930heat].

<!-- references -->
