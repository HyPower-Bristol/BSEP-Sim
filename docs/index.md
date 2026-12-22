---
hide:
  - navigation
  - toc
---
# BSEP-Sim

<p class="lead" markdown>BSEP-Sim designs and analyses liquid rocket engines. It sizes an engine from thrust, chamber pressure and mixture ratio, designs the cooling jacket, checks the wall for temperature, stress and life, and predicts a hot fire on hardware that is already built.</p>

It is free software from BristolSEDS Experimental Propulsion. It runs on your own computer and needs no internet connection.

<a id="using-it"></a>
<div class="starts" markdown>
<div markdown>
### Design an engine
Go from a fresh install to a finished design report with the demo engine.

[Install](install.md)<br>
[Design walkthrough](guide/walkthrough.md)
</div>
<div markdown>
### Predict a test
Give the flows or pressures you will set on the stand. Read thrust, wall temperature and limits.

[Test walkthrough](guide/walkthrough-test.md)<br>
[Test mode reference](models/test-day.md)
</div>
<div markdown>
### Check a result
Find the model behind a number, its equations and how it compares with measurements.

[Theory](models/index.md)<br>
[Validation results](verification/index.md)
</div>
</div>

<figure markdown>
![The Cooling stage of BSEP-Sim with the wall temperature along the demo engine](img/app/cooling.webp)
<figcaption>The Cooling stage with the demo engine open. The peak hot-wall temperature is 1,164 K against a limit of 1,255 K.</figcaption>
</figure>

## What it covers

| Stage | What you get | Guide | Theory |
|---|---|---|---|
| Combustion | specific impulse, chamber temperature, propellant flow, losses | [Combustion](guide/combustion.md) | [Ideal performance](models/thermochem-cea.md) |
| Nozzle and chamber | contour, flow separation, thrust with altitude | [Nozzle changes](models/nozzle-extension.md) | [Losses](models/nozzle-losses.md), [separation](models/nozzle-separation.md) |
| Cooling | wall and coolant temperature, heat flux, jacket pressure drop | [Cooling](guide/cooling.md) | [Cooling march](models/regen-cooling.md), [gas side](models/heat-gas-side.md) |
| Structure | yield, thermal ratcheting, life, proof and burst | [The app](ui.md) | [Wall stress and life](models/structures-chamber.md) |
| Injector | swirl element sizes, spray angle, chug screen | [The app](ui.md) | [Swirl elements](models/injector-swirl.md), [stability](models/stability.md) |
| Feed | pressure needed at the stand and what is left over | [The app](ui.md) | [Commands and API](models/engine-api.md) |
| Test mode | predicted fire, operating envelope, test plan, comparison with test data | [Test walkthrough](guide/walkthrough-test.md) | [Test day](models/test-day.md) |

## How far to trust it

Models use constants from published sources, and none is adjusted to make a result fit. Measured data are kept for testing the predictions. Each theory page says what the model was compared with and by how much it missed. A model with no such comparison is marked UNVALIDATED.

The most important result for a cooled engine is that the cooling model over-predicted the coolant temperature rise on every engine fire it was compared with. On four engines from the 2026 season the factor was 1.3 to 3.1. The [validation overview](verification/index.md) lists the other results, including the models that failed.

<a id="starting-example"></a>
## The demo engine

The examples in this wiki use `configs/demo_3kN_40bar.yaml`, a made-up 3 kN engine on LOx and IPA. No team is building it. The values below come from `bsep run configs/demo_3kN_40bar.yaml`.

| Quantity | Value |
|---|---|
| Chamber pressure and mixture ratio | 40 bar, 1.2 |
| Thrust at sea level | 2933 N delivered, 3000 N ideal |
| Specific impulse at sea level | 226.0 s delivered, 248.5 s ideal |
| Propellant flow | 0.602 kg/s IPA and 0.722 kg/s LOx |
| Throat diameter and area ratio | 25.2 mm, 6 |
| Cooling | 24 helical channels, IPA flowing from the exit to the injector |
| Peak hot-wall temperature | 1163 K with an assumed 25 µm silica layer. UNVALIDATED |
| Coolant outlet temperature | 404 K |

<a id="where-to-find-things"></a>
<a id="how-to-read-the-pages"></a>
## Help and contributing

- [Reference](reference/index.md) has the commands, the symbols and the bibliography.
- [Feature status](status/index.md) says what is built and how well each part has been checked.
- Report a fault or ask for a feature on the [issue tracker](https://github.com/HyPower-Bristol/BSEP-Sim/issues).
- [Writing wiki pages](reference/writing-pages.md) explains how to change this wiki.

Some validation pages start with a boxed note that says a result was withdrawn or replaced. A withdrawn result had a fault in the way it was produced and should not be used.
