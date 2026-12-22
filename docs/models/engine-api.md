# Engine API, CLI and UI

!!! note "Status, 2026-12-17"
    The main interface is now the plain-JavaScript browser app served by `bsep serve` ([guide](../ui.md), [live server](live-server.md)), which also shows this wiki. The NiceGUI interface described under "UI" below (`bsep ui`) is the old one and is kept until the app has replaced it.

One schema, one analysis chain, three front ends. The CLI and the UI call exactly the same `analyze()` as a script does.

| Layer | Code |
|---|---|
| Config schema (pydantic, SI units, `extra="forbid"`) | `bsep_sim/engine/config.py` |
| Analysis chain | `bsep_sim/engine/analysis.py` |
| Run folder I/O | `bsep_sim/engine/io.py` |
| CLI | `bsep_sim/cli.py` (`check`, `run`, `report`, `transient`, `shutdown`, `band`, `injector`, `coldflow`, `orifice`, `feed`, `cad`, `cfd`, `mass`, `tc`, `datasheet`, `sensitivity`, `preset`, `handcalc`, `throttle`, `export`, `sweep`, `optimise`, `trade`, `fire`, `envelope`, `compare-fire`, `plan`, `extension`, `verify`, `schema`, `migrate`, `app`, `serve`, `ui`; `bsep --help` lists them) |
| Live server and browser app | `bsep_sim/server/`, `bsep_sim/web/` ([browser app guide](../ui.md)) |
| Design report | `bsep_sim/report/` ([design report](design-report.md)) |
| Residual band | `bsep_sim/engine/band.py` |
| Injector sizing | `bsep_sim/injector/design.py` |
| Old browser UI (NiceGUI) | `bsep_sim/ui/app.py` |
| Schema-driven form | `bsep_sim/ui/form.py` |
| Vehicle schema and builder | `bsep_sim/flight/config.py` |
| Example configs | `configs/example_1kN_50bar.yaml` (every block), `configs/e4_like.yaml`, `configs/flight_example.yaml` |

## Use

```bash
bsep check configs/example_1kN_50bar.yaml
bsep run configs/e4_like.yaml -o runs/e4_like
bsep report configs/demo_3kN_40bar.yaml        # full design report, see design-report.md
```

The last two end with exit code 3, solved with a failed check: the hot wall and the burnout margin of `e4_like`, and the
coolant that boils after shutdown in the demo ([exit codes](design-report.md#exit-codes)).

Install and the full command list are in the repository `README.md`. Config errors print one line per field and exit
2; a model that cannot solve prints its own message and exits 1 (`--debug` for the traceback).

```bash
bsep ui --port 8080
```

```python
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze
res = analyze(io.load("configs/e4_like.yaml"))
res.summary, res.flags, res.circuits
```

If the console script is not installed, use `python -m bsep_sim.cli`.

## UI

The forms are generated from the pydantic JSON schema, so every config field, enum, default and description appears without separate UI code. Configs loaded from a preset or YAML are passed through the schema first, which fills in defaults. The UI does no physics: it calls `analyze()` and `flight.config.fly()` in a worker process.

- **Engine.**
    - Every block is editable: the optional cooling, feed, structures and film blocks switch on and off, and any number of coolant circuits can be added or removed.
    - Presets are any valid YAML in `configs/`. YAML can be loaded and saved.
    - Outputs: KPI cards, with values past a limit in red; flags sorted by severity (red = constraint violated or no data, amber = UNVALIDATED, extrapolated or not modelled); plots of contour, temperatures (with the 1033 K IN718 data limit), heat flux with coolant pressure, and yield SF with LCF life; and the full summary table.
    - "Save run" writes the same run folder as `bsep run`.
- **Sweep.** Varies any numeric input of the current engine config over a range, with each point a full `analyze()`, and plots any summary output against it. Failed points show as red dotted lines with the model's own error message. Results export as CSV.
- **Report.** Builds the [design report](design-report.md) of the Engine-tab config (the same as `bsep report`) and shows it in place, with links to the Markdown and the data folder.
- **Study results.** Scatter plots and a table for any study CSV file.
- **Flight.** A `FlightConfig` form, "take engine from last engine run" (thrust, ṁ, O/F, exit area), then a trajectory to apogee with KPIs (apogee, max Mach, max q, rail exit speed, static margin) and plots. The flight models' validity flags are shown; liquid-vehicle flight is UNVALIDATED (no held apogee data).

## Chain and bookkeeping

`analyze()` adds no physics of its own. Each step calls a verified component model; the only arithmetic it does itself is listed here.

1. **CEA** (`thermochem.cea.performance`) at Pc, O/F, ε, p_amb and fuel_T.
2. **Delivered values.**
    - c* = η_c* · c*_ideal.
    - Isp_sl = c* · Cf_amb / g₀, where Cf_amb is CEA's 1-D ambient value. It includes no divergence, boundary-layer or separation loss.
    - ṁ = F / (Isp_sl g₀).
    - A_t = ṁ c* / Pc.
    - Alternatively, give r_t and get the thrust.
3. **Contour** (`geometry.contour.build`), with the cylinder length set to hit L*.
4. **Nozzle check** (`nozzle.performance.sea_level_performance`).
    - Separation uses the Schmucker criterion, as adopted in [nozzle separation](nozzle-separation.md). The engine summary reports p_e/p_sep.
    - Throat Cd is the inviscid corrected toroidal series, with its band status ([discharge](nozzle-discharge.md)).
5. **Coolant circuits** (`heat.regen.march`). Each entry of `cooling` is one circuit over a span `x_from`..`x_to`, with one of two layouts:
    - `single`: one pass in `direction`.
    - `up_and_back`: two interleaved legs of n/2 channels each over the same span. The second leg starts from the first leg's outlet state. Each leg heats its own strip of wall (`Channels.n_circ = n`). Two things are not modelled and are flagged: circumferential conduction between neighbouring channels, and the turn-manifold loss.

    Several circuits can cover different spans with different coolants (dual-coolant layouts).
    - **Bartz driving temperature:** T0 = Tc,ideal η_c*². This is SP-125 p. 102 design practice; it is stated there at η 0.975 and is flagged below 0.95.
    - **Inlet pressure:** with `p_in: null`, the inlet pressure is solved so that the jacket outlet equals Pc(1 + ΔP_inj/Pc).
5b. **Fuel film** (`film`, optional; [film cooling](heat-film.md)). `operating.of` stays the overall O/F, and the core burns at of/(1 − fraction).
    - Bartz runs on the core-O/F gas and is wrapped by `FilmCooledGas`.
    - Delivered c* and Isp use the two-stream-tube penalty (unmixed film: the upper bound on the loss) multiplied by the input η_c*.
    - A gas film needs the equivalent slot height and injection velocity; no defaults are assumed.
    - Every film result is flagged UNVALIDATED. The held-out CR-171714 validation does not support the credit: the model predicted the wrong sign on the platelet tests and over-predicted the benefit on the EDM tests.
6. **Feed budget** (`feed`). For each propellant:
    - The required interface pressure is the jacket inlet (if cooled) or Pc(1 + ΔP_inj/Pc), plus engine line losses.
    - Line losses are inputs with default 0. The reported margin is what remains for them.
    - Flow limits are checked against the stand values.
7. **Screens** (flags only; no numbers are altered):
    - IN718 conductivity range.
    - IPA subcritical boiling and CHF ([boiling](heat-boiling.md)).
    - IPA region IV.
    - IPA property-range flags.
    - LOx region IV and the open LOx/IN718 wall-temperature limit.
8. **Structures** (`structures.station.assess_stations`) on every leg.
    - Gas static pressure is 1-D isentropic at the CEA chamber γ.
    - The run reports min yield SF, min life and the shakedown ratio.
    - Required SF and cycles are user inputs: no standard's value is assumed.
    - A wall temperature outside the material tables is reported as "no allowable data". The design is then outside the tables, and there is no margin to report.

Every run writes `summary.json`, `flags.txt`, `contour.csv`, `stations.csv` and `manifest.json`. The manifest holds the config, Python version, git revision and UTC time.

## Tests

`tests/test_engine_api.py` covers:
- schema rejection;
- sizing bookkeeping against CEA to 1e-12;
- the thrust and r_t routes agreeing;
- the CLI run folder;
- the up-and-back auto-inlet and budget;
- the film block (schema rejection, of_core, penalty and wall-temperature direction).

`tests/test_product.py` covers config errors, every new CLI command, result pickling across worker processes, the gas scale, the residual band against the held files, the injector resize, start-up stress, the shutdown hold and the report (slow tests marked `slow`).

`tests/test_ui.py` covers the form helpers (parse/format round trip, `$ref`/Optional/list schema resolution), preset validation and default filling, sweep parameter paths, error trimming and flight mass bookkeeping.
