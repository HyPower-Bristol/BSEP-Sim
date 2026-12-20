# E5 main design decisions

Status 2026-12-19. The short record of what E5 is, why, and what each choice costs. Design file: **`configs/e5_60bar_2kN_design_280.yaml`** (contraction 7, under the 280 mm print limit, Ethan 18 Dec; throat curve 1.0 r_t and the refitted 8/16 channel set, 19 Dec). The 280 design before the channel refit is `configs/e5_60bar_2kN_design_280_v1.yaml`. The contraction 5 design, `configs/e5_60bar_2kN_design.yaml`, stays as a reference; most of the studies linked below were run on it. Working and data: [60 bar design](survival-60bar.md), [three fires](three-fires.md). When a decision changes, change its row here and date it.

## Where E5 stands

E5 is a 2 kN LOx/IPA engine, printed in Inconel 718 and cooled by its own fuel, built to set a sea-level Isp record on AEL's J1 stand at 60 bar.

| | Design value |
|---|---|
| Chamber pressure, O/F | 60 bar, 1.5 |
| Isp at sea level, predicted | **254.9 s** at 94 % c* efficiency (assumed) |
| Ideal Isp, same nozzle | 276.9 s |
| Thrust | 1958 N |
| Flow | 0.313 kg/s IPA, 0.470 kg/s LOx |
| Throat, exit, bell length | 16.4 mm, 45.0 mm, 56.4 mm |
| Chamber diameter, printed height | 43.4 mm, 265 mm (limit 280 mm) |
| Hottest wall, 1-D, with a 30 µm silica layer, hot wall finished to +20 mm | 1224 K at the injector face, 1201 K at the throat (heat from CFD on this chamber; the face value is inside the first 4 mm, which the CFD cannot resolve). 2-D wall cell: 1255 K at x = -9.3 mm, over the rib (0.5 K margin); the conjugate CFD of the previous channels ran 54 to 70 K under that cell |
| Same without the layer | 1420 K at the throat |
| Wall limit | 1255 K, where the strength data ends |
| Fuel pressure to spare | 7.3 bar as printed, +0.95 bar at the roughest sourced roof finish |

**The design is not yet proven to survive.** It passes if a silica layer forms on the wall, or if E5's heat load is as low as R2S 2026 regen engines showed. Nothing will have shown either before the first fire, which is at the design point.

## Decisions

| Decision | Why | What it costs or risks | Decided |
|---|---|---|---|
| **60 bar** | Isp rises with pressure | 50 bar would run the bare wall about 100 K cooler, for about 4 s less Isp | Ethan, 12 and 16 Dec |
| **O/F 1.5** | Keeps the wall inside its limit | Not the best Isp: about 1.9 is, at 262.3 s, but its wall is 1309 K | Ethan, 17 Dec |
| **94 % c* efficiency assumed** | Inside the range R2S 2026 LOx/IPA fires reached near this pressure and O/F | It is an input. Each 1 % is worth 2.7 s | Ethan, 17 Dec |
| **About 2 kN** | 2 to 8 kN changes the wall by at most 76 K | Small throat, 16.4 mm | Ethan, 12 Dec |
| **Inconel 718, printed** | The team's process; copper liners rejected | Conducts poorly, so the wall runs hot | Ethan, 12 Dec |
| **No film cooling** | Film costs about 3 to 7 s | All cooling must come from the channels | Ethan, 12 Dec |
| **All the IPA cools the chamber**, then goes to the injector | Simple, and enough when the layer forms | Jacket takes 10.0 bar | 12 Dec |
| **Liner 0.8 mm, channels 1.5 mm wide** | The thinnest and smallest we can print | A thinner liner would be cooler | Ethan, 12 Dec |
| **9 channels at a 65° spiral, each split once, 24 mm before the throat** ([shape](channel-split.md)), **superseded 19 Dec** by the 8/16 set below | Splitting takes about 175 K off the injector end. A second split near the exit was dropped: hard to print and not needed | Nobody has printed or flowed this split | 17 Dec |
| **Printed nozzle up, channel roofs at 45° from horizontal** (limit 35°) | 45° is the flattest angle tests show printing well in this alloy; nothing fired by the team had a roof under about 50° ([evidence](printability.md)) | About 0.2 bar and 4 K | Ethan, 17 Dec |
| **L\* 1.2 m, contraction 5** | Time for the propellants to burn | A longer jacket picks up more heat | Ethan, 12 Dec |
| **Throat curve 0.382 of the throat radius** | The gentler curve costs 0.5 s | Runs 16 to 24 K hotter; still passes three fires | Ethan, 17 Dec; **superseded 19 Dec** (next row) |
| **Wall limit judged on the 1-D model and the rectangle 2-D cell; the real-outline 2-D cell is reported, not a limit** | The real printed outline (gable roof plus fillets) puts the 280 design at 1261 K, 6 K over 1255 K, but only with BSEP's coolant side. Against the held-out conjugate CFD, that pairing reads 70 to 90 K above it at the peak, nearly all from the coolant side (BSEP's h_c is 0.45 to 0.53 of the CFD's). With the CFD's coolant side the outline cell matches the CFD peak within 6 K and runs 30 K above it at x = -8 to -2 mm (`tools/e5_cell_benchmark.py`) | If the conjugate CFD of the design itself is over 1255 K, that is a hard fail whatever the cells say | Ethan, 19 Dec. **Confirmed by the conjugate CFD of the design** (Windows, 19 Dec, coarse mesh, external-benchmark-checks section 18): peak hot face 1166.7 K at x = -9 mm, 31 K under the 1-D march and 56 to 91 K under both 2-D cells; at the throat floor 1140 K, rib 1150 K, march 1193 K. Coolant h 1.3 to 1.8 times the correlations. Fine-mesh check pending |
| **Barrel heat load from CFD on the 280 mm chamber** (replaces the contraction 5 table carried by position) | Windows OpenFOAM on this chamber, 4 runs, all checks passed (external-benchmark-checks section 17). Within 2 % of the carried table in the straight barrel; the dip where the cylinder meets the cone is 6 % deeper than carried. Table `data/gas_side/e5_280/e5_280_cfd_B.csv`: CFD to the cylinder end, JPL measured throat rows after | Throat unchanged at 1198 K. Barrel 3 to 15 K cooler. Injector face 1205 K (+19 K), but inside the first 4 mm, which the CFD cannot resolve (it changes with mesh), so that number is a model limit, not a prediction. Fuel spare unchanged (5.3 bar) | Ethan, 19 Dec |
| **Downstream throat curve 1.0 r_t** (was 0.382) | With 0.382 no channel roof on the bend just past the throat can print at 45° (best 24°); at 1.0 r_t the fitted roofs reach 45°. On the 280 mm design and its bell the 2-D flow solver (fine grid) gives 256.03 s against 256.08 s: **-0.05 s**, bell start angle 23° best for both (`tools/e5_r2_isp_280.py`, `data/e5/e5_r2_isp_280_fine.csv`). The 0.5 s of 17 Dec was a 1.5 r_t curve on a short bell; on the full bell 1.5 r_t cost 0.15 s | Nozzle 0.7 mm longer (printed height about 265.7 mm). A gentler curve lowers the throat heat load. Goes into the design file with the channel set from the optimisation round | Ethan, 19 Dec (Ethan: "figure it out"; his condition on 17 Dec was that the curve not hurt Isp) | Independent check, Windows viscous RANS (19 Dec, section 18): R2 1.0 costs 0.09 s against 0.382 (inviscid 0.06 s on the same meshes), one mesh per case, so the size (under 0.1 s) is established and the sign is not.
| **Bell drawn by the method of characteristics (truncated ideal contour)**, decision open | +0.07 s at the same length and exit (2-D flow solver); the throat arc ends at 17° not 23° | Same wall temperature (1244 K) and fuel margin; same 0.382 throat curve | Option, 18 Dec: `configs/e5_60bar_2kN_design_moc.yaml`, [method](../models/nozzle-moc.md) |
| **Bell area ratio 7.5, 56.4 mm long** | 1.9 s more than the first bell | None found: passes three fires in 3-D | Ethan, 17 Dec |
| **PDMS in the fuel** to lay down silica | About 220 K off the wall | Thickness has not been measured on a hot wall | Ethan, 12 Dec |
| **AEL's feed system as it is** | No feed hardware of our own | AEL's limit is 90 bar(g); at our flow about 87.5 (AEL ICD AEDN-1904 issue 2) | Ethan, 16 and 17 Dec |
| **The first fire is the design point: 60 bar, O/F 1.5** | Goes straight for the record condition; no fires below it first | Nothing will have shown the layer, or a low heat load, before full heat. If neither is there the wall passes melting within about a second | Ethan, 17 Dec |
| **Hot wall finished from the injector face to x = +20 mm**, as printed beyond ([why](survival-60bar.md#hot-wall-roughness-finish-it-or-redesign-the-channels-study-2026-12-18)) | No printed sample will be measured, so the design has to hold whatever the roughness. The roughness model checked against Boldman's measurements under-predicts where the gas is slow, and only a whole-wall finish takes that out: 1243 K 1-D, 1225 K 2-D at any Ra up to 13.5 µm | Needs a finishing method that reaches the 254 mm bore through the 16.4 mm throat (abrasive flow machining or chemical polishing). Fuel spare 4.7 bar. In the design config (`gas_side.roughness`) | Ethan, 18 Dec (no samples coming) |
| **Printed part under 280 mm: contraction 7 instead of 5, L\* 1.2 m kept** ([why](survival-60bar.md#under-280-mm-proposed-2026-12-18-ethan-to-confirm)) | The design prints 329.3 mm tall (gas path 311.0 + 10 mm base + 8 mm flange + 0.3 mm stock); Ethan's limit is 280 mm. Contraction is the only lever that closes the gap without losing Isp: at 7 the gas path is 246.7 mm and the part 265.0 mm, 15.0 mm under the limit. The wall also gets cooler, 1198 K 1-D against 1243 K, with the throat setting the peak; fuel spare 5.34 bar against 4.70; Isp 254.95 s, unchanged | Chamber 43.4 mm across instead of 36.7; burst margin 1.22 against 1.29. The barrel heat is the contraction 5 CFD carried by position, UNVALIDATED on the new chamber (stays inside 1255 K up to 1.25 times that heat). Injector, PicoGK build and the 3-D split are not redone. Config `configs/e5_60bar_2kN_design_280.yaml`; the design file is unchanged | **Decided (Ethan, 18 Dec): 280 mm is a design limit; this is E5's design basis** |
| **Rib floor 0.8 mm (the thinnest printable wall) plus a stress check** | Ethan: thin ribs are fine if they survive. The thinnest, 0.95 mm at the roof tip at the injector end, carries about 27 MPa at 90 bar(g) and 41 MPa at the 135 bar(g) proof test, a factor of about 33 on yield. The sim's rib check has a minimum safety factor of 91 at the mid-rib | None found | Ethan, 18 Dec |
| **Cooling channels that print: R2 1.0 r_t, 8 channels at the throat (16 in the barrel), 1.5 mm wide and 1.51 deep at the throat, throat liner 0.80 mm, helix 64 degrees, closeout 1.19 mm, 0.2 mm fillet, roofs fitted to 45 to 63 degrees** (proposed; [why](channel-optimisation.md); `configs/e5_channels_opt.yaml`) | The fixed throat coupon shows a real 15.4 degree roof patch just past the throat; the 3-D check gives 17 degrees on the current channels and a rib of 0.2 to 0.5 mm. With R2 at 0.382 r_t no gable roof clears 45 degrees on the 3.1 mm arc; at 1.0 r_t the fitted roofs do (44.6 degrees, liner 0.80 mm, rib 0.84 mm). The minimal change (the 280 design's own 9 channels on R2 1.0 with refitted roofs) cannot: the rib is 0.43 mm at the throat when the roofs reach 44.6 degrees. Fuel spare at the worst sourced roof roughness goes from -4.0 bar to +0.95 bar | R2 0.382 to 1.0 r_t costs about 0.05 s of Isp (2-D Euler, 0.02 % of thrust) and makes the nozzle 0.7 mm longer; R2 is decided. Hot wall (19 Dec gas side): 1-D peak 1224 K at the injector end and 1201 K at the throat (design 1204 K and 1198 K; limit 1255 K); established 2-D cell 1254.5 K at x = -9.3 mm (design 1227 K), margin 28 K to 0.5 K; real-outline 2-D cell 1306 K (design 1261 K, 6 K over), reported as a sensitivity. Rib and liner at their limits. Three-fires screen at the injector end: pessimistic-bracket fatigue "cannot say" (damage 0.107, design 0.066). Split (16 to 8) in 3-D (mesh screen): 3.3 % of the down-facing area under 35 degrees, design 1.4 % | **Adopted 19 Dec**, Ethan: the previous channels cannot print at the throat (17 degree roof patch; refitting their roofs leaves a 0.43 mm rib), and this is the only set found that meets every hard limit. Its thin 2-D margin is over the rib, where the conjugate CFD of the previous channels read 15 to 44 K under the 1-D march. The split coupon `cad/print_coupons/e5opt_split_section_*` checks the 3.3 % |
| **Thermocouples at the injector end as well as the throat** | The injector end is the hottest wall (1244 K). It is also where the roughness model is least sure | One more thermocouple pair in the plan | Ethan, 18 Dec |
| **No hold on the fuel jacket after a fire: vent, relief or purge only** | IPA trapped in a closed jacket reaches the maximum pressure with about 1 K of heating from the hot walls | AEL's shutdown sequence must open a path | Ethan, 18 Dec |

## Why 1.5 and not higher

O/F 1.5 was picked for the wall (the best-Isp O/F is about 1.9). All at 60 bar with the silica layer on the pessimistic heat load.

| O/F | Ideal Isp | Delivered, 94 % c* | Wall | Delivered, 96 % c* | Wall |
|---|---|---|---|---|---|
| **1.5** | 276.9 s | **254.9 s** | 1244 K | 260.3 s | 1271 K |
| 1.6 | 281.0 s | 258.4 s | 1267 K | 263.8 s | 1283 K |
| 1.7 | 284.0 s | 260.8 s | 1276 K | 266.3 s | 1302 K |
| 1.9 | 286.8 s | 262.3 s | 1309 K | not run | not run |

- **Only O/F 1.5 at 94 % is inside the 1255 K limit** on this heat load. The wall column is the hottest place in the engine, which is now the first few millimetres at the injector face.
- **260 s delivered needs 95.9 % c\*** at O/F 1.5, and about 15 K more than the limit allows. It needs the real heat load to come in lower.
- **A better injector is the better way there.** It buys 5.4 s for 27 K of wall; 0.1 of O/F buys 3.5 s for 23 K.
- **If the first fire shows 2.3 times less heat,** O/F 1.7 gives 260.5 s at 94 % with a 1142 K wall and no silica. The same hardware can run it.

## RPA and our model agree

Ethan's 269 s from RPA was an **ethanol** result and does not apply to IPA (confirmed 2026-12-17). It matches RPA's delivered figure for liquid ethanol at 60 bar and O/F 1.5: 270.0 to 270.3 s with RPA's default losses. The last 1 s is not traced.

With liquid IPA and the same inputs, sea level:

| | RPA 2.3.2 | Our model |
|---|---|---|
| Ideal Isp | 276.7 s | 276.9 s |
| Delivered, at RPA's default 98.3 % c* | 265.5 s | 266.4 s |
| Delivered, at our assumed 94 % c* | not run | **254.9 s** |

- **The gap between 265.5 and 254.9 s is the c\* assumption.** RPA's default is a generic 98.3 %. We use 94 %, inside the range R2S 2026 LOx/IPA fires reached.
- **RPA has no liquid IPA.** Its built-in 2-propanol is the gas and reads about 2 % high. Add a liquid species by hand with a heat of formation of -318.1 kJ/mol.

## Looked at and not chosen

| Option | Why not |
|---|---|
| 50 bar | About 4 s less Isp |
| Gentler throat curve (1.5 of the throat radius) | 0.5 s less Isp |
| The first bell (area ratio 9.07) | 1.9 s less Isp: the exit gas fell below outside pressure |
| Restrictor at the jacket outlet | Lets the fuel boil if the heat load is 20 to 35 % lower than assumed |
| Our own fuel flow control or venturi | AEL's stand already controls IPA flow |
| Splitting the channels again near the exit | A wall would have to start in mid-air; the exit runs cool without it |
| Zirconia coating | No proven way to apply it inside a one-piece chamber this small |
| Copper alloy liner | Outside the team's process |

## Does it survive?

| Case, three fires at 60 bar | Result |
|---|---|
| Silica layer, pessimistic heat load | **Passes.** Half the metal's stretch is used (0.51); about 6 fires would use it all |
| 2.3 times less heat, no layer | **Passes.** 0.34 used, about 10 fires |
| No layer, pessimistic heat load | **Fails.** The wall reaches 1554 K, above melting |

The first row is a 3-D stress run of the final design. The other two are 3-D runs with the gentler throat curve and the first bell. The channel split had its own 3-D stress run (18 Dec): 0.16 to 0.19 of the ductility after three fires at the split, against 0.51 at the throat, and a 1149 K steady peak. All the metal data is for wrought Inconel, so printed coupons have to confirm it.

**Printed metal (2026-12-18).** Scaling the wrought curves by the held printed-IN718 coupon ratios (HIP and heat treated) puts the hottest station at 0.78 to 0.89 of the metal's stretch over three fires, against 0.35 to 0.39 for wrought in the same slice model. That is too close to 1 to claim three fires for printed hardware until the coupon tests give hot ductility and fatigue data ([survival checks](../models/structures-survival.md)).

## First fire

**The first fire is at the design point, 60 bar and O/F 1.5** (Ethan, 17 December 2026). There is no series of lower-pressure fires before it.

| What the wall does in that fire | Hottest wall, steady | Fuel leaving the jacket |
|---|---|---|
| Heat load 2.3 times lower, as on R2S 2026 engines | 1112 K | 416 K |
| Pessimistic heat load, silica layer there | 1244 K | 503 K |
| Pessimistic heat load, no layer | 1426 K, peaking above melting at start-up | 531 K |

The wall reaches most of its final temperature in under half a second, so a short fire does not protect it.

**The silica layer is taken as depositing** (Ethan, 17 December). What the model needs from it, steady at 60 bar on the pessimistic heat load:

| Layer | 10 µm | 15 µm | 20 µm | 25 µm | 30 µm | 40 µm |
|---|---|---|---|---|---|---|
| Hottest wall (40° roofs) | 1336 K | 1297 K | 1277 K | 1258 K | 1240 K | 1206 K |

So it has to be about 26 µm thick or more. The stress runs start with 30 µm already on the wall. On bare metal, 30 µm over the whole wall is 2.3 g of silica, and fuel with 2 % PDMS carries about 5 g each second. If all of it stuck, that is about half a second; if a tenth stuck, 4.5 seconds. The share that sticks is not known.

A hold at 30 bar at the start of that fire was considered and not chosen: the fire goes straight to 60 bar (Ethan, 17 December).

## Still open

| Open point | Who |
|---|---|
| **Fuel spare depends on how rough the printed roof faces are.** By print angle ([model](../models/heat-roughness-orientation.md)), E5's jacket drop is 10.6 bar and spare 4.2 bar on the optical-profilometry basis the friction fit uses. Published roughness for the 135° roof faces differs 2.5-3 times between sources; at the confocal values the spare is -2.8 to -5.3 bar, so the flow could not reach 60 bar. Wall temperature does not depend on it. No sample will be flow-tested, so the levers are design ones: a larger channel, or deeper channels on the barrel | Options by the team, then Ethan |
| Keep 4.8 bar of fuel pressure in hand: cold flow a printed channel to learn its real pressure drop | Team |
| Set the IPA tank pressure high enough that AEL's valve is not wide open (AEL ICD AEDN-1904 issue 2) | AEL, in the test request |
| Injector that reaches 94 %, ideally 96 % c* | Injector design |
| Proof that the silica layer forms, and how thick, before full heat | Open: no lower-pressure fire is planned |
| Heat treatment after printing; HIP or homogenising near 1180 °C is recommended | Team |
| Printed coupons: [26 for the first round](coupon-test-plan.md) | Team and a materials lab |
| A printed sample of the split channels, flow tested and cut open | Team |
| Hot ductility and fatigue of printed IN718 (decides three fires for printed hardware) | Coupon tests |
| Proof test at 135 bar(g), room temperature (1.5 x 90 bar(g)) | Team and AEL |
| Fuel jacket must not be closed in after a fire: 1 K of heating raises trapped IPA to the maximum pressure. Vent, relief or purge in the AEL sequence | Team and AEL |
