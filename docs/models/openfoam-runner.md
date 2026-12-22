# OpenFOAM runner

**Code:** `bsep_sim/cfd/openfoam.py` (runner), `cases.py` (the cases), `manifold_case.py`, `duct_case.py`, `fields.py` (pictures), `jobs.py` (the app's jobs), `github.py` (runs on GitHub), `bsep_sim/server/cfd_jobs.py` (REST).
**Tests:** `tests/test_cfd_openfoam.py`, `tests/test_cfd_jobs.py`. They need no OpenFOAM and no network.

BSEP-Sim writes an OpenFOAM case, finds an installed OpenFOAM, checks that the machine has the memory, runs the case, records progress and residuals, stops and resumes, and reads the results and fields back beside the fast model. The same case can run on the user's own computer or, for the named cases, on a free GitHub machine. OpenFOAM is an optional outside program. Without it the rest of the suite works as before and the runner says what to install.

## Cases

| Source | What | Where it can run |
|---|---|---|
| Named case (`bsep cfd list`) | published, made-up or demo geometry | own computer or GitHub |
| Engine config, kind `manifold_ring` | the inlet ring of cooling circuit 0, with straight stubs in place of the channels and a porous zone sized to the calculated jacket drop | own computer |

Names ending in `_time` are time-resolved versions of the rings, for flows that do not settle in the steady solver. `demo_even_...` and `demo_small_...` are the two rings chosen in [manifold optimisation](../verification/manifold-optimisation.md). `jet_...` and `demo_plume_...` are compressible, see [nozzle and plume CFD](../verification/plume-cfd.md). They use `rhoCentralFoam`.

## Command line

`bsep cfd` and `python -m bsep_sim.cfd` are the same command.

```
bsep cfd list                                      # named cases, cell counts, estimated memory and time
bsep cfd predict --case square_ring_coarse         # size and the 1-D or exact answer, without a run
bsep cfd predict --engine engine.yaml --cells-across 16
bsep cfd write DIR --engine engine.yaml            # write the case files only
bsep cfd run DIR --case duct_coarse --nprocs 4 --time-limit 18000
bsep cfd run DIR --engine engine.yaml --nprocs 4
bsep cfd status DIR
bsep cfd stop DIR
bsep cfd run DIR                                   # resume a stopped run
bsep cfd history DIR                               # residuals and watched quantities against the iteration
bsep cfd results DIR                               # beside the prediction
bsep cfd fields DIR OUT                            # pressure and speed pictures as PNG
bsep cfd run DIR --case duct_coarse --github       # on GitHub, then status, results and fields as above
bsep cfd fetch DIR RUN CASE                        # results of a GitHub run started some other way
bsep cfd jobs                                      # jobs started from the app
```

## Finding OpenFOAM

The first of these that exists is used:

1. the command in the environment variable `BSEP_OPENFOAM`. The text `{cwd}` in it is replaced by the case folder, so a container works: `docker exec -w {cwd} NAME openfoam2606`
2. a sourced OpenFOAM environment (`WM_PROJECT_DIR` set and `simpleFoam` on the path)
3. an `openfoam` launcher on the path
4. the usual install folders on macOS and Linux

The cases use the openfoam.com releases (v2406 and later).

## Python interface

```python
from bsep_sim.cfd import openfoam as of, cases
of.write_case(cases.build("square_ring_coarse"), folder)
job = of.run(folder, nprocs=4, time_limit=3600, progress=callback)   # blocks, call it from a worker thread or process
of.status(folder)       # safe from any process while the job runs
of.stop(folder)         # the solver writes its fields and ends at the next iteration
of.run(folder)          # carries on from the last written fields
cases.read(folder)      # results beside the prediction
```

Everything the runner needs is in the folder. A stopped folder can be moved to another machine and resumed there. The number of processes is fixed when the mesh is split and is kept on resume.

`job.json` in the folder holds the state. The callback gets the same dictionary.

| Key | Meaning |
|---|---|
| `state` | `written`, `running`, `stopped`, `finished`, `failed`, `interrupted` (recorded as running, but its process is gone). A case stopped while its mesh is made is `stopped`. A stopped, interrupted or failed job can be resumed. Runs on GitHub also have `queued` |
| `stage` | program that is running: `blockMesh`, `checkMesh`, `decomposePar`, `simpleFoam` |
| `time`, `end`, `dt` | iterations done, iterations planned, step. Seconds of flow time in a time-resolved case |
| `residuals` | initial residual of each field in the last iteration |
| `converged` | the solver met its own residual limits |
| `solver_seconds`, `seconds_left` | wall time in the solver so far, and the time left at the same rate |
| `peak_rss_gb` | highest memory of all solver processes together |
| `estimate`, `machine` | memory and time estimate, and the machine's cores and memory at the start |
| `stop_reason`, `error` | why it stopped, or the last lines of the log |
| `created`, `updated` | times in seconds since 1970. A running job is updated every few seconds |
| `where`, `run_id`, `url` | `github`, the run number and its page, for a run on GitHub |
| `meta` | what the case is: `kind`, and the geometry `cases.read` needs |

`OpenFOAMError` carries a message that can be shown to the user. Calling `run` on an interrupted job carries on from the last written fields. A job that is running is not started a second time. Where the runner was closed and its solver is still going, `run` says so and `stop` tells the solver to write and end. The app shows such a job as `interrupted` with `solver_alone`, counts it as using the computer, and lets it be stopped. A solver that does not end within 2 minutes of the request (or 20 of its own steps when they are longer) is ended, and the case resumes from the fields it wrote last. Where its runner is gone, a second stop after that time ends it. Only the process group of that solver is reached. A solver inside a container is outside that group, so end it in the container.

`cases.monitor(folder)`, `of.residuals(folder)` and `cases.field(folder, plane)` return the histories and pictures that the server sends.

## Server interface

The routes are under `/api/cfd` on the [live server](live-server.md), which answers this computer only. A job is a folder in `runs/cfd/`, run by its own process, so it goes on when the app is closed and is listed again when the app opens. One job at a time runs on the computer.

| Request | Body | Reply |
|---|---|---|
| `GET /api/cfd` | | `openfoam` `{found, source, message}`, `github` `{found, message, note}`, `machine` `{cores, total_gb, available_gb}`, `reserve_gb`, `engine_kinds`, `defaults` |
| `GET /api/cfd/cases` | | `cases`: `name`, `title`, `kind`, `cells`, `iterations`, `estimate` `{memory_gb, seconds}` on 4 processes. The first call takes about 15 s |
| `POST /api/cfd/predict` | a source | size, `estimate` and `prediction` (the 1-D or exact answer). An engine takes about 10 s |
| `GET /api/cfd/jobs` | | `jobs`, newest first, short form |
| `POST /api/cfd/jobs` | a source, `nprocs`, `time_limit_h`, `where` (`local` or `github`), `start` (default true) | the job, `started`, and `not_started` with the reason when it was written but could not start |
| `GET /api/cfd/jobs/{id}` | | the job (`job.json` as above) with `id`, `folder`, `can_start`, `can_stop`, `planes` |
| `POST /api/cfd/jobs/{id}/start` | `nprocs`, `time_limit_h`, `where` | the job. Starts a written job or resumes a stopped one |
| `POST /api/cfd/jobs/{id}/stop` | | the job. The solver writes its fields and ends at the next iteration |
| `GET /api/cfd/jobs/{id}/history?points=400` | | `residuals` `{iteration, fields: {p: [...]}}` and `monitor` `{iteration, series: [{name, quantity, unit, values}]}` |
| `GET /api/cfd/jobs/{id}/results` | | the CFD beside the 1-D or exact values, with `checks` `{name: {value, limit, ok, status}}`, status `pass`, `fail`, `no limit` or `NOT CHECKED`. A run that did not finish, is shorter than the window that is judged, or holds values that are not numbers gives its reason in `not_checked`, `flow_settled` null and every check NOT CHECKED |
| `GET /api/cfd/jobs/{id}/fields/{plane}` | | `iteration`, `x`, `y` (mm), `triangles` (three indices each), `p` (bar), `speed` (m/s), `labels`, `quantities`. `?format=png` gives a picture |
| `GET /api/cfd/jobs/{id}/log?stage=simpleFoam` | | `text` (the end of the log), `stage`, `stages` |
| `GET /api/cfd/jobs/{id}/case.zip` | | the OpenFOAM input files |

A source is `{"case": "duct_coarse"}` for a named case, or `{"config": {...engine...}, "kind": "manifold_ring", "cells_across": 16, "iterations": 3000}` for a design. Everything after `config` is optional.

To follow a job, ask for `/jobs/{id}` every 2 seconds. A new job is `starting` for a moment and then `running`. `time / end` is the progress and `seconds_left` the time left. The field pictures are written every 100 to 500 iterations and at the end, so they can be shown while the case runs. `can_start` and `can_stop` say which buttons apply. Before a run, compare `estimate.memory_gb` plus `reserve_gb` with `machine.available_gb`.

Errors have the server's usual form `{"error": {"code", "message", "errors": [{path, message}]}}`:

| HTTP | `code` | Meaning |
|---|---|---|
| 404 | `not_found` | no such job, or no log yet |
| 409 | `busy` | another job is running on this computer |
| 422 | `invalid_input` | a field is wrong, `errors` names it |
| 422 | `cfd` | the message says why: OpenFOAM missing, not enough memory, no results yet |

`tests/test_cfd_jobs.py::test_job_through_the_server` is a worked example of the whole sequence.

## Memory and time estimate

Before a run the memory and time are estimated from the cell count, and the run is refused when the estimate plus 1 GB is more than the memory available. The constants are planning figures measured on the runs below. They have no effect on the results.

Measured so far (hosted Linux machine, 4 processes on 2 physical cores, OpenFOAM v2606):

| Case | Cells | Iterations | Solver time | Per cell, iteration and process | Peak memory |
|---|---|---|---|---|---|
| `duct_coarse` | 34,816 | 113 | 3.2 s | 3.3 µs | 0.39 GB |
| `duct_fine` | 278,528 | 108 | 28 s | 3.8 µs | 0.75 GB |
| `square_ring_coarse` | 198,440 | 3000 | 877 s | 5.9 µs | 0.70 GB |
| `square_ring_medium` | 552,764 | 3000 | 2369 s | 5.7 µs | 1.28 GB |
| `square_ring_fine` | 1,437,912 | 3000 | 8322 s | 7.7 µs | 2.79 GB |
| `demo_ring_coarse` | 207,866 | 3000 | 1160 s | 7.4 µs | 0.72 GB |
| `demo_ring_medium` | 494,088 | 3000 | 2603 s | 7.0 µs | 1.16 GB |
| `square_ring_coarse_time` | 198,440 | 3160 steps, 2 passes each | 1942 s | 6.2 µs | 0.73 GB |
| `square_ring_medium_time` | 552,764 | 4350 steps, 2 passes each | 8709 s | 7.2 µs | 1.36 GB |
| `demo_ring_coarse_time` | 207,866 | 2760 steps, 2 passes each | 1930 s | 6.7 µs | 0.75 GB |
| `demo_ring_medium_time` | 494,088 | 3810 steps, 2 passes each | 5877 s | 6.2 µs | 1.25 GB |
| `demo_even_coarse_time` | 225,748 | 2760 steps, 2 passes each | 1813 s | 5.8 µs | 0.79 GB |
| `demo_even_medium_time` | 536,160 | 3810 steps, 2 passes each | 6607 s | 6.5 µs | 1.34 GB |
| `demo_small_coarse_time` | 326,148 | 1920 steps, 2 passes each | 2026 s | 6.5 µs | 0.98 GB |
| `demo_small_medium_time` | 823,938 | 2600 steps, 2 passes each | 7905 s | 7.4 µs | 1.82 GB |
| `jet_sonic_coarse` | 16,530 | 32358 steps | 737 s | 5.5 µs | 0.43 GB |
| `jet_sonic_medium` | 33,517 | 49489 steps | 2837 s | 6.8 µs | 0.53 GB |
| `jet_mach15_coarse` | 16,530 | 23713 steps | 845 s | 8.6 µs | 0.44 GB |
| `jet_mach15_medium` | 33,517 | 36267 steps | 1932 s | 6.4 µs | 0.53 GB |
| `demo_plume_coarse` | 33,275 | 42667 steps | 2341 s | 6.6 µs | 0.52 GB |
| `demo_plume_medium` | 63,904 | 62339 steps | 6755 s | 6.8 µs | 0.68 GB |

The duct is laminar on a uniform mesh, so it is cheaper than the turbulent ring. The estimate uses 8 µs per cell, iteration and process, and 1.7 GB per million cells plus 0.10 GB per process. The ring times are 71 to 97 % of the estimate and the ring memory 93 to 103 %. A time step with two passes counts as two iterations. The jets and the demo plume took 69 to 108 % of the estimated time and 102 to 134 % of the estimated memory. The archived ring run m1 took 15.6 µs on another machine and mesh, so expect a different time on your own computer. Once a case runs, `seconds_left` uses the rate of the run itself.

## Stop and crash, tried with the real solver

Done on 2026-12-22 with OpenFOAM v2606 on the square ring (198,440 cells, 2 processes), runner and solver on the same Linux machine.

| What was done | Result |
|---|---|
| Stop while the solver runs | `stopped` after 3.8 s, fields of iteration 11 written, resumed from there |
| Stop while the mesh is made | `stopped` after 1.0 s, no error, starts again |
| Stop in the first second of the solver | `stopped` after 3.2 s |
| Runner killed, then stop | `interrupted` with the solver still going, solver ended 1.4 s after the stop with fields written |
| Solver held still so that it cannot answer, then stop | ended by the runner after the waiting time (set to 3 s for this test), no process left |
| The same without a runner, stop twice | ended by the second stop, no process left |

The first try found a fault that the stand-in program of the tests had not shown. OpenFOAM ignores a change of `controlDict` made less than 5 s after the change before (`fileModificationSkew`), so a stop early in a run was lost and the run was ended by force 2 minutes later. The request is now dated 10 s ahead.

## Check against exact answers

Limits were written before the run, in [Manifold CFD results](../verification/manifold-cfd-results.md). Results in `data/verification/openfoam_runner/`.

| Quantity | 16 cells across | 32 cells across | Limit at 32 |
|---|---|---|---|
| Square duct f Re against 56.908 | −1.43 % | −0.38 % | 1 % |
| Porous drop against ½ρfu²L | −0.09 % | −0.02 % | 0.5 % |

Both runs met the solver's residual limits. The friction error falls by a factor of 3.8 when the cell size is halved.

## Runs on GitHub's machines

`.github/workflows/cfd.yml` runs named cases with the same runner, in an OpenFOAM container pinned by digest. It has no pull request trigger, holds no secrets and has read-only permissions. The solver stops itself after 5 hours, and a second job picks up the fields and carries on, so one case can use about 10 hours. Results are kept for 7 days and restart data for 1 day.

There are three ways to start it:

- `where: github` in the app or `--github` on the command line. This needs the GitHub program `gh`, logged in, write access to the repository, and the workflow on `main`. The job folder is then followed like a local one. GitHub shows no solver output until a job ends, so the state is only queued or running, and the histories, results and fields arrive together at the end. A run that is stopped on GitHub cannot be resumed
- by hand on the Actions page, with case names
- a push to a `cfd-run/...` branch that changes `.github/cfd-run.txt`, one case name per line

Logs and results are public. For that reason only the named cases can run there, and a case built from an engine config is refused. The main numbers are also shown as notices on the run's page.

One request at a time starts or fetches a GitHub job. The folder holds a lock file (`.github.lock`) that the system lifts when the program ends. A second start is refused, and a second look at the job gives the last known state. The start is written down before GitHub is asked, and taken back when GitHub refuses. If the program ends in between, the run is looked for by its tag, and after 2 minutes without one the case can be started again. A job that GitHub never lists ends as failed after 20 minutes. Results go into the job folder only after the whole archive has been read, so a damaged one leaves nothing behind and the fetch can be tried again. Results are unpacked before the job is marked as ended. The actions of the workflow are pinned to the commits that ran on 2026-12-22, so an update of them is a change in this repository.
