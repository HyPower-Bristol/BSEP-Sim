# The app

BSEP-Sim/CAE is where you design an engine, check it and plan its test. It runs on your own computer and needs no internet. This page describes the window. The [design walkthrough](guide/walkthrough.md) is a better place to start if you have not used it before.

<a id="start-it"></a>
## Start and stop

```bash
bsep app
```

This opens the app in its own window. Closing the window stops everything.

To use a browser, start the server and open `http://127.0.0.1:8765/`.

```bash
bsep serve
```

`--port N` changes the port and `--workers N` the number of calculations that can run at once. Only your own computer can connect.

The app is checked in Chromium, Firefox and WebKit on Linux. WebKit is the engine inside Safari, but Safari on a Mac is untested. In a window narrower than about 500 px the colour key is a strip above or below the engine, and what does not fit in a toolbar is behind its » button.

The first time it opens, the app shows a made-up demo engine of 3 kN that burns LOx and IPA at 40 bar. After that it opens the last design you used.

## The window

<figure markdown>
![The app window with nine parts numbered](img/app/window.webp)
<figcaption>The app on the Nozzle stage of the demo engine.</figcaption>
</figure>

| | Part | What it does |
|---:|---|---|
| 1 | Menus | The menus in bold belong to the stage you are on |
| 2 | Toolbar | New, open, save, print, section or 3-D view, undo and redo, colours and units |
| 3 | Status bar | The stage, the design, Design or Test mode, the verdict of this stage, and the button to the next one |
| 4 | Tree | Model lists the stages, Studies the comparisons, and Results the charts and reports |
| 5 | Shortcuts | Jumps to the main actions of the stage |
| 6 | Viewport | The engine, coloured by a result. Point at it to read a value |
| 7 | Inputs | Every input of the stage |
| 8 | Cards | The branches of the stage, each with its state. Inside a branch, its charts, tables and checks. The ⓘ opens the wiki page behind a card |
| 9 | Command line and messages | Messages from the app, and short commands such as `run cooling` or `undo` |

## Change an input

Type a new value and press Enter. The whole engine is recalculated at once. Each input has a state, shown to the right of it.

| State | Meaning |
|---|---|
| Fixed | You set the value |
| Solve | The app works it out |
| Limit | A value that a result must not pass |
| Range | A study may vary it between two values |
| Target | A result that a study should reach |

Click the state to change it. Ctrl+Z and Ctrl+Shift+Z undo and redo any edit, and any change of a state.

The states are saved in the design file under `modes`, so whoever opens it gets the same ranges, limits and targets. No calculation reads them. Alpha 1 refuses a file that holds them: remove the `modes` block to open it there.

If a value cannot work, its field turns red with the reason under it. The results on screen are then those of the last good design, and a banner says so.

<a id="how-a-calculation-reaches-the-screen"></a>
## One part of a stage

A click on a stage shows an overview: a few main cards and a list of its branches with their state. A click on a branch, such as :app-channels:, leaves only its inputs and results on the page. :app-all_cooling: brings the whole stage back. The address holds the branch, so it can be sent to someone else, and the Back button of the browser returns to the one before.

A failed limit or an open check stands beside the value it is about, with a link to the page that explains it.

## While it calculates

Performance, geometry and the pressure budget follow in a fraction of a second. The wall temperatures take a few seconds more. Until they arrive the old numbers stay on screen, dimmed.

| Mark in the tree | Meaning |
|---|---|
| :mark-pass: Pass | every limit that is set is met |
| :mark-warn: Check | read the message at the top of the stage |
| :mark-fail: Fail | a limit is exceeded |
| :mark-stale: Stale | an input it depends on has changed |
| :mark-need: Needs input | a required value is missing |
| Not run | nothing has been calculated yet |

Calculations of more than a few seconds start only when you press their button. They show their progress and can be cancelled. The result stays on the page and is marked out of date when an input changes.

## Stages

Work down the tree. The [user guide](guide/index.md) has a page for each stage.

| Stage | What you do there |
|---|---|
| :stage-combustion: 1 [Combustion](guide/combustion.md) | choose the propellants and the operating point |
| :stage-nozzle: 2 [Nozzle and chamber](guide/nozzle.md) | set the expansion and the shape |
| :stage-material: 3 [Material](guide/material.md) | choose the alloy of the wall |
| :stage-cooling: 4 [Cooling](guide/cooling.md) | set the coolant, the channels and the heat load |
| :stage-structure: 5 [Structure](guide/structure.md) | check stress, proof, burst and life |
| :stage-injector: 6 [Injector](guide/injector.md) | size the elements |
| :stage-feed: 7 [Feed](guide/feed.md) | read the pressure budget |
| :stage-igniter: 8 [Igniter](guide/igniter.md) | size the torch, check the spark and time the start |
| :stage-make: 9 [Make](guide/make.md) | check the print and export files |
| :stage-vehicle: 10 [Vehicle](guide/vehicle.md) | fly it. Optional and off at first |
| :stage-extension: 11 [Nozzle extension](guide/extension.md) | add a bolt-on extension with its own material, cooling and flange. Optional and off at first |

## Studies and results

The two tabs beside **Model** open the rest of the app. [Find a feature](guide/find.md#studies) lists every entry with its theory page.

| Tab | Group | Entries |
|---|---|---|
| Studies | search and map | Study board, Optimise, Sweeps, Saved studies. See [Studies](models/optimise.md) |
| Studies | sensitivity | What-if sensitivity, Stated ranges, Fast what-if |
| Studies | one question | Solve to a target, Cooling limits O/F and p<sub>c</sub>, Resize |
| Results | each stage | the stage without its inputs |
| Results | along the engine | Charts, Heatmaps, 3-D wall, Wall map, Heat balance, Cooling circuit, Station data |
| Results | flow solvers | CFD cross-checks, Solver runs, CFD videos |
| Results | compare | Compare designs, Map over two inputs, What-if sensitivity, Outside results |
| Results | write it up | Report, Datasheet, Renders, and the Safety case, which [gives no approval](models/safety-case.md) |
| Results | how good is it | Warnings, Hand checks, Verification, Worked examples, Held fires |

## Test mode

**Test** in the status bar changes the app over to the day of a fire. The design is frozen, and you enter flows or pressures in place of a target thrust. :app-freeze: on the Make stage sends the design there. The [test walkthrough](guide/walkthrough-test.md) goes through it.

## Files

| Menu entry | What it does |
|---|---|
| File, New engine | starts from a few numbers. See [Start your own engine](guide/own-engine.md) |
| File, Open | lists the examples and your saved designs, and says which of its own checks each example fails |
| File, Save | writes `designs/NAME.yaml`. Examples are read only, so Save asks for a name |
| File, Export design YAML | downloads the design, to share or run from the command line |
| File, Export data zip | downloads the design, the contour, channel and station tables, and the summary |
| File, Versions | lists the earlier states of a saved design and goes back to one. See [Project files and versions](models/project-files.md) |
| File, Save as project file | one zip with the design, the as-built engine, test data and notes |
| Tools, Jobs | long calculations that go on while you work. See [Job list](models/job-list.md) |

## Units

The **Units** box in the toolbar and the Tools menu change the units on the screen, between bar and psi, K and °C, mm and inches, N and lbf, and kg/s and lb/s. Three of these choices also carry other units with them:

| With | Also shown |
|---|---|
| psi | MPa as ksi |
| inches | m/s as ft/s, m as ft, km as miles, mm² and cm² as in², L as US gal, W/(m² K) as Btu/(h ft² °F) |
| lb/s | kg as lb, g/s as lb/s |

Boxes take the unit shown beside them. The design file and CSV exports stay in the units they always had. A number in running text or in a results table is converted from the printed metric number and rounded to about the same number of figures.

These stay metric: g, kN, GPa, MW/m², J/(kg K), W/(m K), kg/m³, kg m², N m, mL, cm³ and mm³.

## Limits

A pass or a fail needs a limit to compare with. Limits are saved with the design, and each one carries its source. An entry may hold `min`, `max`, `unit`, `label`, `source`, `metric` and `material`. A file with any other key in an entry is refused, with the name of the key.

- The demo engine has limits for the hot wall, the liner thickness and the smallest channel.
- A design can name a set of limits with the line `limits_profile: lpbf_in718`. It holds typical limits for a printed IN718 chamber.
- A design with neither is still checked for spare feed pressure and, if it is cooled, against the hot-wall limit and the melting point held for its liner. The print dimensions have no limit then, and the Make stage can pass without having checked them.

A design's own hot-wall limit counts when it is stricter than the value held for the liner. A looser one is not used, and the source of the limit says so ([hot-wall limit](models/test-day.md#hot-wall-limit)).

Melting is compared with the solidus of the liner when one is held. That is 1,533 K for IN718.

An elastic stress above yield is shown as a caution. The hot face of a cooled chamber yields on every fire, and the [Structure stage](guide/structure.md) decides whether that matters.

<a id="wiki"></a>
## This wiki in the app

The Help menu opens the wiki beside the engine. **Wiki: this stage** opens the main theory page of the stage you are on.

The wiki has to be built once, and again after an update.

```bash
mkdocs build
```

If it has not been built, or a page has changed since, the panel says so and shows this command.

<a id="the-older-interface"></a>
## The older app

An earlier version of the app is still at `http://127.0.0.1:8765/old`, and `bsep app --page /old` opens it in the window. It has one page per model. `bsep ui` starts an even older one, which will be removed.

<a id="where-the-code-is"></a>
## For developers

| Part | Where it is |
|---|---|
| App | `bsep_sim/web/cae/`, plain JavaScript with no build step |
| Older app | `bsep_sim/web/index.html`, `css/` and `js/` |
| Server | `bsep_sim/server/`, described in [Live calculation server](models/live-server.md) |
| Tests | `tests/test_cae*.py` and `tests/test_web.py` |
