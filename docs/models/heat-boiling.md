---
stage: cooling
facts:
  Predicts: The heat flux at which boiling coolant stops wetting the wall, and the margin to it at every station
  features: [H12]
  Known error: Within ±20 % on 92 % of the data it was fitted to. No other alcohol data are held to test it
  Not covered: UNVALIDATED for IPA. It uses ethanol data
  Used in: "[Cooling stage](../guide/cooling.md), [test mode](test-day.md). It runs only where the jacket is below the critical pressure"
  Code: "`bsep_sim/heat/boiling.py`, tests in `tests/test_heat_boiling.py`"
---
# Boiling and critical heat flux

A coolant below its critical pressure can boil at the wall. A little boiling cools well. Above a certain heat flux the bubbles join into a film of vapour, the liquid no longer touches the wall, and the wall temperature jumps. That heat flux is the critical heat flux. A cooled chamber that reaches it burns through.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

IPA cannot boil above 47.6 bar, so a jacket kept above that pressure is safe from this failure.

<a id="source"></a>
## Equations

[@meyer1998forced] measured the critical heat flux of ethanol in heated steel tubes and fitted

\[
q_{200} = 0.1003 + 0.05264 \sqrt{V \, \Delta T_{sub}} \tag{1}
\]

\[
q_{crit} = q_{200} \left( 1.17 - 8.56 \times 10^{-4} \, p \right) \tag{2}
\]

| Symbol | Meaning | Unit in Eqs. (1) and (2) | Source of the value |
|---|---|---|---|
| \(q_{crit}\) | critical heat flux | Btu/(in² s) | result, converted to W/m² by the code |
| \(q_{200}\) | the same at 200 psia | Btu/(in² s) | Eq. (1) |
| \(V\) | coolant speed | ft/s | cooling march |
| \(\Delta T_{sub}\) | boiling temperature less coolant temperature | °F | [IPA properties](props-ipa.md) |
| \(p\) | coolant pressure | psia | cooling march |

The margin is \(q_{crit}/q\), where \(q\) is the heat flux into the coolant through the channel floor and ribs. It is worked out wherever the wall is hotter than the boiling temperature and the coolant is not yet boiling.

## Assumptions and valid range

| Limit | Value |
|---|---|
| Fluid | 95 % ethanol with 5 % IPA. Used here for IPA on the assumption that the two behave alike |
| Pressure | 10 to 48 bar |
| Speed | 3.0 to 23.4 m/s |
| \(V \Delta T_{sub}\) | 667 to 24,230 °F ft/s |
| Tube | 2.4 mm bore, heated evenly all round. A cooling channel is heated from one side |

Outside these limits the function stops with an error unless `allow_extrapolation=True`. The authors say that the pressure correction may not hold over their whole range.

## Use in the software

`bsep run` lists the smallest margin along the jacket as `chf_margin_min`, whatever its value. It says when the correlation is used outside its data. Between 46.3 bar and the critical pressure the margin is not worked out, because the equation of state is not reliable there, and the run says so. The demo engine at 40 bar runs above the critical pressure, so no margin is given. At 35 bar the margin is 0.63, and [test mode](test-day.md#envelope) fails that setting.

Above the critical pressure a different change can make the coolant worse at taking heat. The [near-critical screen](heat-coolant-oxygen.md#near-critical-screening) covers it.

<a id="scoring-in-sample"></a>
<a id="use-for-ipa"></a>
## Verification

All 38 rows of the authors' table were worked out again from their printed values of \(V \Delta T_{sub}\).

| | Result | Stated by the authors |
|---|---|---|
| Mean absolute error | 9.5 % | |
| Mean error | +1.4 % | |
| Range | −30 to +31 % | |
| Within ±20 % | 92 % of rows | "nearly all" |

These are the data that the equations were fitted to, so this shows that they were entered correctly. Some printed values of \(V \Delta T_{sub}\) do not match the other columns of the same row. In one test the table gives 796 and the columns give 369.

## Validation

None. No separate data for the critical heat flux of an alcohol are held.

## References

<!-- references -->
