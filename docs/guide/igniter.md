---
stage: igniter
facts:
  Status: Not built. The stage is in the app as a placeholder
  Related: "[Start-up and shutdown](../models/transient-regen.md), [Cooling stage](cooling.md)"
---
# Igniter

There is no igniter model yet. The stage shows the engine and the word **Coming**, and the Next button passes over it. The software cannot tell you whether an engine will light, how much igniter energy it needs or how long to chill the LOx side.

## What the software assumes about the start

The start-up calculation on the Cooling stage needs flows and pressure against time. It uses the ramps below.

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

These ramps are inputs. They say when things happen in the calculation, and they do not predict that the engine will follow them. A late ignition with propellant already in the chamber gives a pressure spike, which is not modelled.

```bash
bsep transient configs/demo_3kN_40bar.yaml     # wall and coolant temperature through a start and stop
bsep shutdown configs/demo_3kN_40bar.yaml      # how long to keep the fuel flowing after cut-off
```

## What is planned

An igniter model, the start sequence with an ignition margin, and the time needed to chill the LOx side. Progress is on the [feature status](../status/index.md) page.
