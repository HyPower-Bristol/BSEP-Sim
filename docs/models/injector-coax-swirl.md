# Coaxial swirl element: sheets, recess, tolerance and chugging

**Code:** `bsep_sim/injector/coax_swirl.py`. **Tests:** `tests/test_injector_coax_swirl.py`.

The sizing of the two swirlers is described in [swirl hydraulics](injector-swirl.md). This page covers what a sized ox-centred element does next: where the two sheets meet, what the cone angle is, how much a machining error moves the flow, how far the element is from chugging, and what the pressure drop becomes if the discharge coefficient is lower than the model says.

## Equations

| Quantity | Form | Source |
|---|---|---|
| Distance from the post tip to where the inner sheet reaches the outer wall | l_c = (R_n,o - R_n,i) / tan a_i | Yoon and Ahn 2018 (`yoon2018swirl`) |
| Recess number | RN = recess / l_c | same |
| Sheets meet | outside the injector for RN below 1, inside the outer nozzle above 1 | same |
| Inner sheet alone after the outer nozzle | phi_on = m_i / (rho U_i pi R_n,o^2), phi_one = phi_on / sqrt(3 - 2 phi_on), angular momentum conserved | Eqs 9 to 12 |
| Sheets merged outside | momentum balance of the two sheets | Eqs 13 and 14 |
| Sheets mixed inside | momentum, volume flow and angular momentum balance in the outer nozzle | Eqs 15 to 19 |
| Flow sensitivity | central difference of ln(mdot) at fixed pressure drop, 0.01 mm | definition |
| Chugging gains | A_o, B_f of [stability screening](stability.md) | NASA TN D-3080 |
| Largest total lag | tau = (pi - atan(w theta)) / w, w theta = sqrt(K^2 - 1), K = A_o + B_f | same, one common lag |

a_i is the exit half-angle of the inner sheet and theta the gas residence time of the chamber. The source uses one liquid. With two densities the mixed sheet uses the sum of the two volume flows.

## Cone angles

Five full angles are listed: each sheet at its own exit, the inner sheet after the outer nozzle, the two merged outside the injector and the two mixed inside. A recess number above 1 means the mixed angle is the one to expect, below 1 the merged one.

## Tolerance

The page lists the flow change for 0.01 mm on the nozzle bore, on the inlet hole diameter and on the inlet arm radius. The inlet hole dominates. With `injector.layout.tolerance` given, the errors are added with the worst signs: flow range for each circuit, mixture ratio range and pressure drop range at design flow.

## Chugging

The unconditional criterion |A_o| + |B_f| < 1 needs a pressure drop of at least half the chamber pressure on both circuits, so most designs have a negative margin on it. The largest total combustion lag for which the design is still stable is printed beside it. Published total lags are 0.11 to 0.25 ms for a LOx/ethanol unlike doublet and 0.86 to 2.5 ms for supercritical coaxial elements ([stability screening](stability.md)). None is held for a LOx/IPA swirl coaxial element, so no verdict is given from the lag.

## Pressure drop and discharge coefficient

One element has several pressure drops at the same design flow, because they use different discharge coefficients or different sizes. The page and the output block `pressure_drops` (`bsep_sim/injector/drops.py`) list them together.

| Row | Size | C_d | Used by |
|---|---|---|---|
| Design value | none | none | input `feed.dp_inj_over_pc_*`. Feed budget, stability stage, cold flow |
| Listed element, with friction | the size in the element table | friction model, or the given value of an [external injector](injector-geometry.md) | what the element needs |
| Listed element, no friction | the same | inviscid model | lower limit |
| First size, with friction | before the re-size for friction | friction model | shown to explain the scale. Not the listed element |

With `injector.resize_to_friction` on, which is the default, the first two rows are equal. With it off, the element is sized without friction and needs more than the design value: for an earlier 4-element design with 12.0 bar on both sides it was 17.1 bar for LOx and 19.5 bar for fuel ([injector CFD and SPH](../verification/injector-cfd.md)). The feed budget and chug screen still use the design value in that case, so the result carries a flag with both numbers.

Hand check for that LOx element: the drop scales with 1/C_d², so 12.0 × (0.1945 / 0.1631)² = 17.07 bar.

The swirl models over-predict discharge coefficient by 6 to 63 % against held water data: 6 to 27 % for the friction model used here and 22 to 63 % for the inviscid one ([injector CFD and SPH](../verification/injector-cfd.md)). Each circuit's design pressure drop is listed beside the drop the listed element would need at design flow with each held residual, dp (1 + r)^2. These are residuals of the data and are no uncertainty.

## Checks

On injector no. 1 of Yoon and Ahn (water, inner K 0.98, outer K 16.5) the code gives the values printed on their model lines: inner sheet 57.9 deg (printed 57.92), outer sheet 121.4 deg (121.41), inner sheet through the outer nozzle 15.56 deg (15.55), l_c = 3.61 mm (their recess of 3.6 mm is RN 1.00).

The flow sensitivities of the inviscid model match its analytic derivative, d ln(mu) / d ln(A) = (3/2 + phi / (2 (2 - phi))) / (-3/2 - phi / (1 - phi)).

## Not covered

Self-pulsation, atomisation and heating of the post are not modelled. The c* efficiency of the element is compared with [reported values and the prediction](injector-cstar-link.md). The exit angle is within 7.2 degrees of the held cold-flow data. The merged and mixed angles have no held data and are UNVALIDATED.
