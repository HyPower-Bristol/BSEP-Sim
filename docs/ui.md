# The app

BSEP-Sim/CAE is the app for designing, checking and test-planning an engine. It runs on your own machine and needs no internet. The server only accepts connections from your computer, and every file it serves is in `bsep_sim/web/`. There is no build step.

## Start it

```bash
bsep app
```

This opens the app in its own window. Closing the window stops the server.

To use a browser instead, start the server and open the address.

```bash
bsep serve
```

Then open `http://127.0.0.1:8765/cae/`. Use `--port N` to change the port and `--workers N` to change the number of worker processes.

The app opens `configs/demo_3kN_40bar.yaml` on first start, a 3 kN LOx and IPA engine at 40 bar. After that it reopens the last design you used. If that design is gone it opens the demo again and says so in the message area.

## How a calculation reaches the screen

Every edit goes to the server straight away with a version number. The server answers in steps. Performance, geometry, channel sizes and the feed budget arrive in tens of milliseconds. The cooling march takes about 0.3 to 3 seconds. Hand checks and delivered-Isp losses follow. When you ask for 100 stations or more, a coarse 40-station preview comes first.

Numbers from an older version are not shown. While newer numbers are on their way, the old ones stay on screen, dimmed. A newer edit cancels the older run on the server. The top bar and the status bar say Calculating, Up to date, Not calculated or Server not connected.

An input the model rejects turns its field red with the server's message under it. The numbers shown are then the last good ones, dimmed, with a banner naming the problem.

Slow tasks run when you press their button. These are gas flow, start-up, throttle map, optimiser, three-fire check, report and envelope. Each one shows progress and has a Cancel button. Their results are marked out of date when the inputs change, and they stay visible.

In the older interface, Number of stations is on the Cooling page. Its Check it is enough button solves the same engine with twice the stations and reports the change in peak wall temperature and jacket pressure drop against 1 K and 0.5 %.

The calculation protocol is in [Live calculation server](models/live-server.md).

## Stages

The left side has three tabs, Model, Studies and Results. The Model tab lists the stages in the order you work through them. The Next button goes to the first stage after the current one that is switched on.

| Stage | What you do there |
|---|---|
| 1 Combustion | Choose the propellants and the operating point |
| 2 Nozzle and chamber | Set the expansion and the contour |
| 3 Material | Pick the liner and shell materials from the library |
| 4 Cooling | Set the coolant, the channels and the heat load |
| 5 Structure | Check loads, yield, shakedown and life |
| 6 Injector | Size the injector elements |
| 7 Feed | Read the pressure budget from delivery to the chamber |
| 8 Igniter | Not built yet |
| 9 Make | Print checks and export |
| 10 Vehicle | Optional and off by default |

Changing a stage marks the stages that depend on it as Stale. Each stage shows one of these words: Needs input, Running, Fail, Check, Pass, Not run, Stale, Coming or Off.

The Studies tab holds Optimise, Sweeps, What-if sensitivity, Resize and the coupling between cooling and the O/F and chamber pressure. The Results tab holds Charts, Heatmaps and 3-D wall, CFD cross-checks, Compare designs, Report, Datasheet, Hand checks, Warnings, Station data and Verification.

Test mode is for the day of a fire. It has As-built, Predict fire, Envelope, Test plan and red lines, Pre-fire sheet, Cold flow, After the fire and Calibration. Each page can use the design on screen or a saved as-built hardware file from `configs/hardware/`. The repository ships `demo_3kN_40bar.hardware.yaml` there. Freeze as built, on the Make stage, copies the design on screen into Test mode.

The File menu opens, saves and exports designs. Example engines in `configs/*.yaml` are read only. Saved designs go to `designs/*.yaml`. The Tools menu holds the unit choices (pressure bar or psi, temperature K or degC, length mm or in) and they change every number and chart axis. Ctrl+Z and Ctrl+Shift+Z undo and redo every edit. The View menu sets the colour code and the number of contour intervals.

## Limits

Limits belong to the design. A design carries a `limits_profile`, its own `limits` block, or both. The profile is a named set kept by the server. The only one today is `lpbf_in718`, which holds generic limits for a printed IN718 chamber. The demo design has its own `limits` block. An entry may hold `min`, `max`, `unit`, `label`, `source`, `metric` and `material`. A file with any other key in an entry is refused, with the name of the key.

With neither a profile nor a block, the only limit is the feed margin, which needs the pressure to spare to be at least 0. Every other number reads No limit set.

A design's own hot-wall limit counts when it is stricter than the value held for the liner. A looser one is not used, and the source of the limit says so ([hot-wall limit](models/test-day.md#hot-wall-limit)).

Melting is compared with the solidus of the liner when one is held. That is 1,533 K for IN718.

The header chip, the results strip, the Warnings list and the Structures page all read one list of checks. A failing limit is red and names the check, for example "Wall above melting: 1,791 of 1,533 K". A thermal-stress yield below 1 is a caution, because the hot face of a cooled chamber yields on each fire and the life check decides. Over-limit values show an icon, a word and a colour together. Chosen inputs such as c* efficiency carry the word assumed.

## Wiki

The wiki is the mkdocs site built from `docs/` (`mkdocs.yml`). The server serves the built copy, read only, at `/wiki/`. In the CAE app the Help menu opens it in a side panel. Wiki contents opens the home page and Wiki: this stage opens the page for the stage you are on. Pages also link to the wiki page that explains their method.

Build it with `mkdocs build` in the project folder, using the docs environment. The output goes to `site/`. Rebuild after editing a page.

If `site/index.html` is missing, `/wiki/` says the wiki has not been built and shows the command. If any file under `docs/` or `mkdocs.yml` is newer than `site/index.html`, the built copy still opens and a banner names the newest changed file and the command. `GET /api/wiki/status` returns `built`, `stale`, `built_at`, `newest_doc` and `command`.

The wiki follows the colour scheme and accent of the app. The remote Google fonts are switched off (`theme.font: false` in `mkdocs.yml`), so the wiki uses the system font. Equations are drawn by a local copy of MathJax 3.2.2 (`docs/assets/mathjax/`, Apache-2.0, from the official npm package), so the whole wiki works offline.

Only files under `site/` are served. The server refuses `..`, encoded dots, backslashes and any path part that starts with a dot, such as macOS `._` files. A page that does not exist gets a short page with a link to the wiki home.

## The older interface

The first browser app is still served at `http://127.0.0.1:8765/`. It opens from the File menu, and `bsep app --page /` opens it in the window. It has one page per model, listed under Workflow, with a Model tree and drawers for Hand check, Warnings, Station data and Log. Its Wiki page shows the wiki inside the app shell, with the page address kept in the app address as `#page=wiki&doc=models%2Fregen-cooling%2F`.

The NiceGUI interface (`bsep ui`, port 8080) is the oldest one. It still works and will be retired. The data preparation its Heatmaps tab used now lives in `bsep_sim/server/prep.py`, so the server does not import `bsep_sim.ui`.

## Where the code is

`bsep_sim/web/cae/index.html` loads the CAE app. Its scripts are in `bsep_sim/web/cae/js/`. State for every stage is computed in `state.js`, and the stage pages are in `stages*.js` and the `st_*.js` files. The older interface is `bsep_sim/web/index.html` with `css/` and `js/`. The server is in `bsep_sim/server/`, the wiki routes are in `server/wiki.py` and `server/app.py`, and the tests are `tests/test_web.py` and `tests/test_cae.py`.
