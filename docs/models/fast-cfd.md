---
stage: nozzle
facts:
  Predicts: Pressure, Mach number, mass flow and thrust in the chamber and nozzle, without friction
  features: [D01, D02]
  Known error: Wall pressure within 0.8 % of chamber pressure (rms) on a measured nozzle. Mass flow 0.9 % above a measured one
  Not covered: Boundary layer, separation and reactions. The plume is a picture and does not converge
  Used in: "Flow field on the [Nozzle stage](../guide/nozzle.md), [wall heat flux](fast-gas-wall.md)"
  Code: "`bsep_sim/cfd/euler2d.py`, tests in `tests/test_cfd_euler2d.py`"
moved:
  equations: [what-it-solves]
  assumptions-and-valid-range: [limits, files]
---
# 2-D nozzle flow

The one-dimensional model gives one Mach number at each station. The real flow is curved, so it is faster at the wall than on the axis just after the throat. This solver works out that field in about ten seconds.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<figure markdown>
![Mach number in the chamber and nozzle of the demo engine, in bands](../img/figures/mach.svg){.diagram}
<figcaption>Mach number in the demo engine. The line where it reaches 1 is curved, and the flow at the exit is not uniform.</figcaption>
</figure>

## Equations

The solver finds the steady flow of a perfect gas without viscosity, symmetric about the axis.

\[
\frac{\partial (r \rho u)}{\partial x} + \frac{\partial (r \rho v)}{\partial r} = 0 \tag{1}
\]

\[
\frac{\partial \left( r (\rho u^2 + p) \right)}{\partial x} + \frac{\partial (r \rho u v)}{\partial r} = 0, \qquad \frac{\partial (r \rho u v)}{\partial x} + \frac{\partial \left( r (\rho v^2 + p) \right)}{\partial r} = p \tag{2}
\]

\[
\frac{\gamma}{\gamma - 1} \frac{p}{\rho} + \frac{u^2 + v^2}{2} = c_p T_0 \tag{3}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(x, r\) | distance along the axis and from it | m |
| \(u, v\) | speed along the axis and outwards | m/s |
| \(\rho, p\) | density and pressure | kg/m³, Pa |
| \(\gamma, c_p, T_0\) | ratio of heat capacities, heat capacity, chamber temperature | none, J/(kg K), K |

The flow is stepped in time until it stops changing, on a coarse grid first and then on finer ones. `fast` has 28 cells across the radius and `fine` has 56. Most of the cylindrical chamber is filled in from the last three radii before the wall starts to curve, because the flow there is uniform.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| No viscosity | no boundary layer or friction, and the flow never separates. `SEPARATION_LIKELY` appears when the pressure at the exit wall is below 0.4 of the ambient pressure |
| One value of \(\gamma\) for the whole field | no reactions along the nozzle |
| Supersonic at the exit | a result marked `SUBSONIC_EXIT` should not be used |
| Throat wall radius up to about 4 throat radii | at 8 the solution did not converge |
| The jet does not settle behind its first shocks | the solver compares the pressure over its last 400 iterations. From where it swings by more than 10 % the picture is pale and marked. On the demo engine that is 0.75 exit diameters behind the nozzle. By 1 to 1.5 diameters the swing is 24 %, and beyond 3.5, where the picture ends, over 100 % |
| The plume mixes with exhaust gas, where a real one mixes with air | use its shape as a picture only. It never settles, because its edges are unstable |

## Use in the software

In the app, open **Nozzle and chamber**, **Flow field** and press **Run the flow solver**. Or use Python.

```python
from bsep_sim.cfd import from_engine, plot
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze

field = from_engine(analyze(io.load("configs/demo_3kN_40bar.yaml")), plume=False)
field.summary["cd"], field.summary["thrust_vac"], field.flags
plot(field, "mach", "mach.png")
```

`field.wall` holds the pressure and Mach number along the wall. For the demo engine the solver gives a mass flow of 1.319 kg/s, a discharge coefficient of 0.9941 and 2,943 N at sea level.

## Verification

| Check | Result |
|---|---|
| Uniform flow on a distorted grid | stays uniform to 2 × 10⁻¹⁴ |
| Source flow in a cone at Mach 2, on four grids | error falls with the square of the cell size (order 1.93 to 1.98) |
| Shock on a 15° cone at Mach 2.5 | surface pressure 1.8053 against 1.8052 from the exact solution |
| Grid, `fast` against `fine` | thrust within 0.08 %, mass flow within 0.001 % |

The [discharge coefficient](nozzle-discharge.md) agrees with a series solution for smoothly curved throats.

| Throat wall radius over throat radius | Solver, finest grid | Solver, extrapolated to no cell size | Series |
|---:|---:|---:|---:|
| 1 | 0.98982 | 0.99004 | 0.99012 |
| 2 | 0.99622 | 0.99633 | 0.99634 |
| 4 | 0.99881 | 0.99885 | 0.99885 |

## Validation

[@back1965convective] measured the wall pressure on a nozzle with heated air. The table has 283 taps from nine runs. The difference is solver less measurement, as a share of the chamber pressure.

| Part of the nozzle | Taps | Mean | Rms | Largest |
|---|---:|---:|---:|---:|
| Before the throat | 90 | −0.75 % | 1.06 % | 2.2 % |
| Throat | 26 | +0.32 % | 1.04 % | 2.8 % |
| After the throat | 167 | −0.15 % | 0.48 % | 1.7 % |
| All | 283 | −0.30 % | 0.77 % | 2.8 % |

<figure markdown>
![Wall pressure from the solver and the measured taps along the nozzle](../img/figures/jpl-wall-pressure.svg){.diagram}
<figcaption>Wall pressure along the test nozzle. All nine runs are drawn on one scale.</figcaption>
</figure>

The measured discharge coefficient of that nozzle is 0.987, and the solver gives 0.996. The boundary layer makes up the difference.

The first shock of the plume **failed** its check. Of 45 measured air jets at Mach 2 to 3, 80 % are within 10 %, where 90 % were asked for. The others are off by up to 43 %, and in one a later shock was taken for the first. Two jets at Mach 1.5 are within 4 %. Use the plume to see the pattern, and take no distance from it. The nozzle flow and the thrust do not depend on the plume. See [Nozzle and plume CFD](../verification/plume-cfd.md).

## References

<!-- references -->
