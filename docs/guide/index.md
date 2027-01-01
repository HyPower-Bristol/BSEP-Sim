# User guide

The app takes an engine from a thrust and a propellant pair to a part you can make and test. Work through the stages in order. Each one uses the results of those before it.

<figure markdown>
![Chart of which stage uses the results of which other stage](../img/diagrams/stage-links.svg){.diagram}
<figcaption>Read along a row to see which stages use its results. A change also recalculates the stages that depend on those.</figcaption>
</figure>

New users should start with the [design walkthrough](walkthrough.md). [Start your own engine](own-engine.md) comes next. It takes a new design from the first failure to a report with one open decision.

To look something up, go to [Find a feature](find.md). It lists every branch of the app with its number and its theory page. How to read the pictures on a page, and how to compare two designs, is in [Read the pictures of a page](views.md).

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
| :mark-fail: Fail | a limit is exceeded. After an edit it stays until the stage has been checked again | see "When a check fails" on the stage's page |
| :mark-stale: Stale | an input it depends on has changed | wait, or press run on that stage |
| :mark-need: Needs input | a required value is missing or rejected | fill the field shown in red |
| UNVALIDATED | no measured data back the result | do not base a safety decision on it alone |

A pass compares a model with a limit. It says nothing about how accurate the model is. The [validation overview](../verification/index.md) does that.

## Compare an outside result

**Results, Whole engine, Outside results** puts the numbers of a CFD or FE program, or of a test, beside the prediction for the design on screen.

1. Pick the kind and download the example file. It carries the key of this design.
2. Fill in the values or name the tables, the limits, who set them and whether they were written before the run.
3. Choose the result file together with its tables.

Each check reads **pass**, **FAIL** or **NOT CHECKED** with the reason. A quantity along the wall is drawn against the prediction with the difference below it. The report can be downloaded, and **Keep for the registry** adds the comparison to the [verification registry](../verification/registry.md). The rules and the file format are in [Outside CFD, FE and test results](../models/outside-results.md).

![The Outside results page with a failed pressure drop check and the hot wall of an example file against the prediction](../img/app/outside-results.webp)

The card **Compare with a curve from another tool** under Results, Charts lays a two-column CSV over the result and gives the largest and mean difference. It judges nothing.

## Other parts of the app

- [The app](../ui.md) describes the window, the menus, saving and units.
- [Optimiser, trades and sweeps](../models/optimise.md) covers the Studies tab.
- [Figures and animations](../models/figures.md) and [Design report](../models/design-report.md) cover the Results tab.
- [Predict a test](walkthrough-test.md) and [Test day](../models/test-day.md) cover test mode.
