# Independent checks of the performance and sizing features

Performance and sizing features that ran without a check by another route are checked here. **Tests:** `tests/test_performance_checks.py`. **Held-out comparison:** `tools/validate_delivered_cf_ethanol.py`, writing `data/validation/delivered_cf_cr171714.csv`.

## Results

| Feature | Independent route | Result |
|---|---|---|
| Pc sweep | c\*, Cf, throat area and flow of a perfect gas from Tc, M and γ at 15 to 60 bar | c\* within 1 %, Cf within 2 %, area 2 %, flow 3 % |
| Altitude sweep, altitude performance of an engine | F = F_vac − p_a A_e with the printed pressures of the US Standard Atmosphere 1976, 0 to 32 km | Pressure within 0.2 %, thrust and Isp within 0.1 %. Flow and throat stay fixed |
| Thrust or throat sweep | Flow goes with thrust, throat radius with its square root. Throat area and flow at each thrust from a perfect gas | Scaling exact, area within 2 %, flow within 3 % |
| Design from a throat radius | The radius of the 3 kN design returns 3 kN, and 1.1 times the radius returns 1.21 times the thrust | Exact |
| Delivered thrust coefficient: divergence, boundary layer, kinetics | Measured LOx/ethanol tests, below | 1.000 to 1.010 of measured |
| Geometry trade: contraction, L\*, convergent angle | Wall temperature, heat load and pressure drop by hand for five geometries, and their change from the base | Wall temperature within 0.3 %, heat within 1 %, pressure drop within 5 %, change in heat within 0.5 points, change in pressure drop within 3 %. An error of 5 % put into either heat transfer coefficient is noticed. The hand values use the same published equations, so this checks the working and does not show how well those equations fit an engine |
| Hot throat growth | Mean expansion printed by Haynes, Pc from the area at fixed flow, thrust from the perfect-gas Cf | Strain within 5 %, Pc exact, thrust change within 0.15 points |
| Hand calculation beside every number | Two examples without a jacket: every row has formula, inputs, expected agreement and a finite ratio | None left unexplained |
| Unit switch of the app | Exact definitions of inch, pound and standard gravity, there and back | Within 10⁻⁷ |

The bands are those of the tests.

## Delivered thrust coefficient against measurement

NASA CR-171714 Vol II, Table XVIII: a LOx/ethanol chamber with a platelet injector at 194 to 396 psia (13 to 27 bar), O/F 1.16 to 2.46, 15° conical nozzle of area ratio 2.02. Measured Cf_vac = Isp_vac g₀/c\*. Both come from the same measured flow, so combustion efficiency drops out and the ratio judges the nozzle alone.

The prediction, its geometry and the expected range of 0.98 to 1.02 were written into the script before it ran. Nothing is fitted.

| Test windows | Ideal CEA / measured | Delivered / measured | Range |
|---|---|---|---|
| Without film (6) | 1.033 | 1.008 | 1.005 to 1.010 |
| With 9 to 23 % fuel film (8) | 1.027 | 1.002 | 1.000 to 1.007 |

The parts of the loss in Cf are 0.021 for divergence, 0.010 to 0.012 for the boundary layer and 0.001 to 0.006 for kinetics.

The lowest c\* efficiency in these windows is 0.909. An engine below it gets a caution on thrust and Isp: a poor mixture can lower what the nozzle delivers, and the model takes the mixture as even.

**Limits of this check.**

- The exit diameter, 2.38 in, was read from a poor scan. 0.02 in more or less moves the prediction by 0.3 %.
- The nozzle is short (area ratio 2). At larger area ratios the boundary-layer and kinetic losses are larger and stay untested.
- The film windows are listed for information. A fuel film changes the gas along the wall, which the prediction leaves out.
- c\* efficiency is an input of the design chain and is not checked here. The delivered Isp of an engine is only as good as that input.

## Source

L. Schoenman, NASA CR-171714, Volume II, 1983 (NTRS 19840003250). US Standard Atmosphere 1976, NASA TM-X-74335, Table I at 0, 11, 20 and 32 km geopotential altitude, read from the page images for the [flight atmosphere](../models/flight.md).
