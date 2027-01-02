---
no_source: "the surface is fitted to the cooling march of this software"
facts:
  Gives: The main cooling results in milliseconds inside a box of inputs, with the error against the march
  features: [O14]
  Command line: "`bsep surrogate`"
  Known error: Stated with every answer. On the demo engine the largest error of the wall was 4 K at 40 held-out points, over a box of 20 % either way in three inputs
  Not covered: Anything outside the box. The error of the cooling march itself
  Code: "`bsep_sim/optimise/surrogate.py`, tests in `tests/test_surrogate.py`"
---
# Fast what-if

One cooling march takes a fraction of a second to a few seconds. To move a slider and see the wall temperature follow, a smooth surface is fitted to a set of marches first and then read.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

```bash
bsep surrogate configs/demo_3kN_40bar.yaml --range of=0.96:1.44 pc=32:48 --stations 40
bsep surrogate configs/demo_3kN_40bar.yaml --at of=1.3 pc=38
```

The first command makes the surface and writes it to `runs/`. The second reads it. In the app, open **Fast what-if** on the Studies tab, choose up to five inputs and their ranges, and move the sliders. **Use these inputs and calculate** puts the values in the design and runs the march.

## How it works

1. The march runs at every corner of the box and at 15 points for each input, spread by a Latin hypercube.
2. A cubic radial-basis surface with a linear part goes through those points (`scipy.interpolate.RBFInterpolator`).
3. The march also runs at 40 more points. They are never fitted. The difference between the surface and the march there is the **held-out error**.

## How to read it

- **Every value comes with the largest held-out error.** It is the largest one seen at 40 points. A new point can be further off, on average 1 in 41.
- **The error is against the march.** What the march itself gets wrong is not in it. Treat the values as you treat those of the [cooling march](regen-cooling.md), UNVALIDATED.
- **Close to a limit the page does not decide.** When the distance to the limit is smaller than the error, it reads "Too close to the limit to tell". The march leaves out the heat that spreads sideways in the wall. A hot wall that is under its limit by less than the estimate for that and its error, 180 K on the demo engine, reads "Not checked". Calculate the design to have the [2-D wall section](heat-wall-section.md) judge it.
- **The surface uses the station count of the design.** With `--stations` the marches are faster. The command then says that the difference between the two counts is not in the error.
- **NOT CHECKED** stands beside an answer when the march failed at one of the nearest points, or when the coolant side was outside the range of its correlation there. The demo engine is in that state at its design point.
- Outside the box there is no answer.
- A surface belongs to one design, the content of the table files that it names and one version of the code. After a change it has to be made again.

## Demo engine

O/F 0.96 to 1.44, chamber pressure 32 to 48 bar, channel height 1.12 to 1.68 mm, 93 marches with 40 stations.

| Result | Spread in the box | Largest held-out error | Largest error at 64 new points |
|---|---:|---:|---:|
| Peak hot wall | 485 K | 4.0 K | 4.5 K |
| Coolant outlet | 89 K | 0.32 K | 0.34 K |
| Jacket pressure drop | 20.8 bar | 0.78 bar | 0.42 bar |
| Ideal sea-level Isp | 46 s | 0.18 s | 0.20 s |

The new points are in `data/validation/optimiser_checks.csv`, feature O14. They have to stay within twice the stated error, and no more than one in ten may be outside it. The first version kept 20 points out, and four results failed the first of these rules by a small amount. It now keeps 40.

## Checks

The surface is solved a second time as a cubic radial basis function with a linear tail, written out in `tests/test_verify_modes_optimise.py`. The values and the held-out errors agree. This checks the fit against the cooling march, not against a test.
