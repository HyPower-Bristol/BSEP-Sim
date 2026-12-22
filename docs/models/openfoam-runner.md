# OpenFOAM runner

**Code:** `bsep_sim/cfd/openfoam.py` (runner), `bsep_sim/cfd/cases.py` (named cases), `bsep_sim/cfd/manifold_case.py`, `bsep_sim/cfd/duct_case.py`.
**Tests:** `tests/test_cfd_openfoam.py`. They need no OpenFOAM.

The runner writes an OpenFOAM case from Python, finds an installed OpenFOAM, checks that the machine has the memory, runs the case, records progress and residuals, stops and resumes, and reads the results back beside the fast model. OpenFOAM is an optional outside program. Without it the rest of the suite works as before and the runner says what to install.

## Command line

```
python -m bsep_sim.cfd list                      # named cases, cell counts, estimated memory and time
python -m bsep_sim.cfd predict square_ring_coarse  # the 1-D or exact answer, without a run
python -m bsep_sim.cfd write duct_coarse DIR     # write the case files only
python -m bsep_sim.cfd run DIR --case duct_coarse --nprocs 4 --time-limit 18000
python -m bsep_sim.cfd status DIR
python -m bsep_sim.cfd stop DIR
python -m bsep_sim.cfd run DIR                   # resume a stopped run
python -m bsep_sim.cfd results DIR
```

## Finding OpenFOAM

The first of these that exists is used:

1. the command in the environment variable `BSEP_OPENFOAM`. The text `{cwd}` in it is replaced by the case folder, so a container works: `docker exec -w {cwd} NAME openfoam2606`
2. a sourced OpenFOAM environment (`WM_PROJECT_DIR` set and `simpleFoam` on the path)
3. an `openfoam` launcher on the path
4. the usual install folders on macOS and Linux

The cases use the openfoam.com releases (v2406 and later).

## Job interface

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
| `state` | `written`, `running`, `stopped` (can be resumed), `finished`, `failed` |
| `stage` | program that is running: `blockMesh`, `checkMesh`, `decomposePar`, `simpleFoam` |
| `time`, `end`, `dt` | iterations done, iterations planned, step |
| `residuals` | initial residual of each field in the last iteration |
| `converged` | the solver met its own residual limits |
| `solver_seconds`, `seconds_left` | wall time in the solver so far, and the time left at the same rate |
| `peak_rss_gb` | highest memory of all solver processes together |
| `estimate`, `machine` | memory and time estimate, and the machine's cores and memory at the start |
| `stop_reason`, `error` | why it stopped, or the last lines of the log |
| `meta` | what the case is: `kind`, and the geometry `cases.read` needs |

`OpenFOAMError` carries a message that can be shown to the user. A running job whose process was killed keeps the state `running` in `job.json`. Calling `run` again on it carries on from the last written fields.

## Memory and time estimate

Before a run the memory and time are estimated from the cell count, and the run is refused when the estimate plus 1 GB is more than the memory available. The constants are planning figures measured on the runs below. They have no effect on the results.

Measured so far (hosted Linux machine, 4 processes on 2 physical cores, OpenFOAM v2606):

| Case | Cells | Iterations | Solver time | Per cell, iteration and process | Peak memory |
|---|---|---|---|---|---|
| `duct_coarse` | 34,816 | 113 | 3.2 s | 3.3 µs | 0.39 GB |
| `duct_fine` | 278,528 | 108 | 28 s | 3.8 µs | 0.75 GB |

The duct is laminar on a uniform mesh, so it is cheaper than the turbulent ring. The planning rate is 8 µs. The archived ring run m1 took 15.6 µs on another machine and mesh. The ring rates are to be added when those runs end.

## Check against exact answers

Limits were written before the run, in [Manifold CFD results](../verification/manifold-cfd-results.md). Results in `data/verification/openfoam_runner/`.

| Quantity | 16 cells across | 32 cells across | Limit at 32 |
|---|---|---|---|
| Square duct f Re against 56.908 | −1.43 % | −0.38 % | 1 % |
| Porous drop against ½ρfu²L | −0.09 % | −0.02 % | 0.5 % |

Both runs met the solver's residual limits. The friction error falls by a factor of 3.8 when the cell size is halved.

## Runs on GitHub's machines

`.github/workflows/cfd.yml` runs named cases with the same runner, in an OpenFOAM container pinned by digest. It starts by hand with case names, or on a push to a `cfd-run/...` branch that changes `.github/cfd-run.txt`. It has no pull request trigger, holds no secrets and has read-only permissions. The solver stops itself after 5 hours, and a second job picks up the fields and carries on, so one case can use about 10 hours. Logs and results are public, which is why the named cases are limited to published, made-up and demo geometry. Results are kept for 7 days and restart data for 1 day.
