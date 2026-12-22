# BSEP-Sim

BSEP-Sim is a design and analysis suite for liquid rocket engines, built by BristolSEDS Experimental Propulsion. It sizes an engine from thrust, chamber pressure and mixture ratio, designs its regenerative cooling jacket, checks the wall for temperature, stress and life, predicts a hot fire on fixed hardware, and compares the prediction with what the test stand measured.

Every model comes from a cited source. Every number in a design traces to a model and its inputs. Every model carries a validation record against measured data, and where there is no record it is marked unvalidated. Nothing is tuned to make a result fit. Measured data are used to test predictions.

## Starting example

`configs/demo_3kN_40bar.yaml` is a made-up 3 kN LOx and IPA engine at 40 bar. It has every major block filled in, so each stage of the analysis and each section of the report has something to show. Start from it and change the numbers.

| | Demo engine |
|---|---|
| Chamber pressure, O/F | 40 bar, 1.2 |
| Thrust at sea level, delivered | 2933 N (3000 N is the ideal-nozzle sizing target) |
| Isp at sea level | 226.0 s delivered, 231.2 s 1-D at the assumed 93 % c* efficiency, 248.5 s ideal |
| Flow | 0.602 kg/s IPA, 0.722 kg/s LOx |
| Throat diameter | 25.2 mm (area ratio 6) |
| Cooling | 24 helical channels at 30 degrees, IPA, counter-flow |
| Hottest wall, 1-D, 25 micrometre silica layer | 1163 K near the throat |
| Coolant outlet temperature | 404 K |

These come from `bsep run configs/demo_3kN_40bar.yaml`. The wall temperature is the 1-D march and stays UNVALIDATED until a fire is compared.

## Where to find things

| You want | Go to |
|---|---|
| How a result is reported | [Design report](models/design-report.md) |
| What is open | Feature status in the navigation, and the issue tracker on GitHub |
| How a model works, its sources and its validation | Models in the navigation. Start with [regenerative cooling](models/regen-cooling.md) |
| Whether a result can be trusted | [Verification registry](verification/registry.md), [hand calculations](verification/hand-calcs.md) |
| Other teams' fires used as blind checks | Aggregate results on the [verification registry](verification/registry.md). Per-team data is not published |
| The papers and data behind the models | [Source notes](sources/index.md) |
| Predicting a fire on fixed hardware | [Test day](models/test-day.md) |
| Using the software | [Browser app guide](ui.md), [live server](models/live-server.md), [command line and API](models/engine-api.md) |

## Using it

Install it with the steps on the [install page](install.md). Then start from `configs/demo_3kN_40bar.yaml` or `configs/example_1kN_50bar.yaml`.

Exit code 3 means that the case was solved and a check failed ([exit codes](models/design-report.md#exit-codes)). Both designs give it with `bsep report`: the 1 kN example because its hot wall is above its limit, and the demo because its coolant boils after shutdown. The demo passes with `--quick`, which leaves the transient out.

```
bsep app              # the app in a desktop window
bsep serve            # the same app in a browser at http://127.0.0.1:8765/cae/
bsep check CONFIG     # validate a config first
bsep report CONFIG    # the full design report
```

The app is the main interface. It opens these wiki pages from its Wiki button. See the [browser app guide](ui.md).

## How to read the pages

A page that has been overtaken by a later result starts with a boxed note that names the page to use instead. The old results stay because they are the record of what was run. A result marked withdrawn had a fault in the way it was produced and should not be used.
