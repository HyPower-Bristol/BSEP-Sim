---
no_source: "the page describes a file format and a comparison"
facts:
  features: [D04]
  Gives: The difference between an outside CFD, FE or test result and the prediction for the same engine
  Not covered: It does not judge the outside result itself
  Code: "`bsep_sim/validation/outside.py` and `outside_cli.py`, safe table cells in `bsep_sim/validation/cells.py`, the app task in `bsep_sim/server/outside_tasks.py` and page in `bsep_sim/web/cae/js/outside.js`, tests in `tests/test_outside_results.py`, `tests/test_outside_strict.py` and `tests/test_outside_app.py`"
---
# Outside CFD, FE and test results

`bsep outside` reads the results of a program outside BSEP-Sim (injector VOF or SPH, full plume CFD, 3-D manifold CFD, conjugate cooling CFD, wall FE) or of a test, works out the suite's own prediction for the same engine, and compares the two. A comparison can be kept as a row of the [verification registry](../verification/registry.md).

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

Try it with a finished OpenFOAM run of the ring manifold that is kept in the repository:

```bash
bsep outside data/verification/outside/demo_ring.yaml configs/demo_3kN_40bar.yaml
```

It ends in **FAIL**, because the lowest channel flow changes by 0.37 % between the two meshes, where 0.3 % was allowed. [Independent check](#independent-check) has the numbers.

For a result of your own, print an example file and fill it in. Delete the lines of quantities that you do not have. A line that is left without a value stops the command with a message that names it.

```
bsep outside --template manifold engine.yaml > my_run.yaml   # example file of one kind, tied to this engine
bsep outside my_run.yaml engine.yaml                     # compare
bsep outside my_run.yaml engine.yaml --record            # and keep it for the registry, --replace for a name that is kept already
bsep outside my_run.yaml engine.yaml -o comparison.json
```

| Exit code | When |
|---:|---|
| 0 | every check passed, or the result is **NOT CHECKED** |
| 1 | a check failed |
| 2 | the file cannot be read |

A script has to read the line `Result:` to tell a pass from **NOT CHECKED**.

## Result file

```yaml
kind: manifold
name: ring_medium                  # small letters, digits and _
source: {program: OpenFOAM v2606, by: name, date: 2026-01-31}      # measured: true for a test
design: {name: demo_3kN_40bar, key: "39661ad081dace49"}            # from the template
limits_set_by: name
limits_before_run: true
settled: true
values:
  lowest_over_mean: {value: 0.9839, coarse: 0.9803, unit: '-', limit_percent: 1.5, mesh_limit_percent: 0.3}
  port_total: {file: port.dat, column: 2, reduce: mean_second_half, coarse: {file: port_coarse.dat, column: 2, reduce: mean_second_half}, unit: bar, limit_percent: 5, mesh_limit_percent: 2}
```

| Entry | Meaning |
|---|---|
| `design` | name and key of the engine the run was made for. The key changes with every input that can change a prediction, and stays when only the name changes. A ratio table of the gas side counts by its content |
| `limits_set_by`, `limits_before_run`, `settled` | what only the user can know. The template leaves them blank, and the limits as well |
| `value` or `file` with `column` | a number, or a column of a table in the same folder |
| `reduce` | `last` (default), `max`, `min`, or `mean_second_half`, which needs 20 rows |
| `coarse` | the same quantity on a coarser mesh |
| `unit` | Pa, kPa, MPa, bar, psi, K, degC, m, mm, in, kg/s, g/s, N, kN, W, kW, W/m2, kW/m2, MW/m2, W/m2K, deg, `-`, `%`. A unit of the wrong sort is refused |
| `limit_percent`, `mesh_limit_percent` | limits on the difference from the prediction and from the coarser mesh |

### Quantities along the wall

- They take `x_column` and `x_unit` as well, and both are required. x is measured from the throat, positive toward the exit.
- The largest difference at any point is judged, and the mean is shown.
- The compared part of the wall is cut into ten equal pieces. At least nine of them need a point. When the throat lies in that part, the piece with the throat needs one.
- A run over a part of the wall states that part with `x_from` and `x_to`. The result then shows how much of the wall it is. It has to be at least 20 % of the wall that the suite calculates for the leg.
- The ten pieces, the nine and the 20 % are rules of this suite and come from no source.
- A run or a test of the throat alone is compared as `T_hot_throat`, `T_cold_throat`, `h_wetted_throat` or `h_floor_throat`. For the gas side it is `q_throat`. The verdict then carries the name of the place.
- With points outside the engine nothing is judged, because the usual reason is a wrong unit or origin.
- `coarse` is `{file, column, x_column}` of the coarser mesh. It is compared at the points of the fine one.

A design with several circuits, or with legs that run back along the wall, has a value for each. Name them with `circuit: 1` and `leg: 1`, counted along the coolant, and give a list of entries for several:

```yaml
  T_hot:
    - {circuit: 1, leg: 1, file: out.csv, x_column: x, x_unit: m, column: T, unit: K, limit_percent: 5}
    - {circuit: 1, leg: 2, file: back.csv, x_column: x, x_unit: m, column: T, unit: K, limit_percent: 5}
```

## Kinds and predictions

| Kind | Quantities | Prediction |
|---|---|---|
| `nozzle` | mdot, thrust_vac, thrust_sl | [fast 2-D flow solver](fast-cfd.md), no boundary layer |
| `plume` | shock_over_d and those of the nozzle | the same with its plume on the `fine` mesh, about three minutes, indicative only |
| `manifold` | lowest_over_mean, highest_over_mean, port_total | 1-D ring network with straight stubs, both momentum bounds, inlet ring of circuit 0 |
| `coolant` | T_hot_max, T_cold_max, dp, T_out, heat, T_hot_throat, T_cold_throat, h_wetted_throat, h_floor_throat, and along x: T_hot, T_cold, q, T_bulk, h_wetted, h_floor | [cooling march](regen-cooling.md), circuit by circuit, along x leg by leg |
| `gas_side` | q_max, q_throat, and q along x | the gas side of the march, q along x leg by leg. With two legs at the throat q_throat is a range |
| `injector` | cd, dp, film and cone, each `_inner` and `_outer` | injector sizing with friction, first and second circuit |
| `wall_fe` | along x: T_hot, T_cold, mises_hot, mises_cold | wall stress model, elastic, between two ribs |

### What each value has to be

The prediction is one exact quantity. A value of another kind under the same name gives a wrong verdict, so check this before a value goes into the file. `bsep outside --template KIND` prints the same text beside every entry.

| Quantity | It has to be | Easily confused with |
|---|---|---|
| h_wetted | heat flux averaged over the whole wetted wall over mean wetted-wall less bulk temperature. Dittus-Boelter stands for this | h_floor |
| h_floor | hot-face heat flux over floor less bulk temperature, with the effect of the ribs in it | h_wetted. In the CFD of a cooled channel the two differ by 24 to 29 % |
| T_hot, T_hot_max | mean across one channel and rib | the hottest single face or node |
| dp | static pressure between the ends of the channels | total pressure, or a drop with the rings in it |
| thrust_vac | momentum plus pressure over the exit plane, no friction | thrust with wall shear or with a c* efficiency not in the design |
| port_total | total pressure at the port less **static** pressure at the end of the stubs | the drop between two static taps |
| cd | on the full circle of the nozzle, for the outer circuit too | on the annulus beside the post, or on the film |
| cone | the free surface at the nozzle exit, one circuit alone | the angle of the merged spray farther down |
| shock_over_d | from the exit plane along the axis, time average | the length of the first cell at the jet edge |
| roughness | is not compared. The printed-channel page shows how three mean roughnesses of one wall give three verdicts | |

A prediction can be a range, as for the ring. The difference is then taken from the nearer end, and is zero inside.

## Tables of other programs

| Program | File | How it is read |
|---|---|---|
| any | `.csv` | first line holds the column names. Lines that start with `#` are left out |
| OpenFOAM | `postProcessing/.../surfaceFieldValue.dat`, `forces.dat` and similar | columns counted from 1, brackets of vectors dropped, a last line without an end left out |
| Fluent | report files `.out` | columns counted from 1, header lines left out |
| Abaqus | report `.rpt` with one table | columns counted from 1. The frame and the summary lines are left out |

In all but the `.csv` files only lines that hold nothing but numbers are read, and all of them need the same number of columns. A file with two different tables is refused, and so is a decimal comma. Binary files (`.odb`, `.cas`, `.vtu`) are not read, so export a table from the program first.

## Verdicts

**pass**, **FAIL**, or **NOT CHECKED**. A check reads NOT CHECKED when

- the file does not say which design it was made for, or it is another one
- the run did not settle or the file does not say so
- the limits were written after the run, or the file does not say that or who set them
- no limit was given, or the difference is inside a limit above 25 %, which is too wide to pass anything
- a profile covers less than 90 % of the compared part of the wall, leaves out the piece with the throat, takes in less than 20 % of the wall, or has points outside the engine
- the design has several circuits or legs and the file does not say which
- there is one mesh only (a test needs no second mesh)
- an average still moves by more than 2 % between the last two quarters of the series
- the suite has no prediction for the design.

The result as a whole fails with one failed check, and passes only when every check passed. In the registry a pass reads CROSS-CHECKED, or VALIDATED-WITH-RESIDUAL for a test, a fail reads FAILED, and anything else PENDING. The headline names who set the limits. The file is trusted for `settled` and `limits_before_run`. The suite cannot see the run. A kept record that cannot be read shows as PENDING with the reason.

A WARNING below a value does not change its verdict. It says that the solver behind the prediction did not converge, or that the first shock was a close choice.

A difference is no uncertainty of the model. When both sides are calculations, agreement does not show that either is right.

## In the app

**Results, Whole engine, Outside results** does the same as the command for the design on screen. It downloads the example file, takes the result file and its tables from the browser, shows every check with its reason, draws each quantity along x against the prediction, and downloads the report. **Keep for the registry** records the comparison, and never replaces a kept record of the same name.

The page sends the text of the files to `POST /api/upload/outside` (at most 20 MB together). No path on the computer is read for a name in a result file. A table named with a folder, such as `runs/wall.csv`, is matched to the chosen file `wall.csv` when only one named table has that name. YAML aliases are refused in the app.

## Independent check

Two finished OpenFOAM runs of the demo engine are kept in `data/verification/outside/`, with the limits of their own pages.

| Record | Result | Checked against |
|---|---|---|
| `demo_plume` | mass flow +0.12 %, vacuum thrust +0.05 %, first shock +4.0 %, all inside, with a warning that the first shock was a close choice. NOT CHECKED as a whole, because no mesh limit was written for the shock | `tools/compare_plume.py`, which works from the same runs on its own: +0.12, +0.05 and, seen from the other side, −3.9 % |
| `demo_ring` | lowest channel flow −1.21 %, port pressure +2.57 %, both inside. FAIL, because the lowest flow changes by 0.37 % between the meshes against 0.3 % | `tools/compare_manifold_ring.py`: 0.9839 lowest flow, mesh change +0.0037, outside |

The suite's own profiles, fed back as an outside result, give a difference of zero for one circuit, two circuits, up-and-back and three-pass jackets (`test_own_results_fed_back_give_zero`).

By hand for the ring: 0.98393 / 0.99594 − 1 = −1.21 %, and 8.1133 / 7.9101 − 1 = +2.57 %.

## Limits

One engine per file. The ring prediction covers the inlet ring only. Injector results are compared with the sizing of the injector block, with no statement about sprays under chamber pressure. Plastic strain and life from an FE run have no counterpart here, see [3-D sector](../verification/abaqus-3d-sector.md).
