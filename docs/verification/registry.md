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
| FAILED | compared with measurements and not fit for use, a compared quantity is outside the limit written before the comparison, a number is above its limit below, or a stated difference does not follow from its own row. The headline names it |
| PENDING | the data are not there, a row lacks its numbers, or the evidence is too thin to judge. Nothing has been shown. The headline says which |
| BLOCKED | needs a program that was not available |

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
| CFD of a cooled nozzle: medians by region, TC-A barrel against Bartz | 37.6 %, 16 % | 40 %, 20 % | next 10 % |
| 2-D nozzle flow: wall pressure, OpenFOAM | rms 0.0077, 3.0 % | 0.01, 5 % | next 0.01 and 5 % |
| Wall heat flux on a 2-D edge: means by region, against CFD | 21 %, 33 % | 30 %, 40 % | next 10 % |
| Channel in 3-D: hot wall, heat, pressure drop, floor | 34 K, 0.6 %, 5.5 %, 53 K | 35 K, 1 %, 10 %, 55 K | next 5 K, whole number and 10 % |
| Second equilibrium solver: c\*, temperature | 0.04 %, 0.12 % | 0.5 %, 1 % | written [before the first run](equilibrium-second-opinion.md) |

A row without its numbers makes the check PENDING. Some rows are blank for a stated reason: the plate case of the Abaqus file has no temperature, the friction model is outside its Reynolds number range for one swirler, and five Aerojet gauges read a heat flux below zero.

## Checks

| Name | What is compared | Details |
|---|---|---|
| `rpa` | ideal performance with RPA | [RPA](tca-rpa-crosscheck.md) |
| `bartz_jpl` | Bartz equation with a nozzle on heated air | [Gas-side convection](../models/heat-gas-side.md#validation) |
| `aerojet_bartz` | Bartz equation with a chamber burning LOx and ethanol | [Calorimeter](bartz-calorimeter.md) |
| `structures_checks` | start-up stress and fatigue strain against finite elements, printed strength against NASA tests | [Second opinions on three wall checks](structures-checks.md) |
| `copper_chamber_life` | fires to failure of NASA copper chambers against the cyclic wall section. Failed for both hardening laws | [Copper chambers fired to failure](copper-chamber-life.md) |
| `aerojet_nozzle` | Bartz equation with a nozzle of 13 mm throat burning LOx and RP-1 at 67 to 105 bar | [Copper chambers](copper-chamber-tests.md) |
| `roughness_by_angle` | roughness curves by print angle with walls of another process. Failed | [Roughness by print angle](roughness-by-angle.md) |
| `equilibrium` | propellant pairs and fuel with water with a second equilibrium solver | [A second solver](equilibrium-second-opinion.md) |
| `copper_calorimeter` | Bartz equation with a copper chamber burning LOx and RP-1. The sooted case failed | [Copper chambers](copper-chamber-tests.md) |
| `coolant_boiling` | boiling at the wall with tests of water and ethanol in heated tubes | [Boiling coolant](coolant-boiling.md) |
| `printed_channel_friction` | friction of printed channels with water tests. An open question, read as a fail | [Printed channels](printed-channel-friction.md) |
| `ethanol_tube` | coolant coefficient of the march with a heated ethanol tube. It failed its limit | [Ethanol tube](ethanol-tube-check.md) |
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

`manifold_cfd` reads the older pair of runs on the square ring, which did not settle. The settled runs are only on the page of the [manifold CFD](manifold-cfd-results.md).

The command lists more names. Those named `nozzle_cfd` and `injector_cfd` are PENDING. Those on fires of other teams are PENDING in the public version, because the data are not in it. The rest compare a test case that this manual does not describe.

Every single value measured in a fire, next to its prediction, is on [held fires](fires.md).

Two entries, for the transient and the manifold model, run a short case when the registry is read. The other test entries only look for the test in the test file. Run `pytest` to know that it passes.

## Coolant coefficient

`coolant_cht` reads FAILED. Averaged over the wetted wall, the CFD gives 1.81 to 2.06 times the throat coefficient of the march. The limit written before the runs was 0.91 to 1.54, and all three runs are outside it. That average is the quantity that the Dittus-Boelter equation stands for.

On the channel floor the coefficient also holds the effect of the ribs. With both sides on that basis the CFD gives 1.29 to 1.49 times the march, which is inside the limit.

Wall temperature, pressure drop and coolant temperature rise had no limit. Their differences are in the headline. The comparison uses a test case that this manual does not describe, with an imposed gas side and no measurement. The runs made before 2026-12-16 had two set-up errors and stay withdrawn.
