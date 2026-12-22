# Printable CAD parts (PicoGK)

**Code:** `bsep_sim/cad/` (parameters, build, checks, surfaces, command line, mesh folder), `bsep_sim/cad/picogk/` (the C# generator), `bsep_sim/server/cad_tasks.py`, `bsep_sim/web/cae/js/cad.js`. **Tests:** `tests/test_cad.py`.

**Status: geometry checked against hand figures. No part has been printed from it.**

The CAD parts page is the last entry under Make in the CAE app. It draws the open design as solid parts, meshes them, checks each mesh and gives the STL to download. Nothing here changes a solver number.

## What is needed

| Needed | Where from |
|---|---|
| .NET 9 SDK | [dotnet.microsoft.com](https://dotnet.microsoft.com/download/dotnet/9.0). It is looked for in `~/.dotnet` and on the PATH |
| PicoGK 2.3.0 | Downloaded from NuGet by the first build, which needs an internet connection |
| Apple silicon Mac or 64-bit Windows | PicoGK ships its native library for these two only |

The page says which of these is missing and what to install. The rest of the app works without them.

## Parts

| Part | Default voxel, mm | What it is |
|---|---|---|
| Channel coupon ring | 0.1 | the first 20 mm of the jacket at the injector end |
| Flat plate | 0.1 | disc with the centre bore and the bolt circle |
| Chamber jacket | 0.2 | injector face to throat: liner, channels and closeout |
| Nozzle jacket | 0.2 | throat to exit plane |
| Head manifold | 0.2 | ring that collects the coolant at the injector end, with its bore through the flange |
| Inlet manifold | 0.2 | ring that feeds the channels at the nozzle end, with the inlet boss |
| Flange | 0.15 | disc, piston bore, bolt circle, coolant outlet and the lower ends of the channels |
| Injector face plate, LOx post plate | 0.1 | initial design of a coaxial swirl injector, from the [structured injector output](injector-geometry.md) |
| Engine assembly | 0.25 | the printed bodies carved together |

Each part builds on its own from the design. A result is kept for that exact design, voxel size and generator version, so opening the page again shows it without a new build. Any change to a parameter that the drawing uses gives a new build.

## What comes from the design

The channel count, width, height, liner thickness, helix angle and roof shape are read along the whole axis from the `cooling` block.

- `width` is measured round the engine. The drawn width normal to the channel is `width x cos(helix)` and it varies along the engine as the design says.
- With no helix the channels are straight. With `roof_shape: gable` or `parallelogram` the roof follows the same facets as the cooling model.
- With `split_outside` each channel divides in two beyond the two stations, where those stations lie on the engine. Without it the channels run through undivided.
- The closeout is `structures.closeout_thickness`.
- Each manifold ring has 1.12 times the flow area of the channels at its own end.

## Ring manifolds

`ring_style` in `DEFAULTS` sets how the two rings meet the channels.

| Style | Layout |
|---|---|
| `outer` (default) | Both cavities lie outside the closeout. Ribs and channels run on underneath, and each channel opens into the ring through its own slot in the closeout |
| `liner` | The cavities open on the liner. The ribs stop at each ring, so the hot wall there has no ribs behind it |

With `outer`, each channel starts 1.0 mm below the injector face, inside the flange, and ends 1.0 mm short of the exit plane, where solid metal closes it. A slot has 1.5 times the flow area of its channel. The slot ceilings and the ring roofs fall outward at 50 degrees, so they print without support. The igniter and pressure passages of the `liner` style would cut the channel ends in the flange, so they are left out and belong to the injector.

On the 3 kN example the `liner` style leaves 39.5 mm of the hot wall without ribs, 22.0 mm of it at the injector end. The `outer` style leaves none.

Sizes the design does not carry, such as the flange thickness and the bolt size, are in `DEFAULTS` in `bsep_sim/cad/params.py`, each with its source.

A design is refused, with the reason on the page, when it has no `cooling` block, no closeout thickness, more than one cooling circuit, a layout other than `single`, or a jacket that does not run from the injector to the exit. A design whose injector plates cannot be drawn builds every other part, and the page gives the reason.

## Checks

| Row | How it is measured | Limit |
|---|---|---|
| Watertight, one body, closed voids | topology of the full mesh | no open edge, one body, no void |
| Build height | extent of the mesh | 300 mm |
| Overhang area | down-facing faces more than 3 degrees under 45 degrees from horizontal, in patches wider than 0.6 mm | 0 mm2 |
| Min liner | shortest distance between the hot wall and the channel surfaces, from every mesh vertex on both, over the whole cooled length | 0.8 mm |
| Min closeout | the same between the channels and the outer surface, away from the ring slots | 0.8 mm |
| Min rib | metal between neighbouring channels, on cuts a third of a voxel apart, each followed round 8 circles between the floor and the roof of the channels | 0.8 mm |
| Channels open at every height | channels counted on those cuts. Where a channel divides, the count must double at the drawn tip of the divider and stay doubled | the design's channel count |
| Narrowest channel | largest ball that fits in each channel at each cut | 1.0 mm |
| Hot wall with no ribs, with no coolant | assembly: the section every 0.5 mm followed round a circle just outside the liner. A height fails where coolant, or metal, runs on for a whole channel pitch | 0 mm, and 2.5 mm of solid end at the exit |
| Coolant sealed | assembly: the coolant space followed on a 0.5 mm grid with both port bores plugged. It must not reach the gas or the outside | sealed |
| Powder can leave | assembly: volume of any space that neither ring reaches | 0 mm3 |
| Support needed | straight columns under the largest overhang patches, down to the plate or the part | for information |
| Min wall by construction | from the parameters, not from the mesh | 0.8 mm |

Each row reads Pass, Fail, Not checked or For information. A row For information has no limit and is not counted among the checks that pass. A part passes only when no row fails and none is Not checked.

- **Fail** at any voxel size when the measured size is under the limit. There is no allowance for the voxel size.
- **Not checked** when the size could not be measured, or when the mesh is too coarse to show the limit. A size limit needs at least three voxels across it, so the 0.8 mm walls need 0.26 mm voxels or finer and the 1.0 mm channels 0.33 mm. The overhang row needs 0.3 mm. The 0.3 and 0.4 mm settings are for a quick look and cannot pass a part with channels.

Results made by an older version of the checks are not shown. The next build of that part checks the held mesh again.

### What the checks cannot see

- Powder is followed for all channels together. A channel that is open to a ring at one end only is found by the channel count and the narrowest channel, and not by the powder row.
- The channel width and count stop where the channels start to close, about 3 mm from the exit plane. The metal between the closed ends and the exit plane is not measured.
- A part cut from the chamber, such as a jacket, is not measured within three voxels of the cut. The assembly has no cut there.
- The closeout is not measured in the slots into the rings or in the wedge over each slot, which thins to an edge by design. With the `liner` ring style, ribs, closeout and channels are not measured under the rings.
- The ring shell, flange and bosses are judged from their parameters. Their wall on the mesh is not measured.
- The support volume covers the six largest overhang patches.
- A leak narrower than 0.5 mm can be missed.
- Every row judges the mesh. The printed part needs its own inspection.

A mesh can be watertight and still leak, because its surface simply carries on through a hole. The sealed row is the one that finds this. It misses a gap narrower than its grid.

**Overhangs** in the 3-D view colours every down-facing face by its angle from horizontal, from cool at 90 degrees to hot at 45 degrees and under.

## STL of the design surfaces

`bsep export CONFIG` and the Design surfaces card write three STL files straight from the analytic surfaces. They need no PicoGK.

| File | Content |
|---|---|
| `gas.stl` | the hot-gas volume, injector face to exit plane |
| `liner.stl` | the wall between the gas and the coolant |
| `channels.stl` | the coolant volume, one closed body per channel |

Lengths are in mm with z = 0 at the injector face, rising toward the exit. Where a channel divides in two, each stretch stops 1.5 mm short of the change.

## Injector plates

The two plates are an initial design. They are drawn from the `geometry` block of the injector output and from no other source, so a finished injector given under `injector.external` is drawn the same way. `configs/example_3kN_40bar_injector_cad.yaml` has every size that is needed. Only the bi-swirl coaxial type (`coax_swirl`) is drawn. Every other [injector type](injector-types.md) is refused by name, and the other parts of the engine are still built.

| Plate | Content |
|---|---|
| Face plate | fuel nozzles, swirl chambers and inlets, the fuel manifold (open at the back), seal grooves in the hot face, port bores |
| LOx post plate | posts that pass through the face plate, LOx nozzles, swirl chambers and inlets, the LOx manifold (open at the back), port bores |

Sizes the block does not carry follow these rules.

| Size | Rule |
|---|---|
| Swirl chamber length | 2 inlet hole diameters, with the inlets at the closed end |
| Step from swirl chamber to nozzle | 45 degree cone, above the nozzle length of the block |
| Body round an element | the body circle of the [layout checks](injector-layout.md), so each inlet has the length in the block |
| Gap round a post in the face plate | 0.05 mm on the radius |
| Manifold radius | outermost element body plus 2 fuel inlet diameters |
| Wall round a port, roof over the LOx swirl chamber | the smallest web of the layout |
| Direction of the inlets | the first inlet of each element lies on the radius through the element, and both stages swirl the same way |

The plates are refused when a size is missing, when a layout check fails, or when one of these gaps is too small.

| Gap | Least value |
|---|---|
| Roof over the fuel swirl chamber, land outside the manifolds, metal between the two manifolds, metal between the fuel manifold and the hot face | smallest web |
| LOx nozzle against the face plate: the swirl chamber is wider than the post, so the nozzle must reach the back of the face plate | 0 mm |
| Seal groove to the chamber bore, the plate edge and the fuel manifold | smallest web |
| Igniter and pressure passages to each seal groove and to each other | smallest web |
| Flow width between elements, and between an element and the wall round a port | 1 fuel inlet diameter |
| Wall round each swirl chamber, out to the element body | smallest web |

The sized injector of the 3 kN example cannot be drawn with a 12 mm face plate. Its LOx nozzle is 9.30 mm long and needs 11.0 mm, so the example gives a nozzle of 12 mm. The sizing already makes the inlets long enough to leave 1.0 mm, the smallest web, round the swirl chambers. A finished injector with shorter inlets is refused.

Plates wider than 300 mm, or taller than 100 mm together, are refused before anything is built.

Each build also makes the other plate, at 0.2 mm voxels or the voxel size asked for if that is coarser, so that the two can be checked together. `bsep_sim/cad/injector.py` makes the drawing and `bsep_sim/cad/plates.py` checks the plates. These checks are made on the mesh. When the mesh of either plate is not closed, all of them read Not checked.

| Check | What is measured | Passes when |
|---|---|---|
| Nozzle bores, swirl chamber bores, inlet holes, port bores | every one, on the triangles: nothing inside the hole from end to end and past its open ends, and solid metal round it. The value shown is the one farthest from the drawing, with its element and position | within 0.07 mm of the drawing on the diameter |
| Holes for the posts in the face plate | every one, in the same way | within 0.07 mm |
| LOx post outer diameter | every post: solid from its bore to its outside, and nothing round it down to its tip | within 0.07 mm |
| Annulus width | every element, fuel nozzle bore less post outside, both on the same axis | within 0.07 mm |
| LOx post tip height | every post, at 12 places round the middle of its wall | within 0.1 mm |
| Seal groove depth | every groove, at 72 places along its middle | within 0.1 mm |
| Surface farthest from the drawing | the whole surface of the mesh, in pieces of 0.3 mm or less, against the drawing written out a second time in Python | no piece is more than 0.1 mm from the drawn surface |
| Openings, LOx posts | the separate holes in a cut just under each face, and the posts | each one is where it is drawn, and there is no other |
| Shape different from the drawing | metal and void of the whole plate in cells of 0.2 mm or less, against the same drawing | no cell differs more than 0.15 mm (or one voxel) from the drawn surface |
| Fuel side closed, LOx side closed | the void of one plate followed from cell to cell | that side does not reach the other faces, the ports, the seal grooves or the outside |
| LOx side and fuel side separate | the same with both plates in place | the two sides, and everything else, are three separate volumes |

What these checks cannot see:

- The seals. The joint between the plates with the gap round each post, the seal grooves and the cover over the LOx manifold are taken as closed. No check covers them.
- A fault that moves the surface by less than 0.1 mm. On exact meshes a pit, a groove or a post tip that was 0.09 mm out passed and one that was 0.11 mm out failed. On a bore, a post or an annulus the limit is 0.07 mm on the diameter.
- A hole, crack or skin too thin for the voxels to show. On exact meshes a skin of 0.02 mm over a nozzle, a hole of 0.05 mm between the fuel manifold and the hot face, and a bridge 0.05 mm wide across the annulus all failed. A built mesh shows nothing much thinner than one voxel, 0.1 mm by default.
- Porosity in the metal.
- Whether the drawing itself is right. The sizes come from the injector output, and flow, stress and machining tolerances are not checked.

On voxels coarser than 0.2 mm a bore, post or annulus reads Not checked, and it fails when it is out by more than one voxel. A voxel mesh runs straight across the corner of a cell. On three plates from the generator it cut up to 0.57 of a voxel off a right-angled edge. The surface check therefore needs voxels of 0.125 mm or finer and reads Not checked above that.

Not drawn, because the block does not describe them: the feeds into the manifolds, the cover over the LOx manifold, bolts, a seal between the two plates, the fit to the chamber flange, and port threads. Without the seal and the cover the plates are not ready to make.

## Command line

| Command | What it does |
|---|---|
| `bsep cad CONFIG` | lists the parts and says what is missing |
| `bsep cad CONFIG --part chamber nozzle` | builds and checks parts. `--part all` builds every part |
| `bsep cad CONFIG --part chamber --voxel 0.4` | uses another voxel size |
| `bsep cad CONFIG --set ring_style=liner --params FILE` | writes the parameter JSON the generator reads and stops |

The exit code is 0 when every check passes, 1 when one fails and 2 when the part could not be built.

## Mesh folder

Meshes are large. A full assembly takes several hundred MB. The page shows the folder, its size and the limit.

| Setting | Default | What it does |
|---|---|---|
| `BSEP_CAD_OUT` | `out` inside the build folder | where the meshes and results go |
| `BSEP_CAD_BUILD` | `~/picogk-builds/bsep` | where the generator is compiled |
| `BSEP_CAD_CACHE_GB` | 10 | size limit on the meshes in GB, a number above 0 |

These are environment variables, read when the app starts. After each build, the builds used longest ago are removed until the total is under the limit. Every build folder carries a marker file, `bsep_cad_build.json`. Only folders with the marker, directly inside the mesh folder, are ever removed. Links, other files and folders, the build just made and builds still running are kept. If the build just made is larger than the limit on its own, the folder stays over the limit.

## Hand checks

For the 3 kN example, with 24 channels 2.0 mm by 2.0 mm at 30 degrees, a horizontal cut through the barrel must show 24 holes. The normal width is `2.0 cos 30 = 1.732 mm`. The channels keep a constant pitch, so at mid height, 1 mm outside the liner face at radius `R`, `tan(b) = tan 30 x (R + 1) / R`. Each hole then has an area of `2.0 x 1.732 / cos(b) = 4.03 mm2`. `test_built_ring_has_the_channels_of_the_config` builds the ring at 0.2 mm and finds the holes within 3 %, and does the same for straight channels. It is a slow test and is skipped when .NET or PicoGK is missing.

`test_no_split_engine_has_plain_channels` checks the widths at both ends and the throat and the ring areas. `test_cache_removes_the_oldest_builds_and_nothing_else` checks that unmarked folders, links, running builds and files outside the folder survive.

`test_surface_stl_volumes_match_the_hand_integrals` compares the three surface files with integrals along the contour: `pi r^2` for the gas, `2 pi (r t + t^2 / 2q)` along the wall for the liner, and channel count x normal width x height / cos(helix at mid depth) for the coolant. They agree within 0.01 %, 0.2 % and 0.5 %.

`test_bare_hot_wall_is_flagged_where_ribs_or_coolant_are_missing` and `test_raster_volume_and_a_leak_that_a_watertight_check_misses` use hand-made shapes with a known fault. The real builds run on a Mac runner in the `cad` workflow.

`test_built_plate_matches_the_block_and_the_hand_volume` compares each injector plate with a volume worked out from discs, cones and cylinders, within 0.3 %. `test_a_bad_plate_fails` puts 17 faults into exact meshes of the plates, such as a solid nozzle, a missing post and a 1 mm hole between the manifolds, and each must fail the row that names it. It needs `manifold3d` from the `cad` extra.

## Not done

- The head manifold skirt has faces under the 45 degree limit on some designs.
- Channel roofs just above the throat can fall under the limit where the wall turns.
- STEP output. PicoGK works on voxels, so the output is a mesh.
- Structural and thermal results are not mapped onto these meshes.

## Code

In `bsep_sim/`: `cad/cache.py` (size limit on built meshes), `cad/flow.py` (where the coolant space leads), `cad/surfaces.py` (STL from the design surfaces) and `cad/walls.py` (thinnest metal and narrowest channel).
