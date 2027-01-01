---
stage: cooling
no_source: "the page describes how to run cases. The exact answers it compares with are worked out in the code"
facts:
  Gives: 3-D flow in a coolant ring, solved by OpenFOAM and set beside the one-dimensional model
  features: [D08, D03]
  Known error: Duct friction within 0.4 % and porous pressure drop within 0.02 % of exact values
  Not covered: Rings, ducts, free jets and the demo nozzle with its plume. No channel or injector case yet
  Command line: "`bsep cfd`"
  Code: "`bsep_sim/cfd/openfoam.py`, `bsep_sim/cfd/cases.py`, tests in `tests/test_cfd_openfoam.py` and `tests/test_cfd_jobs.py`"
moved:
  run-a-case: [cases, command-line]
  before-you-start: [finding-openfoam]
  use-it-from-python: [python-interface]
  use-it-from-the-server: [server-interface]
  memory-and-time: [memory-and-time-estimate]
  checks: [check-against-exact-answers]
  run-on-github: [runs-on-githubs-machines]
---
# Run CFD with OpenFOAM

The models in this software are fast because they are simple. This page is for checking one of them with a full 3-D flow solution. The software writes the case, runs it, follows it and puts the result beside its own answer.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

OpenFOAM is a separate program and is optional. Everything else works without it. In the app the runs are on the Results tab under **Solver runs**. They can be started, stopped, carried on and compared there. OpenFOAM itself is installed outside the app.

## Before you start

Install OpenFOAM v2406 or later from openfoam.com. The software uses the first of these that it finds.

1. The command in the environment variable `BSEP_OPENFOAM`. `{cwd}` in it stands for the case folder, so a container works, as in `docker exec -w {cwd} NAME openfoam2606`.
2. An OpenFOAM environment that is already loaded in the terminal.
3. An `openfoam` program on the path.
4. The usual install folders on macOS and Linux.

## Run a case

```bash
bsep cfd list                                             # cases that come with the software
bsep cfd predict --engine my_engine.yaml                  # size of the case and the answer of the simple model
bsep cfd run my_case --engine my_engine.yaml --nprocs 4   # write it and run it
bsep cfd run my_nozzle --engine my_engine.yaml --kind nozzle_plume --nprocs 4   # nozzle and plume of the engine
bsep cfd status my_case                                   # how far it is
bsep cfd results my_case                                  # beside the prediction
bsep cfd fields my_case my_pictures                       # pressure, speed and temperature as PNG
```

An engine file gives the inlet ring of its first cooling circuit, with straight branches in place of the channels. `--kind manifold_ring_time` solves it step by step in time, and `--kind nozzle_plume` takes the [nozzle with its plume](#your-own-nozzle). The named cases are ducts with an exact answer, the two rings of [Manifold CFD](../verification/manifold-cfd-results.md), two chosen [ring shapes](../verification/manifold-optimisation.md), and the jets and demo plume of [Nozzle and plume CFD](../verification/plume-cfd.md). Names that end in `_time` are solved step by step in time. Use those when the steady solver does not settle.

<a id="your-own-nozzle"></a>

### Your own nozzle

`--kind nozzle_plume` solves the chamber, the nozzle and the plume of an engine file in time, with frictionless walls. Two answers are worked out before the run and set beside it: the mass flow of 1-D flow, and the mass flow and thrust of the software's own [2-D nozzle flow](fast-cfd.md).

| Check | Limit |
|---|---|
| Mass flow and thrust, third against fourth quarter of the run | each within 0.1 % |
| Mass flow against the 2-D nozzle flow | within 1 % |
| Thrust in vacuum against the 2-D nozzle flow | within 1 % |

The limits of 1 % are those of the medium mesh in [Nozzle and plume CFD](../verification/plume-cfd.md), written before that comparison. They hold from 88 cells across the exit. That is the usual mesh here, given as 44 cells across the exit radius. A coarser run shows its numbers and reads **NOT CHECKED**.

[Three nozzles other than the demo](../verification/plume-cfd.md#nozzles-other-than-the-demo) were run this way and are within 0.2 % of the 2-D nozzle flow. A run made with an older version of the software reads **NOT CHECKED**, because its mass flow and thrust came out up to 3 % too high. Make the case again.

A nozzle that separates also reads **NOT CHECKED**, because frictionless walls cannot show it. So does an engine for vacuum, where the software cannot say whether the flow separates. The shocks of the plume are not judged. This compares two calculations, and no measurement is in it.

### Gas side, one cooling channel, one injector passage

`--kind gas_side`, `coolant`, `injector_ox` and `injector_fuel` build a case of an engine file, here or under Results, Solver runs. All four are UNVALIDATED. Only `gas_side` has been compared with a measurement, on one nozzle run (below).

| Kind | What it solves | Set beside it | What to know |
|---|---|---|---|
| `gas_side` | axisymmetric k-omega SST gas flow from the injector face to the exit, wall held at the gas-side surface temperature of the 1-D cooling march | mass flow and heat flux of the march | the heat flux reads low at and after the throat, see below. The wall temperature is taken from the march and is not solved for, so the two heat fluxes are not like for like |
| `coolant` | conjugate heat transfer of one channel pitch, unrolled | hot-wall temperature, pressure drop, outlet temperature and heat of the march | a gabled or filleted section becomes a rectangle of equal area, the walls are smooth, split channels are refused |
| `injector_ox`, `injector_fuel` | single-phase flow through one round hole or annulus | pressure drop and discharge coefficient of the sizing | swirl and pintle elements are refused, they need a two-phase run |

#### Gas side: energy equation and measurement

The solver has no viscous work of its own. Function objects add div(muEff grad(U^2/2)), its boundary layer form, to the energy equation each step (v1912 ran it, v2606 has not been tried). A run compares the enthalpy the gas loses between inlet and outlet with the heat into the wall. On the demo engine they differ by 0.1 %. Above 5 % the heat flux is marked NOT USABLE and no result file is written. With an adiabatic wall on the demo engine (24 cells across) the total temperature outside the boundary layer stays within 1 K of the inlet's.

Run 262 of JPL TR 32-415 (heated air, 5.2 bar, 843 K, cooled wall, 18 in cooled approach), `python3 tools/gas_side_jpl_cfd.py run262 262`, 48 cells across, 2026-12-30:

| Where (A/A*) | CFD over measured heat flux | Bartz over measured |
|---|---:|---:|
| 6.4 to 1.9, before the throat | 1.00 to 1.43 | 1.3 to 2.1 |
| 1.5 to 1.02, before the throat | 0.73 to 0.76 | 1.6 to 1.8 |
| throat | 0.67 | 1.97 |
| 1.02 to 2.1, after the throat | 0.58 to 0.83 | 1.7 to 2.2 |

Mass flow is 1.180 kg/s against 1.160 measured. The momentum thickness 1.25 in before the nozzle is 1.8 mm against 1.5 mm measured. y+ is 0.97. 72 cells across changes no station by more than 0.02 in CFD over measured. The wall temperature is the measured one and nothing was fitted. Air viscosity is Sutherland's at the total temperature with the case's T^0.6, and Pr is 0.70.

The demo engine at the throat, 48 cells across (72 gives 0.86 with the march's wall):

| Wall temperature | CFD | 1-D march (Bartz) |
|---|---:|---:|
| that of the march, 1573 K at the throat | 0.85 MW/m2 | 10.16 MW/m2 |
| 1573 K everywhere | 3.3 MW/m2 | |
| 1163 K everywhere | 7.0 MW/m2 | |

The march's wall is hottest at the throat, and the gas that arrives there has been cooled by the colder wall upstream. So the CFD reads far less with that wall than with an even one. Coupling the wall temperature to the CFD has not been done.

A finished run of these kinds offers a result file (`result.yaml` and its tables) for [Outside results](outside-results.md). It holds no limits, so every value reads NOT CHECKED until you set one before a run.

Code: `bsep_sim/cfd/gas_case.py` (`cfd/gas_case.py`), `cfd/coolant_case.py`, `cfd/orifice_case.py`.

#### Coolant channel: energy balance and mesh

A run compares the heat into the hot face with the enthalpy the coolant gains. Above 2 % it reads NOT USABLE and gives no result file. On OpenFOAM 2606 the demo engine gave:

| Mesh | Cells | Balance | Hottest section | Pressure drop | Coolant outlet | Heat of the circuit |
|---|---|---|---|---|---|---|
| `demo_coolant_coarse` | 126,000 | 0.04 % | 1166 K | 1.20 bar | 401.8 K | 209.9 kW |
| `demo_coolant_medium` | 411,000 | 0.04 % | 1160 K | 1.23 bar | 401.9 K | 210.2 kW |
| 1-D march | | | 1163 K | 7.4 bar, rough walls | 404.4 K | 215.7 kW |

The walls of the case are smooth, so the two pressure drops do not compare. Both sides of this comparison are calculations, so it is no check against measurement.

With tables the coolant's cp varies, so the solver's temperature is the enthalpy over a constant cp, which conserves heat across the wall. The T files of a run therefore do not hold kelvin. The metal conductivity is averaged across the cp peak of IPA, which moves metal temperatures there by at most 8 K. The two sides of the channel pitch pass no heat.

### Stop and carry on

```bash
bsep cfd stop my_case           # writes the fields and ends
bsep cfd run my_case            # carries on from there
```

Everything is in the case folder, so you can move it to another computer and carry on. The number of processes stays as it was.

### Memory and time

The need is estimated before the run. The run is refused if the estimate and 1 GB more do not fit in the free memory. These were measured on a machine with two cores, with 4 processes.

| Case | Cells | Time | Peak memory |
|---|---:|---:|---:|
| `duct_fine` | 278,528 | 28 s | 0.75 GB |
| `square_ring_coarse` | 198,440 | 15 min | 0.70 GB |
| `square_ring_fine` | 1,437,912 | 2 h 19 min | 2.79 GB |
| `demo_ring_medium` | 494,088 | 43 min | 1.16 GB |
| `demo_ring_medium_time` | 494,088 | 1 h 38 min | 1.25 GB |
| `demo_even_medium_time` | 536,160 | 1 h 50 min | 1.34 GB |
| `demo_small_medium_time` | 823,938 | 2 h 12 min | 1.82 GB |
| `jet_mach15_medium` | 33,517 | 32 min | 0.53 GB |
| `demo_plume_medium` | 63,904 | 1 h 53 min | 0.68 GB |

### Stop and crash, tried with the real solver

This was done on 2026-12-22 with OpenFOAM v2606 on the coarse square ring, with 2 processes on a Linux machine.

| What was done | Result |
|---|---|
| Stop while the solver runs | `stopped` after 3.8 s with the fields written, and carried on from there |
| Stop while the mesh is made | `stopped` after 1.0 s, and starts again |
| Stop in the first second of the solver | `stopped` after 3.2 s |
| Runner killed, then stop | `interrupted` with the solver still going. It ended 1.4 s after the stop with the fields written |
| Solver held still so that it cannot answer, then stop | ended by the runner after the waiting time, no process left |
| The same without a runner, stop twice | ended by the second stop, no process left |

OpenFOAM ignores a change of `controlDict` made less than 5 s after the change before. A stop early in a run was lost for that reason, so the request is now dated 10 s ahead.

## Read the result

Each check compares the CFD with the simple model and a limit.

| Status | Meaning |
|---|---|
| pass, fail | inside or outside the limit |
| no limit | the number is given for information |
| NOT CHECKED | the run did not finish, is too short to judge, or holds values that are not numbers. The reason is given |

Look at `flow_settled` first. If the flow has not settled, the other numbers are averages of something that is still moving.

## Run on GitHub

`--github` runs a named case on a free GitHub machine. It needs the `gh` program, logged in, with write access to the repository.

```bash
bsep cfd run my_case --case square_ring_medium_time --github
bsep cfd status my_case
```

The run and its results are public. A case built from an engine file is refused for that reason. One case can take about 10 hours, and results stay for 7 days. A run that is stopped on GitHub cannot be carried on.

One request at a time starts or fetches a GitHub job. The folder holds a lock file, `.github.lock`, that the system lifts when the program ends. A second start is refused, and a second look at the job gives the last known state. The start is written down before GitHub is asked, and taken back when GitHub refuses. If the program ends in between, the run is looked for by its tag, and after 2 minutes without one the case can be started again. A job that GitHub never lists ends as failed after 20 minutes. When the answer to a start is lost on the way, the job stays `queued` and its run is looked for by its tag. If GitHub lists none after two minutes, the case can be started again.

Results go into the job folder only after the whole archive has been read, and before the job is marked as ended. A damaged archive leaves nothing behind, and the fetch can be tried again.

The actions of the workflow are pinned to the commits that ran on 2026-12-22, so an update of them is a change in this repository.

## Use it from Python

```python
from bsep_sim.cfd import cases, openfoam

openfoam.write_case(cases.build("square_ring_coarse"), "my_case")
job = openfoam.run("my_case", nprocs=4)         # waits until the case ends
result = cases.read("my_case")
```

`openfoam.status` and `openfoam.stop` work from another program while the case runs. The state is kept in `job.json` in the folder.

| State | Meaning |
|---|---|
| `written` | ready to run |
| `queued` | waiting on GitHub |
| `running` | the entry `stage` names the program that is running |
| `stopped`, `interrupted`, `failed` | can be run again and carries on from the last fields. `error` holds the end of the log |
| `finished` | done. `converged` says whether the solver met its own limits |

## Use it from the server

The [calculation server](live-server.md) runs one case at a time, also when the app is open in more than one window: a lock file in the folder of the runs lets one window start at a time. The case goes on when the app is closed.

| Request | Purpose |
|---|---|
| `GET /api/cfd` | whether OpenFOAM and GitHub can be used, and the free memory |
| `GET /api/cfd/cases` | named cases with their size and estimate |
| `POST /api/cfd/predict` | size, estimate and the answer of the simple model |
| `GET /api/cfd/jobs`, `GET /api/cfd/jobs/{id}` | all cases, or one |
| `POST /api/cfd/jobs` | write a case and start it |
| `POST /api/cfd/jobs/{id}/start`, `/stop` | carry on or stop |
| `GET /api/cfd/jobs/{id}/history`, `/results`, `/log` | residuals, checks, end of the log |
| `GET /api/cfd/jobs/{id}/fields/{plane}` | pressure and speed on a plane, and for a coolant run the temperature of metal and coolant. `?format=png` gives a picture |
| `GET /api/cfd/jobs/{id}/case.zip` | input files |

Send `{"case": "duct_coarse"}` for a named case, or `{"config": {...}, "kind": "manifold_ring"}` for a design. The fields `nprocs`, `time_limit_h` and `where` are optional.

## Code

| Module | What it does |
|---|---|
| `bsep_sim/cfd/openfoam.py` | finds and runs OpenFOAM |
| `bsep_sim/cfd/cases.py` | the named cases |
| `bsep_sim/cfd/duct_case.py`, `bsep_sim/cfd/manifold_case.py`, `bsep_sim/cfd/plume_case.py` | how each case is written |
| `bsep_sim/cfd/jobs.py` | jobs of the app |
| `bsep_sim/cfd/github.py` | runs on GitHub |
| `bsep_sim/cfd/fields.py` | pictures of the result |

## Checks

The laminar flow in a square duct has an exact friction, and a porous block has an exact pressure drop.

| Quantity | 16 cells across | 32 cells across | Limit at 32 |
|---|---:|---:|---:|
| Duct friction, \(f \, Re\) = 56.908 | −1.43 % | −0.38 % | 1 % |
| Porous pressure drop | −0.09 % | −0.02 % | 0.5 % |

These show that the runner and the solver work together. They do not show that a turbulence model is right for your case.
