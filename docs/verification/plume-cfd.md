# Nozzle and plume CFD, checked against measured free jets

**Question:** does the OpenFOAM plume case put the first shock of a jet where it was measured, and how close is the fast plume solver of the app?

**Status:** plan written, runs requested. Every 3-D check is NOT CHECKED until its run is on this page.

**Case:** `bsep_sim/cfd/plume_case.py`, solver `rhoCentralFoam` (OpenFOAM v2606), axisymmetric wedge, time-resolved, one perfect gas, k-omega SST in the free shear layer. Solid walls are frictionless, so the nozzle has no boundary layer. **Data:** [NASA TR R-6](../sources/nozzle/19980228067.md) (1959), distance l on the axis from the exit to the first normal shock.

## Known before this plan (2026-12-22)

- A trial of the sonic jet with 20 cells across the exit, stopped at 45 % of its length, had its first shock at 3.0 to 3.2 d, against 2.90 d measured.
- A trial of the Mach 1.5 jet with 16 cells across the exit had its first shock at 3.83 d, 25 % beyond the measured 3.07 d. The shock closed to a point on the axis and no normal shock was resolved. The trial ended before this plan was committed, and this line was added just after the runs were requested.
- A trial of the demo nozzle with 20 cells across the exit radius, stopped early, gave 1.340 kg/s. The fast solver gives 1.319 kg/s and the 1-D formula 1.327 kg/s.
- The fast solver was run on the 10 deg conical nozzle of the report at exit Mach number 1.5, see below.

## Plan, written before the runs

After the plan and before any result of the demo plume was read, the reading function was corrected as described at the end of this page. The limits are unchanged.

| Case | Condition | Compared with |
|---|---|---|
| `jet_sonic_coarse`, `jet_sonic_medium` | air at 300 K, exit Mach number 1.0, exit pressure 9.80 times ambient | l/d = 2.90, Fig 8(a) |
| `jet_mach15_coarse`, `jet_mach15_medium` | air at 300 K, exit Mach number 1.5, exit pressure 5.99 times ambient | l/d = 3.07, Fig 8(b) |
| `demo_plume_coarse`, `demo_plume_medium` | nozzle of `configs/demo_3kN_40bar.yaml` into air pressure at sea level, exhaust gas of the fast solver everywhere | mass flow, thrust and first shock of the fast solver, 1-D mass flow |

Coarse and medium have 30 and 46 cells across the jet exit, and 60 and 88 across the nozzle exit. The first half of every run is left out.

| Check | Limit |
|---|---|
| Averaged long enough: shock position in the third against the fourth quarter of the run | within 2 % |
| A shock is found on the axis | in every sample of the second half |
| **Shock position of both jets** on the medium mesh | within 5 % of the measured value. Reading the figure is good to about 1 % |
| Change of the shock position from coarse to medium | below 3 % |
| Demo nozzle mass flow, medium mesh | within 1 % of the fast solver |
| Demo nozzle thrust in vacuum, medium mesh | within 1 % of the fast solver |
| Demo nozzle mass flow and thrust, coarse to medium | below 1 % |
| First shock of the demo plume, fast solver against this case | within 10 % |

The length of the first shock cell from the fit of the report (3.62 d and 4.24 d) is not compared, because the report defines it on a photograph of the jet edge.

## Fast solver against the measured shock position

`bsep_sim.cfd.euler2d` with its plume, conical nozzle of 10 deg, exit Mach number 1.5, air. No limits were set before this comparison.

| Exit pressure over ambient | Measured l/d | `fast` | `fine` | OpenFOAM, 48 cells across the exit |
|---|---|---|---|---|
| 2.68 | 1.86 | 1.86 to 1.89 (+0.2 to +1.3 %) | 1.87 (+0.3 %) | 1.90 (+2.3 %) |
| 3.46 | 2.15 | 1.98 to 2.05 (−8.1 to −4.9 %) | 2.16 (+0.7 %) | not run |

The `fast` values are three states of the iteration, taken after different numbers of steps, because the plume does not settle. `fine` is one state. The reading error of the two measured points is about ±0.05, or 2.5 %. `fine` is the better setting for the shock position.

**Correction.** The first version of this page, and the report made with it, said that `fine` puts the first shock at 0.84 d and is wrong by more than half. That was a fault of the reading function `shock_position` and the solver was right. There are two pressure rises on the axis. A weak one at 0.84 d belongs to the internal shock of a conical nozzle: it starts where the throat arc meets the cone (x/d = −0.21), runs in a straight line to the axis, and is present in all three solutions, as a factor of 1.17 at `fast`, 2.05 at `fine` and 1.15 in the OpenFOAM time average, at 0.82, 0.84 and 0.87 d. The normal shock is the rise by a factor of about 15 behind it. The function took the first rise above a factor of two, which only `fine` reached. It now takes the first rise with at least half of the largest rise of ln p. The rule for the free jets gives the same values as before, because a uniform exit flow has no internal shock.

**Flow inside the nozzle at `fine` is not affected by the plume.** JPL 30-15 nozzle:

| | Nozzle only | With plume |
|---|---|---|
| Discharge coefficient, air (series value of the reference case 0.99632 at gamma 1.345) | 0.996158 | 0.996165 |
| Vacuum thrust, N | 2516.01 | 2516.03 |
| Wall pressure over chamber pressure against 283 measured taps, rms difference | 0.00771 | 0.00779 |

The recorded value of the reference case in `data/verification/euler2d/jpl_summary.csv` is 0.00771.
