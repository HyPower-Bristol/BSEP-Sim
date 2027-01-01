---
stage: feed
facts:
  Decides: Delivery pressure, allowance for line losses and any orifice after the jacket
  Gives: Pressure budget on each side, spare pressure, line losses, bottle size, and pressures during a burn, a start and a stop
  Command line: "`bsep run`, `bsep feed`"
  Theory: "[Pressure balance](../models/test-day.md#balance), [Lines, tanks and burn](../models/feed-system.md), [Start, stop and shut-in liquid](../models/feed-transient.md)"
---
# Feed

This stage adds up the pressure lost between the propellant supply and the chamber. It says whether the supply can drive the engine and how much pressure is spare.

<figure markdown>
![Pressure path from delivery to the chamber on the fuel and LOx sides with the demo engine's values](../img/diagrams/feed-path.svg){.diagram}
<figcaption>The pressure path of the demo engine. The fuel cools the wall on its way, so its path is longer.</figcaption>
</figure>

## The pages of this stage

| Branch | What it shows |
|---|---|
| Pressure budget | what each side loses on the way to the chamber, and what is spare |
| Stand tanks | whether the tanks of the stand hold enough for the fire |
| All others | your own pipes, valves and tanks, [described below](#lines-tanks-and-valves) |

## Inputs

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Fuel delivery | `feed.p_fuel_delivery` | 72 bar | Absolute pressure where the engine connects to the supply |
| LOx delivery | `feed.p_ox_delivery` | 72 bar | |
| Fuel line Δp | `feed.dp_lines_fuel` | 1.5 bar | Pipes, valves and fittings on the engine side |
| LOx line Δp | `feed.dp_lines_ox` | 0 | |
| Fuel orifice Δp | `feed.dp_orifice_fuel` | 0 | An orifice between the jacket and the injector |
| LOx orifice Δp | `feed.dp_orifice_ox` | 0 | |
| Fuel flow limit | `feed.mdot_fuel_max` | not set | Largest flow the supply can give |
| LOx flow limit | `feed.mdot_ox_max` | not set | |

The line losses can be typed in, or worked out from your pipes and valves as [described below](#lines-tanks-and-valves). A blank field counts as no loss.

The injector pressure drops are set on the [Injector stage](injector.md#choosing-the-pressure-drop), and the jacket drop comes from the [Cooling stage](cooling.md).

### When to add an orifice

IPA boils below 47.6 bar if it gets hot enough. At full power the jacket of the demo engine stays above that. When the chamber pressure is turned down the jacket pressure falls with it, and the fuel can boil in the channels.

An orifice between the jacket outlet and the injector holds the jacket at a higher pressure. The supply pays for it bar for bar.

| Fuel orifice Δp | Jacket outlet pressure | Spare fuel pressure |
|---:|---:|---:|
| **0** | **48 bar** | **12.3 bar** |
| 5 bar | 53 bar | 7.3 bar |
| 10 bar | 58 bar | 2.3 bar |
| 20 bar | 68 bar | −7.7 bar, not enough |

The [test walkthrough](walkthrough-test.md) shows a fire where one helps.

## Results

<figure markdown>
![Waterfall charts from delivery pressure down to chamber pressure for both sides](../img/app/feed-budget.webp)
<figcaption>The pressure budget. The line under each chart is the same sum by hand.</figcaption>
</figure>

| Result | What to look for |
|---|---|
| Spare | delivery pressure less everything the engine needs. It must be positive |
| Pressure needed | the lowest delivery pressure that runs the engine at this point |
| Flow | propellant flow, to compare with what the supply can give |

While a loss of the line is left out, such as a turn, the page names it and the spare reads **NOT CHECKED**. The pressure shown is then a lower limit, and the line needs more than that.

**Stand limits**, on the pressure budget, and **Stand tanks** compare the design with one test stand whose limits are built into the app. If you use another stand, set its limits in the delivery and flow fields and ignore both. In test mode, :app-stand: checks a fire against a stand that you enter yourself. See [Test stand](../models/stand.md).

## Lines, tanks and valves

The first design needs only the pressures above. Once you have chosen pipes, valves and tanks, describe them and let the software work out the losses. **Start from the demo system** fills in a made-up system to edit. The stage then reads **Fail**, for two reasons. The fuel line of the example delivers 55.1 bar where the engine needs 58.2 bar, and it has no relief valve. Enter a relief valve under **Shut-in liquid**, or remove that segment.

<figure markdown>
![The Lines and valves card with the pressure lost in each part](../img/app/feed-lines.webp)
<figcaption>Pressure lost in each part of the example system, from the tank to the engine.</figcaption>
</figure>

| Branch | What it answers |
|---|---|
| Lines and valves | How much pressure does each part take, and how small could it be? |
| Tanks and pressurant gas | Is there enough propellant and gas for the burn? |
| Burn | How do chamber pressure, O/F and wall temperature drift as the tanks empty? |
| Start and stop | How high do the pressure waves go when the valves move? |
| Shut-in liquid | How much can a line that is closed at both ends warm up before it is over its limit? |
| Jacket ring manifold | How small can the ring be that feeds the channels evenly? [Method](../models/manifold-shape.md) |
| Test sequence | When do chill-down, purge, valves and igniter happen? [Method](../models/sequence.md) |
| Calibrate from a fire | What do measured pressures say about the line loss and the orifice? [Method](../models/feed-calibration.md) |

**Use in the pressure budget** copies the line losses into the inputs at the top of this stage, and sets the delivery pressure to the pressure at the tank outlet. The parts you leave blank are listed as **NOT CHECKED**.

### Regulated tanks or blowdown

A regulator keeps the tank pressure constant from a separate bottle. A blowdown tank has only the gas it was filled with, so its pressure falls through the burn.

| Example system, burn of 5 s | Regulated | Blowdown |
|---|---:|---:|
| Chamber pressure at the end | 40.0 bar | 30.5 bar |
| O/F at the end | 1.10 | 1.35 |
| Peak hot wall at the end | 1,083 K | 1,250 K. A fire at this point fails the hot wall and the critical heat flux |

The blowdown tanks here hold 15 L, and the regulated tanks of the example 6 L. If you only switch the example to blowdown there is too little gas, and the chamber pressure falls to 14 bar.

Blowdown needs fewer parts. The mixture moves towards LOx as the pressure falls, and the wall gets hotter although the chamber pressure is lower. Check a blowdown engine at the end of its burn.

### Opening and closing the valves

<figure markdown>
![Line pressures and chamber pressure through a start](../img/app/feed-start.webp)
<figcaption>A start of the example system. The peaks come when the liquid reaches the injector.</figcaption>
</figure>

Liquid that runs into an empty line stops hard at the injector. In the example the peak is 119 bar with a tank at 57.5 bar. A slower valve or a restriction next to it lowers the peak: with valves that open in 50 ms it is 185 bar. The [theory page](../models/feed-transient.md) covers hard starts and shut-in LOx as well.

## When a check fails

### Not enough fuel pressure

These changes help, in the order to try them.

| Change | What it gains on the demo engine | What it costs |
|---|---|---|
| Smoother channels, Ra 5 µm in place of 10 µm | 5.6 bar | finishing the inside of the channels |
| Injector Δp/p<sub>c</sub> 0.15 in place of 0.20 | 2.0 bar | the engine is closer to [chug](injector.md#stability), and the critical heat flux check fails |
| Helix 15° in place of 30° | 3.6 bar | hot wall 20 K hotter |
| Straight channels | 4.4 bar | hot wall 27 K hotter |

### Not enough LOx pressure

The LOx side has no jacket, so only the lines, the orifice and the injector take pressure. Lower the injector pressure drop, or the chamber pressure.

## Not covered

- Heat into the lines and tanks, and LOx that boils in a warm line
- Tanks of nitrous oxide in the burn, beyond the checks on its [own page](../models/injector-n2o.md)
- Parts that have been measured. No line drop, burn or start from a test has been compared with the software

## Command line

```bash
bsep run configs/demo_3kN_40bar.yaml                                       # pressure budget
bsep feed configs/demo_3kN_40bar.yaml --example --burn 5                   # lines, tanks and burn. Exit code 3: the made-up fuel line is too small and has no relief valve
bsep feed configs/demo_3kN_40bar.yaml --example --no-march --transient both  # start and stop
```

The run folder has `fuel_p_required`, `fuel_p_margin`, `ox_p_required` and `ox_p_margin` in `summary.json`, in Pa.

```yaml
feed:
  p_fuel_delivery: 7.2e6      # Pa absolute
  p_ox_delivery: 7.2e6
  dp_lines_fuel: 1.5e5
  dp_orifice_fuel: 0.0
```
