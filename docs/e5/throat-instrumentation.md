# E5 throat instrumentation (open item 1)

!!! warning "Out of date, 2026-12-18"
    The temperatures are for the first 60 bar design (`configs/e5_60bar_2kN.yaml`, L* 1.2 m, contraction 5, 2026-12-13) with the older metal conductivity. The current design is `configs/e5_60bar_2kN_design.yaml` ([decisions](decisions.md)); its throat is 16.4 mm with the same 1.5 mm channels and 1.16 mm thinnest rib. In the current design the hottest place is the first few millimetres at the injector face, 1244 K with the silica layer, against 1203 K at the throat, so the throat is no longer the only place to instrument. The first fire is at the design point (Ethan, 17 December), not a 2-3 s step-up fire. Positions and limits still guide the design; the numbers will be redone later.

Question: where to put wall or channel thermocouples (TCs) at the E5 throat so a 2-3 s fire says whether the integrated heat-flux residual (2.3x over-prediction, gas scale 0.247, matched in coolant rise at 60 bar on the L* 1.2 m / CR 5 chamber; it was 0.271 on the 0.80 m chamber) holds at the throat or the as-built value (scale 1.0) applies. Tool: `tools/e5_tc_throat.py` (outputs `data/e5/e5_tc_throat_depth.csv`, `e5_tc_throat_pairs.csv`, `e5_tc_throat_scale.csv`); model `bsep_sim/heat/transient.py` (public API unchanged; the tool integrates the same right-hand side itself to keep the liner node temperatures).

**Limits of this check.** 1-D radial conduction through the 0.8 mm liner in 5 steps (nodes every 0.16 mm), same model on both sides of every comparison. Not in it: rib/channel 2-D conduction (the liner back face under a rib runs hotter than under the channel), the disturbance of the hole, the TC's own thermal lag and junction error, TC tolerance. The coolant-side h_c is the UNVALIDATED Dittus-Boelter used everywhere in the repo. The conclusions about the 2-D rib effect need the Abaqus/FE model.

## Geometry at the throat (`runs/e5_60bar_2kN/channels.csv`, x = 0; the 2026-12-13 run)

Hot wall r = 8.214 mm; liner 0.8 mm (channel floor r = 9.014 mm); channel 3.55 mm wide (circumferential) x 1.5 mm high (top r = 10.515 mm); rib 1.16 mm wide normal to the channel, pitch 6.29 mm, 9 helical channels at 65 degrees; closeout 1 mm (the transient model's input). The model's peak-flux station on the L* 1.2 m chamber is x = -1.7 mm (80 stations; it was -0.3 mm on the 0.80 m chamber), so "throat" below means that station; the channel section there is unchanged. TC positions quoted from the geometric throat (x = 0) are unaffected.

## What the model says a TC at depth d (from the hot surface) sees

Constant nominal inputs from a 293 K wall (step) and an assumed AEL start profile; throat station, T in K, steady-ish values at 2 s (full table `e5_tc_throat_depth.csv`):

| depth from hot wall (mm) | 2.3x working (q = 9.65 MW/m2) | as built (q = 24.0 MW/m2) |
|---|---|---|
| 0 (hot wall) | 1069 | 1621 |
| 0.16 | 1007 | 1525 |
| 0.32 | 943 | 1423 |
| 0.48 | 876 | 1313 |
| 0.64 | 805 | 1194 |
| 0.80 (liner back face) | 731 | 1063 |

- **Time response.** The liner reaches 90 % of its 3 s rise in 0.15-0.40 s at every depth (step case, `step_t90` rows); the conduction time through 0.8 mm is about 0.15 s. A 2-3 s fire therefore gives a plateau, if the TC is fast: its time constant has to be well below 0.3 s (not modelled).
- **Start-up overshoot.** With the assumed start the temperatures at 1.0 s are above the plateau (0.80 mm: +38 K at 2.3x, +74 K as built; 0.64 mm: +39 / +73 K) and settle within about 6 K by 1.5 s. Read the plateau from 1.5 s on; the overshoot peak is itself a check of the start-up prediction (open item in the [AEL sequence](ael-sequence.md)).
- **What a TC can distinguish.** The two bases differ by 332 K at the liner back face and 552 K at the hot wall, so any working TC resolves "2.3x or as built" with margin.

## Finer than that: depends on how the measurement is used

**(a) Two TCs, gradient method (q = k dT/dd).** Needs no coolant model, but every position error goes straight into q. Sweeping the TC junction depths by +/-0.05 mm on each TC (an input sweep; the achievable tolerance is not held anywhere) gives, at 2 s, the q error range (`e5_tc_throat_pairs.csv`, both gas bases identical to 0.5 points):

| pair (mm) | +/-0.05 mm each | +/-0.10 mm each |
|---|---|---|
| 0.16 and 0.48 | -33 / +31 % | -63 / +62 % |
| 0.16 and 0.64 | -23 / +21 % | -43 / +42 % |
| 0.32 and 0.80 | -23 / +10 % | -44 / +21 % |
| 0.16 and 0.80 | -18 / +8 % | -33 / +16 % |

With perfectly known depths the gradient method reproduces the model hot-wall flux to 0.1-0.6 % in the step case and to 3.7 % worst case on the assumed start (at 2 s, k(T) from the model). So it is a measurement limited by hole position, roughly sqrt(2) x position error / spacing, and by k(T) (the held high-temperature IN718 conductivities disagree by 6-7 %, [source note](../sources/structures/in718-high-temperature.md)). Spacing of 0.16 mm (neighbouring nodes) is useless; the useful pairs span at least 0.5 mm, which in a 0.8 mm liner means one TC near the hot surface.

**(b) One absolute temperature, inverted with the model.** Gas-scale sensitivity at 2.5 s (dT per unit scale, throat, secant 0.2-0.35): 0.80 mm: 840 K; 0.64 mm: 980 K; hot wall 1387 K (2.3x basis), so a 4 K TC error is below 0.01 in scale. But the reading also depends on h_c. Rerunning with the coolant h_c x0.7 and x1.3 (`e5_tc_throat_scale.csv`) moves the temperature at 2.5 s as follows, and the last column converts it to the gas-scale error it would mimic:

| depth (mm) | 2.3x: dT (h_c x0.7 / x1.3) | equivalent scale shift | as built: dT | equivalent scale shift |
|---|---|---|---|---|
| 0 | +64 / -37 K | +0.046 / -0.027 | +74 / -43 K | +0.16 / -0.09 |
| 0.32 | +78 / -46 K | +0.065 / -0.038 | +101 / -60 K | +0.25 / -0.15 |
| 0.64 | +95 / -58 K | +0.097 / -0.059 | +139 / -87 K | +0.43 / -0.27 |
| 0.80 | +105 / -65 K | +0.125 / -0.077 | +165 / -105 K | +0.61 / -0.39 |

So an absolute reading cannot fix the gas scale to better than about +/-0.05 to +/-0.1 (20-50 % of 0.247) unless h_c is independently known, and shallower is better. It does report the wall temperature itself, the quantity that bounds the liner. Calorimetry (jacket outlet T and flow) fixes the integrated h_c and heat load, which narrows this.

## Recommendation

1. **Do not drill through the liner at the throat.** 0.8 mm is the LPBF minimum wall, the throat is the cycle-life critical point (Melan 1.06 steady and 1.21 at start-up at 2.3x, no IN718 LCF data above 730 C, [open item 2](design-study.md)), and a hole of any size there adds a stress raiser where the hot-face strain is highest. Access TCs from outside, radially through the closeout and the rib crest: a hole of 0.4 mm or less in the 1.16 mm rib leaves at least 0.38 mm each side (confirm with the FE model).
2. **First hardware: three back-face TCs, tip at 0.80 mm depth (flush with the liner back face under the rib), in three different ribs at x = -1.7 mm (the peak-flux station, 1.7 mm upstream of the geometric throat), x about 10 mm upstream (convergent) and 10 mm downstream.** They give the absolute throat wall temperature, which discriminates 731 K (2.3x) from 1063 K (as built; 332 K apart), and the axial shape that a jacket DeltaT cannot give. The 2-D rib offset (reads above the model's channel-floor value) is to be bounded by the FE work before reading absolute numbers; the difference between bases (332 K) is much larger than that offset is expected to be.
3. **Optional shallow TC for flux: one blind hole with the tip at 0.64 mm (0.16 mm into the liner from the back, 20 % local thinning under the rib) at the throat plane.** The pair of 0.64 and 0.80 mm readings gives the gradient but spans only 0.16 mm, so it is not a flux measurement (+/-62 % at +/-0.05 mm). Its value is the smaller h_c sensitivity of the absolute reading (equivalent scale error -0.06/+0.10 against -0.08/+0.13 at 0.80 mm). Only add if the FE model says the thinning is acceptable; otherwise skip.
4. **Channel coolant TC (bulk T) at the throat is not worth a hole:** the model's jacket-outlet bulk temperature is 402 K (2.3x) or 541 K (as built), lower still at the throat, and it informs on h_c only; the jacket outlet TC already covers the heat load.
5. **Fire length.** At least 2 s of full flow after the start-up overshoot (1.5 s) gives a plateau; 2-3 s works, as asked. Shorter than about 1.5 s only the overshoot is seen. Log the TCs at 100 Hz or better (time constant of the liner is 0.15 s; the TC and amplifier must be faster than that).
6. **Type and range:** the model's highest back-face temperature is 1063 K (1.0 scale) and 1726 K at the hot wall at the start-up overshoot; sheathed Type K or N covers the back-face values. Confirm the sheath/oxidation behaviour against LOx-side leak risk with the supplier; not assessed here. AEL's ICD AEDN-1904 issue 2 allows 8 pressure sensors and 16 thermocouples on the engine, type T to 400 °C and type N above ; the 2024 ICD AEDN-1665 allowed up to 32 thermocouples. The three back-face TCs above fit inside 16.

Not resolved here: the achievable hole position tolerance of LPBF plus EDM/printed sleeves (no data held), the TC junction error and its lag, and the rib 2-D offset.

Use in the step-up gate (the gate was dropped on 2026-12-17 when the first fire became the design point; kept as history): [design study, hot-fire step-up gate](design-study.md#release-hot-fire-step-up-gate) (TC readings at the limit per step, `data/e5/e5_gate_thresholds.csv`; inference error from h_c, `e5_gate_inference.csv`).
