---
stage: make
no_source: "the page describes a measurement of the user's own file"
facts:
  Gives: The hot-wall contour and the cooling channels of a chamber, read from its STL file
  features: [C11]
  Known error: On the demo engine within 0.02 mm of the design for every size and 0.7° for the helix
  Not covered: Channels of uneven size or spacing, and the shape of a channel's corners and roof
  Used in: "[Make](../guide/make.md), `bsep readstl`"
  Code: "`bsep_sim/cad/stl_geometry.py`, tests in `tests/test_cad_stl_geometry.py`"
---
# Read a chamber from an STL file

A chamber drawn in a CAD program can be read back into the simulation from its STL file. This shows whether the drawing matches the design. It also gives a starting design for an engine that exists only as a drawing.

```bash
bsep readstl chamber.stl --compare my_engine.yaml -o my_folder
bsep readstl liner.stl --axis y --injector high --step 0.5
```

In the app it is the card **Read a chamber from an STL** on the Make page. The package `trimesh` is needed, which `pip install "bsep-sim[cad]"` brings.

## What it gives

One row per cut, 1 mm apart unless you say otherwise. The columns are those of the [channel export](geometry-export.md#channels_c0csv), so the two files can be put side by side.

| Result | Meaning |
|---|---|
| Hot wall | radius of the bore. The throat is x = 0 and the injector side is negative |
| Liner, height | square to the hot wall |
| Width | round the engine at the channel floor, the mean over the height |
| Helix | angle to the engine axis at the channel floor |
| Number | channels found at that cut |

**Use the contour in the design** replaces the hot wall of the open design, as a [contour import](contour-import.md) does. **Use the channel sizes** writes the number, the helix, and the width, height and liner at the injector, the throat and the exit. Between those three places the design has its own law. Read the file again to see how well it fits.

## How it reads

1. The part is cut square to the engine axis. Rays go out from the axis in each cut, 2,879 of them.
2. The first surface is the hot wall, the next is the channel floor or the outside, and the one after is the channel roof.
3. Hollows that repeat evenly round the engine are channels. Bolt holes, ports and rings do not repeat like that, so those cuts are left without channel sizes and the result says where.
4. A liner without its closeout has ribs that stand free. Its channels are read between the ribs, with the height of the ribs.
5. The turn of the pattern between two cuts close together gives the helix.

The engine axis is taken along the longest side, and the injector at the end where the bore changes least. The result states both, and you can set them.

Bodies that touch, such as a liner inside its closeout, can be in one file. Gaps and skins thinner than 0.03 mm are taken as contact.

## Verification

| Shape | By hand or by design | Read |
|---|---|---|
| Jacket with a 12 mm bore, 1 mm liner and 8 channels 2 mm high of 20°, turning by 0.02 rad/mm | width 4.862 mm, helix 14.57° | within 0.02 mm and 0.05° |
| The same without a closeout and without a turn | height 2 mm, liner 1 mm | within 0.01 mm |
| Demo engine from its own [surface export](cad-parts.md#stl-of-the-design-surfaces), 260 cuts | the design | see below |

Largest difference on the demo engine:

| Hot wall | Liner | Height | Width | Helix | Number |
|---:|---:|---:|---:|---:|---:|
| 0.019 mm | 0.012 mm | 0.010 mm | 0.007 mm | 0.6° | 0 |

The same file laid along another axis and mirrored gives the same differences. No file from another CAD program has been read in the tests.
