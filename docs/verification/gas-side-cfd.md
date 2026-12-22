---
stage: cooling
facts:
  Compares: CFD of a cooled nozzle on heated air with the measured heat flux and wall pressure
  Result: Spalart-Allmaras is 7 to 26 % low at the throat. k-omega SST is 34 to 51 % low
  Not covered: Combustion gas. No CFD of a rocket chamber is published here
  Code: "`tools/jpl_holdout_compare.py`, results in `data/verification/external_benchmarks/`"
moved:
  heat-flux: [coefficient-against-bartz-at-the-same-wall-temperature]
  what-the-comparison-shows: [bseps-march-with-the-cfd-gas-side, what-it-means]
  the-case: [is-this-kind-of-cfd-any-good-jpls-measured-nozzle]
  set-up-checks: [limits]
---
# CFD of a cooled nozzle

CFD can stand in for the [Bartz equation](../models/heat-gas-side.md) if it has been shown to work on a nozzle with measurements. This page gives that test for two turbulence models. Use it to choose a model for your own CFD.

!!! warning "CFD of a rocket chamber withdrawn"
    An earlier version of this page had CFD of a rocket chamber. The turbulent Prandtl number was 1.0 where 0.85 applies, and the gas constant was wrong, so its heat transfer should not be used. The files are still in `data/verification/gas_side_2d/`. The nozzle below was solved again after the fault was found.

## The case

[@back1965convective] measured the heat flux and wall pressure on a water-cooled nozzle with heated air. Five of the runs were solved with OpenFOAM, from 5 to 10 bar and up to 1,115 K. The CFD was given the shape, the gas and the measured wall temperature. It was not given the heat flux.

The first two runs were used to look at the models. The rule for judging them was then written down and applied to the other three.

## Heat flux

CFD over measured, median of the plugs in each part.

| Run | Pressure | Before the throat, SA | SST | Throat, SA | SST | After the throat, SA | SST |
|---|---:|---:|---:|---:|---:|---:|---:|
| 262 | 5.2 bar | 1.53 | 1.09 | 0.92 | 0.65 | 0.95 | 0.70 |
| 296 | 7.0 bar | 1.24 | 0.83 | 0.75 | 0.51 | 0.84 | 0.61 |
| 290, held out | 5.2 bar | 1.51 | 1.03 | 0.93 | 0.64 | 0.81 | 0.60 |
| 298, held out | 8.7 bar | 1.01 | 0.73 | 0.74 | 0.49 | 0.80 | 0.58 |
| 268, held out | 10.4 bar | 0.96 | 0.66 | 0.90 | 0.66 | 0.95 | 0.73 |

The authors give an error of about 8 % at the throat and up to 21 % elsewhere. The Bartz equation is 1.6 to 1.9 times the measurement on the first two runs.

## What the comparison shows

- Spalart-Allmaras (SA) is the better of the two at the throat and after it, in every run.
- It is low there in every run, so its wall temperature is on the unsafe side.
- Before the throat it is too high at low pressure. A layer that turns laminar under strong acceleration would do that, and neither model can represent it. This has not been tested.

## Set-up checks

| Check | Result |
|---|---|
| Wall pressure against the taps, before the throat and at it | median within 0.3 % and 2 % |
| Mass flow over the ideal value | 1.013 to 1.015. Measured 0.962 to 0.990 |
| Mesh 1.5 times finer each way, run 262 with SA | heat flux in each part within 0.7 % |
| Started from still gas, run 262 | within 0.1 % |

Set the turbulent Prandtl number in the turbulence model. On a mesh that resolves the wall, OpenFOAM ignores the value set at the wall, and the default of 1.0 gives too little heat.

## Rough walls

The same CFD was tried on a nozzle with sandblasted walls [@boldman1970heat]. On the smooth wall only three of 14 stations came within 10 % of the measurement, so nothing can be concluded about roughness. The rise at the throat was 129 to 166 %, against a measured 31 %. The [roughness model](../models/heat-roughness.md) does not use these results.

## References

<!-- references -->
