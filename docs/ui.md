# Browser app

Start it with `bsep serve` (port 8765; `--port N`, `--workers N`) and open `http://127.0.0.1:8765/`. Everything is computed by the live server from the inputs on screen; nothing is read from saved runs. It runs on your machine only (the server refuses other hosts) and needs no internet: all files are in `bsep_sim/web/` and are served at `/web/`. No build step. The calculation protocol is in `docs/models/live-server.md`; the old NiceGUI interface (`bsep ui`) is still installed and described at the end.

## How a calculation reaches the screen

Every edit is sent to the server at once with a version number. The server answers in tiers: performance, geometry, channel sizes and the feed budget in tens of milliseconds, the cooling march after about 0.3 to 3 seconds (a coarse 40-station preview first when you ask for 100 stations or more), hand checks and delivered-Isp losses after that. Numbers from an older version are never shown. While newer numbers are on their way the old ones stay on screen, dimmed; a newer edit cancels the older run on the server. The top bar and the status bar say **Calculating**, **Up to date** (with the times), **Not calculated: fix inputs** or **Server not connected**. An input the model rejects turns its field red with the server's message under the field; the numbers shown are then the last good ones, dimmed, with a banner naming the problem. Slow tasks (gas flow, start-up, throttle map, optimiser, three-fire check, report, envelope) run when you press their button, show progress and have a Cancel button; their results are marked out of date, not hidden, when the inputs change.

**Number of stations** is on the Cooling page and in the Model sidebar. **Check it is enough** solves the same engine with twice the stations and reports the change in peak wall temperature and jacket pressure drop against 1 K and 0.5 %.

## Layout

Top bar: design name and pass or fail chip (a check mark when a limit is set and met, a sentence naming the first failing check such as "Wall above melting: 1,791 of 1,533 K", and "No limit set" with a neutral icon when no wall limit applies; click for the warnings), search (`Ctrl+K`), Undo and Redo, **Units** and **View** (colours, density) popovers, Recalculate (`Ctrl+Enter`). `?` lists the shortcuts. Melting is compared with the liner's solidus whenever one is held (1,533 K for IN718) and the page says so when none is. Left: **Workflow** (pages grouped Project, Design, Test day, Simulate, Optimise, Results, Trust, Reference; pages that are not ready are listed under **Coming** with one line saying what is missing) and **Model** (a tree of the engine with its key inputs). Units (pressure bar or psi, temperature K or degC, length mm or in, force N or lbf, flow kg/s or lb/s) are in the Units popover and change every number, field and chart axis. Bottom: Hand check, Warnings, Station data and Log drawers.

Over-limit values are shown by an icon, a word and a colour together. Chosen inputs (for example c* efficiency) carry the word **assumed**. Heat-load case names come from the server (`/api/heatloads`); withdrawn CFD tables are listed last and tagged.

## Designs (any engine)

The **Designs** page opens any example engine (`configs/*.yaml`, read only) or saved design (`designs/*.yaml`), saves the current design under a name, duplicates and renames saved designs, and downloads the engine as YAML. A dot-marked **unsaved** appears in the header when the design differs from what was opened or saved; opening another design asks first. Saving writes the fully resolved design (quantity states become plain values). Undo and Redo cover every edit, state change and optimiser load of the current design. **Compare** solves two or more designs (the current one, saved ones, examples) and lays them side by side with the difference and overlay curves along the engine.

## Pages

- **Sizing**: Fixed, Solve, Range, Target or Limit on thrust, throat diameter, chamber pressure, O/F, total flow, area ratio and exit pressure, through the server's quantity solver. Impossible sets are explained ("five values are fixed for four degrees of freedom: free one of ..."). Range draws Isp across the range; Limit shows pass or fail. **Solve for any input** takes any design input as the unknown and any result as the target (`optimise/problem.py`, full analysis, tens of seconds) and applies the answer as one undoable edit.
- **Performance**: O/F, pressure, area ratio and altitude sweeps for the current propellants (CEA), the Isp waterfall from ideal to delivered, optimum and this design marked.
- **Nozzle extension and swap**: extend, cut back or swap the nozzle on the frozen engine; thrust and Isp against altitude, crossover altitude, separation, joint, extension wall and mass. Refusals come back in plain words (E5's own bell cannot be continued past area ratio 12.2).
- **Chamber and nozzle**: true-scale contour, dimension tables, shape inputs, CSV (contour, channels, stations) and DXF.
- **Cooling**: every channel input, heat-load case, silica layer, radiation, profiles along the engine, and a live drawing of the channel cross-section with ribs, liner, closeout and the printed roof angle. Moves with the station slider.
- **Injector**, **Feed budget** (waterfall from delivery pressure to the spare), **Structures** (yield safety factor, Melan and shakedown ratios, life; on-request three-fire check, a 2-D slice that cannot see the 3-D hot spot past the throat), **Stability** (chug gain against injector drop, acoustic modes).
- **Charts**, **Heatmaps** (whole engine, wall section at a station, 2-D gas flow with an indicative plume; the solve is kept while you switch quantity), **3-D wall** (hand-written WebGL; rotate and zoom), **CFD gallery**, **Report**.
- **Start-up and shutdown**, **Throttle map**, **Flight** (the vehicle starts from the placeholder example in `configs/flight_example.yaml`).
- **Optimise**: variables with ranges, objectives and limits from the optimiser's own lists, a method, live progress, the trade-off chart, the spread between heat-load cases beside every optimum, the limits the design sits on, infeasible designs with their reasons, and **Use this design**, which loads it into the current design as one undoable edit. The three saved studies in `runs/studies/` open with their run dates. **Sweep**: the standard sweeps with your own ranges.
- **Hand checks**, **Warnings**, **Station data**, **Verification**.
- **Wiki** (group Reference): this documentation, shown inside the app. See [Wiki](#wiki) below.
- **Test day**: **Set up fire** predicts one fire on the design as fixed hardware and lists every limit check with its source; **Envelope** draws the allowed (Pc, O/F) region and names the limit that binds in each cell, boiling in the jacket included; **Test plan** tabulates planned fires with sensor ranges, abort limits and go or stop rules; **After the fire** compares a measured fire (CSV or AEL HDF5 under `data/`) with the prediction and shows what it infers, each value labelled *inferred from* that fire, and predicts the next fire with them. **Cold flow** predicts the injector and jacket flows a cold-flow test should read. Each Test day page can use the design on screen, frozen, or a saved as-built hardware file from `configs/hardware/`. The nozzle extension and swap pages wait for their model.

## One state for the design

The header chip, the results strip, the Warnings list and the Structures page come from one list of checks (`designState()` in `js/shell.js`). Three states: a limit fails (red, with a sentence naming it); what was checked passes but named things are not shown ("Wall within limit. Life not shown. Hot face yields each fire; life decides"); everything passes. Thermal-stress yield below 1 is a caution: the hot face of a cooled chamber yields on each fire and the life check governs. Red comes only from a set limit, the pressure load (ribs) or a life check that says no. Thrust is shown delivered with its basis named; the design's sized-for ideal thrust is stated beside it. Wall temperatures are rounded to 10 K and sit beside the spread over the published heat loads, with the assumptions (silica layer, heat load, c* efficiency) and the result without the layer.

## Limits

Limits belong to the design. A design carries `limits_profile` (a named set kept by the server; `e5_project` holds E5's project limits and is named only by the `configs/e5_*.yaml` designs) and/or its own `limits` block; with neither, the only limit is the feed margin (pressure to spare at least 0) and every other number reads *no limit set*. The Designs page edits them per design.

## Wiki

The wiki is the mkdocs site built from `docs/` (`mkdocs.yml`). The server serves the built copy, read only, at `/wiki/`, and the **Wiki** page (group Reference) shows it inside the app shell with the wiki's own search, which works offline. Its page address is kept in the app's address as `#page=wiki&doc=models%2Fregen-cooling%2F`, so a link to a wiki page can be shared or bookmarked, and the browser's reload keeps the place. **Open in its own tab** opens the same page by itself.

Pages that name a model or method (Cooling, Performance, Nozzle, Injector, Structures, Stability, Start-up, Throttle, Flight, Optimise, Sweep, Report, Hand checks, Verification, Cold flow, Set up fire, Envelope and CFD gallery) carry a **Wiki: how this works** link beside the page title that opens the matching wiki page. The links are the table `WIKI_OF` in `js/p_wiki.js`.

**Build it:** `mkdocs build` in the project folder, with the docs environment (a Python environment of its own that holds mkdocs and the Material theme). The output goes to `site/`. Rebuild after editing a page.

**If it is missing or old:** with no `site/index.html`, `/wiki/` and the Wiki page say in plain words that the wiki has not been built and show the command. If any file under `docs/` (or `mkdocs.yml`) is newer than `site/index.html`, the Wiki page still opens the built copy but shows a banner naming the newest changed file and the same command. `GET /api/wiki/status` returns `built`, `stale`, `built_at`, `newest_doc` and `command`.

**Colours:** the wiki follows the app's colour scheme, light or dark, and the app's accent. The app writes the colours into the wiki page when it loads and when the scheme changes; the wiki's own light and dark switch is hidden inside the app.

**No internet:** the remote Google fonts are switched off (`theme.font: false` in `mkdocs.yml`), so the wiki uses the system font. Equations are drawn by a local copy of MathJax 3.2.2 (`docs/assets/mathjax/`, Apache-2.0, from the official npm package), so the whole wiki works offline.

**Safety:** only files under `site/` are served; `..`, encoded dots, backslashes and any path part that starts with a dot (macOS `._` files) are refused. A page that does not exist gets a short page with a link to the wiki home.

## Look

Two references: Apple's pro and system apps (system font, hairline separators between rows, toolbar, source-list sidebar, popup buttons, segmented controls, one accent used only for selection and the main action) and engineering workbenches (dense property rows with units and state, sortable tables, plot toolbars, status bar, message log). BristolSEDS colours stay as the identity but sparingly: a small red square by the name, the scheme palettes, red only for a failed limit.

All colours, sizes and fonts live in `bsep_sim/web/css/` and `bsep_sim/web/js/theme.js`; page code only passes custom properties for positions. Tokens at the top of `app.css`: type 13 px (12 px compact), rows 28 px, corners 5 to 6 px, `--line` hairline, `--line-strong` for control borders (3:1), `--sel` and `--sel-ink` for selection. Components, each defined once in `app.css`: toolbar (top bar, `.phead`), sidebar (`.nh` group, `.np` page, `.tn` tree row), inspector group (`.card` with `.ch`, flat, hairline top rule), property row (`.pr`, `.lrow`), segmented control (`.seg`), popup button (every `select`), table (`.tbl`), plot frame (`.card:has(.chart)`) with plot toolbar (`.ptb`), status bar (`.bar`, `.btab`), message list (`.msg`), banner (`.alert`, flat outline, no tint), disclosure for method detail (`details.more`). Nothing is a pill; badges and tags are outlined boxes.

Behaviour added with the look: every plot has a toolbar (cursor read-out, drag to zoom, Reset zoom, PNG, CSV; `ZOOM` in `core.js`); the main and inspector columns of two-column pages have a draggable gutter (arrow keys, Home resets) whose width is remembered per page (`boot.js`); tables with more than two rows sort by clicking or pressing Enter on a column header; each Sizing quantity has a popup for Fixed, Solve, Range, Target or Limit, and a right-click menu (copy value, clear mode, return to the value in the file, set as limit, show the hand calculation); the Model tree opens the page of the part it names. The wiki is restyled by `css/wiki.css` (also `docs/assets/wiki-workbench.css` for standalone builds). The colour menu has nine schemes (default: Studio, following the system); the choice, density and units are remembered in the browser. The heat ramp does not change with the scheme.

## Wording

`js/labels.js` holds the plain names and `plain()`, applied by a DOM observer to everything on the page: no raw identifier, underscore, symbol such as p_c, or literal NaN reaches a reader (file paths stay as quiet source text). `auditText()` in the page console lists any that slipped through; `tests/test_web.py` tests `plain()`.

## Files

`bsep_sim/web/index.html`; `css/app.css` (components and schemes, class list at the top), `css/charts.css`, `css/pages.css`; `js/core.js` (units, charts), `engine.js` (the data layer: socket, versions, undo, tasks), `fields.js` (schema-driven inputs), `shell.js` (navigation, KPIs, drawers), one `p_*.js` per group of pages. `js/p_wiki.js` is the Wiki page. The server side is `bsep_sim/server/wiki.py` and the routes in `server/app.py`. Tests: `tests/test_web.py`.

## The old interface

`bsep ui` (NiceGUI, port 8080) still works and is described in the git history of this file; it will be retired once this app has replaced it. The data preparation its Heatmaps tab used (wall section, whole-engine section, gas flow grid, 3-D paths, CFD gallery) has been copied into `bsep_sim/server/prep.py`, so the server no longer imports `bsep_sim.ui`.

## Second review changes (2026-12-17)

- **Nozzle page**: Swap draws thrust, Isp, chamber pressure, fuel pressure, separation and a chart against altitude; a result of another mode is never shown (Extend, Cut back and Swap each keep their own); an extension wall above the liner's melting is a red banner and a red wall tile.
- **Without the layer**: the number is redrawn when its task ends, starts itself on any page that shows it, times out at 90 seconds and offers **Try again**.
- **Print**: the Report page prints the built report (its own print stylesheet) from a hidden frame; Test plan prints its own sheet (`TestPlan.to_html`, returned by the plan task).
- **Test plan and Set up fire**: a jacket-outlet restrictor (flow area, mm²) or a held jacket-outlet pressure (absolute) per fire; a fire that fails because the fuel boils shows its reason as a full-width row with **Add a restrictor**, which asks the `restrictor` task for the largest orifice that keeps the fuel liquid when fitted (no margin, and checked from the full heat load down to half of it). Plan progress counts fires and heat loads; the march's station count is not used for it.
- **What would fix this**: a failing hot-wall limit or fuel pressure shows a panel on Sizing, Designs and the pages with the result strip. **Work out what would help** runs the `fixes` task: each input alone, a 10 % step and its range end, then the value that just reaches the limit, all as full cooling calculations (about a minute). **Try it** applies the value as one undoable edit; **Set up Optimise** opens the optimiser with the inputs and the failing quantity as objective.
- **New designs** start with a hot-wall limit: the end of the held strength data of the liner (`/api/liners`, with its source), written into the design's `limits`; change it under Limits of this design. Optimise starts as the trade between hot-wall temperature and Isp (NSGA-II) with the design's wall limit and the fuel pressure spare as limits, and says when the chosen design sits on the edge of a variable's range.
- **After the fire**: a list of past fires with readable names (team, date, run), the reduced test tables, and every file behind **Browse**; the matching saved hardware is suggested and a mismatch is explained in plain words. The hardware choice is a warning box on every page that uses it, with a one-click reset.
- **Compare, Sweep, Sizing**: thrust and Isp are shown on a named basis (with the nozzle divergence loss, delivered where losses are evaluated); the sized-for ideal thrust is its own row; the 1-D value with the c* efficiency is never called ideal CEA. The Sweep table starts with a few columns and **More columns**.
- **Plume** re-solves when the switch is pressed and is drawn to about 4.7 exit diameters, labelled indicative; the 3-D wall canvas is taller and fits the engine to the width.
- **Keyboard**: skip link, focus moves to the page heading after search navigates, the modifier shown is the platform's, headline names (peak wall, spare fuel pressure, ...) are searchable, an unknown `#page=` shows a message. Warning is amber and error is red in every scheme.

## Third pass (2026-12-17)

- **Delete a saved design**: the Delete button on the Designs page opens a confirm sheet naming the design; the file moves to `designs/.trash/` (never erased) and an **Undo** on the page restores it (`DELETE /api/designs/{name}`, `POST /api/designs-trash/restore`). Example engines cannot be deleted. Duplicate and rename now also set the name inside the file, and the list shows the file name.
- **After the fire**: **Choose a file from this computer** sends a `.csv`, `.h5` or `.hdf5` file to the local server only (`POST /api/upload`, stored under `data/uploads/`, never overwritten). The matching saved hardware is picked from the file name or, for AEL files, from the file's own summary. The channels of an AEL file are listed (`ael_channels` task) and each instrument is mapped with a popup; a missing required channel gives a mapping step. Use the hardware file that matches the engine, for example `configs/hardware/e5_60bar_65split.hardware.yaml`.
- **Nozzle cut-back** starts from 80 % of the current area ratio. Help text that only explains a label sits behind an **i** button; limits, assumptions, unvalidated and withdrawn notes stay in words.
- **Heatmaps and the 3-D wall** have zoom, pan (Shift+drag in 3-D), Fit or Reset and PNG export next to the chart-style tools.
- **Print**: the Report page and the test plan print from their own documents; both were checked with print-media emulation and a PDF export (no print dialog).
