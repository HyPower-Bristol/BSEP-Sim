# Channel overhang test prints

Rings cut from E5 with its real cooling channels, for test prints of how the channel roofs handle overhang. Every coupon
comes as a full ring and a half ring (`_full_`, `_half_`), each at 1:1 and 2:1 (twice the size, for a 0.4 mm FDM nozzle).
Every file is checked as a slicer reads it: the written STL is loaded back, coincident points merged, and must be one
closed solid with its faces wound outward (`write_checked` in `tools/print_coupons.py`; the generators stop otherwise).

**Superseded: the split-section OBJ and STL files and the throat half rings sent before 18 Dec, late evening.** They did
not read back as closed solids. In the splits, the mesher had pinched the narrow corner where each roof gable meets
the closeout, so two surfaces touched along short edges (33 on contraction 5, 15 on contraction 7). The shape is open
channel at every one of those points, so the metal is now pulled back 2 µm there and the channel stays connected. The
throat half ring had two triangles that collapse when STL rounds to single precision; they are now dropped. The splits
now come as STL only.

**Superseded: `e5_throat_section_*` files from before the evening of 18 Dec.** Their liner was 0.53 mm at the throat
(x = -1.3 to +0.8 mm) and 0.775 mm over the convergent, against the 0.8 mm minimum. The generator stepped across each
channel along a straight line on the wall's tangent, which cuts into the wall on the 3.1 mm throat arc. It now follows
the curved wall. Delete the old copies; the current files have a 0.796 mm minimum.

**Print them standing up, as they come: flat face on the bed, no supports.** The bed face is the injector side; E5 is
printed nozzle up. The channels are 65° helices, so a plain channel wall would face down at about 25° from horizontal.
The roof shapes are what's being tested. The half ring prints faster, and its cut face shows every channel's section.

All coupons have the left-handed helix the CFD used: the channel angle decreases going up the engine. Mirroring does not
change any overhang.

## 1. The channels we've simulated and CFD'd (contraction 5)

| File | Size, 1:1 full ring | What it is | Made from | Smallest liner |
|---|---|---|---|---|
| `e5_chamber_section` | Ø46.3 × 20 mm | Chamber at the injector end: 18 channels, gable roofs (45° rule) | Design config, `tools/print_coupons.py` | 0.797 mm |
| `e5_throat_section` | Ø40.6 × 40 mm | x = -20 to +20 mm around the throat: 9 channels, roofs following the wall slope, 1.5 mm deep at the throat | Design config, `tools/print_coupons.py` | 0.796 mm |
| `cfd_cht_window` | Ø41.6 × 38.75 mm | The exact channel the conjugate CFD meshed, x = -20 to +18.75 mm: 9 channels, fixed 38.7° gable | The CFD's own geometry export, `tools/print_cfd_exact.py` | 0.787 mm |
| `e5_split_section` | Ø46.3 × 21.5 mm | x = -34 to -14 mm: 18 channels below, each pair joining into one at x = -23.8 mm, 9 above | Design config and the split study's shape, `tools/print_split.py` | 0.798 mm |

Smallest liner: the shortest distance from the hot wall to any channel surface, measured on the 1:1 full-ring mesh with
`tools/e5_channel_floor.py` (6000 points on the bore; for the splits, between 1 and 19 mm above the bed, since the tool
also counts the coupon's end faces). The half rings are cut from the same rings. The design value is 0.800 mm. The 3 to
4 µm shortfall is the mesh's flat facets between layers, where the helix turns; halving the throat's layer height moved
its reading from 0.793 to 0.797 mm, so the throat is now built from 0.1 mm layers. `cfd_cht_window` reads 0.787 mm
because it copies the CFD's exported outlines exactly; that is the CFD's geometry, not a fault in the coupon.

The design config is `configs/e5_60bar_2kN_design.yaml`; the cooling march, structures and 3-D wall use the same
channels. The split uses the shape analysed in `docs/e5/channel-split.md` (`tools/e5_channel_split.py`).

`cfd_cht_window` is built straight from the CFD's exported channel outlines on 156 planes
(`data/verification/coolant_cht_final/geometry/`), not rebuilt by us. Sliced at x = -10, -3, 0 and +10 mm, its channel
areas match the CFD's within 0.2 % (`compare_cfd_vs_stl.png`).

The shared definition:
- channel 1.5 mm wide normal to the channel (area-preserving gable), 3.0 mm deep;
- depth narrowing to 1.5 mm through the throat (x = -22 to -12 mm, and back over +3 to +13 mm);
- liner 0.8 mm and closeout 1.0 mm along the wall normal;
- 0.2 mm radius on the four corners (floor and closeout), none on the roof apex;
- helix 65° to the generatrix at the liner's coolant face, constant pitch.

**Overhangs** (steepest down-facing channel face, from horizontal):

| Coupon | Smallest | Typical | Where the small ones are |
|---|---|---|---|
| Chamber section | 42.8° | 45° | Outer side of each roof facet. A constant-pitch helix is steeper there (68° at the closeout against 65° at the liner), so the facets sit 2° under the 45° rule |
| Throat section | 15.4° | 48° | x = 0 to +0.4 mm, just past the throat, on the upper facet of each roof gable near the closeout (about 3 mm² of face under 20°, 11 mm² under 25°, over all 9 channels). The 3.1 mm wall radius there is smaller than the channel's 2.3 mm reach from the hot wall plus the roof's spread across the wall, so the channel's outer part is squeezed toward the radial direction, which is horizontal as printed. The sim's roof check uses the local wall slope only and does not see it. The earlier 24.6° came from the superseded files, whose channels did not follow the curved wall |
| CFD window | 15.2° | 48° | Over the convergent and divergent. A fixed 38.7° gable suits the straight barrel only; on sloped walls it leaves shallow roofs. That is why the design moved to roofs that follow the slope |
| Split section | 18.9° in the closeout corner fillets on the cone; 38° at the nose; 44.7–46.3° on the lower branch's roof through the bend | 45° | The 0.2 mm fillet where each roof gable meets the closeout, downstream of the split. Both faces it joins point down, leaning opposite ways, so the fillet's middle points more nearly straight down than either. That is all of the surface under 35°, 1.5 % of the down-facing area. In the barrel nothing is under 42.5°; the nose is the split study's value |

The chamber, throat and CFD figures are measured on the meshes. The split figures are computed exactly from the shape
(points on its surface, normals from its gradient, crease lines left out), because its mesh comes from a level-set mesher
whose small facets read a few degrees either way at creases. Its geometry is within 5 µm of the shape.

At the throat the closeout's outer surface lies 3.3 mm from the gas wall, more than the 3.1 mm throat radius, so the
offset folds over itself. The coupons take the outer envelope there; the real part's CAD needs the same treatment.

## 2. Experiment: roof shape ladder

`roof_ladder`, Ø46.3 × 20 mm: the chamber section with 16 channels in four groups of four, one roof shape per group.
Notches on the outside mark the group:

| Notches | Roof | Smallest down-facing angle | Gable apex | Channel floor |
|---|---|---|---|---|
| 1 | plain side wall (no gable) | 22.1° | none | 1.50 mm |
| 2 | gable for 35° (the team's stated limit) | 32.9° | 0.71 mm | 1.14 mm |
| 3 | gable for 45° (E5 design) | 42.8° | 1.20 mm | 0.90 mm |
| 4 | gable for 55° | 52.1° | 1.84 mm | 0.58 mm |

## What to look at

- Sag or drips on the roof faces inside each channel: cut a full ring open, look at a half ring's cut face, or hold a
  ring to a light and look down the channels.
- Whether each channel stays open end to end.
- Throat section: x = 0 to +0.4 mm, 20.0 to 20.4 mm above the bed on the 1:1 file, near the closeout side of each roof.
- CFD window: the convergent and divergent, against the throat section printed beside it.
- Split section: the nose (about 9 mm above the bed on the 1:1 file), the lower branch's roof just below it, and the
  roof-to-closeout corners above it.
- Ladder: the roof shape at which the sag stops.

PLA on an FDM printer bridges and sags differently from IN718 on the laser printer. Read the trend between shapes and
coupons, not the absolute result, and use the 2:1 files if the 1:1 channels close up on a 0.4 mm nozzle.

Pictures: `e5_chamber_section.png`, `e5_throat_section.png`, `cfd_cht_window.png`, `e5_split_section.png`,
`roof_ladder.png`, `e5c7_chamber_section.png`, `e5c7_throat_section.png` and `e5c7_split_section.png`. Each shows the half ring from its cut face, the section at the bed, and a vertical section through the
axis.

## 3. Contraction 7: the current 280 mm design

Rebuilt on 20 Dec from `configs/e5_60bar_2kN_design_280.yaml` as it stands since 19 Dec: contraction ratio 7, chamber
Ø43.4 mm, cylinder ending at x = -34.4 mm, 16 channels in the barrel joining in pairs into 8 at x = -23.3 mm, downstream
throat curve 1.0 r_t (was 0.382). Channels 1.93 mm wide normal to the channel and 2.89 mm deep in the barrel, 1.5 × 1.5 mm
at the throat; liner 0.8 mm, closeout 1.0 mm, 0.2 mm corner fillets, left-handed 65° helix. The contraction-7 files sent
on 18 Dec were built on the earlier version of this config (18/9 channels, 0.382 r_t) and are superseded. Made with
`tools/print_coupons.py 20 configs/e5_60bar_2kN_design_280.yaml e5c7` and
`tools/print_split.py 0.1 configs/e5_60bar_2kN_design_280.yaml e5c7 -35 -15`; pictures by `tools/render_coupons.py`.

| File | Size, 1:1 full ring | What it is | Smallest liner | Overhang, smallest / typical |
|---|---|---|---|---|
| `e5c7_chamber_section` | Ø53.2 × 20 mm | Chamber at the injector end, 16 channels, 45° gables | 0.797 mm | 43.2° / 46° |
| `e5c7_throat_section` | Ø40.6 × 40 mm | x = -20 to +20 mm, 8 channels, roofs following the wall slope | 0.799 mm | 44.3° / 58° |
| `e5c7_split_section` | Ø53.2 × 21.9 mm | x = -35 to -15 mm: 16 channels below, joining in pairs at x = -23.3 mm (11.7 mm above the bed), 8 above | 0.798 mm | not yet computed exactly from the shape |

With the 1.0 r_t throat curve the throat coupon has no shallow patch (contraction 5's 0.382 r_t gives 15.4°) and the
closeout no longer folds over at the throat. The split still needs the exact overhang check that was run on the contraction-5 split
(its mesh's facets are not reliable at creases); until then read its print, not a number. The split mesh had 135 places
where the mesher pinched the roof-to-closeout corner shut; each was pulled 2 µm apart, and the solid checks as one closed
body with genus 17 (the bore plus two holes per Y channel), so no channel was cut off and no hole opened.

## The team's own Inventor coupons

Two Inventor parts from a teammate, read on the Windows PC without changing them:
- `chamber_coupon_v1`: a 60 mm-bore ring, 25 mm tall, 20 channels. Its channel is a 1.5 × 1.5 mm parallelogram (1.92 mm
  wide normal to the channel) with both side walls leaning 41.5°. The helix is right-handed, and the channels start
  blind 0.28 mm above the bottom face.
- `chamber_contour_v2`: a generic chamber with a 26 mm throat and 20 channels, left-handed, helix 65° in the barrel only.

Neither is E5's geometry. The leaning parallelogram handles the overhang differently from E5's gable, by tilting both
walls. A coupon of it, at E5's size, would be a useful addition to the ladder.

The PicoGK print models in `cad/e5_picogk/out` (13 Dec) are an older design stage and are not these channels.

## Optimised channels (proposed, 19 Dec)

`opt_e5_channels_{chamber,throat}_{full,half}_{1to1,2to1}.stl`, made by `tools/print_opt_coupons.py configs/e5_channels_opt.yaml opt chamber,throat` for the optimised set of
[channel-optimisation.md](../../docs/e5/channel-optimisation.md): 8 channels at the throat, 16 in the barrel, R2 = 1.0 r_t, left-handed like the CFD, watertight. The section is warped onto the wall
(floor at a constant normal offset), as in the fixed `e5_throat_section_*`, with the roof angle fitted along the axis (45 to 63 degrees, 0.2 mm fillet; refit 19 Dec, files regenerated; the 0.30 mm fillet set's files are in `_prev_fillet0297/`). The set holds the established 2-D wall cell (1254.5 K) on the 19 Dec gas side; earlier versions of these files, made for sets that failed it, are replaced.
- Chamber section: x = -186 to -166 mm at the injector end, 16 channels; smallest down-facing face on the mesh 46.2°.
- Throat section: x = -19.3 to +20 mm, 8 channels; smallest down-facing face on the mesh 45.2° (the current design's `e5_throat_section_*` has 15.4° at x = 0 to +0.4 mm). The throat arc is 14 to 15 mm above the bed on the 1:1 file.
  The nozzle has the larger R2 (1.0 r_t), so the contour differs from `e5_throat_section_*` by a flatter arc.
- Split section: `e5opt_split_section_{full,half}_{1to1,2to1}.stl`, made by `tools/print_split.py 0.1 configs/e5_channels_opt.yaml e5opt -34 -14` (x = -34 to -14 mm, 16 channels below the split at x = -23.2 mm, 8 above; Ø53.2 × 21.7 mm full ring at 1:1). Same shape and construction as `e5c7_split_section_*` with the optimised set's width, depth, liner, closeout, 0.2 mm fillet and a single helix of 63.7° (the set's value at the split). All four files were read back as closed solids (watertight, volume; 172 touching vertices moved on the half rings, 356 on the full rings, as the generator does). The 3-D mesh screen puts 3.3 % of the down-facing area in the split window under 35° (design split 1.4 %); the exact angles of this split are not computed, so the coupon is the check.
- Print the new throat section next to `e5_throat_section_*` on the same printer.
- An earlier version of this section (a rigid sweep on the tangent plane, 8 channels, R2 0.382) is superseded: its throat coupon had a 17.7° patch in the part's construction.
