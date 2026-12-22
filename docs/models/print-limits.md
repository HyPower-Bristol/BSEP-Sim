---
stage: cooling
no_source: "it compares the channels with the user's own limits"
facts:
  Gives: The thinnest rib, liner, channel and closeout and the shallowest roof of the cooling channels, and channels that meet the limits
  features: [C05, H07]
  Command line: "`bsep print-limits`"
  Known error: Agrees with hand values at the throat and in the barrel. The drawn width behind the throat within 1.2 %
  Not covered: UNVALIDATED against printed parts. Warping, powder removal along the whole channel, and where a channel divides in two
  Used in: "[Cooling stage](../guide/cooling.md), Print limits. [Make stage](../guide/make.md). Every study. Config `limits`, `limits_profile`"
  Code: "`bsep_sim/engine/print_limits.py`, `bsep_sim/geometry/printcheck.py`, tests in `tests/test_print_limits.py`"
---
# Print limits of the channels

A cooling channel can be good on paper and impossible to print. The limits are part of the design, and every function that chooses channels keeps to them.

```bash
bsep print-limits configs/demo_3kN_40bar.yaml --profile lpbf_in718
bsep print-limits design.yaml --fit -o fitted.yaml
```

The command exits with 3 when a limit is not met. In the app, use **Print limits** on the Cooling page.

| Limit | In the design file | Typical, `lpbf_in718` |
|---|---|---|
| Rib between channels, and at the roof tip | `limits.rib_min.min` | 0.8 mm |
| Liner thickness | `limits.liner_min.min` | 0.8 mm |
| Smallest channel dimension | `limits.channel_min.min` | 1.0 mm |
| Channel roof from horizontal | `limits.roof_min.min` | 35° |
| Closeout thickness | `limits.closeout_min.min` | 0.8 mm |

Lengths in the file are in metres. The typical values are for a laser powder bed. Ask your printer for theirs. `limits_profile: lpbf_in718` puts all of them in a design, and a value under `limits` replaces one.

**A limit that the design does not hold is NOT CHECKED.** The command, the page and the summary of a study name it. None is filled in.

## Where they are used

- **Studies.** Every held limit is a constraint of every [study](optimise.md), also when the study file names none. A stricter limit in the study file stays. A looser one does not replace it.
- **What would fix it.** The range of each input ends where a print limit would be broken, and the text says so.
- **Fit the channels.** Liner, channel size and closeout are raised to their limit, the channel until the drawn one meets it. Then the roof is made steeper, then the channel count is lowered until the rib fits. An input that meets its limit is not changed. The wall temperature and the pressures of the new channels have to be calculated again.
- **Make stage.** It checks the result.

## Sections and the printed channel

The cooling march takes one wall slope and one helix angle at each station. The printed channel is a surface in three dimensions, and three effects make it worse than its sections:

- The helix angle grows with radius, $\tan\beta_o = \tan\beta \, (r + t + h)/(r + t)$, so the outer part of the roof is shallower.
- The wall curves at the throat, which turns the roof further and brings the channels closer.
- A surface at depth $s$ below a wall with the axial curvature $\kappa$ is shorter by $1 - s \kappa$. The channel runs at $\tan\beta_{true} = \tan\beta / (1 - s \kappa)$ there, and its width square to itself is $\cos\beta_{true} / \cos\beta$ of the configured one.

The rib, channel width, roof and closeout are therefore measured on that surface as well, and the lower value counts. The width is the shortest distance from side wall to side wall, averaged through the depth. A channel that is drawn too narrow leaves a thick rib, so the rib counts as if the channel had its configured width.

| Demo engine | Sections | Printed channel |
|---|---|---|
| Roof, 30° helix | 60.0° | 51.0° |
| Channel width, 30° helix | 1.21 mm | 1.16 mm |
| Rib | 1.83 mm | 1.73 mm |
| Roof, 45° helix | 45.0° | 35.5° |
| Rib, 45° helix | 1.49 mm | 1.30 mm |
| Channel width, 60° helix, 16 channels | 0.70 mm | 0.62 mm |

`roof_overhang_deg` shapes the roof from the sections. With a value of 45° at a helix of 60° the printed roof is 37°, so **Fit the channels** asks for more until the surface meets the limit.

## Checks

| Check | Reference | Result |
|---|---|---|
| Rib and channel width at the throat | pitch and helix by hand | same to 0.01 % |
| Roof in the barrel, 30° helix | helix at the outer side of the channel by hand | within 0.3° |
| Drawn width in the barrel | configured width | within 0.2 % |
| Drawn width 3.4 mm behind the throat, 30° and 60° helix | the formula above, curvature over 0.4 mm | within 1.2 % |
| Rib of a jacket with a return leg | pitch over all channels by hand | within 1 % |
| Designs of a study | each feasible one checked again on its own | all inside the limits |

## Limits

- The value at a single mesh step where a roof facet begins or ends is left out. The mesh step is 0.2 mm at the throat and 0.5 mm elsewhere.
- Where a channel divides in two, 1.5 mm on each side is not measured.
- The Make page draws the roof angle of the sections along the engine. The value of the printed channel is in the table beside it.
