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
| FAILED | compared with measurements and not fit for use, or a compared quantity is outside the limit written before the comparison. The headline names the quantity |
| PENDING | the data are not there, or the evidence is too thin to judge. Nothing has been shown. The headline says which |

VALIDATED-WITH-RESIDUAL does not mean that the model is accurate. Read the number beside it.

## Checks

| Name | What is compared | Details |
|---|---|---|
| `rpa` | ideal performance with RPA | [RPA](tca-rpa-crosscheck.md) |
| `bartz_jpl` | Bartz equation with a nozzle on heated air | [Gas-side convection](../models/heat-gas-side.md#validation) |
| `aerojet_bartz` | Bartz equation with a chamber burning LOx and ethanol | [Calorimeter](bartz-calorimeter.md) |
| `copper_calorimeter` | Bartz equation with a copper chamber burning LOx and RP-1. The sooted case failed | [Copper chambers](copper-chamber-tests.md) |
| `printed_channel_friction` | friction of printed channels with water tests. An open question, read as a fail | [Printed channels](printed-channel-friction.md) |
| `gas_side_cfd` | CFD heat flux with three measured runs of a nozzle on heated air that were held out | [CFD of a cooled nozzle](gas-side-cfd.md) |
| `coolant_cht` | cooling march with corrected CFD of a cooled channel. The coolant coefficient failed its limit | [Below](#coolant-coefficient) |
| `fast_nozzle` | 2-D nozzle flow with measured wall pressure and with OpenFOAM | [2-D nozzle flow](../models/fast-cfd.md) |
| `fast_gas_wall` | wall heat flux on a 2-D edge with 700 points on heated air | [Wall heat flux](gas-wall-validation.md) |
| `fast_cht_sector` | channel in 3-D with CFD of three channels | [Channel in 3-D](../models/fast-cht-sector.md) |
| `fast_coupled` | gas, wall and coolant together. PENDING, no reference exists | [Coupled solve](../models/fast-coupled.md) |
| `fast_plume` | first shock in the plume of the 2-D nozzle flow with 45 measured air jets at Mach 2 to 3. FAILED, 80 % within 10 % where 90 % was the limit | [Nozzle and plume CFD](plume-cfd.md) |
| `outside_...` | one row per comparison kept with `bsep outside --record` | [Outside results](../models/outside-results.md) |
| `transient_model` | start-up model with exact solutions | [Start-up and shutdown](../models/transient-regen.md#verification) |
| `wall_fe_solver` | finite-element wall with exact solutions | [Wall in two dimensions](wall-2d-conduction.md) |
| `manifold_tests`, `manifold_cfd` | manifold model with its own limits and with CFD | [Manifold CFD](manifold-cfd-results.md) |
| `swirl_cd`, `swirl_angle` | swirl elements with water tests | [Swirl elements](injector-cfd.md) |
| `injector_cstar` | predicted c\* efficiency with a fired engine | [c\* efficiency](../models/injector-cstar-model.md) |

The command lists more names. Those named `nozzle_cfd` and `injector_cfd` are PENDING. Those on fires of other teams are PENDING in the public version, because the data are not in it. The rest compare a test case that this manual does not describe.

A test entry only looks for the test in the test file. Run `pytest` to know that it passes.

## Coolant coefficient

`coolant_cht` reads FAILED. Averaged over the wetted wall, the CFD gives 1.81 to 2.06 times the throat coefficient of the march. The limit written before the runs was 0.91 to 1.54, and all three runs are outside it. That average is the quantity that the Dittus-Boelter equation stands for.

On the channel floor the coefficient also holds the effect of the ribs. With both sides on that basis the CFD gives 1.29 to 1.49 times the march, which is inside the limit.

Wall temperature, pressure drop and coolant temperature rise had no limit. Their differences are in the headline. The comparison uses a test case that this manual does not describe, with an imposed gas side and no measurement. The runs made before 2026-12-16 had two set-up errors and stay withdrawn.
