# E5 cooling channels against the real printed 3-D channel

Status 2026-12-19. Proposed, not adopted: the design files are unchanged. Variant configs: `configs/e5_channels_opt.yaml` (refit set, 0.2 mm fillet) and `configs/e5_minimal_r2.yaml` (minimal change) (on `e5_60bar_2kN_design_280.yaml`, the design basis since Ethan confirmed the 280 mm limit). Tools: `bsep_sim/geometry/printcheck.py`, `bsep_sim/optimise/channels.py`, `tools/e5_channel_opt.py`, `tools/e5_channel_finalist.py`, `tools/e5_channel_2d.py`, `tools/print_opt_coupons.py`. Search logs: `data/e5/channel_opt/`. Tests: `tests/test_printcheck.py`.

## Why

Ethan looked at the test-print coupons of the current channels and said they do not look good. The sim's roof check uses the local wall slope and one helix angle. The coupons show things it cannot see: the squeeze of the outer part of each channel on the 3.1 mm throat arc, the helix steepening with depth, the fold of the closeout's outer offset, and the depth changes. The optimum has to hold on the printed 3-D channel, so the print check below is part of the search.

## The print check

`printcheck.print_check(result_or_config)` builds the surface of one channel as a grid along the axis (0.05 to 0.1 mm), splits it into triangles and measures:

- the smallest angle from horizontal of any face that looks down (build direction +x, nozzle up), per axial position and as an area under 45, 40 and 30 degrees;
- the liner thickness, from every point of the channel surface to the bore (normal to the wall);
- the rib between neighbouring channels (distance from the channel to its copy rotated by one pitch);
- the closeout between the roof and the outer skin (the outer skin is the envelope of the offset curve, as in the coupons);
- folds of the channel surface and of the outer offset, and the smallest curvature radius.

The helix is constant pitch, as printed: its angle grows with radius, so it is steeper at the closeout than at the liner. The section is the sim's own (width, depth, gable facets, 0.2 mm corner fillets).

Two constructions of the channel on the curved wall exist. In the wall construction the section is warped onto the wall: the floor keeps a constant normal offset all the way across, and the sides follow the wall normals. This is the construction of the fixed throat coupon and of the part. In the tangent construction the section is swept rigidly along the helix on the plane tangent to the wall. The first pass of this work used the tangent construction, because the throat coupon of that morning was built that way. The floor-curvature check then showed that coupon's floor cut into the wall (0.53 mm liner), and the fixed coupon agrees with the wall construction. The wall construction is the constraint. The tangent construction is reported for comparison.

The tests compare the check with a hand calculation of the constant-pitch helix angle in the barrel (42 to 45 degrees against 43.4 from the check), with the sim's section area, and with the coupon outline construction.

## What the check finds on the current design

| | Wall (the part) | Tangent sweep |
|---|---|---|
| Barrel, 18 channels, smallest down-facing angle | 41.0° | 43.4° (constant-pitch helix, x = -114 mm) |
| Throat arc, 9 channels, smallest down-facing angle | 17° at x = 0.1 mm (fixed coupon: 15.4°, x = 0 to +0.4 mm) | 38° at x = 0.6 mm |
| Rib at the throat | 0.47 mm | 0.21 mm |
| Liner at the channel edge at the throat | 0.80 mm | 0.745 mm |

The 15 to 17 degree patch on the throat arc is real. It sits on the outer facet of each roof gable near the closeout and does not depend on layer height. The offset surfaces of the 3.1 mm arc converge: at the channel's 1.5 mm depth the meridian length is about half of that at the wall, so a facet that is 45 degrees in the section prints at about 26 degrees. Raising the roof angle of the section helps up to about 60 degrees, and then the gable apex fills the channel and the ribs collapse. The 3-D rib at the throat is thinner than the 1-D rib (1.16 mm) for the same reason: the apex bulges into the neighbouring land. So the current design fails the 0.8 mm rib limit and the 45 degree limit at the throat on the printed shape. The 24.6 degrees of the first coupon report came from the unfixed construction.

## Search

Variables: channel count (7 to 12), split on or off and where, width, depth and helix angle at three places along the axis (barrel, throat, exit, with the ramp positions free), throat liner thickness (0.8 to 1.3 mm), corner fillet (teardrop for larger values), closeout (0.8 to 1.5 mm), R2 (0.382 to 1.2 r_t), and the roof shape (gable or the teammate's leaning parallelogram). For each design a roof table is fitted: the roof overhang limit along the axis is raised until every down-facing face of the real channel is at least 45 degrees. The 1-D march then runs with those roofs, at the worst sourced roof roughness (Kasperovich LSM unoptimised, 57.7 µm on the 135 degree faces, the as-printed curve elsewhere).

Feasible means: smallest down-facing angle at least 44.5 degrees (45 with 0.5 degrees of mesh tolerance), liner at least 0.8 mm and rib at least 0.8 mm (3 µm tolerance), closeout at least 0.8 mm, no fold of the channel, hot wall at most 1255 K in the 1-D march and in the established 2-D cell (1255 K is the end of the IN718 property tables, which is also where the structures screen stops), fuel spare at least 0.5 bar at the worst sourced roughness, structures screen passed with proof and burst margins at least 1. Objective: hot-wall margin, then simplicity (a count of features that vary or differ from the design, in `channels.complexity`).

Runs: 1600 Latin-hypercube designs with a quick check, then differential evolution from the best, ten times. The first five used the tangent construction (the first pass) and are superseded. Runs 6 and 7 used the wall construction on a 0.1 mm grid and are superseded (a grid of 0.1 mm overstated the rib of one candidate, 0.96 mm against 0.75 mm at 0.05 mm). Runs 8 to 10 use the wall construction, a 0.05 mm grid, R2 = 1.0 r_t, and the established 2-D cell as a second hot-wall constraint (run 10 refined the barrel width, depth, helix and the ramp positions of the best run 8 design, then a grid over barrel width, depth and helix picked the set above).

Results in the wall construction:

- With R2 = 0.382 r_t no gable roof clears 45 degrees at the throat arc. With the roof fitted up to 70 degrees the best is 24 degrees at 1.5 mm depth and 36 degrees at 1.0 mm depth, with the helix at 45 or 60 degrees.
- R2 helps. Fitted roofs give 40 degrees at 0.6 r_t, 43.1 at 0.8, 44.2 at 0.9 and 44.7 at 1.0 r_t, which clears the check.
- The leaning parallelogram does not survive: its lean is about a pitch long at 1.5 mm depth, the ribs collapse to 0.01 to 0.2 mm and the surfaces fold.
- The feasible designs form one family: 8 channels in the throat region, throat liner 0.80 mm, 1.5 mm deep and 1.5 mm wide at the throat (both at their lower bounds), helix 59 to 70 degrees, roofs raised to about 60 degrees over the arc. With 9 channels the rib is 0.53 mm at best; 10 and 11 are worse.
- The rib is the binding print limit, so the 2-D hot-wall limit and the rib limit pull against each other: a wider channel at the barrel cools better and thins the rib.

## Recommended set (proposed) and the minimal change

Two sets on the contraction 7 chamber with R2 = 1.0 r_t and the 19 Dec gas side (`e5_280_cfd_B.csv`), side by side with the 280 design. Neither is adopted. The refit set is `configs/e5_channels_opt.yaml` (0.2 mm fillet, refit 19 Dec on the request, so one fillet size runs through the part and the test coupons cover it; the 0.30 mm set it replaces is kept in `data/e5/channel_opt/finalists/e5_channels_opt_fillet0297.*`). The minimal change is `configs/e5_minimal_r2.yaml`: the 280 design's own channels (9 to 18, same widths, depths, liner, helix) on the R2 = 1.0 contour, with only the roof table refitted.

| | Design (280, R2 0.382) | Minimal change (R2 1.0) | Refit set (R2 1.0) |
|---|---|---|---|
| Channels at the throat / barrel | 9 / 18 | 9 / 18 | 8 / 16, split at -23.2 mm (-2.84 r_t) |
| Width, normal to the flow (barrel / throat / exit) | 1.5 mm | 1.5 mm | 1.93 / 1.50 / 2.16 mm |
| Depth (barrel / throat / exit) | 3 / 1.5 / 3 mm | 3 / 1.5 / 3 mm | 2.89 / 1.51 / 2.91 mm |
| Helix angle (barrel / throat / exit) | 65° | 65° | 63.7° / 63.8° / 66.5° |
| Throat liner, closeout, corner fillet | 0.8, 1.0, 0.2 mm | 0.8, 1.0, 0.2 mm | 0.80, 1.19, 0.20 mm |
| Roof angle | 45° (slope-following) | fitted, 47° to 63° | fitted, 45° to 63° |
| Smallest down-facing angle (wall construction) | 17° | 44.6° (roofs fitted to 44.8°, not converged) | 44.6° (coupon meshes 46.2° chamber, 45.2° throat) |
| Rib (printed shape) | 0.47 mm | **0.43 mm at x = +0.1 to +12 mm**; 0.82 mm upstream | 0.838 mm |
| Liner at the edge / closeout | 0.80 / 0.9 mm | 0.800 / 0.99 mm | 0.800 / 1.18 mm |
| Print check passes | no | **no (rib)** | yes |
| 1-D hot wall, peak | 1204 K (injector end) | 1205 K (injector end) | 1224 K (injector end); 1201 K at x = -4.4 mm |
| 1-D margin to 1255 K | 51 K | 50 K | 31 K |
| Established 2-D cell, maximum (x) | 1227 K (-4.9 mm) | 1230 K (+20.5 mm); 1226 K at -4.4 mm | 1254.5 K (-9.3 mm); 1249 K at +20.5 mm |
| Established cell margin | 28 K | 25 K | 0.5 K |
| Established cell at the injector face (x = -188.6 mm) | 1212 K | 1212 K | 1239.5 K |
| Real-outline cell, maximum (sensitivity) | 1261 K (-4.9 mm) | 1264 K (-4.4 mm) | 1306 K (-9.3 mm) |
| Jacket dp, fuel spare, as-printed roughness | 9.50 bar, 5.34 bar | 9.73 bar, 5.10 bar | 7.51 bar, 7.33 bar |
| Jacket dp, fuel spare, worst sourced roughness | 18.8 bar, -3.97 bar | 18.25 bar, -3.41 bar | 13.89 bar, 0.95 bar |
| Sea-level Isp, delivered (sim, c* 0.94) | 254.95 s | 254.945 s | 254.983 s |
| Structures screen: proof, burst margin | passes | 2.2, 1.22 | 2.8, 1.65 |
| Split (8 to 16 or 9 to 18), share of down-facing area under 35° / 25°, 3-D mesh screen | 1.4 % / 0.5 % | 1.9 % / 1.0 % | 3.3 % / 1.9 % |

The sim's Isp does not see R2. The 2-D Euler solver (fine grid, 280 nozzle) gives 1987.65 N of ambient thrust at R2 = 0.382 and 1987.25 N at 1.0 r_t: 0.02 %, about 0.05 s for both sets (confirmed with `tools/e5_r2_isp_280.py`). The viscous RANS on the two throat curves gives a cost of 0.09 s for R2 1.0 (0.06 s inviscid); with one mesh per case the size under 0.1 s is established and the sign is not. R2 = 1.0 r_t is decided. The two sets differ by 0.04 s in the sim, from the jacket dp and the heat pickup.

### Minimal change: it does not print

The roof table of the 280 channels was fitted to clear 44.8° over the 3.1 mm throat arc. The roofs reach 63° over the arc and the fit does not converge: the smallest angle is 44.5 to 44.6° at x = +0.1 mm and the rib there is 0.431 mm, 0.37 mm short of 0.8 mm. The rib narrows because the gable apex fills the channel. Dropping the angle target buys little rib: at 40° the rib is 0.61 mm (smallest angle 39.7°), at 35° and 30° it is 0.73 mm (34.8° and 34.1°). So with 9 channels of 1.5 mm and a 1.5 mm throat depth, 45° at the throat arc costs 0.37 mm of rib, and 0.8 mm of rib costs about 10° of overhang at the arc. Everywhere else the minimal set prints: rib 1.03 mm in the barrel, 0.82 mm over x = -10 to 0 mm, 1.9 mm downstream. It runs cooler than the refit set (established cell 25 K of margin) and the spare at the worst sourced roughness is negative (-3.4 bar), as it is for the design (-4.0 bar). `data/e5/channel_opt/finalists/e5_minimal_r2.json` holds the fit.

### Refit set

It meets the 1-D and established 2-D limits everywhere, including the injector-face rows and the nozzle to x = +57 mm, and the print check on the printed shape. It does not meet the real-outline cell, which is reported as a sensitivity (next section). The rib (0.838 mm against 0.8 mm), the liner at the channel edge (0.800 mm) and the smallest roof angle (44.6° against the check's 44.5°) are at their limits. The established cell has 0.5 K of margin at x = -9.3 mm (1254.5 K) and 6 K at x = +20.5 mm. The 0.95 bar fuel spare at the worst sourced roughness is small. The margins are thinner than for the 0.30 mm fillet set that this replaces (4 K at x = -9.3 mm); the smaller fillet costs 3.5 K there.

Checks run on it: exact IPA properties (the search uses the table; the peak moves 0.04 K), the sim's 49 hand calculations (all line up), the print check at 0.05 mm, the three hot-wall models, the structures screen, and the three-fires cyclic screen (`tools/e5_three_fires.py`, case as written; `data/e5/e5_three_fires_f02d.csv`). At the throat the hot-face peak is 1284 K, creep damage 0.0093 and fatigue damage 0.070 (hold) and 0.088 (pess), all verdicts yes (the 280 design on the same gas side: 1294 K, 0.0100, 0.070 and 0.086). At the injector end the hot-face peak is 1275 K (design: 1244 K), creep damage 0.0090 and the fatigue damage 0.091 (hold) and 0.107 (pess); the verdicts are yes except the pessimistic bracket's fatigue, which reads "cannot say" because the damage is above 0.1 (the design: 0.0585 and 0.066, yes). The earlier 0.30 mm set had the same pattern (1267 K, 0.091 and "cannot say"; an earlier version of this page said all verdicts yes, which was wrong for that bracket). The minimal change was not run through the three-fires screen. Split coupon: `cad/print_coupons/e5opt_split_section_*` (read back as closed solids). Coupons: `cad/print_coupons/opt_e5_channels_*` (chamber section x = -186 to -166 mm, 16 channels, mesh minimum 46.2°; throat section x = -19.3 to +20 mm, 8 channels, mesh minimum 45.2°); the previous set's coupons are in `cad/print_coupons/_prev_fillet0297/`.

## The outline cell is a sensitivity

Decision of 19 Dec (Ethan): the outline cell is reported with its residuals, not a hard limit. The hard limits are the 1-D peak and the established cell, both at or below 1255 K everywhere with no exemption for the mesh-dependent first 4 mm at the injector face. The residuals against the CFD: with BSEP's h_c the outline cell is +73 to +91 K above the CFD peak; with the CFD's h_c it is -3 to -6 K at the peak and +31 to +34 K over x = -8 to -2 mm. They are not netted out. If the conjugate CFD of the 280 design with R2 = 1.0 puts the real design over 1255 K, that is a hard fail whatever the cells say.

With the outline cell at or below 1255 K as a constraint, the search found no design. The best printable designs reach -49 K on it (the 280 design: -6 K). The outline cell excess over the established cell is 50 to 60 K for the 8-channel sets against 34 K for the 9-channel design, because the 8-channel ribs are wider (1.6 to 2.9 mm against 1.2 to 1.8 mm). Nine channels do not print in the cases tried: the rib on the printed shape was 0.53 to 0.55 mm for R2 of 1.0, 1.2, 1.5 and 2.0 r_t, barrel width 1.5 to 1.7 mm and throat helix 55 and 64 degrees (a handful of designs, not a search). The fillet is the other lever (+13 K for 0.2 mm on the design); the search space already allows 0.2 mm. So under the outline cell a printable throat and the 280 design's own cooling cannot both hold; the choice is the limit basis (below), not the channel set.

The cfd_B gas table moved the binding station. With the earlier table the set was limited at x = -9.3 mm (ramp from the barrel to the throat section) with 5 K; with cfd_B the injector end is hotter (1202 K for the design, 1224 K for the set in 1-D) and the set was 9.5 K over the established limit there until the barrel width, depth and helix were re-optimised. With the 0.2 mm fillet the ramp station (x = -9.3 mm, margin 0.5 K) binds the established cell and the injector end binds the 1-D peak (31 K) and the injector-face rows (15.5 K); the nozzle at x = +20.5 mm, where the wall changes from finished to as-printed roughness, is next (6 K). The first 4 mm at the injector face carry a CFD value that the CFD flags as mesh-dependent.

## Hot-wall models

The hot wall is judged on three models at the same stations (`tools/e5_three_model.py`):

1. The 1-D march, peak at or below 1255 K.
2. The established 2-D wall cell (`tools/e5_roughness_study.py wall2d`, `verify_wall2d.solve_cell`): a half cell with a rectangular channel of width w and depth h, the 1.0 mm cooled closeout, h_c and the bulk temperature taken from the march at the station. This is how the design has been judged.
3. The real-outline cell (`tools/e5_channel_2d.py`): the same boundary conditions on a full pitch with the printed outline, gable roof apex and fillets, triangle mesh of 0.04 mm.

With a plain rectangle the outline cell reproduces the established cell exactly (design: 1221, 1227, 1226, 1224 and 1219 K at x = -9.9, -4.9, -3.2, -1.6 and 0.1 mm), so the two differ only by the outline. On the 280 design at x = -4.9 mm the gable gives +21 K and the 0.2 mm fillets a further +13 K.

The 280 design on all three, with the 19 Dec gas side (`e5_280_cfd_B.csv`; `data/e5/channel_opt/three_model/design280.csv`), K:

| x (mm) | 1-D | Established 2-D | Outline 2-D |
|---|---|---|---|
| -187 (injector end) | 1202 | 1210 | 1261 |
| -150 | 1087 | 1093 | 1139 |
| -9.8 | 1179 | 1221 | 1252 |
| -4.9 | 1197 | 1227 | 1261 |
| -3.2 | 1198 | 1226 | 1261 |
| 0.1 | 1193 | 1219 | 1253 |
| 3.4 | 1155 | 1192 | 1216 |

The design is 6 K over 1255 K on the outline cell, at the injector end and at x = -4.9 mm.

### The outline cell against the Windows conjugate CFD

`tools/e5_cell_benchmark.py` runs both cells at 18 stations of the CFD of the 65 degree, 9-channel channel with a 38.72 degree gable and 0.2 mm fillets (`data/verification/coolant_cht_final`: split65_2p3x fine and split65_jpl_silica30 coarse; results in `cell_benchmark.csv` and `cell_benchmark_rect.csv`). The hot face is the CFD's: q = h_g_eff(x) (T_drive - T_wall) with the frozen BSEP h_g_eff and T_drive 2772.7 K, IN718 conductivity of the pack, liner 0.8 mm, closeout 1.0 mm, channel height from the frozen predictions. The coolant side is applied three ways, h_c uniform on the channel faces: BSEP's own h_c and T_b, the CFD's floor-basis h_c and T_b, and the CFD's wetted-mean h_c and T_b. Nothing is tuned. Cell minus CFD hot-face maximum, K (2p3x / silica30):

| Coolant side | Cell | At the CFD peak (x = 0) | x = -8 to -2 mm, mean | Whole window, mean |
|---|---|---|---|---|
| BSEP h_c, T_b | outline | +91 / +73 | +124 / +112 | +109 / +102 |
| BSEP h_c, T_b | rectangle | +60 / +38 | +91 / +77 | +75 / +63 |
| CFD floor-basis h_c | outline | +20 / +24 | +46 / +57 | +40 / +54 |
| CFD floor-basis h_c | rectangle | -13 / -11 | +12 / +20 | +5 / +15 |
| CFD wetted h_c | outline | -4 / -6 | +31 / +34 | +25 / +27 |
| CFD wetted h_c | rectangle | -38 / -43 | -3 / -3 | -11 / -13 |

The CFD peak is 1061 K (2p3x) and 1173 K (silica30), at x = 0 to 1 mm. Findings:

- BSEP's h_c at x = -4 is 0.45 (2p3x) and 0.53 (silica30) of the CFD's wetted h_c, and 0.54 and 0.65 of its floor-basis value. Most of the 60 to 120 K by which the cells overshoot the CFD with BSEP's coolant side comes from there.
- With the CFD's wetted h_c the outline cell matches the CFD peak within 6 K. The rectangle falls 38 to 43 K short of it.
- On the convergent side (x = -8 to -2 mm) the rectangle matches the CFD within 3 K with the CFD's wetted h_c, and the outline cell is 31 to 34 K above it.
- Neither cell is biased the same way everywhere. The CFD has a local rise of 25 to 35 K at x = 0 to 1 mm that neither cell shows on the convergent side; I did not separate whether it is flow or geometry.
- The result depends on the h_c basis. The wetted-mean value is the only one that is consistent with a uniform coefficient on all faces; with the floor-basis value both cells run hotter than the CFD.

The outline value is therefore kept as computed, not corrected. It is a limit on top of the other two with the stated residuals: against the CFD's coolant side it is within 6 K at the peak and 30 K high on the convergent side; with BSEP's coolant side it is 70 to 90 K above the CFD at the peak.

### The cells against the conjugate CFD of the 280 design on R2 1.0

The Windows CFD of `e5_60bar_2kN_design_280_r2.yaml` (coarse mesh, silica 30 µm inside h_g_eff, 9 channels, 65°, w 1.5 mm; external-benchmark-checks section 18, `tools/cht280_compare.py`) has exactly the minimal change's channels except the roofs: the CFD's gable facets are the design's slope-following ones, and the minimal set's roofs are refitted (outline cell 1264 K on its own roofs, 1261 K on the design's). `tools/e5_cell_benchmark_280.py` runs both cells with the CFD's inputs (h_g_eff, T_drive, k(T), depth, the design's own outline), held out, nothing tuned, at x = -10, -4.9, -3.2, -1.6 and 0 mm (`data/verification/coolant_cht_280/cell_benchmark_280.csv`, `cell_benchmark_280_rect.csv`). The CFD peak hot face is 1166.7 K at x = -9.0 mm (1-D march 1197.6 K at -3.69 mm); the 1 mm bin maxima at the five stations are 1151 to 1166 K. Cell minus CFD, K, over the five stations (range; the hot-face maximum, the point under the floor centre, the point under the rib centre; floor and rib centre of the cell are taken at the channel's floor midpoint and the cell edge):

| Coolant side | Cell | Hot-face maximum | Under floor centre | Under rib centre |
|---|---|---|---|---|
| BSEP h_c, T_b (24 600 W/m2K at x = -4.9) | outline | +86 to +105 | +81 to +99 | +82 to +99 |
| BSEP h_c, T_b | rectangle | +54 to +70 | +62 to +79 | +58 to +72 |
| CFD floor-basis h_c (33 000 to 35 000) | outline | +52 to +56 | +33 to +40 | +43 to +50 |
| CFD floor-basis h_c | rectangle | +16 to +22 | +14 to +21 | +18 to +25 |
| CFD wetted h_c (42 000 to 43 500) | outline | +26 to +33 | +2 to +8 | +19 to +23 |
| CFD wetted h_c | rectangle | -8 to -5 | -16 to -11 | -7 to -3 |

BSEP's h_c is 0.56 to 0.61 of the CFD's wetted value at these stations, the same ratio as in the earlier benchmark (0.45 to 0.65). With the CFD's wetted h_c the outline cell reads 2 to 8 K above the CFD under the floor centre and 19 to 23 K above under the rib centre; its hot-face maximum is +26 to +33 K. The rib-to-floor spread of the hot face is 21 to 46 K in the outline cell and 9 to 27 K in the CFD, so the outline cell puts more of its excess on the rib side. The rectangle is 3 to 7 K under the CFD at the rib centre and 11 to 16 K under at the floor centre. So the outline cell's excess is the coolant side (BSEP's h_c about 0.4 under the CFD's), as the earlier benchmark found, and on this design it holds at all five stations. The sensitivity decision stands. The CFD is 56 to 91 K under both cells with BSEP's h_c, so 1255 K on the outline cell is conservative by about that much for the minimal change, and by whatever the same ratio gives for the refit set; I do not subtract it. It is one coarse mesh of one geometry.

## The split, 3-D

`tools/e5_split_check.py` builds the split as `tools/print_split.py` does (the split study's shape in an unrolled frame, warped onto the contour, helix held at its value at the split, fillet from the config) and reads the down-facing triangles of the mesh (build direction +x, edge 0.1 mm). The window is 12 mm upstream to 8 mm downstream of the split. Mesh triangle angles at creases read a few degrees either way and a 0.2 mm fillet is two mesh edges wide, so this is a screen of the share of area, and the shares are not resolved better than about a factor of 1.5. The check on the 280 design (1.4 % under 35°) agrees with the 1.5 % of the exact figure in `cad/print_coupons/README.md`. Results in `data/e5/channel_opt/split_check/summary.json`.

| Share of the down-facing area in the window | Design (280) | Minimal change | Refit set (0.2 mm) | Earlier set (0.30 mm) |
|---|---|---|---|---|
| Split | 9 to 18, x = -29.6 mm | 9 to 18, x = -29.6 mm | 8 to 16, x = -23.2 mm | 8 to 16, x = -23.9 mm |
| Under 45° | 23 % (the unfitted roofs) | 2.8 % | 4.4 % | 3.7 % |
| Under 35° | 1.4 % | 1.9 % | 3.3 % | 2.3 % |
| Under 25° | 0.5 % | 1.0 % | 1.9 % | 1.1 % |
| Under 20° | 0.2 % | 0.45 % | 0.5 % | 0.16 % |
| Angle at the lowest 1 % of area | 31° | 25° | 21° | 25° |

The faces under 35° are the fillets where each roof gable meets the closeout on the cone downstream of the split: both faces they join point down and lean opposite ways, so the fillet's middle points more nearly straight down than either. Last turn's note said the fillet angle does not depend on radius and the area does, so a 0.2 mm fillet would bring the 8 to 16 set back to the design's level. The refit does not show that: with 0.2 mm the share under 35° is 3.3 %, against 2.3 % with 0.30 mm. The mesh cannot separate the fillet radius from the other geometry that differs between the sets (channel width and depth, helix, closeout, where the split sits on the contour). The comparison that holds is the one against the exact analytic figures of the split study (`tools/e5_channel_split.py print_angles`): 18.9° (c5) and 22.7° (c7) in the 0.2 mm roof-to-closeout fillets, about 1.5 % of the down-facing area, and 38° at the nose of the dividing wall. The 8 to 16 set was not run through `print_angles`. The upstream part of the window (barrel) has no region under 45° apart from mesher noise.

## What it costs

The channels that print cost hot-wall margin. The refit set's throat peak is nearly unchanged in 1-D (1198 K to 1201 K at the same station); at the injector end it rises from 1202 K to 1224 K. In the established 2-D cell the margin falls from 28 K to 0.5 K, and in the real-outline cell from -6 K to -51 K. The 2-D excess over the 1-D value is larger with the set (50 to 75 K in the throat region, against 28 to 44 K for the design); its ribs are 1.6 to 2.1 mm against 1.2 to 1.8 mm for the design. About 0.05 s of Isp goes to the larger R2. This is the price of printing the throat at 45° without support. The 0.5 K is thin: the cells take the 1-D h_c and bulk temperature, and the barrel and ramp heat is UNVALIDATED, so any error in either takes it away. Against the CFD's own coolant side (see the benchmark above) BSEP's h_c is 0.45 to 0.65 times the CFD's, which would put both cells well under the CFD-based values; that is not used as margin here. The minimal change keeps 25 K of established-cell margin and 50 K in 1-D, and fails the rib limit by 0.37 mm.

## Limits of this work

- Split. The 3-D check of the channel search skips 1.5 mm either side of the split; the split is checked separately (mesh screen above), and the exact angles of the 8 to 16 split are not computed.
- 2-D margin. The established cell leaves 0.5 K. The outline cell puts both the design (1261 K) and the set (1306 K) above 1255 K. The outline cell at x = +0.1 to +0.6 mm did not finish for this contour (the mesh step stalls); the three-model table of the set skips those stations, and the established cell at 0.6 mm is 1229 K for an earlier set.
- Stations of the established cell in the search. The search ran the established cell at 18 stations up to x = +10 mm; the first refit candidates were 1294 K at x = +20.5 mm, where the roughness steps from finished to as-printed (finished_to 0.02 m), and had passed. The station list now reaches +25 mm (`X2D_MM` in `bsep_sim/optimise/channels.py`) and the final set was checked on the established cell at 27 stations from the injector face to x = +55 mm (`data/e5/channel_opt/three_model/set_f02_established.log`; the 0.30 mm set: 1244 K at +20.5 mm). The outline cell runs at the five hottest stations only.
- Build method. The tangent construction of the same set has a rib of 0.54 mm, so the set depends on the printed channel being the wall construction. That is what the fixed coupon and the floor-curvature check show.
- Roughness. The roughness at 135 degrees is a sourced upper value, not a measurement; the positive spare holds with it.
- Barrel heat on the 280 chamber is the contraction 5 CFD carried by position and is UNVALIDATED (docs/e5/survival-60bar.md). The set is throat-limited, so this changes the barrel margin and leaves the choice as it is.
- Conjugate CFD. The in-app conjugate solver was not available for a check of the finalist.
- Simplicity. The search found only sets with varying helix, width and depth; a constant-helix constrained search was not run.
- Reproducibility. The pool workers of the search use the module defaults (worst roughness, wall construction) and ignore the command-line switches `--ra` and `--frames`; the runs above used those defaults.

## Reproduce

```bash
python tools/e5_channel_opt.py sample --tag run1 --n 1600 --workers 4
python tools/e5_channel_opt.py full --tag run1
python tools/e5_channel_opt.py refine --base configs/e5_60bar_2kN_design_280.yaml --tag run8 --shapes gable --fix r2=1.0
python tools/e5_channel_finalist.py --base configs/e5_60bar_2kN_design_280.yaml --design design.json --out e5_channels_opt --target 44.6
python tools/e5_split_check.py configs/e5_channels_opt.yaml -36 -16
python tools/print_opt_coupons.py configs/e5_channels_opt.yaml opt chamber,throat
```
