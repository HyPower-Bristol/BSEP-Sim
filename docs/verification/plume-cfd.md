---
stage: nozzle
facts:
  Compares: "OpenFOAM and the [2-D nozzle flow](../models/fast-cfd.md) with measured free jets, and with each other on the demo nozzle"
  Result: First shock of a sonic jet 1.3 % from the measurement. A Mach 1.5 jet misses its limits, 9.9 % too far downstream. At Mach 2 to 3 the fast solver has 80 % of 45 points within 10 % and fails its limit of 90 %, and OpenFOAM is 17 and 19 % too far on two of three jets
  Not covered: UNVALIDATED for a rocket plume. The jets are air, and no measurement of a demo plume exists
  Command line: "`bsep cfd run DIR --case jet_sonic_medium`"
  Code: "`bsep_sim/cfd/plume_case.py`, `tools/compare_plume.py`, results in `data/verification/plume/`"
---
# Nozzle and plume CFD

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Question and answer

Does the OpenFOAM plume case put the first shock of a jet where it was measured, and how close is the fast plume solver of the app?

For a sonic jet it does, 1.3 % from the measured position on the medium mesh. For a Mach 1.5 jet it does not. The shock is 9.9 % too far downstream, and it still moves as the mesh gets finer. Two limits written before the runs are failed there. For the demo nozzle the OpenFOAM case and the fast solver agree on mass flow and vacuum thrust within 0.2 % and on the first shock within 7 %, with no measurement to compare. The plume stays an indicative result.

The case is written by `bsep_sim/cfd/plume_case.py` for the solver `rhoCentralFoam` (OpenFOAM v2606), axisymmetric wedge, time-resolved, one perfect gas, k-omega SST in the free shear layer. Solid walls are frictionless, so the nozzle has no boundary layer. The data are from [NASA TR R-6](../sources/nozzle/19980228067.md) (1959), distance l on the axis from the exit to the first normal shock.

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

## Results (2026-12-22)

GitHub Actions run 51024379836, OpenFOAM v2606. Records in `data/verification/plume/`, every check worked out again by `python tools/compare_plume.py`.

| Jet | Measured l/d | Hand calculation | Coarse, 30 cells | Medium, 46 cells | Medium against measured (limit 5 %) | Coarse to medium (limit 3 %) |
|---|---|---|---|---|---|---|
| Sonic | 2.90 | 2.89 | 3.02 | 2.94 | +1.3 % **pass** | −2.8 % **pass** |
| Mach 1.5 | 3.07 | 2.90 (rough) | 3.61 | 3.38 | +9.9 % **FAIL** | −6.5 % **FAIL** |

| Demo nozzle | Coarse, 60 cells | Medium, 88 cells | Fast solver | Hand calculation | Medium against fast (limit) | Coarse to medium (limit 1 %) |
|---|---|---|---|---|---|---|
| Mass flow, kg/s | 1.3214 | 1.3213 | 1.3197 | 1.3272 | +0.1 % (1 %) **pass** | 0.0 % **pass** |
| Thrust in vacuum, N | 3248.7 | 3251.0 | 3249.5 | 3291 | +0.0 % (1 %) **pass** | +0.1 % **pass** |
| First shock, l/d | 0.535 | 0.507 | 0.487 | none | fast solver −3.9 % (10 %) **pass** | −5.4 % (no limit set) |

The fast solver's column was renewed on 2026-12-28. It is now solved at `fine` with the [larger plume block](#larger-block) that the software uses. Before, it was `fast` with the smaller block, five exit diameters long: 1.3192 kg/s, 3245.7 N and 0.474. The verdicts are the same. At `fast` with the larger block the reading rule takes a later shock at 1.79, which would fail the limit of 10 %, so `bsep outside` solves the plume at `fine`.

Mass flow and thrust were read again on 2026-12-28, see [Exit area corrected](#exit-area). The first reading gave 1.3285 kg/s and 3266.4 N on the medium mesh, 0.7 and 0.5 % above the fast solver.

All six runs were averaged long enough (halves within 1.4 %, limit 2 %) and had a shock in every sample. The reading function now insists on both: a position from a run with a shock in only some samples, or with an average that still moves, reads NOT CHECKED. Every single run also shows its mesh check as NOT CHECKED, because one run is one mesh.

### Hand calculations

Mach disc of a sonic jet at 0.67 (p0/p_amb)^0.5 exit diameters (Ashkenas and Sherman 1966): p0/p_amb = 9.80 × 1.893 = 18.55, so 0.67 × 4.307 = 2.89 d. For Mach 1.5 the exit is replaced by its sonic throat at the same place, p0/p_amb = 22.0 and area ratio 1.176, which gives 2.90 d. That is a rough estimate, 6 % below the measured value. Demo nozzle: 1-D choked mass flow, and 1-D thrust with the loss for an exit angle of 9.03 deg, 1.3272 × 2287.6 × 0.9938 + 274.1 = 3291 N. The medium run is 0.4 % below the first and 1.2 % below the second, and the 1-D values leave out the curved sonic line and the uneven exit flow.

![Demo nozzle and plume, medium mesh](img/plume/demo_plume_medium.png)

*Demo nozzle, medium mesh, time average.*

![Mach 1.5 jet, medium mesh](img/plume/jet_mach15_medium.png)

*Mach 1.5 jet, medium mesh, time average. The slow region behind the normal shock is narrow, so few cells lie across it.*

### Why the Mach 1.5 jet fails

The meshes of the plan are too coarse for it. The shock moves upstream with every finer mesh and has not settled. One more mesh was run on another machine **after** the results above were known. It was not part of the plan and does not change the failed verdict.

| Cells across the exit | l/d | Against measured |
|---|---|---|
| 30 | 3.61 | +17.5 % |
| 46 | 3.38 | +9.9 % |
| 68 (extra) | 3.21 | +4.6 %, NOT CHECKED |

The last step is still −4.9 %, so the 68-cell value is no evidence of agreement. A straight line through the last two points against cell size reaches 2.87 d for a very fine mesh, 7 % below the measured value, and the differences shrink more slowly than a straight line would have them. The case may therefore pass the measured value and end up short of it. The sonic jet, drawn out in the same way from its two meshes, reaches 2.78 d, 4 % below measured, so its pass holds for the medium mesh and is not a mesh-independent result. Which part comes from the shear layer model and which from the numerical scheme is not known.

Take shock positions from this case as good to about 10 %. Mass flow and thrust hardly depend on the mesh.

### Reading function changed once more

The result files were read again after the correction described below, and the corrected rule failed on the demo plume. In some samples the second shock, near 1.3 d, was more than twice as strong as the first one, so the rule jumped to it and the average became 1.16 d on the medium mesh. `read` now finds the first main shock on the time average and follows that one through the samples. This gives the same numbers for the four medium and coarse runs read again (both demo runs and both Mach 1.5 runs) as the rule in use when they were made. The sonic runs were not read again sample by sample. Their time averages have the shock at 3.03 and 2.93 d, in line with the table.

## Fast solver against the measured shock position

`bsep_sim.cfd.euler2d` with its plume, conical nozzle of 10 deg, exit Mach number 1.5, air. No limits were set before this comparison.

| Exit pressure over ambient | Measured l/d | `fast` | `fine` | OpenFOAM, 48 cells across the exit |
|---|---|---|---|---|
| 2.68 | 1.86 | 1.86 to 1.89 (+0.2 to +1.3 %) | 1.87 (+0.3 %) | 1.90 (+2.3 %) |
| 3.46 | 2.15 | 1.98 to 2.05 (−8.1 to −4.9 %) | 2.16 (+0.7 %) | not run |

The `fast` values are three states of the iteration, taken after different numbers of steps, because the plume does not settle. `fine` is one state. The reading error of the two measured points is about ±0.05, or 2.5 %. `fine` is the better setting for the shock position.

### Correction to the reading function

The first version of this page, and the report made with it, said that `fine` puts the first shock at 0.84 d and is wrong by more than half. That was a fault of the reading function `shock_position` and the solver was right. There are two pressure rises on the axis. A weak one at 0.84 d belongs to the internal shock of a conical nozzle. It starts where the throat arc meets the cone (x/d = −0.21) and runs in a straight line to the axis. It is present in all three solutions, as a factor of 1.17 at `fast`, 2.05 at `fine` and 1.15 in the OpenFOAM time average. Those lie at 0.82, 0.84 and 0.87 d. The normal shock is the rise by a factor of about 15 behind it. The function took the first rise above a factor of two, which only `fine` reached. It now takes the first rise with at least half of the largest rise of ln p. The rule for the free jets gives the same values as before, because a uniform exit flow has no internal shock.

### Flow inside the nozzle

At `fine` the plume does not affect it, shown on the JPL 30-15 nozzle.

| | Nozzle only | With plume |
|---|---|---|
| Discharge coefficient, air (series value of the reference case 0.99632 at gamma 1.345) | 0.996158 | 0.996165 |
| Vacuum thrust, N | 2516.01 | 2516.03 |
| Wall pressure over chamber pressure against 283 measured taps, rms difference | 0.00771 | 0.00779 |

The recorded value of the reference case in `data/verification/euler2d/jpl_summary.csv` is 0.00771.

## Fast solver at exit Mach numbers 2 to 3

### Plan

This section was written on 2026-12-22, before Fig 8 of the report was read for these Mach numbers and before any run. The two points of the table above are at exit Mach number 1.5. A rocket nozzle at sea level has 2.5 to 3.

| Choice | Value |
|---|---|
| Measured points | every readable open or half-filled symbol of [NASA TR R-6](../sources/nozzle/19980228067.md) Fig 8 at exit Mach numbers 2.0, 2.5 and 3.0 with a nozzle angle of 5 to 20°, for an exit pressure of 0.8 to 6 times ambient |
| Left out | an angle of 0°, because the contour of those nozzles is not printed |
| Quantity | distance on the axis from the exit to the normal shock, or to the point where the shocks cross when there is no normal shock, over the exit diameter |
| Same quantity in the solver | the steepest point of the first main pressure rise on the axis |
| Exit pressure | static pressure at the nozzle wall just before the exit, as in the report. The report works it out from the measured total pressure and the design Mach number, and so does the comparison |
| Solver | `bsep_sim.cfd.euler2d` with its plume, quality `fine`, air. The last state of the iteration counts |
| Nozzle | cone with the printed angle and the area ratio of the Mach number. The throat rounding is not printed, and 1.5 throat radii before and 0.4 after the throat are taken |

| Check | Limit |
|---|---|
| Points within 10 % of the measured distance | at least 90 % of them |
| Largest difference | 20 % |

A point without a shock in the solver counts as outside. `fast` is worked out as well and has no limit. The gas is air with a ratio of heat capacities of 1.4, where exhaust gas has 1.2 to 1.25, so a pass covers the shock pattern and not the exhaust of a rocket.

### Results (2026-12-22)

Both limits are missed. The fast solver does not place the first shock of a jet at these Mach numbers.

| Check | Limit | Result at `fine` |
|---|---|---|
| Points within 10 % of the measured distance | at least 90 % | 42 % (19 of 45) **FAIL** |
| Largest difference | 20 % | 174 % **FAIL** |

| Exit pressure over ambient | Points | Within 10 % | Middle value of calculated over measured | Range |
|---|---:|---:|---:|---|
| below 2.3 | 25 | 68 % | 0.95 | 0.57 to 2.74 |
| 2.3 and above | 20 | 10 % | 0.76 | 0.37 to 0.91 |

At a high exit pressure every shock lies upstream of the measured one, and the error grows with that pressure. At Mach 3 and 5° it is 0.91, 0.83 and 0.61 of the measured distance at 1.82, 2.71 and 5.08 times ambient.

The largest difference is a fault of the reading rule. That jet, at Mach 2.5 and 1.10 times ambient, has a clear shock near 1.7 d, where 1.63 d was measured. A stronger one follows at 4.5 d and the rule takes that. Without this point the largest difference is 63 %, so both limits are missed either way.

`fast` has 49 % of the points within 10 % and a largest difference of 105 %.

### Cause, found after the comparison

The plume block of the solver ended five exit diameters behind the nozzle and was five exit radii wide. Four of the measured shocks lie beyond that end. In the solutions looked at, the pressure on the axis climbed to 3 to 5 times ambient at the end of the block and pushed the shock upstream. Five points were run again at `fast` with larger blocks.

| Exit Mach number, angle, exit pressure over ambient | Measured l/d | Block as it was | Twice as long | Twice as long and wide |
|---|---:|---:|---:|---:|
| 3.0, 5°, 5.08 | 5.83 | 0.62 | 0.71 | 0.95 |
| 2.5, 5°, 4.05 | 4.24 | 0.71 | 1.12 | 1.12 |
| 2.0, 5°, 2.69 | 2.68 | 1.08 | 1.08 | 1.08 |
| 2.5, 20°, 4.12 | 3.90 | 0.86 | 1.05 | 0.97 |
| 3.0, 15°, 2.57 | 3.85 | 0.69 | 1.08 | 1.08 |

The last three columns are calculated over measured.

The exit pressure of a sea-level rocket nozzle is usually below twice the ambient pressure. The solver is closer there, and still misses the limit. The flow inside the nozzle, the thrust and the wall pressure are not touched by this.

`data/validation/plume_shock_residuals.csv` lists every point.

<a id="larger-block"></a>
## Fast solver with a larger plume block

### Plan

This section was written on 2026-12-23, before the runs. The plume block becomes 20 exit radii long and 10 wide, where it was 10 and 5. The mesh beside the nozzle stays as it is. Nothing else in the solver changes, and the reading rule stays.

The size was not tried on more than the five points of the table above, which had shown the cause. They are therefore no test of the change. The other 40 points are.

| Check | Limit |
|---|---|
| Points within 10 % of the measured distance, all 45 and the 40 others, `fine` | at least 90 % |
| Largest difference, `fine` | 20 % |
| Block half as large again, at Mach 2 (5°, 2.69), Mach 2.5 (5°, 4.05) and Mach 3 (5°, 5.08), `fast` | shock moves by less than 5 % |
| Discharge coefficient and vacuum thrust of the demo nozzle against the smaller block | change below 0.05 % |

### Results (2026-12-23)

The larger block nearly doubles the number of points that are met, and **the solver still fails**. The work on this solver stops here.

| Check | Limit | Result |
|---|---|---|
| Points within 10 %, all 45, `fine` | at least 90 % | 80 % (36 of 45) **FAIL** |
| Points within 10 %, the 40 that were not used before | at least 90 % | 80 % (32 of 40) **FAIL** |
| Largest difference, `fine` | 20 % | 285 % **FAIL** |
| Block half as large again, Mach 2, 2.5 and 3 | shock moves by less than 5 % | −0.9, +0.0 and −6.9 % **FAIL** at Mach 3 |
| Discharge coefficient and vacuum thrust of the demo nozzle | change below 0.05 % | below 0.002 % pass |

| Exit pressure over ambient | Points | Within 10 % | Middle value of calculated over measured | Range |
|---|---:|---:|---:|---|
| below 2.3 | 25 | 80 % | 0.97 | 0.57 to 3.85 |
| 2.3 and above | 20 | 80 % | 0.99 | 0.71 to 1.09 |

The largest difference comes from the reading rule again. In that jet, at Mach 3, 5° and 1.05 times ambient, the first shock is near 1.9 d and 2.27 d was measured, 16 % off. The rule takes a stronger one at the end of the block. Without this point the largest difference is 43 %.

Six of the nine points that are missed are at Mach 2, with 5° and 20°. The shock lies 12 to 29 % too far upstream there. `fast` also has 80 % of the points within 10 %.

The larger block is kept in the software. The app and the solver's own messages say that the shock positions failed. A run with the plume takes about twice as long as before.

The two points at Mach 1.5 in [Fast solver against the measured shock position](#fast-solver-against-the-measured-shock-position) come out 2.3 % short and 3.3 % long at `fast`, and 2.7 and 2.6 % long at `fine`. On the demo nozzle the first shock stays at 0.49 d at `fine`. At `fast` the rule takes a later one at 1.79 d. The first shock is still there, at 0.47 d. Its share of the largest rise of ln p fell from 0.53 with the smaller block to 0.49, just below the half that the rule asks for.

A smaller share is no way out. With 0.34, 12 of the 45 jets were read again at `fine`, mostly the one with the lowest exit pressure of each nozzle. The late reading at Mach 3, 5° and 1.05 times ambient is put right (1.85 d), but three cones that are read correctly now get their internal shock instead, at 0.99, 0.39 and 0.82 d where 3.11, 2.44 and 2.57 d were measured. Internal shocks reach a share of 0.44 and first main shocks go down to 0.39, so no single share tells them apart. The rule stays at one half. On the demo nozzle at `fine` the share is 0.55, so that reading has little margin too.

`bsep outside` prints a WARNING with the first shock when a rise up to the chosen one lies within 0.15 of the rule's one half (`shock_doubt`). It does so for the demo nozzle. Of the 12 jets it marks five, among them the late reading at Mach 3 and the jet at Mach 2.5 and 20° that is 43 % off. `data/validation/plume_shock_rise_shares.csv` lists every rise of the 12 jets up to the one taken, with its share.

`data/validation/plume_shock_residuals_large_block.csv` lists every point.

## OpenFOAM at exit Mach numbers 2 to 3

### Plan

This section was written on 2026-12-22, before the runs. The Mach 1.5 jet above failed because its meshes were too coarse, so these runs start at the medium mesh of that plan.

| Case | Exit pressure over ambient | Measured l/d, Fig 8 |
|---|---:|---:|
| `jet_mach20_medium`, `jet_mach20_fine` | 3.13 | 2.95 |
| `jet_mach25_medium`, `jet_mach25_fine` | 4.13 | 4.28 |
| `jet_mach30_medium`, `jet_mach30_fine` | 2.66 | 4.25 |

The nozzles of these points end parallel to the axis, which is the even exit flow of the case. The points were read before the runs and are not part of the set for the fast solver. The meshes have 46 and 68 cells across the exit. Everything else is as in the plan of the first jets.

| Check | Limit |
|---|---|
| Averaged long enough, and a shock in every sample | as before |
| Shock position on the fine mesh | within 5 % of the measured value |
| Change of the shock position from the medium to the fine mesh | below 3 % |

### Results (2026-12-23)

GitHub Actions run 51188764761. All six runs had a shock in every sample and an average that stood still.

| Jet | Measured l/d | Medium, 46 cells | Fine, 68 cells | Fine against measured (limit 5 %) | Medium to fine (limit 3 %) |
|---|---:|---:|---:|---|---|
| Mach 2.0, 3.13 times ambient | 2.95 | 3.42 | 3.44 | +16.6 % **FAIL** | +0.5 % **pass** |
| Mach 2.5, 4.13 times ambient | 4.28 | 5.07 | 5.09 | +18.9 % **FAIL** | +0.3 % **pass** |
| Mach 3.0, 2.66 times ambient | 4.25 | 4.37 | 4.40 | +3.4 % **pass** | +0.6 % **pass** |

Two of three jets fail. The mesh is not the reason, because the position no longer moves with it. The end of the domain is ten diameters behind the exit and the pressure there shows no build-up. The cause is in [the search below](#search-for-the-cause-result).

The shock of the Mach 2.5 jet lies at the end of the region with the smallest cells, which stops at five diameters.

At these Mach numbers, take a shock position from OpenFOAM as good to about 20 %.

### Search for the cause: plan

This section was written on 2026-12-23, before the runs. The search is bounded to seven runs on a coarse mesh and at most two hours of computing.

What the stored runs and the report already show:

- The measured distance runs from the exit plane to the normal shock on the axis, and to the crossing of the shocks when there is no normal shock. The software reads the same place.
- The exit pressure of the report is the static pressure at the nozzle wall, worked out from the measured total pressure and the design Mach number. The case uses the same two numbers. The test gas is dry air.
- Fig 9 of the report gives a normal shock 0.7 exit diameters wide at Mach 2 and at Mach 2.5, and 0.2 or less at Mach 3.
- In OpenFOAM the shock closes to a point in all three jets. Behind it the pressure at Mach 2 is 3.3 times ambient, where a normal shock leaves 1.1 times. The jet that passes is the one whose normal shock is almost gone in the test.

So the question is why the normal shock is missing.

| Run at 30 cells across | Changed |
|---|---|
| `jet_mach20_coarse` | nothing |
| `jet_mach20_inlet` | Mach 1.96 at the same total pressure, the largest error that the report gives for its nozzles |
| `jet_mach20_domain` | domain twice as long and wide |
| `jet_mach20_minmod` | a scheme that smears more |
| `jet_mach20_laminar`, `jet_mach25_laminar`, `jet_mach30_laminar` | no turbulence model |

A change counts as the cause when the normal shock appears, seen as flow below the speed of sound on the axis, and the distance comes within 5 % of the measured one. The failed verdicts above stay in any case.

### Search for the cause: result

**The turbulence model is the cause at Mach 2.** It makes the layer round the jet mix too fast. The normal shock then disappears and the shock closes to a point further downstream. At Mach 2.5 the same change brings a normal shock as well, but that run did not settle, so the cause there is **NOT CHECKED**. GitHub Actions run 51216598710, 54 minutes of solver time in all.

| Run at 30 cells across | First shock, l/d | Over measured | Normal shock, width over exit diameter |
|---|---:|---:|---|
| Nothing changed | 3.40 | 1.15 | none |
| Mach 1.96 at the same total pressure | 3.49 | 1.18 | none |
| Domain twice as long and wide | 3.40 | 1.15 | none |
| Scheme that smears more | 3.39 | 1.15 | none |
| No turbulence model | 2.83 | 0.96 | 0.5 to 0.6, measured 0.73 |
| Mach 2.5, no turbulence model | 4.27 | 1.00 | 0.6 to 0.8, measured 0.70 |
| Mach 3.0, no turbulence model | 4.54 | 1.07 | none, measured 0.06 |

The Mach 2.5 run without turbulence model misses the averaging limit, with 2.7 % between its halves against 2 %. Its distance reads **NOT CHECKED** by the rule of this page.

Ruled out:

- the inflow. The report gives its contoured nozzles an error of up to −0.04 in Mach number. That moves the shock further downstream, so it makes the miss larger
- total against static pressure, and the definition of the distance. Both are the same in the report and in the case
- the gas. The test used dry air, and the case has its ratio of heat capacities of 1.4
- the mesh, the size of the domain and the scheme

This does not mean that a jet is free of turbulence. At Mach 3 the run without the model is worse, 7 % against 3 %. The model used here, k-omega SST, has no correction for mixing at supersonic speed. A model with one was not tried.

The plume cases keep the turbulence model and the failed verdicts stay. The flow inside the nozzle, the thrust and the wall pressure do not depend on this layer.

## Nozzles other than the demo

### Plan

Written on 2026-12-27, before the runs. `bsep cfd run --engine FILE --kind nozzle_plume` takes any engine file, and so far only the demo nozzle has been run at full mesh. These three have other sizes, pressures, gases and contours.

| Engine file | Chamber pressure | Throat radius | Contour |
|---|---:|---:|---|
| `configs/example_1kN_50bar.yaml` | 50 bar | 6.4 mm | parabola, area ratio 7 |
| `configs/example_2kN_30bar_lox_methane.yaml` | 30 bar | 11.9 mm | parabola, area ratio 5 |
| `configs/published/aerojet_kee6_calorimeter.yaml` | 104 bar | 6.5 mm | cone, area ratio 5.4 |

Each is run with 30 and 44 cells across the exit radius. The limits are those of the demo nozzle, unchanged.

| Check | Limit |
|---|---|
| Thrust averaged long enough, third against fourth quarter of the run | within 0.1 % |
| Mass flow, 44 cells, against the 2-D nozzle flow | within 1 % |
| Thrust in vacuum, 44 cells, against the 2-D nozzle flow | within 1 % |
| Mass flow and thrust, 30 to 44 cells | below 1 % |

This compares two calculations of the same frictionless flow. No measurement of these nozzles is in it, so a pass does not validate the thrust of a real engine.

### Results (2026-12-27, read again on 2026-12-28)

GitHub Actions run 52166761440, OpenFOAM v2606. Every check is worked out again by `python tools/compare_plume.py`. All three nozzles keep all limits. **In the first reading the published cone failed two of them**, because of a fault in the reading function that is described below.

| Nozzle | Quantity | 30 cells | 44 cells | 2-D nozzle flow | 44 cells against 2-D (limit 1 %) | 30 to 44 cells (limit 1 %) |
|---|---|---:|---:|---:|---|---|
| 1 kN, 50 bar | Mass flow, kg/s | 0.4073 | 0.4073 | 0.4065 | +0.19 % **pass** | −0.01 % **pass** |
| | Thrust in vacuum, N | 1074.3 | 1074.9 | 1073.1 | +0.17 % **pass** | +0.06 % **pass** |
| 2 kN, 30 bar, LOx/methane | Mass flow, kg/s | 0.8065 | 0.8060 | 0.8047 | +0.17 % **pass** | −0.06 % **pass** |
| | Thrust in vacuum, N | 2150.2 | 2150.5 | 2147.1 | +0.16 % **pass** | +0.01 % **pass** |
| Published cone, 104 bar | Mass flow, kg/s | 0.7872 | 0.7881 | 0.7881 | +0.00 % **pass** | +0.12 % **pass** |
| | Thrust in vacuum, N | 2096.2 | 2099.8 | 2100.6 | −0.03 % **pass** | +0.17 % **pass** |

All runs were averaged long enough. Mass flow and thrust each change by at most 0.05 % between the last two quarters, against a limit of 0.1 %.

The 2-D nozzle flow hardly depends on its own mesh. From `fast` to `fine` its mass flow and thrust change by at most 0.11 % on these three nozzles.

<a id="exit-area"></a>

### Exit area corrected

The exit plane is written with the values of the last cells, which belong to the middle of those cells. The reading function multiplied them by the area of the exit. In a nozzle that still opens, the area at the middle of the last cells is smaller, so mass flow and thrust came out too high. The function now uses the area where the values belong, and adds the pressure on the last half cell of wall to the thrust. The runs are the same and the limits are unchanged. The correction was found in a review after the cone had failed.

| 44 cells | Mass flow against 2-D, first reading | Corrected | Thrust in vacuum against 2-D, first reading | Corrected |
|---|---|---|---|---|
| 1 kN, 50 bar | +0.93 % pass | +0.19 % pass | +0.83 % pass | +0.17 % pass |
| 2 kN, 30 bar, LOx/methane | +0.90 % pass | +0.17 % pass | +0.79 % pass | +0.16 % pass |
| Published cone, 104 bar | +1.77 % **FAIL** | +0.00 % pass | +1.54 % **FAIL** | −0.03 % pass |

Two things show that the first reading was wrong, and neither uses the 2-D nozzle flow:

- **1-D choked flow.** It is 0.4089, 0.8095 and 0.7996 kg/s, and a frictionless nozzle cannot pass more. The first reading was above it on all three nozzles. The corrected values are 0.4 to 1.4 % below.
- **Flow into the chamber.** What goes in has to come out. At 44 cells the first reading of the exit was 1.0, 1.2 and 2.0 % above the flow through the inlet of the same run. The corrected one is 0.3, 0.5 and 0.2 % above it. That rest is not explained.

The fault was in the demo nozzle and the [chosen bell](bell-cfd.md) too, and both were read again. No verdict changed there. Shock positions and wall pressures do not use this area.

A test puts a known mass flow through a cone and reads it back within 0.001 %.

## Is there thrust to gain by reshaping the demo nozzle?

Fast solver without the plume, 34 shapes of the demo nozzle, `data/verification/plume/demo_nozzle_scan.csv` (2026-12-22). Change of thrust per mass flow against the start (24 and 9 deg, 85 % length, area ratio 6). Friction and the weight and heat load of a longer nozzle are left out, so a longer nozzle looks better here than it is.

| Changed | Range | Best found | Gain |
|---|---|---|---|
| Bell angles | start angle 20 to 32 deg, exit angle 5 to 13 deg | 24 and 11 deg | 0.03 % in vacuum, 0.01 % at `fine` |
| Area ratio, at sea level | 4.5 to 8 | 6, the start | none |
| Length at area ratio 6, at sea level | 70 to 100 % of the 15 deg cone | 100 % | 0.8 % |

The mesh difference of the OpenFOAM thrust is 0.07 %, so a gain from the angles is too small to confirm. Poor angles do cost thrust: 32 and 5 deg lose 0.6 % in vacuum. The only gain large enough to check comes from length, and it has no optimum without a price for length.
