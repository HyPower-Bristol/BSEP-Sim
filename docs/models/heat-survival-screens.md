# Survival screens: blocked channel, axial conduction, TBC, IPA decomposition

All off by default; with them off every number and flag of an existing config is unchanged (TC-A identity check below). **Code:** `bsep_sim/engine/screens.py`, `bsep_sim/heat/axial.py`, `bsep_sim/heat/decomposition.py`, `heat/deposit.py` (TBC reuses `DepositGas`), `heat/manifold.distribute(dp_channels=...)`. **Tests:** `tests/test_heat_survival.py`. **Hand calcs:** `validation/handcalc.py`, group "Survival options" (bands written before comparing).

## H09 One blocked, partly blocked or rougher channel

Config `channel_fault: {circuit, flow_loss: [..], ra: [..]}`, or `screens.channel_fault(res, flow_loss, ra)`.

Method: the march is run at flow factors 0.3 to 1.3 of the nominal channel flow (60 stations) to get the channel pressure-drop curve dp(m) (factors with no steady solution are dropped; below the range dp follows the end-point power law, as in the manifold model). `manifold.distribute` then shares the flow among the n channels with **ideal headers** (area 1 m2, no ring loss), so the flow splits by the common channel pressure drop. The faulty channel's characteristic is dp(m) plus a local loss K m|m|/(2 rho A^2), with K solved so the channel passes (1 - flow_loss) of the mean flow of the others (`flow_loss`), or dp(m) from a march at another Ra (`ra`). The starved channel and the others are then each marched at their own flow, at the circuit's inlet pressure.

Limits: no inter-channel conduction, so a starved channel's wall temperature is an upper bound; no coolant-side h enhancement for a rougher channel (conservative for it); a fully blocked channel (loss 100 %) has an uncooled wall and is not modelled; no deterioration model for near-pseudo-critical IPA, and the starved channel's coolant leaves far outside the IPA property validation (viscosity 403 K, conductivity 323 K); UNVALIDATED, no test or CFD. Summary keys `fault_<case>_T_wg_max`, `_flow_over_nom`, `_others_T_wg_max`, `fault_worst_T_wg_max`; rows in `EngineResult.fault_rows`; flag "CHANNEL FAULT what-if".

## H19 Axial conduction at the throat (screen)

Config `screens: {axial_conduction: true}`. Fin estimate on top of the 1-D march: k t T'' = B (T - T1) with B = h_g' + U (gas-side slope through the same gas object, coolant-side secant conductance), so d'' - d/lam^2 = -T1'' with lam = sqrt(k t / B), solved on a 401-point arc-length grid (d = 0 at both ends, T1 smoothed by a 5-point mean). t is the liner only; ribs and closeout add conduction, so the reduction is under-stated. Linearised; no circumferential conduction. Needs n_stations of about 100 or more (a flag says so when the station spacing at the throat exceeds two fin lengths). Keys `axial_T_peak_1d`, `axial_T_peak_screen`, `axial_peak_drop`, `axial_throat_peak_*`, `axial_fin_length_throat`. **The 1-D march stays the reported wall temperature.**

TC-A design (150 stations): fin length 1.0 mm at the throat; the local throat-window peak falls by 1 to 2 K. The global peak (injector end, flat) does not change. Hand check (local limit d = -lam^2 |T''|, band 1 to 2 declared first): ratio 1.05, lines up. With a TBC on, the ratio is 0.985, outside the band, explained (the Bartz slope term the hand value omits nearly vanishes when the gas sees the coating surface).

**Comparison with a 2-D FE does not reconcile.** The FE, run on TC-A, puts the hot face 20 to 55 K ABOVE the march near the throat (x = -3 to +1 mm: 1229, 1236, 1254, 1238 K against 1203, 1200, 1199, 1162 K) and 18 to 28 K above it even in the flat region at x = 6 to 8 mm. Its zero-conduction baseline is not separated, so the difference is mostly a different wall model (planar offset mesh, homogenised channel layer sink in place of the march's fin balance, linearised gas flux), not axial conduction; the cause is not established. The FE cannot confirm or reject a 1 to 2 K effect; do not read it as a screen result. The screen says only that axial conduction in the liner is a small effect (a few K) at this throat; the 3-D Abaqus steady result (1244 K, 0.5 mm past the throat) is the better reference.

## H18 Thermal-barrier coating

Config `coating: {thickness, conductivity, bond_thickness, bond_conductivity, bond_T_limit, surface_T_limit}`. A uniform series layer (t/k) between the metal and any deposit, solved like the silica deposit (`DepositGas`, gas heat flux evaluated at the coating surface temperature). **k and thickness are inputs, no default.** Conductivity sources held (`data/extracted/survival/zirconia_chamber_coatings.csv`): plasma-sprayed ZrO2-Y2O3, NASA CR-175022 Table 10 (Batakis and Vogan 1985), laser flash on 0.18 to 0.25 mm layers: 0.65 W/(m K) at 23 C (20 kW) falling to 0.59 at 500 C; 0.90 at 23 C (40 kW) to 0.86 at 500 C; 0.98 to 1.01 (32 kW). Rocket-test back-calculations: about 0.9 (ZrO2, TM-78892 as built, mine) and 1.5 (eroded, mine) W/(m K) including bond coat and contact. Dense bulk YSZ is about 2 W/(m K) (general knowledge, no held source). Bond-line temperature = metal hot face + q t_bond / k_bond, maximum over stations (summary `tbc_T_bond_max`, `tbc_T_bond_x`; `tbc_T_surface_max`). The limits are the user's; none is assumed, and a flag says so. Not in the wall-stress model; no spall, thermal-mismatch stress, TGO growth or erosion (TM-78892: 0.203 mm coating eroded to 0.061 mm in about 80 cycles). Zirconia cannot yet be applied inside a one-piece chamber this small ([notes](../sources/structures/zirconia-chamber-coatings.md)). UNVALIDATED.

## H13 IPA decomposition exposure

Config `screens: {ipa_decomposition: true}`. First-order rate laws held in `data/extracted/coolant/ipa_pyrolysis_kinetics.csv`: Trenwith 1975 (log10 k = 14.0 - 57700/theta, H2 + acetone; log10 k = 13.1 - 58200/theta, propene + water, 721-801 K, 10-100 Torr) and Heyne et al. 2015 (k = 8.52e6 T^2.12 exp(-30667/T), 976-1000 K, 12.5 atm, units assumed s^-1). Conversion X = 1 - exp(-sum k dt) along the jacket at the bulk temperature, and the upper bound with the whole stream at the coolant-side wall temperature. Keys `ipa_decomp_conv_bulk`, `ipa_decomp_conv_wall_film`, `ipa_decomp_T_wc_max`, `ipa_decomp_residence_s`; per law in `EngineResult.decomposition`. **No coking or decomposition wall limit is held**: this is an exposure number, not a pass or fail, and the existing flag "IPA coking/decomposition wall limit: no source held" stays. Every law is extrapolated in pressure (76 to 90 bar) and, for the wall film, in temperature; the chain mechanism, time fall-off and any catalytic IN718 wall effect are not modelled. Hand check (8 blocks, k at the block-mean wall temperature, band 0.2 to 1.05 declared first): 0.87 to 0.90, lines up.

## Independent checks

Tests: `tests/test_cooling_screens.py`. The rows for an engine are in `bsep handcalc CONFIG`, group "Survival options".

| Screen | Independent route | Result |
|---|---|---|
| Starved channel, flow | Mass balance n(1 − f)/(n − f) | Within 0.5 % |
| Starved channel, hottest wall at 20 % and 40 % flow loss | Three series resistances with h_c ∝ m^0.8 and the bulk temperature rise ∝ q/m | Ratio 1.00 at 40 %, both inside the 4 % band |
| Starved channel, coolant temperature rise | Healthy rise × flux ratio / flow ratio | Ratio 1.08 at 40 %, inside the 12 % band |
| Coating, metal and surface temperature | One series from the gas to the coolant, without the run's own heat flux | Ratios 1.00 to 1.01 for 50 and 200 μm |
| Axial conduction | Exact solution for a cosine wall temperature: change = −a (ωλ)²/(1 + (ωλ)²) | Within 0.1 % |
| IPA decomposition | Adaptive quadrature of the rate law on a stream that warms from 600 K to 800 K | Within 0.2 % |

These check the arithmetic and the method. None of the screens has been compared with a measurement: a blocked channel, a coated chamber and IPA pyrolysis at jacket pressure all lack held data. The coating has no spall limit beyond the user's own bond-line and surface temperature limits, because no sourced limit is held.
