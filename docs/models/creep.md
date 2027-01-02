---
stage: structure
facts:
  Predicts: The share of its rupture life that the hot face uses in the fires asked for
  features: [S12]
  Known error: The IN718 relation gave lives 0.08 to 0.69 of four measured ruptures it was not fitted to, so it errs on the safe side
  Not covered: UNVALIDATED for a chamber. Printed metal and liners without rupture tests read NOT CHECKED
  Used in: "[Structure stage](../guide/structure.md), `bsep checks`"
  Code: "`bsep_sim/structures/rupture.py`, `bsep_sim/structures/creep.py`, tests in `tests/test_structures_checks.py`"
---
# Creep rupture in short fires

How much of its rupture life the hot face uses in the needed fires, the larger of `structures.n_fires` and `required_cycles`, of `structures.burn_time` seconds at the steady wall temperature. The stress is held at yield, which is an upper bound: thermal stress relaxes within a fire.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="the-relations"></a>
## The relations

| Liner | Relation | Tests |
|---|---|---|
| IN718 | Larson-Miller, P = T (20 + log₁₀ t), second order in log σ | 31 sheet tests [@wilson1972notch], 811 to 1033 K, 138 to 1000 MPa |
| NARloy-Z | Larson-Miller, C = 20, first order in log σ | 5 tests in air [@walter1998creep], 755 to 977 K, 6.9 to 62 MPa |
| GRCop-84 extruded, GRCop-84 HIPed powder | printed isotherms at 773, 923 and 1073 K, log t linear in 1/T between them | the source's own regressions [@ellis2001grcop], 16 to 148 MPa |
| every other liner | none | NOT CHECKED |

T is in K and t in h. Seconds at the wall temperature stand for hours at a lower one through the parameter: 15 s at 1163 K has the P of 114 h at 929 K.

For IN718 the tests of [@chen2021creep718] give a second life ([survival page](structures-survival.md)), and the shorter of the two counts.

A pass needs all of this: `n_fires` and `burn_time` given, an unprinted liner, a stress no higher than tested, the temperature between the coolest and the hottest test at every station, and a life used below 1 after it is multiplied by the spread of the tests. The spread is two standard deviations of the IN718 fit, a factor of 12 on life. It is 10 for GRCop-84, the farthest points of the source's figure from its line, and 3 for NARloy-Z, whose coated and uncoated specimens differ by up to 2.7. Outside the tests the number is shown and the result reads NOT CHECKED.

The share shown is the highest along the wall. That is not always at the hottest station, because the stress is held at yield and a cooler station carries a higher one. On the demo engine the highest share is 5.8 %.

## Test against ruptures not used in the fit

| Chen et al. 2021, IN718 disc | Measured, h | Relation, h | Ratio |
|---|---|---|---|
| 1073 K, 150 MPa | 69.6 | 48.3 | 0.69 |
| 1073 K, 100 MPa | 172.5 | 48.3 | 0.28 |
| 1123 K, 100 MPa | 24.1 | 5.2 | 0.22 |
| 1173 K, 75 MPa | 8.3 | 0.69 | 0.08 |

All four lives are too short, so the error is on the safe side. Only the first stress lies inside the fitted range. Below 138 MPa the life at 138 MPa is used, which accounts for most of the difference in the other three.

## Hand check

GRCop-84 as-HIPed at 773 K and 80 MPa: 10^(21.34 − 10.49 × log₁₀ 80) = 10^1.377 = 23.8 h. Fifteen seconds use 15 / 3600 / 23.8 = 1.75e-4 of it.

## Limits

- Rupture only. Creep strain and the thinning of the wall are not covered by these tests.
- Constant stress and temperature. Start and stop are not added.
- Tests in air or vacuum. Oxygen or fuel-rich gas at the hot face is not covered.

## References

<!-- references -->
