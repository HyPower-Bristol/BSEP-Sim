# Channel floor and the 0.8 mm liner

Status 2026-12-18. Ethan's question: the channel floor is not at the same distance from the axis everywhere across the channel, so is the liner still 0.8 mm? Tools: `tools/e5_channel_floor.py` (measures the geometry), `tools/e5_channel_floor_wall.py` (2-D wall cell), `tools/e5_channel_floor_stress.py` (stress screen). Data: `data/e5/e5_channel_floor_*.csv`.

## Answer

- **The sim, the conjugate CFD mesh, the PicoGK model and the chamber coupons all draw the floor as an arc at constant offset from the hot wall.** Measured across the floor, the liner thickness varies by 0.004 mm or less, where a flat floor would vary by 0.03 to 0.17 mm. Ethan's concern does not apply to any of these.
- **One geometry broke the 0.8 mm minimum: the throat test coupon `e5_throat_section_*.stl`. Fixed 2026-12-18 (see the update below).** Before the fix, around the throat (x = -1.3 to +0.8 mm) its liner is 0.53 mm at the thinnest and about 0.72 mm on average, and 0.775 mm from x = -17 to -1.3 mm. The cause is in `tools/print_coupons.py` `throat_section`: the floor is displaced along the straight tangent of the wall, so it cuts inside the curved wall where the meridian radius is small (3.1 mm at the throat). It was a coupon fault only; no engine model uses it.
- **The 0.8 mm is met by the PicoGK chamber (smallest 0.8013 mm) and nearly met by the CFD export (smallest 0.7937 mm, median 0.7988 mm) and the barrel coupons (0.797 to 0.798 mm).** The shortfalls of 1 to 6 microns on the CFD export are at the resolution of the export (hot-wall radius scatter 1.5 microns, 0.25 mm between planes).
- **Hot-wall temperature does not change for any current geometry.** A floor drawn flat across the channel would move the 1242.8 K peak between -16 and +9 K at the barrel's 0.08 mm sagitta, depending on how it is drawn (table below). The throat coupon fault would not matter for temperature in an engine, since a thinner liner runs cooler.
- **Recommendation:** the floor stays an arc, the offset surface of the hot wall at 0.8 mm along the wall normal. Build it that way in the final CAD (below).

## How the floor is defined in each place

| Place | Floor definition | Floor shape across the channel |
|---|---|---|
| 1-D march (`heat/regen.py` `Channels.section`, `heat_widths`, `_wall_cold_side`) | Liner is a cylindrical shell of uniform thickness `t`, conduction `n ln((r+t)/r)/(2 pi)`. `heat_widths` takes the floor width as `w` minus half the gable apex minus the fillet cut, all normal to the channel | Arc at constant offset |
| 2-D wall cell (`tools/verify_wall2d.py`) | Planar half-pitch strip, floor at `y = t` | Uniform `t` (curvature not represented; the march uses the log factor, about 4 % at the throat) |
| 3-D conduction (`tools/e5_channel_split.py` `solve3d`) | Planar slab in the unrolled frame, floor at `y = wall` | Uniform `t` |
| Stress screen (`structures/chamber_wall.py`) | Clamped-clamped ligament beam of span `ell`, thickness `t` | Uniform `t` |
| Conjugate CFD mesh (Windows' export, `channel_geometry_planes.csv`) | Closed channel loops on axial planes every 0.25 mm, hot radius per plane | Measured: arc, section below |
| Barrel coupons (`print_coupons.py` ring, `roof_ladder`) | Normal-section outline mapped to the horizontal plane at radius `r0 + d`, so the floor `d = 0` sits on the circle `r0` | Arc |
| Throat coupon (`print_coupons.py` `throat_section`) | Floor points are `wall(x_i) + t N - n sin(beta) M`, a straight displacement along the wall tangent `M` | Arc in the circumferential direction, straight in the meridian direction: wrong where the wall curves |
| CFD-window coupon (`print_cfd_exact.py`) | Loft of the exported CFD loops | Arc (copy of the CFD) |
| Split coupon (`print_split.py`) | Level set in an unrolled frame at constant normal depth `d`, warped onto the contour with `d nx`, `d nr` | Arc by construction. The first build (2295 non-manifold edges) could not be measured; the 18 Dec rebuild is measured in the update below |
| PicoGK (`cad/e5_picogk/src/Chamber.cs`, `tools/e5_picogk_params.py`) | Floor at radius `r_floor(z)` for every angle, where `r_floor` is the hot profile offset by 0.8 mm plus 0.005 mm (Euclidean distance to the profile) | Surface of revolution: arc, offset from the hot wall |

## Measured liner thickness

Method: `tools/e5_channel_floor.py`. For each plane the floor is cut out of the channel loop (the lowest run, minus 0.25 mm each end for the 0.2 mm corner fillets). Thickness is measured two ways: radial (floor radius minus hot radius at the same angle) and normal (shortest distance from the floor point to the hot profile in its meridian plane, which is what the 0.8 mm minimum refers to). Edge minus centre is a quadratic fit over the middle 60 % of the floor. STL checks also take the shortest distance from sampled hot-wall points to any channel surface.

| Source | Planes or 0.25 mm slabs | Smallest normal liner | Typical normal liner | Edge minus centre | A flat floor would give |
|---|---|---|---|---|---|
| CFD export, x = -20 to +18.75 mm | 156 | 0.7937 mm (x = +1.25) | 0.800 | -0.0001 mm mean, 0.004 max | 0.022 mm (same width) |
| PicoGK option A chamber STL, z = 30 to 80 mm (throat at 52.8) | 908 | 0.8013 (0.8005 on faces) | 0.813 | +0.001 (voxel scatter up to 0.05) | 0.028 |
| Barrel coupon `e5_chamber_section` | 1227 | 0.7981 | 0.7995 | 0.0000 (0.001 max) | 0.007 |
| `roof_ladder` | 1090 | 0.7972 | 0.7992 | 0.0001 | 0.010 |
| CFD-window coupon | 1316 | 0.7867 | 0.7986 | 0.0000 (0.006 max) | 0.020 |
| Throat coupon, x = -20 to -17 mm | | 0.796 | 0.798 | 0.000 | |
| Throat coupon, x = -17 to -1.3 mm | 562 | 0.775 | 0.787 | within 0.004 | |
| Throat coupon, x = -1.3 to +0.8 mm | 71 | **0.528** (floor faces 0.551) | 0.72 | -0.03 to +0.03 | |
| Throat coupon, x = +1 to +20 mm | 655 | 0.785 at +1 rising to 0.798 | 0.801 | -0.004 to +0.011 | |

The PicoGK model is option A, the unsplit layout; the split design has no CAD yet (to-do item F).

The CFD planes hold a constant radial thickness across the floor to within 0.002 mm, and the radial value follows the wall slope (0.92 mm at x = -20, 0.797 at the throat) so that the normal value stays at 0.799. Figure: left, the throat plane against a flat floor tangent at its centre; right, the smallest normal liner along the engine for three of the sources.

![Floor thickness](img/channel_floor.png)

## Hand calc

The sagitta of a chord of width `c` on a circle of radius `r` is `c^2 / (8 r)`. The circumferential width of a 1.5 mm normal channel at 65 degrees is `c = 1.5 / cos 65 = 3.549 mm`.

| | r (floor) | `c^2/(8 r)` | Measured edge minus centre over the same span |
|---|---|---|---|
| Barrel, injector end | 19.16 mm | 0.082 mm | under 0.004 mm (CFD planes at x = -20, floor 1.9 mm wide: 0.0005) |
| Throat | 9.01 mm | 0.175 mm | under 0.004 mm (CFD x = 0: 0.0001) |

A flat floor would show up as 0.08 and 0.17 mm. The CFD mesh shows at most 0.004 mm, which is the noise of the export. So the mesh floor is an arc.

The same formula in the plane normal to the channel gives a much smaller number in the barrel, because the 65 degree helix shows the wall's circumferential curvature only as `cos^2 65 = 0.18` of `1/r`: `0.18 x 1.5^2 / (8 x 19.16) = 0.0026 mm`. At the throat the meridian curvature (radius `rho = 0.382 r_t = 3.14 mm`, 2.34 mm at the floor) enters with `sin^2 65 = 0.82`: normal curvature `0.82/2.34 - 0.18/9.01 = 0.33 /mm`, sagitta `0.33 x 1.5^2 / 8 = 0.093 mm`. A floor drawn straight in the normal-to-channel plane is therefore good to 3 microns in the barrel and about 0.09 mm off at the throat.

The throat coupon check: a floor point displaced `d = n sin 65` along the wall tangent from an offset point on a circle of radius `rho - t` lies at `sqrt((rho - t)^2 + d^2)` from the centre of curvature, so its liner is `rho - sqrt((rho - t)^2 + d^2)`. With `rho = 3.14 mm`, `t = 0.8 mm`:

| n across the channel (from the roof edge) | 0.5 mm | 1.0 | 1.3 | 1.5 |
|---|---|---|---|---|
| Predicted liner | 0.756 mm | 0.630 | 0.520 | 0.433 |

The floor ends near n = 1.3 mm before the fillet. The measured smallest value over the floor is 0.55 mm and the smallest from the hot wall to any channel surface is 0.53 mm (the fillet reaches further out). The formula and the STL agree to about 0.03 mm. The same mechanism explains the thinner liner (0.775 mm) in the convergent, where the wall meridian has a large radius; there the formula gives a smaller effect that I did not match line by line.

## Effects

### Hot-wall temperature

The 2-D wall cell of `verify_wall2d.py`, widened to a full pitch so the floor can be asymmetric, with the design's gas side (Bartz with the JPL ratio table, radiation, 30 micron deposit), the march's coolant `h_c` and `T_b`, a 1.0 mm cooled closeout. Absolute peaks: 1234.9 K at the injector-end station against 1242.8 K from the 1-D march, and 1224 K at the throat against 1197 K, the same 2-D against 1-D spread the survival page reports. Only differences are used. Scale check: making the whole floor 0.1 mm thicker raises the cell's peak by 24 K at the barrel station, and the 1-D march gives 2.5 K per 0.01 mm over its whole range (1242.8 K at 0.8 mm, 1225.3 K at 0.73 mm), so the cell and the march agree on how much liner thickness matters.

Change in peak hot-wall temperature at the injector-end station (1242.8 K peak), by floor shape and amplitude `s` (mm):

| Floor | s = 0.0026 (normal-plane straight floor, barrel) | s = 0.025 | s = 0.08 (axial-plane flat floor, barrel) | s = 0.17 (axial-plane flat floor, throat) |
|---|---|---|---|---|
| Centre thicker by s, edges 0.8 | +0.2 K | +1.6 | +4.4 | +8.5 |
| Centre thinner by s, edges 0.8 | -0.2 | -1.7 | -6.3 | -15.5 |
| Centre 0.8, edges thinner by s | -0.5 | -4.7 | -16.4 | -36.3 |
| Straight floor tilted across the channel by +/- s | +0.3 | +3.1 | +9.1 | +16.1 |

The throat station gives the same pattern with 1.1 to 1.3 times the amplitude (for example +5.8 K centre thicker, -18.2 K edges thinner and +10.6 K tilted at s = 0.08).

Read: the peak moves with the thick part of the floor, and the thin edge over the rib side runs cooler, because the heat spreads into the rib. For the geometries in use the amplitude is zero, so nothing changes. The tilted floor is the closest of these to the throat coupon, whose floor thins by about 0.24 mm from its roof-side edge to its far edge at the throat (a tilt of about s = 0.12). The s = 0.17 row, slightly larger, reads +16 K at the barrel station and +19 K at the throat at the thick edge, so a thermal test on that coupon would not represent the design. That is a reason to fix the coupon before any coupon thermal test; it is not an engine issue.

### Liner stress from coolant pressure

`tools/e5_channel_floor_stress.py` runs the design's station screen with a uniform liner thickness from 0.9 down to 0.53 mm, holding the hot-wall temperature (conservative; a thinner liner runs cooler).

| Station | dp (MPa) | Ligament bending at the root, t = 0.80 / 0.73 / 0.53 mm | Thermal gradient stress, 0.80 / 0.73 / 0.53 |
|---|---|---|---|
| Throat | 4.3 | 7.6 / 9.1 / 17.3 MPa | 691 / 634 / 464 MPa |
| Coolant inlet (largest dp) | 8.1 | 14.2 / 17.1 / 32.4 MPa | 240 / 220 / 160 MPa |

Bending from pressure grows as `1/t^2` and is 1 to 6 % of the thermal stress at 0.8 mm, rising to 4 % (throat) and 20 % (coolant inlet) at 0.53 mm; the thermal stress falls with `t`. The hot-root von Mises at the throat goes from 2081 MPa at 0.8 mm to 2102 MPa at 0.73 mm (+1 %) and 2177 MPa at 0.53 mm (+5 %). The shakedown ratio at the throat goes from 0.84 (0.8 mm) to 0.88 (0.73 mm) and 1.02 (0.53 mm) with the hot wall held at its 0.8 mm value, and at the injector-end station from 0.92 to 0.97 (0.73 mm). The full march with a uniform thinner liner, which cools the wall, takes the largest shakedown ratio from 0.993 to 0.982 at 0.73 mm. A thin edge at 0.73 mm is not a stress problem. At 0.53 mm the throat reaches a shakedown ratio of 1 if the wall temperature is held, which is another reason to fix the coupon. The yield screen is far from passing at every thickness (safety factor 0.045 to 0.08 at the hottest stations), as it is for the design; the survival page carries the real verdict.

### Printability

- The floor faces radially, so in a nozzle-up print it is a near-vertical wall. Its shape (arc or chord) does not change the overhang angle. The roof angles are covered in [printable channels](printable-channels.md) and [channel split](channel-split.md).
- Printing slices the part into horizontal layers. An arc floor of constant offset from the bore is the same contour as the bore shifted outward: a uniform 0.8 mm strip in every layer, which suits the contour scans. A flat floor makes the strip 0.8 mm thick at one place and 0.08 to 0.17 mm thinner or thicker elsewhere, and any thickness below 0.8 mm breaks Ethan's hard minimum. This is judgement; I have no as-printed liner measurement in the repo.
- Measured against the 0.8 mm minimum: PicoGK 0.8013 mm passes; CFD export 0.7937 mm and barrel coupons 0.797 mm miss by 1 to 6 microns (the nominal offset is 0.8 and the meshes are discretised); the throat coupon misses by 0.27 mm.

## Update after the throat coupon fix (2026-12-18)

The test-print work changed `throat_section` as proposed (wall point at meridian arc `m - n sin(beta)`, offset along the normal there) and rebuilt the coupons. I re-measured with the same tool (`min_liner`, 6000 points on the bore):

| STL | Smallest normal liner (mm) | Edge minus centre |
|---|---|---|
| `e5_throat_section_full_1to1` | 0.7956 (z 1 to 41), floor-face minimum 0.7968 | mean 0.0001, min -0.017, max 0.004 |
| `e5c7_split_section_full_1to1` (z 1 to 19 above the bed) | 0.7977, floor-face minimum 0.7984 | mean 0.002, min -0.008, max 0.015 |

Both agree with the test-print work's figures (throat 0.7956, split 0.7977). The 3 to 4 micron shortfall is facet chord, as for the CFD export. The throat coupon fault is closed. The split coupon is an arc to within 0.015 mm (the largest values are near the nose); the current files are watertight, so the "2295 non-manifold edges" in the open items below applied to an earlier build. For the splits the tool takes `split=config.yaml,x0,x1` (the e5c7 coupon is `split=configs/e5_60bar_2kN_design_280.yaml,-40,-20`), and `--min` should be limited to z 1 to 19 because the coupon's end faces count as channel surfaces within 0.5 mm of the top.

## 280 mm design basis (`configs/e5_60bar_2kN_design_280.yaml`, added 2026-12-18)

The sim defines the floor the same way for this config (same code, liner 0.8 mm, 1.5 mm normal width, 65 degrees), so the arc result carries over. There is no CFD mesh, PicoGK model or coupon for it yet, so nothing there could be measured. What changes:

- Chamber radius 21.72 mm, so a flat floor across the 3.549 mm circumferential width would sag `3.549^2 / (8 x 22.52) = 0.070 mm` (0.082 mm at the 18.4 mm chamber of the 2.9 contraction design). A floor straight in the normal-to-channel plane would be 0.002 mm off in the barrel.
- The throat is unchanged (radius 8.21 mm, meridian radius 3.14 mm downstream), so the throat numbers on this page apply as they are: a flat floor sags 0.175 mm in the axial plane, a floor straight in the normal plane is 0.093 mm off, and the `throat_section` coupon fault (0.53 mm liner) would have carried into any 280 throat coupon built the same way. The throat coupon is the same for contraction 5 and 7, and it is now fixed.
- The march now puts the peak wall (1198.3 K) at the throat, x = -3.2 mm, where the channel is 1.5 mm deep and the rib 1.205 mm. The 2-D cell there reads 1226 K (the same 2-D against 1-D spread as before). Change in the peak by floor shape, at s = 0.08 / 0.17 mm: centre thicker by s +5.8 / +10.6 K; centre thinner by s -7.8 / -19.0 K; edges thinner by s -18.1 / -42.2 K; floor tilted across the channel +10.6 / +18.7 K. These are within 1 K of the 2.9 contraction design's throat rows (the 0.17 mm centre-thicker row differs most: +11.5 K there), as expected for the same throat. With the arc floor the change is zero.
- The injector-end barrel is no longer the peak, so it was not run separately; its sag is smaller than before.

Recommendation 1 to 4 below apply unchanged. Data: `data/e5/e5_channel_floor_wall_e5_60bar_2kN_design_280.csv`.

## Recommendation

1. **Floor definition:** an arc at constant offset from the hot wall. In the CAD it is the offset of the hot-wall surface of revolution by 0.8 mm along the wall normal (the PicoGK `radial_offset` does exactly this), so in each horizontal layer the floor is a circle concentric with the bore. Do not draw the floor as a straight line in the section normal to the channel and sweep it along the helix: that is good to 3 microns in the barrel but 0.09 mm out at the throat, where the wall curves. Sweeping a flat floor between points on the hot wall (a chord) puts 0.08 mm in the barrel and 0.17 mm at the throat.
2. **Keep the design configs, the CFD mesh and PicoGK as they are.** None needs a change; the CFD export is within 6 microns of 0.8 mm. If the next CFD mesh is built from CAD, ask for the same arc floor and a 0.805 mm nominal liner (as PicoGK does: 0.8 mm plus 0.005 mm) so that discretisation cannot push the smallest value under 0.8 mm.
3. **(Done 2026-12-18.) Fix `throat_section` in `tools/print_coupons.py` before the throat coupon is printed.** Take the floor point from the wall at meridian arc position `m - n sin(beta)` (offset by `t` along the normal there) instead of displacing it along the tangent. The test-print work made the change and rebuilt the files; the current `e5_throat_section_*` files measure 0.7956 mm. Files built before 18 Dec 22:00 have the 0.53 mm liner and should not be printed. The CFD-window coupon is a copy of the CFD loops and does not have the fault.
4. **Measure the finished chamber.** Add an acceptance check on the final CAD that fires the same test: the shortest distance from the hot wall to any channel surface, over the whole bore, at least 0.8 mm. `tools/e5_channel_floor.py stl FILE z0 z1 slab [params.json|split] --min` does it for any STL with its axis along z.

## Open

- The first split coupon build (`e5_split_section_*.stl`, 2295 non-manifold edges) could not be measured and was replaced; the rebuilt `e5c7_split_section` measures 0.7977 mm and is an arc to 0.015 mm (update above).
- No hot-wall or channel CFD covers the injector end, where the peak is. This page's temperature changes come from the 2-D cell only.
- The cell is planar; it does not represent the shell curvature of the liner (about 4 % at the throat).
