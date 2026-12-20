# Survival validation cases (regen chain: Bartz + coolant + 1-D wall)

Data: `data/validation/survival_cases.csv` (30 rows, `MISSING` = not in any source; nothing filled). Other teams' R2S data is internal only and is not published. Built 2026-12-12; model not run.

Headline: no case in hand is a clean, fully specified thermal burn-through. The only burn-throughs are E2 (swarf blockage, no coolant flow), one other team's engine (cause ambiguous, no inputs), and a 1990 water-calorimeter barrel (geometry not extracted). Survivors dominate, so a model that says "everything fails" would be caught by the survivors (E4 F3/F4, E1 T1-T3 and other teams' engines), but a model that says "everything survives" is not yet tested.

## Complete enough to model now (survived)
- **BSEP E4 Fires 1-4** (`E4-FIRE1..4`). LOx/IPA, IN718 LPBF 0.77 mm hot wall, 48 channels (4.1/2.1 mm wide, 2.0 mm high at chamber/throat), no film, Pc 12.5/15.0/14.3/19.8 bar, burns 5.4/5.0/8.5/6.3 s, no burn-through or erosion. Measured coolant rise at A2 (y = -90 mm): F3 12.5 K, F4 17.3 K (fit asymptotes 15.5/25.5 K). Sources: E4_hotfire_results.csv, E4_regen_pickup.csv, e4_cad_channels.csv, E4 test report s12. Caveat: c* efficiency 61-73 %, so the real chamber gas was far cooler than ideal; the test discriminates the model only if it uses measured Pc with efficiency-corrected T0 (the "eta2" branch).
- **BSEP E1 Jan 2025 T1-T3** (`E1-AEL-T1..3`). N2O/IPA, IN718, 0.8 mm wall, Pc 17.5/19.6/23.6 bar, 3 s each, 4.35/4.96/5.94 kN. Channels 4/2/3 mm wide, 1.5/2/1.5 mm high, rib 2.8/0.86/2 (third value is manifold). Film 22.3 % in design doc vs 15 % in paper outline (conflict). Six fires total (3 AEL + 3 Astron) reported undamaged in the team outline, not a teardown report. Missing: channel count, coolant Tin and dT (in h5, not reduced).

## Partial (survived, but a key input missing or film present)
Other teams' R2S engines (2023-2025, internal data only) fall here: most survived, with film cooling, some with PDMS, and with missing steady Pc, mass flow, coolant inlet temperature or as-built channel geometry. They are listed with their inputs in the local CSV and are not published. One expected-coolant-rise comparison went the other way from E4 (measured rise larger than predicted). Public claims that only some of the R2S 2025 AlSi10Mg engines survived all hot fires mean failures exist, but outcomes are not in the drive.

## Failed cases
- **BSEP E2** (`E2-AEL-HF1`): CP1 Al, burn-through ~2.1 s, channels burst, throat melted. Cause stated: machining swarf blocked injector, film holes and channels, IPA flow ~0 for ~0.9 s, ox-rich. Excluded as a thermal case (no coolant flow). Useful only as a negative control.
- **Another team's N2O/IPA IN718 engine (R2S 2023, 3.5 kN)**: channel failure at about 2.7 s, as stated publicly by the team. Candidate causes stated by the team include a missing heat treatment, powder residue in channels and an oxidiser-rich spray; no geometry, Pc or mass flow are held. Highest-value item to request from the team.
- **NASA CR 19920008277 test 125**: water-cooled Ni-200 calorimeter barrel (38 circumferential channels) burned through at 13 s, LOX/RP-1, Pc 106 bar, O/F 3.5. A real thermal failure with Pc, O/F, mdot, but barrel dimensions and water flow not yet extracted (section 4.1.1.9, Table 8; appendix C). Circumferential slots, not axial, so a stretch for the 1-D chain.
- NASA RDRE hot fire 3 burned through coolant channels (20240015029): excluded (outside the Bartz regime).

## Public literature
Open sources searched (NTRS, AEL SP2024-293, team web pages, search) gave no student or industrial regen liner burn-through with enough geometry. NASA Gradl-series data are survivors only and mostly Cu liners. Unfilled leads: UCL Excelsior news text, TU Delft/Sapienza/WARR theses (WARR Nixus 3.5 kN LOx/ethanol IN718 regen, 25 bar, abstract only), Pizzarelli throat heat-transfer dataset (Data in Brief 37:107173, blocked by JS interstitial in the earlier hunt), historical NASA/Aerojet calorimeter burnouts.

## What would make the set discriminating
1. Conditions and geometry of the one IN718 N2O/IPA failure (needs the owning team's permission).
2. Extract the 19920008277 test 125 barrel geometry and water flow.
3. Outcomes for the 2025 AlSi10Mg regen engines (needs the owning teams' permission).
4. Reduce the E1 h5 files for steady Pc, mdot, coolant dT.

## Scope addition (2026-12-12)
- **E1**: included (E1-AEL-T1..3, see above). STLs/drawings in 05-Web/EthanSheehan-Portfolio were not needed for the CSV; channel count would come from the E1 STL.
- **Other R2S regen engines**: those with documents in the drive are in the local CSV (internal). Engines without regen (ablative, hybrid, steel heat sink) are excluded.
