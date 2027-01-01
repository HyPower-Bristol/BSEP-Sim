---
stage: feed
facts:
  Gives: Number of ports and header size of the ring that feeds the cooling channels evenly, both rings together, with a check against 3-D runs
  features: [H08]
  Known error: On the demo engine the 3-D spread is about four times the one of the 1-D model
  Not covered: UNVALIDATED. No measured flow is involved. The 3-D check covers the inlet ring of one engine
  Used in: "[Feed stage](../guide/feed.md), `bsep ring`"
  Code: "`bsep_sim/optimise/ring.py`, `bsep_sim/optimise/ring_cli.py`, `bsep_sim/server/manifold_tasks.py`, tests in `tests/test_optimise_ring.py`"
---
# Ports and header size of the ring

Finds the number of ports and the header size of a ring inlet manifold that feeds the cooling channels evenly. It uses the 1-D network of [manifold flow distribution](../verification/manifold-distribution.md), with wall friction from [@colebrook1939turbulent]. The 3-D check is in [Ring shape checked with 3-D flow](../verification/manifold-optimisation.md).

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

[Jacket manifold shape](manifold-shape.md), `bsep manifold`, answers a different question. It looks for the smallest ring for a given spread, with a section that may taper, one ring at a time. This page keeps the section constant, counts the inlet and the outlet ring together, and can judge the chosen ring with 3-D runs.

## What it does

| | |
|---|---|
| Free | number of inlet ports, header side. The number of outlet ports as well when you allow it |
| Held | inner wall of the ring, channels, flow, jacket pressure drop, the size of the outlet ring |
| Goal `even` | smallest spread, (highest − lowest) / mean channel flow, in a ring no larger than the volume limit |
| Goal `small` | smallest ring volume with a spread no larger than the spread limit. The header side is rounded up to 0.05 mm |
| Limits | ring volume and port total pressure, and the spread for `small`. Each one is the value of the starting ring unless you give another |

Headers and ports are square and of the same side. The ports are at equal angles and share the flow equally. The first one sits midway between two channels. With a port over a channel one length of the ring is almost still and sits on the jump of the friction law at Re 2300, where the network has no exact solution, so that position is not offered.

Every design runs at both tee momentum bounds, gamma 0 and 1, and the worse value counts. When nothing allowed beats the starting ring, the starting ring is the answer.

### The outlet ring matters

The pressure along the outlet ring adds to or cancels the pressure along the inlet ring. On the demo engine with a 60 mm² inlet and an 80 mm² outlet header, one port each, the two rings together give a spread of 0.45 %. A second inlet port alone makes the inlet ring four times as even by itself, and the engine three times less even (1.3 %). Two ports on both rings give 0.12 %. When the engine has a `cooling.0.manifold` block the flows are therefore those of both rings. Without one they are those of the inlet ring with even pressure at the channel exits, and the check with both rings reads NOT CHECKED.

## Hand calculation

One arm of the ring runs from a port to the point halfway to the next port and feeds M = n / (2 × ports) channels in turn. With equal channel flows the ring velocity falls from u0 to 0 in M equal steps.

- Pressure rise from the first channel to the last, from the tee momentum balances: ρu0² (1 − γ/2)(1 − 1/M).
- Friction over the M − 1 lengths l between them: f l/D × ½ρu0² × (M − 1)(2M − 1)/(6M).
- The channel drop goes as the flow squared, so spread = (rise − friction) / (2 × channel drop).

Demo ring, γ = 0: u0 = 3.814 m/s, ρu0² = 11.50 kPa, M = 12, rise 10.54 kPa, friction 0.64 kPa, channel drop 771.3 kPa. The spread is 9.90 / 1542.5 = 0.642 %. The network gives 0.641 %. Every result carries this check for the starting and the chosen inlet ring, with a limit of 5 %.

For the same port count the spread goes as 1 / side⁴, and for the same side as 1 / ports².

## Port pressure by hand

The network leaves out the wall friction of the port and gives part of the port head back to the ring. Every result therefore also carries the port total pressure by hand with the port friction and the whole port head lost, for the starting and the chosen inlet ring. The check fails when the chosen ring needs more. The ring of least volume fails it on the demo engine, as it did in the 3-D runs.

## What it leaves out

The 1-D model has no port jet. In the 3-D runs of the demo ring the spread is about four times the 1-D value, and the channels beside the port are the lowest. An optimum of the 1-D model is therefore a proposal until the 3-D check has run. For the demo engine it has run: two ports passed, with the spread down from 2.03 to 0.50 %, and the ring of least volume failed because it needs more port pressure than the start. That check compares the starting and the chosen ring on two meshes and reports a gain only when it is larger than the change between the meshes. The port pressure must be no higher than at the start, within the same difference, for both goals. Each result holds the ring it was made for, and every size, the coolant, the flow and the channel resistance have to be those of the ring being checked. The medium mesh must have more cells than the coarse one. A run that is missing, belongs to another ring, does not say which ring it is of, did not finish or did not settle makes it NOT CHECKED.

It covers the inlet ring only. The outlet ring, swirl from helical channels, and rings of changing section are not modelled in 3-D here.

## In the app

Feed, Jacket ring manifold, **Ports and header size**. It lists the ring as it is, the best ring of each port count and the chosen one, with the checks below them. **Use in the design** writes the chosen ring to `cooling.0.manifold`. It is not offered when a check fails. The 3-D check needs the four runs below and reads Not checked here.

## Command line

```
bsep ring configs/demo_3kN_40bar.yaml
bsep ring configs/demo_3kN_40bar.yaml --goal small --ports 1 2 3 --side-max 9
bsep ring engine.yaml --ports 1 2 --ports-out 1 2 -o runs/ring.json
bsep ring configs/demo_3kN_40bar.yaml --cfd START_COARSE START_MEDIUM CHOSEN_COARSE CHOSEN_MEDIUM
```

`--volume-max` is in cm³, `--spread-max` in percent and `--side-max` in mm. `--cfd` takes CFD job folders or files written by `bsep cfd results`. `--quick` leaves out the full engine analysis of both rings, about 40 s, and that check then reads NOT CHECKED.

The 3-D cases are written by `bsep cfd write FOLDER --engine engine.yaml --kind manifold_ring_time`, once with the starting inlet header and once with the chosen one in `cooling.0.manifold`, each with two values of `--cells-across`.

## Python and server

`ring.for_engine(cfg, goal="even", ports=(1, 2), ports_out=None, volume_max=None, spread_max=None, port_total_max=None, side_max=None)` returns a dict in SI units. `ring.optimise(RingCase, ...)` does the same for a ring without an engine.

The server task is `manifold_optimise`, for the Feed stage. Parameters, all optional: `goal`, `ports`, `ports_out` (lists), `volume_max_cm3`, `spread_max_pct`, `side_max_mm`, `full_check`, and `cfd` as `{start: {coarse, medium}, chosen: {coarse, medium}}` with CFD job ids.

| Key of the reply | Meaning |
|---|---|
| `start`, `best` | `ports`, `side`, `volume`, `outer_radius`, `spread`, `lowest`, `highest`, `port_total`, `by_gamma`. `ports_out` when there is an outlet ring |
| `better` | false when the starting ring is kept |
| `designs` | the best ring of every port count, with `feasible` and `reason` |
| `change` | chosen over start, minus 1, for spread, volume, port pressure and outer radius |
| `changes` | config paths and values that put the chosen ring into the engine. An engine without a manifold block also needs an outlet header area |
| `checks` | `name`, `status` (`pass`, `fail`, `NOT CHECKED`), `detail` |
| `curve` | points of side, volume, spread and port pressure for each port count, for a plot |

<!-- references -->
