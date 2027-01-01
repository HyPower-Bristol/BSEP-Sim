# BSEP-Sim

Liquid rocket engine design and analysis for BristolSEDS Experimental Propulsion. Give it an engine config and it
returns a design report with performance, contour, regenerative cooling, structures, feed budget, injector, start-up and
shutdown transient, and the verification status of every model it used.

Every model comes from a cited source and nothing is tuned to data. Each result carries the validation it has and is
flagged UNVALIDATED where it has none. Where the model has been run blind against engines that fired, the report shows
the held residual next to the prediction. Error bands come only from those residuals or from a stated measurement error.

This is an alpha release. Interfaces and results can change between releases, and the [release notes](docs/releases/v0.1.0-alpha.2.md) list every result that moved.

The wiki is at <https://hypower-bristol.github.io/BSEP-Sim/>. New users should start with the
[design walkthrough](https://hypower-bristol.github.io/BSEP-Sim/guide/walkthrough/), which goes from a fresh install to a
finished design report. The wiki also has a user guide, one page per model with its equations, sources and validation, and
the feature status. Its source is [docs/index.md](docs/index.md), and the same pages open inside the app from the Help menu and from any number on screen.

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
| CAD and manufacturing | 0 | 8 | 12 | 1 | 0 |
| CFD and FEA | 0 | 4 | 3 | 2 | 1 |
| Cooling and thermal | 1 | 11 | 6 | 7 | 0 |
| Cross-cutting | 0 | 8 | 8 | 10 | 0 |
| Data reduction and comparison with a fire | 0 | 11 | 1 | 1 | 0 |
| Design modes (fixed / solved / range / target / limit) | 0 | 7 | 3 | 1 | 0 |
| Engine designer: sizing, contour, performance | 0 | 20 | 1 | 2 | 2 |
| Injector and stability | 1 | 11 | 1 | 1 | 0 |
| Learning and basic performance | 0 | 14 | 2 | 2 | 0 |
| Optimisation and studies | 0 | 12 | 1 | 1 | 0 |
| Reports, review, sponsor | 0 | 3 | 6 | 1 | 0 |
| Structures and life | 0 | 11 | 2 | 5 | 0 |
| Test day (fixed hardware) | 0 | 12 | 8 | 0 | 0 |
| Vehicle and flight | 0 | 7 | 0 | 1 | 0 |
| Views of results | 0 | 3 | 37 | 3 | 0 |
| tools/ scripts that should become features | 1 | 3 | 2 | 4 | 0 |
| **All** | **3** | **145** | **93** | **42** | **3** |
<!-- status:end -->

## Install

Python 3.12 and git, and on macOS and Linux a Fortran compiler (`brew install gcc` or `sudo apt-get install gfortran`).
If `python3.12 --version` finds nothing, `brew install python@3.12` or [python.org](https://www.python.org/downloads/) adds it.
The CAD parts also need the [.NET 9 SDK](https://dotnet.microsoft.com/download/dotnet/9.0). Everything else works without it.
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

The last line builds the wiki that the app opens from its Help menu (about 5 s). The install is editable (`-e`),
so changes you make in the clone take effect at once.

This installs the latest version on `main`. To install a release, clone its tag. The releases are listed on the
[releases page](https://github.com/HyPower-Bristol/BSEP-Sim/releases).

```bash
git clone --branch v0.1.0-alpha.2 https://github.com/HyPower-Bristol/BSEP-Sim.git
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

The report ends with a line `FAILED:` that names two checks, and exit code 3. This is a result of the demo engine, the
program works and the report is complete: the hot wall yields at every fire (shakedown), and after shutdown it boils the coolant left in
the jacket, which the model does not cover. With `--quick` only the shakedown check fails.

It takes about a minute. `--quick` skips the transient and the residual band. The residual band needs held test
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

## The finished engine

The Make stage of the app can also shape and show the engine. None of this changes a result, and none of it has been tested on hardware. The [Make guide](docs/guide/make.md#shaping-the-finished-engine) has the limits of each.

- Coolant fittings, and a built-in fuel outlet manifold with 3-D CFD (UNVALIDATED)
- Throat ribs and a scalloped flange
- Lugs, struts, thrust plate, gimbal or trunnion mounts with static loads (strength NOT CHECKED)
- Isogrid and other rib patterns with buckling checks (UNVALIDATED)
- Engraved lettering, logos and patterns
- A full render look that draws one solid engine with true surfaces (`pip install -e '.[solid]'`), and export of pictures and turntable videos

The cooling stage compares split and unsplit channels, and a mesh check says whether a cooling or wall result settles on finer meshes.

## Commands

| Command | What it does |
|---|---|
| `bsep app` | opens the app in its own window |
| `bsep serve` | starts the server for use in a browser |
| `bsep check` | validates a config and lists what it will compute |
| `bsep run` | steady analysis, writes a run folder |
| `bsep report` | full design report in HTML and Markdown |
| `bsep datasheet` | one-page summary in HTML and PDF |
| `bsep safety-case` | what failed and what is still open, for a review. It gives no approval |
| `bsep diff` | two designs side by side |
| `bsep transient` | start-up, firing and shutdown |
| `bsep shutdown` | compares fuel lag and jacket pressure at shutdown |
| `bsep band` | applies the known errors on other engines to the cooling result |
| `bsep injector` | sizes every type of injector element |
| `bsep orifice` | sizes plain holes for any liquid or gas |
| `bsep feed` | line losses, tanks, burn, start and stop of the feed system |
| `bsep manifold` | smallest jacket ring that keeps the channel flows even |
| `bsep ring` | port count and header size of the jacket ring, checked with 3-D runs |
| `bsep igniter` | torch size, spark margin, heat and start timing |
| `bsep joints` | bolts, flange thickness, joint opening and O-ring |
| `bsep flaw` | growth of a flaw in the hot wall over the fires |
| `bsep ratchet` | thinning of the hot wall from fire to fire |
| `bsep printstrain` | distortion and residual stress of the printed wall |
| `bsep materials` | property tables of liners and other metals, compared |
| `bsep checks` | pressure-part checks, load split and wall thickness needed |
| `bsep sector` | 3-D stress in one channel pitch, with Abaqus and CalculiX files |
| `bsep mass` | dry mass, volumes, fill and purge time |
| `bsep tc` | thermocouple reading at a station, and the wall temperature it implies |
| `bsep rules` | sizing checks against published rules of thumb |
| `bsep layer` | gas boundary layer drawn on the wall |
| `bsep uncooled` | a chamber without a jacket for a short fire |
| `bsep view` | wall map, heat balance, cooling circuit by station, or a map over two inputs |
| `bsep gas` | combustion products and freeze point along the nozzle |
| `bsep propellants` | propellant pairs side by side |
| `bsep sensitivity` | effect of each input, one at a time |
| `bsep global-sensitivity` | effect of every input with a stated range, moved together, and the worst case |
| `bsep surrogate` | fast what-if from a surface fitted to the cooling march |
| `bsep uncertainty` | the part of the uncertainty that has a source |
| `bsep preset` | resizes an engine from a preset |
| `bsep sweep` | ideal performance over a range of inputs |
| `bsep throttle` | the same hardware at other chamber pressures |
| `bsep solve` | give some quantities of a design and solve for others, with a count of what is free |
| `bsep optimise` | searches for the best design of a study file |
| `bsep trade` | tabulates the designs of a study file |
| `bsep extension` | nozzle extension, cut-back or swap |
| `bsep export` | contour and channels as CSV and DXF, and solids as STL |
| `bsep contour` | reads the chamber and nozzle wall from a file and analyses it |
| `bsep size` | throat, exit and length against what can be made |
| `bsep print-limits` | cooling channels against what the printer can make, and channels that fit |
| `bsep nozzle` | bell with the highest thrust at sea level inside a length |
| `bsep exhaust` | exhaust on a deflector, and plume radiation |
| `bsep sideload` | side load of the nozzle over a start |
| `bsep flight` | flies a vehicle, with the thrust of an engine design if you give one |
| `bsep vehicle` | reads an OpenRocket or RASAero file |
| `bsep apogee` | searches mixture ratio, chamber pressure and area ratio for the highest apogee |
| `bsep cad` | printable parts with their mesh checks |
| `bsep printcheck` | checks any STL file for printing: overhang, walls, gaps and trapped powder |
| `bsep readstl` | reads the contour and the channels of a chamber back from its STL file |
| `bsep fire` | predicts a fire on fixed hardware |
| `bsep envelope` | map of what the hardware allows |
| `bsep plan` | test plan with expected readings and abort limits |
| `bsep coldflow` | reduces a water test of the injector and compares it with the design |
| `bsep live` | follows the file of a running test and names each channel that leaves its band |
| `bsep compare-fire` | compares a fire with its prediction |
| `bsep testdata` | reads the file of any data logger, finds the steady window and exports the results |
| `bsep asbuilt` | puts an inspection table of the finished part into the hardware file |
| `bsep heatflux` | heat flux at the hot wall from thermocouples in the wall |
| `bsep firefilter` | flows and c* efficiency through a burn, with the noise filtered out |
| `bsep clip` | puts a camera clip on the clock of the test record |
| `bsep stand` | test stands on record, and a planned fire against their limits |
| `bsep readings` | instrument readings to expect, and the errors of the results |
| `bsep water` | plan of a run with water in the jacket |
| `bsep hazard` | separation distances of a stand and the size of an oxygen spill |
| `bsep handcalc` | hand calculations beside the simulation |
| `bsep examples` | worked examples from books, with the printed answer beside the program's own |
| `bsep verify` | verification registry |
| `bsep outside` | compares results of an outside CFD, FE or test program with the prediction |
| `bsep fires` | every value measured in a held fire beside its prediction |
| `bsep cfd` | writes, runs and reads OpenFOAM cases |
| `bsep project` | one file with a design, its as-built engine, test data, results and notes |
| `bsep versions` | earlier versions of a design saved in the app |
| `bsep jobs` | jobs of the running app: list, add, cancel, result |
| `bsep schema` | prints the config schema as JSON |
| `bsep migrate` | upgrades an old design file |
| `bsep ui` | starts the oldest interface, which will be removed |

Most commands take a design file, as in `bsep run configs/demo_3kN_40bar.yaml`. [docs/reference/commands.md](docs/reference/commands.md) lists the options of each one.

A config error (a misspelt key, a missing required key or a bad value) prints one line per problem and exits with
code 2. A model that cannot solve (a jacket that cannot pass the flow, for example) prints its own message and exits
with code 1. `run`, `report`, `datasheet`, `transient`, `fire`, `plan` and `verify` exit with code 3 when the case was
solved and a check failed. Checks that could not run or need a decision are listed and keep code 0, or give 3 with `--strict`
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
| `injector` | Sizing of the injector elements, face layout and stability screens. The default is a coaxial swirl element for LOx with IPA or ethanol. |
| `film` | Fuel film cooling. Unvalidated. |

[docs/reference/design-file.md](docs/reference/design-file.md) lists every field. The UI forms are generated from the same schema. `configs/flight_example.yaml` holds a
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

The wiki (`docs/`, nav in `mkdocs.yml`) holds the user guide, one page per model and the validation results. Start at
[docs/index.md](docs/index.md), and read [Writing wiki pages](docs/reference/writing-pages.md) before changing it. `mkdocs build` makes the browsable copy the app opens. Open work is tracked in the GitHub issues.

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md). BSEP-Sim is free software under the GNU General Public License v3.0 or later
([LICENSE](LICENSE)). Copyright the BSEP-Sim authors ([AUTHORS](AUTHORS)).
