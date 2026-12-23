---
stage: structure
facts:
  Predicts: Whether the hot wall gets thinner from fire to fire, with three laws for how the metal hardens
  features: [S04]
  Known error: Not known. No measured thinning of an IN718 chamber is held
  Not covered: UNVALIDATED. Published constants of the nonlinear law exist here at 922 K only, so on a wall heated from cold it is an illustration
  Used in: "`bsep ratchet`, and `cyclic.Material(hardening='chab')` in Python"
  Code: "`bsep_sim/structures/ratchet.py`, `bsep_sim/structures/cyclic.py`, tests in `tests/test_structures_ratchet.py`"
---
# Ratcheting with nonlinear hardening

A wall that yields in every fire can move a little in the same direction each time. The middle of the wall between two ribs then bulges and gets thinner until it tears. Copper chambers failed that way in tests. How much it moves depends on how the metal hardens, and simple laws give both extremes.

| Law | Behaviour under repeated loading |
|---|---|
| Perfectly plastic | ratchets too much, because the metal never gets stronger |
| Linear kinematic | stops after a few cycles, because the resistance grows without a limit |
| Nonlinear kinematic (Chaboche) | keeps ratcheting slowly, because the resistance has a limit |

## Equations

The metal yields when the stress is further than \(k\) from a centre \(X\), which moves with the plastic strain \(\varepsilon_p\) ([@abdelkader1988modeling], Eq. 11 without recovery).

\[
\sqrt{\tfrac{3}{2}} \, | s - X | = k, \qquad dX = \tfrac{2}{3} \, c a \, d\varepsilon_p - c X \, dp \tag{1}
\]

Here \(s\) is the deviatoric stress and \(p\) the summed plastic strain. The centre can move by \(a\) at most. Under a stress that swings between \(\sigma_{min}\) and \(\sigma_{max}\) in one direction, the strain gained in each cycle is

\[
\delta = \frac{1}{c} \ln \frac{a^2 - (\sigma_{min} + k)^2}{a^2 - (\sigma_{max} - k)^2} \tag{2}
\]

which is zero when the mean stress is zero.

The constants of IN718 at 1200 °F (922 K) are those of Table 3 of the report.

| Constant | Value |
|---|---|
| \(a\) | 30 ksi, 207 MPa |
| \(c\) | 350 |
| \(k\) | \(q + K \dot\varepsilon^{1/n}\) with \(q\) = 50 ksi, \(K\) = 155 ksi s\(^{1/n}\), \(n\) = 5.1. At 0.001 per second it is 621 MPa |

| Symbol | Meaning | Unit |
|---|---|---|
| \(k\) | elastic limit of the softened metal at a strain rate | Pa |
| \(a, c\) | limit of the back stress and how quickly it is reached | Pa, none |
| \(\dot\varepsilon\) | strain rate | 1/s |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Constants at 922 K only | a wall that goes from ambient to above 922 K reads NOT CHECKED. The other two laws use the strength tables of the wall |
| No `burn_time` in the design | shown for fires of 5 s, and the result reads NOT CHECKED |
| One back stress | ratcheting is on the high side after many cycles |
| The strain rate enters as one number, 0.001 per second | a rate ten times higher raises \(k\) from 621 to 778 MPa |
| Softening over the first cycles and recovery with time are left out | the constants are those of the softened metal. At the rate of a fire recovery lowers the limit of the back stress by 6 % |
| The section of the wall is straight and flat | as for the [other cyclic runs](../verification/cyclic-fea.md) |

## Use in the software

```bash
bsep ratchet configs/demo_3kN_40bar.yaml --fires 4
```

It takes the hottest station, warms and cools the section for every fire and prints how much thinner the wall is at the middle of the channel, for each law. The run takes about ten seconds for each law and three fires.

Other constants go in through Python.

```python
from bsep_sim.structures import cyclic, ratchet

mat = cyclic.Material("chab", chaboche=ratchet.in718(rate=1e-3))
mat.covers(900.0, 930.0)
```

## Verification

| Check | Result |
|---|---|
| Strength of IN718 at two slow strain rates from the constants above, against the values printed in Table 4 of the report | 131.2 against 130.2 ksi, 143.9 against 146.2 ksi |
| Strain gained in each cycle, one point of metal against Eq. (2) | 0.4 % when the step is carried on to zero |
| Tangent of the stress update against finite differences | within 2 parts in 10,000 of the modulus |
| \(c\) towards zero at the same \(c a\) against the linear law | same |
| Plate under steady tension and a thermal cycle, X = 0.6 and Y = 2.4 on the Bree diagram, strain gained in each cycle over the yield strain | 0.62 perfectly plastic, 0.03 with a back stress of 0.24 of the yield strength |

## Validation

None for a wall.

## References

<!-- references -->
