---
facts:
  Gives: The status of every check, worked out from the data files each time it is run
  Command line: "`bsep verify`"
  Code: "`bsep_sim/validation/registry.py`, tests in `tests/test_validation_registry.py`"
moved:
  checks: [snapshot-2026-12-17]
---
# Verification registry

`bsep verify` lists the checks behind the software, each with a status and its main number. The numbers are read from the result files, so the list cannot go out of date. The app shows it under **Results > Verification**.

```bash
bsep verify
bsep verify --csv checks.csv
```

## Status

| Status | Meaning |
|---|---|
| VERIFIED | the code solves its equations, shown by an exact solution or a test |
| VALIDATED-WITH-RESIDUAL | compared with measurements. The difference is given as it is |
| CROSS-CHECKED | compared with another program or another model. The headline gives the difference, and it is below its limit. It can be large: the Bartz heat flux of RPA differs by 36.5 % |
| FAILED | compared with measurements and not fit for use, or a number is above its limit below, or a stated difference does not follow from its own row |
| PENDING | the data are not there, or a row lacks its numbers. Nothing has been shown |

VALIDATED-WITH-RESIDUAL does not mean that the model is accurate. Read the number beside it.

## Limits

A limit catches a result that has changed. It is no accuracy requirement for a design. Most were set on 2026-12-22 from the result held on that day, rounded up to the next step in the table. The others have a reason of their own.

| Check | Held result | Limit | How it was set |
|---|---|---|---|
| Wall cell against MATLAB and Abaqus | 0.22 K, 0.51 % | 1 K, 1 % | next whole number |
| Wall solver: exact slab, mesh change, plate | 0, 0.04 K, 0 % | 0.5 K, 1 K, 0.5 % | chosen, the held differences are far below them |
| RPA: thermochemistry | 0.066 % | 0.1 % | next 0.1 % |
| RPA: Bartz heat transfer coefficient and flux | 36.5 % | 40 % | next 10 %. The two programs do not agree here ([comparison](tca-rpa-crosscheck.md)). The limit only holds the difference where it is |
| Transient at its steady limit | 11.8 K | 15 K | next 5 K |
| Transient, run at each call: slab series, energy balance | see the headline | 0.5 %, 0.01 % | the tolerances of its tests in `tests/test_transient.py` |
| Manifold model, run at each call: uneven flow, symmetry | see the headline | 1e-4, 1e-6 | the first from `tests/test_manifold.py`, the second far above rounding error |
| Manifold CFD: lowest over mean channel flow | 1.2 % | 2 % | next whole number |
| 3-D sector: temperature, stress, mesh | 4.5 K, 15.0 %, 1.1 % | 5 K, 20 %, 2 % | next 5 K, 5 % and whole number |
| Bartz against JPL and Aerojet, median | factor 1.8 and 1.3 | factor 5 | not from the held result. The medians by region and pressure reach 2.9, and the status says only that the residual is stated. A median beyond 5 means wrong units or wrong columns |
| Swirl discharge coefficient | 63 % | 70 % | next 10 %. The model is too high by this much and is not corrected |
| Spray angle | 36.3 deg | 40 deg | next 10 deg. The free-surface formula is too wide by this much and is not corrected |

A row without its numbers makes the check PENDING. Some rows are blank for a stated reason: the plate case of the Abaqus file has no temperature, the friction model is outside its Reynolds number range for one swirler, and five Aerojet gauges read a heat flux below zero.

## Checks

| Name | What is compared | Details |
|---|---|---|
| `rpa` | ideal performance with RPA | [RPA](tca-rpa-crosscheck.md) |
| `bartz_jpl` | Bartz equation with a nozzle on heated air | [Gas-side convection](../models/heat-gas-side.md#validation) |
| `aerojet_bartz` | Bartz equation with a chamber burning LOx and ethanol | [Calorimeter](bartz-calorimeter.md) |
| `copper_calorimeter` | Bartz equation with a copper chamber burning LOx and RP-1. The sooted case failed | [Copper chambers](copper-chamber-tests.md) |
| `printed_channel_friction` | friction of printed channels with water tests. An open question, read as a fail | [Printed channels](printed-channel-friction.md) |
| `transient_model` | start-up model with exact solutions | [Start-up and shutdown](../models/transient-regen.md#verification) |
| `wall_fe_solver` | finite-element wall with exact solutions | [Wall in two dimensions](wall-2d-conduction.md) |
| `manifold_tests`, `manifold_cfd` | manifold model with its own limits and with CFD | [Manifold CFD](manifold-cfd-results.md) |
| `swirl_cd`, `swirl_angle` | swirl elements with water tests | [Swirl elements](injector-cfd.md) |
| `injector_cstar` | predicted c\* efficiency with a fired engine | [c\* efficiency](../models/injector-cstar-model.md) |

The command lists more names. Those on CFD of nozzles, coolant channels and injectors are PENDING. Those on fires of other teams are PENDING in the public version, because the data are not in it. The rest compare a test case that this manual does not describe.

Two entries, for the transient and the manifold model, run a short case when the registry is read. The other test entries only look for the test in the test file. Run `pytest` to know that it passes.
