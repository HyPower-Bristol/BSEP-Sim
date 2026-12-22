---
stage: cooling
about:
  Code: "`bsep_sim/cfd/gas_wall.py`"
  Tests: "`tests/test_cfd_gas_wall.py`"
  Validation: "`tools/validate_gas_wall.py` writes `data/verification/gas_wall/*.csv`; the tables are in [gas-wall validation](../verification/gas-wall-validation.md)"
  Hand checks: "`tools/gas_wall_handcalc.py`, `data/verification/gas_wall/handcalc.csv`"
---
# Fast gas-side wall heat flux (Euler edge and integral boundary layer)

This model gives the heat flux from the gas to the wall along the whole nozzle in one run of the 2-D Euler solver, with an integral boundary layer on top of the computed wall pressure.

## Status

The model is UNVALIDATED for combustion gas, because no measured combustion-gas heat flux was available to score it. Two comparisons were made with nothing tuned.

- **JPL TR 32-415, heated air, 700 stations.** The mean error in q is +1.8 % with a mean absolute error of 19.0 %. The 1-D isentropic edge on the same contour gives +8.3 % and 21.0 %.
- **RANS solutions with two turbulence models.** The solver is low by 25 % (SA) and 11 % (SST) on average over the wall. SA is itself 37 % above SST at the throat.

The layer is assumed to start at the injector face.

## What it solves

The heat flux q(x) from the combustion gas to the wall along the whole nozzle wall, injector face to exit, in the time it takes to run the 2-D Euler solver once. Two stages:

1. The steady axisymmetric Euler solution of [the fast 2-D gas flow](fast-cfd.md) gives the inviscid wall pressure, including the curvature of the throat arcs and the non-uniform exit flow.
2. That pressure sets the edge of the integral boundary layer of [the gas-side integral model](heat-gas-integral.md). The march in `bsep_sim/heat/gas_integral.py` is called unchanged. Only the edge differs from `IntegralGas`, which takes Mach number and mass flux from the 1-D area ratio.

The result carries the 1-D-edge march next to it (`*_1d` arrays), on the same grid, wall temperature and gas, so the effect of the Euler edge can be read off directly.

## Model

Edge state. With uniform p0 and T0 and no shocks the wall streamline is isentropic, so the Euler wall pressure fixes everything else:

- ln p is interpolated from the Euler wall points to the march grid (PCHIP; the end values are held in the uniform chamber, the last half cell is extrapolated linearly).
- The other edge quantities follow from the wall pressure.

    \[
    M = \sqrt{ \frac{2}{\gamma-1} \left[ \left( \frac{p_0}{p} \right)^{(\gamma-1)/\gamma} - 1 \right] }, \qquad T = T_0 \left( \frac{p}{p_0} \right)^{(\gamma-1)/\gamma}, \qquad \rho = \frac{p}{R T}, \qquad U = M \sqrt{\gamma R T}
    \]

- The Euler near-wall Mach number and temperature are linear extrapolations from the first two cell rows. They are returned as `mach_euler` and `T_euler` and are not used: the wall-adjacent row carries a numerical entropy layer behind a sharp expansion (TC-A: total pressure 12 to 19 % below p0 downstream of the throat arc), which the wall pressure does not. The Mach number from the wall pressure agrees between the `fast` and `fine` meshes to 0.3 % in the divergent part (x = 20 to 50 mm), the extrapolated one to 1.5 %.
- The wall pressure is clipped at 0.9999 p0 so a numerical stagnation spike cannot send M to zero.

Boundary layer. Momentum and energy thickness equations, closures, entrance and constants are those of the integral model, with `n = 0.1`, adiabatic-wall properties, \(Re_{\theta}\) = 425 at the injector face. The march starts at x_injector on a grid of 2 n_steps + 1 points (default 1601).

Heat flux.

\[
q = St \, \rho_e U_e c_p (T_{aw} - T_w), \qquad T_{aw} = T_0 \, \frac{1 + Pr^{1/3} \frac{\gamma-1}{2} M^2}{1 + \frac{\gamma-1}{2} M^2}
\]

The wall temperature is the gas-side surface temperature. It is convective gas-side heat flux only: no radiation, roughness factor, deposit or ratio table.

Mass flux basis. Both marches use the Euler / isentropic mass flux of the single gas at p0, T0, which is the ideal single-gamma flow (TC-A: 0.7933 kg/s from the CFD contour). `analyze` uses the CEA \(c^*\) times \(\eta_{c^*}\) flow (0.7844 kg/s), 1.1 % lower.

Wall temperature (`tw`). A scalar, a callable x → K, arrays (x, T), `"engine"` (the gas-side surface temperature of the cooling march of an `EngineResult`: hot wall plus q times the deposit and coating resistance), or `None` (the engine's wall if it has one, else 0.25 T0, flagged `WALL_ASSUMED`). The result does not iterate with the cooling march: the engine's own `integral` gas side does that, with the 1-D edge.

Two-way (`two_way=True`, `iterations`). The wall is moved by the displacement thickness \(\delta^* = H \theta\) of the last march, the Euler solution is repeated on the displaced contour, and the march is repeated on the true wall with the new edge. Details that matter:

- δ* is Gaussian-smoothed over one throat radius (`SMOOTH_RT`, a numerical choice made for robustness before any comparison: 0.5 and 2 radii move the displaced mass flow of the B1 case by −0.2 % and −0.5 %). Unsmoothed, the jump of H at the end of the barrel puts a kink in the displaced wall and the wall pressure there rings.
- Upstream of the Euler start the chamber stays exactly cylindrical (δ* held at its value at the start of the solved region), otherwise the Euler solver would solve the whole barrel, which it cannot do (see [fast CFD](fast-cfd.md)).
- With a cold wall H is negative in the accelerating layer (the dense near-wall gas carries more mass flux than the edge). The displacement is then outward: the throat gets larger and the mass flow rises. On the B1 case the displaced Euler mass flow is within 0.1 to 0.4 % of the SA mass flow and 0.3 to 0.8 % of the SST one, for smoothing widths of 0.5 to 2 throat radii (see validation).
- The second Euler solve on the displaced wall often stalls at a residual of 1e-5 to 4e-5. It is flagged `EULER: NOT_CONVERGED`. The heat flux changes by 0.1 to 0.3 % between passes.

## Use

```python
from bsep_sim.cfd.gas_wall import solve_gas_wall
g = solve_gas_wall(engine_result)                          # engine contour, gas, and its cooled wall
g = solve_gas_wall(contour, tw=900.0, gas=dict(p0=..., T0=..., gamma=..., R=..., mu0=..., pr=...))
g = solve_gas_wall(engine_result, two_way=True, iterations=1, quality="fine")
g.arrays()        # dict of arrays for plotting
g.summary, g.flags, g.flow   # numbers, flags, the FlowField
```

`solve_gas_wall(source, tw=None, *, gas=None, flow=None, re_theta0=425.0, n=0.1, cf_model="adiabatic", two_way=False, iterations=1, quality="fast", n_steps=800, progress=None, cancel=None)`.

`progress(frac, msg)` is called between stages and inside the Euler iterations. `cancel()` is polled at the same points and a true return raises `GasWallCancelled`. An exception raised by either callable propagates, so the server's `ctx.check()` can be passed as `progress`. `flow` accepts an already solved `FlowField` for the same contour and gas (first pass only), which makes a change of wall temperature or layer start cost the march only (0.03 s).

Arrays in `arrays()` (SI, all on the march grid `x`): `x, r, mach_edge, p_edge, T_edge, rho_u_edge, tw, T_aw, h, q, st, cf, re_theta, theta, phi, H, delta_star, mach_euler, T_euler` and the 1-D-edge march as `mach_1d, rho_u_1d, T_aw_1d, h_1d, q_1d, st_1d, cf_1d, re_theta_1d, theta_1d, H_1d, delta_star_1d`.

Summary keys: `q_peak, x_q_peak, q_peak_1d, x_q_peak_1d, q_throat, q_throat_1d, Q_wall, Q_wall_1d, Q_wall_to_throat, enthalpy_flow, Q_over_enthalpy, mdot_ideal, mdot_euler, wall_cell_pt_dev, wall_row0_pt_dev, re_theta_min, euler_iterations, euler_converged, passes, wall_source, quality, two_way_history, seconds, seconds_euler, seconds_march`.

Flags: `WALL_ASSUMED`, `START_ASSUMED` (always), `UNVALIDATED` (always), `FAST_MESH` (quality `fast`), `WALL_ENTROPY` (total pressure one row off the wall departs from p0 by more than 3 %), `RE_THETA_LOW` (below the 600 of the JPL layers), `SHAPE_CLIPPED`, `TWO_WAY`, and the Euler flags prefixed `EULER:`.

Time on TC-A (M2, machine under heavy load from other jobs): `fast` one-way 11.3 s (Euler 11.1 s, boundary-layer march 0.03 s), `fast` two-way with one displacement pass 26 s, `fine` one-way 52 s. The cooling march that supplies the wall temperature is a separate 12 to 15 s.

## Verification

Every difference is code minus reference and nothing is tuned. Full tables in [gas-wall validation](../verification/gas-wall-validation.md).

| Check | Result |
|---|---|
| TC-A against the RANS (B1, SA and SST, isothermal wall, CFD's own contour, gas and wall temperature), all 429 wall faces | mean q difference −25.0 % (SA) and −10.8 % (SST); mean absolute difference 25.0 % and 23.4 %. With the 1-D edge: −22.3 % and −6.2 %, 25.6 % and 30.4 % |
| Same, throat band (−5 to +5 mm) | −15.9 % (SA), +23.5 % (SST); 1-D edge −1.4 % and +47.6 % |
| Same, divergent beyond +20 mm | −30.4 % and −16.9 %; 1-D edge −44.3 % and −33.5 % |
| TC-A total wall heat, RANS 349.6 (SA) and 368.2 kW (SST) | 260.0 kW (−25.6 % and −29.4 %) |
| TC-A mass flow, two-way, RANS 0.8150 (SA) and 0.8177 kg/s (SST) | inviscid Euler 0.7922; displaced 0.8155 (+0.06 % and −0.27 %) |
| JPL TR 32-415 heat flux, 700 stations, mean error in q | Euler edge +1.8 %, 1-D edge +8.3 %; mean absolute 19.0 % against 21.0 % |
| JPL wall pressure \(p/p_{t}\), 283 taps, rms | Euler 0.0076, 1-D isentropic at the contour area 0.0330 |
| Hand calculation, TC-A throat, convergent and divergent station | edge state of the 1-D march to 1e-4 away from the throat; h against flat plate and Bartz explained below |

## Hand calculation

An independent calculation at three TC-A stations, `tools/gas_wall_handcalc.py`. It uses no solver code. Formulas:

1. Edge state by the isentropic area-Mach relation, solved by bisection. \(T\), \(p\), \(\rho\), \(U\) and \(T_{aw}\) then follow as above.

    \[
    \frac{A}{A^*} = \frac{1}{M} \left[ \frac{2}{\gamma+1} \left( 1 + \frac{\gamma-1}{2} M^2 \right) \right]^{\frac{\gamma+1}{2(\gamma-1)}}
    \]

2. Bartz 1957, with \(D_* = 2 r_t\), \(r_c = 4 r_t\) and \(q = h (T_0 - T_w)\).

    \[
    h = \frac{0.026}{D_*^{0.2}} \, \frac{\mu_0^{0.2} c_p}{Pr^{0.6}} \, G^{*\,0.8} \left( \frac{D_*}{r_c} \right)^{0.1} \left( \frac{A^*}{A} \right)^{0.9} \sigma, \qquad G^* = p_0 \sqrt{\frac{\gamma}{R T_0}} \left( \frac{2}{\gamma+1} \right)^{\frac{\gamma+1}{2(\gamma-1)}}
    \]

    \[
    \sigma = \left[ \frac{1}{2} \frac{T_w}{T_0} \left( 1 + \frac{\gamma-1}{2} M^2 \right) + \frac{1}{2} \right]^{-0.68} \left( 1 + \frac{\gamma-1}{2} M^2 \right)^{-0.12}
    \]

3. Flat plate with the reference temperature of Eckert. The run length \(s\) is the arc length of the wall from the injector face, and \(q = h (T_{aw} - T_w)\).

    \[
    T^* = T \left[ 1 + 0.5 \left( \frac{T_w}{T} - 1 \right) + 0.22 \left( \frac{T_{aw}}{T} - 1 \right) \right], \qquad Re^* = \frac{\rho^* U s}{\mu^*}
    \]

    \[
    St^* = 0.0296 \, Re^{*\,-0.2} Pr^{-2/3}, \qquad h = \rho^* U c_p St^*
    \]


Gas, contour and wall temperature are the B1 pack (`data/verification/gas_side_study/send`). Solver values are the `fast` run of the validation.

| | Convergent, A/A* 2.0 | Throat, x = 0 | Divergent, A/A* 3.0 |
|---|---|---|---|
| x [mm], wall T [K] | −14.56, 912 | 0, 1062 | +14.79, 802 |
| M, hand / solver 1-D edge / solver Euler edge | 0.3119 / 0.3119 / 0.3138 | 1.000 / 1.010 / 1.105 | 2.410 / 2.410 / 2.317 |
| ρU [kg/m²s], hand / 1-D / Euler | 1871 / 1871 / 1882 | 3743 / 3742 / 3704 | 1248 / 1248 / 1399 |
| \(T_{aw}\) [K], hand / 1-D / Euler | 2768.8 / 2768.8 / 2768.7 | 2735.6 / 2734.9 / 2728.3 | 2625.0 / 2625.0 / 2632.2 |
| h [W/m²K], Bartz hand | 13115 | 23140 | 8060 |
| h, flat plate hand (Eckert) | 10303 | 16477 | 5835 |
| h, solver 1-D edge / Euler edge | 7163 / 7193 | 11934 / 11680 | 3494 / 3879 |
| q [MW/m²], solver Euler edge | 13.36 | 19.46 | 7.10 |
| q, RANS SA / SST | 21.31 / 15.05 | 22.17 / 16.16 | 10.21 / 7.74 |
| q solver (Euler) / Bartz hand | 0.55 | 0.49 | 0.45 |
| h solver (Euler) / flat plate hand | 0.70 | 0.71 | 0.66 |

Edge state. Away from the throat the hand and the 1-D march agree to 4e-5 in M (the difference is the grid interpolation). At the throat the 1-D value 1.010 comes from interpolating the march grid linearly across the sonic point (grid values 1.000 at x = −0.07 mm and 1.027 at +0.12 mm), where M − 1 varies as the square root of the area excess; the march itself takes M = 1 at A/A* = 1. The Euler edge differs from the hand value by the 2-D flow: +0.6 % in M at the convergent station, +10 % at the throat (the wall Mach number is above 1 at x = 0 because the downstream arc has radius 0.382 \(r_{t}\)), and −3.9 % in M at the divergent station, where ρU is 12 % above the 1-D value because the wall flow is slower than the 1-D flow of the same area. The hand calculation cannot predict these; they are what the Euler stage adds.

Heat transfer. The solver is 0.45 to 0.55 of the Bartz value, the ratio found in every earlier comparison of the integral method with Bartz ([gas-side integral](heat-gas-integral.md): 0.57 to 0.61 for TC-A). The solver is 0.66 to 0.71 of the flat-plate value. The ratio follows from the closures, with the solver's own φ/θ and \(Re_{\theta}\): \(h_{\mathrm{solver}}/h_{\mathrm{flat}}\) = (φ/θ)^−0.15 · (\(Re_{\theta}\),solver/Re_θ,flat)^−0.25 · (T_aw/T)^−0.6 · [Pr^(2/3)/(1 + √(Cf_φ/2) · 5(Pr − 1 + ln((5Pr+1)/6)))] · (T*/T). At the convergent station these factors are 0.872, 1.416, 0.995, 0.853 and 0.668, product 0.699 against the solver ratio 0.698. At the throat: 0.843, 1.482, 0.949, 0.841, 0.732, product 0.730 against 0.709. In words: the energy thickness is 2.5 to 3.1 times the momentum thickness (cold wall, accelerating flow) and lowers St; the von Karman analogy at Pr 0.64 lies below the Colburn form; the accelerated layer is much thinner than a flat plate of the same run length (\(Re_{\theta}\) 3200 to 4500 against 9500 to 22000), which raises Cf; the solver has no cold-wall property enhancement (it uses \(T_{aw}\) properties), where the reference-temperature method raises ρ* over the edge value by T/T* = 1.50 and 1.37 at the convergent and throat stations. At the divergent station the product is 0.587 against 0.665 for the Euler edge and 0.599 for the 1-D edge: the factors are evaluated at the hand (1-D) edge state, so they match the 1-D march (2 % apart) and not the Euler march, whose edge Mach number is 3.9 % lower.

Against the RANS the solver (Euler edge) is 0.63, 0.88 and 0.70 of SA and 0.89, 1.20 and 0.92 of SST at the three stations. The flat-plate hand value is 0.90, 1.24 and 1.04 of SA and 1.27, 1.71 and 1.37 of SST; it has no history and is not a prediction.

## Limits

- The edge comes from a perfect-gas Euler solution with one γ. The inviscid wall pressure ignores the boundary layer except in the two-way option.
- The thin-boundary-layer equations are applied through a throat arc of radius 0.382 \(r_{t}\). The edge Mach number there changes from 1.1 to 1.7 within 1 mm, which is not a slowly varying edge. No data decide whether the march is valid there.
- Mesh. At quality `fast` q changes by up to 17 % within 5 mm downstream of the throat and by up to 10 % at the barrel-to-convergent junction against `fine` (TC-A; 2 % or less elsewhere). Flag `FAST_MESH`. The Euler wall pressure in the cells next to a sharp expansion carries numerical entropy (see Model), and `WALL_ENTROPY` reports the second row.
- The start of the layer at the injector face is an assumption (\(Re_{\theta}\) = 425). The RANS starts from uniform flow with zero thickness; the solver is 25 % below it in the barrel (SA) and 33 % below (SST). \(Re_{\theta 0}\) = 100 and 1500 move the whole-wall mean difference to −23.7 % and −29.0 % (SA); n = 0 to −29.5 %.
- Heat flux is the gas-side convective value at the supplied surface temperature. No radiation, roughness, deposit, film or injector effects. Frozen gas, constant \(c_{p}\), Pr and γ at the stagnation state, μ ∝ T^0.6.
- Mass flux is the ideal single-gamma flow at p0, T0 (1.1 % above the `analyze` flow for TC-A).
- Two-way: see Model. One displacement pass is the default; the second Euler solve may not converge (flagged).
- The wall temperature is an input. The coupling with the 3-D channel sector is in [coupled gas side and channel sector](fast-coupled.md); the result is not iterated with the engine's own cooling march, and it is not wired into `engine.analysis`.
- The cold-wall displacement thickness comes from the 1/7-power closures with the Crocco density; it has not been compared with a measured δ* for cooled combustion gas. The mass-flow agreement above is one case.

## Server task `gas_wall`

`tier3.run_task("gas_wall", cfg, params, ctx)`, in `bsep_sim/server/cfd_tasks.py`. Params: `quality` (`fast` or `fine`), `two_way` (bool), `iterations` (1 to 3), `tw` (`"engine"`, the default when the config has a cooling circuit, or a wall temperature in K). Progress and cancel go through `ctx`. Result keys: `x_mm`, `r_mm`, `q_MW_m2` and `q_1d_MW_m2` (Euler and 1-D edge), `h`, `h_1d`, `T_aw`, `tw`, `mach_edge`, `mach_edge_1d`, `p_edge_bar`, `re_theta`, `cf`, `st`, `delta_star_mm`, `H`, plus `summary`, `flags` and `basis`. All arrays share the length of `x_mm`.

## TC-A on the contraction 5 and contraction 7 chambers

The Euler-edge solver was run on the TC-A contraction 5 chamber (the chamber of the runs) and on a contraction 7 chamber, and its convective heat flux was compared with the config's own gas side (Bartz times the ratio table, with the deposit layer), both at the metal wall temperature of the config's cooling march. Output: `data/verification/gas_wall/tca_basis_*.csv` and `tca_basis_summary.csv`. 11 s per chamber. The contraction 7 table is the contraction 5 table carried by position (`data/gas_side/tca/tca_design.csv`).

Solver heat flux over table heat flux, mean in each band:

| Band | Contraction 5 | Contraction 7 |
|---|---|---|
| 0 to 20 mm from the injector | 0.76 | 0.73 |
| 20 to 60 mm from the injector | 0.78 | 0.76 |
| barrel, 60 mm to the cylinder end | 0.75 | 0.75 |
| convergent (x/r_t -3 to -0.6) | 1.03 | 1.14 |
| throat, |x| < 5 mm | 0.89 | 0.94 |
| divergent 5 to 20 mm | 0.82 | 0.86 |
| divergent beyond 20 mm | 0.62 | 0.65 |
| whole wall | 0.77 | 0.78 |
| total wall heat [kW] solver / table | 170 / 220 | 137 / 173 |

What this shows:
- **Barrel level.** The solver sits 25 % below the table in the barrel on both chambers, and the ratio changes by 0 to 3 % between them. The carried table follows the same change of barrel heat flux with chamber diameter as the solver (both fall 12 % from contraction 5 to 7). The solver's own level in the barrel is 25 % below the SA RANS and 33 % below SST on contraction 5 (B1 table above), so the 25 % is the known offset of this solver against RANS and says nothing against the table's level. The check is of the scaling between chambers only, and the scaling is the same.
- **Injector end.** On contraction 7 the first 20 mm are 5 % lower against the table than on contraction 5 (0.73 against 0.76). The boundary-layer start (\(Re_{\theta}\) 425 at the injector face) is an assumption and no CFD covers this region, so this is a difference between two solver runs, not a comparison with a reference.
- **Cylinder-to-cone junction.** The solver has a heat-flux dip of 35 to 50 % over 4 mm at the junction (contraction 7: 4.3 table, 2.2 solver at x = -31.8 mm; contraction 5: 3.3 solver against 5.1 table at -24.5 mm). The RANS of contraction 5 has the same dip (SA 8.0 to 6.2 MW/m2, SST 8.8 to 7.6 over the same stretch, 24 and 14 %), the solver's is 27 %. The carried table has a dip of 5 to 12 %, so the table underestimates this feature on both chambers, and on contraction 7 its position follows the carried coordinate.
- **Convergent.** The solver is 14 % above the table on contraction 7 against 3 % on contraction 5: the table is relatively lower on the longer, more slowly contracting cone. The Euler edge gives the pressure gradient there; whether the heat flux in that band is right is not tested for this contraction.
- **Divergent beyond 20 mm.** 0.62 to 0.65 on both; the solver's divergent offset against RANS in B1 is -17 to -44 %.

## Files

`bsep_sim/cfd/gas_wall.py`, `tests/test_cfd_gas_wall.py`, `tools/validate_gas_wall.py`, `tools/gas_wall_handcalc.py`. `data/verification/gas_wall/`: `b1_tca_stations.csv`, `b1_tca_summary.csv`, `b1_tca_integrals.csv`, `b1_tca_timing.csv`, `b1_two_way_smoothing.csv`, `tca_b1_solver_profile.csv`, `jpl_stations.csv`, `jpl_summary.csv`, `jpl_taps_edge.csv`, `jpl_taps_summary.csv`, `handcalc.csv`.
