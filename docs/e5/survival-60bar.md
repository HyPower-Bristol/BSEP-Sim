# E5 at 60 bar: the design meant to survive

!!! note "Printed height, 2026-12-18"
    This design prints 329.3 mm tall; Ethan's limit is 280 mm. A contraction 7 version (265.0 mm, cooler wall) is proposed in [Under 280 mm](#under-280-mm-proposed-2026-12-18-ethan-to-confirm), `configs/e5_60bar_2kN_design_280.yaml`. Ethan to confirm.

!!! note "Channels changed later on 2026-12-17"
    The roofs now follow the wall slope, the split near the exit is gone, and delivery follows AEL's new interface document ([channel shape](channel-split.md)). The injector end now runs on the checked CFD heat load and is the hottest place, 1244 K. Spare pressure is 4.8 bar where the tables below say 8.0. AEL's valve regulates fuel flow, so read the "flow fixed" columns below; the "pressure fixed" columns do not apply.

Status 2026-12-17. **E5's 60 bar design.** Config: `configs/e5_60bar_2kN_design.yaml`; hardware file `configs/hardware/e5_60bar_design.hardware.yaml`. The cooling and wall studies on this page used the same engine with the earlier bell (`configs/e5_60bar_2kN_65split_90bar.yaml`); in 1-D the new bell changes the peak wall by 3 K. Tools: `tools/e5_survival_search.py`, `tools/e5_survival_optimise.py`, `tools/gas_side_jpl_similarity.py`, `tools/e5_bell_score.py`.

## Answer

- **With a 30 µm silica layer (PDMS in the fuel), the 60 bar wall peaks at about 1235 K** on the pessimistic clean-gas heat load, inside the 1250 K steady limit of the 2-D three-fire analysis. On the highest of the three matched JPL runs it is 1280 K, which passes only with a smooth start.
- **Without the layer it does not pass at that heat load:** about 1465 K. No cooling layout fixes that. Even perfect coolant would leave a bare 0.8 mm wall near 1170 K or more.
- **If E5's injector behaves like the R2S 2026 regen engines** (2.3 times less heat), the bare wall is about 1140 K and passes.
- **So survival rests on one of two things being true, and neither is shown for E5 yet:** the layer forms, or the heat load is low. The first fire is at 60 bar (Ethan, 17 December), so neither will have been shown before it.

**Throat curve decided, 2026-12-17: keep the current one (0.382 r_t).** Ethan would take the gentler curve (1.5 r_t) only if it cost no Isp. It does: 0.5 s at sea level in the 2-D flow solver, on two grids, and retuning the bell angles does not win it back (`tools/e5_throat_curve_isp.py`, `tools/e5_bell_retune.py`). BSEP's own Isp showed no difference because its divergence factor comes from a chart that does not see the throat curve. The current curve runs 16 to 24 K hotter at its peak and still passes three fires with 0.52 of the ductility used ([three fires](three-fires.md#corrected-3-d-result-2026-12-17)). The wall tables below that say "gentler-curve design" read within 3 K of it in 1-D.

| Sea-level Isp, 2-D flow, no friction | Current curve | Gentler curve |
|---|---|---|
| Bell as designed (85 % length) | 254.03 s | 253.55 s |

Hand calc for the current curve: 1-D 256.71 s less 1 % of the momentum part (261.2 s) gives 254.10 s.

## The bell: 1.8 s more Isp

Ethan asked for the longer bell to be worked up. The search moved length, both angles and area ratio together, and counted friction. The best result is mostly a smaller exit and does not need a longer bell.

| 60 bar, sea level | Earlier bell | **New bell** |
|---|---|---|
| Area ratio | 9.07 | **7.5** |
| Length from the throat | 52.8 mm | **56.4 mm** |
| Exit diameter | 49.5 mm | **45.0 mm** |
| Wall angle leaving the throat / at the exit | 25.1° / 10.3° | **23.0° / 5.5°** |
| Ideal 1-D Isp at the assumed c* efficiency | 259.99 s | 260.29 s |
| Shape loss (2-D flow) | 2.67 s | 0.93 s |
| Friction loss | 3.27 s | 3.61 s |
| Chemistry loss | 0.99 s | 0.86 s |
| **Delivered Isp** | **253.0 s** | **254.9 s** |
| Delivered thrust | 1947 N | 1958 N |
| Peak hot wall, with layer / bare, 1-D | 1209 / 1429 K | 1204 / 1426 K |
| Pressure to spare | 8.0 bar | 8.0 bar |
| Thinnest rib | 1.16 mm | 1.16 mm |
| Exit pressure over separation pressure, 60 bar / 30 bar O/F 1.0 | 2.6 / - | 3.4 / 1.5 |

- **Why it works.** At 60 bar the old exit took the gas to 83 kPa, below the 101 kPa outside, so the last part of the bell pulled backwards. Area ratio 7.5 ends at 107 kPa (hand calc, same gas). The old bell was also short for its area ratio, which is where its 2.7 s shape loss came from.
- **Checks.** Fine and fast grids agree on the ranking. For the earlier bell the method gives 253.0 s against 253.1 s from BSEP's chart-based loss, and a shape factor of 0.9898 against the chart's 0.990.
- **Length is flat near the best:** 59 mm gives 0.05 s more, 54 mm gives 0.2 s less.
- **Three fires, 2-D slice:** passes, peak 1298 K, 0.35 to 0.42 of the ductility. **3-D Abaqus, final design: passes too**, peak 1307 K, 0.51 of the ductility after three fires ([result](three-fires.md#final-design-3-d-2026-12-17)).
- **Weight:** about the same (hot area 61.2 against 61.0 cm²).
- **Limits.** The losses are calculated; none is measured on LOx/IPA. The change between two bells is better known than either Isp. The c* efficiency of 0.94 is assumed, and each 0.01 of it is worth about 2.7 s.
- The shape loss is set in the config (`lambda_div: 0.9964`), because the SP-125 chart does not reach this bell.

## The design

| | Value |
|---|---|
| Channels | 9 from the exit to the throat, 65° spiral, each split in two upstream of x = −24 mm (18 at the injector ring). Thinnest metal 0.95 mm ([shape](channel-split.md)) |
| Channel size | 1.5 mm wide, 1.5 mm high at the throat, 3.0 mm elsewhere; roofs 45° from horizontal, printed nozzle up |
| Liner, closeout | 0.8 mm, 1.0 mm, IN718 |
| Channel finish | as printed (Ra 13.5 µm) |
| IPA delivery | 87.5 bar(g) at the engine: AEL's limit is 90, less at flow (ICD AEDN-1904 issue 2) |
| Jacket pressure drop, pressure to spare | 10.0 bar, **4.8 bar**. The known errors stacked would take about 6 bar, so this can go slightly negative |
| Sea-level Isp | 254.9 s with divergence, friction and chemistry losses, at an assumed c* efficiency of 0.94 |

Peak hot wall, 2-D section model, gas radiation included:

| Heat load | Bare | With 30 µm silica |
|---|---|---|
| Clean gas, JPL measured, median of three matched runs | 1465 K | **1234 K** |
| Clean gas, JPL measured, highest run | not run in 2-D | 1282 K |
| 2.3x less heat (like the R2S 2026 engines) | 1137 K | do not stack: those engines probably already had the layer |

## What changed from the earlier designs

- **Channels split in two away from the throat.** With 9-11 unsplit channels the chamber has 4-5 mm of solid metal between them, and the wall over those strips ran 100-150 K hotter than the 1-D model said. Splitting cuts the strip to 1.3 mm, takes about 175 K off the injector end, and lowers the pressure drop enough for 65° to work with as-printed roughness.
- **Heat load from measurement.** Three JPL nozzle runs (262, 290, 296) match E5's throat Reynolds number, acceleration and wall temperature ratio. Their measured heat transfer is used directly from the convergent to the exit. An independent audit of all 44 runs agrees within 1-5 % ([checks](../verification/external-benchmark-checks.md)). The barrel still comes from the withdrawn CFD and will change.
- **Conductivity error fixed.** The old IN718 conductivity was extrapolated above 993 K and read 10-25 % high. Earlier wall temperatures were too low by 7-35 K.

## Hand check at the hottest point (x = −3 mm, with the layer)

| Step | By hand | BSEP |
|---|---|---|
| Drop across the silica layer, q × 30e-6 / 0.62, q = 11.7 MW/m² | 567 K | same resistance |
| Drop through the liner, q t / k = 11.7e6 × 0.0008 / 22.8 (k at the mean 1010 K) | 411 K flat plate | 393 K (round wall) |
| Coolant film: heat per channel 11.7e6 × 2π × 8.7 mm / 9 = 71 kW/m, over 6.2 mm of effective wetted width (floor + 0.47 × sides, × 1/cos 65°), at 485 K above the coolant | h = 23.7 kW/m²K | 22.7 kW/m²K |
| Wall back from the coolant: 329 + 485 + 393 | 1207 K | 1207 K (1-D); 1234 K in 2-D |

## What would improve it further

| Change | Peak wall, with layer | Cost |
|---|---|---|
| Smooth the channels after printing to Ra ≤ 4 µm and make them 1.1 mm high at the throat | about 40 K lower | a finishing step, and channels under 1.5 mm |
| 60 µm silica instead of 30 µm | about 100 K lower | nobody has measured the thickness on a hot wall |
| 50 bar instead of 60 | about 100 K lower bare | Ethan chose 60 bar |

## Requirements this puts on the build

1. **Polish the throat hot wall.** NASA TM X-52864 measured 10 % more heat at 3 µm roughness and 30 % at 8 µm on a 38 mm throat. E5's throat is 16 mm.
2. **HIP or homogenise at about 1180 °C.** As-built printed 718 may start melting near 1110 °C (calculated, Zhao 2020); homogenising removes that phase.
3. **Start with fuel flow and chamber pressure rising together over 0.25-0.5 s.** BSEP's transient then shows no overshoot. A typical LOx-led AEL start adds 43 K.
4. **AEL's valve sets the fuel flow.** It holds the flow you ask for as long as it is not wide open. In other teams' 53 to 58 bar fires it was wide open and flow fell short by up to 11 % (`data/e5/e5_ael_flow_control.csv`). E5 needs a quarter of that flow, and AEL's chart leaves about 5 bar in hand.
5. **No restrictor at the jacket outlet.** Earlier versions of this page asked for one (6.3 mm²). It is withdrawn: at 20 to 35 % less heat than assumed it lets the fuel boil, and a smaller one (4.0 mm²) gives two possible steady states at the same supply pressures. Fuel-rich first fires need none.
5. **PDMS flowing from ignition,** and evidence that the layer forms before the first fire, which is at 60 bar.

### How much the barrel heat load matters

The throat heat load is measured (JPL). The barrel's (upstream of -2.74 throat radii) comes from CFD runs that are withdrawn (2026-12-17: the near-wall turbulence flipped between two states on alternate iterations). Until the rerun lands, this is the effect of replacing it with a flat multiple of Bartz, recommended design, silica layer on, 1-D:

| Barrel heat, x Bartz | Peak hot wall | Coolant-side wall | Heat into coolant | Fuel pressure to spare |
|---|---|---|---|---|
| as now (0.73 to 1.26) | 1207 K (throat) | 909 K | 227 kW | 8.0 bar |
| 0.5 | 1207 K (throat) | 890 K | 182 kW | 8.2 bar |
| 1.0 | 1207 K (throat) | 942 K | 242 kW | 8.0 bar |
| 1.2 | 1240 K (barrel) | 985 K | 260 kW | 7.9 bar |
| 1.5 | 1308 K (barrel) | 1037 K | 284 kW | 7.7 bar |

The throat result does not depend on it. The barrel becomes the hottest place somewhere between 1.0 and 1.2 times Bartz and passes the 1255 K limit between 1.2 and 1.5. The rerun has to come in below about 1.2.

**Rerun results, 2026-12-17.** OpenFOAM on E5, two turbulence models, each with several levels of incoming turbulence; all runs pass the convergence, energy and wall-resolution checks. Neither model is validated yet, the mesh is coarse, and the real turbulence behind the injector is not known. `tools/e5_barrel_heat_cases.py`, `data/e5/e5_barrel_heat_cases.csv`. Gentler-curve design, silica layer on, 1-D:

| Model, incoming turbulence | 5 mm from the injector | 10 mm | 20 mm | 50 mm | Over 1255 K up to |
|---|---|---|---|---|---|
| SA, very low | 1182 K | 1165 K | 1144 K | 1110 K | nowhere |
| SA, 2 / 5 / 10 % | 1204 / 1212 / 1225 K | 1186 / 1189 / 1197 K | 1166 / 1167 / 1171 K | 1134 / 1136 / 1139 K | nowhere |
| SST, 2 % | 1251 K | 1223 K | 1189 K | 1145 K | 4 mm |
| SST, 5 % | 1281 K | 1250 K | 1217 K | 1175 K | 8 mm |
| SST, 10 % | 1316 K | 1276 K | 1240 K | 1194 K | 15 mm |
| SST, 10 %, channels 2.5 mm high over the first 100 mm (costs 1.0 bar) | 1283 K | 1244 K | 1209 K | 1163 K | 6 mm |
| SST, 10 %, channels 2.0 mm high there (costs 3.0 bar) | 1247 K | 1209 K | 1175 K | 1130 K | 4 mm |

The throat stays at 1209 K throughout. The first wall face of each run (1 mm, 1.8 to 6.8 times Bartz) is left out: it is the unresolved start of the boundary layer. The runs also start with burnt, uniform gas at the injector, where a real engine has unburnt propellant, so the first millimetres read high. With SA the barrel is fine at every level; with SST and strong turbulence the first 15 mm is over. What settles it: the model study (A5), then a thermocouple within 15 mm of the injector face in the first fires.

**Held-back runs settle the pick, provisionally (2026-12-17).** Three JPL runs kept aside (268, 290, 298) were compared blind: SA was the closer model in all nine tests, SST in none ([section 13](../verification/external-benchmark-checks.md)). At the barrel end SA read 0.88 to 0.98 of the measured heat in them, so it can be low by up to 14 %. On the final design, silica layer on, 1-D:

| SA, incoming turbulence | At the injector face | 5 mm | 20 mm | Same with 14 % more heat, face / 5 mm | Over 1255 K up to |
|---|---|---|---|---|---|
| very low | 1195 K | 1183 K | 1144 K | 1227 / 1215 K | nowhere |
| 2 % | 1214 K | 1204 K | 1166 K | 1244 / 1236 K | nowhere |
| 5 % | 1225 K | 1213 K | 1167 K | 1254 / 1244 K | 2 mm, only with the extra 14 % |
| 10 % | 1243 K | 1226 K | 1171 K | 1273 / 1257 K | 4 mm, only with the extra 14 % |

So the barrel holds, with little margin in the first few millimetres. The throat is 1203 K in every case. **The design now uses the 10 % row in the straight barrel only**, with JPL's measurements from the start of the cone, because SA can read up to about 50 % high in the cone. It is the hottest of the four (`data/gas_side/jpl_throat_sa_barrel_2026-12-17.csv`): the last check, that the result does not depend on how the run starts, passed on run 262. Mesh dependence is still untested. Three fires at the injector end still pass on it: start-up peak 1280 K, 0.35 to 0.39 of the ductility (`data/e5/e5_three_fires_design_barrel.csv`).

**Which model to believe, from the first two runs.** Against JPL's measured heat flux on runs 262 and 296 (blind, all checks passed, [section 10](../verification/external-benchmark-checks.md)): at the throat SA reads 8 and 25 % low, SST 35 and 49 % low. At the end of the barrel SA is +7 and -11 %, SST -5 and -24 %. In the convergent SA reads 24 to 53 % high. So SA is the provisional choice for the barrel, which puts E5's barrel inside its limit. Three more JPL runs and a start-dependence test come before that is final. E5's throat heat is the JPL measurement itself and does not depend on either model.

## Fixed supply pressure: the fuel flow answers to the heat

The stand sets delivery pressure. If the jacket takes in more heat, the fuel leaves hotter and lighter, less of it gets through the injector, O/F rises and the wall gets hotter still. `tools/e5_supply_pressure.py` (`data/e5/e5_supply_pressure.csv`) sets each fire for the silica design, then changes the heat. 1-D peak wall, the design, one injector.

| Fire | As expected | +10 % heat, flow fixed | +10 %, pressure fixed | +20 %, flow fixed | +20 %, pressure fixed | Bare wall, flow fixed | Bare, pressure fixed |
|---|---|---|---|---|---|---|---|
| **60 bar, O/F 1.5** | 1244 K | 1265 K | 1285 K (O/F 1.66) | 1282 K | no steady state found | 1426 K | no steady state found |
| 60 bar, O/F 1.3 | 1152 K | 1174 K | 1182 K | 1195 K | 1212 K | 1315 K | no steady state found |
| 45 bar, O/F 1.25 | 1089 K | 1111 K | 1124 K | 1130 K | 1165 K | 1216 K | no steady state found |
| 45 bar, O/F 1.0 | 909 K | 927 K | 929 K | 943 K | 948 K | 1003 K | 1015 K |
| 30 bar, O/F 1.0 | 876 K | 895 K | 899 K | 911 K | 921 K | 945 K | no steady state found |

- **At 60 bar and O/F 1.5 about 5 % more heat takes the injector face to the 1255 K limit**, with the flow fixed as AEL's valve does. The throat has about 20 %. The face figure already uses the hottest of the accepted flow cases.
- Keep off 45 bar at O/F 1.5: the fuel is nearer its critical point there and a steady fire is not certain.
- **Hand calc, +10 % heat at 60 bar, pressure fixed (on the barrel heat values used before 17 December evening):** enthalpy rise 1.1 x 727 kJ/kg scaled by the flow, outlet density from 510 to 426 kg/m³, injector drop proportional to flow squared over density, the rest to flow squared: O/F 1.58, outlet 518 K. BSEP: 1.57, 516 K. At +20 % the hand calc finds no steady point.
- "No steady state found" is the solver's answer. It may be a real runaway or the edge of the fuel property table (10 to 150 bar); either way do not fire there.
- Moving O/F from 1.5 to 1.3 costs about 10.6 s of delivered Isp (242.5 against 253.1 s on the earlier bell) and 2.4 bar of spare pressure, for a wall 100 K cooler.

## O/F, c* efficiency and 260 s

Ethan, 2026-12-17: wants 260 s delivered at sea level, or close. 60 bar, clean-gas heat load with the silica layer, wall limit 1255 K. Data: `data/e5/e5_of_cstar_isp_design.csv`, `data/e5/e5_of_cstar_heat.csv`.

| O/F | Ideal Isp | Delivered, 94 % c* | Wall, 94 % | Delivered, 96 % c* | Wall, 96 % |
|---|---|---|---|---|---|
| **1.5** | 276.9 s | **254.9 s** | 1244 K | 260.3 s | 1271 K |
| 1.6 | 281.0 s | 258.4 s | 1267 K | 263.8 s | 1283 K |
| 1.7 | 284.0 s | 260.8 s | 1276 K | 266.3 s | 1302 K |
| 1.9 (best Isp) | 286.8 s | 262.3 s | 1309 K | - | - |

- O/F 1.5 is a wall choice; the Isp optimum is about 1.9. The 94 % is an input.
- Two points of c* give 5.4 s for 27 K of wall; 0.1 of O/F gives 3.5 s for 23 K.
- With 2.3x less heat and no silica, O/F 1.7 at 94 % gives 260.5 s at 1142 K, and O/F 1.8 gives 261.7 s at 1154 K.
- Every row but O/F 1.5 at 94 % is over the 1255 K limit at the injector face. Higher O/F or c* needs the real heat load to come in lower.

## First fires

!!! warning "Not the plan, 2026-12-17"
    Ethan decided the first fire is the design point, 60 bar and O/F 1.5 ([decision](decisions.md#first-fire)). It goes straight to 60 bar. The steps below are kept as reference only.

Start fuel-rich and walk O/F up, with no restrictor. Set pressures are at the engine inlet, from the table's run.

| Step | Set fuel / oxidiser, bar(g) | Wall, with layer | Wall, bare | Why |
|---|---|---|---|---|
| 1. 30 bar, O/F 1.0 | 39.6 / 31.8 | 876 K | 945 K | Safe with or without the layer, no boiling (55 to 73 K margin), nozzle flows full |
| 2. 45 bar, O/F 1.0 | 67.1 / 50.2 | 909 K | 1003 K | Same at higher pressure: shows how heat grows with pressure |
| 3. 45 bar, O/F 1.25 | 60.7 / 50.4 | 1089 K | 1216 K, flow fixed only | AEL's valve must be part open, holding the flow |
| 4. 60 bar, O/F 1.3 | 86.1 / 70.4 | 1152 K | 1315 K | Only if steps 1 to 3 read like the layer or lower |
| 5. 60 bar, O/F 1.5 | 82.7 / 71.0 | 1244 K | 1426 K | Design point |

- **What fires 1 and 2 tell you:** the coolant outlet temperature gives the total heat load while the wall has 200 to 300 K in hand. Work out the heat factor after each fire before choosing the next.
- **Limit of these fires:** they do not prove the layer at O/F 1.5. Silica comes from the PDMS in the fuel, so a fuel-rich fire may lay down a different thickness.

## Hot-wall roughness what-if

Gas-side roughness is modelled by [`gas_side.roughness`](../models/heat-roughness.md) (Norris-form factor on Bartz h; **UNVALIDATED for combustion gas**; the Boldman CFD validation, todo A20, is pending; not a design number). Design config `e5_60bar_2kN_design.yaml` with the 30 um silica layer, 60 bar, wall limit 1255 K. "ks" is sand-grain roughness. `tools/e5_hotwall_roughness.py` writes `data/e5/e5_hotwall_roughness.csv`. The smooth peak (1244 K) is at the injector end of the barrel; the throat-window peak (|x| <= 10 mm) is 1203 K. Margin is against the 1255 K limit at the global peak.

| Case | Peak wall K at x (mm) | Throat-window peak K at x (mm) | Margin K | Coolant out K | Jacket dp bar | F at throat / ks+ |
|---|---|---|---|---|---|---|
| smooth | 1244 at -252.6 | 1203 at -4.2 | +11 | 503.1 | 10.09 | 1.00 / 0 |
| ks 10 um everywhere | 1260 at -2.1 | 1260 at -2.1 | -5 | 504.6 | 10.12 | 1.25 / 18 |
| ks 25 um everywhere | 1288 at -2.1 | 1288 at -2.1 | -33 | 517.4 | 10.27 | 1.41 / 49 |
| ks 50 um everywhere | 1313 at -2.1 | 1313 at -2.1 | -58 | 523.5 | 10.38 | 1.58 / 108 |
| ks 10 um everywhere, smooth below ks+ 20 (Boldman) | 1244 at -252.6 | 1203 at -4.2 | +11 | 503.1 | 10.09 | 1.00 / 18 |
| ks 25 um everywhere, smooth below ks+ 20 (Boldman) | 1292 at -2.1 | 1292 at -2.1 | -37 | 504.8 | 10.12 | 1.41 / 49 |
| as printed ks 25 um, convergent to throat finished smooth | 1286 at 0.0 | 1286 at 0.0 | -31 | 516.0 | 10.24 | 1.00 / 0 |
| as printed ks 50 um, convergent to throat finished smooth | 1311 at 0.0 | 1311 at 0.0 | -56 | 521.8 | 10.33 | 1.00 / 0 |
| as printed Ra 13.5 um -> ks 75 um (Flack-Schultz, Sk 0), convergent to throat finished smooth | 1327 at 0.0 | 1327 at 0.0 | -72 | 525.3 | 10.41 | 1.00 / 0 |
| as printed ks 25 um, finished smooth from convergent start to x = +10 mm | 1280 at -252.6 | 1199 at -4.2 | -25 | 515.5 | 10.23 | 1.00 / 0 |
| as printed ks 50 um, finished smooth from convergent start to x = +10 mm | 1294 at -252.6 | 1197 at -4.2 | -39 | 521.1 | 10.31 | 1.00 / 0 |
| as printed Ra 13.5 um -> ks 75 um, finished smooth from convergent start to x = +10 mm | 1302 at -252.6 | 1196 at -4.2 | -47 | 524.6 | 10.38 | 1.00 / 0 |

What it shows, on the model's own terms:

- **Any roughness at or above ks 10 um everywhere takes the throat over the limit** (1260 K at 10 um, 1288 K at 25, 1313 K at 50), and moves the peak from the barrel to 2 mm upstream of the throat. Coolant out rises 1 to 20 K, jacket dp by under 0.3 bar. The throat is the sensitive place: the hot wall there has ks+ of 18 to 108.
- **At ks 10 um the answer depends on the smooth criterion.** ks+ is 17.8, so it is hydraulically smooth by the sublayer rule (ks+ < 20, Boldman) and rough by Nikuradse's (ks+ > 5). The model steps at the threshold; the CFD sweep (A20) found +43 % at the throat at 10 um, so the step is not trusted.
- **Finishing only to the throat does not work.** With convergent-to-throat smooth and the rest as printed, the peak sits at x = 0.005 mm, just past the finished end (1286 K at ks 25, 1311 K at 50, 1327 K at Ra 13.5 um converted to ks 75): the flux downstream of the throat is still high (about 10 MW/m2 at +5 mm). Finishing from the convergent start to x = +10 mm brings the throat window back to 1196 to 1199 K, but then the **as-printed barrel is the limit**: 1280 K (ks 25), 1294 K (ks 50), 1302 K (ks 75) at the injector end. So under this model a ks of 25 um or more on the cylinder alone breaks the limit; the hot wall needs finishing over the barrel as well, or the silica layer must cover it, or the gas-side assumption (2.3x basis) has to be what the barrel really sees.
- The throat-window peak is slightly below smooth in the finished cases (1196 to 1199 against 1203 K): the rougher divergent heats the coolant, which raises its h at the throat by more than its temperature raises the wall. A coupled-model effect, not a saving.
- **The conversion from Ra is not a prediction.** Ra 13.5 um is the coolant-side figure used as a stand-in (the hot wall is unmeasured); Flack-Schultz 2010 Eq. 27 errors are +113 % and +106 % at 2.5 and 5.0 um rms and -28 % at 26.4 um, and unknown at 17 um, so ks 75 um is an assumption of unknown size and sign.
- Cross-check: at the throat the model's F is 1.25, 1.42, 1.59 for ks 10, 25, 50 um; the CFD sweep gives +43, +66, +77 % (mean h over all faces +25, +50, +70 %). The model is below the CFD at the throat and nothing was tuned to it.

## Hot-wall roughness: finish it, or redesign the channels (study 2026-12-18)

Question: can E5 survive an as-printed (rough) hot wall at 60 bar, O/F 1.5, 30 µm silica layer, wall limit 1255 K, and what is the cheapest way? **Everything below rests on the UNVALIDATED roughness model** ([`gas_side.roughness`](../models/heat-roughness.md), Norris form on Bartz; the Windows Boldman validation is pending), the unvalidated JPL/SA gas-side ratio table and the 1-D march. Not design numbers. Tool `tools/e5_roughness_study.py` (subcommands `finish`, `zone`, `patch`, `design`, `design2`, `design3`, `levers`, `levers_root`, `sens`, `kscrit`, `check`), chart script `tools/e5_roughness_study_plot.py`, data `data/e5/e5_roughness_study_*.csv`.

Method. Three as-printed hot-wall roughnesses, sand-grain ks: 25 µm, 50 µm and 75 µm (Ra 13.5 µm, the coolant-side figure used as a stand-in, converted with Flack-Schultz at skewness 0; the conversion error is unknown in size at this roughness). Peak is the 1-D hot-wall maximum over the whole wall against 1255 K, the convention of the roughness what-if above. Searches ran with the IPA property table (1.5 s a point); every number in the tables marked "direct" was re-run with the direct IPA model (agrees within 1 K). The 2-D wall cell (`tools/verify_wall2d.py`, planar, 1.0 mm cooled closeout) reads 23 to 27 K above the 1-D channel centre line at the throat even for the smooth wall (1226 K against 1203 K) and the rib reads up to about 50 K above the 1-D wall at x = -10 mm; the 3-D Abaqus smooth wall peaked at 1244 K. **A 1-D pass with under about 25 K of margin is therefore not a robust pass.** Constraints in every search: IN718, liner 0.8 mm, channel at least 1.5 mm in both dimensions, rib at least 1.1 mm normal everywhere, roof 45° nozzle up (the model's `roof_overhang_deg`, by construction), fuel spare at least 0 at 87.5 bar(g), coolant out at most 600 K (supercritical throughout, no two-phase state arises), and a search guard on the rib over the hot stretch (x = -12 to +8 mm) of at most 1.9 mm (design 1.84 mm) because the 1-D march cannot see a hot spot over a wide rib.

### Hand checks

- **F at the throat from Colebrook** (my own solve, not the code's): throat D = 16.42 mm, mdot 0.7835 kg/s, Re_D = 4 mdot / (π D µ0) = 6.14e5 (µ0 and Pr0 read from the model's gas object, 9.90e-5 Pa s and 0.636, not independently derived; the model note quotes 6.5e5, the code's own value is 6.14e5), f_smooth 0.01268. ks 25 µm: f_rough 0.02218, ratio 1.749, n = 0.68 Pr^0.215 = 0.617, F = 1.412, ks+ 49.2 (code: 1.412, 49.2). ks 50: F 1.576, ks+ 107.5. ks 75: F 1.691, ks+ 170.8. The same hand calc at the barrel (D 36.7 mm, Re_D 2.74e5) gives ks+ 9.2, 19.6, 30.8 and F 1.181, 1.284, 1.360, which is why the Boldman rule (ks+ < 20 smooth) leaves the barrel smooth for ks 25 and 50 but not 75.
- **Wall drop at the as-printed throat, ks 25 µm** (x = -2.1 mm): q = 13.42 MW/m2, liner 0.8 mm on r = 8.3 mm: T_wg - T_wc = 431 K in the model, which a cylindrical wall with k = 23.8 W/(m K) reproduces; IN718 at about 1000 to 1100 K is 22 to 28, giving 366 to 466 K. Consistent.
- **Heat balance:** Q_jacket 262.2 kW = mdot_fuel (h_out - h_in) from the IPA model, 262.2 kW (cp mean 3.73 kJ/(kg K); this checks the bookkeeping, not the property model).

### 1. Where must the hot wall be finished

The convergent and the divergent each need finishing next to the throat, and there is a second hot spot in the barrel at the injector end. In the model the barrel's first 3 to 4 stations (the injector end, x = -255 to -245 mm) sit at 1244 K smooth, and a rough wall there takes the barrel to 1277, 1290 and 1297 K at ks 25, 50, 75. Why the model is hottest at the injector end was not traced (the hot barrel comes with the SA ratio table and the near-critical IPA there); the numbers are the model's. The rest of the barrel, and the convergent upstream of about -11 mm, stay under the limit as printed. A single finished interval cannot cover both, so the tool applies two intervals (a patch from the injector face and a zone round the throat; a tool-side hook on `RoughGas.ks_at`, `bsep_sim` untouched). Stations are 2.1 mm apart, so ends are quantised to the next station.

| ks (µm) | Injector-end patch to x (mm) | Zone from (mm) | Zone to (mm) | Finished length | Peak, table / direct (K) | Margin (K) |
|---|---|---|---|---|---|---|
| 25 | -248 | -11 | +1 | 7 + 12 mm | 1244 / 1243.7 | 11 |
| 50 | -244 | -11 | +5 | 11 + 16 mm | 1251 / 1250.4 | 5 |
| 75 (Ra 13.5) | -240 | -11 | +10 | 15 + 21 mm | 1252 / 1252.5 | 3 |

Every other part of the hot wall can stay as printed: the remaining barrel and the divergent beyond the zone. Margins are thin because the first rough station after each finished end becomes the peak (x = +4, +8, +12 mm). Peak (K) against the throat-zone end, zone starting at -15 mm, patch finished to -240 mm (`e5_roughness_study_zone.csv`):

| Zone end (mm) | ks 25 | ks 50 | ks 75 |
|---|---|---|---|
| 0 (convergent to throat only) | 1286 | 1311 | 1327 |
| +1 | 1244 | 1270 | 1287 |
| +4 | 1244 | 1270 | 1287 |
| +5 | 1235 | 1251 | 1269 |
| +8 | 1235 | 1251 | 1269 |
| +10 | 1235 | 1237 | 1252 |
| +15 | 1235 | 1237 | 1249 |

Zone start (end at +1 / +5 / +10 mm for ks 25 / 50 / 75, same patch): -20 to -11 mm all pass; -10 mm fails (1259 / 1285 / 1302 K), -5 mm gives 1281 / 1307 / 1324 K. Injector-end patch end (zone finished, `e5_roughness_study_patch.csv`):

| Patch to x (mm) | ks 25 | ks 50 | ks 75 |
|---|---|---|---|
| -254 (first station only) | 1281 | 1297 | 1307 |
| -250 | 1255 | 1272 | 1283 |
| -248 | 1244 | 1262 | 1274 |
| -246 | 1237 | 1254 | 1266 |
| -244 | 1237 | 1249 | 1261 |
| -240 | 1237 | 1239 | 1252 |
| -200 | 1239 | 1235 | 1232 |

![Finished region](img/roughness_finish.png)

Cruder single-interval map (`e5_roughness_study_finish.csv`, `_finish_fine.csv`): one interval from the injector face to +1, +5 or +9 mm also works (1244, 1251, 1252 K at ks 25, 50, 75), but it finishes the whole 311 mm wall; starting it at -252 mm or later fails at every ks because of the injector-end hot spot. With the patch 7 to 15 mm and the zone 12 to 21 mm long, the finishing job is about 20 to 36 mm of a 311 mm wall, but the zone is the throat, 16 mm bore, inside a one-piece chamber: the finishing method (abrasive flow, chemical, ECM) and its reach are not assessed here.

### 2. Channel redesign with the whole hot wall as printed

Differential evolution (15 variables: channels 6 to 14, split on or off and its two positions, helix at the barrel / throat / divergent, normal width at those three, height at the barrel / throat / divergent, and where the 1.5 mm throat height starts and ends), cost = peak plus a penalty on every constraint; three passes (a first search, a seeded search, and a polish for ks 25 and 50). Best found with fuel spare at least 0, direct properties:

| | Design (9 ch., 65°) | ks 25 | ks 50 | ks 75 |
|---|---|---|---|---|
| Peak, 1-D (K) / where | 1288 / -2 mm (as printed ks 25) | **1252.5 / -2 mm** | **1277.1 / -2 mm** | **1305.7 / -2 mm** |
| Barrel peak (K) | 1277 | 1232 | 1274 | 1263 |
| Channels, split | 9, split | 7, split upstream of -30 mm only | 7, split upstream of -25 mm, again past +50 mm | 7, split upstream of -31 mm, again past +53 mm |
| Helix barrel / throat / divergent | 65 / 65 / 65 | 64.9 / 71.2 / 72.3 | 62.4 / 71.1 / 71.1 | 65.6 / 70.5 / 67.0 |
| Normal width, barrel / throat / divergent (mm) | 1.5 / 1.5 / 1.5 | 2.31 / 1.50 / 2.03 | 2.60 / 1.50 / 2.15 | 2.38 / 1.54 / 1.82 |
| Height, barrel / throat / divergent (mm) | 3.0 / 1.5 / 3.0 | 2.03 / 1.50 / 3.20 | 2.18 / 1.50 / 2.51 | 2.21 / 1.57 / 2.97 |
| Throat-height stretch (mm) | -12.3 to +3.3 | -9.0 to +0.4 | -10.4 to +0.6 | -11.2 to +4.8 |
| Jacket dp (bar) | 10.3 | 14.7 | 13.9 | 14.5 |
| Fuel spare at 87.5 bar(g) (bar) | 4.6 | 0.17 | 0.95 | 0.38 |
| Spare with the 1.5 x dp rule (bar) | -0.6 | -7.2 | -6.0 | -6.8 |
| Coolant out (K) | 517 | 520 | 524 | 529 |
| Rib min / rib max over x = -12 to +8 mm (mm) | 1.16 / 1.84 | 1.10 / 1.77 | 1.11 / 1.78 | 1.16 / 1.85 |
| Max velocity (m/s) | 21 | 27 | 27 | 25 |
| 2-D cell, channel / rib (K) | 1314 / 1317 | 1274 / 1291 | 1298 / 1318 | 1328 / 1338 |

(The design column is the design channels with ks 25 as printed; smooth it is 1244 K, jacket dp 10.1 bar, spare 4.75 bar.)

![Peak by route](img/roughness_design.png)

- **ks 25 µm: a redesign reaches the limit in 1-D with nothing to spare.** 7 channels at 71° with a 1.5 x 1.5 mm throat channel, 2.3 mm wide in the barrel to save pressure. It sits on the rib minimum (1.10 mm), the channel minimum and the feed limit (0.17 bar spare, 14.7 bar jacket dp against the design's 10.1), and still has only 2.5 K of margin. It drops the smooth-wall peak from 1244 K to 1202 K (`kscrit`). The 4.75 bar the decisions note (keep 4.8 bar in hand) holds back for the unknown printed pressure drop is all spent, and under the 1.5 x dp convention it is 7 bar short. The 2-D cell puts it at 1274 to 1291 K. I would call that a fail in practice.
- **ks 50 and 75 µm: no design inside the limits keeps the wall at 1255 K.** Best found 1277 K and 1306 K, 22 and 51 K over. The throat is already at its channel and rib minimum, so the only levers left are channel count, helix and widening the cold parts to buy pressure for the throat; those are exhausted. The searches are heuristic and not converged: ks 50 was polished once, ks 75 not at all. Their best values are upper bounds of the true optimum. The polish took 9 K off at ks 25 and 6 K off at ks 50 (first pass 1308 K at ks 50), so a few more kelvin is possible, against gaps of 22 and 51 K.
- **Keeping the 4.75 bar in hand** (spare at least 4.7 bar, first-pass search only, not polished): 1286 K at ks 25, 1323 K at ks 50, 1335 K at ks 75 (`e5_roughness_study_design_raw.csv`).
- **What a redesign is worth in roughness:** with the design channels the 1255 K line is at ks 8.3 µm (Nikuradse 5 rule) or 11 µm (Boldman 20 rule). The best ks 25 redesign moves it to 26.9 µm or 24.3 µm (`e5_roughness_study_kscrit.csv`). About three times the roughness, at the price of all the pressure margin.
- Printability of 71° is untested: the angle coupons were at 45 to 65° (printable-channels.md), and a steeper helix needs a bigger gable (the model's roof shaping reduces the floor width at the liner; included in these numbers). The coolant-side wall is 920 to 1000 K, outside the IPA property data.

### 3. Other levers, for information (decided values stay)

Only as information for Ethan; whole hot wall as printed on the design channels, thrust 2 kN, delivery pressure unchanged, `e5_roughness_study_levers*.csv`. Isp is the model's ideal sea-level value at c* efficiency 0.94 (260.3 s at the design point), not the delivered ~255 s.

| Lever | ks 25 | ks 50 | ks 75 |
|---|---|---|---|
| p_c at which the peak reaches 1255 K (bar) | 52.5 | 47.6 | 44.6 |
| Ideal Isp there (s) | 257.3 | 254.7 | 253.0 |
| O/F at which the peak reaches 1255 K | 1.425 | 1.379 | 1.353 |
| Ideal Isp there (s) | 256.7 | 254.2 | 252.7 |

For reference the peak at 60 bar falls to 1266 / 1292 / 1308 K at 55 bar and 1242 / 1268 / 1284 K at 50 bar (ks 25 / 50 / 75). The pressure route also gives the fuel back (spare 4.6 bar at 60, 10 at 55, 15 at 50) and widens the throat rib. The O/F route moves the peak to the injector-end barrel below about 1.4 and costs pressure drop (11.1 bar at 1.425, 11.7 at 1.379, 12.1 at 1.353). Channel dimensions were not re-tuned. At 35 bar and below the coolant falls under IPA's critical pressure (47.6 bar) at the injector end and goes two-phase, which the march does not model, so the sweep stops at 40 bar.

### 4. Sensitivity to the roughness model

Peak (K) by smooth criterion and skewness. Skewness enters only through the Flack-Schultz factor (1 + Sk)^1.37 on ks: 0.613 at Sk -0.3 and 1.432 at +0.3, so ks 25 / 50 / 75 become 15 / 31 / 46 and 36 / 72 / 107 µm. Rows are the routes; columns the ks at Sk 0. Direct values are in `e5_roughness_study_check.csv`; these use the table.

| Route | Criterion | Sk | ks 25 | ks 50 | ks 75 |
|---|---|---|---|---|---|
| Whole wall as printed, design channels | Nikuradse 5 | -0.3 / 0 / +0.3 | 1273 / 1288 / 1301 | 1295 / 1313 / 1327 | 1310 / 1329 / 1343 |
| | Boldman 20 | -0.3 / 0 / +0.3 | 1275 / 1292 / 1305 | 1299 / 1316 / 1328 | 1313 / 1329 / 1343 |
| Finished recipe of section 1 (patch + zone) | Nikuradse 5 | -0.3 / 0 / +0.3 | 1238 / 1244 / 1257 | 1232 / 1251 / 1267 | 1234 / 1252 / 1270 |
| | Boldman 20 | -0.3 / 0 / +0.3 | 1244 / 1248 / 1262 | 1243 / 1254 / 1267 | 1243 / 1252 / 1270 |
| Zone only, no injector patch | Nikuradse 5 | -0.3 / 0 / +0.3 | 1270 / 1278 / 1284 | 1282 / 1291 / 1297 | 1290 / 1299 / 1306 |
| | Boldman 20 | -0.3 / 0 / +0.3 | 1244 / 1248 / 1262 | 1243 / 1254 / 1298 | 1243 / 1299 / 1306 |
| Best ks 25 redesign, as printed | Nikuradse 5 | -0.3 / 0 / +0.3 | 1237 / 1253 / 1265 | 1260 / 1277 / 1291 | 1274 / 1293 / 1307 |
| | Boldman 20 | -0.3 / 0 / +0.3 | 1239 / 1256 / 1268 | 1263 / 1280 / 1292 | 1277 / 1293 / 1307 |

- **The criterion barely moves the whole-wall or the redesign results** (the throat is rough by either rule, ks+ 49 to 171) but it flips the marginal ones: the ks 25 redesign is 1253 K (pass by 2 K) with the Nikuradse rule and 1256 K (fail by 1 K) with the Boldman rule.
- **The criterion does change the finishing job.** Under the Boldman rule the barrel is hydraulically smooth at ks 25 and 50 (barrel ks+ 9.2 and 19.6, below 20), so the injector patch drops out and the throat zone alone passes at ks 25 and 50 (1248 and 1254 K, the latter with 1 K to spare). At ks 75 (barrel ks+ 30.8) the patch is still needed. Under the Nikuradse rule it is needed at all three.
- **Skewness +0.3 (ks +43 %) defeats the finishing recipes** (1257 to 1270 K; the zone ends would need to move out) and every redesign; skewness -0.3 (ks -39 %) makes the finishing recipes comfortable (1232 to 1244 K) and lets the ks 25 redesign pass with 16 to 18 K of margin. Printed-wall skewness is unmeasured, so ±0.3 is a plausible spread, not a bound.
- None of this adds uncertainty to the numbers above; the ranges show how far the conclusions move with two model choices. The model has no held-out residual for combustion gas.

### What it adds up to

- **As printed, the wall does not survive at any of the three roughnesses with the design channels** (1288, 1313, 1329 K, 33 to 74 K over).
- **No channel layout inside the print and feed limits reliably fixes it.** Only ks 25 µm comes within the limit in 1-D (1252.5 K) and only by spending all the fuel spare and the 1.5 x dp reserve, at a 2.4 K margin that flips with the smooth criterion. ks 50 and 75 µm fail by 22 and 51 K.
- **2-D check (added 2026-12-18): carry the finished zone to +20 mm.** With the zone ending at the 1-D minimum (+1, +5, +10 mm) the 2-D wall cell is over the limit just past the zone end, 1282 / 1273 / 1292 K at ks 25 / 50 / 75, where the rib is 2.3 mm wide and the 1-D march cannot see it. Ending the zone at +20 mm instead gives 2-D peaks of 1227 / 1225 / 1224 K (28 to 31 K margin) and 1-D peaks of 1242.9 / 1245.9 / 1248.7 K, now at the end of the barrel patch; jacket dp 10.2 to 10.4 bar, fuel spare 4.5 to 4.6 bar (`e5_roughness_study.py check`, rows `finish_recipe` with `zone_to_mm` 20).
- **Against Boldman's measurements, the barrel patch is not enough; finish the whole hot wall to +20 mm (added 2026-12-18).** The roughness model is held out against Boldman TN D-5887 ([model page](../models/heat-roughness.md#validation-against-boldman-1970-tn-d-5887-held-out)). Where the gas is slow (convergent, A/A* ≥ 1.34), the model gives 0.57–0.91 of the measured rough/smooth ratio: mean 0.84, and 0.77 at the stations that are not laminarisation-prone. At the throat and downstream it over-predicts.

  The finish recipe and the as-printed design were rerun with the slow-gas factor divided by those residuals (`e5_roughness_study.py band`, `data/e5/e5_roughness_study_band.csv`). Peak wall, ks 25 / 50 / 75 µm, limit 1255 K:

  | Case | Slow-gas factor scale | 1-D peak, K | 2-D peak, K |
  |---|---|---|---|
  | Throat zone (-11 to +20 mm) + barrel patch | 1.00 | 1243 / 1246 / 1249 | 1222 / 1233 / 1221 |
  | same | 1.19 (mean miss) | 1276 / 1277 / 1287 | 1253 / 1267 / 1254 |
  | same | 1.30 (stations 6–7) | 1290 / 1294 / 1310 | 1268 / 1281 / 1275 |
  | same | 1.75 (worst point) | 1362 / 1373 / 1385 | 1328 / 1359 / 1350 |
  | **Whole hot wall, injector face to +20 mm** | any of the above | 1243.5 / 1243.1 / 1242.8 | 1225 / 1224 / 1224 |
  | As printed | 1.00 / 1.19 / 1.30 / 1.75 | 1288–1329 / 1305–1342 / 1325–1363 / 1421–1491 | |

  So the two-zone recipe passes only if the model is right in the barrel, and Boldman says it under-predicts there. Finishing the whole gas side from the injector face to +20 mm takes the slow-gas error out of the answer: downstream of +20 mm the model over-predicts, so the modelled value there is the conservative one. Jacket Δp is 10.1 bar and fuel spare 4.7 bar. The finishing method has to reach a 36.7 mm bore, 254 mm long, through a 16.4 mm throat. Abrasive flow machining or chemical polishing of the whole gas path does this; a local tool does not.
- **The cheapest viable route in the model is finishing**, in two places: the throat zone (convergent from about -11 mm to +20 mm past the throat; the 1-D minimum is +1, +5 or +10 mm for ks 25, 50, 75, which fails in 2-D) and the first 7 to 15 mm of the barrel at the injector end (not needed at ks 25 and 50 if the Boldman rule is right). It leaves the pressure budget untouched, but needs a way to finish a 16 mm throat bore, and a measurement of what the hot wall actually is. Without a measured hot-wall ks it cannot be sized; the 1-D margins (6 to 12 K) do not cover an error of +40 % in ks.
- **Information only (3):** about 53, 48 and 45 bar p_c, or O/F 1.43, 1.38 and 1.35, would take the whole as-printed wall to the limit at ks 25, 50 and 75, at 3 to 8 s of ideal Isp.
- **Open:** measured hot-wall ks and skewness of a printed E5 coupon; the Boldman validation (which of the two smooth rules holds decides whether the barrel patch is needed); the 3-D wall (the 2-D check is above; the barrel patch end has 2-D margin 28 K at x = -244 mm); the injector-end hot spot in the SA ratio table (it, not the throat, sets the barrel finishing).

## Under 280 mm (proposed 2026-12-18, Ethan to confirm)

Ethan's limit is a printed part under 280 mm, to fit most LPBF printers. The design above prints 329.3 mm tall. Proposed config: `configs/e5_60bar_2kN_design_280.yaml`. Tool: `tools/e5_height_280.py`. Data: `data/e5/e5_height280_{geometry,sweep,levers,isp}.csv`, `data/e5/e5_three_fires_design_280.csv`, `data/e5/e5_three_fires_height280_*.csv`, barrel table `data/gas_side/e5_280/e5_280_design.csv`.

- **Contraction 7 instead of 5 prints at 265.0 mm**, 15.0 mm under the limit. The gas path is 246.7 mm instead of 311.0, the chamber 43.4 mm across instead of 36.7. L* stays 1.2 m. Everything else is unchanged: 60 bar, O/F 1.5, throat 16.42 mm, bell, 9 channels at 65°, 0.8 mm liner, 1.5 mm channels, 45° roofs, hot wall finished to +20 mm.
- **The wall gets cooler.** The peak falls from 1243 K at the injector end to 1198 K at the throat (2-D 1235 to 1226 K). Jacket drop 9.50 bar (was 10.15), fuel spare 5.34 bar (was 4.70). Isp is unchanged at 254.95 s with c* efficiency 0.94 (ideal 1-D 260.29 s).
- **Cone angle, bell length and area ratio are not needed.** They save 1 to 16 mm and the bell ones cost up to 3.7 s of Isp.
- **UNVALIDATED:** the barrel heat comes from CFD run on the contraction 5 chamber and is carried to the new chamber by a position rule (below). It is the one input that decides whether the injector end stays cool.

### Height budget

| Item | mm | Source |
|---|---|---|
| Cylinder | 226.1 | config, L* 1.2 m at contraction 5 |
| Convergent section (cylinder end to throat) | 28.6 | contour |
| Throat to nozzle exit | 56.4 | bell, area ratio 7.5 |
| **Gas path, injector face to exit** | **311.0** | `configs/e5_60bar_2kN_design.yaml` |
| Injector flange above the face | 8.0 | `cad/e5_picogk` flange |
| Machining stock on the flange face | 0.3 | PicoGK build |
| Sacrificial depowdering base below the exit plane | 10.0 | E4 convention, cut off by wire EDM |
| **Printed height** | **329.3** | 49.3 mm over 280 |

The 18.3 mm of base, flange and stock is read from the built option A chamber: its bounding box runs from z = -10.0 to 315.72 mm with a gas path of 307.42 mm (`cad/e5_picogk/out/E5_A_checks.json`). The ring headers (15 mm), ports and fuel transfer sit inside the gas-path length, and the inlet fitting is radial, so nothing else adds height. The injector plates are machined and bolted on, not printed. The 10 mm base is counted because it is part of the build; without it the part is 8.3 mm shorter. Build plate thickness is not counted, since printer height is measured above the plate.

Limit: a gas path of 261.7 mm gives exactly 280.0 mm. Margin chosen: at least 5 mm (about 2 %) for CAD growth of the flange, ports and stock, so the gas path must be 256.7 mm or less.

### Levers

Order as asked. Gas path saved is against the current 311.0 mm. Isp is from the 2-D flow solver with the same method on every row (`data/e5/e5_height280_isp.csv`; current design 254.94 s there).

| Lever | Change | Gas path saved | Isp change | Remark |
|---|---|---|---|---|
| 1. Contraction at L* 1.2 m | 5 to 5.5 / 6 / 6.5 / 7 / 7.5 / 8 | 20.7 / 37.8 / 52.1 / 64.4 / 74.9 / 84.0 mm | 0 (same nozzle) | Chamber 38.5 / 40.2 / 41.9 / 43.4 / 45.0 / 46.4 mm across |
| 2. Convergent half-angle | 30° to 40° | 1.3 mm at contraction 7; 45° needs contraction 7 or more (arcs overlap below) | +0.003 s | A steeper cone removes chamber volume that the barrel then has to make up at L* 1.2 m |
| 3. Bell length (l_frac, parabola) | 1.05 to 0.95 / 0.85 / 0.75 | 5.4 / 10.7 / 16.1 mm | -0.48 / -1.60 / -3.72 s | Shape loss 0.93 s rises to 1.68 / 3.10 / 5.51 s |
| 3. MOC bell (`divergent: tic`) at the same length | | 0 | +0.07 s | A length lever only through l_frac, as above |
| 4. Area ratio | 7.5 to 6.5 | 6.0 mm | -0.25 s | |

Contraction is the only lever that closes the gap alone. Without it, area ratio 6.5 and the shortest bell (l_frac 0.75) together would save 22 mm, leaving 289 mm of gas path. With contraction 6 the bell has to shorten to l_frac 0.75 (257.1 mm gas path, 275.4 mm printed, 4.6 mm to spare) at -3.72 s. That is 3.7 s of Isp for the margin that contraction 7 buys for nothing.

### Candidates

Peak wall is the 1-D march with the finished hot wall (injector face to +20 mm, as printed beyond), 30 µm silica layer, pessimistic clean-gas heat, limit 1255 K. 2-D is the planar section model (max of the 1-D peak station, the barrel peak, x = -3 mm and the 9-channel side of the split), limit 1255 K. Printed height is gas path + 18.3 mm.

| Contraction | Gas path, mm | Printed, mm | To 280, mm | Chamber dia., mm | Peak wall 1-D, K (where) | Barrel peak 1-D, K | 2-D max, K | Jacket dp, bar | Fuel spare, bar |
|---|---|---|---|---|---|---|---|---|---|
| 5 (current) | 311.0 | 329.3 | -49.3 | 36.7 | 1243 (injector end, x = -253 mm) | 1243 | 1235 | 10.15 | 4.70 |
| 5.5 | 290.3 | 308.6 | -28.6 | 38.5 | 1228 (x = -232) | 1228 | 1224 | 9.88 | 4.96 |
| 6 | 273.2 | 291.5 | -11.5 | 40.2 | 1213 (x = -215) | 1213 | 1224 | 9.76 | 5.08 |
| 6.5 | 258.9 | 277.2 | +2.8 | 41.9 | 1199 (x = -199) | 1199 | 1225 | 9.59 | 5.24 |
| **7** | **246.7** | **265.0** | **+15.0** | **43.4** | **1198 (throat)** | 1185 | **1226** | **9.50** | **5.34** |
| 7.5 | 236.2 | 254.5 | +25.5 | 45.0 | 1198 (throat) | 1173 | 1227 | 9.46 | 5.38 |
| 8 | 227.1 | 245.4 | +34.6 | 46.4 | 1198 (throat) | 1161 | 1226 | 9.42 | 5.41 |

| Contraction | Thinnest rib, mm | Rib in the 18-channel barrel, mm | Strip between channels at the split, 9 ch, mm | Shallowest roof | Delivered Isp, s (c* 0.94) | Burst margin | Shakedown ratio | Three fires, slice at the barrel peak: ductility used, hold / pess |
|---|---|---|---|---|---|---|---|---|
| 5 (current) | 1.16 | 1.33 | 3.54 | 45.0° | 254.94 | 1.29 | 0.993 | 0.351 / 0.385 (x = -250 mm, 1280 K peak) |
| 5.5 | 1.16 | 1.46 | 3.81 | 45.0° | 254.94 | 1.29 | 0.984 | not run |
| 6 | 1.16 | 1.58 | 4.06 | 45.0° | 254.94 | 1.29 | 0.978 | not run |
| 6.5 | 1.16 | 1.71 | 4.30 | 45.0° | 254.95 | 1.28 | 0.976 | 0.351 / 0.376 (x = -199 mm, 1238 K) |
| **7** | 1.16 | 1.82 | 4.54 | 45.0° | 254.95 | 1.22 | 0.977 | **0.342 / 0.358** (x = -187 mm, 1221 K) |
| 7.5 | 1.16 | 1.93 | 4.76 | 45.0° | 254.95 | 1.16 | 0.979 | 0.348 / 0.364 (x = -177 mm, 1205 K) |
| 8 | 1.16 | 2.04 | 4.98 | 45.0° | 254.95 | 1.11 | 0.983 | 0.345 / 0.348 (x = -168 mm, 1190 K) |

- **Every candidate has 9 channels at the throat and 18 in the barrel**, with the same 1.5 mm normal width and the 9-to-18 split 4.77 mm beyond the cylinder end, as in the current design (x = -29.6 mm for contraction 7, was -23.8 mm). The shallowest roof face is 45.0° at every station of every candidate; the cone slope is still 30°, so the roof angles repeat.
- **Throat three fires.** The throat is the same geometry and the same gas in every candidate. For contraction 7 the slice gives a 1294 K peak and 0.358 / 0.420 of the ductility, against 0.359 / 0.422 for the current design. Every failure mode passes. The 3-D Abaqus run covers 25 mm either side of the throat, so its 0.51 carries over; it has not been rerun.
- **Structures screen** (`analyze` with the structures block, wrought IN718): proof margin 2.20 (2.11 at contraction 8), buckling margin 15.2 (14.3 now), hot-face creep fraction 0.007 (0.011), thinnest rib safety factor 92 (91), hot-face Melan ratio 1.60 in both (the flag the current design already carries). Burst margin falls with chamber radius, 1.29 to 1.22, because hoop stress goes with radius.
- **Footprint.** The chamber is 43.4 mm across. The built option A (chamber 36.7 mm) has a footprint of 85.5 x 78.9 mm with the inlet fitting. Scaling its flange with the chamber radius gives about 92 x 86 mm for contraction 7; the PicoGK build has not been rerun, so this is an estimate. A 250 mm plate holds four such parts.

### Why 7

- Contraction 6.5 passes with 2.8 mm of height to spare, under the 5 mm margin. It also has the thermal benefit. Contraction 7 costs 1.6 mm of diameter and 0.06 of burst margin for 12.2 mm more height margin, so the extra step is cheap.
- Above 7 the height margin grows but the burst margin and the chamber size keep growing, and the wall no longer improves: the throat sets the peak from contraction 6.5 on.
- The peak wall is 1198 K, 57 K under the limit, against 12 K now. The injector end is no longer the limiting point.

### Heat carried to the larger chamber

The barrel heat of the current design is an OpenFOAM table on the contraction 5 chamber, tabulated against x / r_t. Read at the same x / r_t on a shorter barrel it skips the hot first rows at the injector (the ratio to Bartz is 1.54 at the face). `barrel_table` in the tool carries it by position instead: the injector-end rows by distance from the face, stretched by the chamber radius ratio (1.183), the last 6 r_t of barrel by distance from the cylinder end, and the JPL rows by x / r_t as before. Nothing is fitted. Run on the current chamber it gives back the current table (1242.8 K).

| Contraction 7, barrel table carried by | Barrel peak, K (1-D) | 2-D, K |
|---|---|---|
| Position, stretched by radius (used) | 1185 | 1193 |
| Position, distance in mm, no stretch | 1185 | 1193 |
| x / r_t, as the current config does | 1061 | 1066 |

The config's own rule under-reads the injector end by 124 K, which is why the new config carries its own table. The barrel heat of the CFD can be 14 % low (SA held-out comparison above):

| Barrel heat multiplier | Contraction 5, peak 1-D / 2-D max | Contraction 7, peak 1-D / 2-D max |
|---|---|---|
| 1.00 | 1243 / 1235 K | 1198 (throat) / 1226 K |
| 1.14 | 1272 / 1264 K (over) | 1221 / 1229 K |
| 1.25 | not run | 1246 / 1254 K |

Contraction 7 stays inside 1255 K up to about 1.25 times the CFD barrel heat. The current design stands about 1.06 times (12 K of margin, 207 K per unit of multiplier between the first two rows). The throat (1198 K 1-D, 1226 K 2-D) does not change with any of this.

### Channel layout

- **Ribs.** The thinnest rib is 1.16 mm (limit 0.8 mm). The barrel rib grows from 1.33 to 1.82 mm and the strip between the 9 channels at the split from 3.54 to 4.54 mm, because the same channel count wraps a larger circumference. The 2-D wall on that strip is 1112 K, against 1120 K at the split now, and the section scan from x = -34 to -3 mm peaks at the throat (1221 to 1226 K).
- **Wider barrel channels do not help.** A 2.0 mm barrel channel restores a 1.3 mm rib but slows the coolant: the barrel peak rises from 1185 K to 1220 K at contraction 7 (to 1234 K at 6.5). They are not used.
- **Split shape.** The 3-D split study ran on an 18-channel pitch about 20 % smaller than this one (wall radius at the split 20.2 mm against 16.9 mm). Keeping its angles means lengthening the 10 mm transition to about 12 mm. A 3-D rerun of the split is still to do.

### Hand calcs

Barrel length from L* (contraction 7). The chamber volume from the injector face to the throat plane is L* A_t. The pieces of the convergent contour are worked in closed form and quadrature in `handcalc` of the tool, independent of the contour builder; r_t is the one input taken from the program (it comes from thrust, p_c and c*).

| Step | Value |
|---|---|
| Throat area, π r_t² | 211.72 mm² (r_t 8.209 mm) |
| Chamber volume, L* A_t | 1.2 m x 211.72 mm² = 254,065 mm³ |
| Chamber radius, √7 r_t | 21.720 mm |
| Throat arc, R1 = 4 r_t = 32.84 mm up to the 30° cone | ends at x = -16.42 mm, r = 12.61 mm; 4,874 mm³ |
| Cone, 30° | from x = -16.42 to -30.29 mm (r 12.61 to 20.62 mm); frustum 12,266 mm³ |
| Chamber arc, r_cu = r_t = 8.21 mm, 30° | ends at the cylinder, x = -34.40 mm; 5,887 mm³ |
| Cylinder volume, 254,065 - 4,874 - 12,266 - 5,887 | 231,037 mm³ |
| Cylinder length, 231,037 / (π x 21.72²) | 155.89 mm |
| Face to throat, 155.89 + 34.40 | 190.29 mm |
| Face to exit, + 56.36 (bell, unchanged) | 246.65 mm |
| Printed height, + 10 + 8 + 0.3 | 264.95 mm |

The builder gives 155.89, 190.29 and 246.65 mm. The same sums at contraction 5 give 226.08, 254.65 and 311.01 mm, the current values. `e5_height_280.py handcalc 7` prints them.

Barrel heat flux, 5 mm from the face, hand check. Bartz scales the convective flux with (A_t / A)^0.9 at a fixed throat, so contraction 7 against 5 gives (5/7)^0.9 = 0.739. The table ratio at 5 mm is 1.476 against 1.429 (x 1.033), and the driving temperature difference, taking the recovery temperature as T0 = 2773 K (Mach below 0.2), is (2773 - 1173) / (2773 - 1232) = 1.038. The current design has 9.19 MW/m² there, 0.73 of it gas radiation (`q_rad_barrel`), so 8.46 MW/m² convective. Predicted for contraction 7: 8.46 x 0.739 x 1.033 x 1.038 = 6.70 MW/m² plus 0.77 MW/m² radiation = 7.47 MW/m². The march gives 7.85 MW/m², so the hand figure is 4.7 % low. The hot wall there is 1173 K against 1232 K.

Isp is unchanged because the nozzle from the throat on is the same contour with the same gas, so the delivered 254.94 s of the current design carries over. The 2-D solver gives 254.938 s for contraction 5 and 254.948 s for contraction 7 (0.01 s apart).

### Not checked

- CFD of the contraction 7 barrel. The table carried by position is UNVALIDATED off the contraction 5 chamber; the fast-CFD run on the new chamber replaces it. Until then the margin to read is the 1.25 times barrel heat above.
- Injector for a 43.4 mm chamber (element spacing against the wall, c* efficiency). The 0.94 c* is the same assumed input.
- PicoGK rebuild: the height of 265.0 mm and the footprint are from the built option A offsets; the generator has not been run on the new contour.
- 3-D split and 3-D three fires for the larger chamber.
- Printed IN718 properties: unchanged from the open items above.

## One channel blocked or starved

[`channel_fault`](../models/heat-survival-screens.md#h09-one-blocked-partly-blocked-or-rougher-channel): one of the 9 channels passes 10, 25 or 50 % less flow than the mean of the others (an added local loss in that channel, ideal headers). Design config, direct IPA model, 60 stations for the channel curve. `tools/e5_channel_fault.py`, `data/e5/e5_channel_fault.csv`. No inter-channel conduction, so the starved channel's temperatures are upper bounds; UNVALIDATED.

| Case | Faulty flow / nominal | Faulty peak wall K at | Faulty throat-window K | Others peak / throat-window K | Faulty coolant out K | Others out K | Channel dp bar (faulty / others) |
|---|---|---|---|---|---|---|---|
| healthy | 1.00 | 1244 at -253 mm | 1203 | 1244 / 1203 | 503 | 503 | 10.1 / 10.1 |
| flow loss 10% (K = 5.63) | 0.91 | 1246 at -253 mm | 1212 | 1244 / 1202 | 517 | 501 | 8.5 / 10.3 |
| flow loss 25% (K = 18.6) | 0.77 | 1243 at -255 mm | 1227 | 1242 / 1200 | 539 | 499 | 6.4 / 10.6 |
| flow loss 50% (K = 69.8) | 0.53 | 1435 at -255 mm | 1262 | 1240 / 1198 | 633 | 494 | 3.9 / 11.2 |

- **10 % and 25 % flow loss are survivable by the model:** the throat window of the starved channel reaches 1212 K and 1227 K (limit 1255 K), the others' throat window falls 1 to 5 K (they carry 1 to 6 % more flow). The barrel peak does not move (1242 to 1246 K) because the near-pseudo-critical IPA at the injector end is nearly insensitive to flow in this model.
- **50 % flow loss fails:** throat window 1261 K (over the limit by 6 K), barrel peak 1435 K (180 K over), coolant leaving at 633 K and its coolant-side wall at 1199 K, far outside the IPA property data (the model has no deterioration model for near-pseudo-critical heat transfer). Treat the 50 % row as "over the limit, size unreliable".
- A fully blocked channel has an uncooled wall and is not modelled. The jacket dp barely moves with a starved channel (the others' dp rises 0.2 to 1.1 bar at their higher flow), so a pressure-drop reading will not reveal a blocked channel.
- Rougher channel: `channel_fault(res, ra=[...])` runs it; not tabulated here.

## Not settled

- **Three fires** ([full result](three-fires.md)): the 2-D repeated-fire FEA passes this design with the layer on every failure mode, at both the throat and the injector end, with 7-10 fires before the metal's stretch is used up. Bare on clean gas it fails. The pass holds up to a 1330 K peak. A strain hot spot in the first 3-D Abaqus runs turned out to be a model fault (heat could not cross the sector's side faces; [explained here](../verification/abaqus-3d-sector.md)). With that fixed the 3-D steady wall peaks at 1244 K, 0.5 mm past the throat. Corrected 3-D strain runs are still to come, so three fires is supported by the 2-D analysis but not yet confirmed in 3-D. The wider downstream curve (`configs/e5_60bar_2kN_65split_90bar_r2.yaml`) runs first.
- **Coolant CFD** on this channel has not run. IPA is hot here (coolant-side wall 810 K at the throat and about 900 K at the injector end, with the layer), far outside its property data, and no source gives its cooking limit.
- **Coolant CFD on the final channel (2.3x less heat, smooth walls, coarse mesh, 2026-12-17)**, 43 mm around the throat: BSEP's hottest wall is 1098 K, the CFD's 1066 K, so BSEP is 32 K on the safe side. At the throat the CFD's coolant heat transfer is about 1.6 times BSEP's, but it leans on IPA viscosity far outside its measured range, so BSEP keeps the lower value. Pressure drop: BSEP 1.74 bar, CFD 1.85 bar. [Hand calcs](../verification/external-benchmark-checks.md), section 12.
- **Friction path:** BSEP measures the spiral length at the liner's coolant face; at mid-channel it is longer, and the CFD above has 6 % more pressure drop. On the whole jacket 6 % is about 0.6 bar of the 8.0 bar spare.
- **Roughness is the bigger unknown in pressure drop.** Over the same 43 mm BSEP gives 6.3 bar with as-printed channels against 1.7 bar smooth. A cold flow test of a printed channel settles it.
- **Split and merge losses** are not modelled, and nobody has printed or flowed this split.
- **The transient, feed, sensor and CAD work** still describes the old 65° design.
- **Zirconia coating:** no proven way to apply it inside a one-piece chamber this small ([notes](../sources/structures/zirconia-chamber-coatings.md)).
