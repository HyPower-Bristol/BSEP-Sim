---
stage: test
facts:
  Decides: How to set the stand for each fire, when to abort and whether to go on to the next one
  features: [T01, T04, T05, T06, T13]
  Gives: Prediction of one fire, map of safe settings, test plan, pre-fire sheet and comparison with a recorded fire
  Command line: "`bsep fire`, `bsep envelope`, `bsep plan`, `bsep compare-fire`"
  Known error: Wall and coolant temperatures are UNVALIDATED for your engine until one of its fires has been compared
  Code: "`bsep_sim/engine/hardware.py`, `bsep_sim/engine/offdesign.py`, `bsep_sim/data/ael.py`, `bsep_sim/data/reduce.py`, tests in `tests/test_offdesign.py`"
---
# Test mode

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="in-one-paragraph"></a>
Design mode sizes an engine to reach a thrust. Test mode takes an engine that has been built and asks what it will do at the settings you choose. After the fire it compares the prediction with the data and uses what it learns for the next one.

The [test walkthrough](../guide/walkthrough-test.md) goes through one campaign from start to finish. This page is the reference.

| Page | What you do there |
|---|---|
| T0 As-built | enter what was measured on the finished part |
| T1 Predict fire | predict one fire |
| T2 Envelope | map every setting the engine can run at |
| T3 Test plan and red lines | plan several fires with abort values |
| T4 Pre-fire sheet | print the settings and checks for one fire |
| T5 Cold flow | predict a water flow test |
| T6 After the fire | compare the data with the prediction |
| T7 Calibration | choose which measured values the next prediction uses |
| T8 Stand | check a fire against the limits of a [test stand](stand.md), list the expected readings, plan a water run and get safe distances |
| T9 Test data | read the [file of any logger](test-data.md) |
| T10 Live | [watch a running test](live-test.md) beside its prediction |

<a id="frozen-copy-in-test-mode"></a>
<a id="as-built-hardware-in-the-app"></a>
## The frozen engine

:app-freeze: on the [Make stage](../guide/make.md) copies the design into test mode and locks its geometry. The copy is stored under a name that ends in a code made from the design, so the same design always gives the same file.

You can still change the settings of the stand, the fluid temperatures, the outside pressure, the nozzle and the measurements of the part. **Fork design** turns the frozen copy back into a design.

<a id="as-built-file"></a>
### Measurements

| Measurement | What it changes |
|---|---|
| Throat diameter | the flow and chamber pressure for every fire. Measure this one first |
| CdA of each injector side | the delivery pressure to set. Take it from a water flow test |
| Liner wall, channel width and height, Ra | the wall temperature and the jacket pressure drop |
| Jacket pressure drop against flow | scales the predicted jacket pressure drop |

A blank field keeps the design value. An inspection table fills in all of them at once, with places along the engine: see [measurements of the finished part](as-built.md).

<a id="contour-import"></a>
A measured contour can be loaded as a CSV with x and radius, or as an ASCII DXF. The throat is taken as the smallest radius, and the area ratio, contraction and L\* are worked out from the points.

<a id="the-file-hardware"></a>
### The hardware file

The command line uses the same record as a YAML file. `configs/hardware/demo_3kN_40bar.hardware.yaml` is an example. Every command below takes either a hardware file or a design. In Python, `freeze(config)` makes the record from a design. The CdA of each side is then the design flow over the mass flux of the injector sizing: that of a liquid, or the [two-phase flux](injector-n2o.md#one-area) for nitrous oxide.

<a id="what-to-enter"></a>
<a id="what-comes-out"></a>
## Predict a fire

```bash
bsep fire configs/demo_3kN_40bar.yaml --pc 35 --of 1.2 --eta 0.93
bsep fire configs/demo_3kN_40bar.yaml --p-fuel 55 --p-ox 47 --eta 0.93
bsep fire configs/demo_3kN_40bar.yaml --mdot-fuel 0.55 --mdot-ox 0.66 --eta 0.93 --startup
```

Give exactly two of these. The rest is solved.

| Setting | On the command line |
|---|---|
| Chamber pressure and O/F | `--pc` in bar absolute, `--of` |
| Flows | `--mdot-fuel`, `--mdot-ox`, `--mdot-total` in kg/s |
| Delivery pressures | `--p-fuel`, `--p-ox` in bar gauge |

| Other option | What it does |
|---|---|
| `--eta` | c\* efficiency. Without it the design value is used and the result says so |
| `--p-amb`, `--fuel-T-c`, `--ox-T-c` | outside pressure in bar absolute, fluid temperatures in °C |
| `--jacket-orifice-mm2` | an orifice between the jacket and the injector |
| `--heat-factor` | scales the heat load, for a value found on an earlier fire |
| `--pdms off` | leaves out the silica layer |
| `--water` | cools the jacket with water, given as flow, pressure and temperature |
| `--startup` | also runs the start, which is slow |

The result gives thrust, flows, the pressures to set, wall and coolant temperature, separation, chug and the propellant used. Each limit is a row with its value and its source. The margin to the critical heat flux is the critical heat flux over the heat flux into the coolant. It fails below 1.0, which leaves nothing for the error of the correlation. Between 1.0 and 1.2 it is marked close to a limit, because the tests of [@meyer1998forced] scatter by 20 % about it.

| Verdict | Meaning |
|---|---|
| ok | every limit that exists is met |
| caution | a limit is close, or the wall is above 1,033 K where creep data end |
| unvalidated | no limit is passed, and at least one check has no data that fit this engine or was not made |
| fail | a limit is passed |
| infeasible | the engine cannot run there, for example because the fuel boils in the jacket |

## When several mixture ratios fit

If you set the chamber pressure and one flow or one delivery pressure, the mixture ratio follows. Near O/F 0.85 the ideal c\* of LOx and IPA has a kink, so up to three mixture ratios can fit the same settings.

The software returns the one nearest the design O/F and lists the others in a note. To choose another one, set the O/F itself or both flows.

## Status of a fire

A fire, a plan row and an envelope cell read one of these.

| Status | Meaning |
|---|---|
| ok | Every held limit is met and the hot wall was checked |
| caution | Every held limit is met and one is close |
| unvalidated | Nothing is over a limit, and a check is open: no hot-wall strength limit is held for the liner, or a number that a limit needs is missing |
| fail | A limit is passed |
| infeasible | The models could not solve the point |

An unvalidated envelope cell is not counted as allowed. The names of the open checks are printed under NOT CHECKED.

<a id="hot-wall-limit"></a>
**Hot-wall limit.** One rule serves the app, the report, the datasheet and the test-day tools (`bsep_sim/engine/wall_limit.py`).

- The limit is the highest temperature the strength of the liner is held for. For IN718 that is 1255 K.
- `limits.T_wg_max.max` in the design file replaces it when it is stricter.
- When the design's number is looser, the value held for the material stays. The fire, the report, the datasheet and a flag say that the design's number was not used.
- Some liners have no strength limit. Their wall reads NOT CHECKED, and it fails above the melting temperature or above the design's own number.
- A limit that was measured on such a liner is used as its strength limit when the entry names the material in `material` or `source`: `T_wg_max: {max: 500, unit: K, material: AlSi10Mg_LPBF_asbuilt_0deg, source: ...}`.
- An entry without a usable number leaves the wall NOT CHECKED.
- Test data of your own that reach a higher temperature go into the materials registry (`bsep_sim/materials/registry.py`) with their source, and the limit follows from there.

## Envelope

The envelope shows every setting at once, so you can see how far a planned fire is from trouble. It solves a coarse grid of fires and fills in the cells between them, so an edge is known to within one grid step. In the app the grid lines nearest to the design point are moved onto it, so the map shows the solved fire there.

- Cells above the rated chamber pressure fail, as the single fire does.
- A cell with a chug gain sum above 1 and no delay measured on its own propellants and injector type reads unvalidated. Only ok and caution count as allowed.
- The margin to the critical heat flux is infinite above the critical pressure of the coolant, so it cannot be blended with a finite one. A cell with grid fires on both sides takes the lowest margin of its corners. If that one still passes, the cell reads unvalidated until you add a chamber pressure between them.

At O/F 1.2 the fuel can boil in the jacket of the demo engine at 38 bar and below. With an orifice of 14 mm² after the jacket, 35 bar becomes possible and 30 bar still fails. At 40 bar the orifice leaves 1.5 bar of spare fuel pressure.

<figure markdown>
![Two maps of chamber pressure and O/F with the limit reached first in each cell](../img/figures/envelope.svg){.diagram}
<figcaption>Where the demo engine can run, without and with an orifice after the jacket. Each cell is a fire of its own. The circle is the design point.</figcaption>
</figure>

```bash
bsep envelope configs/demo_3kN_40bar.yaml --pc 25:45:5 --of 1.0:1.6:4
```

`25:45:5` means five values from 25 to 45. The software solves those settings and fills in the ones between. `--points 40:1.2 35:1.2` marks the fires you plan.

!!! warning "Check each planned fire on its own"
    The map can miss boiling between two grid points. If one point is above the critical pressure of the fuel and the next is below it, the whole gap is shown without the boiling limit. For the demo engine the map marks 36 and 38 bar at O/F 1.2 as close to a limit, and `bsep fire` fails both with a critical heat flux margin of 0.6. Run `bsep fire` for every setting you intend to use.

To include an orifice, set `feed.dp_orifice_fuel` in the design. The option `--jacket-orifice-mm2` of `bsep fire` and `bsep envelope` does it for one run.

## Test plan

```bash
bsep plan configs/demo_3kN_40bar.yaml --pc 35,40 --of 1.2 --jacket-hold 55 -o my_plan
```

This writes a CSV and a page to print. `--jacket-hold 55` works out, for each fire, the orifice that keeps the jacket outlet at 55 bar.

### Expected readings

The plan gives a range for each reading. It comes from the errors of the [cooling march](regen-cooling.md) on other engines, where the coolant warmed up less than predicted by 1.3 to 3.1 times. The range shows what has happened elsewhere. It does not state an uncertainty for your engine.

### Red lines

| Reading | Abort when it passes |
|---|---|
| Chamber pressure | the rated pressure of the engine |
| Delivery pressure | the limit of the stand |
| Coolant outlet temperature | the prediction at the full heat load, because no engine has been hotter than predicted |
| Jacket pressure drop | the largest value predicted |
| Wall thermocouple | the prediction at the full heat load |

### Going on to the next fire

Go on when all of these hold.

1. The last fire ran its full time without an abort, and its data have been compared.
2. The heat load found from it would keep the next fire under the hot-wall limit.
3. The next settings have been worked out again with the c\* efficiency it reached.
4. Nothing in the data looks like boiling.

Stop if the coolant warmed up by more than the prediction.

<a id="demo-engine-worked-example-configsdemo_3kn_40baryaml"></a>
### Worked example

Three fires of the demo engine at O/F 1.2, without and with an orifice of 14 mm² after the jacket.

| Setting | Fuel to set | LOx to set | Thrust | Hot wall, cooling run | Jacket outlet | Critical heat flux margin | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| 40 bar | 55.9 bar(g) | 47.0 bar(g) | 2,933 N | 1,164 K | 48.0 bar | not needed | unvalidated |
| 35 bar | 47.0 bar(g) | 40.1 bar(g) | 2,528 N | 1,154 K | 41.2 bar | 0.63 | **fail** |
| 30 bar | 38.7 bar(g) | 33.5 bar(g) | 2,123 N | 1,142 K | 34.6 bar | 0.67 | **fail** |
| 40 bar, orifice | 69.5 bar(g) | 47.0 bar(g) | 2,933 N | 1,164 K | 61.6 bar | not needed | unvalidated |
| 35 bar, orifice | 57.6 bar(g) | 40.1 bar(g) | 2,528 N | 1,154 K | 51.8 bar | not needed | unvalidated |
| 30 bar, orifice | 46.6 bar(g) | 33.5 bar(g) | 2,123 N | 1,143 K | 42.6 bar | 0.62 | **fail** |

The fires that pass no limit read unvalidated for two reasons. The chug gain sum is above 1, and the only delay held was measured with ethanol and another injector. The coolant flow at the cold inlet is also below the range of its correlation.

IPA cannot boil above 47.6 bar. At 40 bar the jacket outlet of the demo engine is only 0.4 bar above that. With the orifice a first fire at 35 bar becomes possible, and 1.5 bar of fuel pressure is left at 40 bar.

## Cold flow

A water test before the first fire finds the flow area of the injector. :app-cold_flow: predicts the flow of each side against pressure drop. Flow each side at several pressures and enter the measured CdA under As-built.

[Reduce a cold-flow test](injector-cold-flow.md) turns your readings into the CdA of each side.

The fuel injector is sized for hot fuel from the jacket, which has a lower density than cold fuel. Water at the same pressure drop therefore flows faster than the design fuel flow. Compare the CdA and leave the flows aside.

## After the fire

A file of a logger other than the AEL stands is read through a [channel map](test-data.md) on the Test data page. That page passes the fire on to this comparison.

```bash
bsep compare-fire my_engine.hardware.yaml fire.csv --p-amb 1.013 --label "fire 1"
bsep compare-fire my_engine.hardware.yaml fire.h5 --channels pc=PT1,p_jacket_in=PT4,T_jacket_in=TC1
```

The data can be a CSV of the time series, an HDF5 file with the channels named, or a row of a results table. Give the outside pressure on the day, because gauge readings need it.

| Comparison | What it uses | What it tells you |
|---|---|---|
| Blind | the measured flows and temperatures, with the assumptions made before the fire | how good the prediction was |
| With inferred values | c\* efficiency, injector CdA and heat-load factor found from this fire | whether one set of values explains all the readings |

In the second comparison the chamber pressure and the coolant temperature rise match by definition, because they were used to find the values. Thrust, pressure drops and wall temperatures were not, so they are the check.

A heat-load factor needs a coolant temperature rise above 5 K. One fire gives one value, and it is assumed to hold at other pressures. The factor scales convection only. Gas radiation stays, so a very low rise has no factor and the note says so. It is searched between 0.001 and 50.

The fuel CdA uses the fuel temperature measured at the jacket outlet. The thrust of an AEL file is tared over the half second before the flows start. A wall thermocouple is compared with the cold face of the liner at its position, if one is given.

<a id="worked-example"></a>
No worked example with measured data is given yet, because no fire record with its hardware file is public.

<a id="calibration-and-the-inbox"></a>
## Calibration

Each value found from a fire can be accepted or rejected in :app-calibration:. An accepted value is used for the next prediction and carries the name of its fire. **Send to Design** offers it to the design as well, where it has to be accepted again. No measured value is ever written into a model.

## Sensors

T4 compares each reading with the range of its sensor. A reading above 80 % of full scale is marked. The thermocouple reading is the wall temperature at the depth of its tip. [Thermocouple placement](thermocouple.md) covers where to put it.

## Safety on the stand

Never close the fuel jacket after cut-off. Liquid trapped in a hot jacket gains about 10 bar for every kelvin and passes its proof pressure within a few kelvin. `bsep fire`, the test plan and the pre-fire sheet give the warming that takes your design from its delivery pressure to its MEOP and proof pressure, and [the most its hot metal can give](structures-survival.md#6-s15-trapped-liquid-and-h21-soak-back). The sequence needs a vent, a relief valve or a flowing purge. Keep the fuel flowing for a while after the LOx valve closes, and use `bsep shutdown` to see for how long.

## Pre-fire sheet

One page to print, with the settings, expected readings, red lines, sensor ranges, sequence, safety notes and lines to sign.

<a id="balance"></a>
<a id="the-balance-hand-checks-all-in-the-tests"></a>
## How it works

The chamber pressure follows from the flow, the throat area \(A_t\) and the discharge coefficient \(C_d\).

\[
p_c = \frac{\dot m \, \eta_{c^*} \, c^*(p_c, O/F)}{A_t C_d} \tag{1}
\]

Each injector side passes

\[
\dot m = C_d A \sqrt{2 \rho \, \Delta p_{inj}} \tag{2}
\]

and the pressure to set at the stand is the sum of the losses, where \(k\) is the loss coefficient of the lines.

\[
p_{delivery} = p_c + \Delta p_{inj} + \Delta p_{jacket} + k \dot m^2 \tag{3}
\]

The fuel density in Eq. (2) is that of the hot fuel leaving the jacket. The [cooling march](regen-cooling.md) is repeated until the flows, the chamber pressure and the jacket agree, which takes two or three passes.

<a id="hand-checks-in-test-mode"></a>
## Checks

Every result in test mode has a hand check beside it, built from the numbers on the screen. The equations above are checked in `tests/test_offdesign.py`.

<a id="limits-and-what-is-missing"></a>
## Not covered

- Ignition, and the c\* efficiency, which is an input
- Hot spots beyond the wall between two channels. The run is 1-D, the limit check adds the heat that spreads sideways, and the [2-D section](../guide/structure.md#a-closer-look-at-one-section) of the demo engine is 28 K hotter
- A change of injector CdA between cold and hot flow
- The heat that the fuel brings back to the chamber from the jacket
- Tank pressure falling through the burn. The [feed model](feed-system.md#burn) calculates it
- Fuel above 600 K, below 255 K, or outside 10 to 150 bar. [Below 280 K](props-ipa.md#cold-fuel) the result carries a flag
- A delay for chug with LOx and IPA. The chug row uses the [stability screen](stability.md#what-it-says)

## References

<!-- references -->
