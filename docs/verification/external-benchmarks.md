# External datasets to run our CFD and FEA setups against

!!! note "Status, 2026-12-17"
    This is the survey written first. Some of its items were then read, tabulated and run; those results are on [external benchmark checks](external-benchmark-checks.md). The line "Nothing here has been run" below is true of the survey only.

STATUS: survey only, 2026-12-16. Nothing here has been run. Titles, abstracts and search summaries were read. The PDFs have **not** been opened, so "has tabulated data" below means "the abstract says so" unless stated. Each item needs a PDF check before it is committed to. Rule for all of them: replicate the published case as published (geometry, fluid, conditions), predict first, compare after, no tuning, selection cases kept apart from hold-out, results by region and never one overall median.

The answer to each item is measured or analytic and was produced by neither BSEP nor our own OpenFOAM settings. Our two recent setup errors (the p/rho enthalpy term and Pr_t left at 1.0) would both have been caught by the first two rows of the "cheap checks" table.

## Already used (not repeated here)

JPL TR 32-415 runs 262, 275 (A2), 296, 290, 268 (gas-side study); Aerojet LOx/ethanol calorimeter (Bartz residuals); Stark side loads; Lawrence and hot-fire separation scores; Kenny and Ahn & Lee swirl injectors; R2S 2025-26 team hot-fire data (internal, not published).

## Cheap checks first (hours, no combustion, no new geometry)

| check | what it tests | source | why |
|---|---|---|---|
| Remaining JPL runs | gas-side heat transfer across Re, acceleration K, Tw/T0 | `data/validation/bartz_bmg_TR32-415.csv` already on disk: 48 runs (234-319), 3 to 10 stations each, convergent/throat/divergent | zero acquisition cost; widens the hold-out beyond 290 and 268; the CFD team already has the geometry |
| Zero-pressure-gradient flat plate | does our SA and SST implementation reproduce the reference skin friction | [NASA Turbulence Modeling Resource](https://www.nasa.gov/reference/turbulence-modeling-resource-large-files/) (verification cases with reference solutions from other codes) | pure code verification, free; add a heated-wall variant against Kays-Crawford |
| Rough flat plate | rough-wall **heat transfer** (the pipe check covers friction only) | Coleman, Hosni, Taylor, Mississippi State: smooth plate plus five rough surfaces, Stanton number and skin friction, Rex to 1e7 ([DTIC ADA229979](https://apps.dtic.mil/sti/pdfs/ADA229979.pdf), [NTRS 19920006135](https://ntrs.nasa.gov/api/citations/19920006135/downloads/19920006135.pdf)) | tests the Boeing and Knopp rough-wall models on the quantity B4 cares about |
| Thermal conduction, FEA | transient 1-D conduction | NAFEMS T3 (0.1 m bar, k 35, cp 440.5, rho 7200, target 36.60 C at x = 0.08 m after 32 s), reproduced in [Abaqus docs](https://docs.software.vt.edu/abaqusv2024/English/SIMACAEBMKRefMap/simabmk-c-t3.htm) | analytic-grade target; run on both the Abaqus wall cell and the MATLAB PDE path |
| Thermal conduction with convection, FEA | 2-D steady, convective edges | NAFEMS T4 ([Abaqus T4](https://ceae-server.colorado.edu/v2016/books/bmk/ch04s03anf15.html)) | same |
| Thermal stress, FEA | thick shell with radial gradient | Abaqus verification "thermal stress in a cylindrical shell" (200/100 C walls, theory 171.43 MPa) ([docs](https://docs.software.vt.edu/abaqusv2023/English/SIMACAEVERRefMap/simaver-c-cylshellthermalstress.htm)); NAFEMS NL2 thick cylinder under pressure for the plastic part ([docs](https://docs.software.vt.edu/abaqusv2024/English/SIMACAEBMKRefMap/simabmk-c-nl2.htm)) | the wall liner is a thin cylinder with a steep gradient; this is the closed-form case |

## Hot-gas side and nozzle

| candidate | what it gives | fit | caveat |
|---|---|---|---|
| Boldman, Ehlers, Reshotko 1970, 60 deg half-angle convergent nozzle with various wall roughness ([NASA TN D-5887](https://ntrs.nasa.gov/api/citations/19700023529/downloads/19700023529.pdf)) | heat transfer in a convergent-divergent nozzle for different wall roughness | the only dataset found that tests B4 (printed hot wall) against measurement | no abstract on the page; tables not verified |
| Boldman, Fortini, Schmidt 1966, conical nozzle with controlled inlet velocity profile ([TN D-3221](https://ntrs.nasa.gov/api/citations/19660010301/downloads/19660010301.pdf)) | turbulence, heat transfer and boundary-layer measurements with a controlled inlet profile | tests B2 (inlet turbulence) and the approach-boundary-layer matching | same |
| Jankovsky, Smith, Pavli 1999, area ratio 1025:1 and 440:1, GH2/LOX at 1800-2400 psia ([TP-1999-208522](https://ntrs.nasa.gov/api/citations/19990051032/downloads/19990051032.pdf)) | wall-temperature-derived heat flux versus area ratio, boundary-layer total pressure at 14 distances | hot-fire nozzle at pressures above ours | needs combustion-gas properties from RPA/CEA; the abstract says "yes", tables not verified |
| Smith 1969, solid-motor nozzle against Bartz at several chamber pressures ([TM X-61900](https://ntrs.nasa.gov/citations/19690030691)) | hot-fire nozzle heat transfer coefficients | low: particle-laden gas | no abstract |
| Back, Gier, Massier JPL 1963-65 reports ([CR-67025](https://ntrs.nasa.gov/citations/19650026963), [JPL TR 32-415](https://ntrs.nasa.gov/citations/19650010083)) | the original source of our JPL set | check whether the reports carry stations our CSV lacks | |

Not recommended for our setup: Penn State GO2/GH2 single-element wall heat flux ([AIAA 2005-3572](https://ntrs.nasa.gov/api/citations/20050209932/downloads/20050209932.pdf)) and the MSFC/UTSA GCH4/GOX calorimeter series with 44 hot-fire tests ([AIAA 2025](https://ntrs.nasa.gov/api/citations/20240015605/downloads/AIAA_SciTech_2025_Calorimeter_final.pdf)). Both are good data, but they test combustion modelling, which we do not do (our gas side takes BSEP's combustion state as input).

## Coolant side (conjugate heat transfer)

| candidate | what it gives | fit | caveat |
|---|---|---|---|
| Fagherazzi et al. 2023, additively manufactured **water-cooled** nozzle ([Aerospace 10(4):403](https://www.research.unipd.it/retrieve/7478ca68-38b9-43d3-ab04-a4245c9f911d/aerospace-10-00403-v2.pdf)) | regen-channel test data with a coolant whose properties are validated | removes our main caveat (IPA properties extrapolated at the wall); same chtMultiRegionSimpleFoam setup | dataset may be only in the paper, check it is in tabulated form |
| Sturgis and Mudawar 1999, single-phase heating in a curved rectangular channel, heated on the concave wall ([paper](https://engineering.purdue.edu/mudawar/files/articles-all/1999/1999_1.pdf)) | turbulent curved-channel heat transfer and pressure drop | tests the curvature term BSEP uses for the helix | circular-section channel geometry not ours, water/FC-72 |
| Friedman, Graham, Hendricks, Hsu 1966, para-hydrogen in heated tubes to 800 psia ([TN D-3095](https://ntrs.nasa.gov/api/citations/19660011645/downloads/19660011645.pdf)) | heated-tube data above and below critical | tests a **tabulated-density** fluid solver, which is where our p/rho error lived | hydrogen, not IPA |
| Haemisch, Suslov, Oschwald, DLR 2021, cryogenic H2 and CH4 cooling channels ([DLR](https://elib.dlr.de/146548/)) and Denies et al. 2016 OpenFOAM methane against CIRA data ([TU Delft](https://repository.tudelft.nl/record/uuid:4a099ea8-d8c4-4ee0-9ed4-b8319f55dc73)) | wall temperature within 20 K and pressure drop within 10 % in their own comparison | same solver family as ours | data availability unconfirmed |
| NASA Glenn resistively heated RP-1 tube ([NTRS 20050204031](https://ntrs.nasa.gov/api/citations/20050204031/downloads/20050204031.pdf)) | hydrocarbon fuel, wall temperature, flow, pressure drop | closest fluid to IPA | not opened; sulfur deposits affect the data |

Not useful: the Gu et al. mini-tube Mendeley set (it holds simulation outputs, not measurements).

## Plume, separation, manifold, injector

| area | candidate | note |
|---|---|---|
| Plume | Ashkenas and Sherman 1965 / Crist 1966 Mach-disk location versus pressure ratio; [Plug20 PIV report](https://ntrs.nasa.gov/api/citations/20230006779/downloads/TM-20230006779.pdf) (heated jets, PR 2.0, tabulated data in supplementary files) | Mach disk is a correlation-grade check, cheap. Plug20 is a hot subsonic-to-low-supersonic jet, only a weak match for rocket plumes. |
| Separation | cold-flow thrust-optimised and truncated-ideal contour wall-pressure data from MSFC (found in search; the exact NTRS id and authors not confirmed) and a 2025 TU Delft TOP thesis | Need the citation before use. We already have Stark and Lawrence. |
| Manifold | Wang et al. 2011 nine-tube U- and Z-type manifold, water, simulation within about 6.8 % of measured flow ratio ([Springer](https://link.springer.com/article/10.1007/s13369-020-04691-4), [KFUPM](https://pure.kfupm.edu.sa/en/publications/flow-distribution-in-u-and-z-type-manifolds-experimental-and-nume/)) | Matches our manifold CFD (simpleFoam, constant density), which neither setup error touches. |
| Injector | CORIA CRSB simplex atomizer with PDA film thickness and air-core radius ([ICLASS](https://journals.ed.ac.uk/ICLASS_Edinburgh/article/download/5890/7737/19825)) | VOF, expensive, injector runs are paused. A warning from one source: laminar VOF gave 25 % error in discharge coefficient. |

## Structure (FEA)

| candidate | what it gives | note |
|---|---|---|
| Quentmeyer 1977, 22 cylindrical thrust chambers cycled to failure ([TM X-73665](https://ntrs.nasa.gov/citations/19770024295)) | cycles to failure, OFHC copper, Amzirc and NARloy-Z liners, H2/O2 at 41 bar, throat heat flux 54 MW/m2 | the nearest real measurement of cyclic wall failure. Copper alloys, so it tests the method (thermal gradient to plastic cycle to life) and not our material. |
| Hannum and Price 1981, deformation versus cycles ([TP-1834](https://ntrs.nasa.gov/api/citations/19810011648/downloads/19810011648.pdf)); Hannum and Quentmeyer 1979 ([TM-79112](https://ntrs.nasa.gov/citations/19790012166)) | thermal-cycle-induced deformation (ratcheting and thinning) of the channel wall | the authors report that classic low-cycle fatigue did not predict these failures, so treat this as a test of whether our 3-D sector reproduces the deformation, not of a life number. |
| NASA RAMPT, HR-1, GRX-810 hot-fire papers | AM channel-wall nozzles and chambers, hot-fire cycles | qualitative; no tabulated strain data was found for AM IN718. |

## Suggested run order

1. JPL remaining runs, NAFEMS T3/T4 and the Abaqus cylindrical-shell stress, TMR flat plate (all hours, mostly BSEP-side or short runs).
2. Rough plate (Coleman/Hosni/Taylor) with the B4 rough models, then the Boldman 1970 roughness nozzle.
3. Fagherazzi water-cooled AM nozzle and the Wang manifold, then Sturgis-Mudawar curvature.
4. NASA Lewis fatigue chambers against the Abaqus 3-D sector.

Items 2 and 3 matter most for TC-A: they test the printed-wall assumption and remove the IPA-property caveat. Core order on the CFD host is set by the team; none of this has been queued.

## What this page does not say

No result here is available yet. Whether any of these tabulations can be recovered at the accuracy needed (digitised plots versus printed tables) is unknown until the PDFs are opened. Licensing has not been checked beyond that these are NASA technical reports and open-access papers.

## Sources opened on 2026-12-22

| Source | Found | Used for |
|---|---|---|
| Lopata, MIT 1998, heated ethanol tube, raw tables | wall temperature and heat flux to 125 MW/m² | [coolant coefficient](ethanol-tube-check.md): the march reads 0.42 of the measured value, fails its limit |
| Gradl, dissertation, TU Delft and NASA MSFC 2025, NTRS 20250001477 | area, roughness and friction factor of 45 printed channels, water | friction of printed channels, page `printed-channel-friction`, pull request 303 |
| Love and others, NASA TR R-6, 1959, NTRS 19980228067 | shock position of free jets | nozzle and plume CFD, page `plume-cfd` on the branch `feat/nozzle-plume-cfd`, not merged yet |
| Masters, Armstrong and Price, NASA TP-2862, 1988, NTRS 19890006608 | throat heat flux of a copper calorimeter, LOx/RP-1 | gas side, page `copper-chamber-tests`, pull request 300 |
| Price and Masters, NASA TM-88805, 1986, NTRS 19870004993 | rib temperatures of a LOx-cooled copper chamber. Channel sizes only in AIAA 78-1035 | soot thickness only |
| NASA Glenn RP-1 tube, NTRS 20050204031 | rating of fuels by deposit. No heat transfer coefficient, so it is no use as a coolant benchmark | nothing |
| NASA GRCop chambers, AIAA 2021, NTRS 20210018268 | heat load and pressure drop in scaled form, no channel sizes | nothing |
| NASA calorimeter paper, AIAA SciTech 2025, NTRS 20240015605 | rotating detonation engine, which the suite does not model | nothing |

**Wanted, not reachable from the machine this was done on:**

| Paper | DOI | For |
|---|---|---|
| Spencer, Rousar and Price 1978, AIAA 78-1035 | probably 10.2514/6.1978-1035, not confirmed | channel sizes of the LOx-cooled chamber, which would test the whole cooling march |
| Snyder, Stimpson, Thole and Mongillo 2016, J. Turbomachinery 138(5) 051006 | 10.1115/1.4032168 | friction of printed channels by print angle |
| Kasperovich and others 2021, Materials and Design 207, 109858 | 10.1016/j.matdes.2021.109858 | the same |
| Fagherazzi and others 2023, Aerospace 10(4) 403 | 10.3390/aerospace10040403, by the numbering of the journal, not confirmed | printed water-cooled nozzle, coolant with known properties |
