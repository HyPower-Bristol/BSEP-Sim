---
no_source: "the page describes tools that run the other models"
facts:
  Gives: How much each input matters, a design scaled to another size, the performance of an existing injector on a new engine, and a one-page datasheet
  features: [E20, L17, W36, M03, M06, V03]
  Command line: "`bsep sensitivity`, `bsep preset`, `bsep datasheet`"
  Code: "`bsep_sim/optimise/sensitivity.py`, `bsep_sim/optimise/stated.py`, `bsep_sim/engine/presets.py`, `bsep_sim/report/datasheet.py`, `bsep_sim/optimise/metrics.py`"
---
# Sensitivity, presets and datasheet

These tools start from a finished design. The first finds which inputs matter most. The second makes a new design from it. The third puts it on one page.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="sensitivity"></a>
<a id="sensitivity-bsep-sensitivity-config-bsep_simoptimisesensitivitypy"></a>
## Sensitivity

The sensitivity moves one input at a time by a small step each way and runs the engine again. A long bar means that the input deserves care.

<figure markdown>
![Bars showing how the peak hot wall and the jacket pressure drop change when each input moves by 5 percent](../img/figures/tornado.svg){.diagram}
<figcaption>Demo engine, 5 % either way. The channel count moves by one.</figcaption>
</figure>

For this engine the c\* efficiency and the mixture ratio set the wall temperature. The channel size hardly changes it, but it sets the pressure drop. An error of 5 % in the assumed c\* efficiency is worth 80 K on the wall, and that efficiency is only an input until the engine has been fired.

Colder fuel makes the wall hotter. It is thicker, so it takes heat from the wall less well. Fuel 15 K colder raises the peak by 25 K. A fire on a cold day needs its own prediction.

```bash
bsep sensitivity configs/demo_3kN_40bar.yaml --ipa-table
bsep sensitivity configs/demo_3kN_40bar.yaml --inputs pc=2% of n_channels=1 --outputs T_wg_max_K jacket_dp_bar
```

In the app, open **What-if sensitivity** on the Results tab for the design on screen, or on the Studies tab to choose the inputs and the step.

| Option | What it does |
|---|---|
| `--step 5%` | the step for every input |
| `--inputs` | which inputs, each with its own step if you give one |
| `--outputs` | which results. The names are the metrics of the [optimiser](optimise.md) |
| `--ipa-table` | reads the fuel properties from a table. It is about 20 times faster and moves the wall by about 0.1 K |
| `--ranges` | also moves each input over the [range that a source gives](#stated-ranges) |
| `--svg FOLDER` | draws one chart per result |

Three things to know when reading it:

- **The step is your choice.** The bars show what a change of that size does. They do not say how uncertain the input is.
- **The thrust is held.** A step in chamber pressure changes the throat size while the channels stay as they are. To run one finished engine at another pressure, use the [throttle map](engine-throttle.md).
- **A failed step is reported.** An input with one failed step is judged from the other side only. Fuel colder than 255 K is such a step, because the fuel data start there.

### Results for the demo engine

| Result | Input | 5 % lower | 5 % higher | Change per 1 % |
|---|---|---:|---:|---:|
| Delivered Isp, 226.0 s | c\* efficiency | 214.8 s | 237.3 s | 1.00 % |
| | O/F | 221.3 s | 230.2 s | 0.39 % |
| | chamber pressure | 224.8 s | 227.2 s | 0.11 % |
| Peak hot wall, 1,164 K | c\* efficiency | 1,085 K | 1,243 K | 1.36 % |
| | O/F | 1,114 K | 1,209 K | 0.82 % |
| | coolant inlet temperature | 1,189 K | 1,144 K | −0.39 % |
| | heat-load scale | 1,153 K | 1,174 K | 0.18 % |
| | liner thickness | 1,154 K | 1,172 K | 0.16 % |
| Coolant outlet, 404 K | c\* efficiency | 389 K | 421 K | 0.78 % |
| | O/F | 394 K | 415 K | 0.53 % |
| Jacket pressure drop, 7.4 bar | channel width | 8.6 bar | 6.4 bar | −3.0 % |
| | channel height | 8.5 bar | 6.4 bar | −2.9 % |
| | roughness | 7.1 bar | 7.7 bar | 0.84 % |
| Spare fuel pressure, 15.1 bar | delivery pressure | 11.5 bar | 18.7 bar | 4.8 % |
| | chamber pressure | 17.3 bar | 12.9 bar | −2.9 % |

<a id="stated-ranges"></a>

### Ranges that have a source

The equal step above compares inputs, but no input moves by exactly 5 %. With `--ranges` each input that has a range with a source is also moved to the ends of that range, and a second tornado shows only those inputs. The others are held and listed with the reason. The derivatives still come from the small step. Three kinds of range are used and no others:

| Kind | Inputs | Range | Source |
|---|---|---|---|
| Measurement | any input in `stated_errors` of the design file | value $\pm$ `plus_minus` | the `source` text of the entry, which is required |
| Held residual | gas-side scale | measured over predicted heat flux, $1/(1 + d)$, lowest to highest of the 80 nozzle stations: 0.472 to 1.147 | `data/validation/bartz_aerojet_ethanol_residuals.csv`, NASA CR-171714 |
| Published | channel roughness of a printed IN718 jacket | 5.3 to 33 um over all print angles | Stimpson et al. 2016, Raeymaekers and Berfield 2025 |

```yaml
stated_errors:
- {input: coolant_T_in, plus_minus: 2.2, kind: limit, source: "thermocouple data sheet"}
- {input: pc, plus_minus: 0.5, percent: true, kind: standard, source: "calibration certificate"}
```

`limit` means the value is inside the span, `standard` means one standard uncertainty. The `source` has to name where the number is written. Words such as `none`, `guess` or `unknown` are refused. The heat-flux residuals apply to oxygen with alcohol fuel and to Bartz 1957 as published. The tests burned ethanol, and a design with IPA carries a note that says so. A design with a ratio table, another scale or the integral model gets no range for the gas side. The tests ran at 6 to 26 bar, and a design outside that is marked EXTRAPOLATED. At 5 of the 80 stations, four of them just before the throat and one further up the convergent, the measured flux was above the prediction. That is the unsafe side for a wall temperature, so the whole range is used and no share of it is cut off. The barrel stations are left out for the reason given in the [comparison](heat-gas-side.md): Bartz has no injector model, and the flux at the face of the platelet injector is close to zero (ratio down to 0.01). The barrel also has high values, which are the unsafe side: at 21 of its 59 stations the measured flux was above the prediction, up to 1.32 times, and at four of them above the 1.147 used here. The range does not cover those. All rows are tests without film cooling. A stated error on the gas-side scale is refused: it is the multiplier of a model, and a measurement error does not replace the residual of that model.

In the app: Results, What-if sensitivity. It runs again by itself when the design changes, with 40 cooling stations and the IPA property table (demo engine: 14 s). In the report: section What-if sensitivity, left out with `--quick` or `--no-sensitivity`.

Demo engine (`demo_3kN_40bar`), peak hot wall 1163.5 K:

| Input | Range | Peak hot wall, K | Jacket pressure drop, bar |
|---|---|---|---|
| Gas-side scale | 0.472 to 1.147 | 991 to 1192 | 7.20 to 7.41 |
| Channel roughness | 5.3 to 33 um | 1163.5 to 1163.5 | 3.61 to 20.0 |

Checks (`tests/test_sensitivity.py`): the residual range against a separate sort of the file, the ends of a stated chamber pressure against two direct CEA calls, and the wall slope of the 40-station run against the full run (within 4 %).

<a id="hand-checks-validationhandcalcsensitivity_checks"></a>
### Check by hand

`--handcheck` compares some of the slopes with formulas. The band that counts as agreement is written in the code before the comparison is made.

| Slope | Band for hand over software | Hand | Software | Ratio |
|---|---|---:|---:|---:|
| Ideal Isp with O/F, from two CEA points | 0.97 to 1.03 | 75.9 s | 76.0 s | 0.998 |
| \(\dfrac{d \ln I_{sp}}{d \ln p_c} = \dfrac{\varepsilon p_a}{p_c C_F}\) | 0.85 to 1.02 | 0.1012 | 0.1016 | 0.996 |
| Spare fuel pressure with delivery pressure | 0.999 to 1.001 | 1 | 1 | 1.000 |
| \(\dfrac{dT_{out}}{dT_{in}} = 1 - \dfrac{T_{out} - T_{in}}{T_0 - T_{b,mean}}\) | 0.8 to 1.05 | 0.940 | 0.790 | 1.19 |

The last one is outside its band. The formula holds the heat capacity constant, and the heat capacity of IPA rises quickly near its critical point.

<a id="presets-bsep-preset-bsep_simenginepresetspy"></a>
## Presets

<a id="preset-resize"></a>
### Resize an engine

Resize scales a design to another thrust and chamber pressure and keeps its shape.

```bash
bsep preset resize configs/demo_3kN_40bar.yaml --thrust 5000 --pc 40 -o five_kn.yaml --run
```

| | Demo engine | Resized to 5 kN |
|---|---:|---:|
| Throat diameter | 25.2 mm | 32.5 mm |
| Channel at the throat | 1.40 × 1.40 mm | 1.81 × 1.81 mm |
| Flow | 1.323 kg/s | 2.206 kg/s |
| Peak hot wall | 1,164 K | 1,177 K |
| Jacket pressure drop | 7.4 bar | 5.3 bar |

| Kept | Scaled | Held as built |
|---|---|---|
| contraction, L\*, area ratio, bell shape, channel count, helix angle | throat, channel width and height, manifold areas | liner thickness, roughness, corner radius, delivery pressure, number of elements |

`--channel-rule geometric` scales the channels with the throat radius. `velocity` scales them so that the coolant speed stays the same. The two agree when the chamber pressure does not change.

Resizing does not check the new design. The delivery pressure and the number of elements stay as they were, so open the result in the app and go through the stages.

At constant pressure the throat area follows the thrust, so the radius grows by \(\sqrt{5000/3000} = 1.291\). The software gives 1.291.

<a id="preset-reuse"></a>
### Reuse an injector

This finds the operating point of an injector you already have, on its own engine or on another one.

```bash
bsep preset reuse-injector configs/demo_3kN_40bar.yaml --p-fuel 55 --p-ox 47
bsep preset reuse-injector configs/demo_3kN_40bar.yaml --into five_kn.yaml --pc 40 --of 1.2
```

The flow area of each side is held. Give any two of chamber pressure, mixture ratio, flows and delivery pressures, and it solves for the rest. The output is that of a [predicted fire](test-day.md).

<a id="datasheet"></a>
<a id="datasheet-bsep-datasheet-config-o-filepdf-bsep_simreportdatasheetpy"></a>
## Datasheet

```bash
bsep datasheet configs/demo_3kN_40bar.yaml
```

<figure markdown>
![The one-page datasheet of the demo engine](../img/app/datasheet.webp)
<figcaption>The datasheet of the demo engine, one landscape A4 page.</figcaption>
</figure>

It holds performance, dimensions, wall temperatures, spare pressure, structural margins and print checks. Every row has a status for this engine, the evidence for the model and a source.

The first row, **Design checks**, is the verdict of `bsep run` on the same design. It names every failed check, the checks that are open and those that need a decision, also where the sheet has no row for them. Examples are the coolant burnout margin, the limits of a coating and a stretch of wall outside the cooling jacket. Pressure-part checks that are open are counted, without the fatigue life and the wall outside the jacket, which are named on their own. The row under Structures gives the same count. With `bsep report --datasheet` it holds the checks of start and stop as well.

Limits of the design on the throat, the exit, the length and the spare pressures (`limits.fuel_p_margin`, `limits.ox_p_margin`) stand in their rows. A least spare pressure counts in the check of `bsep run` too. It is 0 or more, and a file with a negative one is refused. A value outside its limit is printed bold and red. In the app a sheet says that it is old when the inputs have changed since.

Where the hot wall comes close to its limit it is [judged with the 2-D wall section](heat-wall-section.md#the-hot-wall-against-its-limit), and reads **NOT A CLEAR PASS** if that cannot be solved. A jacket with stations below the range of its correlation reads [NOT CHECKED](regen-cooling.md#coolant-reynolds-number).

| This engine | Meaning |
|---|---|
| input | set in the design, or geometry that follows from it |
| cross-checked | a hand calculation of this number agrees |
| validated | compared with a test of this engine |
| not compared with a test | everything else, including every wall temperature. This is the status UNVALIDATED |

If the design has a silica layer, the wall temperature is also given without it.

The column **Evidence for the model (1 to 5)** holds the [validation rank](../status/index.md) of the model behind the number in words, such as **4 Verified**. The report and the app take it from the same place (`bsep_sim/ranks.py`), so a number has one rank everywhere. A value set in the design file has a dash. It says nothing about this engine and is never drawn in a pass colour. The results of the cooling march have 4. The march was compared with measured heat flux, and no wall temperature was measured on a compared engine, as the source column says beside the wall temperature.

When the design gives the throat, as a radius or with an imported contour, the throat is the input and the thrust is the calculated value.

`bsep report CONFIG --datasheet` writes the same two files into the report folder without a second analysis of the design. The HTML sheet prints on one page as well.

<a id="report-pdf"></a>
<a id="report-pdf-bsep-report-config-pdf"></a>
## Report as PDF

`bsep report CONFIG --pdf` writes the full [design report](design-report.md) as a PDF.

## Limits

- The sensitivity is local. A result that curves needs a smaller step, and the CSV has a `curvature` column that shows it.
- An up-and-back channel layout needs an even number of channels, so its count cannot move by one.
