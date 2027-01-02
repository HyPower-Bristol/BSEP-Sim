---
facts:
  Gives: SI time series, the steady window, event times and reduced results from a text file or a workbook of any data logger
  features: [R04, R10, R11, W28]
  Known error: The means of a made-up record come back to rounding. No file of a real logger other than the AEL stands is held
  Not covered: The errors of the instruments. They are not in a data file
  Used in: "Test data in Test mode, `bsep testdata`"
  Code: "`bsep_sim/data/daq.py`, `bsep_sim/data/export.py`, tests in `tests/test_data_daq.py`"
no_source: "the page describes a file format"
---
# Test data from any logger

A text file or an Excel workbook of any data logger, read through a channel map: SI time series, the steady window, event times, reduced results and an export that says where they came from. The `.h5` files of the AEL stands are read the same way: each channel is a column with its own unit, and all are put on the clock of the chamber pressure.

Code in `bsep_sim`: `data/daq.py` (map, reading, window, events, results), `data/sheet.py` (workbooks), `data/overlay.py` (the prediction over the record), `data/export.py` (CSV and workbook), `data/example_log.py` (the made-up record), CLI `bsep testdata`, server tasks in `server/testdata_tasks.py`, page T9 Test data in Test mode.

```bash
bsep testdata fire.csv --propose map.yaml          # describe the file and propose a map, then check it
bsep testdata fire.csv --map map.yaml --p-amb 1.002 --throat-mm 25.21 --mark "2.6:start command"
bsep testdata fire.csv --map map.yaml --p-amb 1.002 --window 4.0 7.0 --compare configs/demo_3kN_40bar.yaml
```

The second form writes `results.csv`, `results.xlsx` and the map that was used. `--series` adds every sample in SI units.

<a id="map"></a>
## Channel map

```yaml
name: our logger
time: Time
time_unit: ms            # s, ms, us, min, or clock for a date or time of day. Without a time column give rate
delimiter: ";"
header: 3                # line of the headers, from 1
first: 5                 # first line of data
tare_window: [0.5, 2.5]
channels:
  pc: {column: PT-01 chamber, unit: bar(g)}
  mdot_fuel: {column: FM-IPA flow, unit: L/min, density: 785}
  thrust: {column: LC-01 thrust, unit: kN, tare: true}
thermocouples:
  wall 1: {column: TC-05, unit: degC, x: 0.0}
other:
  valve current: {column: Valve, unit: A}
```

| | |
|---|---|
| Workbook | `sheet` names the sheet of an `.xlsx` file. Its rows are the lines, and `delimiter` and `decimal` are not used. A damaged or locked workbook is refused, and so is a table of more than 20 million cells |
| Value | (raw × `scale` + `offset`) in `unit`, then to SI. `scale` and `offset` are for a channel logged in volts or counts |
| Pressure units | bar, mbar, kPa, MPa, Pa, psi, each as (g) or (a). A pressure that does not say gauge or absolute is refused |
| Gauge pressure | needs the ambient pressure of the day. None is assumed |
| Volume flow | L/s, L/min, m3/h or US gal/min, with the density of the liquid at the meter |
| `tare` | takes off the mean over `tare_window`, a time before the fire. For a pressure it takes off the gauge reading |
| Thermocouple | `x` is its position from the throat in m, negative towards the injector. `coolant: true` says that its tip is in the coolant and not in the wall |
| Decimal comma | `decimal: ","` |

The proposed map goes by the headers only, and for an AEL file by the usual channels of its stand. Nothing is guessed when the file is read.

| In the file | What happens |
|---|---|
| Text or empty cells in a number column | left blank and counted |
| Uneven sample times | put on an even grid by straight lines, and said |
| A gap of more than 5 samples | stays blank, never bridged |
| Rows with the same time stamp | averaged, so every row counts. The note says how many rows gave how many values |
| A time stamp that stretches the record to more than 10 steps per sample | refused, with its row in the file |
| Time that runs backwards | refused, with the place |
| A long file | read in pieces, and only the columns of the map. A file of 97 MB with a million rows needs 0.46 GB |
| A channel that goes below absolute zero | NOT CHECKED: the unit, scale or offset is wrong |

<a id="window"></a>
## Steady window and events

The window is the longest stretch in which the 0.25 s moving means of chamber pressure, both flows and thrust stay within 3 % of their running mean, the rule used for the AEL files. It needs at least 0.5 s. A window can also be typed or dragged on a trace, and the results say which it was. A quantity that drifts by more than 3 % across the window reads NOT CHECKED.

Events: your own markers, and those the chamber pressure shows.

| Event | Rule |
|---|---|
| Ignition | first sample above 10 % of the pressure rise |
| 90 % | first sample above 90 % |
| Shutdown | after the last sample above half the rise |

The shares are conventions of this code. The rise is from the 5th percentile of the record to the highest moving mean.

On the page, dragging across a trace zooms in. The traces show the least and greatest value of each stretch, so a spike is not lost when a long record is drawn. A map keeps its markers.

<a id="results"></a>
## Results

Means over the window of every channel, and from the samples:

| Result | From |
|---|---|
| Total flow, O/F | ṁ_ox + ṁ_f, ṁ_ox / ṁ_f |
| c* | p_c A_t / ṁ, with the measured throat diameter |
| Isp | F / (ṁ g₀), at the ambient pressure of the day |
| Thrust coefficient | F / (p_c A_t) |

Without a measured throat diameter c* and the thrust coefficient are left out. Without a tare the thrust reads NOT CHECKED.

The ± is the 95 % scatter of the mean, from the standard deviation about a straight line and the number of independent samples in the record. It says how steady the record is. The errors of the instruments are not in a data file and are not in the ±: see [expected readings](stand.md#readings).

Compare with the prediction needs the ambient pressure, because the predicted thrust depends on it. It sends the file, its map and the window to After the fire, which gives the residuals and the inferred values ([test day](test-day.md)).

Thermocouples in the wall can be turned into a heat flux, and the burn can be filtered for flows and c\* efficiency: see [heat flux from wall thermocouples](inverse-heat-flux.md).

What a camera saw can be added as markers: see [camera clip](camera-clip.md).

A position along the wall (`x`) in the map means a thermocouple on the cold face of the liner: After the fire compares it with that temperature. Leave it out for one inside the wall.

<a id="overlay"></a>
## Prediction over the record

The same fire is predicted and drawn over the traces, dashed. In the app: the card Prediction over the record. On the command line:

```bash
bsep testdata fire.csv --map map.yaml --p-amb 1.002 --compare my_engine.hardware.yaml --overlay
```

This writes `overlay.csv` with measured and predicted side by side at every sample, and `overlay.png`.

There are three ways to predict it. The page starts with the first.

| From | What it does |
|---|---|
| The flows, moment by moment (`--follow flows`) | 24 to 30 moments from ignition to shutdown, closer together where the flows change. Each takes the two flows and the temperatures measured then and gives chamber pressure, thrust and the pressures before the injector and at the stand |
| The delivery pressures, moment by moment (`--follow pressures`) | the same from the two measured delivery pressures, so the flows are predicted too |
| The steady means and planned valve times | one steady point and the [transient](transient-regen.md) with the usual times of the valves, see below |

Moment by moment, each moment is a settled engine, because the gas answers in milliseconds. The metal does not, so coolant and wall temperatures come from the transient of the jacket on the same course of flows. A thermocouple in the map is compared at its position: a coolant thermocouple (`coolant: true`) with the coolant there, a wall thermocouple with the outer wall of the jacket. When the engine lights, and how the chamber and the injector fill, are not predicted: the ignition is taken from the record. Moments below 10 % of the steady flow, or outside the range of the models, stay empty and are named. Farthest apart is then counted from ignition to shutdown. UNVALIDATED.

The third way:

| Part | What it takes |
|---|---|
| Given to the prediction | the measured flows, temperatures and ambient pressure, and the burn time of the record |
| Steady values | [fixed hardware](test-day.md), with the design's own c\* efficiency and heat load. As an option with those found from this fire, which then no longer test it |
| Start-up and shutdown | the [transient](transient-regen.md) of the frozen jacket, with the usual times of the valves |
| Clock | both are set together where the chamber pressure has made 10 % of its rise |
| Delivery pressures | the steady value over the burn. Their course in time is not predicted |

The table gives the miss of each mean and how far the predicted trace and a moving mean of the record are apart at most within the window. It also gives the time from 10 to 90 % of the pressure rise in both. The start-up is UNVALIDATED.

`tests/test_data_overlay.py` writes a record from a predicted fire, starts it at another time and makes one channel 5 % too high. The clock, the 5 % and no other miss come back. It also writes a stand file of a fire that is throttled down half way and follows it from the flows and from the pressures.

<a id="export"></a>
## Export

The CSV holds the source in lines that start with `#`, then one table. The workbook holds the same on five sheets: Results, Provenance, Channel map, Events, Notes. The file of every sample carries the same lines as the CSV. All three name

- the file, without its folder, its SHA-256, size and rows,
- the channel map, complete, with the time column and its unit, the separator, the decimal mark, the first line of data and the time for the tare,
- what was tared off,
- the ambient pressure, the throat diameter, the window and how it was chosen,
- the version and revision of the code and the time of writing (UTC).

That is enough to work the result out again: `channel_map_json` is the map that `--map` takes. A test does so from each of the three.

Text that a spreadsheet would run as a formula is written as text, also in the lines that start with `#` and in column names that hold a comma, semicolon, tab or bar.

## Verification

`tests/test_data_sheet.py` reads a workbook written by LibreOffice: numbers, the saved result of a formula, an empty row, dates through midnight and times of day. A sheet and the same table as text give the same series. A formula saved without a result stays blank and is reported. Old `.xls` files are refused.

`tests/test_data_daq.py`, on a made-up file with known values:

| Check | Agreement |
|---|---|
| Steady means against the values the file was made from | within the 95 % scatter, and 0.1 % |
| Every pressure, flow, force and temperature unit | by hand from its definition |
| c*, Isp and thrust coefficient | from the window means, 0.1 % |
| Ignition and shutdown times | from the shape of the made-up rise and fall, 5 ms |
| SHA-256, the CSV and the workbook | read back |
| Same file through the After the fire reduction | same means, 1e-9 |

No file of a real logger other than the AEL stands is held, so the reader is tried on made-up files only.
