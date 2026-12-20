# E5 printability: nozzle up, 35° overhang

Status 2026-12-17; section 5 added 2026-12-18. Tool: `tools/printability_check.py` (tests `tests/test_printability.py`). Data and pictures: `data/e5/printability/`, `docs/e5/img/printability/`. All angles are **from horizontal**: 0° is a flat ceiling, 90° a vertical wall. "Below 35°" means a down-facing surface shallower than 35° in the build.

## Answer

- **E5 printed nozzle up copies E1, not E4.** E1 (IN718, fired six times) and E3 (aluminium, not fired) were printed nozzle up with the injector flange on the plate. E4 (IN718, fired four times) is the only nozzle-down engine. [PicoGK build](picogk-build.md) calls nozzle down the E4 heritage. That is correct for E4 and wrong as a general rule.
- **No fired engine proves a channel roof below about 50°.** E1 and E2 have straight 2 x 2 mm channels (vertical walls). E4's 35° spiral gives roofs near 55°. In all three, 1.0 % or less of the down-facing channel area is below 45° (E1 0.6 %, E2 1.0 %, E4 0.8 %), and that is channel-end detail.
- **Fired engines did print shallow surfaces elsewhere.** E4 nozzle down has 4,600 mm² of outside surface at 20-35° and 2,100 mm² below 20°, mostly the injector-flange region (axial -30 to +8 mm, up to 10 mm wide); the as-printed photo shows brace webs on the outside. E1 and E4 have hole crowns 5-7 mm wide. Whether supports were also used is documented only for E1.
- **35° is not proven by anything we have printed. It sits between two literature points.** DLR (Kasperovich 2021, IN718): 1 mm round channels at 22.5° came out 18 % undersize and flattened; at 45° 5 % undersize. Nothing in between. Every rule we hold (the E1 PDR and five other teams' CDRs) is 45°.
- **For IN718 channels 1.5-3 mm across, I call 35° the hard floor; it is not a proven limit.** At the time of writing, [channel split](channel-split.md) proposed a flat roof at 38°, which is an extrapolation of 3° from the floor. The design now has 45° roofs with only the round nose of the split at 38° (section 5). The shapes need coupons with the real roof at 25°, 38° and 45° before the chamber. For ports and short ledges, a pure angle limit is too strict: judge them by width.
- **Nozzle up costs E5 one thing: the A-t roofs.** The teardrop in the old A-t chamber is a nozzle-down shape. Turned over, every roof is back at 25° along the full length of all nine channels (15,400 mm², 59 % of the channel down-facing area). The plain 65° channels are 25° either way. Rings, ports and bores do not change.
- **The checker agrees with the existing `checks.py`.** On E5 option A it finds 14,458 mm² in 10-30° against 14,456; on A-t 705 against 701.

## 1. What the previous engines show

### 1.1 Which were printed, and how

| Engine | Alloy and printer | Orientation | How I know | Fired | Supports |
|---|---|---|---|---|---|
| E1 | IN718, Satellite Applications Catapult MetalFAB1, 40 µm layers (E1 PDR) | **Nozzle up** | STL has a 10 mm base at the injector end (y -10 to 0, radius 111 mm). As-printed photo shows the flange on the plate. PDR: channels extended into the baseplate | AEL 10 Jan 2025, three fires, 4.35 / 4.96 / 5.94 kN, 17.5-23.6 bar. Astron Sep 2025, three fires, one 7 s | PDR: supports keep the manifold under 45°, struts under the thermocouple bosses. Design rule 45° |
| E2 | CP1 aluminium, AMCM at MTC | **Nozzle up** | STL base at injector end. As-printed photo, flange on plate | Once, 1 Jul 2025, 5 s. Burn-through after swarf stayed in the channels | Not known |
| E3 | CP1 aluminium | **Nozzle up** | Photos: flange on the plate, "printed support struts" (`05-Web/EthanSheehan-Portfolio/BSEP-Engine-3/CONTENT.md`) | Not fired. CT scanned | Struts visible |
| E4 | IN718, MTC (CDR) | **Nozzle down** | Drawing 26P0161-14-0005-VT sheet 1: 10 mm depowdering base at the nozzle end with a "Cut Here to Separate" line, flange at the top. STL has the base ring at the nozzle end. Photo shows brace webs on the outside | AEL 29 Oct 2026, four fires, about 17 s main stage, no burn-through. Teardown and CT still to do | "Brace webs left on" (`05-Web/EthanSheehan-Portfolio/BSEP-Engine-4/CONTENT.md`). No support list in the documents |

The E4 drawing never writes a build direction. The base position, the photo and the STL agree, so I take nozzle down as verified. The STL base is 12.5 mm thick, the drawing says 10.

Other teams' CDRs (internal; design rules with no proof of what flew) show nozzle-up printing with every feature at 45° or steeper, flange-down at 45°, and 45° quoted for injectors, with one team printing nozzle down. None gives a lower figure.

### 1.2 What was printed, by surface type

The 35° limit is applied to every down-facing face from the STL, channels separated from the outside by rays along each face normal (method in section 2). Tables show the orientation each engine was **printed** in. "Angle at 1 % of area" ignores tiny slivers. "Widest patch" is the width of the largest hanging strip in plan view.

| Engine, orientation | surface | down-facing area (mm2) | below 35 deg (mm2) | of which in patches 2 mm or wider (mm2) | angle at 1 % of area (deg) | shallowest facet (deg) | widest patch (mm) |
|---|---|---|---|---|---|---|---|
| E1 nozzle up (as printed) | channel roofs and walls | 74540 | 398 | 0 | 52 | 0 | 1.6 |
| E1 nozzle up (as printed) | ring manifolds | 17043 | 2096 | 0 | 12 | 4 | 1.3 |
| E1 nozzle up (as printed) | outside | 54148 | 6230 | 37 | 11 | 0 | 2.8 |
| E1 nozzle up (as printed) | ports, holes | 7695 | 614 | 315 | 0 | 0 | 6.5 |
| E1 nozzle up (as printed) | gas-side wall | 38688 | 1 | 0 | 58 | 32 | 0.0 |
| E2 nozzle up (as printed) | channel roofs and walls | 75445 | 344 | 0 | 46 | 0 | 1.0 |
| E2 nozzle up (as printed) | ring manifolds | 14540 | 1171 | 0 | 11 | 0 | 1.7 |
| E2 nozzle up (as printed) | outside | 44454 | 1081 | 608 | 0 | 0 | 7.5 |
| E2 nozzle up (as printed) | ports, holes | 2905 | 662 | 479 | 0 | 0 | 6.6 |
| E2 nozzle up (as printed) | gas-side wall | 45482 | 0 | 0 | 60 | 31 | 0.0 |
| E3 liner nozzle up (as printed, not fired) | channel roofs and walls | 68608 | 586 | 272 | 42 | 0 | 2.0 |
| E3 liner nozzle up (as printed, not fired) | ring manifolds | 5430 | 39 | 66 | 38 | 5 | 5.1 |
| E3 liner nozzle up (as printed, not fired) | outside | 46133 | 1112 | 597 | 0 | 0 | 7.5 |
| E3 liner nozzle up (as printed, not fired) | ports, holes | 10874 | 701 | 532 | 1 | 0 | 6.5 |
| E3 liner nozzle up (as printed, not fired) | gas-side wall | 38376 | 22 | 0 | 55 | 30 | 0.0 |
| E4 nozzle down (as printed) | channel roofs and walls | 124393 | 542 | 278 | 52 | 0 | 2.1 |
| E4 nozzle down (as printed) | ring manifolds | 113 | 0 | 0 | 49 | 49 | 0.0 |
| E4 nozzle down (as printed) | outside | 89117 | 6702 | 6339 | 0 | 0 | 10.0 |
| E4 nozzle down (as printed) | ports, holes | 30400 | 1482 | 1285 | 0 | 0 | 6.7 |
| E4 nozzle down (as printed) | gas-side wall | 35342 | 4 | 0 | 36 | 31 | 0.0 |

Channel roofs: the three fired engines have none below about 50° that matter. The E4 channel area peaks in the 55-60° bin ([picture](img/printability/hist_E4.png)), which is the 35° spiral. Ring manifolds: the ray test labels almost nothing in E4 as manifold (113 mm²), so I counted by zone instead. The inlet-ring zone (axial -165 to -120 mm, outside the wall) has 10 mm² below 35° nozzle down (flanks 55° or steeper) and 359 mm² turned over, 351 of it flat (0-10°). The outlet-ring zone (axial -60 to -30 mm) has 537 mm² below 35° nozzle down; it also holds thermocouple stubs and isogrid ribs, which I did not separate.

The same engines turned over, for the second histogram:

| Engine, orientation | surface | down-facing area (mm2) | below 35 deg (mm2) | of which in patches 2 mm or wider (mm2) | angle at 1 % of area (deg) | shallowest facet (deg) | widest patch (mm) |
|---|---|---|---|---|---|---|---|
| E1 nozzle down (flipped) | channel roofs and walls | 64495 | 805 | 0 | 23 | 0 | 1.3 |
| E1 nozzle down (flipped) | ring manifolds | 17399 | 3605 | 0 | 0 | 0 | 1.8 |
| E1 nozzle down (flipped) | outside | 100503 | 21364 | 21011 | 0 | 0 | 30.6 |
| E1 nozzle down (flipped) | ports, holes | 4743 | 603 | 297 | 0 | 0 | 5.8 |
| E1 nozzle down (flipped) | gas-side wall | 27418 | 0 | 0 | 49 | 35 | 0.0 |
| E2 nozzle down (flipped) | channel roofs and walls | 107810 | 404 | 0 | 50 | 0 | 1.0 |
| E2 nozzle down (flipped) | ring manifolds | 7307 | 1214 | 0 | 7 | 0 | 1.6 |
| E2 nozzle down (flipped) | outside | 76284 | 4863 | 2995 | 0 | 0 | 10.0 |
| E2 nozzle down (flipped) | ports, holes | 2446 | 501 | 410 | 0 | 0 | 6.1 |
| E2 nozzle down (flipped) | gas-side wall | 40363 | 4 | 0 | 68 | 34 | 0.0 |
| E3 liner nozzle down (flipped) | channel roofs and walls | 66449 | 932 | 185 | 2 | 0 | 2.2 |
| E3 liner nozzle down (flipped) | ring manifolds | 5132 | 64 | 99 | 34 | 1 | 6.3 |
| E3 liner nozzle down (flipped) | outside | 81545 | 15055 | 14644 | 0 | 0 | 59.8 |
| E3 liner nozzle down (flipped) | ports, holes | 11664 | 601 | 315 | 0 | 0 | 6.0 |
| E3 liner nozzle down (flipped) | gas-side wall | 34925 | 6 | 0 | 60 | 31 | 0.4 |
| E4 nozzle up (flipped) | channel roofs and walls | 151290 | 590 | 817 | 49 | 0 | 2.5 |
| E4 nozzle up (flipped) | ring manifolds | 5834 | 0 | 0 | 47 | 47 | 0.0 |
| E4 nozzle up (flipped) | outside | 67289 | 1814 | 1005 | 0 | 0 | 7.0 |
| E4 nozzle up (flipped) | ports, holes | 32054 | 1416 | 605 | 0 | 0 | 6.5 |
| E4 nozzle up (flipped) | gas-side wall | 42242 | 1 | 0 | 44 | 31 | 0.0 |

Both orientations side by side, area by 5° bin (35° dashed). One picture per engine:

![E1](img/printability/hist_E1.png)
![E2](img/printability/hist_E2.png)
![E3 liner](img/printability/hist_E3liner.png)
![E4](img/printability/hist_E4.png)

Full-length maps coloured by angle, per run: `img/printability/E<n>_nozzle_up.png`, `E<n>_nozzle_down.png`. Patch lists with positions: `data/e5/printability/*_patches.csv`.

How to read the widths:

- **For near-flat faces (0-15°) the width is the bridge a layer must cross.** Hole crowns of 5-7 mm exist on E1 and E4 (thermocouple and port bores). They fired. I do not know how they were supported.
- **For sloped faces (20-35°) each layer overhangs by only 40 µm / tan(angle).** What goes wrong there is roughness and sag. Width matters little; angle and run length matter.
- **Many "shallow" patches are 0.3-1 mm high and 1-2 mm wide.** They look like steps and the flat facets of polygon-approximated round holes: angles of exactly 11.25° and 22.5° recur.
- **E1's ring-manifold area below 35° is 2,100 mm² in 56 patches, none wider than 1.3 mm and none taller than 1.7 mm.** Thin ledges; none is a roof.

### 1.3 E4: thinnest wall, rib and channel

From the E4 CAD (as designed, not as built). Rib and channel are measured across the circumference at mid-height on 6 mm axial stations of the liner alone, then converted to width normal to the channel with the local spiral angle. Hot wall from the same sections.

| Item | E4 STL | CDR table 3 (design) |
|---|---|---|
| Hot wall (liner) | 0.73-0.96 mm on the 6 mm stations (smallest 0.73 at 64 and 166 mm from the injector face). Ray sampling of the assembly: p1 0.71, median 0.84 | 0.8 mm |
| Closeout skin | Shell alone, ray sampling: p1 0.80 mm over all faces, median 1.05 mm on the faces toward the axis. 0.98 mm at one section ([picogk-build](picogk-build.md)) | not given |
| Narrowest channel | **2.01 mm wide** (2.09 around the circumference) x 2.3 mm high, at the throat (172 mm from the injector face), spiral 16° there | 2.0 x 2.0 mm |
| Widest channel | 4.2 mm around the circumference in the chamber (spiral 34°) | 4.0 mm |
| Thinnest rib between channels | **1.26 mm normal** (1.31 around the circumference), at the throat | 0.9 mm at the throat ("b") |
| Rib in the chamber | 3.9-4.0 mm around the circumference | 1.0 mm |

The CDR rib figure (0.9-1.1 mm) does not match the CAD ribs (1.3 to 4.0 mm). I report the CAD. Either the CDR means a different dimension or the CAD changed. Not resolved. The assembly STL has the closeout and liner overlapping by about 0.3 mm at the rib tops, so whole-assembly wall sampling gives false thin readings (0.2-0.3 mm); I used single-body sampling for the numbers above. The isogrid rib width was not measured.

### 1.4 What is proven, and by what

| Angle | Feature | Proven by | Not proven |
|---|---|---|---|
| 55-60° | E4 spiral channel roofs, IN718, nozzle down | Fired engine: E4, four fires | Channel dimensions as built (CT not in the files) |
| 90° (vertical) | E1 and E2 straight channels | Fired engines E1, E2 | Nothing about roofs |
| 45° and up | Channel and manifold walls | E1 PDR rule and its fired engine; literature; five other teams' rules | |
| 20-35° | E4 flange underside and gussets, outside | Fired engine E4, with brace webs | Whether sacrificial supports were also used. Dimensional accuracy |
| 0-35° over 5-7 mm | Hole crowns (thermocouple and port bores), E1 and E4 | Fired engines | How they were supported |
| 22.5° | 1 mm round IN718 channel | **Literature only.** DLR: 18 % undersize (820 µm), flattened. With a droplet roof 999 µm. Kasperovich et al. 2021 | |
| 45° | 1 mm round IN718 channel | **Literature only.** 5 % undersize (952 µm) | |
| 40-45° | Support threshold | **Literature only.** "Generally accepted" that down-skin below 40-45° needs supports (Kasperovich 2021 text) | |
| 25-35° | 1.5-3 mm channel roofs | Nothing | Everything |

### 1.5 Is 35° right for IN718 channels 1.5-3 mm across?

- **Supported as a floor; it is no design value.** It is more permissive than every rule we hold, and the only IN718 data at 22.5° say the channel closes by a fifth.
- **Too loose for a plain flat roof on a 1.5 mm channel** without a rounded apex and a coupon. Even at 45° the DLR channels were 5 % undersize (1 mm round). No data at 35°, and none for 1.5-3 mm channels.
- **Too strict as a pass/fail on ports and short ledges.** Fired engines carry hole crowns 5-7 mm wide and 1-2 mm ledges. A rule with an angle and a width serves better. The checker reports both.
- **Not known:** the roughness penalty at 35-45°. [Printable channels](printable-channels.md) quotes Snyder et al.: 45° channels as rough as horizontal ones (16.3 µm Ra).

## 2. The checker

`tools/printability_check.py ENGINE.stl --build nozzle_up|nozzle_down|+x..-z --axis +z --limit 35 --out PREFIX`. The axis points from the nozzle exit to the injector. Use `--axis=-y` with a leading minus. Output: `PREFIX_patches.csv` (every patch: area, angle, span, height, position as axial / radius / azimuth and build height), `_hist.csv`, `_summary.json`, `.png`.

What it reports: overhang area below the limit and the largest patch; each patch's width (diameter of the largest circle that fits in its plan view, so a long strip reports its width, not its area); positions; thinnest wall and narrowest gap by ray sampling; closed internal voids when the mesh has separate void shells. Plate contact (flat, on the lowest plane) is excluded. For assemblies, `--drop-interfaces` removes faces where two bodies touch and `--crop-axial` keeps only the chamber bodies.

Checked on shapes with known answers (`tests/test_printability.py`, 6 pass):

| Test | Known answer | Result |
|---|---|---|
| Horizontal cylinder bore, 35° | crown area L R 2 x 35° = 122.2 mm², width 2 R sin 35° = 5.74 mm | 122.2 mm², 5.74 mm |
| 35° wedge | limit 36° finds it, limit 34° finds nothing; width 10 mm | passes, width 10 mm within 2 % |
| Sphere cap | cap 2 π R²(1 - cos 35°) = 113.6 mm², width 11.47 mm | 111.8 mm² (-1.6 %), within 3 % |
| Cone bore, nozzle up / down | down: none. up: 70° (90° - 20° half angle), full lateral area | passes; the build direction maps correctly |
| Plates 1.5 mm apart, 3 mm thick | gap 1.5, wall 3.0 | within 0.02 mm |
| Hollow sphere | one void, volume of the inner sphere | passes |

On the E5 meshes it recovers known design values: liner 0.80 mm (p1 0.798), closeout 1.00 mm (p1 1.003), channel gap median 1.49 mm (design 1.5).

**Limits, plainly.**

- **Sampling error.** Thickness and gap come from 20,000 surface samples, each a five-ray cone, so the minimum is an upper bound. Mean spacing: 2.8 mm on E5, 4.5-5.5 mm on E1-E4. A feature thinner than the spacing can be missed. Sliver values near 0 mm are edges, not walls; use p1 and p5.
- **Classes are a heuristic.** A passage is a face whose normal ray hits within 9 mm (E5) or 18 mm (E1-E4). Classes were checked against known E5 values, not against a labelled CAD. E4 rings fail the test (section 1.2).
- **Meshes over 400,000 faces (E4, E3 liner, E5) get face classes from 400,000 sampled rays.** The other faces copy the nearest sampled face with a similar normal. The 2 M-face E5 meshes run on one core (forked workers were killed there).
- **Closed-void detection is shell-based.** It cannot see a cavity formed between two overlapping bodies (E4), so E4 is not assessed. On E5 it finds 85 closed shells under 0.01 mm³ (voxel noise) and none above.
- **E4 STL is as designed.** It has a 0.3 mm overlap between closeout and liner at the rib tops.
- **E3:** the two 1.2 GB full STLs were not loaded. I used the 20 MB liner without the outer wall; its "outside" class has no closeout.

## 3. What nozzle up changes for E5

Measured on the old chamber STLs in `cad/e5_picogk/out` (option A-t: teardrop roofs; option A: plain 65° roofs), each turned over. On 2026-12-17 the roof and split in [channel split](channel-split.md) were not an STL yet. Run the checker on the current design when it is built.

| Engine, orientation | surface | down-facing area (mm2) | below 35 deg (mm2) | of which in patches 2 mm or wider (mm2) | angle at 1 % of area (deg) | shallowest facet (deg) | widest patch (mm) |
|---|---|---|---|---|---|---|---|
| E5 A-t nozzle down (as modelled) | channel roofs and walls | 29645 | 1287 | 0 | 24 | 0 | 1.9 |
| E5 A-t nozzle down (as modelled) | ring manifolds | 686 | 0 | 0 | 50 | 40 | 0.0 |
| E5 A-t nozzle down (as modelled) | outside | 24643 | 211 | 91 | 38 | 0 | 3.4 |
| E5 A-t nozzle down (as modelled) | ports, holes | 1514 | 76 | 70 | 7 | 0 | 4.4 |
| E5 A-t nozzle down (as modelled) | gas-side wall | 16033 | 3 | 0 | 62 | 30 | 0.0 |
| E5 A-t nozzle up | channel roofs and walls | 25977 | 15359 | 15399 | 22 | 0 | 4.7 |
| E5 A-t nozzle up | ring manifolds | 667 | 0 | 0 | 43 | 11 | 0.0 |
| E5 A-t nozzle up | outside | 22682 | 1019 | 859 | 0 | 0 | 4.8 |
| E5 A-t nozzle up | ports, holes | 1892 | 222 | 71 | 0 | 0 | 4.4 |
| E5 A-t nozzle up | gas-side wall | 12696 | 7 | 0 | 51 | 30 | 0.0 |
| E5 A (plain roofs) nozzle down | channel roofs and walls | 27736 | 14837 | 14798 | 24 | 0 | 4.5 |
| E5 A (plain roofs) nozzle down | ring manifolds | 693 | 0 | 0 | 50 | 40 | 0.0 |
| E5 A (plain roofs) nozzle down | outside | 24570 | 196 | 91 | 40 | 0 | 3.4 |
| E5 A (plain roofs) nozzle down | ports, holes | 1596 | 81 | 70 | 7 | 0 | 4.4 |
| E5 A (plain roofs) nozzle down | gas-side wall | 15888 | 3 | 0 | 62 | 30 | 0.0 |
| E5 A (plain roofs) nozzle up | channel roofs and walls | 28620 | 14788 | 14817 | 24 | 0 | 4.5 |
| E5 A (plain roofs) nozzle up | ring manifolds | 670 | 1 | 0 | 42 | 17 | 0.0 |
| E5 A (plain roofs) nozzle up | outside | 22545 | 1019 | 859 | 0 | 0 | 4.8 |
| E5 A (plain roofs) nozzle up | ports, holes | 1977 | 220 | 71 | 0 | 0 | 4.4 |
| E5 A (plain roofs) nozzle up | gas-side wall | 12578 | 7 | 0 | 51 | 30 | 0.0 |

| Item | Nozzle down (as modelled) | Nozzle up | Note |
|---|---|---|---|
| **Channel roofs, A-t teardrop** | 45° on the cylinder. Below 35°: 1,287 mm², 4 % of channel down-facing area. Nine patches of 49 mm² at axial 64-78 mm (cone) average 32° | **25° average over all 275 mm of each channel.** 15,359 mm² below 35° (59 %), nine patches of 1,710 mm², plan width 4.6 mm | The teardrop apex has to point the other way. This is the one large change |
| Channel roofs, A plain | 25°, 14,837 mm² | 25°, 14,788 mm² | Symmetric, as expected |
| **Ring manifolds** (swept, 50° flanks) | Ring-zone faces all 35° or steeper (ring-zone area below 35°: 20 mm²) | All ring flanks 35° or steeper. Shallowest ring flank facet 35-45° | Both ways fine. The ring zones in nozzle up show 292 mm² below 35°, 283 of it flat. That is the six flange pads (6 x 18.9 = 113 mm²) and part of the base ring, not the rings |
| **Flange** (6 lobes, 8 mm) | 45° gusset underside. Plate contact 1,171 mm² | Flange on the plate: contact 3,196 mm². Six flat pads, 18.9 mm² each, 4.8 mm wide, at 10.8 mm above the plate. Flat steps 44-90 mm², 2.3 mm wide, 1.6 mm above the plate | Natural nozzle up. The 45° gusset is no longer needed to print the flange. Whether to keep it for stiffness: not assessed |
| **Depowdering base** (10 mm, six 5.5 mm holes) | Under the nozzle: the plate end | Ends up on top of the nozzle: a flat ring underside, 3 mm wide (radius 29.6-32.5 mm), 516 mm² at 0° | Do not build it at the nozzle end. The cut-off base moves to the flange end (E1 had a 10 mm base at the injector end) |
| **Ports and holes** (thermocouple taps, 3 x 8.8 mm) | Crown 4.4 mm wide, 23-24 mm² each, 0-35° | Same: 4.4 mm, 23-24 mm² each | A horizontal hole is the same either way. No patch wider than 5 mm in either orientation |
| Channel ends at the exit | 9 x 5.7 mm², 24° average, 0.8 mm wide, axial 17-20 mm | 9 x 7.4 mm², 24° average, 1.3 mm wide, axial 4-5 mm, near the top of the build | Small |
| Gas-side wall | Shallowest facet 30° (3 mm²). 1 % angle 62° | 30° (7 mm²). 1 % angle 51° | No issue |
| **Channel split** | Not measured: A-t has 9 channels end to end | Not measured | See below |
| **Powder removal** | Powder leaves by the six base holes and the ring ports | Not measured | See below |

**Which split divides upward.** Counter-flow channels run from the exit (9) to the injector (18). Built nozzle up the build runs from the injector to the exit.

- **Injector-side split (24 mm before the throat, kept in the current design):** the 18 channels merge into 9 going up. The wall between two channels ends. Easy.
- **Exit-side split (now removed):** nine channels became 18 going toward the exit, so going up one channel divided into two. A new wall would start in the open channel, a bridge across the channel height (1.5-3.0 mm) with no support. This is the hard one, and it is the one [channel split](channel-split.md) removes.
- I could not measure either: the A-t STL has no split. The angle at the nose of the remaining split (38°, 0.5 mm round nose) is taken from that page.

**Powder removal, not measured.** What I can say from the documents and the geometry:

- **Nozzle up helps the bore and the exit end.** The exit plane is free at the top; there is no base with holes in it. Powder in the bore falls out of the nozzle.
- **The channels are the risk.** Nine helical channels of 275 mm at 25-65° with openings only at the two rings and the exit plane. E2 was lost to swarf retained in channels, not to powder, and its low-pressure water check did not find it. E1 mitigated with extended channels into the baseplate and blown air.
- **Open decision:** whether the channel mouths at the exit plane are left open or closed by a cut ring. Open mouths at the top let powder fall out under gravity. I have no number.

## 4. What I could not establish

- **Supports actually used on E2 and E4.** Only the E1 PDR says. E4's photo shows brace webs; no support list.
- **As-built channel accuracy on any fired engine.** E4's CT is pending; E1 and E3 have CT videos, not measurements in the files.
- **Any engine with a channel roof at 25-45° that fired.** None exists.
- **E3 full-resolution STLs.** Not loaded (1.2 GB each).
- **E4 ring manifold angles from the ray classifier.** Counted by zone instead.
- **Isogrid rib width on E4.** Not measured.
- **The CDR versus CAD rib thickness mismatch.**

## 5. E5 design against the print rules (2026-12-18)

Every row names the file it comes from. The design file is `configs/e5_60bar_2kN_design.yaml`.

| Rule | Limit | Source of the limit | E5 design | Source of the design value |
|---|---|---|---|---|
| Build direction | Nozzle up, injector end on the plate | Ethan, 2026-12-17 ([decisions](decisions.md)) | `build: nozzle_up` | design file |
| Channel roof angle from horizontal, as printed | 35° | Ethan, 2026-12-17: under 35° is a pure overhang (`bsep_sim/server/compute.py`, `roof_min`) | 45° roofs, with the round nose of the split at 38° | design file (`roof_overhang_deg: 45.0`); [channel split](channel-split.md) |
| Smallest channel dimension | 1.5 mm | E5 manufacturing limit (`compute.py`, `channel_min`) | 1.5 mm wide; 1.5 mm high at the throat, 3.0 mm elsewhere | [60 bar design](survival-60bar.md) |
| Liner thickness | 0.8 mm | E5 manufacturing limit (`compute.py`, `liner_min`) | 0.8 mm, measured normal to the surface in the CAD | design file; [PicoGK build](picogk-build.md) |
| Rib between channels (normal) | 1.1 mm | Design floor in `tools/e5_survival_search.py`, not an Ethan limit (`compute.py`, `rib_min`) | Thinnest rib 1.16 mm | [60 bar design](survival-60bar.md) |
| Channel split | One split per channel, 24 mm before the throat | [decisions](decisions.md) | Nine channels at the throat, 18 at the injector ring | [channel split](channel-split.md) |
| L* | 1.2 m | E5 requirement (`compute.py`, `l_star`) | L* 1.2 m, contraction 5 | design file |
| Closeout over the channels | none set | A BSEP structures-screen assumption, not a hard limit ([PicoGK build](picogk-build.md)) | 1.0 mm | design file |
| Channel finish | none set | | As printed, Ra 13.5 µm | [60 bar design](survival-60bar.md) |
| Heat treatment | Open | HIP or homogenising near 1180 °C is recommended ([decisions](decisions.md)) | Not chosen | [decisions](decisions.md) |

- **What prints well.** 45° is the flattest roof angle the held tests show printing well in this alloy (section 1.4). Nothing fired by the team had a roof under about 50°. The 1 mm round channel at 22.5° came out 18 % undersize and at 45° 5 % undersize (Kasperovich et al. 2021). No source held covers a 1.5 to 3 mm channel roof between 25° and 45°, and nobody has printed the split. Both are UNVALIDATED.
- **Rib figures to reconcile.** [60 bar design](survival-60bar.md) gives the thinnest rib as 1.16 mm and [channel split](channel-split.md) gives the thinnest metal between channels as 0.95 mm, below the 1.1 mm design floor in the table. This page does not reconcile them.
- **Hot-wall roughness.** The finish is not set. The roughness study and its open decision are in [decisions](decisions.md#still-open) and the [60 bar page](survival-60bar.md).

### 5.1 Printed IN718 against wrought

The structures checks scale the wrought curves by ratios of printed coupon values to wrought table values at the same temperature. Source: [structures survival](../models/structures-survival.md) section 3 (`bsep_sim/structures/printed.py`). Ratios are to `wrought_Haynes_plate`, before the cap at 1.

| Condition | T | Yield | Ultimate | Elongation |
|---|---|---|---|---|
| HIP + heat treated (Sufiiarov 2022, Table 7) | 298 K | 1.02 | 1.01 | 0.60 |
| | 973 K | 1.07 | 0.96 | 0.38 |
| | 1273 K | 1.44 (yield definition doubtful) | 1.04 | 0.33 |
| Solution + double age (Li 2024) | 298 / 923 K | 1.06 / 1.07 | 1.01 / 1.01 | 0.90 / 0.49 |
| Solution only (Li 2024) | 298 / 923 K | 0.49 / 0.53 | 0.66 / 0.66 | 2.3 / 1.8 |
| As built (Li 2024) | 298 / 923 K | 0.55 / 0.59 | 0.70 / 0.73 | 1.8 / 1.7 |

Fraction of the metal's ductility used after three fires at the hottest station, with those ratios applied to the wrought curves (hold / pessimistic start; same page):

| Condition | Ductility used |
|---|---|
| Wrought | 0.35 / 0.39 |
| HIP + heat treated | 0.78 / 0.89 |
| Solution + double age | 0.59 / 0.67 |
| Solution only | 0.63 / 0.66 |
| As built | 0.59 / 0.62 |

The change comes from ductility. The held HIP + heat treated coupons show 7.3 % elongation at 700 °C (the ductility trough). The structures page puts 0.5 as its yes line and 1 as no, so the printed cases read "cannot say" ([decisions](decisions.md#does-it-survive)).

**Hot ductility caveat.** Each ratio rests on single coupons at 2 or 3 temperatures, and the ratios are applied to wrought plate curves. Held for no printed condition: reduction of area, strain-life, creep and stress rupture above 760 °C, strength by build direction, porosity and thermal expansion. Printed hot ductility and fatigue are UNVALIDATED until the [coupon tests](coupon-test-plan.md) run (26 coupons in the first round).

## Files

- Tool: `tools/printability_check.py`. Tests: `tests/test_printability.py`. Run script: `tools/printability_runs.sh`.
- Data (per engine and orientation): `data/e5/printability/<engine>_<orientation>_{patches.csv,hist.csv,summary.json,png}`; roll-up `data/e5/printability/printability_summary.csv`.
- Pictures: `docs/e5/img/printability/` (`hist_*.png` both orientations; `<engine>_<orientation>.png` maps).
- Sources: E1 PDR `Engine Preliminary Design Report P04.pdf`; E4 CDR and hot-fire report; E4 drawing 26P0161-14-0005-VT; Kasperovich et al. 2021, Snyder et al. 2016 (`data/external/am-channel-roughness/`).
