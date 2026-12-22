---
stage: vehicle
facts:
  Predicts: The path of a rocket from the rail to the ground, its static margin, whether its fins may flutter, and the spread of these for uncertain inputs
  features: [F01, F03, F04]
  Known error: "Centre of pressure 3 % of the body length too far aft on average below Mach 0.8, and 7 % at most. Drag 17 % too low on average with fins"
  Not covered: UNVALIDATED for the flight of a liquid-propellant rocket. No apogee has been compared
  Used in: "[Vehicle stage](../guide/vehicle.md), `bsep_sim.flight` from Python"
  Code: "`bsep_sim/flight/`, tests in `tests/test_flight_*.py`"
moved:
  validation: [held-out-wind-tunnel-validation-toolsvalidate_flight_aeropy]
  verification: [verification-teststest_flight_trajectorypy]
---
# Flight and vehicle

The flight model carries an engine and an airframe from the launch rail to apogee and back to the ground. It follows the mass, balance and turning of the rocket as the tanks empty.

<a id="1-atmosphere-atmospherepy"></a>
## Atmosphere

Temperature, pressure, density and speed of sound follow the U.S. Standard Atmosphere of 1976, from sea level to 86 km. Wind is steady, or a table against height.

<a id="2-aerodynamics-aeropy"></a>
## Aerodynamics

The forces come from the shape by the method of [@barrowman1967practical], with the extensions of [@niskanen2013openrocket].

**Body.** Each nose or cone part adds lift where its area changes.

\[
C_{N\alpha} = \frac{2 (A_{aft} - A_{fore})}{A_{ref}}, \qquad x_{cp} = x_0 + \frac{l \, A(l) - V}{A(l) - A(0)} \tag{1}
\]

**Fins**, below the speed of sound:

\[
C_{N\alpha, fin} = \frac{2 \pi \, AR}{2 + \sqrt{4 + \left( AR \, \beta / \cos \Gamma_c \right)^2}}, \qquad K_T = 1 + \frac{r_t}{s + r_t} \tag{2}
\]

Above it a strip theory is used, which needs the leading edge of the fin to lie ahead of the Mach cone.

**Drag** is the sum of skin friction, the pressure on the nose and fins, and the suction at the base. While the engine runs, the exit area is taken out of the base.

| Symbol | Meaning | Unit |
|---|---|---|
| \(C_{N\alpha}\) | slope of the normal force with angle of attack | 1/rad |
| \(A_{ref}, A_{fore}, A_{aft}\) | area of the body, and of the two ends of a part | m² |
| \(x_{cp}, x_0\) | centre of pressure, front of the part | m |
| \(l, V\) | length and volume of the part | m, m³ |
| \(AR, \Gamma_c\) | aspect ratio of the fin, sweep at half chord | none, rad |
| \(\beta\) | \(\sqrt{1 - M^2}\) | none |
| \(s, r_t\) | fin span, body radius at the fins | m |

<a id="3-mass-and-engine-coupling-vehiclepy"></a>
<a id="4-equations-of-motion-trajectorypy"></a>
## Motion

The body is rigid and free to move and turn in all directions, over a flat Earth that does not rotate. With the reference point fixed in the body, the balance of forces is

\[
m \left( \dot V + \omega \times V \right) - m \, r_c \times \dot \omega = F - m \, \omega \times (\omega \times r_c) - m \, \omega \times \dot r_c - \dot m_{out} \, \omega \times (r_e - r_c) \tag{3}
\]

and that of moments has the same terms with their arms. \(V\) and \(\omega\) are the speed and the turning rate, \(r_c\) the centre of mass, \(r_e\) the nozzle exit and \(F\) the outside forces with thrust. The derivation in the RocketPy documents [@ceotto2021rocketpy] leads to the same terms.

On the rail the rocket moves along a line until it has covered the rail length. A simpler option, `3dof`, treats it as a point that always flies into the wind.

<a id="6-fin-flutter-screen-flutterpy"></a>
## Fin flutter

Thin fins can start to flap at high speed and break. The screen of [@martin1958summary] compares the shape and stiffness of a fin with cases that did and did not flutter.

\[
X = \frac{39.3 \, AR^3}{(t/c)^3 (AR + 2)}, \qquad \left( \frac{V_f}{a} \right)^2 = \frac{G_E}{\dfrac{p}{p_0} \, \dfrac{\lambda + 1}{2} \, X} \tag{4}
\]

\(X\) and the shear modulus \(G_E\) are in psi, \(t/c\) is the thickness over the chord and \(\lambda\) the tip over the root chord. The answer is below, inside or above the band in which flutter was seen. It gives no flutter speed and no margin.

<a id="7-monte-carlo-dispersionpy"></a>
## Spread of results

`bsep_sim.flight.dispersion.monte_carlo` flies the rocket many times with inputs drawn from distributions you give. There are no default ones. Flights that fail are counted and listed. The result contains only the spread of your inputs, and the error of the model comes on top.

<a id="8-open-issues"></a>
## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Between Mach 0.8 and about 1.2 | the equations do not hold. A run stops there unless `allow_transonic: true`, which draws a straight line across and marks the result |
| Angle of attack up to 30° | a run stops above |
| Drag does not grow with angle of attack | |
| Liquid stays at the bottom of its tank | sloshing can turn a rocket, and is not covered |
| Rail without friction or bending | |
| Flutter screen for aspect ratios of 0.5 to 3 and thickness of 1 to 10 % | |
| No roll, no parachute | |

## Use in the software

`configs/flight_example.yaml` is a complete input file. The [Vehicle stage](../guide/vehicle.md) shows its fields and how to run it from Python.

## Verification

| Check | Result |
|---|---|
| Atmosphere against the printed tables | within 7 × 10⁻⁵ |
| Free flight without air | within 1 × 10⁻⁷ m |
| Vertical burn without air, against the rocket equation | within 1 × 10⁻⁸ m |
| Speed off the rail | equal to the closed form |
| Momentum of rocket and exhaust together, with a turning, badly aligned rocket | kept within 7 × 10⁻⁵, and four times better with half the time step |
| Energy and spin in free flight for 20 s | kept within 1 × 10⁻⁸ |
| Both flight options going straight up | same apogee within 2 × 10⁻⁵ |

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
