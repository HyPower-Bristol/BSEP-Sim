---
stage: feed
facts:
  Decides: Delivery pressure, allowance for line losses and any orifice after the jacket
  Gives: Pressure budget on each side, spare pressure and propellant used per fire
  Command line: "`bsep run`"
  Theory: "[Pressure balance](../models/test-day.md#balance)"
---
# Feed

This stage adds up the pressure lost between the propellant supply and the chamber. It says whether the supply can drive the engine and how much pressure is spare.

<figure markdown>
![Pressure path from delivery to the chamber on the fuel and LOx sides with the demo engine's values](../img/diagrams/feed-path.svg){.diagram}
<figcaption>The pressure path of the demo engine. The fuel cools the wall on its way, so its path is longer.</figcaption>
</figure>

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

Line losses are typed in. The software does not work them out from pipe sizes, and a blank field counts as no loss. Leave some spare pressure for the losses you have not measured yet.

The injector pressure drops are set on the [Injector stage](injector.md#choosing-the-pressure-drop), and the jacket drop comes from the [Cooling stage](cooling.md).

### When to add an orifice

IPA boils below 47.6 bar if it gets hot enough. At full power the jacket of the demo engine stays above that. When the chamber pressure is turned down the jacket pressure falls with it, and the fuel can boil in the channels.

An orifice between the jacket outlet and the injector holds the jacket at a higher pressure. The supply pays for it bar for bar.

| Fuel orifice Δp | Jacket outlet pressure | Spare fuel pressure |
|---:|---:|---:|
| **0** | **48 bar** | **15.1 bar** |
| 5 bar | 53 bar | 10.1 bar |
| 10 bar | 58 bar | 5.1 bar |
| 20 bar | 68 bar | −4.9 bar, not enough |

The [test walkthrough](walkthrough-test.md) shows an engine that needs one.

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

**Stand limits** and **Tanks** compare the design with one test stand whose limits are built into the app. If you use another stand, set its limits in the delivery and flow fields and ignore these two cards.

## When a check fails

### Not enough fuel pressure

These changes help, in the order to try them.

| Change | What it gains on the demo engine | What it costs |
|---|---|---|
| Smoother channels, Ra 5 µm in place of 10 µm | 4.1 bar | finishing the inside of the channels |
| Injector Δp/p<sub>c</sub> 0.15 in place of 0.20 | 2.0 bar | the engine is closer to [chug](injector.md#stability) |
| Helix 15° in place of 30° | 2.6 bar | hot wall 28 K hotter |
| Straight channels | 3.2 bar | hot wall 38 K hotter |

### Not enough LOx pressure

The LOx side has no jacket, so only the lines, the orifice and the injector take pressure. Lower the injector pressure drop, or the chamber pressure.

## Not covered

- Pipe friction, valves, filters and regulators
- Tank pressure falling during a fire
- Water hammer when a valve closes
- Nitrous oxide, which pushes itself out of its tank, beyond the checks on its [own page](../models/injector-n2o.md)

## Command line

```bash
bsep run configs/demo_3kN_40bar.yaml
```

The run folder has `fuel_p_required`, `fuel_p_margin`, `ox_p_required` and `ox_p_margin` in `summary.json`, in Pa.

```yaml
feed:
  p_fuel_delivery: 7.2e6      # Pa absolute
  p_ox_delivery: 7.2e6
  dp_lines_fuel: 1.5e5
  dp_orifice_fuel: 0.0
```
