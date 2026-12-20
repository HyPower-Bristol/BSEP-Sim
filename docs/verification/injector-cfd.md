# Injector cross-check: swirler VOF CFD and SPH vs BSEP

!!! note "Status"
    Predictions only, no CFD result returned. The injector is paused until the engine is settled (item A12 on the GitHub issue tracker).

**Status: predictions written, no CFD result yet; cases queued on the Windows machine.** Everything below the line "BSEP predictions" was fixed before any CFD run and is not to be edited after results arrive.

**Code and data:** `tools/injector_cfd_predictions.py` writes `data/verification/injector_cfd/bsep_predictions.csv` (309 rows: n_el 3/4/6, both circuits, inviscid and friction models, design-state and water fluids) and `e5_swirler_geometry.csv` (the dimensions the mesh is built from). Model: [injector swirl](../models/injector-swirl.md).

## Cases

| Case | What | Tools | Status |
|---|---|---|---|
| A | Published swirl-injector experiment (validates CFD and BSEP) | VOF + BSEP | data digitised and BSEP scored (below); CFD of the Ahn swirlers queued on the Windows machine |
| B | E5 LOx swirler alone, water and LOx-property fluid, discharge to 1 bar gas | interFoam (WSL) | queued |
| C | E5 IPA swirler alone, water and 475 K IPA-property fluid | interFoam | queued |
| D | Coaxial bi-swirl, **flush (zero recess) baseline**: no recess is designed | interFoam 3-D | NOT RUN: needs a full two-swirler CAD, beyond the spec (decided 2026-12-12) |
| E | SPH planar-sheet breakup, team FJSPH code, WSL, nothing installed | FJSPH | plan below; availability check first |

Mesh-to-mesh change is reported as change only; no uncertainty is quoted. Hot-fire atomisation, droplet size, mixing and eta_c* are out of scope: BSEP holds no validated model for them (`efficiency.py` stores literature ranges only).

## Case A: Ahn & Lee 2019 and Yoon & Ahn 2018 (open access, Chungbuk National University)

Ahn, K., Lee, B. J., "Experimental Study on the Discharge Coefficient of Bi-Swirl Coaxial Injectors", J. Applied Fluid Mechanics 12(5):1439-1447, 2019 (https://www.jafmonline.net/article_849_b93aea50821253aa53b4e707a4c0a0bf.pdf). Yoon, W., Ahn, K., "Experimental and Theoretical Study on Spray Angles of Bi-Swirl Coaxial Injectors", JAFM 11(5):1377-1386, 2018 (https://www.jafmonline.net/article_689_af8571b31ac55cbfcb965fe20446e74f.pdf). Copies and text extracts are in `data/verification/injector_cfd/papers/`; digitising in [source note](../sources/injector/ahn-yoon-bi-swirl.md).

Liquid-liquid bi-swirl, inner closed-type (LOx simulant) and outer open-type, tap water 285 K (999.5 kg/m3, 1239.2 uPa s, 74.0 mN/m), 4-16 bar, recess 0-6 mm. Table 1 tabulates the geometry (K, holes, hole diameter, chamber and nozzle diameter, arm radius) for four swirlers whose K (0.91, 0.98, 2.50, 16.48) bracket the E5 LOx (A 3.5) and IPA (A 9.1) values, at E5 scale (nozzle 1.5-7.5 mm, 0.03-0.16 kg/s).

What they do and do not give: Cd versus mass flow (single and bi-injection) and spray cone angle are plotted, not tabulated, so values must be digitised from the figures (reading resolution to be stated). **Neither paper measures film thickness or air-core radius**, and passage and nozzle lengths are not dimensioned. So for film and air core the CFD is the only observation and BSEP/Bazarov is the only prediction; there is no experiment to validate them against in these papers. No other open source found so far has all four tabulated (Kenny 2008 has Cd and angle but no absolute film and an unknown inlet count).

Blind BSEP predictions for the four swirlers at their nominal flows are in `bsep_predictions.csv` (rows with case A). Disclosure: before writing them I had seen only the axis limits of the Cd plots (Inj#1 inner 0.30-0.40), not data points; the cone-angle predictions are the same inviscid half-angle rows, and Yoon & Ahn's Fig 7 was not seen before they were frozen. Friction rows sweep the unknown passage length l_in 1-4 r_in; Inj#2 inner is outside the friction model's Re range (inlet Re 2.8e3), so only inviscid is given.

| Swirler | K | inviscid Cd | friction Cd (l_in 1-4 r_in) | inviscid half-angle deg | dP at nominal flow, inviscid bar |
|---|---|---|---|---|---|
| Inj#1 inner | 0.98 | 0.443 | 0.423-0.426 | 46.5 | 7.3 |
| Inj#1 outer | 16.48 | 0.0526 | 0.0362-0.0369 | 72.2 | 3.1 |
| Inj#2 inner | 0.91 | 0.460 | not computed | 45.6 | 6.3 |
| Inj#2 outer | 2.50 | 0.248 | 0.186-0.193 | 57.1 | 2.6 |

### Case A result (BSEP vs measurement; predictions above were frozen first)

Data: exact vector digitisation of Ahn & Lee 2019 Fig 5 (Cd) and Yoon & Ahn 2018 Fig 7 (full cone angle at RN 0.00, flush), with axis calibration and digitising residuals in [Ahn & Yoon source note](../sources/injector/ahn-yoon-bi-swirl.md). The digitising residual (about 0.0007 in Cd for the inner swirlers, 0.4 deg in cone angle) is the only error quoted; the ranges below are the spread of the data (all recess numbers and repeats) and are no uncertainty. `tools/compare_injector_cfd.py` writes `caseA_cd_residuals.csv`, `caseA_cone_angle_residuals.csv`, `caseA_kenny2008_residuals.csv`.

**Cd at the nominal flow** (measured mean, data spread; BSEP residual in %; the friction column is split by whether the model's Re range holds):

| Swirler | measured Cd | inviscid | friction, l_in 1-4 r_in (in range) | friction out of range | paper's own model line |
|---|---|---|---|---|---|
| Inj#1 inner, K 0.98 | 0.3569 (0.3540-0.3599) | 0.443, +24.1 % | 0.423-0.427, +18.6 to +19.5 % | none | Bazarov 2004: 0.3650, +2.3 % |
| Inj#1 outer, K 16.5 | 0.0342 (0.0338-0.0344) | 0.0526, +53.8 % | 0.0362-0.0369, +5.8 to +8.1 % | none | Ahn & Choi 2017b: 0.0332, -2.9 % |
| Inj#2 inner, K 0.91 | 0.3782 (0.3732-0.3856) | 0.460, +21.6 % | not computed | inlet Re 2.8e3 < 4e3: no value, row kept | Bazarov 2004: 0.3821, +1.0 % |
| Inj#2 outer, K 2.5 | 0.1523 (0.1508-0.1531) | 0.248, +62.7 % | 0.186-0.193, +22.0 to +27.0 % | none | Ahn & Choi 2017b: 0.1598, +4.9 % |

**Cone angle** (full angle, RN 0.00; Inj#1 only; source states a 2-10 degree standard deviation from 100 photographs):

| Swirler | measured | BSEP inviscid | residual | friction (in range) | paper's Eq (8) |
|---|---|---|---|---|---|
| Inj#1 inner | 65.1 (64.1-66.7) deg co-swirl; 64.3 counter | 93.0 deg | +27.9 / +28.7 deg | 92.9 deg, +27.8 / +28.6 | 57.9 deg, -7.2 / -6.4 |
| Inj#1 outer | 126.2 (124.6-127.7) deg; 126.4 | 144.3 deg | +18.2 / +17.9 deg | 144.6 deg, +18.5 / +18.2 | 121.4 deg, -4.8 / -5.0 |

(The friction model leaves the inner angle unchanged and moves the outer by 0.3 deg; the co- and counter-swirl panels share the outer hardware, so the outer rows are repeats.)

**Kenny 2008** (existing held-out check, not a new blind prediction; n inlets not tabulated): Cd measured 0.380; n = 3 inviscid 0.473 (+24.5 %), friction 0.461 (+21.3 %); n = 2 inviscid 0.380 (-0.1 %), friction 0.366 (-3.6 %). The n = 2 agreement is coincidental until n is established, so Kenny scores as a closed-type swirler the same way as Ahn Inj#1 inner (about +19 to +24 %) only if n = 3.

Reading:
- BSEP over-predicts Cd for all four Ahn & Lee swirlers and over-predicts the cone angle for both Inj#1 swirlers. It never under-predicts. The inviscid model is +22 % to +63 %; the friction port narrows the K 16.5 outer swirler to about +6 to +8 % and leaves the three others at +19 to +27 %.
- The published Bazarov 2004 and Ahn & Choi 2017b models, which the paper drew on the same plots, agree with the data to within 5 % in Cd, and Yoon & Ahn's Eq (8) is within 7.2 degrees in cone angle. BSEP's inviscid theory plus its secondary-source friction port do not reproduce those models; Bazarov-Yang-Puri 2004 and Ahn & Choi 2017 are not held, so the cause cannot be traced here. Yoon & Ahn state that the filling coefficient at the nozzle exit is smaller than in the nozzle (the Skobelkin effect, their Eq 4) and put it into the angle; BSEP takes the angle from the nozzle filling coefficient. That is a candidate explanation and is not demonstrated.
- These residuals are descriptive and one set of hardware; no uncertainty is derived from them. If the LOx swirler Cd were 20 % below BSEP, the 12 bar design would pass about 20 % less LOx, or need about 44 % more dP for the design flow.

### Why BSEP differs from the papers' model (read-only trace; `data/verification/injector_cfd/digitise/trace_bazarov_vs_bsep.py`, output `trace_bazarov_vs_bsep.csv`)

Yoon & Ahn 2018 Eqs 1-8 were implemented exactly as printed and evaluated against `bsep_sim/injector/swirl.py` for the four Ahn & Lee swirlers at their measured flows. The implementation reproduces the paper's own plotted Eq (8) lines to 0.01 deg (57.93 deg inner, 121.41 deg outer), so it is a faithful copy of the printed equations.

Step by step (first divergence in bold):

| Step | Papers (Yoon & Ahn Eqs 1-3; Ahn & Lee Eq 1) | BSEP | Result |
|---|---|---|---|
| Geometric constant | K = r_nw R / (n r_h^2), R = arm radius (axis to hole axis) | A = R_in R_n / (n r_in^2), R_in = same arm radius | identical to 1e-4 for all four swirlers, closed-type included (Table 1 K matches); the chamber radius does not enter either |
| Filling coefficient | sqrt2 (1-phi)/phi^1.5 = K | `phi_from_A` same equation | identical |
| Ideal Cd | Ahn & Lee Eq 1, area pi r_nw^2 | `mu_from_phi`, area pi R_n^2 | identical reference area; ideal mu 0.443 / 0.0526 / 0.460 / 0.248 |
| **Angle** | Eqs 4-8: tan(theta) = sqrt2 K phi_ne / sqrt(2 - phi_ne), phi_ne = phi_n / sqrt(3 - 2 phi_n) (Skobelkin); the mass flow cancels | `half_angle_from_phi` (swirl.py:84): tan(alpha) = sqrt(2(1-phi)/phi), free-surface Bernoulli, nozzle phi | **diverges**: half-angle Inj#1 inner BSEP 46.5 deg, Eq (8) 29.0 deg, measured 32.6 deg; Inj#1 outer 72.2 / 60.7 / 63.1 deg |
| **Loss (viscous) stage** | not printed in either paper; the plotted Cd lines are the Bazarov-Yang-Puri 2004 viscous model (Ahn & Choi 2017a closed-type, 2017b open-type) | `analyze(model='friction')`, swirl.py:236-244 | **diverges**: measured Cd / ideal mu is 0.81, 0.65, 0.82, 0.62; BSEP friction gives 0.96, 0.69, 0.97, 0.76 |

Angle: two differences, both in the formula. BSEP evaluates the tangential velocity on the free surface (gas-core radius); Eq (7)-(8) use the mass-averaged radius r_ma = r_nw sqrt((2-phi)/2). That takes the Inj#1 inner half-angle from 46.5 to 37.4 deg. The Skobelkin exit filling coefficient (Eq 4, attributed to Bazarov et al. 2004, which is not held) takes it from 37.4 to 29.0 deg. Eq (8) is closer to the data (inner -3.6 deg half-angle, outer -2.4 deg) than BSEP (+13.9, +9.1), and on the Kenny hardware (n = 3) it gives 54.7 deg full against the measured 53.6 deg. Cautions: the data are measured 10-15 mm downstream of the exit; one research group, two swirlers; whether Eq (8) is the right physics is not settled by this. Note `docs/models/injector-swirl.md` compares BSEP's half-angle (44.9 deg) with Kenny's 53.6 deg; the Kenny slides do not say half or full, and the Ahn data (65 deg full at K 0.98) make a full angle far more plausible, in which case BSEP's full angle there is 89.8 deg, +36 deg.

Cd: the definition is not the problem (K, phi, mu, reference area are identical). What BSEP's friction port lacks is a loss about six times larger for closed-type swirlers. In BSEP's own structure, mu = mu_eq / sqrt(1 + xi mu_eq^2 (A/Rbar_in)^2), the total loss coefficient needed to hit the measured Cd is xi = 5.6 (Inj#1 inner, R/R_n 1.40), 5.9 (Inj#2 inner, 1.47) and 7.4 (Kenny n = 3, 1.49), against BSEP's 0.90-0.96. For the open-type swirlers (R/R_n 0.87 and 0.71) it needs 1.4 and 2.2, against 1.03 and 0.93. The E4 swirlers that the port agrees with (+2.2 %, n = 4) are open-type (R_in = R_n - r_in), which is where the port is nearest correct. Two closed-type swirlers (K 0.98, 0.91) in one paper and Kenny (n = 3) in another need the same large extra loss, so this looks like a missing term and not scatter. The E5 LOx swirler is sized with R_in = R_n (Rbar_in 1) and a chamber radius R_in + r_in, so it sits between the two classes.

I could not identify the missing term. The viscous equations of Bazarov-Yang-Puri 2004 (Eqs 99-102, the ones the E4 code cites) and Ahn & Choi 2017a are not held, and the papers print only the inviscid relations. A second, smaller point: for R_in < R_n the A_eq friction term (swirl.py:236, `0.5 * lam * R_in * (R_in - R_n)`) is negative and raises A_eq (it lowers mu_eq by 2-3 % for Inj#1 outer), the opposite sign to friction in the closed-type case; I do not know whether the source intends that.

Implication for E5 (no result): sizing sets the LOx cone at 120.7 deg full with BSEP's angle formula (`tools/e5_injector.py`, half-angle 60.35). With Eq (8) a 120.7 deg cone needs K = 15.8 and an ideal mu of 0.055, not K = 3.5 and 0.195: either the E5 cone is narrower than designed or the swirler geometry is quite different. That cannot be tested before an angle measurement on this class of element or the CFD.

## Geometry (BSEP sizing, adopted 60 bar / 2 kN, dP/Pc 0.2 = 12 bar, 4 elements)

Ox-centred bi-swirl as sized by `tools/e5_injector.py`: LOx inner swirler 2 tangential inlets, 120.7 deg full cone design, Rbar_in 1; IPA outer swirler 3 inlets, air core forced to clear the LOx nozzle by 0.5 mm (an input, not dimensioned). Passage and nozzle lengths are BSEP defaults, not dimensioned; the vortex-chamber radius is R_in + r_in. No tilt. Element count is an open design choice; 3 and 6 are sensitivity rows.

| | LOx | IPA |
|---|---|---|
| R_n mm | 1.912 | 2.768 |
| r_in mm (inlets) | 0.725 (2) | 0.530 (3) |
| l_in / l_n mm | 1.449 / 7.647 | 1.589 / 5.535 |
| design mdot per element | 0.1177 kg/s | 0.0784 kg/s |

## BSEP predictions (n_el 4; fixed before CFD)

Fluids: LOx 90.17 K, rho 1156.3 kg/m3, mu 2.087e-4 Pa s; IPA 475.3 K, rho 559.5, mu 8.21e-5 (entropy-scaling viscosity EXTRAPOLATED above 403 K, UNVALIDATED); water 293.15 K, rho 998.2, mu 1.0016e-3. Discharge at fixed dP 12 bar.

| Quantity | LOx inviscid | LOx friction | IPA inviscid | IPA friction |
|---|---|---|---|---|
| Cd (on pi R_n^2) | 0.1945 | 0.1631 | 0.0890 | 0.0699 |
| mdot at 12 bar, design fluid, kg/s | 0.1177 | 0.0986 | 0.0784 | 0.0616 |
| mdot at 12 bar, water, kg/s | 0.1093 | 0.0916 | 0.1048 | 0.0821 |
| dP for the design flow, bar | 12.0 | 17.1 | 12.0 | 19.5 |
| air-core radius mm | 1.489 | 1.489 | 2.412 | 2.412 |
| film thickness at exit mm | 0.423 | 0.423 | 0.356 | 0.356 |
| cone half-angle deg | 60.35 | 60.35 | 68.30 | 68.30 |

Notes:
- The friction model lowers Cd but leaves phi, so the air core, film and angle are the inviscid values. That is the model as ported and no finding.
- Both models are carried; the CFD is not allowed to choose between them after the fact. The friction model is held-out-checked on E4 CdA only (n = 4, mean +2.2 %); the inviscid model failed Kenny's cold flow by about +20 % in Cd.
- The cone angle is the initial angle at the exit with no ambient-gas effect; Kenny measured -15 deg over 0.1-4.8 MPa, so the CFD should discharge to 1 bar for a like-for-like comparison.
- The friction model raises outside Re_in 4e3-3.4e6; every row computed (no NOT_COMPUTED rows). The dP-for-design-flow search is bracketed 5-30 bar.
- Coaxial (flush): the IPA sheet is 7.9 deg steeper than the LOx sheet and starts 0.5 mm further out, so straight conical sheets never cross downstream of the exit plane. A LOx sheet would reach the IPA nozzle wall after 0.49 mm axial travel if the post were recessed. Geometry only, UNVALIDATED. Delivered O/F at each circuit's design dP: 1.50 inviscid, 1.60 friction (design 1.5).

### Addendum 2026-12-12: exit-angle prediction (added after the trace, before any CFD result)

The frozen free-surface half-angles above are unchanged. After the model trace the team added `swirl.half_angle_exit` (Yoon & Ahn 2018 Eqs 4-8). Its values are in the separate file `bsep_predictions_exit_angle_20261212.csv` (quantities `cone_half_angle_exit`, `cone_full_angle_exit`, with the frozen value alongside); the frozen CSV is byte-identical. CFD and measured cone angles are scored against both. Full exit angles: E5 4-element LOx 89.3 deg and IPA 110.3 deg (free-surface rows: 120.7 and 136.6); case A Inj#1 inner 57.9 deg and outer 121.4 deg (measured 65.1 and 126.2, so -7.2 and -4.8 deg; free-surface +27.9 and +18.2). The exit-angle model is Skobelkin-corrected, not fitted, but it was chosen after the case A angles were seen, so the case A agreement is not blind; the E5 and CFD comparison is.

## CFD queue and return format (copy this section to the Windows host)

**Rules.** Install nothing. Work in `%USERPROFILE%\Documents\injector_xcheck`. These cases go AFTER the existing nozzle/manifold queue: never pause, kill or slow those runs. If cores are spare, run injector cases alongside at low priority (`nice -n 19`), otherwise wait. Do not read the Mac drive; this section is the specification. Water/fluid properties and all geometry are inputs; nothing is tuned to a result. Report mesh change as change; do not call it an uncertainty. If a run is not converged or the VOF air core did not form, say so in the scalars file header; do not drop the run.

**Order.** (1) A1 Inj#1 inner, A2 Inj#1 outer, each swirl-axisymmetric first, then a 3-D sector with cyclic boundaries. (2) B E5 LOx. (3) C E5 IPA. (4) D coaxial flush, optional.

**Solver.** interFoam (OpenFOAM 2312/2406, WSL), laminar first; if turbulence is run give the model. Surface tension on. Discharge into a gas box open at 1 atm (101325 Pa, air 293 K, 1.2 kg/m3, 1.8e-5 Pa s). Gravity off. Run to a statistically steady exit state and average over at least 5 flow-through times of the nozzle; give `t_avg_s`.

**Inlet.** Mass-flow inlet at the tangential passages (3-D) or, in the swirl-axisymmetric model, a swirl-and-axial velocity imposed at the chamber inlet from the same mass flow and the tangential passage geometry (state the conversion). Swirl-axisymmetric cannot reproduce the passage-entry loss, so the 3-D sector is the real test of the discharge coefficient; the axisymmetric case is only the flow-development check.

### Case A (water, 285 K: rho 999.5 kg/m3, mu 1.2392e-3 Pa s, sigma 0.074 N/m)

Source: Ahn & Lee 2019, Table 1 (mm). Geometry of Fig 1 is a schematic; **passage, chamber and nozzle lengths are not given in the paper. The values below are assumptions (not data): state them in the file header and, if time allows, rerun A1 with nozzle length 1 d_n instead of 2 d_n.** Assumed: tangential hole length 2 d_h; cylindrical chamber length from the head wall to the start of the convergence d_s; convergence half-angle 30 deg; straight nozzle length 2 d_n; hole axis offset R from the swirler axis (arm radius), holes tangent.

| Case | Swirler | Holes | d_h | d_s | d_n | R | Mass flow |
|---|---|---|---|---|---|---|---|
| A1 | Inj#1 inner (closed type) | 8 | 1.48 | 6.7 | 3.5 | 2.45 | 0.16221 kg/s |
| A2 | Inj#1 outer (open type, d_s = d_n) | 4 | 0.86 | 7.5 | 7.5 | 3.25 | 0.05793 kg/s |

3-D sector: 1/8 of A1, 1/4 of A2, cyclic. Also report each case at 0.8 and 1.2 times the mass flow if time allows (off-design points of the experiment). Each swirler is run alone (no inner nozzle in the outer swirler), as in the paper's single-injection tests.

### Case B and C (E5 swirlers, 4-element layout, one element, discharge to 1 atm)

Geometry from the Mac-side file `e5_swirler_geometry.csv`, n_el = 4 (mm): 

| Case | Fluid | n_inlets | R_n | R_in (passage axis radius) | r_in (passage radius) | l_in | l_n | R_vc | Mass flow design |
|---|---|---|---|---|---|---|---|---|---|
| B | water, 293 K (998.2, 1.0016e-3, 0.0728 N/m) and LOx 90.17 K (1156.3, 2.087e-4, 0.01315 N/m, CoolProp oxygen saturated liquid) | 2 | 1.9118 | 1.9118 | 0.7247 | 1.449 | 7.647 | 2.636 | water at 12 bar |
| C | water, and IPA 475.3 K (559.5, 8.21e-5, sigma 0.0036 N/m, see note) | 3 | 2.7676 | 2.7676 | 0.5296 | 1.589 | 5.535 | 3.297 | water at 12 bar |

Imposed driver: total pressure 12 bar above ambient at the passage inlet (the BSEP design drop) rather than mass flow, so Cd is an output. The passage and nozzle lengths are the BSEP sizing defaults, not dimensioned. B and C: swirl-axisymmetric not required; run the 3-D sector (1/2 for B, 1/3 for C) directly. IPA surface tension at 475 K is not held anywhere in BSEP: 0.0036 N/m is the CoolProp ethanol value at the same reduced temperature (T/Tc = 0.935, corresponding states, the sanctioned ethanol proxy; not anchored to IPA data, UNVALIDATED). Say so in the header; a mismatch with the true value changes Weber number, not the Cd or film. Run the water fluid first: it is the only fluid with an anchoring measurement elsewhere.

### Case D (optional, last)

Flush (zero-recess) coaxial: LOx inner swirler (case B geometry) inside the IPA outer swirler (case C geometry), one element, full 360 deg 3-D (no clean sector exists for 2 and 3 passages; skip D and say why if the cell count is out of reach). Fluids: water in both circuits first. Report mass flow of each circuit, sheet half-angles at the exit, and whether the two sheets touch within 20 mm of the exit plane.

### Files

Put them under `data/verification/injector_cfd/cfd/` (the Mac will copy them from the Windows folder; send file contents or let the user copy them). Plain CSV, UTF-8, comma separator, one header row, SI units, no thousands separators. Leading `#` lines are ignored (solver, turbulence model, mesh counts, assumed lengths, date). Column names exact; no other columns. A wrong name, unit, mesh label, non-numeric value or duplicate row is an error on ingest.

**Case IDs:** `A1_axi`, `A1_3d`, `A2_axi`, `A2_3d`, `B_water_3d`, `B_lox_3d`, `C_water_3d`, `C_ipa_3d`, `D_flush_3d`; off-design: `A1_3d_m08`, `A1_3d_m12`, `A2_3d_m08`, `A2_3d_m12`.

**`{case}_scalars.csv`**, one row per quantity per mesh: columns `quantity,value,unit,mesh`; `mesh` is `coarse`, `medium` or `fine` (at least two). Each (quantity, mesh) once; omit what was not computed.

| quantity | unit | definition |
|---|---|---|
| `mdot_kg_s` | kg/s | liquid mass flow through the exit plane |
| `dP_Pa` | Pa | area-averaged total pressure at the inlet minus ambient |
| `Cd` | - | mdot / (pi R_n^2 sqrt(2 rho dP)); R_n = nozzle radius |
| `air_core_radius_exit_m` | m | radius at the nozzle exit plane where azimuth- and time-averaged liquid fraction = 0.5 |
| `film_thickness_exit_m` | m | R_n minus `air_core_radius_exit_m` |
| `u_axial_mean_m_s` | m/s | liquid-fraction-weighted mean axial velocity at the exit plane |
| `u_swirl_mean_m_s` | m/s | same, azimuthal velocity |
| `spray_half_angle_deg` | deg | atan(mean radial mass flux / mean axial mass flux) at the exit plane, liquid cells (alpha > 0.5) |
| `spray_full_angle_10mm_deg` | deg | full cone angle from the sheet outer edge at 10 mm and 15 mm downstream (average), as in the paper's measurement; optional |
| `n_cells` | - | cell count |
| `y_plus_max` or `first_cell_m` | - or m | wall first-cell value; say which in the unit field |
| `t_avg_s` | s | averaging time |

**`{case}_exit_profile.csv`** (finest mesh): `r_m,alpha_l,u_z_m_s,u_theta_m_s,u_r_m_s,p_Pa`, azimuth- and time-averaged at the exit plane, r strictly increasing from 0 to R_n.

Return by message or file; send the scalars file contents back to the Mac if the drive is not free. The Mac does the scoring; the Windows host does not.

## SPH (team FJSPH code)

Constraint: **install nothing.** FJSPH (https://github.com/farg-bristol/FJSPH, Bristol FARG, C++17/OpenMP, CPU, WCSPH with delta-SPH, pairwise surface tension) must be cloned and built inside WSL only if every build and runtime library is already there. Check, read-only: `dpkg -l | grep -E "netcdf|hdf5|openblas"` and `g++ --version`; if anything is missing, stop and report exactly what. A resolved 3-D 0.4 mm swirl film is out of reach on CPU (about 20-40 um spacing needs millions of particles) and single-phase free-surface SPH has no gas to drive aerodynamic breakup unless the aero coupling is used. So SPH is a qualitative planar-sheet check only, and every SPH number is UNVALIDATED unless it matches a measured breakup length.

Order: (1) FJSPH's own Droplet or Standing_Column example (verifies the build and surface tension). (2) 2-D planar liquid sheet at the E5 swirler exit state: thickness = BSEP film (LOx 0.423 mm, IPA 0.356 mm), velocity = BSEP axial exit speed (inviscid 22.5 / 24.2 m/s, friction 18.9 / 19.0), water first, then LOx and IPA properties; measure breakup length and wavelength. 

### SPH predictions (written before any SPH result; qualitative, UNVALIDATED)

Dimensionless state of the E5 sheets (We_L = rho_L U^2 (H/2) / sigma, Re_L = rho_L U H / mu, Oh_L = sqrt(2 We_L)/Re_L, the definitions of Ananth & Trujillo 2023). Gas: 60 bar, T0 3138 K, R 392.6 J/kg/K gives 4.87 kg/m3 (assumption; liquid-to-gas density ratio 237 LOx, 115 IPA). IPA sigma 0.0036 N/m is the ethanol corresponding-states proxy (UNVALIDATED).

| | U m/s | We_L | Re_L | Oh_L |
|---|---|---|---|---|
| LOx inviscid | 22.5 | 9.4e3 | 5.3e4 | 0.0026 |
| LOx friction | 18.9 | 6.6e3 | 4.4e4 | 0.0026 |
| IPA inviscid | 24.2 | 1.6e4 | 5.9e4 | 0.0031 |
| IPA friction | 19.0 | 1.0e4 | 4.6e4 | 0.0031 |

Sourced comparison basis: Ananth & Trujillo, J. Fluid Mech. 975, A38 (2023), open access, copy in `data/verification/injector_cfd/papers/sheet/`: 2-D VOF plus spatial linear stability of a planar sheet injected into quiescent gas at We_L 1.5e4, Re_L 1.3e4, Oh_L 0.013, density ratio 13.3, so the same We_L decade as E5 but a lower density ratio and a larger Oh. Their printed result: the large-scale sinuous mode has critical wavelength lambda/H = 14.26 (delta_G/H)^0.766, where delta_G is the gas shear-layer thickness at the sheet exit. delta_G of a swirl sheet leaving a nozzle is not known, so no wavelength number can be predicted for E5 from this scaling; it can only be checked at the delta_G the simulation imposes. I did not find a printed breakup-length correlation to compare with, and I have not read Dombrowski & Johns 1963 or Senecal et al. 1999, so none is quoted from memory.

Predictions, in advance (revised 2026-12-12 before any SPH result; the first version assumed FJSPH has no gas and was wrong):

FJSPH is not gas-free: it has a one-way aerodynamic coupling (`SPH aerodynamic case: Induced_pressure`, plus the Gissler et al. 2017 upwind droplet continuum correction; gas state from a reference velocity, pressure, density and Sutherland viscosity, or from an external TAU/OpenFOAM mesh; `src/Aero.h`, README "Aerodynamic coupling", `Examples/Coflow/para2D`). The coupling is a surface-pressure force on liquid surface particles from the relative velocity and the local surface-normal angle, using empirical sphere, plate and bowl pressure-coefficient curves chosen by a curvature measure. It is not a resolved gas phase and carries no gas shear layer, so it is not the Kelvin-Helmholtz mechanism of the Ananth & Trujillo reference.
1. For a flat, unperturbed sheet moving along its own surface the angle between normal and relative velocity is 90 deg, where the plate curve in `Aero.h` is cos(theta) = 0 (the sphere curve is -1.25 there, and which curve applies is set by the curvature measure, which I read only in part: if a flat sheet does not select the plate curve this prediction fails and that is a finding). Predicted: no spontaneous breakup of an unperturbed sheet within >= 30 H, whatever the gas density. Any fragmentation must be traced to particle noise or tensile instability and is not reported as a breakup length.
2. With an imposed sinuous perturbation of wavelength lambda, growth and breakup length will depend on the seed amplitude and on the particle spacing, and cannot be predicted as a number from the printed equations. They are reported as results of this model at two or more resolutions, as change between resolutions; no uncertainty is quoted.
3. The Ananth & Trujillo scaling lambda/H = 14.26 (delta_G/H)^0.766 is evaluated only at a delta_G the run or the cross-code run actually imposes; no value for E5 is predicted, because delta_G at a swirler exit is unknown.
4. The cross-code reference is a 2-D interFoam (VOF) sheet with the same thickness, speed, fluids and gas density. Agreement of SPH with VOF would be cross-code consistency only: neither is validated against a measured breakup length, so both are UNVALIDATED.

Plan: (1) FJSPH Droplet or Standing_Column verification. (2) 2-D sheet with Induced_pressure at 1 atm air density (water-air, comparable to cold-flow data) and at 60 bar chamber density (4.87 kg/m3, assumption), E5 thickness and speed, two or more particle spacings. (3) The same sheet in interFoam. BSEP holds no validated atomisation model to compare with either way.

## Spec as sent to the Windows hosts (2026-12-12; supersedes the shorter text above where they differ)

The injector VOF CFD (E5 swirlers) and injector SPH (FJSPH sheet breakup) runs received a self-contained spec. Additions to the case text above: the tangential passages are straight cylinders (radius r_h) whose axes are perpendicular to the swirler axis and offset R_off, opening through the chamber wall at z_h = 2 r_h from the head wall; B and C passages are tangent to the chamber wall (R_off = R_n, R_c = R_off + r_h); chamber cylinder length L_c = 2 R_c (B, C) or d_s (A), 30 deg convergence, then the straight nozzle (all lengths assumptions). Case A1: n 8, r_h 0.74, R_off 2.45, R_c 3.35, R_n 1.75, l_h 2.96, L_c 6.7, l_n 7.0 mm; A2: n 4, r_h 0.43, R_off 3.25, R_c = R_n = 3.75, l_h 1.72, straight bore 22.5 mm. A: mass-flow inlet, dP = area-averaged total pressure at the inlet minus 101325; B and C: total pressure 1301325 Pa absolute at the passage inlets, outlet 101325 Pa. Wedge-axisymmetric inlet: band z_h +/- r_h on the chamber wall, u_r = mdot/(rho 2 pi R_c h), u_theta = U R_off/R_c with U the hole velocity (preserves angular momentum per unit mass). Exit profile: 40 radial bins on the nozzle exit plane. Sheet cases (S_vof, S_sph): 2-D planar sheet, top-hat inlet, domain 40 H x +/-10 H, sinuous seed v = a U sin(2 pi U t/lambda), a = 0.01, lambda/H = 4, 8, 14 plus unperturbed; water 1 atm, LOx 60 bar, IPA 60 bar; gas viscosity 1.8e-5 Pa s everywhere (not representative of hot gas); case IDs S_{vof|sph}_{water_1atm|lox_60bar|ipa_60bar}_{unp|l4|l8|l14}, files `{case}_sheet_scalars.csv` (`quantity,value,unit,mesh`). Predictions were not sent to either run.

### Disclosure: one measured value reached the CFD run (2026-12-12)

In a priority message to the VOF CFD run the measured Inj#1 inner discharge coefficient (0.357) was included in a parenthesis, in the line prioritising A1_3d. A correction asking the run to ignore it and to note any setup choice it might have influenced followed immediately. The A1 geometry, boundary conditions and meshes had been set from the spec before that message. Treat A1 CFD results as not strictly blind to that one number; no other measured or predicted value has been sent to either Windows host.

### Revised scope (2026-12-12, Ethan: results within hours, no multi-day runs)

All 3-D VOF sectors (A1_3d, A2_3d, B, C) are dropped for now. Run: A1_axi and A2_axi on coarse meshes, one medium mesh on A1_axi, stop when Cd is steady to 1e-3 (relative) over 1 ms and not before 2 fill times; B_water_axi and C_water_axi only if cheap; S_vof water _unp and _l8 coarse; FJSPH Droplet verification then one 2-D sheet (S_sph_water_1atm _unp and _l8, dx = H/15). Limit of the axisymmetric model: the imposed inlet band cannot contain the tangential-port entry loss, so A1_axi bounds rather than reproduces the measured Cd: axi Cd near the BSEP inviscid value would place the loss in the ports (needs one 3-D A1 sector to quantify); near the measured value, in the chamber and nozzle friction. A single 3-D A1 sector would be costed and requested only if the axi result points to the ports.

### B and C axisymmetric (added 2026-12-12)

B_water_axi and C_water_axi run on the original geometry (not the later 12 bar friction re-size), after A1_axi and only if the speed audit puts each at a few hours or less. An axisymmetric imposed-swirl inlet cannot be pressure driven, so the input is a mass flow: 0.1093 kg/s (B) and 0.1048 kg/s (C) per element, which are BSEP's inviscid water flows at 12 bar (a boundary-condition input taken from the prediction file). The outputs dP_Pa and Cd are then compared with the frozen predictions: a CFD dP away from 12 bar at that flow is the test. The re-sized swirlers are geometric scales (same A, same exit angle); an original-geometry CFD result transfers through A for the inviscid quantities, with a Reynolds-number difference for friction.

### SPH interim findings (2026-12-12, from the injector SPH run; code results, not yet scored)

- Build succeeded on WSL (g++ 13.3, system libraries, nothing installed); `src/Third_Party` was deleted upstream so the KD-tree adaptor came from the clone's git history. The stock Droplet example segfaults (legacy .bmap reader out of range); the JSON block format is used instead.
- Stock 2-D FJSPH fails a static-drop Laplace check (R 0.5 mm, dx = R/20, expected interior pressure sigma/R = 142.2 Pa for a 2-D drop): measured 0.2 +/- 0.4 Pa, ratio 0.001, because the pairwise surface-tension normaliser uses a 3-D (2H)^3 form. A patched normaliser gave 5.1 kPa (ratio ~36) from a cutoff/h mismatch; a self-consistent h = 2H version was being tested. Gate fixed before the re-test: ratio 0.9-1.1, stable over the last third; if not met, stop and report, no sheet runs with a failed code.
- Prediction 1 above (flat unperturbed sheet sits on the plate curve, Cp = 0) FAILED as the hedge allowed: the curvature selector puts a flat sheet parallel to the flow on the sphere branch, Cp = -1.25, a uniform suction on both faces. This may drive tensile-instability fragmentation; a control run with aero off will attribute any fragmentation. All SPH sheet results are from a locally patched code and cross-code only, UNVALIDATED.

### SPH result: gate failed, sheet cases NOT run (2026-12-12)

Gate (fixed before the re-test): static water drop, R = 0.5 mm, dx = R/20, no aero, interior pressure within 0.9-1.1 of sigma/R = 142.2 Pa and stable over the last third. Outcome, FJSPH 2-D, RK4, c = 20 m/s:

| Variant | Result |
|---|---|
| stock | 0.2 +/- 0.4 Pa, ratio 0.001 (the 2-D normaliser uses a (2H)^3 form) |
| 2-D lambda from the commented expression in Resid.cpp, force summed to 2H | 5.1 kPa and rising at 1.3 ms, ratio about 36 |
| same lambda, force cutoff h = 2H | dx = R/10, 9.8 ms: mean of each third 179 / 1639 / 5 Pa (ratios 1.29 / 11.8 / 0.04), last-third std 4.5 kPa, drift -1.9 kPa; dx = R/20 at 1.7 ms: ratios 3.8 / 7.4 / 7.7 |

No variant passed, so no sheet run was made, including the aero-off control, and no constants were tuned. The equation numbers were not checked against Nair & Poeschel (2018); the 2-D lambda is the expression commented out in FJSPH's own `Resid.cpp`. A two-radius fit was proposed after the failure and rejected as moving the gate. Other defects found: the stock Droplet example segfaults in the legacy .bmap reader; fixed-velocity inlet buffer indexing (`limits[jj]` vs `limits[block]`, wrong Rrho index); the RK solver compares its error with the Newmark residual, pinning CFL at 0.1. Files on the Windows PC, untouched: `%USERPROFILE%\Documents\injector_xcheck\fjsph_laplace_gate.txt`, `fjsph_local_patches.diff`, `fjsph_scripts\`. Conclusion: the team's FJSPH is not usable as shipped for 2-D surface-tension-dominated cases, and SPH is closed as a check for the E5 sheet; the sheet breakup check, if wanted, is the 2-D interFoam sheet (S_vof). The finding about the stock 2-D surface tension is for the code's owners (farg-bristol) to decide on; nothing was posted anywhere.

### SPH reopened (2026-12-12, Ethan: "Ok either fix sph or use a different one. Leave it up to the sph person to decide")

The SPH run chooses between (a) a clean-diff fix of FJSPH's 2-D surface tension and (b) another SPH code (for example PySPH), installed user-space in WSL only. Gates fixed before any testing, identical for either route: (1) static 2-D water drop, R = 0.5 mm, dx = R/20 and R/10, interior pressure within 0.9-1.1 of sigma/R (142.2 Pa), stable over the last third; (2) if cheap, n = 2 oscillation of the 2-D drop, omega^2 = 6 sigma/(rho R^3) (Rayleigh), frequency within 0.9-1.1 of it, at least 20 frames per period. Sheet runs only after both pass; no gate is relaxed after a failure; a route that fails its first gate stops. Compared against the 2-D interFoam S_vof reference only (BSEP holds no validated breakup model). Any sheet run without a gas model is a no-gas capillary/inertial test and no breakup comparison.

### SPH result, route (b) PySPH: gate 1 failed, closed (2026-12-12)

Declared before testing: PySPH 1.0b2 (compyle 0.9.1, Cython 3.3.2, numpy 2.5.5, g++ 13.3), venv in the WSL home, equation set of PySPH's own `examples/surface_tension/capillary_wave.py` (Adami, Hu & Adams 2010 continuum surface stress, number-density summation, TaitEOS per phase with its own rho0, common c0 = 20 m/s for drops, 10 U for sheets, quintic spline h = dx, PEC with TransportVelocityStep, fixed dt = 1.29e-7 s), explicit gas particles at the real density ratio 998.2/1.2, nothing tuned. Gate 1 (static drop, R = 0.5 mm, dx = R/10) FAILED: the drop blows up (gas speeds above 1e4 m/s by 5e-5 s, liquid density 307-841 kg/m3), so there is no pressure ratio. One genuine input error was found and fixed during the test (`MomentumEquationViscosityAdami` takes dynamic viscosity in `nu`; kinematic had been given); the blow-up was unchanged. The deviation from the declared setup was a 3-layer wall box instead of the periodic domain (PySPH's periodic domain manager segfaulted). PySPH's own ratio-1000 nondimensional example ran stable on the same build, so the build is sound; the declared equation set fails in the dimensional water/air regime (sigma/(rho_l c0^2 R) 3.6e-4 vs 1.25e-2 in the example, Oh 0.005 vs 0.11, nu_gas/nu_liq 15 vs 0.01; which of these matters was not investigated). Gate 2 not completed. Estimated sheet cost if it had passed: about 12 h per case on one thread at dx = H/15, about 8 h with the gas box cut to +/-3 H, over the 2 h budget. Files on the Windows PC: `%USERPROFILE%\Documents\injector_xcheck\pysph_gate.txt`, `pysph_scripts\`.

**Net SPH result: both routes (FJSPH and PySPH) failed their pre-set gates; no S_sph result exists and none is claimed.** The only sheet-breakup check left is the 2-D interFoam case S_vof, cross-code reference only and UNVALIDATED.

### SPH reopened as a verification ladder (2026-12-12, Ethan: "No I defo want sph working")

Goal: a working, verified SPH capability (more than a 2 h check); multi-day wall clock acceptable on the injector core share. Gates declared before running and left unmoved; a rung passes when met at both R/40 and R/80 (R/20 is reported but may fail). Water, R = 0.5 mm 2-D drop, R_eff = sqrt(A/pi). Rung (a): single-phase drop with surface tension: (a1) square-to-circle relaxation, final max/min radial extent from the centroid within 1.05; (a2) static Laplace pressure within 0.9-1.1 of sigma/R_eff, stable over the last third; (a3) n = 2 oscillation, omega^2 = 6 sigma/(rho R^3), within 0.9-1.1. Rung (b): same at density ratio 10:1. Rung (c): same at water/air 998.2/1.2 with a published high-density-ratio scheme named before testing (Rezavand et al. 2020 in SPHinXsys, or Hu & Adams 2006/2007 in PySPH). Rung (d): sheets (single-phase thinning first, labelled no-gas; then gas-loaded S_sph cases against the interFoam S_vof reference). The earlier failures (FJSPH, PySPH at R/10) remain on record. Code choice and installs: user-space only, sudo/apt packages are listed and go to Ethan.

**Install approval (2026-12-12):** Ethan, relayed: "yes approve apt installs if needed" (WSL Ubuntu system packages the chosen SPH code needs to build and run; nothing else; sudo password only typed by Ethan). Packages installed (to be filled from the SPH run's list): none recorded yet.

**SPH code and ladder revision (2026-12-12, before any SPHinXsys run).** Code: SPHinXsys (github Xiangyu-Hu/SPHinXsys, HEAD fe6c7ea, 2026-12-05), C++/TBB, high-density-ratio multiphase scheme of Rezavand, Zhang & Hu (2020 JCP), Hu & Adams continuum surface stress. Its surface tension exists only at a phase contact, so the single-phase rung (a) is replaced by a 1:1 two-phase rung. Ladder: (a') 1:1, (b) 10:1, (c) 998.2/1.2; the same three tests and gates (R/40 and R/80 must pass). Frequency gate for two fluids, declared before running: omega^2 = n(n^2-1) sigma/((rho_in + rho_out) R^3), n = 2 (the outer fluid's inertia changes it by 50 %, 9 %, 0.1 % at 1:1, 10:1, 830:1). Viscosities: (a') both 1.0016e-3 Pa s, (b) gas 2.0032e-5, (c) gas 1.8e-5. The single-phase sheet-thinning step is dropped; sheets only after (c). FJSPH single-phase track: optional, lowest priority, not a gate.

## Result: A1_axi coarse (Injector VOF, 2026-12-12; `data/verification/injector_cfd/cfd/A1_axi_scalars.csv`, scored by `tools/compare_injector_cfd.py` into `caseA_cfd_vs_bsep.csv`)

Ahn & Lee Inj#1 inner (closed type), water 285 K, imposed mdot 0.16221 kg/s, axisymmetric wedge with the imposed inlet band (no tangential-port entry loss), laminar, 40,624 cells, stopped on the Cd rule at 6.87 ms (3.08 fill times, window means 0.44072 / 0.44066), average over the last 2 ms (8.6 nozzle flow-throughs). Coarse mesh only so far: mesh change is reported once the medium mesh is run, as change; no uncertainty is quoted.

| Quantity | CFD (coarse) | BSEP inviscid (frozen) | CFD over BSEP | measured | CFD over measured |
|---|---|---|---|---|---|
| Cd | 0.4396 | 0.4427 | -0.7 % | 0.3569 (0.3540-0.3599; digitising residual 0.0007) | +23.2 % |
| dP at the flow, Pa | 732,273 | 725,454 | +0.9 % | 10.9 bar (digitised) | |
| film thickness at exit, mm | 0.5945 | 0.705 | -15.6 % | not measured | |
| air-core radius at exit, mm | 1.1555 | 1.045 | +10.5 % | not measured | |
| full cone angle 10-15 mm, deg (indicative; alpha-weighted centroid, sheet thinner than the cells) | 56.8 | 57.9 (exit-angle model, added 2026-12-12); 93.0 (frozen free-surface) | | 65.1 / 64.3 | -8.3 |

Readings. (1) With the port entry loss removed, the CFD Cd equals BSEP's inviscid Cd to 0.7 %: the chamber and nozzle friction that a laminar axisymmetric solve resolves does not account for the +23 % excess of BSEP (and of this CFD) over the measurement. By the criterion fixed beforehand (axi Cd near 0.44 puts the loss in the ports), the missing loss sits in the tangential ports, which an axisymmetric inlet cannot represent. (2) The film is thinner and the air core larger than BSEP's free-surface values by 16 % and 10 %, in the direction of the Skobelkin exit correction (exit filling 0.49 for BSEP's phi 0.64; the CFD filling is 0.56, between the two); this is the only observation of film and air core in this study, with no measurement to validate it against. (3) The near-exit half angle (5.4 deg) is not the far-field cone and is not scored; the 10-15 mm value is indicative only. Limits: laminar solver at film Reynolds number about 1.4e4 (no turbulence model, so wall friction in the nozzle film is not modelled as turbulent); wedge 5 deg; 0.5 mm nozzle lip assumption; lengths (hole 2 d_h, chamber d_s, 30 deg, nozzle 2 d_n) are assumptions, not data; one mesh. The CFD run had the measured Cd in a slip of mine before the setup was final (see the disclosure above); its Cd agrees with BSEP, not with that number, so there is no sign of anchoring.

**SPHinXsys build (2026-12-12):** fe6c7ea 2-D library plus `drop2d`, g++ 13.3 Release, built in the WSL home. User-space dependencies: oneTBB 2021.13.0, spdlog 1.14.1, Simbody 3.7 (system OpenBLAS/LAPACK); system Eigen 3.4 and Boost 1.83 already present. **No apt packages were installed.** Smoke run (1:1, R/20): 1264 water + 13136 gas particles, dt about 2e-6 s; start-up transient max |v| 1.6 m/s (Mach 0.43 at c0 = 3.82) from the lattice-cut interface, to be reported per run. Cost estimates on 1 thread: R/20 about 1 h for the three tests, R/40 about 8 h, R/80 about 64 h (about 16 h on 4); rung (c) much more because the gas capillary step dominates.

## Result: B_water_axi coarse (E5 LOx swirler, original 4-element geometry, water 293 K; scored into `e5_axi_cfd_vs_bsep.csv`)

Imposed 0.1093 kg/s per element (BSEP inviscid water at 12 bar, a boundary-condition input), axisymmetric imposed band, laminar, 38,882 cells, stop rule met at 6.12 ms (3.00 fill times, window means 0.19549 / 0.19541). No measurement exists for the E5 swirlers; the comparison is CFD against the frozen BSEP rows only. Coarse mesh only.

| Quantity | CFD | BSEP inviscid | CFD over BSEP inviscid | BSEP friction | CFD over friction |
|---|---|---|---|---|---|
| Cd | 0.1959 | 0.1945 | +0.7 % | 0.1629 | +20.3 % |
| dP at 0.1093 kg/s, bar | 11.88 | 12.00 | -0.9 % | 17.1 | -30.5 % |
| film at exit, mm | 0.3455 | 0.423 | -18.2 % | same | |
| air-core radius at exit, mm | 1.566 | 1.489 | +5.2 % | same | |
| full cone angle, 10-15 mm, deg (weak: sheet alpha 0.06 and 0.02, truncated at 15 mm) | 90.5 (indicative) | 89.3 exit-angle model; 120.7 frozen free-surface | | | |

Readings: as for A1, the CFD without port entry loss reproduces BSEP's inviscid Cd and dP (within 1 %). The friction model's extra drop (Cd 17 % lower) lives in the passage and port terms that an axisymmetric inlet cannot represent, so this run neither supports nor contradicts it. Film thinner (-18 %) and air core larger (+5 %) than the free-surface values, the same direction as A1 and as the Skobelkin exit correction, with no measurement to validate it against. The 10-15 mm cone angle of 90.5 deg is only indicative but sits at the exit-angle model (89.3), far below the frozen free-surface 120.7. Limits as for A1 (laminar at film Reynolds number about 1.5e4, wedge 5 deg, assumed lengths, one mesh).

## A1 3-D sector: approved and BSEP prediction frozen (2026-12-12, Ethan: "Yes run it")

A single 1/8 sector of A1 (Ahn & Lee Inj#1 inner) with the 8 tangential ports resolved, laminar, 4 ranks, after C and A2 axi, same geometry, lengths and stop rule as the axisymmetric run. BSEP predictions fixed BEFORE any 3-D result: `bsep_predictions_A1_3d_20261212.csv` (`tools/injector_cfd_predictions.py::a1_3d_rows`). The measured Cd (0.3569) was already known to the author, so these are not blind to it, only to the 3-D CFD.

| Quantity | BSEP inviscid | BSEP friction (l_in 1-4 r_in) | needed to reproduce measured Cd (BSEP's own structure) |
|---|---|---|---|
| Cd | 0.4427 | 0.4234-0.4265 | 0.3569 |
| dP at 0.16221 kg/s, kPa | 725 | 782-793 | ~1090 (measured, digitised) |
| port loss coefficient xi (dP_loss = xi 0.5 rho U_port^2, U_port = 11.79 m/s) | none | 0.86-1.02 | 5.68 |
| port pressure loss, kPa | none | 60-71 | 394 |
| film at exit, mm / air core, mm | 0.70 / 1.05 | same | |
| exit half angle, deg | 29.0 | 28.9 | |

CFD definitions: Cd uses the area-averaged total pressure over the port inlet face; port loss is the total pressure at the port inlet face minus the mass-flux-averaged total pressure of the liquid on the plane z = L_c (end of the cylindrical chamber), so it includes chamber-wall friction between them. Scoring: Cd, port loss, film, air core and cone angle against the measured Cd and the axisymmetric result. If the CFD reproduces the measured Cd, the implied port loss coefficient can be stated as CFD-derived, not measured, and the Cd it gives for the E5 swirlers likewise; it feeds the E5 injector orifice sizing only with that label.

**A1_3d run plan (2026-12-12, after the VOF run's cost estimate of about 40 h at the spec gas box, 851k cells):** option 2 accepted: gas box max cell 0.9 mm (576k cells in total; same chamber, port and nozzle mesh, wall cell 15.1 um, max non-orthogonality 68 deg at the port-chamber junction) and the initial condition mapped from the A1_axi coarse solution (the VOF run's own CFD result, with no port loss, so the 3-D flow must adapt). Stop rule for this case only: windows start at t >= 1 t_fill + 2 ms; stop when two consecutive 1 ms Cd window means agree within 1e-3 and the port loss coefficient within 2 %; if not met, continue to 3 t_fill and report that it was not. Cd, dP and xi logged every 0.1 ms. Cruder gas box makes the 10-15 mm spray angle indicative only. Estimated 14-23 h at 4 ranks. Port inlet projected area is 1.3 % below pi r_h^2; inlet velocity scaled to 11.94 m/s so the flow is exactly 0.0202763 kg/s; xi normalised with U_port 11.79 m/s. A1_3d starts as soon as 4 slots are free, ahead of C and A2 axi if that comes first.

### SPH rung (a') 1:1 at R/20 (SPHinXsys fe6c7ea, 1 thread; plots in `\\wsl$\Ubuntu-24.04\home\ethan\injector_sph\sx_runs\a1to1_*_R20\*_gate.png`, copied to `%USERPROFILE%\Documents\injector_xcheck\sphinxsys_results`), 2026-12-12

R/20 is reported and is no gate. (a1) square to circle, 40 ms: final max/min radial extent 1.009 (within 1.05); but the kinetic energy does not decay (liquid v_rms 0.37-0.38 m/s from 2 ms to 40 ms, max |v| 1.25-1.85 m/s, mach_max 0.49 against the declared 0.1). (a2) static Laplace, 15 ms: (p_in - p_out)/(sigma/R_eff) by thirds 1.379 / 1.370 / 1.390, last-third drift -0.020: stable but 38 % high, a systematic offset, not noise. Diagnosis from the SPH run, not acted on: v_rms about c0/10 and non-decaying fits acoustic energy trapped in the closed box and seeded by density-summation errors at the lattice-cut interface. Decision (mine): run a diagnostic (c0 = 3.82 vs 19 m/s, 3 ms) and an R/10 Laplace for the resolution trend; settings for R/40 and R/80 declared before running: particle relaxation (RelaxationStepInner) before t = 0, c0 unchanged at 3.82 m/s (re-declaring c0 from observed noise speeds rejected as feedback tuning). Gates unchanged (at R/40 and R/80); a failure at R/40 stops the rung without running R/80 or changing settings.

**SPH settings declared for the relaxed runs (2026-12-12, before any relaxed run):** relaxation as in SPHinXsys `test_2d_viscous_cream_drop`: level-set shapes for both fluid bodies, `RandomizeParticlePosition(0.25)`, `RelaxationStepInner` for a fixed 1000 steps per fluid body (the upstream count, no residual criterion), walls on the exact lattice, physical time from t = 0 with zero velocities; c0 stays 3.82 m/s (a C0 override exists for diagnostic A only). Upstream sanity reference: `test_2d_square_droplet` regression data is water kinetic energy only (no Laplace check), and its KE also does not decay (v_rms about 0.64 U_ref persists at Laplace number about 400; ours is about 36,000). Open risk for gate a3: the 5 % ellipse oscillation has a velocity amplitude of about 0.03 m/s against noise v_rms 0.38 m/s; the signal-to-noise ratio of the (Ixx - Iyy) signal is to be reported before a3 is scored.

**SPH rung (a') R/20 unrelaxed, remaining results (2026-12-12; R/20 reported, not gating):** (a3) n = 2 ellipse, 16 ms, 3.39 periods, 62 frames per period: fitted frequency / theory = 0.882 (zero-crossing estimate 0.938): outside the 0.9-1.1 window, not gating at R/20. Fitted damping 292 1/s at omega 1170 rad/s against the physical 2-D viscous 2n(n-1)nu/R^2 of about 16 1/s: numerical dissipation about 18 times the physical value; the undamped sqrt(omega^2 + lambda^2) is 0.91 of theory. The gate as declared uses the fitted (damped) frequency. Signal to noise: the moment signal is clean (spectral peak over the median 6.1e6, amplitude over residual rms 77), so a frequency can be fitted at 5 % amplitude. Diagnostic A (R/20 circle, 3 ms, t > 1 ms): c0 = 3.82 gives v_rms 0.370 m/s, Laplace ratio 1.336 (frame std 0.245); c0 = 19 gives v_rms 0.299, ratio 1.63 (std 1.85). The velocity noise does not scale with c0 (it sits at U_ref = sqrt(sigma/(rho R)) = 0.38 m/s), which fits surface-tension spurious currents, not trapped acoustics; the earlier acoustic hypothesis is withdrawn, and the pressure noise (rho c v) rises about 4x at the higher c0. c0 stays 3.82 m/s.

## 2026-12-13: E5 IPA swirler re-sized (A changed), case C2, and a regeneration slip

**What changed upstream.** E5 was re-baselined (L* 1.2 m, contraction 5) and the IPA swirler re-sized at the 2.3x-basis fuel temperature (402.02 K, rho 681 kg/m3; `tools/e5_injector_fuel_temp.py`, `data/e5/e5_injector_fuel_temp.csv`). The stage-fixed-core sizing pins the IPA air core to the LOx post (R_n,LOx + 0.5 mm), so a change in fuel density changes the IPA geometry other than by a scale: A = R_in R_n / (n r_in^2) moves from 9.101 (frozen case C, 475.3 K) to 10.005 (+9.9 %); the BSEP free-surface full cone angle from 136.6 deg to 137.9 deg, the exit-model full angle from 110.3 deg to 112.1 deg. The LOx swirler is unchanged (A 3.480 in both). Consequences:

- **B (LOx 4-element) still represents E5.** The 12 bar friction re-size is x1.0921 on every length at the same A; B_water_axi results transfer through A (Reynolds number differs for friction only).
- **C no longer represents the E5 IPA swirler.** C was frozen at A 9.101. It stays valid as a model-verification case at that A, but nothing from it transfers to the new IPA swirler except through the BSEP sensitivity to A, which is the thing under test. A new case **C2_water_axi** replaces it as the E5-relevant one; C_water_axi (A 9.101) is demoted to optional and is run only if C2 is already running and slots are free.

**C2 geometry (unscaled, inviscid-sized at the 402.02 K fuel density; the friction re-size is this x1.1322, same A):** 3 ports, R_n = R_in = 2.7454 mm, r_in 0.5011 mm, l_in 1.5034 mm, l_n 5.4909 mm, R_vc 3.2466 mm, A 10.0046. Water 293.15 K, rho 998.2, mu 1.0016e-3. File `e5_swirler_geometry_C2.csv`.

**Frozen C2 predictions (2026-12-13, before any C-case CFD result; `bsep_predictions_C2_20261213.csv`):** imposed water flow (boundary-condition input, BSEP inviscid water at 12 bar) 0.09499 kg/s per element. Inviscid: Cd 0.0820, dP at that flow 12.00 bar, film 0.334 mm, air core 2.412 mm, exit-model full angle 112.1 deg, free-surface full angle 137.9 deg. Friction (l_in default): Cd 0.0638, dP at the same flow 19.77 bar (Re_in 5.4e4).

**Slip, disclosed.** The prediction tool read `data/e5/design_point_60bar.json`, which was overwritten on 2026-12-13 08:19 with the 541 K re-baseline (it held 475.3 K when the predictions were frozen). My rerun at 08:35 to add C2 therefore overwrote the frozen `bsep_predictions.csv` and `e5_swirler_geometry.csv` with 541 K-basis IPA rows (LOx rows unchanged). There is no git history. Restoration: the frozen IPA geometry was still in my notes and in the pre-run printout (R_n 2.767556340164416 mm, mdot per element unchanged), so I solved the fuel temperature that reproduces it (T = 475.30732593868 K, agreeing with the 475.3 K and rho 559.5, mu 8.21e-5 quoted in this document), pinned the tool to a frozen copy of the design point (`design_point_frozen_20261212.json`; the tool no longer reads the live file) and regenerated. Checks: the reconstructed LOx rows are identical to the original; the B-case BSEP values scored on 2026-12-12 (Cd 0.194528 inviscid, 0.162928 friction, film 0.4226 mm, imposed flow 0.1093 kg/s; `e5_axi_cfd_vs_bsep.csv`) and the C imposed flow (0.1048 kg/s) are reproduced exactly. The original md5 (5d8cb29e...) cannot be reproduced byte for byte (the unrounded original temperature is unknown beyond about 13 digits); the new reference md5 is 15f1951361d25611515496fd2da5b126. No CFD or SPH result had been scored against the IPA rows, and the other frozen IPA values quoted in this document were not individually re-checked. Nothing here changes a result already reported.
