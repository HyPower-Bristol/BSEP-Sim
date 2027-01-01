---
stage: make
facts:
  Gives: A print check of any STL file, whichever program made it
  features: [C12]
  Known error: Walls and gaps within 0.001 mm on solids of known size. Trapped space within 3 % when it is closed and 8 % behind a neck
  Not covered: UNVALIDATED against a printed part
  Used in: "[Make](../guide/make.md), `bsep printcheck`"
  Code: "`bsep_sim/cad/stl_check.py`, `bsep_sim/server/stl_tasks.py`, tests in `tests/test_cad_stl_check.py`"
---
# Print check of an STL file

Checks a part before it goes to a metal powder printer. The file can come from any CAD program. Parts that `bsep cad` builds have [more checks](cad-parts.md#checks), because their design is known.

```bash
bsep printcheck part.stl
bsep printcheck part.stl --build=-z --wall 0.5 --gap 0.8 --json result.json
```

The command ends with 0 when every check passes, with 3 when one fails, and with 1 when none fails and one could not be made.

In the app it is the card **Check an STL**, on the branch of the same name of the Make stage.

## Checks

| Check | Limit | How it is measured |
|---|---|---|
| Closed mesh | closed | every edge belongs to two triangles, and all faces point outwards |
| One body | 1 | pieces that share no edge |
| Build height | 300 mm | in the build direction |
| Overhang | 0 mm² | faces more than 3° over 55° from vertical, or over the design's `limits.roof_min` read from vertical, in patches wider than 0.6 mm. Faces on the plate do not count. `--overhang` and the API take the angle from horizontal (35 for 55 from vertical) |
| Thinnest wall | 0.8 mm | from points on the surface straight into the metal, to the face across |
| Narrowest gap | 1.0 mm | the same, straight out of the metal |
| Space that powder cannot leave | 0 mm³ | a grid of metal and void cells, see below |
| Support | for information | straight columns under the largest overhang patches |

Apart from the overhang, which is the usual print limit or the design's, the limits are those of the [parts that the software builds](cad-parts.md#checks). They are usual values for powder bed printing. Ask your printer for theirs and enter them.

The result also lists the height and the overhang for six build directions.

An STL file holds no unit. It is read in mm unless you say otherwise. A file that is cut short is refused as incomplete.

## Walls and gaps

One point per mm² of surface is used, and 60,000 at most. Each sends a ray along the normal [@moller1997fast]. Two faces count as the sides of a wall or gap when they are within 30° of parallel, so the sharp edge of a wedge is not called a wall. A size that is short of the limit by up to 0.005 mm passes, because the triangles of a curved wall cut that much off it.

When nothing is near the limit, the size given is the least of 300 points and a smaller one can exist above five times the limit.

A thin spot smaller than the distance between points can be missed. The result gives that distance. Above 3 mm a large enough wall reads **Not checked**.

## Trapped powder

The part is cut into cells of an eighth of the narrowest gap, or larger ones when the part needs more than 40 million. Two kinds of space count as trapped:

- space with no way out
- space in which a ball as wide as the narrowest gap fits, with every way out too narrow for that ball

An opening is known to about three cells. When it is that close to the limit the check reads **Not checked**. It also does when the cells are larger than a third of the limit.

A long narrow channel passes when it is wide enough, although powder may still be hard to get out of it.

## Verification

| Solid | By hand | Result |
|---|---|---|
| Tube of 64 flats, radius 10 to 10.6 mm | wall 0.6 cos(π/64) = 0.5993 mm | 0.599 mm |
| The same | bore 20 cos(π/64) = 19.976 mm | 19.976 mm |
| Tube on its side, radius 10 to 14 mm, 30 mm long | overhang 30 × (10 × 1.466 + 14 × 1.204) = 946 mm², without the strip on the plate | within 2 % |
| Closed round cavity of radius 6 mm | 905 mm³ | within 3 % |
| The same with a bore of 0.4, 1.0 and 1.8 mm to the outside | trapped, at the limit, free | Fail, Not checked, Pass |
| Liner of the demo engine from `bsep export` | wall 0.8 mm, no overhang with the injector end down | 0.799 mm, 0 mm² |

The last file has 653,760 triangles and takes about 20 s and 2.6 GB of memory.

## References

<!-- references -->
