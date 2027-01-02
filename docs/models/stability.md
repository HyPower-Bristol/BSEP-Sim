---
stage: injector
facts:
  Predicts: Whether the injector pressure drop is high enough to prevent chug, and the frequencies at which the chamber can ring
  features: [I07, I08]
  Known error: Measured chamber frequencies were 3 to 21 % below the prediction. No chug boundary has been tested
  Not covered: UNVALIDATED for chug with LOx and IPA. Whether a chamber mode could grow is on [its own page](stability-high-frequency.md)
  Used in: "[Injector stage](../guide/injector.md#stability), `bsep injector`"
  Code: "`bsep_sim/stability/chug.py`, `bsep_sim/stability/acoustics.py`, tests in `tests/test_stability_chug.py` and `test_stability_acoustics.py`"
---
# Combustion stability

Two kinds of oscillation are screened here. **Chug** is slow, from tens to a few hundred hertz. The chamber pressure rises, the injector passes less, and a moment later the pressure falls. **Acoustic modes** are fast. The gas rings like the air in a pipe.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="chug-wenzel-szuch-double-dead-time-model"></a>
## Chug

### Equations

The model of [@szuch1965analysis] has a chamber that fills and empties, and a delay between injection and burning.

\[
0 = 1 + \frac{e^{-s \sigma_m}}{\theta_g s + 1} \left[ A_o e^{-s \sigma_{vo}} + B_f e^{-s \sigma_{vf}} \right] \tag{1}
\]

\[
A_o = \frac{a}{\Delta p_o / p_c} \left[ \frac{R}{R+1} + \nu \right], \qquad B_f = \frac{b}{\Delta p_f / p_c} \left[ \frac{1}{R+1} - \nu \right] \tag{2}
\]

\[
\nu = \frac{d \ln c^*}{d \ln R}, \qquad \theta_g = \frac{L^*}{\Gamma^2 c^*} \tag{3}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(A_o, B_f\) | gain of the LOx and fuel sides. Their sum is the chug gain sum of the app | none | Eq. (2) |
| \(\sigma_m, \sigma_{vo}, \sigma_{vf}\) | delays for mixing and for the LOx and fuel to evaporate | s | not held for LOx and IPA |
| \(\theta_g\) | time the gas stays in the chamber | s | \(L^*\) and CEA |
| \(R\) | mixture ratio | none | design |
| \(a, b\) | exponent of flow against pressure drop, 0.5 for a fixed hole | none | |
| \(\Delta p/p_c\) | injector pressure drop over chamber pressure | none | design |

**Stable for any delay.** If \(|A_o| + |B_f| < 1\), Eq. (1) has no growing solution whatever the delays are. With the same \(\Delta p/p_c = x\) on both sides the sum is \(1/(2x)\), so \(x\) of 0.5 or more is always safe.

**Stable below a critical delay.** With one delay \(\tau\) for both sides and \(K = A_o + B_f\) above 1, the engine is stable for \(\tau\) below \(\tau_{crit}\), where

\[
\omega \tau_{crit} + \arctan(\omega \theta_g) = \pi, \qquad K = \sqrt{1 + \omega^2 \theta_g^2} \tag{4}
\]

The source prints a minus sign on \(\nu\) in \(A_o\), which contradicts its own derivation. The sign above was confirmed numerically.

### What it says

| \(\Delta p/p_c\), both sides | \(K\) | Longest stable delay over \(\theta_g\) |
|---:|---:|---:|
| 0.10 | 5.0 | 0.36 |
| 0.15 | 3.3 | 0.59 |
| 0.20 | 2.5 | 0.87 |
| 0.30 | 1.7 | 1.66 |
| 0.50 and above | 1 or less | any delay |

The table holds for any propellants as long as both sides have the same pressure drop.

At the usual 0.2 the answer hangs on the delay. The demo engine has \(\theta_g\) of about 1.7 ms, so it is stable if its delay is shorter than about 1.5 ms.

| Published delay | Value | Longest stable at \(\Delta p/p_c = 0.2\) in the demo engine |
|---|---:|---|
| LOx and ethanol, unlike doublet, 21 to 41 bar | 0.11 to 0.25 ms | stable |
| Supercritical coaxial elements, 69 to 172 bar | 0.86 to 2.5 ms | from stable to unstable |
| LOx and RP-1, Fastrac, estimated. The report also prints values ten times larger | 3.0 to 3.6 ms | unstable |

These come from [SP-194](../sources/injector/19720026079.md) and the [Fastrac report](../sources/injector/20020050537.md). None is for IPA or a swirl element. The row of a fire prediction reads as follows.

| Gain sum and delay | Row | Overall |
|---|---|---|
| 1 or below | OK, for any delay | may pass |
| Above 1, stable for a delay of the same propellants and injector type (LOx with neat ethanol, unlike doublets) | OK | may pass |
| Above 1, stable for a delay of other propellants or another injector | UNVALIDATED, with the delay and where it was measured | unvalidated, which is no pass |
| Above 1, unstable for the held delay | FAIL | fail |
| Above 1, chamber pressure outside 21 to 41 bar | UNVALIDATED | unvalidated, which is no pass |
| No injector flow area | NOT CHECKED | unvalidated, which is no pass |

### Assumptions

| Assumption | Consequence |
|---|---|
| The feed system is stiff | an oscillation of the lines and tanks is not covered |
| Fixed holes | |
| One delay for each step | real drops burn over a range of times |

<a id="acoustics"></a>
## Acoustic modes

### Equation

For a closed cylinder filled with even gas [@harrje1972liquid],

\[
f = \frac{c}{2\pi} \sqrt{ \left( \frac{\alpha_{mn}}{R} \right)^2 + \left( \frac{q \pi}{L} \right)^2 } \tag{5}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(f\) | frequency | Hz | result |
| \(c\) | speed of sound in the chamber | m/s | CEA |
| \(R\), \(L\) | chamber radius and effective length | m | contour |
| \(\alpha_{mn}\) | 0 for modes along the chamber, 1.8412 for the first tangential, 3.0542 for the second, 3.8317 for the first radial | none | roots of the Bessel function |
| \(q\) | number of half waves along the chamber | none | |

The gas is taken as fully burnt from the injector on. It is cooler near the injector in reality, which lowers the frequency. The effect of the convergent is left to the length you choose.

For an engine the app lists the modes of the [high-frequency screen](stability-high-frequency.md) on both stability pages. They take the sound speed that the c* efficiency leaves, \(c = \eta_{c^*} c_{CEA}\), and solve the converging part with the cylinder, so the first longitudinal mode is not the one of a closed cylinder. Equation (5) with the full length is used only for a chamber without a cylindrical part. Until alpha 2 the chug page used Eq. (5) with the ideal sound speed and read higher than the other page.

## Verification

- The closed form of Eq. (4) agrees with counting the growing solutions of Eq. (1) on a Nyquist curve.
- The gains of Eq. (2) agree with a numerical derivative of the chamber balance.
- The roots in Eq. (5) agree with tables.

## Validation

<a id="e4-measured-dppc-104-228"></a>
### Chug

No test near the boundary is held. Engine 4 fired with \(\Delta p/p_c\) of 1.04 to 2.28, where Eq. (1) is stable for any delay, and it did not chug. An engine that stiff cannot test the boundary.

### Acoustic frequencies

| Chamber | Mode | Predicted | Measured | Measured over predicted |
|---|---|---:|---:|---:|
| Oxygen gas and RP-1, 298 mm long | first longitudinal | 2,016 Hz | 1,950 Hz | 0.97 |
| | second longitudinal | 4,033 Hz | 3,800 Hz | 0.94 |
| 28 swirl elements, LOx and methane | first longitudinal | 1,215 Hz | 1,100 Hz | 0.91 |
| | first tangential | 5,081 Hz | 4,000 Hz, a broad peak | 0.79 |
| 40 swirl elements, LOx and methane | first tangential | 5,081 Hz | 4,500 Hz | 0.89 |

Take the prediction as an upper limit and look for a peak up to 20 % below it. A line at 3.3 kHz on Engine 4 matches the first longitudinal mode of its chamber and also the pipe resonance of its LOx post, so it is not counted.

<a id="open-issues"></a>
## What is missing

- A delay for LOx and IPA
- The feed system
- A test of the [fast-mode screen](stability-high-frequency.md) on LOx and IPA

## References

<!-- references -->
