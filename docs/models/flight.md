---
stage: vehicle
about:
  Code: "`bsep_sim/flight/` (`atmosphere.py`, `aero.py`, `vehicle.py`, `trajectory.py`, `flutter.py`, `dispersion.py`)"
  Tests: "`tests/test_flight_{atmosphere,aero,trajectory,flutter,dispersion}.py` (42 tests)"
  Scripts: "`tools/validate_flight_atmosphere.py`, `tools/validate_flight_aero.py`, `tools/validate_flight_apogee.py`; outputs in `data/validation/flight_*.csv`"
  Source notes: "`docs/sources/flight/` (incl. `VERIFICATION.md`)"
---
# Vehicle and flight: atmosphere, aerodynamics, equations of motion, flutter, dispersion

The vehicle models take an engine and an airframe and give the flight path, static margin and fin flutter margin, and their spread when the inputs vary.

## Status

| Part | Status |
|---|---|
| Atmosphere | VERIFIED against its source tables |
| Aerodynamics | VALIDATED on a small set of sounding-rocket wind-tunnel data only, with errors up to 7 % of body length in the subsonic centre of pressure |
| Equations of motion | VERIFIED against closed forms and by momentum conservation |
| Apogee | not validated, because the inputs of the flown cases are incomplete |
| Powered base drag, slosh and rail dynamics of a liquid vehicle | UNVALIDATED |

## 1. Atmosphere (`atmosphere.py`)

U.S. Standard Atmosphere 1976, NASA-TM-X-74335 (NTRS 19770009539), 0 to 86 km geometric, kinetic-temperature items to 80 km. Geopotential `H = r0 Z/(r0+Z)`, `r0 = 6 356 766 m` (Eq 18); molecular-scale temperature piecewise linear in `H` (Table 4 base heights 0, 11, 20, 32, 47, 51, 71 km; gradients -6.5, 0, +1, +2.8, 0, -2.8, -2 K/km); pressure Eq 33a (gradient) and 33b (isothermal); `rho = P M0/(R* T_M)` with `R* = 8.31432 J/(mol K)`, `M0 = 28.9645` (sum of Table 3 constituents, 28.96451); `a = sqrt(gamma R* T_M/M0)`, `gamma = 1.4`; viscosity by Sutherland (Eq 51) with `beta = 1.458e-6`, `S = 110.4 K`. The scan prints `S = 110 K` in the constants table, but the printed viscosity tables (Table III, Z = 3000 and 4000 m) are reproduced only with 110.4, so 110.4 is used (a source-internal inconsistency, flagged in the code). Any altitude outside the range raises `AtmosphereRangeError`.

**Verification** (`tools/validate_flight_atmosphere.py`): 14 rows of printed Table I (SI, H from 0 to 84.5 km; T, P, rho) plus two Table III rows (a, mu, nu). Rows read from page images. Maximum relative residual 6.9e-5 (rho at 80 km; the rest are below 4e-5; T exact), against a printed precision of five significant figures. The small systematic negative residual above 60 km is below engineering significance and is not tuned out.

## 2. Aerodynamics (`aero.py`)

All equations are from Barrowman (1967, NASA/TM-2001-209983) and Niskanen (2013, OpenRocket technical documentation); equation numbers are in the docstrings.

* Body: normal-force slope \(C_{N\alpha} = 2 (A_{aft} - A_{fore})/A_{ref}\) and \(x_{cp} = x_0 + \dfrac{l A(l) - V}{A(l) - A(0)}\) per component (Barrowman 3-1, 3-2, 3-8...); ogive, ellipsoid, cone and tabulated profiles; volume and wetted area by quadrature of the profile.
* Fins: Barrowman Eq 3-6 (Diederich) \(C_{N\alpha,1} = \dfrac{2 \pi AR}{2 + \sqrt{4 + (AR \, \beta / \cos \Gamma_c)^2}}\) with \(AR = 2 s^2/A_{fin}\), times \(N/2\) (Eq 3.53) and the multi-fin multiplier (Niskanen 3.54); body interference \(K_T = 1 + r_t/(s + r_t)\) (Niskanen 3.56). Barrowman's printed Eq 3-96 is non-physical as transcribed (`VERIFICATION.md`), so it is not used. Fin CP at the quarter-MAC point for subsonic flow; for `0.5 <= M <= 2` Niskanen's quintic (Eqs 3.35-3.36) shifts it, solved from its constraint set.
* Supersonic fins: Busemann third-order strip theory with tip Mach-cone halving, valid only when the leading edge is supersonic (raises otherwise). The thesis expression for K3 conflicts on a `-12 M^2` term between sources (open item); the coded form follows the one consistent with the Busemann limit tested in `test_supersonic_fin_slope_approaches_ackeret` for K1 only. Supersonic body CP is taken equal to the subsonic one (Niskanen).
* Body lift at angle of attack: Galejs `K = 1.1` crossflow term, on by default, off at `alpha = 0` (slopes only).
* Validity: Barrowman is subsonic. Mach 0.8 to max(1.2, leading-edge-supersonic Mach) raises `ValidityError` unless `allow_transonic=True`, which linearly interpolates and sets `transonic_interpolated` (UNVALIDATED regime). Angle-of-attack guard `alpha_max` (default 30 deg) raises in flight.
* Drag (Niskanen 3.4, App. B): skin friction \(C_f = (1.5 \ln Re - 5.6)^{-2}\) (fully turbulent default, declared a priori; roughness-limited and compressibility corrections 3.78-3.84; Barrowman Cf optional), nose pressure drag (cone and ogive correlations), boattail (3.88), fin leading/trailing-edge and thickness drag (3.89-3.93), base drag (3.94, exit area subtracted while powered), parasitic (3.95-3.96). Barrowman uses 0.09 as the subsonic compressibility coefficient and Niskanen 0.1 (a genuine source difference, Niskanen is the default). Alpha dependence of axial force is not modelled (the polynomial coefficients are not printed in the text read).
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

## 4. Equations of motion (`trajectory.py`)

Frames: flat non-rotating Earth, ENU inertial; body axis `b3` toward the nose; quaternion body to inertial; gravity `g(Z)` from US76 (or constant). 13-state 6-DOF: position of `O`, velocity of `O` in body axes `V`, quaternion, body rate `omega`. For mass `m(t)`, CG offset `rc`, inertia `I_O`, mass flow `md_out = -dm/dt`, exit point `r_e`, external force `F` and moment `M` about `O` (thrust and any misalignment/lateral offset included), the control-volume momentum balance gives a 6x6 system

\[
m \left( \dot V + \omega \times V \right) - m \, r_c \times \dot \omega = F - m \, \omega \times (\omega \times r_c) - m \, \omega \times \dot r_c - \dot m_{out} \, \omega \times (r_e - r_c)
\]

\[
\begin{aligned}
m \, r_c \times \dot V + I_O \dot \omega = M - \big[ & \dot m_{out} (r_e - r_c) \times V + m \, \dot r_c \times V + \dot I_O \, \omega + \omega \times (m \, r_c \times V + I_O \omega) \\
& + m V \times (\omega \times r_c) + \dot m_{out} \, r_e \times (\omega \times r_e) + \text{exit-ring inertia terms} \big]
\end{aligned}
\]

The terms are the variable-mass (Reynolds transport / Kane) terms of the RocketPy "Equations of Motion v0" document (Ceotto et al.), including thrust, Coriolis and jet damping; the derivation here is independent and verified numerically (next section). The RocketPy page prints inconsistent thrust signs between two lines of the derivation (`VERIFICATION.md`); the form used here follows physics and is checked by conservation. Rail phase: 1-D \(m \, dv/dt = T - D - m g \sin(el)\), held on the pad while `T < W`, released after the user's effective `rail_length`; no rail friction or whip. 3-DOF option: point mass with thrust and drag along the air-relative velocity (zero angle of attack, no lift). Integrators: `dop853` with events (rail exit, apogee, ground) or fixed-step `rk4`. Aerodynamic force: normal force at the CP station, axial `-q A CA`, rotary damping; flow-relative velocity includes the wind.

### Verification (`tests/test_flight_trajectory.py`)

* Vacuum ballistic with no thrust matches \(x = x_0 + v_0 t - g t^2/2\) to 1e-7 m.
* Vertical vacuum burn with constant `T`, `mdot` matches the Tsiolkovsky-plus-gravity closed form \(v = -v_e \ln(1 - \dot m t/m_0) - g t\) and its integral to 1e-8 m.
* Rail exit time and speed match the closed form to 1e-9 relative, both modes.
* Total linear and angular momentum of (vehicle + expelled exhaust) is conserved in vacuum with no gravity, including a rotating, thrust-misaligned, offset-thrust, variable-flow two-tank case: relative drift 2.6e-5 (linear) and 6.9e-5 (angular) at an output step of 0.01 s, scaling as `dt^2` (6.6e-6 and 1.7e-5 at 0.005 s); the drift is post-processing quadrature error of the exhaust flux, not integrator error.
* Torque-free coast: translational plus rotational energy and angular momentum conserved to 1e-8 relative over 20 s with rotation and CG offset.
* RK4 step-size convergence against DOP853 (1e-12): constant-flow case error ratio above 8 per halving; tabulated variable-flow case above 1.8 (piecewise-linear tables are C0, limiting observed order to about 2).
* 3-DOF and 6-DOF apogees agree to 2e-5 in vertical flight with aerodynamics; weathercocking run stays under the angle-of-attack limit; an excessive wind raises.

## 5. Apogee validation (`tools/validate_flight_apogee.py`): blocked

Niskanen Table 6.1 (56 cm, 29 mm model; B4-4 apogee 64.0 m, C6-3 151.5 m, lug cases 147.2 and 149.0 m) is held out but lacks the inputs for a blind prediction: no rocket mass, no measured thrust curves (only total impulses), no fin planform. A prediction would not be a prediction. What is reported is a consistency diagnostic only: the total mass at which this model (rectangular thrust from motor designation, placeholder fins) reproduces each measured apogee is 0.100 kg (B4-4) and 0.112 kg (C6-3) (0.0997 and 0.1105 with placeholder fins), a 11 percent spread between two flights of the same airframe, which is within what a heavier C-class motor explains but cannot be resolved without the masses. The launch-lug test is not run (lug-drag inputs not extracted). The hybrid flight (Fig 6.4) has no thrust or mass data. **Liquid vehicles: no validation data exist in this module; all flight predictions for the bipropellant vehicle are UNVALIDATED** beyond the component-level checks above.

## 6. Fin flutter screen (`flutter.py`)

Martin, NACA TN 4197 (1958): Eq 19 and Eq 18, with \(X\) in psi and the ordinate read against the effective shear modulus \(G_E\) (Fig 3).

\[
X = \frac{39.3 \, A^3}{(t/c)^3 (A + 2)}, \qquad \left( \frac{V_f}{a} \right)^2 = \frac{G_E}{\dfrac{p}{p_0} \, \dfrac{\lambda + 1}{2} \, X}
\]

 Scope as stated by the source: crude empirical criterion for bending-torsion wing flutter, panel aspect ratio 0.5 to 3, thickness ratio 1 to 10 percent, `G_E` 5e4 to 1e7 psi; the function raises outside these. The Fig 3 band is digitised (resolution about +/-0.1 decade, drawn band about 0.15 decade) and the source gives no margin or equation for it, so the result is a three-way classification (below, inside, above the band), never a flutter speed or safety factor; panel flutter, stall flutter, root flexibility and thermal softening are not covered. Eq 19 is checked against the extracted table (48 rows, 0.5 percent) and the source's worked example (1.25e6 psi).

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
