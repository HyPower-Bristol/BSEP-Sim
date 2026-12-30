# User guide

The app takes an engine from a thrust and a propellant pair to a part you can make and test. Work through the stages in order. Each one uses the results of those before it.

<figure markdown>
![Chart of which stage uses the results of which other stage](../img/diagrams/stage-links.svg){.diagram}
<figcaption>Read along a row to see which stages use its results. A change also recalculates the stages that depend on those.</figcaption>
</figure>

New users should start with the [design walkthrough](walkthrough.md). [Start your own engine](own-engine.md) comes next. It takes a new design from the first failure to a report with one open decision.

## Design stages

| Stage | You decide | You learn | Guide |
|---|---|---|---|
| :stage-combustion: 1 Combustion | propellants, chamber pressure, mixture ratio | specific impulse, flow, gas temperature | [Combustion](combustion.md) |
| :stage-nozzle: 2 Nozzle and chamber | area ratio, bell shape, chamber length | throat size, exit pressure, separation | [Nozzle and chamber](nozzle.md) |
| :stage-material: 3 Material | liner material and condition | hot-wall limit, available data | [Material](material.md) |
| :stage-cooling: 4 Cooling | coolant, channels, heat-load basis | wall and coolant temperature, pressure drop | [Cooling](cooling.md) |
| :stage-structure: 5 Structure | pressures, fires required | yield, ratcheting, life, proof and burst | [Structure](structure.md) |
| :stage-injector: 6 Injector | element type and count, pressure drop | element sizes, spray angle, chug screen | [Injector](injector.md) |
| :stage-feed: 7 Feed | delivery pressures, line losses | pressure left over | [Feed](feed.md) |
| :stage-igniter: 8 Igniter | how to light it | torch size, spark margin, timing | [Igniter](igniter.md) |
| :stage-make: 9 Make | print direction, channel roof | print checks, mass, files for CAD | [Make](make.md) |
| :stage-vehicle: 10 Vehicle | vehicle masses and shape | flight, descent and apogee | [Vehicle](vehicle.md) |
| :stage-extension: 11 Nozzle extension | length, material and joint of an extension | gain with altitude, separation, wall and joint checks | [Nozzle extension](extension.md) |

## What the marks mean

| Mark | Meaning | What to do |
|---|---|---|
| :mark-pass: Pass | every limit that is set is met | check that the limits you care about are set |
| :mark-warn: Check | something needs reading | open the stage and read the message at the top |
| :mark-fail: Fail | a limit is exceeded | see "When a check fails" on the stage's page |
| :mark-stale: Stale | an input it depends on has changed | wait, or press run on that stage |
| :mark-need: Needs input | a required value is missing or rejected | fill the field shown in red |
| UNVALIDATED | no measured data back the result | do not base a safety decision on it alone |

A pass compares a model with a limit. It says nothing about how accurate the model is. The [validation overview](../verification/index.md) does that.

## Other parts of the app

- [The app](../ui.md) describes the window, the menus, saving and units.
- [Optimiser, trades and sweeps](../models/optimise.md) covers the Studies tab.
- [Figures and animations](../models/figures.md) and [Design report](../models/design-report.md) cover the Results tab.
- [Predict a test](walkthrough-test.md) and [Test day](../models/test-day.md) cover test mode.
