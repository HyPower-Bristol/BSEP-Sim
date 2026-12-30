---
stage: make
facts:
  Decides: Print direction, channel roof shape and corner radius
  Gives: Print checks, channel sections, mass, jacket volume, purge time and CAD files
  Command line: "`bsep export`, `bsep mass`, `bsep datasheet`, `bsep cad`"
  Theory: "[Mass and volumes](../models/mass-volumes.md), [Export files](../models/geometry-export.md), [Printable CAD parts](../models/cad-parts.md), [Roughness by print angle](../models/heat-roughness-orientation.md)"
---
# Make

This stage checks whether the cooled chamber can be printed, and gives its mass and the files for CAD. It covers the liner, ribs and closeout. The flange, the ring manifolds and the injector plates are drawn on the CAD parts page.

<figure markdown>
![The Make stage with the engine coloured by overhang and the print checks](../img/app/make.webp)
<figcaption>The Make stage with the demo engine, coloured by the overhang of the channel roof.</figcaption>
</figure>

<a id="the-roof-angle"></a>
## Overhang

A channel is a hole inside the part, and the metal over it is built on nothing. If the roof is steep each layer rests on the one below. If it is close to horizontal it sags into the channel.

<figure markdown>
![Channels at helix angles of 0, 30 and 60 degrees with the angle of the roof from horizontal](../img/diagrams/roof-angle.svg){.diagram}
<figcaption>The helix angle sets how steep the roof is where the wall is straight.</figcaption>
</figure>

The app gives the overhang from vertical: 0° is a vertical wall and 90° is a flat ceiling, so larger is harder to print. The config file holds the same angle from horizontal, as in the drawing above. The two add up to 90°, so a roof at 60° in the file reads 30° of overhang.

The usual limit for a laser powder bed is an overhang of 55°, held as `limits.roof_min` of 35°. Ask your printer for theirs. A design without a limit reads NOT CHECKED, and **Set the usual print limits** fills in the missing ones.

## Inputs

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Print direction | `cooling.build` | nozzle up | Sets which side of the channel is the roof |
| Largest overhang, design | `cooling.roof_overhang_deg` | not set | Shapes the roof so that no part of it overhangs more. The file holds 90° less this value |
| Corner radius | `cooling.corner_fillet` | 0 | Rounds the channel corners, which also takes some flow area |
| Roof gable angle | `cooling.roof_gable_deg` | 0 | A pointed roof on every channel |
| Channel, print limit | `limits.channel_min` | at least 1 mm | Powder has to come out of the channel |
| Liner, print limit | `limits.liner_min` | at least 0.8 mm | |
| Rib and overhang limits | `limits.rib_min`, `limits.roof_min` | not set | |

The shape of the channel changes the cooling as well as the printing. These were run on the demo engine one at a time.

| Change | Overhang on the straight wall | Peak hot wall | Jacket pressure drop |
|---|---:|---:|---:|
| **Demo engine, helix 30°** | **30°** | **1,164 K** | **7.4 bar** |
| Straight channels | 0° | 1,202 K | 4.2 bar |
| Helix 45° | 45° | 1,119 K | 16.5 bar |
| Helix 60° | 60°, over the limit | 1,063 K | 68.8 bar, more than the supply has |
| Corner radius 0.2 mm | 30° | 1,177 K | 7.0 bar |
| Corner radius 0.4 mm | 30° | 1,185 K | 7.4 bar |

## Results

<figure markdown>
![Overhang, rib, channel and liner size along the engine against their limits](../img/app/make-print.webp)
<figcaption>Every printed dimension along the engine. The dashed lines are the limits.</figcaption>
</figure>

| Check | What to look for |
|---|---|
| Overhang | below your printer's limit everywhere, or shaped with a gable |
| Rib between channels | thick enough to print. The narrowest place is the throat |
| Channel width and height | the smaller of the two, measured across the flow |
| Liner thickness | above the limit |
| Overhang by area | how much of the roof is close to the limit |

<figure markdown>
![Channel sections at the injector end, throat, exit and cursor](../img/app/make-sections.webp)
<figcaption>The channel at four places, drawn with its true shape. The last one follows the cursor.</figcaption>
</figure>

The width here is measured square to the flow. The input on the Cooling stage is measured around the engine, so it reads larger. On the demo engine 1.40 mm around the throat is 1.21 mm across the flow.

### Mass and volume

<figure markdown>
![Mass of the liner, ribs and closeout](../img/app/make-mass.webp)
<figcaption>Mass of the cooled shell of the demo engine.</figcaption>
</figure>

The mass is a lower bound, because it holds only the parts that the software draws. Add the others under **Extra parts**.

**Jacket volume** gives the volume of the jacket and the fuel held in it, 18 g on the demo engine. Give a nitrogen flow and pressure to get the time to push that fuel out. The answer assumes the gas pushes the liquid out like a piston, so a real purge takes longer.

## Export

| Button | File |
|---|---|
| Contour CSV | inside wall, with x and radius in mm |
| Channels CSV | width, height, liner, rib, pitch and helix angle at each station |
| Stations CSV | temperature, pressure and stress at each station |
| Contour DXF | contour and jacket lines for CAD, in mm |
| Contour DXF, boundary-layer allowance | the wall moved outwards by the [boundary layer](../models/nozzle-moc.md#boundary-layer-allowance) |
| Build the datasheet | the engine on one page, as PDF and HTML |
| Data zip | the contour and tables together |
| Design YAML | the config, to open again or share |

STL files of the gas volume, the liner and the channels come from **CAD parts**, card **Design surfaces**, or from `bsep export`. There is no STEP file. The columns of each table are on the [export page](../models/geometry-export.md).

### Printable parts

**CAD parts**, the last entry under Make, has a page for each part and draws the jacket, manifolds, flange and injector plates as solid parts. It checks each mesh for thin walls, blocked channels, leaks and overhangs before you download it. This needs extra software on a Mac or a Windows computer, which the page helps you install. See [Printable CAD parts](../models/cad-parts.md).

### Mount and flange strength

**Mounting** (lugs, struts, thrust plate, gimbal or trunnions) and **Body features** (scalloped flange) show a strength check under the shape inputs. Each row reads PASS, FAIL or NOT CHECKED and updates as you edit. All of them are UNVALIDATED: they are hand formulas with no test data behind them.

A row reads NOT CHECKED until it has what it needs, and the row names what is missing:

| Input | Config field | Needed for |
|---|---|---|
| Load factor on thrust | `mount.load_factor` | optional, 1 if left alone. Cover start transients, flight loads and vibration with it |
| Temperature of the printed lugs | `mount.temperature` | lugs and trunnion pins |
| Actuator stall force | `mount.actuator_force` | gimbal and trunnion |
| Strengths and modulus of the separate parts | `mount.part_yield`, `part_uts`, `part_E` | pins, struts, thrust plate, pivot head |
| Flange temperature | `body.temperature` | scalloped flange |
| Seal diameter and flange screws | `structures.flange`, in the design file only | scalloped flange and the screws under a gimbal |

The chamber wall under the lugs, the outside ribs and the bulkhead the engine bolts to are never checked. The [method and factors](../models/cad-parts.md#mount-and-flange-strength) are on the model page.

**Freeze as built** copies the design into [test mode](walkthrough-test.md), where you can enter the measured dimensions of the finished part.

## When a check fails

### Overhang over the limit

- Lower the helix angle. The wall gets hotter, so check the Cooling stage again.
- Set a roof gable angle, which makes the channel roof pointed.
- Turn the part over with **Print direction** if only one end fails.

### Channel or liner below the limit

Fewer, wider channels keep the flow area with a larger smallest dimension. [Cooling](cooling.md#print-limit) covers what that does to the wall.

## Command line

```bash
# contour and channel tables, DXF and STL
bsep export configs/demo_3kN_40bar.yaml -o my_folder
# mass, volumes and purge time with 2 g/s of nitrogen at 5 bar
bsep mass configs/demo_3kN_40bar.yaml --purge-mdot 0.002 --purge-p 5
# list the printable parts and what is installed
bsep cad configs/demo_3kN_40bar.yaml
# one page as HTML and PDF
bsep datasheet configs/demo_3kN_40bar.yaml
```

```yaml
cooling:
- build: nozzle_up
  roof_gable_deg: 0.0
  corner_fillet: 0.0             # m
```
