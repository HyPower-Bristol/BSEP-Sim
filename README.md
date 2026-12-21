# BSEP-Sim

Liquid rocket engine design and analysis for BristolSEDS Experimental Propulsion. Give it an engine config and it
returns a design report: performance, contour, regenerative cooling, structures, feed budget, injector, start-up and
shutdown transient, and the verification status of every model it used.

Every model comes from a cited source and nothing is tuned to data. Each result carries the validation it has, and is
flagged UNVALIDATED where it has none. Where the model has been run blind against engines that fired, the report shows
the held residual next to the prediction rather than an invented error bar.

**Status: alpha.** Interfaces and results can change between releases; the release notes list every result that moved.

**Wiki:** [docs/index.md](docs/index.md) has one page per model with its equations, sources and validation, plus the
[feature status](docs/status/index.md) and [install guide](docs/install.md). The same wiki opens inside the app from
its Wiki button and from any number on screen.

![The app at the cooling stage: wall temperature on the engine section, channel inputs and the design check](docs/img/readme/app_cooling.png)

<!-- status:begin -->
## Feature status

Every feature carries a validation rank from 1 to 5. Full list: [docs/status](docs/status/index.md).

| Rank | Name | Meaning |
|---|---|---|
| 5 | Validated | Compared against measured test data, with the held residual stated. |
| 4 | Verified | Agrees with an independent code, an exact solution or a hand calculation that was run. |
| 3 | Works, unchecked | Implemented and runs; no independent check yet. Results are UNVALIDATED. |
| 2 | Partial | Partly built, or its check disagrees or was withdrawn. |
| 1 | Not built | Listed so someone can pick it up. |

The rank says how well a result has been checked, not how accurate it is. A rank-5 model can still be far off: the residual in the notes says by how much (the regen march over-predicts coolant temperature rise 1.3-3.1x).

| Area | 5 | 4 | 3 | 2 | 1 |
|---|---|---|---|---|---|
| CAD and manufacturing | 0 | 1 | 3 | 6 | 2 |
| CFD and FEA | 0 | 2 | 0 | 3 | 2 |
| Cooling and thermal | 2 | 6 | 7 | 5 | 1 |
| Cross-cutting | 0 | 0 | 8 | 15 | 1 |
| Data reduction and comparison with a fire | 0 | 2 | 5 | 6 | 0 |
| Design modes (fixed / solved / range / target / limit) | 0 | 1 | 7 | 3 | 0 |
| Engine designer: sizing, contour, performance | 0 | 8 | 5 | 4 | 8 |
| Injector and stability | 1 | 4 | 4 | 3 | 1 |
| Learning and basic performance | 0 | 4 | 6 | 3 | 5 |
| Optimisation and studies | 0 | 5 | 5 | 2 | 2 |
| Reports, review, sponsor | 0 | 0 | 4 | 4 | 2 |
| Structures and life | 0 | 4 | 3 | 8 | 2 |
| Test day (fixed hardware) | 0 | 6 | 7 | 5 | 2 |
| Vehicle and flight | 0 | 3 | 1 | 0 | 4 |
| Views of results | 0 | 0 | 26 | 5 | 7 |
| tools/ scripts that should become features | 2 | 1 | 2 | 5 | 0 |
| **All** | **5** | **47** | **93** | **77** | **39** |
<!-- status:end -->

## Install

Python 3.12 and git. From a terminal:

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
.venv/bin/pip install -e ".[ui,desktop,docs,dev]"
```

```bash
.venv/bin/mkdocs build
```

The last line builds the wiki that the app opens from its Wiki button (about 5 s). The install is editable (`-e`)
because the models read their tables from `data/` in the clone; updating is `git pull`.

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\pip` / `.venv\Scripts\mkdocs`. With
[uv](https://docs.astral.sh/uv/), `uv venv --python 3.12` and `uv pip install -e ".[ui,desktop,docs,dev]"` do the same.
On an exFAT drive, put the environment in your home folder instead of `.venv` (exFAT cannot hold one).
Run every command from the repository root; if `bsep` is not on your path, `python -m bsep_sim.cli` takes the same
arguments.

## Quick start

```bash
bsep check configs/example_1kN_50bar.yaml
```

```bash
bsep report configs/example_1kN_50bar.yaml
```

The second command writes `runs/example_1kN_50bar_report/`, which holds:
- `report.html`: one self-contained page; open it in a browser;
- `report.md` with `figures/*.svg`;
- `data/`: every CSV and JSON behind the numbers (stations, transient, residual band, start-up stress, injector, verification).

It takes about a minute: the residual band re-runs the analysis on a grid of gas-side scales in parallel, and the
transient runs alongside it. `--quick` skips both.

To check E5 itself:

```bash
bsep report configs/e5_60bar_2kN.yaml
```

The app does the same interactively, stage by stage, with every number linked to its wiki page:

```bash
bsep app
```

That opens a desktop window. `bsep serve` runs only the local server; then open <http://127.0.0.1:8765/cae/> in a
browser. Both work offline. More in [docs/install.md](docs/install.md) and [docs/ui.md](docs/ui.md).

## Screenshots

| Combustion stage: CEA performance, O/F sweep, where the Isp goes | Cooling jacket in 3-D, coloured by hot-wall temperature |
|---|---|
| ![Combustion stage](docs/img/readme/app_combustion.png) | ![3-D wall temperature](docs/img/readme/app_3d.png) |

From the design report (`bsep report`): hot-wall, coolant-wall and coolant temperatures along the E5 engine, with the
material data limits.

![Wall temperatures from the design report](docs/img/readme/report_wall_temperatures.svg)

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
| `bsep verify [--csv P] [--md P]` | Verification registry: every cross-check and its status. |
| `bsep schema` | The config JSON schema: every key, unit, default and description. |
| `bsep app` | The app in a desktop window. |
| `bsep serve [--port N]` | The app's local server only; open `http://127.0.0.1:8765/cae/`. |

A config error, such as a misspelt key, a missing required key or a bad value, prints one line per problem and exits
with code 2. A model that cannot solve, such as a jacket that cannot pass the flow, prints its own message and exits
with code 1. Add `--debug` for the traceback.

## Writing a config

Start from `configs/example_1kN_50bar.yaml`. Every block is in it once, with a comment. Units are SI throughout: Pa,
K, m, N, kg/s.

| Block | Needed for |
|---|---|
| `operating`, `chamber` | Always: CEA performance, throat sizing, contour, nozzle checks. |
| `cooling` | Regen march, residual band, transient. One entry per coolant circuit. |
| `feed` | Feed-pressure budget, and the solved jacket inlet pressure when `p_in: null`. |
| `structures` | Wall yield, shakedown and LCF screen, steady and at start-up. |
| `transient` | Start-up and shutdown profile. Without it the report uses the schema-default ramp and says so. |
| `injector` | Swirl element sizing (LOx/IPA). |
| `film` | Fuel film cooling. Unvalidated, and not used for E5. |

`bsep schema` prints every field. The UI forms are generated from the same schema.

## Reading the report

- **Design checks** compares each result with a limit that the config or the model itself states. **PASS** means
  inside that limit under the model as built; it does not mean validated.
- **RELIES ON RESIDUAL** means the design only works if the model over-predicts this engine's heat load as much as it
  did on the R2S 2026 engines that fired.
- **Residual band.** The regen march over-predicted coolant temperature rise by 1.3-3.1× on every fire with a
  measurement (`docs/data/r2s26-blind-regen.md`). The band shows what those held residuals imply for this wall. It is
  not a correction and not an uncertainty.
- **Flags.** Red: a constraint violated or no data. Amber: unvalidated, extrapolated or not modelled.

## Tests and docs

```bash
python -m pytest -q -p no:cacheprovider -m "not slow"
```

```bash
python -m pytest -q -p no:cacheprovider
```

The first is the fast subset. The second is the full suite, 10-20 minutes.

```bash
mkdocs build
```

The wiki (`docs/`, nav in `mkdocs.yml`) has one page per model with its sources and validation. Start at
[docs/index.md](docs/index.md); `mkdocs build` makes the browsable copy the app opens. Open work is tracked in the GitHub issues.

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md). BSEP-Sim is free software under the GNU General Public License v3.0 or later
([LICENSE](LICENSE)). Copyright the BSEP-Sim authors ([AUTHORS](AUTHORS)).
