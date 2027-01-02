---
stage: cooling
facts:
  Decides: Coolant, channel size and count, wall thickness and the heat load to design for
  Gives: Hot-wall and coolant temperature, heat flux, jacket pressure drop and spare fuel pressure
  Command line: "`bsep run`, `bsep transient`, `bsep shutdown`, `bsep sensitivity`"
  Theory: "[Regenerative cooling march](../models/regen-cooling.md), [Gas-side convection](../models/heat-gas-side.md)"
---
# Cooling

This stage works out how hot the wall gets when the fuel flows through channels in it. Use it to find channels that keep the wall below its limit without using more pressure than the feed system can give.

<figure markdown>
![The Cooling stage with the engine coloured by wall temperature](../img/app/cooling.webp)
<figcaption>The Cooling stage with the demo engine, coloured by wall temperature.</figcaption>
</figure>

## Inputs

<figure markdown>
![Section across a cooling channel with its width, height, liner, rib, closeout and silica layer](../img/diagrams/cooling-channel.svg){.diagram}
<figcaption>One channel at the throat of the demo engine, in a section square to the engine axis. Width is given around the circumference, and the channel itself is narrower because it runs at 30° to the axis.</figcaption>
</figure>

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Coolant | `cooling[0].coolant` | IPA | The fuel, the oxidiser or water. IPA has been worked on most. Oxygen is worked with the Spencer-Rousar formula, because the oxygen data reject the usual one: it reads the wall far too cold |
| Coolant inlet T | `cooling[0].T_in` | 293.15 K | Set again when the coolant changes: 90 K for oxygen |
| Water flow | `cooling[0].mdot` | not shown | Only with water, which has its own supply. It starts from the flow and the inlet pressure of the last coolant |
| Channels | `cooling[0].n_channels` | 24 | |
| Helix | `cooling[0].helix_deg` | 30° | Angle to the engine axis along the wall. A larger angle gives longer and narrower channels |
| Width, height | `cooling[0].width`, `.height` | 1.4 × 1.4 mm at the throat | Given at the chamber, throat and exit |
| Liner thickness | `cooling[0].wall` | 0.8 mm | Metal between the gas and the coolant |
| Silica layer | `deposit.thickness` | 25 µm | Assumed deposit from a silicone additive in the fuel |
| Roughness Ra | `cooling[0].ra` | 10 µm | Measured surface roughness of a printed channel |
| Gas-side scale | `gas_side.scale` | 1 | Multiplies the gas-side coefficient. Leave at 1 unless a fire gives a reason |
| Hot-wall limit | `limits.T_wg_max` | 1255 K | Where the held strength data for the liner end |

### The pages of this stage

Each branch of the model tree has its own inputs, picture and main action.

| Branch | What it shows | Main action |
|---|---|---|
| Coolant | this jacket with each coolant | takes the coolest wall within the limits |
| Channels | the sizes at the chamber, the throat and the exit, the search for better ones, and every limit | finds better channels |
| Manifolds and jacket | layout, flow direction, pressures and flow in one channel | sizes the ring manifold |
| Coating, Hot-wall roughness, Screens | the design with and without | switches it on or off |
| Gas side | the heat flux split, and the hot wall if the heat load is off | saves the values |
| Steady result | wall temperature, coolant, heat flux and pressure along the engine | saves the values |
| Start-up and shutdown | wall and coolant over time | runs both |
| Sweeps and sensitivity | one input over a range, and what moves the hot wall most | runs them |
| Boundary layer | how thick the hot gas layer is, and where it may turn laminar | saves the values |
| Chamber without a jacket | a heat-sink, radiation-cooled or ablative wall | runs the wall |
| Wall near the injector | the head end beside a chamber that was measured | switches it on or off |
| Channel fault | one channel that is blocked, narrowed or rough | runs the fault |
| Thermocouples | what a thermocouple in the wall would read | predicts the readings |

### Designing the channels

The page **Channels** holds everything about the channels. The row of results at its top stays in view: hot wall, spare fuel pressure, jacket pressure drop, smallest channel, thinnest rib and thinnest liner, each with its limit and with the change since you started.

**Set by hand.** Three sections to scale show a channel at the chamber, the throat and the exit. Drag an edge of a channel, or type the width, depth and liner under it. The results follow while you drag, and one Undo takes a drag back. A dashed outline shows the channels you started from. With a spiral the channel runs at an angle, so it is narrower across than the width you type. Both are shown.

**Let the program find them.** Choose what you want, tick what may change, and press **Find better channels**. The goal is the coolest hot wall, the least pressure drop, or the trade-off between the two. The search keeps to the limits beside it and never changes the material or the coolant. When it ends, the designs it likes best are solved in full, and the first one that is better than yours is shown beside yours. If none is better, the page says so.

**Compare, then take it.** The table gives the results and the sizes of both, and the optimised channels are drawn as a dashed outline on yours. Nothing changes until you press **Take the optimised channels**. **Go back to my channels** brings yours back.

<figure markdown>
![The channel page with the sections to change by hand on the left and the search on the right](../img/app/cooling-channels.webp)
<figcaption>The channels of the demo engine, with the search beside them.</figcaption>
</figure>

**Along the engine** first shows the channels and ribs laid flat, to scale, with their spiral and where they split. A channel or rib that is thinner than its print limit is red. Below it are width, depth and liner from the injector to the exit with the print limits, and under it the hot wall, the rib or another result. The same points can be dragged there. **Set by more points** replaces the three sizes by as many points as you need. Roof and corners, split channels and a spiral that varies are under **More settings**. **Every limit** at the end of the page lists each limit, what this design has and where the limit comes from.

The hot wall on this page is the hottest point of the 2-D wall, the value that is held to the limit. The search runs a quicker model, so the temperatures of its designs are estimates until you click one.

### Choosing the heat-load basis

The heat from the gas is the least certain part of the calculation. **Heat-load basis** reruns the stage with a different assumption, and leaves your design alone until you press **Make this the design**. The temperatures in the tables of this page come from the cooling run. The [2-D wall section](../models/heat-wall-section.md) reads 25 K more on the demo engine, and that is the value in the tree.

| Basis | Hot wall, peak | Use it to answer |
|---|---|---|
| As in this design | 981 K | does the design pass with its own assumptions |
| No silica layer | 1,149 K | does the wall hold if the layer does not form |
| Measured nozzle, no silica layer | 975 K | what a nozzle measured with heated air suggests for a clean wall. Not a test of the missing layer |
| 2.3x less heat | 766 K | what the wall may do if this engine behaves like others that fired |
| Integral boundary layer | 877 K | does a different theory of the gas side agree |

The values are for the demo engine. Design to the first one, and check the engine without its silica layer as well. The 2.3 times case comes from engines with their own injectors, and it cannot be counted on for a new one.

!!! warning "The demo engine still relies on its silica layer"
    With the layer taken out and nothing else changed, the wall rises from 981 K to 1,149 K in the cooling run, and from 1,005 K to 1,173 K in the 2-D wall section. That is still under the limit, but the hot face then yields in every fire. The [shakedown check](structure.md#results) reads 1.65, above its limit of 1. The command line gives the same temperatures:

    ```bash
    bsep fire configs/demo_3kN_40bar.yaml --pc 40 --of 1.0 --eta 0.93 --pdms off
    ```

## Results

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

**Wall cell at the hottest station** solves the liner and rib in two dimensions. Its peak is higher than the main result, by 25 K for the demo engine, because the metal over a rib is further from the coolant. Wide ribs make the difference larger, up to 118 K at the injector end of the demo engine.

**Stations judged in 2-D** appears when the wall comes close to its limit. The app then solves the [wall section](../models/heat-wall-section.md#the-hot-wall-against-its-limit) at every one of those stations by itself, draws them in the wall chart and compares the hottest one with the limit. If the section cannot be solved, for example with rounded channel corners, the wall reads **Check**. A wall that is over its limit in the cooling run fails at once. The app then solves one or two stations and shows the hotter of the two values, with the calculation it comes from. Switch **2-D wall section** on under Screens to see it along the whole engine.

**Coolant Reynolds number, lowest** says whether the flow is fast enough for the cooling formula. The demo engine has about 5,700 at the cold inlet, below the 10,000 of the formula, so 18 of its 120 stations read [not checked](../models/regen-cooling.md#coolant-reynolds-number).

**Coolant margin** compares the coolant with its pseudo-critical temperature. The other cards below it are switched on when you need them. They cover start-up and shutdown, thermocouples, [roughness](../models/heat-roughness.md), a [coating, axial conduction and a blocked channel](../models/heat-survival-screens.md).

### How far to trust the wall temperature

On every engine fire it was compared with, the model predicted more coolant heating than was measured. Four engines from 2026 gave a factor of 1.3 to 3.1. This suggests that the wall is cooler than predicted, but no one has measured a hot-wall temperature to confirm it. Treat the prediction as UNVALIDATED and do not spend the margin before a fire has shown it. The evidence is on [Regenerative cooling](../models/regen-cooling.md#validation).

### Split against not split

**Split channels**, under **More settings** on the page **Channels**, can double the channels away from the throat. **Compare split and not split** runs the other layout with the same throat section and changes the channel depth away from the throat until both jackets have the same pressure drop. The table gives channel count, peak hot wall, coolant outlet temperature, coolant speed, flow area, smallest rib and width, and the print limits. It needs a single pass layout. The pressure lost where the channels split and merge is counted and has its own row. It takes a sudden change of flow area, so a tapered rib loses less, and it has not been compared with a measured channel: UNVALIDATED. See [Regenerative cooling](../models/regen-cooling.md).

![The split and unsplit channels side by side at one jacket pressure drop](../img/app/cooling-split.webp)

### Check the mesh

**Check the mesh** under the wall temperature chart runs the cooling march with half, the same and twice the number of stations. The peak hot wall is read between the stations, so it can be up to about 1 K above the highest station. The check reports it, the jacket pressure drop and coolant outlet temperature as settled, converging, unclear or not settling. It uses a grid convergence index (Celik and others, J. Fluids Eng. 130, 078001, 2008). It judges the mesh only and says nothing about whether the model is right.

<figure markdown>
![The mesh check of the demo engine's cooling run on 60, 120 and 240 stations](../img/app/cooling-mesh-check.webp)
<figcaption>On the demo engine all three settle.</figcaption>
</figure>

### Coolant along the channels

**Manifolds and jacket** has a video under the layout drawing. Marks run along every channel at the coolant speed of each place, slowed by the factor beside the slider, and the colour is the
coolant temperature. It is drawn from the cooling run of the open design, so it follows your changes, and a yellow line says when the run is out of date. It shows where the coolant hurries and where it
lingers. It is not a flow field: the run has one speed and one temperature for a section of the channel.

<figure markdown>
![The liner of the demo engine with its spiral channels, coloured by coolant temperature, and the player under it](../img/app/video-coolant.webp)
<figcaption>Coolant in the channels of the demo engine, from the nozzle end to the injector. The outer wall is left off.</figcaption>
</figure>

## When a check fails

### Hot wall over its limit

These changes were made one at a time to the demo engine. The first row is the starting point.

| Change | Hot wall, peak | Δp jacket | Cost |
|---|---|---|---|
| None | 981 K | 10.2 bar | |
| Channel height at the throat 1.4 to 1.0 mm | 953 K | 16.4 bar | pressure, and 1.0 mm is the printing limit |
| Channel width at the throat 1.4 to 1.2 mm | 971 K | 12.5 bar | pressure |
| Liner 0.8 to 0.6 mm | 941 K | 10.3 bar | below the 0.8 mm printing limit of this design |
| Liner 0.8 to 1.0 mm | 1,015 K | 10.2 bar | hotter, but easier to print |
| 28 channels | 981 K | 7.5 bar | none on temperature. Lower pressure drop |
| 20 channels | 982 K | 14.7 bar | pressure |
| O/F 1.0 to 1.2 | 1,164 K | 7.4 bar | none in specific impulse, which rises by 17.5 s. The hot face then yields in every fire |
| Chamber pressure 40 to 30 bar | 944 K | 12.1 bar | 7.4 s of specific impulse |

At the throat the liner takes about 300 K of the drop and the coolant film about 370 K. That is why the liner thickness matters as much as the channel size. **What-if sensitivity** under Studies makes the same table for your own design.

### No spare fuel pressure

- Reduce the jacket pressure drop. Smoother channels are the largest gain. At an Ra of 5 µm in place of 10 µm the demo engine needs 4.6 bar in place of 10.2 bar, with the same wall temperature.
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
| check for blocked or rough channels | **Channel fault** | [Extra cooling checks](../models/heat-survival-screens.md) |
| plan thermocouples, or read a wall temperature from one | **Thermocouples**, `bsep tc` | [Thermocouple placement](../models/thermocouple.md) |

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
