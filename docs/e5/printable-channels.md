# Printable channel shapes and the spiral angle

!!! warning "Superseded for the final channel"
    This page studied the unsplit 65 degree channel with a teardrop roof, the 58 degree and the 45 degree options. The design now uses 65 degrees with each channel split in two away from the throat. Its jacket pressure drop, wall temperature and printability are on [60 bar design](survival-60bar.md) and [main design decisions](decisions.md); the channel roof shape is being changed, so numbers that follow from it are on those pages. The 2024 AEL delivery limit quoted below is replaced by AEL's interface document AEDN-1904 issue 2 of 16 December 2026, which gives 90 bar(g) maximum for both IPA and LOx; so "AEL has not confirmed 90 bar(g)" and "if AEL confirms 90 bar(g)" below are out of date. IN718 conductivity was corrected after these runs: older wall temperatures are 7 to 35 K too low.

!!! warning "CFD figures on this page are withdrawn, 2026-12-16"
    Two setup errors were found. The coolant CFD created extra heat at the coolant wall, and all the CFD used a turbulent Prandtl number of 1.0 instead of 0.85. So the coolant CFD tables below do not support or oppose any angle, and the "clean gas, SST / SA" walls are probably too cool. The 2.3x figures come from BSEP alone and are not affected. Corrected runs are queued.

Status 2026-12-16. BSEP march with real channel sections and measured LPBF roughness; coolant CFD (coarse mesh) is in for the 65° teardrop, 58° teardrop and 45° square at 2.3x, and for 58° and 45° on clean gas. Tools: `tools/e5_real_shapes.py` (data `data/e5/e5_real_shapes.csv`), `tools/e5_real_shapes_chart.py`.

![Spiral angle choice](img/layouts/printable_angle_choice.png)

## Answer

- **65° does not work as drawn.** Its channel roof lies 25° from the build plate, so it needs a teardrop roof. With measured print roughness its jacket drops 17-19 bar, which misses AEL's 2024 delivery limit by 10-12 bar and sits at about zero even at 90 bar(g).
- **30° 2-pass is out:** 21-26 bar of jacket drop.
- **At AEL's 2024 limit, 45-50° fits.** 45° prints with a plain roof, drops about 5 bar, and keeps +2 bar. It runs 68-85 K hotter than 65°.
- **If AEL confirms 90 bar(g), 55-60° with a teardrop roof is better:** 20-60 K cooler than 45°, with +4 to +10 bar left.
- **No angle fixes the clean-gas case on its own.** Without PDMS every layout is above 1255 K there. With a 30 µm silica layer, all pass on the SST gas side; on the hotter SA gas side the only single-pass angles that do are 60° and 65°.

## Design at 90 bar(g): the 58° candidate

Ethan set the IPA delivery design pressure to 90 bar(g) on 2026-12-16. AEL has not confirmed it at the engine inlet. Sweep: `tools/e5_90bar_sweep.py`, 50-62°, four height profiles.

**Candidate: 58°, 11 channels, teardrop roof (33.5° gable), 1.5 mm wide, 1.5 mm high at the throat and 3.0 mm elsewhere** (`configs/e5_60bar_2kN_hx58_90bar.yaml`, not adopted: Ethan is waiting for the coolant CFD). Converged grid:

| | 2.3x | Clean gas, SST | Clean gas, SA |
|---|---|---|---|
| Peak wall (K) | 1120 | 1317 | 1461 |
| Peak wall with 30 µm PDMS (K) | 1005 | 1181 | 1258 |
| Jacket dP (bar) | 9.0 | 10.1 | 10.1 |
| Pressure margin after manifold loss (bar) | +8.3 | +7.3 | +7.2 |

- **Why 58°:** it is the steepest angle whose margin stays at zero or above (+0.6 bar) when the known errors are stacked: jacket dP 1.5x the prediction (the largest jacket-dP shortfall seen on R2S 2026 engines) plus the +6 % swirler Cd residual. 60° falls to −3.7 bar on the same test.
- **Not covered:** the worst held swirler Cd residual (+27 %) would cost another 6 bar. The cold-flow calibration has to rule it out.
- **Cost against the old baseline:** the 2.3x wall is 50 K hotter than the smooth rectangular 65° design, and the steady hot-face yield factor falls from 0.32 to 0.19. Both yield on the first fire; this one works the metal harder, so expect fewer fires.
- **PDMS is not optional** on the clean-gas view, and 1258 K is already at the end of the strength data (1255 K).
- **Printable:** thinnest rib 0.98 mm at the throat gable tip.
- **The other way to keep 65°:** smooth the channels after printing (abrasive or chemical flow finishing). At Ra 8.4 µm 65° would drop 11-12 bar and keep +5 to +6 bar at 90 bar(g).

## Will it survive? What brings the wall down

Ethan, 2026-12-16: the clean-gas temperatures look unsurvivable. For a bare wall that is right: 1318-1461 K is past the strength data (1255 K) and the upper end is about 70 K from melting. Tools: `tools/e5_survival_levers.py` (`data/e5/e5_survival_levers.csv`), `tools/e5_throttle_check.py`. BSEP march; off 60 bar and O/F 1.5 the clean-gas heating is the CFD/Bartz ratio carried over; no new CFD run was made.

Peak wall (K), engine resized to 2 kN at each point, teardrop roof, 90 bar(g) delivery:

| Design | 2.3x bare | Clean gas bare (SST / SA) | Clean gas + 30 µm silica (SST / SA) | Sea-level Isp (s) | Pressure margin (bar) |
|---|---|---|---|---|---|
| 60 bar, O/F 1.5, 58° (candidate) | 1120 | 1318 / 1461 | 1181 / 1254 | 257.3 | +7 |
| 60 bar, O/F 1.3, 58° | 1038 | 1228 / 1356 | 1103 / 1162 | 246.3 | +5 |
| **50 bar, O/F 1.5, 65°** | 1035 | 1225 / 1360 | 1078 / 1179 | 253.3 | +13 |
| 40 bar, O/F 1.5, 65° | 970 | 1154 / 1285 | 1032 / 1133 | 248.0 | +27 |

- **Chamber pressure is the cheap lever.** 60 to 50 bar with the spiral back at 65° takes 100 K off the bare clean-gas wall for 4.0 s. O/F 1.3 takes about the same for 11 s.
- **No option makes a bare wall safe on the hotter clean-gas model** at 40 bar or above and O/F 1.5.
- **Silica thickness matters as much as anything:** a 60 µm layer, against 30 µm, would take the candidate to 1090 / 1128 K. No source held gives the thickness on a hot wall, and the layer grows during firing, so the start may be bare.
- **Throttling the 60 bar engine helps less than resizing it,** because coolant flow falls too: at 40 bar the 58° engine is still 1226 / 1366 K bare and 1108 / 1208 K with silica.
- **Do not add silica to the 2.3x case.** The engines behind it probably already ran PDMS, so that counts it twice.
- **What the fires do and do not show.** Regen-cooled R2S 2026 fires at similar pressure and O/F took 2.3-3.1x less heat than Bartz, which is the case for the 2.3x basis. Their chambers were copper alloy, so they are evidence on heat load and do not bear on Inconel surviving. Nothing fired so far shows E5's own injector will do the same.

**Decision (Ethan, 2026-12-16): stay at 60 bar.** The 50 bar row is kept for reference only. What that commits E5 to:

- The design relies on the injector and near-wall gas taking heat below clean gas, as R2S 2026 fires did, or on a silica layer being there. Neither is shown for E5 yet.
- A bare wall at the clean-gas load has no strength data behind it, so the [hot-fire step-up gate](design-study.md#release-hot-fire-step-up-gate) has to measure the heat load before 60 bar is attempted. Its table is for the 65° baseline and needs recalculating if 58° is adopted.

## Coolant CFD check (coarse mesh)

Blind OpenFOAM runs with smooth walls in both codes; details in [coolant CHT channel shapes](../verification/coolant-cht-shapes.md). The 58° fine mesh is still running; Ethan is waiting for it before adopting 58°.

| Peak hot wall (K) | CFD | BSEP |
|---|---|---|
| 65° teardrop | 1041 | 1089 |
| **58° teardrop (candidate)** | 1075 | 1119 |
| 45° square, filleted | 1121 | 1157 |
| 58° minus 65° | +34 | +30 |
| 45° minus 58° | +46 | +38 |
| Teardrop minus 65° rectangle | +4 to +11 | +19 |

- **Same ranking, and BSEP is on the hot side** by 36-48 K at the peak, at 2.3x.
- **58° on clean gas (SA), no PDMS:** peak 1464 K in the CFD against 1460 K in BSEP (1 mm bins; raw CFD 1471 K), about 13 mm upstream of the throat. From there to 25 mm upstream the CFD wall is up to 46 K hotter, from a lower coolant-side coefficient (0.92-0.94 of BSEP), cause not established. BSEP is not conservative there. The 45° square on clean gas shows the same pattern, smaller: peak 1512 K against 1507 K (raw CFD 1520 K), up to 24 K hotter upstream. 45° runs 48 K hotter than 58° in the CFD, 47 K in BSEP. Indicative only: IPA and IN718 properties are extrapolated.
- **58° keeps its advantage over 45°,** and the angle matters slightly more in the CFD than in BSEP.
- **The teardrop costs less than BSEP says.** The CFD change is inside the ~10 K the two meshes can resolve, and part of the +11 K is a 1.8 % higher gas-side coefficient in the newer input table at that bin. BSEP's +19 K compares both shapes on the current code and grid.
- **Pressure drop over the 60 mm window:** CFD against BSEP is 1.96 / 2.01 bar at 65°, 0.98 / 1.11 at 58°, 0.34 / 0.51 at 45°. The gap grows as the angle falls, cause not tested. This checks smooth-wall friction only; print roughness is outside it.
- **Limits:** no mesh-change number for these shapes, 2-4 % (2.9 % at 58°) unexplained coolant heat gain, and IPA properties extrapolated near the wall.

## Results (IN718, single pass unless stated, no roughness credit on heat transfer)

| Shape | Channels | Peak wall, 2.3x (K) | Clean gas SST / SA (K) | Clean gas + PDMS SST / SA (K) | Jacket dP (bar) | Margin at 80 bar(g) | Margin at 90 bar(g) |
|---|---|---|---|---|---|---|---|
| 65° rectangle, smooth (old baseline) | 9 | 1070 | 1262 / 1400 | 1130 / 1195 | 5.3-5.5 | +2 | +12 |
| 65° teardrop | 9 | 1090 | 1283 / 1422 | 1156 / 1217 | 17-19 | −10 to −12 | 0 to −2 |
| 60° teardrop | 10 | 1111 | 1307 / 1449 | 1174 / 1243 | 12-13 | −4 to −6 | +4 to +6 |
| 55° teardrop | 12 | 1132 | 1330 / 1475 | 1190 / 1268 | 7-8 | 0 | +10 |
| 50° shallow gable | 14 | 1151 | 1351 / 1498 | 1203 / 1290 | 4.6-5.2 | +2 to +3 | +12 |
| **45° square, filleted** | 15 | 1158 | 1358 / 1507 | 1203 / 1298 | 4.6-5.2 | +2 to +3 | +12 |
| 40° square, filleted | 16 | 1172 | 1374 / 1525 | 1215 / 1315 | 3.7-4.2 | +3 to +4 | +13 |
| 30° square, filleted | 18 | 1194 | 1399 / 1553 | 1234 / 1342 | 2.6-2.9 | +4 to +5 | +14 |
| 30° 2-pass, square | 18 | 1102 | 1311 / 1464 | 1169 / 1250 | 21-26 | −14 to −18 | −4 to −8 |

Margins are after 12 bar injector drop and 1.67 bar of predicted manifold loss (the 9-channel ring estimate, used for every row).

## What printing does to the channel

Sources are IN718 channel tests, PDFs in `data/external/am-channel-roughness/` (open author copies).

- **Roof angle.** In a vertical build the channel's upper wall lies (90 − spiral angle) from the plate. Kasperovich et al. 2021 (DLR) put the support limit at about 40-45°, and find melt beads below 30°. 65° gives 25°.
- **DLR built our case.** 1 mm round channels at 22.5° from the plate came out 18 % undersize (820 µm) and flattened; with a droplet roof they came out at 999 µm. At 45° round channels were 5 % undersize (952 µm).
- **Round the apex.** DLR found a sharp roof tip unfavourable and replaced it with a small radius. The PicoGK A-t roof should get one.
- **Roughness.** Snyder et al. 2016, CT-measured Ra: vertical channels 8.4 µm, 45° 16.3 µm, horizontal 16.1 µm, horizontal teardrop 13.5 µm. **45° printed as rough as horizontal,** so a shallower spiral does not buy a smoother channel unless it is close to straight. Earlier notes in this project said otherwise.
- **Friction.** Stimpson et al. 2016 Eq 9, ks/Dh = 18 Ra/Dh − 0.05 (the text's limit of 0.028 is a misprint for 0.0028; the fit crosses zero there). At 16.3 µm that is ks of 190-220 µm on our channels, 3-4 times the 60 µm used before.

A blind check of this friction law against R2S 2026 jacket pressure drops (upper bounds that include lines, in copper-alloy and AlSi10Mg jackets) is consistent with Ra up to about 11 µm for the copper-alloy engines. The AlSi10Mg jacket is still under-predicted, by about 1.5x instead of 2.7x. Per-fire values are not reproduced here.

## Limits

- **Roughness credit on heat transfer is not taken.** Measured Nusselt gains on printed channels in air are small (Snyder: little change between build directions; Stimpson: the standard rough-wall formula reads 2-8x too high). With a sand-grain formula (Dipprey-Sabersky, secondary source, outside its Prandtl range) every angle drops to 944-985 K at 2.3x and the spread between angles shrinks to about 35 K. If printed channels behaved like that, shallow angles would cost almost nothing. A hot coupon test would show it.
- The Norris factor used earlier for the 60 µm "rough" rows has the same problem and is likely optimistic.
- The teardrop narrows the channel floor under the hot wall from 1.5 to 1.2 mm at the throat and 0.9 mm in the barrel. The 1-D march reads that as +20 K. The CFD shows +4 to +11 K, not resolved from zero.
- The roughness data are for 0.4-1.3 mm channels; ours are 1.5-2 mm.
- Teardrop and fillets are in the steady march only. The transient and wall-stress models still use the rectangle.

## What decides it

1. **AEL's delivery pressure for E5.** One email. It separates 45-50° from 55-60°.
2. **A printed coupon:** 45° square and 60° teardrop channels, same powder and machine as E5, flow-tested and cut open.
3. **Coolant CFD** on 65° teardrop and 45° square, 2.3x and clean gas (`data/verification/coolant_cht_shapes/`).
