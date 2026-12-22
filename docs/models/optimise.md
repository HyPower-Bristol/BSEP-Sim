# Design optimiser, trade studies, sweeps and fixed/solved problems

!!! warning "The "recommended design" column predates the current bell"
    The study below was run on TC-A with a different bell contour. The optimiser clears a given `lambda_div` when the bell changes. IN718 conductivity was corrected after the study, so its wall temperatures are 7 to 35 K too low.

Status 2026-12-16: built and tested (`tests/test_optimise.py`, 32 tests, all pass). The three studies below were run for real; their folders were in `runs/studies/` of the team copy. Results sit on model error (see the warning), and none of the TC-A numbers here has been checked against a fire. Package: `bsep_sim/optimise/`. Example: `configs/studies/demo_channels.yaml`. CLI: `bsep optimise study.yaml`, `bsep trade study.yaml`, `bsep sweep CONFIG --kind ...`.

## Read this first

- **An optimum sits on model error.** The optimiser finds the best point of the model. The wall model carries errors of tens of kelvin (the two JPL heat loads alone differ by 35-50 K in every study below), so a 5 K gain is within model error. The UI must show, next to every optimum, the spread between the heat-load cases (`spread:<metric>` in the table) in place of a single number.
- **The optimiser moves design variables only.** Efficiencies, model constants, heat-load tables, material data and stand limits are refused at the boundary with a message. Heat load enters as named `cases` that are evaluated for every design; the objective or a constraint then takes the worst case, the best case or one named case.
- **Every design tried is kept**, including the infeasible and the crashed, with the reason. Nothing is dropped.

## The three studies

Fixed in all three: IN718, 0.8 mm liner, 1.5 mm true channel width, as-printed finish (Ra 13.5 um), 90 bar(g) IPA, 30 um silica layer, 2 kN unless it is the variable. Heat load: two cases, JPL median and JPL highest (both with gas radiation). Pressure limit: 91.0 - 1.2 Pc - 1.5 x jacket drop - 1.67 (manifold) - 1.48 (injector Cd) >= 0. Channel layout is re-derived for every design (helix macro: channel count from a 1.05 mm minimum rib at the throat; split macro: split positions from the same rib).

### Study 1: TC-A channel layout for the lowest wall at 60 bar

Method: differential evolution plus coordinate refine, seed 1. 564 designs, 409 feasible, 155 infeasible, none crashed. 216-252 s on 4 cores (946 s of analysis). Reruns reproduce the same 564 designs and best.

| | Recommended design | Best found |
|---|---|---|
| Helix angle | 65.0 deg | 66.1 deg |
| Height at the throat | 1.5 mm | 1.5 mm (lower limit) |
| Height away from the throat | 3.0 mm | 3.05 mm |
| Pinch from / to (x/r_t) | -1.5 / 0.4 | -1.2 (range limit) / 1.29 |
| Channels | 9 | 9 |
| Peak wall, JPL median | 1206.9 K | 1202.0 K |
| Peak wall, JPL highest (the objective) | 1253.6 K | 1248.5 K |
| Spread between the two cases | 46.7 K | 46.5 K |
| Stacked pressure margin | 2.00 bar | 0.01 bar (limit) |
| Minimum rib | 1.086 mm | 1.051 mm |
| Jacket pressure drop | 9.24 bar | 10.57 bar |
| Check at 150 stations, direct IPA properties | 1254.1 K, margin +2.07 bar | 1249.2 K, margin **-0.05 bar** |

**What it found.** The macros reproduce the recommended design exactly (9 channels, gable 38.72 deg, split at x/r_t -2.82 and 2.56 against -2.8 and 2.6), and the optimiser does not find a different design: it finds the same one, 5 K cooler (0.4 %), by spending 2 bar of the pressure margin. Three of the five variables end on a limit (throat height at the 1.5 mm print limit, pinch start at its range end, the pressure margin at zero), and at 150 stations the optimum is 0.05 bar short, so it sits on the limit within the numerical resolution. With 1 bar of margin kept the best is 1248.8 K. Reading: the recommended layout is at the optimum of this family; the remaining lever is the heat load, not the channels. Sensitivity around the best (step 5 % of the range): helix angle 4 K, throat height 5.5 K, the others under 0.1 K; rank correlation with the wall: throat height +0.80, helix -0.65.

### Study 2: wall temperature against delivered Isp over Pc and O/F

Method: NSGA-II (plain numpy), 12 x 2 population, 18 generations, seed 1. 439 designs, 391 feasible, 48 infeasible, none crashed; 157 on the front. 749 s on 4 cores (2794 s of analysis, with losses and boundary-layer terms). Nozzle area ratio fixed at 9.07, so exit pressure moves with Pc. The heat-load tables are for 60 bar and are carried to other Pc by x/r_t (an extrapolation, flagged by the analysis).

Pareto front, every sixth or so design (wall is the worse of the two cases; delivered Isp includes divergence, boundary-layer and kinetic losses at the input c* efficiency 0.94):

| Pc (bar) | O/F | Peak wall (K) | Case spread (K) | Delivered Isp (s) | Stacked pressure margin (bar) |
|---|---|---|---|---|---|
| 46.4 | 1.20 | 1044 | 43 | 228.3 | 13.3 |
| 50.1 | 1.20 | 1050 | 34 | 230.6 | 9.7 |
| 55.7 | 1.23 | 1086 | 36 | 235.5 | 1.5 |
| 57.2 | 1.28 | 1127 | 36 | 240.2 | 1.2 |
| 58.9 | 1.35 | 1177 | 46 | 244.9 | 0.7 |
| 55.9 | 1.50 | 1229 | 40 | 251.0 | 6.7 |
| 55.9 | 1.66 | 1278 | 41 | 256.3 | 8.6 |
| 62.7 | 1.71 | 1319 | 42 | 260.6 | 1.4 |
| 63.8 | 1.88 | 1355 | 48 | 262.7 | 1.4 |

The current design (60 bar, O/F 1.5) is at 1253.6 K and 253.1 s, about 0.6 s below the front at that wall. The front is monotone: about 10 s of Isp per 100 K of wall. The low end sits on the O/F lower bound (1.2) and the high end on the pressure limit (Pc 64 bar). Balanced compromise (equal weights on the normalised front): Pc 57.2 bar, O/F 1.24, 1096 K, 237.0 s. Single-variable sensitivity there: O/F moves the wall 23 K per 5 % of its range, Pc 2 K. Check at 150 stations with direct properties: 1101.1 K (table run 1096.2 K), margin -0.04 bar (the compromise design is on the pressure limit).

### Study 3: thrust and contraction ratio (`bsep trade`)

Grid, 5 x 5, 53 s on 4 cores. Peak wall, worst of the two cases (K), with the pressure margin below it; "x" = fails the stacked pressure limit, "fail" = the jacket cannot pass the flow:

| Thrust (N) \ contraction | 3 | 4.25 | 5.5 | 6.75 | 8 |
|---|---|---|---|---|---|
| 1000 | fail | 1336 (7.4) | 1307 (9.5) | 1315 (10.2) | 1312 (10.6) |
| 1500 | fail | 1282 (5.7) | 1281 (7.1) | 1280 (7.7) | 1278 (8.0) |
| 2000 | 1320 x (-36) | 1252 (1.2) | 1256 (2.4) | 1256 (3.1) | 1251 (3.6) |
| 2500 | 1257 x (-42) | 1230 x (-3.9) | 1235 x (-2.4) | 1235 x (-1.6) | 1231 x (-1.1) |
| 3000 | 1241 x (-47) | 1216 x (-8.9) | 1219 x (-7.5) | 1216 x (-6.4) | 1222 x (-6.1) |

Contraction ratio hardly changes the wall above 4 (within 6 K at 2 kN); below 4 the channels choke the jacket (drop of tens of bar). Thrust matters through the pressure budget: a bigger throat runs cooler (1252 K at 2 kN, 1216 K at 3 kN) but the 91 bar delivery runs out at about 2.2 kN at this layout. Fuel flow stays under the 1.3 kg/s limit everywhere (0.83 kg/s margin at 3 kN). The 1000 N and 1500 N contraction-3 points fail because no inlet pressure inside the property table (50-150 bar) pushes the flow through (the table's own limit is named in the reason).

## Hand calculations and known answers

| Problem | Known answer | Optimiser | Match |
|---|---|---|---|
| Minimise (x-1)^2 + (y-2)^2 with x + y <= 2 (DE + refine) | x 0.5, y 1.5, f 0.5 (projection on the half-plane) | x 0.5012, y 1.4988, f 0.50001; 1274 designs, 577 infeasible kept | 0.1 % |
| ZDT1, two objectives, 4 variables (NSGA-II) | front f2 = 1 - sqrt(f1), area 2/3 | 354 non-dominated designs, largest miss from the front 0.0045, area 97.2 % of 2/3 | front found |
| Integer + choice + float, grid | n 3, kind b, t 0.25, f 0 | exact | exact |
| **TC-A engine: ideal area ratio for maximum sea-level thrust** at fixed throat, 60 bar, O/F 1.5: exit pressure = ambient | CEA root of p_e = p_a: eps 7.8375; perfect-gas hand, gamma 1.169 at the chamber: eps 8.487 | DE on `chamber.eps`, objective max thrust: eps 7.8379 (thrust 1995.69 N), 169 designs, 7 s | 0.005 % against the CEA root; hand is 8.3 % high |

The hand value is high for a stated reason: it holds gamma at its chamber value, and it falls along an equilibrium nozzle. The perfect-gas formula itself is tested against the isentropic table (Mach 2, p/p0 0.1278, A/A* 1.6875). Optimum at the sea-level pressure is the same place the thrust derivative vanishes, which is what the optimiser found without being told.

<a id="independent-checks"></a>

### Independent checks of the optimiser and the studies

`tools/validate_optimiser.py` compares each part with an answer that does not come from the optimiser, on the demo engine. The tolerances are in the tool and were set before the comparison. The table is `data/validation/optimiser_checks.csv`: 64 rows, 5 failed, 5 not checked. A failed row stays in the table as FAIL.

| Part | Compared with | Result |
|---|---|---|
| Metric library | hand arithmetic from CEA values, the raw station values, the pressure budget, the tank volumes | 27 of 32 metrics compared, 25 inside their tolerance |
| Optimum of one variable | exit pressure equal to ambient (area ratio), a scan of 1201 CEA points (O/F) | 5.5226 against 5.5223, 1.8961 against 1.896 |
| Optimum of two variables, `configs/studies/demo_channels.yaml` | a 21 x 21 grid run by a plain loop, then the helix angle solved for the pressure limit at 21 heights | coolest wall 1122.59 K, best grid point 1124.0 K, on the limit 1122.18 K |
| Robust optimisation | the same loop in three heat-load cases, 441 designs. 11 work in all three, 146 in the published case alone | 225.71 s against 225.08 s at the best grid point, both limits met in every case |
| Parallel evaluation | the same 36 designs in one process | bit for bit the same, 2.7 times faster with 4 processes |
| Fast tiers | the clock, and 480 stations with direct properties | sizing 23 ms (limit 50), march 234 ms with 40 stations and 604 ms with 120 (limit 1000). Peak wall 0.1 K off, jacket drop 0.8 % low |
| Study runner | 12 rows of the CSV analysed again | the same to the last digit, plot and best design match the CSV |

**Failed rows.** Two pressure margins are 0.003 bar below the hand value: the inlet pressure solve stops once the jacket outlet is within 5 kPa of the injector pressure. From the inlet pressure itself the margin agrees. The other three are one finding: on the study of two variables the optimiser ends 0.4 K and 0.65 deg away from the best design on the pressure limit. The `coordinate` refinement moves one variable at a time and stalls where a limit runs across both. The design it gives is allowed and cooler than every grid point. Where such a difference matters, narrow the ranges around the result and run again.

**Not checked here:** the separation margin, the Melan and shakedown ratios, wall life and the rail exit speed. The models behind them have their own pages.

<a id="study-robust"></a>
### Robust optimisation (`--over`)

`bsep optimise study.yaml --over 1.3 3.1` asks for a design that also works when the model over-predicts the coolant temperature rise 1.3 and 3.1 times. For each factor $k$ the gas-side scale $s$ is solved on the starting design so that $\Delta T(s) = \Delta T(1) / k$, which matches the residual in the quantity it was measured in. Every design is then analysed once for each case, and each goal and limit takes its worst case. The factors are the user's. The scale is fixed for the whole study, so away from the starting design the factor is only near $k$.

<a id="sweeps"></a>

## Standard sweeps (`bsep_sim/optimise/sweeps.py`, `bsep sweep --kind`)

One result format for every sweep: `SweepResult(kind, title, axes, columns [key, label, unit], rows, optimum, current, notes, hand)`. Optimum records say which column, which curve (the other axes), the grid point and the refined optimum. `current` is the config's own point. Up to four nested variables (`sweep(cfg, {"of":..., "pc":..., "eps":..., "frozen":...})`). Kinds: `of` (c*, Tc, gamma, molar mass, vacuum and sea-level Isp, ideal and with c* efficiency, shifting and frozen, several Pc), `pc`, `eps` (with the sea-level optimum and hand value), `altitude` (hardware sized at sea level; thrust, Isp, Schmucker separation flag), `lstar` (chamber volume, cylinder and chamber length, residence time), `throat` (thrust or throat size against flow), `burn` (burn time from tank volumes at the design flow, usable fraction an input), `nested`. The old grid command (`bsep sweep` with no `--kind`) is unchanged.

Speed: O/F sweep, 21 values x 4 pressures x shifting and frozen = 168 points: 0.4 s in process, 2.0 s for the whole CLI call (the library rebuilds the IPA card for every CEA call, 20 ms; the sweeps keep the CEA object, same numbers to the last digit).

| Check (TC-A, 60 bar, O/F 1.5 unless stated) | Hand | Sweep | Ratio |
|---|---|---|---|
| c* from Tc, molar mass, gamma: sqrt(R Tc / M) / Gamma(gamma), shifting, all 84 points | | CEA c* | 0.9993-1.0020 |
| Same, frozen, all 84 points | | CEA c* | 1.003-1.024 (hand uses the equilibrium gamma) |
| O/F of maximum sea-level Isp, ideal, 60 bar | 1.9615 | 1.9615 | exact |
| O/F of maximum c*, vacuum Isp, sea-level Isp (shifting) | | 1.758, 1.949, 1.962; frozen 1.690, 1.730, 1.733 | |
| Altitude 0 m thrust against the design thrust | 2000 N | 2000.0 N | exact |

## Fixed / solved / range / target / limit (`bsep_sim/optimise/problem.py`)

Any quantity can be fixed, solved, ranged, a target or a limit, in any combination. `Problem(cfg, {"thrust": 2000, "d_t": 0.016, "pc": {"state": "solve"}}).solve()`. It counts unknowns against equations: equal gives a root solve (scipy), too many equations gives a plain over-determined message, too many unknowns needs an objective (then the optimiser takes the spare freedom) or says what to fix. Core sizing problems run on the 2 ms CEA chain; anything with config paths or full-analysis metrics runs the analysis per point. The result carries the same keys as `bsep_sim/server/quantities.py` (`values`, `patch`, `unknown`, `equations`, `solved`, `limits`), and a test checks the two give the same numbers (pe differs by 0.016 %: the server uses CEA at 298 K fuel for p_e, this module the config's fuel temperature).

Worked cases of section 2.7 that are built and tested:

| # | Case | Result here | Hand estimate | Reproduces |
|---|---|---|---|---|
| 1 | Size from thrust | r_t 8.214 mm, mdot 0.7844 kg/s, Isp 260.0 s | same | yes |
| 2 | Thrust from the throat | 2000.0 N | 2000 N | yes |
| 3 | 16 mm throat, solve Pc | 62.97 bar, mdot 0.781 | 63.2 bar (Cf not re-evaluated at the new Pc) | yes, 0.4 % |
| 4 | Thrust out of reach (eps free) | message: needs Cf 1.658; highest Cf 1.575 at O/F 1.5 | Cf 1.658; 1.62 at O/F 1.96 | needed Cf yes; the maximum differs because O/F is 1.5 here |
| 5 | O/F for maximum Isp | O/F 1.9606, 287.452 s | 1.961, 287.45 s | yes |
| 6 | Optimum expansion | eps 9.071 by search; 9.064 by solving p_e = p_a at O/F 1.96 | 9.07 | yes, 0.08 % between the two ways |
| 23 | Feed-limited Pc (margin target 0, full analysis) | 70.99 bar | 69.2 bar with an 8 bar jacket drop | partly: the model's jacket drop at that Pc is 5.8 bar, not 8 |
| 26 | Only Pc and O/F set | "under-determined", names area ratio and engine size | text | yes |
| 27 | Thrust, flow, Pc, O/F, eta, eps all fixed | "254.9 s but the model gives 260.0 s (1.9 % apart)... eta_cstar would be 0.922" | 254.9 s | yes |
| 28 | 1255 K limit unmeetable (bare, no layer) | "no point inside the bounds meets every limit... T_wg_max_K 1398.8 <= 1255 violated" | infeasible with the lowest found | yes |
| 29 | 9 channels, up-and-back | "must divide by 2 ... Nearest 8 or 10" | text | yes |

Not built: cases 7-22, 24, 25, 30 (hardware mode, tanks, flight, match-a-fire). 24 and 25 are Studies 1 and 2 above.

## API (for the UI)

All in `bsep_sim.optimise`; every object pickles.

- `Variable(path, low, high, kind="float"|"int"|"choice", choices, label, unit, scale, start, levels)`. `path` is a dotted config path or `@macro.parameter`. `scale`: config value = value x scale.
- `Objective(metric, sense, weight, case)`, `Constraint(metric, op, limit, label, case)`. `case`: `worst` (default), `best` or a case name.
- `list_metrics(base_cfg_dict)` gives name, plain-English label, unit, available and why not; any raw summary key is `summary:<key>`. `list_macros()` lists the design macros (`helix`, `height_profile`, `split`, `finish_ra`) and their parameters; `@macro` registers a new one.
- `StudySpec.from_yaml(path)` validates with plain messages (unknown path, low >= high, a blocked model constant, unknown metric, metric needs a block the config lacks, case name unknown). `StudySpec.to_yaml()`.
- `Study(spec, workers=4, progress=cb, cancel=event, warm=designs_df).run()` returns `StudyResult`: `designs` (one row per design: variables, every metric per case as `metric@case`, `obj:`, `con:`, `spread:` columns, `status` ok / infeasible / failed, `reason`, `feasible`, `hash`, `tag`), `best`, `pareto`, `sensitivity` (one-at-a-time and rank correlation), `verified`, `info`, `apply(design, case=None)` (EngineConfig dict), `save(folder)` (CSV files, `study.svg` and the best design), `StudyResult.load(folder)`, `summary()`. `run_study(spec, folder)` reuses the designs already saved there. `progress` gets a dict after every design, `cancel` is an event or a callable. See [Stop, resume and the closest feasible design](#study-resume). Workers are at most 4.
- Methods: `grid`, `lhs`, `de`, `refine` (coordinate or Nelder-Mead), `nsga2`. Seeded; results cached by a hash of the base config, cases, macros, metric parameters and the design values.
- `ipa_table: true` in the spec uses a tabulated IPA property model (`analyze(..., ipa_table=True)`, off by default; results without it are unchanged): 1.2-1.6 s per two-case design instead of 35 s. At the same stations the wall differs by 0.1 K and the margin by 0.001 bar. `verify:` re-runs the best design with other settings (here 150 stations and direct properties); going from 100 to 150 stations moves the wall +0.65 K and the margin -0.07 bar, which is the size of the disagreement at the limits above.

<a id="study-resume"></a>
## Stop, resume and the closest feasible design

**Progress.** `total` is the most designs the method can ask for (population times generations, refinement, closest search and sensitivity). `frac` is the share asked for so far. A search that settles early ends before 100 %.

**Stop.** Ctrl-C in `bsep optimise`, or Stop in the app. The result has every design done so far, `info["status"]` is `cancelled` and the command exits with a code other than 0. The study folder is also written every 5 s, so a killed run keeps its designs.

**Resume.** Run the same command again, or Resume in the app. The searches are seeded and the stored values are exact, so a resumed study asks for the same designs in the same order, takes the stored ones from the file and calculates the rest. The final table is the same as that of a run that was never stopped. The app keeps the 12 newest unfinished studies in `runs/studies/.unfinished`.

**What is stored and refused.** Every row of `designs.csv` holds the version of the code and data tables it came from (`code`) and one hash of the study and its engine (`study`).

| In the study folder | What happens |
|---|---|
| The same study, the same code | goes on from there |
| Designs of another version of the code, or without a version | refused with both versions. `--fresh` starts again |
| Another study, for example another method or other limits | its files are moved to `before_1` (then `before_2` and so on). Its designs are used where they fit |
| `--fresh` | the earlier files are moved to a `before_` folder in the same way |
| An empty file, a file that is not a table of designs, a row that is cut off, or a goal or limit without its number | refused with the reason. In the app the study begins again and says so |
| A recorded metric that is not a number, such as the life of a wall whose screen gives none | kept as it is |

No designs are written over in any of these cases. The hash covers the Python code of the package without its pages, server and report, and the data tables.

<a id="study-limits"></a>
**Limits of a study started from the page** (`STUDY_LIMITS` in `bsep_sim/server/tier3.py`). A study that asks for more is refused with the name of the limit. The time and memory limits end a run in the same way as Stop, between two designs, and Resume goes on with a new allowance. The command line has no such limits.

| Limit | Value | Limit | Value |
|---|---|---|---|
| Designs in all | 3000 | DE generations (`maxiter`) | 200 |
| Time of one run | 60 min | NSGA-II generations | 200 |
| Memory that the run adds (Linux and macOS) | 1.5 GB | Population factor (`popsize`) | 50 |
| Variables | 12 | Samples (`lhs`) | 1000 |
| Goals | 4 | Grid levels | 50 |
| Limits | 20 | Refinement designs | 500 |
| Heat-load cases | 5 | Closest-design search | 300 |
| Points of a fast sweep | 5000 | | |

The memory is the present size of the process less its size when the run began, so an earlier task does not count. Windows does not give it to this check, so only the other limits hold there.

<a id="study-closest"></a>
**Closest feasible design.** When the starting design breaks a limit, the study names the feasible design with the least change from it,

$$ \min_u \sum_i (u_i - u_{i,0})^2 \quad \text{subject to every limit}, \qquad u_i = \frac{x_i - x_{i,low}}{x_{i,high} - x_{i,low}} $$

so the distance depends on the ranges given. `method.closest_evals` (`--closest N`) sets the designs spent on it: sequential quadratic programming (SciPy SLSQP) from the nearest feasible design of the search, with the slopes of the limits from central steps of 0.2 % of the range. Integers and choices stay as in that nearest design. With 0 the answer is the nearest design the search happened to try. It is a local answer: a closer design in another region of the range can be missed. For each limit the table gives the number of designs outside and the best value found. A limit that no design meets is the one to look at first.

Infeasible designs are ranked by $10^9 (1 + v)$ with $v$ the summed violation. Earlier versions used $10^9 + v$, and differential evolution then took a population with no feasible design for a converged one and stopped after the first generation.

!!! warning "Studies run before this change"
    A study with differential evolution whose first generation held no feasible design may have stopped too early, so its result may not be the best one. Run it again. The app shows this note on a saved study that it applies to.

| Check | By hand | Result |
|---|---|---|
| $x + y \le 2$ from (2, 3), both ranges 4 wide | (0.5, 1.5), distance $\sqrt{2 (1.5/4)^2}$ = 0.5303 | 0.5303 |
| The same with $x$ from -1 to 3 and $y$ from -2 to 6 | $x$ = 1.4, $y$ = 0.6, distance 0.3354 | 0.3354 |

The second row by Lagrange: with ranges $R_x$, $R_y$ the changes are in the ratio $R_x^2 : R_y^2$, here 16 : 64 of the 3 to be removed, which is 0.6 and 2.4.

## Limits

- The macros need a one-circuit regen config and a parabolic contour; the split macro covers `single` layout only.
- Study 1 and 2 results are for the clean-gas JPL heat loads with the 30 um layer; the layer is not shown on a hot wall. No result here is a prediction of a fire.
- The IPA table covers 50-150 bar and 285-600 K; designs outside raise an error that is recorded as a crash with the reason.
- Pareto sets from NSGA-II hold near-duplicates (157 designs on a front that is a curve); thin them for display.
- Differential evolution is a heuristic: a second seed can end elsewhere on a flat optimum. The optimum is not proven.
- The full-analysis problems in `problem.py` support: one-dimensional or multi-dimensional root solves on metrics, sweeps over ranges, and search with targets as tolerance limits. Nested root solves inside a search are only done for the core sizing chain.
- Chug margin is recorded, not constrained: all TC-A designs here have injector dP/Pc 0.2, which is not unconditionally stable (margin -1.5).

## Studies in the CAE front end (`/cae`, Studies tab)

<a id="study-board"></a>
**Study board.** One Study object holds a Hold / Vary / Compare role for each stage, the variables (every input whose chip is Range), goals, limits and a method. A template sets the board in one click. The methods are the existing tasks: `sweep` (fast, up to four Range chips), `optimise` (differential evolution, NSGA-II, grid), `sensitivity`, `problem`, and two additive tasks in `server/cae_studies.py` (`st_materials`, `st_opmap`). Each run is listed in the Job manager with progress. Stop keeps the designs done so far and Resume goes on from them.

<a id="chip-states"></a>
**Chips.** Range is the span a study may vary an input over (on a choice such as the liner it compares every option). Limit keeps a study inside a span, and on the hot-wall row it replaces the limit the study carries. Target is a value a study aims at: it is available on the core quantities (thrust, throat, exit pressure) and on results (hot wall, spare fuel pressure, jacket pressure drop), and Solve to a target uses it with the `problem` task. Chips on inputs other than these keep Fixed, Range and Limit.

<a id="study-pareto"></a>
**Result views.** A trade-off shows the front, the feasible and infeasible designs, and for a clicked design its variables, goals and limits. Infeasible designs are kept with the reason. Show on the engine draws that design's contour dashed over the viewport. Use this design applies the design as one undoable edit and records a version.

<a id="study-materials"></a>
**Liner compare.** `st_materials` runs the cooling march of the open design once per liner with only `liner` changed. The limit of each row is the registry limit of that material; a material with no held strength limit is shown as such and not called feasible.

<a id="study-couple"></a>
**Cooling limits O/F and p_c.** `st_opmap` marches the fixed hardware at each (p_c, O/F) of a grid; the throat is re-sized for the same thrust. The best point is the highest ideal Isp with the hot wall under the limit and the spare fuel pressure not negative. Apply best point is one undoable edit; nothing is written by Run.

<a id="study-solve"></a>
**Solve to a target.** One Range chip bounds the unknown and one Target chip (hot wall or spare fuel pressure) is the equation. The solver is `Problem.solve` (see above); a target outside the range is reported, not clipped.

<a id="study-versions"></a>
**Versions.** Opening a design records V0. Each use of a study result, the best point of the map, a material or a restore adds one version with a label and its source; Restore applies the stored design as one edit.

