---
facts:
  Gives: Which of the inputs with a source-stated range matter most when all of them move together, the worst case of each result over those ranges, and designs that pass there
  features: [O12, O07]
  Command line: "`bsep global-sensitivity`, `bsep optimise --stated-ranges`"
  Known error: Indices within 0.01 of an 8 x 8 Gauss rule on the demo engine
  Not covered: An input without a stated range stays at its value. It gives no uncertainty
  Code: "`bsep_sim/optimise/global_sens.py`, `bsep_sim/optimise/stated.py`, tests in `tests/test_global_sensitivity.py`"
---
# Sensitivity over stated ranges

The [what-if sensitivity](sensitivity-presets.md#sensitivity) moves one input at a time. This one moves every input that has a [range with a source](sensitivity-presets.md#stated-ranges) at the same time, so it also shows effects that depend on another input.

```bash
bsep global-sensitivity configs/demo_3kN_40bar.yaml --stations 40
bsep global-sensitivity configs/demo_3kN_40bar.yaml --method sobol -n 128 --stations 40
```

In the app, open **Stated ranges** on the Studies tab.

**Which inputs move.** Three kinds of range are used and no others: a measurement error in `stated_errors` of the design file, a held residual of a model, and a published range. Every other input stays at its value and is listed with the reason. At most five inputs can move in one run. A stated error that cannot be run, such as one as large as the value itself, stops the run with the reason.

**What the numbers do not say.** The samples are spread evenly over each range. No source says how likely a value inside a range is, so the shares below are not an uncertainty. [Known uncertainty](uncertainty.md) gives the part that has a source.

## Morris

The default, with about 10 analyses for each input. Paths run through a grid of four levels, and each step changes one input. An elementary effect is the change of the result divided by the step, here for the whole range of the input.

| Column | Meaning |
|---|---|
| `mu` | mean effect. It keeps the direction |
| `mu_star` | mean of the size of the effect. It ranks the inputs also where the direction changes |
| `sigma` | spread of the effect. A value near `mu_star` means that the effect depends on the other inputs or bends |

## Sobol

Shares of the variance over the ranges. The *first-order* index is what an input does alone. The *total* index adds everything it does together with others. The estimate is `scipy.stats.sobol_indices`, with 95 % limits from resampling. The number of samples must be a power of two, and the run takes `n (inputs + 2)` analyses.

## Worst case

Every corner of the ranges is run as well. The lowest and highest value of each result come from all runs together, with the inputs where they occur. When a value inside the ranges is further out than every corner by more than 1 % of their spread, the result says that the true extreme can be further out.

When one analysis fails, no result over the whole range is given. It reads **NOT CHECKED**, and the command exits with 3.

### Demo engine

| Result | As designed | Lowest | Highest | Set by |
|---|---:|---:|---:|---|
| Peak hot wall | 1,164 K | 992 K | 1,192 K | heat flux |
| Jacket pressure drop | 7.3 bar | 3.6 bar | 19.9 bar | channel roughness |
| Spare fuel pressure | 15.2 bar | 2.6 bar | 18.9 bar | channel roughness |

The published range of roughness, 5.3 to 33 µm, covers every print angle of printed IN718. On a channel as rough as the upper end, the demo engine keeps 2.6 bar of its 15 bar. Measure the roughness of your own print before you count on the pressure margin.

<a id="robust"></a>
## A design that passes at the worst case

```bash
bsep optimise configs/studies/demo_channels.yaml --stated-ranges
```

Every design of the study is run as designed and at each corner of the ranges, and each goal and limit takes its worst value. In the study file, write `stated_ranges: true`, or a list of inputs. In the app, tick **Meet them over the stated ranges** under Limits.

A stated error moves with the design: it is added to the value of each design, or is a percentage of it. For an error of chamber pressure, O/F or c\* efficiency the throat keeps the size of the design. A residual and a published range are values of their own.

On the demo engine, two ranges make five cases, so a study takes five times as long. Only the corners are run. An extreme inside the ranges is missed, so check the chosen design with `bsep global-sensitivity`.

## Checks

The table is `data/validation/optimiser_checks.csv`, features O12 and O14.

| Check | Reference | Result |
|---|---|---|
| Sobol indices of the Ishigami function | closed form | within 0.01 |
| Morris effects of a straight line and of a product | worked by hand | same |
| Sobol indices of the wall temperature and the jacket pressure drop, demo engine | 8 x 8 Gauss points, no random sample | within 0.01 |
| Worst case of both | 15 x 15 grid | within 0.01 K and 0.01 bar |
| Margin with an error on the delivery pressure alone | 1 bar for each bar | same |
| Robust design | separate analyses at the four corners | inside both limits. The best design of the plain study misses the pressure limit |

## References

- M. D. Morris, "Factorial sampling plans for preliminary computational experiments", *Technometrics* 33 (1991) 161 to 174.
- F. Campolongo, J. Cariboni and A. Saltelli, "An effective screening design for sensitivity analysis of large models", *Environmental Modelling and Software* 22 (2007) 1509 to 1518.
- A. Saltelli et al., "Variance based sensitivity analysis of model output", *Computer Physics Communications* 181 (2010) 259 to 270.
- T. Ishigami and T. Homma, "An importance quantification technique in uncertainty analysis for computer models", *ISUMA* (1990) 398 to 403.
