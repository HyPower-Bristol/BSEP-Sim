---
stage: cooling
facts:
  Compares: Measured heat flux in the convergent with a turbulent and a laminar prediction
  features: [H06]
  Result: The flux moves gradually towards the laminar value. Above the published threshold of 3.3e-6 it is lower, and it does not switch to laminar there
  Not covered: UNVALIDATED for combustion gas. The data are heated air in one nozzle
  Code: "`bsep_sim/heat/laminar.py`, `tools/validate_laminarisation_jpl.py`, tests in `tests/test_heat_laminar.py`"
---
# Does the convergent laminarise?

A strong acceleration can turn a turbulent boundary layer back towards laminar, and the heat flux then falls below any turbulent prediction. This page compares measured convergent heat flux with a turbulent and a laminar prediction at every station.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

From the held data the answer is partly, and gradually. The measured flux moves from the turbulent towards the laminar value as the acceleration parameter K rises. Above K = 5×10⁻⁶ it lies about midway between the two. Below the published threshold of 3.3×10⁻⁶ the median flux is 13 % above the turbulent model, and above it 15 % below. The flux does not switch to laminar at that value.

## Method

- The data are the 282 convergent stations of 36 runs of [@back1965convective] (heated air, 30 to 254 psia).
- The turbulent value comes from the [integral boundary-layer model](heat-gas-integral.md), as published, with nothing fitted.
- The laminar value is that of local similarity for a body of revolution, Eq. (1), on the same edge flow and wall temperature. It starts at the nozzle inlet.
- The acceleration parameter \(K\) is taken in the free stream, with \(s\) along the contour ([@ewen1977liquid], equation 4). Each station takes the largest \(K\) at or upstream of it. The source asks for the value "over a certain distance upstream" and does not say how far.
- The share \(\gamma\) says where the measured flux lies between the two. 0 is laminar and 1 is turbulent.

\[
St = \frac{0.418 \, \mu^{1/2} \, r \, G^{0.435}}{\left( \int G^{1.87} r^2 \, dx \right)^{1/2}} \tag{1}
\]

\[
K = \frac{\mu}{\rho u} \left( \frac{1}{u} \frac{du}{ds} + \frac{0.4}{r} \frac{dr}{ds} \right), \qquad \gamma = \frac{q - q_{lam}}{q_{turb} - q_{lam}} \tag{2}
\]

\(St\) is the Stanton number, \(\mu\) the viscosity, \(r\) the wall radius, \(G\) the mass flux, \(u\) the speed and \(q\) the heat flux.

The criterion was written before the comparison ran: laminarisation at K = 3.3×10⁻⁶ [@ewen1977liquid] is supported if the median γ is 0.5 or lower above it and 0.8 or higher below it.

## Result

**The criterion is not met.** Above 3.3×10⁻⁶ the median γ is 0.65, below it 1.18. The second half of the criterion holds and the first does not. So these data do not support a laminar layer at the threshold. They do support a lower heat flux above it.

| Largest K upstream | Stations | Runs | Measured / turbulent | Measured / laminar | Median γ | Middle half of γ |
|---|---|---|---|---|---|---|
| below 3.3×10⁻⁶ | 127 | 16 | 1.13 | 3.32 | 1.18 | 0.96 to 1.35 |
| 3.3 to 5×10⁻⁶ | 38 | 5 | 0.96 | 2.47 | 0.91 | 0.82 to 1.22 |
| 5 to 10×10⁻⁶ | 101 | 13 | 0.78 | 1.44 | 0.56 | 0.35 to 0.85 |
| above 10×10⁻⁶ | 16 | 2 | 0.81 | 1.37 | 0.49 | 0.39 to 0.84 |

The bands above 3.3×10⁻⁶ were chosen after the criterion had failed. They describe the data and are no test. Run by run, γ falls with K with a rank correlation of −0.86 (36 runs).

The integral model is tested by this too. Its over-prediction at low pressure (median 36 % below 75 psia) lies in the runs with the highest K. There the measured flux is only 1.4 times the laminar value. At low K the model reads 11 % low. No correction is derived from these data, because they would then no longer be a check.

The data have a limit. K and Reynolds number vary together in these runs: γ follows the Reynolds number of the momentum thickness as closely (rank correlation 0.63 against −0.61 by station). The data cannot tell acceleration from low Reynolds number as the cause.

## Where a small engine sits

Largest K in the convergent of the demo engine (3 kN, made up), near the inlet arc where the gas is still slow:

| Pc | K |
|---|---|
| 40 bar | 5.2×10⁻⁶ |
| 20 bar | 6.9×10⁻⁶ |
| 10 bar | 9.1×10⁻⁶ |

K is largest in the convergent and much lower at the throat, so a throat value below the threshold says nothing about the convergent. In the JPL runs with K between 5 and 10×10⁻⁶ the measured flux was 22 % below the turbulent model, so the turbulent flux is on the safe side there. Below 3.3×10⁻⁶ it was 13 % above the model, the unsafe side. The same source says that laminar flow is typical below a chamber pressure times thrust of 10⁵ lbf²/in². The demo engine has 3.9×10⁵. This rests on heated air in one 30° nozzle. Combustion gas is untested.

## Correction

The first version of this page used K = μ/(ρu²) du/dx on the axial distance and cited equation 4 for it. That form leaves out the radius term, which is negative in a convergent, and read 1.4 to 1.5 times the published quantity on the demo and example engines. The test was repeated with the full equation and the same criterion.

| K used | Median γ above 3.3×10⁻⁶ | Median γ below it | Criterion met |
|---|---:|---:|---|
| Equation 4 | 0.65 | 1.18 | no |
| First version | 0.84 | 1.23 | no |

The first version concluded that the published threshold was not supported. That was too strong, because the threshold belongs to the other quantity.

## Still open

The k-ω transition run (SST-LM, case 262) did not settle, so no transition-model CFD result supports or contradicts this.

## Checks

The constants 0.418, 0.435 and 1.87 follow from two exact solutions of the boundary-layer equations at Pr 0.7 and one condition:

| Constant | From | Derived |
|---|---|---|
| 0.418 | Flat plate, \(Nu = 0.2927 \, Re^{1/2}\), divided by \(Pr\) | 0.4181 |
| 1.87 | Plane stagnation point, \(Nu = 0.4959 \, Re^{1/2}\): \((0.4959/0.2927)^2 - 1\) | 1.8704 |
| 0.435 | \((1.87 - 1)/2\), which leaves the equation free of dimensions | 0.4352 |

A test solves both flows (Falkner-Skan momentum equation with its energy equation) and derives the three. The equation is for constant properties. The convergent flow is below Mach 1 and the wall cooler than the gas, and that effect is not corrected.

## References

<!-- references -->
