---
stage: cooling
facts:
  Decides: Coolant, channel size and count, wall thickness and the heat load to design for
  Gives: Hot-wall and coolant temperature, heat flux, jacket pressure drop and spare fuel pressure
  Command line: "`bsep run`, `bsep transient`, `bsep shutdown`, `bsep sensitivity`"
  Theory: "[Regenerative cooling march](../models/regen-cooling.md), [Gas-side convection](../models/heat-gas-side.md)"
moved:
  choose-the-heat-load: [choosing-the-heat-load-basis]
  read-the-steady-result: [results]
---
# Cooling

This stage works out how hot the wall gets when the fuel flows through channels in it. Use it to find channels that keep the wall below its limit without using more pressure than the feed system can give.

<figure markdown>
![The Cooling stage with the engine coloured by wall temperature](../img/app/cooling.webp)
<figcaption>The Cooling stage with the demo engine, coloured by wall temperature.</figcaption>
</figure>

| Branch | Use it to |
|---|---|
| :app-coolant: | compare coolants in your jacket |
| :app-channels: | shape the channels, with the print limits drawn in |
| :app-optimise_channels: | let the software look for better channels |
| :app-gas_side: | choose the heat load to design for |
| :app-steady: | read wall and coolant temperature, heat flux and pressure |
| :app-startstop: | see the wall and the coolant in the seconds around a fire |
| :app-cool_sweeps: | see what one input does, and which input matters most |

The tree sorts the branches into **Inputs**, **Results** and **Checks**. The other branches switch on extra checks: a coating, roughness of the hot wall, a blocked channel, thermocouples and [three more screens](../models/heat-survival-screens.md).

## Add a jacket to an engine without one

A new engine can start without a cooling jacket. Every branch of this stage then shows the same page.

<figure markdown>
![The Channels page of an engine without a cooling jacket, with the button that adds one](../img/app/cooling-none.webp)
<figcaption>The demo engine with its jacket taken out.</figcaption>
</figure>

**Add a cooling jacket** tries six channel sizes and keeps the coolest one inside the limits. The channels are straight and cooled by the fuel. On the demo engine it chose 42 channels of 1.0 × 1.0 mm at the throat, with the wall at 1,126 K and 11.5 bar of fuel pressure to spare. Take it as a first guess, and go on with the sections below.

## Compare coolants

Open :app-coolant:. The software runs the same channels with each coolant that could work.

<figure markdown>
![Hot wall of the demo engine with IPA, water and LOx as the coolant](../img/app/cooling-coolants.webp)
<figcaption>The demo engine with three coolants. LOx cools best and needs 6.7 bar more than the feed system has.</figcaption>
</figure>

| Coolant | Where its flow comes from |
|---|---|
| your fuel | all of it, or the share you set |
| your oxidiser | all of it |
| water | a supply of its own, with the flow and inlet pressure of the present coolant |

A fuel you do not burn is not compared. Change the propellants first, with [Compare propellants](combustion.md#compare-propellants). Water is useful for a [test on the stand](../models/stand.md), and it needs a tank and a line that the engine does not have.

## Shape the channels

Open :app-channels:. Its first four pages set the size of the channels, and each one shows the hot wall, the jacket pressure drop and the smallest rib, channel and liner at the top.

| Page | What you set |
|---|---|
| :app-widths: | the width along the engine |
| :app-depths: | the depth along the engine, with the coolant velocity below |
| :app-spiral: | the angle of the channels to the engine axis |
| :app-split: | twice as many channels away from the throat |
| :app-roof: | the shape of the roof and the corners, drawn to scale |
| :app-print_limits: | the smallest channel, rib and liner and the largest overhang your printer can make |

Set the print limits first, because the other pages draw them.

<figure markdown>
![Width of the channels along the engine with three points that can be dragged and the print limit below them](../img/app/cooling-widths.webp)
<figcaption>Widths of the demo engine. Drag a circle up or down. The green line is the width across the channel, and it has to stay above the red band.</figcaption>
</figure>

1. Drag the circle at the throat, or type a value in the table below the plot. The circle moves in steps of 0.05 mm, and the arrow keys move it too.
2. Let go. The cooling runs again, and the numbers at the top follow after a few seconds.
3. Watch two of them. A narrower channel cools better and takes more pressure.
4. Press Ctrl+Z to take a step back.

The width is given around the engine. A channel that runs at 30° to the axis is narrower across, so 1.4 mm becomes 1.21 mm, and that is the size the printer has to make.

Three points are enough for most jackets. **Use points along the engine** puts in more, for a width that follows the heat flux. The optimiser cannot move channels that are set by points.

## Let the optimiser do it

Open :app-optimise_channels:. The software tries many sets of channels and keeps the best one that stays inside your limits. The material and the coolant stay as they are.

### Set it up

1. Press **Optimise** beside each input that may move. Start with the channel count, the helix, and the width and height at the throat, because the throat is where the wall is hottest. If you mark none, the software takes the helix, the liner thickness, and the width and height at the throat.
2. Check **From** and **To**. The software offers a span around the present value and does not go below the print limit.
3. Choose the goal. **Coolest hot wall** is the usual one. **Least jacket pressure drop** suits an engine with room under its wall limit and a weak feed system.
4. Choose how long to search. With four inputs, **Standard** tried 147 designs and took about four minutes.
5. Read **Limits it keeps**, and press **Optimise**.

The search uses up every margin that is not a limit. If you need 10 bar of spare fuel pressure, set that as a limit on the [Feed stage](feed.md) before you start.

### Read its answer

<figure markdown>
![Result of the channel optimiser with every design tried and the best one](../img/app/cooling-optimise.webp)
<figcaption>The demo engine with four inputs free. Each circle is one design.</figcaption>
</figure>

| Part | How to read it |
|---|---|
| Now and the best design | your channels beside the best ones. **Use the best design** takes them |
| Designs tried | how many were run, sorted into those inside the limits and those outside |
| Limits met, not checked | inside every limit, but the flow is too slow for the cooling formula at some stations. The demo engine has this at its cold inlet, so none of its designs counts as feasible |
| Goal against design number | the dots should level off towards the right. If they still fall, search longer |
| Design, best | the values it chose, and each limit beside what the design reaches |
| Infeasible designs | why each one was turned down |
| Sensitivity | how much one step of each input still changes the goal. Small numbers mean that you are at the bottom |

The demo engine was searched twice, with the same four inputs marked in another order.

| | Channels | Helix | Width × height at the throat | Hot wall, peak | Spare fuel pressure |
|---|---:|---:|---:|---:|---:|
| Before | 24 | 30° | 1.40 × 1.40 mm | 1,164 K | 15.1 bar |
| First search | 31 | 34.2° | 1.21 × 1.15 mm | 1,119 K | 14.0 bar |
| Second search | 23 | 34.8° | 1.22 × 1.12 mm | 1,117 K | 6.1 bar |

The values are those of the whole stage. The search itself takes 40 stations along the engine, so its own numbers can differ a little.

The two answers differ by eight channels and by 2 K. That is common near an optimum, where many designs are equally good. The search does not care that the second one spends 8 bar more, because nobody told it to keep them. This is why the spare fuel pressure belongs in the limits.

Click a dot in the chart to read another design. **Show on the engine** draws its channels over the old ones, **Use this design** takes them, and Ctrl+Z brings yours back.

!!! note "How much to believe it"
    The best design is the best one of the model. The one-dimensional wall temperature reads 28 K low on the demo engine, and the cooling model has over-predicted the coolant heating on every engine it was compared with. A gain of 45 K is small beside that. Round the values to sizes you can make, and check them on the pages above.

## Inputs

These are the inputs of the whole stage. Each branch shows the ones it uses.

<figure markdown>
![Section across a cooling channel with its width, height, liner, rib, closeout and silica layer](../img/diagrams/cooling-channel.svg){.diagram}
<figcaption>One channel at the throat of the demo engine, in a section square to the engine axis. Width is given around the circumference, and the channel itself is narrower because it runs at 30° to the axis.</figcaption>
</figure>

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Coolant | `cooling[0].coolant` | IPA | Properties and limits differ by coolant. IPA has been worked on most |
| Coolant inlet T | `cooling[0].T_in` | 293.15 K | |
| Channels | `cooling[0].n_channels` | 24 | |
| Helix | `cooling[0].helix_deg` | 30° | Angle to the engine axis along the wall. A larger angle gives longer and narrower channels |
| Width, height | `cooling[0].width`, `.height` | 1.4 × 1.4 mm at the throat | Given at the chamber, throat and exit |
| Liner thickness | `cooling[0].wall` | 0.8 mm | Metal between the gas and the coolant |
| Silica layer | `deposit.thickness` | 25 µm | Assumed deposit from a silicone additive in the fuel |
| Roughness Ra | `cooling[0].ra` | 10 µm | Measured surface roughness of a printed channel |
| Gas-side scale | `gas_side.scale` | 1 | Multiplies the gas-side coefficient. Leave at 1 unless a fire gives a reason |
| Hot-wall limit | `limits.T_wg_max` | 1255 K | Where the held strength data for the liner end |

## Choose the heat load

The heat from the gas is the least certain part of the calculation. Open :app-gas_side:. **Heat-load basis** reruns the stage with a different assumption, and leaves your design alone until you press **Make this the design**.

| Basis | Hot wall, peak | Use it to answer |
|---|---|---|
| As in this design | 1,164 K | does the design pass with its own assumptions |
| No silica layer | 1,373 K, fails | does it survive if the layer does not form |
| Measured nozzle, no silica layer | 1,152 K | what a measured nozzle suggests for a clean wall |
| 2.3x less heat | 895 K | what the wall may do if this engine behaves like others that fired |
| Integral boundary layer | 1,041 K | does a different theory of the gas side agree |

The values are for the demo engine. It passes only with its silica layer, a deposit that an additive in the fuel is assumed to leave on the wall. Design to the first row and check the second one as well. The 2.3 times case comes from engines with their own injectors, and it cannot be counted on for a new one.

**If the heat load is off** plots the hot wall over the heat load. The demo engine stays inside its limit up to 1.3 times the heat of the model.

## Read the steady result

:app-steady: opens with the picture of the wall. Its pages show the wall temperature, the coolant, the heat flux and the pressure along the engine.

<figure markdown>
![Charts of wall temperature, heat flux and coolant pressure along the engine](../img/app/cooling-charts.webp)
<figcaption>Wall temperature, heat flux and coolant pressure along the demo engine. Drag along a chart in the app to read any station.</figcaption>
</figure>

| Result | What to look for |
|---|---|
| Hot wall, peak | below the limit, with the station where it occurs. Usually the throat |
| Coolant wall, peak | no limit is held for IPA. High values risk decomposition and coking |
| Coolant out | the state of the fuel that the injector receives |
| Heat flux, peak | the value to compare with other engines and with calorimeter data |
| Δp jacket | pressure the tanks must supply on top of the chamber and injector |
| Spare fuel pressure | what is left of the delivery pressure. Negative means the engine cannot reach its chamber pressure |

**Wall cell at the hottest station** solves the liner and rib in two dimensions. Its peak is higher than the main result, by 28 K for the demo engine, because the metal over a rib is further from the coolant. Switch **2-D wall section** on under :app-screens: to compare that value with the limit along the whole engine. While it is off, a margin under 80 K reads **Check**.

**Coolant Reynolds number, lowest** says whether the flow is fast enough for the cooling formula. The demo engine has about 4,800 at the cold inlet, below the 10,000 of the formula, so 18 of its 120 stations read [not checked](../models/regen-cooling.md#coolant-reynolds-number).

### How far to trust the wall temperature

On every engine fire it was compared with, the model predicted more coolant heating than was measured. Four engines from 2026 gave a factor of 1.3 to 3.1. This suggests that the wall is cooler than predicted, but no one has measured a hot-wall temperature to confirm it. Treat the prediction as UNVALIDATED and do not spend the margin before a fire has shown it. The evidence is on [Regenerative cooling](../models/regen-cooling.md#validation).

## Start-up and shutdown

Open :app-startstop: and press **Run start-up and shutdown**. It takes about 15 s.

<figure markdown>
![Wall and coolant temperature after cut-off, with the coolant boiling from 5.10 seconds](../img/app/cooling-shutdown.webp)
<figcaption>Shutdown of the demo engine. The fire ends at 5 s.</figcaption>
</figure>

At start-up the wall of the demo engine goes 7 K above its steady value and stays inside the limit. At shutdown the fuel stops while the wall is hot, and what is left in the jacket boils from 5.10 s. The software has no model for that, so nothing after that moment can be trusted.

**Fuel after the oxidiser at cut-off** keeps the coolant flowing for a while after the fire. The [walkthrough](walkthrough.md#10-repair-the-failure-in-your-own-design) uses it to repair the demo engine.

## See what one input does

:app-cool_sweeps: has two pages. :app-one_input: runs the jacket at seven values of one input. :app-what_moves: moves every input by 5 % and sorts them by what they do to the wall.

| Helix of the demo engine | Hot wall, peak | Δp jacket | Spare fuel pressure |
|---:|---:|---:|---:|
| 21° | 1,183 K | 5.5 bar | 17.0 bar |
| 30° | 1,164 K | 7.4 bar | 15.1 bar |
| 39° | 1,138 K | 11.3 bar | 11.2 bar |

## When a check fails

### Hot wall over its limit

These changes were made one at a time to the demo engine. The first row is the starting point.

| Change | Hot wall, peak | Δp jacket | Cost |
|---|---|---|---|
| None | 1,164 K | 7.4 bar | |
| Channel height at the throat 1.4 to 1.0 mm | 1,126 K | 11.7 bar | pressure, and 1.0 mm is the printing limit |
| Channel width at the throat 1.4 to 1.2 mm | 1,149 K | 9.0 bar | pressure |
| Liner 0.8 to 0.6 mm | 1,115 K | 7.4 bar | below the 0.8 mm printing limit of this design |
| Liner 0.8 to 1.0 mm | 1,206 K | 7.4 bar | hotter, but easier to print |
| 28 channels | 1,163 K | 5.4 bar | none on temperature. Lower pressure drop |
| 20 channels | 1,166 K | 10.6 bar | pressure |
| O/F 1.2 to 1.0 | 981 K | 10.2 bar | 17.5 s of specific impulse |
| Chamber pressure 40 to 30 bar | 1,115 K | 8.7 bar | 7.9 s of specific impulse |

At the throat the liner takes about 350 K of the drop and the coolant film about 490 K. That is why the liner thickness matters as much as the channel size. :app-what_moves: makes the same kind of table for your own design.

### No spare fuel pressure

- Reduce the jacket pressure drop. Smoother channels are the largest gain. At an Ra of 5 µm in place of 10 µm the demo engine needs 3.3 bar in place of 7.4 bar, with the same wall temperature.
- Keep channels narrow only near the throat, where the heat flux is.
- Lower the chamber pressure or the injector pressure drop. A lower injector drop makes chug more likely.

### The run stops with a boiling error

The bulk coolant reached saturation and the model does not cover two-phase flow. Raise the pressure at the jacket outlet, raise the coolant flow or lower the heat load. IPA above 47.6 bar cannot boil.

### Critical heat flux margin below 1

The coolant is below its critical pressure and the wall flux is higher than the [published limit](../models/heat-boiling.md) for a boiling film to stay wet. Treat this as a burn-through. Raise the jacket pressure above critical.

### Print limit

The liner or a channel is smaller than the design's limit. Channels on a helix are narrower across the flow than the width you enter, by the cosine of the helix angle. At 30° a 1.4 mm channel is 1.21 mm wide.

## More for this stage

| To | Use | Details |
|---|---|---|
| fire a chamber without a jacket for a few seconds | `bsep uncooled` | [Chambers without a jacket](../models/heat-uncooled.md) |
| include the extra cooling on the outside of a bend | `cooling.curvature` | [Curved channels](../models/heat-coolant-curvature.md) |
| see how far the jacket warms after cut-off | `bsep transient CONFIG --soak 60` | [Soak-back](../models/heat-soak-back.md) |
| check the injector face | `injector_face` in the design file | [Injector face](../models/heat-injector-face.md) |
| check for blocked or rough channels | :app-fault: | [Extra cooling checks](../models/heat-survival-screens.md) |
| plan thermocouples, or read a wall temperature from one | :app-thermocouples:, `bsep tc` | [Thermocouple placement](../models/thermocouple.md) |

## Command line

```bash
bsep run configs/demo_3kN_40bar.yaml            # steady result, stations.csv
bsep transient configs/demo_3kN_40bar.yaml      # start-up, firing and shutdown
bsep shutdown configs/demo_3kN_40bar.yaml       # fuel lag against jacket pressure
bsep sensitivity configs/demo_3kN_40bar.yaml    # effect of each input
```

```yaml
cooling:
- coolant: IPA
  n_channels: 24
  direction: counter                                        # from the exit to the injector
  width: {chamber: 2.0e-3, throat: 1.4e-3, exit: 2.4e-3}    # m
  height: {chamber: 2.0e-3, throat: 1.4e-3, exit: 2.0e-3}   # m
  wall: {chamber: 0.8e-3, throat: 0.8e-3, exit: 0.8e-3}     # liner thickness, m
  helix_deg: 30.0
  T_in: 293.15                                              # K
  ra: 1.0e-5                                                # printed channel Ra, m
deposit:
  thickness: 25.0e-6                                        # assumed silica layer, m
  conductivity: 0.62                                        # W/(m K)
```
