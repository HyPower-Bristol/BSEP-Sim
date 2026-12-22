# BSEP-Sim

Liquid rocket engine design and analysis for BristolSEDS Experimental Propulsion. Give it an engine config and it
returns a design report with performance, contour, regenerative cooling, structures, feed budget, injector, start-up and
shutdown transient, and the verification status of every model it used.

Every model comes from a cited source and nothing is tuned to data. Each result carries the validation it has and is
flagged UNVALIDATED where it has none. Where the model has been run blind against engines that fired, the report shows
the held residual next to the prediction. Error bands come only from those residuals or from a stated measurement error.

This is an alpha release. Interfaces and results can change between releases, and the release notes list every result that moved.

The wiki is at <https://hypower-bristol.github.io/BSEP-Sim/>. It has one page per model with its equations, sources
and validation, plus the feature status and the install guide. Its source is [docs/index.md](docs/index.md), and the
same pages open inside the app from the Wiki button and from any number on screen.

![The app at the cooling stage: the demo engine's jacket in 3-D, coloured by hot-wall temperature](docs/img/readme/app_cooling_3d.png)

<!-- status:begin -->
## Feature status

Every feature carries a validation rank from 1 to 5. Full list: [docs/status](docs/status/index.md).

| Rank | Name | Meaning |
|---|---|---|
| 5 | Validated | Compared against measured test data, with the held residual stated. |
| 4 | Verified | Agrees with an independent code, an exact solution or a hand calculation that was run. |
| 3 | Works, unchecked | Implemented and runs. No independent check yet, so results are UNVALIDATED. |
| 2 | Partial | Partly built, or its check disagrees or was withdrawn. |
| 1 | Not built | Listed so someone can pick it up. |

The rank measures how well a result has been checked. Accuracy is a separate question. A rank-5 model can still be far off, and the notes give the residual. The regen march, for example, over-predicts coolant temperature rise by 1.3 to 3.1 times.

| Area | 5 | 4 | 3 | 2 | 1 |
|---|---|---|---|---|---|
| CAD and manufacturing | 0 | 1 | 3 | 6 | 2 |
| CFD and FEA | 0 | 2 | 0 | 3 | 2 |
| Cooling and thermal | 2 | 6 | 7 | 5 | 1 |
| Cross-cutting | 0 | 1 | 10 | 12 | 1 |
| Data reduction and comparison with a fire | 0 | 2 | 5 | 6 | 0 |
| Design modes (fixed / solved / range / target / limit) | 0 | 1 | 7 | 3 | 0 |
| Engine designer: sizing, contour, performance | 0 | 8 | 5 | 4 | 8 |
| Injector and stability | 1 | 4 | 4 | 3 | 1 |
| Learning and basic performance | 0 | 4 | 6 | 3 | 5 |
| Optimisation and studies | 0 | 5 | 5 | 2 | 2 |
| Reports, review, sponsor | 0 | 0 | 7 | 2 | 1 |
| Structures and life | 0 | 4 | 3 | 8 | 2 |
| Test day (fixed hardware) | 0 | 6 | 7 | 5 | 2 |
| Vehicle and flight | 0 | 3 | 1 | 0 | 4 |
| Views of results | 0 | 0 | 26 | 5 | 7 |
| tools/ scripts that should become features | 2 | 1 | 2 | 5 | 0 |
| **All** | **5** | **48** | **98** | **72** | **38** |
<!-- status:end -->

## Install

Python 3.12 and git, and on macOS and Linux a Fortran compiler (`brew install gcc` or `sudo apt-get install gfortran`).
[The install guide](docs/install.md) covers ARM machines. From a terminal:

```bash
git clone https://github.com/HyPower-Bristol/BSEP-Sim.git
```

```bash
cd BSEP-Sim
```

```bash
python3.12 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -e ".[ui,desktop,docs,dev]"
```

```bash
mkdocs build
```

The last line builds the wiki that the app opens from its Wiki button (about 5 s). The install is editable (`-e`),
so changes you make in the clone take effect at once.

This installs the latest version on `main`. To install a release, clone its tag. The releases are listed on the
[releases page](https://github.com/HyPower-Bristol/BSEP-Sim/releases).

```bash
git clone --branch v0.1.0-alpha.1 https://github.com/HyPower-Bristol/BSEP-Sim.git
```

To update a clone of `main`, run `git pull`. To move a release clone to a newer release, run `git fetch --tags` and
then `git checkout <tag>`.

On Windows the first two lines are `py -3.12 -m venv .venv` and `.venv\Scripts\activate`. With
[uv](https://docs.astral.sh/uv/), `uv venv --python 3.12` and `uv pip install -e ".[ui,desktop,docs,dev]"` do the same.
On an exFAT drive, put the environment in your home folder because exFAT cannot hold one.

Activate the environment in every new terminal (`source .venv/bin/activate`) and run commands from the repository
root. If `bsep` is not on your path, `python -m bsep_sim.cli` takes the same arguments.

## Quick start

`configs/demo_3kN_40bar.yaml` is a made-up 3 kN LOx and IPA engine at 40 bar. It has every block filled in.

```bash
bsep check configs/demo_3kN_40bar.yaml
```

```bash
bsep report configs/demo_3kN_40bar.yaml
```

The second command writes `runs/demo_3kN_40bar_report/`, which holds:
- `report.html`, one self-contained page to open in a browser
- `report.md` with `figures/*.svg`
- `data/`, every CSV and JSON behind the numbers (stations, transient, start-up stress, injector, verification)

The report ends with `FAILED: Transient: coolant bulk boiling` and exit code 3. This is a result of the demo engine, and
the report is complete: after shutdown the hot wall boils the coolant left in the jacket, which the model does not cover.
With `--quick` nothing fails and the code is 0.

It takes about half a minute. `--quick` skips the transient and the residual band. The residual band needs held test
data from other teams' fires, which is not published, so in this repository the report lists it as not evaluated.

The app does the same interactively, stage by stage, with every number linked to its wiki page:

```bash
bsep app
```

That opens a desktop window. `bsep serve` runs only the local server. Then open <http://127.0.0.1:8765/cae/> in a
browser. Both work offline. More in [docs/install.md](docs/install.md) and [docs/ui.md](docs/ui.md).

## Screenshots

| Combustion: CEA performance, O/F sweep and where the Isp goes | Structure: hot-face stress along the engine and the wall checks |
|---|---|
| ![Combustion stage](docs/img/readme/app_combustion.png) | ![Structure stage](docs/img/readme/app_structure.png) |

All three screenshots show the demo engine, `configs/demo_3kN_40bar.yaml`.

## Commands

| Command | What it does |
|---|---|
| `bsep check CONFIG` | Validates the config and lists which analyses it switches on. |
| `bsep run CONFIG` | Steady analysis. Writes a run folder: summary, flags, contour, stations, manifest. |
| `bsep report CONFIG` | The full design report (above). |
| `bsep transient CONFIG [--stress]` | Start-up, firing and shutdown of cooling circuit 0. `--stress` adds the structures screen at each start-up snapshot. |
| `bsep shutdown CONFIG --lag 0 2 --hold 1 20 40` | Shutdown cases: fuel lag (s) × jacket-outlet back-pressure hold (bar abs). |
| `bsep band CONFIG` | Held-out residual band on the cooling result. |
| `bsep injector CONFIG [--elements 3 4 6]` | Swirl injector sizing at the design point, the re-size to the friction model, and the held Cd residuals. |
| `bsep coldflow CONFIG POINTS` | Reduces cold-flow test points to a measured CdA and compares it with the design. |
| `bsep orifice [options]` | Plain orifice sizing for any fluid. Needs no config. |
| `bsep feed CONFIG` | Pressure-fed supply: line, valve and bottle sizes, pressure budget and burn. |
| `bsep cfd list` | OpenFOAM cases: `list`, `predict`, `write`, `run`, `status` and `results`. OpenFOAM is installed separately. |
| `bsep cad CONFIG` | Lists, builds and checks the printable parts. Building needs .NET and PicoGK. |
| `bsep datasheet CONFIG` | One-page datasheet as HTML and PDF. |
| `bsep handcalc CONFIG` | Hand calculations beside the simulation: hand value, simulated value, ratio and status. |
| `bsep mass CONFIG` | Dry mass, metal and jacket volumes, trapped coolant, fill and purge time. |
| `bsep tc CONFIG --x MM --depth MM` | What a thermocouple in the wall reads against the hot-wall temperature. |
| `bsep throttle CONFIG --pc 40 30 20` | The same hardware at other chamber pressures (bar). |
| `bsep sensitivity CONFIG` | Change in each output for a small change in each input, one at a time. |
| `bsep preset PRESET ...` | Resizes a design, or fits an existing injector into a new chamber. |
| `bsep export CONFIG` | Contour and cooling channels as CSV and DXF. |
| `bsep sweep CONFIG [--kind of]` | Ideal performance over O/F, chamber pressure or area ratio. |
| `bsep optimise STUDY` | Runs the optimiser on a study file. |
| `bsep trade STUDY` | Table of the study's variables on a grid. |
| `bsep fire HARDWARE` | Predicts a fire on built hardware from any two of chamber pressure, O/F, flows and delivery pressures. |
| `bsep envelope HARDWARE` | Map of what built hardware allows over chamber pressure and O/F. |
| `bsep plan HARDWARE` | Test plan: set-points, expected readings, abort limits. CSV and printable HTML. |
| `bsep compare-fire HARDWARE MEASURED` | Compares a measured fire with the prediction. |
| `bsep extension HARDWARE` | Nozzle extension, cut-back or swap on built hardware: thrust and Isp against altitude. |
| `bsep verify [--csv P] [--md P]` | Verification registry: every cross-check and its status. |
| `bsep schema` | The config JSON schema: every key, unit, default and description. |
| `bsep migrate FILE [--write]` | Upgrades an older design file to the current schema. |
| `bsep app` | The app in a desktop window. |
| `bsep serve [--port N]` | The app's local server only. Open `http://127.0.0.1:8765/cae/`. |
| `bsep ui [--port N]` | The older browser interface. |

`bsep COMMAND -h` lists every option of a command.

A config error (a misspelt key, a missing required key or a bad value) prints one line per problem and exits with
code 2. A model that cannot solve (a jacket that cannot pass the flow, for example) prints its own message and exits
with code 1. `run`, `report`, `datasheet`, `transient`, `fire`, `plan` and `verify` exit with code 3 when the case was
solved and a check failed. Checks that could not run are listed and keep code 0, or give 3 with `--strict`
([exit codes](docs/models/design-report.md#exit-codes)). Add `--debug` for the traceback.

## Writing a config

Start from `configs/demo_3kN_40bar.yaml` or `configs/example_1kN_50bar.yaml`. The 1 kN example has a comment on every
block. Its hot wall is above its limit, so `bsep run` and `bsep report` end with exit code 3 for it. Units are SI throughout: Pa, K, m, N, kg/s.

| Block | Needed for |
|---|---|
| `operating`, `chamber` | Always: CEA performance, throat sizing, contour, nozzle checks. |
| `cooling` | Regen march, residual band, transient. One entry per coolant circuit. |
| `feed` | Feed-pressure budget, and the solved jacket inlet pressure when `p_in: null`. |
| `structures` | Wall yield, shakedown and LCF screen, steady and at start-up. |
| `transient` | Start-up and shutdown profile. Without it the report uses the schema-default ramp and says so. |
| `injector` | Swirl element sizing (LOx/IPA). |
| `film` | Fuel film cooling. Unvalidated. |

`bsep schema` prints every field. The UI forms are generated from the same schema. `configs/flight_example.yaml` holds a
vehicle for the flight stage, so `bsep check` (which reads engine configs) rejects it.

## Reading the report

| In the report | Meaning |
|---|---|
| Design checks | Each result against a limit that the config or the model states. PASS means inside that limit under the model as built, and says nothing about validation. |
| RELIES ON RESIDUAL | The design only works if the model over-predicts this engine's heat load as much as it did on the R2S 2026 engines that fired. |
| RELIES ON LAYER | The wall is inside its limit only if the assumed silica layer forms. |
| ASSUMED | An input taken from the config or a model with no measurement on this engine behind it. |
| Residual band | The regen march over-predicted coolant temperature rise by 1.3 to 3.1 times on every fire with a measurement. The band shows what those held residuals imply for this wall. It is a range taken from other engines and carries no correction or uncertainty of its own. |
| Flag colours | Red is a violated constraint or missing data. Amber is unvalidated, extrapolated or not modelled. |

## Tests and docs

```bash
python -m pytest -q -p no:cacheprovider -m "not slow"
```

```bash
python -m pytest -q -p no:cacheprovider
```

The first is the fast subset. The second is the full suite and takes 10 to 20 minutes.

```bash
mkdocs build
```

The wiki (`docs/`, nav in `mkdocs.yml`) has one page per model with its sources and validation. Start at
[docs/index.md](docs/index.md). `mkdocs build` makes the browsable copy the app opens. Open work is tracked in the GitHub issues.

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md). BSEP-Sim is free software under the GNU General Public License v3.0 or later
([LICENSE](LICENSE)). Copyright the BSEP-Sim authors ([AUTHORS](AUTHORS)).
