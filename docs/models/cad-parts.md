# Printable CAD parts (PicoGK)

**Code:** `bsep_sim/cad/` (parameters, build, checks, mesh folder), `bsep_sim/cad/picogk/` (the C# generator), `bsep_sim/server/cad_tasks.py`, `bsep_sim/web/cae/js/cad.js`. **Tests:** `tests/test_cad.py`.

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
| Flange | 0.15 | disc, piston bore, bolt circle, coolant outlet, igniter and pressure passages |
| Injector base, mid and top plates | 0.1 | machined plates for swirl elements |
| Engine assembly | 0.25 | the printed bodies carved together |

Each part builds on its own from the design. A result is kept for that exact design, voxel size and generator version, so opening the page again shows it without a new build. Any change to a parameter that the drawing uses gives a new build.

## What comes from the design

The channel count, width, height, liner thickness, helix angle and roof shape are read along the whole axis from the `cooling` block.

- `width` is measured round the engine. The drawn width normal to the channel is `width x cos(helix)` and it varies along the engine as the design says.
- With no helix the channels are straight. With `roof_shape: gable` or `parallelogram` the roof follows the same facets as the cooling model.
- With `split_outside` each channel divides in two beyond the two stations, where those stations lie on the engine. Without it the channels run through undivided.
- The closeout is `structures.closeout_thickness`.
- Each manifold ring has 1.12 times the flow area of the channels at its own end.

Sizes the design does not carry, such as the flange thickness and the bolt size, are in `DEFAULTS` in `bsep_sim/cad/params.py`, each with its source.

A design is refused, with the reason on the page, when it has no `cooling` block, no closeout thickness, more than one cooling circuit, a layout other than `single`, or a jacket that does not run from the injector to the exit. A design without a swirl `injector` block, or whose elements do not fit the bore, builds every part except the injector plates.

## Checks

| Row | How it is measured | Limit |
|---|---|---|
| Watertight, one body, closed voids | topology of the full mesh | no open edge, one body, no void |
| Build height | extent of the mesh | 300 mm |
| Overhang area | down-facing faces more than 3 degrees under the limit, in patches wider than 0.6 mm | 45 degrees from horizontal |
| Min liner | shortest distance from the hot wall to a channel surface on the mesh | 0.8 mm |
| Min rib and closeout | rays from sampled channel faces into the metal | 0.8 mm, less half a voxel |
| Min wall by construction | from the parameters, not from the mesh | 0.8 mm |

A row marked For information has no limit. A coarse build carries more surface noise, so use the default voxel size for a result that will be reported or printed. The 0.3 and 0.4 mm settings are for a quick look.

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

## Not done

- The head manifold skirt has faces under the 45 degree limit on some designs.
- Channel roofs just above the throat can fall under the limit where the wall turns.
- STEP output. PicoGK works on voxels, so the output is a mesh.
- Structural and thermal results are not mapped onto these meshes.
