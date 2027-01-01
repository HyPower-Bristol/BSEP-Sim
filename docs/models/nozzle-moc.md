---
stage: nozzle
facts:
  Predicts: The shape of an optimum bell and of a truncated ideal bell for a given area ratio and length, and their divergence efficiency
  features: [E05, E06]
  Known error: The divergence efficiency agrees with the 2-D flow solver within 0.0005 for the optimum bell and 0.0008 for the ideal one
  Not covered: UNVALIDATED. No measured thrust or wall pressure of these bells is held
  Used in: "[Nozzle stage](../guide/nozzle.md). Config `chamber.divergent`"
  Code: "`bsep_sim/geometry/rao.py`, `bsep_sim/geometry/moc.py`, `bsep_sim/geometry/bell_angles.py`, tests in `tests/test_geometry_rao.py` and `tests/test_geometry_moc.py`"
---
# Bell contours

`chamber.divergent` picks the shape of the bell. All of them have the same area ratio and the same length definition, `l_frac` times the length of a 15° cone.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

| Value | Bell | Wall angles |
|---|---|---|
| `toc` | the contour with the greatest thrust for its length and exit radius | solved |
| `tic` | an ideal nozzle cut at the bell length | solved |
| `parabola` | a parabola between two angles | given, or from [Rao's chart](#bell-angles) |
| `cone` | straight cone | `alpha_deg` |

An ideal nozzle turns the gas until it leaves straight and even. It is very long, and its last part adds almost no thrust. A truncated ideal contour is that nozzle cut to a useful length. The optimum contour turns harder at the throat and spreads what is left over its last wave in the way that costs the least thrust. The method of characteristics finds both shapes by following pressure waves through the supersonic gas.

<figure markdown>
![Characteristic nets of the cut ideal bell and of the optimum bell](../img/figures/bell-net.svg){.diagram}
<figcaption>Grey lines leave the throat arc, where the gas is turned outwards. Blue lines carry the turn back towards the axis. The app draws the same net over the nozzle section.</figcaption>
</figure>

## Equations

The gas is perfect, with one ratio of specific heats \(\gamma\), and there are no shocks. Along the two families of waves the flow angle \(\theta\) and the Prandtl-Meyer angle \(\nu\) change as follows [@anderson2003modern].

\[
C^+: \quad \frac{dr}{dx} = \tan(\theta + \mu), \qquad d(\theta - \nu) = -\frac{\sin \mu \, \sin \theta}{r \cos(\theta + \mu)} \, dx \tag{1}
\]

\[
C^-: \quad \frac{dr}{dx} = \tan(\theta - \mu), \qquad d(\theta + \nu) = +\frac{\sin \mu \, \sin \theta}{r \cos(\theta - \mu)} \, dx \tag{2}
\]

The divergence efficiency compares the thrust with that of a 1-D nozzle of the same flow and exit area.

\[
\lambda = \frac{F_{vac} - p_e A_e}{\dot m \, u_e} \tag{3}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(x\), \(r\) | position along and away from the axis | m |
| \(\theta\) | angle of the flow to the axis | rad |
| \(\mu\) | Mach angle, \(\arcsin(1/M)\) | rad |
| \(\nu\) | Prandtl-Meyer angle at the local Mach number | rad |
| \(F_{vac}\) | vacuum thrust, from the start line and the wall pressure | N |
| \(p_e\), \(u_e\), \(A_e\) | 1-D exit pressure and speed, and exit area | Pa, m/s, m² |

<a id="method"></a>
<a id="ideal-bell"></a>
## Ideal bell

1. **Start.** The net starts on the wave that leaves the wall at the throat. The flow on it is the transonic solution of [@kliegel1969transonic] for the upstream throat arc, with the coefficients checked in [the derivation](../sources/nozzle/transonic-series-derivation.md). It needs `r1_over_rt` of 0.6 or more. `moc_start: uniform` takes the flow as even and straight at Mach 1.01 instead, and works for any throat radius. A cooled engine with `r1_over_rt` under 0.667 also needs `gas_side.model: integral`, because the Bartz equation does not cover sharper throats. That is another model of the heat flow. On the demo engine it reads about 140 K less at the wall than Bartz for the same throat, so the lower temperature is no gain.
2. **Expansion.** The wall follows the throat arc. Waves are followed until the one from the end of the arc reaches the axis at the design Mach number.
3. **Turning.** From there on the wall is the path that the gas itself takes until it is straight.
4. **Cut.** The contour is cut at the bell length, a fraction of a 15° cone. The design Mach number is adjusted until the radius at the cut gives the area ratio you asked for.

Each point is found by a prediction and three corrections.

## Optimum bell

Rao's conditions hold along the last left-running characteristic, from a point D in the arc expansion to the lip E, with \(\theta\) the flow angle, \(\alpha\) the Mach angle, \(W\) the speed and \(y\) the radius ([@rao1958exhaust], Eqs. 12 and 13):

\[
\frac{W \cos(\theta - \alpha)}{\cos \alpha} = \text{constant}, \qquad y \, \rho \, W^2 \sin^2\theta \, \tan\alpha = \text{constant} \tag{4}
\]

The mass flow through D-E equals that between the wall and D (Eq. 19 of the paper).

A choice of D fixes both constants. The line is then drawn outwards until its mass flow is reached, which gives the lip. The two free choices, the end of the throat arc and the place of D, are solved for the wanted area ratio and length. The wall is the streamline from the end of the arc to E. Eq. 14 then gives the ambient pressure at which this exit radius is itself the best one for the length. It is reported with the result.

### Against Rao's own nozzles

Rao printed two nozzles for γ = 1.23, throat arcs 1.5 and 0.45 throat radii, in vacuum. He fixed the exit Mach number. Here only the area ratio and the length are given.

| | Nozzle A | Nozzle B |
|---|---|---|
| area ratio, length / throat radius | 19.36, 8.19 | 4.973, 2.94 |
| exit Mach, Rao / here | 3.50 / 3.497 | 2.60 / 2.601 |
| exit angle from his Eq. 16 / here | 13.22° / 13.26° | 17.63° / 17.69° |
| design ambient pressure / chamber pressure, Rao / here | 0 / −0.00002 | 0 / −0.0001 |
| largest difference in wall radius over his table | 0.012 | 0.006 |
| vacuum thrust coefficient, Rao / here / Euler solver | 1.7676 / 1.7422 / | 1.5829 / 1.5594 / 1.5585 |

His table prints a radius of 3.32 at x = 5.43 for nozzle A, between 3.16 and 3.95. That is a misprint for 3.62.

His thrust coefficients are about 1.5 percent higher than these. The contours agree, the thrust here closes between the wall and the control surface to 0.03 percent, and the [2-D Euler solver](fast-cfd.md) agrees with it to 0.06 percent, so the printed coefficients are taken to be the outliers. They were integrated by hand from a coarse net.

### Against the 2-D Euler solver

The demo engine's nozzle (area ratio 6, length 85 %) with γ = 1.2115, fine grid, `tools/validate_optimum_bell.py`, stored in `data/validation/optimum_bell_euler.csv`:

| Bell | λ, Euler | λ, MOC |
|---|---|---|
| optimum | 0.98624 | 0.98648 |
| parabola 24° / 9° (the demo engine's) | 0.98605 | |
| parabola with the chart angles | 0.98576 | |
| ideal, cut | 0.98571 | 0.98590 |

The independent solver ranks the optimum bell first. The whole spread is 0.0005 in λ, about 0.1 s of Isp, so at this size the shape matters little once the angles are sensible.

### The chart for parabolas

The efficiency chart used for parabolas ([@huzel1967design] Fig 4-12, [nozzle losses](nozzle-losses.md)) has one line for all area ratios at 85 and 100 % length. Against the 2-D Euler solver, on parabolas with the angles of Rao's chart (`data/validation/wall_flow_euler.csv`):

| Length | Area ratio | λ, chart | λ, Euler | Chart less Euler |
|---|---|---|---|---|
| 60 % | 10 | 0.9620 | 0.9618 | +0.0002 |
| 60 % | 20 | 0.9670 | 0.9691 | −0.0021 |
| 85 % | 6 | 0.9900 | 0.9865 | +0.0035 |
| 85 % | 20 | 0.9900 | 0.9924 | −0.0024 |
| 100 % | 8 | 0.9915 | 0.9944 | −0.0029 |
| 100 % | 15 | 0.9915 | 0.9956 | −0.0041 |

On the demo engine's own parabola the chart is 0.004 high. The result says this wherever the chart is used.

<a id="bell-angles"></a>

## Bell angles for a parabola

Leave `theta_n_deg` and `theta_e_deg` out and they are taken from Rao's chart ([@huzel1967design], Fig 4-14) for the area ratio and length in use. The chart covers area ratio 5 to 50 and length 60 to 100 %. Outside it the program stops and says so. It holds for throat arcs of 1.5 and 0.382 throat radii.

The five curves were traced by pixel at 14 area ratios (`bsep_sim/tables/nozzle/19710019929_Fig4-14_parabola_wall_angles_traced.csv`), read to about 0.2°. Values between are linear in the logarithm of the area ratio and in length.

The chart and the optimum bells solved here share no numbers. For γ = 1.25, area ratio 5 to 50 and length 70 to 100 %, the solved start angle is 0.7° below the chart on average and the exit angle 0.4° below, with a largest difference of 1.6° at area ratio 5. A parabola is not the exact contour, so its angles need not be the same.

## Boundary-layer allowance

The boundary layer pushes the core flow away from the wall by the displacement thickness \(\delta^*\), so a nozzle works at a smaller area ratio than it is drawn with. When the losses are worked out, the result gives \(\delta^*\) at the throat and exit and the effective area ratio

\[
\varepsilon' = \left( \frac{r_e - \delta^*_e / \cos \theta_e}{r_t - \delta^*_t} \right)^2 \tag{5}
\]

| Demo engine | |
|---|---|
| \(\delta^*\) at the throat, exit | 0.020 mm, 0.33 mm |
| area ratio, drawn and effective | 6.00, 5.89 |

`bsep export CONFIG --displacement`, or the export with the boundary-layer allowance in the app, moves the wall out by \(\delta^*\) measured normal to it. The core flow then sees the designed contour. The thickness is that of the [boundary-layer loss](nozzle-losses.md) ([@bartz1955approximate], turbulent from the injector face, no measured check on a LOx/IPA engine) and is **UNVALIDATED**. Printing tolerance is usually larger than the throat value.

Checks: a cone with a given displacement is moved by \(\delta^* / \cos\theta\), and taking the boundary layer of the displaced wall away again returns the designed contour within 0.05 percent.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| One value of \(\gamma\), from the frozen chamber gas | the real gas has a lower one further down the nozzle. `chamber.moc_gamma` changes it |
| Area ratio above 1.5 | a smaller one is refused |
| Mass flow of the ideal bell must agree within 0.5 % | very short bells fail this and are refused, with the design Mach number they would need. The optimum bell only reports its mass check |
| Throat arc up to 45° for the ideal bell, 60° with the uniform start, 50° for the optimum bell | a contour that needs more is refused |

## Use in the software

```yaml
chamber:
  divergent: tic
  eps: 6.0
  l_frac: 0.85
```

The start angle and exit angle of the bell are results here. For the demo engine the arc of the ideal bell ends at 17.7°.

| Demo engine, same length | \(\lambda\) in the engine calculation | \(\lambda\) from the 2-D flow solver, fast and fine grid | Delivered Isp |
|---|---:|---:|---:|
| Parabola, 24° and 9° | 0.9900, from the chart | 0.9847, 0.9856 | 226.0 s |
| Truncated ideal contour | 0.9855, calculated | 0.9847, 0.9853 | 225.0 s |
| Optimum contour | 0.9861, calculated | see [above](#optimum-bell) | 225.1 s |

The two bells are equally good. This table uses the engine's own γ of 1.236, so its values differ slightly from those above. The parabola looks better in the engine calculation only because its value comes from a [chart](nozzle-losses.md#divergence) that reads 0.4 % higher than the flow solver here. Compare two shapes with the same method.

<a id="hand-checks"></a>
## Verification

**Mass.** Past the last wave the flow is even, so the exit radius of the full ideal nozzle has to satisfy \((r_e/r_t)^2 = (A/A^*)_{M_D} / (A/A^*)_{1.01}\). The calculated radius agrees within 0.4 % for \(\gamma\) of 1.15 to 1.4 and design Mach numbers of 2 to 4 with the uniform start. With the transonic start the mass flow agrees within 0.007 %.

**Ideal nozzle.** Without the cut \(\lambda\) has to be 1. The transonic start gives 0.99997. The uniform start approaches 1 slowly with the grid.

| Points on the start line and in the turning region | \(\lambda\) of the ideal nozzle |
|---|---:|
| 24 and 80 | 0.9982 |
| 48 and 160, the default | 0.9990 |
| 96 and 320 | 0.9993 |

**Against the 2-D flow solver.** On four bells of area ratio 7.5 with lengths of 0.90 to 1.15, the two values of \(\lambda\) agreed within 0.0008 with the uniform start, and the transonic start brings them within 0.0003. The methods share nothing but the contour and the gas.

## Validation

None. No measured thrust or wall pressure of an optimum or a truncated ideal contour has been compared.

## References

<!-- references -->
