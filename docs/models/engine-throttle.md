# Throttle map and performance sweep

**Status: VERIFIED against closed-form scalings. The thermal and Isp numbers inherit the status of the models underneath (Bartz gas side UNVALIDATED for LOx/IPA, regen march over-predicts coolant rise of fired engines, see regen-cooling.md). eta_c* is held at its input value at every pressure: a real injector's c* efficiency changes with Pc and that is not predicted.**

## What it does

`bsep throttle CONFIG --pc 40 35 30 25` runs the same hardware at lower chamber pressure: throat radius and contour from the design point, channel geometry, O/F and eta_c* held. A fixed injector gives mdot proportional to Pc, so dp_inj is proportional to Pc squared and dp_inj/Pc proportional to Pc: `feed.dp_inj_over_pc_*` are scaled by Pc/Pc_design (a derived relation, not an input). The jacket inlet pressure is re-solved for the new requirement (cooling `p_in` must be null and a `feed` block present). Output per pressure: thrust, mdot, Isp (ideal, divergence-corrected, and delivered when a `losses` block is present), `pe_over_psep` and a separation flag, peak wall temperatures, coolant outlet temperature, jacket pressure drop, feed margin, structures yield margin if configured. A rung that cannot be solved is reported with its error, not dropped. The thrust shown is delivered when losses are on, divergence-corrected otherwise (the `thrust_basis` column says which).

`bsep sweep CONFIG --of 1.2 1.4 1.6 --pc 40 60 --eps 6 9` prints ideal CEA c*, Tc, Isp_vac and sea-level Isp over a grid.

## Hand calculation

mdot = Pc A_t / c* with the same A_t. For the demo engine at 35 bar the flow is 0.875 x 1.3234 kg/s x (c*40/c*35), which is 1.158 kg/s (code 1.158, c* is nearly flat over this range). Thrust falls faster than Pc because Cf also falls (lower pressure ratio at fixed eps). From 40 to 35 bar the delivered thrust falls to 0.862 of its value, not 0.875. `test_hand_scalings_without_cooling` checks mdot against Pc A_t/c* from CEA at each pressure.

## Demo engine result (`configs/demo_3kN_40bar.yaml` with losses on, delivered thrust)

| Pc bar | thrust N | mdot kg/s | Isp delivered s | pe/psep | peak T_wg K | peak T_wc K | coolant out K | fuel margin bar |
|---|---|---|---|---|---|---|---|---|
| 40 | 2933 | 1.323 | 226.0 | 2.72 | 1163 | 885 | 404.4 | 15.1 |
| 35 | 2528 | 1.158 | 222.6 | 2.33 | 1154 | 890 | 409.9 | 23.7 |
| 30 | 2123 | 0.993 | 218.1 | 1.96 | 1142 | 895 | 416.4 | 31.8 |
| 25 | 1717 | 0.827 | 211.7 | 1.59 | 1128 | 901 | 424.3 | 39.4 |

No rung separates. Peak hot-wall temperature falls with Pc and the coolant-side wall temperature rises a little. Injector dp/Pc falls from 0.20 at 40 bar to 0.125 at 25 bar, so screen chug with `bsep injector` before relying on a low-Pc point.

## Not modelled

Ignition and start-up at low Pc, injector mixing change with dp (eta_c* held), jacket-outlet back-pressure effects on the supercritical state beyond what the march solves, film cooling effects, off-design chug.
