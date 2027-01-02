---
hide:
  - navigation
  - toc
  - path
---
<div class="hero" markdown>
<div markdown>
# ![](assets/bsep-mark.svg){.mark} BSEP-Sim/CAE

<p class="lead" markdown>Design a liquid rocket engine, check that it survives, and predict its test.</p>

BSEP-Sim sizes an engine from thrust, chamber pressure and mixture ratio. It designs the cooling jacket, checks the wall for temperature, stress and life, and predicts a hot fire on hardware that is already built.

It is free software from BristolSEDS Experimental Propulsion. It runs on your own computer and needs no internet connection.

[Install](install.md){.bt .def} [Design walkthrough](guide/walkthrough.md){.bt} [User guide](guide/index.md){.bt}
</div>
<figure markdown>
![BSEP-Sim with the demo engine cut open in 3-D and coloured by wall temperature](img/app/home.webp)
<figcaption>The demo engine on the Cooling stage, cut open and coloured by wall temperature. The peak is about 981 K against a limit of 1,255 K.</figcaption>
</figure>
</div>

<a id="using-it"></a>
<div class="panels" markdown>
<div class="panel st-cooling" markdown>
### :icon-play: Design an engine
Go from a fresh install to a finished design report with the demo engine.

[Design walkthrough](guide/walkthrough.md)<br>
[Start your own engine](guide/own-engine.md)<br>
[Stage by stage](guide/index.md)<br>
[Find a feature](guide/find.md)
</div>
<div class="panel st-test" markdown>
### :icon-lock: Predict a test
Give the flows or pressures you will set on the stand. Read thrust, wall temperature and limits.

[Test walkthrough](guide/walkthrough-test.md)<br>
[Test mode reference](models/test-day.md)
</div>
<div class="panel st-structure" markdown>
### :icon-check: Check a result
Find the model behind a number, its equations and how it compares with measurements.

[Theory](models/index.md)<br>
[Validation results](verification/index.md)
</div>
</div>

<a id="what-it-covers"></a>
<a id="the-ten-stages"></a>
## The eleven stages

<div class="tiles">
<a class="st-combustion" href="guide/combustion.md"><b>:stage-combustion: 1 Combustion</b>Specific impulse, gas temperature, flow</a>
<a class="st-nozzle" href="guide/nozzle.md"><b>:stage-nozzle: 2 Nozzle and chamber</b>Contour, exit pressure, separation</a>
<a class="st-material" href="guide/material.md"><b>:stage-material: 3 Material</b>Liner alloy and its temperature limit</a>
<a class="st-cooling" href="guide/cooling.md"><b>:stage-cooling: 4 Cooling</b>Wall and coolant temperature, pressure drop</a>
<a class="st-structure" href="guide/structure.md"><b>:stage-structure: 5 Structure</b>Yield, ratcheting, life, proof and burst</a>
<a class="st-injector" href="guide/injector.md"><b>:stage-injector: 6 Injector</b>Element types, face layout, stability screens</a>
<a class="st-feed" href="guide/feed.md"><b>:stage-feed: 7 Feed</b>Pressure to spare, lines, tanks, start and stop</a>
<a class="st-igniter" href="guide/igniter.md"><b>:stage-igniter: 8 Igniter</b>Torch size, spark margin and timing</a>
<a class="st-make" href="guide/make.md"><b>:stage-make: 9 Make</b>Print checks, contour and channels for CAD</a>
<a class="st-vehicle" href="guide/vehicle.md"><b>:stage-vehicle: 10 Vehicle</b>Flight and apogee</a>
<a class="st-extension" href="guide/extension.md"><b>:stage-extension: 11 Nozzle extension</b>Bolt-on extension, wall and joint</a>
<a class="st-test" href="models/test-day.md"><b>:icon-lock: Test mode</b>Predict a fire, map the limits, plan the test</a>
</div>

[Test mode](models/test-day.md) uses the same models on a frozen copy of the engine, for an operating envelope, a test plan, a check against the [test stand](models/stand.md) and a comparison with test data.

## A look inside

<div class="shots" markdown>
<figure markdown>
![Mach number in the nozzle from the 2-D solver](img/figures/mach.svg){.diagram}
<figcaption markdown>[2-D flow](models/fast-cfd.md) in the nozzle, solved in seconds</figcaption>
</figure>
<figure markdown>
![Map of chamber pressure and mixture ratio with the cells that are over a limit](img/app/test-envelope.webp)
<figcaption markdown>[Envelope](models/test-day.md#envelope) of the engine as built, with the limit in every cell</figcaption>
</figure>
<figure markdown>
![Temperature and stress in a section of the cooled wall](img/app/cooling-cell.webp)
<figcaption markdown>[Finite elements](models/heat-wall-section.md) in the cooled wall</figcaption>
</figure>
<figure markdown>
![Every station of the engine on the Bree diagram](img/app/structure-bree.webp)
<figcaption markdown>[Repeated fires](models/structures-chamber.md) on the Bree diagram</figcaption>
</figure>
<figure markdown>
![Pressure waves in both lines and the chamber pressure at start](img/app/feed-start.webp)
<figcaption markdown>[Start and stop](models/feed-transient.md) of the feed system</figcaption>
</figure>
<figure markdown>
![The Vehicle stage after a flight](img/app/vehicle.webp)
<figcaption markdown>[Flight](guide/vehicle.md) of a vehicle with the engine</figcaption>
</figure>
</div>

## How far to trust it

Models use constants from published sources, and none is adjusted to make a result fit. Measured data are kept for testing the predictions. Each theory page says what the model was compared with and by how much it missed. A model with no such comparison is marked UNVALIDATED.

The most important result for a cooled engine is that the cooling model over-predicted the coolant temperature rise on every engine fire it was compared with. On four engines from the 2026 season the factor was 1.3 to 3.1. The [validation overview](verification/index.md) lists the other results, including the models that failed.

<a id="starting-example"></a>
## The demo engine

The examples in this wiki use `configs/demo_3kN_40bar.yaml`, a made-up 3 kN engine on LOx and IPA. No team is building it. The values below come from `bsep run configs/demo_3kN_40bar.yaml`. The run ends with exit code 0. No check that was made fails, and the checks that were not made or need a decision are listed.

| Quantity | Value |
|---|---|
| Chamber pressure and mixture ratio | 40 bar, 1.0 |
| Thrust at sea level | 2,938 N delivered, 3,000 N ideal |
| Specific impulse at sea level | 208.5 s delivered, 228.9 s ideal |
| Propellant flow | 0.718 kg/s IPA and 0.718 kg/s LOx |
| Throat diameter and area ratio | 25.2 mm, 6 |
| Cooling | 24 helical channels, IPA flowing from the exit to the injector |
| Peak hot-wall temperature | 981 K with an assumed 25 µm silica layer. UNVALIDATED |
| Coolant outlet temperature | 368 K |

### The demo engine before alpha 2

Up to version 0.1.0-alpha.1 the demo ran at a mixture ratio of 1.2. Its hot wall yielded in every fire, so the shakedown check failed. It now burns more fuel, which cools the gas and sends more coolant through the jacket. That costs specific impulse.

| Quantity | Before | Now |
|---|---:|---:|
| Mixture ratio | 1.2 | 1.0 |
| Shakedown (at most 1) | 1.72 | 0.91 |
| Hottest wall, 2-D section | 1,191 K | 1,005 K |
| Coolant outlet temperature | 404 K | 368 K |
| Jacket pressure drop | 7.4 bar | 10.2 bar |
| Specific impulse at sea level, delivered | 226.0 s | 208.5 s |
| Propellant flow, IPA and LOx | 0.602 and 0.722 kg/s | 0.718 and 0.718 kg/s |

Comparisons with other programs, recorded CFD runs and many worked numbers in Theory and Verification were made with the old design. Those pages say so. To repeat them, use the file in `tests/data/designs-before-alpha-2/`, which also holds the four other LOx examples that changed.

<a id="where-to-find-things"></a>
<a id="how-to-read-the-pages"></a>
## Help and contributing

- [Reference](reference/index.md) has the commands, the symbols and the bibliography.
- [Feature status](status/index.md) says what is built and how well each part has been checked.
- Report a fault or ask for a feature on the [issue tracker](https://github.com/HyPower-Bristol/BSEP-Sim/issues).
- [Writing wiki pages](reference/writing-pages.md) explains how to change this wiki.

Some earlier results were withdrawn or are no longer written up. [Removed results](verification/index.md#removed-results) names them and gives the reason. A withdrawn result had a fault in the way it was produced and should not be used.
