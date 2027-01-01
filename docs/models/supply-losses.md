---
stage: feed
facts:
  Predicts: Pressure lost in the inlet fitting, the ring manifolds and the turns between the delivery point and the injector holes
  features: [E14, T03]
  Known error: Not known. No supply pressure measured on an engine with known fittings is held
  Not covered: UNVALIDATED for a printed manifold. The table coefficients are for pipe fittings
  Used in: "[Feed stage](../guide/feed.md), `bsep run`, [test day](test-day.md)"
  Code: "`bsep_sim/engine/supply.py`, tests in `tests/test_supply.py`"
---
# Supply pressure: fittings, manifolds and turns

The supply pressure is what the propellant needs at the delivery point. The jacket march gives the drop inside the channels and the injector model the drop of the holes. Between them and the delivery point sit the inlet fitting, the ring manifolds and the turns into and out of the channels. Leaving one out makes the supply pressure too low, which is the unsafe side.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

Each of them has an input. A blank one is never taken as zero: it is listed as "not included" and the supply pressure and its margin read NOT CHECKED. A margin that is already below zero stays a failure, because a missing loss can only make it worse.

Code: `bsep_sim/engine/supply.py`, inputs `feed.path_fuel` and `feed.path_ox`, `bsep run`, card Fittings, manifolds and turns on the Feed stage, under Pressure budget, Fittings and manifolds.

```yaml
feed:
  path_fuel:
    inlet_fitting: {fitting: exit, bore: 0.010}
    inlet_manifold: {fitting: elbow_90, bore: 0.010, paths: 2}
    turn_in: {K: 0.5, source: sharp-edged entry}
    turn_out: {fitting: exit}
    injector_manifold: {dp: 2.0e4, mdot_ref: 0.6, source: cold flow}
  path_ox:
    inlet_fitting: {fitting: exit, bore: 0.010}
    injector_manifold: {fitting: tee, bore: 0.020}
```

<a id="losses"></a>
## Equations

\[
\Delta p = K\,\tfrac12 \rho v^2, \qquad v = \frac{\dot m / n}{\rho\,\pi d^2 / 4} \tag{1}
\]

| Input | Where | Flow and density |
|---|---|---|
| `inlet_fitting` | from the line into the engine | whole flow, supply temperature |
| `inlet_manifold` | ring from the fitting to the channels | jacket flow, supply temperature. `paths: 2` for the two arms of a ring with one port |
| `turn_in` | into the channels | velocity head at the channel inlet when the bore is blank |
| `pass_turn` | between two passes of a jacket with more than one | head at the end of the first pass, once for each turn |
| `turn_out` | out of the channels | head at the channel outlet, hot |
| `injector_manifold` | jacket outlet, or inlet fitting, to the injector holes | whole flow, jacket outlet temperature |

A propellant that does not cool has the inlet fitting and the injector manifold only.

Give one of these for each:

| Input | Coefficient | Source |
|---|---|---|
| `fitting: exit` | 1.0 | Borda-Carnot, the whole velocity head is lost where the flow comes to rest |
| `fitting: entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee` | 0.50, 0.90, 0.75, 0.60, 0.42, 1.8 | [@huzel1967design] Table 7-4 |
| `K` with `source` | your own | the source you name |
| `dp` with `mdot_ref` and `source` | measured drop | scaled with flow squared and inverse density. `rho_ref` for a test with another liquid |

The table coefficients are for pipe fittings. A printed manifold is another shape, so a result with them is UNVALIDATED until the engine is flowed. A measured `dp` is better.

### Velocity head

The march runs from static to static pressure inside the channels, so the liquid must first be brought up to the channel speed. With both turns entered the budget adds the head at the inlet less the head at the outlet, and the sum is a total pressure from the delivery point to the injector holes.

### Ring model

A `cooling[].manifold` block works out the inlet ring, both turns and the outlet ring itself. Those inputs are then left blank and one row, Ring manifolds and turns, takes their place. It goes from ahead of the inlet port to the outlet port: the flow round both rings, the head that sets it moving, and the entry and exit of the channels. Earlier versions counted only the difference between the mean ring pressures, which for a small ring was far too low (0.4 instead of 3.3 bar for a 20 mm² ring on the demo engine).

The jacket itself is marched without the losses behind it, so its pressures are low by the turn out of the channels and the injector manifold.

### Jacket with a set inlet pressure

With `cooling[].p_in` entered, the supply covers what the injector needs and the jacket drop. When the jacket outlet is above that need, the difference is added, so the sum is the set inlet pressure.

### N2O under its vapour pressure

It boils in the fitting and the manifold, and a boiling passage has no single density. The loss is counted with the density of the liquid, which is the least it can be, and the supply pressure reads NOT CHECKED. The margin to the vapour pressure uses the same sum. A measured `dp` is taken as it is. For a fuel with water no density is held, so only a `dp` measured with the blend can be counted.

### Lines

A line loss taken over from the [feed system](feed-system.md) brings along what is not checked about its [calibration](feed-calibration.md) (`dp_lines_note_fuel`, `dp_lines_note_ox`). The loss is counted and the supply pressure reads NOT CHECKED.

## Use in the software

| Place | What a missing loss does |
|---|---|
| `bsep run`, the report | row "not included", margin NOT CHECKED |
| Predict fire, test plan, stand check | the delivery pressure limit and the fire read NOT CHECKED |
| Envelope | the map says that its pressure limits are not checked. A cell over the limit stays over |
| Feed system, burn, start and stop | listed among what is not checked |
| Throttle map, liner study, compared designs | "not checked" beside each pressure to spare. The CSV has `fuel_p_not_included` and `ox_p_not_included` |
| Optimiser | the study says what its pressure limit leaves out. The coefficients cannot be varied |
| Datasheet, hand calculations | the same words |

With fixed hardware the losses follow the flow of each fire. In a fire with a measured jacket outlet pressure the injector manifold is inside that reading and is not added again.

<a id="by-hand"></a>
## Verification

### One path by hand

Demo engine, 0.6016 kg/s of IPA, the inputs above, 24 channels.

| Step | By hand | bar |
|---|---|---|
| Chamber and injector | 40 × 1.2 | 48.00 |
| Injector manifold | 0.20 × (0.6016 / 0.6)² | 0.20 |
| Turn out | 24 openings of 2.0 cos 30° × 2.0 mm = 83.1 mm², 673 kg/m³, 10.8 m/s, K 1 | 0.39 |
| Jacket | march | 7.37 |
| Turn in | 24 openings of 2.4 cos 30° × 2.0 mm = 99.8 mm², 790 kg/m³, 7.63 m/s, K 0.5 | 0.115 |
| Velocity head | 0.230 - 0.389 | -0.16 |
| Inlet manifold | two arms of 10 mm, 4.85 m/s, K 0.9 | 0.084 |
| Inlet fitting | 10 mm, 9.70 m/s, K 1 | 0.37 |
| Lines | entered | 1.50 |
| **Supply pressure** | | **57.87** |

`bsep handcalc` repeats this for any engine.

### Other checks

`tests/test_supply.py`:

| Check | Agreement |
|---|---|
| The path above with the numbers typed in | 1 % of each loss, 0.05 bar of the total |
| `bsep handcalc`, all losses entered | 2 % |
| Each blank input, both sides | not included, NOT CHECKED in the budget, fire, envelope, report, datasheet, study, stand and app payload |
| Fixed hardware at the design point | same supply pressure as the design, 1e-3 |
| Losses at another flow | flow squared |
| Ring model, large ring | equals entered turns with the same K |

## Validation

No supply pressure measured on an engine with known fittings is held, so the result is UNVALIDATED.

## References

<!-- references -->
