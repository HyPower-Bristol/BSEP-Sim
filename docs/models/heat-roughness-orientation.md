---
stage: make
facts:
  Predicts: Roughness of each face of a printed cooling channel from its angle to the build direction, and the friction that follows
  features: [H07]
  Known error: Not known. Published values for the downward face differ by a factor of 3
  Not covered: UNVALIDATED. No printed channel of this size has been measured
  Used in: "Config `cooling.roughness_orientation`, off by default"
  Code: "`bsep_sim/heat/roughness_orientation.py`, tests in `tests/test_roughness_orientation.py`"
moved:
  assumptions-and-valid-range: [not-done]
---
# Channel roughness by print angle

A printed face that looks down is much rougher than one that stands upright, because its first layers melt onto loose powder. The normal input is one roughness for the whole channel. This option gives each face its own, so the pressure drop follows the print direction and the helix angle.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="what-it-does"></a>
<a id="face-angles"></a>
## Equations

The angle \(\xi\) of a face is measured between the build direction and the direction the face looks in, from metal to channel. It is 0° for a face that looks straight up, 90° for a vertical wall and 180° for a face that looks straight down. A 45° roof has 135°.

With the wall slope \(b\) and the helix angle \(h\), the build direction in the section across the channel has the parts

\[
U_c = \sin h \cos b, \qquad U_n = -\sin b \tag{1}
\]

for a nozzle printed upwards. \(U_n\) changes sign when it is printed downwards.

| Face | \(\cos \xi\) |
|---|---|
| Liner | \(U_n\) |
| Closeout | \(-U_n\) |
| Side wall | \(U_c\) |
| Roof, first side | \(-U_c \cos g_1 + U_n \sin g_1\) |
| Roof, second side | \(-U_c \cos g_2 - U_n \sin g_2\) |

\(g_1\) and \(g_2\) are the angles of the two sides of a pointed roof. The roughness of each face is read from a published curve. The mean around the channel, weighted by the length \(w_i\) of each face, is turned into a sand-grain height [@stimpson2016scaling] and used in the Colebrook equation.

\[
\frac{k_s}{D_h} = \max \left( 0, \; 18 \sum_i w_i \frac{Ra_i}{D_h} - 0.05 \right) \tag{2}
\]

## Data for the faces

<a id="sources"></a>

| Curve | Source | 45° | 90° | 135° |
|---|---|---:|---:|---:|
| `stimpson2016` | [@stimpson2016scaling], channels cut open, IN718 | 7.1 µm | 5.3 µm | 19.6 µm |
| `kasperovich2021_lsm_opt` | [@kasperovich2021effectb], flat outer faces, best settings | 6.8 µm | 7.2 µm | 47.5 µm |
| `kasperovich2021_lsm` | the same, first settings | 7.4 µm | 10.0 µm | 57.7 µm |
| `composite`, the default | Raeymaekers and Berfield 2025 up to 40°, then `stimpson2016` | 7.1 µm | 5.3 µm | 19.6 µm |

The composite curve runs from 17.5 µm at 0° through a peak of 33 µm at 5° down to 8.6 µm at 40°. The values were read from figures, to about 0.5 µm in the first source and 1 µm in the last.

The downward face is the uncertain one. The method behind the 19.6 µm cannot see into undercuts, so it is probably at the low end. Another team found 25 to 33 µm inside channels by X-ray.

<a id="conversion-to-ks"></a>
## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Eq. (2) was fitted for \(Ra/D_h\) of 0.0085 to 0.030 | a channel of 2 mm with a smooth wall lies below that, and its roughness effect becomes 0 |
| Channels in the data are 0.4 to 1.3 mm wide | |
| One roughness per face from 0 to 135° | flatter roofs take the value at 135°, with a warning |
| No effect on heat transfer | the wall temperature hardly moves. Real rough channels also cool better |
| Rounded corners take the value of the faces next to them | |

<a id="use"></a>
## Use in the software

```yaml
cooling:
- helix_deg: 30.0
  build: nozzle_up
  roughness_orientation:       # used in place of `ra`
    curve: composite
    mix: ra
    # points: [[45, 7.1e-6], [90, 5.3e-6], [135, 19.6e-6]]    # your own, in degrees and m
```

`mix` chooses how the faces are combined. `ra` averages the roughness as in Eq. (2), which matches how the formula was fitted. `ks` averages the sand-grain height and `f` the friction factor, and both are there to show the spread.

On the demo engine the faces lie at 55 to 125° to the build direction. The wall temperature does not change, because no credit is taken for better heat transfer.

| Roughness | Mean \(R_a\) of the faces | Jacket pressure drop | Spare fuel pressure |
|---|---:|---:|---:|
| One value, 10 µm | 10 µm | 7.37 bar | 15.1 bar |
| By face, `composite`, mix `ra` or `ks` | 8.2 to 10.5 µm | 6.76 bar | 15.7 bar |
| By face, `composite`, mix `f` | the same | 6.36 bar | 16.1 bar |
| By face, `kasperovich2021_lsm_opt` | 14.3 to 20.1 µm | 11.12 bar | 11.4 bar |

The two curves come from different printers, and they differ by more than 4 bar.

The start-up and test-mode calculations still use the single value of `ra`. If you can print a coupon with your roof angle, measure its roughness or its pressure drop and enter that.

<a id="hand-checks"></a>
## Verification

| Check | Result |
|---|---|
| The same roughness on every face | equal to the single-value option to 1 × 10⁻¹² |
| Angles against vectors in 3-D | agree for five cases of helix, slope and build direction |
| The three face values averaged for five coupons of the source | 0.8 to 0.9 % above the mean that the source prints |

The last check shows that the values were read correctly. Both numbers come from the same paper, so it does not test them.

## Validation

Eq. (2) was compared with measured water flow in 45 printed channels of 2.5 to 3 mm, from another process and alloy. The answer is open, and it is read as a fail. Eq. (2) was fitted to a surface roughness with the waviness taken out by a fit of unstated cut-off. The two nearest roughness values of the source give 1.43 and 1.14 times the measured pressure drop in the median of the 11 as-built channels, against a limit of 20 %. With the filtered value 6 of the 45 channels read below 0.8, down to 0.70, which is the unsafe side for the feed pressure. [Printed channels](../verification/printed-channel-friction.md) has the comparison. The roughness by print angle stays UNVALIDATED.

No pressure drop of a printed channel with known faces has been compared.

The curves are for laser powder bed IN718. Against walls by laser powder directed energy deposition they FAILED, with 0.22 to 0.83 times the measured roughness ([comparison](../verification/roughness-by-angle.md)). Give your own `points` for that process.

## References

<!-- references -->
