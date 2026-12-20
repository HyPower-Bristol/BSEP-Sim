# E5 at 60 bar: the case that it works

!!! warning "Out of date, 2026-12-18"
    Written on 2026-12-12 and 2026-12-13 for the first 60 bar design (`configs/e5_60bar_2kN.yaml`, since replaced by `configs/e5_60bar_2kN_design.yaml`), with the 2024 AEL document AEDN-1665 and a Pc step-up ladder. AEL's limits are now ICD AEDN-1904 issue 2 (90 bar(g) maximum, 87.5 bar(g) at E5's IPA flow, 9 kg IPA tank). The first fire is at the design point, 60 bar and O/F 1.5, with no step-up ladder (Ethan, 17 December 2026). For whether the current design survives, read [decisions](decisions.md), [three fires](three-fires.md) and the [60 bar page](survival-60bar.md). The sections below are the 2026-12-13 argument and are kept as history. To be rewritten later.

Status: argument assembled 2026-12-12; **re-baselined 2026-12-13 to the adopted L* 1.2 m / contraction 5 chamber** (BSEP models option A's rectangular channels; the printed A-t teardrop variant is bounded at +6-7 K). The 0.80 m numbers are archived under `data/e5/lstar08/`. Every number below comes from a file in the repo; nothing is fitted. Where the evidence runs out, it says so.

**Claim.** E5 (`configs/e5_60bar_2kN_design.yaml`: 60 bar, 2 kN, LOx/IPA, O/F 1.5, 0.8 mm LPBF IN718, regen only, PDMS in the fuel to lay down a silica layer) survives its hot-fire programme without opening the liner. The programme is a first fire at the design point, 60 bar and O/F 1.5, with no Pc step-up ladder (Ethan, 17 December 2026), then short record fires (2-5 s; the 9 kg IPA tank of AEDN-1904 gives about 25 s at 60 bar, AEL ICD AEDN-1904 issue 2). The claim is not shown for the current design: [decisions](decisions.md) states that it passes if the silica layer forms or if E5's heat load is as low as R2S 2026 regen engines showed. The silica layer is taken as depositing (Ethan, 17 December). The sections below were written for the programme of 2026-12-13, which was the config `configs/e5_60bar_2kN.yaml` with 2 % PDMS and the step-up ladder.

> **New evidence, 2026-12-16: the case is weaker than this page says below.** Three results arrived after it was written. They are not yet worked through sections 1-4.
>
> - **[Gas-side CFD](../verification/gas-side-cfd.md):** for clean, fully burnt gas, the coolant rise comes out only 1.1x below Bartz, against the 2.3x carried over. BSEP's march on that gas side gives a peak wall of 1263 K (SST) to 1401 K (SA). Both are above the 1255 K end of the held tensile data and below the 1533 K solidus. The same CFD method with SA reproduces JPL's measured nozzle heat flux to a median of 1.04 (run 262) and 0.86 (run 275), so SA is the better-supported of the two.
> - **What this does to the argument:** the 2.3-3.1x measured on R2S 2026 engines must come from near-wall effects (incomplete combustion, fuel-rich gas, film, silica deposit). Those belong to their injectors and fuel batches. Carrying 2.3x over to E5 is an assumption about E5's injector and does not follow from Bartz.
> - **[Coolant CHT](../verification/coolant-cht.md):** BSEP's coolant side is pessimistic at the 2.3x wall (floor 500-660 K) and optimistic once the floor reaches 840-1190 K. The errors do not cancel if E5 runs hot.
> - **Pressure:** 60 um channel roughness takes the 65 degree jacket dP from 5.3 to 12.6 bar, and the feed margin negative on the 2024 ICD delivery.
>
> - **Correction, later on 2026-12-16:** both CFD results above are withdrawn. They ran a turbulent Prandtl number of 1.0 instead of 0.85, and the coolant CFD also created heat at the coolant wall. The clean-gas walls are probably hotter than stated, and the JPL 1.04 median hid a 1.5-2.0x over-prediction in the convergent.
>
> First-fire survival at 60 bar is therefore **not shown**. The Pc ladder remains the control, and it must start low enough for the 1400 K case.
>
> - **Superseded, 2026-12-17:** the ladder is dropped. The first fire is at the design point, 60 bar and O/F 1.5 (Ethan). Nothing measures the heat load before full heat.

**Argument in one line.** A liner opens on the first fire only if the pressure load beats the hot material, or the wall melts. On the best analogue data, E5 is far from both. What E5's heat load does put at risk is cycle life, through hot-face plasticity. Under the programme of 2026-12-13 the ladder measured which case E5 was in before 60 bar was reached. With the first fire at the design point (Ethan, 17 December) nothing measures it first.

## 1. The pressure load is small: the liner cannot burst while the wall stays inside the held data

Source: `tools/e5_survival_case.py` → `data/e5/e5_survival_case.csv`.

The only primary (pressure) load on the liner is coolant-minus-gas pressure bending the 0.8 mm skin over the 1.5 mm channel. The largest value along the jacket is **13.7 MPa**. The whole liner thickness is taken at the hot-face temperature, which is conservative.

| Case (60 bar) | Peak T_wg | Melt margin to solidus 1533 K | IN718 yield at T_wg (Haynes) | Primary SF on yield | Primary SF on UTS |
|---|---|---|---|---|---|
| Residual 3.1× | 908 K | 625 K | 970 MPa | 71 | – |
| Residual 2.3× | 1057 K | 476 K | 618 MPa | 45 | – |
| Start-up peak at 2.3× (gas scale 0.247) | 1109 K | 424 K | 392 MPa | 29 | – |
| Residual 1.5× / 1.3× | 1318 / 1418 K | 215 / 115 K | beyond the held data (ends 1255 K) | not assessed | not assessed |

The thermal stress is large: the hot face yields in compression on the first fire (yield SF 0.21 at the start-up peak, 0.36 steady, at 2.3×; Melan 1.21 / 1.06), as every regen liner does. But it is secondary. It is strain-limited, it relaxes once the material yields, and it cannot open the wall by itself. It sets the cycle life (section 4) and does not decide first-fire survival.

**Threshold.** The pressure case is supported by data while peak T_wg ≤ 1255 K, the end of the Haynes tensile table. On the L* 1.2 m chamber that needs the march to over-predict the jacket coolant rise by **about 1.8×** including the start-up overshoot (about 1.6× steady). Measured on throat heat flux instead, which is what the throat TCs will see, it is about 1.9× (1.8× steady). The steady 1033 K wall needs 2.38× (jacket) / 2.61× (throat q; about 2.9× with the 2-D FE's 44 K throat bias, carried over from the 0.80 m chamber since the throat is unchanged). On the 0.80 m chamber these were 1.95× and 2.63×. (`docs/e5/design-study.md`, `data/e5/`.)

## 2. The heat load is lower than the model says, by more than that threshold, on the closest analogue

Sources: the [verification registry](../verification/registry.md) and the blind runs.

| Evidence | What it measured | Over-prediction | Bears on E5 because |
|---|---|---|---|
| R2S 2026 LOx/IPA fires, clean (similar pressure and O/F to E5) | jacket coolant rise, blind | **2.3-3.1×** | η_c* above 0.9: close to E5's point |
| R2S 2026 N2O/IPA fire, clean | jacket coolant rise, blind | 2.6-3.1× | different propellant; same direction |
| Every fire with a measurement (68 rows) | jacket coolant rise, blind | 1.31-3.10× | **never under-predicted** |
| JPL TR 32-415 heated-air nozzle (n = 814) | local heat flux | throat median 1.93× | Bartz itself, independent of combustion |
| Aerojet LOx/ethanol calorimeter (n = 139) | local heat flux | median 1.32× (nozzle 1.38×) | ethanol is the sanctioned IPA proxy |
| BSEP E4 fires 1-4 | survived, no erosion | 2.2-7.1× | same material, same rule; the model failed it and it survived |

Per-engine blind results for other teams are not published.

**Why the clean fires, not the low cases, are the analogue:**
- **The distressed fire (1.4-1.6×)** ran at O/F 2.0 (E5 is 1.5): hotter, and oxidiser-rich at the wall. The hardware was in trouble. It is the failure-adjacent case.
- **The low-pressure fire (1.3-1.9×)** is an AlSi10Mg liner at 18.5 bar with η_c* 0.85. The bracket spans the T0 choice. It is the furthest from E5's operating point of any fire in the set.

**Why the local gas-side data alone do not carry it.** Bartz over-predicts local flux by 1.3-1.9× on the held nozzle data. That is at or just below the 1.8-1.9× threshold, so the jacket-integrated residual, which also contains η_c*, near-wall mixture and PDMS, is what carries the case. The PDMS effect is *not* added on top: the analogue fires probably already ran PDMS, so stacking it would double count.

## 3. The tools that produce these numbers are checked

| Check | Result |
|---|---|
| Wall FE vs Abaqus 2026 HF5 (university engineering desktop) | max \|ΔT\| 0.22 K, max \|ΔMises\| 0.12 %, 3 E5 stations + plate (`data/verification/wall_cell_bsep_vs_abaqus.csv`) |
| Wall FE vs MATLAB PDE Toolbox | 0.17 K, 0.51 % |
| Thermochemistry vs RPA | 0.066 % |
| Transient model vs steady march | 2.7 K (2.3×), 7.9 K (as built) |
| 2-D wall vs 1-D march | throat T_wg read 44 K low by the march. Not applied in the code; it raises the thresholds above by an estimated 0.1-0.2× |

These verify the code: that it solves its equations correctly. They do not validate the heat flux. That validation is section 2 and the ladder.

## 4. What is not shown, and how each is handled

| Gap | Consequence | Handling |
|---|---|---|
| E5's own residual is unknown until it fires | at 1.3-1.6× the wall is 1370-1470 K, beyond the held data, with 66-161 K to the solidus | **Step-up gate (2026-12-13 plan, dropped 2026-12-17: the first fire is at the design point).** The ladder (20 → 30 → 40 → 50 → 60 bar) measures the over-prediction on the jacket at each step and stops if it falls below the next row of the [gate table](design-study.md#release-hot-fire-step-up-gate). A low-residual engine is found at 20-30 bar, where its wall is 1100-1250 K |
| Jacket ΔT does not measure the throat | the gate assumes the integrated residual applies at the throat | throat wall TCs: queue item 2 |
| Cycle life | **3-D Abaqus sector** ([page](../verification/abaqus-3d-sector.md); 2.3× case, m mesh, 5 cycles, assumed start sequence): the hot face does NOT shake down. Stabilised plastic strain range at the throat plane: 0.8 % (channel centre), 1.2 % (channel wall), 1.8 % (rib), at 1200-1245 K. Residual hoop stress after cool-down is about +1.2-1.3 GPa tensile. Cumulative plastic strain at the hot-face rib edge about 1.5 mm downstream of the throat grows about 0.13 per cycle and had not levelled off by cycle 5 (ratcheting). Both depend on the ASSUMED linear kinematic hardening; no IN718 cyclic or LCF data above 760 °C are held. The hot-spot strain range is still being read off the remote run | **The life exposure is now quantified as plasticity; cycles are not yet quantified.** A ratchet of about 13 % per fire means fewer than tens of fires until the hardening-law sensitivity (perfectly plastic and kinematic bounds) is run. Plan the record attempt on the fewest fires: one or two per Pc step, and inspect the channels (borescope, CT if available) after every fire |
| Chug | Wenzel-Szuch gain sum 2.5 at ΔP/Pc 0.2: not unconditionally stable | short first burns; dead-time data are being sought (queue item 4) |
| Injector ΔP | the friction model still over-predicts held swirler Cd by +6 to +27 %; at the worst residual the IPA side needs 86-87 bar delivery (AEL 81 in the 2024 ICD AEDN-1665; AEDN-1904 gives 90 bar(g) maximum and 87.5 bar(g) at E5's flow). The cold-flow CdA floor for a non-negative margin is now 0.93 of the model (was 0.85 on 0.80 m) | cold-flow CdA calibration before hot fire, orifices finished after it (`docs/e5/cold-flow-plan.md`) |
| Fuel state at the injector | on the longer jacket the model as built delivers IPA at 541 K, above its critical temperature, so the swirl model does not apply; at 2.3× it is 402 K | the swirler is sized at the 2.3× fuel temperature: IPA ΔP 11.4-15.3 bar over 3.1-1.3×, a calibration requirement for cold flow and the first fire |
| Feed margin inside the AEL delivery (the 81 bar of the 2024 ICD; current: 4.8 bar to spare at 87.5 bar(g), [decisions](decisions.md)) | +1.85 bar with BSEP's manifold allowance, **+0.75 bar** with the predicted real-ring losses (pending CFD). A printed IPA swirler 7.4 % low on Cd consumes it | enlarge the manifold ports and ring section if the CFD confirms the loss; otherwise a few bar above the 81 bar AEL delivery of the 2024 ICD |
| Shutdown | on L* 1.2 m a 20 bar jacket hold or a 2 s fuel lag is needed at 2.3× (10 bar was enough on 0.80 m); as built the outlet is supercritical and no hold below 47.6 bar helps | 2026-12-13 plan: outlet valve holding ≥ 20 bar plus 2 s of fuel, or an N2 purge. The outlet hold is withdrawn; the open point is that the jacket must not be closed in after a fire, so vent, relief or purge ([AEL sequence](ael-sequence.md), [decisions](decisions.md#still-open)) |

## Verdict

- **First-fire survival at 60 bar.** Supported if E5's heat load is within the band of its closest analogue's clean fires (2.3-3.1×). There the liner carries the pressure with a safety factor of 29 or more, and stays 420 K or more below melting (L* 1.2 m chamber). The data-supported floor is about 1.8-1.9× (jacket / throat basis, start-up included), below every clean analogue fire.
- **Not supported** if E5 behaves like the distressed or low-pressure R2S 2026 fires (1.3-1.6×). The 2026-12-13 ladder was designed to find that case at 20-30 bar, before it mattered. With the first fire at the design point, that case would first show at full heat.
- **Life.** Finite and unquantified at 2.3×, comfortable at 3.1× (it shakes down). Plan the record attempt on a small number of fires, and inspect the channels after each one.
