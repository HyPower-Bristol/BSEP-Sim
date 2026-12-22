---
stage: nozzle
facts:
  Compares: "The bell that [`bsep nozzle`](../models/nozzle-optimise.md) gives the demo engine for a length of 290 mm with OpenFOAM, beside the starting nozzle"
  Result: Planned. The limits below were written before the runs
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
