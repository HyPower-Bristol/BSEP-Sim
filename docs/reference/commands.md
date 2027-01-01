# Commands

Every command of `bsep` with its options. Type `bsep COMMAND --help` for the same list in the terminal. The page is written from the code by `docs/tools/reference_tables.py`, so it matches the version it came with.

`CONFIG` is a design file, such as `configs/demo_3kN_40bar.yaml`. Pressures are absolute and in bar unless the option says otherwise. Add `--debug` before the command to see the full error message. Exit code 3 means that the case was solved and a check failed ([exit codes](../models/design-report.md#exit-codes)).

## Start the app

### bsep app

Desktop window: the live server plus BSEP-Sim/CAE in a native window.

```bash
bsep app [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--page PAGE` | Page to open, /old for the older app (default /cae/) |  |
| `--workers WORKERS` | Number of processes to use | `2` |

### bsep serve

Live calculation server on 127.0.0.1 (WebSocket + REST). Test page at /dev.

```bash
bsep serve [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--port PORT` | Port on this computer | `8765` |
| `--workers WORKERS` | Worker processes for the cooling march and tier 3 (default 2) |  |

### bsep ui

Start the browser UI.

```bash
bsep ui [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--port PORT` | Port on this computer | `8080` |

## Design an engine

### bsep check

Validate a config and list what it will compute.

```bash
bsep check CONFIG
```

### bsep run

Steady analysis. Writes a run folder.

```bash
bsep run CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | Run folder (default runs/&lt;name>) |  |
| `--no-regen` | Leave out the cooling march |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) or needs a decision, or was left out with --no-regen |  |

### bsep report

Full design report (HTML + Markdown + data files).

```bash
bsep report CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | Report folder (default runs/&lt;name>_report) |  |
| `--format FORMAT` | Comma list of html, md, pdf (default html,md) |  |
| `--pdf` | Also write report.pdf (A4, text and tables vector, figures 300 dpi) |  |
| `--datasheet` | Also write the one-page datasheet, datasheet.html and datasheet.pdf |  |
| `--quick` | Skip the residual band, the transient and the what-if sensitivity |  |
| `--zip` | Also write the report folder as one zip to send, without folders of this computer in it |  |
| `--no-band` | Leave out the residual band |  |
| `--no-transient` | Leave out the start-up and shutdown |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) or needs a decision |  |
| `--workers WORKERS` | Worker processes for the band (default up to 6) |  |
| `--no-sensitivity` | Leave out the what-if sensitivity |  |

### bsep datasheet

One-page datasheet: HTML + PDF (about a minute: the design and its bare-wall twin are analysed).

```bash
bsep datasheet CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | Output path or stem. Writes .pdf and .html (default runs/&lt;name>_datasheet.pdf) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) or needs a decision |  |

### bsep safety-case

The design checks sorted by what failed and what is still open, for a review by people (gives no approval).

```bash
bsep safety-case CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | Folder (default runs/&lt;name>_safety_case) |  |
| `--quick` | Leave out the residual band and the transient. Their rows read NOT CHECKED |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) or needs a decision |  |
| `--workers WORKERS` | Worker processes for the band (default up to 6) |  |

### bsep diff

Two designs side by side: every input that differs, and the main results.

```bash
bsep diff CONFIG OTHER [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Design A | |
| `OTHER` | Design B | |
| `-o, --out OUT` | Folder for design_diff.html and .md (default: print only) |  |

### bsep materials

Material library: list, preview, compare, or try other liners in a design.

```bash
bsep materials NAMES [options]
```

| Option | Meaning | Default |
|---|---|---|
| `NAMES` | Liner or table names: one previews it, two or more compare them | |
| `--property k\|cp\|rho\|E\|nu\|thermal_strain\|alpha\|yield\|uts\|elongation` | Property to compare (default k) |  |
| `--T T` | Temperature of the preview, K | `600` |
| `--design CONFIG` | What-if table: this design with each liner that has the data (or with the names given) |  |
| `-o, --out OUT` | Also write the result as JSON |  |

### bsep checks

Pressure-part checks of a cooled design: PASS, FAIL or NOT CHECKED, load split and wall sizing.

```bash
bsep checks CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | Also write the result as JSON |  |

### bsep sector

3-D sector of the cooled wall: one channel pitch, solved here, with Abaqus and CalculiX decks.

```bash
bsep sector CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--x-mm X_MM` | Middle of the sector, mm from the throat (default: the hottest station) |  |
| `--fine` | A finer mesh, about twice as slow |  |
| `--decks FOLDER` | Write mesh.inp, heat.inp and stress.inp |  |
| `--solver abaqus\|calculix` | Solver the decks are for | `abaqus` |
| `--check` | Run the decks in CalculiX and compare (needs ccx) |  |

### bsep injector

Injector sizing at the design point, every element type (config injector block).

```bash
bsep injector CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--elements ELEMENTS` | Element count(s) (overrides injector.n_elements) |  |
| `-o, --out OUT` | JSON path (default runs/&lt;name>_injector.json) |  |
| `--svg SVG` | Also write the element section and face drawing to this SVG file |  |
| `--cstar` | Also compare the c\* efficiency input with reported values and the prediction |  |

### bsep orifice

Plain orifice sizing for any fluid. No config.

```bash
bsep orifice [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--fluid FLUID` | Water, IPA, LOX, N2O, ethanol, methane, RP1, N2 or a CoolProp name |  |
| `--p-up P_UP` | Upstream pressure, bar abs |  |
| `--p-down P_DOWN` | Downstream pressure, bar abs |  |
| `--dp DP` | Pressure drop, bar |  |
| `--T T` | Inlet temperature, K |  |
| `--mdot MDOT` | Total mass flow, kg/s (gives the diameter) |  |
| `--d D` | Hole diameter, mm (gives the flow) |  |
| `--n N` | Number of holes | `1` |
| `--cd CD` | Discharge coefficient |  |
| `--l-over-d L_OVER_D` | Length/diameter of a square-edged hole: Cd from the correlation |  |
| `--rho RHO` | Liquid density, kg/m3 (instead of --fluid and --T) |  |
| `--mu MU` | Viscosity, Pa s (with --rho) |  |
| `--p-vap P_VAP` | Vapour pressure, bar abs (with --rho) |  |
| `--n2o-model nhne\|spi\|hem` | Flow model for boiling nitrous oxide | `nhne` |
| `--json JSON` | Also write the result as JSON |  |

### bsep feed

Pressure-fed supply: line, valve and bottle sizes, tank-to-chamber budget, burn with tank blowdown or regulator.

```bash
bsep feed CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--system FILE.yaml` | Feed system file (default: the config's feed_system block) |  |
| `--example` | Use the made-up feed system of the demo engine |  |
| `--burn S` | Burn time for the sizes and the burn march (default 5) |  |
| `--no-march` | Budget and sizes only |  |
| `--transient start\|stop\|both` | Also run the start or stop with pressure waves in the lines |  |
| `--sequence` | Also plan the test order: purge, chill-down, start, stop and purge |  |
| `--calibrate FIRES.yaml` | Line loss factor and orifice area from measured fires: a file with a list called fires, or none for the ones in the feed system. Writes the feed system with both as labelled inputs |  |
| `--fire-csv FILE.csv` | With --calibrate: a reduced fire. Needs --p-amb, and --tank-fuel or --tank-ox |  |
| `--p-amb BAR` | Ambient pressure of --fire-csv |  |
| `--tank-fuel BAR` | Gas pressure in the fuel tank in --fire-csv, abs |  |
| `--tank-ox BAR` | Gas pressure in the oxidiser tank in --fire-csv, abs |  |
| `--err-flow PCT` | Stated error of the flows in --fire-csv |  |
| `--err-p BAR` | Stated error of the pressures in --fire-csv |  |
| `--gas-model adiabatic\|isothermal` | Override the heat-exchange limit of the gas |  |
| `-o, --out OUT` | Folder for feed.json and feed_burn.csv (default runs/&lt;name>_feed) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep igniter

Igniter: torch size, spark ignition margin, heat given to the engine flow, start timing.

```bash
bsep igniter CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--igniter FILE.yaml` | Igniter file (default: the config's igniter block) |  |
| `--example` | Use the made-up torch of the demo engine |  |
| `--start` | Also run the engine start on its feed lines with this igniter (needs a feed_system block with valve times) |  |
| `--feed-example` | Use the made-up feed system of the demo engine for --start |  |
| `-o, --out OUT` | Folder for igniter.json (default runs/&lt;name>_igniter) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep joints

Bolts, flange thickness, joint separation and O-ring of the chamber joints.

```bash
bsep joints CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Design file with a structures.joints list | |
| `-o, --out OUT` | Also write the checks as CSV |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep flaw

Growth of a flaw in the hot wall over the fires, and the largest flaw that survives them.

```bash
bsep flaw CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Design file with cooling and structures | |
| `--depth DEPTH` | Depth of the flaw, mm (default structures.flaw.depth) |  |
| `--aspect ASPECT` | Depth over half the surface length, up to 1 for a half circle | `1` |
| `--fires FIRES` | Fires to survive (default the larger of structures.n_fires and required_cycles) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep printstrain

Distortion and residual stress of the printed wall by the inherent-strain method.

```bash
bsep printstrain CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Design file with cooling and structures.closeout_thickness | |
| `--strain STRAIN` | Inherent strain in the plane of a layer, negative for shrinking, such as -0.003 (default structures.print_strain.strain) |  |
| `--along ALONG` | Inherent strain along the print (default structures.print_strain.along, 0) |  |
| `--tolerance TOLERANCE` | Largest movement of the bore that you accept, mm |  |
| `--fires FIRES` | Also run this many fires at the hottest station with and without the residual stress (2 or more, about 30 s) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep ratchet

Thinning of the hot wall over several fires with three hardening laws.

```bash
bsep ratchet CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Design file with cooling and structures.closeout_thickness | |
| `--fires FIRES` | Number of fires | `3` |
| `--burn BURN` | Length of each fire, s (default structures.burn_time) |  |
| `--x X` | Station, mm from the throat (default the hottest) |  |

### bsep manifold

Jacket ring manifold: the smallest tapered or constant ring that keeps the channel flows even.

```bash
bsep manifold CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--ring inlet\|outlet` | Ring to size, the one at the inlet or the one at the outlet of the jacket |  |
| `--target PCT` | Largest (max - min) / mean of the channel flows, % (default 2) |  |
| `--side-max MM` | Largest side of the square section (default 15) |  |
| `--side-min MM` | Smallest side (default 1.5) |  |
| `--ports-max PORTS_MAX` | Size rings with 1 port up to this many (default 2) |  |
| `--shape PORT_MM END_MM PORTS` | Check this ring and do no search |  |
| `-o, --out OUT` | Folder for manifold.json and ring_section.csv (default runs/&lt;name>_manifold) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep ring

Ring inlet manifold: port count and header size for even channel flow, with a check against 3-D runs.

```bash
bsep ring CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--goal even\|small` | Even: smallest spread within the volume limit. small: smallest ring within the spread limit | `even` |
| `--ports PORTS` | Inlet port counts allowed (default 1 2) |  |
| `--ports-out PORTS_OUT` | Outlet port counts allowed (default: as in the config) |  |
| `--volume-max CM3` | Largest ring volume (default: the starting ring's) |  |
| `--spread-max PCT` | Largest (highest - lowest) / mean channel flow, percent |  |
| `--side-max MM` | Largest header side |  |
| `--quick` | Leave out the full analysis with both rings (reported as NOT CHECKED) |  |
| `--cfd START_COARSE START_MEDIUM CHOSEN_COARSE CHOSEN_MEDIUM` | Job folders or result files of the 3-D runs of both rings |  |
| `-o, --out OUT` | JSON path of the whole result (default none) |  |

### bsep mass

Dry mass, metal and jacket volumes, trapped coolant, fill and purge time from the geometry.

```bash
bsep mass CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | CSV of the parts (default none) |  |
| `--closeout MM` | Closeout thickness (default structures / transient block) |  |
| `--material PART=CONDITION` | Liner, rib, closeout or injector_plate |  |
| `--extra NAME:CM3[:MATERIAL]` | A further part of this volume (e.g. rings, injector body) |  |
| `--extra-kg NAME:KG` | A further part of this mass |  |
| `--purge-mdot KG_S` | N2 purge mass flow |  |
| `--purge-p BAR` | Jacket absolute pressure during the purge |  |
| `--purge-T K` | Temperature of the purge gas, K | `293.15` |
| `--purge-volumes PURGE_VOLUMES` | Jacket volumes of N2 swept (time reported as t_sweep) | `1` |

### bsep export

Contour (CSV, DXF), cooling channels (CSV, DXF layers) and STL of the gas volume, liner and channels.

```bash
bsep export CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | Output folder (default runs/&lt;name>_export) |  |
| `--displacement` | Draw the wall outside the designed contour by the boundary-layer displacement thickness, so that the core flow sees the designed shape (runs the cooling march) |  |
| `--no-mirror` | DXF: upper half only |  |
| `--no-stl` | Leave out gas.stl, liner.stl and channels.stl |  |

### bsep cad

Printable parts with PicoGK: list, build and check them, or write the generator's parameter JSON.

```bash
bsep cad CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--part PART` | Part name(s), or `all` (default: list the parts and what is installed) |  |
| `--voxel VOXEL` | Voxel size in mm, 0.04 to 1 (default: each part's own) |  |
| `--set NAME=VALUE` | Drawing sizes from DEFAULTS in bsep_sim/cad/params.py, such as ring_style=liner |  |
| `--force` | Build again even if the same part is kept from before |  |
| `--params FILE` | Write the parameter JSON the generator reads and stop (needs no toolchain) |  |
| `--json FILE` | Write every result as JSON |  |

### bsep printcheck

Print check of any STL file: closed mesh, height, overhang, thinnest wall, narrowest gap and trapped powder.

```bash
bsep printcheck STL [options]
```

| Option | Meaning | Default |
|---|---|---|
| `STL` | STL file, binary or text | |
| `--build +x\|-x\|+y\|-y\|+z\|-z` | Build direction in the file, plate at the low end. Write a negative one as --build=-z | `+z` |
| `--unit mm\|cm\|m\|inch` | Unit of the file, which an STL does not hold (default mm) |  |
| `--wall MM` | Thinnest wall the printer makes (default 0.8) |  |
| `--gap MM` | Narrowest gap that powder leaves (default 1) |  |
| `--overhang DEG` | Lowest angle from horizontal without support (default 35, an overhang of 55 from vertical) |  |
| `--height MM` | Build height of the printer (default 300) |  |
| `--json FILE` | Write the whole result |  |

### bsep readstl

Read the hot-wall contour and the cooling channels of a chamber back from its STL file.

```bash
bsep readstl STL [options]
```

| Option | Meaning | Default |
|---|---|---|
| `STL` | STL file of the chamber, liner or jacket | |
| `--axis auto\|x\|y\|z` | Engine axis in the file (default: the longest side) |  |
| `--injector auto\|low\|high` | End of the axis where the injector sits (default: where the bore changes least) |  |
| `--unit mm\|cm\|m\|inch` | Unit of the file (default mm) |  |
| `--step MM` | Distance between two cuts (default 1) |  |
| `--compare CONFIG` | Design to put beside it |  |
| `-o, --out FOLDER` | Write contour.csv, channels.csv and result.json |  |

### bsep extension

Nozzle extension, cut-back or swap on fixed hardware: thrust and Isp against altitude, separation, side loads, joint conditions, mass. Or a family of nozzles over altitude and Pc.

```bash
bsep extension HARDWARE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `HARDWARE` | As-built engine file (.yaml) or an engine config (frozen on the spot) | |
| `--p-amb P_AMB` | Ambient pressure, bar abs (default 1.01325) |  |
| `--fuel-T-c FUEL_T_C` | Fuel temperature, degC (default: the design's) |  |
| `--ox-T-c OX_T_C` | Oxidiser temperature at the injector, degC (default: the design's, or LOx at 90.17 K) |  |
| `--eta ETA` | C\* efficiency (default: the hardware's design value, flagged) |  |
| `--pdms on\|off` | Silica layer on the hot wall, on or off |  |
| `--jacket-orifice-mm2 JACKET_ORIFICE_MM2` | Outlet orifice CdA between jacket and injector, mm2 |  |
| `--pc PC` | Chamber pressure, bar abs |  |
| `--of OF` | O/F |  |
| `--mdot-ox MDOT_OX` | Oxidiser flow, kg/s |  |
| `--mdot-fuel MDOT_FUEL` | Fuel flow, kg/s |  |
| `--mdot-total MDOT_TOTAL` | Total flow, kg/s |  |
| `--p-ox P_OX` | Oxidiser delivery, bar(g) |  |
| `--p-fuel P_FUEL` | Fuel delivery, bar(g) |  |
| `--coolant-fraction COOLANT_FRACTION` | Fraction of fuel through the jacket |  |
| `--heat-factor HEAT_FACTOR` | Gas-side heat-load factor |  |
| `--burn BURN` | Burn time, s |  |
| `--p-jacket-out P_JACKET_OUT` | Jacket outlet pressure imposed, bar(g) |  |
| `--eta-map ETA_MAP` | C\* efficiency against Pc: 'bar:eta,bar:eta,...' |  |
| `--water WATER` | Water in the jacket: 'kg/s:bar(g):degC' |  |
| `--label LABEL` | Name to print with the result | `` |
| `--extend SPEC` | E.g. eps=25,shape=conical,cooling=radiation,emissivity=0.85,thickness_mm=1.5 |  |
| `--cut SPEC` | Cut back: eps=6 \| pe_bar=0.9 \| length_mm=40 |  |
| `--swap SPEC` | Eps=6,divergent=cone,alpha_deg=15 \| eps=9,throat_mm=17,divergent=parabola,... \| file=nozzle.dxf,unit=mm |  |
| `--checks SPEC` | Extension structure: fs_strength=, fs_buckling=, fs_joint= (required factors, default 1), exit_ring=yes (exit held round) |  |
| `--joint SPEC` | Extension flange: n_bolts=12,bolt_stress_area_mm2=14.2,bolt_proof_strength_MPa=580,bolt_uts_MPa=800,preload_stress_MPa=150,seal_diameter_mm=74,bolt_circle_mm=86,outer_diameter_mm=98,thickness_mm=6,gasket_load_kN=2,T_flange=600,T_bolt=500,T_seal_max=700 |  |
| `--option NAME=KIND:SPEC` | Family mode: a nozzle option, e.g. 'ext25=extend:eps=25' or 'existing=existing' (repeat). Use with --pcs |  |
| `--pcs PCS` | Family: chamber pressures, bar, comma list |  |
| `--flight FLIGHT` | Family: a flight config YAML. Mean Isp along its trajectory |  |
| `--alt-km ALT_KM` | Altitudes, km, comma list (default 0 ... 80) |  |
| `--throttle THROTTLE` | Pc values for the throttle table, bar, comma list (default 100, 80, 60 ... 20 % of Pc) |  |
| `--euler` | Also run the 2-D Euler solver on both contours (about 20 s) |  |
| `--no-losses` | Skip the boundary-layer and kinetics losses (faster) |  |
| `--no-new` | Skip the comparison with a full new nozzle of the same area ratio |  |
| `--csv CSV` | Altitude table CSV |  |
| `--plot PLOT` | PNG of thrust and Isp against altitude |  |
| `--json JSON` | Write the result to this JSON file |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep throttle

Fixed hardware at other chamber pressures (thrust, Isp, wall and coolant temperatures, separation flag).

```bash
bsep throttle CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--pc PC` | Chamber pressure(s), bar |  |
| `--workers WORKERS` | Number of processes to use |  |
| `-o, --out OUT` | CSV path (default runs/&lt;name>_throttle.csv) |  |

### bsep transient

Start-up/firing/shutdown of cooling circuit 0 (config transient block, else schema defaults).

```bash
bsep transient CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | Run folder (default runs/&lt;name>_transient) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) or needs a decision |  |
| `--stress` | Also the structures screen at each start-up snapshot |  |
| `--soak S` | Also heat soak-back and boil-off of the coolant left in the jacket, S seconds after the flow stops |  |
| `--profile FILE.csv` | User-drawn profile: CSV with a header of t and any of pc, fuel, ox (fractions of nominal) or pc_bar, fuel_kg_s, ox_kg_s. Replaces the config's profile (other transient settings kept) |  |
| `--recorded FILE` | Profile of a recorded fire: a stand file (.h5) with --channels, or any logger's file with --map |  |
| `--channels pc=ID,fuel=ID,ox=ID` | With a stand file: the channel of each quantity |  |
| `--map MAP.yaml` | With a logger's file: its channel map (bsep testdata --propose) |  |
| `--p-amb P_AMB` | Ambient pressure on the day of the record, bar abs |  |
| `--window START END` | Steady window of the record, s (default: found) |  |

### bsep shutdown

Shutdown cases: fuel lag x jacket outlet back-pressure hold.

```bash
bsep shutdown CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--lag LAG` | Fuel lag(s), s | `[0.0]` |
| `--hold HOLD` | Jacket outlet hold(s), bar abs | `[1.01325]` |
| `-o, --out OUT` | CSV path (default runs/&lt;name>_shutdown.csv) |  |

### bsep tc

Thermocouple at a station: reading against T_wg and q, inversion, junction lag.

```bash
bsep tc CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--x MM` | Axial position from the throat, mm (nearest march station) |  |
| `--depth MM` | Depth(s) from the hot wall, mm |  |
| `--angle DEG` | Circumferential angle from a channel centreline (0 = under a channel, half the channel pitch = rib centre, default rib centre) |  |
| `--model auto\|2d\|1d` | Wall model for the reading | `auto` |
| `--gas-scale GAS_SCALE` | Multiplier on the gas-side heat transfer (scenario) | `1` |
| `--reading K` | Infer T_wg and q from this reading at the first --depth |  |
| `--pair D1_MM T1_K D2_MM T2_K` | Infer T_wg and q from two liner readings |  |
| `--tau S` | Junction time constant: run the transient and report the lagged reading |  |
| `--closeout-node` | --tau: use the closeout node instead of a liner depth |  |

### bsep gas

Combustion products (mole fractions) at chamber, throat and exit, chamber Mach number, freeze point against frozen and equilibrium flow.

```bash
bsep gas CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--freeze EPS` | Also the performance for these freeze area ratios (1 = throat) |  |
| `-o, --out OUT` | CSV path of the mole fractions |  |

### bsep layer

Thickness of the gas boundary layer along the wall, and where the flow accelerates strongly.

```bash
bsep layer CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Design file with a cooling block | |
| `--svg SVG` | Write the drawing to this file |  |
| `--csv CSV` | Write the values along the wall to this file |  |

### bsep uncooled

The chamber without a jacket for a short fire: heat sink, radiation-cooled or ablative wall.

```bash
bsep uncooled CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Its cooling block is left out. Its uncooled block is used when there is one | |
| `--concept heat_sink\|radiation\|ablative` | How the wall survives the fire |  |
| `--thickness MM` | One wall thickness |  |
| `--material MATERIAL` | Liner condition name (default the config's liner) |  |
| `--burn S` | Length of each fire, s |  |
| `--emissivity EMISSIVITY` | Emissivity of the outer surface, needed for radiation |  |
| `--T-limit K` | Highest wall temperature allowed. Left out, it is the end of the conductivity data |  |
| `-o, --out OUT` | CSV path of the wall along the axis |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep view

A finished result as a wall map, a heat balance, the cooling circuit by station or a map over two inputs.

```bash
bsep view CONFIG SHOW [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--circuit N` | Cooling circuit, from 1 | `1` |
| `--fire` | Heat-balance: also the heat of the whole transient, with what the wall keeps |  |
| `--x NAME FROM TO N` | Map: first input, one of pc, of, eps, l_star, contraction, helix, height, width, wall |  |
| `--y NAME FROM TO N` | Map: second input |  |
| `--result isp\|thrust\|T_wg\|dp\|T_out` | Map: the result shown | `isp` |
| `-o, --out OUT` | CSV path |  |

### bsep rules

Sizing checks against published rules of thumb: injector drop, L\*, stay time, contraction, angles, coolant Re.

```bash
bsep rules CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--no-jacket` | Skip the cooling march (and its rows) |  |
| `-o, --out OUT` | CSV path |  |

### bsep contour

Replace the gas-side wall of a design by one read from a CSV or DXF file, and analyse it.

```bash
bsep contour CONFIG FILE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `FILE` | CSV (x, r) or ASCII DXF, injector face to exit | |
| `--unit m\|mm\|in\|auto` | Unit of the file (default mm for a CSV, the header's unit for a DXF) |  |
| `-o, --save YAML` | Save the design with this contour, for bsep run and the app |  |

### bsep size

Throat, exit and length against what can be made, and what would fit.

```bash
bsep size CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--min-throat MM` | Smallest throat diameter that can be made |  |
| `--max-exit MM` | Largest exit diameter |  |
| `--max-length MM` | Largest length from injector face to exit |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep nozzle

Bell with the highest delivered thrust at sea level inside a length, on the throat and chamber of the design.

```bash
bsep nozzle CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--max-length MM` | Largest length from injector face to exit, or the printed height (default: limits.length of the design) |  |
| `--max-exit MM` | Largest exit diameter (default: limits.exit_diameter of the design) |  |
| `--max-angle DEG` | Steepest wall to the axis (default 45, the overhang limit of the print check for an engine printed along its axis) |  |
| `--margin MARGIN` | Smallest exit wall pressure over separation pressure (default 1.26) |  |
| `--flow` | Check the gain with the 2-D flow solver on two meshes, about 3 minutes |  |
| `--engine` | Analyse both designs with their cooling and list what else changes |  |
| `-o, --out OUT` | JSON path of the result |  |
| `--save YAML` | Save the design with the chosen bell |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep print-limits

Cooling channels against the print limits of the design, and channels that meet them.

```bash
bsep print-limits CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--profile lpbf_in718` | Use these typical limits where the design holds none |  |
| `--fit` | Change liner, channel size, roof, closeout and channel count until every limit is met |  |
| `-o, --save YAML` | With --fit: save the changed design |  |

### bsep exhaust

Exhaust on a deflector or the ground, and plume radiation to a nearby surface.

```bash
bsep exhaust CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--distance M` | Nozzle exit to the plate along the jet, m |  |
| `--angle DEG` | Angle between jet and plate, 90 = flat on |  |
| `--shape plate\|bucket\|wedge` | Flat plate, a curve that turns the gas to 90 degrees, or a wedge that splits the jet | `plate` |
| `--target M` | Distance from the jet axis of a surface that sees the plume, m |  |
| `--plate MM,K,RHO,CP,TMAX` | Plate thickness mm, conductivity W/(m K), density kg/m3, specific heat J/(kg K), highest face temperature K |  |

### bsep sideload

Nozzle side load over a start: published screen and the ceiling of one-sided separation.

```bash
bsep sideload CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--p-amb BAR` | Ambient pressure (default: the design's) |  |

## Fly it

### bsep flight

Fly a vehicle to apogee and down: constant thrust, an engine design with its start and shutdown, a throttle schedule or a thrust table.

```bash
bsep flight FLIGHT [options]
```

| Option | Meaning | Default |
|---|---|---|
| `FLIGHT` | Flight config YAML (configs/flight_example.yaml) | |
| `--engine CONFIG` | Engine config: its thrust and flows replace the engine block |  |
| `--burn S` | With --engine: burn time (default: that of the flight config) |  |
| `--profile steady\|transient` | With --engine: design point held, or its start, burn and shutdown profile | `steady` |
| `--schedule CSV` | With --engine: throttle plan with columns t_s, pc_bar and optionally of |  |
| `--thrust CSV` | Thrust table with columns t_s, thrust_N, mdot_ox, mdot_fuel |  |
| `--size-tanks ULLAGE` | Set the tank lengths for the burn with this ullage share (default 0.05) |  |
| `--mode 6dof\|3dof` | Motion with six degrees of freedom, or of a point that turns into the wind |  |
| `-o, --out CSV` | Time history |  |
| `--save YAML` | Write the flight config that was flown |  |

### bsep vehicle

Read the airframe, dry mass and parachutes of an OpenRocket (.ork) or RASAero (.CDX1) file into a flight config.

```bash
bsep vehicle FILE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--base YAML` | Flight config that gives the engine, tanks and launch (default configs/flight_example.yaml) |  |
| `-o, --out YAML` | Write the flight config |  |

### bsep apogee

O/F, chamber pressure and area ratio for the highest apogee of a vehicle with fixed tanks.

```bash
bsep apogee CONFIG FLIGHT [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Engine config | |
| `FLIGHT` | Flight config YAML | |
| `--of LO:HI` | Mixture ratio of the planned fires |  |
| `--pc LO:HI` | Bar |  |
| `--eps LO:HI` | Range of area ratios to search |  |
| `--ullage ULLAGE` | Share of the tank volume left for gas | `0.05` |
| `--sigma-over-rho M2/S2` | Working stress over density of the tank wall: adds the tank mass 2 p V / (sigma / rho) |  |
| `--tank-p-over-pc TANK_P_OVER_PC` | Tank pressure over chamber pressure (with --sigma-over-rho) | `1.5` |
| `--full` | Run the cooling march and the losses for every design (slower) |  |
| `--workers WORKERS` | Number of processes to use | `4` |
| `--seed SEED` | Start value of the random search | `1` |
| `--fresh` | Start again. The files already in the study folder are kept in a before_ folder |  |
| `-o, --out OUT` | Study folder (default runs/studies/apogee_&lt;name>) |  |

## Studies

### bsep solve

Give some quantities and solve for others, with a count of what is free and what is asked.

```bash
bsep solve CONFIG QUANTITY [options]
```

| Option | Meaning | Default |
|---|---|---|
| `QUANTITY` | SI units. NAME=VALUE fixes it, NAME=solve frees it, NAME=solve:LOW:HIGH frees it between two values, NAME=LOW:HIGH is a range, "NAME&lt;=VALUE" and "NAME>=VALUE" are limits. NAME is pc, of, eps, d_t, eta_cstar, p_amb, thrust, mdot, isp, pe, an input path such as cooling.0.helix_deg or a study result such as T_wg_max_K | |
| `--count` | Only count: free inputs, equations, ranges and limits, and what is missing or too much |  |

### bsep sweep

Ideal CEA sweeps: O/F, Pc, area ratio grids (default) or a named kind with optimum and current point.

```bash
bsep sweep CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--kind grid\|of\|pc\|eps\|altitude\|lstar\|throat\|burn\|nested` | Grid = O/F x Pc x eps table. Others = standard sweeps. Nested = up to 4 of the value flags | `grid` |
| `--of OF` | Mixture ratio(s). Values or lo:hi:n |  |
| `--pc PC` | Bar. Values or lo:hi:n |  |
| `--eps EPS` | Area ratio(s). Values or lo:hi:n |  |
| `--alt ALT` | Altitude(s), m. Values or lo:hi:n |  |
| `--lstar LSTAR` | L\*, m. Values or lo:hi:n |  |
| `--thrust THRUST` | Thrust target(s), N. Values or lo:hi:n |  |
| `--rt RT` | Throat radius, mm. Values or lo:hi:n |  |
| `--tank-l TANK_L` | Fuel tank volume(s), L (burn). Values or lo:hi:n |  |
| `--ox-tank-l OX_TANK_L` | Oxidiser tank volume(s), L (burn). Values or lo:hi:n |  |
| `--frozen shifting\|frozen\|both` | Expansion for of/nested sweeps (of: both) |  |
| `--usable USABLE` | Burn: usable fraction of tank volume | `1` |
| `-o, --out OUT` | CSV path (default runs/&lt;name>_sweep.csv) |  |
| `--json JSON` | Also write the full result (columns, units, optimum, current point) as JSON |  |

### bsep sensitivity

One-at-a-time what-if sensitivity of the design: dOutput/dInput and tornado data (no uncertainty stated).

```bash
bsep sensitivity CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--step STEP` | Default step, relative ('5%'). Each input may carry its own: pc=2%, n_channels=1, coolant_T_in=10 (input's unit) |  |
| `--inputs INPUTS` | Inputs, or name=step (default all that the config has): pc, of, eta_cstar, thrust, channel_width, channel_height, n_channels, liner_thickness, roughness, coolant_T_in, gas_scale, delivery_pressure |  |
| `--outputs OUTPUTS` | Metric names (default: ideal and delivered Isp, delivered thrust, peak hot wall, coolant out T, jacket dp, fuel pressure margin, min yield SF) |  |
| `--workers WORKERS` | Worker processes (1 = in this process) | `4` |
| `--ipa-table` | IPA property table (about 20x faster, wall differs by about 0.1 K) |  |
| `-o, --out OUT` | CSV path (default runs/&lt;name>_sensitivity.csv) |  |
| `--json JSON` | Also write the full result as JSON |  |
| `--svg SVG` | Folder for one tornado SVG per output |  |
| `--ranges` | Also move each input over its stated range: stated_errors of the design, held residuals, published ranges |  |
| `--handcheck` | Closed-form derivatives next to the table (analyses the base design once more) |  |

### bsep global-sensitivity

Morris or Sobol sensitivity and the worst case over the inputs whose range has a source.

```bash
bsep global-sensitivity CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--method morris\|sobol` | Morris ranks the inputs with few runs, sobol gives shares of the variance | `morris` |
| `-n N` | Paths for morris (default 10), samples for sobol (default 64, a power of two) |  |
| `--inputs INPUTS` | Only these inputs (default every input with a stated range) |  |
| `--outputs OUTPUTS` | Metric names (default as `bsep sensitivity`) |  |
| `--stations STATIONS` | Cooling stations of every run (default the design's own) |  |
| `--workers WORKERS` | Worker processes (1 = in this process) | `4` |
| `--json JSON` | Write the result as JSON |  |

### bsep surrogate

Fast what-if: a surface fitted to the cooling march over ranges you choose, with its error at held-out points.

```bash
bsep surrogate CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--range NAME=LOW:HIGH` | Inputs and their ranges, e.g. of=1.0:1.6 pc=30:50 (names as `bsep sensitivity`) |  |
| `-n N` | Fitted points besides the corners (default 15 for each input) |  |
| `--holdout HOLDOUT` | Points that only measure the error | `40` |
| `--stations STATIONS` | Cooling stations of every run (default the design's own) |  |
| `--workers WORKERS` | Worker processes (1 = in this process) | `4` |
| `-o, --out OUT` | File of the surface (default runs/&lt;name>_surrogate.json) |  |
| `--at NAME=VALUE` | Read the surface here. Without --range the file of -o is read. Repeat for more points |  |

### bsep uncertainty

The known part of the uncertainty: stated measurement errors and held residuals carried to each result.

```bash
bsep uncertainty CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--outputs OUTPUTS` | Metric names (default as `bsep sensitivity`) |  |
| `--workers WORKERS` | Worker processes (1 = in this process) | `4` |
| `--ipa-table` | IPA property table (about 20x faster) |  |
| `--json JSON` | Write the result as JSON |  |

### bsep optimise

Design optimiser from a study YAML (DE, NSGA-II Pareto, grid, LHS, refine).

```bash
bsep optimise STUDY [options]
```

| Option | Meaning | Default |
|---|---|---|
| `STUDY` | Study YAML (configs/studies/) | |
| `-o, --out OUT` | Study folder (default runs/studies/&lt;name>) |  |
| `--workers WORKERS` | Worker processes (at most 4) | `4` |
| `--fresh` | Start again. The files already in the study folder are kept in a before_ folder. Without it a stopped study goes on from there |  |
| `--over K` | Robust: every design must also work when the model over-predicts the coolant rise K times, e.g. 1.3 3.1 |  |
| `--stated-ranges` | Robust: every design is also run at each corner of the ranges that have a source, and the worst counts |  |
| `--closest N` | Spend up to N designs on the feasible design closest to the starting one |  |
| `--seed SEED` | Start value of the random search |  |

### bsep trade

Trade table: the study's variables on a grid.

```bash
bsep trade STUDY [options]
```

| Option | Meaning | Default |
|---|---|---|
| `STUDY` | Study YAML (configs/studies/) | |
| `-o, --out OUT` | Study folder (default runs/studies/&lt;name>) |  |
| `--workers WORKERS` | Worker processes (at most 4) | `4` |
| `--fresh` | Start again. The files already in the study folder are kept in a before_ folder. Without it a stopped study goes on from there |  |
| `--over K` | Robust: every design must also work when the model over-predicts the coolant rise K times, e.g. 1.3 3.1 |  |
| `--stated-ranges` | Robust: every design is also run at each corner of the ranges that have a source, and the worst counts |  |
| `--closest N` | Spend up to N designs on the feasible design closest to the starting one |  |
| `--seed SEED` | Start value of the random search |  |
| `--levels LEVELS` | Grid levels per variable (default: the spec's method.levels) |  |

### bsep preset

Make a new design from a finished one. See [Sensitivity, presets and datasheet](../models/sensitivity-presets.md).

```bash
bsep preset COMMAND CONFIG [options]
```

| Command | Meaning | Options |
|---|---|---|
| `resize CONFIG` | New thrust and/or Pc, shape ratios kept, channels scaled by a stated rule | `--thrust`, `--pc`, `--channel-rule`, `--out`, `--run` |
| `reuse-injector CONFIG` | Hold the injector CdA of a design, solve flows, O/F and Pc at a new feed pressure or Pc | `--into`, `--pc`, `--of`, `--mdot-ox`, `--mdot-fuel`, `--mdot-total`, `--p-ox`, `--p-fuel`, `--eta`, `--fuel-T-c`, `--ox-T-c`, `--p-amb`, `--fast`, `--json` |

| Option | Meaning |
|---|---|
| `--thrust` | New sea-level thrust target, N |
| `--pc` | Chamber pressure, bar abs |
| `--channel-rule` | Geometric: channel width and height x (throat radius new / old): the section grows with the engine, rib and aspect ratio kept. Velocity: channel width and height x sqrt(total flow new / old): coolant velocity kept at the design value, aspect ratio kept |
| `--out` | Write the new config here (YAML) |
| `--run` | Also analyse the new design and print the headline numbers (about 30 s) |
| `--into` | Engine config of the hardware the injector goes into (e.g. a `preset resize` output). Default: the same design |
| `--of` | O/F |
| `--mdot-ox` | Oxidiser flow, kg/s |
| `--mdot-fuel` | Fuel flow, kg/s |
| `--mdot-total` | Total flow, kg/s |
| `--p-ox` | Oxidiser delivery, bar(g) |
| `--p-fuel` | Fuel delivery, bar(g) |
| `--eta` | C\* efficiency (default: the hardware's design value, flagged) |
| `--fuel-T-c` | Fuel temperature, degC |
| `--ox-T-c` | Oxidiser temperature, degC |
| `--p-amb` | Ambient, bar abs |
| `--fast` | Skip the boundary-layer and kinetics loss models |
| `--json` | Print the result as JSON |

### bsep propellants

Propellant pairs side by side at their best O/F: Isp, c\*, Tc, densities.

```bash
bsep propellants CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Take Pc, area ratio, ambient pressure and a user-defined propellant from this config | |
| `--pairs OX/FUEL` | For example LOX/IPA N2O/ETHANOL LOX/ETHANOL:w=0.1 (default: all six pairs) |  |
| `--pc PC` | Bar (default 40, or the config) |  |
| `--eps EPS` | Area ratio (default 6, or the config) |  |
| `--of OF` | One O/F for every pair in place of the best one |  |
| `--basis isp_amb\|isp_vac\|cstar` | What the best O/F maximises | `isp_amb` |
| `--frozen` | Hold the composition of the chamber through the nozzle |  |
| `-o, --out OUT` | CSV path |  |

## Test a finished engine

### bsep fire

Predict a fire on fixed hardware: give any two of Pc, O/F, flows, delivery pressures.

```bash
bsep fire HARDWARE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `HARDWARE` | As-built engine file (.yaml) or an engine config (frozen on the spot) | |
| `--p-amb P_AMB` | Ambient pressure, bar abs (default 1.01325) |  |
| `--fuel-T-c FUEL_T_C` | Fuel temperature, degC (default: the design's) |  |
| `--ox-T-c OX_T_C` | Oxidiser temperature at the injector, degC (default: the design's, or LOx at 90.17 K) |  |
| `--eta ETA` | C\* efficiency (default: the hardware's design value, flagged) |  |
| `--pdms on\|off` | Silica layer on the hot wall, on or off |  |
| `--jacket-orifice-mm2 JACKET_ORIFICE_MM2` | Outlet orifice CdA between jacket and injector, mm2 |  |
| `--pc PC` | Chamber pressure, bar abs |  |
| `--of OF` | O/F |  |
| `--mdot-ox MDOT_OX` | Oxidiser flow, kg/s |  |
| `--mdot-fuel MDOT_FUEL` | Fuel flow, kg/s |  |
| `--mdot-total MDOT_TOTAL` | Total flow, kg/s |  |
| `--p-ox P_OX` | Oxidiser delivery, bar(g) |  |
| `--p-fuel P_FUEL` | Fuel delivery, bar(g) |  |
| `--coolant-fraction COOLANT_FRACTION` | Fraction of fuel through the jacket |  |
| `--heat-factor HEAT_FACTOR` | Gas-side heat-load factor |  |
| `--burn BURN` | Burn time, s |  |
| `--p-jacket-out P_JACKET_OUT` | Jacket outlet pressure imposed, bar(g) |  |
| `--eta-map ETA_MAP` | C\* efficiency against Pc: 'bar:eta,bar:eta,...' |  |
| `--water WATER` | Water in the jacket: 'kg/s:bar(g):degC' |  |
| `--label LABEL` | Name to print with the result | `` |
| `--extend SPEC` | Bolt-on nozzle extension from the existing exit, 'key=value,...': eps= \| pe_bar= \| length_mm= . Shape=conical\|parabola\|bell. Alpha_deg=. Theta_e_deg=. Cooling=radiation\|heat_sink\|regen. Emissivity=. Thickness_mm=. Burn=. T_sink=. Material=IN718\|CuCrZr |  |
| `--cut SPEC` | Nozzle cut back: eps= \| pe_bar= \| length_mm= (divergent length from the throat) |  |
| `--swap SPEC` | Different nozzle on the same chamber: eps=, throat_mm= (diameter, omit = same throat), divergent=cone\|parabola, alpha_deg=, theta_n_deg=, theta_e_deg=, l_frac=, file= (CSV or DXF of the contour) |  |
| `--startup` | Also the start-up transient (slow) |  |
| `--fast` | Skip the boundary-layer and kinetics loss models |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |
| `--json JSON` | Write the full prediction (with station arrays) as JSON |  |

### bsep envelope

Map of what the fixed hardware allows over Pc (or total flow) and O/F.

```bash
bsep envelope HARDWARE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `HARDWARE` | As-built engine file (.yaml) or an engine config (frozen on the spot) | |
| `--p-amb P_AMB` | Ambient pressure, bar abs (default 1.01325) |  |
| `--fuel-T-c FUEL_T_C` | Fuel temperature, degC (default: the design's) |  |
| `--ox-T-c OX_T_C` | Oxidiser temperature at the injector, degC (default: the design's, or LOx at 90.17 K) |  |
| `--eta ETA` | C\* efficiency (default: the hardware's design value, flagged) |  |
| `--pdms on\|off` | Silica layer on the hot wall, on or off |  |
| `--jacket-orifice-mm2 JACKET_ORIFICE_MM2` | Outlet orifice CdA between jacket and injector, mm2 |  |
| `--extend SPEC` | Bolt-on nozzle extension from the existing exit, 'key=value,...': eps= \| pe_bar= \| length_mm= . Shape=conical\|parabola\|bell. Alpha_deg=. Theta_e_deg=. Cooling=radiation\|heat_sink\|regen. Emissivity=. Thickness_mm=. Burn=. T_sink=. Material=IN718\|CuCrZr |  |
| `--cut SPEC` | Nozzle cut back: eps= \| pe_bar= \| length_mm= (divergent length from the throat) |  |
| `--swap SPEC` | Different nozzle on the same chamber: eps=, throat_mm= (diameter, omit = same throat), divergent=cone\|parabola, alpha_deg=, theta_n_deg=, theta_e_deg=, l_frac=, file= (CSV or DXF of the contour) |  |
| `--pc PC` | Node Pc, bar: lo:hi:n or a comma list | `20:60:5` |
| `--of OF` | Node O/F: lo:hi:n or a comma list | `1.2:1.9:4` |
| `--axis pc\|mdot` | Vertical axis of the map, chamber pressure or fuel flow | `pc` |
| `--heat-factor HEAT_FACTOR` | Multiplies the heat from the gas |  |
| `--n N` | Fine grid points along the first axis | `60` |
| `--burn BURN` | Require this burn time from the tanks |  |
| `--points POINTS` | Planned fires 'bar:OF' |  |
| `--workers WORKERS` | Number of processes to use | `3` |
| `-o, --out OUT` | CSV of the fine grid |  |

### bsep plan

Test plan: set-points, expected sensors, abort limits, go/stop (CSV + printable HTML).

```bash
bsep plan HARDWARE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `HARDWARE` | As-built engine file (.yaml) or an engine config (frozen on the spot) | |
| `--p-amb P_AMB` | Ambient pressure, bar abs (default 1.01325) |  |
| `--fuel-T-c FUEL_T_C` | Fuel temperature, degC (default: the design's) |  |
| `--ox-T-c OX_T_C` | Oxidiser temperature at the injector, degC (default: the design's, or LOx at 90.17 K) |  |
| `--eta ETA` | C\* efficiency (default: the hardware's design value, flagged) |  |
| `--pdms on\|off` | Silica layer on the hot wall, on or off |  |
| `--jacket-orifice-mm2 JACKET_ORIFICE_MM2` | Outlet orifice CdA between jacket and injector, mm2 |  |
| `--pc PC` | Fire Pc, bar | `20,30,40,50,60` |
| `--of OF` | Fire O/F, each one at every Pc. The first one sizes the orifice of --jacket-hold | `1.5` |
| `--of-offset OF_OFFSET` | Add ox-lean and ox-rich fires at +-this fraction of O/F (0.1 = 10 %) |  |
| `--burn BURN` | Length of each fire, s | `5` |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |
| `--workers WORKERS` | Number of processes to use | `3` |
| `--traces` | Predicted time traces (Pc, flows, thrust, wall and coolant temperatures) of each fire, as &lt;out>_traces.csv and in the HTML (start-up transient model, slow) |  |
| `--jacket-hold JACKET_HOLD` | Size a jacket outlet orifice per Pc so the outlet holds this, bar abs (keeps IPA liquid at low Pc) |  |
| `-o, --out OUT` | Output stem (writes .csv and .html) |  |

### bsep coldflow

Cold-flow test points to measured CdA, against the design.

```bash
bsep coldflow CONFIG POINTS [options]
```

| Option | Meaning | Default |
|---|---|---|
| `POINTS` | CSV of zero, line and test points | |
| `--fluid FLUID` | WATER, IPA, ETHANOL, LOX, RP1 | `WATER` |
| `--source SOURCE` | Name of the test, carried into the results (default: the file name) |  |
| `-o, --out OUT` | JSON path (default runs/&lt;name>_coldflow.json) |  |
| `--write-config WRITE_CONFIG` | Also write the config with the measured discharge coefficients to this YAML file |  |
| `--accept REASON` | Use the coefficients although a check refuses them. The reason is recorded |  |

### bsep live

Follow the file of a running test and say which channel leaves its band around the prediction.

```bash
bsep live FILE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `FILE` | Text file that the logger is writing | |
| `--map MAP.yaml` | Channel map (bsep testdata FILE --propose MAP.yaml) |  |
| `--engine HARDWARE` | Hardware file or design of the engine on the stand |  |
| `--pc PC` | Planned chamber pressure, bar abs |  |
| `--of OF` | Planned mixture ratio |  |
| `--burn BURN` | Planned burn time, s | `5` |
| `--eta ETA` | C\* efficiency expected (default: that of the design) |  |
| `--p-amb P_AMB` | Ambient pressure of the day, bar abs |  |
| `--band BAND` | Alarm level, per cent of the predicted value, for a temperature of its predicted rise | `10` |
| `--every EVERY` | Time between two looks at the file, s | `0.5` |
| `--wait WAIT` | Longest time to wait for the file and for ignition, s | `600` |
| `--once` | Look once at what is in the file, and stop |  |
| `--play-to NEW.csv` | Write FILE again into this new file at the pace of its clock, to rehearse. Watch the new file from a second window |  |
| `--speed SPEED` | With --play-to: times faster than real | `1` |

### bsep compare-fire

Compare a fire (AEL .h5, reduced CSV, or a tests-CSV row) with the prediction. Infer eta_c\*, CdA, heat factor.

```bash
bsep compare-fire HARDWARE MEASURED [options]
```

| Option | Meaning | Default |
|---|---|---|
| `MEASURED` | .h5 (needs --channels), a 100 Hz reduction CSV, or a tests CSV with --test-id | |
| `--test-id TEST_ID` | Row of the tests file to use |  |
| `--channels CHANNELS` | h5: 'pc=PTX101,p_jacket_in=PTX104,T_jacket_in=TCX101,p_jacket_out=PTX105,T_jacket_out=TCX106' |  |
| `--p-amb P_AMB` | Ambient pressure, bar abs (REQUIRED in practice: gauge channels, default 1.01325 is a stated value) |  |
| `--label LABEL` | Name to print with the result |  |
| `--pdms on\|off` | Silica layer on the hot wall, on or off |  |
| `--coolant-fraction COOLANT_FRACTION` | Fraction of the fuel through the jacket (film routing) |  |
| `--eta ETA` | C\* efficiency for the blind prediction |  |
| `--json JSON` | Write the result to this JSON file |  |
| `--save-inferred SAVE_INFERRED` | Write the inferred values (labelled) to JSON |  |

### bsep testdata

Test data of any logger: channel map, steady window, events and reduced results with their source.

```bash
bsep testdata FILE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `FILE` | Delimited text file or .xlsx workbook, one row per sample. An AEL .h5 file is read too: without a map its channels are listed | |
| `--sheet SHEET` | Sheet of a workbook (default: the one of the map, or the first) |  |
| `--map MAP.yaml` | Channel map. Without it the file is described and a map is proposed |  |
| `--propose MAP.yaml` | Write the proposed map here, to be checked and completed |  |
| `--p-amb P_AMB` | Ambient pressure of the day, bar abs (needed with gauge pressures) |  |
| `--throat-mm THROAT_MM` | Measured throat diameter, mm, for c\* and the thrust coefficient |  |
| `--window START END` | Steady window, s (default: found) |  |
| `--mark TIME:NAME` | Event marker, for example 3.2:valve open. May be repeated |  |
| `--series` | Also write every sample in SI units |  |
| `--compare HARDWARE` | Compare the window with the prediction for this engine file or config |  |
| `--overlay` | With --compare: also write the predicted traces over the measured ones, overlay.csv and overlay.png (about 20 s) |  |
| `--follow flows\|pressures` | With --overlay: predict the fire moment by moment from its measured flows or delivery pressures (about a minute) |  |
| `--inferred` | With --overlay: predict with the c\* efficiency and heat load found from this fire |  |
| `-o, --out OUT` | Folder for results.csv, results.xlsx and map.yaml (default runs/&lt;file>_testdata) |  |

### bsep heatflux

Heat flux at the hot wall from thermocouples inside it (inverse conduction).

```bash
bsep heatflux FILE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `FILE` | Data file of a logger, read through its channel map | |
| `--map MAP.yaml` | Channel map, see bsep testdata |  |
| `--p-amb P_AMB` | Ambient pressure of the day, bar abs |  |
| `--from START` | Start of the stretch, s |  |
| `--to STOP` | End of the stretch, s |  |
| `-o, --out CSV` | Write the result against time |  |
| `--tc NAME:DEPTH_MM[:LAG_MS]` | Thermocouple of the map, its depth from the hot wall and the time constant of its junction. Give it twice for two |  |
| `--material MATERIAL` | Liner condition of the materials library, for example IN718 |  |
| `--radius-mm RADIUS_MM` | Hot wall radius of a round chamber (default: flat) |  |
| `--thickness-mm THICKNESS_MM` | Wall thickness, needed with --far |  |
| `--far insulated | H:T` | Far side of the wall: insulated, or the coolant's coefficient in W/(m2 K) and temperature in K. Not needed with two thermocouples |  |
| `--share SHARE` | 2 sigma of the flux over its peak that is accepted (default 0.05) |  |

### bsep firefilter

Flows and c\* efficiency through a burn, filtered from pressure and feed readings.

```bash
bsep firefilter FILE ENGINE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `FILE` | Data file of a logger, read through its channel map | |
| `ENGINE` | Engine config or as-built hardware file, for the ideal c\* and the injector | |
| `--map MAP.yaml` | Channel map, see bsep testdata |  |
| `--p-amb P_AMB` | Ambient pressure of the day, bar abs |  |
| `--from START` | Start of the stretch, s |  |
| `--to STOP` | End of the stretch, s |  |
| `-o, --out CSV` | Write the result against time |  |
| `--throat-mm THROAT_MM` | Measured throat diameter (default: of the engine file) |  |
| `--injector` | Also use the pressures ahead of the injector with the CdA of the engine file |  |

### bsep clip

Tie a camera clip to the test record by shared events, and turn what it shows into event markers.

```bash
bsep clip CLIP RECORD [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CLIP` | MP4, MOV or AVI file. Without --pair only its frame times are listed | |
| `RECORD` | Data file of the test, read through --map. Needed for events by name | |
| `--map MAP.yaml` | Channel map of the record, see bsep testdata |  |
| `--p-amb P_AMB` | Ambient pressure of the day, bar abs |  |
| `--pair CLIP_S:EVENT` | Clip time of the first frame that shows an event, and its time in the record or the start of its name, for example 3.21:Ignition or 8.3:8.005. May be repeated |  |
| `--slow SLOW` | How many times slower than life the clip plays, for a slow-motion clip |  |
| `--mark CLIP_S:NAME` | Clip time of the first frame that shows something new, and what it is. May be repeated |  |
| `--write-map MAP.yaml` | Write the channel map with the marks as event markers |  |

### bsep asbuilt

Measurements of the finished part, from an inspection table to the as-built record of a hardware file.

```bash
bsep asbuilt HARDWARE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `HARDWARE` | As-built engine file, or a design that is frozen for it | |
| `--measured TABLE` | Inspection table, .csv or .xlsx: quantity, value, unit, and x for a place along the engine |  |
| `--sheet SHEET` | Sheet of a workbook (default: the first) |  |
| `--template TABLE.csv` | Write a table to fill in, with the design values beside it |  |
| `-o, --out OUT` | Hardware file to write. An existing file is never overwritten |  |

### bsep stand

Test stands on record: list, show, or check a planned fire against limits, flows, tanks and channels.

```bash
bsep stand ACTION HARDWARE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `HARDWARE` | Check: as-built engine file (.yaml) or an engine config | |
| `--stand NAME` | A stand on record, or a stand file (.yaml) |  |
| `--pc PC` | Chamber pressure, bar abs (default: the design point) |  |
| `--of OF` | O/F (default: the design point) |  |
| `--p-amb P_AMB` | Ambient pressure, bar abs (default 1.01325) |  |
| `--eta ETA` | C\* efficiency |  |
| `--burn BURN` | Burn time, s |  |
| `-o, --out OUT` | Folder for stand.json (default runs/&lt;name>_stand) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep readings

Expected load cell, flow meter and pressure readings of a planned fire, and how well the results will be known.

```bash
bsep readings HARDWARE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `HARDWARE` | As-built engine file (.yaml) or an engine config | |
| `--pc PC` | Chamber pressure, bar abs (default: the design point) |  |
| `--of OF` | O/F (default: the design point) |  |
| `--p-amb P_AMB` | Ambient pressure at the site, bar abs (default 1.01325) |  |
| `--eta ETA` | C\* efficiency |  |
| `--instruments FILE.yaml` | Instrument list with ranges and stated errors |  |
| `--example` | Use a made-up instrument list |  |
| `-o, --out OUT` | Folder for readings.json and readings.csv (default runs/&lt;name>_readings) |  |

### bsep water

Plan a run with water in the jacket: which flow gives a well measured heat load, no boiling and enough pressure.

```bash
bsep water HARDWARE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `HARDWARE` | As-built engine file (.yaml) or an engine config | |
| `--pc PC` | Chamber pressure, bar abs (default: the design point) |  |
| `--of OF` | O/F (default: the design point) |  |
| `--p-amb P_AMB` | Ambient pressure, bar abs (default 1.01325) |  |
| `--eta ETA` | C\* efficiency |  |
| `--burn BURN` | Burn time, s (default 5) |  |
| `--run FILE.yaml` | Water supply, instruments and wanted error (class WaterRun) |  |
| `--example` | Use a made-up water supply |  |
| `-o, --out OUT` | Folder for water.json and water.csv (default runs/&lt;name>_water) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

### bsep hazard

Separation distances of a stand with liquid oxygen and fuel, and the size of an oxygen spill.

```bash
bsep hazard CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Engine config (.yaml), for the propellants | |
| `--ox OX` | All liquid oxygen on the stand, kg |  |
| `--fuel FUEL` | All fuel on the stand, kg |  |
| `--people PEOPLE` | Distance to the nearest unprotected person or building in use, m |  |
| `--road ROAD` | Distance to the nearest public road or path, m |  |
| `--store STORE` | Distance to the next stand or propellant store, m |  |
| `--spill SPILL` | Liquid oxygen spilt, kg |  |
| `--no-fragments` | Propellants held by thin casings or none: blast distance only |  |
| `--barricade` | A barricade stands between this stand and the next |  |
| `-o, --out OUT` | Folder for hazard.json (default runs/&lt;name>_hazard) |  |
| `--strict` | Exit 3 also when a check is open (NOT CHECKED or NO DATA) |  |

## Check the software

### bsep verify

Verification registry. Further arguments go to it (--csv, --md).

```bash
bsep verify
```

### bsep examples

Worked examples from books and reports, with the printed answer beside the program's own.

```bash
bsep examples ID [options]
```

| Option | Meaning | Default |
|---|---|---|
| `ID` | One example, in full. Left out, all are listed | |
| `--csv CSV` | Write every answer to this file |  |

### bsep fires

Prediction against every fire that is held, the misses included.

```bash
bsep fires [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--group gas_flux\|zoned_flux\|film_flux\|film_cstar\|separation\|wall_pressure\|side_load\|thrust_coefficient\|throat_clean\|throat_soot\|acoustic\|cda\|eta_cstar\|coolant_rise` | List the rows of one quantity |  |
| `--csv PATH` | Write every row |  |
| `--png PATH` | Draw predicted over measured for every row |  |

### bsep handcalc

Hand calcs next to the simulation: quantity, hand, sim, ratio, status.

```bash
bsep handcalc CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `CONFIG` | Engine config (or a flight config: the file has a top-level `body` key) | |
| `-o, --out OUT` | CSV path |  |
| `--transient` | Also run the config transient block and check it |  |
| `--cfd` | Also check the CFD and FE result files of the repository, and say which of them cannot be checked |  |

### bsep band

Held-out residual band on the cooling result.

```bash
bsep band CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `-o, --out OUT` | CSV path (default runs/&lt;name>_band.csv) |  |
| `--workers WORKERS` | Number of processes to use |  |

### bsep outside

Results of an outside CFD, FE or test program beside the prediction.

```bash
bsep outside RESULT CONFIG [options]
```

| Option | Meaning | Default |
|---|---|---|
| `RESULT` | Result file (YAML or JSON), tables in the same folder. With --template: the engine config | |
| `CONFIG` | Engine config the result was made for | |
| `--template nozzle\|plume\|manifold\|coolant\|gas_side\|injector\|wall_fe` | Print an example result file of this kind, tied to the engine config when one is given |  |
| `--record` | Keep the comparison in data/verification/outside/, where the verification registry shows it |  |
| `--replace` | With --record: replace a kept comparison of the same name |  |
| `-o, --out OUT` | JSON path of the comparison |  |

### bsep cfd

Write, run, follow and read OpenFOAM cases. See [Run CFD with OpenFOAM](../models/openfoam-runner.md).

```bash
bsep cfd COMMAND [FOLDER] [options]
```

| Command | Meaning | Options |
|---|---|---|
| `list` | Named cases with cell counts and the estimate on 4 processes | `--json` |
| `predict` | The 1-D or exact answer and the size of a case, without running it | `--case`, `--engine`, `--kind`, `--cells-across`, `--iterations` |
| `write FOLDER` | Write a case folder without running it | `--case`, `--engine`, `--kind`, `--cells-across`, `--iterations` |
| `run FOLDER` | Run a case, or resume a stopped one | `--case`, `--engine`, `--kind`, `--cells-across`, `--iterations`, `--nprocs`, `--time-limit`, `--no-memory-check`, `--github` |
| `status FOLDER` | Last recorded state |  |
| `stop FOLDER` | Ask a running case to write its fields and stop |  |
| `results FOLDER` | The results beside the prediction | `--short` |
| `history FOLDER` | Residuals and the watched quantities against the iteration |  |
| `fields FOLDER OUT` | Draw the field pictures as PNG files |  |
| `fetch FOLDER RUN CASE` | Bring back the results of one case of a GitHub run |  |
| `jobs` | The app's jobs, newest first |  |

| Option | Meaning |
|---|---|
| `--json` | Print the result as JSON |
| `--case` | A named case (bsep cfd list) |
| `--engine` | Build the case from this engine config |
| `--kind` | With --engine: which part of the engine |
| `--cells-across` | With --engine: mesh cells across the ring (default 16), or across the exit radius of the nozzle (default 44) |
| `--iterations` | With --engine: length of the steady ring case (default 3000) |
| `--nprocs` | Processes (default 1), fixed once the mesh is split |
| `--time-limit` | Seconds, the solver writes its fields and stops after this |
| `--no-memory-check` | Start even if the memory may not be enough |
| `--github` | Run a named case on GitHub's free machines. The run is public |
| `--short` | On one line, six figures, without the prediction |

## Files

### bsep project

One file with a design, its as-built engine, test data, results and notes: pack, show, open.

```bash
bsep project ACTION
```

### bsep versions

Earlier versions of a design saved in the app: list, print, compare, go back.

```bash
bsep versions NAME [options]
```

| Option | Meaning | Default |
|---|---|---|
| `NAME` | Name of the saved design | |
| `--show N` | Print version N |  |
| `--diff A B` | What changed from version A to version B |  |
| `--restore N` | Save version N as the newest one |  |

### bsep schema

Print the config JSON schema.

```bash
bsep schema
```

### bsep migrate

Upgrade an older design or as-built engine file to the current schema: shows the diff, writes only with --write (keeps FILE.bak).

```bash
bsep migrate FILE [options]
```

| Option | Meaning | Default |
|---|---|---|
| `--write` | Write the migrated file (original kept as FILE.bak) |  |

## Jobs of the running app

### bsep jobs

Jobs of the running app or server: list, add, cancel, wait for a result.

```bash
bsep jobs ACTION
```
