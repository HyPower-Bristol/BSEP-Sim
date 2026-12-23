---
stage: cooling
facts:
  Compares: Wall-to-coolant heat transfer with boiling at the wall against water in an electrically heated tube
  Result: Not run yet. The limits are below
  Not covered: IPA, ethanol, channels heated from one side, and pressures above 12.5 bar
  Code: "`tools/check_coolant_boiling.py`, results in `data/validation/coolant_boiling_water.csv`, tests in `tests/test_heat_flow_boiling.py`"
---
# Boiling coolant against a heated tube

The [boiling option](../models/heat-flow-boiling.md) of the coolant side adds the heat that bubbles carry away from a wall above the boiling point. This page compares it with water in a tube.

## Plan, written before the first run (2026-12-23)

**Tests.** [@papell1963subcooled], Table I: 190 runs of distilled water in an Inconel X tube of 7.9 mm bore, heated by current over 165 mm. Pressure 2.6 to 12.5 bar, speed 1.1 to 3.8 m/s, heat flux 0.6 to 2.6 MW/m², water at 22 to 54 °C. One thermocouple station in the middle part of the tube. The source took the wall conduction off to get the inside wall temperature.

**Left out, by rules set now:**

- Runs whose printed boiling point is more than 3 °F from that of the printed pressure. One of the two numbers is wrong and the page does not tell which.
- Runs whose wall drop over heat flux lies more than 15 % from the median of all runs. The wall drop follows from the heat flux, so one of the printed numbers is wrong.

**Two groups.** Runs with the inside wall below the boiling point test the single-phase formula. Runs with it above the boiling point test the boiling formula.

**Compared.** The heat transfer coefficient \( q / (T_w - T_b) \) at the measured heat flux, predicted over measured. Water properties from CoolProp. The boiling formula runs as it is in the software. A second run with the liquid conductivity at the boiling point, as the source of the equations asks, is listed without a limit.

**Limits, for the boiling group:**

| Quantity | Limit | Why |
|---|---|---|
| Root mean square of predicted over measured less 1 | 25 % | the standard deviation that the source gives for the formula |
| Mean of predicted over measured less 1 | −15 to +15 % | a bias beyond this is no scatter |
| Root mean square against the single-phase formula on the same runs | smaller | otherwise the option is not worth having |

All three have to hold. High is the unsafe side, because the wall is then hotter than predicted.

**Known beforehand.** The table had been read and typed. The source says that its coefficients rise above the single-phase value when boiling starts. No ratio had been calculated.

**What a pass means.** The formula works for water at 2.6 to 12.5 bar in an evenly heated tube. It says nothing about IPA or ethanol, which stay UNVALIDATED.

## References

<!-- references -->
