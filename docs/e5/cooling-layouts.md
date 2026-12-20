# E5 cooling layouts: IN718 and CuCrZr

!!! warning "Wall temperatures on this page are old"
    The wall temperatures here use the old IN718 conductivity (7 to 35 K too low), 50 stations in the layout sweep, the 2.3 times less heat working basis and unsplit channels. The current layout is nine channels at 65 degrees, each split in two away from the throat; see [main design decisions](decisions.md) and [60 bar design](survival-60bar.md). The workbook `data/e5/E5_cooling_layouts.xlsx` carries the same old values.

Full results: `data/e5/E5_cooling_layouts.xlsx` (sheets IN718, CuCrZr, IN718 vs CuCrZr, chamber variants, figures, RPA cross-check) and `data/e5/e5_layout_report.csv`, from `tools/e5_layout_report.py`; figures from `tools/e5_layout_figures.py`.

Fixed for every row: 60 bar, 2 kN, O/F 1.5, L* 1.2 m, contraction 5, liner 0.8 mm, channel 1.5 mm normal width, 1.5 mm high at the throat (3.0 mm far), normal rib 1.1 mm, IPA counter-flow unless stated. Two gas-side levels: as built (scale 1.0) and the 2.3x working basis (scale 0.247 on every row, so rows compare at equal heat-flux model level; a residual band, not a correction). CuCrZr: wrought SAA conductivity, held at its 623 K value above 623 K. BSEP 1-D march: no helix-curvature, rib-shadow, roughness or wall-property terms (sensitivities below).

> **Superseded for the layout choice:** [printable channel shapes](printable-channels.md) uses real shapes and measured print roughness. It rules out 30° 2-pass and changes the case for 65°.
>
> **Corrections, 2026-12-16.** (1) Fuel margins on this page and in the workbook exclude manifold loss: subtract 0.6 bar (BSEP manifold model) to 1.7 bar (predicted real rings). (2) The sweep used 50 stations, which reads peak T_wg 11-14 K below the converged grid on the adopted layout. (3) The [gas-side CFD](../verification/gas-side-cfd.md) does not support the 2.3x basis for burnt gas against a clean wall.

## Selected layouts

| Layout | Channels | T_wg IN718, 2.3x (K) | T_wg CuCrZr, 2.3x (K) | T_wg IN718, uncorrected (K) | T_wg CuCrZr, uncorrected (K) | T_wg IN718, 2.3x, rough (K) | Jacket ΔP, 2.3x smooth / rough (bar) | Fuel margin AEL, 2.3x smooth / rough (bar) |
|---|---|---|---|---|---|---|---|---|
| 0 deg, 1-pass | 21 | 1194 | 933 | 1771 | 1482 | 1018 | 0.5 / 1.0 | +8.5 / +8.0 |
| 30 deg, 1-pass | 18 | 1166 | 886 | 1738 | 1413 | 998 | 0.8 / 1.6 | +8.2 / +7.4 |
| 30 deg, 2-pass | 18 | 1080 | 737 | 1660 | 1248 | 939 | 5.1 / 12.5 | +4.0 / -3.5 |
| 30 deg, 3-pass | 18 | 1037 | 660 | 1617 | 1148 | 912 | 15.3 / 41.5 | -6.2 / -32.5 |
| 50 deg, 1-pass | 14 | 1117 | 795 | 1679 | 1274 | 966 | 1.6 / 3.5 | +7.4 / +5.5 |
| 60 deg, 1-pass | 10 | 1080 | 734 | 1636 | 1176 | 941 | 3.7 / 8.7 | +5.3 / +0.4 |
| 65 deg, 1-pass | 9 | 1059 | 693 | 1612 | 1109 | 929 | 5.3 / 12.6 | +3.7 / -3.6 |
| 65 deg, 1-pass, co-flow | 9 | 1011 | 616 | 1537 | 1156 | 926 | 5.0 / 12.9 | +4.0 / -3.9 |
| 70 deg, 1-pass | 7 | 1034 | 651 | 1583 | 1039 | 915 | 10.1 / 25.5 | -1.1 / -16.5 |
| 75 deg, 1-pass | 5 | 1005 | 603 | 1551 | 959 | 900 | 24.1 / 65.6 | -15.1 / -56.6 |
| 60 deg, 2-pass | 10 | 1015 | 622 | 1580 | — | 915 | 24.4 / 69.0 | -15.4 / -60.0 |
| 65 deg, 3-pass | 9 | 970 | 540 | — | — | 901 | 105.8 / 333.3 | -96.7 / -324.3 |
| LOx regen, 65 deg, 1-pass | 9 | 946 | 416 | 1829 | — | 795 | 12.9 / 43.3 | +9.0 / +9.0 |
| Dual: LOx throat+nozzle / IPA chamber, 65 deg | 9 | 964 | 688 | 1902 | 1838 | 803 | 2.8 / 6.6 | +6.2 / +2.4 |

Uncorrected Bartz = Bartz 1957 with C = 0.026 as published (gas scale 1.0); this over-predicts the measured R2S 2026 coolant pickup 1.3-3.1x. 2.3x basis = gas scale 0.247, the working design basis. Rough = 60 µm sand-grain roughness (a published R2S 2026 LPBF design value; E5 unmeasured) in friction, plus the Norris rough-wall factor on coolant h, the combination that recreated a published R2S 2026 design wall temperature. A dash means no solution.

## Rough channels: what changes

- Every layout gets cooler and every jacket ΔP rises about 2-2.6x. On the 2.3x basis IN718 drops 85-176 K and CuCrZr 118-315 K. The single-pass helices lose their AEL margin: 65° goes from +3.7 to −3.6 bar, 60° from +5.3 to +0.4.
- Roughness compresses the layout spread: IN718 0° to 65° is 89 K rough against 135 K smooth. The straight and 30° single-pass layouts keep +7.4 to +8.0 bar of margin at 998-1018 K (IN718, 2.3x), against 1059 K for the smooth adopted 65°. If the printed channels are as rough as that, a low-helix single pass runs within 70-90 K of the rough 65° wall with +7.4 to +8.0 bar of margin, where rough 65° is at −3.6 bar.
- On copper the ranking changes too: rough co-flow (498 K) is worse than rough counter-flow (476 K).
- The real roughness of LPBF IN718 1.5 mm channels is the deciding number and is not measured. A coupon flow test gives the friction factor directly.

## Copper vs IN718: how much the layout matters

| T_wg max change | IN718, 2.3x | CuCrZr, 2.3x | IN718, uncorrected | CuCrZr, uncorrected |
|---|---|---|---|---|
| 0° → 30° (1-pass) | −28 K | −47 K | −33 K | −69 K |
| 30° 1-pass → 30° 2-pass | −87 K | −150 K | −78 K | −166 K |
| 30° 2-pass → 65° 1-pass | −21 K | −44 K | −48 K | −139 K |
| 0° → 65° (total) | −135 K | −240 K | −159 K | −373 K |

Layout choice moves the copper wall 1.8x as far as the IN718 wall on the 2.3x basis, and 2.3x as far uncorrected. In IN718 the 0.8 mm liner is a fixed resistance the layout can't touch: the layout only changes the coolant film. Copper removes most of the liner resistance, so the film, which is exactly what the layout controls, becomes nearly all of it. On copper, moving 0° to 30° gains little; adding the second pass gains the most; 65° single pass is best.

Copper side effects: it lets more heat into the coolant (lower wall, higher flux), so jacket ΔP rises with coolant temperature. Uncorrected, the copper 65° and 30° 2-pass layouts go negative on the AEL fuel margin (−1.6 and −3.9 bar) where IN718 holds +2.4 and +1.8. Copper conductivity is held at its 623 K value above 623 K (end of the wrought data); most copper rows exceed that on the 2.3x basis, the hottest (0°) by 310 K.

## PDMS (30 µm silica deposit)

The SiO2 layer is a gas-side series resistance (k 0.62 W/(m K), 30 µm, smooth channels; `bsep_sim/heat/deposit.py`). Its cut is largest where the gas-side coefficient is highest, at the throat, so the peak heat flux falls much more than the total jacket heat.

| Layout | IN718 2.3x: peak q / jacket heat cut | IN718 2.3x: T_wg (K) | CuCrZr 2.3x: peak q / jacket heat cut | IN718 uncorrected: peak q / jacket heat cut | IN718 uncorrected: T_wg (K) |
|---|---|---|---|---|---|
| 0 deg, 1-pass | 17 % / 8 % | 1194 → 1079 | 20 % / 9 % | 34 % / 19 % | 1771 → 1440 |
| 30 deg, 1-pass | 18 % / 8 % | 1166 → 1053 | 21 % / 9 % | 34 % / 19 % | 1738 → 1408 |
| 30 deg, 2-pass | 20 % / 9 % | 1080 → 969 | 25 % / 10 % | 40 % / 20 % | 1660 → 1326 |
| 60 deg, 1-pass | 19 % / 8 % | 1080 → 971 | 23 % / 10 % | 37 % / 20 % | 1636 → 1310 |
| 65 deg, 1-pass | 19 % / 9 % | 1059 → 952 | 24 % / 10 % | 37 % / 20 % | 1612 → 1287 |
| 65 deg, 1-pass, co-flow | 20 % / 9 % | 1011 → 912 | 25 % / 10 % | 40 % / 21 % | 1537 → 1237 |
| 70 deg, 1-pass | 19 % / 9 % | 1034 → 928 | 24 % / 10 % | 38 % / 21 % | 1583 → 1259 |
| LOx regen, 65 deg, 1-pass | 17 % / 8 % | 946 → 776 | 23 % / 10 % | 23 % / 15 % | 1829 → 1345 |

- **Peak heat flux at the throat:** −17 to −21 % (IN718) and −20 to −27 % (CuCrZr) on the 2.3x basis; −34 to −41 % (IN718) and −38 to −49 % (CuCrZr) uncorrected.
- **Total heat into the jacket:** only −8 to −9 % (IN718) and −9 to −11 % (CuCrZr) on the 2.3x basis; −19 to −21 % (IN718) and −23 to −25 % (CuCrZr) uncorrected. The uncorrected figure is the one to set against SF-V's measured −26.5 % coolant heating.
- **Pressure margin:** the jacket ΔP and AEL margin barely change, because the coolant mass flow is unchanged.
- **Double-counting:** 2.3x + PDMS double-counts if the R2S fires behind the 2.3x residual already had PDMS (state unrecorded), so read it as the extra margin PDMS would give. Against the measured fires, PDMS explains only part of the over-prediction .

## Reading

- **Coolant velocity sets the wall temperature (helix angle acts through it).** Single pass at 0-30° spreads the flow over 18-21 slow channels (8-10 m/s) and runs 107-135 K hotter than the 65° baseline. Passes or steeper helices raise velocity but cost ΔP roughly as u².
- **Inside the AEL fuel delivery:**
  - The best IN718 options are 65° single pass (adopted, 1059 K), 60° single pass and 30° 2-pass (1080 K, printable helix).
  - Among counter-flow layouts, everything cooler than about 1035 K needs more feed pressure (70° single pass is 1034 K at −1.1 bar). The one exception is co-flow, below.
- **Co-flow (coolant entering at the injector) reads 48 K cooler at the throat** for the same ΔP in BSEP. Treat that as a finding to check; no recommendation is made. It comes from hot IPA's lower viscosity raising h_c at the throat, which is exactly where the unmodelled wall-property and curvature effects act. It also puts the jacket outlet at the nozzle, so it needs a return line.
- **LOx cooling at 65° (9 channels) reads 111 K cooler than IPA** (948 K) for 12.8 bar LOx jacket ΔP inside the 96 bar LOx delivery. At 0-30° LOx is far worse (slow, high-density flow). The dual circuit (LOx on the throat and nozzle, IPA chamber) at 65° reads 965 K with low ΔP on both.
- **CuCrZr runs 260-400 K cooler than IN718** in every layout (693 K at 65° single pass, 886 K even at 30° single pass). With copper the printable 30° single-pass layout is thermally comfortable.

## Model sensitivities not in these numbers

From the spiral-channel literature review (`docs/sources/coolant/spiral-channel-papers.md`):

| Effect | Throat T_wg change (IN718) | Caveat |
|---|---|---|
| Coolant wall-property ratio (Mikheev / Sieder-Tate form) | about −70 to −85 K at 65°; −100 to −134 K at 30° | IPA wall properties above 323 K extrapolated; a bound |
| Helix curvature on the convex hot wall (Taylor/Meyer) | about +15 to +25 K at 65°; ≤ +10 K at 30° | outside the correlation's tested Re and curvature range |
| Curved-channel friction (Ito) | jacket ΔP about ×1.2 at 65° | textbook form, primary source not yet held |
| Channel roughness 60 µm (a published R2S 2026 LPBF design value), friction | jacket ΔP 5.3 → 12.5 bar at 65°; AEL fuel margin +3.7 → about −3.5 bar | E5 roughness not measured; configs carry zero |
| Same roughness, Norris rough-wall heat-transfer factor | −105 to −130 K at 65° (2.3x basis); recreates a published R2S 2026 design wall temperature within 10-40 K | textbook form, primary not held |

Both heat-transfer effects will be measured directly by the coolant conjugate-heat-transfer CFD on the Windows host.

## RPA cross-check

RPA 2.3.2 ran blind on the Windows host: straight 9, 18 and 21 IPA channels and 9 LOx channels, IN718 and copper, Bartz and Ievlev. BSEP ran the same channel counts, flows, inlet pressure and liner (`tools/e5_layout_report.py rpa`). The workbook's RPA sheet has the full table; raw RPA output (summary, wall and coolant temperature profiles, notes; sha256-checked) is in `data/e5/rpa_regen/`.

| Throat hot wall (K) | RPA Bartz | RPA Ievlev | BSEP, Bartz as published | BSEP, 2.3x basis |
|---|---|---|---|---|
| IPA, 9 ch, IN718 | 2036 | 1935 | 1759 | 1171 |
| IPA, 21 ch, IN718 | 1987 | 1889 | 1722 | 1145 |
| IPA, 9 ch, copper | 1836 | 1747 | 1562 | 978 |
| LOx, 9 ch, IN718 | 1743 | 1579 | 2218 | 1235 |

- RPA's helix model can't represent E5. It measures the angle from the circumferential direction, and at fixed width its velocity scales with 1/sin(angle), so 65° gives 2.4x the physical velocity and about 13x the pressure drop. LOx at 65° fails in RPA. Only straight channels are compared.
- IPA: on the same gas-side basis RPA reads the IN718 throat 265-280 K hotter (Ievlev 168-177 K). Two effects compound: RPA's throat heat flux is 9-10 % higher (ideal combustion temperature for the adiabatic wall, against BSEP's T0·η_c*²), and its coolant-side conductance is 8-10 % lower. The coolant film carries about 76-79 % of the wall-to-coolant drop, so both show up almost entirely as hot wall. (Revised 2026-12-14: the first RPA set had the throat arcs swapped. The corrected runs lower RPA's Bartz throat flux about 12 % and its wall 50-70 K; the superseded files are kept.)
- Copper: both codes give 200-275 K of benefit at these layouts. The IN718 liner drop is only about 360-400 K; the coolant film is the main resistance.
- LOx: the codes disagree 4-7x on coolant h. BSEP's Spencer-Rousar 1977 Eq 7 penalises the wall-to-bulk density ratio, and BSEP's straight LOx cases put the coolant-side wall at 1040-2190 K, beyond the correlation's data (wall up to 1000 K, density ratio up to 24.9). The LOx 30° and 0° layout rows are therefore UNVALIDATED. LOx 65° at the 2.3x basis (coolant-side wall 461 K) is inside the data range.
- Neither code is validated against an E5-class fire. BSEP already over-predicts the measured R2S 2026 coolant pickup 1.3-3.1x at the published Bartz constant. RPA reads hotter still, so it adds no reason to move off the adopted design.

![RPA vs BSEP](img/layouts/rpa_vs_bsep.png)

## Temperature against spiral angle

![Inconel 718](img/layouts/angle_vs_temp_in718.png)

![CuCrZr](img/layouts/angle_vs_temp_cucrzr.png)

![Every heat-load assumption](img/layouts/options_vs_temp.png)

Charts: `tools/e5_layout_angle_chart.py`. Clean-gas values: `data/e5/e5_layout_cfd_gas.csv`.

## Figures

![Throat cross-section](img/layouts/xsection_throat.png)

Throat cross-section (`tools/e5_layout_xsection.py`). The 2-D conduction reads the IN718 hot wall 40-47 K above the 1-D march (the known throat bias of the 1-D liner and fin model); on CuCrZr it reads 23 K below, because copper spreads heat along the liner.

![Coolant fluid volume, option A-t](img/picogk/E5_At_fluid.png)

3-D: the adopted layout's coolant volume and quarter section from the PicoGK build (`docs/e5/picogk-build.md`).

![Quarter section, option A-t](img/picogk/E5_At_hero.png)

![T_wg vs helix angle](img/layouts/twg_vs_x_helix.png)

![Peak wall vs jacket dP](img/layouts/pareto_twg_dp.png)

![30 deg helix, passes](img/layouts/passes_30deg.png)

![IN718 vs CuCrZr](img/layouts/in718_vs_cucrzr.png)

![Adopted layout march](img/layouts/stations_adopted.png)
