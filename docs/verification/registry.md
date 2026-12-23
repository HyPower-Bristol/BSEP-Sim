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
| CROSS-CHECKED | agrees with another program or another model |
| FAILED | compared with measurements and not fit for use |
| PENDING | the data are not there. Nothing has been shown |

VALIDATED-WITH-RESIDUAL does not mean that the model is accurate. Read the number beside it.

## Checks

| Name | What is compared | Details |
|---|---|---|
| `rpa` | ideal performance with RPA | [RPA](tca-rpa-crosscheck.md) |
| `bartz_jpl` | Bartz equation with a nozzle on heated air | [Gas-side convection](../models/heat-gas-side.md#validation) |
| `aerojet_bartz` | Bartz equation with a chamber burning LOx and ethanol | [Calorimeter](bartz-calorimeter.md) |
| `structures_checks` | start-up stress and fatigue strain against finite elements, printed strength against NASA tests | [Second opinions on three wall checks](structures-checks.md) |
| `copper_chamber_life` | fires to failure of NASA copper chambers against the cyclic wall section. Failed for both hardening laws | [Copper chambers fired to failure](copper-chamber-life.md) |
| `copper_calorimeter` | Bartz equation with a copper chamber burning LOx and RP-1. The sooted case failed | [Copper chambers](copper-chamber-tests.md) |
| `coolant_boiling` | boiling at the wall with tests of water and ethanol in heated tubes | [Boiling coolant](coolant-boiling.md) |
| `printed_channel_friction` | friction of printed channels with water tests. An open question, read as a fail | [Printed channels](printed-channel-friction.md) |
| `transient_model` | start-up model with exact solutions | [Start-up and shutdown](../models/transient-regen.md#verification) |
| `wall_fe_solver` | finite-element wall with exact solutions | [Wall in two dimensions](wall-2d-conduction.md) |
| `manifold_tests`, `manifold_cfd` | manifold model with its own limits and with CFD | [Manifold CFD](manifold-cfd-results.md) |
| `swirl_cd`, `swirl_angle` | swirl elements with water tests | [Swirl elements](injector-cfd.md) |
| `injector_cstar` | predicted c\* efficiency with a fired engine | [c\* efficiency](../models/injector-cstar-model.md) |

The command lists more names. Those on CFD of nozzles, coolant channels and injectors are PENDING. Those on fires of other teams are PENDING in the public version, because the data are not in it. The rest compare a test case that this manual does not describe.

A test entry only looks for the test in the test file. Run `pytest` to know that it passes.
