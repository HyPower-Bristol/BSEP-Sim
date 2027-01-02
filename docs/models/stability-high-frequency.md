---
stage: injector
facts:
  Predicts: Which acoustic modes of the chamber the combustion could drive, and what cavities and baffles do about it
  features: [E25]
  Known error: Limits 0.78 to 1.30 times those published
  Not covered: UNVALIDATED for LOx and IPA. A large disturbance, drop drag and combined modes are left out
  Used in: "High-frequency screen on the [Injector stage](../guide/injector.md), `bsep injector`"
  Code: "`bsep_sim/stability/high_frequency.py`, tests in `tests/test_stability_high_frequency.py`"
moved:
  verification: [checks, hand-check]
  assumptions-and-valid-range: [limits]
---
# High-frequency stability

A chamber rings like an organ pipe. If the combustion answers the pressure at the right moment, the ringing grows and can destroy an engine within milliseconds. This screen compares how strongly the combustion answers with how much each [mode of the chamber](stability.md) needs. It ranks designs. Only a test can show that an engine is stable.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="the-model"></a>
## Equations

The burning rate answers a pressure oscillation with a strength \(n\) and a delay \(\tau\) [@harrje1972liquid].

\[
\frac{\dot m'}{\dot m} = n \left( 1 - e^{-i \omega \tau} \right) \frac{p'}{p} \tag{1}
\]

It answers most at the frequency \(1 / (2 \tau)\). The chamber needs a certain answer to keep a mode going, which depends on the Mach number in it and on how the nozzle reflects sound. Setting the two equal gives the least \(n\) for each delay. A point above that curve grows.

The flow through the injector also moves with the pressure.

\[
\left| \frac{\dot m'_{inj}}{\dot m_{inj}} \right| = \frac{p' / p_c}{\left| 2 \Delta p / p_c + i \omega \rho v l / p_c \right|} \tag{2}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(n, \tau\) | strength and delay of the combustion | none, s |
| \(\omega\) | angular frequency of the mode | rad/s |
| \(p', p_c\) | oscillating and mean chamber pressure | Pa |
| \(\Delta p\) | pressure drop of the injector | Pa |
| \(\rho, v, l\) | density, speed and length of a jet in its hole | kg/m³, m/s, m |

### Strength and delay of your injector

They come from fires that found the limit, collected in [@harrje1972liquid]. \(M\) is the Mach number in the chamber. \(\beta\) is \((p_c / p_{crit})^{1/3}\) of the propellant that evaporates more slowly, and at most 1.

| Element | Delay | Strength |
|---|---|---|
| Coaxial | 0.076 ms × 0.9 / (\(M^{1/7} \beta\)) | 0.5 |
| Unlike impinging | 0.165 ms × (hole in inches)\(^{1/2}\) / (\(M^{1/3} \beta\)) | from a chart, 2.1 to 0.59 |
| Like impinging, showerhead | from a chart | the same chart |
| Simplex swirl, pintle | no published value | no published value |

The source gives them an uncertainty of up to 50 %. If you have your own, enter `injector.high_frequency.n` and `tau`.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Small oscillations | a hard start or a bomb may set off a mode that this screen calls stable |
| All combustion at the injector face | the modes are driven hardest there, which is on the safe side |
| No damping by drops | also on the safe side |
| \(n\) and \(\tau\) from other engines | mostly LOx and hydrogen without swirl. An element with LOx in the middle and IPA outside lies beyond them, and a note says so |
| Modes up to 3T, 1R and 2L | higher ones are not looked at |

## Use in the software

`bsep injector` and the Injector stage show each mode with a verdict.

| Verdict | Meaning |
|---|---|
| grows | the point lies above the curve |
| may grow | it does within ±50 % of \(n\) and \(\tau\), or the delay is longer than one period |
| decays | neither |

<figure markdown>
![Curves of the least strength against the delay for each mode, with the point of this injector](../img/app/injector-hf.webp)
<figcaption>The screen for the demo engine. A mode grows when the point of the injector lies above its curve.</figcaption>
</figure>

| Mode of the demo engine | Frequency | Least \(n\) | Verdict | With the cavity below |
|---|---:|---:|---|---|
| 1L, along the chamber | 2,952 Hz | 0.61 | may grow | may grow |
| 2L | 5,894 Hz | 0.80 | decays | decays |
| 1T, across the chamber | 10,372 Hz | 0.50 | may grow | decays |
| 2T | 17,129 Hz | 0.50 | may grow | may grow |
| 1R, in and out | 21,464 Hz | 0.51 | may grow | may grow |
| 3T | 23,526 Hz | 0.51 | may grow | may grow |

The speed of sound here is the CEA value times the c\* efficiency. The [chug screen](stability.md#acoustics) lists the modes with the CEA value alone, so its frequencies across the chamber are higher by 1 over the c\* efficiency.

The demo injector has \(n = 0.50\) and \(\tau = 0.101\) ms.

<a id="acoustic-cavities"></a>
### Cavities

Small chambers around the injector face take energy out of a mode. They work best when their depth is a quarter of a wavelength, 13.1 mm for the 1T mode of the demo engine.

```yaml
injector:
  high_frequency:
    cavity: {area_fraction: 0.15, depth: 13.0e-3}
    baffle: {blades: 3, length: 15.0e-3}
```

`area_fraction` is the open area over the area of the face. The gas in a cavity is colder than in the chamber. Unless you give `sound_speed`, half the value of the chamber is used. The damping follows from the mass of gas in the opening, the stiffness of the gas behind it and a resistance [NASA SP-8113](../sources/injector/19750020175.md).

<a id="baffles"></a>
### Baffles

No theory for the damping of blades was found, so only published rules are checked.

| Rule | Source |
|---|---|
| Length 0.2 to 0.3 of the chamber diameter | [@harrje1972liquid] |
| The number of blades does not divide the order of the mode | the same |
| A ring against the radial mode | the same |
| Compartments no wider than 5 blade lengths | [NASA SP-8113](../sources/injector/19750020175.md) |
| Diameter in inches over the number of blades less 2 is at most 5 | the same |

Three blades of 15 mm pass on the demo engine except for the 3T mode, whose order they divide, and the radial mode, which needs a ring.

## Verification

- An independent integration of the full equations agrees within 1.5 % near the limit and 8 % far from it.
- **By hand.** For the 1L mode with a short nozzle the least \(n\) is \((3 \gamma - 1) / (4 \gamma)\), which is 0.542 for \(\gamma = 1.2\).
- With \(\Delta p / p_c = 0.2\) and no length, Eq. (2) gives \(1 / (2 \times 0.2) = 2.5\).

## Validation

**Published limits.** The source prints neither \(\gamma\) nor the shape of the throat. Values of 1.2 and a throat rounding of two throat radii were assumed.

| Case | Mode | Least \(n\), published | Software |
|---|---|---:|---:|
| Short nozzle, two speeds | 1L | 0.45 and 0.42 | 0.54 and 0.55 |
| Chamber of 16 in | 1T | 0.63 | 0.53 |
| The same | 2T | 0.63 | 0.49 |
| The same | 1R | 0.63 | 0.49 |
| The same | 3T | 0.62 | 0.49 |
| The same | 1L | 1.52 | 1.19 |

**Fires with cavities.** 27 bomb tests of the lunar ascent engine are published in [NASA SP-8113](../sources/injector/19750020175.md). A stable test got more damping than an unstable one in 87 to 89 % of the pairs. The two groups overlap, so no value of the damping separates them. The best depth comes out deeper than published, and the reason was not found.

## References

<!-- references -->
