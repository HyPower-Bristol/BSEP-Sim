# Sensitivity, presets, datasheet

Status 2026-12-17: built and tested (`tests/test_sensitivity.py`, `tests/test_presets.py`, `tests/test_datasheet.py`). Closes feature-status rows L17, E20, W36 (sensitivity and tornado), M03, M06 (presets), V02 (report PDF), V03 (datasheet). Nothing here adds physics: each part calls the product function that owns the number.

<a id="sensitivity"></a>

## Sensitivity (`bsep sensitivity CONFIG`, `bsep_sim/optimise/sensitivity.py`)

**What it is.** A what-if sensitivity: each chosen input is moved by -step and +step, one at a time, the others held, the needed tier is re-run, and the outputs are read through `optimise.metrics`. Result per (input, output): output at the low and high step (tornado data), swing, central difference dOutput/dInput in the input's unit, elasticity dlnY/dlnX, and a curvature term (high - 2 base + low). **It is not an uncertainty.** The step is the caller's choice and is printed; no input here has a measured or stated error. A failed step (for example a coolant inlet temperature outside the IPA table) is reported and the derivative becomes one-sided; nothing is dropped.

Inputs (`--inputs`, default every one the config has): `pc`, `of`, `eta_cstar`, `thrust`, `channel_width`, `channel_height` (every station of the profile scaled by one factor; the throat value is shown), `n_channels` (absolute step 1), `liner_thickness` (all stations scaled), `roughness` (Ra), `coolant_T_in`, `gas_scale` (multiplier on the held gas-side model), `delivery_pressure` (fuel, abs). Step: `--step 5%` for all, or per input `pc=2%`, `n_channels=1`, `coolant_T_in=10` (a plain number is in the input's unit).

Outputs (`--outputs`, any `bsep_sim.optimise.metrics` name): ideal and delivered Isp, delivered thrust, peak hot wall, coolant outlet T, jacket dP, fuel pressure margin, minimum yield SF. Tier: when every chosen output is a performance quantity the cooling march is skipped (0.2 s for 5 runs); otherwise the full analysis runs, in parallel (`--workers`, default 4). `--ipa-table` uses the IPA property table (about 20 times faster; the wall differs by about 0.1 K, see [optimiser](optimise.md)).

Design semantics: the thrust target is held, so a Pc step re-sizes the throat while the channel dimensions stay as built. Fixed hardware at another Pc is `bsep throttle`. The gas-side ratio table is carried by x/r_t and is extrapolated away from the Pc it was run for.

Outputs: console table per output (sorted by swing), CSV (`--out`, long format, one row per input and output), `--json`, `--svg DIR` (one tornado SVG per output, `figures.tornado`), `--handcheck`.

<a id="stated-ranges"></a>

### Stated ranges (`--ranges`, `bsep_sim/optimise/stated.py`)

The equal step above compares inputs, but no input moves by exactly 5 %. With `--ranges` each input that has a range with a source is also moved to the ends of that range, and a second tornado shows only those inputs. The others are held and listed with the reason. The derivatives still come from the small step. Three kinds of range are used and no others:

| Kind | Inputs | Range | Source |
|---|---|---|---|
| Measurement | any input in `stated_errors` of the design file | value $\pm$ `plus_minus` | the `source` text of the entry, which is required |
| Held residual | gas-side scale | measured over predicted heat flux, $1/(1 + d)$, lowest to highest of the 80 nozzle stations: 0.472 to 1.147 | `data/validation/bartz_aerojet_ethanol_residuals.csv`, NASA CR-171714 |
| Published | channel roughness of a printed IN718 jacket | 5.3 to 33 um over all print angles | Stimpson et al. 2016, Raeymaekers and Berfield 2025 |

```yaml
stated_errors:
- {input: coolant_T_in, plus_minus: 2.2, kind: limit, source: "thermocouple data sheet"}
- {input: pc, plus_minus: 0.5, percent: true, kind: standard, source: "calibration certificate"}
```

`limit` means the value is inside the span, `standard` means one standard uncertainty. The heat-flux residuals apply to alcohol fuel and to Bartz 1957 as published. A design with a ratio table, another scale or the integral model gets no range for the gas side. The tests ran at 6 to 26 bar, and a design outside that is marked EXTRAPOLATED. At 5 of the 80 stations, four of them just before the throat and one further up the convergent, the measured flux was above the prediction. That is the unsafe side for a wall temperature, so the whole range is used and no share of it is cut off. The barrel stations are left out for the reason given in the [comparison](heat-gas-side.md): Bartz has no injector model, and the flux at the face of the platelet injector is close to zero (ratio down to 0.01). All rows are tests without film cooling. A stated error on the gas-side scale is refused: it is the multiplier of a model, and a measurement error does not replace the residual of that model.

In the app: Results, What-if sensitivity. It runs again by itself when the design changes, with 40 cooling stations and the IPA property table (demo engine: 14 s). In the report: section What-if sensitivity, left out with `--quick` or `--no-sensitivity`.

Demo engine (`demo_3kN_40bar`), peak hot wall 1163.5 K:

| Input | Range | Peak hot wall, K | Jacket pressure drop, bar |
|---|---|---|---|
| Gas-side scale | 0.472 to 1.147 | 991 to 1192 | 7.20 to 7.41 |
| Channel roughness | 5.3 to 33 um | 1163.5 to 1163.5 | 3.61 to 20.0 |

Checks (`tests/test_sensitivity.py`): the residual range against a separate sort of the file, the ends of a stated chamber pressure against two direct CEA calls, and the wall slope of the 40-station run against the full run (within 4 %).

### Hand checks (`validation/handcalc.sensitivity_checks`)

Bands are written in the code before the comparison and not changed. TC-A design, step 5 %, direct IPA properties (`--handcheck`):

| Pair | Band (hand/sim, stated first) | Hand | Sim | Ratio | Status |
|---|---|---|---|---|---|
| dIsp_ideal/d(O/F), two CEA points at +-1 % | 0.97 to 1.03 | 43.37 s | 43.43 s | 0.9987 | lines up |
| dlnIsp_ideal/dlnPc = eps pa / (Pc Cf_amb) | 0.85 to 1.02 | 0.08045 | 0.0818 | 0.9835 | lines up |
| d(fuel pressure margin)/d(delivery pressure) = 1 | 0.999 to 1.001 | 1 | 1.0000 | 1.000 | lines up |
| dT_out/dT_in = 1 - (T_out - T_in)/(T0 - Tb_mean) | 0.8 to 1.05 | 0.912 | 0.594 | 1.535 | explained difference |
| dT_wg,max/d(gas scale), resistance network (plain gas side only; not TC-A, which has a deposit and a ratio table) | 0.75 to 1.02 | 487 K | 443 K | 1.10 (1 kN example) | explained difference |

For the `explained difference` rows the cause is in the check. Two stated expectations were wrong and are kept wrong here: (1) on the plain 1 kN example (`tests/test_sensitivity.py`) the gas-scale derivative of the hand resistance network came out 10 % above the sim, not below: the sim's coolant warms by a fraction of a kelvin at the hottest station, its viscosity drops and h_c rises about 2 % per 10 % of scale, which offsets the extra wall rise; the plane-wall form was ruled out (the cylindrical wall reproduces the base wall temperature exactly and moves the derivative 0.5 %). (2) The coolant-outlet derivative with constant cp is 0.91; with the enthalpy balance 0.47; the sim, 0.59, is between them (IPA at 8 MPa and 503 K is near its critical point). That gap is not resolved by hand.

### TC-A result

Step 5 % (n_channels +-1). Direct IPA properties, 23 analyses (about 7 min on a loaded machine). Top inputs per output, by swing (high step minus low step); dY/dX per the input's unit, elasticity dlnY/dlnX:

| Output (base) | Input | Low | High | dY/dX | Elasticity |
|---|---|---|---|---|---|
| Sea-level Isp, ideal 1-D [s] (260.29) | eta_cstar (-) | 247.27 | 273.3 | 276.9 | 1 |
| | of (-) | 256.73 | 263.25 | 43.43 | 0.25 |
| | pc (bar) | 259.17 | 261.3 | 0.3548 | 0.0818 |
| Delivered sea-level Isp [s] (254.87) | eta_cstar (-) | 242.21 | 267.53 | 269.3 | 0.993 |
| | of (-) | 251.51 | 257.6 | 40.6 | 0.239 |
| | pc (bar) | 253.7 | 255.94 | 0.3734 | 0.0879 |
| Sea-level thrust with divergence, friction and kinetic losses [N] (1958.4) | of (-) | 1959.3 | 1957.1 | -14.74 | -0.0113 |
| | eta_cstar (-) | 1959.1 | 1957.8 | -13.89 | -0.00667 |
| | pc (bar) | 1957.8 | 1959 | 0.1996 | 0.00611 |
| Peak hot-wall temperature [K] (1244.2) | eta_cstar (-) | 1170.5 | 1294 | 1314 | 0.993 |
| | pc (bar) | 1198.7 | 1258.6 | 9.998 | 0.482 |
| | of (-) | 1215.4 | 1263.3 | 319.6 | 0.385 |
| Coolant outlet temperature [K] (503.15) | eta_cstar (-) | 475.83 | 527.89 | 553.9 | 1.03 |
| | of (-) | 489.09 | 514.94 | 172.4 | 0.514 |
| | coolant_T_in (K) | 494.35 | 511.75 | 0.5937 | 0.346 |
| Jacket pressure drop [bar] (10.092) | n_channels (-) | 12.764 | 8.1788 | -2.292 | -2.04 |
| | channel_width (mm) | 11.823 | 8.6903 | -8.827 | -3.1 |
| | channel_height (mm) | 11.656 | 8.8093 | -18.98 | -2.82 |
| Fuel delivery pressure to spare [bar] (4.7513) | delivery_pressure (bar) | 0.32564 | 9.177 | 1 | 18.6 |
| | pc (bar) | 7.998 | 1.4373 | -1.093 | -13.8 |
| | n_channels (-) | 2.0795 | 6.6567 | 2.289 | 4.34 |
| Minimum yield safety factor [-] (0.043653) | gas_scale (-) | 0.054148 | 0.034425 | -0.1972 | -4.52 |
| | liner_thickness (mm) | 0.052034 | 0.035613 | -0.2053 | -3.76 |
| | channel_height (mm) | 0.051988 | 0.035753 | -0.1082 | -3.72 |

Delivery pressure moves nothing but the feed margin (1 bar per bar). Eta_c* is an input, so its row is a what-if, not a finding; its T_wg elasticity of about 1 is the T0 = Tc eta_c*^2 rule, flagged as extrapolated below 0.95. The minimum yield SF is 0.044 because the hot wall is above the held tensile data, so its derivatives describe a screen outside its tables.

## Presets (`bsep preset`, `bsep_sim/engine/presets.py`)

<a id="preset-resize"></a>

**Resize only** (`bsep preset resize CONFIG --thrust N --pc bar [--channel-rule geometric|velocity] -o new.yaml [--run]`). The sizing chain is `optimise.problem.Problem` (quantity states of C7/M01/M11), so the new throat is the one a Problem with that thrust and Pc gives. Kept: contraction, L*, eps, bell fraction and angles, `lambda_div`, channel count, helix and split positions (all in x / r_t). Scaled by the stated rule: channel width and height at every station and every point, and, if present, manifold areas (x f squared) and hydraulic diameters (x f). Rule `geometric` (default): f = new / old throat radius, so section, rib and aspect ratio scale with the engine. Rule `velocity`: f = sqrt(new / old total flow), so coolant velocity at the design point is kept. Held as built: liner thickness, Ra, corner fillet (printing limits, not engine size), the feed block (stand pressures, line losses, flow limits) and injector element count. A film block is refused. The output YAML is a full validated config; the printed table lists every changed field with its rule.

Hand check: at fixed Pc, O/F, eps and eta, throat area is proportional to thrust, so 2000 to 3000 N gives a throat radius ratio of sqrt(1.5) = 1.22474 (test, 1e-9).

<a id="preset-reuse"></a>

**Reuse the injector** (`bsep preset reuse-injector CONFIG [--into NEW.yaml] --p-fuel bar(g) --p-ox bar(g) | --pc bar --of x ...`). The designed CdA of each side (design flow over sqrt(2 rho dP_inj), `engine.hardware.freeze`) is held; flows, O/F, Pc and the delivery pressures to set are solved by `engine.offdesign.predict_fire` (any two of Pc, O/F, flows, delivery pressures), on the design's own hardware or on `--into`, for example a resized engine. Output is the `bsep fire` prediction with its limits and flags. Hand check: at the design's required delivery pressures the design flows and Pc come back (mdot = CdA sqrt(2 rho dP); test within 2 %).

<a id="datasheet"></a>

## Datasheet (`bsep datasheet CONFIG -o file.pdf`, `bsep_sim/report/datasheet.py`)

One A4 landscape page, HTML (self-contained, inline SVG) and PDF (vector). Rows: performance (thrust, Isp ideal and delivered with the c* efficiency stated and marked input, Pc, O/F, flows), geometry (throat, exit, length, L*), thermal (peak hot-wall T with and without the silica layer, each against its limit; coolant outlet; jacket dP; heat flux), feed margins, structures, printability minimums. The without-silica number is a second analysis with the deposit block removed (run in parallel). Each row carries status, limit with a check, and source.

Status: `input` (set by the config, or geometry computed from it), `cross-checked` (a `validation/handcalc` check for that quantity lines up, read live), `validated` (compared with a measurement of this engine with a stated residual: assigned only when one exists; none for TC-A), `UNVALIDATED` (everything else, including every wall temperature, the coolant pickup, jacket dP and structures). Limits: wall limit and caution from `engine.hardware.default_limits`, printability and L* from the design's `limits` / `limits_profile`; none held shows as "none held", never invented. No uncertainty is shown. The silica caveat is printed on the page.

Drawings: contour with the channel span, channel section at the throat, wall temperature along the engine (with, without the layer, coolant bulk, limits).

<a id="report-pdf"></a>

## Report PDF (`bsep report CONFIG --pdf`)

See [design report](design-report.md). `bsep_sim/report/pdf.py` lays the report blocks on A4 pages with matplotlib's PDF backend (no HTML engine is installed). Text and tables are vector with embedded fonts; report figures are 300 dpi images.

## Limits

- Sensitivity is local (central difference at the stated step) and design-mode; a nonlinear output needs a smaller or larger step, and `curvature` says how much.
- The `n_channels` step assumes the layout accepts the new count (an up-and-back layout needs an even count).
- Presets do not re-check the resized design: run `bsep report` or `bsep datasheet` on the new config. The feed block is not scaled, so a bigger engine may fail its feed margin, which is the point of the check.
- The report PDF figures are raster; the datasheet drawings are vector.
