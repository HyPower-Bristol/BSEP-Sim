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

Each input is set to both ends of its span and the engine is analysed again, one input at a time.

- **Standard uncertainties** $u_i$: $u^2 = \sum_i \left( \frac{y(x_i + u_i) - y(x_i - u_i)}{2} \right)^2$. This is JCGM 100:2008 Eq 10 with each term taken from two runs (clause 5.1.3, note 2). The inputs are taken as independent of each other, and the result says so.
- **Limits of error and residuals** have no stated distribution. Their changes are added, $y_0 + \sum_i \min(\Delta y_i)$ to $y_0 + \sum_i \max(\Delta y_i)$, which is an interval and carries no probability.
- The two are given side by side and never merged.
- When the analysis fails at one end of a span, the result reads NOT CHECKED.

The heat-flux residual is a range of measured over predicted flux, 0.472 to 1.147 from the lowest to the highest of 80 nozzle stations. At 75 stations Bartz predicted too much heat and at 5 too little, so the interval of the wall temperature reaches further down than up. The part above the model value is the unsafe side. The barrel stations are left out ([why](sensitivity-presets.md#stated-ranges)). It is carried to temperatures, heat flux and the wall safety factor. It is not carried to Isp, thrust or pressures, where it would give a small number while the larger errors there have no source. The text of those results says that it is left out.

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
| Ideal Isp with standard errors on c* efficiency (0.01), O/F (0.02) and chamber pressure (0.4 bar) | Monte Carlo, 4000 normal draws on CEA directly, spread 2.919 s | 2.922 s |
| Fuel pressure to spare with 0.5 bar on the delivery pressure alone | 1 bar per bar: 0.5 bar | 0.5 bar |
| Two limits of error on the same margin, 0.5 bar and 1 % of chamber pressure | sum of the separate changes | same |
| Residual range | separate sort of the file | same |

## Limits

- One input at a time: a strong interaction between two inputs is missed.
- Correlated errors, for example two transducers with the same calibration, are not modelled.
- The error of CEA, of friction and of the material data is not in it.
