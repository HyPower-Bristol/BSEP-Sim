---
facts:
  Decides: Which values of several inputs together give the best design within the limits
  features: [O01, O03, O04, O05, O06, O07, O08, O09, O10, O11, M11]
  Gives: The best design, a trade-off between two goals, a map over two inputs, or the value that reaches a target
  Command line: "`bsep optimise`, `bsep trade`, `bsep sweep`"
  Known error: The best design is the best one of the model. A gain smaller than the error of the model means nothing
  Code: "`bsep_sim/optimise/study.py`, `bsep_sim/optimise/problem.py`, `bsep_sim/optimise/sweeps.py`, `bsep_sim/optimise/macros.py`, tests in `tests/test_optimise.py`"
moved:
  example-on-the-demo-engine: [study-2-wall-temperature-against-delivered-isp-over-pc-and-of, study-3-thrust-and-contraction-ratio-bsep-trade]
---
# Studies

A study tries many designs and compares them. Use one when changing inputs by hand on the stage pages is too slow, or when two goals pull against each other.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<figure markdown>
![The study board with its templates, the role of each stage, the method, the goal and the limits](../img/app/study-board.webp)
<figcaption>The study board on the Studies tab.</figcaption>
</figure>

<a id="read-this-first"></a>
## Before you trust an optimum

- **The optimum sits on the error of the model.** The [cooling march](regen-cooling.md) over-predicted the coolant heating of fired engines by 1.3 to 3.1 times, so a design that is 5 K better is the same design. Look for large, flat regions where many designs are good.
- **Optima end up on limits.** The search spends every spare margin you do not protect. Ask for the spare fuel pressure you need as a limit, and leave room for the losses that are not modelled.
- **Only design inputs can vary.** Efficiencies, model constants, heat-load tables and material data are refused, so a study cannot improve an engine by making the model kinder.

Every design tried is kept with the reason if it failed.

<a id="study-board"></a>
<a id="studies-in-the-cae-front-end-cae-studies-tab"></a>
## Run a study in the app

1. Open **Study board** on the Studies tab and press a template, or give each stage a role.
2. Check the ranges under **Variables**.
3. Choose a goal and check the limits.
4. Pick a size and press **Run**.
5. Look at the result, press **Compare with this design** to see both designs in the views of any page, and **Use this design** to keep it. That is one edit, which you can undo.

| Role of a stage | What it does |
|---|---|
| Hold | the stage keeps its values |
| Vary | the inputs marked Range move |
| Compare | each option is tried, such as each liner |

<a id="chip-states"></a>
The card **Range, limits and targets** and the page of all chips count the free inputs, targets and limits of the design, and say what can run with them.

An input takes part when its state is **Range**. **Limit** keeps a result inside a bound, and **Target** gives a value to aim for. A result, such as thrust or Isp, cannot take the state Range and is refused. The states are described on [the app page](../ui.md#change-an-input).

| Method | Use it for | Time |
|---|---|---|
| Sweep | a map over up to four inputs. The number of points is set per input, the design is marked on the curve, and **Use** beside a point takes it into the design | seconds without cooling, minutes with it |
| Optimise | one best design | minutes |
| Pareto | a trade-off between two goals | minutes |
| What-if | which inputs matter. See [Sensitivity](sensitivity-presets.md) | about a minute |
| Compare materials | the same design with each liner | about 15 s |
| Best per material | the best cooling for each liner | minutes per liner, the page gives the expected time of all |
| O/F and p<sub>c</sub> map | the operating points one jacket allows | about a minute |
| Solve to a target | the value of one input that gives a result | about a minute |

<a id="study-materials"></a>
**Compare materials** measures every liner against its own hot-wall limit from the [material library](../guide/material.md#the-library). A stricter limit that you typed for a liner is used for that liner. Each row also has the lowest yield factor of the wall screen and the life. A material without the data for them reads **not checked**.

<a id="study-coolants"></a>
**Compare coolants** runs the same channels with each coolant. A propellant keeps its own flow. Water gets the flow and the inlet pressure of the present coolant and needs a supply of its own. A fuel cools the jacket only when it is the fuel that is burnt.

<a id="study-couple"></a>
**O/F and p<sub>c</sub> map** resizes the throat at each point to keep the thrust. The best point is the highest specific impulse with the wall under its limit and fuel pressure to spare.

<a id="study-solve"></a>
**Solve to a target** needs one Range and one Target. A target that cannot be reached inside the range is reported.

<a id="study-pareto"></a>
**A trade-off** shows every design as a dot and the best ones as a line. Click a dot to see its inputs.

<a id="study-versions"></a>
**Versions.** Each result you use is added to a list with its source, and **Restore** goes back to any of them.

<a id="the-three-studies"></a>
## Example on the demo engine

**Lowest wall temperature.** Four channel inputs were varied, with at least 5 bar of fuel pressure to spare. The search tried 188 designs in 14 minutes, and 26 of them broke a limit.

| | Demo engine | Best found | Allowed |
|---|---:|---:|---|
| Channels | 24 | 26 | 16 to 32 |
| Helix angle | 30° | 45° | 0 to 45° |
| Width at the throat | 1.40 mm | 1.73 mm | 1.2 to 2.0 mm |
| Height at the throat | 1.40 mm | 1.00 mm | 1.0 to 2.0 mm |
| Peak hot wall | 1,164 K | 1,100 K | lowest |
| Spare fuel pressure | 15.1 bar | 6.3 bar | 5 bar or more |
| Smallest channel size | 1.21 mm | 1.00 mm | 1 mm or more |

Helix angle and height both ended on a limit. The search bought 63 K of wall temperature with 9 bar of fuel pressure and a channel at the print limit. Fourteen of the designs tried are within 10 K of the best, so choose among them for ease of printing.

## Study files

The command line reads a study from a YAML file. This is the example above.

```yaml
name: lowest_wall
base: configs/demo_3kN_40bar.yaml
variables:
  - {path: cooling.0.n_channels, low: 16, high: 32, kind: int}
  - {path: cooling.0.helix_deg, low: 0, high: 45}
  - {path: cooling.0.width.throat, low: 1.2e-3, high: 2.0e-3}
  - {path: cooling.0.height.throat, low: 1.0e-3, high: 2.0e-3}
objectives:
  - {metric: T_wg_max_K, sense: min}
constraints:
  - {metric: pressure_margin_bar, op: ">=", limit: 5}
  - {metric: rib_min_mm, op: ">=", limit: 0.8}
  - {metric: channel_min_mm, op: ">=", limit: 1.0}
record: [jacket_dp_bar, T_coolant_out_K]
reference: {cooling.0.n_channels: 24, cooling.0.helix_deg: 30, cooling.0.width.throat: 1.4e-3, cooling.0.height.throat: 1.4e-3}
method: {name: de, popsize: 5, maxiter: 7, seed: 1, refine: coordinate, refine_evals: 24}
ipa_table: true
```

```bash
bsep optimise lowest_wall.yaml       # best design or trade-off
bsep trade thrust_contraction.yaml   # table over a grid
```

| Key | Meaning |
|---|---|
| `variables` | the path of an input in the design with its range. `kind: int` or `choice` for whole numbers and options. A path that starts with `@` is a macro |
| `objectives` | a metric with `min` or `max`. Two of them make a trade-off |
| `constraints` | limits on metrics |
| `record` | more results to save for each design |
| `reference` | an existing design to try first |
| `method` | `de` for one goal, `nsga2` for two, `grid` or `lhs` to sample |
| `ipa_table` | fuel properties from a table. It is much faster and moves the wall by about 0.1 K |
| `cases` | several heat loads. The goal then takes the worst of them |

Metrics include `T_wg_max_K`, `isp_delivered_s`, `jacket_dp_bar`, `pressure_margin_bar`, `rib_min_mm`, `channel_min_mm`, `pe_over_psep` and `min_sf_yield`. Any number in `summary.json` can be used as `summary:NAME`. A limit on one that has a metric of its own, such as `summary:T_wg_max`, is refused, because the checks belong to the metric.

Some inputs only make sense together, and a **macro** moves them as one. `@helix.angle` changes the helix angle and works out the channel count that keeps a minimum rib. `@height_profile`, `@split`, `@finish_ra` and `@extension` do the same for the channel height, a channel split, the surface finish and a [nozzle extension](nozzle-extension.md).

The result folder holds every design in `designs.csv`, the best one as a design file and the study itself. Running it again [continues from the designs already saved](#study-resume). `configs/studies/demo_channels.yaml` is a small study to start from.

<a id="study-resume"></a>
## Stop, resume and the closest feasible design

**Progress.** `total` is the most designs the method can ask for (population times generations, refinement, closest search and sensitivity). `frac` is the share asked for so far. A search that settles early ends before 100 %.

**Stop.** Ctrl-C in `bsep optimise`, or Stop in the app. The result has every design done so far, `info["status"]` is `cancelled` and the command exits with a code other than 0. The study folder is also written every 5 s, so a killed run keeps its designs.

**Resume.** Run the same command again, or Resume in the app. The searches are seeded and the stored values are exact, so a resumed study asks for the same designs in the same order, takes the stored ones from the file and calculates the rest. The final table is the same as that of a run that was never stopped. The app keeps the 12 newest unfinished studies in `runs/studies/.unfinished`. The content of a heat-flux table or start profile that the design names counts as well. When such a file changes, the stored designs are set aside.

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

A starting design that is inside every limit while one of them could not be checked reads NOT CHECKED, with the names of those limits. A limit on `life_fires` is never met when the analysis says that the life cannot be assessed: no reduction of area for the material, a wall above 1033 K, a printed condition, or a liner without fatigue data. Such designs are NOT CHECKED, also where the formula gives a number. In the plot such designs are open circles. A limit on the wall under a soot layer, and a limit on a pressure that is met by less than the jacket drop can read low, are not checked either. A limit on a `summary:NAME` that rests on the same model and has no metric of its own, such as `summary:fuel_p_required`, gets the same checks.

A study also reads the [design checks](design-report.md#exit-codes) of each design, so far as they concern something that the design file states. These are a wall without a jacket, two circuits over the same wall, the coolant flow, a faulty channel, and the pressure margins with their MEOP and relief valve. When one of them is open, the design counts as within the limits but NOT CHECKED. Parts that the study leaves out, such as the structures, are not held against its designs.

Infeasible designs are ranked by $10^9 (1 + v)$ with $v$ the summed violation. Earlier versions used $10^9 + v$, and differential evolution then took a population with no feasible design for a converged one and stopped after the first generation.

!!! warning "Studies run before this change"
    A study with differential evolution whose first generation held no feasible design may have stopped too early, so its result may not be the best one. Run it again. The app shows this note on a saved study that it applies to.

| Check | By hand | Result |
|---|---|---|
| $x + y \le 2$ from (2, 3), both ranges 4 wide | (0.5, 1.5), distance $\sqrt{2 (1.5/4)^2}$ = 0.5303 | 0.5303 |
| The same with $x$ from -1 to 3 and $y$ from -2 to 6 | $x$ = 1.4, $y$ = 0.6, distance 0.3354 | 0.3354 |

The second row by Lagrange: with ranges $R_x$, $R_y$ the changes are in the ratio $R_x^2 : R_y^2$, here 16 : 64 of the 3 to be removed, which is 0.6 and 2.4.

<a id="study-robust"></a>
## Robust studies

`bsep optimise study.yaml --over 1.3 3.1` asks for a design that also works when the model over-predicts the coolant temperature rise 1.3 and 3.1 times. For each factor $k$ the gas-side scale $s$ is solved on the starting design so that $\Delta T(s) = \Delta T(1) / k$, which matches the residual in the quantity it was measured in. Every design is then analysed once for each case, and each goal and limit takes its worst case. The factors are the user's. The scale is fixed for the whole study, so away from the starting design the factor is only near $k$.

`--stated-ranges` asks for a design that works at every corner of the [ranges that have a source](global-sensitivity.md#robust).


<a id="sweeps"></a>
<a id="standard-sweeps-bsep_simoptimisesweepspy-bsep-sweep-kind"></a>
## Sweeps

A sweep changes one or more inputs of the ideal performance, without the cooling march. It takes seconds.

```bash
bsep sweep configs/demo_3kN_40bar.yaml --kind of --pc 20 40 60
bsep sweep configs/demo_3kN_40bar.yaml --kind eps
bsep sweep configs/demo_3kN_40bar.yaml --kind altitude
```

| Kind | What varies | What it finds |
|---|---|---|
| `grid`, the default | mixture ratio, chamber pressure and area ratio together | a table |
| `of` | mixture ratio, at one or more pressures | the ratio of highest c\* and Isp |
| `pc` | chamber pressure | performance and throat size |
| `eps` | area ratio | the best area ratio at sea level |
| `altitude` | altitude, for a finished engine | thrust, Isp and separation |
| `lstar` | characteristic length | chamber volume and length |
| `throat` | throat size or thrust | flow |
| `burn` | tank volume | burn time |
| `nested` | up to four at once | a table |

The altitude sweep takes the outside pressure from the standard atmosphere [@coesa1976standard] and the point of separation from [@schmucker1984flow].

For the demo engine at 40 bar:

| Question | Answer |
|---|---|
| Mixture ratio of highest ideal sea-level Isp, area ratio 6 | 1.90, with the gas staying in equilibrium. 1.70 with its composition frozen |
| Area ratio of highest ideal sea-level Isp, O/F 1.2 | 5.52. The demo engine has 6 |

**Check by hand.** Sea-level Isp is highest where the exit pressure equals the outside pressure. With the chamber value of \(\gamma = 1.2213\) held constant, that gives an area ratio of 5.71. The equilibrium calculation gives 5.52, because \(\gamma\) falls along the nozzle.

<a id="fixed-solved-range-target-limit-bsep_simoptimiseproblempy"></a>
## Solve for any quantity

From the command line or from Python, any quantity can be given and any other solved. Values are in SI units.

```
bsep solve CONFIG thrust=3000 d_t=0.027 pc=solve
bsep solve CONFIG of=1.0:1.6
bsep solve CONFIG thrust=3000 "isp>=230" --count
```

`--count` only says how many inputs are free, how many equations hold them, and what is missing or too much. A limit is checked at every point of a range, and a limit that is not kept ends the command with exit code 3. The code is `bsep_sim/optimise/solve_cli.py`.

```python
from bsep_sim.engine import io
from bsep_sim.optimise.problem import Problem

cfg = io.load("configs/demo_3kN_40bar.yaml")
r = Problem(cfg, {"thrust": 3000, "d_t": 0.027, "pc": {"state": "solve"}}).solve()
print(r["values"]["pc"])
```

It counts the unknowns and the equations. If there is one fixed value too many, it says which two disagree and by how much. If there is one too few, it says what to fix.

<a id="hand-calculations-and-known-answers"></a>
## How it works, and how it was checked

**One goal** uses differential evolution, which breeds new designs from the good ones, and then a local search from the best. **Two goals** use NSGA-II [@deb2002fast], which spreads designs along the trade-off. Both start from a fixed seed, so the same study gives the same answer. Neither proves that no better design exists.

| Problem with a known answer | Known | Found |
|---|---|---|
| Lowest \((x-1)^2 + (y-2)^2\) with \(x + y \le 2\) | 0.5 at (0.5, 1.5) | 0.50001 at (0.501, 1.499) |
| ZDT1, a standard test with two goals | front \(f_2 = 1 - \sqrt{f_1}\) | largest miss 0.0045 |
| Whole number, option and decimal together, on a grid | exact | exact |
| Area ratio of highest sea-level thrust | exit pressure equals ambient pressure | the test `test_engine_hand_calc_ideal_area_ratio_for_sea_level_thrust` compares the two |

<a id="independent-checks"></a>

### Checks of the optimiser and the studies

`tools/validate_optimiser.py` compares each part with an answer that does not come from the optimiser, on the demo engine. The tolerances are in the tool and were set before the comparison. The table is `data/validation/optimiser_checks.csv`: 92 rows, 5 failed, 5 not checked. A failed row stays in the table as FAIL.

| Part | Compared with | Result |
|---|---|---|
| Metric library | hand arithmetic from CEA values, the raw station values, the pressure budget, the tank volumes | 36 of 41 metrics compared, 34 inside their tolerance |
| Optimum of one variable | exit pressure equal to ambient (area ratio), a scan of 1201 CEA points (O/F) | 5.5226 against 5.5223, 1.8961 against 1.896 |
| Optimum of two variables, `configs/studies/demo_channels.yaml` | a 21 x 21 grid run by a plain loop, then the helix angle solved for the pressure limit at 21 heights | coolest wall 1122.59 K, best grid point 1124.0 K, on the limit 1122.18 K |
| Robust optimisation | the same loop in three heat-load cases, 441 designs. 11 work in all three, 146 in the published case alone | 225.71 s against 225.08 s at the best grid point, both limits met in every case |
| Parallel evaluation | the same 36 designs in one process | bit for bit the same, 2.5 times faster with 4 processes |
| Fast tiers | the clock, and 480 stations with direct properties | sizing 23 ms (limit 50), march 0.24 s with 40 stations and 0.6 to 0.95 s with 120 (limit 1 s, two runs). Peak wall 0.1 K off, jacket drop 0.8 % low |
| Sensitivity over stated ranges | 8 x 8 Gauss points and a 15 x 15 grid, see [its page](global-sensitivity.md#checks) | 12 of 12 inside |
| Fast what-if | the march at 64 new points, see [its page](surrogate.md#demo-engine) | 12 of 12 inside |
| Study runner | 12 rows of the CSV analysed again | the same to the last digit, plot and best design match the CSV |

Failed rows: two pressure margins are 0.003 bar below the hand value: the inlet pressure solve stops once the jacket outlet is within 5 kPa of the injector pressure. From the inlet pressure itself the margin agrees. The other three are one finding: on the study of two variables the optimiser ends 0.4 K and 0.65 deg away from the best design on the pressure limit. The `coordinate` refinement moves one variable at a time and stalls where a limit runs across both. The design it gives is allowed and cooler than every grid point. Where such a difference matters, narrow the ranges around the result and run again.

These are not checked here: the separation margin, the Melan and shakedown ratios, wall life and the rail exit speed. The models behind them have their own pages.

<a id="api-for-the-ui"></a>
## Print limits

Every print limit that the design holds is a constraint of the study, also when the study file names none. The rib, the channel width and the roof are measured on the printed channel, which adds about half a second to each design. The summary names the limits that the design does not hold. They are NOT CHECKED. [Print limits](print-limits.md) lists them.

To use the typical values of a laser powder bed for one study, put `limits_profile: lpbf_in718` under `set`.

<a id="limits"></a>
## Limits

- Structure is not part of the search in the app. The chosen design is checked afterwards.
- The study board has no chug limit. In a study file the metric `chug_margin` can be a constraint. A value above 0 is stable for any delay.
- The channel macros need one cooling circuit and a parabolic bell. The split macro needs a single-pass jacket.
- The property table covers IPA from 255 to 600 K.
- Trade-offs contain many designs that are nearly the same.

## References

<!-- references -->
