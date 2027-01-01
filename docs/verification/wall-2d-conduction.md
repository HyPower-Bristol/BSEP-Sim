---
stage: structure
facts:
  Compares: "The one-dimensional wall of the [cooling march](../models/regen-cooling.md) and the [stress check](../models/structures-chamber.md) with a two-dimensional finite-element solution"
  Result: At the throat the march reads 48 K low against a flat section and 28 K low against the ring section of the app, and the stress check reads 4 % low
  Code: "`tools/verify_wall2d.py`, `tools/verify_wall_fea.py`, results in `data/verification/`"
moved:
  the-solver-against-exact-solutions: [solver-verification, 1-d-model-vs-2-d-identical-constant-inputs, abaqus-pack-for-the-cfd-host, independent-cross-check-matlab-pde-toolbox-the-cfd-host, status]
  temperature: [findings]
  stress: [stress-screen-vs-2-d-thermo-elastic-fe]
---
# Wall in two dimensions

The cooling march sends the heat straight through the liner and treats a rib as a thin fin. A finite-element solution of the same section shows what that leaves out. The numbers here are those of a flat section. The [ring section](../models/heat-wall-section.md) that the app uses has the right area and gives a smaller gap. Read this page before you compare the hot-wall temperature of a design with a material limit.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

The section is half a channel pitch, cut square to the channel, with the liner, the rib and the closeout. Gas and coolant are those of the march at the same station. The demo engine is run without its silica layer and without radiation, because the finite-element tools have neither. For a design that has one of them, or a coating, a fuel film, a rough hot wall or a heat-load table, the tools print a note and name it in the column `left_out` of the result.

## Temperature

| Demo engine without silica | March | Finite elements, hottest point | Finite elements, mean |
|---|---:|---:|---:|
| Throat | 1,369 K | 1,417 K | 1,404 K |
| Injector end | 925 K | 1,081 K | 975 K |
| Exit | 1,045 K | 1,082 K | 1,034 K |

The hottest point lies over the rib, far from the coolant. The gap is 48 K at the throat, where the ribs are 1.8 mm wide. It is 156 K at the injector end with ribs of 5.4 mm, and 36 K at the exit with ribs of 5.1 mm, so the width of the rib alone does not set it.

The section on this page is flat, so its hot face is as wide as the pitch at the channel floor. In the chamber the hot face is narrower. At the hottest point of the demo engine that accounts for 19 K of the 47 K between the flat section and the march, and the ring section gives 28 K.

The heat flux of the march is up to 8 % above the finite-element value, so the march warms the coolant a little too much.

The table includes the 1.5 mm closeout of the design. Without a closeout the hottest point at the throat is 1,428 K.

!!! warning "Allow for the rib"
    The march can read low, by 28 K at the hottest point of the demo engine, 74 K on the LOx and methane example, and more with wider ribs. The limit checks solve the [wall section](../models/heat-wall-section.md#the-hot-wall-against-its-limit) where that decides.

## Stress

Von Mises stress on the hot face over a rib. Both are elastic. A value above the yield strength shows how much strain the wall has to take, and is never reached as a stress.

| Demo engine without silica | Stress check in use | With the wall of the march | Finite elements | March wall, no closeout |
|---|---:|---:|---:|---:|
| Throat | 2,750 MPa | 2,687 MPa | 2,869 MPa | 738 MPa |
| Injector end | 1,748 MPa | 1,258 MPa | 1,241 MPa | 321 MPa |
| Exit | 1,835 MPa | 1,732 MPa | 1,033 MPa | 208 MPa |

The check takes the hottest point of the [ring section](../models/heat-wall-section.md) as its hot face. At the throat it reads 4 % low against this flat section, whose hot face is wider than the real one. At the injector end it reads 41 % high, because it puts the hottest point in place of the whole face. At the exit it reads 78 % high, also because it takes the closeout to be as cold as the coolant.

The cold closeout holds the hot liner back through the ribs, and that causes most of the stress. If `structures.closeout_thickness` is missing, this part is left out and the stress comes out about four times too low at the throat and the injector end, and eight times at the exit.

## The solver against exact solutions

**Slab.** For a plain wall with constant properties the FE T_wg 1818.182 K against an exact 1818.182 K.

**Grid.** For a throat section the T_wg max 1952.31 / 1952.49 / 1952.53 K at 24 / 48 / 96 elements across. The tools use 48.

**Plate.** For a free plate from 900 K to 500 K the FE hot-face hoop and axial stress −742.857 MPa against the exact −EαΔT/(2(1−ν)) = −742.857 MPa.

**Curved wall.** At the radii of a small engine a flat section reads 1.4 to 3.4 % low on hoop stress against the exact hollow cylinder.

**Heating with time.** The standard case NAFEMS T3 gives 36.60 °C, equal to its target.

## Against other programs

The finite-element wall was also compared with Abaqus and MATLAB, on a test case that this manual does not describe. That write-up was taken out when the manual moved to the demo engine. [Wall section in Abaqus](abaqus-wall-cell.md) gives the result and the files that are left.

## Limits

The section is a straight cut. It has no bend along the engine, no rounded corners and no plastic strain. The [3-D channel model](../models/fast-cht-sector.md) covers the temperature along the channel.

```bash
python tools/verify_wall2d.py data/verification/demo_bare.yaml     # the runs on this page
python tools/verify_wall_fea.py data/verification/demo_bare.yaml
```
