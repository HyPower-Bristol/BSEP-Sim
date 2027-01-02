---
no_source: "the page describes a file that the software writes"
facts:
  Gives: One HTML file with every result, chart, check, warning and input of a design, and the data behind them
  features: [V01, V02, V04, V05, V06, V07]
  Command line: "`bsep report`, `bsep datasheet`"
  Time: About a minute, or a few seconds with `--quick`
  Code: "`bsep_sim/report/`, `bsep_sim/engine/band.py`, `bsep_sim/engine/provenance.py`, `bsep_sim/injector/design.py`"
---
# Design report

The report writes up a finished design. It collects what the stages show into one file that opens in any browser, so you can send it to someone who does not have the software. It adds no model of its own.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<figure markdown>
![First page of the design report of the demo engine](../img/app/report.webp)
<figcaption>The top of the report for the demo engine.</figcaption>
</figure>

## Make one

In the app, open **Report** on the Results tab and press **Build the report**. From the command line:

```bash
bsep report configs/demo_3kN_40bar.yaml            # full report, exit code 3: the coolant boils after shutdown
bsep report configs/demo_3kN_40bar.yaml --quick    # without the heat-load band, the start-up and the sensitivity
bsep report configs/demo_3kN_40bar.yaml --pdf      # also as PDF
```

The files go to `runs/NAME_report/`.

## Sections

| | Section | What it holds |
|---:|---|---|
| 1 | Design checks | every limit with its value, its source and a verdict |
| 2 | Performance | chamber conditions, c\*, specific impulse, separation margin and throat flow |
| 3 | Geometry | contour and main dimensions |
| 4 | Cooling | wall and coolant temperature, heat flux and pressure along the engine |
| 5 | Residual band | what the errors seen on other engines would mean for this one, see below |
| 6 | Structures | stress and yield along the engine, or the reason it could not be assessed |
| 7 | Feed budget | pressure needed and spare on each side |
| 8 | Injector | element sizes, the effect of the known errors in flow, and the chug screen |
| 9 | Transient | temperatures through start-up, firing and shutdown |
| 10 | What-if sensitivity | how the main results move with each input, over [ranges that have a source](sensitivity-presets.md#stated-ranges), and the [known uncertainty](uncertainty.md) |
| 11 | Verification status | how each model has been checked, with its wiki page |
| 12 | All flags | every warning, most serious first |
| 13 | Inputs and provenance | the full design, the software version and the time |

Read the checks first and the flags second. A design with every check passed can still carry a warning that a model was used outside its data.

If the design has no limit for something, the check says so and gives no verdict. A yield factor below 1 is marked for review, because a cooled wall normally yields.

## Output folder

| File | Content |
|---|---|
| `report.html` | the report, in one file |
| `report.md`, `figures/*.svg` | the same as Markdown with separate figures |
| `figures/*.png`, `figures/*.csv` | each plot as a picture at 300 dpi, and the numbers behind each of its lines. The injector drawing is not a plot and has neither |
| `config.yaml` | the design with every default filled in. A file that was given with its full path is named without its folders, here and in the report |
| `data/summary.json`, `flags.txt`, `stations.csv`, `contour.csv` | the files of `bsep run` |
| `data/transient.csv`, `transient_summary.json` | the files of `bsep transient` |
| `data/band.csv`, `band_grid.csv` | the residual band |
| `data/startup_stress.csv` | stress at each moment of the start |
| `data/injector.json` | element sizes and the errors held for them |
| `data/verification.csv` | the verification registry on that day |
| `data/manifest.json` | the record below |

## Record kept with each result

`manifest.json` lets you repeat a result later, or find out why it changed. `bsep run` writes it too.

| Key | What it holds |
|---|---|
| `code` | version of the software, git revision, and whether the code or data had been changed since that revision |
| `data` | a checksum (SHA-256) over the name and content of every table in `bsep_sim/tables`, with the number of files. Line endings do not change it |
| `config`, `config_sha256` | the design with every default filled in, and its checksum |
| `input_files` | checksums of a heat-load table or measured start profile that the design uses |
| `packages` | versions of the numerical packages |
| `registry` | status of every verification check on that day |

## PDF and datasheet

`--pdf` writes `report.pdf` with the same content on A4 pages. Its text can be searched and copied, and its figures are images.

`bsep datasheet`, or `--datasheet` on the report, gives one landscape page with the main numbers, a drawing and the status of each number. [Sensitivity, presets and datasheet](sensitivity-presets.md#datasheet) describes it.

<a id="design-diff"></a>
## Compare two designs

```bash
bsep diff configs/demo_3kN_40bar.yaml configs/example_1kN_50bar.yaml -o runs/compare
```

The command lists every input that differs, the main results of both designs, and the rows of the [safety case](safety-case.md) of each that failed, are not checked, need a decision or rest on an assumption. The transient, the residual band and the injector are not run for a comparison. The exit code is 0 when both designs were solved, whatever their checks say: use `bsep run` for a verdict. Both files are read with their defaults first, so an input that one file leaves out is compared as the number it stands for. `-o` writes `design_diff.html` and `.md`, with all inputs side by side and the changed ones marked. In the app, **Compare designs** on the Results tab shows the limits that are broken or not checked and the changed inputs under the results.

## Residual band

The [cooling march](regen-cooling.md) predicted too much coolant heating on every fired engine it was compared with, by 1.31 to 3.10 times on four engines from 2026. The band shows what the wall temperature would be if the same error applied here.

1. The engine is analysed again with the gas-side heat transfer scaled down in steps.
2. For each error in the held range, the scale is found at which the predicted coolant temperature rise is lower by that factor.
3. The wall temperature and the stress margins are read at that scale.

The report also looks for the one error at which the hot wall would just reach the end of the strength data. If the design passes only because of such an error, the check reads **RELIES ON RESIDUAL**. The demo engine stays under 1,255 K without any reduction, so it does not need one.

The band is a range of errors seen on other engines. It does not state an uncertainty for this one, and it must not be used as a correction. It assumes that the error is the same along the whole wall. Published calorimeter data show a larger error away from the throat, so the throat temperature at the lower end of the band is probably too low.

The band applies only to engines cooled with an alcohol, because that is what the fired engines used.

## Injector

The injector section sizes the elements at the design point with the same code as the [Injector stage](../guide/injector.md). It then works out the extra pressure needed if the flow coefficient is wrong by as much as on the elements that were tested with water, and what spare fuel pressure that leaves.

## Start-up stress and shutdown

The start-up section applies the [stress screen](structures-chamber.md) at each moment of the calculated start, using the temperatures at that moment. The closeout is still cold when the liner is already hot, so the stress can be higher than in steady firing. A moment outside the material data is reported and left out.

Two commands do the same on their own.

```bash
bsep transient configs/demo_3kN_40bar.yaml --stress
bsep shutdown configs/demo_3kN_40bar.yaml --lag 0 2 4 --hold 1.01325 20 40
```

The second runs the shutdown for each delay in closing the fuel, in seconds, and each pressure held at the jacket outlet, in bar. It reports the hottest wall after cut-off and whether the fuel boils. The pressure of liquid trapped in a closed jacket is not part of it. The [Structure stage](../guide/structure.md#trapped-liquid) covers that.

<a id="independent-checks"></a>
## How the report was checked

`tools/validate_report.py` writes the report of the demo engine, reads the files back with other code and compares them with answers from elsewhere. The table is `data/validation/report_checks.csv`: 32 rows, 0 failed. A failed row stays in the table as FAIL.

| Part | Compared with |
|---|---|
| Numbers of the report | hand arithmetic on CEA values, the volume of `contour.csv`, the peak of `stations.csv` |
| HTML and Markdown | each other, cell by cell |
| `config.yaml` of the report | the same design run again in a new process |
| Verification table | the output of `bsep verify`, the entries in the source, and four headline numbers worked out again from the raw columns |
| Design comparison | five changes made on purpose, and a design against itself |
| Figures | the hot-wall line in the CSV and in the SVG against `stations.csv`, and the size and colours of the PNG |

<a id="parallel-cea"></a>
## For developers

| Code | What it does |
|---|---|
| `report/collect.py` | `build(cfg)` runs everything the report needs |
| `report/document.py` | lays the results out and writes HTML and Markdown |
| `report/figures.py` | the figures |
| `report/pdf.py`, `report/datasheet.py` | the PDF and the one-page datasheet |
| `report/diff.py`, `report/safety_case.py` | the comparison of two designs and the [safety case page](safety-case.md) |
| `engine/band.py` | the residual band |
| `engine/analysis.py` | `startup_stress`, `shutdown_study` |
| `plain.py` | turns code names in the warnings into plain words |

The CEA program reads and writes files in one folder. `thermochem/cea.py` gives each process its own copy, so several can run at once.

## Exit codes

<a id="exit-codes"></a>
These commands end with one of the codes below:

- design: `bsep run`, `report`, `safety-case`, `datasheet`, `transient`, `size`, `uncooled`, `nozzle`, `solve` and `verify`
- structures: `joints`, `flaw` and `printstrain`
- feed and igniter: `feed`, `manifold` and `igniter`
- test day: `fire`, `plan`, `stand check`, `water`, `hazard` and `extension`

The failed and the open checks are listed at the end of the output. [`bsep live`](live-test.md) and [`bsep printcheck`](stl-check.md) also give 3 for a failure, and their pages say when they give 1.

| Code | Meaning |
|---|---|
| 0 | Solved, and no check failed. Open checks are listed under NOT CHECKED |
| 1 | The model could not solve the case |
| 2 | The config is not valid, or the output folder of `run`, `report` or `transient` is a link or a file, or the output file of `fire` or `plan` cannot be written. This is found before the analysis starts. `bsep report --zip` gives 2 when no check failed and the zip was refused, for example for a password in the report. `bsep check` also gives 2 when the config alone shows that the analysis will stop |
| 3 | Solved, and at least one check failed: a FAIL row of the design-checks table, a limit passed in a fire, a failed or unsolved fire of a plan, a limit of `solve` that is not kept, or a FAILED registry entry |

- `bsep print-limits` gives 3 when a print limit is not met, and `bsep global-sensitivity` when one of its analyses failed. Neither has `--strict`.
- `--strict` gives 3 for open checks as well: NOT CHECKED and NO DATA rows, an unvalidated fire, or a PENDING or BLOCKED registry entry.
- `--strict` also counts rows that **need a decision**. They are listed on a line of their own, with the status from the table below.
- The registry row does not count here, because it is about the program. `bsep verify --strict` covers it.
- ASSUMED rows, such as the heat load, belong to every design and do not count.
- With `bsep run --no-regen` the hot wall and the wall strength are listed as left out, and the side that feeds a jacket reads NOT CHECKED. All of them count with `--strict`.
- Other parts that a command does not run, or that were left out with `--quick`, are named under "Not run here" and do not count.

| Needs a decision | When |
|---|---|
| REVIEW | a value is too close to its limit for the model, or no rule is set for it |
| REVIEW, heat load | `gas_side.scale` below 1 or a ratio table lowers the heat load by hand |
| RELIES ON LAYER | the wall holds only with the assumed silica layer or a coating |
| RELIES ON RESIDUAL | the design works only if the model reads as high as it did on engines that fired |

| Reads NOT CHECKED | When |
|---|---|
| Wall outside the cooling jacket | a stretch of the engine is covered by no cooling circuit |
| Maximum expected pressure covers the supply | the MEOP is below the supply pressure, which a closed valve puts on the jacket. Raise `structures.meop_g`. A relief valve (`structures.relief_g`) is described but does not close the row, because its size is not worked out. Also when the feed block does not supply the coolant, as with a water jacket, or when the relief valve would open in firing |
| Wall LCF life | the wall is above 1033 K, the metal is printed, no fatigue data are held for the liner, or neither `structures.required_cycles` nor `structures.n_fires` is given |
| Circuits over the same wall | two circuits cover the same stretch. Nothing checks that both fit |
| Coolant flow | the circuits together carry more than the propellant flow of the engine. Circuits in series are not modelled |
| Inlet and outlet manifold at proof and burst | a circuit has no `cooling.manifold`, or `structures.header_wall` is blank |
| Creep rupture of the hot face | the wall is outside the temperatures or stresses of the rupture tests held, the metal is printed, no number of fires is given, or `structures.burn_time` is blank |
| Faulty channel | a case of `channel_fault` has no steady solution, or its flow is below the range of the coolant correlation |
| Fuel and oxidiser feed pressure | the design has no feed block |

- `bsep datasheet` ends with the code of `bsep run` for the same design. Its sheet also marks values OUTSIDE that are no check of the design, such as the wall without its silica layer.
- `bsep compare-fire`, `readings`, `sideload` and `exhaust` hold no limit, so they have nothing that can fail.
- `bsep transient` counts the checks of the transient only.
- Code 3 is new. Before it, these commands gave 0 when a check failed, so a script that stops on any code but 0 now stops there. To keep the old behaviour in a shell: `bsep report CONFIG || [ $? -eq 3 ]`.
- `bsep cad` keeps its own codes ([CAD parts](cad-parts.md)).
