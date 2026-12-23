---
stage: cooling
facts:
  Predicts: How much better a coolant cools where it boils at the wall, and whether the wall dries out
  features: [H12]
  Known error: "Water in a heated tube: 5 % root mean square, 0.8 % low on average, 94 runs"
  Not covered: UNVALIDATED for IPA and ethanol, and for any channel heated from one side
  Used in: "Off by default. `cooling.correlation: liu_winterton`, or Boiling at the wall on the Cooling stage"
  Code: "`bsep_sim/heat/flow_boiling.py`, tests in `tests/test_heat_flow_boiling.py`"
---
# Coolant that boils at the wall

A wall hotter than the boiling point makes small bubbles in the coolant next to it, although the bulk is still cold. The bubbles stir the liquid and carry heat away, so the wall gets colder than the single-phase formula says. That holds up to the critical heat flux. Beyond it vapour covers the wall and the wall temperature jumps.

This option adds both. It matters for water at any usual jacket pressure, for ethanol below 63 bar and for IPA below 48 bar. Above the critical pressure nothing boils and the result does not change.

<a id="equations"></a>
## Equations

The heat transfer is that of [@liu1991general] with the pool boiling part of [@cooper1984saturation]. The paper is not held. The equations come from [@boyd1998flow], printed pages 65 and 66, equations 9, 11 and 12.

\[
q^2 = \left[ h_l \, (T_w - T_b) \right]^2 + \left[ S \, h_{pool} \, (T_w - T_s) \right]^2 \tag{1}
\]

\[
h_{pool} = 55 \, p_r^{0.12} \, q^{2/3} \left( -\log_{10} p_r \right)^{-0.55} M^{-0.5} \tag{2}
\]

\[
S = \frac{1}{1 + 0.055 \, Re^{0.16}} \tag{3}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(q\) | heat flux at the channel floor | W/m² | result |
| \(h_l\) | single-phase coefficient | W/(m² K) | Dittus-Boelter, as in the [cooling march](regen-cooling.md) |
| \(T_w, T_b, T_s\) | wall, bulk coolant and boiling point | K | march, properties of the coolant |
| \(p_r\) | pressure over critical pressure | none | march |
| \(M\) | molar mass | g/mol | coolant |
| \(Re\) | Reynolds number of the coolant | none | march |

**The limit.** The channel floor takes up no more than the critical heat flux. A design that reaches it fails, because the real wall dries out there and gets hotter than the result.

| Coolant | Critical heat flux from | Status |
|---|---|---|
| Ethanol | [@meyer1998forced], see [boiling and critical heat flux](heat-boiling.md) | inside the pressure, speed and subcooling of its data |
| IPA | the same | NOT CHECKED, because the data are for ethanol with 5 % IPA |
| Water | modified Tong relation as printed in [@meyer1998forced], page 7 | NOT CHECKED, because the range of its data is not printed there |
| Methane, RP-1, LOx | none held | the option is refused |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Only the floor of the channel boils | the ribs are colder than the floor, so their boiling is left out. This is the safe side |
| \(h_l\) takes the conductivity of the bulk, and the source takes it at the boiling point | the result meets the single-phase one where boiling starts. For the water tests the choice moves the mean by 1 % |
| 0.001 to 0.9 of the critical pressure | outside it no boiling is added and the station reads NOT CHECKED |
| 2.6 to 12.5 bar, 1.1 to 3.3 m/s, 1.0 to 2.6 MW/m², coolant 86 to 146 K below its boiling point | the range of the water tests. Outside it the station reads NOT CHECKED |
| Range of the data behind the formula of Liu and Winterton | not known here, because the paper is not held |
| The bulk stays liquid | a bulk at the boiling point stops the run, as without the option |
| The transient run | keeps the single-phase formula and still flags WALL SUPERHEAT |

A jacket of an engine is nearly always outside the range of the water tests, so expect NOT CHECKED.

## Use in the software

```yaml
cooling:
  - coolant: ETHANOL
    correlation: liu_winterton      # default dittus_boelter
```

In the app: Cooling, Inputs, Screens, row Boiling at the wall. Results are on the Screens card. `bsep run` prints the flags that start with BOILING.

The demo engine at 25 bar and O/F 1.0 has 30 bar at the end of its jacket, where IPA boils at the wall:

| | Single phase | With boiling |
|---|---:|---:|
| Hot wall, peak | 919 K | 897 K |
| Coolant outlet | 370 K | 373 K |
| Lowest critical over actual heat flux | 1.24 | 1.00, fails |

The wall is only 22 K colder, and the design fails. Boiling draws so much heat to the channel floor that the floor reaches the critical heat flux at 106 of 120 stations. The demo engine at 40 bar stays above the critical pressure and does not change.

Summary keys: `boil_stations`, `boil_not_checked_stations`, `boil_gain_max` (largest factor on the coefficient at the channel floor), `boil_chf_margin_min`. For ethanol `chf_margin_min` is filled too, which [test mode](test-day.md) uses.

## Verification

| Check | Result |
|---|---|
| Heat flux at a wall temperature, put back into the closed form for the wall temperature, equation 14 of the source | same to 9 digits |
| [Hand calculation](../verification/hand-calcs.md) of one station with rounded constants, IPA and water | within 0.1 % |
| Wall below the boiling point, and pressure above the critical one | the single-phase result, bit for bit |

## Validation

[190 runs of water in a heated tube](../verification/coolant-boiling.md): the 94 runs with boiling are met within 15 % in the coefficient and −12 to +18 K in the wall temperature, against limits written before for the coefficient. The single-phase formula is 39 % low on them. No tube data with wall temperatures are held for ethanol or IPA.

## References

<!-- references -->
