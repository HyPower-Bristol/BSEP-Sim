# Hot-wall temperature from a 2-D wall section

**Code:** `bsep_sim/heat/wall_section.py`. **Tests:** `tests/test_heat_wall_section.py`. Config: `screens: {wall_section: true}`. Off by default. It changes no other result.

In the app: Cooling, Inputs, 2-D wall section. The result is in the Jacket table and as its own limit row.

## Why

The cooling march uses one temperature across the cold side of the liner and a straight fin for the rib. In the wall, heat that enters over a rib travels sideways to reach the channel. The hot face is then hotter than the march says.

The app's finite-element cell showed 47 K at the hottest point of the demo engine. Taken apart:

| Section at x = -2 mm | Hot-face peak | Above the march (1163.5 K) |
|---|---|---|
| Flat cell, with closeout (the app's finite elements) | 1210.7 K | +47 K |
| Ring, with closeout (this model) | 1191.3 K | **+28 K** |
| Ring, insulated rib tip | 1203.8 K | +40 K |

- **19 K belongs to the flat cell.** It gives the hot face the pitch at the channel floor, (r + t)/r = 6.3 % wider than the chamber wall, so it takes in too much heat. The march has the right area. By hand, the same flat hot face in the 1-D wall adds 18.7 K.
- **28 K is real.** The march leaves out sideways conduction in liner and rib, which adds 40 K. It also takes the rib tip as insulated, while the coolant cools the closeout as well, which gives 12 K back.

## Model

Half a channel pitch, normal to the channel, as a sector of the ring. y is the distance from the hot face, x the arc at the channel floor, and lengths across scale with (r + y)/(r + t).

- The hot face has the area of the chamber wall.
- The channel is w wide along its floor, with parallel walls. The rib widens outward.
- The closeout is cooled on the channel side and insulated outside. Without a closeout thickness the rib tip is insulated, the hotter case, and the flag says so.

Bilinear finite elements with k(T). Gas side q(x, T), coolant coefficient and coolant temperature are those of the finished march at that station. Nothing is fitted. The section is solved at 40 stations and at the march's hottest one, about 2 s.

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

The gap at the hottest point is large where the coolant coefficient is high (methane, 49 kW/m²K). Under wide ribs in the chamber it is 100 to 235 K, at places that stay cooler than the throat in these designs.

## Checks

| Check | Result |
|---|---|
| Channel over the whole pitch, exact ring and slab | within 0.2 % |
| Curved mesh with quadratic triangles (scikit-fem), 18 cases of radius, width, pitch, coefficient and closeout | within 1 K |
| The flat cell of `tools/verify_wall2d.py` at the demo's hottest point, 1210.8 K | 0.1 K |
| [Sector solver](fast-cht-sector.md) (3-D), demo chamber, same coefficient, six stations | peak and mean within 3 K |
| Sector solver, demo hottest point | peak 1.2 K, mean 1.6 K |
| Heat in against heat out | 1e-9 |

Away from the throat the sector solver reads up to 18 K hotter 12 mm on either side, since heat also flows along the engine there.

## Limits

- One way: the 2-D wall takes in 2 to 6 % less heat over the jacket, and the coolant of the march does not see that.
- The coolant coefficient is the march's, the same on floor, ribs and closeout.
- Rectangular channels in a single pass. A roof angle, corner fillets or a double-pass layout read NOT CHECKED.
- On a helical channel the ring has the radius of the chamber wall, which keeps the areas right.
- Conduction along the engine is left out ([axial conduction screen](heat-survival-screens.md)).

Summary keys: `wall2d_T_wg_max`, `wall2d_x_mm`, `wall2d_over_march_at_hottest`, `wall2d_over_march_max`, `wall2d_over_march_max_x_mm`, `wall2d_heat_change`.
