# Vehicle and flight: atmosphere, aerodynamics, equations of motion, flutter, dispersion

**Code:** `bsep_sim/flight/` (`atmosphere.py`, `aero.py`, `vehicle.py`, `trajectory.py`, `flutter.py`, `dispersion.py`, `config.py`, `engine_history.py`, `recovery.py`, `apogee.py`). Vehicle files: [vehicle import](vehicle-import.md). **Commands:** `bsep flight`, `bsep vehicle`, `bsep apogee`. **App:** stage 10, Vehicle.
**Tests:** `tests/test_flight_{atmosphere,aero,trajectory,flutter,dispersion}.py`, `tests/test_flight_vehicle_stage.py`, `tests/test_vehicle_import.py`.
**Validation tools:** `tools/validate_flight_atmosphere.py`, `tools/validate_flight_aero.py`, `tools/validate_flight_apogee.py`; outputs in `data/validation/flight_*.csv`.
**Source extraction notes:** `docs/sources/flight/` (incl. `VERIFICATION.md`).

Status in one line: atmosphere VERIFIED against its source tables; Barrowman/Niskanen aerodynamics VALIDATED only on a small sounding-rocket wind-tunnel set with residuals reported below (subsonic CP error up to 7 percent of body length); the equations of motion VERIFIED analytically and by momentum conservation; blind apogee prediction is BLOCKED by missing inputs; anything liquid-vehicle (powered base drag, slosh, rail dynamics at 3 km scale) is UNVALIDATED.

## 1. Atmosphere (`atmosphere.py`)

U.S. Standard Atmosphere 1976, NASA-TM-X-74335 (NTRS 19770009539), 0 to 86 km geometric, kinetic-temperature items to 80 km. Geopotential `H = r0 Z/(r0+Z)`, `r0 = 6 356 766 m` (Eq 18); molecular-scale temperature piecewise linear in `H` (Table 4 base heights 0, 11, 20, 32, 47, 51, 71 km; gradients -6.5, 0, +1, +2.8, 0, -2.8, -2 K/km); pressure Eq 33a (gradient) and 33b (isothermal); `rho = P M0/(R* T_M)` with `R* = 8.31432 J/(mol K)`, `M0 = 28.9645` (sum of Table 3 constituents, 28.96451); `a = sqrt(gamma R* T_M/M0)`, `gamma = 1.4`; viscosity by Sutherland (Eq 51) with `beta = 1.458e-6`, `S = 110.4 K`. The scan prints `S = 110 K` in the constants table, but the printed viscosity tables (Table III, Z = 3000 and 4000 m) are reproduced only with 110.4, so 110.4 is used (a source-internal inconsistency, flagged in the code). Any altitude outside the range raises `AtmosphereRangeError`.

**Verification** (`tools/validate_flight_atmosphere.py`): 14 rows of printed Table I (SI, H from 0 to 84.5 km; T, P, rho) plus two Table III rows (a, mu, nu). Rows read from page images. Maximum relative residual 6.9e-5 (rho at 80 km; the rest are below 4e-5; T exact), against a printed precision of five significant figures. The small systematic negative residual above 60 km is below engineering significance and is not tuned out.

## 2. Aerodynamics (`aero.py`)

All equations are from Barrowman (1967, NASA/TM-2001-209983) and Niskanen (2013, OpenRocket technical documentation); equation numbers are in the docstrings.

* Body: normal-force slope `CNa = 2 (A_aft - A_fore)/A_ref` and `x_cp = x0 + (l A(l) - V)/(A(l) - A(0))` per component (Barrowman 3-1, 3-2, 3-8...); ogive, ellipsoid, cone and tabulated profiles; volume and wetted area by quadrature of the profile.
* Fins: Barrowman Eq 3-6 (Diederich) `CNa_1 = 2 pi AR/(2 + sqrt(4 + (AR beta/cos Gc)^2))` with `AR = 2 s^2/A_fin`, times `N/2` (Eq 3.53) and the multi-fin multiplier (Niskanen 3.54); body interference `K_T = 1 + r_t/(s + r_t)` (Niskanen 3.56). Barrowman's printed Eq 3-96 is non-physical as transcribed (`VERIFICATION.md`), so it is not used. Fin CP at the quarter-MAC point for subsonic flow; for `0.5 <= M <= 2` Niskanen's quintic (Eqs 3.35-3.36) shifts it, solved from its constraint set.
* Supersonic fins: Busemann third-order strip theory with tip Mach-cone halving, valid only when the leading edge is supersonic (raises otherwise). The thesis expression for K3 conflicts on a `-12 M^2` term between sources (open item); the coded form follows the one consistent with the Busemann limit tested in `test_supersonic_fin_slope_approaches_ackeret` for K1 only. Supersonic body CP is taken equal to the subsonic one (Niskanen).
* Body lift at angle of attack: Galejs `K = 1.1` crossflow term, on by default, off at `alpha = 0` (slopes only).
* Validity: Barrowman is subsonic. Mach 0.8 to max(1.2, leading-edge-supersonic Mach) raises `ValidityError` unless `allow_transonic=True`, which linearly interpolates and sets `transonic_interpolated` (UNVALIDATED regime). Angle-of-attack guard `alpha_max` (default 30 deg) raises in flight. After burnout, a vehicle flight lets it pass below 300 Pa of dynamic pressure, because a vehicle turning over at apogee passes any angle with next to no air force on it. The result says when that happened.
* Drag (Niskanen 3.4, App. B): skin friction `Cf = 1/(1.5 ln Re - 5.6)^2` (fully turbulent default, declared a priori; roughness-limited and compressibility corrections 3.78-3.84; Barrowman Cf optional), nose pressure drag (cone and ogive correlations), boattail (3.88), fin leading/trailing-edge and thickness drag (3.89-3.93), base drag (3.94, exit area subtracted while powered), parasitic (3.95-3.96). Barrowman uses 0.09 as the subsonic compressibility coefficient and Niskanen 0.1 (a genuine source difference, Niskanen is the default). Alpha dependence of axial force is not modelled (the polynomial coefficients are not printed in the text read).
* Pitch damping: Barrowman-style rotary damping moment coefficient from body and fins (`pitch_damping_moment_coeff`).

### Held-out wind-tunnel validation (`tools/validate_flight_aero.py`)

Data: NASA TN D-4013 (Ferris 1967) Figs 11-12 (M 0.60 to 1.20; centre of pressure and base-corrected axial force) and TN D-4014 (Babb and Fuller 1967) Fig 7 (M 1.5 to 4.63; centre of pressure), on Arcas Robin models of fineness 18.2 and 23.8. Geometry from D-4013 Fig 1 (nose profile table, boattail, four trapezoidal fins; fin planform read from the drawing to about +/-0.03 d, thickness not taken, so double-wedge fin thickness drag is omitted). No parameter was fitted. Source-stated data uncertainty: `xcp` figure-read resolution +/-1.5 percent of body length; CA reading +/-0.015 (measurement +/-0.004 per source). Centre of pressure at `alpha = 0`:

| Regime | n | mean residual (pred - data), percent body length | max abs | status |
|---|---|---|---|---|
| M <= 0.8 (Barrowman valid) | 8 | +3.0 | 7.3 | VALIDATED with this residual; model over-predicts CP aft |
| 0.8 < M <= 1.2 (interpolated) | 14 | +5.7 | 13.0 | DIAGNOSTIC, not a validated regime |
| M >= 1.5 (Busemann + Niskanen CP) | 12 | +1.3 | 4.2 | VALIDATED with this residual |

The subsonic over-prediction (CP too far aft, i.e. optimistic static margin) is larger than the data resolution; likely contributors (untested here) are the fin geometry read from the drawing, the boattail, and tunnel/transition effects; the residual is therefore reported as is and should be used as the model error for static-margin screening on this class of body. Axial force: with fins off, long model residuals are within -0.01 to +0.035 (about the reading uncertainty); short model -0.01 to -0.10 (worst at M = 1). With fins on the model under-predicts CA_corr by 0.05 to 0.34 (mean -17 percent, max -49 percent at M = 1, where the transonic drag rise is not captured); the omitted fin thickness drag explains part of it, the rest is unresolved. Drag below M = 0.8 is therefore usable to roughly the +/-0.05 CA level seen here; do not use the drag build-up in the transonic regime.

## 3. Mass and engine coupling (`vehicle.py`)

`Engine(time, thrust, mdot, exit_area, nozzle_station, ...)` takes user or engine-module arrays (piecewise linear; zero outside the table). `Tank` (cylindrical, liquid settled at the aft outlet under axial acceleration, no slosh), `Grain`, `Lump` and `MassModel` build total mass, CG, and axial/transverse inertia about the reference point `O` (parallel-axis theorem, thin-shell and solid-cylinder inertias) with exact time derivatives; propellant outflow must equal the engine mass flow (else it raises). Not modelled: pressurant mass, feed-line propellant momentum, slosh coupling (NASA SP-106 pendulum/spring models exist in the sources but are not coupled; UNVALIDATED for a pressure-fed vehicle).

<a id="engine-history"></a>

## Engine history (`engine_history.py`)

`bsep flight FLIGHT.yaml --engine ENGINE.yaml` flies the vehicle on an engine design. The thrust and the two tank outflows against time come from one of these:

| Source | Command | What it is |
|---|---|---|
| design point held | `--burn 8` | constant for the burn time |
| start, burn and shutdown | `--profile transient` | the Pc and flow curves of the engine's `transient` block (ramp, table or measured shape), the same ones the start-up cooling run is given |
| throttle plan | `--schedule plan.csv` | columns `t_s`, `pc_bar` and optionally `of`, straight lines between rows. A tank blow-down table can be given this way |
| outside table | `--thrust table.csv` (no `--engine`) | columns `t_s`, `thrust_N`, `mdot_ox`, `mdot_fuel` and optionally `test_ambient_pa` |

Thrust is quasi-steady. At each instant F_vac = k CF_vac(Pc, O/F) Pc A_t, with CF_vac from CEA on the fixed nozzle. k is the delivered over ideal vacuum thrust coefficient of the design point and is held. In flight the thrust is F_vac - p_a A_e, not below zero. In a throttle plan the flow is Pc A_t / c*, with c* scaled from the design point by CEA. In a start-up the flows are those of the profile, so oxidiser that leads the ignition leaves the tank without thrust.

The clock starts at the first propellant flow. The vehicle stays on the pad until the thrust exceeds its weight along the rail.

**UNVALIDATED.** No measured flight and no throttled thrust history is held. Not included: the extra thrust of a separated nozzle (the time spent below full flow at the pad is printed), filling of the chamber, and a c* efficiency that changes with Pc.

## Tank sizing

`--size-tanks 0.05` loads and sizes the two tanks for the burn: mass = the integral of the flow, volume = mass / density / (1 - ullage), length = volume / (pi r^2) for a flat-ended cylinder. Radii and outlet stations stay as given. Tanks that overlap, reach outside the body or are wider than it are named in the notes. Without sizing, a burn that needs more than a tank holds is refused.

## Staging and recovery

The top-level blocks of a flight config are the top stage. `boosters` lists the stages below it from the top down, so the last one fires first. Each has body sections, fins, dry masses, two tanks or a solid `grain`, an engine, and the delays from burnout to separation and from separation to the next ignition. The whole stack flies with its own mass, centre of gravity and aerodynamics. At separation the state of the upper vehicle carries on unchanged and the empty stage is taken away. There is no separation impulse, and the air load while the stages part is not modelled.

`recovery` lists drag devices with a diameter, a drag coefficient and an opening event: apogee, an altitude on the way down, or separation (for a lower stage). The descent is a point mass with gravity, wind and the drag of the body and every open device:

`m dv/dt = -m g - (rho / 2) |v - w| (v - w) sum(Cd A)`

A device opens at once. Its opening load is X q Cd A with q just before opening, and X is an opening factor you give (1 = none). Inflation time and swinging are not modelled. The body's own drag area is its nose-first value at Mach 0.3, so a body that tumbles falls slower than shown before the first device opens. A part with no device, or whose device never opens, falls to the ground this way.

`checks` holds limits you set: speed off the rail, static margin up to burnout, acceleration, first descent rate, landing speed and landing distance. No launch site's rule is built in. Take the numbers from the rules in force where you launch.

- Every limit that is set has a row. A row whose value could not be worked out reads **NOT CHECKED** with the reason, for example a descent rate when no parachute opens.
- The descent limits apply to the top stage and to every stage that is dropped.
- Tanks or a grain that overlap, reach outside their stage or are wider than the body fail, in every stage. A tank that reaches into the nose is compared with the outside of the nose there. Wall thickness is not taken off.
- Every fin set has a flutter row. It fails outside the safe side of the chart and reads NOT CHECKED without a shear modulus. Enter it as Fin shear modulus under the fins.
- The stage reads Pass only when at least one limit is set and every row passes. `bsep flight` returns 1 when a row fails or a limit that is set was not checked.

Every number must be finite, and a burn can be up to 3600 s.

`drag` replaces the drag build-up by a table of drag coefficient against Mach, with one column for engine off and one for engine on.

<a id="engine-for-the-highest-apogee"></a>

## Engine for the highest apogee (`apogee.py`)

`bsep apogee ENGINE.yaml FLIGHT.yaml --of 1.0:2.2 --pc 25:45 --eps 4:12` searches O/F, chamber pressure and area ratio for the highest apogee, through the [optimiser](optimise.md) (metric `apogee_m`). The airframe, the dry masses, the two tank volumes and the launch are held. The engine sets the thrust, the flow, the propellant load and the burn time. Both tanks are filled for the same burn, so the tank that runs out first sets it and the other is part filled. An engine whose nozzle would separate on the pad is refused.

Two things decide the answer. O/F moves towards the ratio at which both tanks are full, against the ratio of best specific impulse. Chamber pressure costs nothing in mass by itself, so without a tank mass it runs to the end of its range. `--sigma-over-rho` adds the wall of a thin cylinder, 2 p V / (sigma / rho), at a tank pressure of 1.5 Pc unless `--tank-p-over-pc` says otherwise. Leave the tank walls out of the dry masses when you use it.

For the demo engine in the example vehicle (`--of 0.8:2.2 --eps 3:12 --sigma-over-rho 5e4`), O/F goes from 1.2 to 1.94, the area ratio from 6 to 8.8 and the apogee of the 3-DOF flight from 8.8 to 15.5 km. The oxidiser tank of the example holds 1.9 times the mass of the fuel tank, which is why the best O/F sits there. The example vehicle is made up, and the result is **UNVALIDATED**.

The search flies the 3-DOF model and leaves out the cooling march and the boundary-layer and kinetic losses. `--full` runs them for every design.

## Checks on the vehicle stage

| Quantity | Independent calculation | Test (`tests/test_flight_vehicle_stage.py`) |
|---|---|---|
| start-up impulse and propellant | areas of the trapezoids by hand | `test_transient_impulse_by_the_trapezoid_areas` |
| start-up curve | the Pc and fuel flow the cooling transient was given | `test_transient_history_is_the_curve_the_jacket_march_uses` |
| throttled thrust and flow | a full analysis at 24 bar (`throttle_map`), within 0.5 and 0.2 percent | `test_schedule_against_the_throttle_map` |
| lift-off time | root of T(t) = m(t) g sin(elevation) | `test_pad_hold_until_thrust_exceeds_weight` |
| tank sizes | the separate burn-time sweep gives the burn back, and hand numbers | `test_tank_sizing_against_the_burn_sweep`, `test_tank_sizing_hand_numbers` |
| two stages | rocket equation with gravity and a dropped mass, no air | `test_two_stages_in_vacuum_by_the_rocket_equation` |
| separation | state unchanged, mass falls by the empty stage | `test_separation_keeps_the_state_and_drops_the_mass` |
| descent | terminal speed, the tanh fall, drift = wind x time | `test_descent_reaches_the_terminal_speed`, `test_fall_with_drag_against_the_closed_form`, `test_drift_is_wind_times_time` |
| apogee of a design | rocket equation without air | `test_apogee_without_air_is_the_rocket_equation` |
| best O/F | a scan of the hand formula | `test_best_mixture_agrees_with_a_scan_of_the_hand_formula` |
| whole flight, two stages, descent | OpenRocket on its own example rockets ([vehicle import](vehicle-import.md#against-openrocket)) | `test_openrocket_cross_code_record` |

## 4. Equations of motion (`trajectory.py`)

Frames: flat non-rotating Earth, ENU inertial; body axis `b3` toward the nose; quaternion body to inertial; gravity `g(Z)` from US76 (or constant). 13-state 6-DOF: position of `O`, velocity of `O` in body axes `V`, quaternion, body rate `omega`. For mass `m(t)`, CG offset `rc`, inertia `I_O`, mass flow `md_out = -dm/dt`, exit point `r_e`, external force `F` and moment `M` about `O` (thrust and any misalignment/lateral offset included), the control-volume momentum balance gives a 6x6 system

```
m (dV/dt + w x V) - m rc x dw/dt = F - m w x (w x rc) - m w x drc/dt - md_out w x (r_e - rc)
m rc x dV/dt + I_O dw/dt = M - [ md_out (r_e - rc) x V + m drc/dt x V + dI_O/dt w
                                 + w x (m rc x V + I_O w) + m V x (w x rc)
                                 + md_out r_e x (w x r_e) + exit-ring inertia terms ]
```

The terms are the variable-mass (Reynolds transport / Kane) terms of the RocketPy "Equations of Motion v0" document (Ceotto et al.), including thrust, Coriolis and jet damping; the derivation here is independent and verified numerically (next section). The RocketPy page prints inconsistent thrust signs between two lines of the derivation (`VERIFICATION.md`); the form used here follows physics and is checked by conservation. Rail phase: 1-D `m dv/dt = T - D - m g sin(el)`, held on the pad while `T < W`, released after the user's effective `rail_length`; no rail friction or whip. 3-DOF option: point mass with thrust and drag along the air-relative velocity (zero angle of attack, no lift). Integrators: `dop853` with events (rail exit, apogee, ground) or fixed-step `rk4`. Aerodynamic force: normal force at the CP station, axial `-q A CA`, rotary damping; flow-relative velocity includes the wind.

### Verification (`tests/test_flight_trajectory.py`)

* Vacuum ballistic with no thrust matches `x = x0 + v0 t - g t^2/2` to 1e-7 m.
* Vertical vacuum burn with constant `T`, `mdot` matches the Tsiolkovsky-plus-gravity closed form `v = -v_e ln(1 - mdot t/m0) - g t` and its integral to 1e-8 m.
* Rail exit time and speed match the closed form to 1e-9 relative, both modes.
* Total linear and angular momentum of (vehicle + expelled exhaust) is conserved in vacuum with no gravity, including a rotating, thrust-misaligned, offset-thrust, variable-flow two-tank case: relative drift 2.6e-5 (linear) and 6.9e-5 (angular) at an output step of 0.01 s, scaling as `dt^2` (6.6e-6 and 1.7e-5 at 0.005 s); the drift is post-processing quadrature error of the exhaust flux, not integrator error.
* Torque-free coast: translational plus rotational energy and angular momentum conserved to 1e-8 relative over 20 s with rotation and CG offset.
* RK4 step-size convergence against DOP853 (1e-12): constant-flow case error ratio above 8 per halving; tabulated variable-flow case above 1.8 (piecewise-linear tables are C0, limiting observed order to about 2).
* 3-DOF and 6-DOF apogees agree to 2e-5 in vertical flight with aerodynamics; weathercocking run stays under the angle-of-attack limit; an excessive wind raises.

## 5. Apogee validation (`tools/validate_flight_apogee.py`): blocked

Niskanen Table 6.1 (56 cm, 29 mm model; B4-4 apogee 64.0 m, C6-3 151.5 m, lug cases 147.2 and 149.0 m) is held out but lacks the inputs for a blind prediction: no rocket mass, no measured thrust curves (only total impulses), no fin planform. A prediction would not be a prediction. What is reported is a consistency diagnostic only: the total mass at which this model (rectangular thrust from motor designation, placeholder fins) reproduces each measured apogee is 0.100 kg (B4-4) and 0.112 kg (C6-3) (0.0997 and 0.1105 with placeholder fins), a 11 percent spread between two flights of the same airframe, which is within what a heavier C-class motor explains but cannot be resolved without the masses. The launch-lug test is not run (lug-drag inputs not extracted). The hybrid flight (Fig 6.4) has no thrust or mass data. **Liquid vehicles: no validation data exist in this module; all flight predictions for the bipropellant vehicle are UNVALIDATED** beyond the component-level checks above.

## 6. Fin flutter screen (`flutter.py`)

Martin, NACA TN 4197 (1958): Eq 19 `X = 39.3 A^3/((t/c)^3 (A+2))` psi, ordinate `(p/p0)((lambda+1)/2) X` versus effective shear modulus `G_E` (Fig 3), `(Vf/a)^2 = G_E/ordinate` (Eq 18). Scope as stated by the source: crude empirical criterion for bending-torsion wing flutter, panel aspect ratio 0.5 to 3, thickness ratio 1 to 10 percent, `G_E` 5e4 to 1e7 psi; the function raises outside these. The Fig 3 band is digitised (resolution about +/-0.1 decade, drawn band about 0.15 decade) and the source gives no margin or equation for it, so the result is a three-way classification (below, inside, above the band), never a flutter speed or safety factor; panel flutter, stall flutter, root flexibility and thermal softening are not covered. Eq 19 is checked against the extracted table (48 rows, 0.5 percent) and the source's worked example (1.25e6 psi).

## 7. Monte Carlo (`dispersion.py`)

`monte_carlo(model, distributions, n, seed, sampling)`: user-specified distributions only (`Normal`, `Uniform`, `Triangular`, `TruncNormal`, `LogNormal`, any frozen scipy distribution); no defaults, an empty set raises. Reproducible by seed; optional Latin hypercube. Runs that raise a validity error are recorded in `failures` (never silently dropped). Output statistics carry Monte Carlo standard errors only (model uncertainty is not included); `landing_ellipse` fits mean and sample covariance of impact points and assumes Gaussianity. Tests check moments, stratification, reproducibility and a known-covariance ellipse.

## 8. Open issues

* Transonic (M 0.8 to about 1.2) aerodynamics and drag: not modelled beyond a flagged interpolation; validated residuals are large (CP up to 13 percent body length, CA up to 49 percent).
* Subsonic CP bias +3.0 percent body length (max 7.3) on the only held-out set; static-margin screening should use that as a model error.
* Powered base drag, plume interaction, slosh, rail whip, Earth rotation, roll aerodynamics: not modelled; UNVALIDATED.
* K3 term (`-12 M^2`), Barrowman Eq 3-96 erratum, Barrowman 0.09 versus Niskanen 0.1, RocketPy thrust-sign inconsistency: source-level conflicts documented in `docs/sources/flight/VERIFICATION.md`; none is resolved by adopting an unsourced fix.
* Tangent ogive approximates the tabulated Arcas nose (radius error to about 5 percent near the tip); the tabulated profile is used for the CP check, the equivalent ogive for the drag correlation.
* Apogee reproduction needs the source flights' masses and thrust curves (see section 5).
* Atmosphere: the scan prints Sutherland `S = 110 K`; 110.4 K reproduces the tables.
