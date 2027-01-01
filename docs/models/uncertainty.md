---
no_source: "the page describes how stated errors are carried, and names their sources"
facts:
  Gives: The part of the uncertainty of each result that has a source, and the inputs that have none
  features: [O13]
  Command line: "`bsep uncertainty`"
  Known error: The answer is always partial. Errors of the models are in it only where a held residual exists
  Code: "`bsep_sim/optimise/uncertainty.py`, `bsep_sim/optimise/stated.py`, tests in `tests/test_uncertainty.py`"
---
# Known uncertainty

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

```bash
bsep uncertainty configs/demo_3kN_40bar.yaml --ipa-table
```

In the app it is on **What-if sensitivity** of the Results tab, and in the report in the section of the same name.

**What it gives.** The part of the uncertainty of each result that has a source. Two sources are used and no others:

1. Measurement errors written in the design file as `stated_errors`, each with its source ([format](sensitivity-presets.md#stated-ranges)).
2. Held-out residuals of a model. One is held in this repository for a quantity an engine result depends on: the heat flux of Bartz 1957 against the NASA CR-171714 calorimeter chambers (`data/validation/bartz_aerojet_ethanol_residuals.csv`).

**With neither, the result reads "No uncertainty is known."** No default error, distribution or percentage is put in its place. Published ranges, such as the roughness of printed IN718, are what-if ranges: they do not state the error of this engine and are left out here.

**The answer is always partial.** Every input that is not in the result is named beside it with the reason: no stated error, only a published range, or a stated range that cannot be run. The error of a model without a held residual is not in it either. A small number means that the stated terms are small.

## How the terms are carried

Each input is set to both ends of its span and to four points on each side of the design value, and the engine is analysed again, one input at a time. When the highest or lowest value lies between two points, one more run is made at the top of a parabola through them.

- **Standard uncertainties** $u_i$: $u^2 = \sum_i \max \left( |y(x_i + u_i) - y_0|, |y(x_i - u_i) - y_0| \right)^2$. This is JCGM 100:2008 Eq 10 with each term taken from two runs. Clause 5.1.3, note 2, takes half the difference of the two runs. On a straight line that is the same. At an optimum, where both runs give less, it is close to nothing, so the larger change is used. The inputs are taken as independent of each other, and the result says so.
- **Limits of error and residuals** have no stated distribution. Their changes are added, $y_0 + \sum_i \min(\Delta y_i, 0)$ to $y_0 + \sum_i \max(\Delta y_i, 0)$, which is an interval and carries no probability. The change is the furthest one over the whole span. An input that changes the result in the same direction everywhere adds to that side only, so the model value is always inside the interval. The text names the place when the furthest value is not at an end.
- The two are given side by side and never merged.
- For an error of chamber pressure, O/F or c\* efficiency the throat is held at the size that the thrust target gives. The thrust of the finished engine then moves with the pressure, 1 bar at 40 bar by 83 N on the demo engine. In the small steps of the what-if table the thrust target is held as before.
- When the analysis fails anywhere in a span, or a stated error cannot be run at all, every result that the input can move reads NOT CHECKED, with the input and the reason. An error of the chamber pressure as large as the pressure itself is such a case.

The heat-flux residual is a range of measured over predicted flux, 0.472 to 1.147 from the lowest to the highest of 80 nozzle stations. At 75 stations Bartz predicted too much heat and at 5 too little, so the interval of the wall temperature reaches further down than up. The part above the model value is the unsafe side. The barrel stations are left out ([why](sensitivity-presets.md#stated-ranges)). That leaves something out on the unsafe side: at 21 of the 59 barrel stations more heat was measured than predicted, up to 1.32 times, and at four of them more than the 1.147 used here. The wall of the barrel can be hotter than the interval says. The tests burned ethanol with oxygen. A design with N₂O gets no range, and one with IPA is told of the difference. It is carried to temperatures, heat flux and the wall safety factor. It is not carried to Isp, thrust or pressures, where it would give a small number while the larger errors there have no source. The text of those results says that it is left out.

The residuals of engines that fired with a cooling jacket are a separate part of the report ([residual band](design-report.md#residual-band)). Their files are not in this repository, and the report says so.

## Demo engine

| Result | Model | Known part |
|---|---|---|
| Peak hot wall | 1163.5 K | 991 to 1192 K from the held residuals |
| Coolant outlet | 404.4 K | 369 to 412 K from the held residuals |
| Ideal sea-level Isp | 231.2 s | no uncertainty is known |
| Fuel pressure to spare | 15.1 bar | no uncertainty is known |

The tests ran at 6 to 26 bar and the demo engine is at 40 bar with gas radiation and a wall layer, so the range is marked EXTRAPOLATED.

## Checks

| Check | Reference | Result |
|---|---|---|
| Ideal Isp with standard errors on c* efficiency (0.01), O/F (0.02) and chamber pressure (0.4 bar) | Monte Carlo, 4000 normal draws on CEA directly, spread 2.919 s | 2.938 s |
| Isp at O/F 1.9 ± 0.3, highest at 1.896 | CEA in steps of 0.002 | same |
| c\* over O/F 1.6 ± 0.4, highest at 1.74 | CEA in steps of 0.002 | same within 0.05 m/s |
| Thrust with 1 bar on the chamber pressure | thrust coefficient of CEA times pressure, throat held | same |
| Fuel pressure to spare with 0.5 bar on the delivery pressure alone | 1 bar per bar: 0.5 bar | 0.5 bar |
| Two limits of error on the same margin, 0.5 bar and 1 % of chamber pressure | sum of the separate changes | same |
| Residual range | separate sort of the file | same |

## Limits

- One input at a time: a strong interaction between two inputs is missed.
- A peak narrower than a tenth of the span can be missed.
- Correlated errors, for example two transducers with the same calibration, are not modelled.
- The error of CEA, of friction and of the material data is not in it.
