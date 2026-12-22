# Verification and validation registry

**Tool:** `python -m bsep_sim.validation.registry [--csv PATH] [--md PATH]` (also `bsep verify`). One entry per cross-check; the status and headline come from the data files and test files at run time, so nothing here is typed in by hand.

| Status | Meaning |
|---|---|
| VERIFIED | the code solves its equations right: analytic or test-locked |
| VALIDATED-WITH-RESIDUAL | compared with measurement; the residual is reported as the data give it |
| CROSS-CHECKED | agrees with an independent code, or with another model path in this code |
| PENDING | input files absent or incomplete, or the evidence is too thin to judge (the headline says which) |
| BLOCKED | cannot be run. Nothing is blocked at present: Abaqus was, until the runs on the university remote desktop |
| FAILED | compared with measurement and no better than a fixed assumed value, or a compared quantity is outside the limit written before the comparison. The headline names it. That quantity is not for design use |

Headlines are statistics of residual columns already in the files (max, median, range). No uncertainty is derived from them, and nothing is tuned. A file that exists but is malformed raises.

| id | source | headline metric |
|---|---|---|
| `wall_fe_matlab` | `data/verification/wall_cell_bsep_vs_matlab.csv` | max abs dT, max abs dMises |
| `wall_fe_solver` | `docs/verification/wall-2d-conduction.md` | exact slab, mesh convergence, plate (doc-cited; no test locks them) |
| `rpa` | `data/verification/tca_rpa_crosscheck.csv` | thermochemistry max abs diff; Bartz h/q max abs diff (separate) |
| `bartz_jpl` | `data/validation/bartz_bmg_TR32-415.csv` | median q_pred/q_meas by region and p_t band (<75, 75-150, >150 psia) |
| `r2s26_steady` | `data/validation/r2s26_*_blind.csv` | dT_pred/dT_meas range over solved rows |
| `ipsa_transient` | `data/validation/r2s26_ipsa_transient.csv` | pred/meas wall-rise ratio range; PENDING while the file is absent |
| `transient_model` | `tests/test_transient.py` | slab series, steady limit vs march, energy closure |
| `tca_steady_limit` | `data/verification/tca_transient_steady_check.csv` | max abs dT_wg at the last time per scale |
| `manifold_tests` | `tests/test_manifold.py` | tests present |
| `manifold_cfd` | `data/verification/manifold_cfd/` | flow split and pressure budget against the CFD ([manifold CFD](manifold-cfd-results.md)) |
| `coolant_cht` | `data/verification/coolant_cht_tca_a/`, `_tca_b/` | cooling march, frozen before the runs, against three corrected channel CHT runs ([external checks](external-benchmark-checks.md), sections 12 and 18) |
| `gas_side_cfd` | `data/verification/external_benchmarks/` | RANS heat flux against three measured JPL runs held out, and TC-A barrel against Bartz ([external checks](external-benchmark-checks.md), sections 8 and 13) |
| `fast_nozzle` | `data/verification/euler2d/` | wall pressure against 283 JPL taps, mass flow and thrust against OpenFOAM ([fast CFD](../models/fast-cfd.md)) |
| `fast_gas_wall` | `data/verification/gas_wall/` | heat flux against 700 JPL heated-air points and against RANS of burnt gas ([gas-side wall](gas-wall-validation.md)) |
| `fast_cht_sector` | `data/verification/cht_sector/scalars.csv` | peak wall temperature, heat and pressure drop against three channel CHT runs ([channel solver](../models/fast-cht-sector.md)) |
| `fast_coupled` | `data/verification/cht_sector/coupled_tca_history.csv` | PENDING, no reference exists for the combined solve ([coupled solve](../models/fast-coupled.md)) |
| `fast_plume` | `data/verification/plume/` | PENDING, indicative only: two measured shock positions and one OpenFOAM plume ([plume CFD](plume-cfd.md)) |
| `outside_...` | `data/verification/outside/` | one row per comparison kept with `bsep outside --record` ([outside results](../models/outside-results.md)) |
| `nozzle_cfd_A`, `_A2`, `_B` | `data/verification/nozzle_cfd/` | see [nozzle CFD](nozzle-cfd.md) |
| `abaqus` | `abaqus/wall_cell/`, `data/verification/` | Abaqus against the BSEP wall FE: max abs dT and Mises difference ([wall cell](abaqus-wall-cell.md)) |
| `abaqus_3d` | `data/verification/abaqus3d_sector_*.csv` | 3-D vs 2-D throat dT and Mises; m vs f PEEQ; stabilised plastic strain range and rib hoop drift |
| `aerojet_bartz` | `data/validation/bartz_aerojet_ethanol_residuals.csv` | median, range and per-region median of q_pred/q_meas - 1 |

## Snapshot, 2026-12-17, with the `fast_`, `coolant_cht` and `gas_side_cfd` rows of 2026-12-22

Output of `python -m bsep_sim.validation.registry` on this day (the live list is on the app's Verification page). Entries marked PENDING are withdrawn, waiting for results or without enough evidence. None has passed.

| id | status |
|---|---|
| `wall_fe_matlab` | CROSS-CHECKED |
| `wall_fe_solver` | VERIFIED |
| `rpa` | CROSS-CHECKED |
| `bartz_jpl` | VALIDATED-WITH-RESIDUAL |
| `r2s26_steady` | VALIDATED-WITH-RESIDUAL |
| `ipsa_transient` | VALIDATED-WITH-RESIDUAL |
| `transient_model` | VERIFIED |
| `tca_steady_limit` | CROSS-CHECKED |
| `manifold_tests` | VERIFIED |
| `manifold_cfd` | CROSS-CHECKED |
| `coolant_cht` | FAILED |
| `gas_side_cfd` | VALIDATED-WITH-RESIDUAL |
| `fast_nozzle` | VALIDATED-WITH-RESIDUAL |
| `fast_gas_wall` | VALIDATED-WITH-RESIDUAL |
| `fast_cht_sector` | CROSS-CHECKED |
| `fast_coupled` | PENDING |
| `fast_plume` | PENDING |
| `nozzle_cfd_A` | PENDING |
| `nozzle_cfd_A2` | PENDING |
| `nozzle_cfd_B` | PENDING |
| `abaqus` | CROSS-CHECKED |
| `abaqus_3d` | CROSS-CHECKED |
| `aerojet_bartz` | VALIDATED-WITH-RESIDUAL |
| `swirl_cd` | VALIDATED-WITH-RESIDUAL |
| `swirl_angle` | VALIDATED-WITH-RESIDUAL |
| `injector_cfd` | PENDING |

Test entries check that the named tests exist in the test file; they do not run them (the transient tests take minutes). Pass/fail of the tests is the test suite's job.

`coolant_cht` and `gas_side_cfd` were PENDING from 2026-12-16 to 2026-12-22, because the first runs had two setup errors. They now read the corrected runs of 17 to 19 December. `coolant_cht` reads FAILED because the CFD gives 1.81 to 2.06 times the throat coefficient of the march, averaged over the wetted wall, against a limit of 0.91 to 1.54 written before the runs. All three runs are outside it. That average is what Dittus-Boelter stands for. On the channel floor, where the coefficient also holds the effect of the ribs, both sides on the same basis differ by 1.29 to 1.49, inside the limit. The first version of this row divided the floor value of the CFD by the Dittus-Boelter value of the march (1.40 to 1.65), which mixes the two. Wall temperature, pressure drop and coolant temperature rise had no limit set, and their differences are in the headline. The first runs stay withdrawn. The c* efficiency model does not enter these comparisons: the march and the channel CFD share an imposed gas side, and the JPL runs are heated air. Only the TC-A barrel ratio to Bartz contains it, through the assumed 94 % c* efficiency.
