# Design report (`bsep report`)

Flags in the report text are passed through `bsep_sim/plain.py`, which turns code names and capitals into plain words. The meaning and every warning stay.

One command turns an engine config into a design report:

```bash
bsep report configs/demo_3kN_40bar.yaml          # runs/demo_3kN_40bar_report/, exit code 3: the coolant boils after shutdown
bsep report CONFIG --quick                       # no residual band, no transient (seconds, not a minute)
```

The UI's Report tab runs the same code on the Engine-tab config and shows the page in place.

The report adds no physics. Each section calls the product function that owns its numbers. The only judgements it makes are in the design-checks table: there it compares a result with a limit stated by the config or by the model that produced the result, and names which.

| Code | Role |
|---|---|
| `bsep_sim/report/collect.py` | `build(cfg)`: runs everything. The transient runs in a background process while the residual band runs its grid in parallel. |
| `bsep_sim/report/document.py` | Lays the results out as blocks, then renders them to HTML (self-contained, inline SVG) and to Markdown (figures as files). Also holds the checks table. |
| `bsep_sim/report/figures.py` | Matplotlib figures in one house style. |
| `bsep_sim/engine/band.py` | Residual band. |
| `bsep_sim/injector/design.py` | Injector sizing at the design point. |
| `bsep_sim/engine/analysis.py` | `startup_stress`, `shutdown_study`, and `analyze(gas_scale=)`. |

## Output folder

| File | Content |
|---|---|
| `report.html` | The report: one file, with no external assets. |
| `report.md`, `figures/*.svg` | The same content as Markdown. |
| `config.yaml` | The config as validated, with every default filled in. |
| `data/summary.json`, `flags.txt`, `manifest.json`, `contour.csv`, `stations.csv` | The `bsep run` folder. |
| `data/transient.csv`, `transient_summary.json`, `transient_flags.txt` | The `bsep transient` files. |
| `data/band.csv`, `band_grid.csv` | Residual band: one row per held residual, and the grid behind it. |
| `data/startup_stress.csv` | Structures screen at each start-up snapshot. |
| `data/injector.json` | Injector sizing, the re-size and the held Cd residuals. |
| `data/verification.csv` | The verification registry at report time. |

## Sections

1. **Design checks.**
    - Nozzle attached at sea level (Schmucker).
    - Hot wall inside the liner's conductivity data.
    - Coolant CHF margin, when the coolant is subcritical.
    - Steady yield SF against `structures.required_sf_yield`, if set. With no required value, an SF below 1 is shown as REVIEW and nothing is assumed.
    - LCF life against `required_cycles`.
    - Hot-wall temperature against [the one hot-wall limit](test-day.md#hot-wall-limit), with or without a structures block.
    - Proof, burst and liner buckling margins. They read NOT CHECKED with the reason when the checks did not run.
    - The limits of the design on rib, liner, channel, roof angle and L*, from its `limits` block and its `limits_profile`, worked out by the same code as in the app. A limit without a number, or under a name that nothing is checked against, reads NOT CHECKED.
    - Feed margins and flow limits (feed block), also for an engine without cooling.
    - Whether the design relies on the residual (section 5).
    - Transient bulk boiling and wall superheat.
    - Start-up yield.
    - Fuel margin at the worst held swirl Cd residual.
    - Chug.
    - Registry status counts.
2. **Performance:** CEA at Pc and O/F, delivered c* and Isp, nozzle separation and throat Cd ([engine API](engine-api.md)).
3. **Geometry:** contour figure and main dimensions.
4. **Cooling:**
    - a table per circuit;
    - wall and coolant temperatures, with the residual band shaded and the liner data and structures table limits drawn;
    - heat flux and coolant pressure.
5. **Residual band** (below).
6. **Structures:** the steady station screen ([structures](structures-chamber.md)), or the reason it has no margin, for example a wall outside the material tables.
7. **Feed budget:** required interface pressure and margin per propellant.
8. **Injector** (below).
9. **Transient:**
    - start-up, firing and shutdown of circuit 0 ([transient regen](transient-regen.md), [sequence API](engine-sequence-api.md)), then the start-up stress (below);
    - with no `transient` block, the schema-default ramp, stated in the report.
10. **Verification status:** the whole [registry](../verification/registry.md).
11. **All flags:** sorted red, then amber, then information.
12. **Inputs and provenance:** config path, Python version, time, the record below and the full validated config.

## Record kept with each result

`bsep_sim/engine/provenance.py` builds it. `data/manifest.json` holds all of it, for `bsep run` as well as `bsep report`.

| Key | Content |
|---|---|
| `code` | Package version, git revision, and `changed`, which is true when tracked code or data differ from that revision. Without a checkout of its own the revision is `no git`. |
| `data` | SHA-256 over the name and content of every table in `bsep_sim/tables`, with the file count. Line endings do not affect it. |
| `config_sha256`, `config` | SHA-256 of the validated config with every default filled in, and the config itself. |
| `input_files` | Name and SHA-256 of a ratio table or measured start profile the config points to, found in the same place the model reads it from. |
| `packages` | Versions of the numerical packages. |
| `registry` | Status of every verification registry check when the run was written. |

## PDF and datasheet

`bsep report CONFIG --pdf` (or `--format html,pdf`) also writes `report.pdf`: A4 portrait, the same blocks as the HTML in the same order (checks table with the silica row and the RELIES ON LAYER status, units, flags, config). Only matplotlib's PDF backend is installed, so the PDF is drawn directly, not printed from HTML: text and tables are vector with embedded fonts, the figures are placed as 300 dpi images of the same matplotlib figures. `bsep datasheet CONFIG -o file.pdf` writes the one-page datasheet (HTML and PDF); see [sensitivity, presets, datasheet](sensitivity-presets.md).

## Residual band

The regen march has been run blind on R2S 2026 engines that fired (aggregate results are in the verification registry). On every fire with a measurement it over-predicted the coolant temperature rise. `band.held_residuals()` reads those residuals, dT_pred/dT_meas (min and max over the solved rows), from the internal blind-run tables through registry entry `r2s26_steady`. No residual is typed into the code.

The method:
1. The engine is re-analysed with the Bartz constant multiplied by s, at s = 1, 0.6, 0.4, 0.3, 0.2 and 0.12, in parallel.
2. For each held residual k, s is interpolated so that circuit 0's predicted coolant rise is 1/k of the as-built rise. The residual is matched in the quantity it was measured in.
3. T_wg, T_wc and the structures margins are read at that s. A margin is given only when both bracketing grid points are inside the material tables.
4. **Threshold, one number.** The residual at which peak T_wg reaches the upper edge of the configured tensile table. Above that edge the structures screen has no allowable. For the demo engine it is 1255 K, `wrought_Haynes_plate`.
    - The gas scale is interpolated between the two computed grid points that bracket the edge. The coolant rise is read at that scale.
    - When the report runs the transient, it runs a second transient at the steady-threshold scale. That transient's start-up overshoot (firing peak minus steady T_wg) is subtracted from the edge, and the threshold is interpolated again.
    - The overshoot is taken at the steady-threshold scale. It grows with the scale, so this slightly over-states the threshold.
    - The design-checks row and section 5 both give this number.

    The demo engine (`configs/demo_3kN_40bar.yaml`) stays inside the 1255 K edge as built, with a peak T_wg of 1163 K, so the report gives the held band of 1.31 to 3.10 and no threshold. A typical LOx-led stand start adds a larger start-up overshoot than the schema-default ramp, so the start profile matters and the report states which one it used.

**Assumptions.** The scale is uniform along the wall. CR-171714 shows Bartz over-predicting more away from the throat, so throat values at a given residual are optimistic.

**What the band is not.** It is not a correction and not an uncertainty. A design that needs the residual to survive is not supported by the unmodified model (a stated design rule). The check is reported as RELIES ON RESIDUAL.

The band applies only to an alcohol-cooled circuit 0, the coolant the residuals were held on.

## Injector

`injector.design.size(res)` takes the analysed design point:
- LOx and fuel flows, with any film flow excluded;
- Pc and dP/Pc from the feed block;
- the fuel temperature at the jacket outlet if fuel-cooled, else `operating.fuel_T`;
- LOx at 90.17 K or `operating.ox_T`.

It sizes ox-centred bi-swirl coaxial elements with these calls:
- inner LOx swirler: `swirl.size`, inviscid, at the given cone angle;
- outer fuel swirler: `swirl.size_outer_stage_fixed_core`, around the LOx post plus `t_post`.

The friction model then gives the delivered Cd and dP. With `resize_to_friction`, each swirler is scaled geometrically until the friction dP equals the design dP. `tests/test_product.py` locks that equivalence.

The held swirl Cd residuals come from registry entry `swirl_cd`: the E4 CdA mean and the Ahn & Lee friction minimum and maximum. For each, the report gives dP (1 + r)² at fixed flow and the fuel feed margin left. These are residuals as the data give them, not an uncertainty.

The chug screen is Wenzel-Szuch, unconditional criterion only.

Element choices are inputs (`injector` block). The cone angle and inlet counts default to the E4 heritage values. `n_elements` and `t_post` have no default.

## Start-up stress and shutdown

- **`analysis.startup_stress(res, run)`.** The steady station screen ([structures](structures-chamber.md)) at each transient output time from Pc ≥ 30 % of nominal to cut-off. It uses the transient's own temperatures, coolant pressure and closeout node, so the closeout lag enters the mismatch membrane, and scales the steady gas pressure by Pc(t). The cycle definition is the steady screen's. A snapshot outside the material tables is reported as such and never extrapolated. CLI: `bsep transient CONFIG --stress`.
- **`analysis.shutdown_study(res, lags, holds)`.** Runs the transient for each fuel lag and each jacket-outlet hold `transient.p_hold`: a floor on the outlet pressure from a back-pressure or relief element. It reports the post-cut-off peaks and boiling. CLI: `bsep shutdown CONFIG --lag 0 2 4 --hold 1.01325 20 40`.
- **Not modelled.** The hold element's relief behaviour and the pressure rise of trapped liquid are not modelled (flagged).

## Parallel CEA

rocketcea runs the Fortran CEA through files in one data directory. Processes that ran CEA at the same time overwrote each other's files, and the error was "Fortran runtime error: End of file". `thermochem/cea.py` now gives each process its own copy under the temp directory and removes those of processes that have exited. This fixes the band, the report and any study script that uses a process pool.

## Exit codes

<a id="exit-codes"></a>
`bsep run`, `report`, `datasheet`, `transient`, `fire`, `plan` and `verify` end with one of these codes. The failed and the open checks are listed at the end of the output.

| Code | Meaning |
|---|---|
| 0 | Solved, and no check failed. Open checks are listed under NOT CHECKED |
| 1 | The model could not solve the case |
| 2 | The config is not valid, or the output folder of `run`, `report` or `transient` is a link or a file. This is found before the analysis starts. `bsep check` also gives 2 when the config alone shows that the analysis will stop |
| 3 | Solved, and at least one check failed: a FAIL row of the design-checks table, a limit passed in a fire, a failed or unsolved fire of a plan, or a FAILED registry entry |

- `--strict` gives 3 for open checks as well: NOT CHECKED and NO DATA rows, an unvalidated fire, or a PENDING or BLOCKED registry entry.
- Parts that were left out on purpose, for example with `--quick`, read NOT RUN and do not count as open. The feed pressure is different: with `bsep run --no-regen` the side that feeds a jacket reads NOT CHECKED and counts, because the supply may be short.
- `bsep datasheet` ends with the code of `bsep run` for the same design. Its sheet also marks values OUTSIDE that are no check of the design, such as the wall without its silica layer.
- `bsep transient` counts the checks of the transient only.
- Code 3 is new. Before it, these commands gave 0 when a check failed, so a script that stops on any code but 0 now stops there. To keep the old behaviour in a shell: `bsep report CONFIG || [ $? -eq 3 ]`.
- `bsep cad` keeps its own codes ([CAD parts](cad-parts.md)).
