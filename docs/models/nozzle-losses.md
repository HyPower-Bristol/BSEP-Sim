# Delivered sea-level Isp: boundary-layer and kinetic losses

!!! note "Given divergence efficiency, and the E5 example"
    For a parabola bell, a `chamber.lambda_div` given in the config now takes priority over the SP-125 Figure 4-12 node (`engine/analysis.py`). The current E5 design gives 0.9964, worked out by the 2-D flow solver on the fine grid, because the chart does not reach this bell (area ratio 7.5, 56.4 mm long). The optimiser and the live server clear a stored `lambda_div` when the bell's area ratio or shape changes, because the value belongs to the bell it was worked out for. The E5 example below used `configs/e5_60bar_2kN.yaml`, the first 60 bar design (bell area ratio 9.07, 9 channels at 65 degrees and not split, no measured heat-load table, no silica layer), with the chart value 0.99. Current numbers are on [main design decisions](../e5/decisions.md).

**Code:** `bsep_sim/nozzle/losses.py` (boundary layer), `bsep_sim/nozzle/kinetics.py` (finite-rate chemistry), wired in `engine/analysis.py` (`_losses`), switched on by a `losses: {}` block in the config. **Tests:** `tests/test_nozzle_losses.py`. **Sources:** [Powell TM 33-548](../sources/nozzle/powell-tm33-548-and-gri-mech30.md), Bartz 1955 ([source note](../sources/hotgas/bartz1955.md)), GRI-Mech 3.0.

**Status: off by default (results unchanged without the block). Code VERIFIED against hand values and limits. UNVALIDATED for LOx/IPA: there is no measured boundary-layer or kinetic loss for this propellant in the repository. Both numbers are model estimates with stated limits, not uncertainties.**

## What the delivered number is

Isp_sl,delivered = c* CF / g0, with CF = CF_divergence (SP-125 lambda, already in `isp_sl_div`) - dCF_kinetics - dCF_boundary-layer. c* is the delivered c* (eta_c* is still an input, not predicted; injector mixing and vaporisation losses live inside it). Summary keys: `isp_sl_delivered`, `d_isp_bl`, `d_isp_kin`, `eta_kin`, `eta_kin_frozen_bound`, `bl_theta_exit_mm`, `bl_delta_star_exit_mm`, `bl_cd_displacement`.

## Boundary layer

Real nozzle thrust is the thrust of the inviscid flow in the contour pushed in by the displacement thickness, less the momentum the layer lacks, plus the exit pressure on the thin annulus the layer occupies (Powell, JPL TM 33-548, App. A Eq A-1, printed p54, checked on the page image):

F_vac = F_inv(eps') - 2 pi r_e (rho_e u_e^2 theta_e - p_e delta*_e) cos(a_e).

Powell takes theta and delta* from a boundary-layer program (TBL, MABL, BLIMP), none of which is held. Here they come from Bartz's 1955 integral momentum equation (Eq 17, 1/7-power profiles, shape parameters Eqs 45-51, skin friction Eq 16 with 0.0228), integrated from the injector face along the real contour with the regen march's hot-wall temperature. Powell's own chart method (his Ref 1 App. B) is not held.

**Hand calculation.** For T_w/T0 = 1 and M = 0 the shape parameters are exact fractions: theta/delta = 7/72 and delta*/theta = 9/7 = 1.286 (the textbook 1/7-power value). In a constant-area duct the equation is d(theta^1.25)/dx = q = const, so theta = (q x)^0.8 in closed form; the code reproduces that to 0.2 %. For the exit: momentum term = 2 (r_e/r_t)(theta_e/r_t)(p_e/p_c) gamma M_e^2 = 2 x 3.012 x (0.1468/8.214) x 0.01385 x 12.72 = 0.0190 in CF, matching the code (0.0188-0.0199 with the cos a_e and throat-area factors). Tests: `test_shape_parameters_*`, `test_constant_area_duct_closed_form`, `test_e5_boundary_layer_decrement_hand_assembly`.

**E5 (60 bar, 2 kN, regen wall temperature).** theta_e = 0.147 mm, delta*_e = 0.32 mm, delta*_t/r_t = 0.25 % (throat Cd from displacement 0.9944). Loss 1.05 % of vacuum CF, 3.0 s of Isp. Varying the wall ratio T_w/T0 from 0.3 to 0.6 moves the loss between 1.24 % and 0.93 %.

**Limits.** The layer is assumed turbulent from the injector face (Bartz case 1); Delta/delta = 1 in the shape parameters (Bartz's own simplification); the core is 1-D isentropic at the gamma that reproduces CEA's exit pressure; no mass addition from film or wall; no laminarisation check at the throat (the existing SP-8124 K criterion flags it elsewhere). This is a first-principles estimate, not a fit; its accuracy is unknown.

## Kinetics

Quasi-1D reacting flow of H, H2, O, O2, OH, H2O, CO, CO2 along the real contour area, from an equilibrium start at A/A* = 1.05, with GRI-Mech 3.0 rates and NASA-7 thermodynamics read from the files in `data/external/web-primaries/BERKELEY__gri-mech30/` (14 reactions by their exact printed lines, third-body efficiencies as printed, reverse rates from equilibrium constants). Efficiency = vacuum thrust per mass flow, finite-rate over equilibrium; the equilibrium reference is the same march with rates x1e5, so the two use identical thermodynamics.

**Hand checks.** (1) The equilibrium reference reproduces CEA's own vacuum Isp (303.4 against 303.5 s, test limit 0.2 %): this checks the thermo data, the energy equation and the area march independently of the rates. (2) At the CEA equilibrium state every forward rate is within 20 % of its reverse rate (the two codes' thermo differ slightly): this checks the reverse rates. (3) Rate scaling 0, 0.1, 1, 10, 1000 gives eta rising monotonically from the frozen bound to 1. (4) The frozen bound (0.7 % loss) is below CEA's frozen-from-chamber gap, as it must be.

**E5.** eta_kin = 0.9962 (loss 0.38 %, 1.0 s); frozen-from-throat bound 0.9930. A small loss, as expected at 60 bar.

**Limits.** GRI-Mech 3.0 is validated for 1000-2500 K, 0.01-10 atm flames; 60 bar and 3000 K are outside that. No HO2, HCO or carbon-chain channels (under 0.1 % of the products); O+CO(+M) uses the printed LOW constants without a Troe fit (it is Lindemann in the source too). Equilibrium is assumed up to just past the throat. Pressure and area are not perturbed by the finite rates. Nitrous oxide (N species) is refused.

## E5 delivered Isp (configs/e5_60bar_2kN.yaml, eta_c* 0.94 input)

| | s |
|---|---|
| ideal CEA 1-D, sea level | 259.99 |
| + divergence (SP-125, lambda 0.99) | 257.34 |
| - boundary layer | -3.01 |
| - kinetics | -0.99 |
| **delivered, sea level** | **253.34** |

The earlier 257 s omitted both losses. At fixed r_t the delivered thrust is 1949 N (2000 N is the ideal-nozzle sizing target; hitting 2.0 kN delivered needs about 1.3 % more throat area). Whether 253 s is a record-class number depends on eta_c* = 0.94, which is not predicted here.
