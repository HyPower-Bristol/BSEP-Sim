---
stage: feed
facts:
  Gives: A factor on the loss of a feed line and the flow area of its orifice, from measured fires or flow tests
  features: [R08]
  Known error: Not known. No fire measured on a real feed system is held
  Not covered: UNVALIDATED with one fire. Lines with a cavitating venturi are not calibrated
  Used in: "[Feed stage](../guide/feed.md), `bsep feed --calibrate`"
  Code: "`bsep_sim/feed/calibrate.py`, tests in `tests/test_feed_calibrate.py`"
---
# Feed calibration from a fire

The losses of a [feed line](feed-system.md) come from the table coefficients of [@huzel1967design]. A fire or a flow test shows what the real line does. This page turns steady readings into two inputs of the feed system: a factor on the line loss and the flow area of the orifice. Each carries the name of the fire it came from.

In the app this is the card **Calibrate from a fire**, on the branch of the same name of the Feed stage.

```bash
bsep feed configs/demo_3kN_40bar.yaml --example --calibrate fires.yaml
bsep feed engine.yaml --fire-csv fire.csv --p-amb 1.01 --tank-fuel 57.0 --tank-ox 57.0 --err-flow 0.5 --err-p 0.1
```

The second form takes flow, delivery pressure and temperature from a reduced fire ([test day](test-day.md)). A reduced fire does not hold the tank pressures, so they are given. The command writes `feed_system_calibrated.yaml`.

<figure markdown>
![Three made-up fires with the loss factor and orifice area found from them](../img/app/feed-calibration.webp)
<figcaption>The card on the Calibrate from a fire branch of the Feed stage with its three made-up fires.</figcaption>
</figure>

## Readings

For each line: the flow, the gas pressure in the tank and the static pressure at the engine inlet, all over the same steady window and absolute. Optional: the pressures on both sides of the orifice, the liquid temperature, the liquid height, and the stated errors of the flow and the pressures.

<a id="factor"></a>
## Factor and orifice area

\[ C_d A = \frac{\dot m}{\sqrt{2 \rho\, (p_1 - p_2)}} \]

\[ f = \frac{p_\text{tank} + \rho g h - p_\text{engine} - \tfrac12 \rho v^2 - \Delta p_\text{height} - \Delta p_\text{orifice}}{\sum \Delta p_\text{pipes, fittings, valves, filters}} \]

The factor acts on pipes, fittings, valves and filters. Height, orifices and venturis are left out. It is used in the budget, the burn, the start and stop runs and the sequence. The coefficients themselves are not changed.

- A factor above 20 or below 0 is refused and nothing is calibrated from it. One beyond 2 or below 1/2 reads NOT CHECKED: a wrong reading, a missing part or a wrong bore is more likely than a loss coefficient so far off. The limit of 2 is a convention of this code.
- The factor keeps its fires and their range of flow (`line_factor_source`, `line_factor_flow`). Wherever it is used, a flow more than 10 % outside that range reads NOT CHECKED. So does a factor beyond 2 or below 1/2, or one with no flow on record. "Use in the pressure budget" takes this along with the line loss, so the [supply pressure](supply-losses.md) of the design, its fires and its envelope read NOT CHECKED too. Typing another line loss over it removes the note.
- With several fires the factor and the area are the plain means.
- Without orifice pressures the entered area is kept, and any error in it is counted as line loss. The page says so.
- The pressure behind the orifice is read after it has settled, so the drop is the lasting one.
- A line with a cavitating venturi is not calibrated: the venturi takes whatever pressure is left over.
- The errors move each reading by its stated error and add the changes as squares. Line losses are small next to the pressures, so ordinary transducers give a wide error. A factor closer to 1 than its error does not show that the calculated loss is wrong, and the page says that too.
- In the app, typing over a calibrated value removes its source.

<a id="left-out"></a>
## How well it predicts

With two fires or more, each fire is left out in turn. The mean of the others predicts its inlet pressure, and the page gives the rms of the differences. This is the only uncertainty given for the calibrated line. With one fire nothing is left to test the factor with, and it is UNVALIDATED. Fires within 10 % of one flow do not test how the loss changes with flow.

No fire measured on a real feed system is held, so the method is checked on made-up readings only.

## Checks

`tests/test_feed_calibrate.py`:

| Check | Agreement |
|---|---|
| Readings made from a known factor and area | both come back, 1e-6 |
| Factor by Bernoulli between the tank and the tap, over the sum of the part losses | 1e-6 |
| Errors | 4000 random draws, 6 % |
| Error left out | worked by hand for two fires |
| A factor of 1 | same numbers as before in the budget, the burn and the start |

## References

<!-- references -->
