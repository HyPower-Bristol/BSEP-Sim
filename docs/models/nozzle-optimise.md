---
stage: nozzle
facts:
  Gives: The area ratio and length of the bell with the highest thrust at sea level inside a length, on the throat and chamber of the design
  features: [E06, E12]
  Known error: The gain agrees with the 2-D flow solver within 0.03 points on the demo engine
  Not covered: UNVALIDATED. No measured thrust is involved. Chemical losses, weight and altitude are left out
  Used in: "[Nozzle stage](../guide/nozzle.md), `bsep nozzle`"
  Code: "`bsep_sim/optimise/nozzle.py`, `bsep_sim/optimise/nozzle_cli.py`, `bsep_sim/server/nozzle_tasks.py`, tests in `tests/test_optimise_nozzle.py`"
---
# Bell for the highest thrust inside a length

Finds the bell that gives the most thrust at sea level when the engine may only be so long. The throat, the chamber and the chamber pressure stay as they are, so the mass flow stays as well.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

A longer nozzle loses less thrust to flow that leaves at an angle, so more length nearly always helps up to a point. The answer therefore needs a limit from you. That is the largest length from the injector face to the exit, or the height that you can print. No price for length is assumed.

```bash
bsep nozzle configs/demo_3kN_40bar.yaml --max-length 290
bsep nozzle configs/demo_3kN_40bar.yaml --max-length 290 --max-exit 55 --max-angle 45     # exit diameter and steepest wall as well
bsep nozzle configs/demo_3kN_40bar.yaml --max-length 290 --flow --engine --save longer.yaml
```

## Equations

The wall at each length and area ratio is the optimum bell of [Bell contours](nozzle-moc.md) [@rao1958exhaust]. Equation 1 gives its thrust coefficient at sea level.

\[
C_F = \lambda \, C_{F,m} + \left( \frac{p_e - p_a}{p_c} \right) \varepsilon - \Delta C_F \tag{1}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(\lambda\) | share of the exit momentum that points along the axis, from the characteristic net | none |
| \(C_{F,m}\) | momentum part of the ideal thrust coefficient, from equilibrium chemistry | none |
| \(p_e, p_a, p_c\) | pressure at the exit, of the air and in the chamber | Pa |
| \(\varepsilon\) | exit area over throat area | none |
| \(\Delta C_F\) | loss to the boundary layer, from [Delivered Isp losses](nozzle-losses.md) | none |

The starting nozzle is rated in the same way along its own wall.

## Search

| Step | What happens |
|---|---|
| Lengths | six lengths up to the limit, then closer ones around the best when it lies inside the range |
| Area ratio | at each length, walked upwards until the thrust falls, then narrowed to 0.02 |
| Longest length of use | that of a bell with 1.2 times the area ratio at which the exit pressure equals the air pressure. Beyond that area ratio the ideal thrust falls and friction rises |

## Limits

| Limit | Default |
|---|---|
| Length | `limits.length.max` of the design. Needed |
| Exit diameter | `limits.exit_diameter.max` of the design, if there is one |
| Steepest wall, in degrees to the axis, at any point behind the throat | 45, the overhang limit of the print check for an engine printed along its axis |
| Exit pressure over the separation pressure | 1.26 |
| Shape | 0.6 to 1.2 times the length of a 15° cone, the range of a design file |

The separation pressure is that of Schmucker. The margin of 1.26 is one plus its average error on bells that were held out, see [Separation](nozzle-separation.md). A limit that you did not give reads NOT CHECKED in the result. The result says which limit decides the length and the area ratio.

The search covers area ratios from 1.6 to 60. When the answer lies at an end of that range, or at the shortest shape, the result says so and a check reads NOT CHECKED, because a better bell may lie outside. When the separation of a bell cannot be checked, as at a very low ambient pressure, the bell is left out and the result gives the number of them.

In the app, **Use this bell** asks first when a check of the bell has failed, and names the check.

Every result also carries the print check of the cooling channels on the chosen wall. It measures the real channel in 3-D and compares overhang, rib, channel width, liner and closeout with the limits of the software.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Hot wall temperature of the starting design, held beyond its exit | friction of a longer bell is approximate. A design without cooling has no wall temperature, so friction reads NOT CHECKED |
| Chemical losses are left out | they are smaller in a longer nozzle |
| Sea level only | an engine that climbs wants a larger area ratio, see [Vehicle and flight](flight.md) |
| Length counts from the injector face to the exit | take the flange and the injector off the printed height yourself |
| Throat wall radii of the design | walls read from a file are refused |

## Use in the software

`--flow` puts both nozzles through the [2-D nozzle flow](fast-cfd.md) on two meshes. The gain passes when it is larger than the change between the meshes. The separation margin is then worked out again from the wall pressure of that solver. Without `--flow` both checks read NOT CHECKED. `--engine` analyses both designs with their cooling and lists what else changes. `--save` writes the design with the chosen bell.

In the app the card is **Bell inside a length**, on the branch of the same name under **Chamber and contour** on the [Nozzle stage](../guide/nozzle.md). It draws both contours, the thrust at each length and, after the check in the flow solver, the wall pressure of both nozzles. **Use this bell** puts the result into the design.

The server task `nozzle_optimise` takes `max_length` and `max_exit` in metres, `max_angle` in degrees, `margin`, `flow` and `engine`.

## Verification

### Demo engine

The demo engine is 259.8 mm long with an area ratio of 6. Results are in `data/verification/nozzle_optimise/`.

| | Start | Limit 259.8 mm | Limit 290 mm |
|---|---:|---:|---:|
| Length, mm | 259.8 | 259.8 | 276.6 |
| Area ratio | 6.00 | 4.64 | 5.37 |
| Exit diameter, mm | 61.8 | 54.3 | 58.4 |
| Divergence efficiency λ | 0.9860 | 0.9945 | 0.9980 |
| Thrust lost to friction | 0.93 % | 0.98 % | 1.18 % |
| Gain in thrust | | +0.69 % | +1.02 % |
| Gain in the 2-D flow solver, less friction | | +0.69 % | +1.03 % |
| Change between its meshes | | 0.09 % | 0.09 % |
| Highest hot-wall temperature, K | 1163 | 1163 | 1154 |
| Pressure drop of the jacket | | −1.5 % | +4.7 % |

At its own length the engine gains by a smaller exit. The shorter, wider bell of the start loses more to angled flow than it gains from its area. The length limit decides there. At 290 mm the best length is inside the limit, and the bell is as long as a design file allows for its area ratio.

### By hand

The ideal thrust coefficient of a gas with one ratio of heat capacities (1.236) gives the exit pressure and \(C_{F,m}\) from the area ratio alone.

| | Start | Limit 259.8 mm | Gain |
|---|---:|---:|---:|
| \(p_e / p_c\) | 0.02288 | 0.03278 | |
| \(C_{F,m}\) | 1.5205 | 1.4685 | |
| By hand, λ from the net | 1.4845 | 1.4950 | +0.71 % |
| Software, before friction | 1.4812 | 1.4922 | +0.74 % |
| By hand, λ from the two wall angles | 1.4860 | 1.4908 | +0.33 % |

The last row uses the textbook factor \((1 + \cos((\alpha + \theta_e)/2))/2\), with α the angle of the line from throat to exit. It lines up with neither the net nor the 2-D flow solver, which gives +0.75 %. The factor knows two angles and nothing of the wall between them, so it cannot tell a parabola from an optimum bell. It gives half of the gain.

The area ratio at which the exit pressure equals the air pressure is 5.52. By hand it is 5.58. With length to spare the best area ratio is 5.4, a little below, because friction rises with area.

### Search

On a made-up thrust formula that costs nothing, the search was compared with trying 25,600 bells for eleven sets of limits. It came within 0.04 % of the best thrust each time. A wider limit never gives less thrust.

[OpenFOAM](../verification/bell-cfd.md) gives the bell for 290 mm a gain of 1.31 % before friction, against 1.30 % from the 2-D nozzle flow.

## Validation

None. No nozzle of this size with a measured thrust at two lengths is in the software.

## References

<!-- references -->
