# Verification and validation registry

**Tool:** `python -m bsep_sim.validation.registry [--csv PATH] [--md PATH]` (also `bsep verify`). One entry per cross-check; the status and headline come from the data files and test files at run time, so no result here is typed in by hand.

| Status | Meaning |
|---|---|
| VERIFIED | the code solves its equations right: analytic or test-locked |
| VALIDATED-WITH-RESIDUAL | compared with measurement; the residual is reported as the data give it |
| CROSS-CHECKED | compared with an independent code, or with another model path in this code. The headline states the difference, and it is below its limit. It can be large: the Bartz heat flux of RPA differs by 36.5 % |
| PENDING | input files absent, incomplete or without numbers |
| FAILED | a number is above its limit (below), a residual does not follow from the two values in its own row, the check stopped on its data, or a prediction does no better than a fixed assumed value |
| BLOCKED | cannot be run. Nothing is blocked at present: Abaqus was, until the runs on the university remote desktop |

Headlines are statistics of residual columns already in the files (max, median, range). No uncertainty is derived from them, and nothing is tuned. A file that exists but is malformed reads FAILED with the reason, and the other checks still run.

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
| `nozzle_cfd_A`, `_A2`, `_B` | `data/verification/nozzle_cfd/` | see [nozzle CFD](nozzle-cfd.md) |
| `abaqus` | `abaqus/wall_cell/`, `data/verification/` | Abaqus against the BSEP wall FE: max abs dT and Mises difference ([wall cell](abaqus-wall-cell.md)) |
| `abaqus_3d` | `data/verification/abaqus3d_sector_*.csv` | 3-D vs 2-D throat dT and Mises; m vs f PEEQ; stabilised plastic strain range and rib hoop drift |
| `aerojet_bartz` | `data/validation/bartz_aerojet_ethanol_residuals.csv` | median, range and per-region median of q_pred/q_meas - 1 |

## Snapshot, 2026-12-17

Output of `python -m bsep_sim.validation.registry` on this day (the live list is on the app's Verification page). Entries marked PENDING are withdrawn or waiting for results; none has passed.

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
| `coolant_cht` | PENDING |
| `gas_side_cfd` | PENDING |
| `nozzle_cfd_A` | PENDING |
| `nozzle_cfd_A2` | PENDING |
| `nozzle_cfd_B` | PENDING |
| `abaqus` | CROSS-CHECKED |
| `abaqus_3d` | CROSS-CHECKED |
| `aerojet_bartz` | VALIDATED-WITH-RESIDUAL |
| `swirl_cd` | VALIDATED-WITH-RESIDUAL |
| `swirl_angle` | VALIDATED-WITH-RESIDUAL |
| `injector_cfd` | PENDING |

The two test entries check that the named tests exist in the test file, and run a short case of the model themselves: the slab series and the energy balance for the transient model, uniform and symmetric flow for the manifold model. The other named tests are not run here, and the headline says which.
