---
stage: vehicle
facts:
  Predicts: The path of a rocket from the rail to the ground, its static margin, whether its fins may flutter, and the spread of these for uncertain inputs
  features: [F01, F02, F03, F04, F05, F06, F07]
  Known error: "Centre of pressure 3 % of the body length too far aft on average below Mach 0.8, and 7 % at most. Drag 17 % too low on average with fins"
  Not covered: UNVALIDATED for the flight of a liquid-propellant rocket. No apogee has been compared with a measured flight
  Used in: "[Vehicle stage](../guide/vehicle.md), `bsep flight`, `bsep vehicle`, `bsep apogee`, `bsep_sim.flight` from Python"
  Code: "`bsep_sim/flight/trajectory.py`, `bsep_sim/flight/engine_history.py`, `bsep_sim/flight/recovery.py`, `bsep_sim/flight/apogee.py`, tests in `tests/test_flight_*.py` and `tests/test_vehicle_import.py`"
moved:
  validation: [held-out-wind-tunnel-validation-toolsvalidate_flight_aeropy]
  verification: [verification-teststest_flight_trajectorypy]
---
# Flight and vehicle

The flight model carries an engine and an airframe from the launch rail to apogee and back to the ground. It follows the mass, balance and turning of the rocket as the tanks empty.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="1-atmosphere-atmospherepy"></a>
## Atmosphere

Temperature, pressure, density and speed of sound follow the U.S. Standard Atmosphere of 1976 [@coesa1976standard], from sea level to 86 km. Wind is steady, or a table against height.

<a id="2-aerodynamics-aeropy"></a>
## Aerodynamics

The forces come from the shape by the method of [@barrowman1967practical], with the extensions of [@niskanen2013openrocket].

**Body.** Each nose or cone part adds lift where its area changes.

\[
C_{N\alpha} = \frac{2 (A_{aft} - A_{fore})}{A_{ref}}, \qquad x_{cp} = x_0 + \frac{l \, A(l) - V}{A(l) - A(0)} \tag{1}
\]

**Fins**, below the speed of sound:

\[
C_{N\alpha, fin} = \frac{2 \pi \, AR}{2 + \sqrt{4 + \left( AR \, \beta / \cos \Gamma_c \right)^2}} \, \frac{S_{fin}}{A_{ref}}, \qquad K_T = 1 + \frac{r_t}{s + r_t} \tag{2}
\]

This is for one fin. A set of \(N\) fins has \(N/2\) times as much, and less than that for more than four fins.

Above it a strip theory is used, which needs the leading edge of the fin to lie ahead of the Mach cone.

**Drag** is the sum of skin friction, the pressure on the nose and fins, and the suction at the base. While the engine runs, the exit area is taken out of the base.

| Symbol | Meaning | Unit |
|---|---|---|
| \(C_{N\alpha}\) | slope of the normal force with angle of attack | 1/rad |
| \(A_{ref}, A_{fore}, A_{aft}\) | area of the body, and of the two ends of a part | m² |
| \(x_{cp}, x_0\) | centre of pressure, front of the part | m |
| \(l, V\) | length and volume of the part | m, m³ |
| \(AR, \Gamma_c\) | aspect ratio \(2 s^2 / S_{fin}\), sweep at half chord | none, rad |
| \(S_{fin}, A_{ref}\) | area of one fin, reference area of the body | m² |
| \(\beta\) | \(\sqrt{1 - M^2}\) | none |
| \(s, r_t\) | fin span, body radius at the fins | m |

<a id="3-mass-and-engine-coupling-vehiclepy"></a>
<a id="4-equations-of-motion-trajectorypy"></a>
## Motion

The body is rigid and free to move and turn in all directions, over a flat Earth that does not rotate. With the reference point fixed in the body, the balance of forces is

\[
m \left( \dot V + \omega \times V \right) - m \, r_c \times \dot \omega = F - m \, \omega \times (\omega \times r_c) - 2 \, \omega \times \left( m \dot r_c + \dot m_{out} (r_e - r_c) \right) \tag{3}
\]

and that of moments has the same terms with their arms. \(V\) and \(\omega\) are the speed and the turning rate, \(r_c\) the centre of mass, \(r_e\) the nozzle exit and \(F\) the outside forces with thrust. The last term is the propellant on its way from the tanks to the nozzle. The program RocketPy [@ceotto2021rocketpy] has the same terms, and no turning that depends on the speed over the ground. It also has the rate of change of this last momentum, which matters for a moment at start-up and shut-down and is left out here.

On the rail the rocket moves along a line until it has covered the rail length. A simpler option, `3dof`, takes about a third of the time. It treats the vehicle as a point with an axis. The axis \(e\) leaves the rail in the direction of the rail and then swings in the air flow of direction \(f\) and speed \(u\):

\[
I \, \dot \omega = \tfrac{1}{2} \rho u^2 A_{ref} C_{N\alpha} (x_{cp} - x_{cg}) \; e \times f - D \, \omega, \qquad \dot e = \omega \times e
\]

\(I\) is the pitch inertia about the centre of gravity and \(D\) the damping by the change of inertia and by the exhaust, which leaves with the sideways speed of the nozzle. Body lift adds to the first term and grows with the square of the angle. Thrust and drag act along \(e\), and the normal force across it. Roll, thrust offset, aerodynamic damping and the sideways force of the moving propellant are left out, and the slope of the normal force is held above Mach 0.6.

<a id="6-fin-flutter-screen-flutterpy"></a>
## Fin flutter

Thin fins can start to flap at high speed and break. The screen of [@martin1958summary] compares the shape and stiffness of a fin with cases that did and did not flutter.

\[
X = \frac{39.3 \, AR_p^3}{(t/c)^3 (AR_p + 2)}, \qquad \left( \frac{V_f}{a} \right)^2 = \frac{G_E}{\dfrac{p}{p_0} \, \dfrac{\lambda + 1}{2} \, X} \tag{4}
\]

\(X\) and the shear modulus \(G_E\) are in psi, \(t/c\) is the thickness over the chord and \(\lambda\) the tip over the root chord. \(AR_p = s^2 / S_{fin}\) is the aspect ratio of one panel, half of the one in Eq. (2). The answer is below, inside or above the band in which flutter was seen. It gives no flutter speed and no margin.

<a id="7-monte-carlo-dispersionpy"></a>
## Spread of results

`bsep_sim.flight.dispersion.monte_carlo` flies the rocket many times with inputs drawn from distributions you give. There are no default ones. On the **Spread** branch of the app's Vehicle stage you give a standard deviation for the wind, the rail angle, the dry mass or the thrust. Each one is drawn from a normal distribution around the value of the vehicle, independent of the others, by Latin hypercube sampling. The thrust in vacuum is scaled with the flow held, and mass and thrust change by the same share in every stage. The page gives the 5, 50 and 95 % points and the ellipse of two standard deviations of the landing points, which holds 86 % of them if they are spread normally. Flights that fail are counted and listed. The landing points are those of the top stage. The result contains only the spread of your inputs, and the error of the model comes on top.

<a id="engine-history"></a>

## Thrust of an engine design

`bsep flight FLIGHT.yaml --engine ENGINE.yaml` flies the vehicle on an engine design. The thrust and the two tank outflows against time come from one of these:

| Source | Command | What it is |
|---|---|---|
| design point held | `--burn 8` | constant for the burn time |
| start, burn and shutdown | `--profile transient` | the Pc and flow curves of the engine's `transient` block (ramp, table or measured shape), the same ones the start-up cooling run is given |
| throttle plan | `--schedule plan.csv` | columns `t_s`, `pc_bar` and optionally `of`, straight lines between rows. A tank blow-down table can be given this way |
| outside table | `--thrust table.csv` (no `--engine`) | columns `t_s`, `thrust_N`, `mdot_ox`, `mdot_fuel` and optionally `test_ambient_pa` |

Thrust is quasi-steady. At each instant

\[
F_{vac} = k \, C_{F,vac}(p_c, O/F) \, p_c A_t, \qquad F = \max(F_{vac} - p_a A_e, \, 0) \tag{5}
\]

with \(C_{F,vac}\) from CEA on the fixed nozzle. \(k\) is the delivered over ideal vacuum thrust coefficient of the design point and is held. \(p_a\) is the pressure outside. In a throttle plan the flow is \(p_c A_t / c^*\), with \(c^*\) scaled from the design point by CEA. In a start-up the flows are those of the profile, so oxidiser that leads the ignition leaves the tank without thrust.

The clock starts at the first propellant flow. The vehicle stays on the pad until the thrust exceeds its weight along the rail.

This is UNVALIDATED. No measured flight and no throttled thrust history is held. Not included: the extra thrust of a separated nozzle (the time spent below full flow at the pad is printed), filling of the chamber, and a c* efficiency that changes with Pc.

## Tank sizing

`--size-tanks 0.05` loads and sizes the two tanks for the burn: the mass is the integral of the flow, the volume adds the ullage to the liquid, and the length is that of a flat-ended cylinder. Radii and outlet stations stay as given. Tanks that overlap, reach outside the body or are wider than it are named in the notes. Without sizing, a burn that needs more than a tank holds is refused.

## Staging and recovery

The top-level blocks of a flight config are the top stage. `boosters` lists the stages below it from the top down, so the last one fires first. Each has body sections, fins, dry masses, two tanks or a solid `grain`, an engine, and the delays from burnout to separation and from separation to the next ignition. The whole stack flies with its own mass, centre of gravity and aerodynamics. At separation the state of the upper vehicle carries on unchanged and the empty stage is taken away. There is no separation impulse, and the air load while the stages part is not modelled.

`recovery` lists drag devices with a diameter, a drag coefficient and an opening event: apogee, an altitude on the way down, or separation (for a lower stage). The descent is a point mass with gravity, wind and the drag of the body and every open device:

`m dv/dt = -m g - (rho / 2) |v - w| (v - w) sum(Cd A)`

A device opens at once. Its opening load is X q Cd A with q just before opening, and X is an opening factor you give (1 = none). Inflation time and swinging are not modelled. The body's own drag area is its nose-first value at Mach 0.3, so a body that tumbles falls slower than shown before the first device opens. A part with no device, or whose device never opens, falls to the ground this way.

`checks` holds limits you set: speed off the rail, static margin up to burnout, acceleration, first descent rate, landing speed and landing distance. No launch site's rule is built in, and the NAR and IREC rules read NOT CHECKED in the app because their texts are not held. Take the numbers from the rules in force where you launch.

- Every limit that is set has a row. A row whose value could not be worked out reads **NOT CHECKED** with the reason, for example a descent rate when no parachute opens.
- The descent limits apply to the top stage and to every stage that is dropped.
- Tanks or a grain that overlap, reach outside their stage or are wider than the body fail, in every stage. In the nose, the width is checked against its shape.
- Every fin set has a flutter row. It fails outside the safe side of the chart and reads NOT CHECKED without a shear modulus. Enter it as Fin shear modulus under the fins.
- The stage reads Pass only when at least one limit is set and every row passes. `bsep flight` returns 1 when a row fails or a limit that is set was not checked.

Every number must be finite, and a burn can be up to 3600 s.

`drag` replaces the drag build-up by a table of drag coefficient against Mach, with one column for engine off and one for engine on.

<a id="engine-for-the-highest-apogee"></a>

## Engine for the highest apogee

`bsep apogee ENGINE.yaml FLIGHT.yaml --of 1.0:2.2 --pc 25:45 --eps 4:12` searches O/F, chamber pressure and area ratio for the highest apogee, through the [optimiser](optimise.md) (metric `apogee_m`). The airframe, the dry masses, the two tank volumes and the launch are held. The engine sets the thrust, the flow, the propellant load and the burn time. Both tanks are filled for the same burn, so the tank that runs out first sets it and the other is part filled. An engine whose nozzle would separate on the pad is refused.

Two things decide the answer. O/F moves towards the ratio at which both tanks are full, against the ratio of best specific impulse. Chamber pressure costs nothing in mass by itself, so without a tank mass it runs to the end of its range. `--sigma-over-rho` adds the wall of a thin cylinder, 2 p V / (sigma / rho), at a tank pressure of 1.5 Pc unless `--tank-p-over-pc` says otherwise. Leave the tank walls out of the dry masses when you use it.

For the demo engine in the example vehicle (`--of 0.8:2.2 --eps 3:12 --sigma-over-rho 5e4`), O/F goes from 1.2 to 1.94, the area ratio from 6 to 8.8 and the apogee of the 3-DOF flight from 9.2 to 16.5 km. The oxidiser tank of the example holds 1.9 times the mass of the fuel tank, which is why the best O/F sits there. The example vehicle is made up, and the result is **UNVALIDATED**.

The search flies the 3-DOF model and leaves out the cooling march and the boundary-layer and kinetic losses. `--full` runs them for every design.

<a id="8-open-issues"></a>
## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Between Mach 0.8 and about 1.2 | the equations do not hold. A run stops there unless `allow_transonic: true`, which draws a straight line across and marks the result |
| Angle of attack up to 30° | a run stops above, judged at the states of the flight and not at the integrator's trial states (beyond 90° those are computed as 90°). After burnout a vehicle flight lets it pass while the dynamic pressure is below 300 Pa, and the result says when |
| Drag does not grow with angle of attack | |
| Liquid stays at the bottom of its tank | sloshing can turn a rocket, and is not covered |
| Rail without friction or bending | |
| `3dof` leaves out roll, thrust offset and aerodynamic damping | in 16 flights with slow climbs, small fins, short rails and wind up to 20 m/s, apogee came within 1.5 % of `6dof` and the place at apogee within 0.02 km |
| No rail in wind | the air meets the vehicle from the side. `6dof` stops above 30°, `3dof` flies on and says so |
| Flutter screen for aspect ratios of 0.5 to 3 and thickness of 1 to 10 % | |
| No roll | |

## Use in the software

`configs/flight_example.yaml` is a complete input file. The [Vehicle stage](../guide/vehicle.md) shows its fields and how to run it from Python.

## Verification

| Check | Result |
|---|---|
| Atmosphere against the printed tables | within 7 × 10⁻⁵ |
| Free flight without air | within 1 × 10⁻⁷ m |
| Vertical burn without air, against the rocket equation | within 1 × 10⁻⁸ m |
| Speed off the rail | equal to the closed form |
| Momentum of rocket and exhaust together, with a turning, badly aligned rocket | kept within 3 × 10⁻⁵, and 16 times better with a quarter of the time step |
| The same flight and wind seen from a frame moving sideways at 50 m/s | same attitude within 1 × 10⁻⁷ |
| Energy and spin in free flight for 20 s | kept within 1 × 10⁻⁸ |
| Both flight options going straight up | same apogee within 2 × 10⁻⁵ |

The parts of the Vehicle stage have their own checks in `tests/test_flight_vehicle_stage.py`.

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


## Validation

### Aerodynamics

The Arcas sounding rocket was tested in wind tunnels at two lengths [@ferris1967arcas] [@babb1967arcas]. Nothing was adjusted.

| Centre of pressure | Points | Mean error, share of body length | Largest |
|---|---:|---:|---:|
| Up to Mach 0.8 | 8 | 3.0 % too far aft | 7.3 % |
| Mach 0.8 to 1.2, straight line | 14 | 5.7 % too far aft | 13 % |
| Mach 1.5 to 4.6 | 12 | 1.3 % too far aft | 4.2 % |

A centre of pressure too far aft makes the rocket look more stable than it is. Subtract 7 % of the body length from the static margin before trusting it below Mach 0.8.

Drag with fins was 17 % too low on average, and 49 % at Mach 1. The thickness of the fins was not known and was left out, which explains part of it. The predicted apogee will tend to be too high.

<a id="5-apogee-validation-toolsvalidate_flight_apogeepy-blocked"></a>
### Apogee

No flight has been compared. The flights published with the method above lack the mass of the rocket and its thrust curve, so a prediction would have to guess them.

## References

<!-- references -->
