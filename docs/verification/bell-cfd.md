---
stage: nozzle
facts:
  Compares: "The bell that [`bsep nozzle`](../models/nozzle-optimise.md) gives the demo engine for a length of 290 mm with OpenFOAM, beside the starting nozzle"
  Result: The bell gains 1.33 % of thrust in OpenFOAM, against 1.30 % from the 2-D nozzle flow. All 15 checks of thrust, wall pressure and separation are inside their limits. The speed of the exhaust failed [its own check](../models/exhaust-loads.md#small-engine)
  Not covered: UNVALIDATED. No measured thrust is involved, and the nozzle walls are without friction
  Command line: "`bsep cfd run DIR --case demo_bell_medium`"
  Code: "`bsep_sim/cfd/plume_case.py`, `tools/compare_bell.py`, results in `data/verification/nozzle_optimise/`"
---
# Chosen bell in OpenFOAM

The bell was chosen with the characteristic net and checked with the software's own [2-D nozzle flow](../models/fast-cfd.md). Both leave out the turbulence and the plume. This page puts the starting nozzle and the chosen bell through OpenFOAM, which shares no code with either.

## Plan

This section was written on 2026-12-22, before the runs.

| Case | Nozzle | Cells across the exit |
|---|---|---:|
| `demo_plume_coarse`, `demo_plume_medium` | demo engine as it is, area ratio 6, 259.8 mm long | 60, 88 |
| `demo_bell_coarse`, `demo_bell_medium` | chosen bell, area ratio 5.366, 276.6 mm long | 60, 88 |

The solver is `rhoCentralFoam` of OpenFOAM v2606 with the settings of [Nozzle and plume CFD](plume-cfd.md). The nozzle walls are frictionless, so the runs are compared with the gain before friction. The demo nozzle ran once already. It is run again because the exit plane and the wall are now sampled 200 times in a run, where the exit was sampled eight times and the wall not at all.

### Known before the runs

- The earlier runs of the demo nozzle gave 2228.0 and 2230.2 N s/kg of thrust at sea level over mass flow, on the coarse and the medium mesh. The change is 0.10 %.
- A trial of the chosen bell with 20 cells across the exit, on a run half as long, gave 2249 N s/kg. That is 0.8 % above the medium run of the demo nozzle on another mesh. It was made to test the sampling.
- The 2-D nozzle flow gives a gain of 1.34 % at `fast` and 1.30 % at `fine`. The characteristic net gives 1.27 %.

### Limits

Thrust is the thrust at sea level over the mass flow of the same run. The second half of each run counts.

| Check | Limit |
|---|---|
| Averaged long enough, third against fourth quarter of the run | thrust within 0.1 % |
| Gain of the chosen bell | larger than the change between the meshes of either nozzle, on both meshes |
| Gain on the medium mesh against the 2-D nozzle flow at `fine` | within 0.2 points of 1.30 % |
| Thrust, coarse to medium, each nozzle | within 0.3 % |
| Wall pressure from the throat to the exit, medium mesh against the 2-D nozzle flow, each nozzle | rms difference within 0.5 % of the chamber pressure, largest within 2 % |
| Wall pressure, coarse to medium, each nozzle | rms difference within 0.5 % of the chamber pressure |
| Exit wall pressure of the chosen bell over the separation pressure | at least 1.26 |

A run that did not finish or was not averaged long enough makes every check that uses it NOT CHECKED.

## Results (2026-12-23)

GitHub Actions run 51176942384. Records in `data/verification/nozzle_optimise/cfd/`, every check worked out again by `python tools/compare_bell.py`.

| Check | Limit | Result | |
|---|---|---|---|
| Averaged long enough, four runs | 0.1 % | 0.001 to 0.009 % | pass |
| Gain on the coarse and the medium mesh, against the change between the meshes | above 0.09 % | 1.36 and 1.33 % | pass |
| Gain on the medium mesh against 1.30 % | within 0.2 points | +0.04 points | pass |
| Thrust, coarse to medium, start and bell | 0.3 % | 0.09 and 0.06 % | pass |
| Wall pressure against the 2-D nozzle flow, rms, start and bell | 0.5 % of chamber pressure | 0.46 and 0.35 % | pass |
| The same, largest difference | 2 % of chamber pressure | 1.94 and 1.76 % | pass |
| Wall pressure, coarse to medium, start and bell | 0.5 % of chamber pressure | 0.22 and 0.16 % | pass |
| Exit wall pressure of the bell over the separation pressure | at least 1.26 | 3.35 | pass |

| Medium mesh | Start | Chosen bell |
|---|---:|---:|
| Cells | 63,904 | 65,092 |
| Mass flow, kg/s | 1.3294 | 1.3238 |
| Thrust at sea level, N | 2965.7 | 2992.7 |
| Thrust over mass flow, N s/kg | 2230.9 | 2260.6 |
| First shock, exit diameters | 0.51 | 1.88 |

The wall pressure of the starting nozzle passes narrowly. Its largest difference is 1.94 % against a limit of 2 %.

The position of the first shock is not one of the checks. For the bell it had not settled, with 9 % between the third and the fourth quarter of the run.

![Start: pressure and speed on the medium mesh](img/bell_cfd/start.png)

![Chosen bell: pressure and speed on the medium mesh](img/bell_cfd/bell.png)

## What this does not show

- The nozzle walls are frictionless in every solver compared here. With friction the 2-D nozzle flow leaves 1.03 % of gain.
- The three methods treat the exhaust as one perfect gas without reactions.
- No measured thrust is involved.
- The speed of the exhaust behind these nozzles has its own check in the same runs, and it [failed](../models/exhaust-loads.md#small-engine). The 15 checks here cover thrust, wall pressure and separation.
