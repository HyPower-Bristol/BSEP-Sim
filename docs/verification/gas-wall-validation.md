---
stage: cooling
---
# Gas-side wall heat flux, Euler edge and integral boundary layer: validation

Model: [fast gas-side wall heat flux](../models/fast-gas-wall.md), `bsep_sim/cfd/gas_wall.py`. Script: `tools/validate_gas_wall.py` (`PYTHONPATH=. python tools/validate_gas_wall.py [b1] [jpl]`). Tables: `data/verification/gas_wall/`. Hand calculation: `tools/gas_wall_handcalc.py`, `handcalc.csv`, table in the model page.

Rules. Published constants only (the integral method's n = 0.1, adiabatic-wall properties, Re_θ = 425 at the injector face, all as in [the integral model](../models/heat-gas-integral.md)). All reference data are used for validation and none for setting any constant. Every difference is code minus reference, written as (code / reference − 1) for heat flux and as a plain difference for p/p_t. No uncertainty is attached to any number: the only spread available is between the two RANS models and between mesh levels, and it is quoted as such. Where the reference is itself a calculation, it is named as one.

## 1. B1: RANS of TC-A (not a measurement)

Reference: `data/verification/external_benchmarks/tca_b1_barrel_ratio.csv` ([external benchmark checks](external-benchmark-checks.md), section 8). OpenFOAM rhoPimpleFoam, SA and k-omega SST, isothermal wall (the BSEP 2.3x-basis wall temperature file, 635 to 1070 K), coarse mesh, uniform inlet at the injector face, clean gas (γ 1.2115, R 392.55, T0 2772.7 K, 60 bar), 429 wall faces from 1 mm after the injector face to +52 mm after the throat. Section 8 itself calls these results unvalidated until the JPL cases of A1 are settled.

Inputs given to the solver: the CFD's own contour (`gas_side_study/send/contour_tca.csv`, r_t 8.214 mm), the same gas, and the CFD's own wall temperature at each face (linear in x). The reference heat flux is q = h_T0 (T0 − T_w) from the file. Nothing was adjusted after the first run.

Mean of (q_code / q_RANS − 1) and mean absolute value, by band along the wall (x from the throat; n faces). `1-D` is the same march with the isentropic area-ratio edge; `Euler` is `fast` one-way.

| Band | n | SA: 1-D mean | SA: Euler mean | SST: 1-D mean | SST: Euler mean | SA MAE 1-D / Euler | SST MAE 1-D / Euler |
|---|---|---|---|---|---|---|---|
| injector end, first 20 mm | 10 | −25.3 % | −25.4 % | −39.8 % | −39.9 % | 25.3 / 25.4 % | 39.8 / 39.9 % |
| barrel (to x = −40 mm) | 139 | −25.2 % | −25.3 % | −33.0 % | −33.1 % | 25.2 / 25.3 % | 33.0 / 33.1 % |
| convergent, −40 to −5 mm | 99 | −26.3 % | −30.0 % | −8.4 % | −11.6 % | 26.7 / 30.0 % | 13.1 / 17.6 % |
| throat, −5 to +5 mm | 97 | −1.4 % | −15.9 % | +47.6 % | +23.5 % | 15.8 / 15.9 % | 47.6 / 23.5 % |
| divergent, +5 to +20 mm | 41 | −28.2 % | −28.1 % | −0.7 % | −0.9 % | 28.2 / 28.1 % | 16.7 / 7.3 % |
| divergent, beyond +20 mm | 43 | −44.3 % | −30.4 % | −33.5 % | −16.9 % | 44.3 / 30.4 % | 33.5 / 16.9 % |
| all faces | 429 | −22.3 % | −25.0 % | −6.2 % | −10.8 % | 25.6 / 25.0 % | 30.4 / 23.4 % |

Reading. The two RANS models disagree with each other (SA is 37 % above SST at x = 0; SST is 12 % above SA in the barrel, band means 11.1 and 9.9 MW/m²), and the solver lies below SA nearly everywhere and between the two only around the throat. In the barrel the solver is 25 % below SA and 33 % below SST. In the throat band the Euler edge moves the solver from SA's side of the pair (−1.4 % and +47.6 %) to the middle (−15.9 % and +23.5 %). Beyond +20 mm the Euler edge reduces the shortfall from −44 % and −34 % to −30 % and −17 %. In the convergent part the Euler edge is lower than the 1-D edge by 4 points and further from both RANS models. Mean absolute difference over all faces: against SA 25.6 % (1-D) and 25.0 % (Euler), against SST 30.4 % and 23.4 %. The effect of the Euler edge is therefore real in the throat and divergent bands and small elsewhere. Which RANS model the solver should be closer to is not decided by any held data.

Peaks. Solver 20.2 MW/m² at x = −3.1 mm (1-D edge: 20.2 at −2.0 mm). RANS SA 24.2 MW/m² at −6.5 mm; the SST maximum outside the first 5 mm is 18.2 MW/m² at x = −247.7 mm and 17.5 MW/m² at x = −5.9 mm downstream of x = −30 mm. At x = −0.04 mm: solver 19.5, 1-D 20.0, SA 22.4, SST 16.4 MW/m².

First faces. At 1 mm the solver is 0.55 of SA and 0.44 of SST; at 3 mm 0.74 and 0.56; at 5 mm 0.77 and 0.59. The RANS does not resolve the peak there (faces 2 mm apart, first at 1 mm).

Integrals (trapezoid over the faces; the CFD totals from section 8 in the last two columns):

| | total wall heat [kW] | to the throat [kW] | CFD total / to throat [kW] |
|---|---|---|---|
| RANS SA | 349.6 | 307.1 | 352.8 / 309.9 |
| RANS SST | 368.2 | 334.9 | 371.9 / 338.4 |
| solver, Euler edge, `fast` | 260.0 | 229.5 | |
| solver, Euler edge, `fine` | 260.4 | 229.7 | |
| solver, 1-D edge | 260.3 | 232.0 | |
| solver, two-way | 267.1 | 236.3 | |

The solver is 25.6 % below SA and 29.4 % below SST in total heat. The integral is dominated by the barrel, where the layer start matters.

Sensitivity to the options the source gives and to the mesh (mean of q_code / q_RANS − 1 over all faces; the layer start and n are not selected by this comparison):

| Variant | SA | SST |
|---|---|---|
| default (n 0.1, Re_θ0 425, `fast`) | −25.0 % | −10.8 % |
| `fine` mesh | −24.7 % | −10.2 % |
| Re_θ0 100 | −23.7 % | −9.5 % |
| Re_θ0 1500 | −29.0 % | −15.0 % |
| n = 0 | −29.5 % | −17.0 % |
| two-way | −23.9 % | −9.7 % |

`fast` against `fine` (q_fast / q_fine − 1): at most 0.06 % upstream of x = −40 mm, 9.5 % at the barrel-to-convergent junction (x = −28 to −23 mm), 2 % between −20 and 0 mm, 17.3 % between 0 and 5 mm after the throat (maximum at x = 2 mm), 0.9 % beyond 5 mm.

Two-way and mass flow. The RANS mass flows (0.8150 SA, 0.8177 SST kg/s) are the values printed in section 8 text, not read from a file. The Euler mass flow on the true contour is 0.7922 kg/s (ideal 1-D 0.7933).

| Smoothing of δ* [throat radii] | throat radius, displaced [mm] | Euler mass flow [kg/s] | against SA | against SST | Euler converged |
|---|---|---|---|---|---|
| 0.5 | 8.326 | 0.8140 | −0.12 % | −0.45 % | no (residual stalled) |
| 1.0 (default) | 8.334 | 0.8155 | +0.06 % | −0.27 % | yes |
| 2.0 | 8.313 | 0.8116 | −0.42 % | −0.75 % | no |

The default width was fixed before this comparison, from the robustness tests on the engine wall. The displaced throat is 8.214 → 8.334 mm (+1.5 %, mass flow +2.9 %) because δ* is negative at the throat for this wall (H −0.9). The agreement is a single case and one number. Mean heat-flux error does not change with the smoothing width (−23.7 to −24.0 % against SA).

Adiabatic wall temperature. At the 241 faces where the RANS gives T_aw (SA, from the adiabatic runs), the solver's T_aw (recovery factor Pr^(1/3) = 0.860) is above SA by 17.9 K on average (0.8 to 40.7 K), above SST by 13.3 K (0.9 to 31.4 K). The RANS recovery factors from +5 mm are 0.823 to 0.831 (SA) and 0.832 to 0.842 (SST), and 0.77 to 0.84 over all faces where they are defined.

## 2. JPL TR 32-415: measured heat flux

Reference: the same 700 stations, 36 runs, air in the water-cooled 30-15 nozzle, as [the integral model validation](../models/heat-gas-integral.md) (inputs, starting layers and wall histories measured; `tools/validate_gas_integral_jpl.py`). The only change is the edge flow. Three variants:

- 1-D printed: isentropic area-ratio edge with the printed plug and tap areas (the existing validation).
- 1-D analytic: isentropic edge on the ideal 30-15 construction (the contour the Euler solver is given).
- Euler: Euler wall pressure on the ideal construction at `fine`, one solve per γ class (1.328, 1.345, 1.380); the edge Mach number and mass flux ratio replace the 1-D area ratio in the same march.

The ideal construction is 1 to 6 % below the printed areas in the convergent part (section 8 of the external checks); the divergent part agrees to 0.7 %. The edge-only comparison is the 1-D analytic against Euler.

Mean of (q_code / q_measured − 1) and mean absolute value:

| Subset | n | mean: 1-D printed / 1-D analytic / Euler | MAE: 1-D printed / 1-D analytic / Euler | median Euler / 1-D analytic |
|---|---|---|---|---|
| all | 700 | +7.5 / +8.3 / +1.8 % | 21.0 / 21.0 / 19.0 % | 0.949 |
| convergent | 282 | +7.1 / +9.1 / +4.1 % | 21.0 / 21.6 / 22.1 % | 0.948 |
| throat | 107 | +28.7 / +27.9 / +20.5 % | 31.9 / 31.3 / 25.3 % | 0.949 |
| divergent | 311 | +0.6 / +0.7 / −6.7 % | 17.4 / 17.0 / 14.1 % | 0.957 |
| p_t < 75 psia | 160 | +33.9 / +34.8 / +26.7 % | 40.7 / 41.1 / 36.6 % | 0.948 |
| 75 to 150 psia | 268 | −0.4 / +0.3 / −5.5 % | 15.3 / 15.3 / 14.4 % | 0.950 |
| above 150 psia | 272 | −0.2 / +0.5 / −5.7 % | 15.1 / 14.8 / 13.3 % | 0.949 |
| cooled approach (θ, φ measured) | 579 | +6.2 / +6.8 / +0.4 % | 21.8 / 21.6 / 20.4 % | 0.949 |
| uncooled approach (φ0 = 0.001 in) | 121 | +13.9 / +15.1 / +8.6 % | 17.6 / 18.1 / 12.5 % | 0.949 |
| T0 class 1030 R | 178 | −6.1 / −5.6 / −11.6 % | 18.1 / 17.5 / 18.6 % | 0.949 |
| 1500 R | 432 | +12.5 / +13.3 / +6.6 % | 20.6 / 20.9 / 17.5 % | 0.949 |
| 2000 R | 90 | +10.8 / +11.5 / +5.2 % | 28.8 / 28.7 / 27.3 % | 0.948 |

The Euler edge lowers q by a median 5 % in every subset; single stations differ by up to 20 %. The authors' stated error in the measured h is about ±8 % at most in the throat region and up to ±21 % in the worst case (TR 32-415 p. 28). A 2-point change in MAE is inside that, so the heat-flux data cannot tell the two edges apart. They do not support the Euler edge as an improvement in q either; they show it does not make the JPL comparison worse overall (MAE 19.0 against 21.0 %), is worse in the convergent part (22.1 against 21.6 %) and better in the throat and divergent parts.

Edge pressure against the printed wall taps (283 taps of runs with p_t ≥ 100 psia, separated taps left out, the set used in [fast CFD](../models/fast-cfd.md); the measured pressure is viscous). Difference in p/p_t, code minus data:

| Region | n | 1-D printed area: mean / rms | 1-D analytic: mean / rms | Euler: mean / rms |
|---|---|---|---|---|
| convergent | 81 | +0.0028 / 0.0130 | −0.0012 / 0.0116 | −0.0072 / 0.0103 |
| throat | 35 | +0.0823 / 0.0863 | +0.0725 / 0.0755 | −0.0023 / 0.0112 |
| divergent | 167 | +0.0103 / 0.0245 | +0.0103 / 0.0242 | −0.0021 / 0.0043 |
| all | 283 | +0.0171 / 0.0364 | +0.0147 / 0.0330 | −0.0036 / 0.0076 |

The Euler edge reproduces the measured wall pressure to 0.0076 rms and the isentropic edge to 0.033 to 0.036, mostly at the throat (the 1-D pressure there is 0.07 to 0.08 above the data) and in the divergent part. That is the part of the comparison the Euler edge improves without ambiguity.

## 3. Hand calculation

Table and factors in the [model page](../models/fast-gas-wall.md#hand-calculation). Edge state of the 1-D march equals the hand value to 4e-5 in M at the convergent and divergent stations. The Euler edge differs from it by +0.6 %, +10 % and −3.9 % in M at the convergent, throat and divergent stations (the 2-D flow). q of the solver (Euler edge) is 0.45 to 0.55 of the hand Bartz q, and h is 0.66 to 0.71 of the hand flat-plate h; the second ratio is reproduced by the product of the closure factors to 0.2 % (convergent), 3 % (throat) and, with the Euler edge, 12 % (divergent; the factors are evaluated at the hand edge and match the 1-D march to 2 %).

## 4. What cannot be judged

- Whether the heat flux is right for combustion gas. The only measured data are heated air (JPL), and there the model is held out but at a 19 to 21 % mean absolute error. The only combustion-gas reference is a RANS result that is itself unvalidated, and the two RANS models differ from each other by 37 % at the throat. No statement of uncertainty can be made from this; the solver is UNVALIDATED for combustion gas.
- The start of the layer at the injector face (Re_θ0). The RANS first resolved face is at 1 mm and has no jets or combustion, so it does not set a real injector-end heat flux. The barrel shortfall of 25 % against SA is the difference between two assumed starts of the layer; no measurement is involved.
- The throat region downstream of the sharp (0.382 r_t) arc. The solver changes by up to 17 % between mesh levels there, and no measurement resolves the layer.
- The two-way displacement. It is compared against the RANS on one number (mass flow) for one case; the heat flux changes by 0.1 to 0.3 % on the first displacement pass.
- B1 mass flows are the values printed in section 8 text.
- The effect of the displaced contour on exit-plane quantities and thrust is not examined.
