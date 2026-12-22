---
stage: injector
facts:
  Gives: The finished injector as one block of data for CAD, and a way to use an injector that was designed or measured elsewhere
  Command line: "`bsep injector`. Config `injector.external`"
  Code: "`bsep_sim/injector/geometry.py`, `bsep_sim/injector/external.py`, tests in `tests/test_injector_geometry.py`"
---
# Finished injectors and output

This page is for two jobs. The first is to draw the injector the software has sized. The second is to run the engine with an injector you already have, using its measured flow.

<a id="a-finished-injector-from-outside"></a>
## Use a finished injector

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

`source` is required and appears with every result. Lengths are in metres. Give what you know and leave the rest out. It keeps the sized value.

| Field of `ox` or `fuel` | Meaning | What it changes |
|---|---|---|
| `cd` | discharge coefficient on the nozzle area | pressure drop, chug, spare fuel pressure, report |
| `cone_deg` | full angle of the cone | every spray angle |
| `nozzle_diameter`, `nozzle_length`, `chamber_diameter`, `inlet_count`, `inlet_diameter`, `arm_radius`, `inlet_length` | dimensions | every result that uses them |

**Flow and pressure drop.** The flow stays that of the engine. With a measured `cd` the pressure drop is the one needed for that flow,

\[
\Delta p = \frac{1}{2 \rho} \left( \frac{\dot m}{C_d A} \right)^2 \tag{1}
\]

and the error range of the model is dropped for that side. A value measured with water is used for the propellant as it is, and the result says so.

**If the numbers do not fit together.** A sheet cannot leave faster than its pressure drop allows. If the measured `cd` and the dimensions break that rule by more than 5 %, the speeds, film and combined angles are left out and the reason is given.

The [feed budget](../guide/feed.md) keeps the pressure drop you set there. When the finished injector needs another one, a warning gives the value to enter. The limit on speed and the angle of the joint cone come from [@yoon2018swirl].

<a id="the-geometry-block"></a>
## Output for CAD

Every sized injector has a `geometry` block with the same layout for every type. Lengths are in mm, flows in kg/s and pressures in bar.

| Field | What it holds |
|---|---|
| `schema`, `type`, `source`, `units` | `type` is `coax_swirl` or `orifice` |
| `operating` | chamber pressure, mixture ratio, flows, number of elements |
| `circuits.ox`, `circuits.fuel` | fluid, temperature, density, flow, pressure drop and its range, manifold pressure, \(C_d\), cone angle |
| `element` | bore, length, inlets, post and recess of a swirl element, or the holes of an orifice injector |
| `elements` | number and position of each element |
| `face`, `seals`, `ports` | plate, grooves and ports |
| `checks`, `buildable` | the [layout checks](injector-layout.md#checks). `buildable` is null when nothing was checked |
| `incomplete` | what a drawing still needs |

An orifice injector has no positions yet, so its `elements` list is empty. The field names are fixed by a test, and any change to them changes the schema name `bsep-injector-1`.

## References

<!-- references -->
