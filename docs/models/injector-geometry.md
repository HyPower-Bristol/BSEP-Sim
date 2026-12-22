# Structured injector output and external injectors

**Code:** `bsep_sim/injector/geometry.py`, `bsep_sim/injector/external.py`. **Tests:** `tests/test_injector_geometry.py`.

## The geometry block

Every sized injector carries a `geometry` block with one layout for all types, for a CAD generator to draw from. It is in the output of the server task `injector`. Its field names are fixed by a test, and a change to them changes the schema name `bsep-injector-1`. Lengths are in millimetres, flows in kg/s, pressures in bar.

| Field | Contents |
|---|---|
| `schema`, `type`, `source`, `units` | `type` is `coax_swirl` or `orifice` |
| `operating` | chamber pressure, mixture ratio, flow of each propellant, element count |
| `circuits.ox`, `circuits.fuel` | fluid, temperature, density, flow, pressure drop, pressure drop range with the held Cd error, manifold pressure, Cd, full cone angle |
| `element` | swirl: each stage's nozzle bore and length, swirl chamber, inlet count, hole, arm radius and length, post diameter and wall, post clearance, recess. Orifice: hole count, diameter and length of each circuit |
| `elements` | id and x, y of each element |
| `face` | chamber bore, plate outer diameter and thickness |
| `seals`, `ports` | groove and port positions and sizes |
| `checks`, `buildable` | the [layout checks](injector-layout.md). `buildable` is null when nothing was checked |
| `incomplete` | what a drawing still needs. Those fields are null |

An orifice injector has no element positions yet, so `elements` is empty.

## A finished injector from outside

`injector.external` replaces the sized element with one designed or measured elsewhere. `source` is required and is carried into the result. Lengths are in metres.

```yaml
injector:
  n_elements: 6
  t_post: 0.5e-3
  external:
    source: "cold-flow report 7, tester, date"
    measured_fluid: water
    recess: 1.5e-3
    ox: {cd: 0.15, cone_deg: 80, nozzle_diameter: 5.0e-3}
    fuel: {cd: 0.07}
```

Per circuit: `cd` (on the nozzle area pi R_n^2), `cone_deg` (full angle), `nozzle_diameter`, `nozzle_length`, `chamber_diameter`, `inlet_count`, `inlet_diameter`, `arm_radius`, `inlet_length`. Anything left out keeps the sized value.

The design flow stays the engine's. With a measured Cd the pressure drop is the one needed at that flow, dp = (mdot / (Cd A))^2 / (2 rho), and the model's Cd error range is dropped for that circuit. Without it the models run on the supplied dimensions and the error range stays.

A Cd measured with water is applied to the propellant unchanged, and the result says so. The sized rows are kept in the result under `sized`.

`external.apply` is the one place that chooses between a measured and a modelled value. Every other result reads its rows:

| Given | Replaces | Read by |
|---|---|---|
| `cd` | the model's Cd and pressure drop. The flow stays the design flow | geometry block, tolerance, residual table, chug screens, fuel margin, report, app |
| `cone_deg` | the exit cone angle and the free-surface angle | jets, sheets, combined and mixed angles, geometry block, report, app |
| `chamber_diameter` | arm radius plus inlet radius as the swirl chamber radius | element body in the layout checks, geometry block, CAD |
| other dimensions | the sized dimension | all of them |

Sheet film and axial velocity come from the model on the given dimensions at the design flow, so a measured Cd does not move the momentum ratio. A sheet cannot leave faster than the Bernoulli velocity of its pressure drop. The model itself exceeds it by up to 3.5 %, so with a measured Cd and an excess above 5 % the Cd and the dimensions do not belong together. The velocities, film, momentum ratios and combined angles are then left out and the reason is given. The feed budget and the stability stage keep the pressure drops of the feed block, and a flag gives the value to enter there when the finished injector needs a different one.
