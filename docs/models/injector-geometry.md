---
stage: injector
facts:
  Gives: The finished injector as one block of data for CAD, and a way to use an injector that was designed or measured elsewhere
  features: [I03, W26]
  Command line: "`bsep injector`. Config `injector.external`"
  Code: "`bsep_sim/injector/geometry.py`, `bsep_sim/injector/external.py`, `bsep_sim/injector/drawing.py`, tests in `tests/test_injector_geometry.py`"
moved:
  output-for-cad: [element-types]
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

The other [element types](injector-types.md) take the fields of their passages.

| Passage | Fields |
|---|---|
| Round holes | `cd`, `hole_diameter`, `hole_length` |
| Ring | `cd`, `annulus_inner_diameter`, `annulus_outer_diameter` |
| Pintle ports | `cd`, `slot_width`, `slot_height`, `hole_diameter`, `hole_count` |

Beside `ox` and `fuel` you can give `recess` and `post_wall` for coaxial types, `impingement_distance` for jets that meet, and `pintle_diameter` and `skip_distance` for a pintle. A field that does not belong to the type is refused.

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
| `schema`, `type`, `source`, `units` | `type` is `orifice` or one of the [element types](injector-types.md) |
| `operating` | chamber pressure, mixture ratio, flows, number of elements |
| `circuits.ox`, `circuits.fuel` | fluid, temperature, density, flow, pressure drop and its range, manifold pressure, \(C_d\), cone angle |
| `element` | bore, length, inlets, post and recess of a swirl element, or the holes of an orifice injector |
| `elements` | number and position of each element |
| `face`, `seals`, `ports` | plate, grooves and ports |
| `checks`, `buildable` | the [layout checks](injector-layout.md#checks). `buildable` is null when nothing was checked |
| `incomplete` | what a drawing still needs |

For the types other than `coax_swirl` and `orifice`, `element.ox` and `element.fuel` each hold one passage. `shape` tells you its fields.

| `shape` | Fields |
|---|---|
| `round` | `hole_count`, `hole_d_mm`, `hole_length_mm`, `area_mm2`, and `holes` with the position and direction of each |
| `annulus` | `inner_d_mm`, `outer_d_mm`, `gap_mm`, `length_mm`, `area_mm2` |
| `port` | `port`, `port_count`, `port_width_mm`, `port_height_mm`, `port_d_mm`, `port_angle_deg`, `area_mm2` |
| `swirl` | position, `area_mm2` and the fields of a swirler |

Positions are along the axes of the element. z is 0 at the face and grows into the chamber, and x points outwards on the face.

### Drawings

`bsep injector my_engine.yaml --svg my_injector.svg` draws the section, the element from below and the face. The app and the design report show the same drawing. It is made from the `geometry` block alone. A dimension that is missing is drawn dashed and named under the drawing. These are no drawings for a workshop.

An orifice injector has no positions yet, so its `elements` list is empty. The field names are fixed by a test, and any change to them changes the schema name `bsep-injector-1`.

## References

<!-- references -->
