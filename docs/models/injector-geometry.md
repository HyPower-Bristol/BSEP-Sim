# Structured injector output and external injectors

**Code:** `bsep_sim/injector/geometry.py`, `bsep_sim/injector/external.py`, `bsep_sim/injector/drawing.py`. **Tests:** `tests/test_injector_geometry.py`, `tests/test_injector_types.py`, `tests/test_injector_drawing.py`.

## The geometry block

Every sized injector carries a `geometry` block with one layout for all types, for a CAD generator to draw from. It is in the output of the server task `injector`. Its field names are fixed by a test, and a change to them changes the schema name `bsep-injector-1`. Lengths are in millimetres, flows in kg/s, pressures in bar.

| Field | Contents |
|---|---|
| `schema`, `type`, `source`, `units` | `type` is `orifice` or one of the [element types](injector-types.md) |
| `operating` | chamber pressure, mixture ratio, flow of each propellant, element count |
| `circuits.ox`, `circuits.fuel` | fluid, temperature, density, flow, pressure drop, pressure drop range with the held Cd error, manifold pressure, Cd, full cone angle |
| `element` | swirl: each stage's nozzle bore and length, swirl chamber, inlet count, hole, arm radius and length, post diameter and wall, post clearance, recess. Orifice: hole count, diameter and length of each circuit. The other types are in the next table |
| `elements` | id and x, y of each element. The types of the next table add `angle_deg`, the direction of the element's local x axis |
| `face` | chamber bore, plate outer diameter and thickness |
| `seals`, `ports` | groove and port positions and sizes |
| `checks`, `buildable` | the [layout checks](injector-layout.md). `buildable` is null when nothing was checked |
| `incomplete` | what a drawing still needs. Those fields are null |

An orifice injector has no element positions yet, so `elements` is empty.

### Element types

For every type but `coax_swirl` and `orifice`, `element.ox` and `element.fuel` each hold one passage. `shape` says which fields it has.

| `shape` | Fields |
|---|---|
| `round` | `hole_count`, `hole_d_mm`, `hole_length_mm`, `area_mm2`, `holes`: `x_mm`, `y_mm` at the face, `angle_deg` from the axis, `azimuth_deg` of the flow direction |
| `annulus` | `inner_d_mm`, `outer_d_mm`, `gap_mm`, `length_mm`, `area_mm2` |
| `port` | `port` (`slot`, `hole` or `gap`), `port_count`, `port_width_mm`, `port_height_mm`, `port_d_mm`, `port_angle_deg`, `area_mm2` |
| `swirl` | `x_mm`, `y_mm`, `area_mm2` and the nozzle, chamber and inlet fields of a bi-swirl stage |

| Type | Further fields of `element` |
|---|---|
| impinging | `included_angle_deg`, `impingement_distance_mm`, `impingement_points`, `free_length_over_d`, `resultant_angle_deg`. Like-impinging adds `spacing_mm` and `cant_deg` |
| `showerhead`, `simplex_swirl` | `spacing_mm` |
| `shear_coax`, `single_swirl` | `center`, `post_outer_d_mm`, `post_wall_mm`, `recess_mm`. Single swirl adds `combined_half_angle_deg` |
| `pintle` | `center`, `pintle_d_mm`, `pintle_wall_mm`, `pintle_bore_d_mm`, `skip_distance_mm`, `combined_half_angle_deg` |

Positions inside an element are in its local axes, with z = 0 at the face and positive into the chamber. Local x points radially outward on the face.

## Drawings

`drawing.views(geometry)` returns the section, the element seen from the chamber and the face as SVG, and `drawing.sheet(geometry)` puts them on one sheet. They read the geometry block and nothing else, so a drawing shows what the CAD module gets. The app's Injector page, the design report and `bsep injector CONFIG --svg out.svg` use them.

A dimension that is null is drawn at a nominal size with a dashed outline and named under the drawing. Drawings are to scale within each view. They are not manufacturing drawings.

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

Per circuit: `cd` (on the nozzle area pi R_n^2), `cone_deg` (full angle), `nozzle_diameter`, `nozzle_length`, `chamber_diameter`, `inlet_count`, `inlet_diameter`, `arm_radius`, `inlet_length`. The other types take the fields of their passages:

| Passage | Fields per circuit |
|---|---|
| Round holes | `cd`, `hole_diameter`, `hole_length` |
| Annulus | `cd`, `annulus_inner_diameter`, `annulus_outer_diameter` |
| Pintle ports | `cd`, `slot_width`, `slot_height`, `hole_diameter`, `hole_count` |
| Swirl nozzle | as above |

Measured pintle ports need a count, from `hole_count` or `element.n_ports`, and a size: `hole_diameter` for round ports, `slot_width` for slots. `slot_width` replaces sized round ports by slots. Anything that would be left unused is refused with the reason. Lengths are at most 0.5 m, port counts at most 400 and inlet counts at most 60.

The face drawing shows up to 3000 openings one by one. Above that each element is drawn as its outline, and a note says so.

Beside them, `external` takes `recess` and `post_wall` for the coaxial types, `impingement_distance` for the impinging types, and `pintle_diameter` and `skip_distance` for the pintle. A field that does not belong to the type is refused.

Anything left out keeps the sized value.

The design flow stays the engine's. With a measured Cd the pressure drop is the one needed at that flow, dp = (mdot / (Cd A))^2 / (2 rho), and the model's Cd error range is dropped for that circuit. Without it the models run on the supplied dimensions and the error range stays.

A Cd measured with water is applied to the propellant unchanged, and the result says so. The sized rows are kept in the result under `sized`.

`external.apply` is the one place that chooses between a measured and a modelled value. Every other result reads its rows:

| Given | Replaces | Read by |
|---|---|---|
| `cd` | the model's Cd and pressure drop. The flow stays the design flow | geometry block, tolerance, residual table, chug screens, fuel margin, report, app |
| `cone_deg` | the exit cone angle and the free-surface angle | jets, sheets, combined and mixed angles, geometry block, report, app |
| `chamber_diameter` | arm radius plus inlet radius as the swirl chamber radius | element body in the layout checks, geometry block, CAD |
| other dimensions | the sized dimension | all of them |

The table holds for every element type. For holes, slots and annuli a given `cd` also sets only the pressure drop, because the jet velocity follows from the design flow and the given area. A given `hole_length` sets the length over diameter of the square-edged Cd correlation when no `cd` is given or entered. The post outer diameter is the middle bore plus two walls, and a given annulus inner diameter smaller than that fails the layout.

Sheet film and axial velocity come from the model on the given dimensions at the design flow, so a measured Cd does not move the momentum ratio. A sheet cannot leave faster than the Bernoulli velocity of its pressure drop. The model itself exceeds it by up to 3.5 %, so with a measured Cd and an excess above 5 % the Cd and the dimensions do not belong together. The velocities, film, momentum ratios and combined angles are then left out and the reason is given. The feed budget and the stability stage keep the pressure drops of the feed block, and a flag gives the value to enter there when the finished injector needs a different one.
