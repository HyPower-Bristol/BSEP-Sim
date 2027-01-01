---
stage: feed
facts:
  Gives: The order and times of purge, chill-down, start, burn and stop
  features: [T20]
  Known error: The chill-down time is a lower bound. Measured times are 0.9 to 3.1 times it
  Not covered: UNVALIDATED as a whole sequence
  Used in: "[Feed stage](../guide/feed.md), `bsep feed --sequence`. Config `feed_system.sequence`"
  Code: "`bsep_sim/feed/sequence.py`, `bsep_sim/feed/chill.py`, `bsep_sim/feed/verdict.py`, tests in `tests/test_sequence.py`"
---
# Test sequence

Lays out a test in time: purge, chill-down of the LOx line, start, burn, stop and purge. Times count in seconds from the start command.

The inputs are the `sequence` part of the [feed system](feed-system.md), next to `start`.

```bash
bsep feed configs/demo_3kN_40bar.yaml --example --no-march --sequence
```

<figure markdown>
![Valves, flows and pressures of the test sequence against time](../img/app/feed-sequence.webp)
<figcaption>The sequence of the made-up feed system, on the Test sequence branch of the Feed stage.</figcaption>
</figure>

<a id="order"></a>
## Order

| Step | Time |
|---|---|
| Chill-down and first purge | end together, `hold` seconds before the start command |
| Start | valve strokes from the `start` block. Filling, ignition and pressure rise from the [start run](feed-transient.md) |
| Igniter | from the [igniter](igniter.md) of the design if it has one, else `ignition_at` |
| Burn | from ignition to the stop command |
| Stop | valve strokes from the `start` block |
| Purge | pushes out the liquid left between the main valve and the chamber, then passes gas |

Flagged as a failed check:

- the igniter ready after the first propellant reaches the chamber, or off before the engine lights
- the oxidiser valve shut after the fuel valve, or the fuel valve closing ahead of it
- oxidiser still reaching the chamber after the last of the fuel
- a planned chill time below the lower bound
- a tank too empty for the burn, for the oxidiser after the chill
- a purge before the start of fewer than 3 line volumes, which leaves more than 5 % of the air

The fuel should end last. When it ends more than 0.05 s after the oxidiser, the time and an upper estimate of the fuel that leaves in it are given as a note.

These are listed as NOT CHECKED:

- any of the checks above that a blank input leaves open
- every such line of the igniter's own checks
- a planned chill time above the lower bound and below the slowest measured line
- the liquid that runs out of the vent once the line is cold

Metal that starts at or below the boiling point needs no chill-down, and none is drawn.

<a id="chill"></a>
## Chill-down

The model is the flow-limited one of [@steward1967cooldown]. A cold front moves along the line. Behind it the wall and the liquid are at the boiling point. Ahead of it the wall and the gas are warm. The front moves only as fast as the boiled gas can leave through the rest of the line and the vent:

- Gas made per metre: (wall heat - what warms the liquid) / (enthalpy from boiling liquid to warm gas).
- Gas flow: adiabatic pipe flow with friction from the front to the vent, then the vent area, choked where it chokes. Ratio of specific heats 1.4.
- A lump of metal (a valve body, a filter) holds the front until it is cold.

Wall to liquid heat transfer takes no time in this model, so the time is a **lower bound**. Tests on a copper line with liquid nitrogen (Figure 8 of the report, 29 points, nothing fitted) show by how much:

| Line length, bores | Measured time over the calculated one |
|---|---|
| 3840 | 0.9 to 1.3 |
| 2880 | 1.1 to 1.3 |
| 1570 | 1.3 to 1.4 |
| 480 | 2.1 to 3.1 |

Rocket feed lines are shorter still. No factor is applied. Enter a planned time in `chill.time`. Without one the sequence uses the bound and reports the chill as NOT CHECKED. On the stand, end the chill on a temperature reading at the main valve.

The liquid used lies between two bounds: gas that leaves at the wall temperature takes up the most heat, gas that leaves at the boiling point the least. The liquid that fills the line is added.

Heat capacities: SS-304 from [@varghese1989investigation] (Figure 20 and its function `SSCP`), 6061-T6 from [@balakrishna1979synthesis] (equation 10). Densities are rounded handbook values, 7900 and 2700 kg/m³.

LOx has no boiling point above 50.4 bar. A chill pressure above 47.9 bar, 0.95 of that, is refused.

<a id="purge"></a>
## Purge

- Before the start: gas passes `volumes` times the volume between the main valve and the chamber. The air left is exp(-volumes), for gas that mixes fully.
- After the stop: the gas flow and the liquid flow fill the same volume, which sets the line pressure. The liquid leaves as one plug through the injector and jacket, with their drop scaled from the design flow. Films and dead ends take longer.

## Checks

`tests/test_sequence.py`:

| Check | Agreement |
|---|---|
| Worked example of the report, 200 ft, 75 psig nitrogen, 84.2 s | 1 % |
| Its Figure 5, dimensionless time at f L / D of 10 and 100 | 3 % |
| Vent far smaller than the line | gas made over the choked vent flow, 1 % |
| Pipe flow with friction | step-by-step integration, 0.1 % |
| First purge | ideal gas, 2 % |
| Liquid push-out | gas and liquid volume flows equal at the line pressure found |

The worked example uses the enthalpy ratio printed in the report. The copper heat for the other pressures is scaled from it. The driving pressure is taken as gauge above 12 psia, for the altitude of Boulder. That pressure is an assumption.

The sequence as a whole has not been compared with a test: UNVALIDATED.

## References

<!-- references -->
