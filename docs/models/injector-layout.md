# Injector face layout and buildability checks

**Code:** `bsep_sim/injector/layout.py`. **Tests:** `tests/test_injector_coax_swirl.py`.

The sized elements are placed on the face and checked against the chamber bore, each other, the ports and the seal grooves. A layout that fails a check is reported as one that cannot be built, with the input that moves the failing value.

## Config

All lengths are in metres, under `injector.layout`. Every field is optional. What is left out is listed as not given and is not filled in.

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

`rings` fixes the positions, for example `[{n: 1, radius: 0}, {n: 6, radius: 18.0e-3}]`. Without it one ring, a centre element with a ring, and two rings are tried, and the arrangement with the largest smallest gap is used. The rings together hold at most 1000 elements.

## Equations

The body of a swirl stage is taken as the circle that holds its tangential inlets: r = sqrt((R_in + r_in)^2 + l_in^2). The larger of the two stages is used. The metal between this circle and the swirl chamber is the wall that the inlets start in, and it must be at least the smallest web. The sizing lengthens the inlets to l_in = √(web (web + 2 R_vc)) when their usual length leaves less, searches the pressure drop with the longer inlets, and says so in a flag. A finished injector keeps its given length and fails the check.

## Checks

| Check | Passes when |
|---|---|
| Element body inside the chamber bore | gap to the bore at least the smallest web |
| Fuel nozzle exit to chamber wall | same |
| Web between element bodies | same |
| Igniter and pressure port | clear of the element bodies, the wall and each other by the web |
| Fuel air core clear of the LOx post | core radius at least the post radius |
| Wall round each swirl chamber | r − R_vc at least the smallest web |
| Fuel inlets clear of the LOx post | R_in - r_in at least the post radius |
| LOx post wall | at least `min_post_wall`, when given |
| Inlets fit round the swirl chamber | n d below 2 pi R_in |
| Inlet hole diameter | at least `min_hole`, when given |
| Recess | no longer than the fuel nozzle |
| Seal grooves | outside the chamber bore, inside the plate, clear of each other, with web under the groove |

### Element types

The other [element types](injector-types.md) use the same face, port and seal checks, with the body taken as the circle that holds every hole, nozzle or annulus of the element, drillings included when their length is known. Their own checks are:

| Check | Types | Passes when |
|---|---|---|
| Web between the holes of an element | round holes | smallest wall at the face and along the drillings at least the smallest web |
| Hole diameter | holes and swirl inlets | at least `min_hole`, when given |
| Annulus gap left at the worst tolerance | annulus | gap minus `tolerance` above zero |
| Annulus clear of the post | coaxial | annulus inner diameter at least the post outer diameter |
| Post wall | coaxial | at least `min_post_wall`, when given |
| Recess within the annulus length | coaxial | both given, recess not longer |
| Web between the two nozzles | `simplex_swirl` | at least the smallest web |
| Web between the pintle ports | `pintle` | at least the smallest web at the pintle bore |
| Pintle bore area over port area | `pintle` | at least 1, when `pintle_wall` is given |

### Radii

The post radius is the LOx nozzle radius plus `post_wall`, or plus `t_post` (wall and clearance) when the wall is not given.

The smallest web is 1 mm unless given. It is an assumption, so check it against the process.

## Not covered

No seal between the two propellants is modelled, seal materials are not checked against LOx, and manifolds, plate drilling paths and welds are not drawn. Plate stress is in the structures screen. The checks say whether the features fit, not whether the face survives.
