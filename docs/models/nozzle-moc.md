---
stage: nozzle
facts:
  Predicts: The shape of a truncated ideal bell for a given area ratio and length, and its divergence efficiency
  features: [E06]
  Known error: The divergence efficiency agrees with the 2-D flow solver within 0.0008
  Not covered: The curved sonic line at the throat, which is taken as flat
  Used in: "[Nozzle stage](../guide/nozzle.md), Truncated ideal contour. Config `chamber.divergent: tic`"
  Code: "`bsep_sim/geometry/moc.py`, tests in `tests/test_geometry_moc.py`"
---
# Bell contour by the method of characteristics

An ideal nozzle turns the gas until it leaves straight and even. It is very long, and its last part adds almost no thrust. A truncated ideal contour is that nozzle cut to a useful length. The method of characteristics finds its shape by following pressure waves through the supersonic gas.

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
## Method

1. **Start.** The flow at the throat is taken as even and straight at Mach 1.01.
2. **Expansion.** The wall follows the throat arc. Waves are followed until the one from the end of the arc reaches the axis at the design Mach number.
3. **Turning.** From there on the wall is the path that the gas itself takes until it is straight.
4. **Cut.** The contour is cut at the bell length, a fraction of a 15° cone. The design Mach number is adjusted until the radius at the cut gives the area ratio you asked for.

Each point is found by a prediction and three corrections.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Flat sonic line at the throat | its effect is the [discharge coefficient](nozzle-discharge.md), which is separate |
| One value of \(\gamma\), from the frozen chamber gas | the real gas has a lower one further down the nozzle. `chamber.moc_gamma` changes it |
| Design Mach number above 1.6 | an area ratio of 1.5 already needs 1.8, so this never binds |
| Mass flow must agree within 0.5 % | very short bells fail this and are refused, with the design Mach number they would need |
| Throat arc up to 60° | a contour that needs more is refused |

## Use in the software

```yaml
chamber:
  divergent: tic
  eps: 6.0
  l_frac: 0.85
```

The start angle and exit angle of the bell are results here. For the demo engine the arc ends at 18.1°.

| Demo engine, same length | \(\lambda\) in the engine calculation | \(\lambda\) from the 2-D flow solver, fast and fine grid | Delivered Isp |
|---|---:|---:|---:|
| Parabola, 24° and 9° | 0.9900, from the chart | 0.9847, 0.9856 | 226.0 s |
| Truncated ideal contour | 0.9847, calculated | 0.9847, 0.9853 | 224.8 s |

The two bells are equally good. The parabola looks better in the engine calculation only because its value comes from a [chart](nozzle-losses.md#divergence) that reads 0.5 % higher than the flow solver here. Compare two shapes with the same method.

<a id="hand-checks"></a>
## Verification

**Mass.** Past the last wave the flow is even, so the exit radius of the full ideal nozzle has to satisfy \((r_e/r_t)^2 = (A/A^*)_{M_D} / (A/A^*)_{1.01}\). The calculated radius agrees within 0.4 % for \(\gamma\) of 1.15 to 1.4 and design Mach numbers of 2 to 4.

**Ideal nozzle.** Without the cut \(\lambda\) has to be 1.

| Points on the start line and in the turning region | \(\lambda\) of the ideal nozzle |
|---|---:|
| 24 and 80 | 0.9982 |
| 48 and 160, the default | 0.9990 |
| 96 and 320 | 0.9993 |

**Against the 2-D flow solver.** On four bells of area ratio 7.5 with lengths of 0.90 to 1.15, the two values of \(\lambda\) agreed within 0.0008. The methods share nothing but the contour and the gas.

## Validation

None. No measured thrust or wall pressure of a truncated ideal contour has been compared.

## References

<!-- references -->
