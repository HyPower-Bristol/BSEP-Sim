# E5 design study (R2S 2027, AEL J1, sea-level Isp)

!!! warning "Out of date, 2026-12-17"
    The current design is on the [60 bar page](survival-60bar.md) and in the [decisions](decisions.md) (design file `configs/e5_60bar_2kN_design.yaml`). This page is the history of how it was reached, written 2026-12-12 and 2026-12-13. Everything here is dated and is not a current value. Its configs (`configs/e5_60bar_2kN.yaml`), the 80 and 95 bar(g) delivery limits of the 2024 ICD AEDN-1665, the 2 % PDMS wording, the contraction 6.17 chamber, the first bell (area ratio 9.07), the step-up ladder, the jacket-outlet restrictor and the wall temperatures are all out of date. Current: AEL's limits are ICD AEDN-1904 issue 2 (90 bar(g) maximum, 87.5 bar(g) at E5's flow, 9 kg IPA tank); L* 1.2 m, contraction 5; area ratio 7.5 with a 56.4 mm bell; the first fire is the design point, 60 bar and O/F 1.5 (Ethan, 17 December 2026); the restrictor is withdrawn.

Status as of 2026-12-12 and 2026-12-13 (history; see the box above for what has changed since): the E5 design of that date was [stage E](#stage-e-e5-at-60-bar-2-kn-in718-user-targets): 60 bar, 2 kN, IN718, regen only, no film, released through a hot-fire step-up gate. The 20 bar baseline and the 40 bar IN718 case are superseded. Every number on this page comes from a script in `tools/e5_*.py` and the CSVs under `data/e5/`. Model statuses are listed per section. A number shown without a band carries none, by the ground rules.

## Requirements and fixed inputs

| Item | Value | Source |
|---|---|---|
| Propellants, liner | LOx/IPA, LPBF IN718, regenerative cooling | user, MASTER_PLAN §1 |
| Objective | maximise delivered sea-level Isp on the AEL J1 stand | user |
| IPA delivery (2024 ICD; now 90 bar(g) maximum, 87.5 bar(g) at E5's flow, 9 kg tank, AEDN-1904 issue 2 of 16 Dec 2026) | 80 bar(g), ≤ 1.3 kg/s, 15 L usable | AEL ICD AEDN-1665 Iss 8 p4 |
| LOx delivery (2024 ICD; now 90 bar(g) maximum, AEDN-1904 issue 2) | 95 bar(g), ≤ 7.0 kg/s, 190 L | same, p4 |
| Thrust table | engines to 8 kN (6-axis cell to 30 kN) | same, p2/p6 |
| Injector ΔP/Pc | 0.20 baseline. Wenzel-Szuch says this is conditionally stable; ≥ 0.5 is unconditional | [stability](../models/stability.md) |
| η_c* | 0.94 central. Literature range for swirl-coax with liquid fuel is 0.90-0.97; UNVALIDATED for ox-centred LOx/IPA | [injector](../models/injector-swirl.md) |
| Chamber heritage (E4 CAD; E5 now has contraction 5 and L* 1.2 m) | contraction 6.17, L* 0.80 m, θ_conv 30° | `tools/e4_regen_case.py` geometry |
| Throat radii | R1 = 2.0 r_t (inside the measured Cd band), R2 = 0.382 r_t (Rao) | [discharge](../models/nozzle-discharge.md), SP-125 Fig 4-13 |
| Bell | 80 % parabola. θ_n and θ_e from SP-125 Fig 4-14, interpolated in log ε; extrapolated below ε 5 | contour page |
| Demonstrated LPBF features (E4 as-built) | liner 0.8 mm, channel 2.0 mm high, throat rib about 1.1 mm, throat width about 2.1 mm | `data/extracted/r2s/e4_cad_channels.csv` |
| IN718 allowable range | thermal-strain table ends at 1033 K; tensile table (wrought) at 1089 K | [structures](../models/structures-chamber.md) |

## Stage A: ideal sea-level performance

`tools/e5_stage_a_performance.py` uses CEA shifting equilibrium, 1-D, and picks the O/F and ε that maximise ambient Isp at 101325 Pa (the optimum is Pe = Pa).

| Pc bar | O/F_opt | ε_opt | Isp_sl ideal s | O/F within 0.5 % |
|---|---|---|---|---|
| 30 | 1.87 | 5.31 | 265.8 | 1.75-2.05 |
| 40 | 1.91 | 6.62 | 275.2 | 1.75-2.10 |
| 50 | 1.94 | 7.87 | 282.1 | 1.80-2.10 |
| 60 | 1.96 | 9.07 | 287.5 | 1.80-2.15 |
| 70 | 1.98 | 10.24 | 291.9 | 1.85-2.15 |

The IPA ΔfH spread changes Isp by 0.12 s. Delivered Isp scales with η_c* (and with nozzle losses, which are not in CEA). Each 10 bar of Pc above 30 bar is worth 2-4 % of Isp, so Pc is the main lever, as the brief says.

## Stage B: regen alone cannot hold an IN718 liner at E5 heat flux

`tools/e5_stage_b_trade.py` runs the coarse grid: IPA counterflow, IPA up-and-back, LOx counterflow and LOx up-and-back; 4 and 8 kN; 30-70 bar; liner 0.5 and 0.8 mm; 2 × 2 mm channels. Gas side is Bartz with frozen CEA transport and T0 = Tc η_c*². Inlet pressure is solved for ΔP_inj/Pc = 0.2.

- **No case is feasible.** T_wg max runs from 1360 to 2540 K, against a material-data limit of 1033 K.
- **The liner sets the limit.** The 1-D conduction drop alone exceeds the allowable. With T_wg ≤ 1033 K, an IN718 liner can conduct at most:
    - 0.5 mm: 25.7, 21.9, 17.4 MW/m² at T_wc 300, 450, 600 K;
    - 0.8 mm: 16.1, 13.7, 10.9 MW/m² at the same T_wc.

    The Bartz cold-wall throat flux at 50-70 bar is about 25-30 MW/m².
- **LOx coolant does not help** under Spencer-Rousar Eq 7. Its h_c collapses through (ρ_b/ρ_w)^-½ once the wall-side oxygen is gas-like (region IV), so T_wc runs away. That is also beyond Eq 7's 1000 K range, so these cases are a statement of infeasibility only.
- **Channel sizing alone is not enough** (`stage_b_trade_chan.csv`: IPA, 8 kN, 50 bar, 0.5 mm liner). Shrinking the channels from 2.0 × 2.0 mm to 0.8 × 0.8 mm lowers T_wg max from 1716 to 1392 K, at a jacket ΔP of 0.24 to 5.1 bar. That recovers about 320 K of the roughly 360 K still needed.

Conclusion: on the Bartz baseline, an IN718 liner at 30-70 bar needs the throat flux brought to about 12-15 MW/m². Regen geometry alone cannot do that.

## Film cooling: rejected for E5

There are two reasons, and each is enough on its own:

- **User decision (2026-12-12):** "no film cooling on E5. that kills efficiency". The two-stream-tube bound at 50 bar, ε 8 costs 3.0 s of sea-level Isp at 5 % film, 7.0 s at 10 % and 11.6 s at 15 % ([film cooling](../models/heat-film.md)).
- **Validation:** the SP-8124 film model fails the held-out CR-171714 LOx/ethanol data. It predicted a flux reduction on every platelet test where the measured flux rose 6-138 %, and it over-predicted the benefit on the EDM tests. No film credit could be claimed even if film were wanted.

The film model stays in the suite (`film` config block) as a general capability, flagged UNVALIDATED.

## Stage C: regen-only design space

`tools/e5_stage_b_trade.py` runs four grids, all IPA-cooled with no film:

| Grid | Contents |
|---|---|
| `regen_only` | 144 cases: counterflow and up-and-back; 4, 6 and 8 kN; 20-35 bar; 0.5 and 0.8 mm liner; 0.8 × 0.8, 1.0 × 1.0 and 1.0 × 1.5 mm throat channels |
| `levers` | throat curvature R1 2 → 4 r_t, 30° helical channels, O/F 1.75 |
| `design` | all levers combined |
| `c1965` | gas-side sensitivity to the published Bartz 1965 constant |

Minimum T_wg max by grid (K):

| Pc bar | 20 | 22 | 24 | 25 | 26 | 28 | 30 | 35 |
|---|---|---|---|---|---|---|---|---|
| regen_only, best of grid (up-and-back, 0.5 mm, 1.0 × 1.0) | 1037 | | | 1109 | | | 1171 | 1227 |
| levers combined (counterflow, 0.8 × 0.8, R1 4, helix 30°, O/F 1.75) | **1013** | 1043 | 1069 | | 1096 | | | |
| same with Bartz 1965 C = 0.0225 | 964 | | 1019 | | | 1069 | | |

What each lever buys:

| Lever | Effect on T_wg max | Cost |
|---|---|---|
| R1 = 4 r_t (from 2) | about −28 K | throat Cd stays in the measured band (R ≥ 2) |
| 30° helical channels | about −29 K | jacket ΔP roughly doubles (4 → 7-8 bar) |
| O/F 1.75 | about −8 K | none: Isp_sl is unchanged at 20-25 bar |
| 0.8 mm channels (from 1.0) | about −45 K | |
| 8 kN (from 4) | about −80 K | larger throat |
| Liner 0.5 mm (from 0.8) | about −110 K | undemonstrated in LPBF; E4 was 0.8 mm |

Each 5 bar of Pc costs about 70 K. Up-and-back with 0.8 mm channels choked at 8 kN; with 1.0-1.2 mm channels it matched the combined counterflow result, at a jacket ΔP of 12-13 bar.

**Result: on the models held, the material-limited Pc for a regen-only LPBF IN718 LOx/IPA chamber is about 21 bar, with T_wg = 1033 K, the end of the IN718 thermal-strain data.** If the Bartz 1965 constant is right instead of the 1957 one, the limit moves to about 25 bar (+6 s Isp). A gas-side uncertainty of that size does not reopen the 40-80 bar range the AEL feed could supply. The 1033 K limit is a data-coverage edge, not melting. But wrought yield also falls from 116 ksi at 1400 °F to 100 ksi at 1500 °F, the last tabulated point (1089 K), and no tensile data are held above that. Extending the data would buy about 3-5 bar at most.

## E5 baseline (regen only, no film): SUPERSEDED

This baseline uses a 0.5 mm liner, which violates the user's LPBF limit of 0.8 mm (2026-12-12). It is kept for its method only; see stage D.

Config: `configs/e5_baseline.yaml`; run folder: `runs/e5_baseline/`; injector: `data/e5/injector_sizing.json` (from `tools/e5_injector.py` on `data/e5/design_point.json`).

### Operating point and performance

| Item | Value |
|---|---|
| Pc / O/F / η_c* | 20.0 bar / 1.75 / 0.94 (input) |
| Thrust (SL) | 8.00 kN |
| Isp_sl, 1-D CEA × η_c* | 236.2 s |
| Isp_sl, with SP-125 divergence λ 0.990 | 233.8 s |
| ṁ total / fuel / ox | 3.454 / 1.256 / 2.198 kg/s (fuel limit 1.3 kg/s) |
| Burn time, 15 L usable IPA | 9.4 s (11.8 kg at 786 kg/m³) |

Boundary-layer drag and kinetic losses are NOT modelled in the divergence-corrected Isp.

### Geometry

| Item | Value |
|---|---|
| Throat diameter | 59.85 mm |
| Chamber radius / contraction | 74.3 mm / 6.17 |
| ε | 4.00 (Pe = Pa optimum at 20 bar) |
| Exit radius | 59.85 mm |
| L* / length | 0.80 m / 288.6 mm |
| Convergent | θ_conv 30°, r_cu 1 r_t |
| Throat radii | R1 = 4 r_t, R2 = 0.382 r_t |
| Bell | 85 % parabola, θ_n 22.3°, θ_e 14.1° (Fig 4-14 extrapolated below ε 5, flagged) |

### Cooling and wall

| Item | Value |
|---|---|
| Circuit | IPA counterflow, injector to exit |
| Channels | 100, 30° helix |
| Channel width (chamber / throat / exit) | 3.60 / 0.81 / 2.69 mm |
| Channel height | 0.8 mm |
| Rib | 1.1 mm |
| Liner | 0.5 mm (undemonstrated) |
| Jacket pressure | 63.2 bar in, 55.0 bar out (above IPA critical 47.6 bar: no boiling) |
| Jacket ΔP | 8.2 bar |
| T_b out | 431 K |
| u max | 30 m/s |
| Q | 578 kW |
| T_wg max / T_wc max / q max | 1011 K / 751 K / 13.6 MW/m² |

### Feed (AEL J1)

| Item | Value |
|---|---|
| Injector ΔP/Pc | 0.6 both circuits |
| Chug (Wenzel-Szuch) | \|A_o\| + \|B_f\| = 0.83, unconditionally stable. At 0.2 the sum is 2.5, and 0.5 sits exactly on the boundary. |
| Fuel orifice | 23 bar between jacket outlet and injector |
| Fuel interface | 63.2 bar required, 17.9 bar margin left for lines and valves |
| Ox interface | 32 bar required, 64 bar margin |

### Structures

Wrought IN718 tables (Special Metals T19/T4), UNVALIDATED for IN718 chambers:

| Item | Value |
|---|---|
| Min yield SF | 1.52 (tube 1.14, rib 52) |
| Min LCF life | 4.7e4 cycles |
| Max shakedown ratio | 0.59 |

The LPBF STDA tensile data (Li 2024) stop at 923 K, so the LPBF liner at 1011 K cannot be assessed: **no LPBF allowable above 650 °C is held**. The required SF and cycle count are user inputs and are not set.

### Injector

Ox-centred bi-swirl, LOx at 90 K and IPA at 431 K. Element count is an open choice: no atomisation or η_c* model held can rank it. **This table is the superseded 20 bar baseline** (inviscid sizing, ΔP/Pc 0.6); the E5 element table is under [Stage E](#design-point-model-as-built).

| Elements | LOx nozzle R_n mm | LOx inlet r mm (2 off) | IPA R_n mm | IPA inlet r mm (3 off) | IPA film mm | Cone half-angle LOx / IPA |
|---|---|---|---|---|---|---|
| 7 | 3.13 | 1.19 | 4.15 | 0.78 | 0.52 | 60.4° / 68.6° |
| 9 | 2.76 | 1.05 | 3.71 | 0.68 | 0.46 | 60.4° / 68.9° |
| 12 | 2.39 | 0.91 | 3.28 | 0.59 | 0.39 | 60.4° / 69.2° |

Post wall plus clearance is 0.5 mm, an input. The IPA injection state (431 K, 625 kg/m³) is outside the swirl model's cold-flow validation.

### UNVALIDATED items and what to confirm on hot fire

1. **Gas-side flux (Bartz Eq 7).** Turbulent-regime LOx/alcohol accuracy is untested. Measure jacket Q from IPA ΔT and flow at 20 bar against the predicted 578 kW. The measured/predicted ratio decides whether a higher-Pc build is justified: about 13 % below prediction is worth roughly 25 bar.
2. **IPA at T_wc 751 K.** No IPA coking or deposit data exist in the sources found; held homogeneous decomposition rates predict negligible conversion in flow (see open item 3), and the EOS is extrapolated above 600 K. Inspect the channels after each firing; consider a short first run.
3. **0.5 mm LPBF liner.** Wall thickness and channel accuracy at 0.8 mm features are not demonstrated. Do a CT scan and a proof test.
4. **η_c* 0.94.** This is an input from the swirl-coax literature (0.90-0.97). A lower η lowers T0 = Tc η² and therefore the wall temperature, but costs Isp.
5. **LPBF allowables above 923 K**, which no held source covers. The supercritical-IPA heat transfer near the wall (Dittus-Boelter, with T_wc far above the pseudo-critical temperature) is also UNVALIDATED.
6. **Nozzle.** Fig 4-14 angles are extrapolated below ε 5. Schmucker separation: not separated (p_e/p_sep 2.5).


## Stage D: routes above 40 bar (user, 2026-12-12)

User constraints: target 40-80 bar; thrust free; 1.5 × 1.5 mm channels; liner ≥ 0.8 mm; multi-pass and spirals in scope; no film.

The engine layer now supports `layout: multi_pass` (N interleaved serpentine legs) and a jacket-exit orifice (`feed.dp_orifice_fuel`, which keeps IPA supercritical). Scripts: `tools/e5_stage_d_highpc.py` (grids `passes` and `thin`) and `tools/e5_gas_ratio_requirement.py`.

**Feed bound.** Pc ≤ (delivery − jacket ΔP)/(1 + ΔP_inj/Pc). AEL delivered 81 bar of IPA and 96 bar of LOx in the 2024 ICD (AEDN-1665; AEDN-1904 now gives 90 bar(g) maximum for both). An IPA-cooled chamber is therefore capped at about 60 bar at ΔP/Pc 0.2, and at about 45 bar at 0.6, which is needed for unconditional chug stability. 80 bar needs a delivery above 100 bar.

**Coolant side.** Passes and spirals work (`stage_d_passes.csv`: 8 kN, 1.5 mm channels, 0.5 mm liner, 40-60 bar):
- 1 → 3 passes and 30° → 65° helix raise u_max from 18 to 87 m/s;
- T_wc at 40 bar falls from 1031 K to 717-744 K;
- each extra pass multiplies jacket ΔP by about 3 (3 passes at 50° need 65 bar, which the feed cannot supply).

O/F 1.5 lowers T_wg by about 60-80 K for −8 s of Isp_sl. LOx coolant (Spencer-Rousar Eq 7) is worse than IPA in every case (`stage_b_trade_high_pc.csv`).

**What limits it: conduction through the liner.** With the coolant side pushed, T_wg − T_wc ≈ q t / k_IN718. At 0.8 mm and 15-18 MW/m², k ≈ 22 W/m·K gives 550-650 K across the liner alone.

Best layout at the 0.8 mm limit: 1 pass, 65° helix, 1.5 × 1.5 mm channels, O/F 1.5, 8 kN, ΔP_inj/Pc 0.6, jacket outlet ≥ 52 bar. T_wg max (K) against the measured/Bartz-1957 gas-side flux ratio (`gas_ratio_requirement.csv`; a requirement, not a model):

| Pc bar | ratio 1.00 | 0.75 | 0.60 | 0.45 | 0.35 | Isp_sl, divergence included |
|---|---|---|---|---|---|---|
| 20 | 1120 | 1018 | 942 | 850 | 775 | 229.1 s |
| 30 | 1254 | 1144 | 1063 | 962 | 879 | 240.7 s |
| 40 | 1351 | 1238 | 1152 | 1046 | 958 | 248.0 s |

- **On Bartz 1957 at face value, no 0.8 mm IN718 liner is inside the held material data at any Pc,** E4's own 20 bar point included (1120 K). E4 nevertheless fired at 20 bar with a 0.8 mm liner, and its coolant rise was 2.2-7.1× below Bartz (ratio 0.14-0.45; decision log). That is the only held measurement for this injector family, and it is not a validation (the cause is unexplained).
- **40 bar in IN718 needs a measured ratio of about 0.44 or lower** to hold T_wg ≤ 1033 K, or about 0.6 to hold ≈ 1150 K. 1150 K is beyond the held data, where IN718's γ″ strengthening is being lost; strength and LCF data at 850-950 °C would be needed.
- **What fails is the wall temperature leaving the IN718 data:** thermal expansion ends at 1033 K and tensile at 1089 K. Where the wall is inside the data (the 0.5 mm, 20 bar case), the stress screen passes: yield SF 1.52, LCF life 4.7e4 cycles, shakedown ratio 0.59. Physically, the same liner ΔT drives both the hot-face temperature and the thermal strain (elastic EαΔT/2(1−ν) of order 1 GPa at 600 K), so a hotter wall means plastic cycling every firing and finite LCF life. Above about 1150-1200 K, IN718 also loses its precipitate strengthening.

**Routes to 40+ bar:**
1. **IN718, gated by hot fire.** Build the 1.5 mm, 65° spiral, 0.8 mm liner layout. First fire at 20 bar, measure jacket Q from IPA ΔT and flow, and step to 40 bar only if measured/predicted ≤ about 0.45. E4 suggests this is likely; the models cannot claim it.
2. **Copper-alloy liner (GRCop-42, LPBF) with an IN718/IN625 jacket.** k ≈ 300 W/m·K versus about 22 cuts the liner ΔT about 13×, to roughly 50 K at 0.8 mm, so T_wg ≈ T_wc + 50 K. This is the standard approach above 40 bar (NASA RAMPT bimetallic chambers). It needs GRCop-42 property and allowable data added to `bsep_sim/materials` before it can be analysed here; it changes the IN718 programme choice.


## Stage E: E5 at 60 bar, 2 kN, IN718 (user targets)

**User targets (2026-12-12):**
- stay IN718;
- 60 bar for the sea-level Isp record;
- about 2 kN unless higher thrust gives a big cooling advantage;
- liner ≥ 0.8 mm, 1.5 × 1.5 mm channels, no film.

**Scripts:**
- `tools/e5_60bar_design.py`, grids `pred`, `band`, `levers`, `design` and `ladder`; outputs in `data/e5/e5_60bar_*.csv`;
- `tools/e5_plot_60bar.py`.

**Files (2026-12-12; the current design file is `configs/e5_60bar_2kN_design.yaml`):** config `configs/e5_60bar_2kN.yaml`; run `runs/e5_60bar_2kN/`; injector input `data/e5/design_point_60bar.json`.

![Peak hot-wall temperature and sea-level Isp against Pc at 2 kN](img/pc_2kN.png)

### Thrust: 2 kN stands (checked against the measured residual range)

`tools/e5_60bar_design.py thrust` sweeps 60 bar, O/F 1.5:
- thrust 1.5-8 kN;
- six channel layouts: 1 pass at 30, 45, 55 and 65° helix, and 2 passes at 40 and 50°;
- each run across the gas-side scale.

For each thrust it keeps the feed-feasible layout that needs the least over-prediction (`e5_60bar_thrust_summary.csv`; all layouts in `e5_60bar_thrust_layouts.csv`). The fuel margins in the table are the march values, before the 0.57 bar manifold loss, which was not recomputed per layout. **This sweep is on the 0.80 m L* / CR 6.17 chamber and was not re-run on L* 1.2 m / CR 5** (`data/e5/lstar08/`).

| Thrust | Best layout | Channels | Fuel margin bar | T_wg as built | T_wg at 2.3× | T_wg at 3.1× | Over-prediction needed for ≤ 1033 K |
|---|---|---|---|---|---|---|---|
| 1.5 kN | 2 pass, 50° | 12 | 3.2 | 1657 K | 1111 K | 958 K | 2.67× |
| **2 kN** | **1 pass, 65°** | **9** | **5.1** | **1626 K** | **1103 K** | **955 K** | **2.63×** |
| 2 kN | 2 pass, 50° | 14 | 1.1 | 1628 K | 1091 K | 941 K | 2.56× |
| 3 kN | 1 pass, 65° | 11 | 2.7 | 1585 K | 1072 K | 928 K | 2.48× |
| 4 kN | 1 pass, 55° | 17 | 5.0 | 1598 K | 1081 K | 936 K | 2.52× |
| 6 kN | 1 pass, 55° | 20 | 2.0 | 1556 K | 1049 K | 908 K | 2.37× |
| 8 kN | 1 pass, 45° | 29 | 3.5 | 1550 K | 1043 K | 904 K | 2.35× |

**Result:**
- Going from 2 kN to 8 kN lowers the over-prediction E5 needs from 2.63× to 2.35×, and the wall at the 2.3× residual case by 60 K. Thrust helps a little at every step but nowhere decisively.
- 3 kN gets about half of that gain (2.48×) for 50 % more propellant per second.
- By the user's rule (2 kN unless higher thrust gives a big cooling advantage), 2 kN stands.
- **Rejected alternative:** 2 kN 2-pass needs 2.56× but leaves 1.1 bar of fuel margin for all lines and valves.
- **Not modelled:** size effects on delivered Isp, which tend to favour larger engines. Boundary-layer loss is larger at a 16 mm throat, and η_c* from 3-6 injector elements is uncertain; no held model ranks either. AEL thrust-measurement accuracy is redacted in the ICD, so whether a 2 kN Isp claim carries a larger relative error than an 8 kN one cannot be judged.

### Design point (model as built)

Design point of 2026-12-13 (first bell, area ratio 9.07; current design: area ratio 7.5, 56.4 mm bell, 254.9 s, in [decisions](decisions.md)).

| Item | Value |
|---|---|
| Pc / O/F / η_c* | 60 bar / 1.5 / 0.94 (input) |
| Thrust (SL) / Isp_sl 1-D × η / with divergence λ 0.990 | 2.00 kN / 260.0 s / 257.3 s |
| ṁ total / fuel / ox | 0.784 / 0.314 / 0.471 kg/s |
| Throat Ø / chamber Ø (contraction 5.0) / exit Ø (ε 9.07) / length (L* 1.20 m) | 16.43 / 36.73 / 49.47 / 307.4 mm |
| Channels | 9 starts, 65° helix, 1.5 mm normal width (3.55 mm circumferential), 1.5 mm tall at the throat rising to 3.0 mm, 1.1 mm normal rib |
| Liner | LPBF IN718, 0.8 mm |
| Jacket (IPA counterflow, single pass) | 78.6 → 72.0 bar (ΔP 6.6 bar), T_out 541 K as built (402 K at the 2.3× residual), Q 317 kW, u max 31.6 m/s |
| Feed margin, fuel / ox | **1.85** / 24.0 bar left for lines and valves. Fuel: 2.42 bar from the march less 0.57 bar of BSEP manifold entry/exit loss. With the BSEP prediction for the real A-t rings plus plumbing (1.67 bar, **pending CFD**, may double-count the 30 mm channel stubs) it is **0.75** bar (`e5_feed_budget.csv`). |
| Injector ΔP/Pc | 0.2 |
| Chug (Wenzel-Szuch) | gain sum 2.50: **not** unconditionally stable (a function of ΔP/Pc; the 0.6 / Pc ≤ 45 bar line was worked out on the 0.80 m jacket and is not recomputed). |
| Nozzle | not separated (p_e/p_sep 2.6) |
| T_wg max / T_wc max / q max | **1626 K** / 1066 K / 24.0 MW/m² |

Injector, ox-centred bi-swirl, **re-sized for 12 bar on the friction model at the 2.3× fuel temperature (402 K, not the as-built 541 K: see below)** (`tools/e5_injector_resize.py`, `data/e5/e5_injector_resize.csv`; first sizing `tools/e5_injector.py` on `design_point_60bar.json` used the inviscid model and gave 17.1 bar LOx and 19.5 bar IPA at design flow, see open item 6). Lengths are ×1.092 (LOx) and ×1.130-1.135 (IPA) on the first sizing at every element count:

| Elements | LOx R_n mm | LOx inlet r mm (2 off) | LOx CdA mm² | IPA R_n mm | IPA inlet r mm (3 off) | IPA CdA mm² | IPA film mm | Exit full angle LOx / IPA |
|---|---|---|---|---|---|---|---|---|
| 3 | 2.41 | 0.91 | 2.98 | 3.50 | 0.66 | 2.59 | 0.44 | 89° / 111° |
| 4 | 2.09 | 0.79 | 2.23 | 3.11 | 0.57 | 1.94 | 0.38 | 89° / 112° |
| 6 | 1.70 | 0.65 | 1.49 | 2.65 | 0.46 | 1.29 | 0.31 | 89° / 114° |

Element count is not chosen; 4 is the working case in the text. Angles are the Yoon & Ahn exit angle (open item 8). Post wall plus clearance is 0.5 mm (an input); at 4 elements the IPA air core clears the LOx post by 0.14 mm. CdA is the friction-model value, to be replaced by the cold-flow measurement ([cold-flow plan](cold-flow-plan.md)).

**Fuel inlet temperature and the swirler (2026-12-13).** The first sizing (and the old design point) took the as-built jacket outlet, 541 K at about 72 bar, which is above IPA's critical temperature (508 K): a supercritical fluid at 245 kg/m³, far from the incompressible swirl model. The design basis is the residual band, where the fuel arrives at 373-486 K (`tools/e5_injector_fuel_temp.py`, `data/e5/e5_injector_fuel_temp.csv`; density from the BSEP IPA EOS, viscosity PC-SAFT entropy scaling, UNVALIDATED above 403 K). The swirler above is sized at the 2.3× point (402 K, 681 kg/m³), and its ΔP across the band at design flow is:

| Residual | Fuel inlet T | ρ kg/m³ | IPA swirler ΔP bar (ΔP/Pc) |
|---|---|---|---|
| 3.1× | 373 K | 716 | 11.4 (0.19) |
| **2.3× (sizing)** | 402 K | 681 | **12.0 (0.20)** |
| 1.5× | 459 K | 591 | 13.8 (0.23), viscosity extrapolated |
| 1.3× | 486 K | 534 | 15.3 (0.26), viscosity extrapolated |
| as built | 541 K | 245 | not computable (supercritical, outside the model's Reynolds range); about 33 bar by density scaling at constant Cd |

The same swirler sized at 541 K (the original table: CdA 3.23 mm² at 4 elements, 1.67 times the CdA above) would pass design flow at only **4.3 bar (ΔP/Pc 0.07)** if the fuel arrives at 402 K, which is a chug risk on its own. The ΔP spread across the band, 11.4-15.3 bar for the 3.1× to 1.3× residuals (plus the Cd residual of open item 6), is a **cold-flow and hot-fire calibration requirement**: the measured fuel inlet temperature and ΔP on the first fire fix which residual applies to the injector as well as to the wall.

**As built, the model melts this liner.** 1626 K is above the IN718 solidus (1533 K).

**No lever inside the user's limits closes it** (`e5_60bar_pred.csv`, `e5_60bar_levers.csv`, T_wg max as built):
- O/F 1.2: 1419 K, for −18 s of Isp. 239.0 s is below the 245.8 s previously claimed as the collegiate sea-level record.
- Liner 0.6 or 0.5 mm, below the limit: 1564 or 1526 K.
- Fewer bar: even 20 bar at 2 kN is 1250 K.

So **no 0.8 mm IN718 regen-only design at any Pc meets the rule "survive the unmodified march"** (blind runs). E4 did not meet it either, and survived.

### What the 2026 fires say this engine would do

The blind runs measured how far the march over-predicts real jacket coolant rise: 2.3-3.1× on the cleanest R2S 2026 fires, and 1.3-1.6× on the others (one with an oxidiser-rich O/F and a hardware abort, one at low pressure and low c* efficiency). Per-fire values are not published.

**Method** (`e5_60bar_residual.csv`): for each Pc a gas-side scale is found that lowers the predicted E5 coolant rise by the same factor, matching the residual in the quantity it was measured in, and the wall is read at that scale.

**Caveats:**
- A uniform scale along the wall is assumed. CR-171714 shows Bartz over-predicting more away from the throat, so these throat temperatures are optimistic.
- This is a residual span and is neither a prediction nor a correction.

T_wg max (K), 2 kN, O/F 1.5:

| Pc bar | as built | 1.3× (low case) | 1.5× (distressed case) | 2.3× | 3.1× | over-prediction needed for ≤ 1033 K | Isp_sl s |
|---|---|---|---|---|---|---|---|
| 20 | no steady solution | | | | | | 229.1 |
| 30 | no steady solution | | | | | | 240.7 |
| 40 | 1476 | 1226 | 1140 | 921 | 795 | 1.84× | 248.0 |
| 50 | 1545 | 1312 | 1221 | 989 | 854 | 2.11× | 253.3 |
| 60 | 1612 | 1389 | 1296 | 1051 | 908 | 2.38× | 257.3 |

L* 1.2 m / CR 5 chamber (60 bar row: 1626 K as built in the 150-station design run; this grid is 50 stations and reads about 14 K lower). At 20 and 30 bar the longer jacket has no steady solution without the outlet hold orifice: the jacket outlet sits at about 24-36 bar, below IPA's critical pressure, and the model reports pressure collapse / flow choking in the near-critical region (`e5_60bar_pred.csv` errors). The ladder below holds the outlet at 52 bar and does solve. On the 0.80 m chamber the over-prediction needed was 2.63×.

**Reading:**
- **The closest analogue** is a LOx/IPA R2S 2026 fire at at similar pressure and O/F to E5 with η_c* above 0.9.
- **If E5 matches the cleanest R2S 2026 fires:** at 2.3-3.1× the 60 bar wall sits at 908-1051 K, inside the IN718 data (the held tensile range ends at 1255 K).
- **If E5 matches the distressed or low-pressure fires:** at 1.3-1.5× it is 1296-1389 K. That is the γ″-dissolution range, and 60 bar would not be survivable.
- **Interpretation:** 60 bar in IN718 is plausible but unproven. It depends on E5's real heat flux being at the low end of what was measured.
- **PDMS:** the reference engines' design documents specify about 2% PDMS in some cases (per-fire use not recorded), and PDMS lowers coolant heating, so the residual may include its effect. E5 should run 2% PDMS to be comparable (the 2026-12-12 view; the current treatment, a 30 µm silica layer taken as depositing, is in [decisions](decisions.md#first-fire)). PDMS is not film: the previously claimed record engine's Isp went up with it.
- **The record:** the claimed collegiate sea-level Isp of 245.8 s (49 bar) is the bar. At η_c* 0.94, E5 passes it from about 40 bar at O/F 1.5 (248.0 s), and at 60 bar by 11.5 s. η_c* 0.90-0.97 moves Isp by roughly ±4 %.

### IN718 above 1033 K (Haynes H-3055D, wrought)

**New data** ([source note](../sources/structures/in718-high-temperature.md)): the held IN718 data now extend past the old 1033 K edge:
- tensile to 1255 K (`wrought_Haynes_plate`);
- expansion to 1173 K;
- conductivity to 1273 K (liner `IN718_wrought_Haynes`).

**Re-screen:** the 60 bar hardware was re-run with these conditions across the residual band (`tools/e5_60bar_design.py haynes`; `e5_60bar_haynes.csv` and `e5_60bar_haynes_residual.csv`). Wrought vendor-typical properties, no RA, so LCF is not assessed:

The structures screen includes the closeout-restraint membrane (1.0 mm closeout assumed; see the 2-D check below). The hot-face Melan ratio is the elastic stress range over Sy(T_wg) + Sy(start); above 1 the hot face cycles plastically.

| Pc bar | Over-prediction | T_wg max | T_wc max | Min yield SF (hot face) | Hot-face Melan ratio | CR-165585 shakedown ratio |
|---|---|---|---|---|---|---|
| 60 | 3.1× | 908 K | 631 K | 0.68 | 0.67 | 0.53 |
| 60 | 2.3× | 1057 K | 718 K | 0.36 | **1.06** | 0.68 |
| 60 | 1.5× and 1.3× | 1318-1418 K | 866-922 K | past the end of the tensile data | - | - |
| 50 | 3.1× / 2.3× | 856 / 994 K | | 0.78 / 0.50 | 0.59 / 0.86 | 0.49 / 0.62 |
| 40 | 3.1× / 2.3× | 820 / 953 K | | 0.85 / 0.61 | 0.55 / 0.74 | 0.47 / 0.59 |

L* 1.2 m / CR 5 chamber (the 0.80 m table had Melan 1.24 at 60 bar and 2.3×, 1.10 at 50 bar). Haynes closures read the 60 bar as-built wall at 1672 K (as-built tensile data end at 1255 K, so no stress is reported there).

**Reading:**
- **First fire:** the hot face yields in compression on the first fire at every case (SF < 1). That is normal for a regen liner; the open question is whether it then shakes down.
- **Shakedown:**
  - At 3.1× it shakes down at all Pc.
  - At 2.3× it does at 40 and 50 bar (0.74, 0.86) and only marginally not at 60 bar (1.06), where the throat would cycle plastically.
  - The 2-D FE (0.80 m chamber, same throat geometry), with its hotter throat (+44 K), gave 1.51 against the 1.24 of the screen at 60 bar and 2.3×; scaled the same way the screen's 1.06 is still optimistic, and the 2-D check has not been re-run on L* 1.2 m.
- **Effect on the gate:** for hot-face shakedown, 60 bar needs roughly the same over-prediction as the 1033 K wall limit, about 2.3×.
- **Physical edge:** the yield of wrought IN718 collapses from 723 MPa at 1033 K to 236 MPa at 1144 K. Hot-wall temperatures above about 1100 K are not a design region for IN718 whatever the stress model says.
- **LPBF:** one HIP+HT condition (Sufiiarov 2022) has UTS 938 MPa at 700 °C (4 % below Haynes) and 101 MPa at 1000 °C. Nothing is held between 700 and 1000 °C.
- **Still missing:** LCF and creep above 760 °C, and any LPBF expansion or conductivity above 760 °C.

### Release: hot-fire step-up gate

Superseded 2026-12-17: the ladder, its gate and the removable fuel orifice described below were dropped. The first fire is the design point, 60 bar and O/F 1.5 (Ethan), and the jacket-outlet restrictor is withdrawn ([decisions](decisions.md#looked-at-and-not-chosen)). The section is kept as the 2026-12-13 plan.

The same hardware was to be fired up a Pc ladder (`e5_60bar_ladder.csv`). A removable fuel orifice holds the jacket outlet ≥ 52 bar so the IPA stays supercritical, and the injector ΔP scales with flow². The metric is the jacket coolant rise, from the stand IPA inlet TC to an IPA manifold TC, with the M730 flow.

| Step Pc bar | thrust N | fuel orifice bar | injector ΔP/Pc | coolant rise predicted (K) | max measured rise for T_wg ≤ 1033 K (K) | over-prediction needed |
|---|---|---|---|---|---|---|
| 20 | 557 | 30.7 | 0.07 | 339 | 194 | 1.75× |
| 30 | 904 | 19.0 | 0.10 | 291 | 156 | 1.86× |
| 40 | 1269 | 6.7 | 0.13 | 260 | 132 | 1.97× |
| 50 | 1635 | 0 | 0.17 | 247 | 116 | 2.13× |
| 60 | 2000 | 0 | 0.20 | 248 | 103 | 2.40× |

(L* 1.2 m / CR 5 chamber, re-run 2026-12-13. The longer jacket picks up more heat than the 0.80 m one: predicted rise 248 K at 60 bar against 182 K, so the same wall limit now corresponds to a higher allowed rise, 103 K against 69 K, and a smaller over-prediction, 2.40× against 2.63×.)

**Gate (restated 2026-12-12).** E5 is not validated: survival rests on the model over-predicting the heat flux by at least 2.4× on the integrated jacket and 2.6× at the throat (about 2.9× at the throat with the 2-D throat bias below), and only this ladder can show it. So the gate is the validation, and each step is gated on three things, all of which must pass before the next Pc:

1. **Jacket rise (integrated).** The measured rise over the row's "max measured rise" (table above) means the over-prediction needed for the next row is not shown. This is unchanged and still needed, because it constrains the whole jacket, but it does not see the throat.
2. **Throat wall (local).** The inferred throat T_wg must be ≤ 1033 K at the next step's Pc. T_wg is not measured; it is inferred from the throat back-face TC ([throat instrumentation](throat-instrumentation.md): TC in a radial hole through the rib, tip at the liner back face, 0.80 mm from the hot wall) with the model map, `tools/e5_gate_inference.py`. Read the plateau at 1.5-3 s (after the start-up overshoot). The TC reading at the gate limit, steady march, 1-D:

| Step Pc bar | throat back-face TC at the limit, T_wg 1033 K (K) | with the 44 K 2-D throat bias (K) | throat q at the limit (MW/m²) | as built (MW/m²) | q over-prediction needed |
|---|---|---|---|---|---|
| 20 | 805 | 775 | 6.65 | 12.15 | 1.83× |
| 30 | 772 | 743 | 7.46 | 15.68 | 2.10× |
| 40 | 747 | 719 | 8.11 | 18.66 | 2.30× |
| 50 | 726 | 699 | 8.63 | 21.26 | 2.46× |
| 60 | 709 | 682 | 9.03 | 23.60 | 2.61× |

(`data/e5/e5_gate_thresholds.csv`.) To pass to step n+1, take the back-face TC reading at step n, carry it to the next Pc with the model map (re-run `e5_gate_inference.py` at that Pc), and require it to lie under that row's value; the bias column is the safer choice. The 2.3× (jacket) working case at 60 bar reads 729 K against 682-709 K allowed: it fails the 60 bar row, as the 2.6× throat requirement says (the throat q ratio of the 2.3× jacket case is 2.5×). The inference carries the coolant-h_c uncertainty: the map is built at h_c as held; if h_c is really ×0.7 or ×1.3 the inferred T_wg is off by +109 K (h_c ×0.7) and at least −39 K (h_c ×1.3; the map's lowest gas scale, 0.2, clips this one, so the true error is larger) at 0.80 mm depth in the 2.3× case (+44 / −28 K from a 0.48 mm tip, which needs a partial-liner hole; input sweep, `e5_gate_inference.csv`). So do not step up on a TC reading within about 70 K of the limit; use the jacket rise (calorimetric, h_c-independent) to fix the integrated h_c and the TC for the local value.

3. **Start-up structure.** The inferred over-prediction must also keep the start-up yield safety factor and Melan ratio no worse than the 2.3× case. The start-up screen (`tools/e5_startup_stress.py` through `tools/e5_gate_startup.py`; assumed AEL start, 60 bar sequence, `data/e5/e5_gate_startup.csv`) gives, at the worst time (0.8-0.9 s):

| gas scale (throat q over-prediction) | peak T_wg (K) | min yield SF | max Melan ratio |
|---|---|---|---|
| 0.162 (3.4×; 3.1× on the jacket) | 947 | 0.611 | 0.72 |
| **0.247 (2.5×; this is the 2.3× jacket case, the one to be no worse than)** | 1109 | 0.208 | 1.21 |
| 0.350 (1.95×) | 1253 | 0.031 | 1.85 |
| 0.464 (1.5× jacket) | stress screen refuses: T above the held range (1255 K) | | |
| 1.0 (as built) | not assessable, same reason | | |

So a throat over-prediction below about 2.5× (the 2.3× jacket case) is a start-up question as well as a wall-temperature question: it fails the start-up screen first, and from 0.46 up the held IN718 data run out. The SF of 0.21 means the 2.3× case itself yields at start-up; the criterion is "no worse than this" and does not mean "acceptable". The elastic screen is non-conservative at the hot face by a factor of 3-4 (2-D FE, next section), so the 2.3× case is a reference for relative start-up severity only and is not a safe reference for life. Only the 60 bar configuration was run; the lower steps have lower start-up temperatures and were not run.
- Reading the three together: a step passes only if the jacket rise, the inferred throat T_wg and the inferred start-up severity (equivalent over-prediction ≥ the 2.3× jacket case, gas scale ≤ 0.247, at 60 bar) all agree. If they disagree (e.g. the jacket says 2.8× and the throat TC says 1.8×), the throat TC governs and the integrated residual does not apply at the throat.
- From the first 20 bar fire alone, a measured rise of ≤ 141 K projects to 60 bar, ≤ 172 K to 40 bar, and ≤ 194 K keeps the 20 bar fire itself inside the data.
- This assumes the over-prediction does not shrink with Pc. The distressed R2S 2026 fire says it can, so every step is re-gated.
- No PDMS credit is stacked on the residual: the R2S 2026 reference fires probably already ran PDMS (some design documents say so; per-fire state not recorded), so the residual band already contains it.
- Numbers above are the L* 1.2 m / CR 5 re-run (`tools/e5_gate_inference.py`, `tools/e5_gate_startup.py`, `tools/e5_tc_throat.py`, 2026-12-13). The 44 K 2-D throat bias is carried over from the 0.80 m FE check (the throat section is unchanged; the FE has not been re-run on this chamber). The throat TC station is the peak-flux station x = −1.7 mm; positions measured from the throat are unchanged.

**Ladder risks:**
- **Chug at low Pc:** injector ΔP/Pc is 0.07-0.13 on the lower steps (chug conditional). Swap the injector orifice plates for the low-Pc steps, or accept the risk with a short first burn.
- **Fuel-rich wall:** the ladder is fixed at O/F 1.5.

### Wall-model bias (2-D check)

A 2-D finite-element conduction check of the channel cell ([verification](../verification/wall-2d-conduction.md)) shows the march's 1-D liner and fin model reading the peak hot wall low:
- **Throat:** 44 K low at the E5 throat (1148 vs 1105 K at the 2.3× residual). About 16 K of that is the planar cut.
- **Wide ribs:** about 100 K low under the wide chamber and exit ribs, which do not govern.

The throat bias raises the throat over-prediction E5 needs for T_wg ≤ 1033 K from 2.61× to roughly 2.9× (L* 1.2 m; it was 2.63× to 2.8× on the 0.80 m chamber). This is an estimate and is not applied in the code; the 44 K is from the 0.80 m FE check and carried over (throat geometry unchanged).

**Stress:** the 2-D thermo-elastic check shows the elastic stress screen non-conservative at the hot face by a factor of 3-4, because the cool closeout restrains the liner's mean expansion.
- **At 2.3×:** throat hot face 2105 MPa elastic against the screen's 614 MPa. The FE Melan ratio is 1.51 (no shakedown) and the yield SF 0.11.
- **At 3.1×:** Melan ratio 0.81 (the wall shakes down).
- **Status:** the screen now includes this restraint term (the Haynes table above uses it). Where shakedown fails, throat life needs an LCF assessment, and IN718 has no held LCF data above 760 °C.

### Manifolds

A 1-D ring-header network model ([manifold distribution](../verification/manifold-distribution.md)) puts every channel within 1.5 % of mean flow, even with headers half the total channel area. The starved channel is at most 1.2 K hotter. Recommendation: headers of at least the total channel area (≥ 6.4 mm square), 1 port each.

The channel entry and exit losses, which the march does not include, add 0.57 bar (`e5_manifold_sweep.csv`: 0.568-0.571 bar for every header at least the total channel area). On the L* 1.2 m chamber that lowers the fuel-feed margin from 2.42 to 1.85 bar (it was 5.1 to 4.5 bar on the 0.80 m chamber), and 1.85 bar is the figure used in the feed margins below (`tools/e5_feed_budget.py`, `data/e5/e5_feed_budget.csv`). **Manifold CFD (fine mesh, 1.18 M cells, final; [results](../verification/manifold-cfd-results.md)):** the flow split agrees with this network to about 1 point (every channel within 1.6 % of mean), but the port-to-outlet pressure loss is 13.5-14.9 % above the 1-D network: about 0.4 bar from the port jet and 90° turn (not modelled here) and about 0.3 bar in the stubs (still moving with the mesh). The 0.57 bar entry/exit loss is therefore probably low by a similar share plus the port-turn loss, and the fuel margin falls by roughly 0.1-0.2 bar from that estimate alone. This is an estimate from the CFD gap; nothing was recomputed. **Real A-t rings (2026-12-13, pending CFD):** the BSEP prediction for the printed rings, written before any CFD number (`data/verification/manifold_real/bsep_predictions_At_rev1c.csv`), is 1.67 bar for the inlet and head ring networks with 30 mm channel stubs (0.74 + 0.27 bar) plus the plumbing rows (0.43 + 0.23 bar, lengths ASSUMED), which would take the fuel margin to **0.75 bar**. It may count the 30 mm stubs twice, since the march also carries that channel length. Both rows are in `e5_feed_budget.csv`; the 1.85 bar row keeps BSEP's 0.57 bar as instructed.

### Start-up and shutdown (transient)

The steady design point is not the worst case. The transient model (see [transient regen](../models/transient-regen.md)) was verified against the steady march to within 3.4 K (L* 1.2 m chamber; 2.7 K on the 0.80 m one). It was driven by an assumed AEL start/stop sequence scaled to E5. All numbers below are the L* 1.2 m / CR 5 chamber at gas scale 0.247 (the 2.3× jacket case; 0.271 on the 0.80 m chamber).

**Start-up.** The LOx lead and the fuel-flow lag raise O/F by 10-30 % while coolant flow is 80-96 % of nominal. That lifts the hot-wall peak above steady by 46 K in the 2.3× case (1109 against 1063 K, at 0.9 s) and by 113 K as built (1726 against 1613 K). The closeout lag adds 10-16 % to the liner-closeout mismatch. The start-up stress screen (`tools/e5_startup_stress.py`, `data/e5/e5_startup_stress.csv`) applies the station screen at each output time, with the transient closeout node in the mismatch membrane.

| 2.3× case, worst station x = −2.4 mm | At 0.9 s (start-up peak) | After 1.5 s (quasi-steady, same grid) |
|---|---|---|
| Minimum yield SF | 0.21 | 0.33 |
| Hot-face Melan ratio | 1.21 | 1.01 |

The steady 150-station screen gives SF 0.36 and Melan 1.06 (60 bar, 2.3×). So start-up cuts the yield SF by about 40 % and lifts Melan by about 14 % for about 1 s on every fire (on the 0.80 m chamber: halved, +23 %). It is a further penalty on an already plastic hot face and no new failure mode, but the life assessment (once an LCF method for IN718 above 760 °C is held) must use the start-up cycle.

**Steady state.** The hot wall is within 5 % of steady by 0.5 s. The coolant outlet takes about 2-4 s. Every burn longer than about 4 s reaches thermal steady state for the jacket. 5 s R2S 2026 fires did at the outlet thermocouple, while the channel thermocouples were still rising, which says the thick structure had not. E5's longest burn on the 15 L IPA tank is about 37 s at 0.314 kg/s, well past this; short step-up fires of 2-3 s do not reach jacket steady state.

**Shutdown.** With no fuel lag, the stagnant IPA in the jacket boils about 1.2 s after cut-off (2.3× case; 0.4 s as built). A fuel lag of at least 2 s at full flow prevents bulk boiling at the 2.3× case; 0.5-1 s only delays it (to 2.7 and 7.7 s); a jacket hold of 20 bar also prevents it, 10 bar delays it to 7.7 s. As built, no lag or hold up to 40 bar prevents it (bulk leaves above the critical temperature). An N₂ purge is the alternative. This needs a sequence decision with AEL.

**Blind transient.** Over-prediction is about 1.2-1.9×, the same sign and range as the steady residual. The predicted outlet leads the thermocouple by a few tenths of a second, the expected direction for an unmodelled sensor and manifold lag. That timing is not a validation.

### Release package

| File | Content |
|---|---|
| `configs/e5_60bar_2kN.yaml` | engine definition of 2026-12-13 (the current design is `configs/e5_60bar_2kN_design.yaml`) (load in the UI or `bsep run`): L* 1.2 m, CR 5 (regenerated by `tools/e5_60bar_design.py design`; the 0.80 m / CR 6.17 version is `configs/e5_60bar_2kN_lstar08.yaml`, its run `runs/e5_60bar_2kN_lstar08/` and outputs `data/e5/lstar08/`) |
| `runs/e5_60bar_2kN/contour.csv` | hot-wall contour x, r (m), 1795 points, injector face to exit (identical to `runs/e5_picogk_A`, the PicoGK input; the A-t teardrop channels are a print variant, +6-7 K over the rectangle by the BSEP bound, not modelled) |
| `runs/e5_60bar_2kN/channels.csv` | CAD table per contour point: liner, channel floor and top radius, height, circumferential and normal width, normal rib, pitch, helix |
| `runs/e5_60bar_2kN/stations.csv` | march output: q, T_wg, T_wc, T_b, p, velocity, h_c along the jacket |
| `data/e5/design_point_60bar.json` | injector sizing input |
| `data/e5/e5_injector_resize.csv` | re-sized swirler geometry at 3, 4 and 6 elements (12 bar, friction model); element table above |
| `data/e5/e5_feed_budget.csv` | fuel and LOx feed margins with the manifold loss, Cd-residual cases and route (b) |
| `data/e5/e5_ael_sequence.csv` | start, cut-off and jacket-hold numbers behind [the AEL sequence note](ael-sequence.md) |
| `data/e5/e5_60bar_ladder.csv` | step-up gate table |

Channel section at three stations (`channels.csv`):

| Station | Hot-wall r | Liner | Channel h | Width normal / circ | Rib normal | Helix |
|---|---|---|---|---|---|---|
| chamber (x = −254.7 mm) | 18.37 mm | 0.8 mm | 3.0 mm | 1.5 / 3.55 mm | 4.16 mm | 65° |
| throat (x = 0) | 8.21 mm | 0.8 mm | 1.5 mm | 1.5 / 3.55 mm | 1.16 mm | 65° |
| exit (x = 52.8 mm) | 24.74 mm | 0.8 mm | 3.0 mm | 1.5 / 3.55 mm | 6.03 mm | 65° |

Ribs widen away from the throat, because the channel width is held at the 1.5 mm print limit.

### Open items before release

1. **Throat heat flux is not measured by jacket ΔT.** Put wall or channel TCs at the throat. The gate above assumes the integrated residual applies at the throat, which is optimistic. Placement and what each TC can resolve in a 2-3 s fire: [throat instrumentation](throat-instrumentation.md). Short version: three back-face TCs (liner back face under the rib, 0.80 mm from the hot wall) at the throat plane and 10 mm either side; the model puts 731 K (2.3x) against 1063 K (as built) there, so the question is settled by any TC; a flux gradient from a TC pair is limited by hole position (+/-23 % at +/-0.05 mm over 0.64 mm) and an absolute reading by h_c (equivalent to about +/-0.05-0.1 in gas scale). Do not drill through the liner.
2. **IN718 above 1033 K.** Wrought tensile, expansion and conductivity are now held to 1173-1273 K (Haynes). Still missing: LCF and creep above 760 °C, LPBF data between 700 and 1000 °C, and any RA at high temperature. A literature search (queue 4, [source note](../sources/structures/in718-high-temperature.md), section 5) found no strain-life data above 730 °C: Bartošák 2025 reaches 730 °C (data on request), Taina 2010 and the NASA GE reports stop at 550-649 °C. Nothing was added to `life.py`; throat LCF life stays UNVALIDATED until the 730 °C data are obtained or E5-route coupons are run at 800-850 °C.
3. **IPA wall temperature.** T_wc runs 630-720 K at 60 bar in the 3.1×-2.3× band and 1065 K as built. Held gas-phase IPA decomposition rates (Trenwith 1975, Heyne 2015; [source note](../sources/coolant/ipa-pyrolysis.md), `tools/e5_ipa_decomp.py`) give conversion below 1e-6 of the stream even at T_wc (727 K, 64 ms in the L* 1.2 m channels) at the working basis, and 0.12 % of a stagnant wall film per second at 745 K (soak-back). They are low-pressure, homogeneous rates; hot IN718 wall catalysis, deposit formation and the 76 bar regime have no data. Inspect the channels after each fire.
4. **Chug at 0.2 at 60 bar** (gain sum 2.5). Stability rests on the conditional criterion: stable if the total combustion lag is below about 1.0 ms. The only measured alcohol lag (LOX/ethanol, 21-41 bar, unlike doublet) is 0.11-0.25 ms, 4-9 times inside it; the only supercritical total lags held (0.86-2.5 ms, other injectors) straddle it, and 60 bar is above LOx's critical pressure. At ΔP/Pc 0.3 the limit is 1.9-2.0 ms. So 0.2 is not shown stable or unstable; see [stability](../models/stability.md#conditional-criterion-with-a-published-total-lag-e5). Chamber-pressure response must be watched on the first fires.
5. **Burn time.** 15 L of IPA at 0.314 kg/s is about 38 s, far more than a record run needs. Short fires limit the thermal soak.
6. **Injector ΔP is under-budgeted.** Both swirl models over-predict Cd against measured swirlers: +7-27 % friction and +22-63 % inviscid on Ahn & Lee 2019, and +21-25 % on Kenny (see [injector swirl](../models/injector-swirl.md), Validation 3). The friction model already puts the first-sized 4-element E5 swirlers at 17.1 bar (LOx) and 19.7 bar (IPA, at the 2.3× fuel temperature) for design flow, against the 12 bar target. Cold-flow-calibrate the CdA of the printed injector before hot fire.

    **Extra delivery pressure the worst held residual would need** (the AEL delivery of the 2024 ICD, 81 bar IPA and 96 bar LOx, was the target on 2026-12-13; AEDN-1904 now gives 90 bar(g) maximum; injector stays at ΔP/Pc 0.2). Required delivery = Pc + injector ΔP + jacket ΔP (6.3-6.6 bar) + manifold loss on the fuel side, Pc + injector ΔP on the LOx side (`e5_feed_budget.csv`, L* 1.2 m layout; first number with BSEP's 0.57 bar manifold loss, second with the real-ring prediction of 1.67 bar, pending CFD):

    | case | injector ΔP IPA (bar) | required IPA delivery (bar) | extra over 81 bar |
    |---|---|---|---|
    | model Cd | 12.0 | 79.2 / 80.3 | none (1.85 / 0.75 bar margin) |
    | held Cd residual E4 +2.2 % | 12.5 | 79.7 / 80.8 | none (1.34 / 0.25 bar) |
    | held Cd residual Ahn & Lee +6 % | 13.5 | 80.6 / 81.7 | none / +0.7 bar |
    | held Cd residual Ahn & Lee +27 % (worst held) | 19.4 | 86.2 / 87.3 | +5.2 / +6.3 bar (LOx about 79.4 bar if the same residual applies, inside 96) |

    The +2.2 % and +6 % residuals fit inside the AEL IPA delivery with BSEP's manifold loss, and the +6 % residual only just misses it with the real-ring prediction; the worst held residual exceeds it by 5-6 bar. The cold-flow CdA calibration decides whether it applies (CdA floor for a non-negative margin: 0.93 of the model, see [cold-flow plan](cold-flow-plan.md)). Note: ΔP/Pc 0.3 would need 84.9 bar IPA (3.9 bar over, BSEP manifold) and 0.6 about 103 bar IPA (jacket ΔP taken as 6.3 bar, not run) and 96.0 bar LOx; not pursued (route (b) below is the 0.3 case).

    The feed budget does not absorb 0.3 at 60 bar. On the AEL delivery of the 2024 ICD (81 bar IPA), the fuel margin, manifold losses included, is +1.85 bar at ΔP/Pc 0.2 and −3.9 bar at 0.3, with jacket ΔP 6.6 bar (the march alone gives +2.4 and −3.3). So the routes are:

    - **(a)** Size the orifices up so the calibrated CdA gives 12 bar. This keeps 60 bar and the 1.85 bar margin, but the chug gain sum stays 2.5.
    - **(b)** Accept 0.3. Chug improves to a gain sum of 1.67, still not unconditional. Pc must drop to about 52.7 bar to keep a 5 bar fuel margin, or 56.8 bar at zero margin (engine runs at 2 kN with the same channel hardware, manifold loss included).

    Route (a) needs the cold-flow CdA test before the injector is final; route (b) costs Isp.

    **Route (a) re-size** (`tools/e5_injector_resize.py`, `data/e5/e5_injector_resize.csv`). Scaling each swirler geometrically until the friction model gives 12 bar at design flow means LOx lengths ×1.092 and IPA ×1.130-1.135 at every element count (IPA sized at the 2.3× fuel temperature, 402 K). The scale keeps A, so the exit cone angles stay 89° and 111-114°.

    | 4 elements | LOx | IPA |
    |---|---|---|
    | Nozzle R_n | 2.09 mm | 3.11 mm |
    | Inlet radius r_in (count) | 0.79 mm (2) | 0.57 mm (3) |
    | CdA (friction) | 2.23 mm² | 1.94 mm² |

    The IPA air core clears the LOx post (R_n + 0.5 mm) by 0.14 mm.

    If the printed swirler's Cd is below the friction model by the held residuals, ΔP becomes:

    | Residual | ΔP | Fuel margin (manifold loss included) |
    |---|---|---|
    | E4 mean +2.2 % | 12.5 bar | +1.3 bar (+0.25 with the real-ring prediction, pending CFD) |
    | Ahn & Lee +6 % | 13.5 bar | +0.4 bar (−0.7) |
    | Ahn & Lee +27 % | 19.4 bar | −5.2 bar (−6.3) |

    The cold-flow CdA test is therefore still required, and the orifice plate should be finished after it.
7. **Shutdown boiling.** Without a purge or fuel lag, the stagnant IPA in the jacket boils 1.2 s after cut-off at the 2.3× case and 0.4 s as built (see Start-up and shutdown above). As built, a 2 s fuel lag is not enough, because the jacket pressure falls with Pc.

    Back-pressure results ([transient regen](../models/transient-regen.md#e5-shutdown-jacket-back-pressure)):
    - **2.3× case (L* 1.2 m):** a jacket hold of ≥ 20 bar after cut-off prevents bulk boiling with no fuel lag (none in 10 s); 10 bar only delays it from 1.2 s to 7.7 s, 5 bar to 2.7 s. A 2 s fuel lag with no hold also prevents it. On the 0.80 m chamber 10 bar was enough.
    - **As built:** no hold up to 40 bar and no 2 s or 4 s lag with a 20 or 40 bar hold prevents it: the jacket bulk leaves at 541 K, above IPA's critical temperature, and boils (crosses to two-phase) within 0.05 s once the pressure falls below the critical pressure (47.6 bar). A hold above the critical pressure was not run.

    So the sequence needs a jacket outlet valve that closes at cut-off (holding ≥ 20 bar) plus, as insurance for the as-built bound, 2 s of fuel flow, or an N₂ purge. This is a sequence decision with AEL; the sequence, with its numbers and the open hardware questions, is in [AEL sequence](ael-sequence.md).
8. **Injector cone angles are narrower than sized.** The sizing used the free-surface angle formula, which over-predicts held cone angles by 18-36°. For the 4-element geometry (LOx A 3.5, IPA A 10.0 at the 2.3× fuel temperature), the Yoon & Ahn 2018 exit angle (within 1-7° on held data) gives 89° (LOx) and 112° (IPA) full, not 121° and 137°.

    The IPA sheet is still wider than the LOx sheet, so the sheets still diverge with no recess. Any impingement or recess-mixing design must use the exit angle.

    A re-size with a target exit angle is open: there is no fixed angle requirement yet, and the element count is not chosen.

9. **Supercritical fuel at the injector on the longer chamber (new 2026-12-13).** On the L* 1.2 m chamber the as-built model delivers the fuel at 541 K at about 72 bar, above IPA's critical temperature (508 K): a supercritical fluid at 245 kg/m³ (the 0.80 m chamber gave 475 K). The swirl theory is incompressible-liquid, so the swirler cannot be sized or checked there (the friction model refuses the Reynolds number), and a swirler sized for the 402 K of the 2.3× case would need about 33 bar at the as-built fuel state (density scaling at constant Cd; outside the model). That is a new risk if the real heat load sat at the model level, on top of the melted liner. The swirler is therefore sized on the residual band; the ΔP spread across the band (11.4-15.3 bar for the 3.1× to 1.3× residuals) is a calibration requirement, and the first fire's measured fuel inlet temperature and injector ΔP say which one applies (`data/e5/e5_injector_fuel_temp.csv`).

### Manifold CFD

OpenFOAM simpleFoam (k-omega SST) of the inlet ring, one port at 20 deg and 9 axial stubs with a Darcy-Forchheimer zone sized for 4.19 bar at 0.0349 kg/s per stub, on two meshes (0.41 M and 1.18 M cells), against the 1-D manifold model written blind to the same geometry. Details and limits: [manifold CFD results](../verification/manifold-cfd-results.md).

| Quantity | CFD (fine mesh) | 1-D model, gamma 0 / gamma 1 |
|---|---|---|
| min / max channel flow over the mean | 0.9843 / 1.0071 | 0.9914 / 1.0063 and 0.9961 / 1.0029 |
| port total pressure | 5.616 bar | 4.89 / 4.95 bar |

- **Flow split agrees:** the two stubs flanking the port are lowest in both, every CFD channel is within 1.6 % of the mean, and the split moves by under 0.3 % per stub between meshes. The 1-D model is 0.7 to 1.2 points too uniform at the worst stub and is symmetric about the port, which the CFD is not. The finding that distribution is not an E5 design driver stands.
- **Pressure budget does not agree:** CFD port total pressure is 13 to 15 % higher, about 0.28 bar of it inside the stubs and 0.37 to 0.43 bar between the port and the stub inlets (port jet and 90 degree turn, not in the 1-D model). This case has no outlet header and a porous zone instead of the E5 channel, so it does not check the 0.57 bar entry and exit loss.
- **Not converged:** neither run meets a 0.1 % flux-flatness criterion (steady RANS limit cycle, 0.06 to 0.42 % per stub), and the pressure gap grew with refinement; the flow-split result is the part that can be relied on.
