# Throttle map and performance sweep

!!! warning "E5 example from the first design"
    The E5 result below was run on `configs/e5_60bar_2kN.yaml`, the first 60 bar design (bell area ratio 9.07, 9 channels at 65 degrees and not split, no measured heat-load table, no silica layer). The current design is `configs/e5_60bar_2kN_design.yaml`; its numbers are on [main design decisions](../e5/decisions.md). Rerun `bsep throttle` on the current config for current figures.

**Code:** `engine/analysis.py` (`throttle_map`, `performance_sweep`), commands `bsep throttle` and `bsep sweep`. **Tests:** `tests/test_engine_throttle.py`.

**Status: VERIFIED against closed-form scalings. The thermal and Isp numbers inherit the status of the models underneath (Bartz gas side UNVALIDATED for E5, regen march over-predicts coolant rise of fired engines, see regen-cooling.md). eta_c* is held at its input value at every pressure: a real injector's c* efficiency changes with Pc and that is not predicted.**

## What it does

`bsep throttle CONFIG --pc 60 50 45 40` runs the same hardware at lower chamber pressure: throat radius and contour from the design point, channel geometry, O/F and eta_c* held. A fixed injector gives mdot proportional to Pc, so dp_inj is proportional to Pc squared and dp_inj/Pc proportional to Pc: `feed.dp_inj_over_pc_*` are scaled by Pc/Pc_design (a derived relation, not an input). The jacket inlet pressure is re-solved for the new requirement (cooling `p_in` must be null and a `feed` block present). Output per pressure: thrust, mdot, Isp (ideal, divergence-corrected, and delivered when a `losses` block is present), `pe_over_psep` and a separation flag, peak wall temperatures, coolant outlet temperature, jacket pressure drop, feed margin, structures yield margin if configured. A rung that cannot be solved is reported with its error, not dropped. The thrust shown is delivered when losses are on, divergence-corrected otherwise (the `thrust_basis` column says which).

`bsep sweep CONFIG --of 1.2 1.4 1.6 --pc 40 60 --eps 6 9` prints ideal CEA c*, Tc, Isp_vac and sea-level Isp over a grid.

## Hand calculation

mdot = Pc A_t / c* with the same A_t: at 45 bar the flow is 0.75 x 0.7844 x (c*60/c*45) = 0.589 kg/s (code 0.5888). Thrust falls faster than Pc because Cf also falls (lower pressure ratio at fixed eps): 45/60 bar gives 0.726 of the thrust, not 0.75. `test_hand_scalings_without_cooling` checks mdot against Pc A_t/c* from CEA at each pressure.

## E5 result (configs/e5_60bar_2kN.yaml with losses on; delivered thrust, N)

| Pc bar | thrust N | mdot kg/s | Isp delivered s | pe/psep | peak T_wg K | peak T_wc K | coolant out K | fuel margin bar |
|---|---|---|---|---|---|---|---|---|
| 60 | 1949 | 0.784 | 253.3 | 2.60 | 1680 | 1042 | 539.6 | 2.5 |
| 50 | 1590 | 0.654 | 247.9 | 2.12 | 1623 | 1042 | 537.5 | 16.6 |
| 45 | 1411 | 0.589 | 244.4 | 1.89 | 1591 | 1041 | 539.6 | 23.2 |
| 40 | 1232 | 0.524 | 239.9 | 1.65 | 1555 | 1040 | 545.7 | 29.7 |
| 35 | not solvable | | | | | | | |

No rung separates (Schmucker); the exit-pressure margin stays above the 20 % rule. Wall temperatures fall with Pc (q_max 22.7 to 18.3 MW/m2). At 35 bar the march fails with a coolant pressure collapse (the jacket inlet requirement falls with Pc but the channel does not pass the flow with the heating); the lowest solved pressure is 40 bar, the true limit lies between 35 and 40 bar. Injector dp/Pc falls to 0.133 at 40 bar: screen chug with `bsep injector` before relying on a low-Pc point.

## Not modelled

Ignition and start-up at low Pc, injector mixing change with dp (eta_c* held), jacket-outlet back-pressure effects on the supercritical state beyond what the march solves, film cooling effects, off-design chug.
