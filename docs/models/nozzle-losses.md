---
stage: nozzle
about:
  Code: "`bsep_sim/nozzle/losses.py` (boundary layer), `bsep_sim/nozzle/kinetics.py` (finite-rate chemistry), wired in `engine/analysis.py` (`_losses`), switched on by a `losses: {}` block in the config"
  Tests: "`tests/test_nozzle_losses.py`"
  Sources: "[Powell TM 33-548](../sources/nozzle/powell-tm33-548-and-gri-mech30.md), Bartz 1955 ([source note](../sources/hotgas/bartz1955.md)), GRI-Mech 3.0"
---
# Delivered sea-level Isp: boundary-layer and kinetic losses

These two models estimate the thrust lost to the boundary layer on the nozzle wall and to chemistry that is too slow to stay in equilibrium.

!!! note "Given divergence efficiency"
    For a parabola bell, a `chamber.lambda_div` given in the config takes priority over the SP-125 Figure 4-12 node (`engine/analysis.py`). A value worked out by the 2-D flow solver on the fine grid is the usual source, because the chart does not reach short bells. The optimiser and the live server clear a stored `lambda_div` when the bell's area ratio or shape changes, because the value belongs to the bell it was worked out for. The demo engine uses the chart value 0.99.

## Status

The losses are off by default, and results are unchanged without the `losses` block. The code is VERIFIED against hand values and limits. The models are UNVALIDATED for LOx/IPA, because no measured boundary-layer or kinetic loss is held for that propellant pair. Both numbers are estimates.

## What the delivered number is

\[
I_{sp,sl,delivered} = \frac{c^* C_F}{g_0}, \qquad C_F = C_{F,divergence} - \Delta C_{F,kinetics} - \Delta C_{F,boundary\ layer}
\]

The divergence term is the SP-125 value already in `isp_sl_div`. \(c^*\) is the delivered \(c^*\) (\(\eta_{c^*}\) is still an input, not predicted; injector mixing and vaporisation losses live inside it). Summary keys: `isp_sl_delivered`, `d_isp_bl`, `d_isp_kin`, `eta_kin`, `eta_kin_frozen_bound`, `bl_theta_exit_mm`, `bl_delta_star_exit_mm`, `bl_cd_displacement`.

## Boundary layer

Real nozzle thrust is the thrust of the inviscid flow in the contour pushed in by the displacement thickness, less the momentum the layer lacks, plus the exit pressure on the thin annulus the layer occupies (Powell, JPL TM 33-548, App. A Eq A-1, printed p54, checked on the page image):

\[
F_{vac} = F_{inv}(\varepsilon') - 2 \pi r_e \left( \rho_e u_e^2 \theta_e - p_e \delta^*_e \right) \cos \alpha_e
\]

Powell takes \(\theta\) and \(\delta^*\) from a boundary-layer program (TBL, MABL, BLIMP), none of which is held. Here they come from Bartz's 1955 integral momentum equation (Eq 17, 1/7-power profiles, shape parameters Eqs 45-51, skin friction Eq 16 with 0.0228), integrated from the injector face along the real contour with the regen march's hot-wall temperature. Powell's own chart method (his Ref 1 App. B) is not held.

**Hand calculation.** For \(T_w/T_0 = 1\) and \(M = 0\) the shape parameters are exact fractions, \(\theta/\delta = 7/72\) and \(\delta^*/\theta = 9/7 = 1.286\) (the textbook 1/7-power value). In a constant-area duct the equation is \(d(\theta^{1.25})/dx = q\) with \(q\) constant, so \(\theta = (q x)^{0.8}\) in closed form. The code reproduces that to 0.2 %. For the exit the momentum term in \(C_F\) is \(2 (r_e/r_t)(\theta_e/r_t)(p_e/p_c) \gamma M_e^2\). The code matches it once the \(\cos \alpha_e\) and throat-area factors are included. Tests: `test_shape_parameters_*`, `test_constant_area_duct_closed_form`, `test_demo_boundary_layer_decrement_hand_assembly`.

**Demo engine (40 bar, 3 kN, regen wall temperature).** \(\theta_e = 0.143\) mm, \(\delta^*_e = 0.329\) mm, \(\delta^*_t/r_t = 0.16\) % (throat Cd from displacement 0.9968). The loss is 0.0136 in CF, which is 2.09 s of Isp.

**Limits.** The layer is assumed turbulent from the injector face (Bartz case 1); Delta/delta = 1 in the shape parameters (Bartz's own simplification); the core is 1-D isentropic at the gamma that reproduces CEA's exit pressure; no mass addition from film or wall; no laminarisation check at the throat (the existing SP-8124 K criterion flags it elsewhere). This is a first-principles estimate, not a fit; its accuracy is unknown.

## Kinetics

Quasi-1D reacting flow of H, H2, O, O2, OH, H2O, CO, CO2 along the real contour area, from an equilibrium start at A/A* = 1.05, with GRI-Mech 3.0 rates and NASA-7 thermodynamics read from the files in `data/external/web-primaries/BERKELEY__gri-mech30/` (14 reactions by their exact printed lines, third-body efficiencies as printed, reverse rates from equilibrium constants). Efficiency = vacuum thrust per mass flow, finite-rate over equilibrium; the equilibrium reference is the same march with rates x1e5, so the two use identical thermodynamics.

**Hand checks.** (1) The equilibrium reference reproduces CEA's own vacuum Isp (303.4 against 303.5 s, test limit 0.2 %): this checks the thermo data, the energy equation and the area march independently of the rates. (2) At the CEA equilibrium state every forward rate is within 20 % of its reverse rate (the two codes' thermo differ slightly): this checks the reverse rates. (3) Rate scaling 0, 0.1, 1, 10, 1000 gives eta rising monotonically from the frozen bound to 1. (4) The frozen bound (0.7 % loss) is below CEA's frozen-from-chamber gap, as it must be.

**Demo engine.** \(\eta_{\mathrm{kin}}\) = 0.9969 (loss 0.31 %, 0.71 s) and the frozen-from-throat bound is 0.9968. The loss is small at 40 bar.

**Limits.** GRI-Mech 3.0 is validated for 1000-2500 K, 0.01-10 atm flames; 60 bar and 3000 K are outside that. No HO2, HCO or carbon-chain channels (under 0.1 % of the products); O+CO(+M) uses the printed LOW constants without a Troe fit (it is Lindemann in the source too). Equilibrium is assumed up to just past the throat. Pressure and area are not perturbed by the finite rates. Nitrous oxide (N species) is refused.

## Demo engine delivered Isp (`configs/demo_3kN_40bar.yaml`, eta_c* 0.93 input)

| | s |
|---|---|
| ideal CEA 1-D, sea level | 231.15 |
| + divergence (SP-125, lambda 0.99) | 228.81 |
| - boundary layer | -2.09 |
| - kinetics | -0.71 |
| **delivered, sea level** | **226.01** |

At fixed \(r_{t}\) the delivered thrust is 2933 N. The 3000 N target is the ideal-nozzle sizing value, so a delivered 3.0 kN needs about 2.3 % more throat area. The delivered Isp depends on \(\eta_{c^*}\) = 0.93, which is an input and is not predicted here.
