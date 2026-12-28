---
no_source: "the page describes settings. The theory pages it names have the sources"
facts:
  Gives: Settings for the start, the shutdown and the ring manifolds
  features: [H10, H11, H08]
  Command line: "`bsep transient`, `bsep shutdown`, `bsep run`"
  Theory: "[Start-up and shutdown](transient-regen.md), [Flow between channels](../verification/manifold-distribution.md)"
  Code: "`bsep_sim/engine/config.py`, `bsep_sim/engine/profile.py`"
---
# Transient and manifold settings

Two optional blocks of a design control the start sequence and the flow into the cooling channels.

<a id="config-blocks"></a>
## Start and shutdown

```yaml
transient:
  profile: ramp
  ox_lead: 0.5           # s
  pc_ramp: 0.25
  burn: 5.0
  shutdown_ramp: 0.1
  fuel_lag: 1.0
  p_hold: 101325.0       # Pa
```

| Field | Default | Meaning |
|---|---|---|
| `profile` | `ramp` | `ramp` for a made-up start, `table` for your own, `ael` for a recorded file of the AEL test stand |
| `ox_lead` | 0.5 s | time by which the LOx flow leads |
| `pc_ramp` | 0.25 s | time for the chamber pressure and the flows to rise |
| `burn` | 5.0 s | end of the fire |
| `shutdown_ramp` | 0.1 s | time for the pressure and the flows to fall |
| `fuel_lag` | 0 s | time the fuel keeps flowing after the chamber pressure has halved |
| `p_hold` | 1 atm | lowest pressure at the jacket outlet. The calculation does not say what holds it |
| `t_after` | not set | time calculated after the end of the fire. Not set, the run goes on [until the coolant cannot get hotter](transient-regen.md#shutdown-window), from 6 to 60 s. Above 60 s it is cut to 60 s |
| `closeout_thickness` | from `structures` | needed, because the closeout stores heat |
| `n_stations`, `n_liner` | 40, 5 | stations along the engine, [closer together near the throat](transient-regen.md#stations), and rings through the liner |
| `re_turb` | 10,000 | Reynolds number above which the flow is fully turbulent |

Time zero is when the chamber pressure starts to rise.

<a id="user-drawn-profile-profile-table"></a>
### Your own sequence

Draw the sequence in the app, or give a CSV file.

```bash
bsep transient configs/demo_3kN_40bar.yaml --profile my_start.csv
```

| Column | Meaning |
|---|---|
| `t` | time in s, always rising |
| `pc`, `fuel`, `ox` | share of the design value |
| `pc_bar`, `fuel_kg_s`, `ox_kg_s` | the same as measured values |

Give the chamber pressure, the flows or both. A missing column is filled in from the others at the design mixture ratio, and the result says so. The pressure has to reach 90 % of the design value.

<a id="recorded-profile"></a>
### A recorded fire

The start-up and shutdown of a fire can drive the transient. The record is a file of an AEL stand with the channels named, or the file of any logger with its [channel map](test-data.md).

```bash
bsep transient configs/demo_3kN_40bar.yaml --recorded fire.h5 --channels pc=PT01,fuel=FM02,ox=FM01 --p-amb 1.013
bsep transient configs/demo_3kN_40bar.yaml --recorded fire.csv --map map.yaml --p-amb 1.013
```

In the app, set Case to Start-up or Shutdown, choose the profile Recorded and pick the file. In Test mode the same choice is on Predict fire, and the Test data page hands its file over with one button.

| Step | How |
|---|---|
| Steady window | found as on the Test data page, or given with `--window` |
| Share | each quantity over its own mean in that window, with the chamber pressure absolute |
| Time zero | the chamber pressure has made 10 % of its rise |
| Length | from 1 s before ignition to 4 s after shutdown, as far as the record goes |
| Grid | 5 ms, with a moving mean of 5 ms for faster channels |

The code is in `bsep_sim/data/recorded.py`. The record gives the shape. The level is that of this engine, so a start at another pressure is assumed to look the same. A missing flow follows the chamber pressure, and the result says so. `tests/test_data_recorded.py` gets the made-up rise back within 1 % and agrees with the older reader of stand files.

## Ring manifolds

```yaml
cooling:
- manifold:
    inlet_area: 8.0e-5       # m2
    outlet_area: 8.0e-5
    ports_in: 1
    ports_out: 1
```

| Field | Default | Meaning |
|---|---|---|
| `inlet_area`, `outlet_area` | | flow area of each ring |
| `inlet_dh`, `outlet_dh` | square section | hydraulic diameter |
| `ports_in`, `ports_out` | 1 | connections, spread evenly |
| `port_offset_deg` | 0 | angle from the first port to the first channel |
| `K_in`, `K_out` | 0.5, 1.0 | loss at the entry and exit of each channel |
| `roughness` | 0 | sand-grain height of the rings |
| `gammas` | 0 and 1 | how much of its speed along the ring the side flow keeps. Both limits are run |

<a id="outputs"></a>
## Results

| Name | Meaning |
|---|---|
| `t_Twg95_s`, `t_Tout95_s` | time to 95 % of the rise of hot wall and coolant outlet |
| `Twg_peak_K`, `Twg_steady_K`, `Twg_overshoot_K` | highest and steady hot wall, and the difference |
| `bulk_boiling_t_s` | time at which the coolant boils. Empty if it does not |
| `superheat_time_s` | time for which the channel wall is above the boiling point |
| `post_cutoff_Twc_max_K`, `post_cutoff_Tb_max_K` | highest channel wall and coolant temperature after the fire |
| `closeout_mismatch_peak_K` | largest difference between liner and closeout |
| `manifold_min_over_mean`, `manifold_max_over_mean` | least and most flow in a channel over the mean |
| `manifold_dp_entry_exit_bar` | pressure lost in the rings and at the channel ends |
| `manifold_dp_ports_bar` | total pressure before the inlet ports less the static pressure at the outlet ports, beyond the drop of the channel itself. This is added to the fuel pressure needed |
| `manifold_dT_wg_K` | how much hotter the channel with the least flow gets |

In Python, `analysis.transient(result)` returns the same names in `summary`. `boiling_check` says whether the coolant boils, with [the window that was run](transient-regen.md#shutdown-window).

```python
from bsep_sim.engine import analysis, io

res = analysis.analyze(io.load("configs/demo_3kN_40bar.yaml"))
run = analysis.transient(res)
run.summary["Twg_peak_K"], run.flags
```

<a id="stated-limits"></a>
## Limits

- IPA in one pass through the jacket, and no fuel film.
- Liners of IN718 and CuCrZr. The heat capacity of copper stands in for CuCrZr and the run says so.
- An uneven flow between channels is not carried into the transient.
