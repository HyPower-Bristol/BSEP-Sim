# Fast axisymmetric CFD (inviscid nozzle flow and plume)

**Code:** `bsep_sim/cfd/euler2d.py`.
**Tests:** `tests/test_cfd_euler2d.py`.
**Verification script:** `tools/verify_euler2d.py`, which writes `data/verification/euler2d/*.csv`.

**Status:**
- **Nozzle flow (injector face to exit): VERIFIED for what it models.** Uniform flow is preserved to 2e-14. A conical source flow converges at order 1.93-1.98. A Mach 2.5 cone shock (Taylor-Maccoll) is reproduced to 4e-5 in surface pressure. The discharge coefficient of three symmetric-arc nozzles and the JPL nozzle matches the repo's derived inviscid series to 1.7e-6 to 7e-5 after grid extrapolation. JPL wall pressure: rms difference 0.0077 in p/p_t over 283 taps, all of it plain residual (no fitting).
- **Against our own OpenFOAM runs (test case A, TC-A, same gas): the inviscid result is above the viscous one** by 0.56 % in mass flow, 2.0 % in vacuum thrust and 2.1 % in 1-atm thrust, and below it by 2.4-3.2 kPa in mean exit pressure. That is the sign and size one expects from a boundary layer, but this code has no way to show that the whole gap is the boundary layer.
- **Plume: UNVALIDATED, and it does not converge.** The solver runs for p_e/p_amb from 0.4 to 3 without failing, and the first shock diamonds near the exit look right, but the Euler plume (Mach disc, free shear layer) never settles. Every plume result carries `PLUME_NOT_STEADY`. The position of the first normal shock was compared with two measured points of a conical nozzle at exit Mach number 1.5 (NASA TR R-6): −8 to +1 % at `fast`, within 1 % at `fine` ([nozzle and plume CFD](../verification/plume-cfd.md)). On the demo nozzle the first shock at `fast` is 6 % upstream of the OpenFOAM case, which is itself up to 10 % off on a measured jet. Two points at one Mach number are no validation of the plume. Treat the plume picture as one state of an unsteady iteration. The nozzle numbers (mass flow, thrust) are converged and do not depend on it.
- **No viscosity, no boundary layer, no combustion.** It cannot give wall heat flux, friction loss or separation.

## What it solves

Steady Euler equations for a perfect gas (one gamma, R, total pressure and temperature given) in axisymmetric form, on a body-fitted grid from the injector face to the nozzle exit, optionally continued by a plume block into quiet ambient gas.

- Inlet: subsonic, total pressure and temperature, axial flow (characteristic form). Wall: slip. Outlet: extrapolated where supersonic, back pressure `p_amb` where subsonic (this subsonic-outlet path is not verified).
- Scheme: HLLC flux (Toro, Spruce and Speares 1994, with Davis wave speeds), second-order MUSCL with the van Albada limiter, a 4-stage Runge-Kutta with local time steps and implicit residual smoothing, grid sequencing 2:1. The axis source term uses the exact cell geometry, which is what makes uniform flow exact and keeps the axis free of odd-even noise.
- Plume block: matched to the nozzle exit with ambient cells around it. Reconstruction drops to first order at shocks and shear layers; a resolved shear layer is Kelvin-Helmholtz unstable and the iteration never settles with it.
- Constant-area chamber: only the last 3 radii of cylinder before the first wall curvature are solved. An inviscid constant-area chamber carries a uniform state, so the rest is filled with the first solved column (block `chamber_fill`). Solving the whole 250 mm chamber made the pseudo-time iteration stall on acoustic modes.
- Two grid levels (`fast`: 28 cells across the radius at the end, `fine`: 56), each started from the coarser one.

```python
from bsep_sim.cfd import solve, from_engine, to_grid, plot
f = solve(contour, p0=60e5, T0=2772.7, gamma=1.169358, R=325.6035, p_amb=101325.0, plume=True, quality="fast")
f = from_engine(engine_result, plume=True)     # gamma, R, T0 as tools/gas_side_2d_pack.py
x, r, mach = to_grid(f, "mach", 800, 200)      # NaN outside the flow; mirror=True by default
plot(f, "mach", "mach.png", xlim=(-0.06, 0.24), rmax=0.07)
```

`FlowField` holds `blocks` (corner arrays `x`, `r` and cell arrays `mach, p, T, rho, speed, u, v`; extra key `name`: `chamber_fill`, `nozzle`, `plume`), `wall` (`x, p, mach, T` along the nozzle wall, extrapolated to the wall), `summary` and `flags`. `summary` also has the per-level history (`levels`), `residual_nozzle`, `residual_plume` and `mdot_imbalance`. Flags: `NOT_CONVERGED`, `PLUME_NOT_STEADY`, `SUBSONIC_EXIT`, `SEPARATION_LIKELY` (exit wall p / p_amb below 0.4, Summerfield; the solution itself stays attached), `POSITIVITY_FIX_n`, `PLUME_ONE_GAMMA`. Divergence raises.

![TC-A Mach number, nozzle and plume](img/fast_cfd/tca_mach.png)

TC-A at 60 bar, gas of the OpenFOAM runs, `fast`, 1 atm. The exit flow is far from uniform (static pressure 41 kPa on the axis, 127 kPa at the wall), so the plume has a strong first diamond that closes on the axis near x = 150 mm. View cropped at x = 240 mm: beyond it the plume is the unsteady part.

## Verification

Every row is code minus reference. Nothing is tuned.

| Check | Result |
|---|---|
| Uniform axial flow, distorted grid, axis, two-block interface | max normalised residual 2.0e-14 |
| Conical source flow, Mach 2, 4 grids (10 to 80 cells across) | L1 Mach error 2.5e-3, 6.6e-4, 1.7e-4, 4.3e-5; observed order 1.93, 1.95, 1.98. Pressure order 1.68, 1.83, 1.89 |
| Taylor-Maccoll cone, M = 2.5, 15 deg, gamma 1.4, 30 / 60 / 120 cells | shock angle 28.535 / 28.517 / 28.448 deg against 28.455; cone p / p_inf 1.80653 / 1.80521 / 1.80527 against 1.80519; cone Mach 2.11771 / 2.11796 / 2.11791 against 2.11793 |
| Cd, symmetric arcs, gamma 1.345, grids 14 / 28 / 56 | see below |
| TC-A vs OpenFOAM, `fine` | see below |
| JPL TR 32-415 wall pressure | see below |
| Grid convergence, TC-A | see below |

**Discharge coefficient** against `cd_inviscid_toroidal` (corrected series, `bsep_sim/nozzle/discharge.py`). Cd = mdot / ideal 1-D mass flow. The extrapolated value is a Richardson extrapolation of the three grids.

| Case | Cd fine | Cd extrapolated | series | fine - series | extrapolated - series |
|---|---|---|---|---|---|
| R = r_c/r_t = 1 | 0.989815 | 0.990044 | 0.990116 | -3.0e-4 | -7.2e-5 |
| R = 2 | 0.996224 | 0.996333 | 0.996336 | -1.1e-4 | -2.9e-6 |
| R = 4 | 0.998811 | 0.998845 | 0.998847 | -3.6e-5 | -1.9e-6 |
| JPL 30-15 (R = 1.996) | 0.996231 | 0.996325 | 0.996323 | -9.2e-5 | +1.7e-6 |

The measured Cd of that nozzle (Back 1965, Fig. 6, viscous, stated accuracy 1 %) is 0.9868, so the inviscid code is 0.0094 above it. A slender case, R = 8, did not converge (residual 1.1e-3) and is left out.

**TC-A against the OpenFOAM adiabatic runs** (`data/verification/gas_side_2d/results/key_numbers.csv`; gamma 1.169358, R 325.6035, T0 2772.711 K, 60 bar). The README of those runs lists edge and profile files, but the results folder has none (no wall or edge pressure or Mach), so only these scalars can be compared.

| Quantity | `fast` | `fine` | OpenFOAM range | fine minus range |
|---|---|---|---|---|
| mdot [kg/s] | 0.858880 | 0.858873 | 0.8536-0.8547 | +0.0042 to +0.0053 |
| thrust, vacuum [N] | 2198.7 | 2200.4 | 2151.8-2162.8 | +37.6 to +48.6 |
| thrust, 1 atm [N] | 2003.9 | 2005.6 | 1958.9-1969.4 | +36.2 to +46.7 |
| exit mean p [Pa] | 94680 | 94391 | 96783-97633 | -2392 to -3242 |

The exit mean pressure is the area-weighted value at the exit plane, extrapolated from the last two columns.

**Grid convergence, TC-A** (nj = cells across the radius): mdot 0.858514 / 0.858867 / 0.858873 kg/s and vacuum thrust 2193.39 / 2198.66 / 2200.39 N for 14 / 28 / 56 (1246 / 4984 / 19936 cells). `fast` minus `fine`: mdot -7.4e-6 (relative), thrust -7.9e-4. Thrust order 1.6. The mdot order (5.8) is meaningless because the last difference is already 6e-6.

**JPL TR 32-415** (30-15 nozzle, gamma 1.345, 283 taps from the 9 runs at p_t >= 100 psia, separated taps left out; geometry rebuilt from the printed stations, so the printed A/A* differ from the contour by up to 6 % in the convergent part). Residual = solver minus data in p/p_t, measured wall pressure is viscous.

| Section | taps | mean | rms | max abs |
|---|---|---|---|---|
| convergent | 90 | -0.0075 | 0.0106 | 0.0222 |
| throat (+-0.3 r_t) | 26 | +0.0032 | 0.0104 | 0.0279 |
| divergent | 167 | -0.0015 | 0.0048 | 0.0172 |
| all | 283 | -0.0030 | 0.0077 | 0.0279 |

Compared at equal local area ratio instead of equal z/L, the convergent mean is -0.0026 and the overall rms 0.0082 (`jpl_summary.csv`).

![JPL wall pressure, solver and data](img/fast_cfd/jpl_wall_pressure.png)

**Timings** on an M2 (10 cores shared with other work), TC-A: `fast` nozzle 8.5-9.6 s (1442 iterations, 4984 cells), `fine` nozzle 48-56 s (2743 iterations, 19936 cells), `fast` nozzle plus plume 25 s (10912 cells, not converged).

**Plume sweep** (JPL nozzle, p_e/p_amb = 0.4, 0.7, 1, 2, 3, `fast`, `plume_sweep.csv`): 25-28 s each, no failures. Plume residual 0.098, 0.051, 0.036, 0.0050, 0.0026 (none below 1e-4, so none flagged converged). Positivity repair was needed in 79 cells at p_e/p_amb = 2 and 260 at 3.

## Limits

- No viscosity: no boundary layer, no friction, no separation. `SEPARATION_LIKELY` only warns when the inviscid exit wall pressure is below 0.4 p_amb.
- The plume does not converge (above). A resolved vortex sheet is unstable, so shear layers are first order and smeared. A strong Mach disc or a Mach reflection on the axis also does not settle.
- One gamma. The ambient gas is the exhaust gas at 300 K, so entrainment and the mixing layer are not those of air. Flag `PLUME_ONE_GAMMA`.
- Back pressure is applied only to subsonic outlet cells. A subcritical test against quasi-1-D flow did not converge, and a shock cannot enter the nozzle from a supersonic start. Treat `SUBSONIC_EXIT` results as unsupported.
- Cells are limited to aspect ratio 2. Aspect ratios of 3 and above went unstable in tests with the long chamber.
- The throat of a nearly straight nozzle (R = 8) converges slowly and stalled.
- The inviscid gas has no real-gas, finite-rate or two-phase behaviour.

## Files

`data/verification/euler2d/`: `freestream.csv`, `conical_source.csv`, `taylor_maccoll.csv`, `discharge.csv`, `tca_vs_openfoam.csv`, `grid_convergence.csv`, `jpl_wall_pressure.csv`, `jpl_summary.csv`, `plume_sweep.csv`, `timing.csv`.
