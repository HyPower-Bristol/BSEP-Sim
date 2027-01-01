---
stage: make
facts:
  Decides: Print direction, channel roof shape and corner radius
  Gives: Print checks, channel sections, mass, jacket volume, purge time, CAD files, outside features, mounting and pictures
  Command line: "`bsep export`, `bsep mass`, `bsep datasheet`, `bsep cad`"
  Theory: "[Mass and volumes](../models/mass-volumes.md), [Export files](../models/geometry-export.md), [Printable CAD parts](../models/cad-parts.md), [Roughness by print angle](../models/heat-roughness-orientation.md)"
---
# Make

This stage checks whether the cooled chamber can be printed, and gives its mass and the files for CAD. The print checks and the mass cover the liner, ribs and closeout. The flange, the ring manifolds and the injector plates are drawn on the CAD parts page. Under **On the outside** you [shape the finished engine](#shaping-the-finished-engine), and the last page, [Print check](#print-check), shows it standing on the build plate.

The main picture stays on every page. Under it, most pages have drawings and close-ups of their own, such as one lug with its dimensions or the channel roof as it is printed. A drawing opens larger with **Larger**, and a 3-D picture turns when you drag it.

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

The usual limit for a laser powder bed is an overhang of 55°, held as `limits.roof_min` of 35°. Ask your printer for theirs. A design without a limit reads NOT CHECKED, and **Set the usual print limits** fills in the missing ones. Every page of the app and every check gives the overhang from vertical against this one limit. The one exception is the check of a built [CAD part](../models/cad-parts.md#checks), which is held to 45° from vertical, or to your limit where that is stricter, because the parts are drawn to it. The printed channel has more overhang than its sections. [Print limits](../models/print-limits.md) explains why, and the table on the right shows both.

Make shows an amber triangle while Cooling or Structure fails, with the reason in the bar: an engine that fails there is not ready to make, whatever its print checks say.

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
| **Demo engine, helix 30°** | **30°** | **981 K** | **10.2 bar** |
| Straight channels | 0° | 1,008 K | 5.8 bar |
| Helix 45° | 45° | 949 K | 23.0 bar, more than the supply has |
| Helix 60° | 60°, over the limit | 907 K | 95.5 bar, more than the supply has |
| Corner radius 0.2 mm | 30° | 991 K | 9.8 bar |
| Corner radius 0.4 mm | 30° | 997 K | 10.3 bar |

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

**CAD export** lists every file with a look into it before you download it.

| File | What is in it |
|---|---|
| Contour, csv | inside wall: x, radius, area ratio and segment, in mm |
| Channels, csv | width, height, liner, rib, pitch, helix angle and flow area at each station |
| Stations, csv | heat flux, temperatures, pressure and speed of the cooling run |
| Contour, dxf | contour and jacket lines for CAD, on their own layers, in mm |
| Contour, boundary-layer allowance, dxf | the wall moved outwards by the [boundary layer](../models/nozzle-moc.md#boundary-layer-allowance) |
| Design, yaml | the whole engine file, to open again or to share |
| Everything, zip | the files above with a summary |
| Surfaces, stl | gas volume, liner and channels as closed surfaces, in mm |
| Datasheet, pdf | the engine on one page, also as HTML |

The STL files come from **Write** on the Surfaces line, then **Download** beside each file, with its size. `bsep export` writes the contour, channel and STL files too. A downloaded file is named for the design and the part, for example `demo_3kN_40bar_gas.stl`. There is no STEP file. The columns of each table are on the [export page](../models/geometry-export.md).

### Printable parts

**CAD parts**, under Make, has a page for each part and draws the jacket, manifolds, flange and injector plates as solid parts. It checks each mesh for thin walls, blocked channels, leaks and overhangs before you download it, and shows the size of each file. This needs the [.NET 9 SDK](https://dotnet.microsoft.com/download/dotnet/9.0) on an Apple silicon Mac or a Windows computer. The page says what is missing and helps you install it. For the file you print, choose 0.1 mm under **Voxel size**: each part then says how long it takes, how large its file gets and how much memory it needs, and one that does not fit in memory is not started. See [Printable CAD parts](../models/cad-parts.md).

:app-freeze: copies the design into [test mode](walkthrough-test.md), where you can enter the measured dimensions of the finished part.

## Shaping the finished engine

These pages add to the outside of the engine or change how it is drawn. Each is off until you switch it on, and is saved with the design. None changes a result of the simulation.

| Page | Adds | In the CAD parts | Strength |
|---|---|---|---|
| [Fittings](#fittings) | coolant inlet and outlet fittings, and ports to match | ports yes, fittings as a separate file | NOT CHECKED |
| [Fuel outlet](#fuel-outlet) | the way the fuel reaches the injector | yes, except the topology version | [partly checked](#mount-and-flange-strength), UNVALIDATED |
| [Body features](#body-features) | throat ribs, scalloped flange, flange size, ring ribs | yes, except the ring ribs | [checked](#mount-and-flange-strength), UNVALIDATED |
| [Pictures and video](#pictures-and-video) | looks and exports | no | not used |
| [Mounting](#mounting) | lugs, struts, thrust plate, gimbal, trunnions | lugs and pins | [checked](#mount-and-flange-strength), UNVALIDATED |
| [Isogrid](#isogrid) | rib patterns on the outer shell | yes | checked in Functional mode, UNVALIDATED |
| [Engraving](#engraving) | lettering, logos, patterns | yes | [partly checked](#mount-and-flange-strength), UNVALIDATED |

The CAD parts with these features print without support: the overhang check on a demo engine built at a mixture ratio of 1.2 finds none with any mount, any rib pattern or lettering. Open the 3-D view to see a feature. The pictures below show the demo engine.

## Fittings

**Fittings** puts a fitting on each coolant port. Choose a size from 1/4 to 3/4 inch and a thread, male NPT or male BSPP.

![The demo engine with a 1/2 NPT inlet fitting and a G 3/8 outlet fitting](../img/app/make-fittings.webp)

The size sets the port, too. In the CAD parts and in the 3-D view the tapped hole and its boss are made for the thread you chose, and the boss moves out until a spanner fits round the fitting. With no fitting chosen, a port is tapped G 1/2, or smaller on a small engine.

The card checks the metal round each thread and the room for the spanner, and gives the coolant speed in the fitting. It does not check the stress from the pressure or from tightening the thread (NOT CHECKED). The fittings are bought parts, so they are never part of a printed mesh and the mass leaves them out. **Save the fittings, STL** gives them in the coordinates of the CAD parts, and the **Engine assembly** page shows them in place.

The shape is a plain one made from the standard thread sizes. To use a maker's model, put its STL or STEP file in `~/.bsep-sim/fittings` and pick it under **Shape**. Choose its size and thread as well, because the file does not change the port. More on the [CAD parts page](../models/cad-parts.md#fittings).

## Fuel outlet

**Fuel outlet** sets how the fuel leaves the cooling jacket: by an outside port and fitting, or by a manifold built into the engine that feeds the injector. The built-in manifold is drawn only when the coolant leaves the jacket at the injector end. It is a tapered ring with round transfer passages, and its sizes follow from the channel flow area unless you type your own.

| Version | What it is |
|---|---|
| Simple | the automatic sizes |
| Shape-tuned | a larger ring and larger passages, chosen by hand and with CFD |
| Topology optimised | a stored shape from topology optimisation, for the demo engine only |

<figure markdown>
![The fuel outlet card with the built-in manifold and its stored CFD result](../img/app/make-fuel-outlet.webp)
<figcaption>The built-in manifold with the stored 3-D flow check of the demo engine at a mixture ratio of 1.2.</figcaption>
</figure>

**Check the flow** shows the 3-D CFD result for the shape and can colour it by wall pressure or speed. A shape without a stored result can be run on your computer if OpenFOAM is installed. **Fuel through the built-in manifold** is a video of streamlines in the ring of the demo engine at a mixture ratio of 1.2. It says so when the chamber pressure, mixture ratio, nozzle size or channel count of your design differ. UNVALIDATED. **Compare the versions in 3-D** puts the three side by side.

<figure markdown>
![The simple, shape-tuned and topology-optimised manifolds side by side with their CFD numbers](../img/app/make-manifold-compare.webp)
<figcaption>The three versions for the demo engine at a mixture ratio of 1.2.</figcaption>
</figure>

The stored flow runs below were made for the demo engine at a mixture ratio of 1.2. The ring of the demo engine at 1.0 differs a little, so the app shows no stored result for it.

| Demo engine at O/F 1.2, finer mesh | Simple | Shape-tuned | Topology |
|---|---:|---:|---:|
| Total pressure lost | 0.58 bar | 0.49 bar | 0.29 bar |
| Channel flows differ by | 0.8 % | 0.4 % | 0.7 % |
| Two mesh sizes agree | yes | yes | no |
| Averaging settled | yes | no | no |

The CAD parts build the choice you make here. The outside port is a tapped boss beside the chamber. The built-in manifold has a pointed roof so that it prints, and passages through the flange, and the injector face plate gets a hole at each. The plate needs a seal inside and outside those holes. The topology-optimised shape cannot be printed. See [the CAD parts page](../models/cad-parts.md#fuel-outlet).

All three are UNVALIDATED. The shell stress of the first two has a hand [strength check](#mount-and-flange-strength), and the CFD was run without the printed roof. The method and the full numbers are on [Fuel manifold CFD](../verification/collector-cfd.md).

## Body features

**Body features** adds throat supports, which are outside ribs across the throat, and scallops cut into the rim of the flange. No calculation here says whether your design needs the ribs. Ribs are shortened if needed to stay between the manifold rings, and the card says so. How they are drawn is on the [CAD parts page](../models/cad-parts.md#body-features), and the fields are under [`body`](../reference/design-file.md#body).

<figure markdown>
![Throat ribs and a scalloped flange on the demo engine, with their settings](../img/app/make-body.webp)
<figcaption>Four ribs and a scalloped flange with the default sizes.</figcaption>
</figure>

Three more settings shape the flange and the rings. Leave one blank for its default.

| Setting | Config field | Range | Blank |
|---|---|---|---|
| Flange thickness | `body.flange_t` | 4 to 30 mm | 8 mm |
| Bolts | `body.bolts` | 4 to 36 | 6 |
| Thin ribs round each ring | `body.ring_ribs` | 0 to 120 | set from the size of the wall. 0 is none |

The thickness and the bolt count change the CAD parts too. The ring ribs are drawn only in the [Full render look](#the-full-render-look).

The bolt holes must stay 1.5 hole diameters from the scalloped edge, and the page shows it. The scalloped flange and the direct stress in the ribs have a [strength check](#mount-and-flange-strength). Bending of the ribs is NOT CHECKED.

## Pictures and video

**Pictures and video** sets the look of the 3-D view: simple view, metal or full render. **Export a picture or video** saves a 3840 x 2160 picture or a turntable video of 1920 x 1080. The metal and [full render](#the-full-render-look) looks draw the finished engine in the Plain colour. It is a look model that the CAD parts do not build.

<figure markdown>
![The demo engine in the full render look](../img/app/make-full-render.webp)
<figcaption>The full render look.</figcaption>
</figure>

With Blender 4.0 or later installed, the same page also renders a picture, a turntable or a 50 s build-up video of the same engine with traced light. The build-up video puts the engine together from the pieces of its own solid, with close-ups of the channel ends, the throat, the flange, a thread with its fitting, and the engraving. Its labels carry numbers of the design. Its coolant streaks follow the real channels, but their speed and colour are illustrative. Cut engraving is left out of it. It takes minutes to hours without a graphics card Blender can use. Pictures and videos made in the app itself work in Chrome and Firefox. Firefox saves video as WebM and the others as MP4. They also work in WebKit, the engine inside Safari, on Linux. Safari itself is untested. More on the [CAD parts page](../models/cad-parts.md#looks-pictures-and-video).

### Build-up animation

**Play the build-up** puts the open design together piece by piece in the 3-D view under a moving camera. The button on this page also turns the [Full render look](#the-full-render-look) on. With the [solid engine](#the-full-render-look), the contour is drawn and revolved first. Then come the inner wall, the channels one after another round the engine, the ribs between them and the outer wall with its manifolds. The coolant flows. The flange, mounts, ribs, ports, fittings and engraving follow. Every piece is the finished engine's own surface, so nothing is swapped at the end. In the simple view, or without the solid engine, the pieces are the simpler solids of the 3-D view and an injector plate is shown. It takes 30 s, with play, pause and a time slider. **Save video** records it at 1920 x 1080 in the look chosen for the view.

<figure markdown>
![Coolant running through the channels of the demo engine in the build-up animation](../img/app/make-build-up.webp)
<figcaption>The coolant step. Colour is coolant temperature.</figcaption>
</figure>

The coolant is drawn as streaks on a dark background. Their colour is the coolant temperature and their speed and length follow the coolant velocity at each station, both from the cooling results. The flow is slowed by the factor written on the picture. Without cooling results the step is left out. Only the first cooling circuit is drawn. The animation shows how the parts fit together. It is no guide to the order of manufacture.

## Mounting

**Mounting** chooses how the engine is held and gives the loads that follow from statics.

| Kind | What it is | Demo engine, 3,000 N |
|---|---|---|
| Side lugs | lugs on the chamber wall that bolt to the frame | 1,500 N on each of 2 |
| Struts | pads on the chamber and struts to a ring on the frame | 766 N along each of 4 |
| Thrust plate | a separate plate on the back of the flange | 500 N on each of 6 bolts |
| Gimbal | a pivot above the injector and two actuators | 2,989 N axial and 261 N side at 5 degrees of swing |
| Trunnions | two pins on the chamber and one actuator | swing about one axis |

<figure markdown>
![A gimbal mount on the demo engine with its loads and swing check](../img/app/make-mounting.webp)
<figcaption>A gimbal mount. The card gives the loads and the room needed to swing.</figcaption>
</figure>

<figure markdown>
![Close-ups of the lug, the pivot, the swing and the flange](../img/app/make-views.webp)
<figcaption>The drawings under the main picture follow the kind of mount and its sizes.</figcaption>
</figure>

In a wide window the drawings stay beside the inputs on **Mounting**, **Body features**, **Isogrid** and **Engraving**, and under them on **Fittings** and **Fuel outlet**. They follow a moment after you stop typing. Click an input to mark its size in the drawings, or click a size to go to its input.

A gimbal or trunnion mount also checks the actuators against the flange and rings over the whole swing. The thrust plate and the pivot head can be saved as STL. Equal sharing of load is assumed, with no friction, inertia, thrust offset or vibration. The mount parts have [strength checks](#mount-and-flange-strength), UNVALIDATED. The rules are on the [CAD parts page](../models/cad-parts.md#mounting).

## Isogrid

**Isogrid** puts a rib pattern on the outer shell: triangles, rectangles, diamonds or hexagons. The channel closeout under it is never cut into. **Look only** draws the pattern and leaves its strength NOT CHECKED. **Functional** also checks buckling of the shell and of a skin pocket, rib crippling and yield, under the loads you give. Spiralled and hexagonal patterns are not checked.

<figure markdown>
![A triangular rib pattern on the demo engine with its checks](../img/app/make-isogrid.webp)
<figcaption>The default triangles on the demo engine in Functional mode.</figcaption>
</figure>

**Find the least mass** searches cell count, rib size and added skin for the lightest pattern that passes every check, keeps the wanted stiffness and can be printed. The checks are UNVALIDATED, with no test to compare with. The equations are on the [CAD parts page](../models/cad-parts.md#isogrid).

## Engraving

**Engraving** puts text, an SVG logo, a pattern or one of six drawings of our own on the engine, raised or cut in. The card warns when a stroke is too thin to print, a mark is too deep, it runs off its surface or a cut leaves too little wall over the channels. The two print limits are your workshop's settings. Cut marks under coolant pressure have a [strength check](#mount-and-flange-strength). See [Engraving](../models/cad-parts.md#engraving).

A design holds up to 20 marks, and each can be repeated up to 48 times round the engine. Set **Copies round** to 0 to draw as many as fit, which is how a new band starts. A band is never drawn more often than it fits, so its repeats meet and do not overlap.

| Where | In the CAD parts |
|---|---|
| Chamber wall, nozzle, flange edge | yes |
| Nozzle end face, mount lug, injector-end ring, nozzle-end ring | no, full render only |

The drawings are flow lines with rolled-up eddies, a band of shock diamonds, a suspension bridge, a data plate with the numbers of the open design, a nozzle with shock diamonds and an injector rosette. Set one under **Add artwork**, or as `art` of a mark in the config file.

![Lettering cut into the chamber wall, with the warning on the wall left under it](../img/app/make-engraving.webp)

## Mount and flange strength

**Mounting**, **Body features**, **Engraving** and **Fuel outlet** (built-in manifold) show strength checks under their inputs. Each row reads PASS, FAIL or NOT CHECKED and updates as you edit. All of them are UNVALIDATED: they are hand formulas with no test data behind them.

A row reads NOT CHECKED until it has what it needs. With three or more of them, the page says how many checks a few values would run and marks those boxes in yellow. Press a name to go to its box. The full list stays under **Every check that is NOT CHECKED, and why**. These are the inputs:

| Input | Config field | Needed for |
|---|---|---|
| Load factor on thrust, busiest lug over an equal share | `mount.load_factor`, `load_share` | optional, 1 if left alone |
| Random vibration level, natural frequency, engine mass | `mount.vibration_asd`, `natural_frequency`, `engine_mass` | optional, adds a 3 sigma load by Miles' equation |
| Pin bolt clamp | `mount.pin_clamp` | optional, lug seating faces |
| Temperature of the printed lugs | `mount.temperature` | lugs, seating faces, wall and trunnion pins |
| Actuator stall force | `mount.actuator_force` | gimbal and trunnion |
| Strengths and modulus of the separate parts | `mount.part_yield`, `part_uts`, `part_E` | pins, struts, thrust plate, pivot head |
| Vehicle bracket or bulkhead thickness and strengths | `mount.vehicle_t`, `vehicle_yield`, `vehicle_uts` | the vehicle's side of each joint |
| Frame bolt strengths | `mount.bolt_proof`, `bolt_uts` | thrust plate (class 8.8 is 580 and 800 MPa) |
| Temperature for the body checks, rib load | `body.temperature`, `rib_load` | scalloped flange and ribs (rib load blank: the thrust) |
| Seal diameter and flange screws | `structures.flange`, under Structure, Joint and face plate | scalloped flange and the screws under a gimbal |
| Wall temperature under cut marks | `engraving.temperature` | cut marks |
| Manifold shell temperature | `collector.temperature` | built-in manifold |

Never passed: the chamber wall under lugs as a whole (only its bending between the channel ribs can be worked out, and can only fail), bending of the bulkhead and of the ribs, fatigue, marks cut in the flange rim and the topology manifold. The [method and factors](../models/cad-parts.md#mount-and-flange-strength) are on the model page.

## Print check

The last page of the stage shows the finished engine nozzle up on the build plate, as it is printed, with its mounts, ports, ribs and lettering. An arrow gives the build direction. Turn it by dragging, cut it open, colour the overhang, or move the slider to stop at any layer. **Play the print** grows the engine layer by layer. The newest layer glows, and each problem lights up with its name when the print reaches it. Play goes slower there, so there is time to read it.

<figure markdown>
![The finished engine standing nozzle up on the build plate, with the verdict and the checks beside it](../img/app/make-print-check.webp)
<figcaption>The demo engine with side lugs, before its part is built. Nothing is passed yet.</figcaption>
</figure>

Until the **Engine assembly** is built as a part, the picture is a look model, whose flange outline, ribs and lips can differ from the part, and the verdict reads NOT CHECKED. **Build the engine part** makes the part, which needs PicoGK on a Mac or Windows. The page then lists its checks in groups:

| Group | What it holds |
|---|---|
| Fits the printer | width and height against the plate size and build height that you enter. They are kept in this browser and not in the design |
| Holds itself up | overhang, and support that would be needed |
| Walls and channels | thinnest liner, rib and outer wall, narrowest channel, and the print limits of the design |
| Solid, sealed and free of powder | closed surface, one piece, no closed hollows, powder can leave, coolant sealed |
| Lettering | each mark against the smallest stroke and the deepest cut |
| Ports and bolts | ports, fittings and bolt holes |

A problem with a known place has a number in the list and the same number on the metal. Press it to fly there. A ring round the engine means that only the height is known.

| Verdict | Meaning |
|---|---|
| Not ready to print | at least one check fails |
| NOT CHECKED | the part is not built, or there is no cooling jacket to print |
| Not a pass yet | nothing fails, but some checks could not be made |
| Ready for a trial print | every check was made and passes |

Mount, rib and flange strength is listed but is not part of this verdict. A pass is no promise that the print comes out well: warping, residual stress and the printer's own settings are not checked here. Inspect the finished part.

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

## The Full render look

The Plain colour shows the engine as a finished part, in the Metal look by default. Choose **Full render** from the list at the top of the 3-D view for a studio light on a dark ground. Both draw one solid with true surfaces: flange with bolt holes and seal groove, channel wall, both manifold rings, throat fins, thin ring ribs, mount lugs, threaded ports with fittings and engraving, joined with rounded roots. It follows the numbers of the design. A new shape takes up to a minute. Until then the Metal look shows the engine's own parts and the Full render look a quick draft. A design that gives no outer wall thickness is drawn with 1 mm, and one whose manifold rings are too large for the CAD parts is drawn with smaller rings. The caption says so in both cases. Finished shapes are kept on disk, and a change that does not touch the shape does not build it again. Cut the engine open, hide a part or choose a result, and the Metal look shows the engine's own parts, which carry the result colours. In the Plain colour they stand with the flange and the two manifold rings of the CAD parts, which carry the port bosses. To zoom with the wheel, click the picture first. Until then, and once the pointer leaves it, the wheel scrolls the page. Ctrl or Cmd with the wheel zooms at once.

The solid engine needs one more package:

```bash
pip install -e '.[solid]'        # in the BSEP-Sim folder
```

Without it, or when a design cannot be built by its geometry kernel, the view shows an earlier, simpler body and the caption under the view says why.

It is a look model. The CAD parts are still the ones to print, and nothing decorative on it is strength checked. [What differs from the CAD parts](../models/cad-parts.md#solid-engine-of-the-full-render) is listed on the model page. `configs/showcase_4kN.yaml` is a made-up example that shows most of it. Its strength checks use data for wrought CuCrZr. No printed metal is covered. Its hot wall stays elastic from fire to fire. The engravings on the chamber, nozzle and flange are inside the print limits of the CAD parts, and the others are drawn in the full render only.

For a path-traced picture or a turntable video, use **Pictures and video** on this stage. That needs Blender on the computer running the app.
