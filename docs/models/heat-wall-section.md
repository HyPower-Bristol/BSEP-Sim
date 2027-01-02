---
stage: cooling
facts:
  Predicts: The hot-wall temperature with the heat that spreads sideways in the liner and the ribs
  features: [H17]
  Known error: Within 1 K of an independent finite-element solution in 18 cases
  Not covered: UNVALIDATED. No held test measured a hot wall over wide ribs. Roof angles, fillets and two-pass jackets read NOT CHECKED in the limit check, the app shows a separate cell for the first two. No heat flows along the engine
  Used in: "Every check of the hot wall against a limit. For the whole wall: [Cooling stage](../guide/cooling.md), 2-D wall section, config `screens.wall_section`"
  Code: "`bsep_sim/heat/wall_section.py`, tests in `tests/test_heat_wall_section.py`"
---
# Hot-wall temperature from a 2-D wall section

The section is solved without being asked for wherever the hot wall [comes close to its limit](#the-hot-wall-against-its-limit). To see it along the whole wall, switch on Cooling, Inputs, 2-D wall section.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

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

## The hot wall against its limit

The march treats the rib as a thin fin. That holds while \(h\,b/(2k)\) is well below 1, with \(b\) the rib width. At the injector end of the demo engine it is 3.4, and the way across half the rib resists more than the coolant film does. No fixed allowance covers that, so the wall is judged in steps:

1. The march gives a temperature and an estimate gives the gap above it, never less than 80 K.
2. The section is solved at **every** station where the sum comes within 100 K of the limit, and its temperature counts.
3. If no station comes that close, the section is solved where the sum is highest. The estimate only picks stations. It never clears a wall on its own.
4. Where the section cannot be solved, the wall reads **Check**.
5. If the march alone is above the limit, the wall fails whatever the section says. The section is then solved only at the hottest station of the march and where the sum is highest, one or two stations. The hotter of march and section is shown, and the result names which of the two it is. If the section cannot be solved, the value of the march stays and the result says so.

This takes 1 to 3 s for 120 stations. Studies, maps, the envelope and quick fires judge many designs, so they solve about 12 of the stations first. A wall that is above the limit at one of them is refused at once, and its hottest temperature reads **ESTIMATE**. Any other wall is solved at every station that is due, as above, so a hot spot between the first 12 is found before the wall can pass.

| Result | Reads |
|---|---|
| March or section above the limit | Fail. Studies count the design as infeasible, a fire fails |
| Section solved and under the limit, or not needed | Pass |
| Too close, and the section cannot be solved | Check on the Cooling page, not checked for a fire and in a study, unvalidated on the envelope, REVIEW in the report. The datasheet says that it is no clear pass |

In step 5 the section was within 0.5 K of its highest value along the engine in the shipped designs where it is the hotter of the two. With wide ribs, or with a narrow spot in the channels, another station can be hotter: by 4 K and 25 K in the two walls of `tests/test_wall_judged.py`.

The result names the stations, the span they cover and the hottest point, which can be away from the throat. The app draws the solved stations in the wall chart.

### The estimate

Two strips of half a pitch, one over the channel (\(a\), half the channel width) and one over the rib (\(B\), half the rib width), per metre of channel.

\[
G_a = \frac{1}{\frac{t}{k a} + \frac{1}{h a}}, \qquad G_B = \frac{1}{\frac{t}{k B} + \frac{1}{G_f}}, \qquad G_s = \frac{3 k t}{a + B}, \qquad R = \frac{1}{h} + \frac{B}{3 k}
\]

\(G_f\) is a fin of thickness \(B\) and side resistance \(R\) that ends in the closeout as a second fin. \(R\) adds the mean way across half the rib to the coolant film. The strips take in the heat flux of the march and exchange \(Q_s\) through \(G_s\), which gives the mean over the rib \(T_B\). The hottest point is its middle:

\[
T_{hot} = T_B + \frac{Q_s B}{6 k t} + \frac{(Q_B - Q_s) B}{6 k (t + h_c)}
\]

with \(h_c\) the channel height and \(Q_B\) the heat that lands on the rib strip. The estimate reads high, mainly because a hotter wall takes in less heat than the march says.

| Sections | Number | Gap above the march | Estimate over the gap, where that is above 80 K |
|---|---:|---:|---:|
| Seven designs, 25 stations and the hottest | 177 | −13 to +235 K | 1.45 to 3.05 |
| Random, IN718 | 349 | −29 to +414 K | 1.32 to 3.53 |
| Random, copper | 51 | −198 to +29 K | none is above 80 K |

In these 577 sections it was never too low where the gap is above 80 K. Other shapes break it. With 9,144 random IN718 walls it read too low in 91, by up to 58 K, mostly with ribs of 8 to 11 mm over shallow channels. With wide channels over a thin liner the middle of the channel is hottest, which the two strips do not know. That is why every station within 100 K of the limit is solved. The distance held for those 9,144 walls. A search for the worst case found 86 and 88 K, and one extreme shape reached 108 K, so 100 K is no proof for every shape. `python tools/check_wide_ribs.py` repeats it, with the rows in `data/verification/wide_rib_gap.csv`.

### By hand

Demo engine at the injector end: rib 5.44 mm, channel 1.74 mm, liner 0.8 mm, height 2.0 mm, closeout 1.5 mm, q = 4.42 MW/m², h = 22.7 kW/m²K, coolant 404 K, k = 19.6 and 18.2 W/m K.

- Heat on the strips: 3,748 and 11,719 W/m.
- Side resistance of the rib: film 4.4 × 10⁻⁵ and half rib 5.0 × 10⁻⁵ m²K/W.
- Conductances: 10.25, 16.4 and 13.1 W/m K. Mean over the rib 1,027 K, hottest 1,161 K.
- The section gives 1,047 K and the march 899 K.

### A design that passed before

The demo engine with 16 channels in place of 24, at 30 bar, O/F 1.2 and 120 bar feed pressure, has ribs of 4.1 mm near the throat.

| | Hot wall |
|---|---:|
| March | 1,123 K |
| Section, 9 mm ahead of the throat | 1,272 K |
| Limit | 1,255 K |

The margin of the march is 132 K, so a fixed 80 K let it pass. It fails now.

### Which checks use the hotter wall

| Check | Hot-wall temperature it reads |
|---|---|
| Strength limit, melting point | march, or the section where it was solved and is hotter |
| Yield, shakedown, fatigue, creep, buckling, throat growth | hottest point of the section, solved at every station |
| Coating surface and bond line | hottest point of the section |
| Channel-fault what-if | march, and beside it the hottest point of the section |
| Heat-load threshold of the report | hottest point of the section |
| Critical heat flux | hottest wetted point of the section, at the stations with the smallest margins |
| Hardware offset `wall_2d_offset` | it counts only where it is hotter than the section |
| Bulk coolant, jacket pressure, heat into the coolant | march. The section takes in 2 to 6 % less heat, so these read high |
| Start of boiling, decomposition of the fuel | march. The wetted wall of the seven designs is within 0.5 % of it or cooler. On other sections the hottest wetted corner was up to 14 % further above the coolant |
| Start-up peak, soak-back | march. The page gives the overshoot, and no limit is held against the peak |
| Delivered Isp, axial conduction | march. No limit depends on them |

The structural checks put the hottest point in place of the whole hot face. That is on the safe side: at the injector end the elastic stress reads 41 % above finite elements, at the throat 4 % below the flat section.

### The wall cell of the app

<figure markdown>
![Temperature and stress in the section at the hottest station](../img/app/cooling-cell.webp)
<figcaption>The section at the hottest station of the demo engine, half a channel and half a rib to each side.</figcaption>
</figure>

The cell at the hottest station (temperature and stress, thermocouple readings) is this ring section, solved with scikit-fem and drawn unrolled. The stress of quadratic elements is read at the 2 x 2 Gauss points of each cell, carried to its corners and averaged at the nodes. On the demo engine that is within 0.2 % of the least-squares fit used before, without its ripples beside the channel corners. The corners are sharp, so the stress at the corner node itself rises with a finer mesh and is not a strength figure. The cell was flat before.

| Design | March | Flat cell, before | Ring cell, now | Change | Peak hot-face von Mises, before and now |
|---|---|---|---|---|---|
| Demo 3 kN, 40 bar | 1163 K | 1210.8 K | 1191.4 K | -19 K | 2270, 2188 MPa |
| 1 kN, 50 bar | 1791 K | 1829.5 K | 1784.6 K | -45 K | 2890, 2738 MPa |
| 2 kN LOX/methane | 1314 K | 1418.5 K | 1394.2 K | -24 K | 3482, 3379 MPa |
| 2 kN LOX/RP-1 | 1646 K | 1662.4 K | 1633.1 K | -29 K | 2482, 2400 MPa |
| 2 kN N2O/ethanol | 1181 K | 1215.6 K | 1197.0 K | -19 K | 1975, 1916 MPa |
| 2 kN N2O/IPA | 1155 K | 1175.7 K | 1158.2 K | -17 K | 1731, 1680 MPa |

The stress is elastic and solved on the unrolled section with the temperatures of the ring.

The 1 kN and 2 kN rows are from before their channels were widened from 1.00 to 1.05 mm, the least width that keeps 1.0 mm in a built part. That makes their walls 7 to 17 K hotter in the march.

The two N2O rows, here and under [Results](#results), are from the examples as they were at an O/F of 3.0. They now run at 2.5 and 2.4 with shallower channels. The march gives 1047 K for N2O/ethanol and 952 K for N2O/IPA, and the ring cell 1058 K and 971 K.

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

## Against measurements

No held test gives the temperature of a hot wall over wide ribs. The copper chambers of NASA TM-88805 and TM-81503 had thermocouples in the ribs, and neither report prints the channel dimensions. The section therefore stays UNVALIDATED.

The two fires of [Engine 4](../verification/e4-regen.md), with ribs of 4.0 mm in the chamber, test only the heat:

| Fire | Predicted over fitted coolant rise, march | With the heat of the section | Hot wall, march | Hot wall, section |
|---|---:|---:|---:|---:|
| 3 | 2.95 | 2.90 | 948 K | 969 K |
| 4 | 2.24 | 2.20 | 1,094 K | 1,123 K |

The prediction moves 2 % towards the measurement. That is far less than the other causes on that page, so it says nothing about the wall temperature.

## Keys

`wall_judged_T_max`, `wall_judged_x_mm`, `wall_judged_limit`, `wall_judged_due`, `wall_judged_solved`, `wall_judged_stations`, `wall_judged_open`, `wall_judged_ok`. From Python: `heat.wall_section.judge(res, limit)`.

With the option on also: `wall2d_T_wg_max`, `wall2d_x_mm`, `wall2d_over_march_at_hottest`, `wall2d_over_march_max`, `wall2d_over_march_max_x_mm`, `wall2d_heat_change`.

## References

<!-- references -->

### The printed channel shape

Where the design has a roof or rounded corners, the app solves the cell a second time with that shape (`bsep_sim/structures/printed_cell.py`). It is one whole pitch between two rib centres, because a roof makes the two side walls different. The two rib centres are tied to each other. Loads, films and material are those of the half cell. The cooling march already counts the area and the wetted wall of the printed channel.

| Demo engine, x −2 mm, coolant coefficient held | Hot-face peak, K | Hot-face stress, MPa | Highest on the channel wall, MPa |
|---|---|---|---|
| Rectangle, half cell | 1191.4 | 2188 | sharp corner, no value |
| Rectangle, this solver | 1191.4 | 2186 | sharp corner, no value |
| Corner radius 0.2 mm | 1204.7 | 2198 | 1396 |
| Corner radius 0.4 mm | 1219.5 | 2203 | 1310 |
| Roof 0.4 mm out, corner radius 0.2 mm | 1208.5 | 2216 | 1458 |

Rounded corners take away metal surface that the coolant touches, so the hot face runs hotter than the rectangle says. With a radius the stress at the corner settles: 1302, 1396 and 1434 MPa on three meshes, each twice as fine, so the value of the app is about 3 % low. UNVALIDATED. The hot-wall check above reads NOT CHECKED for such a channel where the wall comes close to the limit, and its note says that the printed shape can run hotter, but a peak above the limit with the printed shape fails the page Wall cell.

The picture along the engine solves the same cell at about 40 stations on a mesh half as fine, which changes the hot face by 0.1 %. It draws straight lines between them. At 46 more stations solved in between, the line was off by at most 1.5 % in stress and 2 K in temperature, both where the chamber starts to narrow. The wall is cut through the middle of a rib, and the hot face behind it shows the highest value across the channel: 2,187 MPa against 2,108 MPa in the cut.
