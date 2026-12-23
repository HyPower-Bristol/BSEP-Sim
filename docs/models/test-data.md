---
facts:
  Gives: SI time series, the steady window, event times and reduced results from a text file of any data logger
  features: [R04, R10, R11]
  Known error: The means of a made-up record come back to rounding. No file of a real logger other than the AEL stands is held
  Not covered: The errors of the instruments. They are not in a data file
  Used in: "Test data in Test mode, `bsep testdata`"
  Code: "`bsep_sim/data/daq.py`, `bsep_sim/data/export.py`, tests in `tests/test_data_daq.py`"
no_source: "the page describes a file format"
---
# Test data from any logger

A text file of any data logger, read through a channel map: SI time series, the steady window, event times, reduced results and an export that says where they came from. The files of the AEL stands have their own reader, see [test day](test-day.md).

Code in `bsep_sim`: `data/daq.py` (map, reading, window, events, results), `data/export.py` (CSV and workbook), `data/example_log.py` (the made-up record), CLI `bsep testdata`, server tasks in `server/testdata_tasks.py`, page T9 Test data in Test mode.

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
| Value | (raw × `scale` + `offset`) in `unit`, then to SI. `scale` and `offset` are for a channel logged in volts or counts |
| Pressure units | bar, mbar, kPa, MPa, Pa, psi, each as (g) or (a). A pressure that does not say gauge or absolute is refused |
| Gauge pressure | needs the ambient pressure of the day. None is assumed |
| Volume flow | L/s, L/min, m3/h or US gal/min, with the density of the liquid at the meter |
| `tare` | takes off the mean over `tare_window`, a time before the fire. For a pressure it takes off the gauge reading |
| Decimal comma | `decimal: ","` |

The proposed map goes by the headers only. Nothing is guessed when the file is read.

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
