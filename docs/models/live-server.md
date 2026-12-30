---
no_source: "the page describes an interface"
facts:
  Gives: The connection that the app uses, for programs of your own
  features: [X25]
  Command line: "`bsep serve`"
  Code: "`bsep_sim/server/`, tests in `tests/test_server.py`"
moved:
  websocket: [websocket-ws127001portws]
  rest: [rest-json-in-json-out-body-the-same-keys-as-a-socket-patch-always-with-config-or-preset]
  start-the-server: [run]
---
# Calculation server

`bsep serve` runs the app and a server behind it. Your own program can use the same server to run designs and get results as they are ready.

## Start the server

```bash
bsep serve --port 8765 --workers 2
```

It answers only on this computer, at `127.0.0.1`. The page `/dev` sends test requests, and `/api/docs` lists every address with its fields. Files are read and written only in the folders `designs`, `runs` and `data`.

<a id="what-is-computed-in-tiers"></a>
## Results in steps

| Step | What comes back | Typical time |
|---|---|---|
| `tier1` | performance, throat, contour, channel sizes and the feed budget without the jacket | tens of ms |
| `tier2` | cooling march, limits and flags. A quick version with 40 stations comes first | 0.5 to 3 s |
| `hand` | hand calculations beside the results | 0.4 s more |
| `losses` | losses of specific impulse, if the design asks for them | about 3 s more |
| `task` | a study, field or report, only when asked for | depends on the task |

A step is calculated again only if an input it depends on has changed.

## WebSocket

Connect to `ws://127.0.0.1:8765/ws`. Messages are JSON text.

```json
{"type": "patch", "v": 1, "preset": "demo_3kN_40bar", "patch": {"operating.of": 1.3}}
{"type": "run", "v": 1, "task": "wall2d", "params": {"x_mm": [0, -100]}}
{"type": "cancel"}
{"type": "cancel", "task": "optimise"}
```

| Field of `patch` | Meaning |
|---|---|
| `v` | your own counter, which must not go down. Every answer carries the value it belongs to |
| `config`, `preset` or `design` | the design to start from. Needed once |
| `patch` | inputs to change, by their path in the design file |
| `merge` | blocks to add |
| `states` | which quantities are fixed and which are worked out, see below |
| `options` | `stations`, `preview`, `hand_checks`, `limits`, and `table: false` for exact fuel properties |

The server keeps the last design of each connection. A new `patch` stops the steps of the last one. Tasks started with `run` go on until they end or until you send `cancel`.

| Answer | Meaning |
|---|---|
| `validation` | an input is wrong. `errors` gives the path and the reason |
| `progress` | how far the running step is |
| `tier1`, `tier2`, `hand`, `losses`, `task` | results |
| `stale`, `cancelled`, `pong` | an older `v` was ignored, a `cancel` was done, the answer to `ping` |
| `error` | the calculation could not finish. `code` is `invalid_input`, `states`, `model`, `not_available` or `server` |

Show an answer only if its `v` is the last one you sent.

<a id="quantity-states"></a>
### Fixed and solved quantities

An engine is set by four quantities. You can fix any four of thrust, throat diameter, chamber pressure, mixture ratio, total flow, area ratio and exit pressure that do not depend on each other, and the rest are worked out.

```json
{"states": {"thrust": {"state": "fixed", "value": 2000}, "d_t": {"state": "solve"}}}
```

The states are `fixed`, `solve`, `target`, `limit` and `range`. Too many or too few fixed values give an error that names the quantities to free or to fix.

## Hot-wall limit

The limit belongs to a material. The limit of the design applies when it is stricter than the one held for the liner. Otherwise the held one applies (`T_wg_limit` in the material registry) and the result says so.

The three-fire check (`three_fires`) needs a script, `three_fires.py`, that is not in the public repository. Without it the task answers `not_available` with the reason, the `hello` message lists it under `unavailable`, and both apps show "Not checked" in place of the run button.

| Held for the liner | `limits.T_wg_max` of the design | Limit used |
|---|---|---|
| Yes | at or below the held one | the design's own |
| Yes | above it | the held one, with a note |
| Yes | none typed, or `null` | the held one |
| No | given for this material | the design's own |
| No | given for another material | none. The flags read NOT CHECKED |

`limits.T_wg_max.material` names the material, and the app writes it when you type a limit. Without it the material named in `source` counts, else IN718, the default liner.

The cooling page, the studies, the fixes task and the operating map use this value. A limit in a request follows the same rule for a cooled design. A study or fixes run that works to a higher limit than the one held returns `wall_note`.

## REST

Send the same fields as in a `patch`, always with `config` or `preset`.

| Address | Purpose |
|---|---|
| `POST /api/tier1`, `/api/tier2`, `/api/arrays` | results of one step |
| `POST /api/task/{name}` | run a task. `GET /api/tasks` lists them |
| `POST /api/validate`, `/api/resolve` | check inputs, solve the states |
| `POST /api/sweeps/{name}`, `/api/ranges` | vary inputs |
| `POST /api/export/{csv,yaml,dxf,zip,report}` | files |
| `GET /api/schema` | every input with its unit, default and limits |
| `GET /api/presets`, `/api/designs` | saved designs. `PUT /api/designs/{name}` saves one |
| `GET /api/verify` | the [verification registry](../verification/registry.md) |
| `GET /wiki/` | this manual, if it has been built |

A wrong input gives status 422 with the field and the reason. Values that are not a number are sent as `null`.

<a id="station-convergence"></a>
### Are there enough stations?

`POST /api/convergence` runs the march with your number of stations and with twice as many. It reports the change of the peak wall temperature and of the pressure drop, and whether they stay within 1 K and 0.5 %.

<a id="mesh-check"></a>
### Does the number settle on a finer mesh?

The app's "Check the mesh" button runs the task `mesh_check` (`bsep_sim/server/meshcheck.py`): the cooling run at half, one and two times the station count, the FE wall cell on three meshes, or the 3-D sector on three meshes. Each value is judged with the grid convergence index of Celik, Ghia, Roache, Freitas, Coleman and Raad, J. Fluids Eng. 130 (2008) 078001. The peak wall temperature of the march is the top of the parabola through the highest station and its neighbours: the highest station alone misses the top by up to half a spacing, so it did not converge in order (demo engine: 1,162.9, 1,163.5 and 1,164.0 K on 60, 120 and 240 stations, against 1,163.6, 1,164.0 and 1,164.1 K between stations). The sector's stresses are read at the same place along the wall on every mesh. It settles when the error band of the finest mesh is within 1 K, 0.5 % of a pressure drop or 2 % of a stress. Growth of the change, a value that goes up and down, or an observed order outside 0.5 to 4 is never a pass. These limits are choices. The check says nothing about whether the model is right. The CFD runs are not covered: their mesh pairs are in `docs/verification/`.

<a id="limits-and-defaults-that-are-not-model-results"></a>
## Default limits

The limits on wall temperature and on printed sizes are settings, and no model predicts them. They are in `DEFAULT_LIMITS` in `bsep_sim/server/compute.py`, each with its source. Send your own in `options.limits`.

## Code

| Module | What it does |
|---|---|
| `bsep_sim/server/app.py`, `bsep_sim/server/compute.py` | the server and the first two steps |
| `bsep_sim/server/quantities.py` | states of the design quantities |
| `bsep_sim/server/prep.py` | wall section, flow grid and wall paths for the views |
| `bsep_sim/server/feed_tasks.py`, `bsep_sim/server/igniter_tasks.py`, `bsep_sim/server/st_vehicle.py` | tasks of the Feed, Igniter and Vehicle stages |
| `bsep_sim/server/stand_tasks.py` | tasks of the test stand |
| `bsep_sim/server/cad_tasks.py` | printable parts |
| `bsep_sim/server/cae_studies.py` | tasks of the Studies tab |
| `bsep_sim/server/cfd_jobs.py`, `bsep_sim/server/cfd_tasks.py` | OpenFOAM jobs, and the fast flow and sector solvers |
| `bsep_sim/server/wiki.py` | this manual |

<a id="not-wired-yet"></a>
<a id="the-wiki"></a>
<a id="added-for-the-browser-app"></a>
A request may hold up to 1 MB, and an upload up to 600 MB. States other than `fixed` and `limit` work only for the quantities named above.
