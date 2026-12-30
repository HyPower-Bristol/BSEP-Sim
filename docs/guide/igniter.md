---
stage: igniter
facts:
  Decides: The flow, mixture and supply pressures of the torch, and when it has to be on
  Gives: Orifice and throat sizes, the ignition margin at the spark, the heat against the engine flow, and the times of the start
  Command line: "`bsep igniter`"
  Theory: "[Igniter](../models/igniter.md), [test sequence](../models/sequence.md)"
  Not covered: UNVALIDATED for whether a torch lights a given engine
---
# Igniter

Stage 8 sizes a spark-lit torch and shows how it fits into the start of the engine. Pyrotechnic, hypergolic and direct spark igniters can be entered with the heat they release.

## Size a torch

1. Open **Igniter** and choose **Start from the demo torch**. The numbers are made up and give you a place to start.
2. Set the fuel, the flow, the two mixture ratios and the supply pressures. O/F at the spark is the lean mixture that burns at the plug. O/F, all fuel counts the fuel that cools the tube as well.
3. Read the orifice and throat sizes, and the pressure and mixture at the spark before the torch lights.

The demo torch burns 18 g/s of oxygen and IPA at 10 bar and has a 4.76 mm throat. Its margin at the spark is 3.7. The ignition limit comes from tests with ethanol, so for IPA it is UNVALIDATED.

<figure markdown>
![The igniter card with the inputs of the torch, its sizes, the margin at the spark and the comparison with the engine](../img/app/igniter.webp)
<figcaption>The made-up torch of the demo engine.</figcaption>
</figure>

## Check it against the engine

The second card compares the torch with the engine flow. The demo torch gives 27 kW and is 1.4 % of the engine flow. The card lists two published igniters that lit an engine, at 0.15 to 0.40 % and at 1.6 to 2.3 %. No published rule for the smallest torch was found.

Enter the time from both propellants in the chamber to the flame under **Delay to burning**. The demo torch takes 0.6 ms, which is made up. With 10 ms the demo engine collects 13.2 g, which could give up to 331 bar if it all burnt at once. A delay of 1.2 ms keeps that bound at the 40 bar of the chamber at full flow. More flows into an empty chamber, so run the start as well.

## Time the start

**Run the start** uses the valves of the [Feed stage](feed.md) and gives the time of each event. The checks fail when the igniter is late, stops before the engine lights, or is still on when the engine pressure can push gas back into it. Shut or purge a torch that runs below the chamber pressure. The demo torch runs at 10 bar, so its start keeps this flag: the engine passes 5.6 bar 0.5 ms after it lights, which is too short a time to shut a torch valve. The demo valves bring both propellants in within 1 ms, and the start has no hard start.

```bash
bsep igniter configs/demo_3kN_40bar.yaml --example --start --feed-example     # exit code 3: the made-up delay of 10 ms can give a hard start
```

**Use these igniter times on the Feed page** copies the ignition time into the start run of the [Feed stage](feed.md). The [test sequence](../models/sequence.md) adds the purge and the chill-down of the LOx line.

## What the cooling calculation assumes

The start-up calculation on the Cooling stage does not use the igniter. It follows the ramps below.

<figure markdown>
![LOx flow, fuel flow and chamber pressure against time at start and cut-off](../img/diagrams/start-sequence.svg){.diagram}
<figcaption>The ramps of the demo engine. Ignition is taken as immediate.</figcaption>
</figure>

| Setting | Config field | Demo engine |
|---|---|---|
| Time LOx flows before the pressure rises | `transient.ox_lead` | 0.5 s |
| Time for the pressure to rise | `transient.pc_ramp` | 0.25 s |
| Burn time | `transient.burn` | 5 s |
| Time for the pressure to fall | `transient.shutdown_ramp` | 0.1 s |
| Time fuel keeps flowing after cut-off | `transient.fuel_lag` | 0 |

These ramps are inputs. They say when things happen in the calculation, and they do not predict that the engine will follow them.

```bash
bsep transient configs/demo_3kN_40bar.yaml     # wall and coolant temperature through a start and stop
bsep shutdown configs/demo_3kN_40bar.yaml      # how long to keep the fuel flowing after cut-off
```

## Limits

- The torch wall, the cooling of its tube and its run time are not calculated.
- Mixing and the path of the flame in the chamber are not modelled.
- Only oxygen gas can be the oxidiser of the torch.
