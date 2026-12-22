---
stage: make
no_source: "the page describes how the software makes solids"
facts:
  Gives: Solid parts of the cooled engine as STL files, each with a check of its mesh
  features: [C13, C12, C03]
  Known error: Volumes within 0.5 % of a hand calculation, channel sections within 3 %
  Not covered: No part has been printed from it. Stress and temperature are not mapped on the parts
  Command line: "`bsep cad`, `bsep export`"
  Code: "`bsep_sim/cad/`, tests in `tests/test_cad.py`"
moved:
  check-by-hand: [hand-checks]
  not-covered: [not-done]
  install-the-generator: [what-is-needed]
  build-a-part: [parts]
  which-designs-can-be-built: [what-comes-from-the-design]
  what-the-checks-can-miss: [what-the-checks-cannot-see]
---
# Printable CAD parts

**CAD parts** is the last entry under [Make](../guide/make.md). It draws the open design as solid parts and checks each mesh for the faults that spoil a print. No result of the simulation changes.

There are two ways to get a solid. The STL files of the design surfaces need no extra software and hold the gas volume, the liner and the channels. The printable parts add the closeout, manifolds, flange and injector plates.

## STL of the design surfaces

```bash
bsep export configs/demo_3kN_40bar.yaml -o my_folder
```

| File | What it holds | Demo engine |
|---|---|---:|
| `gas.stl` | the hot gas from the injector face to the exit | 651 cm³ |
| `liner.stl` | the wall between gas and coolant | 37.6 cm³ |
| `channels.stl` | the coolant, one closed body per channel | 24.0 cm³ |

Lengths are in mm. The injector face is at z = 0 and the exit is at the top. The Design surfaces card gives the same files.

## Install the generator

The printable parts are drawn with PicoGK, an open library that works on small cubes called voxels.

| You need | Where to get it |
|---|---|
| A Mac with Apple silicon, or 64-bit Windows | PicoGK runs on these two only |
| .NET 9 SDK | [dotnet.microsoft.com](https://dotnet.microsoft.com/download/dotnet/9.0) |
| PicoGK 2.3.0 | the first build downloads it |

The page says which of these is missing. The rest of the app works without them.

## Build a part

1. Finish the design. It needs a `cooling` block and `structures.closeout_thickness`.
2. Open **CAD parts** and choose a part. Build the coupon ring first, because it is small and shows whether your printer can make the channels.
3. Read the checks, then download the STL.

| Part | Voxel | What it is |
|---|---:|---|
| Channel coupon ring | 0.1 mm | the first 20 mm of the jacket at the injector end |
| Flat plate | 0.1 mm | disc with the centre bore and the bolt circle |
| Chamber jacket | 0.2 mm | injector face to throat |
| Nozzle jacket | 0.2 mm | throat to exit |
| Head manifold | 0.2 mm | ring that collects the coolant at the injector end |
| Inlet manifold | 0.2 mm | ring that feeds the channels at the exit |
| Flange | 0.15 mm | disc with bolts, coolant outlet and channel ends |
| Injector base, middle and top plates | 0.1 mm | machined plates for swirl elements |
| Engine assembly | 0.25 mm | all printed bodies in one |

A finished part is kept until the design, the voxel size or the generator changes.

### Which designs can be built

The design must have one cooling circuit with a `single` layout that runs from the injector to the exit. Otherwise the page gives the reason. Without a swirl injector that fits the bore, all parts except the injector plates are built.

### Ring manifolds

| `ring_style` | How the ring meets the channels |
|---|---|
| `outer`, the default | the ring lies outside the closeout, and each channel opens into it through a slot |
| `liner` | the ring lies on the liner, and the ribs stop before it |

With `liner` the demo engine has 39.5 mm of hot wall without ribs behind it. With `outer` it has none. The flange thickness, bolt size and other dimensions that a design does not carry are in `DEFAULTS` in `bsep_sim/cad/params.py`, and `--set` changes them.

## Checks

| Check | Limit |
|---|---|
| Closed mesh, one body, no hidden voids | none allowed |
| Height of the build | 300 mm |
| Overhang more than 3° under 45° from horizontal | 0 mm² |
| Thinnest liner, closeout and rib | 0.8 mm |
| Channels open at every height | the number in the design |
| Narrowest channel | 1.0 mm |
| Hot wall without ribs, or without coolant | 0 mm, and 2.5 mm of solid metal at the exit |
| Coolant sealed from the gas and the outside | sealed |
| Space that powder cannot leave | 0 mm³ |
| Support needed | for information |

**Fail** means that the measured size is under the limit. **Not checked** means that it could not be measured, or that the voxels are too coarse to show it. A wall of 0.8 mm needs voxels of 0.26 mm or less, a channel of 1.0 mm needs 0.33 mm and the overhangs need 0.3 mm. A part passes when no line fails and none is left unchecked.

The seal check matters because a mesh can be closed and still leak. Its surface simply continues through the hole.

### What the checks can miss

- A leak narrower than 0.5 mm
- A channel that is blocked at one end. The powder check does not see it, but the channel count and the narrowest channel do
- The last 3 mm before the exit, where the channels close
- Walls inside the manifold rings, flange and bosses. These follow from the dimensions and are not measured
- Anything the printer does. Inspect the finished part

## Command line

```bash
bsep cad configs/demo_3kN_40bar.yaml                                  # list the parts and what is missing
bsep cad configs/demo_3kN_40bar.yaml --part chamber nozzle            # build and check
bsep cad configs/demo_3kN_40bar.yaml --part chamber --voxel 0.4       # a quick look
bsep cad configs/demo_3kN_40bar.yaml --set ring_style=liner --params my_params.json
```

The command ends with 0 when every check passes, 1 when one fails and 2 when a part could not be built.

<a id="mesh-folder"></a>
### Where the meshes go

A full assembly takes several hundred MB. The oldest builds are removed when the folder passes its limit. Only folders that the software made itself are ever removed.

| Environment variable | Default | Sets |
|---|---|---|
| `BSEP_CAD_OUT` | `out` in the build folder | folder for meshes and results |
| `BSEP_CAD_BUILD` | `~/picogk-builds/bsep` | folder for the generator |
| `BSEP_CAD_CACHE_GB` | 10 | limit in GB |

## Check by hand

The demo engine has 24 channels, 2.0 mm by 2.0 mm at 30° on the barrel. Across the flow they are \(2.0 \cos 30° = 1.73\) mm wide. A flat cut through the barrel cuts each one at a slant, which gives a hole of 4.03 mm². A test builds the ring with voxels of 0.2 mm and finds 24 holes within 3 % of that. It runs only where the generator is installed.

The volumes of the three surface files agree with integrals along the contour within 0.01 % for the gas, 0.2 % for the liner and 0.5 % for the channels.

## Not covered

- STEP files. Voxels give a mesh
- Overhangs on the skirt of the head manifold and on channel roofs just above the throat can fail on some designs
