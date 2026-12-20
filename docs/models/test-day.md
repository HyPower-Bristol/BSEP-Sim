# Test day: a built engine, other flows

!!! warning "The jacket-outlet restrictor is withdrawn"
    The worked examples below were run on `configs/e5_60bar_2kN_65split_90bar.yaml`, an earlier design with the first bell, and they use a 6.3 mm² jacket-outlet orifice or plate. **That restrictor is withdrawn as E5's plan** (2026-12-17): it lets the fuel boil if the heat load is 20 to 35 % lower than assumed, and AEL's stand already controls IPA flow. The first fires are now a fuel-rich ladder from 30 bar at O/F 1.0 with no restrictor ([first fires](../e5/survival-60bar.md#first-fires)). The results below are kept as what the run found. The orifice option itself still exists for study: `--jacket-orifice-mm2` on `bsep fire`, `bsep envelope` and `bsep plan`, and `jacket_orifice_cda` in the setting. IN718 conductivity was corrected after these runs: older wall temperatures are 7 to 35 K too low.

**Code:** `engine/hardware.py` (as-built engine file), `engine/offdesign.py` (predict, envelope, plan, compare). **Commands:** `bsep fire`, `bsep envelope`, `bsep plan`, `bsep compare-fire`. **Tests:** `tests/test_offdesign.py`. **Examples:** `configs/hardware/e5_60bar_65split.hardware.yaml` (made by `tools/testday_hardware.py`).

**Status:** the chamber balance, injector law, delivery pressures and limit checks are exact algebra (hand-checked, tested). Wall temperature, jacket dP and coolant state are the 1-D regen march: UNVALIDATED for E5 until a fire is compared. c* efficiency is not predicted; it is given or comes from a fire.

## In one paragraph

The engine is built. You have a file that says what it is (contour, channels, injector CdA of each side, line losses, the silica-layer assumption, the stand limits). Tell the code any two things you will set on the stand and it works out the rest: Pc, O/F, thrust, what the delivery pressures must be, how hot the wall and the coolant get, which limit bites. After the fire, give it the data. It shows what it got wrong, works out the c* efficiency you actually got and how much of the predicted heat load you really saw, and re-predicts the next fire with those numbers, labelled with the fire they came from.

## What to enter

Give **exactly two** of these (pressures absolute in the API, bar(g) on the command line):

| You set | Name |
|---|---|
| chamber pressure, O/F | `pc`, `of` |
| oxidiser and fuel flow | `mdot_ox`, `mdot_fuel` (or `mdot_total` with one of them, or with `of`) |
| delivery pressures at the engine interface | `p_ox_delivery`, `p_fuel_delivery` |
| tank-side pressure and a valve in series | `p_*_supply` with `valve_cda_*` |
| any mix, e.g. Pc and fuel flow, or ox flow and fuel pressure | any two |

Other knobs: `fuel_T`, `ox_T`, `p_amb` (site weather), `eta_cstar` (a number, or points against Pc), `pdms` on or off (silica layer), `coolant_fraction` (share of fuel through the jacket), `coolant="WATER"` with `water_mdot`, `water_p_in` (water in the jacket), `heat_factor`, `jacket_orifice_cda` (an outlet orifice or back-pressure plate), `p_jacket_out` (impose a measured jacket outlet pressure), `burn`, `sequence` (start ramp, oxidiser lead, fuel lag, jacket hold). `cd_throat` (default 1) is the throat discharge coefficient; the c* efficiency absorbs it, as in the reduction protocol.

If `eta_cstar` is not given the design assumption of the file is used and the result says so in capitals.

```
bsep fire configs/hardware/e5_60bar_65split.hardware.yaml --pc 50 --of 1.5 --eta 0.94
bsep fire HW --mdot-fuel 0.25 --mdot-ox 0.45 --eta 0.94 --startup
bsep fire HW --p-fuel 70 --p-ox 60 --eta 0.94          # delivery pressures bar(g)
bsep fire HW --pc 45 --mdot-fuel 0.25 --fuel-T-c 10 --p-amb 0.85
```

## What comes out

Pc, O/F, flows, thrust and Isp (and which losses are in it), c*; injector dP and fluid density at each injector; the delivery pressures to set (bar(g)) and the margin to each stand limit; jacket inlet and outlet pressure and temperature, jacket dP, coolant state (liquid, supercritical, margin to saturation, margin to the IPA critical pressure 47.6 bar, critical-heat-flux margin); the hot-wall and coolant-side-wall temperature along the engine and their maxima; the chug screen; nozzle separation margin and side load (steady, and the peak while Pc ramps up); propellant used for the burn and the burn time the tanks allow; optionally the start-up peak wall temperature. Every limit is a row with its value, limit, status and **source**. A point the models cannot solve (for example the IPA reaches saturation in the jacket) is returned as `infeasible` with the reason and, for a jacket that boils, the lowest jacket outlet pressure that keeps it liquid.

<a id="balance"></a>

## The balance (hand checks, all in the tests)

| Mode | Hand calculation | Test |
|---|---|---|
| chamber | Pc = mdot eta c*(Pc, O/F) / (A_t Cd) | `test_mode_a_flows_hand`, `test_mode_c_pc_of_hand` |
| thrust | F = Pc A_t Cf | `test_mode_c_pc_of_hand` |
| orifice | mdot = CdA sqrt(2 rho dP), dP = (mdot/CdA)^2/(2 rho) | `test_orifice_hand`, `test_mode_b_pressures_balance` |
| delivery | p_deliv = Pc + dP_inj + dP_jacket + k mdot^2 | `test_mode_b_pressures_balance` |
| chug | A_o + B_f = a/x (equal dP/Pc = x; c* terms cancel) | `test_mode_c_pc_of_hand` |
| gas blowdown | p2 = p1 (V1/V2)^n | `test_cold_flow_and_blowdown_hand` |

The fuel injector sees the **hot** fuel from the jacket outlet, so its density (and dP) comes from the march. At 60 bar E5 fuel leaves at 495 K and 512 kg/m3, against 786 for cold IPA; at 20 bar it leaves at 553 K and 113 kg/m3. The outer loop re-marches until flows, Pc and jacket state stop changing (2-3 passes).

## The file (`Hardware`)

`freeze(config_or_result)` makes it: contour (the config's parametric one, or an imported `x, r` CSV: `freeze(cfg, contour_csv=..., contour_unit="mm")`), channels, liner, gas-side basis, injector CdA of each side (designed: design flow over sqrt(2 rho dP) at the design point), line and orifice losses, silica assumption, stand and limits with sources. `Hardware.save/load` are YAML. Edit the `as_built` block after measuring:

- `throat_diameter`: measured throat; sets A_t for Pc.
- `cda_fuel`, `cda_ox`: measured cold-flow CdA with fluid and temperature. A water CdA goes to the propellant through F = 1 (`cda_water_to_propellant`, held model: 1.000-1.003). Hot-flow Reynolds and back-pressure effects are not modelled.
- `jacket_dp`: measured jacket dP against flow; the mean measured/modelled ratio multiplies the jacket dP.

The frozen design is never edited; `hw.with_as_built(...)` returns a copy.

Imported contour: the throat is the minimum radius, re-zeroed to x = 0; area ratio, contraction and L* come from the table, the throat curvature (Bartz r1) is a parabola fit upstream of the throat. The divergence efficiency (needs the parametric bell) is not applied.

## As-built hardware in the app

<a id="contour-import"></a>
**Contour.** The As-built hardware page uploads a CSV (x, r) or an ASCII DXF to `data/uploads/contour/`, reads it with the same code as `freeze(contour_csv=...)` and shows the throat radius, area ratio, contraction ratio and L* read from the table. Deleting a file moves it to `data/uploads/.trash`.

<a id="as-built-file"></a>
**As-built record.** The form sets the `as_built` block: throat diameter, liner wall, channel width and height, Ra and the injector CdA of each side. Blank values come from the design. The file is saved as `data/uploads/hardware/<name>.hardware.yaml` and is offered on the Test day pages as `upload:<name>`.

## Cold flow

`cold_flow(hw, ...)` gives injector flow against dP for each circuit and the jacket-plus-injector flow for a fluid such as water; `jacket_dp_isothermal` is the unheated friction dP of the jacket (no headers). Case 20 of the capability list quotes 0.354 kg/s of water at 12 bar from a 786 kg/m3 fuel density; the file's CdA is sized on the hot fuel (512 kg/m3), so the water flow at 12 bar is 0.438 kg/s. That is the intended difference, not an error: a cold-flow CdA measured in water is the number to put in `as_built`.

## Envelope

`envelope_grid(hw, pc, of, base)` solves a coarse (Pc, O/F) node grid (3 workers, fast mode; 25 nodes took 59 s). `envelope_map(grid, hw, n_pc, n_of, axis)` interpolates to a fine grid and applies the limits in **milliseconds** (0.07 s for 3000 cells), so changing a stand limit or a hardware limit needs no new run. Each cell has a status (ok, caution, fail, infeasible), the limiting reason, and a utilisation per limit (above 1 = beyond). A cell that touches an unsolved node is infeasible with that node's reason. `axis="mdot"` plots against total flow. The map is only as fine as the nodes: the boundary is known to within a node spacing.

```
bsep envelope HW --pc 20:60:5 --of 1.2:1.8:5 --eta 0.94 --jacket-orifice-mm2 6.3 --points 40:1.5 50:1.5 -o runs/env.csv
```

E5 result (fixed 6.3 mm2 outlet orifice, c* efficiency 0.94): above 50 bar the hot wall is the limit at O/F above about 1.6 (1255 K), and everything is in caution (above 1033 K) over most of the 50-60 bar range; at 1.2-1.8 O/F and 20-40 bar the jacket boils unless the orifice holds the outlet above about 49 bar; the fuel delivery limit (91 bar abs) binds in a small high-O/F region (78 of 3000 cells).

## Test plan

`plan_fires(hw, [FireSetting, ...])` or `bsep plan HW --pc 20,30,40,50,60 --of 1.5 --of-offset 0.1 --jacket-hold 55` writes a CSV and a one-page printable HTML: what to set (flows, delivery pressures bar(g), burn), the expected sensor values as a range over a heat-load spread, abort limits per fire, and go / stop rules against the previous fire.

The spread is what other engines showed: coolant pickup lower than the march by 1.3-3.1x on four R2S 2026 regen engines (never higher; per-engine values are not published). Each ratio is turned into a heat-load factor (multiplier on the gas-side heat transfer coefficient) by matching the predicted coolant rise; the factor is lower than 1/ratio because a cooler wall also raises the heat flux. It is a spread of other engines, not an uncertainty of this one.

Abort limits: Pc above the rated pressure, delivery above the stand limit, coolant outlet above the value at the full published heat load (the model has not been seen to under-predict), jacket dP above the largest predicted, a back-face wall TC above the value at the full load. Go rule for fire k: fire k-1 reached its burn without an abort and its data are reduced; the heat-load factor inferred from fire k-1 (and the equivalent measured coolant rise at fire k-1 conditions) is at most the factor at which fire k reaches the hot-wall limit; the c* efficiency of fire k-1 is carried and the set-points are re-solved if Pc moved; no sign of boiling. Stop if the coolant rise exceeds the published prediction.

### E5 worked example (`configs/e5_60bar_2kN_65split_90bar.yaml` frozen)

Fires 20 to 60 bar at O/F 1.5 and ox-lean / ox-rich by 10 %, c* efficiency 0.94 (the design assumption: replace it with the first fire's value), jacket outlet held at 55 bar abs by a per-Pc plate below 40 bar, 90 bar(g) IPA delivery. Ranges are over the four heat-load cases; wall values are the 1-D march (UNVALIDATED).

| Fire | Pc bar | LOx / IPA kg/s | LOx / IPA set bar(g) | thrust N | coolant out K | jacket dP bar | back-face T_wc K | T_wg max K | status |
|---|---|---|---|---|---|---|---|---|---|
| 60 bar, O/F 1.35 | 60 | 0.461 / 0.342 | 70.5 / 82.2 | 1966 | 349-466 | 10.2-10.7 | 551-862 | 655-1139 | caution |
| 60 bar, O/F 1.50 | 60 | 0.471 / 0.314 | 71.0 / 80.2 | 1980 | 359-495 | 8.6-9.2 | 573-909 | 683-1207 | caution |
| 60 bar, O/F 1.65 | 60 | 0.483 / 0.293 | 71.6 / 79.4 | 1998 | 366-516 | 7.5-8.2 | 587-932 | 700-1252 | caution |
| 50 bar, O/F 1.50 | 50 | 0.392 / 0.262 | 57.3 / 64.9 | 1618 | 362-506 | 6.0-6.5 | 567-895 | 666-1183 | caution |
| 40 bar, O/F 1.50 | 40 | 0.314 / 0.209 | 44.4 / 58.1 | 1256 | 365-514 | 3.9-4.3 | 555-875 | 640-1154 | caution |
| 30 bar, O/F 1.50 | 30 | 0.236 / 0.157 | 32.0 / 58.3 | 894 | 369-524 | 2.2-2.6 | 540-864 | 609-1116 | fail (some cases do not solve) |
| 20 bar, O/F 1.50 | 20 | 0.157 / 0.105 | 20.3 / 55.4 | 532 | 379-553 | 1.0-1.4 | 533-956 | 586-1106 | fail (some cases do not solve) |

The full table with all 15 fires, abort and go rules is `runs/testday/e5_plan.csv` and `.html`. What it says: **without a jacket back-pressure plate, E5 cannot be fired below about 45 bar**, because the IPA reaches saturation in the jacket (lowest outlet pressure that keeps it liquid is 48-49 bar abs at 20-40 bar Pc, 54 bar at 50 bar). With the plate the fuel delivery must be 55-58 bar(g) even at 20 bar Pc. At 20 and 30 bar the coolant leaves at 520-600 K, at the edge of the IPA property data (600 K), and the cases with the lowest heat load fall below saturation because a fixed plate sized for hot, light fuel passes less pressure when the fuel is cooler: the plan reports those cases as not solvable. Fires at 50-60 bar sit in caution (hot wall above 1033 K, the top of the held IN718 data) at the full published load; the 1255 K limit is reached only for the 60 bar ox-rich fire (1252 K).

## After the fire

```
bsep compare-fire HW data/validation/<fire>_timeseries.csv --label "<fire>" --p-amb 1.01325 --json out.json --save-inferred inf.json
bsep compare-fire HW fire.h5 --channels pc=PTX101,p_jacket_in=PTX104,T_jacket_in=TCX101,p_jacket_out=PTX105,T_jacket_out=TCX106 --p-amb 1.0132
```

Measured data come from an AEL HDF5 file (`data/ael.py`, stand channels from `stand_maps.J1`, your engine channels by name), a 100 Hz reduction CSV, or a row of a reduced tests CSV. The steady window is the reduction protocol's (`data/reduce.py`). The ambient pressure is required: gauge channels need it and no default is assumed (the command line says which it used).

Output, in two blocks:
1. **Blind**: the prediction at the measured flows, temperatures and ambient pressure with the hardware's own assumptions: residual of Pc, thrust, O/F, coolant outlet and rise, jacket dP, delivery pressures, wall TCs (liner cold-face temperature at the TC's x if given).
2. **Re-predicted with values inferred from this fire**: c* efficiency achieved (Pc A_t / (mdot c*_CEA)), hot-fire CdA of each injector from the manifold pressures (if measured), and the heat-load factor that makes the predicted coolant rise equal the measured one (secant on the factor; a coolant rise above 5 K is needed). Pc and the coolant rise match by construction; thrust, jacket dP, delivery pressures and wall TCs do not, so they remain a check.

The inferred values are an `Inferred` object with `source = "inferred from <fire>"`. `repredict(hw, next_setting, inferred)` applies them and writes the label into the provenance and flags. They are not written into the hardware or a model constant. Heat-load factor from one fire at one Pc is carried to other Pc unchanged (assumption); the c* efficiency is held constant (a map needs two or more fires).

### Worked example

A worked example with measured numbers needs hardware and fire data we may publish. The R2S 2026 hardware and fire records belong to other teams and are not included. An example on BSEP's own engine (E4) will be added once its hardware file and reduced fires are in the repo.

## Frozen copy in Test mode

Freeze as built (9 Make) writes the design, with its as-built record, to `data/uploads/frozen/<name>-<hash>.yaml`. The hash is the SHA-256 of the design as sorted JSON, so the same design always gives the same file. Test mode opens the latest copy; the geometry is locked and only operating conditions, fluid temperatures, delivery pressures, ambient pressure, a nozzle swap and the as-built measurements change. "Fork design" saves the copy as a new Design version. The as-built record (throat, wall, channel section, Ra, CdA of each side, tank volumes) can be updated without changing the hash; it is written to a hardware file that the predictions then use.

## Sensors

The thermocouple reading is the steady design-point wall profile read at the thermocouple depth, linear through the liner (a hand calculation). The load cell reads the predicted thrust and the flow meters read the predicted flows, each shown as a share of its full scale; above 80 % of a full scale is a poor range.

## Safety on the stand

Never close the fuel jacket in after cut-off. Trapped IPA gains about 10 bar per K: 0.9 K of heating from the delivery pressure reaches MEOP (90 bar(g)) and 5.4 K reaches the proof test pressure, 135 bar(g). Soak-back would heat it by 210 K or more. The sequence needs a vent, a relief valve or a flowing purge on the fuel jacket after cut-off. LOx closes at cut-off and IPA flow is held for at least 2 s after it.

## Pre-fire sheet

One printed page built from the fire prediction and the plan: settings, expected numbers, red lines, sensors, sequence, stand limits, the safety items and sign-off lines.

## Calibration and the inbox

A measured fire gives inferred values: c* efficiency, heat-load factor and, when the manifold pressures were recorded, the CdA of each side. Accepting one in Test mode changes the next prediction in the frozen copy at once, labelled with the file it came from. "Send to Design" posts the accepted items to a Calibration inbox in Design mode, where each is accepted or rejected again; nothing in Design changes without an Accept. Uncertainty is shown only from held-out residuals or a source-stated measurement error, otherwise it reads UNVALIDATED.

## Hand checks in Test mode

Every Test result carries a hand check built from numbers printed in the result: flow from p<sub>c</sub> A<sub>t</sub> / (η c*), I<sub>sp</sub> from F / (ṁ g<sub>0</sub>), the fuel pressure as the sum of the drops, the square-root law for cold flow, the thrust scaling along the envelope, c* efficiency from the measured pressure and flows.

## Limits and what is missing

- The wall model is 1-D. E5's 2-D section runs 27 K hotter at the hot spot at 60 bar (`docs/e5/survival-60bar.md`); `Limits.wall_2d_offset` takes it, default 0.
- The fuel is run through CEA at its supply temperature (the design analyses' convention), not at the jacket-outlet enthalpy.
- The IPA table covers 280-600 K and 10-150 bar, liquid only below the critical pressure; the coolant leaving above 600 K, or reaching saturation, is infeasible, and within 5 K of saturation the table is coarse.
- Jacket headers and manifolds are in the hot prediction only if the config has a manifold block; the cold-flow dP has none.
- Chug: the unconditional criterion needs no dead time; otherwise only the Matthews LOX/ethanol lag (21-41 bar) is held, so most points read "unvalidated". Side load is UNVALIDATED for small engines.
- A fixed number of start-up cases is not mapped: `startup=True` runs the transient for the fire itself (slow, IPA single-pass hardware with a closeout thickness only).
- Tank blowdown (`tank_blowdown`) steps the delivery pressure of one tank, no regulator, other side as given; it takes a few seconds per point.
- No hot-flow CdA correction (Reynolds, back pressure), no ignition model, no film flow knob (use `coolant_fraction` for the film share).
