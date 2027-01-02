---
stage: nozzle
facts:
  Decides: Area ratio, chamber size, bell shape and length
  Gives: Throat and exit diameter, engine length, exit pressure, separation margin and delivered specific impulse
  Command line: "`bsep run`, `bsep contour`, `bsep size`, `bsep sideload`, `bsep exhaust`, `bsep export`"
  Theory: "[Delivered Isp losses](../models/nozzle-losses.md), [Flow separation](../models/nozzle-separation.md), [Throat discharge](../models/nozzle-discharge.md)"
---
# Nozzle and chamber

This stage draws the inside shape of the engine. The throat size comes from the thrust set on the Combustion stage. You choose how large the chamber is, how far the gas expands and how the bell is curved.

<figure markdown>
![The Nozzle and chamber stage with the engine, its inputs and the contour](../img/app/nozzle.webp)
<figcaption>The Nozzle and chamber stage with the demo engine, coloured by Mach number.</figcaption>
</figure>

## Inputs

<figure markdown>
![Section of the demo engine with the area ratio, contraction, L star, bell length and the three wall angles marked](../img/diagrams/nozzle-inputs.svg){.diagram}
<figcaption>What each input controls, drawn to scale from the demo engine. Inputs are in blue.</figcaption>
</figure>

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Area ratio, exit / throat, ε | `chamber.eps` | 6 | Exit area divided by throat area |
| Exit pressure, p<sub>e</sub> | solved | 0.91 bar | Enter a value here to have ε solved for it |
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

### The pages of this stage

Each branch of the model tree has its own inputs, picture and main action.

| Branch | What it shows | Main action |
|---|---|---|
| Expansion | specific impulse over the area ratio, wall pressure against the ambient and the separation pressure, Mach number, side load at start | sets the area ratio with the highest value at this ambient pressure |
| Chamber and contour | the whole wall with its dimensions, and a wall from a file | saves the contour as CSV |
| Chamber, Throat | that piece with its dimensions, and its size, residence time, discharge coefficient or hot wall over one input | sets the value picked in the chart |
| Bell | the wall from the throat to the exit, with other shapes drawn over it | compares a cone and three bells |
| Size limits | the wall against the limits | works out what would fit |
| Performance and losses | every loss from ideal to delivered | works the losses out again |
| Altitude and throttle design | specific impulse and thrust over altitude, and this hardware at lower chamber pressures | runs the throttle points |
| Flow field | the two-dimensional gas flow beside the one-dimensional values, the field inside the nozzle, and the exhaust on a deflector | runs the flow solver |
| Plume | the exhaust and its shock diamonds over altitude and chamber pressure, [indicative only](#plume) | computes the plume points |
| Sweeps | one input over a range against thrust coefficient, exit pressure, size and separation margin. You can add, copy and rename sweeps | new sweep |
| Chamber Mach and freeze point | the pressure lost in the chamber, and the specific impulse if the reactions stop at a point | switches the finite-area chamber on |
| Sizing checks | the design beside published rules of thumb | saves the values |
| Cut-back and swap | the cut or the new divergent part drawn on the wall, thrust and separation | works out the change |

### Choosing the area ratio

A larger nozzle turns more of the gas pressure into thrust, until the exit pressure falls below the pressure outside. Beyond that point a larger nozzle loses thrust at sea level.

<figure markdown>
![Specific impulse against area ratio with a flat maximum near the demo engine](../img/app/nozzle-sweep.webp)
<figcaption>The area-ratio sweep. The best value at sea level is broad, and the demo engine is close to it.</figcaption>
</figure>

For an engine fired on a test stand, choose an area ratio a little below the peak. The engine is shorter and the separation margin is larger. For flight, use the altitude chart and the [vehicle model](../models/flight.md), because a larger area ratio pays off as the outside pressure falls.

### Choosing the chamber size

L\* sets how long the propellants have to mix and burn. The software does not predict how much c\* efficiency a larger chamber would give, so the results below show only its cost. Take L\* from engines that used the same propellants and injector type.

The contraction ratio sets the shape of that volume. A larger value makes the chamber shorter and wider.

## Results

<figure markdown>
![Charts of the wall pressure and the Mach number along the engine](../img/app/nozzle-charts.webp)
<figcaption>Wall pressure near the exit and along the whole demo engine, and the Mach number. The dashed lines are the pressure outside and the one at which the flow would separate.</figcaption>
</figure>

| Result | What to look for |
|---|---|
| Throat Ø | 25.24 mm on the demo engine. Everything else scales from it |
| Exit Ø, length | whether the engine fits the printer and the vehicle |
| Exit p / ambient p | near 1 is best at this ambient pressure. The demo engine gives 0.90 |
| Exit p / separation p | above 1 the flow stays on the wall. The stage asks you to read a warning below 1.2 |
| Divergence loss λ | share of the momentum that leaves along the axis. 0.9900 on the demo engine |
| Isp delivered | specific impulse after every loss |

### Where the specific impulse goes

<figure markdown>
![Losses from the ideal to the delivered specific impulse of the demo engine](../img/app/nozzle-losses.webp)
<figcaption>Performance and losses. The largest loss belongs to combustion and is set on that stage.</figcaption>
</figure>

The nozzle accounts for 4.4 s of the 20.4 s lost on the demo engine. Divergence takes 2.2 s, the boundary layer 1.8 s and reaction rates 0.4 s. [Delivered Isp losses](../models/nozzle-losses.md) gives the equations.

### Other shapes and other checks

| Entry | What it does |
|---|---|
| Nozzle shape | a parabola, the optimum bell, a cut ideal bell or a cone. **Take the angles from Rao's chart** on the Contour card sets both angles of a parabola from a [published chart](../models/nozzle-moc.md#bell-angles) |
| Contour from a file | analyses the wall of a [CSV or DXF drawing](../models/contour-import.md) as the engine's own |
| Bell inside a length | finds the bell with the [most thrust at sea level](../models/nozzle-optimise.md) inside a length that you give |
| Size limits | compares throat, exit and length with [what you can make](../models/size-limits.md) |
| Side load at start | the sideways force while the flow is separated. The published estimate [failed its comparison](../models/nozzle-separation.md#side-loads), so read the ceiling with it |
| Exhaust on the stand | force and heat on a [deflector](../models/exhaust-loads.md) |

### Studies on this stage

- **Flow field** solves the flow in two dimensions without viscosity. Use it to check the wall pressure and to look for a shock. **Flow field > Inside the nozzle** shows the whole nozzle, the throat enlarged and the cells of the solver, all on one colour scale. Click the picture, then turn the wheel to zoom.

The [views](views.md) of these pages fill themselves. Opening the page starts the flow run.

| Page | Views |
|---|---|
| Flow field | the line of Mach 1 at the throat against the flat one-dimensional one, and Mach number and pressure from the axis to the wall at the exit |
| Inside the nozzle | the angle at which the gas leaves, and the same two exit profiles |
| Plume | pressure and Mach number on the axis behind the exit, at the point on the sliders. That point has to be solved first |

![Mach number in the demo nozzle, with streamlines, the line of Mach 1, the throat enlarged and the cells of the solver](../img/app/nozzle-flow.webp)

- **Cut-back and swap** compares a shorter or a different nozzle on the same chamber. [Nozzle extension and swap](../models/nozzle-extension.md) describes it. A bolt-on extension has [its own stage](extension.md).
- **Isp against altitude** shows the gain from sea level to vacuum with this nozzle.

<a id="plume"></a>

## Plume over altitude and chamber pressure

**Flow field > Plume** draws the exhaust behind the nozzle with one slider for altitude and one for chamber pressure. The picture is **UNVALIDATED and indicative only**. Use it to see how the plume changes. Shock places are too rough to read off it.

<figure markdown>
![Pressure in the demo engine and its plume at sea level and 40 bar, with a chain of high and low pressure behind the exit](../img/app/nozzle-plume.webp)
<figcaption>The demo engine at sea level and 40 bar, pressure.</figcaption>
</figure>

**Compute the plume points** solves every combination of the listed altitudes and chamber pressures with the fast [2-D solver](../models/fast-cfd.md), 12 points at the start settings and about 40 s each. The point on the sliders is solved first and **Stop** ends the run. A solved point is kept until the design changes or the page is reloaded, so the sliders then only draw.

| What moves | How |
|---|---|
| Altitude | the outside pressure of the [US Standard Atmosphere 1976](../models/flight.md). Up to 10, 20, 40 or 86 km |
| Chamber pressure | from 20, 40 or 60 % of the design value to 100 %. Throat, contour, O/F and c* efficiency are held |

Read these before you read the picture.

- The [shock positions failed their check](../verification/plume-cfd.md#larger-block). No rocket plume was measured.
- The solver is inviscid, takes the outside air as exhaust gas at 300 K and often does not settle. The table under the picture says for each point whether it converged, and the flags of the solver are listed. The pale part of the picture, behind the dashed line, is where the pressure still changes by more than 10 % from one step of the solver to later ones. Do not read values off the shock diamonds drawn there.
- Where the nozzle separates, at a low chamber pressure or altitude, this frictionless picture does not show the separation correctly. The 1-D separation check is stated beside each point. At a very low outside pressure that check reads NOT CHECKED.
- A point with a chamber pressure at or below the outside pressure has no solution and shows the error.
- The solved region ends 10 exit diameters behind the nozzle and 5 to each side, and the picture shows 3.5 behind it and 1.6 to each side. Its edges disturb the flow near them, the more so at altitude, where the plume is wide.
- The colour scale is the same for all solved points. It leaves out the highest 1 % of the values.

## CFD videos

Results, CFD videos shows the nozzle and plume of an OpenFOAM run. UNVALIDATED.

![One frame of the start-up of the demo engine: Mach number in the nozzle and plume, and along the axis](../img/app/cfd-video.webp)

| Control | What it gives |
|---|---|
| Run | The stored run of the demo engine, made at a mixture ratio of 1.2, or your own. To make one, use "Start-up of the nozzle and plume of this engine" under Results, Solver runs. It needs OpenFOAM and takes over an hour |
| Start-up over time | The time-resolved run, from still gas to full inlet pressure |
| Streamlines, moving slice, turned cutaway | Views of one settled flow. They move, but the flow in them does not change with time |
| Colour | Mach number, pressure, temperature, a schlieren look or a glowing plume look |
| Fuel manifold: streamlines | The flow through the built-in fuel manifold of the demo engine at a mixture ratio of 1.2 |
| Save picture, Save video | 1920 x 1080 |

The start-up and the settled flow also play on the page **Inside the nozzle**, under the picture and its table, as Mach number. Press **Play**. Nothing is loaded before that. The
video shows your newest finished start-up run, or else the stored run of the demo engine at a mixture ratio of 1.2, and a yellow line above it says when that is not the open design and what differs.

<figure markdown>
![The start-up video on the page Inside the nozzle, with its play button, slider, time and colour scale](../img/app/video-nozzle.webp)
<figcaption>The stored start-up of the demo engine at a mixture ratio of 1.2 on the page Inside the nozzle, 0.5 ms after the pressure starts to rise. UNVALIDATED.</figcaption>
</figure>

What the run leaves out is in [CFD videos](../models/cfd-video.md).

## What each input changes

Each row is one change to the demo engine. The first row is the starting point. Wall temperatures are those of the app. `bsep run` prints up to 1 K less, because the app reads the IPA properties from a table.

| Change | Isp delivered | Exit Ø | Length | Exit p / separation p | Hot wall | Δp jacket |
|---|---:|---:|---:|---:|---:|---:|
| None | 208.5 s | 61.8 mm | 260 mm | 2.75 | 981 K | 10.2 bar |
| ε 4 | 207.9 s | 50.6 mm | 242 mm | 4.77 | 987 K | 9.4 bar |
| ε 5 | 208.7 s | 56.5 mm | 251 mm | 3.51 | 983 K | 9.8 bar |
| ε 8 | 206.3 s | 71.7 mm | 275 mm | 1.89 | 976 K | 11.3 bar |
| ε 10 | 202.6 s | 80.8 mm | 290 mm | 1.42 | 972 K | 12.4 bar |
| L\* 0.8 m | 208.5 s | 61.8 mm | 210 mm | 2.75 | 981 K | 9.1 bar |
| L\* 1.4 m | 208.5 s | 61.8 mm | 310 mm | 2.75 | 981 K | 11.4 bar |
| Contraction 4 | 208.5 s | 61.8 mm | 346 mm | 2.75 | 981 K | 11.7 bar |
| Contraction 8 | 208.5 s | 61.8 mm | 219 mm | 2.75 | 981 K | 9.7 bar |
| Ideal contour, cut | 207.5 s | 61.8 mm | 260 mm | 2.75 | 981 K | 10.4 bar |
| Optimum bell | 207.6 s | 61.8 mm | 260 mm | 2.75 | 981 K | 10.3 bar |
| Bell length 1.0 | 208.6 s | 61.8 mm | 270 mm | 2.75 | 978 K | 10.6 bar |

Three things in this table need care.

- The divergence loss of a parabola is read from a chart against bell length. It does not respond to the start and exit angles, so changing those moves the specific impulse by less than 0.1 s.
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
bsep extension configs/demo_3kN_40bar.yaml --pc 40 --of 1.0 \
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
