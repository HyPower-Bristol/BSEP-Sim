---
stage: cooling
about:
  Code: "`bsep_sim/cfd/coupled.py` (`coupled_solve`). Server task `coupled_cht` in `bsep_sim/server/cfd_tasks.py`"
  Tests: "`tests/test_cfd_cht_sector.py`"
  Scripts: "`tools/cht_jacket_coupled_report.py`, results in `data/verification/cht_sector/coupled_tca_*.csv`"
---
# Coupled gas side and channel sector

This model joins the Euler-edge gas side to the 3-D channel sector and repeats the two until the heat flux and the wall temperature agree.

## Status

The closure between the two parts is checked below. The combination is UNVALIDATED. It uses the [Euler-edge gas side](fast-gas-wall.md), which is UNVALIDATED for combustion gas, with the [channel sector](fast-cht-sector.md), and it has not been compared with CFD or a test.

## What it does

The two solvers each hold an input fixed that the other computes. The sector solver takes the hot-face coefficient and the adiabatic-wall temperature as given; the gas-side solver takes the wall temperature as given. `coupled_solve` iterates them over one single-channel window:

1. Gas side on the engine's cooling-march wall temperature (one Euler solve, about 11 s).
2. Sector solve with `h(x)` and `T_aw(x)` of that gas side on the sector's profile grid (the gas grid, 0.38 mm; the march grid of 2 mm misses the pressure drop behind the throat).
3. The mean hot-wall temperature of the sector replaces the wall temperature inside the window (the march value stays outside); the gas-side march is repeated on the same Euler flow (0.03 s). The wall temperature is relaxed by 0.7 after the first pass.
4. Repeat until the largest change of the window wall temperature is below `tol_K` (default 1 K).

The sector's hot face is \(q = h (T_{aw} - T_{wall})\) cell by cell, so the heat flux varies across the pitch with the wall temperature, as in the uncoupled solver.

## TC-A result

TC-A, window -22.5 to +20.5 mm, `fast`. The config carries a 30 um silica deposit layer (series resistance `thickness / conductivity`) and the march adds gas radiation; the coupled solve includes the layer and leaves out radiation. The sector sees `h / (1 + h r_ser)` and the gas side the surface temperature `T_metal + q r_ser`.

| Pass | Largest wall-temperature change [K] | Peak metal hot wall [K] | Heat per channel [W] |
|---|---|---|---|
| 1 | 482 | 1161 | 2985 |
| 2 | 171 | 1162 | 3012 |
| 3 | 13.7 | 1161 | 3005 |
| 4 | 2.0 | 1162 | 3005 |
| 5 | 0.40 | 1162 | 3005 |

Converged in five passes, 56 s. At the converged state the sector's mean hot-face heat flux and the gas-side \(q = h (T_{aw} - T_{surface})\) agree to 1 % at every checked station except x = 0 and +1 mm (2 %), where the heat flux falls by 30 % in 1.5 mm.

| x [mm] | Metal wall mean [K] | Gas-side surface [K] | Sector q [MW/m2] | Gas side q [MW/m2] | h [W/m2K] | \(T_{aw}\) [K] |
|---|---|---|---|---|---|---|
| -20 | 1013 | 1322 | 6.42 | 6.39 | 4409 | 2772 |
| -10 | 1118 | 1653 | 11.08 | 11.07 | 9975 | 2763 |
| -3 (peak) | 1150 | 1744 | 12.29 | 12.29 | 12299 | 2744 |
| 0 | 1114 | 1713 | 12.11 | 12.34 | 12125 | 2730 |
| +1 | 1028 | 1484 | 9.73 | 9.55 | 8025 | 2674 |
| +10 | 996 | 1320 | 6.69 | 6.71 | 5067 | 2644 |

Against the same window with the frozen gas side of the 1-D cooling march (1158 K, 3439 W per channel) and the march itself (1207 K): the Euler-edge gas side gives a peak of 1162 K (+4 K against the frozen sector), 13 % less heat, and puts the peak 3 mm upstream of the throat. The sharp drop of heat flux behind the throat (12.3 to 9.7 MW/m2 in 1 mm) is in the RANS of TC-A as well (SA 22 to 12, SST 16 to 6.5 MW/m2 in the same 2 mm) and in the Euler edge, and is absent in the 1-D edge. The level of the gas side is the open point: against the same RANS the Euler-edge solver gives 260 kW total wall heat against 350 kW (SA) and 368 kW (SST), see [gas-side validation](../verification/gas-wall-validation.md). The agreement of the peak with the march is a coincidence of two different gas-side bases and not a check of either.

## TC-A, contraction 7 chamber

`fast`, same settings. The windows here are the throat window -22.5 to +20.5 mm and the two-branch barrel window -187 to -32 mm (18 channels, half the flow each). `tools/cht_jacket_coupled_report.py CONFIG <tag> <lo> <hi>`, files `data/verification/cht_sector/coupled_tca_alt*`, `jacket_tca_alt*`. Each coupled run converged in five passes, about 60 s.

| Window | | Peak metal hot wall [K] | Heat per channel [W] | Coolant out [K] |
|---|---|---|---|---|
| -22.5 to +20.5 mm | frozen gas side of the march | 1156 (x = -9 mm) | 3222 | 349.1 |
| | Euler-edge gas side, coupled | 1176 (x = -3 mm) | 3146 | 348.4 |
| -187 to -32 mm | frozen gas side of the march | 1198 (at the injector end of the window) | 7646 | 470.5 |
| | Euler-edge gas side, coupled | 1044 (at the injector end of the window) | 5813 | 444.8 |

Whole jacket with the march's gas side (`solve_jacket`): two sections, 9 channels from -29.6 to +53.9 mm and 18 channels from -187.8 to -29.6 mm, 60 s; heat 196.1 against 195.0 kW in the march, coolant outlet 472.9 against 471.3 K, hot-wall mean 42 K below the march, peak 1203 against 1198 K.

At the throat the coupled solve is 20 K hotter than the frozen sector and moves the peak 6 mm toward the throat. In the barrel the Euler-edge gas side delivers 24 % less heat (the 0.75 solver to table ratio of [the basis check](fast-gas-wall.md)) and a barrel metal wall mean of 828 to 992 K (x = -180 to -35 mm) against 974 to 1116 K, so the barrel result is a statement about the solver's offset, not about the engine. The peaks at the injector end of the barrel window sit on the cut plane. Neither barrel number is validated.

## Limits

- One window between channel splits. Whole-jacket coupling is not built; `solve_jacket` runs with the gas side frozen.
- The gas side does not respond to the wall temperature anywhere but through `(T_aw - T_wall)`: the integral march uses the wall temperature in its property reference, which the iteration updates, and the Euler solve is not repeated.
- The cooling march outside the window is not updated; the coolant inlet state of the window comes from it.
- Heat flux is convective only. The deposit and coating layers of the config are included, gas radiation is not (the march includes it).
- Two-way displacement of the gas-side solver is not used here.

## Task `coupled_cht`

Params: `window_mm`, `quality` fast|standard, `iterations` (1 to 8, default 6), `tol_K`, `sections_mm`, `nx`, `nc`, `curvature`. Result: `history` (per pass: `iteration`, `max_change_K`, `T_wg_max`, `Q_hot`, `T_out`), `summary` (the sector's), `gas_summary`, `gas` (`x_mm`, `r_mm`, `q_MW_m2`, `h`, `T_aw`, `tw`, `mach_edge`), `stations`, `hot_map`, `sections` as in `cht_sector`, `flags`, `basis`.
