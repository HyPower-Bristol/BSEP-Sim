# Code map

This page shows where each part of the software lives in the repository. [Python interface](../models/engine-api.md) gives the order of the calculation.

## How a run flows through the code

1. `load` in `bsep_sim/engine/io.py` reads a design file into an `EngineConfig`, which is defined in `bsep_sim/engine/config.py`.
2. `analyze` in `bsep_sim/engine/analysis.py` runs the steady calculation and returns an `EngineResult`.
3. The caller writes or displays the result.

| Caller | Where it reaches the calculation |
|---|---|
| Command line | `bsep_sim/cli.py` |
| Design report | `build` in `bsep_sim/report/collect.py`, then `write` in `bsep_sim/report/document.py` |
| App and server | `tier1` and `tier2` in `bsep_sim/server/compute.py` |
| Older interface | `bsep_sim/ui/app.py` |

`bsep check` validates a design and does not call `analyze`.

## Packages

All paths are inside `bsep_sim/`.

| Package | Contents | Start with |
|---|---|---|
| `engine` | design fields, reading and writing of runs, the steady calculation | `analysis.py`, `config.py` |
| `thermochem` | combustion products and ideal performance from CEA | `cea.py`, `expansion.py` |
| `props` | properties of the propellants and coolants | `fluids.py`, `ipa.py` |
| `geometry` | chamber and nozzle contours | `contour.py`, `moc.py` |
| `nozzle` | delivered performance, losses, separation and side load | `performance.py`, `separation.py` |
| `heat` | heat transfer from the gas and the march along the cooling channels | `bartz.py`, `regen.py` |
| `materials` | wall materials | `registry.py`, `liner.py` |
| `structures` | stress and life of the chamber wall | `station.py`, `allowables.py` |
| `injector` | injector elements, their sizing and efficiency | `design.py`, `elements.py` |
| `igniter` | torch size, spark margin and start timing | `model.py`, `spec.py` |
| `feed` | propellant supply from the pressurant bottle to the engine inlet | `system.py`, `network.py` |
| `stability` | chug, acoustic modes and high-frequency screening | `chug.py`, `acoustics.py` |
| `flight` | vehicle, atmosphere and trajectory | `trajectory.py`, `vehicle.py` |
| `stand` | test stands on record and expected instrument readings | `library.py`, `readings.py` |
| `data` | reading and reduction of test data | `reduce.py`, `ael.py` |
| `cfd` | fast axisymmetric flow solver and OpenFOAM cases | `euler2d.py`, `openfoam.py` |
| `cad` | printable geometry and its checks | `params.py`, `build.py` |
| `optimise` | searches, trade studies and sweeps | `study.py`, `spec.py` |
| `validation` | hand calculations and the verification registry | `registry.py`, `handcalc.py` |
| `report` | design report and datasheet | `collect.py`, `document.py` |
| `server` | local server behind the app | `app.py`, `compute.py` |
| `web` | pages and scripts of the app | `index.html`, `js/` |
| `ui` | older interface | `app.py`, `form.py` |
| `tables` | data files read by the models | |

## Outside the package

| Folder | Contents |
|---|---|
| `configs/` | example designs |
| `tests/` | tests, with the stored results of the regression check in `tests/baselines/` |
| `tools/` | validation scripts and the regression check |
| `data/` | measured and published data behind the validation, and the results of outside programs |
| `abaqus/` | input files for the Abaqus checks |
| `channel_maps/` | which sensor each recorded channel of the team's own fires holds |
| `docs/tools/` | scripts that write pages and figures of this manual |

Run the tests with the command the checks use.

```bash
python -m pytest -q -n auto -m "not slow"
python tools/regression_baselines.py --check
```
