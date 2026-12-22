---
stage: structure
facts:
  Compares: "The one-dimensional wall of the [cooling march](../models/regen-cooling.md) and the [stress check](../models/structures-chamber.md) with a two-dimensional finite-element solution"
  Result: At the throat the march reads about 50 K low for the hottest point, and the stress check reads 6 % low
  Code: "`tools/verify_wall2d.py`, `tools/verify_wall_fea.py`, results in `data/verification/`"
moved:
  the-solver-against-exact-solutions: [solver-verification, 1-d-model-vs-2-d-identical-constant-inputs, abaqus-pack-for-the-cfd-host, independent-cross-check-matlab-pde-toolbox-the-cfd-host, status]
  temperature: [findings]
  stress: [stress-screen-vs-2-d-thermo-elastic-fe]
---
# Wall in two dimensions

The cooling march sends the heat straight through the liner and treats a rib as a thin fin. A finite-element solution of the same section shows what that leaves out. Read this page before you compare the hot-wall temperature of a design with a material limit.

The section is half a channel pitch, cut square to the channel, with the liner, the rib and the closeout. Gas and coolant are those of the march at the same station. The demo engine is run without its silica layer and without radiation, because the finite-element tools have neither.

## Temperature

| Demo engine without silica | March | Finite elements, hottest point | Finite elements, mean |
|---|---:|---:|---:|
| Throat | 1,369 K | 1,417 K | 1,413 K |
| Injector end | 925 K | 1,085 K | 996 K |
| Exit | 1,045 K | 1,085 K | 1,084 K |

The hottest point lies over the rib, far from the coolant. The gap grows with the width of the rib. It is 48 K at the throat and 160 K at the injector end, where the ribs are 5.5 mm wide.

The heat flux of the march is up to 11 % above the finite-element value, so the march warms the coolant a little too much.

The mean in the table leaves out the closeout and the hottest point includes it. Without the closeout the hottest point at the throat is 1,428 K.

!!! warning "Allow for the rib"
    Add about 50 K to the peak hot wall of the march at the throat before you compare it with a material limit. Where the ribs are wider than about 3 mm, run **Wall section** on the [Structure stage](../guide/structure.md).

## Stress

Von Mises stress on the hot face over a rib. Both are elastic. A value above the yield strength shows how much strain the wall has to take, and is never reached as a stress.

| Demo engine without silica | Stress check | Finite elements | Stress check without a closeout |
|---|---:|---:|---:|
| Throat | 2,500 MPa | 2,671 MPa | 738 MPa |
| Injector end | 1,180 MPa | 1,142 MPa | 321 MPa |
| Exit | 1,592 MPa | 942 MPa | 208 MPa |

Both columns have a closeout of 1.0 mm, which is what the finite-element tool uses. The demo engine has 1.5 mm. At the throat the check reads 6 % low, which is on the unsafe side, because it uses the cooler wall temperature of the march. At the injector end it reads 3 % high and at the exit 69 % high, because it takes the closeout to be as cold as the coolant.

The cold closeout holds the hot liner back through the ribs, and that causes most of the stress. If `structures.closeout_thickness` is missing, this part is left out and the stress comes out three to five times too low.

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
