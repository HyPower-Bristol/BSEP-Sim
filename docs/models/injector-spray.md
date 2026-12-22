---
stage: injector
facts:
  Predicts: Speed and momentum of the propellant jets, their ratios, and the angle of the spray
  features: [I13]
  Known error: "Exit cone angle within 1 to 7° of measurements on water. Speeds follow the discharge coefficient, which is 6 to 27 % too high"
  Not covered: UNVALIDATED for the combined angle of two sheets, and for every jet speed
  Used in: "[Injector stage](../guide/injector.md), `bsep injector`"
  Code: "`bsep_sim/injector/spray.py`, tests in `tests/test_injector_spray.py`"
moved:
  assumptions-and-valid-range: [ranges-and-flags]
  verification: [checks]
---
# Jets and spray angle

Once an injector has a size, its jets have a speed and a direction. These decide how the propellants meet. The ratios on this page are the numbers that designs are usually compared by.

## Equations

A plain hole gives a jet with the mean speed

\[
V = \frac{\dot m}{\rho A} \tag{1}
\]

The two propellants are compared by three ratios [@huzel1971design].

\[
R = \frac{(\dot m V)_{ox}}{(\dot m V)_{fuel}}, \qquad R_x = \frac{(\dot m V_x)_{ox}}{(\dot m V_x)_{fuel}}, \qquad J = \frac{(\rho V^2)_{fuel}}{(\rho V^2)_{ox}} \tag{2}
\]

A swirl element leaves a hollow sheet. Its speed along the axis and its half angle are [@yoon2018swirl]

\[
V_x = \frac{\dot m}{\rho \, \varphi_e \, \pi R_n^2}, \qquad \tan \alpha = \frac{\sqrt 2 \, A \, \varphi_e}{\sqrt{2 - \varphi_e}}, \qquad \varphi_e = \frac{\varphi}{\sqrt{3 - 2 \varphi}} \tag{3}
\]

Where two streams join, the angle of the result follows from their momentum.

\[
\tan \beta = \frac{\sum \dot m V_r}{\sum \dot m V_x} \tag{4}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(V, V_x, V_r\) | speed of the jet, along the axis and outwards | m/s |
| \(\dot m, \rho, A\) | flow, density, hole area | kg/s, kg/m³, m² |
| \(R, R_x\) | momentum ratio, and the same with the speed along the axis | none |
| \(J\) | momentum flux ratio | none |
| \(\varphi, \varphi_e\) | share of the nozzle filled with liquid, inside and at the exit | none |
| \(A\) in Eq. (3) | geometric characteristic of the [swirler](injector-swirl.md) | none |
| \(R_n\) | nozzle radius | m |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| The two sheets merge completely | the combined angle is a guess where they only touch |
| Eq. (3) does not conserve energy | the speed can come out up to 3.5 % above the most that the pressure drop allows. Anything above that is marked |
| Liquid | a fuel below 200 kg/m³ is marked, because Eq. (1) then fails |
| Nitrous oxide enters as a liquid | it boils in the hole, so the real jet is faster |
| No break-up of plain jets | no angle is given for them |

## Use in the software

`bsep injector` and the Injector stage print a table with the speed and momentum of each side, the three ratios and the cone angles. Two angles are given for a swirl element. The exit angle is the cone you see. The free-surface angle is the one used to size the element, and it is 18 to 36° wider than measured.

## Verification

| Check | Printed or by hand | Software |
|---|---:|---:|
| Momentum ratio of engine A-1 in [@huzel1971design], from 121 and 144 ft/s | 1.97 | 1.97 |
| Engine A-2 | 0.594 | 0.594 |
| Speed around the axis of a swirl sheet, from the momentum of the inlets | equal | equal to rounding |

## Validation

Only the cone angle has been compared, on the [swirl element page](injector-swirl.md#spray-angle). No jet speed or momentum ratio from a test is held.

## References

<!-- references -->
