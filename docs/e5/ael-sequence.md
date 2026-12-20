# E5 AEL J1 sequence: start, cut-off, jacket hold

!!! warning "Out of date, 2026-12-18"
    The numbers are for the first 60 bar design, with two heat loads no longer used as the design case, run on 2026-12-13. AEL's current limits are in ICD AEDN-1904 issue 2 (limits in the ICD, not reproduced here). The jacket-hold logic below is withdrawn. It rested on a back-pressure element at the jacket outlet, which is hardware of our own on AEL's feed ([decisions](decisions.md): "AEL's feed system as it is", and the restrictor at the jacket outlet is listed under "Looked at and not chosen"). The open point in [decisions](decisions.md#still-open) is that the fuel jacket must not be closed in after a fire: vent, relief or purge in the AEL sequence. The tables keep the 2026-12-13 model results. To be redone for the final design later.

One page for the stand sequence. Every number is a row of `data/e5/e5_ael_sequence.csv` (`tools/e5_ael_sequence.py`, which reads the transient runs of `tools/e5_transient.py` and `tools/e5_startup_stress.py`). Model: [transient regen](../models/transient-regen.md). Two wall cases are carried: **2.3×** (gas-side flux scaled to the residual on R2S 2026 regen fires, the working basis) and **as built** (unscaled Bartz, which melts the liner at steady state and is the bound). Times are seconds; the start is referenced to Pc crossing 5 bar, the cut-off to Pc falling through 50 %. **All wall, boiling and start-up numbers are the L* 1.2 m / CR 5 chamber** (re-run 2026-12-13); the 2.3× case is gas scale 0.247 (2.3× matched in coolant rise at 60 bar), which was 0.271 on the 0.80 m chamber, whose files are in `data/e5/lstar08/`.

## Start

The start is a typical AEL J1 closed-loop mass-flow start with a LOx lead, applied to E5. That E5's start matches this sequence is an assumption.

Assumed sequence parameters: LOx leads IPA by about 0.25 s (the AEL LOx-IPA template sets `ipa_delay` 0.3 s); Pc rises from 10 % to 90 % in about 0.35 s; IPA flow is 94 % of steady when Pc passes 50 %; peak O/F while Pc is above 10 % is about 1.4 × steady (about 2.1 against 1.5). Measured start records from other teams are not published.

Cost: the hot-wall peak is 1109 K against 1063 K steady at 2.3× (+46 K at 0.9 s), and 1726 against 1613 K as built (+113 K at 0.65 s). At 2.3× the yield safety factor falls to 0.21 and the hot-face Melan ratio reaches 1.21 at 0.9 s, against 0.36 and 1.06 steady. A fuel-rich start (IPA lead) would lower the O/F excess; it is not modelled and cuts against the stand's LOx-lead template, so it is not recommended without a run of the transient model with that profile.

## Cut-off

Reference t = 0 is Pc through 50 % (4.96 s in a 5.6 s burn). The rows with an outlet hold below are model runs of the 2026-12-13 plan and are not a plan any more. The stand already closes the fuel about 0.4 s behind the LOx, so a "lag" below that is the stand's own behaviour. Without anything more, the stagnant IPA in the jacket soaks up the wall heat: the coolant-side wall is at 542 K (2.3×) or 887 K (as built) when the flow stops, against IPA's critical temperature of 508 K.

| Shutdown sequence | 2.3× bulk boiling after cut-off | As built |
|---|---|---|
| Stand behaviour only (1 atm outlet) | +1.2 s | +0.4 s |
| Fuel flow held 1 s, no hold | +7.7 s | not run |
| Fuel flow held 2 s, no hold | none in 10 s | not run |
| Outlet hold 5 bar, no lag | +2.7 s | +0.4 s |
| Outlet hold 10 bar, no lag | +7.7 s | +0.4 s |
| Outlet hold 20 bar, no lag | none in 10 s | +0.5 s |
| Outlet hold 40 bar, no lag | none in 10 s | +2.7 s |
| 2 s fuel flow + 20 bar hold | | at cut-off (+0.05 s; wall superheat 7.4 s) |
| 2 s fuel flow + 40 bar hold | | at cut-off (+0.05 s; wall superheat 0.8 s) |
| 4 s fuel flow + 20 bar hold | | at cut-off (+0.05 s; wall superheat 2.4 s) |

On the 0.80 m chamber a 10 bar hold was enough at 2.3× and a 2 s lag plus 20-40 bar prevented boiling as built; neither holds on the longer jacket. As built, the stagnant bulk reaches 541-546 K without a lag (above the 508 K critical temperature) and leaves the jacket at 541 K during the burn, so no lag or hold up to 40 bar prevents it: the fluid goes two-phase as soon as the pressure falls below IPA's critical pressure (47.6 bar). A hold above the critical pressure was not run. Wall superheat is nucleate boiling at the wall under a subcooled bulk. The model does not represent it, so it is UNVALIDATED.

## Recommended sequence (option A: lag + outlet hold)

1. **Cut-off (t = 0):** close the LOx run valve; hold the IPA mass-flow set-point at full flow for 2 s. In the AEL templates this means the IPA run window ends at least 2 s after the LOx window (the stock LOx-IPA template uses 0.3 s).
2. **Jacket outlet back-pressure element (withdrawn 2026-12-18):** the 2026-12-13 plan put an element between the jacket outlet and the injector, holding the jacket at 40 bar (20 bar minimum) once the flow stops. Holding a closed jacket at pressure conflicts with the open point that the jacket must not be closed in after a fire, and the element is feed hardware of our own. The model results for it stay in the table above. What the sequence now needs from AEL is a vent, relief or purge path for the jacket after the fire (step 4 and option B). Whether a hold of any kind is still wanted is an open question for Ethan.
3. **IPA ramp-down** after the 2 s hold, as measured (flow below 10 % in 0.45 s).
4. **Thermal relief on the trapped jacket (open point, [decisions](decisions.md#still-open)).** A hard-closed stop valve is not acceptable: a rigid, liquid-full IPA volume gains 9.5 bar per kelvin at 300 K and 4.6 bar per kelvin at 440 K (constant-density EOS derivative). The L* 1.2 m / CR 5 coolant body (channels, both rings, ports, fitting tap; option A-t, PicoGK mesh) holds 46.1 mL (36.5 g of IPA at 293 K), so a few kelvin takes it above any rating; the 17 mL (13.6 g) quoted before was the 0.80 m channels only. The jacket must vent or relieve (spring relief or dome-loaded regulator) to a catch volume and must not seal. Expansion is 51 µL per kelvin at 300 K, and heating a body at 40 bar from 293 to 440 K needs a 13.1 mL catch volume (28.3 g left in the body at 440 K).
5. **Unburnt IPA:** the 2 s lag passes 0.63 kg of IPA through the injector with no LOx. It leaves the nozzle as liquid or vapour. AEL must accept this in the stand hazard assessment.

## Alternative (option B: N₂ purge)

The 2024 ICD (AEDN-1665) listed an N₂ purge of the IPA system after firing (p4; the stand templates open V531, pressure PT523). AEDN-1904 issue 2 lists nitrogen purges through the LOx or IPA connection (p10, AEL ICD AEDN-1904 issue 2). The purge has to displace the 46.1 mL coolant body (2.7 times the 17 mL channels-only figure used earlier). The purge flow and pressure are not stated in the ICD, so the time is shown per assumed displacement rate (ideal plug, one body volume; the rings are wide against the ports, so a real purge needs several volumes of gas and mixes):

| Liquid displaced at | Time for one body volume |
|---|---|
| 0.396 L/s (the design IPA volumetric flow) | 0.12 s |
| 0.10 L/s | 0.46 s |
| 0.04 L/s | 1.15 s |

Gas to fill the emptied body (ideal gas, 300 K, no real-gas correction): 1.0 g of N₂ at 20 bar, 2.1 g at 40 bar, 4.1 g at 80 bar. At design flow the purge (0.12 s) is far inside the 1.2 s the model needs to start boiling with no hold (2.3× case); at 0.04 L/s (1.15 s) it is not, so a purge that slow does not beat the soak-back on its own. **It is not modelled:** the transient model has no gas-filled channel. What a purge leaves is unquantified here: residual liquid film on a wall at 540-890 K, and dry hot walls with no coolant. Both are the coking question of open item 3. A purge also needs its pressure and flow on the IPA line confirmed with AEL (not stated in AEDN-1665; the limits page lists no purge pressure or flow from AEDN-1904).

## Layout basis

Every number on this page is the L* 1.2 m / CR 5 chamber (A-t coolant body for the volume rows; the rectangular option A, which BSEP models, for the thermal rows; the teardrop A-t is a print variant bounded at +6-7 K and not modelled). The 0.80 m numbers are archived in `data/e5/lstar08/`. The 0.63 kg unburnt-IPA figure is flow-set and layout-independent.

## Decisions for AEL and the team

- Option A or B (A is the only one with a numerical basis).
- Whether the IPA run window can be extended 2 s past the LOx close. The outlet back-pressure element (40 bar preferred in 2026-12-13) is withdrawn.
- How the jacket is vented, relieved or purged after the fire (open point in [decisions](decisions.md#still-open)).
- Acceptance of 0.63 kg of unburnt IPA through the nozzle at cut-off.
- If the first fire shows the 2.3× residual does not hold (wall hotter), the as-built column is the working case. Then no lag plus hold up to 40 bar prevents boiling (the jacket bulk is above the critical temperature); a hold above the 47.6 bar critical pressure (not run, and withdrawn as a plan) or a purge is needed.
