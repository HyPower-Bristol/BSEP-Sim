---
stage: make
no_source: "the page describes how the software makes solids"
facts:
  Gives: Solid parts of the cooled engine as STL files, each with a check of its mesh
  features: [C13, C12, C03]
  Known error: Volumes within 0.5 % of a hand calculation, channel sections within 3 %
  Not covered: No part has been printed from it. Stress and temperature are not mapped on the parts
  Command line: "`bsep cad`, `bsep export`"
  Code: "`bsep_sim/cad/`, tests in `tests/test_cad.py` and `tests/test_cad_injector.py`"
moved:
  check-by-hand: [hand-checks]
  not-covered: [not-done]
  install-the-generator: [what-is-needed]
  build-a-part: [parts]
  which-designs-can-be-built: [what-comes-from-the-design]
  what-the-checks-can-miss: [what-the-checks-cannot-see]
---
# Printable CAD parts

**CAD parts** is a page under [Make](../guide/make.md). It draws the open design as solid parts and checks each mesh for the faults that spoil a print. No result of the simulation changes.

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

Lengths are in mm. The injector face is at z = 0 and the exit is at the top. In the app, the **Surfaces** row of **Make**, **CAD export** writes the same files.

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
3. Read the checks, then download the STL. The button shows its size, and the file is named for the design and the part, for example `demo_3kN_40bar_coupon-ring.stl`.

| Part | Voxel | What it is |
|---|---:|---|
| Channel coupon ring | 0.1 mm | the first 20 mm of the jacket at the injector end |
| Flat plate | 0.1 mm | disc with the centre bore and the bolt circle |
| Chamber jacket | 0.2 mm | injector face to throat |
| Nozzle jacket | 0.2 mm | throat to exit |
| Head manifold | 0.2 mm | ring that collects the coolant at the injector end |
| Inlet manifold | 0.2 mm | ring that feeds the channels at the exit |
| Flange | 0.15 mm | disc with bolts, coolant outlet and channel ends |
| Injector face plate, LOx post plate | 0.1 mm | initial design of a coaxial swirl injector, from the [injector output](injector-geometry.md) |
| Engine assembly | 0.25 mm | all printed bodies in one |

A finished part is kept until the design, the voxel size or the generator changes.

**Final print.** The voxel list has a 0.1 mm choice for the file you send to the printer. Each part then says how long it should take, how large its file gets and how much memory it needs. The forecast is scaled from builds of the demo engine on a small Mac, where it was within a factor of two of every build. Once you have built the part at its default size, it is scaled from that build instead, so build that first. A part that needs more memory than the machine has is refused with both numbers. The whole engine at 0.1 mm is the usual case: build its parts one by one instead.

**Edges.** A sharp edge that runs across the voxels comes out as small steps. The added features (mounts, ribs, rib patterns) therefore have their edges broken by about 0.3 mm, and the lower rim of the inlet boss by 0.2 mm. A rib pattern leaves out a pocket that a lug, a mark or an end would cut to less than half. Letters keep sharp edges and look best at 0.1 mm.

### Which designs can be built

The design must have one cooling circuit with a `single` layout that runs from the injector to the exit. Otherwise the page gives the reason. When the injector plates cannot be drawn, every other part is built and the page gives the reason.

### Ring manifolds

| `ring_style` | How the ring meets the channels |
|---|---|
| `outer`, the default | the ring lies outside the closeout, and each channel opens into it through a slot |
| `liner` | the ring lies on the liner, and the ribs stop before it |

The rings and the outlet boss are filled into the body with a blend of `joint_blend` radius, 3 mm by default. The blend only adds metal. The inlet boss is blended from above only, because a fillet under it would not print. Its end toward the nozzle exit is domed, and the upper rim of its spot face is chamfered 0.5 mm. The lobe of the flange under the outlet boss is one blend radius wider than the boss.

With `liner` the demo engine has 39.5 mm of hot wall without ribs behind it. With `outer` it has none. The flange thickness, bolt size and other dimensions that a design does not carry are in `DEFAULTS` in `bsep_sim/cad/params.py`, and `--set` changes them.

### Helical channels at the throat

At the throat the wall curves along the axis, so a length of it inside the jacket is shorter than on the hot face. A helical channel lies at another angle there, and `angle_rule` says whether the drawing follows it.

| `angle_rule` | Width of a helical channel |
|---|---|
| `at_depth`, the default | the width of the design, square to the channel at every depth |
| `gas_wall` | narrower than the design where the wall curves. For a design whose widths were already raised to allow for it |

With `gas_wall` the demo engine loses up to 5 % of the width behind the throat, and 16 channels at 60° lose up to 13 %. The print check in `geometry/printcheck.py` has the same two rules. It reports the narrowest width beside the thinnest rib, with a limit of 1.0 mm. The curvature is averaged over 1 mm each way, so where two arcs meet the width can still be off, by 2 % on the demo engine and 5 % at 60°.

## Checks

| Check | Limit |
|---|---|
| Closed mesh, one body, no hidden voids | none allowed |
| Height of the build | 300 mm |
| Overhang more than 3° over 45° from vertical, or over the design's `limits.roof_min` where that is stricter | 0 mm² |
| Thinnest liner, closeout and rib | 0.8 mm |
| Channels open at every height | the number in the design. Where a channel divides, the count must double at the tip of the divider and stay doubled |
| Narrowest channel | 1.0 mm |
| Hot wall without ribs, or without coolant | 0 mm, and 2.5 mm of solid metal at the exit |
| Coolant sealed from the gas and the outside | sealed |
| Space that powder cannot leave | 0 mm³ |
| Support needed | for information |

The overhang limit of the parts is stricter than the usual print limit of 55° from vertical: the parts are drawn to hold 45°, with chamfers, teardrop bores and pointed roofs, so they print without support.

**Fail** means that the measured size is under the limit. **Not checked** means that it could not be measured, or that the voxels are too coarse to show it. The flat triangles of the mesh take a little off a curved wall, at most voxel² / (4 × throat radius). That is 0.0012 mm on the demo engine. A liner or outer wall under the limit by less than this reads **Not checked**, with a note that it is at the limit. The limit itself does not move: make the wall a little thicker for a margin. A wall of 0.8 mm needs voxels of 0.26 mm or less, a channel of 1.0 mm needs 0.33 mm and the overhangs need 0.3 mm. A line for information has no limit and is not counted as passed. A part passes when no line fails and none is left unchecked.

The seal check matters because a mesh can be closed and still leak. Its surface simply continues through the hole.

### What the checks can miss

- A leak narrower than 0.5 mm
- A channel that is blocked at one end. The powder check does not see it, but the channel count and the narrowest channel do
- The last 3 mm before the exit, where the channels close
- Walls inside the manifold rings, flange and bosses. These follow from the dimensions and are not measured
- Anything the printer does. Inspect the finished part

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

These checks cannot see:

- The seals. The joint between the plates with the gap round each post, the seal grooves and the cover over the LOx manifold are taken as closed. No check covers them.
- A fault that moves the surface by less than 0.1 mm. On exact meshes a pit, a groove or a post tip that was 0.09 mm out passed and one that was 0.11 mm out failed. On a bore, a post or an annulus the limit is 0.07 mm on the diameter.
- A hole, crack or skin too thin for the voxels to show. On exact meshes a skin of 0.02 mm over a nozzle, a hole of 0.05 mm between the fuel manifold and the hot face, and a bridge 0.05 mm wide across the annulus all failed. A built mesh shows nothing much thinner than one voxel, 0.1 mm by default.
- Porosity in the metal.
- Whether the drawing itself is right. The sizes come from the injector output, and flow, stress and machining tolerances are not checked.

On voxels coarser than 0.2 mm a bore, post or annulus reads Not checked, and it fails when it is out by more than one voxel. A voxel mesh runs straight across the corner of a cell. On three plates from the generator it cut up to 0.57 of a voxel off a right-angled edge. The surface check therefore needs voxels of 0.125 mm or finer and reads Not checked above that.

Not drawn, because the block does not describe them: the feeds into the manifolds, the cover over the LOx manifold, bolts, a seal between the two plates, the fit to the chamber flange, and port threads. Without the seal and the cover the plates are not ready to make.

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

## Code

In `bsep_sim/`: `cad/cache.py` (size limit on built meshes), `cad/flow.py` (where the coolant space leads), `cad/surfaces.py` (STL from the design surfaces), `cad/walls.py` (thinnest metal and narrowest channel), `cad/outlet.py` (the fuel outlet), `cad/injector.py` (drawing of the injector plates) and `cad/plates.py` (their checks).

## Not covered

- STEP files. Voxels give a mesh
- Overhangs on the skirt of the head manifold and on channel roofs just above the throat can fail on some designs

## Fittings

Make > Fittings chooses the coolant inlet and outlet fittings (config block `fittings`, off by default). `bsep_sim/cad/fittings.py` holds the port sizes, the shape and the checks. No solver reads the block and the mass leaves the fittings out.

**The port.** The parts take the hole, its depth and the boss from the size and thread. Without a fitting a port is tapped G 1/2, or G 3/8 or G 1/4 on an engine small enough that the coolant stays at or under 12 m/s in the bore of that fitting (ASSUMPTION). A size set by hand in the parameters wins.

| Thread | 1/4 | 3/8 | 1/2 | 3/4 |
|---|---|---|---|---|
| NPT, hole for the tap, mm | 11.11 | 14.68 | 18.26 | 23.42 |
| BSPP (G), hole for the tap, mm | 11.8 | 15.25 | 19.0 | 24.5 |

- The BSPP drills agree with a published drill table. The NPT ones are the usual drills for tapping without a reamer. They were not compared with a table, only checked to lie between the minor diameters at the two ends of the hand-tight thread.
- Depth is 8.8 thread pitches and the boss leaves 1.02 mm of metal round the thread. Both are the proportions of the G 1/2 port the parts had before (ASSUMPTION for the other sizes).
- With a fitting chosen, the inlet boss is long enough for its thread below a face machined square, and it moves out until a spanner clears the engine. A spanner's turning circle is taken as in [Outside port](#outside-port).
- Where a small thread has a hole narrower than the flow bore, a cone joins the two.

**The fitting.** The plain shape is one closed solid with the standard thread diameters and hexagon sizes. Its length and its bore (tube wall 1.6 mm) are our own (ASSUMPTION). A user's maker models (STL or STEP) are read from `~/.bsep-sim/fittings`, or the folder named by `BSEP_FITTINGS_DIR`. The part `fittings` of `bsep cad` writes them where they sit on the engine. It needs no PicoGK. The Engine assembly saves the same file beside its own mesh and never joins the two, because the fittings are not printed.

| Check | Limit |
|---|---|
| Boss wall round the thread | the least wall of the print |
| Spanner room to the engine | 0 mm. Ribs, isogrid and mounts are counted, and the ports move out to clear a rib pattern |
| Speed in the fitting | for information, with one velocity head in bar (UNVALIDATED) |

The stress in the boss from the coolant pressure and from a tightened taper thread is NOT CHECKED, and nor is the loss of the fitting in the jacket pressure drop. Give that loss under [Fittings, manifolds and turns](supply-losses.md).

## Body features

Make > Body features adds outside ribs (throat supports) and a scalloped flange (config `body`, everything off by default). It also sets the flange thickness (`flange_t`) and bolt count (`bolts`), which the CAD parts use, and the number of thin ring ribs of the full render (`ring_ribs`). `cad/body.py` makes each one as a signed distance, blends ribs into the wall with the chosen fillet radius and meshes it (`cad/body_shapes.py`). The 3-D view draws those solids, and the Engine assembly, Flange and jacket parts add the same solids in the part builder, so the print checks and volumes include them.

- Ribs are kept between the two manifold rings, so that no passage is filled. The card says when one was shortened.
- The rim stands 1.5 hole diameters outside the bolt circle (`structures/joints.py`, NASA-STD-5020, [source](structures-joints.md#assumptions-and-valid-range)). It was about one diameter before, so flanges are 6.6 mm wider across with M6 bolts.
- Scallop depth is limited so that it does not reach the head ring. The check **Bolt holes to the edge of the flange** takes the shortest way from a hole's centre to the scalloped rim and wants the same 1.5.
- Where a rib meets a manifold ring, the joint is not blended.
- The outside ribs (direct stress only) and the scalloped flange are checked under Mount and flange strength. No solver result changes.

## Mounting

Make > Mounting chooses how the engine is held (config `mount`, off by default): side lugs, struts, a fixed thrust plate, a head-end gimbal with two actuators, or trunnion pins with one actuator. `cad/mounts.py` draws it. `cad/sketch.py` gives the sizes of the drawings on this and the other Make pages.

- Lugs, strut pads, actuator lugs and trunnion pins stand on the wall between the manifold rings. The Engine assembly and jacket parts include them. They print without support: a lug bore is a teardrop with a 50 degree roof, pointed up the build direction, and a trunnion pin has a keel under it that falls back to the lug. Drill the bores and turn the pins to size. A lug near the flange may reach down beside the outlet boss as long as a spanner still turns on it.
- The thrust plate and the gimbal pivot head are separate parts on the flange bolt circle. The page downloads each as an STL. The oxidiser feed has to pass round the pivot head.
- Struts, the frame ring and actuators belong to the vehicle. They are drawn for reference and never exported.
- Loads are statics only. With thrust \(F\) and swing \(\delta\) the pivot carries \(F\cos\delta\) along the vehicle axis and \(F\sin\delta\) across it. \(n\) lugs or frame bolts take \(F/n\) each, and a strut leaning at \(\theta\) carries \(F/(n\cos\theta)\). Equal sharing is assumed. No friction, inertia, thrust offset or vibration.
- Swing: the room needed at the exit is \(\ell\sin\beta + r_e\cos\beta\), with \(\ell\) from pivot to exit and \(\beta\) the total tilt. Each actuator is checked against the flange, manifold rings, fittings over the whole swing.
- The default swing of 5 degrees is inside the 4 to 10 degrees usual for gimballed engines (Huzel and Huang, NASA SP-125, gimbal mounts).
- The full render (look model) draws the chosen mount: lugs blend into the body, and the plate, pivot head, struts and actuators are drawn in steel. With no mount chosen it has no lugs.
- The strength of the mount parts is checked by `structures/mount_checks.py`, below.

### Mount and flange strength

`structures/mount_checks.py`, UNVALIDATED: hand formulas with no test data. The Mounting, Body features, Engraving and Fuel outlet pages show each as PASS, FAIL or NOT CHECKED. A missing input never passes, but a failure still shows.

- Factors: NASA JSC 65828 Rev. A (NTRS 20110023499, a draft without final approval), protoflight metallic structure, yield 1.25 and ultimate 1.4 (Table 3.3.1.2-1), times the fitting factor 1.15 (3.3.1.11). Pressure on the flange takes proof 1.5 and burst 2.5 (Table 3.3.1.6-1, or the design's `structures.proof_factor` and `burst_factor`).
- Allowables: shear 0.55 and bearing 1.5 times the tensile value, the lowest of the approximations of NASA RP-1228 (Barrett 1990, Fastener Design Manual, NTRS 19900009424). No lug stress concentration or efficiency factor is applied.
- Columns: Euler with pinned ends, Johnson's parabola for short ones (Bruhn 1973, Analysis and Design of Flight Vehicle Structures, ch. C2). Other stresses are direct and beam stresses, combined as von Mises.
- Loads: statics, shared equally, times `mount.load_share` for the busiest lug, strut or screw, on a thrust times `mount.load_factor`. The gimbal pivot also takes the side load thrust x sin(swing) on both axes plus the actuator force. `mount.actuator_force` is the actuator's stall force.
- Random vibration: with `mount.vibration_asd`, `natural_frequency`, `engine_mass` and `vibration_q`, Miles' equation (Miles 1954) gives the root mean square acceleration sqrt(pi/2 fn Q ASD) in g, and 3 times that on the engine mass is added to the thrust, all along the axis. It assumes one mode and a flat input.
- Closeout under lugs and pin webs: the radial traction of the lug root bends the closeout over one channel, taken as a clamped strip (CR-165585 eqs 19-20). This is one part of the stress, so the row can FAIL but never PASS.
- Lug seating faces: the side force plus `mount.pin_clamp` over the flat area of one face, in compression.
- Frame bolts: the largest coarse metric size that passes the hole with an ISO 273 fine clearance, F/n in tension against `mount.bolt_proof` and `bolt_uts`, no preload or prying. Bulkhead: shear round a washer 1.6 bolt diameters across.
- Vehicle side (`mount.vehicle_t`, `vehicle_yield`, `vehicle_uts`): a lug with the proportions of the engine's (edge distance one pin diameter), where shear-out governs. Two cheeks except the trunnion bearing.
- Outside ribs: `body.rib_load` (blank: the thrust) as direct stress on the ribs alone. Bending of the ribs is NOT CHECKED.
- Cut marks: the closeout left under the deepest cut, under the coolant MEOP: clamped strip over one channel plus thin-cylinder hoop, at `engraving.temperature`, proof and burst factors. No thermal stress or notch factor.
- Manifold shell: the flat sides of the roofed section under the coolant MEOP, each at most the pinned moment p l^2/8 over its width, plus p H / 2t from the sides next to it, at `collector.temperature`. The topology version is NOT CHECKED.
- Materials: printed lugs and pins use the liner's data at `mount.temperature` (the flange at `body.temperature`), with the printed ratio of `structures.printed`. Separate parts and pins use `mount.part_yield`, `part_uts` and `part_E`.
- Flange and its screws need `structures.flange` (entered under Structure, Joint and face plate) and a pressure (`structures.meop_g` or a feed block).
- NOT CHECKED: shell bending of the chamber wall under lugs and pins, since no method here takes a channelled wall.
- NOT CHECKED: bending of the bulkhead and of the ribs, and fatigue, for which there are no S-N data for the printed metal.
- NOT CHECKED: flange-rim marks, the chamber wall inside the manifold ring and the CAD shape as built.

## Isogrid

Make > Isogrid puts a rib pattern on the outer shell (config `isogrid`, off by default): triangles, rectangles, diamonds or hexagons. `cad/isogrid.py` draws it as added material on the channel closeout, which is never cut into. The ribs stay between the manifold rings. At each end of the chosen range and each side of the throat gap they stop on a hoop, and no pattern is drawn where the cells are so small that a pocket would be under 0.8 mm across. They die out at mount lugs. With `self_support` on, every rib has a 45 degree underside, hexagons too, and the pattern rises beside a lug or a mark slowly enough to print. Ribs and added skin also die out round engraved marks on the wall, over the same distance, so that no mark is buried and no cut ends up under a rib. The buckling and stress method does not allow for these bare patches. The Engine assembly and jacket parts include them. The Full render look and the Blender pictures show them on its finished body, which is a look model.

Look only draws the pattern. Its strength is NOT CHECKED. Functional also checks the ribbed shell (`structures/isogrid.py`), UNVALIDATED:

- Each rib family is smeared into the skin as a bar off its mid-surface, with Poisson's ratio 1/3. For triangles this equals the closed forms of the Isogrid Design Handbook (NASA CR-124075): with \(\alpha = bd/th\), \(\delta = d/t\), membrane stiffness \(Et(1+\alpha)/(1-\nu^2)\) and bending stiffness \(Et^3\beta^2/(12(1-\nu^2)(1+\alpha))\), \(\beta^2 = 3\alpha(1+\delta)^2 + (1+\alpha)(1+\alpha\delta^2)\). The tests also repeat the handbook's worked cylinder (section 4.2.3, example 1: radius 48 in, 2099 lb/in) within 2.5 %, with its knockdown of 0.65. The app uses the SP-8007 knockdown and reaches 1909 lb/in on the same cylinder, 9 % under.
- Whole-shell buckling: Donnell equations of a simply supported cylinder at the widest radius under the pattern, times the NASA SP-8007 knockdown. Axial load \(F/2\pi R + M/\pi R^2\), times the factor. Internal pressure is not allowed to relieve it.
- Skin pocket: for triangles \(10.2\,Et(1+\alpha)(t/h)^2\) (handbook). Rectangles are simply supported plates, and a diamond pocket is taken as a square of the rib spacing.
- Rib crippling: for triangles \(0.616\,Et(1+\alpha)(b/d)^2\) (handbook). Other patterns use a strip with one long edge free, \(0.425\,\pi^2 E/(12(1-\nu^2))\,(b/d)^2\).
- Yield: skin (von Mises) and rib stress against IN718 or liner yield at the stated shell temperature.
- The liner, channel lands and cooling loads are not counted. Spiralled and hexagonal patterns are not checked.
- Find the least mass searches cells, rib thickness, rib height and added skin for the lightest design that passes every check, keeps the wanted bending stiffness and prints (rib at least the print wall limit, height at most 6 times thickness).

## Engraving

Make > Engraving puts lettering, SVG logos and patterns on the chamber wall, the cone above the exit ring or the flange rim, raised or cut (config `engraving`, off by default). `cad/engraving.py` takes the exact outline, triangulates it on a fine grid with the edge crossings placed on the outline, extrudes it and wraps it onto the wall: along the wall by arc length, around it by the circumference at that height. Every stroke has a slope on its lower side as printed, 50 degrees from the build plate, so a raised letter stands on a small wedge and a cut one opens towards the nozzle. That needs the `cad` extra. There are no voxel steps in the preview, and widths are kept round the curve. The top of a letter points towards the injector face, so the engine reads upright with the injector up.

- The 3-D view draws raised marks as solids and cuts as a dark film. The Engine assembly, Flange and jacket parts unite or subtract the solids for real, at the voxel size of the build.
- `cad/artwork.py` draws six pictures of our own by formula (`marks[].art`): `streams`, `band`, `bridge`, `plate` (the numbers of the open design), `contour` and `rosette`. A design holds up to 20 marks with up to 48 copies each. `copies: 0` draws as many as fit round the surface at the mark. The repeats of an upright band are stretched by up to half a repeat in all, so that they meet end to end, and a number that would overlap is cut to what fits, in the CAD parts too.
- The places `exit` (nozzle end face), `lug`, `ring` and `exit_ring` (the round of a manifold ring) are drawn in the full render only. The CAD parts leave them out.
- The solid engine of the full render draws marks at every place. The simpler body leaves out marks on the flange edge.
- The page and the part check warn when a stroke or gap is thinner than `min_stroke`, a mark is deeper than `max_depth`, it runs off its surface, or a cut leaves less than the minimum wall over the cooling channels. `min_stroke` and `max_depth` are workshop settings with no standard behind them.
- Only filled shapes and strokes of an SVG are read: no text elements, gradients, clips or `use`.
- Strength: only the closeout left under cut marks, holding the coolant, is checked (Mount and flange strength, below). No solver result changes.

## Looks, pictures and video

Make > Pictures and video (and the box in the 3-D view) sets the look: simple view, metal (the default) or full render with studio light, a dark background, soft shadows and focus blur. It is saved with the design (config `look`) and changes no result. A coloured field keeps the same colours in every look and is not blurred. Export writes a 3840 x 2160 PNG or an 8 s, 1920 x 1080 turntable in the video format the browser can record (MP4 or WebM). Keep the window in front while it records.

### The finished body and the Blender render

In the full render look the Plain 3-D view draws the finished engine, in the colour of the liner's metal. It is redrawn after each design change: a quick draft first, then the detail in about a minute. It is a look model: CAD parts do not build this shape, nothing decorative on it is strength checked and no result changes.

Make > Pictures and video also renders the same engine with Blender (4.0 or later, from blender.org): a 1800 x 2600 picture, an 8 s, 1920 x 1080 turntable or a 50 s build-up video (`cad/build_scene.py`). The app looks for `blender` on the path and in the usual install folders, or takes the path in `BSEP_BLENDER`. The render runs in its own process (`server/render_tasks.py` starts `cad/hero_scene.py` inside Blender), shows progress and can be cancelled. The build-up video can also be made in pieces from a terminal: `python -m bsep_sim.cad.film design.yaml folder` keeps every frame on disk, Ctrl+C pauses it and the same command carries on. It takes minutes to hours without a graphics card Blender can use.

### Solid engine of the full render

For these pictures alone, a design without `structures.closeout_thickness` gets an outer wall of 1 mm, and one whose manifold rings pass the size limits of the CAD parts gets rings with 80 or 40 % of the area the channels ask for (`hero.look_params`). The caption names both. The CAD parts still refuse such a design.

`cad/solid.py` builds the engine as exact solids with build123d on the OpenCascade kernel (`pip install -e '.[solid]'`, run from the BSEP-Sim folder). It holds the flange with bolt holes and seal groove, the channel wall, both manifold rings, throat fins, mount lugs and threaded ports, joined with rounded roots into one closed solid that follows the numbers of the design. Thin ring ribs, channel ribs, threads, fittings and engraving are drawn as their own meshes. The 3-D view, the Blender picture and turntable and the build-up animation all draw it. Its flange has petals wider than the CAD part's: 2 hole diameters of metal round each bolt where the pitch leaves room, and never under 1.5, the nominal and least edge distance given for NASA RP-1228 (Barrett 1990). The figures come from a search extract: the page itself has not been read. The CAD part's own flange has about 1.1 and no check of it.

Without build123d, or when a design cannot be built by the kernel, `cad/hero.py` draws the earlier, simpler body and the caption under the view says why. A blend that does not fit is left out and the caption says so. That happens at the inlet boss with a 1/4 or 3/8 inch inlet fitting. With a 3/4 inch one the outlet and fin blends go too, and a seam can show between the inner wall and the outside.

With many bolts the hollows between the petals would be deeper than the flange is wide. The outline is then round. From 16 bolts up that is the case on the demo engine. After the parts are joined, points inside each of them are looked up in the finished body. If one is missing the body is refused, the simpler one is drawn and the caption names the part.

The CAD parts are still made by PicoGK and are the ones to print. These differ in the solid engine and are not in the CAD parts:

- the rounded shape over the manifold rings
- the thin ring ribs
- the throat fins drawn when `body.ribs` is off
- the hex collar on the slanted port
- the bore, which has no 0.1 mm clearance for the injector
- marks at `exit`, `lug`, `ring` and `exit_ring`

The solid engine also has its own flange outline and root radii. It does not read `body.scallop` or `body.fillet`. None of the decorative shapes is strength checked (NOT CHECKED), and the solid has not been compared with a printed part or another CAD model.

`configs/showcase_4kN.yaml` is a made-up design that uses most of these. Its liner is wrought CuCrZr, solution annealed and aged, and burns at a mixture ratio of 0.85 so that its hot wall stays elastic from fire to fire. The six engravings on the CAD parts are inside the print limits. Four more are drawn in the full render only, and the CAD check reads NOT CHECKED for them. No printed part of it has been measured.

## Fuel outlet

How the fuel leaves the cooling jacket is the config block `collector`, chosen under Make > Fuel outlet. `bsep_sim/cad/outlet.py` draws it in the CAD parts and `bsep_sim/cad/collector.py` draws the manifold's fluid volume, for the parts and the 3-D view.

### Outside port

A tapped boss stands on the flange beside the chamber and faces the nozzle. A passage sloped at 50 degrees leads from the head ring out to it. Its thread is that of the [outlet fitting](#fittings), the size of a [plain port](#fittings) if none is chosen. The tapped hole ends in a drill point, and the passage roof leaves the chamber wall where the roof of the ring does, so no thin tongue is left between them. The tapped hole is upright on the build plate and the passage is steep enough to print without support, and nothing is bored through the flange. The boss stands far enough out for a spanner to turn the fitting's nut beside the chamber: the turning circle is taken as 1.05 times the flats of the chosen fitting's hex (ASSUMPTION), plus 1 mm. A round lobe of the flange carries the boss, so the rim and the bolt circle stay where they are. The boss sits between two flange bolts. Check rows give the room left for the bolt heads and for the spanner, and an estimate of the pressure lost in the passage (UNVALIDATED, textbook loss coefficients, not part of the solved jacket pressure drop). The plain 3-D view draws the same boss, with the outlet fitting on its top face along the axis. It draws no pipe from the fitting to the injector: the CAD parts do not build one.

### Built-in manifold

A tapered ring with round transfer passages through the flange into the injector. A passage takes its share of the channel flow area at the channel speed, so four passages for a channel area \(A\) have \(d = \sqrt{4A/(4\pi)}\).

The ring's section has a flat floor, an upright outer side and a roof that falls outward at 50 degrees from the horizontal, so nothing is bridged. A section of side \(s\) has the area \(s^2\), as the square section of the same side that the CFD was run on. The CFD was not run again with the roof. The metal round the ring is the same thickness as round the other rings, 1.1 mm.

The injector face plate takes a bore from its hot face at each passage, and a gallery, open at the back, that runs in to its fuel manifold. The plate is turned over onto the flange about the x axis, so a passage at angle \(a\) of the chamber is at \(-a\) on the plate. The plates are not drawn when a passage crosses a seal groove, a port or the flange bolts. The message says which and what to change. A seal is needed inside and outside the passages, and a check row fails when one is missing:

```yaml
injector:
  layout:
    seals:
    - {name: chamber, mean_diameter: 67.0e-3, width: 2.5e-3, depth: 2.0e-3}
    - {name: outer, mean_diameter: 85.6e-3, width: 1.5e-3, depth: 1.5e-3}
collector:
  route: manifold
```

Those sizes are for `configs/example_3kN_40bar_injector_cad.yaml`. Another engine needs its own.

Check rows give the flange metal between a passage and the chamber bore, the nearest bolt hole, the next passage and the rim. These are worked from the dimensions. The topology-optimised shape is not printed, because hundreds of square millimetres of its roof are flatter than 40 degrees.

Pressure drop, wall stress and the seals themselves are NOT CHECKED.

`bsep_sim/cfd/collector_case.py` runs the built-in manifold in 3-D. See [Fuel manifold CFD](../verification/collector-cfd.md).

## Presentation picture

`cad/hero.py` writes the finished engine of a design as `engine.npz` (the solid engine, or the simpler body without build123d), and
`cad/hero_scene.py` renders it in Blender. It is a look model for pictures. It is not a printable part, and none of its
added features has a strength check.

    python -m bsep_sim.cad.hero configs/demo_3kN_40bar.yaml out_dir
    blender -b -P bsep_sim/cad/hero_scene.py -- out_dir picture.png 64

## References

<!-- references -->
