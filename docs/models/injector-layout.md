---
stage: injector
facts:
  Gives: Positions of the elements on the face, and whether they can be built there
  features: [I01]
  Known error: None. The checks compare dimensions
  Not covered: Whether the face survives, and any seal between the two propellants
  Used in: "[Injector stage](../guide/injector.md). Config `injector.layout`"
  Code: "`bsep_sim/injector/layout.py`, tests in `tests/test_injector_coax_swirl.py`"
moved:
  use-in-the-software: [config]
  checks: [equations, radii]
  checks-of-the-other-element-types: [element-types]
---
# Injector face layout

The elements have to fit on the face with metal between them. The layout places them and checks every gap. A layout that fails is marked as one that cannot be built, with the input that would fix it. It also fails the Injector stage and the design report, which name every check that failed. An injector that could not be sized reads **NOT CHECKED** in both.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Use in the software

```yaml
injector:
  n_elements: 6
  t_post: 0.5e-3
  rbar_in_fuel: 1.1
  layout:
    recess: 1.0e-3
    post_wall: 0.4e-3
    tolerance: 2.0e-5
    min_web: 1.0e-3
    plate_thickness: 12.0e-3
    plate_outer_diameter: 110.0e-3
    igniter: {radius: 0.0, diameter: 8.0e-3}
    pressure_port: {radius: 24.0e-3, angle_deg: 30, diameter: 3.0e-3}
    seals:
      - {name: chamber, mean_diameter: 80.0e-3, width: 3.0e-3, depth: 2.0e-3}
```

All lengths are in metres and every field is optional. A field you leave out is listed as not given, and its check does not run.

Without `rings` the software tries one ring, a ring with an element in the middle, and two rings. It keeps the one with the largest gap. To set the positions yourself, give for example `rings: [{n: 1, radius: 0}, {n: 6, radius: 18.0e-3}]`. The rings together hold at most 1,000 elements.

## Checks

| Check | Passes when |
|---|---|
| Element inside the chamber bore | the gap to the bore is at least `min_web` |
| Fuel nozzle to chamber wall | the same |
| Between two elements | the same |
| Igniter and pressure port | clear of the elements, the wall and each other by `min_web` |
| Fuel air core clear of the LOx post | the core is wider than the post |
| Fuel inlets clear of the LOx post | the holes do not cut into it |
| LOx post wall | at least `min_post_wall`, if given |
| Inlets fit round the swirl chamber | the holes together are shorter than the circumference |
| Wall round each swirl chamber | the metal from the chamber out to the circle of Eq. (1) is at least `min_web` |
| Inlet hole diameter | at least `min_hole`, if given |
| Recess | no longer than the fuel nozzle |
| Seal grooves | outside the bore, inside the plate, clear of each other and with metal under them |

An element takes up the circle that holds its tangential inlets,

\[
r = \sqrt{(R_{in} + r_{in})^2 + l_{in}^2} \tag{1}
\]

where \(R_{in}\) is the radius at which the inlets enter, \(r_{in}\) their radius and \(l_{in}\) their length. The larger of the two swirlers counts. The dimensions are those of the [swirl element model](injector-swirl.md), after [@yoon2018swirl].

When the usual inlet length leaves less than `min_web` round a swirl chamber of radius \(R_{vc}\), the sizing makes the inlets longer,

\[
l_{in} = \sqrt{w\,(w + 2 R_{vc})} \tag{2}
\]

with \(w\) equal to `min_web`. It then searches the pressure drop with the longer inlets and says so in a flag. A finished injector keeps the length you give and fails the check.

`min_web` is 1 mm unless you give it. That is an assumption, so ask whoever makes the plate.

### Checks of the other element types

The other [types](injector-types.md) use the same checks for the face, ports and seals. An element then takes up the circle that holds all its holes, nozzles or rings. These come on top.

| Check | Types | Passes when |
|---|---|---|
| Metal between the holes of an element | round holes | at least `min_web`, at the face and along the drillings |
| Hole diameter | holes and swirl inlets | at least `min_hole`, if given |
| Gap of the ring | with a ring | still open when every `tolerance` adds up |
| Ring clear of the post, and post wall | coaxial | the ring starts outside the post, and the wall is at least `min_post_wall` |
| Recess | coaxial | not longer than the ring |
| Metal between the two nozzles | `simplex_swirl` | at least `min_web` |
| Metal between the ports | `pintle` | at least `min_web` at the bore |
| Bore of the pintle over its ports | `pintle` | at least 1, if `pintle_wall` is given |

### The demo engine

The demo engine passes every check with `rbar_in_fuel: 1.1`. The fuel air core then clears the LOx post by 0.07 mm, which is thin for a printed part. With a ratio of 1 the fuel inlets cut 0.10 mm into the post, as the [injector guide](../guide/injector.md#the-fuel-inlets-cut-into-the-lox-post) shows.

<a id="not-covered"></a>
## Not covered

- A seal between LOx and fuel, and whether a seal material is safe with LOx
- Manifolds, drill paths and welds
- Stress in the plate, which is a check on the [Structure stage](structures-survival.md#flange-and-injector-plate)

## References

<!-- references -->
