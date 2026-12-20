# Printable CAD from the design config (PicoGK in the app)

!!! note "Status, 2026-12-18"
    Every part builds from the config and has its own checks. The design basis is `configs/e5_60bar_2kN_design_280.yaml` (246.65 mm contour, 280 mm is a design limit, confirmed by Ethan 2026-12-19); `configs/e5_60bar_2kN_design.yaml` (311 mm, contraction 5) was also built and is a reference only. The failures are listed in section 6.

The app builds printable geometry straight from the design config. Python computes every dimension (wall tables, ring cavities, ports, flange, injector plates) into one JSON file in millimetres, and a thin C# generator (`bsep_sim/cad/picogk/`) draws it as a voxel model with PicoGK 2.3.0 on .NET 9. Meshes are checked in Python and shown in the app as model-tree nodes, each of which builds and checks on its own.

Code: `bsep_sim/cad/` (`params.py` config to JSON, `build.py` toolchain and process, `checks.py` print checks, `tree.py` the nodes, `compare.py` coupon comparison, `preview.py` viewport mesh). Server tasks: `bsep_sim/server/cad_tasks.py`. Tests: `tests/test_cad.py`. The older E4-heritage options (`cad/e5_picogk`, [PicoGK build options](picogk-build.md)) are left as they were.

## 1. Toolchain

| Item | State |
|---|---|
| .NET | `~/.dotnet/dotnet`, SDKs 8.0.418, 9.0.311, 9.0.313, 10.0.103; runtimes 8.0.24, 9.0.13, 9.0.15, 10.0.3 (arm64) |
| PicoGK | NuGet 2.3.0 used (1.7.6 and 1.7.7.4 are also in the cache); target net9.0 |
| Build | sources are copied to `~/picogk-builds/bsep/proj`, built to `~/picogk-builds/bsep/bin/bsepcad.dll`; nothing native is on the exFAT drive |
| Output | full-resolution STLs in `~/picogk-builds/bsep/out/<config>_<hash>_<node>_<voxel>/` (up to 100+ MB each), cached by a hash of the parameters and the C# sources |

Nothing had to be installed. The old `cad/e5_picogk/build.sh` still builds. Check with `python -c "from bsep_sim.cad import build; print(build.doctor())"` or the `cad_tree` task.

## 2. The model tree

Each node builds from the config, writes its STL and runs its checks. "Support" lists the neighbours that are meshed with the part for the overhang check only (the part is judged as it sits on them while printing).

| Group | Node | What it is | Voxel, mm | Support |
|---|---|---|---|---|
| Simple | `coupon_ring` | 18 channels at the injector end, 20 mm tall (the test-print chamber section) | 0.1 | |
| Simple | `plate` | disc with centre bore and bolt circle (flange blank) | 0.1 | |
| Engine | `chamber` | injector face to throat: liner, helical channels, the 9 to 18 split; finished hot-wall zone as a tag body | 0.2 | |
| Engine | `nozzle` | throat to exit plane: liner and 9 channels | 0.2 | chamber |
| Engine | `head_ring` | outlet manifold ring at the injector end and its bore through the flange | 0.2 | flange, chamber |
| Engine | `exit_ring` | inlet manifold ring at the nozzle end and the inclined tapped boss | 0.2 | nozzle |
| Engine | `flange` | disc, piston bore, bolt circle, outlet bore, igniter and PT passages | 0.15 | |
| Engine | `assembly` | all printed bodies carved together; height and fit | 0.25 | |
| Injector | `injector_base`, `injector_mid`, `injector_top` | machined 316L plates, E4 heritage layout from `cad/e5_picogk/src/Injector.cs`, element sizes from `data/e5/e5_injector_resize.csv` | 0.1 | |

"Branches" is read as branches of this tree, since the project is not a git repository.

Print frame (no 10 mm sacrificial base is modelled): z up, the flange back face (the bed) at z = 0, the injector face at z = 8 mm, the nozzle exit at the top. The channel helix is left-handed as in the CFD, obtained by evaluating the right-handed frame at y to -y.

## 3. Channel definition

The same definition as the test-print coupons (`cad/print_coupons/README.md`):

- 9 helical channels at 65 deg from the axis, held at the liner's coolant face, splitting to 18 at x = -23.8 mm from the throat with the nose and branch shape of `tools/e5_channel_split.py` (the generator uses that `Shape` through the JSON, checked against it in `tests/test_cad.py`).
- 1.5 mm normal width, constant with depth ("screw" mode: tan(beta) = R tan(65 deg) / R_liner). `tools/print_split.py` keeps cos(beta) fixed at the liner face, so its channels are about 5 % wider at the first mm of depth; the generator follows the chamber coupon.
- Gable roof following the slope, 0.2 mm corner fillets, liner 0.8 mm and closeout 1.0 mm along the wall normal.
- Channel pattern phase 5.16 deg, fitted to the chamber coupon (it has no physical meaning).
- The finished hot-wall zone (injector face to +20 mm past the throat, z_c 0 to 274.65) is a separate tag body (`jacket_chamber_finish.stl`) with finish stock 0 mm (the finishing method is open). Skin depth 0.5 mm.

## 4. Parameter sources

| Quantity | Value | Source |
|---|---|---|
| Wall tables (r, liner, height, width, roof angles, helix, envelope) | from the sim wall tables of the config | `build_params.wall_tables` |
| Contour length | 311.01 mm; throat at x_c = 254.65 mm | config |
| Flange | 8 mm thick, R 39.71 mm, 6 bolt holes 6.5 mm on a 33.26 mm radius, bore = chamber radius + 0.1 mm | E4 sizes; bolt count and phase are an ASSUMPTION |
| Head ring | cavity 91.5 mm2 (18 channels x 4.5 mm2 x 1.12 = 90.7 mm2 required), 18.2 mm tall, 7.75 mm wide; floor 3.5 mm above the injector face | sized here, 1.12 area margin |
| Exit ring | cavity 45.5 mm2 (9 x 4.5 x 1.12 = 45.4 mm2 required), 12.0 mm tall, 6.0 mm wide; 1 mm below the exit plane | sized here |
| Ring shape | flat floor, 50 deg flank and roof, 1.1 mm wall, 1.0 mm fillets except a sharp roof apex, 45 deg skirt under the ledge to the jacket or the flange | printing |
| Outlet | vertical bore of the ring-area diameter (10.8 mm) through the flange at theta = 0 | ASSUMPTION on routing |
| Inlet | bore tangent to the ring and descending 50 deg away from it (`port_beta`), boss R 11.5 mm, end face cut at 50 deg; only the flow bore (ring-port diameter, 7.6 mm) is printed, the 12 mm bore and the 19 mm x 16 mm tap are drilled after printing and the end face is spot-faced square | E4 boss and thread, ASSUMPTION on routing |
| Igniter and PT passages | 3.0 mm (igniter, 180 deg) and 1.6 mm (PT, 120 and 240 deg) inclined through the flange to the chamber wall | E4 sizes, ASSUMPTION on angles |
| Injector plates | legacy Injector.cs generator with `length` 0 | E4 INJ s5 to s14 ratios |

## 5. Checks

Each node returns watertight, one body, closed internal voids (trapped powder), build height and overhang rows, plus a min wall row for jackets and rings. Powder escape is the closed-void row: the assembly has none, and the two manifold bores and the channel ends are the exits. A node built at a coarser voxel than its default is marked `coarse` and its overhang row says the 45 deg faces carry voxel noise.

- Watertight, bodies and closed voids come from the indexed mesh in C# (open and non-manifold edges, connected components, shells of negative volume). Zero-volume specks under 0.01 mm3 are ignored and reported.
- Build height is against the 280 mm printer limit. Every node has the row; the assembly's value includes the 10 mm sacrificial base and 0.3 mm stock (`base_h`, `stock_h`), which the other nodes do not model.
- Liner: `min liner mm (mesh)` on the chamber, the nozzle and the assembly's throat window (throat -15 to +15 mm) uses `min_liner` of `tools/e5_channel_floor.py` (shortest distance from the hot wall to any channel surface, [channel floor](channel-floor.md), recommendation 4) and fails below 0.8 mm. The floor is the 0.805 mm normal offset of the hot wall (0.8 mm plus a 5 micron margin so voxel discretisation cannot go under), drawn as an arc at constant offset. The throat is not copied from the coupon builder's `throat_section`.
- Overhang: faces pointing down and flatter than 45 deg from horizontal, not on the bed. A face counts when it is more than 3 deg under the limit (voxel noise; the gable roofs are 42.8 deg on a constant-pitch helix) and its patch has a plan-view hydraulic diameter of 0.6 mm or more (a 0.2 mm corner fillet has a shallow arc about 0.3 mm wide that is not a bridge). Rings and the nozzle are judged with their support neighbours in place and faces below the part itself are not judged. Injector plates are machined, so their overhang is informational.
- `deep=true` runs `tools/printability_check.py` (thin walls, gaps, trapped voids). It takes minutes on meshes of millions of faces and was not run on the engine parts; use it on a coarse voxel.

## 6. Results (2026-12-18 and 2026-12-19)

Simple parts against the test-print coupons (`python -m bsep_sim.cad.compare MINE COUPON z...`):

| Check | Built | Reference | Difference |
|---|---|---|---|
| Chamber coupon ring volume, mm3 | 8459.0 | 8447.6 (coupon STL) | +0.13 % |
| Bore radius, mm | 18.357 | 18.356 | |
| Channel centroid radius, mm | 20.643 | 20.643 | |
| Channel area, mm2 | 11.267 | 11.285 | -0.2 % |
| Channel count and pitch | 18 at 20 deg | same | |
| Twist over 9 mm, deg | -2.29 | -2.28 | same handedness |
| Section mismatch at 4 planes | about 2.2 mm2 per plane | | mean boundary offset 0.01 mm |
| Overhang histogram | peak at 42.5 to 45 deg | README: minimum 42.8 deg | matches |
| Split window, per-channel areas, z = 6.07 and 9.07 mm | within about 1 % | `print_split.build(0.1)` rebuild | agrees; at z = 3.07 mm the built channels are 5 % narrower (see section 3) |
| Plate volume, mm3 | 29435.8 | 29439 by hand (disc minus bore and six holes, 0.5 mm rim chamfer) | 0.01 % |
| Flange volume, mm3 | 28644.9 | 28647 by hand (disc, bore, six holes, outlet bore, three passages, chamfer) | 0.007 % |

The split coupon STL in the repo (`cad/print_coupons/e5_split_section_full_1to1.stl`) and a rebuild of it with `print_split.build(0.1)` are not watertight (about 2100 components), so section areas cannot be taken from either; the split comparison above used per-channel section areas. This is for the test-print work.

Engine parts from `configs/e5_60bar_2kN_design_280.yaml` (246.65 mm contour, 21.7 mm chamber radius), from the cached `result.json` of each node:

| Node | Voxel, mm | Volume, mm3 | Height, mm | Result |
|---|---|---|---|---|
| `chamber` | 0.2 | 96138 | 190.29 | all checks pass, liner 0.8034 mm; overhang 0 mm2 beyond the 3 deg band (20998 mm2 are the 42.8 deg roofs inside it) |
| `nozzle` (with chamber) | 0.2 | 27386 | 56.36 | liner 0.8036 mm; overhang 38 mm2 in 9 patches at the throat roofs, see failures |
| `head_ring` (with flange and chamber) | 0.2 | 7825 | 30.79 | overhang 2.2 mm2 in one patch (under the igniter passage), see failures |
| `exit_ring` (with nozzle) | 0.2 | 20922 | 54.23 | all checks pass |
| `flange` | 0.15 | 32256 | 8.00 | all checks pass |
| `assembly` | 0.25 | 165537 | 264.95 (254.65 plus base and stock) | watertight, one body, no closed voids (powder leaves through the two manifold bores); height passes (15 mm under 280); liner 0.8024 mm in the throat window; overhang 54.9 mm2, all at the throat roofs (62.6 before the head-ring bore cone) |
| `injector_base`, `injector_mid`, `injector_top` | 0.1 | 39698, 34901, 46770 | 14.0, 20.87, 20.0 | watertight, one body each; overhang informational on the two machined plates with flat faces. E4-ratio layout scaled to the chamber radius, not an injector design for it |

311 mm config (`e5_60bar_2kN_design.yaml`), same nodes, before the inlet boss was turned downward: chamber 105495 mm3 and nozzle 27350 mm3 (same results as above: 0 and 38.5 mm2), head ring 7.4 mm2, exit ring passes with the rising boss, assembly 348.06 mm tall (319.0 mm at the exit plane plus the 29 mm the rising boss adds) and 65.3 mm2 at the throat.

Min wall is by construction (liner 0.8 mm, closeout 1.0 mm, ring shell 1.1 mm, from the parameters), not measured on the mesh. The deep check (thin walls and gaps from the mesh) was not run on the engine parts.

Ring cavities were checked by hand: head 91.5 mm2 against 90.7 required, exit 45.5 against 45.4.

### Failures

1. **Height.** The assembly from the 280 config prints 264.95 mm tall (254.65 mm of part plus the 10 mm base and 0.3 mm stock the 280 design counts) against the 280 mm limit. The 311 mm config is 319.0 mm at the exit plane and fails. The inlet boss rose 29 mm above the exit plane when it pointed up at 50 deg (348.06 mm for the 311 config, about 284 mm for the 280 config), so the generator now routes the inlet downward at 50 deg (`port_beta = -50`; `+50` gives the old routing). That routing is mine (ASSUMPTION): check it against the AEL plumbing.
2. **Throat roofs.** The first channel roofs above the throat (z = 263.0 to 263.1 mm on the 311 config, x_c about 255) have ridge patches 1 to 4 deg from horizontal, 9 patches of about 4.4 mm2 and 1 mm span (38.3 mm2 on the 280 nozzle at 0.2 mm, same place). In the assembly at 0.25 mm the same region gives 65 to 67 mm2 in patches of 0.6 to 0.8 mm span. The chamber below the throat has none. The wall tables change the roof facet angles quickly there (38.9 and 38.5 deg at the throat, 64.9 and 14.8 deg at x_c = 256 on the 311 config), which fits the throat-arc squeeze listed as A23 on the GitHub issue tracker. The cause was not traced further.

   Variant `configs/e5_60bar_2kN_design_280_r2.yaml` (R2 = 1.0 r_t, same channels): the nozzle overhang rises from 38.3 to 82.7 mm2 (chamber unchanged at 0). The area per 0.5 mm of height above the throat is 13 to 17 mm2 from z = 198.5 to 201.0 mm (2.7 mm) with R2 1.0 against about 20 mm2 in the first 0.5 mm only with R2 0.382. So a gentler curve spreads the same fault over a longer stretch of wall. The roof facet angles at the throat are 38.8 / 38.6 deg in both, under the 42 deg limit, which points at the channel shape at the throat and not at the curve. This is a reading of the facet tables; it was not tested by changing them.
3. **Head ring outlet.** The vertical outlet bore used to end in a flat cap at z = 19.3 mm where it cuts the ring wall (9.5 mm2 in three patches, 1.2, 0.9 and 0.7 mm span). It now ends in a cone at `port_cap_deg` = 50 deg from horizontal (apex 6.4 mm above the old cap, inside the cavity height), with the solid around it offset by the 1.1 mm ring wall along the cone normal. The head ring overhang is 2.2 mm2, one patch with 0.9 mm span near x = -22.2 mm, z = 9.2 mm: the underside of the 45 deg support skirt where it meets the liner (a 22 deg face 0.8 mm wide), not the bore.
4. **Rings need support.** Alone, the head ring (shell bottom on the flange) and the exit ring (shell bottom on the jacket) have flat undersides; both pass only with their neighbours in place, which is how they print.
5. **Machined injector plates.** Overhang is informational for the base and mid plates (flat plate faces, 3838 and 4712 mm2); they are not printed.
6. **Not done.** Mesh-based thin-wall and gap checks on the engine parts; wall finishing stock (0 mm, method open); an injector design for the 280 chamber (the plates are the E4 layout scaled); the 12 mm inlet bore and the tap (drilled after printing).
7. **Meshing coincidence.** Two bodies that meet on a plane lying exactly on a voxel layer come out separated or with a zero-thickness face (seen at the flange to jacket plane and at the injector mid plate posts). Bodies now overlap by 0.3 mm where they join; keep this in mind for new parts.

## 7. Server tasks and payload

Tier-3 tasks (`bsep_sim/server/cad_tasks.py`), with progress and cancel (cancel kills the dotnet process):

- `cad_tree`: nodes, groups, toolchain.
- `cad_part` `{part, voxel?, window?, deep?, force?}`: build and check one node.
- `cad_engine` `{parts?, voxel?, force?}`: every engine node in order, then the assembly, with a `failures` list.

A `cad_part` result carries `node`, `label`, `ok`, `stl` (local full-resolution path, off the drive), `preview_url` (coarse mesh under `/files/runs/cad/<stamp>/`), `urls.result`, `volume_mm3`, `bbox`, `topology`, `checks` (name, value, limit, ok, note), `overhang` (areas, angle percentiles, the largest patches with positions), `tags.finish` for the chamber, `params_hash`, `voxel_mm`, `seconds`, `cached`. 

The task builds from whichever config the app is running; the 280 config needs no other change.

## 8. Run it

```bash
source ~/.venvs/bsep-sim/bin/activate
python -c "from bsep_sim.cad import tree; r = tree.build_node('configs/e5_60bar_2kN_design.yaml', 'chamber'); print(r['ok'], r['stl'])"
pytest tests/test_cad.py
```

The one real build in the tests (`coupon_ring`, 0.15 mm voxels) is compared with the coupon STL and takes under a minute. The rings take 10 to 15 minutes each at 0.2 mm because they are meshed twice (alone and with their support).
