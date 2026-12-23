---
stage: nozzle
facts:
  Decides: Area ratio, chamber size, bell shape and length
  Gives: Throat and exit diameter, engine length, exit pressure, separation margin and delivered specific impulse
  Command line: "`bsep run`, `bsep contour`, `bsep size`, `bsep sideload`, `bsep exhaust`, `bsep export`"
  Theory: "[Delivered Isp losses](../models/nozzle-losses.md), [Flow separation](../models/nozzle-separation.md), [Throat discharge](../models/nozzle-discharge.md)"
moved:
  choose-how-far-the-gas-expands: [choosing-the-area-ratio]
  size-the-chamber: [choosing-the-chamber-size]
  see-where-the-specific-impulse-goes: [where-the-specific-impulse-goes]
  read-the-results: [results]
  compare-bell-shapes: [other-shapes-and-other-checks]
  solve-the-flow-in-two-dimensions: [studies-on-this-stage]
---
# Nozzle and chamber

This stage draws the inside shape of the engine. The throat size comes from the thrust set on the Combustion stage. You choose how large the chamber is, how far the gas expands and how the bell is curved.

<figure markdown>
![The Bell page of the Nozzle and chamber stage with a cone and three bells drawn over each other](../img/app/nozzle.webp)
<figcaption>The Bell page of this stage. The branches on the left open one task at a time.</figcaption>
</figure>

| Branch | Use it to |
|---|---|
| :app-expansion: | choose the area ratio |
| :app-contour: | size the chamber, round the throat, compare bells, and check that the engine fits your machines |
| :app-losses: | see where the specific impulse goes |
| :app-altitude: | see this nozzle at height and at lower chamber pressure |
| :app-flow: | solve the flow in two dimensions, and find the load on a deflector |
| :app-nozzle_sweeps: | plot results over one input |
| :app-cut_back: | see what a shorter or a different bell would do |

## Choose how far the gas expands

A larger nozzle turns more of the gas pressure into thrust, until the exit pressure falls below the pressure outside. Beyond that point a larger nozzle loses thrust at sea level.

Open :app-expansion:. The first chart shows the specific impulse over the area ratio, at your ambient pressure and in vacuum.

<figure markdown>
![Specific impulse against area ratio with a flat maximum near the demo engine](../img/app/nozzle-sweep.webp)
<figcaption>Specific impulse against area ratio. The best value at sea level is broad, and the demo engine is close to it.</figcaption>
</figure>

1. Set **Ambient pressure** to the pressure where the engine fires.
2. Read the best area ratio under the chart. The demo engine has 6, and 5.52 is the best at sea level. The two differ by 0.1 s.
3. Read **Exit p / separation p**. Above 1 the flow stays on the wall. The stage asks you to read a warning below 1.2.
4. Press **Set the best area ratio**, or type your own.

For an engine fired on a test stand, choose an area ratio a little below the peak. The engine is shorter and the separation margin is larger. For flight, look at :app-altitude: and the [vehicle model](../models/flight.md), because a larger area ratio pays off as the outside pressure falls.

**Work out the side load** gives the sideways force while the engine starts and the flow is still separated. It is at most 230 N for the demo engine between 2 and 40 bar, and no longer there above 16.2 bar. Below 2 bar it is not checked, and it still rises towards that end. The published estimate beside it [failed its comparison](../models/nozzle-separation.md#side-loads), so size the mounts with the ceiling and a margin of your own.

## Size the chamber

Open :app-chamber:. L\* sets how long the propellants have to mix and burn. The contraction ratio sets the shape of that volume, and a larger value makes the chamber shorter and wider.

| L\* of the demo engine | Gas residence time | Length of the engine | Wall that has to be cooled |
|---:|---:|---:|---:|
| 0.88 m | 1.37 ms | 223 mm | 392 cm² |
| **1.10 m** | **1.71 ms** | **260 mm** | **463 cm²** |
| 1.375 m | 2.14 ms | 306 mm | 552 cm² |

The software does not predict how much c\* efficiency a larger chamber would give, so the page shows only its cost. Take L\* from engines that used the same propellants and injector type. Click a point in the chart and press **Set L\*** to take it.

## Round the throat

Open :app-throat:. The throat diameter follows from the thrust. You choose how sharply the wall turns before and after it.

| Upstream radius / throat radius | Discharge coefficient | Hot wall, peak | Length |
|---:|---:|---:|---:|
| 0.75 | 0.9867 | 1,178 K | 257 mm |
| **1.5** | **0.9946** | **1,164 K** | **260 mm** |
| 3 | 0.9982 | 1,149 K | 264 mm |

A rounder throat passes a little more gas and runs cooler. On the demo engine twice the radius takes 15 K off the wall and adds 4 mm. The downstream radius only shapes the start of the bell.

## Compare bell shapes

Open :app-bell: and press **Compare the shapes**. It draws a cone and three bells with your area ratio over each other.

<figure markdown>
![A cone and three bells from the throat to the exit, with a table of length, angles and specific impulse](../img/app/nozzle-bell.webp)
<figcaption>The four shapes for the demo engine.</figcaption>
</figure>

| Shape | Throat to exit | Divergence factor λ | Isp with λ |
|---|---:|---:|---:|
| Cone, 15° | 69.5 mm | 0.9830 | 227.2 s |
| **Parabola, this design** | **59.1 mm** | **0.9900** | **228.8 s** |
| Ideal contour, cut | 59.1 mm | 0.9855 | 227.8 s |
| Optimum bell | 59.1 mm | 0.9861 | 227.9 s |

Do not choose the parabola because its number is the highest. Its λ is read from a published chart, and that chart reads up to 0.004 high. The app shows this as ± 0.004, or ± 0.9 s. The λ of the other two bells comes from a calculation of the flow. After that correction the three bells are equal within the accuracy of the model, and the cone is longer.

**Take the angles from Rao's chart** sets both angles of a parabola from a [published chart](../models/nozzle-moc.md#bell-angles). A wall drawn somewhere else goes in through **Contour from a file** on the :app-contour: page, as a [CSV or DXF drawing](../models/contour-import.md).

## Check that it fits your machines

Open :app-size_limits: and enter what you can make or measure: the smallest throat, the largest exit diameter and the greatest length. No limit is assumed. A limit that is broken fails the stage.

**What would fit** then gives the largest or smallest value that meets it.

| Limit | Answer for the demo engine |
|---|---|
| Throat at least 30 mm | a thrust of 4,248 N or more, or a chamber pressure of 29.3 bar or less |
| Exit at most 55 mm | a thrust of 2,380 N or less, or an area ratio of 4.75 or less |
| Length at most 240 mm | an area ratio of 3.80 or less |

[Size limits](../models/size-limits.md) shows how the values are found.

## See where the specific impulse goes

Open :app-losses:.

<figure markdown>
![Losses from the ideal to the delivered specific impulse of the demo engine](../img/app/nozzle-losses.webp)
<figcaption>Performance and losses. The largest loss belongs to combustion and is set on that stage.</figcaption>
</figure>

The nozzle accounts for 5.1 s of the 22.5 s lost on the demo engine. Divergence takes 2.3 s, the boundary layer 2.1 s and reaction rates 0.7 s. The last two can be left out to compare with a program that does not have them. [Delivered Isp losses](../models/nozzle-losses.md) gives the equations.

## Look at height and at lower pressure

:app-altitude: shows the thrust and the specific impulse of this nozzle from sea level to vacuum. **Run the throttle points** then runs the finished hardware at lower chamber pressures. It takes about 30 s.

| Chamber pressure | Thrust | Isp delivered | Exit p / separation p | Hot wall, peak | Injector pressure drop / chamber pressure |
|---:|---:|---:|---:|---:|---:|
| **40 bar** | **2,933 N** | **226.0 s** | **2.72** | **1,163 K** | **0.200** |
| 30 bar | 2,123 N | 218.1 s | 1.96 | 1,142 K | 0.150 |
| 20 bar | 1,312 N | 202.2 s | 1.23 | 1,111 K | 0.100 |

Two limits come closer as the demo engine is throttled. At 20 bar the flow is almost at separation, and the injector has half of its relative pressure drop left, which makes [chug](injector.md) more likely.

## Solve the flow in two dimensions

The other pages treat the gas as one-dimensional. Open :app-flow: and press **Run the flow solver** to check that. It takes about 12 s, and it leaves out friction, wall heat and reactions.

| Demo engine | Two dimensions | One dimension |
|---|---:|---:|
| Thrust at sea level, no boundary layer | 2,943 N | 3,000 N |
| Mass flow | 1.319 kg/s | 1.323 kg/s |
| Discharge coefficient of the throat | 0.9941 | 0.9946 |
| Mach number at the exit, mean | 3.01 | 2.96 |

The thrust is 1.9 % lower, because the gas at the exit does not all move along the axis. Most of that is the divergence loss, worked out in another way. :app-flow_inside: draws the field. Look there for lines that run together, which mark a shock.

## Find the load on a deflector

Open :app-exhaust: and enter where the plate stands, its angle to the jet and what it is made of. **Work out the loads** gives the force, the pressure and the heat on it. A steel plate 25 mm thick, 0.5 m behind the demo engine and at 30° to the jet, sees 750 N along the jet and 1,299 N across it. [Exhaust on the stand](../models/exhaust-loads.md) shows how the time to melting is found.

## Shorten or swap the bell

Open :app-cut_back:. **Cut back** shortens the bell of a finished engine, and **Swap** puts another one on the same chamber. Cut back to an area ratio of 4.8, the demo engine loses 16 mm and 23 N at sea level. The new edge leaves the wall at 14.5° where the old one had 9°, so the divergence loss goes up.

A bolt-on extension has [its own stage](extension.md), and [Nozzle extension and swap](../models/nozzle-extension.md) describes all three.

## Read the results

<figure markdown>
![Wall pressure and Mach number along the engine](../img/app/nozzle-charts.webp)
<figcaption>Wall pressure and Mach number along the demo engine. The upper plot shows the wall pressure near the exit, with the pressure outside and the one at which the flow separates.</figcaption>
</figure>

| Result | What to look for |
|---|---|
| Throat Ø | 25.21 mm on the demo engine. Everything else scales from it |
| Exit Ø, length | whether the engine fits the printer and the vehicle |
| Exit p / ambient p | near 1 is best at this ambient pressure. The demo engine gives 0.89 |
| Exit p / separation p | above 1 the flow stays on the wall |
| Divergence loss λ | share of the momentum that leaves along the axis. 0.9900 on the demo engine |
| Isp delivered | specific impulse after every loss |

## Inputs

These are the inputs of the whole stage. Each branch shows the ones it uses.

<figure markdown>
![Section of the demo engine with the area ratio, contraction, L star, bell length and the three wall angles marked](../img/diagrams/nozzle-inputs.svg){.diagram}
<figcaption>What each input controls, drawn to scale from the demo engine. Inputs are in blue.</figcaption>
</figure>

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Area ratio, exit / throat, ε | `chamber.eps` | 6 | Exit area divided by throat area |
| Exit pressure, p<sub>e</sub> | solved | 0.90 bar | Enter a value here to have ε solved for it |
| Characteristic length, L\* | `chamber.l_star` | 1.1 m | Chamber volume up to the throat, divided by throat area. The cylinder length is solved from it |
| Contraction ratio | `chamber.contraction` | 6 | Chamber area divided by throat area |
| Ambient pressure | `operating.p_amb` | 1.0132 bar | Pressure outside the nozzle |
| Nozzle shape | `chamber.divergent` | bell (parabola) | Parabola, optimum bell, [ideal contour](../models/nozzle-moc.md) or cone. A cone needs its half angle |
| Bell start angle | `chamber.theta_n_deg` | 24° | Wall angle just after the throat |
| Bell exit angle | `chamber.theta_e_deg` | 9° | Wall angle at the exit |
| Cone half-angle | `chamber.alpha_deg` | not used | Only for a cone. The app starts it at 15° |
| Bell length, 15° cone is 1 | `chamber.l_frac` | 0.85 | Fraction of the length of a 15° cone with the same area ratio |
| Convergent angle | `chamber.theta_conv_deg` | 35° | Slope of the wall between the chamber and the throat |
| Chamber arc radius / throat radius | `chamber.r_cu_over_rt` | 1 | Rounds the corner where the cylinder meets the convergent part |
| Upstream radius / throat radius | `chamber.r1_over_rt` | 1.5 | Wall radius just before the throat. It sets the [discharge coefficient](../models/nozzle-discharge.md) and moves the hot wall a little |
| Downstream radius / throat radius | `chamber.r2_over_rt` | 0.8 | Wall radius just after the throat |
| Boundary-layer loss, reaction-rate loss | `losses` | included | What the delivered specific impulse takes into account |

## What each input changes

Each row is one change to the demo engine. The first row is the starting point. Wall temperatures are those of the app. `bsep run` prints up to 1 K less, because the app reads the IPA properties from a table.

| Change | Isp delivered | Exit Ø | Length | Exit p / separation p | Hot wall | Δp jacket |
|---|---:|---:|---:|---:|---:|---:|
| None | 226.0 s | 61.8 mm | 260 mm | 2.72 | 1,164 K | 7.4 bar |
| ε 4 | 225.4 s | 50.6 mm | 242 mm | 4.83 | 1,176 K | 6.8 bar |
| ε 5 | 226.3 s | 56.4 mm | 251 mm | 3.51 | 1,169 K | 7.0 bar |
| ε 8 | 223.4 s | 71.6 mm | 275 mm | 1.83 | 1,154 K | 8.1 bar |
| ε 10 | 219.2 s | 80.8 mm | 290 mm | 1.35 | 1,147 K | 9.0 bar |
| L\* 0.8 m | 226.0 s | 61.8 mm | 210 mm | 2.72 | 1,164 K | 6.5 bar |
| L\* 1.4 m | 226.0 s | 61.8 mm | 310 mm | 2.72 | 1,164 K | 8.3 bar |
| Contraction 4 | 226.0 s | 61.8 mm | 346 mm | 2.72 | 1,164 K | 8.6 bar |
| Contraction 8 | 226.0 s | 61.8 mm | 219 mm | 2.72 | 1,164 K | 7.0 bar |
| Ideal contour, cut | 225.0 s | 61.8 mm | 260 mm | 2.72 | 1,163 K | 7.5 bar |
| Optimum bell | 225.1 s | 61.8 mm | 260 mm | 2.72 | 1,163 K | 7.4 bar |
| Bell length 1.0 | 226.0 s | 61.8 mm | 270 mm | 2.72 | 1,158 K | 7.6 bar |

Three things in this table need care.

- The divergence loss of a parabola is read from a chart against bell length. It does not respond to the start and exit angles, so changing those leaves the specific impulse at 226.0 s.
- The chart is held at bell lengths of 0.60, 0.85 and 1.00 only. For a parabola of any other length the software gives no delivered specific impulse.
- L\* and contraction leave the specific impulse unchanged because the c\* efficiency is an input. A real chamber that is too short burns less completely.

## When a check fails

### The nozzle separates

**Exit p / separation p** is below 1. The flow leaves the wall inside the bell, thrust becomes uncertain and the side force can bend the engine.

- Reduce the area ratio. This has the largest effect.
- Raise the chamber pressure.
- Check the lowest pressure of the fire as well as the design point. A throttled engine or a slow start separates first.

The [separation criterion](../models/nozzle-separation.md) missed measured bell nozzles by 23 to 26 % on average, and the one-dimensional wall pressure makes it err towards early separation. Keep the ratio above 1.2.

### No delivered specific impulse

A loss has no source for this shape or length, so the total is left out. The value with c\* efficiency is still given on the Combustion stage. Use a parabola with a bell length of 0.60, 0.85 or 1.00, the optimum bell, the ideal contour or a cone.

### The engine is too long

A contraction of 8 shortens the demo engine by 41 mm. A lower L\* shortens it further and risks incomplete combustion, which this software cannot judge.

## Command line

```bash
bsep run configs/demo_3kN_40bar.yaml                         # results and contour.csv
bsep extension configs/demo_3kN_40bar.yaml --pc 40 --of 1.2 \
  --swap eps=8,theta_n_deg=24,theta_e_deg=9,l_frac=0.85       # another bell on the same chamber
bsep export configs/demo_3kN_40bar.yaml                      # contour as CSV and DXF for CAD
```

```yaml
chamber:
  thrust: 3000.0          # N, ideal, sizes the throat
  eps: 6.0                # exit area / throat area
  contraction: 6.0        # chamber area / throat area
  l_star: 1.1             # m
  theta_conv_deg: 35.0
  r_cu_over_rt: 1.0       # radius where the chamber meets the convergent part / throat radius
  r1_over_rt: 1.5         # wall radius before the throat / throat radius
  r2_over_rt: 0.8         # wall radius after the throat / throat radius
  divergent: parabola     # parabola, toc, tic or cone
  theta_n_deg: 24.0
  theta_e_deg: 9.0
  l_frac: 0.85
```
