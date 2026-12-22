# Live calculation server

!!! note "Status, 2026-12-17"
    Server wording passes through `bsep_sim/plain.py` (also used by the design report): the text fields of every reply (`flags`, `notes`, `message`, `source`, `reason` and similar) have code names, underscores and capitals for emphasis replaced by plain words, while a design's own `config` text is never changed.

`bsep_sim/server/` computes everything from the inputs sent with each request. Nothing is looked up from earlier runs. It
serves the new front end over a WebSocket and plain REST, on 127.0.0.1 only.

## Run

```
bsep serve [--port 8765] [--workers 2]
```

Test page: `http://127.0.0.1:8765/dev` (inputs, live numbers, wall-temperature line, latency benchmark). REST docs:
`/api/docs`. Two worker processes do the cooling march and tier 3; tier 1 runs in the server process. Requests whose Host or
Origin is not 127.0.0.1 / localhost / [::1] get 403. Request size limit 1 MB, at most 20 000 values, depth 12, strings 2000
characters, lists 2000 items. Files are read and written only under `designs/`, `runs/` and `data/` (heat-load tables,
AEL files). Input is parsed as JSON or `yaml.safe_load`; nothing in it is executed.

## What is computed, in tiers

| Tier | Content | Time (150 stations, TC-A 65-split config, busy machine) |
|---|---|---|
| 1 | CEA performance, throat sizing, areas, contour points, channel count, section widths, ribs, printability limits, feed budget without the jacket, quantity states | 11-30 ms |
| 2 | Cooling march at the chosen stations, wall temperatures, heat flux, pressure drop, limits, flags | 0.5 s (50 stations) to 2.8 s (400) |
| 2h | Hand checks (`validation.handcalc`), sent after tier 2 | +0.4 s |
| 2b | Delivered-Isp losses (boundary layer, kinetics), only if `losses` is in the config | about 3 s |
| 3 | On request: `wall2d`, `engine_section`, `flow`, `surface`, `transient`, `throttle`, `stress`, `optimise`, `sweep`, `report`, `handcalc`, `verify`, `table_check`, `convergence` | task dependent |

Tier 2 uses an IPA property table (5 K x 5 bar, bilinear) built from our own direct IPA model (`heat.regen.IPATableCoolant`).
It is checked against the direct model in `tests/test_server.py` and by `GET /api/verify/table`. If a state leaves the table
the direct model is used and the reply says so (`properties.note`). Send `options.table: false` to force the direct model.
Unchanged marches are reused: the march is cached on every input that can change it, so changing only a feed limit, a
limit threshold or a state of a derived quantity returns at once and recomputes only the budget.

With 100 or more stations the socket first sends a coarse 40-station tier 2 (`stage: "preview"`), then the full one
(`stage: "full"`). Turn off with `options.preview: false`.

## WebSocket: `ws://127.0.0.1:PORT/ws`

Server first sends `{"type":"hello","protocol":1,"stations":[20,1000],"tasks":[...]}`.

Client messages (JSON text):

```
{"type":"patch","v":12,
 "config": {...full EngineConfig...},          // or "preset":"demo_3kN_40bar", or "design":"mydesign"; only needed first, or to replace
 "patch":  {"cooling.0.n_stations":200, "operating.pc":6.0e6, "cooling.0.height.points":[[-40,0.003],[0,0.0015]]},
 "merge":  {"deposit":{"thickness":3e-5}},     // optional nested merge
 "states": {"thrust":{"state":"fixed","value":2000}, "d_t":{"state":"solve"}, "pc":{"state":"fixed","value":6e6}},
 "options":{"stations":200, "preview":true, "hand_checks":true, "table":true, "tier2":true,
            "limits":{"T_wg_max":{"max":1200}}}}
{"type":"run","v":12,"task":"wall2d","params":{"x_mm":[0,-100]}}     // tier 3, uses the session's current inputs
{"type":"cancel"}   {"type":"ping","t":1}
```

`v` is the client's input version; it must not go down (older versions are answered `stale`). The server keeps the last
full input of the socket (not results); each `patch` builds on it. A new `patch` cancels the older tier 2 run (the worker
stops within one station solve). Tier-3 tasks are cancelled only by `cancel`, by the same task being requested again, or by
disconnect.

Server messages, all with the `v` they were computed for (show a message only if its `v` equals your latest `v`):

| `type` | Content |
|---|---|
| `validation` | `ok:false`, `errors:[{path,message}]` tied to config paths; `code:"states"` for under/over-determined states (`fields` lists the quantities) |
| `tier1` | `data`: `perf`, `geometry` (contour arrays in mm), `circuits[].sections`, `circuits[].printability`, `feed`, `within_limits`, `flags`, `limits`, `quantities` (values, solved, limit results, notes on states not wired), `timing_ms`, `input_ms` |
| `progress` | `tier`, `stage` (`preview`/`full`), `frac` 0-1, `msg` |
| `tier2` | `stage`, `data`: `summary`, `circuits[].legs[]` arrays (`x_mm, q_MW_m2, T_wg, T_wc, T_b, p_bar, velocity, h_c, eta_fin, width_mm, height_mm, rib_mm`), `limits`, `flags`, `properties`, `contour`, `timing_ms` |
| `hand` | hand-check `rows` and `summary` counts |
| `losses` | delivered-Isp decrements |
| `task` | tier-3 result, `task` name |
| `error` | `where`, `error:{code,message,errors,fields}`; codes `invalid_input`, `states`, `model` (infeasible design), `not_available`, `server` |

Example exchange (times from the TC-A config, 50 stations):

```
-> {"type":"patch","v":1,"config":{...},"patch":{"cooling.0.n_stations":50}}
<- {"type":"tier1","v":1,"data":{"perf":{"isp_sl":259.99,"thrust":2000.0,...},...}}        +25 ms
<- {"type":"progress","v":1,"tier":2,"stage":"full","frac":0.48,"msg":"cooling march"}
<- {"type":"tier2","v":1,"stage":"full","data":{"summary":{"T_wg_max":1206.7,...},...}}    +0.75 s
<- {"type":"hand","v":1,"data":{"summary":{"lines up":18,"explained difference":3,...}}}
-> {"type":"patch","v":2,"patch":{"cooling.0.n_stations":200}}                         // build on the stored inputs
```

## Quantity states

Every input may carry a state through `states` (socket) or `states` / `quantities` (REST). Spec per key:
`{"state": "fixed|solve|range|target|limit", "value":..., "min":..., "max":..., "n":...}`. Core set (key names): `thrust`,
`d_t` (throat diameter, m), `pc`, `of`, `mdot` (total flow), `eps`, `pe` (exit pressure). The set rests on four degrees of
freedom (Pc, O/F, area ratio, size); pinned values (fixed, target, range point) must number four, derived ones (thrust, flow, `pe`)
add equations. Rules: states `solve` are worked out, `target` needs
something to solve, `limit` is reported with pass or fail, `range` is swept through `POST /api/ranges`. Any other config path may
carry `fixed` (the config value) or a metric `limit`; `range`, `solve`, `target` on other paths come back in
`quantities.other` as "not wired yet" and the value is held. The solver is `quantities.py` behind `compute.resolve_states`; it is
meant to be switched to `optimise/problem.py` without changing the messages. Messages name the quantities, e.g.
"sea-level thrust 1500 N, throat diameter 0.03 m, ... cannot all hold: 5 values are fixed for 4 degrees of freedom ... Free one of: ..."
(over-determined) and "1 free (engine size) but only 0 target/fixed equation(s) ...: under-determined. engine size: fix thrust or d_t or mdot."

## REST (JSON in, JSON out; body = the same keys as a socket `patch`, always with `config` or `preset`)

| Endpoint | Purpose |
|---|---|
| `GET /api/health`, `/api/schema[?json_schema=1]`, `/api/quantities`, `/api/tasks`, `/api/metrics`, `/api/heatloads`, `/api/sweeps` | catalogues; schema lists every field with label, unit, display unit and factor, help, default, limits, choices |
| `GET /api/presets[/{name}]` | `configs/*.yaml` |
| `GET /api/designs[/{name}]`, `PUT /api/designs/{name}`, `POST .../duplicate {"to"}`, `POST .../rename {"to"}` | saved designs, YAML in `designs/` |
| `POST /api/validate`, `/api/resolve` | errors tied to fields; solved quantity states |
| `POST /api/tier1`, `/api/tier2`, `/api/arrays`, `/api/convergence`, `/api/handcalc`, `/api/ranges` | tiers; `convergence` runs N and 2N stations |
| `POST /api/task/{name}`, `/api/heatmap/{engine\|wall\|flow}`, `/api/surface`, `/api/sweeps/{name}` | tier 3 |
| `GET /api/verify`, `/api/verify/table` | verification registry; property table check |
| `GET /wiki/...`, `GET /api/wiki/status` | the built documentation site (read only) and whether it is built or older than `docs/`; see the [browser app guide](../ui.md#wiki) |
| `POST /api/export/{csv\|yaml\|dxf\|report}` | files (`what`: contour, channels, stations for csv); report goes to `runs/` and is served from `/files/runs/...` |

Errors: HTTP 422 `{"error":{"code","message","errors":[{path,message}],"fields"}}`; 501 `not_available`; 403 non-local; 413 too large.
NaN and infinity are sent as `null`.

## Station convergence

`POST /api/convergence` (or socket `run` with `task:"convergence"`): runs N and 2N (N/2 and N above 500), reports the change
in peak wall temperature and jacket pressure drop, and `enough` against tolerances (default 1 K and 0.5 %, editable in
`tolerance`).

## Limits and defaults that are not model results

Printability and wall limits (liner 0.8 mm, smallest channel 1.5 mm, rib 1.1 mm, L* 1.2 m, T_wg 1255 K / 1533 K) are project
limits listed in `compute.DEFAULT_LIMITS` with their sources; override per request in `options.limits`.

**Hot-wall limit and liner.** The limit belongs to a material. The design's own limit applies when it is stricter than the one held for the liner. Otherwise the held one applies (`T_wg_limit` in the material registry) and the result says so.

| Held for the liner | Design's own `limits.T_wg_max` | Limit used |
|---|---|---|
| Yes | at or below the held one | the design's own |
| Yes | above it | the held one, with a note |
| Yes | none typed, or `null` | the held one |
| No | given for this material | the design's own |
| No | given for another material | none: the flags read NOT CHECKED |

`limits.T_wg_max.material` names the material, and the app writes it when you type a limit. Without it the material named in `source` counts, else IN718, the default liner.

The cooling page, the studies, the fixes task, and the operating map use this value. A limit in a request follows the same rule for a cooled design. A study or fixes run that works to a higher limit than the one held returns `wall_note`.

## Not wired yet

States other than `fixed` on non-core inputs; `flow` needs `cfd.euler2d.from_engine` (reports `not_available` if missing). The three-fire check (`three_fires`) and the fixed-hardware off-design model (`engine/offdesign.py`, `engine/hardware.py`) are wired; this page used to list them as missing.

`wall2d`, `engine_section`, `surface`, `flow` and the gallery use `bsep_sim/server/prep.py` (copied from `bsep_sim/ui`; the server no longer imports that package).

## The wiki

The app also serves the built documentation site at `/wiki/` (read only) and reports its state at `GET /api/wiki/status`. Code: `bsep_sim/server/wiki.py`. Details, the not-built message and the offline notes are in the [browser app guide](../ui.md#wiki).

## Added for the browser app

The app is served at `/` (files under `/web/`); `GET /api/gallery`, `/cfdimg/<path>`, `/api/flight/example`. New tier-3 tasks: `injector`, `stability`, `flight`, `gallery`, `studies` (saved optimiser studies, list or one by `name`), `three_fires` (the repeated-fire check, minutes), `fire` (one fixed-hardware prediction), `envelope` (allowed Pc/O-F map; grid cached on disk). `stress` now also returns station arrays; `optimise` returns every design, the thinned front and the configs of the best and front designs; `flow` returns all quantities at once and takes `plume` and `quality`. Presets and designs are returned with numbers typed (YAML 1.1 reads `5.0e6` as text).

Added with the second review: tier-3 tasks `restrictor` (**the task is a calculation and no recommendation, because at 20 to 35 % less heat than assumed a restrictor lets the fuel boil**; largest fitted jacket-outlet orifice that keeps the fuel liquid for one fire, with no margin; `p_jacket_out_bar` sizes the orifice for a given pressure), `fixes` (what would fix a failing metric: a 10 % step and the range end of each candidate input, then the value that just reaches the limit, through the optimiser's evaluator at 40 stations), `datafiles` with `fires: true` (measured-fire files and reduced tables only), `plan` now returns `html` (the printable sheet) and reports its own progress by fire and heat load. `GET /api/liners` gives each liner's strength-data end and melting start with their sources.
