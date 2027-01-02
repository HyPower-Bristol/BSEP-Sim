---
stage: nozzle
facts:
  Predicts: Specific impulse lost to the boundary layer on the nozzle wall and to slow chemistry
  features: [E07]
  Known error: Thrust coefficient within 1 % on LOx and ethanol tests at area ratio 2. No measured loss is held for LOx and IPA
  Not covered: UNVALIDATED for LOx and IPA. The c* efficiency is an input
  Used in: "[Nozzle stage](../guide/nozzle.md), `bsep run` with a `losses: {}` block"
  Code: "`bsep_sim/nozzle/losses.py`, `bsep_sim/nozzle/kinetics.py`, tests in `tests/test_nozzle_losses.py`"
moved:
  the-demo-engine: [demo-engine-delivered-isp-configsdemo_3kn_40baryaml-eta_c-093-input]
---
# Delivered specific impulse

CEA gives the specific impulse of an ideal nozzle. A real one delivers less. This page covers the losses between the two, which are the angle of the flow at the exit, friction at the wall, and chemistry that cannot keep up as the gas cools.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<figure markdown>
![The losses card of the Nozzle stage from ideal to delivered specific impulse](../img/app/nozzle-losses.webp)
<figcaption>The losses of the demo engine. Friction costs 2.1 s and slow chemistry 0.7 s.</figcaption>
</figure>

<a id="what-the-delivered-number-is"></a>
## Equations

\[
I_{sp} = \frac{c^* C_F}{g_0}, \qquad C_F = \lambda \, C_{F,vac} - \frac{p_a}{p_c} \varepsilon - \Delta C_{F,kin} - \Delta C_{F,bl} \tag{1}
\]

\(c^*\) is the ideal value times the c\* efficiency. Poor mixing and unburnt propellant are inside that efficiency, which is an input.

### Divergence

\(\lambda\) is the share of the momentum that points along the axis. It is \((1 + \cos \alpha)/2\) for a cone of half angle \(\alpha\). For the [optimum bell](nozzle-moc.md#optimum-bell) and for an [imported wall](contour-import.md) it comes from the characteristics. For a parabolic bell it is read from Fig. 4-12 of [@huzel1971design], and for a [truncated ideal contour](nozzle-moc.md) it follows from the calculated wall pressure. A `chamber.lambda_div` in the design replaces all of these. The chart does not reach short bells, and a value from the [2-D flow solver](fast-cfd.md) is the usual replacement there.

The chart can be half a percent off. For the demo bell, at 85 % of the length of a cone, it gives 0.990 and the 2-D flow solver 0.986. The lower value would take off about 1 s. At full length the chart gives 0.9915 and the solver 0.994 to 0.996 at area ratios of 8 and 15.

<a id="boundary-layer"></a>
### Boundary layer

The slow layer at the wall narrows the flow and lacks momentum. The thrust that remains is, from [@powell1973simplified],

\[
F_{vac} = F_{inv}(\varepsilon') - 2 \pi r_e \left( \rho_e u_e^2 \, \theta_e - p_e \, \delta^*_e \right) \cos \alpha_e \tag{2}
\]

The two thicknesses come from the integral momentum equation of [@bartz1955approximate], followed from the injector to the exit along the real contour, with the hot-wall temperature from the [cooling march](regen-cooling.md).

<a id="kinetics"></a>
### Kinetics

The reactions slow down as the gas expands, so some of the energy stays locked in broken molecules. A 1-D flow with eight species is followed from just after the throat along the real contour, with 14 reactions of the GRI-Mech 3.0 set [@smith1999gri], read from the files in `bsep_sim/tables/gri-mech30/`. The loss is the difference between this and the same flow with rates 100,000 times faster.

\[
\eta_{kin} = \frac{I_{sp,vac}(\text{real rates})}{I_{sp,vac}(\text{very fast rates})} \tag{3}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(I_{sp}\) | delivered specific impulse | s | result |
| \(C_F\), \(C_{F,vac}\) | thrust coefficient, and its ideal vacuum value | none | CEA |
| \(\lambda\) | divergence efficiency | none | chart, contour or input |
| \(\varepsilon'\) | area ratio of the contour moved inwards by the displacement thickness | none | boundary layer |
| \(\theta_e\), \(\delta^*_e\) | momentum and displacement thickness at the exit | m | boundary layer |
| \(\rho_e, u_e, p_e\) | gas state at the exit | kg/m³, m/s, Pa | 1-D flow |
| \(\alpha_e\), \(r_e\) | wall angle and radius at the exit | rad, m | contour |

<a id="where-the-isp-goes-for-the-demo-engine"></a>
## Assumptions and valid range

| Assumption | Consequence |
|---|---|
| The boundary layer is turbulent from the injector on | a laminar stretch near the throat would lose less |
| The core is 1-D | the shape of the bell enters only through \(\lambda\) and the wall length |
| No film or fuel at the wall | a cool fuel-rich layer changes the friction |
| The gas is in equilibrium up to just past the throat | a small engine may already lag before it |
| GRI-Mech 3.0 | it was made for flames at up to 10 atm and 2,500 K. A chamber is above both |
| Eight species | HO₂, HCO and carbon chains are left out. They are under 0.1 % of the gas |

The kinetic model refuses nitrous oxide, because it has no nitrogen chemistry.

## Use in the software

A `losses: {}` block in the design switches both models on. Without it nothing changes. With it, `bsep run` adds these to its summary.

| Name | Meaning |
|---|---|
| `isp_sl_delivered` | delivered Isp at sea level, s |
| `d_isp_bl`, `d_isp_kin` | the two losses, s |
| `lambda_div` | divergence efficiency |
| `eta_kin`, `eta_kin_frozen_bound` | kinetic efficiency, and its value if the gas froze at the throat |
| `bl_theta_exit_mm`, `bl_delta_star_exit_mm` | thicknesses at the exit |

### The demo engine

| Step | Isp, s |
|---|---:|
| Ideal at sea level, c\* efficiency 0.93 | 231.15 |
| Divergence | −2.34 |
| Boundary layer | −2.09 |
| Kinetics | −0.71 |
| **Delivered** | **226.01** |

The thrust falls with it, from 3,000 to 2,933 N. An engine that has to deliver 3,000 N needs a throat 2.3 % larger in area.

## Verification

| Check | Result |
|---|---|
| Shape of the layer at \(T_w = T_0\) and Mach 0 | \(\theta/\delta = 7/72\) and \(\delta^*/\theta = 9/7\), as the exact integrals give |
| Constant-area duct, where \(\theta = (q x)^{0.8}\) | within 0.2 % |
| Momentum loss at the exit worked out by hand | agrees |
| Very fast rates against CEA | 303.4 s against 303.5 s |
| Forward and reverse rates at equilibrium | equal within 20 %. The two sources of heat data differ slightly |
| Rates multiplied by 0, 0.1, 1, 10 and 1,000 | the efficiency rises steadily from the frozen value to 1 |

## Validation

No test separates these losses from the others for LOx and IPA, so both are estimates for that pair.

The vacuum thrust coefficient with the divergence, boundary layer and kinetic losses is within 1 % of measured LOx and ethanol tests at 13 to 27 bar and an area ratio of 2. The [performance checks](../verification/performance-checks.md) give the comparison.

## References

<!-- references -->
