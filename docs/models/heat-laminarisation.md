---
stage: cooling
facts:
  Compares: Measured heat flux in the convergent with a turbulent and a laminar prediction
  features: [H06]
  Result: The flux moves gradually towards the laminar value. The published threshold of 3.3e-6 is not supported
  Not covered: UNVALIDATED for combustion gas. The data are heated air in one nozzle
  Code: "`bsep_sim/heat/laminar.py`, `tools/validate_laminarisation_jpl.py`, tests in `tests/test_heat_laminar.py`"
---
# Does the convergent laminarise?

A strong acceleration can turn a turbulent boundary layer back towards laminar, and the heat flux then falls below any turbulent prediction. This page compares measured convergent heat flux with a turbulent and a laminar prediction at every station.

From the held data the answer is partly, and gradually. The measured flux moves from the turbulent towards the laminar value as the acceleration parameter K rises. Above K = 10⁻⁵ it lies about midway between the two. There is no step at the published threshold of 3.3×10⁻⁶.

## Method

- The data are the 282 convergent stations of 36 runs of [@back1965convective] (heated air, 30 to 254 psia).
- The turbulent value comes from the [integral boundary-layer model](heat-gas-integral.md), as published, with nothing fitted.
- The laminar value is that of local similarity for a body of revolution, Eq. (1), on the same edge flow and wall temperature. It starts at the nozzle inlet.
- The acceleration parameter \(K\) is taken in the free stream. Each station takes the largest \(K\) at or upstream of it.
- The share \(\gamma\) says where the measured flux lies between the two. 0 is laminar and 1 is turbulent.

\[
St = \frac{0.418 \, \mu^{1/2} \, r \, G^{0.435}}{\left( \int G^{1.87} r^2 \, dx \right)^{1/2}} \tag{1}
\]

\[
K = \frac{\mu}{\rho u^2} \frac{du}{dx}, \qquad \gamma = \frac{q - q_{lam}}{q_{turb} - q_{lam}} \tag{2}
\]

\(St\) is the Stanton number, \(\mu\) the viscosity, \(r\) the wall radius, \(G\) the mass flux, \(u\) the speed and \(q\) the heat flux.

The criterion was written before the comparison ran: laminarisation at K = 3.3×10⁻⁶ [@ewen1977liquid] is supported if the median γ is 0.5 or lower above it and 0.8 or higher below it.

## Result

**The criterion is not met.** Above 3.3×10⁻⁶ the median γ is 0.84, below it 1.23.

| Largest K upstream | Stations | Runs | Measured / turbulent | Measured / laminar | Median γ | Middle half of γ |
|---|---|---|---|---|---|---|
| below 3.3×10⁻⁶ | 72 | 10 | 1.16 | 3.33 | 1.23 | 1.03 to 1.37 |
| 3.3 to 5×10⁻⁶ | 55 | 8 | 1.02 | 3.26 | 1.04 | 0.91 to 1.32 |
| 5 to 10×10⁻⁶ | 76 | 10 | 0.93 | 2.00 | 0.86 | 0.67 to 1.12 |
| above 10×10⁻⁶ | 79 | 10 | 0.76 | 1.36 | 0.44 | 0.30 to 0.61 |

The bands above 3.3×10⁻⁶ were chosen after the criterion had failed. They describe the data and are no test. Run by run, γ falls with K with a rank correlation of −0.86 (36 runs).

The integral model is tested by this too. Its over-prediction at low pressure (median 36 % below 75 psia) lies in the runs with the highest K. There the measured flux is only 1.4 times the laminar value. At low K the model reads 14 % low. No correction is derived from these data, because they would then no longer be a check.

The data have a limit. K and Reynolds number vary together in these runs: γ follows the Reynolds number of the momentum thickness as closely (rank correlation 0.63 against −0.61 by station). The data cannot tell acceleration from low Reynolds number as the cause.

## Where a small engine sits

Largest K in the convergent of the demo engine (3 kN, made up), near the inlet arc where the gas is still slow:

| Pc | K |
|---|---|
| 40 bar | 7.9×10⁻⁶ |
| 20 bar | 1.1×10⁻⁵ |
| 10 bar | 1.4×10⁻⁵ |

K is largest in the convergent and much lower at the throat, so a throat value below the threshold says nothing about the convergent. In the JPL runs with K between 5 and 10×10⁻⁶ the measured flux was 7 % below the turbulent model. A design that relies on the turbulent flux in the convergent is therefore slightly on the safe side. This rests on heated air in one 30° nozzle. Combustion gas is untested.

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
