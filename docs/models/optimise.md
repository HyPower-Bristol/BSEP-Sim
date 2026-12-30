---
facts:
  Decides: Which values of several inputs together give the best design within the limits
  features: [O01, O03, O04, O05, M11]
  Gives: The best design, a trade-off between two goals, a map over two inputs, or the value that reaches a target
  Command line: "`bsep optimise`, `bsep trade`, `bsep sweep`"
  Known error: The best design is the best one of the model. A gain smaller than the error of the model means nothing
  Code: "`bsep_sim/optimise/problem.py`, `bsep_sim/optimise/sweeps.py`, `bsep_sim/optimise/macros.py`, tests in `tests/test_optimise.py`"
moved:
  example-on-the-demo-engine: [study-2-wall-temperature-against-delivered-isp-over-pc-and-of, study-3-thrust-and-contraction-ratio-bsep-trade]
---
# Studies

A study tries many designs and compares them. Use one when changing inputs by hand on the stage pages is too slow, or when two goals pull against each other.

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
5. Look at the result, press **Show on the engine** to compare the shape, and **Use this design** to keep it. That is one edit, which you can undo.

| Role of a stage | What it does |
|---|---|
| Hold | the stage keeps its values |
| Vary | the inputs marked Range move |
| Compare | each option is tried, such as each liner |

<a id="chip-states"></a>
The card **Range, limits and targets** and the page of all chips count the free inputs, targets and limits of the design, and say what can run with them.

An input takes part when its state is **Range**. **Limit** keeps a result inside a bound, and **Target** gives a value to aim for. The states are described on [the app page](../ui.md#change-an-input).

| Method | Use it for | Time |
|---|---|---|
| Sweep | a map over up to four inputs | seconds without cooling, minutes with it |
| Optimise | one best design | minutes |
| Pareto | a trade-off between two goals | minutes |
| What-if | which inputs matter. See [Sensitivity](sensitivity-presets.md) | about a minute |
| Compare materials | the same design with each liner | about 15 s |
| Best per material | the best cooling for each liner | minutes per liner |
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

Metrics include `T_wg_max_K`, `isp_delivered_s`, `jacket_dp_bar`, `pressure_margin_bar`, `rib_min_mm`, `channel_min_mm`, `pe_over_psep` and `min_sf_yield`. Any number in `summary.json` can be used as `summary:NAME`.

Some inputs only make sense together, and a **macro** moves them as one. `@helix.angle` changes the helix angle and works out the channel count that keeps a minimum rib. `@height_profile`, `@split`, `@finish_ra` and `@extension` do the same for the channel height, a channel split, the surface finish and a [nozzle extension](nozzle-extension.md).

The result folder holds every design in `designs.csv`, the best one as a design file and the study itself. Running it again continues from the designs already saved.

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

`--count` only says how many inputs are free, how many equations hold them, and what is missing or too much. The code is `bsep_sim/optimise/solve_cli.py`.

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

<a id="api-for-the-ui"></a>
<a id="limits"></a>
## Limits

- Structure is not part of the search in the app. The chosen design is checked afterwards.
- The study board has no chug limit. In a study file the metric `chug_margin` can be a constraint. A value above 0 is stable for any delay.
- The channel macros need one cooling circuit and a parabolic bell. The split macro needs a single-pass jacket.
- The property table covers IPA from 278.15 to 600 K.
- Trade-offs contain many designs that are nearly the same.

## References

<!-- references -->
