# BSEP-Sim

BSEP-Sim is a design and analysis suite for liquid rocket engines, built by BristolSEDS Experimental Propulsion. It sizes an engine from thrust, chamber pressure and mixture ratio, designs its regenerative cooling jacket, checks the wall for temperature, stress and life, predicts a hot fire on fixed hardware, and compares the prediction with what the test stand measured.

Every model comes from a cited source. Every number in a design traces to a model and its inputs. Every model carries a validation record against measured data, and where there is no record it is marked unvalidated. Nothing is tuned to make a result fit; measured data are used to test predictions.

The first application is **E5**, the engine for Race to Space 2027: LOx and IPA, 3-D printed in Inconel 718, cooled by its own fuel, aimed at the highest sea-level Isp on the Airborne Engineering (AEL) J1 stand.

## E5 now

The current design is `configs/e5_60bar_2kN_design.yaml`. The reasons behind each choice are on [Main design decisions](e5/decisions.md); the working is on [the 60 bar design](e5/survival-60bar.md).

| | Design value |
|---|---|
| Chamber pressure, O/F | 60 bar, 1.5 |
| Isp at sea level, predicted | 254.9 s (ideal 276.9 s), with an assumed 94 % c* efficiency |
| Thrust | 1958 N |
| Flow | 0.313 kg/s IPA, 0.470 kg/s LOx |
| Throat, exit, bell length | 16.4 mm, 45.0 mm, 56.4 mm (area ratio 7.5) |
| Cooling | 9 channels at a 65 degree spiral, each split in two away from the throat |
| Hottest wall, 1-D, 30 micrometre silica layer | 1244 K at the injector face, 1203 K at the throat |
| Same without the layer | 1426 K at the throat |

The design is not yet proven to survive. It passes if a silica layer forms on the wall or if E5's heat load is as low as other teams' engines showed. The first fire is at the design point, so neither will have been shown before it. Wall temperatures and spare pressure depend on the channel shape, which is still being changed; the pages above carry the latest values.

## Where to find things

| You want | Go to |
|---|---|
| The engine and why it is this way | [Main design decisions](e5/decisions.md), [60 bar design](e5/survival-60bar.md), [three fires](e5/three-fires.md) |
| What is open | Feature status in the navigation, and the issue tracker on GitHub |
| How a model works, its sources and its validation | Models in the navigation; start with [regenerative cooling](models/regen-cooling.md) |
| Whether a result can be trusted | [Verification registry](verification/registry.md), [hand calculations](verification/hand-calcs.md) |
| Other teams' fires used as blind checks | Aggregate results on the [verification registry](verification/registry.md); per-team data is not published |
| The papers and data behind the models | [Source notes](sources/index.md) |
| The test stand limits | [AEL sequence](e5/ael-sequence.md) and [main design decisions](e5/decisions.md) |
| Using the software | [Browser app guide](ui.md), [live server](models/live-server.md), [command line and API](models/engine-api.md) |

## Using it

Install and quick start are in the repository `README.md`. Start from `configs/example_1kN_50bar.yaml` or the E5 design.

```
bsep serve            # the browser app on http://127.0.0.1:8765/, wiki included under Reference
bsep report CONFIG    # the full design report
bsep check CONFIG     # validate a config first
```

The browser app is the main interface. This wiki is built with `mkdocs build` and the app serves it at `/wiki/`; see the [browser app guide](ui.md#wiki).

## How to read the pages

A page that has been overtaken by a later result starts with a boxed note that names the page to use instead. The old results stay, because they are the record of what was run. A result marked withdrawn had a fault in the way it was produced and should not be used.
