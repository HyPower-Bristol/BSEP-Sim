# E5 hot-wall coupon test plan: LPBF IN718 at 800-1000 C

!!! note "Status, 2026-12-17"
    The wall temperatures quoted are from the 2-D model on the channel layout of the day. For current 1-D values see [main design decisions](decisions.md). The coupon plan itself is not changed by the new bell.

Status 2026-12-17. Draft for Ethan to send to a university materials lab. Written for the BSEP-Sim project; the numbers marked "model" are unvalidated predictions, which is what the tests are for. Background: `docs/sources/structures/in718-failure-data-2026-12-16.md` (sections 6-8), `docs/e5/survival-60bar.md`.

## 1. The question
E5's 0.8 mm IN718 hot wall at the throat reaches about 1100-1250 K (830-980 C) each fire (1235 K peak with the 30 um layer in the CHT model, 1311 K in our simplified cell). Two life estimates for the hot face differ by 20-30x and neither rests on data above 730 C:

| Measure | Fires to failure, recommended design | Rests on |
|---|---|---|
| Strain-life (Manson universal slopes) + ratcheting | about 230-300 | wrought tables, curve not tested above 300 K |
| Monotonic ductility exhaustion (accumulated plastic strain / elongation) | about 8-10 | no reversal credit, wrought elongation |

The tests below settle which is closer, and give a real strain-life curve for the printed material. Nobody has published this for LPBF IN718 at these temperatures (searched 2026-12-17: highest isothermal LCF 730 C; highest LPBF creep 760 C; wrought creep 800-900 C exists only at 25-150 MPa).

## 2. What the wall sees (from our 2-D cell, throat hot face, channel centre)
- Fully constrained thermal cycle: compressive at peak temperature, tensile on cool-down to ambient. That is out-of-phase thermomechanical fatigue (OP-TMF), 293 K to 1200-1300 K per fire, about 6-60 s hot.
- Total mechanical strain range per fire: about 4.3 % in fire 1, settling to about 3.0 % (plastic 2.4 -> 1.3 %, the rest elastic; the elastic share is an upper estimate from a stress range taken across the whole fire).
- Hold at peak temperature in compression: the burn duration (5.6 s now, up to about 60 s).
- Isothermal LCF at the peak temperature is therefore a proxy; the OP-TMF block checks the proxy.

## 3. Material, specimens
- LPBF IN718 printed and post-processed exactly as the E5 chamber (same machine, powder lot if possible, same stress relief, HIP or homogenisation, solution, double age). Route still open for Ethan; the recommendation in `docs/e5/survival-60bar.md` is HIP or homogenisation near 1180 C, then solution and age. If two routes are still open, test both in Tier 1 on the 900 C LCF points only (PBF-LB IN718 at 760 C is much stronger after HIP than after solution 980 C + age: PMC10254543).
- Loading axis along the hoop direction of the chamber, i.e. in the build plane (horizontal specimens, chamber axis vertical). Record the build orientation, layer thickness, build ID.
- Round solid or tubular gauge, machined surface, ASTM E606 (isothermal), ASTM E2368 (TMF), ASTM E8/E21 (tensile), E139 (creep), E328 (relaxation); the lab's standard geometry is fine. Gauge diameter 6-8 mm is enough (grain size is far smaller).
- All tests in air unless the lab can offer a combustion-representative atmosphere (not needed: the wall sees fuel-rich gas for seconds; air is conservative on oxidation).
- Spares: 10 %.

## 4. Test matrix

Tier 1: the minimum that settles the question (26 coupons + spares).

| Block | Test | Conditions | Coupons |
|---|---|---|---|
| A | Tensile | 800, 900, 1000 C, strain rate 1e-3 /s, report 0.2 % yield, UTS, elongation, reduction of area; 2 per temperature | 6 |
| B | Isothermal LCF, fully reversed (R_eps = -1), triangular wave, 1e-3 /s | 900 C at total strain range 1.5, 2.5, 4.0 %, 2 each; 800 C and 1000 C at 2.5 %, 2 each | 10 |
| C | Isothermal LCF with compressive hold | 900 C, 4.0 %, 60 s hold at peak compressive strain, 2 coupons | 2 |
| D | Out-of-phase TMF, mechanical strain in antiphase with temperature, 100-900 C (or the lowest the rig can reach), no hold | total strain range 3.0 %, 2 coupons (this is the held-out check of the isothermal curve) | 2 |
| G | Stress rupture, constant stress | 1323 K (1050 C), 100 MPa (the hot-face yield stress), 2 coupons. Rupture after 120 s (ten times the 12 s of hot time in three fires) passes; before 12 s fails; between, undecided | 2 |
| H | Tensile, as block A | 400 C (673 K) and 760 C (1033 K), 2 each. Three fires use 56 % of the ductility near 760 C, where wrought 718 stretches least (12 %), and 30 % below 480 C on shutdown ([three fires](three-fires.md)) | 4 |

Tier 2: if Tier 1 is ambiguous or to build a design curve (about 20 more).

| Block | Test | Conditions | Coupons |
|---|---|---|---|
| B2 | Isothermal LCF, remaining points | 800 and 1000 C at 1.5 and 4.0 %, 2 each | 8 |
| D2 | OP-TMF | 100-1000 C at 3.0 %, and 100-900 C at 4.0 %, 2 each | 4 |
| E1 | Creep, constant stress, to rupture or 50 h | 850 C at 200 and 300 MPa, 2 each (wrought data stop at 150 MPa) | 4 |
| E2 | Stress relaxation | 900 C, step to 1 % and 2 % strain, hold 1 h, 1 each | 2 |
| F | Tensile of 0.8 mm flat as-printed-surface coupons | 900 C, 3 coupons, to compare with Block A (surface and thin-wall hot ductility) | 3 |

Cycle time: a 4 % isothermal cycle at 1e-3 /s is about 80 s, so 100 cycles take about 2 h; most tests are under a day. LCF failure criterion: 25 % drop in peak tensile stress from the stabilised loop (record also first crack if the lab can). Record every cycle's stress range, plastic strain range, peak stresses and the hysteresis loops at cycles 1, 2, 5, 10, then every decade.

## 5. What to report
Raw data tables (plots alone are not enough): per test, conditions, cycle counts at 25 % load drop, the stabilised stress and plastic-strain ranges, loops at the cycles above, tensile properties, creep and relaxation curves, heat treatment of every coupon, any specimen that failed outside the gauge. Fractography of one coupon per block (intergranular vs transgranular, oxide, voids at delta phase).

## 6. How the result is read (no safety factors assumed here)
Model predictions for the isothermal blocks (Manson universal slopes, wrought Haynes tables, unvalidated): at 900 C total strain range 1.5, 2.5, 4.0 % gives 940, 360, 150 cycles; at 800 C 800, 240, 89; at 1000 C 1060, 430, 190. The ductility-exhaustion measure implies a life of order 10 cycles at 3-4 %.
- Measured life at 900 C / 4.0 % far above the exhaustion estimate (say over 100 cycles) with the stabilised plastic range near 1-2 %: the strain-life route is the right frame and the ductility-exhaustion figure is too pessimistic.
- Measured life near 10-30 cycles: the exhaustion measure is the better guide and the 60 bar wall has at most a few tens of fires at these strains.
- In between, or if OP-TMF life differs from the isothermal prediction by more than the replicate scatter: use the measured curve in `damage_summary` in place of the universal slopes (fit declared as fitted, validated on the OP-TMF coupons, which were not used in the fit).
- Pass for the design: the lowest replicate life at the E5 strain range and 900 C (and at the OP-TMF point) is at least N_req fires. N_req = 3 is the minimum Ethan has stated so far; higher target: N_req = ____ (Ethan to fill in). With two coupons per condition the scatter is only indicative, so add replicates before setting any margin above N_req. Note the ductility-exhaustion estimate (about 8-10 fires) already clears 3, so the tests mainly decide how far above 3 the wall can go and whether the first fire (strain range about 4.3 %) survives.
- Tensile Block A also gives the hot elongation that replaces the room-temperature 0.25 in the ratcheting term, and the yield at 800-1000 C that the cell currently takes from wrought data held at its 1255 K value.

## 7. Questions for the lab
Can the rig do OP-TMF from 100 C to 900-1000 C at 3-4 % total mechanical strain with a hold? Largest strain range at 1000 C before buckling or oxidation spoils the gauge? Lead time and cost for Tier 1 versus Tier 1 + 2? Can they supply raw data tables and hysteresis loops? Can they heat-treat in house or should the printed bars arrive heat-treated?
