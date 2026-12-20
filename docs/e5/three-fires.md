# Does the IN718 wall survive three fires?

!!! warning "The 3-D hot-spot row is withdrawn, 2026-12-17"
    The Abaqus hot spot used below as a stand-in came from a model fault ([explained here](../verification/abaqus-3d-sector.md)). Its "no" no longer stands. The 2-D result stands: yes for cases A, B and C, no for bare clean gas (D). Corrected 3-D runs will replace the row.

**Short answer.** Three fires at 60 bar: **yes** with the 30 µm silica layer, in the 2-D slice and now in the corrected Abaqus 3-D model (2026-12-17), for both throat curves. The gentler curve (`configs/e5_60bar_2kN_65split_90bar_r2.yaml`) runs 16 to 24 K cooler at its hottest point; on ductility the two are nearly equal. At the most strained point three fires use half the estimated ductility (0.50 gentler, 0.52 current), right at our line for a clear yes; about 6 to 7 fires would use it all. **No** for a bare wall on clean gas. Still open: an Abaqus mesh check, and every strength and life number is from wrought metal, so coupons decide the real margin.

**Model:** [cyclic FEA](../verification/cyclic-fea.md) (`bsep_sim/structures/cyclic.py`). **Tool:** `tools/e5_three_fires.py <config.yaml> ...`. **Data:** `data/e5/e5_three_fires*.csv`.

## Verdict table, 3 fires, recommended design

Temperatures are the 2-D slice hot face at the channel centre (the rib centre is within 3 to 10 K). "Steady" is the plateau; "peak" is the highest value in the fire, which falls in the first second of the start. Peak is given for the measured AEL-type start and for an idealised start with no overshoot (fuel flow established before Pc rises, and no Pc or O/F excursion above nominal). Creep stress and `hold`/`pess` brackets are explained below. All five modes are yes in every row except where marked.

| Case | Station | Steady K | Peak K, measured / no-overshoot | (a) open under pressure | (b) creep | (c) fatigue | (d) ratchet, ductility | (e) melting as-built / homogenised | 2-D overall |
|---|---|---|---|---|---|---|---|---|---|
| A as written: JPL median + 30 µm layer | x = −3 mm | 1216 | 1302 / 1246 | yes | yes | yes | yes | yes / yes | **yes** |
| | x = −250 mm | 1174 | 1238 / 1188 | yes | yes | yes | yes | yes / yes | **yes** |
| B JPL highest + 30 µm layer | x = −3 mm | 1247 | 1338 / 1278 | yes | yes | yes | yes | yes / yes (45 K to incipient melting at the measured start) | **yes** |
| | x = −250 mm | 1142 | 1199 / 1153 | yes | yes | yes | yes | yes / yes | **yes** |
| C 2.3x less heat, no layer | x = −3 mm | 1098 | 1161 / 1118 | yes | yes | yes | yes | yes / yes | **yes** |
| | x = −250 mm | 737 | 745 / 742 | yes | yes | yes | yes | yes / yes | **yes** |
| D JPL median, no layer | x = −3 mm | 1428 | 1549 / 1467 | yes | **no** | yes (pess: cannot say) | yes (pess: cannot say) | **no** (above 1438 K) / **no** | **no** |
| | x = −250 mm | 1258 | 1344 / 1286 | yes | yes | yes | yes | yes / yes | **yes** |
| ~~3-D hot spot (stand-in, run 2)~~ | | | | | | withdrawn | withdrawn | | model fault |
| **Overall** | | | | | | | | | **yes for A, B, C; no for D (3-D agrees for A, C and D)** |

The same table with the `pess` bracket differs only where marked. Cases A, B and C pass every 2-D mode in both brackets. Per-mode numbers are in `data/e5/e5_three_fires.csv` and per fire in `data/e5/e5_three_fires_perfire.csv` (with a `converged` flag and the fire number of any fire that did not converge: none here).

| Mode, worst 2-D case that passes (B, x = −3 mm, measured start) | Number | Limit |
|---|---|---|
| (a) limit-load factor, pressure at collapse / applied | 33 | 1 |
| (b) creep life fraction, hot face held at yield / primary stress only | 0.026 / 0.003 | 1 (yes below 0.1) |
| (c) fatigue damage after 3 fires, worst of three estimates | 0.07 to 0.10 | 1 (yes below 0.1) |
| (d) ductility exhausted after 3 fires | 0.36 to 0.44 | 1 (yes below 0.5) |
| (e) hot-face peak against as-built incipient melting | 1338 K against 1383 K | |

### Final design, 3-D, 2026-12-17

Abaqus 3-D sector on `configs/e5_60bar_2kN_design.yaml` (new bell, current throat curve), silica layer, pessimistic heat load, three fires with the measured start. Same corrected model as below. Data: `data/verification/abaqus3d_sector_design_*.csv`.

| | Final design | Earlier bell, same throat curve | Limit |
|---|---|---|---|
| Hottest wall, plateau / start-up peak | 1238 / 1307 K | 1242 / 1317 K | 1250 / 1330 K |
| Plastic strain range, fires 1 / 2 / 3 | 3.66 / 1.73 / 1.73 % | 3.93 / 1.84 / 1.84 % | |
| Accumulated plastic strain at that point | 11.9 % | 12.1 % | |
| **Ductility used after fires 1 / 2 / 3, worst point in the liner** | 0.23 / 0.37 / **0.51** | 0.26 / 0.38 / 0.52 | 1 (clear yes below 0.5) |
| Pressure collapse | none up to 40 times | none up to 40 times | above 1 |
| Liner at the throat after three fires | 10 µm thicker | 11 µm thicker | must not thin |

- **It passes, right at our line for a clear yes.** Each later fire uses about 0.14, so about 6 fires would use it all.
- **Worst point:** hot face, 2.25 mm after the throat, 0.7 mm from the middle of the rib.
- **Hand calc at the throat channel centre:** 0.64 to 1.36 % strain per fire; Abaqus gives 0.90 %. Steady wall 1263 K by hand (1-D), 1228 K in Abaqus.
- The model covers 25 mm either side of the throat, so it leaves out the channel split.

### Corrected 3-D result, 2026-12-17

Abaqus 3-D helical sector, three fires with the measured start, JPL median heat load with a 30 µm silica layer, side faces now tied in temperature (mismatch 0.0 K). Worst hot-face point of each design. Plateau temperature is from the steady run; the peak comes in the first second, from the mixture overshoot measured at start-up on earlier engines.

| | Current curve (0.382 r_t) | Gentler curve (1.5 r_t) | Limit |
|---|---|---|---|
| Hottest wall, plateau / start-up peak | 1242 / 1317 K | 1226 / 1293 K | 1250 / 1330 K |
| Worst hot-face point | over the rib, x = +1.5 to +2 mm | over the rib, x = +4 mm | |
| Plastic strain range, fires 1 / 2 / 3 | 3.93 / 1.84 / 1.84 % | 3.64 / 1.54 / 1.53 % | |
| Accumulated plastic strain there after 3 fires | 12.1 % | 11.2 % | |
| **Ductility used after 3 fires, worst point in the whole liner**, summed at each point's own temperature | **0.52** at x = +2.25 mm, hot face, at the edge of the rib | **0.50** at x = +7.75 mm, 0.2 mm under the hot face, over the channel | 1 (clear yes below 0.5) |
| Same after fires 1 / 2 | 0.26 / 0.38 | 0.31 / 0.39 | |
| Same at the x = +4 mm rib point / throat channel centre | 0.34 / 0.29 | 0.42 / 0.38 | |
| Fatigue damage after 3 fires, worst of three curves | up to 0.06 | up to 0.05 | 0.1 for a clear yes |
| Pressure collapse (coolant minus gas pressure) | above 40 times | above 40 times | above 1 |
| Liner thickness | grows 5 to 11 µm | grows 7 to 13 µm | must not thin |

- **It settles.** After fire 1 the strain loop repeats within 1 to 3 %. Nothing thins or runs away.
- **2-D and 3-D now line up.** The 2-D slice gave 1.29 % per fire and 9.0 % after three for the current curve; the 3-D worst point is 1.84 % and 12.1 %, 1.3 to 1.4 times higher. The slice is flat along the engine, so it leaves out the bending at the throat curve. The old run gave 11 to 17 times the slice, which was the model fault.
- **Fires to use up the ductility:** about 7 (gentler: 0.31 in fire 1, then about 0.11 each) and about 6 (current: 0.26, then 0.12 to 0.14 each).
- **The two curves are nearly equal on ductility.** 0.50 against 0.52 is inside the mesh error (2 to 7 %, checked on the gentler curve only). The gentler curve's real gains are a peak 16 to 24 K cooler and slightly less use per later fire.
- **Where the strain comes from:** at the hot-face point about half of each fire's strain is made in the start-up squeeze at 1170 to 1289 K and half in the shutdown pull at 744 to 460 K. Shutdown matters as much as peak temperature.
- **How it is summed:** every Abaqus increment (393 over three fires), every element, plastic strain step divided by ln(1 + elongation) at that moment's temperature, wrought plate data. A hand sum over about 24 points per fire at the rib point gives 0.415 against 0.451 for every step. Fatigue takes an elastic part of 0 to 1.6 %.
- **At what temperature it is used (gentler curve, worst point):** 56 % at 950 to 1150 K, around the weak spot at 1033 K; 15 % at 750 to 950 K; 30 % below 750 K, on shutdown; none above 1150 K.
- **Hand calc:** a flat restrained wall gives 0.64 to 1.36 % per fire at the throat channel centre; Abaqus gives 1.22 % (gentler) and 0.89 % (current), inside it. The worst rib points sit above it because the hand wall has no ribs.
- **Mesh check** (fire 1, 2.3 times the nodes): strain range 3.69 against 3.64 % and accumulated strain 5.15 against 5.13 % at the worst hot-face point; within 1.4 % at the throat channel centre.
- **Stepped coolant conditions do not cause the worst point.** With coolant heat transfer and temperature smoothed along the engine the largest value is 0.51 (at x = +6.25 mm) against 0.50 (at +7.75 mm). It belongs to the stretch where the channel height grows from 1.5 to 3 mm.
- **Channel floor:** 0.25 to 0.28 after three fires, about half the hot-face value, growing 0.01 to 0.02 per fire after fire 1. Not checked on the finer mesh on this basis.
- **Repeat:** the stepped run was run twice and gave the same numbers.
- **Not done:** printed-metal data.
- **Mesh at the worst point:** 2 to 7 % more strain on the finer mesh, so read 0.50 as 0.50 to 0.53. The channel floor at x = +4.5 mm rises 15 to 16 % and has not converged; it is an extrapolated surface value and is not used.
- **2.3x less heat with no silica (gentler curve): yes, with a clear margin.** Peak 1175 K, ductility used 0.16 / 0.25 / 0.34 after fires 1 / 2 / 3, so about 10 fires to use it all. Hand calc 1179 K and 0.52 to 1.21 % per fire; Abaqus 1174 K and 1.17 % at the throat channel centre.
- **Bare wall in 3-D (gentler curve): no.** It peaks at 1554 K in every fire, above the 1533 K solidus and far above the 1383 K where as-built printed 718 may start melting. Strain per fire is about twice the silica case (2.99 against 1.53 %), but those numbers run past the end of the strength data and are for comparison only. Hand calc: 1510 K plateau.

### The withdrawn 3-D hot spot (run 2, kept for the record)

The Abaqus 3-D sector run 2 (58°, 2.3x with a 30 µm layer, old conductivity, `data/verification/abaqus3d_sector_run2_hs.csv`) has a hot spot on the rib at x = +1.5 mm: equivalent plastic range **5.96 %** in fire 3 and 5.68 % in fire 5, accumulated **0.353 after 3 fires** and 0.529 after 5, at 1241 K, against 0.74 % at the channel centre and 1.5 % in the throat plane. The values are transcribed nodal values and their mesh convergence is unknown. They are a **stand-in** for run 3 (the recommended design), which Abaqus will run.

| Measure on the hot spot | Result | Verdict |
|---|---|---|
| Ductility exhausted after 3 fires (PEEQ 0.353 over the slice's own effective ductility, 0.21 to 0.24) | **1.5 to 1.7** | **no** |
| Same with the lowest ductility in the held table (12 % elongation at 1033 K) | 3.1 | no |
| What it takes to pass | PEEQ below about 0.24 in 3 fires | |
| Total strain range 7.6 % (plastic 5.96 % + elastic 1.6 %); strain-life Nf 15 / 61 / 81 (worst temperature / peak / 300 K data) | damage 0.19 | **cannot say** |

**Ratio 3-D hot spot / 2-D slice, same case** (58° config, gas scale 0.271 + 30 µm layer, 5.6 s burn, slice with the new conductivity):

| Slice station | Slice range, fire 3 | Slice PEEQ, 3 fires | Slice peak T | 3-D range / slice | 3-D PEEQ / slice |
|---|---|---|---|---|---|
| x = +1.5 mm, hot face over the rib | 0.35 % | 3.2 % | 1077 K | **17** | **11** |
| x = 0, throat plane, over the rib | 0.57 % | 4.6 % | 1104 K | 10 | 7.7 |

The hot spot is also 130 to 160 K hotter than the slice there (1241 K against 1077 to 1111 K), so the ratio mixes geometry and temperature and **should not be applied to another design**. As an indication only: the recommended design's slice ductility exhaustion (0.36 for 3 fires) times 7.7 to 11 would be 2.7 to 4. That is a warning and carries no prediction. Run 3 gives the real number.

With integration-point values instead of nodal (the sector write-up puts them about 30 % lower), exhaustion would be about 1.1 to 1.2, still above 1.

## Which temperature to design to

The slice reads the 1-D march at the same station: +9 K at x = −3 mm (A: 1207 to 1216 K), +10 K for B, C and D, and −17 K at x = −250 mm (1191 to 1174 K, thicker rib). At the throat the slice is about 25 K above the march (the earlier throat comparison). Limits below are in terms of the **2-D hot-face temperature**, steady and peak. Over the rib the slice is within 3 to 10 K of the channel centre.

### Limit sweep (baseline config, hottest station, heat load scaled; 3 fires)

| Heat load scale | Steady 2-D hot face, K (1-D march) | Peak, measured / no-overshoot, K | All five modes, measured / no-overshoot | What flips |
|---|---|---|---|---|
| 0.25 | 1115 (1081) | 1176 | yes | |
| 0.30 | 1187 (1153) | 1256 / 1207 | yes / yes | |
| 0.35 | 1250 (1216) | 1329 | **yes** | |
| 0.375 | 1278 (1245) | 1363 | cannot say | pess fatigue damage 0.104, just over the 0.1 yes line |
| 0.40 | 1306 (1271) | 1395 / 1332 | cannot say / **yes** | measured: creep life fraction 0.16, peak above the 1383 K calculated incipient melting |
| 0.425 | 1331 (1297) | 1426 / 1359 | cannot say / cannot say | creep life fraction 0.39 / 0.18 |
| 0.45 | 1356 (1321) | 1455 / 1385 | **no** as-built (peak above 1438 K; homogenised cannot say) / cannot say | creep 0.88 / 0.40 |
| 0.50 | 1402 (1366) | 1509 / 1433 | **no** / **no** | creep life fraction 3.7 / 1.7 |
| 0.60 | 1483 (1445) | 1605 / 1518 | no | creep 37 / 17, melting; `pess` limit load collapses at 1605 K |
| 0.70 | 1553 (1511) | 1686 / 1593 | no | |

![Sweep](img/three_fires_sweep.png)
*Margins against the peak 2-D hot-face temperature. Dashed verticals: calculated as-built incipient melting (1383 K) and the cited as-cast value (1438 K).*

**Result: 3 fires pass all five modes in the 2-D slice up to a steady hot-face temperature of 1250 K with a peak of 1330 K (the measured start), or up to a steady 1306 K with the peak held to 1332 K (a start with no overshoot).** Between there and about 1400 K steady the result is "cannot say", then "no". The first mode to fail is creep (life fraction of the hot-face thermal stress held at yield, extrapolated from Chen's 900 °C tests by their activation energy), reaching 1 at a steady 1400 K. As-built incipient melting (calculated 1383 K, cited 1438 K for cast material) comes in at a peak of 1383 to 1438 K and is the second limit; homogenised or HIP material does not have it (solidus 1533 to 1570 K) and stops at creep, at a steady 1356 to 1402 K. Limit load and fatigue do not limit: collapse factor stays above 15 and damage after 3 fires stays below 0.15. Both brackets agree on the verdicts up to 1500 K, except fatigue damage, which in `pess` is up to 1.5 times `hold` and just crosses the 0.1 yes line at the 0.375 step. The edge of the "yes" region is known to one sweep step (0.025 to 0.05 in heat load, 25 to 50 K).

**The start sequence is worth 60 to 120 K of peak temperature** and moves the limit on steady temperature by about 50 K: the measured start has an oxidiser lead and an O/F and Pc excursion that put the gas at about 3000 K against 2773 K at the plateau for the first second. It is our choice, so the ladder should start the fuel first and avoid the oxidiser lead.

**This limit is for the 2-D slice only.** The 3-D hot spot above fails at a peak of 1241 K with the old conductivity. Until the 3-D strain concentration is bounded, the 2-D limit is a necessary condition and is not sufficient.

## How each mode is judged

| Mode | Method | Limit | Evidence held | Status |
|---|---|---|---|---|
| (a) hot liner opens under pressure | Pressure and ring force scaled up on the FE at the hot temperature field, elastic-perfectly-plastic, until Newton fails; steady plateau and start-up peak | collapse factor above 1 (no factor applied) | Haynes yield to 1255 K; `pess` bracket to zero at 1533 K | yes, factor 15 to 41, because the cold side of the 0.8 mm liner carries the load; the primary stress is about 13 MPa. `pess` collapses only at a peak above 1500 K (1605 K) |
| (b) creep | Chen 2021 constant-stress data on wrought IN718 as a rupture lower bound: no rupture in 117.4 h at 25 MPa and 900 °C (1173 K), n = 2.3, Q to 492 kJ/mol. Life fraction of the hot exposure above 1073 K at the primary stress, and at the hot-face yield stress (the thermal stress, which relaxes, so this is an upper bound) | life fraction below 0.1 yes, above 1 no | direct to 1173 K; above 1173 K extrapolated by Chen's Q | A: hot face reaches 129 K above 1173 K, B 165 K, D 375 K. Life fraction 0.006 to 0.03 for A, B, C |
| (c) low-cycle fatigue | strain range from the FE (plastic + elastic) against (i) Manson universal slopes at the peak temperature, (ii) the same at the worst temperature from 300 K to the peak, (iii) the NASA TN D-7532 IN718 strain-life data at 300 K, the highest temperature held. Ductility for (i) and (ii) from tensile elongation, ln(1 + e) (reduction of area is not held for the Haynes plate): **labelled estimate** | damage after 3 fires: below 0.1 yes, above 1 no | no strain-life data above 730 °C | UNVALIDATED above 730 °C; wrought data for an LPBF wall |
| (d) ratchet, ductility | accumulated plastic strain divided by the local ln(1 + elongation) at the temperature at which it accrues, summed over the fires | 1; below 0.5 yes | Haynes elongation 12 to 130 % over 293 to 1255 K | the ductility trough at 1033 K (12 %; 5 to 8 % in the Special Metals table) is inside the wall; the hot face accrues most of its strain at 800 to 1200 K |
| (e) melting | hot-face peak against: calculated incipient melting of as-built LPBF (Laves) **1383 K** (Zhao 2020, Scheil), cited as-cast experimental 1438 K, Cieslak matrix solidus 1570 K, data sheet 1533 K | below 1383 K yes, above 1438 K no, between cannot say (as-built); below 1533 K yes (homogenised or HIP) | no measured DSC onset of as-built LPBF Laves | the 1383 K value is a calculation |

The rib-root corner (`cw`, a sharp re-entrant corner in the slice) does not converge with the mesh and is not judged. Chaboche hardening was not run (no published constants). Results are given for linear kinematic and for perfectly plastic hardening, and for the `hold` and `pess` property brackets above 1255 K (`hold`: properties held at their last value; `pess`: thermal strain continues with Agazhanov α and strength falls linearly to zero at 1533 K).

**Material data and what stands in for what.** All strengths, elongations and thermal strains are wrought Haynes H-3055D plate (to 1255 K and 1173 K) and Special Metals E and ν; the wall is LPBF. The one LPBF point held above 1255 K (Sufiiarov 2022, HIP + heat treated, 1273 K: yield 95 and UTS 101 MPa, 43 % elongation) is stronger than the Haynes 1255 K values (67 and 97 MPa); it is not used in the FE. Slow-test Haynes values are the conservative bound: flow stress at 0.01 /s (Deng 2024) is 145 to 183 MPa at 1273 K.

## What would close each gap

| Gap | Evidence that settles it |
|---|---|
| (b) creep above 1173 K: Chen's tests stop at 900 °C and 25 to 150 MPa, and γ″ is gone above about 900 °C, so Q is an extrapolation | one stress-rupture test on LPBF HIP + heat-treated coupons cut from an E5 build: **1323 K, 100 MPa** (the hot-face yield stress). Rupture life above 120 s (ten times the 12 s of hot exposure in three fires) turns "cannot say" to yes in 1255 to 1383 K; below 12 s is no. A stress-relaxation test at 1323 K from 0.5 % strain, residual stress after 5 s, is the better test of the thermal-stress part |
| (c) fatigue above 730 °C | isothermal strain-controlled LCF on LPBF coupons at 1100 K and 1250 K, total strain range 4 % and 8 %: 3 coupons each, life in cycles. The 3-D hot spot needs the 8 % range |
| (d) ratchet | cyclic test of the same coupons with a thermal-mechanical cycle 300 to 1200 K, strain range 1 to 1.5 %, 10 cycles: gives the real hardening law (Chaboche constants) and tests the ratchet under the rib |
| (e) as-built Laves melting at 1383 to 1438 K | DSC onset on an as-built LPBF coupon and a 5 s excursion to 1400 K with metallography for liquation. A 1180 °C / 20 min homogenisation removes the question (Zhao 2020) |
| 3-D strain concentration | Abaqus run 3 on the recommended design; for every future design a 3-D or axisymmetric check at the throat curve |
| Heat load | the Pc ladder with throat wall thermocouples (the slice inherits the 1-D march heat loads) |

The wall-temperature limits above are set by the model and the gaps above. See [coupon-test-plan](coupon-test-plan.md).

## A 2-D slice cannot see strain concentration along the axis

The slice sees one cross-section with one axial strain. In the 3-D sector the strain concentrates where the axial gradient of temperature and the changing channel geometry meet, past the throat on the diverging side, over the rib. There the plastic range is 17 times and the accumulated strain 11 times the slice's at the same place. The slice agrees with the 3-D model within 4 % on range at the channel wall line but is 43 % high at the channel centre and 29 % low over the rib in the throat plane (and it missed a factor of 7 to 11 at the hot spot). This is a limit of the 2-D slice and does not come from the mesh. **Every future design needs a 3-D or axisymmetric check along the throat curve before a 2-D yes is believed.** The 2-D result is useful for ranking designs, for the plateau and start sensitivity, and as a necessary condition.

## Reconciling with `tools/e5_damage_check_65split.py`

Their cell peaks (1312, 1316, 1191 and 1583 K for A, B, C, D) match the peaks here (1302, 1338, 1161, 1549 K) within 10 to 40 K. The 60 to 120 K between those peaks and BSEP's 2-D steady peaks is the start overshoot: the measured start has an oxidiser lead and an O/F and Pc excursion, T0 about 3000 K against 2773 K at the plateau in the first second. For A at x = −3 mm the steady hot face is 1216 K and the peak 1302 K (+86 K); with no overshoot the peak is 1246 K (+30 K). Their ductility-exhaustion life, 10 fires for A, equals 0.36 per three fires here (about 8 to 10 fires). Their strain-life lives (300 fires) are Manson universal slopes; the worst of the three estimates here is 0.07 to 0.10 of life for 3 fires (30 to 40 fires), lower because the worst-temperature and 300 K-data estimates are included. Fatigue is not the limiter in either. Creep, which they left out, is bounded above. Every fire converged here, in both hardening laws and both brackets (their D case on `pess` did not converge at fire 1; the case runs at x = −3 mm here with the cell and boundary data of this tool).

## Reproduce

```
python tools/e5_three_fires.py configs/e5_60bar_2kN_65split_90bar.yaml --case asis JPLhigh+PDMS gas2.3x JPLmed --station x-3mm x-250mm --start measured
python tools/e5_three_fires.py <config.yaml> --start no_overshoot --out data/e5/mine.csv      # any config; stations: throat, hottest, x-3mm
python tools/e5_three_fires.py <config.yaml> --sweep --station hottest --scales 0.25,0.3,0.35,0.4,0.5
python tools/e5_three_fires.py --hotspot data/e5/e5_three_fires_abq_run2_perfire.csv           # 3-D hot-spot row
```
Each case takes about 2 minutes on one core (1 min for the march and transient, the rest the FE). Cases: `asis` (the config as written), `gas2.3x`, `JPLmed`, `JPLhigh`, `JPLmed+PDMS`, `JPLhigh+PDMS`; add more in `CASES`.
