---
stage: make
facts:
  Decides: Print direction, channel roof shape and corner radius
  Gives: Print checks, channel sections, mass, jacket volume, purge time and CAD files
  Command line: "`bsep export`, `bsep mass`, `bsep datasheet`, `bsep cad`"
  Theory: "[Mass and volumes](../models/mass-volumes.md), [Export files](../models/geometry-export.md), [Printable CAD parts](../models/cad-parts.md), [Roughness by print angle](../models/heat-roughness-orientation.md)"
moved:
  set-the-print-limits: [the-roof-angle, overhang]
  weigh-it: [mass-and-volume, mass]
  get-files-for-cad: [export]
  check-ribs-channels-and-liner: [results]
  build-printable-parts: [printable-parts]
---
# Make

This stage checks whether the cooled chamber can be printed, and gives its mass and the files for CAD. It covers the liner, ribs and closeout. The flange, the ring manifolds and the injector plates are drawn on the CAD parts page.

<figure markdown>
![The Overhang page of the Make stage with the engine coloured by the overhang of the channel roof](../img/app/make.webp)
<figcaption>The Overhang page of this stage, with the demo engine coloured by the overhang of the channel roof.</figcaption>
</figure>

| Branch | Use it to |
|---|---|
| :app-printability: | set the print limits and compare the channels with them |
| :app-geometry: | read dimensions, channel sections, areas and volumes |
| :app-cad_export: | save contour, channels and surfaces for CAD |
| :app-mass: | weigh the shell, and find the time to fill and purge the jacket |
| :app-freeze_card: | hand the finished design to test mode |
| :app-cad_parts: | build solid parts for the printer |

## Set the print limits

A channel is a hole inside the part, and the metal over it is built on nothing. If the roof is steep each layer rests on the one below. If it is close to horizontal it sags into the channel.

<figure markdown>
![Channels at helix angles of 0, 30 and 60 degrees with the angle of the roof from horizontal](../img/diagrams/roof-angle.svg){.diagram}
<figcaption>The helix angle sets how steep the roof is where the wall is straight.</figcaption>
</figure>

The app gives the overhang from vertical: 0° is a vertical wall and 90° is a flat ceiling, so larger is harder to print. The config file holds the same angle from horizontal, as in the drawing above. The two add up to 90°, so a roof at 60° in the file reads 30° of overhang.

1. Open :app-printability:. A size without a limit reads NOT CHECKED. The demo engine has limits for the channel and the liner only.
2. Press **Set the usual print limits**. It fills in the missing ones for a laser powder bed: a rib of 0.8 mm and an overhang of 55°, which is `limits.roof_min` of 35° in the file.
3. Ask your printer for their values, and type those in.

<figure markdown>
![How much of each print limit the demo engine uses](../img/app/make-limits.webp)
<figcaption>The demo engine with the usual limits.</figcaption>
</figure>

The bars show how much of each limit is used. The liner of the demo engine is at 100 %, because it is 0.8 mm thick and 0.8 mm is the limit.

## Check the overhang

Open :app-overhang:. On the straight part of the engine the overhang of a flat roof equals the helix angle. **Try other helix angles** shows what a change costs.

| Helix | Largest overhang | Thinnest rib | Hot wall, peak | Δp jacket | Spare fuel pressure |
|---:|---:|---:|---:|---:|---:|
| 0° | 0° | 2.11 mm | 1,203 K | 4.2 bar | 18.3 bar |
| 15° | 15° | 2.04 mm | 1,193 K | 4.8 bar | 17.7 bar |
| **30°** | **30°** | **1.83 mm** | **1,164 K** | **7.4 bar** | **15.1 bar** |
| 45° | 45° | 1.49 mm | 1,119 K | 16.5 bar | 6.0 bar |
| 60° | 60°, over the limit | 1.05 mm | 1,063 K | 68.8 bar | −46.3 bar |

A larger helix cools better, prints worse and needs more pressure. For the demo engine the pressure gives out before the printer does.

## Check ribs, channels and liner

Open :app-ribs:. The narrowest rib is at the throat, where the engine is thinnest.

<figure markdown>
![Rib, channel and liner size along the engine against their limits](../img/app/make-print.webp)
<figcaption>Ribs, channels and liner along the demo engine. The dashed lines are the limits.</figcaption>
</figure>

**Try other channel counts** runs the design with more and with fewer channels.

| Channels | Thinnest rib | Hot wall, peak | Δp jacket |
|---:|---:|---:|---:|
| 17 | 3.08 mm | 1,168 K | 14.6 bar |
| **24** | **1.83 mm** | **1,164 K** | **7.4 bar** |
| 31 | 1.14 mm | 1,164 K | 4.4 bar |

The wall hardly notices the count, because the channels keep their size and the ribs give way. More channels save pressure until the ribs become too thin to print.

A corner radius prints better and takes flow area. With 0.2 mm the hot wall of the demo engine rises to 1,177 K, and with 0.4 mm to 1,185 K.

## Read the dimensions

:app-drawing: gives the lengths, diameters and angles. :app-section: draws the channel with its true shape at both ends, at the throat and at the cursor.

<figure markdown>
![Channel sections at the injector end, throat, exit and cursor](../img/app/make-sections.webp)
<figcaption>The channel at four places, drawn with its true shape. The last one follows the cursor.</figcaption>
</figure>

The width here is measured square to the flow. The input on the Cooling stage is measured around the engine, so it reads larger. On the demo engine 1.40 mm around the throat is 1.21 mm across the flow.

:app-volumes: splits the gas side into chamber, convergent and divergent part. The chamber has 69 % of the wall of the demo engine, so most of the area that has to be cooled is there and not at the throat.

## Get files for CAD

Open :app-cad_export:. Click a line of the table to look into the file before you save it.

| File | What is in it |
|---|---|
| Contour, CSV | inside wall, with x, radius and area ratio |
| Channels, CSV | width, height, liner, rib, pitch, helix angle and flow area at each station |
| Stations, CSV | heat flux, temperatures, pressure and speed of the cooling run |
| Contour, DXF | contour and jacket lines on their own layers, in mm |
| Contour, boundary-layer allowance, DXF | the wall moved outwards by the [boundary layer](../models/nozzle-moc.md#boundary-layer-allowance) |
| Design, YAML | the whole engine file, to open again or to share |
| Everything, ZIP | all of these with a summary and a note on the units |
| Surfaces, STL | gas volume, liner and channels as closed surfaces, in mm |
| Datasheet, PDF | one page for the design review, also as HTML |

There is no STEP file. The columns of each table are on the [export page](../models/geometry-export.md).

## Weigh it

<figure markdown>
![Mass of the liner, ribs and closeout](../img/app/make-mass.webp)
<figcaption>Mass of the cooled shell of the demo engine.</figcaption>
</figure>

The mass is a lower bound, because it holds only the parts that the software draws. Open :app-mass_parts: and press **Add a part** for the flange, the manifolds, the bolts and the injector body. A part given by volume takes the density of the liner, so give the mass of a part in another metal.

## Find the time to fill and to purge

:app-jacket_volume: gives the volume of the jacket and the fuel held in it, 23.2 mL and 18 g on the demo engine. At the design flow it fills in 0.03 s.

:app-purge: needs the nitrogen flow and the pressure in the jacket during the purge. No value is assumed. The answer takes the gas to push the liquid out like a piston, so a real purge takes longer.

## Hand it to the test team

:app-freeze: copies the design into [test mode](walkthrough-test.md), where you can enter the measured dimensions of the finished part. The page lists the sizes that go into the record and the state of every stage. A design can be frozen with open checks, and the record keeps them.

## Build printable parts

:app-cad_parts:, the last entry under Make, has a page for each part and draws the jacket, manifolds, flange and injector plates as solid parts. It checks each mesh for thin walls, blocked channels, leaks and overhangs before you download it. This needs extra software on a Mac or a Windows computer, which the page helps you install. See [Printable CAD parts](../models/cad-parts.md).

## Inputs

These are the inputs of the whole stage. Each branch shows the ones it uses.

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Print direction | `cooling.build` | nozzle up | Sets which side of the channel is the roof |
| Largest overhang, design | `cooling.roof_overhang_deg` | not set | Shapes the roof so that no part of it overhangs more. The file holds 90° less this value |
| Corner radius | `cooling.corner_fillet` | 0 | Rounds the channel corners, which also takes some flow area |
| Roof gable angle | `cooling.roof_gable_deg` | 0 | A pointed roof on every channel |
| Channel, print limit | `limits.channel_min` | at least 1 mm | Powder has to come out of the channel |
| Liner, print limit | `limits.liner_min` | at least 0.8 mm | |
| Rib and overhang limits | `limits.rib_min`, `limits.roof_min` | not set | |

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
