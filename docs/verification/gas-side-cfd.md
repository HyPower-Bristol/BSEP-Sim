# Gas-side 2-D CFD of E5 vs Bartz

!!! note "Status"
    The warning below stands. The first CFD barrel values are withdrawn; inlet-turbulence runs on the barrel heat load are summarised on [60 bar design](../e5/survival-60bar.md#how-much-the-barrel-heat-load-matters). The choice of turbulence model waits for the JPL model study (item A5 on the GitHub issue tracker).

!!! warning "Withdrawn 2026-12-16: the CFD heat transfer on this page is too low"
    Windows found that every run here used a turbulent Prandtl number of 1.0 instead of the stated 0.85, because OpenFOAM takes it from the turbulence model and the wall setting does nothing on a wall-resolved mesh. That makes heat transfer too low, by an amount not yet measured. Mass flow and wall pressure barely change. The runs also used the wrong gas constant (below). A corrected study is running: four turbulence models on JPL nozzle runs that match E5's throat Reynolds number and acceleration, then E5 again. Also withdrawn: the statement that SA is the better guide because its overall JPL median is 1.04. By region, SA read 1.5-2.0x the measured flux through the convergent of run 262 and about 1.0 from the throat on.

The first corrected runs on E5 (SA and SST, 2026-12-17) are in [external benchmark checks, section 8](external-benchmark-checks.md), and their effect on E5 is in [survival at 60 bar](../e5/survival-60bar.md#how-much-the-barrel-heat-load-matters).

Status 2026-12-16: compared. Model against model; no validation.

Axisymmetric RANS of already-burnt gas through the E5 contour onto a cooled wall (Windows, OpenFOAM v2312, two turbulence models, two meshes, 8 runs). There is **no combustion, injector, film or PDMS** in it. The Windows side never saw BSEP's numbers. Inputs, results and the Windows README are in `data/verification/gas_side_2d/`; the comparison is `tools/compare_gas_side.py`.

![Overlay](img/gas_side/overlay.png)

## Coefficient against Bartz, at the same wall temperature

| Region | SST / Bartz | SA / Bartz | 2.3x basis / Bartz |
|---|---|---|---|
| Barrel (−200 to −40 mm) | 0.82 | 0.77 | 0.247 |
| Convergent (−20 to −5 mm) | 0.54 | 0.78 | 0.247 |
| Throat (−3 to 0 mm) | 0.41 | 0.56 | 0.247 |
| Divergent (+3 to +30 mm) | 0.47 | 0.63 | 0.247 |

Mesh change is at most 0.7 % (SST) and 4.5 % (SA) near the throat. The two turbulence models differ by about 38 % there.

## BSEP's march with the CFD gas side

| Gas side | Peak T_wg (K) | Coolant rise (K) | Bartz rise / this rise |
|---|---|---|---|
| Bartz as published | 1626 | 248 | 1.00 |
| 2.3x basis (design) | 1070 | 109 | 2.28 |
| CFD, SST | 1263 | 225 | 1.10 |
| CFD, SA | 1401 | 224 | 1.11 |

## Is this kind of CFD any good? JPL's measured nozzle

The same solver and SA model, run blind on the JPL TR 32-415 heated-air nozzle (`tools/compare_a2_rerun.py`, fine mesh), against measured wall heat flux:

| Run | CFD / measured, all stations | CFD / measured, throat | Bartz / measured, all stations | Bartz / measured, throat |
|---|---|---|---|---|
| 262 (75 psia) | 1.04 | 0.99 | 1.88 | 1.83 |
| 275 (254 psia) | 0.86 | 0.60 | 1.58 | 1.94 |

Medians. Single stations scatter from 0.47 to 1.96 because the measured wall temperatures are joined by straight lines. Run 275 is provisional: its printed mass flow (9.165 lb/s) is 4.8 % above the ideal maximum for its printed pressure, temperature and throat. SST was not usable on this nozzle, and read 0.4-0.8 of SA. On this evidence SA is the better guide for E5, which points at the hotter end of the range below.

## What it means

- **Bartz is too high at the throat by 1.8-2.4x for this contour,** from boundary-layer physics alone. That agrees in direction and size with the JPL heated-air data held in the registry (throat median 1.93x).
- **The barrel is only about 20 % below Bartz,** and most of the jacket heat is picked up there. So clean burnt gas gives a coolant rise only 1.1x below Bartz, against the 2.3x carried over.
- **The R2S residual therefore does not come from a Bartz boundary-layer error.** Whatever cut the measured coolant rise by 2.3-3.1x on R2S 2026 engines is something this model leaves out: cooler or fuel-rich gas near the wall, incomplete combustion in the barrel, film, or a silica deposit. That depends on the injector and the propellant additive, so it does not transfer to E5 automatically.
- **If E5's wall saw clean, fully burnt gas, the hot wall would be about 1260-1400 K,** above the 1255 K end of the held IN718 tensile data and below the 1533 K solidus.

## Limits

- **Spec error (ours).** The input pack mixed a frozen cp with an equilibrium gamma, so R was 325.6 instead of 392.5 J/(kg K) and the CFD passed about 10 % too much flow. h is scaled here by (0.7846/0.8602)^0.8 = 0.93. That corrects mass flux only; the gamma that goes with the right R (1.21, not 1.17) also shifts Mach, pressure and recovery temperature, so treat the scaled h as an estimate, least reliable downstream of the throat. `tools/gas_side_2d_pack.py` is fixed; the runs have not been repeated.
- Inlet turbulence (2 %) was a choice and its effect was not tested. The boundary layer starts at the injector face, which is not how a real injector-fed chamber behaves.
- **The test that would settle it:** a fire of a LOx/IPA water-cooled copper-alloy R2S engine run with no PDMS and no film. We do not hold its files or the water flow, so the measured heat load cannot be computed yet.
- h is rescaled with Bartz's own wall-temperature factor when the march wall differs from the CFD wall.
- The march here uses BSEP's coolant side, which the [coolant CHT](coolant-cht.md) finds pessimistic at a 500-660 K floor and optimistic at 840-1190 K. The floor here reaches 915-990 K.

![Gas temperature](img/gas_side/map_T.png)

![Mach number](img/gas_side/map_Mach.png)
