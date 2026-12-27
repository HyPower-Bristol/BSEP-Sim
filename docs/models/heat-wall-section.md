---
stage: cooling
facts:
  Predicts: The hot-wall temperature with the heat that spreads sideways in the liner and the ribs
  features: [H17]
  Known error: Within 1 K of an independent finite-element solution in 18 cases
  Not covered: UNVALIDATED. Roof angles, fillets and two-pass jackets read NOT CHECKED. No heat flows along the engine
  Used in: "[Cooling stage](../guide/cooling.md), 2-D wall section. Config `screens.wall_section`, off by default"
  Code: "`bsep_sim/heat/wall_section.py`, tests in `tests/test_heat_wall_section.py`"
---
# Hot-wall temperature from a 2-D wall section

In the app: Cooling, Inputs, 2-D wall section. The result is in the Jacket table and as its own limit row.

## Why

The cooling march uses one temperature across the cold side of the liner and a straight fin for the rib. In the wall, heat that enters over a rib travels sideways to reach the channel. The hot face is then hotter than the march says.

The app's finite-element cell showed 47 K at the hottest point of the demo engine, when it was still drawn and solved flat. Taken apart:

| Section at x = -2 mm | Hot-face peak | Above the march (1163.5 K) |
|---|---|---|
| Flat cell, with closeout (the app's cell before) | 1210.7 K | +47 K |
| Ring, with closeout (this model) | 1191.3 K | **+28 K** |
| Ring, insulated rib tip | 1203.8 K | +40 K |

- Of this, 19 K belongs to the flat cell. It gives the hot face the pitch at the channel floor, (r + t)/r = 6.3 % wider than the chamber wall, so it takes in too much heat. The march has the right area. By hand, the same flat hot face in the 1-D wall adds 18.7 K.
- The other 28 K is real. The march leaves out sideways conduction in liner and rib, which adds 40 K. It also takes the rib tip as insulated, while the coolant cools the closeout as well, which gives 12 K back.

## Model

Half a channel pitch, normal to the channel, as a sector of the ring. y is the distance from the hot face, x the arc at the channel floor, and lengths across scale with (r + y)/(r + t).

- The hot face has the area of the chamber wall.
- The channel is w wide along its floor, with parallel walls. The rib widens outward.
- The closeout is cooled on the channel side and insulated outside. Without a closeout thickness the rib tip is insulated, the hotter case, and the flag says so.

Bilinear finite elements with k(T). Gas side q(x, T) from [@bartz1957simple] or the heat-load basis of the design, coolant coefficient and coolant temperature are those of the finished march at that station. With the [curvature factor](heat-coolant-curvature.md) on, the coefficient is multiplied by it on the channel floor and divided by it on the closeout, as in the wall cell of the app. Nothing is fitted. The section is solved at 40 stations and at the march's hottest one, about 2 s.

## Results

Difference to the march, K:

| Design | At the hottest point | Largest | Where |
|---|---|---|---|
| Demo 3 kN, 40 bar | +28 | +149 | injector end, 5.4 mm ribs, 1047 K |
| 1 kN, 50 bar | -6 | +235 | injector end |
| 2 kN LOX/methane | +80 | +181 | convergent |
| 2 kN LOX/RP-1 | -13 | +111 | injector end |
| 2 kN N2O/ethanol | +15 | +114 | injector end |
| 2 kN N2O/IPA | +3 | +102 | injector end |
| `e4_like`, no closeout thickness | +38 | +66 | injector end |

The gap at the hottest point is large where the coolant coefficient is high (methane, 49 kW/m²K). Under wide ribs in the chamber it is 100 to 235 K, at places that stay cooler than the throat in these designs.

### While the option is off

The hot wall is then a one-dimensional value, and the result says so. At the hottest point it reads from 13 K high (LOX/RP-1) to 80 K low (LOX/methane) in the example designs, and 28 K low on the demo engine. 80 K is the largest gap among the example designs. It is no bound for another design, which can differ by more, so a design with a wall margin near 80 K needs the option on. A margin under 80 K to the limit is not a clear pass:

| Where | A smaller margin reads |
|---|---|
| Cooling page | Check, with the margin |
| `bsep fire`, plan, envelope | caution |
| Study, optimiser | within the limits but NOT CHECKED |
| Report | REVIEW |
| Datasheet | NOT A CLEAR PASS, with the margin |

With the option on, the 2-D value is compared with the limit as well, and the wall fails when either value is above it. A circuit that the section cannot solve keeps the rule above.

### The wall cell of the app

<figure markdown>
![Temperature and stress in the section at the hottest station](../img/app/cooling-cell.webp)
<figcaption>The section at the hottest station of the demo engine, half a channel and half a rib to each side.</figcaption>
</figure>

The cell at the hottest station (temperature and stress, thermocouple readings) is this ring section, solved with scikit-fem and drawn unrolled. It was flat before.

| Design | March | Flat cell, before | Ring cell, now | Change | Peak hot-face von Mises, before and now |
|---|---|---|---|---|---|
| Demo 3 kN, 40 bar | 1163 K | 1210.8 K | 1191.4 K | -19 K | 2270, 2188 MPa |
| 1 kN, 50 bar | 1791 K | 1829.5 K | 1784.6 K | -45 K | 2890, 2738 MPa |
| 2 kN LOX/methane | 1314 K | 1418.5 K | 1394.2 K | -24 K | 3482, 3379 MPa |
| 2 kN LOX/RP-1 | 1646 K | 1662.4 K | 1633.1 K | -29 K | 2482, 2400 MPa |
| 2 kN N2O/ethanol | 1181 K | 1215.6 K | 1197.0 K | -19 K | 1975, 1916 MPa |
| 2 kN N2O/IPA | 1155 K | 1175.7 K | 1158.2 K | -17 K | 1731, 1680 MPa |

The stress is elastic and solved on the unrolled section with the temperatures of the ring.

## Checks

| Check | Result |
|---|---|
| Channel over the whole pitch, exact ring and slab | within 0.2 % |
| Curved mesh with quadratic triangles (scikit-fem), 18 cases of radius, width, pitch, coefficient and closeout | within 1 K |
| The flat cell of `tools/verify_wall2d.py` at the demo's hottest point, 1210.8 K | 0.1 K |
| The app's ring cell without channels, exact cylinder (two radii) | 0.02 K |
| The app's ring cell against the curved mesh, seven designs and three made-up cases | within 0.5 K |
| [Sector solver](fast-cht-sector.md) (3-D), demo chamber, same coefficient, six stations | peak and mean within 3 K |
| Sector solver, demo hottest point | peak 1.2 K, mean 1.6 K |
| Heat in against heat out | 1e-9 |

Away from the throat the sector solver reads up to 18 K hotter 12 mm on either side, since heat also flows along the engine there.

## Limits

- One way: the 2-D wall takes in 2 to 6 % less heat over the jacket, and the coolant of the march does not see that.
- The coolant coefficient is the march's. It is the same on floor, ribs and closeout unless the curvature factor is on.
- Rectangular channels in a single pass. A roof angle, corner fillets or a double-pass layout read NOT CHECKED.
- On a helical channel the ring has the radius of the chamber wall, which keeps the areas right.
- Conduction along the engine is left out ([axial conduction screen](heat-survival-screens.md)).

Summary keys: `wall2d_T_wg_max`, `wall2d_x_mm`, `wall2d_over_march_at_hottest`, `wall2d_over_march_max`, `wall2d_over_march_max_x_mm`, `wall2d_heat_change`.

## References

<!-- references -->
