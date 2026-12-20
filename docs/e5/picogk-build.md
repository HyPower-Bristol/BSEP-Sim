# E5 PicoGK build options

!!! note "Status, 2026-12-17"
    The PicoGK builds here are CAD options for earlier layouts (unsplit channels). CAD of the final design with split channels is later work (item F on the GitHub issue tracker); it is not needed until the design is settled.

Printable E5 thrust-chamber assemblies as PicoGK voxel models, generated from BSEP-Sim outputs and the E4 heritage. Generator: `cad/e5_picogk/` (C# on the drive, build output off the drive). Parameters: `tools/e5_picogk_params.py` turns a BSEP config plus run CSVs into one JSON per option; the C# code reads only that JSON.

Status (13 Dec 2026): options A, A-t, B and C are rebuilt to the generator described below (swept self-supporting rings, internal fuel transfer with local O-ring seals, circular flange with tapped studs, TCs at the `throat-instrumentation.md` positions, 0.3 mm machining stock, 1.2 mm ring shell and +0.15 mm liner margin, feature-derived gates, watertight meshes) and **pass every limit** (liner >= 0.8 mm normal, ring shell >= 1.0 mm, channel count constant, closed full-length passages). Option D has redesigned rings but legacy ports, flange and return line and **fails the limits** (inlet boss 0.56 mm from the hot wall, nozzle-end inlet ring 0.99 mm); see its section. CFD exports are rev1c (A, A-t); B and C are not exported. The 3-D Abaqus fillet is still a placeholder (0.2 mm ASSUMPTION); D2 (3-pass 30 degrees, outside AEL delivery) not built. Review of option A against E4 and the audit response are in [picogk-audit-A.md](picogk-audit-A.md) and section 3 below.

## 1. E4 feature inventory

E4 hardware is two documents plus the CAD assembly STL, all in `05-Web/EthanSheehan-Portfolio/BSEP-Engine-4/`:

- **Chamber drawing** `26P0161-14-0005-VT.pdf`, Rev 01 Final, IAMG Inconel 718, 3 sheets A2 (cited "CH s1..s3").
- **Injector drawing** `26P16212-0001-VT Injector 4.6 Full Drawing - Rev A.pdf`, 316L stainless, base plate sheets 1-14, mid plate 1-3, top plate 1-3 (cited "INJ base sN", "INJ mid sN", "INJ top sN").
- **STL** `Engine 4.0 AEL Assembly.stl`: axis +y toward the injector, injector face y = 0. Bodies by surface area: [1] closeout shell with isogrid, [2] liner with ribs, [4] injector base plate, [7] mid plate, [9] top plate, [8] depowdering base ring. Section measurements by trimesh at the stated y ("STL").

Every E4 number below is as-designed CAD, not as-built (the chamber drawing circles dimensions "subject to measurement report").

| Feature | E4 value | Source | E5 treatment |
|---|---|---|---|
| Chamber envelope | 283.21 mm tall + 10 mm base, bounding cylinder 291.21 x 173 | CH s1 note, s3 | From contour; option A is 307.42 mm long (L* 1.2 m, CR 5), throat 16.43 mm (199.65 mm was the earlier L* 0.8 m design) |
| Print orientation | Nozzle down, injector flange up, 10 mm sacrificial base cut by wire EDM ("Cut Here to Separate Depowdering Base") | CH s1, s2, s3 | Same; model z is build height, exit plane at z = 0 |
| Depowdering base | Separate ring in the STL: r 54.9-67.0, 12.5 mm thick (drawing: 10), six holes of 5.46 mm at r 61 | STL [8], CH s3 base view | Ring 10 mm thick, six 5.5 mm holes (E4 count and size). Radial width ASSUMPTION |
| Injector flange | OD 173 mm, 12-lobe scalloped outline, 8.0 mm thick (y 0..8) | CH s1 J-J, s3; STL y 7 section r 73.5-86.45 | Scalloped flange kept as a feature; E4 OD cannot apply to a 41 mm bore (see below) |
| Flange bolts | 12 holes 6.5 mm on PCD 158; mirror lines 120 degrees apart | INJ base s5; STL r 75.75-82.25 at y 7 | Hole size kept (6.5); count (6) and PCD ASSUMPTION |
| Injector bore / piston seal | 119.6 +0.1/-0, turned to size "for clean surface with injector piston seal"; printed 119.56 | CH s1, s3 | Bore = chamber radius + 0.1 mm over the flange thickness, O-ring groove on the plug |
| Sealing face | Flange top "Critical Sealing Surface", left as printed and hand-sanded; injector face O-ring | CH s2 note, s3 | Flat face, no support or witness features on it |
| Chamber threaded holes | 6 x 4.2 mm, 10 deep, M5 | CH s1 top view | Not carried (E5 uses through bolts into the flange) |
| Liner and channels | 48 channels, 2.0 mm high, helix constant-lead (34 deg on the cylinder, about 16 deg at the throat), 0.8 mm hot wall | `data/extracted/r2s/e4_cad_channels.csv`, STL | **Replaced by the BSEP E5 tables** (`channels.csv`); E4 gives only method |
| Closeout skin | Shell inner r 62.53, outer r 63.51 at y -18: 0.98 mm | STL [1] section | 1.0 mm (matches `closeout_thickness`) |
| Isogrid and braces | Isogrid shell outside the skin to r 76; brace webs left on the as-printed part | CONTENT.md, STL y -43 (r 62.5-76.0) | Not modelled for E5 (no mass-saving need at 41 mm; flagged) |
| Coolant inlet | 1/2 BSPP tapped, 16 deep; 19 mm boss, 12 mm bore, 29 mm wide pad, 3 mm | CH s1, s3 "Fuel Inlet" | Same boss and thread on the inlet ring (feed hardware commonality, ASSUMPTION that AEL J1 plumbing reuses it) |
| Inlet ring (E4) | Fat ring over the bell, r to 78.9 at y -143; boss reaches r 95.9, y -222..-159 | STL [1] | Ring header, 6.4 mm square per `docs/verification/manifold-distribution.md` |
| Outlet ring (E4) | Ring at the injector end: r 62.5-76.0 at y -43; fuel transfers to the base plate through about 28 pickups of 2 mm at 60 deg to the horizontal, 10 deg pitch, a gap at each port | CH s2 E-E, INJ base s7, s8 | One transfer port of area equal to the ring section (manifold study: "one port each") |
| Manifold TCs | Three stubs on the outlet ring, y = -32.6, on 30/150 deg pattern | CH s2 E-E, STL | Optional bosses, from the instrumentation list |
| Wall TCs | 1/8 BSPP, 8.8 mm tapped bore 4.4 mm deep on a boss, 1.5 mm pilot to the wall leaving 0.96-1.00 mm (dry B2, B3) or opening to the channel (wet A2, C2, A3, C3, remaining 0.8 mm). Axial: 50 mm and 180 mm above the cut line; 5.6 deg and 90 deg top-view offsets | CH s2 A-A..D-D, top view | Boss table in the params JSON, positions from the E5 engine design |
| Igniter port | 1/4 BSPP, 45 deg to the horizontal, 19.5 mm spot face (copper washer), 4.5 mm passage, thread at least 10 deep; at the base-plate rim opposite the PT/TC ports | INJ base s4, s8 | Same on the E5 injector body, scaled passage |
| Injector ports | 1/8 BSPP x 4: fuel-manifold PT and TC (30 deg apart), chamber PT, injector-face TC (15-30 deg from the pickups) | INJ base s4, s7 | Chamber PT and face TC carried, 1/8 BSPP |
| Injector stack | Three plates: base (OD 173, 31 mm; STL), mid (OD 121, 45 mm), top (OD 108, 22.5 mm); 11 x M5 mid-plate holes (12 mm thread, 13 max), hex boss with 3/4 BSPP LOx inlet and two instrument bosses | INJ base s1-6, mid s1, top s1; STL | Three machined plates as E4 (base, mid with LOx posts, top); LOx inlet 1/2 BSPP ASSUMPTION |
| Element layout | 5 elements on a 44 mm pitch circle, 72 deg apart, in a 119.6 mm bore (pitch radius 0.368 of the bore radius) | INJ base s14 | 4 elements at 0.368 x R_c, 90 deg apart (the E4 ratio; angular phase ASSUMPTION) |
| Stage 1 (LOx) swirler | Tube 8.78 mm OD x 6.48 mm ID, 22.5 mm long, flange 7.6 mm head; tangential inlets 1.93 mm at 30 deg from the horizontal | INJ mid s3 | LOx swirl chamber and nozzle from `e5_injector_resize.csv`; inlet tilt 30 deg kept |
| Stage 2 (IPA) swirler | Seat bore 14.21, 3.92 deep; tangential 1.30 mm inlets 30 deg from the horizontal; O-ring groove ID 7.875 x 1.85 | INJ base s14 | IPA annular swirl chamber and nozzle from the same CSV |

### What E5 changes, and one incompatibility

The E4 flange pattern (12 x 6.5 mm on PCD 158, OD 173) was sized for a 119.6 mm bore and a 5 kN, 20 bar engine. E5's chamber is 40.8 mm. A printed flange at E4's OD would be about 1.7 kg of IN718 for no structural reason, so the generator prints a small scalloped flange (6 x 6.5 mm bolts) instead. **The E4 STL does contain the AEL stand** (a 10 mm plate, 407 x 418 mm, central bore about D175, 6 x D6.2 holes at r = 79 mm, plus the L-bracket and two 280 mm rods; measured in `picogk-audit-A.md`), although the chamber drawing shows no stand interface. E5 has no adapter modelled: the flange carries a flat 3 mm bearing land on its underside rim for one, and the adapter design waits for the stand-plate drawing (the hole pattern and bore measured from the STL are not consistent with each other, so they are not used). The E4 12 x 6.5 mm pattern on PCD 158 is the chamber-to-injector joint only.

### E5 consequences found while reading E4

- **Dry TC on a rib.** E4's dry TCs put a 1.5 mm pilot hole through a rib. At the E5 throat the rib is 1.16 mm (normal) wide, so a 1.5 mm hole cannot fit. Throat TCs must be wet, or use a pilot of at most about 1.0 mm.
- **Channel roof overhang.** A 65 degree helix from the axis is 25 degrees from the horizontal, so each layer sees a 3.55 mm wide slot with a roof 25 degrees from the build plane. E4's 4.1 mm circumferential width printed at about 56 degrees from the build plane. The E5 overhang is outside E4's print experience; the overhang render in each option shows it.
- **Rings take channel length.** The swept self-supporting rings are about 12.2 mm (head) and 13.2 mm (nozzle end) tall, against 6.4 mm for the square rings, so each removes roughly 12 mm of rib-cooled length (BSEP does not subtract it). A taller ring is the price of 45 degree roofs at the same flow area.

## 2. Generator

Pipeline, run from the project root (C# build output and full-resolution meshes stay off the exFAT drive in `~/picogk-builds/e5/`):

```bash
~/.venvs/bsep-sim/bin/python tools/e5_picogk_params.py --option A --config runs/e5_picogk_A/config.yaml --run runs/e5_picogk_A --label "..." [--roof teardrop]
cad/e5_picogk/run_option.sh A     # mesh_option.sh (chamber, fluid, CFD fluid, section windows, plates), postprocess.py, scan_checks.py + stack_check.py (limits), render.py, cfd_export.py; about 45 min at 0.15 mm
~/.venvs/ahtr-cad/bin/python cad/e5_picogk/stack_check.py A     # LOx / IPA / igniter circuit isolation of the plate stack
~/.venvs/ahtr-cad/bin/python cad/e5_picogk/scan_checks.py A     # axial scan of the coolant body: channel count per z, liner, fitting clearance
```

- `tools/e5_picogk_params.py` reads the config YAML, `runs/<run>/channels.csv`, `contour.csv` and `data/e5/e5_injector_resize.csv`, and writes `cad/e5_picogk/params/<option>.json` plus the parameter table below.
- `cad/e5_picogk/src/` builds each body as one implicit signed-distance field (PicoGK 2.3.0, .NET 9): the chamber with periodic helical channels, ring headers, flange, depowdering base, inlet boss and outlet port; the injector as three machined plates (base, mid with LOx posts, top). Swirler sizes follow the BSEP rules (R_vc = R_in + r_in, l_in = 2 r_in LOx / 3 r_in IPA, l_n = 4 R_n LOx / 2 R_n IPA, tilt 0) scaled by the resize factors.
- Frame: z up is build height, exit plane z = 0, injector face z = chamber length, 10 mm depowdering base below z = 0 (E4 convention). Helix angle is from the axis; channel phase is integrated along the contour (dphi/ds = tan(h) / r_mid).
- `postprocess.py` repairs and checks the full-resolution meshes (`checks.py`: watertight after repair, enclosed voids by voxelisation, overhang bins, thin-passage circuits), measures them against BSEP, then decimates to at most 2.0 M faces (100 MB, 50 bytes per triangle) for `cad/e5_picogk/out/`. Decimation changes the chamber volume by -0.001 %, but the chamber (19.4 M faces, voxel 0.15 mm) ends at a mean edge of 0.48 mm, three voxels, so the files in `out/` are coarser than the model; cut views for renders keep 3.0 M faces (0.28 mm) and the plates 0.16 mm. Full-resolution meshes stay off the drive. The json records `mesh_budget_limited`.
- `render.py` / `present.py`: fixed orthographic cameras, satin IN718 and 316L materials, ambient occlusion, three-point light, scale bar and option label on every image; views: iso, quarter-section hero, throat, manifold sections, injector cut, overhang map from below, fluid volume, translucent closeout with fluid, exploded head stack, as-printed vs as-machined exit end; `present.py compare A B C D` makes the side-by-side sheets.
- `cfd_export.py` writes the coolant fluid volume for CFD (section "CFD export of the coolant volume").
- Full-resolution meshes (option A chamber: 19.3 M triangles, 965 MB at 0.15 mm; 945 s to voxelise) are not kept on the drive. PicoGK voxel meshes are **not** watertight as written (before the exit-plane overlap fix the chamber had about 73,000 four-face edges where the base slab abutted the flange; after it 13 non-manifold edges remain on the 0.3 mm test build). `checks.py` repairs (degenerate and duplicate faces, floating shells, coplanar sheets, hole fill) and `postprocess.py` fails the build if the repaired mesh is still not watertight.

### Variant generator: chamber length, helix, passes, rib

`tools/e5_picogk_variant.py NAME` runs BSEP for one variant and writes `runs/e5_picogk_NAME/` (config, `channels.csv`, `contour.csv`) for the params tool. Flags: `--l-star`, `--contraction`, `--theta-conv`, `--r-cu`, `--helix` (from the axis), `--passes`, `--h-far` (mm), `--rib-n` (normal rib at the throat, mm). Everything else is the adopted design (`tools/e5_60bar_design.py`). Chamber length follows from L* and contraction at the same throat (L* 1.2 m, contraction 6.17: 264.5 mm instead of 199.65 mm). The generator takes length, channel count and helix from the run tables; nothing is a constant.

```bash
~/.venvs/bsep-sim/bin/python tools/e5_picogk_variant.py B --l-star 1.2 --helix 40 --passes 2
~/.venvs/bsep-sim/bin/python tools/e5_picogk_params.py --option B --config runs/e5_picogk_B/config.yaml --run runs/e5_picogk_B --label "..."
```

### Multi-pass manifolds (ASSUMPTION: no E4 precedent)

BSEP's multi-pass layout is interleaved legs: channel k belongs to leg k mod P, leg 0 flows nozzle to injector, legs alternate, all coolant passes through every leg in series. A ring cannot open into every channel (it would short the legs), so for P >= 2 every header is an outer ring on the closeout and reaches its legs' channels through round pickups at the channel ends (pickup diameter = channel normal width). E4's outlet ring used the same pickup idea (about 28 x 2 mm). Each end carries at most one ring per leg group, stacked axially with 1.5 mm of solid between cavities: the nozzle end holds the inlet (leg 0), the turnarounds between odd and even legs, and, for even P, the outlet; the injector end holds the other turnarounds and, for odd P, the outlet nearest the flange (straight port up into the transfer slot, as option A).

- Ring cavity: a rectangle 0.75 side tall with a 45 degree roof (no flat bridge), shell = closeout thickness; side = sqrt(channels served x w_n x h_max) as in the manifold study. Ring cavities sit 1.0 mm outside the channels they pass over; the pressure difference across that wall is not evaluated.
- Even P puts the outlet at the nozzle end, so the printed part cannot deliver fuel to the injector by itself: a tangential 1/2 BSPP outlet boss (inlet angle + 180 deg) and a 1/4 BSPP return boss on the chamber flange rim (the flange transfer slot is reused) are joined by an external line that is **not modelled**. Its pressure drop is outside the BSEP jacket drop.
- An inlet or outlet bore that crosses another ring's height is wrapped in a 1.0 mm tube so the rings stay separate.
- Pickup, ring and return-boss sizes were not checked hydraulically. Treat every dimension in this subsection as ASSUMPTION until the manifold CFD covers it.

### Known deviations from BSEP (all options)

- **LOx nozzle straight length** is 11.24 mm in the stack against 9.12 mm from the BSEP rule (l_n = 4 R_n), because the mid-plate thickness sets it. The friction effect on discharge coefficient is not modelled; the cold-flow CdA plan (`e5/cold-flow-plan.md`) measures it.
- **Rings take rib-cooled length.** Each ring header removes its own axial height (5.7-6.4 mm for the single-pass options, 7.5-12 mm for the stacked multi-pass rings) from the rib-cooled length at its end; BSEP's march covers the full contour and does not subtract it.
- **Igniter** is routed axially from the top plate at r = 19 mm, 180 degrees (E4: 45 degrees in the base plate, which has no clear path past the small chamber flange). Fuel-manifold PT and TC ports are not modelled.
- **Injector bodies are machined 316L, as E4.** Flat internal roofs and zero-tilt swirler inlets are therefore not print issues; if the injector is ever printed, both need redesign.

## 3. Options A to D

### Comparison of options A to D

All four: L* 1.2 m, throat 16.43 mm, 1.5 mm channel normal width, h 1.5 mm at the throat, 3.0 mm far field, liner 0.8 mm, closeout 1.0 mm (ASSUMPTION), fillet 0.2 mm (ASSUMPTION). BSEP numbers from `runs/e5_picogk_<opt>/summary.json` and `data/e5/e5_geometry_summary*.csv`; mass from the printed volume of the mesh. Each chamber is one printed part with its 10 mm depowdering base; the plates are machined.

| | **A** | **B** | **C** | **D** |
|---|---|---|---|---|
| layout | adopted layout on L* 1.2 / CR 5 chamber (single-pass 65 deg, 9 channels) | thermal pick: L* 1.2, CR 4, helix 70, single pass, 7 channels | short fat chamber: L* 1.2, CR 8, helix 65, single pass, 9 channels | printability: L* 1.2, CR 6.17, helix 30, 2-pass, 18 channels |
| L* / contraction | 1.2 m / 5 | 1.2 m / 4 | 1.2 m / 8 | 1.2 m / 6.17 |
| helix, passes, channels | 65 deg, 1, 9 | 70 deg, 1, 7 | 65 deg, 1, 9 | 30 deg, 2, 18 |
| chamber diameter (mm) | 36.7 | 32.9 | 46.5 | 40.8 |
| length, injector face to exit (mm) | 307.4 | 364.9 | 223.5 | 264.5 |
| L/D (face to throat / chamber diameter) | 6.9 | 9.5 | 3.7 | 5.2 |
| printed height with base and flange (mm) | 325 | 383 | 241 | 285 |
| chamber mass, IN718 (kg) | 1.83 (A-t 1.83) | 1.92 | 1.70 | 2.21 |
| injector plates, 316L (kg) | 0.80 | 0.71 | 1.03 | 1.02 |
| BSEP T_wg max as built (K) | 1626 | 1596 | 1625 | 1673 |
| residual needed for 1033 K wall | 2.38x | 2.29x | 2.65x | 2.68x |
| BSEP fuel margin (bar; AEL 81 bar IPA) | +2.4 | -10.0 | +4.7 | +4.1 |
| jacket dP (bar) | 6.6 | 19.0 | 4.3 | 4.9 |
| channel overhang from vertical (deg) | 65 | 70 | 65 | 30 |
| down-facing area within 45 deg of horizontal (render mesh) | 11.4 % (A-t: 7.9 %) | 12.0 % | 10.0 % | 4.2 % |
| limits (liner >= 0.8, ring shell >= 1.0 mm, channel count) | pass (A-t pass) | pass | pass | **FAIL**: legacy inlet boss 0.56 mm from hot wall; nozzle-end inlet ring 0.99 mm |

Two printability items the table does not show:

- **Rings.** A, A-t, B and C carry the triangular 50 degree swept rings (self-supporting, no flat bridge). D carries redesigned trapezoid rings (floor and roof 50 degrees) but its ports, flange and return line are the legacy path. Plate masses are the machined volumes of the three plates at 7.98 g/cm3 (earlier columns understated them). Mass and overhang numbers are from the final 1.2 mm shell / +0.15 mm liner builds.
- **Channel overhang from vertical equals the helix angle** (65, 70, 65, 30 degrees; D's 30 degrees is the only one inside it). The usual LPBF limit without support is about 45 degrees; D is the only option inside it, E4 printed at about 56 degrees.

### Option A: adopted layout on L* 1.2 / CR 5 chamber (single-pass 65 deg, 9 channels)

Single pass, helix 65 degrees, 9 channels, 1.5 mm normal width, h 1.5 mm at the throat and 3.0 mm far field, rib 1.16 mm at the throat, liner 0.8 mm and closeout 1.0 mm, both now measured normal to the surface (see "Wall limits" below). BSEP: fuel margin +2.4 bar inside the AEL delivery (81 bar IPA), 2.38x residual needed for a 1033 K wall (BSEP has not been rerun with the normal-offset channel floor). Rings, ports, flange, seals and TCs follow the redesign described below; the earlier square rings, slot transfer and scalloped flange are gone. Fillet 0.2 mm is an ASSUMPTION: it removes 4 x (1 - pi/4) x 0.2^2 = 0.034 mm2 from the 1.5 x 1.5 mm throat cell (-1.5 %); the rest of the throat area deficit is voxel rounding.

Chamber length 307.42 mm, throat 16.43 mm, chamber 36.73 mm, exit 49.47 mm. Voxel 0.15 mm (chamber), 0.1 mm (plates).

| Parameter | Value | Unit | Source | Note |
|---|---|---|---|---|
| channel count | 9 | - | BSEP | config cooling[0].n_channels |
| helix angle from axis | 65.0 | deg | BSEP | channels.csv; constant |
| channel normal width | 1.5 | mm | BSEP | channels.csv |
| channel height range | 1.50-3.00 | mm | BSEP | channels.csv |
| hot-wall (liner) thickness | 0.8 | mm | BSEP | channels.csv |
| closeout thickness | 1.0 | mm | BSEP | config structures.closeout_thickness; E4 STL 0.98 mm |
| corner fillet on channels | 0.2 | mm | ASSUMPTION | 3-D Abaqus sector result replaces it when it reports |
| contour, length, throat/chamber/exit diameters | 307.42; 16.43/36.73/49.47 | mm | BSEP | contour.csv |
| ring cross-section (swept) | 46.2 mm2 head, 46.0 mm2 nozzle end, height 15.6 / 15.2 mm | mm | DERIVED | area >= 1.12 x max(n w_n h_max, 6.4^2) = 45.9 mm2 (manifold-distribution.md asks 1.05; the extra covers the rounded apex and the blends); triangular section, flank and roof 50 deg from horizontal (self-supporting), rounded; wall 1.2 mm (76 bar basis is below the printable minimum) |
| channel entry into the ring | each helical channel continues into the ring along its own helix, blended (smooth-min 1.0 mm), no step | - | ASSUMPTION | answers the manifold-uniformity brief; CFD cross-check pending |
| ring land at the nozzle end / inlet-ring inner wall | z0 = 1.5 mm; liner held at the 0.8 mm nominal over both rings (the channel-ring blend is clamped at the channel floor) | mm | ASSUMPTION | the liner under the nozzle ring is the same 0.8 mm cylinder as along the channels (0.95 mm in the ring zones); the 1.2 mm shell outside the ring supports it |
| inlet port | tube diameter 7.6 mm, tangential at 20 deg, rising 50 deg from horizontal, entering the ring along its tangent | mm | DERIVED | tube area = ring area (manifold study: one port each); self-supporting |
| outlet port | tube diameter 7.6 mm from the head ring along its tangent, rising to the flange face at r 26.17 mm, angle 0 deg | mm | DERIVED | internal transfer: ends at the flange face with an O-ring groove; the base plate carries a vertical feed and a radial gallery to the IPA plenum (E4 used ~28 x 2 mm pickups) |
| inlet fitting | 1/2 BSPP, tap 19.0 x 16, bore 12.0, boss R 11.5, tap edge >= 3 mm outside the exit-cone wall | mm | E4 CH s1, s3 | boss blended to the tube (smooth-min 3 mm); AEL J1 plumbing reuse is an ASSUMPTION |
| flange | circular disc R 39.5 mm, 8 mm thick, 45 deg underside gusset running to the rim (no flat land: a flat underside would be a horizontal bridge), chamfered rim, blended to the wall | mm | E4 STL y 0..8 | 6 stud holes M5 tapped blind (E4 tapped M5) with 6.5 mm clearance holes in the plates |
| flange bolt count, phase / PCD radius | 6, 30 deg / 31.0 | - | ASSUMPTION | E4 has 12 on PCD 158 for a 119.6 mm bore |
| machining stock | 0.3 mm on the flange face and the plug bore | mm | ASSUMPTION | E4 notes face seal as printed, bore H7: bore printed undersize and reamed |
| bore over the flange | chamber radius + 0.1 (printed 0.3 undersize) | mm | E4 CH s1 | piston-seal turn-to-size, 119.6 +0.1/-0 |
| sealing | O-ring groove (2.4 x 1.4) round the transfer port on the flange, round the IPA plenum on base-plate top, round the LOx pocket on mid-plate top, round each passage | mm | E4 INJ s5-s7 | local grooves; no groove crosses a transfer; PTFE for LOx. E4 five grooves on the plates |
| depowdering base thickness | 10.0 | mm | E4 CH s1-3 | drawing; STL shows 12.5. Sacrificial, wire-EDM cut at the exit plane; the machined-state render clips it |
| base holes | 6 x 5.5 | mm | E4 STL [8] | powder escape only through the base holes and the ring ports; the cut at z = 0 opens the channel ends |
| elements | 4 | - | BSEP | config injector.n_elements |
| element pitch-circle radius | 6.757 | mm | E4 INJ s14 x R_c | 0.368 x chamber radius (E4 22/59.8) |
| element angular phase | 0.0 | deg | ASSUMPTION |  |
| LOx nozzle R_n / inlets r_in x n / R_in | 2.088 / 0.791 x 2 / 2.088 | mm | BSEP | e5_injector_resize.csv |
| LOx vortex chamber R_vc, l_in, l_n | 2.879, 1.729, 9.121 | mm | BSEP | swirl.size rules, scaled as the resize |
| IPA nozzle R_n / inlets r_in x n / R_in | 3.123 / 0.598 x 3 / 3.123 | mm | BSEP | e5_injector_resize.csv |
| IPA vortex chamber R_vc, l_in, l_n | 3.721, 2.023, 7.048 | mm | BSEP | swirl.size rules, scaled as the resize |
| LOx post wall | 0.5 | mm | BSEP | config injector.t_post |
| vortex-chamber axial length | 4 r_in | mm | ASSUMPTION | BSEP leaves it undefined (lbar_s unused) |
| swirl inlet tilt | 0.0 | deg | BSEP | BSEP sizes tilt 0; E4 drilled 30 deg (machined) |
| plenum radius (IPA and LOx) | 12.978 | mm | ASSUMPTION |  |
| injector plug depth / plate flange thickness / top plate | 8.0 / 8 / 8 | mm | E4 flange_t; ASSUMPTION | E5 keeps the E4 three-plate stack: base, mid with LOx posts, top |
| injector bolting | the 6 flange bolts clamp chamber flange, base, mid and top plates | - | ASSUMPTION | E4 also uses 11 x M5 mid-plate holes |
| LOx inlet | 1/2 BSPP, hex boss, bore 12 | mm | ASSUMPTION | E4 3/4 BSPP is sized for 1.325 kg/s; E5 LOx is 0.47 kg/s |
| igniter port | 1/4 BSPP tap 11.4 x 11 on the top plate, passage 3.0 mm vertical at r 27.5, 180 deg, then ~46 deg in the chamber flange to the gas path at z = L - 0.7 | mm | E4 INJ s8 sizes; routing ASSUMPTION | E4 is 45 deg in the base plate; passage bore reduced from E4 4.5 so it fits the stack; full-diameter through plug and flange |
| chamber PT ports | 1.6 mm passages at r 27.5, 120 and 240 deg, then ~46 deg to the gas path | mm | E4 INJ s4; positions ASSUMPTION | tap 8.8 x 10 (1/8 BSPP) on the top plate |
| throat TC bosses | TC1 x -0.3 mm, 103.1 deg; TC2 x -10 mm, 227.8 deg; TC3 x +10 mm, 331.7 deg | - | throat-instrumentation.md | dry back-face TC in a rib: positions -0.3 / -10 (upstream) / +10 mm (downstream) from the throat, tip depth 0.80 mm; conical blended boss R 7 on the closeout, 1/8 BSPP tap 8.8 x 4.5; pilot 0.8 mm. E4 used 1.5 mm but the E5 rib is 1.16 mm at the throat, so a printed pilot cannot exceed about 0.8 mm: finish by EDM or use wet TCs |
| wall between neighbouring IPA vortex chambers | 2.11 | mm | DERIVED | pitch circle 0.368 R_c (E4 ratio); the E5 swirler IPA island wall is 0.8 mm |

#### Checks against BSEP, option A

| Check | Station | Model | BSEP | Pass |
|---|---|---|---|---|
| Bore equivalent diameter | throat z = 53.3 mm | 16.436 mm | 16.434 mm | yes |
| Bore equivalent diameter | chamber z = 153.7 mm | 36.734 mm | 36.734 mm | yes |
| Bore equivalent diameter | nozzle z = 35.0 mm | 30.673 mm | 30.674 mm | yes |
| Channel count / area normal to flow | throat | 9 / 2.189 mm2 | 9 / 2.251 mm2 | area -2.8 % |
| Channel count / area normal to flow | chamber | 9 / 4.438 mm2 | 9 / 4.500 mm2 | area -1.4 % |
| Channel count / area normal to flow | nozzle | 9 / 3.156 mm2 | 9 / 3.220 mm2 | area -2.0 % |
| Minimum liner (hot wall) | three stations | 0.8046 mm | 0.80 mm | yes |
| Minimum closeout | three stations | 1.0048 mm | 1.00 mm | yes |
| Chamber printed volume (with 10 mm base) | - | 223.1 cm3 | - | 1.827 kg IN718 at 8.19 g/cm3 |
| Injector plates (316L, machined) | base, mid, top | 31.5, 29.1, 39.3 cm3 | - | 251, 232, 314 g |
| Down-facing area within 45 degrees of horizontal | whole chamber | 12.1 % | - | channel roofs, rings, flange underside, TC boss keels |

#### Images, option A

![Isometric](img/picogk/E5_A_iso.png)
![Section](img/picogk/E5_A_section.png)
![Throat section](img/picogk/E5_A_throat_section.png)
![Inlet manifold](img/picogk/E5_A_manifold_inlet.png)
![Nozzle-end section](img/picogk/E5_A_manifold_section_exit.png)
![Head-end section](img/picogk/E5_A_manifold_section_head.png)
![Injector cut](img/picogk/E5_A_injector_cut.png)
![Overhang](img/picogk/E5_A_overhang.png)

![Hero quarter section](img/picogk/E5_A_hero.png)
![Fluid volume](img/picogk/E5_A_fluid.png)
![Translucent closeout with fluid](img/picogk/E5_A_fluid_closeout.png)
![Exploded head stack](img/picogk/E5_A_exploded.png)
![As printed and as machined](img/picogk/E5_A_machined.png)

#### Wall limits (Ethan's manufacturing limits) and how they are enforced

- **Liner >= 0.80 mm and ring shell >= 1.0 mm are hard limits.** `postprocess.py` (three throat/chamber/nozzle stations) and `scan_checks.py` (axial scan over the whole length, ring sections every 20 degrees) both fail the build, and `run_option.sh` ends with `PIPELINE_FAILED_LIMITS`, if a measured value is below the limit by more than 0.005 mm (the two-decimal resolution of the measurement). The checks measure the Euclidean distance on mesh sections, not the CAD offset.
- **Finding: BSEP's 0.8 mm liner is a radial offset.** `channels.csv` puts the channel floor 0.8 mm outside the hot wall along the radius. On a cone the wall thickness normal to the surface is 0.8 cos(slope): 0.77 mm at the exit cone, 0.69 mm at the 30 degree convergent section (z = 76 mm), exactly 0.8 only on the cylinder and at the throat. The generator now offsets floor and top outward until the normal thickness is 0.80 mm (up to +0.13 mm radially at the cones; channel height, width and area are unchanged), and the outer skin the same way against the channel top (closeout 1.0 mm normal). The first built mesh with the radial offset measured 0.69-0.79 mm normal at the cones. This is a BSEP-side question as well: BSEP conducts through thickness t (1-D), so the normal 0.8 mm matches its model and no rerun is needed; `channels.csv` radii are a radial-offset export convention.
- **Ring zones carry a margin, the same on every option.** The coolant blend (smooth-min 1.0 mm) removes up to 0.25 mm of liner where the channels enter a ring, so inside both ring zones (and along the inlet tube) the void is clamped at 0.8 + 0.15 mm normal from the hot wall (the margin ramps out over 3 mm above the ring) and the ring shell is built 1.2 mm (max(closeout, 1.0) + 0.2) around the blended void. Both margins are generator parameters (`--shell-margin 0.2 --liner-margin 0.15`, stored as `margins` in the params JSON and read by `Chamber.cs`); they were 0.1 and 0.1 in the first builds, which measured 1.02 / 0.80 mm on a few sections (B 1.00 / 0.80): 0.02 mm of margin is below the resolution of the mesh. Measured on the final 0.15 mm meshes, ring shell minimum / liner minimum (inlet ring, head ring): A 1.07, 1.21 / 0.89, 0.95 mm; A-t 1.14, 1.21 / 0.90, 0.95; B 1.00 (see below), 1.19 / 0.81, 0.93; C 1.07, 1.44 / 0.87, 0.95; whole-length normal liner 0.803-0.804 mm on A, A-t, B and C. **The 1.02 mm margin applies to the ring shell, not to the closeout.** The closeout over the channels is the 1.0 mm design assumption of the BSEP structures screen (it is not one of the hard limits, which are liner >= 0.8 mm and channels 1.5 mm) and stays nominal at 1.0 mm; on B the inlet 'ring shell' minimum of 1.005 mm sits at r 24.3 mm, z 20.9 mm, az 120 degrees, on the closeout over the channel entry just above the ring (the section window extends past the ring top), not on the ring shell, which is 1.2 mm nominal. The check is >= 1.0 mm with 0.005 mm tolerance.
- **Open item, TC pilot web.** The 0.8 mm TC pilot leaves 0.18 mm of rib on each side of the 1.16 mm rib at the throat; this is not a liner or shell and is excluded from the closeout measurement (which uses only the skin surface). It stays flagged until the TC option (EDM pilot, wet TCs, or offset to wider ribs) is chosen.

#### Generator gates and the passage check

A fixed z band gating a feature hid a defect: the outlet-tube cavity and sleeve were only generated above z = L - 14 mm, but the tube's rounded back end reaches lower than that when the head ring sits low (B: 348.0 mm against a gate at 350.9; A: 290.6 against 293.4), so the junction of tube and ring was cut flat at that plane. On B this left a 0.17 mm sliver of wall at az 320 and failed the shell limit; on A and A-t the cavity was 0.5 mm short at that level (the rev1b head domain). All gates in `Chamber.cs` now follow the feature's own extent:

| Gate | Was | Now |
|---|---|---|
| outlet-tube cavity and sleeve | z > L - 14 | z > min(L - 14, tube start z - tube radius - 5.5 mm) |
| head-ring cavity and shell | z > L - 25 | z > head ring z0 - shell wall - 5 mm |
| flange features (stud taps, seal grooves, ignition and PT passages) | z > L - 4 | z > the lowest of tap bottom, passage end and groove bottom - 1 mm |
| inlet fitting proximity sphere | sLs + 3 mm | fitting length + the largest of boss, tap, bore and tube radius + 2 mm |
| outer envelope and z bounds | flange radius + 4, L + flange t + 2 | also the outlet tube, sleeve and fitting end |
| inlet-ring zone | inlet z0 + H + 4 | unchanged (already ring-derived, covers the 3 mm ramp) |
| TC boss window | |z - z_TC| < boss R + 8 | unchanged (boss-derived) |

Not changed, listed: the legacy multi-pass path of D (bolt heads at L - 15, outlet port to L + 4.5, slot at L + 4, base-ring holes) keeps its fixed windows; D is flagged as not redesigned. `scan_checks.py` now also checks that every port and tube cavity is a closed, full-length passage: the fluid body is voxelised (0.15 mm), the design axis and 16 generator lines at cavity radius - 0.25 mm are walked from the start of each passage to its end, and the length that is not fluid (outside the liner-trim zone, which is within 1.6 mm of the hot-wall radius) is the deficit; the rounded back end of the outlet capsule is sampled on a sphere. The build fails above 0.6 mm on any line or 2 % of the back cap. Test: on the clipped A fluid body (old gate) the outlet showed 1.25 mm and 38 % missing; on the final A it shows 0 mm and 0 %.

#### Option A redesign (after Ethan's review of the manifolds, the E4 audit and the CFD brief)

- **Rings.** One ring at each end: a triangle in section (a flank and a roof, each 50 degrees from horizontal, apex outward, rounded with a 1.4 mm smooth-max; no flat floor), so both the cavity and its outside are self-supporting for a nozzle-down build. Cavity area 46.0 mm2 (inlet) and 46.2 mm2 (head), against 1.05 x max(9 x 1.5 x 3.0 = 40.5, 6.4 squared = 41.0) = 43.1 mm2: the solver targets 1.12 x so the rounded apex and blends cannot take it below 1.05 x. Axial sections of the printed mesh measure 49.8-51.9 mm2 (inlet) and 45.2-47.5 mm2 (head) including the channel entries that open into the ring. Ring height 15.2 mm (inlet, z0 = 1.5 mm) and 15.6 mm (head, apex at L - 4.0 mm); the first swept ring (flat floor) was 12-13 mm tall but its floor was a 5 mm flat bridge and its tube junction had 0.5 mm wall. Each helical channel runs into the ring along its own helix and is blended into the cavity with a 1.0 mm smooth-min: no step, no solid lump, no powder pocket.
- **Ports.** Round tubes of 7.64 mm diameter (area equal to the ring), entering and leaving the ring along its tangent in the helix sense and rising 50 degrees from horizontal. Inlet: ring azimuth 20 degrees, tube going back along the tangent, blended into a R 11.5 mm boss with the E4 1/2 BSPP tap (19 x 16, bore 12, cone to 7.64). The boss start is searched so the tap wall sits at least 3 mm outside the nozzle wall: measured 6.6 mm outside the nominal outer wall and 10.5 mm from the gas bore (audit C1, `scan_checks.py`). Outlet: head ring tangentially up to r = 26.17 mm, 0 degrees azimuth, then vertical to the flange face (internal transfer, as E4 did with its pickups). The tube and the ring are both wrapped by one shell: the generator offsets the final blended void by 1.1 mm (the earlier build thinned to 0.47 mm at the tube-ring junction).
- **Flange.** Circular disc R 39.5 mm (PCD radius 31.0 + 8.5), 8 mm thick, 0.5 mm chamfered rim, 45 degree gusset underside running to the rim with no flat land (a flat land was a 3 mm horizontal bridge), blended into the wall by a 3 mm smooth-min. The six bolts are tapped blind stud holes (M5 core, 10.5 deep) in the chamber flange with 6.5 mm clearance holes in the plates, so the gusset no longer cuts the bolt holes (audit M2). The AEL stand adapter is still not modelled (M1).
- **Seals and transfer.** The transfer slot and the face-seal groove across it are removed. The transfer ends at the flange face with a local O-ring groove (2.4 x 1.4 mm) round the port; the base plate has a vertical 5 mm feed and a radial gallery to the IPA plenum, and local grooves round the plenum (base-plate top), the LOx pocket (mid-plate top) and every passage. The piston groove on the plug is kept. `stack_check.py` (plates voxelised with zero interface gap and virtual caps on every external opening) finds LOx (10.7 cm3), IPA (3.7 cm3), the igniter passage (1.0 cm3) and both PT passages (0.6 cm3 each) as separate void components, none connected to the ambient void: PASS. It does not test leakage along the plate interfaces (that is what the O-rings are for) or O-ring squeeze. Plate edges are chamfered 0.4 mm (was 1.0 mm), so the seams read as joints.
- **Igniter and PT passages.** Vertical 3.0 mm (igniter, 180 degrees) and 1.6 mm (PT, 120 and 240 degrees) holes at r = 27.5 mm through the full plate stack, then an inclined hole of about 46 degrees in the chamber flange from (r 27.5, z = L + 8.5) to the gas path at r 18.0, z = L - 0.7, between bolts (audit C3). The head ring top is at L - 4.0 so the inclined holes miss the cavity. The small pit in the bore wall at the stock step in the head section is the exit of the 1.6 mm PT passage at 240 degrees, not a void. The E4 igniter passage is 4.5 mm; 3.0 mm is what fits the E5 stack, so the igniter flow area is smaller than E4 (ASSUMPTION, to be checked against the igniter).
- **TCs.** At -0.3, -10 (upstream) and +10 mm (downstream) from the throat, tip depth 0.80 mm (`throat-instrumentation.md`), azimuths 105, 229 and 334 degrees, on the rib centre. Conical blended boss R 7.0 at the tip, 45 degree flanks (self-supporting), 5.5 mm above the closeout, 1/8 BSPP tap 8.8 x 4.5. The bosses dominate the throat section (R about 14 mm at the base against a 21 mm throat OD); a smaller boss needs a shallower tap (the tap bottom must stay 1 mm above the closeout) and is part of the TC option decision. **Pilot 0.8 mm, not E4's 1.5 mm:** the rib at the throat is 1.16 mm wide normal to the flow, so a 1.5 mm pilot would break into both neighbouring channels.
- **Machining stock.** 0.3 mm on the flange face and on the plug bore (printed undersize, reamed to H7 as E4). The step at z = L in the as-printed bore is this stock and is no defect; the machined-state render does not show it.
- **Overhang.** Down-facing area within 45 degrees of horizontal is 11.4 % of the chamber surface (earlier 14.4 %); what remains is the 65 degree channel roofs (25 degrees from horizontal) and the 45 degree flange gusset. Variant A-t below turns the roofs into gables.
- **Meshes.** Wall runs 0.6 mm into the sacrificial base so no coincident sheet forms at z = 0. Raw meshes carry a few non-manifold edges; `checks.repair` removes degenerate and duplicate faces, floating shells < 0.5 mm3 and coplanar sheets, fills holes, and, if only non-manifold edges remain (two solid regions touching along an edge: a voxel pinch), drops the faces on them and fills again. The repair now reports the faces it drops (`pinch_faces_dropped`) and locations (`pinch_locations`) in `E5_<opt>_checks.json`: on the final A, A-t, B and C chamber bodies it is 0; the only drops are 8 faces on the 0.1 mm throat section-window copy of B and C, on the end lip of the inlet tap boss (see below), a cut artefact. Enclosed voids: 15 single-voxel voids (0.405 mm3 in total, 0.027 mm3 each) at z = 18.7-19.0 mm at the top of the inlet-ring blend zone, found at the 0.3 mm check voxel; at 0.12 mm only 6 voids survive (0.0017-0.0035 mm3 each, 0.012 mm3 in total, scattered azimuths at r 21.4-21.5, z 18.7-19.0 mm), all voxel noise on the ring flank, nothing to depowder (`void_list.py`). Two geometry defects found while chasing pinches and fixed in the generator: the transfer-port sleeve stood 2.2 mm proud of the flange face (it ended on the bounding-box plane, where C pinched at z 233.9 mm; now clipped at the flange face, so the earlier A, A-t, B and C bodies carried a 35 mm3 stub), and the end lip of the inlet tap boss was 0.8 mm wide (boss chamfer 1.2 mm; now 0.6 mm, lip 1.4 mm).
- **Renders.** Section views come from 0.1 mm voxel windows of the chamber (exit end z -11..36, head end z L-36..L+11, throat plane) and full-length views from a 6 M-face copy (mean edge 0.30 mm against the 0.15 mm voxel); the 100 MB file in `out/` is 0.48 mm and is for size and CFD only. The ragged band and the jagged head-ring corner of the first renders came from the first ring's 0.3-0.55 mm liner over the blend and from the 0.28 mm cut meshes, not from the repair pass: with the windows and the new rings neither appears.

#### Audit of option A against E4 (`picogk-audit-A.md`): status

| ID | Finding | Status |
|---|---|---|
| C1 | inlet 1/2 BSPP tap breaches the exit cone | fixed: tap wall 6.6 mm outside the nozzle outer wall, 10.5 mm from the gas bore |
| C2 | no working seals | fixed in the model: local grooves, discrete feed instead of a slot; O-ring squeeze and PTFE for LOx are not drawn |
| C3 | igniter and PT passages blocked or sliver-thin | fixed: full-diameter holes, inclined bores clear of the ring |
| C4 | ring and channel overhangs | rings fixed (50 degree flanks); channel roofs 25 degrees from horizontal in A, gabled in A-t |
| C5 | meshes not watertight | fixed at the generator (base overlap); repaired meshes watertight; build fails otherwise |
| M1 | no AEL mounting | flange gusset only; adapter not modelled (needs the stand-plate drawing); doc claim corrected |
| M2 | gusset eats bolt holes | fixed: tapped blind studs, circular flange |
| M3 | TC positions, pilots, closeout, channel count | positions per `throat-instrumentation.md`; conical round bosses; 9 channels at every z checked (4 mm steps, 18.7 to 286.7 mm); pilot limited to 0.8 mm by the rib; the "0.73 mm closeout beside TC1" was the pilot web in a horizontal section, not the closeout (1.005 mm) |
| M4 | injector robustness (IPA annulus 0.535 mm, LOx post wall 0.5 mm, tilt 0) | **not changed**: the radii come from `e5_injector_resize.csv` (BSEP) and `injector.t_post`; the injector is machined, so the tolerance concern is a machining question; the 30 degree E4 swirl tilt stays out until BSEP sizes it |
| M5 | missing E4 features | partly: igniter, PT, 3/4 BSPP hex LOx boss (AF 32, tap 24.1 x 14); not modelled: fuel-manifold PT/TC ports, 45 degree washer spot faces, labels, TC IDs, GD&T (E4: ISO 2768 fH, H7/h7, flatness 0.05, perpendicularity 0.025, Ra 0.4/0.8/3.2 are the callouts to carry to the drawing) |
| M6 | depowder holes lead nowhere | unchanged and stated: powder leaves through the six base holes, the ring ports and the cut at z = 0 |
| M7 | no machining stock | 0.3 mm on flange face and bore; no stock yet on the inlet fitting seal face |
| M8 | inlet boss not blended | blended (3 mm smooth-min) |
| M9 | exit ring inner wall free-standing 0.8 mm | liner over the ring is 0.9 mm normal, with a 1.1 mm shell outside the ring |
| minor | config passes 2 vs A.json 1; doc 199.65 vs 307.42 mm; "nearly watertight" | doc corrected; `passes` is 1 in A.json (the run config is the D variant base, to be cleaned up when the options are regenerated) |

Jacket volume of A: the coolant body (channels, both rings, both ports and the fitting tap) is 45.9 cm3 on the 0.2 mm mesh (the audit measured 24.9 mL for the channels alone and 42.3 mL with the old rings), against the 17 mL (channels only) that `ael-sequence.md` used. **Resolved 13 Dec 2026:** `ael-sequence.md` now carries the coolant body, 46.1 mL for A-t and 45.9 mL for A.

#### Axial scan of the coolant body (`scan_checks.py`)

| Check | Result |
|---|---|
| channel count at z = 18.7 to 286.7 mm, 4 mm steps | 9 at every station |
| wall between hot wall and any coolant cavity, normal, whole length (18 axial planes, 831 cavity sections) | 0.803 mm minimum (limit 0.80) |
| ring sections (inlet / head): cavity area | 49.4-51.5 / 45.1-53.0 mm2 (rule 43.1; the head maximum is the section through the outlet-tube junction at az 320) |
| ring sections (inlet / head): minimum shell | 1.07 / 1.21 mm (limit 1.0; margin built in 1.2) |
| ring sections (inlet / head): minimum liner | 0.89 / 0.95 mm (limit 0.80; margin built in 0.95) |
| inlet and outlet passages: cavity length against design length | full length: outlet 27.75 / 27.75 mm on the axis, 0 mm of any generator line missing and 0 % of the rounded back end missing; inlet 49.75 / 49.75 mm, 0.25 mm worst line (limit 0.6 mm) |
| channel top against nominal closeout surface | 1.0 mm everywhere |
| coolant body is one circuit | yes (one connected component of 45.9 cm3; 23 dust shells of 0.03 mm3) |

#### CFD export of the coolant volume

`cad/e5_picogk/out/cfd/A/{in,head}/` (run by `run_option.sh`, or `cfd_export.py A`; revision **rev1c**, stamped in `cfd_manifest.json`; `cfd_verify.py A out/cfd/A` writes `cfd_verify.json`). STL in metres, voxel 0.15 mm, one file per patch (largest 12 MB) plus `cfd_manifest.json` (patch areas, ring and port dimensions, channel cut centroids and azimuths, flow). Both domains are closed and, at the exact vertex coordinates, watertight (welding at 1 micron or coarser exposes a few near-zero-area slivers at the seam where the inlet fitting crosses the cut plane; present in rev1b as well). Channels are cut 30 mm of path length beyond each ring (12.7 mm axial): z = 29.33 mm (inlet domain, 15.83 cm3) and z = 275.79 mm (head domain, 8.49 cm3). Patches: `inlet_port` (flat disc at the fitting face, D19, flow in), `port_walls`, `ring_walls`, `channel_walls`, `channel_outlet_1..9` (cut faces, flow out, numbered by azimuth from +x counter-clockwise); head domain `head_channel_inlet_1..9` (flow in), `head_channel_walls`, `head_ring_walls`, `head_port_walls`, `head_ring_outlet_port` (flat disc at the flange face, z = 315.72 mm, 40.6 mm2, flow out). Design flow 0.314 kg/s IPA, 293 K at the inlet; about 475 K at the head ring.

Revision history (all kept in `out/cfd/`: `A_rev0`, `A_rev1b`, `At_rev1b`, current `A`, `At`):

- **rev0** cut faces were bevelled: the voxel-clipped flat face meshed with a marching-cubes bevel, so a cut patch came out 27 % smaller than the channel behind it (head outlet disc 40.3 against 45.9 mm2 nominal as well).
- **rev1b** voxel cut 1.0 mm beyond the plane, mesh sliced exactly at the plane and capped with centroid fans, fluid dilated by 0.007 mm: cut-face areas +0.5 to +0.8 % of nominal (`cfd_verify.json`).
- **rev1c** the same, rebuilt on the final generator. Two changes against rev1b: the outlet-tube cavity is no longer cut flat at z = L - 14 mm (see "Generator gates", head domain +0.006 cm3), and the liner margin is +0.15 instead of +0.10 mm, so the inlet ring cavity sits 0.012-0.025 mm further from the hot wall (inlet domain 15.886 -> 15.829 cm3 A, 15.894 -> 15.832 A-t; topology, patches, cut planes and cut-face areas unchanged). A 0.05 mm shift of the ring inner wall is negligible for the manifold CFD. A-t exports are in `out/cfd/At/` with the pentagon channel section.

### Option A-t: option A with teardrop (pentagon) channel roofs

Option A with the channel roof changed from flat to a pentagon (gable apex at tear_deg = 39 degrees on each side, area-preserving: same 1.5 mm mean width, same height). Everything else, including rings, ports, flange and limits, is identical to A; BSEP numbers are those of A because the channel area is unchanged.

Chamber length 307.42 mm, throat 16.43 mm, chamber 36.73 mm, exit 49.47 mm. Voxel 0.15 mm (chamber), 0.1 mm (plates).

| Parameter | Value | Unit | Source | Note |
|---|---|---|---|---|
| channel count | 9 | - | BSEP | config cooling[0].n_channels |
| helix angle from axis | 65.0 | deg | BSEP | channels.csv; constant |
| channel normal width | 1.5 | mm | BSEP | channels.csv |
| channel height range | 1.50-3.00 | mm | BSEP | channels.csv |
| hot-wall (liner) thickness | 0.8 | mm | BSEP | channels.csv |
| closeout thickness | 1.0 | mm | BSEP | config structures.closeout_thickness; E4 STL 0.98 mm |
| corner fillet on channels | 0.2 | mm | ASSUMPTION | 3-D Abaqus sector result replaces it when it reports |
| contour, length, throat/chamber/exit diameters | 307.42; 16.43/36.73/49.47 | mm | BSEP | contour.csv |
| ring cross-section (swept) | 46.2 mm2 head, 46.0 mm2 nozzle end, height 15.6 / 15.2 mm | mm | DERIVED | area >= 1.12 x max(n w_n h_max, 6.4^2) = 45.9 mm2 (manifold-distribution.md asks 1.05; the extra covers the rounded apex and the blends); triangular section, flank and roof 50 deg from horizontal (self-supporting), rounded; wall 1.2 mm (76 bar basis is below the printable minimum) |
| channel entry into the ring | each helical channel continues into the ring along its own helix, blended (smooth-min 1.0 mm), no step | - | ASSUMPTION | answers the manifold-uniformity brief; CFD cross-check pending |
| ring land at the nozzle end / inlet-ring inner wall | z0 = 1.5 mm; liner held at the 0.8 mm nominal over both rings (the channel-ring blend is clamped at the channel floor) | mm | ASSUMPTION | the liner under the nozzle ring is the same 0.8 mm cylinder as along the channels (0.95 mm in the ring zones); the 1.2 mm shell outside the ring supports it |
| inlet port | tube diameter 7.6 mm, tangential at 20 deg, rising 50 deg from horizontal, entering the ring along its tangent | mm | DERIVED | tube area = ring area (manifold study: one port each); self-supporting |
| outlet port | tube diameter 7.6 mm from the head ring along its tangent, rising to the flange face at r 26.17 mm, angle 0 deg | mm | DERIVED | internal transfer: ends at the flange face with an O-ring groove; the base plate carries a vertical feed and a radial gallery to the IPA plenum (E4 used ~28 x 2 mm pickups) |
| inlet fitting | 1/2 BSPP, tap 19.0 x 16, bore 12.0, boss R 11.5, tap edge >= 3 mm outside the exit-cone wall | mm | E4 CH s1, s3 | boss blended to the tube (smooth-min 3 mm); AEL J1 plumbing reuse is an ASSUMPTION |
| flange | circular disc R 39.5 mm, 8 mm thick, 45 deg underside gusset running to the rim (no flat land: a flat underside would be a horizontal bridge), chamfered rim, blended to the wall | mm | E4 STL y 0..8 | 6 stud holes M5 tapped blind (E4 tapped M5) with 6.5 mm clearance holes in the plates |
| flange bolt count, phase / PCD radius | 6, 30 deg / 31.0 | - | ASSUMPTION | E4 has 12 on PCD 158 for a 119.6 mm bore |
| machining stock | 0.3 mm on the flange face and the plug bore | mm | ASSUMPTION | E4 notes face seal as printed, bore H7: bore printed undersize and reamed |
| bore over the flange | chamber radius + 0.1 (printed 0.3 undersize) | mm | E4 CH s1 | piston-seal turn-to-size, 119.6 +0.1/-0 |
| sealing | O-ring groove (2.4 x 1.4) round the transfer port on the flange, round the IPA plenum on base-plate top, round the LOx pocket on mid-plate top, round each passage | mm | E4 INJ s5-s7 | local grooves; no groove crosses a transfer; PTFE for LOx. E4 five grooves on the plates |
| depowdering base thickness | 10.0 | mm | E4 CH s1-3 | drawing; STL shows 12.5. Sacrificial, wire-EDM cut at the exit plane; the machined-state render clips it |
| base holes | 6 x 5.5 | mm | E4 STL [8] | powder escape only through the base holes and the ring ports; the cut at z = 0 opens the channel ends |
| elements | 4 | - | BSEP | config injector.n_elements |
| element pitch-circle radius | 6.757 | mm | E4 INJ s14 x R_c | 0.368 x chamber radius (E4 22/59.8) |
| element angular phase | 0.0 | deg | ASSUMPTION |  |
| LOx nozzle R_n / inlets r_in x n / R_in | 2.088 / 0.791 x 2 / 2.088 | mm | BSEP | e5_injector_resize.csv |
| LOx vortex chamber R_vc, l_in, l_n | 2.879, 1.729, 9.121 | mm | BSEP | swirl.size rules, scaled as the resize |
| IPA nozzle R_n / inlets r_in x n / R_in | 3.123 / 0.598 x 3 / 3.123 | mm | BSEP | e5_injector_resize.csv |
| IPA vortex chamber R_vc, l_in, l_n | 3.721, 2.023, 7.048 | mm | BSEP | swirl.size rules, scaled as the resize |
| LOx post wall | 0.5 | mm | BSEP | config injector.t_post |
| vortex-chamber axial length | 4 r_in | mm | ASSUMPTION | BSEP leaves it undefined (lbar_s unused) |
| swirl inlet tilt | 0.0 | deg | BSEP | BSEP sizes tilt 0; E4 drilled 30 deg (machined) |
| plenum radius (IPA and LOx) | 12.978 | mm | ASSUMPTION |  |
| injector plug depth / plate flange thickness / top plate | 8.0 / 8 / 8 | mm | E4 flange_t; ASSUMPTION | E5 keeps the E4 three-plate stack: base, mid with LOx posts, top |
| injector bolting | the 6 flange bolts clamp chamber flange, base, mid and top plates | - | ASSUMPTION | E4 also uses 11 x M5 mid-plate holes |
| LOx inlet | 1/2 BSPP, hex boss, bore 12 | mm | ASSUMPTION | E4 3/4 BSPP is sized for 1.325 kg/s; E5 LOx is 0.47 kg/s |
| igniter port | 1/4 BSPP tap 11.4 x 11 on the top plate, passage 3.0 mm vertical at r 27.5, 180 deg, then ~46 deg in the chamber flange to the gas path at z = L - 0.7 | mm | E4 INJ s8 sizes; routing ASSUMPTION | E4 is 45 deg in the base plate; passage bore reduced from E4 4.5 so it fits the stack; full-diameter through plug and flange |
| chamber PT ports | 1.6 mm passages at r 27.5, 120 and 240 deg, then ~46 deg to the gas path | mm | E4 INJ s4; positions ASSUMPTION | tap 8.8 x 10 (1/8 BSPP) on the top plate |
| throat TC bosses | TC1 x -0.3 mm, 103.1 deg; TC2 x -10 mm, 227.8 deg; TC3 x +10 mm, 331.7 deg | - | throat-instrumentation.md | dry back-face TC in a rib: positions -0.3 / -10 (upstream) / +10 mm (downstream) from the throat, tip depth 0.80 mm; conical blended boss R 7 on the closeout, 1/8 BSPP tap 8.8 x 4.5; pilot 0.8 mm. E4 used 1.5 mm but the E5 rib is 1.16 mm at the throat, so a printed pilot cannot exceed about 0.8 mm: finish by EDM or use wet TCs |
| wall between neighbouring IPA vortex chambers | 2.11 | mm | DERIVED | pitch circle 0.368 R_c (E4 ratio); the E5 swirler IPA island wall is 0.8 mm |

#### Checks against BSEP, option At

| Check | Station | Model | BSEP | Pass |
|---|---|---|---|---|
| Bore equivalent diameter | throat z = 53.3 mm | 16.436 mm | 16.434 mm | yes |
| Bore equivalent diameter | chamber z = 153.7 mm | 36.734 mm | 36.734 mm | yes |
| Bore equivalent diameter | nozzle z = 35.0 mm | 30.673 mm | 30.674 mm | yes |
| Channel count / area normal to flow | throat | 9 / 2.222 mm2 | 9 / 2.251 mm2 | area -1.3 % |
| Channel count / area normal to flow | chamber | 9 / 4.471 mm2 | 9 / 4.500 mm2 | area -0.6 % |
| Channel count / area normal to flow | nozzle | 9 / 3.189 mm2 | 9 / 3.220 mm2 | area -1.0 % |
| Minimum liner (hot wall) | three stations | 0.8046 mm | 0.80 mm | yes |
| Minimum closeout | three stations | 1.0048 mm | 1.00 mm | yes |
| Chamber printed volume (with 10 mm base) | - | 223.0 cm3 | - | 1.826 kg IN718 at 8.19 g/cm3 |
| Injector plates (316L, machined) | base, mid, top | 31.5, 29.1, 39.3 cm3 | - | 251, 232, 314 g |
| Down-facing area within 45 degrees of horizontal | whole chamber | 8.6 % | - | channel roofs, rings, flange underside, TC boss keels |

#### Images, option At

![Isometric](img/picogk/E5_At_iso.png)
![Section](img/picogk/E5_At_section.png)
![Throat section](img/picogk/E5_At_throat_section.png)
![Inlet manifold](img/picogk/E5_At_manifold_inlet.png)
![Nozzle-end section](img/picogk/E5_At_manifold_section_exit.png)
![Head-end section](img/picogk/E5_At_manifold_section_head.png)
![Injector cut](img/picogk/E5_At_injector_cut.png)
![Overhang](img/picogk/E5_At_overhang.png)

A-t changes only the channel roof. Measured against A (same meshing, same checks, both pass every limit): down-facing area within 45 degrees of horizontal 7.9 % against 11.4 % of the chamber surface (render-mesh measure; the 8.6 % and 12.1 % in the checks tables are the same quantity on the 0.48 mm decimated copy); the 0-30 degree bins fall from 14.6 k mm2 to 0.9 k mm2 and what is left in the 30-45 degree bin (11.6 k mm2) is almost entirely the 45 degree flange gusset. Channel area normal to flow is 2.222 / 4.471 / 3.189 mm2 at throat / chamber / nozzle (A: 2.189 / 4.438 / 3.156), closer to BSEP (2.251 / 4.500 / 3.220) by 0.033 mm2. Liner 0.803 mm, closeout 1.005 mm, shell 1.06 / 1.38 mm, watertight, stack isolation PASS. The pentagon changes the channel cross-section shape, so its heat transfer and friction differ from the rectangle BSEP assumes; BSEP does not model it, and the gable is the cost of printing the 65 degree helix without support.

BSEP 1-D result for A-t, equivalent-rectangle bound (by hand): a rectangle with the A-t floor width at the liner (1.196 mm) and the area held (h 1.881 mm at the throat, 3.76 mm far field), rib 1.404 mm so the pitch is unchanged. The real gable widens above the floor, so the truth lies between A and this bound. Peak T_wg as built: A 1612 K, A-t 1619 K (+7 K). At the 2.3x residual (gas scale 0.271): 1093 K against 1099 K (+6 K), T_wc 745 against 756 K. Jacket dP +0.45 to 0.5 bar; fuel margin +2.0 bar against +2.45 bar as built. A-t costs at most about 6-7 K of hot wall and about 0.5 bar of jacket dP and makes the channels self-supporting; it is the recommended layout. Section data given to BSEP: `out/E5_A_channel_sections.json`, `out/E5_At_channel_sections.json` (`channel_sections.py`).

`channels.csv` radii are a radial-offset export convention: BSEP's liner conduction is 1-D through the thickness t (ln((r+t)/r) per metre of wall), so t is the conduction length, and building the 0.8 mm normal to the wall (this CAD) matches the model better than the radial export; the throat, where T_wg peaks, is unaffected (zero slope). No BSEP rerun is needed for the normal-offset floor.

**Final checks, option At (generator with 1.2 mm shell / +0.15 mm liner margins and feature-derived gates).** Limits: all pass. Whole-length normal liner 0.804 mm (az 170, z 77.0); channel count 9 to 9 along the length; ring sections inlet / head: area 49.3-51.7 / 45.1-53.0 mm2, minimum shell 1.14 / 1.21 mm, minimum liner 0.9 / 0.95 mm; inlet tap wall 6.57 mm outside the outer wall, 10.53 mm from the gas bore; passages full length (outlet 27.75 / 27.75 mm, worst line 0.0 mm missing; inlet 49.75 / 49.75 mm, worst line 0.25 mm); all bodies watertight, pinch-repair faces dropped: none on the chamber body; down-facing area within 45 degrees of horizontal 7.9 % (render mesh); stack check pass.

### Option B: thermal pick: L* 1.2, CR 4, helix 70, single pass, 7 channels

Thermal pick: L* 1.2 m, contraction 4, helix 70 degrees, single pass, 7 channels, h_far 3.0 mm. BSEP: 2.29x residual needed, but **fuel margin -10.0 bar: it needs about 91 bar IPA delivery against the AEL 81 bar, so it is outside what AEL can deliver.** Jacket dP 19.0 bar. Longest chamber (365 mm, L/D 9.5) and the smallest bore (32.9 mm). The 4 elements on the E4-ratio pitch circle leave only 1.11 mm of wall between neighbouring IPA vortex chambers (A: 2.1 mm), so the injector is crowded; the generator merges the islands and does not resize. Same TC placeholders and 0.2 mm fillet as A.

Chamber length 364.90 mm, throat 16.43 mm, chamber 32.86 mm, exit 49.47 mm. Voxel 0.15 mm (chamber), 0.1 mm (plates).

| Parameter | Value | Unit | Source | Note |
|---|---|---|---|---|
| channel count | 7 | - | BSEP | config cooling[0].n_channels |
| helix angle from axis | 70.0 | deg | BSEP | channels.csv; constant |
| channel normal width | 1.5 | mm | BSEP | channels.csv |
| channel height range | 1.50-3.00 | mm | BSEP | channels.csv |
| hot-wall (liner) thickness | 0.8 | mm | BSEP | channels.csv |
| closeout thickness | 1.0 | mm | BSEP | config structures.closeout_thickness; E4 STL 0.98 mm |
| corner fillet on channels | 0.2 | mm | ASSUMPTION | 3-D Abaqus sector result replaces it when it reports |
| contour, length, throat/chamber/exit diameters | 364.90; 16.43/32.86/49.47 | mm | BSEP | contour.csv |
| ring cross-section (swept) | 46.2 mm2 head, 46.0 mm2 nozzle end, height 15.6 / 15.2 mm | mm | DERIVED | area >= 1.12 x max(n w_n h_max, 6.4^2) = 45.9 mm2 (manifold-distribution.md asks 1.05; the extra covers the rounded apex and the blends); triangular section, flank and roof 50 deg from horizontal (self-supporting), rounded; wall 1.2 mm (76 bar basis is below the printable minimum) |
| channel entry into the ring | each helical channel continues into the ring along its own helix, blended (smooth-min 1.0 mm), no step | - | ASSUMPTION | answers the manifold-uniformity brief; CFD cross-check pending |
| ring land at the nozzle end / inlet-ring inner wall | z0 = 1.5 mm; liner held at the 0.8 mm nominal over both rings (the channel-ring blend is clamped at the channel floor) | mm | ASSUMPTION | the liner under the nozzle ring is the same 0.8 mm cylinder as along the channels (0.95 mm in the ring zones); the 1.2 mm shell outside the ring supports it |
| inlet port | tube diameter 7.6 mm, tangential at 20 deg, rising 50 deg from horizontal, entering the ring along its tangent | mm | DERIVED | tube area = ring area (manifold study: one port each); self-supporting |
| outlet port | tube diameter 7.6 mm from the head ring along its tangent, rising to the flange face at r 24.23 mm, angle 0 deg | mm | DERIVED | internal transfer: ends at the flange face with an O-ring groove; the base plate carries a vertical feed and a radial gallery to the IPA plenum (E4 used ~28 x 2 mm pickups) |
| inlet fitting | 1/2 BSPP, tap 19.0 x 16, bore 12.0, boss R 11.5, tap edge >= 3 mm outside the exit-cone wall | mm | E4 CH s1, s3 | boss blended to the tube (smooth-min 3 mm); AEL J1 plumbing reuse is an ASSUMPTION |
| flange | circular disc R 37.5 mm, 8 mm thick, 45 deg underside gusset running to the rim (no flat land: a flat underside would be a horizontal bridge), chamfered rim, blended to the wall | mm | E4 STL y 0..8 | 6 stud holes M5 tapped blind (E4 tapped M5) with 6.5 mm clearance holes in the plates |
| flange bolt count, phase / PCD radius | 6, 30 deg / 29.0 | - | ASSUMPTION | E4 has 12 on PCD 158 for a 119.6 mm bore |
| machining stock | 0.3 mm on the flange face and the plug bore | mm | ASSUMPTION | E4 notes face seal as printed, bore H7: bore printed undersize and reamed |
| bore over the flange | chamber radius + 0.1 (printed 0.3 undersize) | mm | E4 CH s1 | piston-seal turn-to-size, 119.6 +0.1/-0 |
| sealing | O-ring groove (2.4 x 1.4) round the transfer port on the flange, round the IPA plenum on base-plate top, round the LOx pocket on mid-plate top, round each passage | mm | E4 INJ s5-s7 | local grooves; no groove crosses a transfer; PTFE for LOx. E4 five grooves on the plates |
| depowdering base thickness | 10.0 | mm | E4 CH s1-3 | drawing; STL shows 12.5. Sacrificial, wire-EDM cut at the exit plane; the machined-state render clips it |
| base holes | 6 x 5.5 | mm | E4 STL [8] | powder escape only through the base holes and the ring ports; the cut at z = 0 opens the channel ends |
| elements | 4 | - | BSEP | config injector.n_elements |
| element pitch-circle radius | 6.044 | mm | E4 INJ s14 x R_c | 0.368 x chamber radius (E4 22/59.8) |
| element angular phase | 0.0 | deg | ASSUMPTION |  |
| LOx nozzle R_n / inlets r_in x n / R_in | 2.088 / 0.791 x 2 / 2.088 | mm | BSEP | e5_injector_resize.csv |
| LOx vortex chamber R_vc, l_in, l_n | 2.879, 1.729, 9.121 | mm | BSEP | swirl.size rules, scaled as the resize |
| IPA nozzle R_n / inlets r_in x n / R_in | 3.123 / 0.598 x 3 / 3.123 | mm | BSEP | e5_injector_resize.csv |
| IPA vortex chamber R_vc, l_in, l_n | 3.721, 2.023, 7.048 | mm | BSEP | swirl.size rules, scaled as the resize |
| LOx post wall | 0.5 | mm | BSEP | config injector.t_post |
| vortex-chamber axial length | 4 r_in | mm | ASSUMPTION | BSEP leaves it undefined (lbar_s unused) |
| swirl inlet tilt | 0.0 | deg | BSEP | BSEP sizes tilt 0; E4 drilled 30 deg (machined) |
| plenum radius (IPA and LOx) | 12.264 | mm | ASSUMPTION |  |
| injector plug depth / plate flange thickness / top plate | 8.0 / 8 / 8 | mm | E4 flange_t; ASSUMPTION | E5 keeps the E4 three-plate stack: base, mid with LOx posts, top |
| injector bolting | the 6 flange bolts clamp chamber flange, base, mid and top plates | - | ASSUMPTION | E4 also uses 11 x M5 mid-plate holes |
| LOx inlet | 1/2 BSPP, hex boss, bore 12 | mm | ASSUMPTION | E4 3/4 BSPP is sized for 1.325 kg/s; E5 LOx is 0.47 kg/s |
| igniter port | 1/4 BSPP tap 11.4 x 11 on the top plate, passage 3.0 mm vertical at r 27.5, 180 deg, then ~46 deg in the chamber flange to the gas path at z = L - 0.7 | mm | E4 INJ s8 sizes; routing ASSUMPTION | E4 is 45 deg in the base plate; passage bore reduced from E4 4.5 so it fits the stack; full-diameter through plug and flange |
| chamber PT ports | 1.6 mm passages at r 27.5, 120 and 240 deg, then ~46 deg to the gas path | mm | E4 INJ s4; positions ASSUMPTION | tap 8.8 x 10 (1/8 BSPP) on the top plate |
| throat TC bosses | TC1 x -0.3 mm, 119.6 deg; TC2 x -10 mm, 229.2 deg; TC3 x +10 mm, 1.6 deg | - | throat-instrumentation.md | dry back-face TC in a rib: positions -0.3 / -10 (upstream) / +10 mm (downstream) from the throat, tip depth 0.80 mm; conical blended boss R 7 on the closeout, 1/8 BSPP tap 8.8 x 4.5; pilot 0.8 mm. E4 used 1.5 mm but the E5 rib is 1.16 mm at the throat, so a printed pilot cannot exceed about 0.8 mm: finish by EDM or use wet TCs |
| wall between neighbouring IPA vortex chambers | 1.11 | mm | DERIVED | pitch circle 0.368 R_c (E4 ratio); the E5 swirler IPA island wall is 0.8 mm |

#### Checks against BSEP, option B

| Check | Station | Model | BSEP | Pass |
|---|---|---|---|---|
| Bore equivalent diameter | throat z = 53.3 mm | 16.436 mm | 16.434 mm | yes |
| Bore equivalent diameter | chamber z = 182.4 mm | 32.855 mm | 32.856 mm | yes |
| Bore equivalent diameter | nozzle z = 35.0 mm | 30.673 mm | 30.674 mm | yes |
| Channel count / area normal to flow | throat | 7 / 2.188 mm2 | 7 / 2.251 mm2 | area -2.8 % |
| Channel count / area normal to flow | chamber | 7 / 4.437 mm2 | 7 / 4.500 mm2 | area -1.4 % |
| Channel count / area normal to flow | nozzle | 7 / 3.157 mm2 | 7 / 3.220 mm2 | area -2.0 % |
| Minimum liner (hot wall) | three stations | 0.8046 mm | 0.80 mm | yes |
| Minimum closeout | three stations | 1.0048 mm | 1.00 mm | yes |
| Chamber printed volume (with 10 mm base) | - | 234.9 cm3 | - | 1.924 kg IN718 at 8.19 g/cm3 |
| Injector plates (316L, machined) | base, mid, top | 27.4, 26.2, 35.5 cm3 | - | 219, 209, 284 g |
| Down-facing area within 45 degrees of horizontal | whole chamber | 12.7 % | - | channel roofs, rings, flange underside, TC boss keels |

#### Images, option B

![Isometric](img/picogk/E5_B_iso.png)
![Section](img/picogk/E5_B_section.png)
![Throat section](img/picogk/E5_B_throat_section.png)
![Inlet manifold](img/picogk/E5_B_manifold_inlet.png)
![Nozzle-end section](img/picogk/E5_B_manifold_section_exit.png)
![Head-end section](img/picogk/E5_B_manifold_section_head.png)
![Injector cut](img/picogk/E5_B_injector_cut.png)
![Overhang](img/picogk/E5_B_overhang.png)

**Final checks, option B (generator with 1.2 mm shell / +0.15 mm liner margins and feature-derived gates).** Limits: all pass. Whole-length normal liner 0.803 mm (az 230, z 74.3); channel count 7 to 7 along the length; ring sections inlet / head: area 49.2-53.6 / 45.2-60.2 mm2, minimum shell 1.0 / 1.19 mm, minimum liner 0.81 / 0.93 mm; inlet tap wall 6.57 mm outside the outer wall, 10.53 mm from the gas bore; passages full length (outlet 27.5 / 27.5 mm, worst line 0.0 mm missing; inlet 49.75 / 49.75 mm, worst line 0.25 mm); all bodies watertight, pinch-repair faces dropped: none on the chamber body; down-facing area within 45 degrees of horizontal 12.0 % (render mesh); stack check pass.

### Option C: short fat chamber: L* 1.2, CR 8, helix 65, single pass, 9 channels

Short, fat chamber at the same L*: contraction 8, helix 65 degrees, single pass, 9 channels, h_far 3.0 mm. BSEP: 2.65x residual needed, fuel margin +4.7 bar, jacket dP 4.3 bar. 223.5 mm long with a 46.5 mm bore (L/D 3.7 against 6.9 for A): the shortest and lightest chamber (1.37 kg), the widest injector plates (0.61 kg). Same TC placeholders and 0.2 mm fillet as A.

Chamber length 223.47 mm, throat 16.43 mm, chamber 46.47 mm, exit 49.47 mm. Voxel 0.15 mm (chamber), 0.1 mm (plates).

| Parameter | Value | Unit | Source | Note |
|---|---|---|---|---|
| channel count | 9 | - | BSEP | config cooling[0].n_channels |
| helix angle from axis | 65.0 | deg | BSEP | channels.csv; constant |
| channel normal width | 1.5 | mm | BSEP | channels.csv |
| channel height range | 1.50-3.00 | mm | BSEP | channels.csv |
| hot-wall (liner) thickness | 0.8 | mm | BSEP | channels.csv |
| closeout thickness | 1.0 | mm | BSEP | config structures.closeout_thickness; E4 STL 0.98 mm |
| corner fillet on channels | 0.2 | mm | ASSUMPTION | 3-D Abaqus sector result replaces it when it reports |
| contour, length, throat/chamber/exit diameters | 223.47; 16.43/46.47/49.47 | mm | BSEP | contour.csv |
| ring cross-section (swept) | 46.2 mm2 head, 46.0 mm2 nozzle end, height 15.6 / 15.2 mm | mm | DERIVED | area >= 1.12 x max(n w_n h_max, 6.4^2) = 45.9 mm2 (manifold-distribution.md asks 1.05; the extra covers the rounded apex and the blends); triangular section, flank and roof 50 deg from horizontal (self-supporting), rounded; wall 1.2 mm (76 bar basis is below the printable minimum) |
| channel entry into the ring | each helical channel continues into the ring along its own helix, blended (smooth-min 1.0 mm), no step | - | ASSUMPTION | answers the manifold-uniformity brief; CFD cross-check pending |
| ring land at the nozzle end / inlet-ring inner wall | z0 = 1.5 mm; liner held at the 0.8 mm nominal over both rings (the channel-ring blend is clamped at the channel floor) | mm | ASSUMPTION | the liner under the nozzle ring is the same 0.8 mm cylinder as along the channels (0.95 mm in the ring zones); the 1.2 mm shell outside the ring supports it |
| inlet port | tube diameter 7.6 mm, tangential at 20 deg, rising 50 deg from horizontal, entering the ring along its tangent | mm | DERIVED | tube area = ring area (manifold study: one port each); self-supporting |
| outlet port | tube diameter 7.6 mm from the head ring along its tangent, rising to the flange face at r 31.03 mm, angle 0 deg | mm | DERIVED | internal transfer: ends at the flange face with an O-ring groove; the base plate carries a vertical feed and a radial gallery to the IPA plenum (E4 used ~28 x 2 mm pickups) |
| inlet fitting | 1/2 BSPP, tap 19.0 x 16, bore 12.0, boss R 11.5, tap edge >= 3 mm outside the exit-cone wall | mm | E4 CH s1, s3 | boss blended to the tube (smooth-min 3 mm); AEL J1 plumbing reuse is an ASSUMPTION |
| flange | circular disc R 44.3 mm, 8 mm thick, 45 deg underside gusset running to the rim (no flat land: a flat underside would be a horizontal bridge), chamfered rim, blended to the wall | mm | E4 STL y 0..8 | 6 stud holes M5 tapped blind (E4 tapped M5) with 6.5 mm clearance holes in the plates |
| flange bolt count, phase / PCD radius | 6, 30 deg / 35.8 | - | ASSUMPTION | E4 has 12 on PCD 158 for a 119.6 mm bore |
| machining stock | 0.3 mm on the flange face and the plug bore | mm | ASSUMPTION | E4 notes face seal as printed, bore H7: bore printed undersize and reamed |
| bore over the flange | chamber radius + 0.1 (printed 0.3 undersize) | mm | E4 CH s1 | piston-seal turn-to-size, 119.6 +0.1/-0 |
| sealing | O-ring groove (2.4 x 1.4) round the transfer port on the flange, round the IPA plenum on base-plate top, round the LOx pocket on mid-plate top, round each passage | mm | E4 INJ s5-s7 | local grooves; no groove crosses a transfer; PTFE for LOx. E4 five grooves on the plates |
| depowdering base thickness | 10.0 | mm | E4 CH s1-3 | drawing; STL shows 12.5. Sacrificial, wire-EDM cut at the exit plane; the machined-state render clips it |
| base holes | 6 x 5.5 | mm | E4 STL [8] | powder escape only through the base holes and the ring ports; the cut at z = 0 opens the channel ends |
| elements | 4 | - | BSEP | config injector.n_elements |
| element pitch-circle radius | 8.547 | mm | E4 INJ s14 x R_c | 0.368 x chamber radius (E4 22/59.8) |
| element angular phase | 0.0 | deg | ASSUMPTION |  |
| LOx nozzle R_n / inlets r_in x n / R_in | 2.088 / 0.791 x 2 / 2.088 | mm | BSEP | e5_injector_resize.csv |
| LOx vortex chamber R_vc, l_in, l_n | 2.879, 1.729, 9.121 | mm | BSEP | swirl.size rules, scaled as the resize |
| IPA nozzle R_n / inlets r_in x n / R_in | 3.123 / 0.598 x 3 / 3.123 | mm | BSEP | e5_injector_resize.csv |
| IPA vortex chamber R_vc, l_in, l_n | 3.721, 2.023, 7.048 | mm | BSEP | swirl.size rules, scaled as the resize |
| LOx post wall | 0.5 | mm | BSEP | config injector.t_post |
| vortex-chamber axial length | 4 r_in | mm | ASSUMPTION | BSEP leaves it undefined (lbar_s unused) |
| swirl inlet tilt | 0.0 | deg | BSEP | BSEP sizes tilt 0; E4 drilled 30 deg (machined) |
| plenum radius (IPA and LOx) | 14.768 | mm | ASSUMPTION |  |
| injector plug depth / plate flange thickness / top plate | 8.0 / 8 / 8 | mm | E4 flange_t; ASSUMPTION | E5 keeps the E4 three-plate stack: base, mid with LOx posts, top |
| injector bolting | the 6 flange bolts clamp chamber flange, base, mid and top plates | - | ASSUMPTION | E4 also uses 11 x M5 mid-plate holes |
| LOx inlet | 1/2 BSPP, hex boss, bore 12 | mm | ASSUMPTION | E4 3/4 BSPP is sized for 1.325 kg/s; E5 LOx is 0.47 kg/s |
| igniter port | 1/4 BSPP tap 11.4 x 11 on the top plate, passage 3.0 mm vertical at r 27.5, 180 deg, then ~46 deg in the chamber flange to the gas path at z = L - 0.7 | mm | E4 INJ s8 sizes; routing ASSUMPTION | E4 is 45 deg in the base plate; passage bore reduced from E4 4.5 so it fits the stack; full-diameter through plug and flange |
| chamber PT ports | 1.6 mm passages at r 27.5, 120 and 240 deg, then ~46 deg to the gas path | mm | E4 INJ s4; positions ASSUMPTION | tap 8.8 x 10 (1/8 BSPP) on the top plate |
| throat TC bosses | TC1 x -0.3 mm, 86.0 deg; TC2 x -10 mm, 210.5 deg; TC3 x +10 mm, 354.6 deg | - | throat-instrumentation.md | dry back-face TC in a rib: positions -0.3 / -10 (upstream) / +10 mm (downstream) from the throat, tip depth 0.80 mm; conical blended boss R 7 on the closeout, 1/8 BSPP tap 8.8 x 4.5; pilot 0.8 mm. E4 used 1.5 mm but the E5 rib is 1.16 mm at the throat, so a printed pilot cannot exceed about 0.8 mm: finish by EDM or use wet TCs |
| wall between neighbouring IPA vortex chambers | 4.65 | mm | DERIVED | pitch circle 0.368 R_c (E4 ratio); the E5 swirler IPA island wall is 0.8 mm |

#### Checks against BSEP, option C

| Check | Station | Model | BSEP | Pass |
|---|---|---|---|---|
| Bore equivalent diameter | throat z = 53.3 mm | 16.436 mm | 16.434 mm | yes |
| Bore equivalent diameter | chamber z = 111.7 mm | 46.465 mm | 46.466 mm | yes |
| Bore equivalent diameter | nozzle z = 35.0 mm | 30.673 mm | 30.674 mm | yes |
| Channel count / area normal to flow | throat | 9 / 2.188 mm2 | 9 / 2.250 mm2 | area -2.8 % |
| Channel count / area normal to flow | chamber | 9 / 4.440 mm2 | 9 / 4.500 mm2 | area -1.3 % |
| Channel count / area normal to flow | nozzle | 9 / 3.156 mm2 | 9 / 3.220 mm2 | area -2.0 % |
| Minimum liner (hot wall) | three stations | 0.8046 mm | 0.80 mm | yes |
| Minimum closeout | three stations | 1.0048 mm | 1.00 mm | yes |
| Chamber printed volume (with 10 mm base) | - | 206.9 cm3 | - | 1.695 kg IN718 at 8.19 g/cm3 |
| Injector plates (316L, machined) | base, mid, top | 43.1, 37.0, 49.5 cm3 | - | 344, 295, 396 g |
| Down-facing area within 45 degrees of horizontal | whole chamber | 10.8 % | - | channel roofs, rings, flange underside, TC boss keels |

#### Images, option C

![Isometric](img/picogk/E5_C_iso.png)
![Section](img/picogk/E5_C_section.png)
![Throat section](img/picogk/E5_C_throat_section.png)
![Inlet manifold](img/picogk/E5_C_manifold_inlet.png)
![Nozzle-end section](img/picogk/E5_C_manifold_section_exit.png)
![Head-end section](img/picogk/E5_C_manifold_section_head.png)
![Injector cut](img/picogk/E5_C_injector_cut.png)
![Overhang](img/picogk/E5_C_overhang.png)

**Final checks, option C (generator with 1.2 mm shell / +0.15 mm liner margins and feature-derived gates).** Limits: all pass. Whole-length normal liner 0.804 mm (az 170, z 88.3); channel count 9 to 9 along the length; ring sections inlet / head: area 49.2-52.0 / 45.1-49.1 mm2, minimum shell 1.07 / 1.44 mm, minimum liner 0.87 / 0.95 mm; inlet tap wall 6.57 mm outside the outer wall, 10.53 mm from the gas bore; passages full length (outlet 29.0 / 29.0 mm, worst line 0.0 mm missing; inlet 49.75 / 49.75 mm, worst line 0.25 mm); all bodies watertight, pinch-repair faces dropped: none on the chamber body; down-facing area within 45 degrees of horizontal 10.0 % (render mesh); stack check pass.

### Option D: printability: L* 1.2, CR 6.17, helix 30, 2-pass, 18 channels

Printability: L* 1.2 m, contraction 6.17, helix 30 degrees, 2-pass, 18 channels, h_far 3.0 mm. BSEP: 2.68x residual needed, fuel margin +4.1 bar, jacket dP 4.9 bar. Channel roofs are 60 degrees from horizontal (A: 25 degrees), so the channels are the least demanding part to print: down-facing area within 45 degrees of horizontal falls from 14 % to 7.8 %. The 2-pass headers and the external return line are ASSUMPTION (see Multi-pass manifolds): inlet and outlet rings stacked at the nozzle end, a turnaround ring at the head end, and an external line from the nozzle-end outlet boss to the flange boss that is not modelled. **Rings redesigned (this phase):** triangular-self-supporting trapezoid sections: inner face vertical, floor rising and roof falling at 50 degrees from horizontal, a 2 mm vertical outer face; area 1.12 x max(legs x per-leg channels x w x h_max, 6.4^2) as for the single-pass options; heights 14.9 mm (nozzle-end outlet ring, z0 = 1.0 mm), 14.9 mm (nozzle-end inlet ring, z0 = 17.4 mm), 20.9 mm (head turnaround ring, 90.7 mm2 for both legs, z0 = 242.6 mm); the rings sit outside the closeout and are fed by round pickups (R 0.75 mm) at the channel ends; shell max(closeout, 1.0) + 0.2 = 1.2 mm, base ring runs 0.6 mm into the ring slab (no coincident sheet at z = 0). **Not redesigned (still the legacy D path):** the inlet and outlet bosses (horizontal tangent bores, Ø19 tap), the flange, the return line (ASSUMPTION, not modelled) and the injector-side ports. The 3-pass 30 degree variant needs 2.47x but is 5.6 bar short of the AEL delivery; not built (D2, if wanted). Same TC placeholders and 0.2 mm fillet as A.

Chamber length 264.48 mm, throat 16.43 mm, chamber 40.81 mm, exit 49.47 mm. Voxel 0.15 mm (chamber), 0.1 mm (plates).

| Parameter | Value | Unit | Source | Note |
|---|---|---|---|---|
| channel count | 18 | - | BSEP | config cooling[0].n_channels |
| helix angle from axis | 29.999999999999996 | deg | BSEP | channels.csv; constant |
| channel normal width | 1.5 | mm | BSEP | channels.csv |
| channel height range | 1.50-3.00 | mm | BSEP | channels.csv |
| hot-wall (liner) thickness | 0.8 | mm | BSEP | channels.csv |
| closeout thickness | 1.0 | mm | BSEP | config structures.closeout_thickness; E4 STL 0.98 mm |
| corner fillet on channels | 0.2 | mm | ASSUMPTION | 3-D Abaqus sector result replaces it when it reports |
| contour, length, throat/chamber/exit diameters | 264.48; 16.43/40.81/49.47 | mm | BSEP | contour.csv |
| ring header side (square) | 7.93 | mm | DERIVED | sqrt(n x w_n x h_max) = 9.000 rounded up; manifold-distribution.md |
| ring land at the nozzle end | 1.0 | mm | ASSUMPTION | solid below the inlet ring |
| inlet / outlet port angle | 20 / 0 | deg | ASSUMPTION | inlet 20 deg as the manifold CFD blind case; outlet opposite the igniter |
| outlet transfer port bore | 7.22 | mm | DERIVED | area = ring section (manifold study: one port each); E4 used ~28 x 2 mm pickups |
| inlet boss thread / bore | 1/2 BSPP, tap 19.0 x 16, bore 12.0 | mm | E4 CH s1, s3 | AEL J1 plumbing reuse is an ASSUMPTION |
| inlet boss radius, axis height | 11.5, z = 11.0 | mm | ASSUMPTION | boss clear of the depowdering base; standpipe 5 mm radius to the ring |
| flange thickness | 8.0 | mm | E4 STL y 0..8 |  |
| flange lobe radius, bolt hole | 7.5, 6.5 | mm | E4 INJ s5 | convex R 7.5, hole 6.5 |
| flange bolt count, phase | 6, 30 deg | - | ASSUMPTION | E4 has 12 on PCD 158 for a 119.6 mm bore |
| flange waist radius / bolt PCD radius | 36.0 / 39.0 | mm | ASSUMPTION | waist = ring outer + 1.5; PCD = waist + 3.0 |
| bore over the flange | chamber radius + 0.1 | mm | E4 CH s1 | piston-seal turn-to-size, 119.6 +0.1/-0 |
| depowdering base thickness | 10.0 | mm | E4 CH s1-3 | drawing; STL shows 12.5. Sacrificial, wire-EDM cut at the exit plane; the machined-state render clips it |
| base holes | 6 x 5.5 | mm | E4 STL [8] | powder escape only through the base holes and the ring ports; the cut at z = 0 opens the channel ends |
| elements | 4 | - | BSEP | config injector.n_elements |
| element pitch-circle radius | 7.506 | mm | E4 INJ s14 x R_c | 0.368 x chamber radius (E4 22/59.8) |
| element angular phase | 0.0 | deg | ASSUMPTION |  |
| LOx nozzle R_n / inlets r_in x n / R_in | 2.088 / 0.791 x 2 / 2.088 | mm | BSEP | e5_injector_resize.csv |
| LOx vortex chamber R_vc, l_in, l_n | 2.879, 1.729, 9.121 | mm | BSEP | swirl.size rules, scaled as the resize |
| IPA nozzle R_n / inlets r_in x n / R_in | 3.123 / 0.598 x 3 / 3.123 | mm | BSEP | e5_injector_resize.csv |
| IPA vortex chamber R_vc, l_in, l_n | 3.721, 2.023, 7.048 | mm | BSEP | swirl.size rules, scaled as the resize |
| LOx post wall | 0.5 | mm | BSEP | config injector.t_post |
| vortex-chamber axial length | 4 r_in | mm | ASSUMPTION | BSEP leaves it undefined (lbar_s unused) |
| swirl inlet tilt | 0.0 | deg | BSEP | BSEP sizes tilt 0; E4 drilled 30 deg (machined) |
| plenum radius (IPA and LOx) | 13.727 | mm | ASSUMPTION |  |
| injector plug depth / plate flange thickness / top plate | 8.0 / 8 / 8 | mm | E4 flange_t; ASSUMPTION | E5 keeps the E4 three-plate stack: base, mid with LOx posts, top |
| injector bolting | the 6 flange bolts clamp chamber flange, base, mid and top plates | - | ASSUMPTION | E4 also uses 11 x M5 mid-plate holes |
| LOx inlet | 1/2 BSPP, hex boss, bore 12 | mm | ASSUMPTION | E4 3/4 BSPP is sized for 1.325 kg/s; E5 LOx is 0.47 kg/s |
| igniter port | 1/4 BSPP tap 11.4 x 11, passage 4.5, axial from the top plate at r 19, 180 deg | mm | E4 INJ s8 sizes; axial routing ASSUMPTION | E4 is 45 deg in the base plate; E5 stack needs a clear path past the chamber flange |
| throat TC bosses | TC1 x -0.3 mm, 106.6 deg; TC2 x -10 mm, 215.5 deg; TC3 x +10 mm, 335.8 deg | - | throat-instrumentation.md | dry back-face TC in a rib: positions -0.3 / -10 (upstream) / +10 mm (downstream) from the throat, tip depth 0.80 mm; conical blended boss R 7 on the closeout, 1/8 BSPP tap 8.8 x 4.5; pilot 0.8 mm. E4 used 1.5 mm but the E5 rib is 1.16 mm at the throat, so a printed pilot cannot exceed about 0.8 mm: finish by EDM or use wet TCs |
| wall between neighbouring IPA vortex chambers | 3.17 | mm | DERIVED | pitch circle 0.368 R_c (E4 ratio); the E5 swirler IPA island wall is 0.8 mm |
| coolant legs | 2 | - | BSEP | interleaved legs, channel k in leg k mod legs; leg 0 flows nozzle -> injector, alternating |
| ring headers (outer rings on the closeout, round pickups into the channel ends) | outlet nozzle end legs [1] depth 5.42 x height 14.92 mm, area 45.88 mm2, z 1.0-15.9; inlet nozzle end legs [0] depth 5.42 x height 14.92 mm, area 45.88 mm2, z 17.4-32.3; turn head end legs [0, 1] depth 7.93 x height 20.89 mm, area 90.72 mm2, z 242.6-263.5 | mm | ASSUMPTION | no E4 precedent for turnaround manifolds; trapezoid cavity, 50 deg floor and roof (self-supporting), shell 1.0 mm limit + design margin, area >= 1.12 x max(n_served x w_n x h_max, 6.4^2); pickup diameter = channel normal width |
| fuel return to the injector | external line from the nozzle-end outlet boss (1/2 BSPP) to a 1/4 BSPP boss on the chamber flange rim | - | ASSUMPTION | not modelled; its pressure drop is outside the BSEP jacket drop |
| 1/8 BSPP ports modelled | chamber PT, face TC: 60/300 deg, r 19, passage 2 mm, tap 8.8 x 10 | mm | E4 INJ s4; positions ASSUMPTION | fuel-manifold PT/TC (E4 has both) not modelled |

#### Checks against BSEP, option D

| Check | Station | Model | BSEP | Pass |
|---|---|---|---|---|
| Bore equivalent diameter | throat z = 53.3 mm | 16.436 mm | 16.434 mm | yes |
| Bore equivalent diameter | chamber z = 132.2 mm | 40.806 mm | 40.806 mm | yes |
| Bore equivalent diameter | nozzle z = 53.6 mm | 16.447 mm | 16.449 mm | yes |
| Channel count / area normal to flow | throat | 18 / 2.189 mm2 | 18 / 2.251 mm2 | area -2.7 % |
| Channel count / area normal to flow | chamber | 18 / 4.438 mm2 | 18 / 4.500 mm2 | area -1.4 % |
| Channel count / area normal to flow | nozzle | 18 / 2.191 mm2 | 18 / 2.252 mm2 | area -2.7 % |
| Minimum liner (hot wall) | three stations | 0.8046 mm | 0.80 mm | yes |
| Minimum closeout | three stations | 1.0048 mm | 1.00 mm | yes |
| Chamber printed volume (with 10 mm base) | - | 269.8 cm3 | - | 2.209 kg IN718 at 8.19 g/cm3 |
| Injector plates (316L, machined) | base, mid, top | 26.6, 44.1, 56.8 cm3 | - | 213, 353, 454 g |
| Down-facing area within 45 degrees of horizontal | whole chamber | 5.5 % | - | channel roofs, rings, flange underside, TC boss keels |

#### Images, option D

![Isometric](img/picogk/E5_D_iso.png)
![Section](img/picogk/E5_D_section.png)
![Throat section](img/picogk/E5_D_throat_section.png)
![Inlet manifold](img/picogk/E5_D_manifold_inlet.png)
![Nozzle-end section](img/picogk/E5_D_manifold_section_exit.png)
![Head-end section](img/picogk/E5_D_manifold_section_head.png)
![Injector cut](img/picogk/E5_D_injector_cut.png)
![Overhang](img/picogk/E5_D_overhang.png)

**Final checks, option D: the limits FAIL (the build is marked PIPELINE_FAILED_LIMITS).** Meshes watertight, all bodies, no pinch-repair faces dropped (after the base-ring fix); channel count 18 at every station; liner at the three stations 0.805 mm radial, closeout 1.005 mm; chamber 269.8 cm3, **2.21 kg IN718** (the table's 1.86 kg was for the old thin rings); down-facing area within 45 degrees of horizontal 4.2 % (render mesh; 5.5 % on the decimated copy), the lowest of the four. Ring sections (area / shell / wall to the channels / to the neighbouring ring): outlet ring 45.8 mm2, 1.04 mm, 1.15, 1.85; inlet ring 45.8-46.0 mm2, **0.99-1.00 mm**, 1.15, 1.85; head turnaround ring 90.7 mm2, 1.20 mm, 1.15, - . The two failures:

- **Whole-length normal liner 0.564 mm at az 50, z 24.9 mm (limit 0.8).** The legacy inlet boss: its Ø19 tap bore, on a tangent axis at ring height (z = 24.9 mm), passes within 0.56 mm of the hot wall at the nozzle end, where the bore radius is only 20.4 mm. The swept options solve this with a tap-clearance search along an inclined axis (tap edge >= 3 mm outside the nozzle wall); the legacy horizontal boss has no such freedom.
- **Inlet-ring shell 0.99-1.0 mm at az 80-340 (limit 1.0, nominal 1.2).** Not traced to a cause; the turnaround ring measures exactly 1.20 mm, so the nozzle-end rings lose 0.2 mm somewhere in the interaction with the base ring and the 50 degree floor.

**D is held as failed and documented; no further D work unless Ethan asks (dropping it has been recommended, since A-t solves printability).** D therefore cannot meet the 0.8 mm liner limit without redesigning its ports as the swept options do (inclined tangent tubes, tap clearance search, flange, return line): a new generator path. BSEP gives D the worst wall temperature (1673 K) and the heaviest chamber now (2.21 kg), and A-t is recommended; D is not worth that work unless the 30 degree channel overhang (the reason for D) turns out to matter. The channel-count check of the multi-pass scan counted the bore and outer-skin loops of the chamber mesh (20 for 18 channels); it now counts cavities on the fluid mesh.
