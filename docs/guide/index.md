# User guide

The app takes an engine from a thrust and a propellant pair to a part you can make and test. Work through the stages in order. Each one uses the results of those before it.

New users should start with the [design walkthrough](walkthrough.md).

## Design stages

| Stage | You decide | You learn | Guide |
|---|---|---|---|
| 1 Combustion | propellants, chamber pressure, mixture ratio | specific impulse, flow, gas temperature | [Combustion](combustion.md) |
| 2 Nozzle and chamber | area ratio, bell shape, chamber length | throat size, exit pressure, separation | [Nozzle changes on fixed hardware](../models/nozzle-extension.md) |
| 3 Material | liner material and condition | hot-wall limit, available data | [Liner conductivity](../models/regen-cooling.md#wall-material-in718) |
| 4 Cooling | coolant, channels, heat-load basis | wall and coolant temperature, pressure drop | [Cooling](cooling.md) |
| 5 Structure | pressures, fires required | yield, ratcheting, life, proof and burst | [Wall stress and life](../models/structures-chamber.md) |
| 6 Injector | element count, pressure drop | element sizes, spray angle, chug screen | [Swirl elements](../models/injector-swirl.md) |
| 7 Feed | delivery pressures, line losses | pressure left over | [Commands and API](../models/engine-api.md) |
| 8 Igniter | nothing yet | not built | |
| 9 Make | nothing | print checks, contour and channel files | [Contour and channel export](../models/geometry-export.md) |
| 10 Vehicle | vehicle masses and shape | flight and apogee | [Flight and vehicle](../models/flight.md) |

## What the marks mean

| Mark | Meaning | What to do |
|---|---|---|
| Pass | every limit that is set is met | check that the limits you care about are set |
| Check | something needs reading | open the stage and read the message at the top |
| Fail | a limit is exceeded | see "When a check fails" on the stage's page |
| Stale | an input it depends on has changed | wait, or press run on that stage |
| Needs input | a required value is missing or rejected | fill the field shown in red |
| UNVALIDATED | no measured data back the result | do not base a safety decision on it alone |

A pass compares a model with a limit. It says nothing about how accurate the model is. The [validation overview](../verification/index.md) does that.

## Other parts of the app

- [The app](../ui.md) describes the window, the menus, saving and units.
- [Optimiser, trades and sweeps](../models/optimise.md) covers the Studies tab.
- [Figures and animations](../models/figures.md) and [Design report](../models/design-report.md) cover the Results tab.
- [Predict a test](walkthrough-test.md) and [Test day](../models/test-day.md) cover test mode.
