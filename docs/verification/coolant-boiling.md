---
stage: cooling
facts:
  Compares: Wall-to-coolant heat transfer with boiling at the wall against water and ethanol in electrically heated tubes
  Result: Passed. Water, 94 runs with boiling, within 5 % root mean square and 1 % on average. Ethanol, 18 points of two runs, 7 % and 6 % low
  Not covered: IPA, channels heated from one side, water above 12.5 bar and ethanol outside two runs
  Code: "`tools/check_coolant_boiling.py`, results in `data/validation/coolant_boiling_water.csv`, tests in `tests/test_heat_flow_boiling.py`"
---
# Boiling coolant against a heated tube

The [boiling option](../models/heat-flow-boiling.md) of the coolant side adds the heat that bubbles carry away from a wall above the boiling point. This page compares it with water in a tube.

## Plan, written before the first run (2026-12-23)

**Tests.** [@papell1963subcooled], Table I: 190 runs of distilled water in an Inconel X tube of 7.9 mm bore, heated by current over 165 mm. Pressure 2.6 to 12.5 bar, speed 1.1 to 3.8 m/s, heat flux 0.6 to 2.6 MW/m², water at 22 to 54 °C. One thermocouple station in the middle part of the tube. The source took the wall conduction off to get the inside wall temperature.

Left out, by rules set now:

- Runs whose printed boiling point is more than 3 °F from that of the printed pressure. One of the two numbers is wrong and the page does not tell which.
- Runs whose wall drop over heat flux lies more than 15 % from the median of all runs. The wall drop follows from the heat flux, so one of the printed numbers is wrong.

**Two groups.** Runs with the inside wall below the boiling point test the single-phase formula. Runs with it above the boiling point test the boiling formula.

**Compared.** The heat transfer coefficient \( q / (T_w - T_b) \) at the measured heat flux, predicted over measured. Water properties from CoolProp. The boiling formula runs as it is in the software. A second run with the liquid conductivity at the boiling point, as the source of the equations asks, is listed without a limit.

Limits for the boiling group:

| Quantity | Limit | Why |
|---|---|---|
| Root mean square of predicted over measured less 1 | 25 % | the standard deviation that the source gives for the formula |
| Mean of predicted over measured less 1 | −15 to +15 % | a bias beyond this is no scatter |
| Root mean square against the single-phase formula on the same runs | smaller | otherwise the option is not worth having |

All three have to hold. High is the unsafe side, because the wall is then hotter than predicted.

**Known beforehand.** The table had been read and typed. The source says that its coefficients rise above the single-phase value when boiling starts. No ratio had been calculated.

**What a pass means.** The formula works for water at 2.6 to 12.5 bar in an evenly heated tube. It says nothing about IPA or ethanol, which stay UNVALIDATED.

## Result (2026-12-23)

`python tools/check_coolant_boiling.py`. Left out by the rules above: 15 runs for the boiling point and 7 for the wall drop. The first run is the one shown, and nothing was changed after it.

| Coefficient, predicted over measured less 1 | Runs | Mean | Root mean square | Range | Limit |
|---|---:|---:|---:|---|---|
| Boiling, as in the software | 94 | −0.8 % | 5.2 % | −15 to +10 % | mean ±15 %, root mean square 25 %: **inside** |
| Boiling, conductivity at the boiling point | 94 | 0.0 % | 4.9 % | −13 to +10 % | none |
| Boiling runs with the single-phase formula | 94 | −39 % | 41 % | −62 to −17 % | has to be worse: it is |
| Wall below the boiling point, single-phase formula | 74 | −21 % | 22 % | −46 to −10 % | none |

- **PASSED**, all three limits.
- The coefficient hides part of the error, because most of the temperature difference is the cold bulk. The predicted wall is −12 to +18 K from the measured one, 1.2 K hotter on average. At the measured wall temperature the heat flux is 0.69 to 1.67 times the measured one for 80 % of the runs, median 0.94. Boiling rises so steeply with the wall temperature that a few kelvin decide it.
- The scatter is much smaller than the 25 % that the source gives for the formula over all its fluids. One rig, one tube and one fluid explain that.
- Water may be among the data the formula was fitted to. These runs are not named in the sources that could be opened, so it is not known whether the test is independent.
- The single-phase formula reads 21 % low without boiling. It takes the properties of the cold bulk, and the liquid at the wall is much less viscous. That is the safe side.
- The tube is wide and slow next to a cooling channel: 7.9 mm bore, at most 3.3 m/s, heated all round.

## Ethanol: plan, written before the points were read (2026-12-23)

**Tests.** [@meyer1998forced], Figures 4 and 6: heat flux against the inside wall temperature of ethanol with 5 % IPA in a steel tube of 2.36 mm bore, test 1 at 14.2 bar and 3.0 m/s and test 23 at high pressure. The conditions are those of Table III. Only the text of the captions and axes and Table III had been seen when this was written.

**Points.** Read from the plots at even steps of heat flux along the measured curve, from the lowest heat flux to the critical heat flux. A point counts for the boiling formula where the wall is above the boiling point, and for the single-phase formula below it. Points past the critical heat flux are left out.

**Bulk temperature.** The table gives it at the critical heat flux, at the place where the tube failed over. For a lower heat flux it follows from the heat put in: the inlet temperature is that of the critical point less the warming over the heated length, and the warming scales with the heat flux. The station is taken as the end of the heated length.

**Compared.** The coefficient \( q / (T_w - T_b) \) at the measured heat flux, predicted over measured, with the properties of pure ethanol from CoolProp. The limits are those of the water test, over all boiling points of both runs: root mean square 25 %, mean ±15 %, and a smaller root mean square than the single-phase formula.

**Known beforehand.** Reading a plot of this size gives the wall temperature to about 10 K. Two runs are few, so a pass does not make the formula validated for ethanol, and IPA stays without a test.

## Ethanol: result (2026-12-23)

33 points, 15 of test 1 and 18 of test 23. The points are in `data/extracted/coolant/19980017166_fig4_fig6_ethanol_wall.csv`, and the reading came out finer than expected, to about 2 K. While checking the readings, one point below the boiling point (test 23, 2.4 Btu/(in² s)) was read again, because its marker had been cut off. It does not count for the limits.

| Coefficient, predicted over measured less 1 | Points | Mean | Root mean square | Range | Limit |
|---|---:|---:|---:|---|---|
| Boiling, both runs | 18 | −6.4 % | 7.2 % | −15 to −1 % | mean ±15 %, root mean square 25 %: **inside** |
| Test 1, 14 bar, 2.8 to 3 m/s | 12 | −7.0 % | 8.1 % | −15 to −1 % | |
| Test 23, 35 bar, 12 m/s | 6 | −5.2 % | 5.2 % | −6 to −4 % | |
| Boiling points with the single-phase formula | 18 | −56 % | 59 % | −82 to −9 % | has to be worse: it is |
| Wall below the boiling point, single-phase formula | 15 | −25 % | 33 % | −45 to +20 % | none |

- **PASSED**, all three limits.
- The inlet temperature that follows from the heat put in is 293 K for both runs, room temperature. That supports the way the bulk temperature was found.
- The measured wall is only 0 to 10 K above the boiling point, and the prediction is 1 to 11 K hotter at every point. The formula makes too little of the bubbles here, which is the safe side for the wall. The coefficient hides that, because the coolant is far below its boiling point.
- Below the boiling point the single-phase formula is 4 to 20 % high on test 1, where the Reynolds number starts at 7,000, below its range.
- Two runs of one rig. Ethanol stations still read NOT CHECKED.

## What is still missing

| Missing | Would allow |
|---|---|
| Liu and Winterton 1991, doi 10.1016/0017-9310(91)90234-6 | the range of data behind the formula, and whether these runs are among them |
| Cooper 1984 | the same for the pool boiling part |
| Celata and others 1994 | the range of the critical heat flux relation for water |
| Wall temperatures of boiling IPA in a tube, and more runs of ethanol | a comparison for the coolants of the engines here |

## References

<!-- references -->
