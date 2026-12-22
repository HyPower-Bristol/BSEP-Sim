---
no_source: "the page describes the Python interface"
facts:
  Gives: The Python interface, and the order in which a design is calculated
  features: [X22]
  Command line: "[All commands](../reference/commands.md)"
  Code: "`bsep_sim/engine/analysis.py`, `bsep_sim/engine/io.py`, `bsep_sim/engine/config.py`, tests in `tests/test_engine_api.py`"
moved:
  run-a-design-from-python: [use, tests]
  the-app: [ui]
---
# Python interface

The app, the command line and a script all call the same function, so they give the same numbers.

## Run a design from Python

```python
from bsep_sim.engine import io
from bsep_sim.engine.analysis import analyze

res = analyze(io.load("configs/demo_3kN_40bar.yaml"))
res.summary["isp_sl"], res.summary["T_wg_max"], res.flags
```

| Part of the result | What it holds |
|---|---|
| `res.summary` | single numbers in SI units |
| `res.flags` | warnings and notes, in the order they were found |
| `res.circuits` | the cooling march of each circuit, station by station |
| `res.config` | the design that was run |

To change one input, change the design and run it again.

```python
cfg = io.load("configs/demo_3kN_40bar.yaml")
hot = cfg.model_copy(update={"operating": cfg.operating.model_copy(update={"of": 1.4})})
analyze(hot).summary["T_wg_max"]
```

An unknown field or a value of the wrong kind is refused with the name of the field.

<a id="chain-and-bookkeeping"></a>
## Order of the calculation

1. [CEA](thermochem-cea.md) gives the ideal performance at the chamber pressure, mixture ratio and area ratio.
2. The c\* efficiency gives the delivered values. The throat area follows from the thrust, or the thrust from the throat radius.

    \[
    c^* = \eta_{c^*} c^*_{ideal}, \qquad \dot m = \frac{F}{I_{sp} \, g_0}, \qquad A_t = \frac{\dot m \, c^*}{p_c} \tag{1}
    \]

3. The contour is drawn, with the cylinder as long as \(L^*\) needs.
4. The nozzle is checked for [separation](nozzle-separation.md), and the [throat discharge coefficient](nozzle-discharge.md) is worked out.
5. Each cooling circuit is [marched](regen-cooling.md). If its inlet pressure is not given, it is chosen so that the outlet matches what the injector needs. A [fuel film](heat-film.md) changes the gas near the wall first.
6. The feed pressures are added up from the chamber back to the supply, with the [fittings, manifolds and turns](supply-losses.md). One with no input is listed and the margin reads NOT CHECKED.
7. The limits of the materials and of the propellants are checked.
8. The [stress and life](structures-chamber.md) of the wall are worked out.
9. If the design has a `losses` block, the [losses](nozzle-losses.md) are taken off the specific impulse.

| Step | Module |
|---|---|
| Fields and limits of a design | `bsep_sim/engine/config.py`, `bsep_sim/flight/config.py` |
| Thrust, flow and throat | `bsep_sim/nozzle/performance.py` |
| Contour | `bsep_sim/geometry/contour.py` |
| Stress at each station | `bsep_sim/structures/station.py`, `bsep_sim/structures/life.py` |
| Band of errors seen on other engines | `bsep_sim/engine/band.py` |
| Hand calculations and the verification registry | `bsep_sim/validation/handcalc.py`, `bsep_sim/validation/registry.py` |
| The older interface | `bsep_sim/ui/app.py`, `bsep_sim/ui/form.py` |

A cooling circuit can cover part of the engine, and several can use different coolants. The layout `single` is one pass. `up_and_back` sends the coolant through half the channels and returns it through the others.

## What a run writes

`bsep run` writes `summary.json`, `flags.txt`, `contour.csv`, `stations.csv` and `manifest.json`. [Design report](design-report.md) lists what the manifest records.

## The app

[The app](../ui.md) is started with `bsep serve`. An older interface, `bsep ui`, is kept for sweeps and flights set up through forms.
