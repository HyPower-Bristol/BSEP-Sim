# Validation

This section shows how far each model has been from measurements and from other codes.

Verification
:   The code solves its equations correctly. The evidence is an exact solution, a hand calculation or an independent code.

Validation
:   The equations describe a real engine. The evidence is measured data that were not used to build the model.

A model can pass the first and fail the second. No constant in the software has been adjusted to reduce any of the differences below.

## Compared with measurements

<figure markdown>
![Predicted divided by measured for every model with test data, grouped by stage](../img/figures/validation.svg){.diagram}
<figcaption markdown>Comparisons with measurements, grouped by stage. The [copper chamber](copper-chamber-tests.md), [printed channels](printed-channel-friction.md), [delivered thrust coefficient](performance-checks.md), [gas at the wall](../models/injector-wall-mixture.md) and [side loads](../models/nozzle-separation.md#side-loads) are not in the plot. A bar covers the 10th to 90th percentile of the points, or the full range when there are fewer than 20. The dot is the median. A red cross marks a model that failed and should not be used for a design.</figcaption>
</figure>

A model that agrees with its data sits on the line at 1. The scale is logarithmic, so twice too high and twice too low are the same distance from the line.

Most of the spread is on the cooling side. The gas-side heat flux and the coolant temperature rise are both predicted too high, which means that the real wall is probably cooler than the software says. No one has measured a hot-wall temperature to confirm it.

Four rows need more than the plot shows.

- **Four 2026 engines** and **temperature rise at start-up** use data that belong to other teams. Only the range is published.
- **Engine 4** reached 70 to 73 % of ideal c\*. Its spread comes partly from how the gas temperature is corrected for that, so it does not validate the cooling march.
- **Spray angle, exit** uses a formula that was chosen after seeing these data.
- **LOx coolant** covers the 43 points between 5.45 and 7.41 MPa. The correlation that the software uses for LOx was fitted to the same data, so it has no row here.

<details markdown>
<summary>The numbers behind the plot</summary>

| Stage | Result | Test data | Points | Low | Median | High |
|---|---|---|---:|---:|---:|---:|
| Cooling | [Coolant temperature rise](../models/regen-cooling.md) | four 2026 engines, blind |  | 1.31 |  | 3.10 |
| Cooling | [Coolant temperature rise](e4-regen.md) | Engine 4 hot fires | 4 | 2.24 | 3.88 | 7.07 |
| Cooling | [Temperature rise at start-up](../models/transient-regen.md) | five cases, blind |  | 1.15 |  | 1.91 |
| Cooling | [Wall heat flux, Bartz](../models/heat-gas-side.md) | heated air | 814 | 1.18 | 1.75 | 2.37 |
| Cooling | [Wall heat flux, Bartz](bartz-calorimeter.md) | LOx and GOX with ethanol | 139 | 0.94 | 1.32 | 2.00 |
| Cooling | [Wall heat flux, 2-D edge](gas-wall-validation.md) | heated air | 700 | 0.76 | 0.95 | 1.37 |
| :mark-fail: Cooling | [Effect of a fuel film](../models/heat-film.md) | platelet injector | 41 | 0.33 | 0.55 | 0.69 |
| :mark-fail: Cooling | [Effect of a fuel film](../models/heat-film.md) | triplet injector | 28 | 0.62 | 0.80 | 0.91 |
| :mark-fail: Cooling | [LOx coolant, Dittus-Boelter](../models/heat-coolant-oxygen.md) | heated tubes | 43 | 1.00 | 1.77 | 3.93 |
| :mark-fail: Cooling | [LOx coolant, Case 21](../models/heat-coolant-oxygen.md) | heated tubes | 43 | 1.26 | 1.53 | 2.44 |
| :mark-fail: Cooling | [LOx coolant, Taylor](../models/heat-coolant-oxygen.md) | heated tubes | 43 | 0.69 | 0.98 | 2.04 |
| Cooling | [IPA viscosity](../models/props-ipa-transport.md) | 273 to 403 K | 51 | 0.86 | 0.94 | 1.00 |
| Cooling | [IPA conductivity](../models/props-ipa-transport.md) | 293 to 323 K | 6 | 1.00 | 1.01 | 1.01 |
| Nozzle and chamber | [Throat discharge coefficient](../models/nozzle-discharge.md) | throat curvature 2 or more | 6 | 1.00 | 1.01 | 1.01 |
| Nozzle and chamber | [Separation pressure](../models/nozzle-separation.md) | bell nozzles, hot fire | 24 | 0.95 | 1.03 | 1.61 |
| Nozzle and chamber | [Wall pressure, 1-D](../models/nozzle-separation.md) | area ratio 100 to 1,000 | 68 | 0.34 | 0.38 | 0.49 |
| Structure | [Fatigue life, IN718](../models/structures-chamber.md) | wrought bar at 300 K | 12 | 0.50 | 0.82 | 2.25 |
| Structure | [Chamber life, copper](../models/structures-chamber.md) | fired cylinders | 14 | 0.13 | 0.65 | 1.85 |
| Injector | [Discharge coefficient](../models/injector-swirl.md) | water, three elements | 3 | 1.06 | 1.19 | 1.27 |
| :mark-fail: Injector | [Discharge coefficient](../models/injector-swirl.md) | water, inlet count not published | 15 | 1.17 | 1.19 | 1.21 |
| Injector | [Flow area](../models/injector-swirl.md) | Engine 4 hot fires | 4 | 0.97 | 1.02 | 1.08 |
| :mark-fail: Injector | [Spray angle, free surface](../models/injector-swirl.md) | water, atmospheric | 5 | 1.14 | 1.43 | 1.67 |
| Injector | [Spray angle, exit](../models/injector-swirl.md) | water, atmospheric | 5 | 0.89 | 0.96 | 1.02 |
| :mark-fail: Injector | [c\* efficiency](../models/injector-cstar-model.md) | Engine 4 hot fires | 4 | 1.36 | 1.46 | 1.60 |
| Injector | [Acoustic frequencies](../models/stability.md) | published test chambers | 5 | 1.03 | 1.10 | 1.27 |
| Vehicle | [Centre of pressure](../models/flight.md) | wind tunnel, sounding rocket | 20 | 0.99 | 1.02 | 1.05 |
| Vehicle | [Axial force](../models/flight.md) | wind tunnel, sounding rocket | 22 | 0.56 | 0.84 | 1.05 |

Low and high are the ends of the bar. A red cross in the first column marks a failed model. The numbers come from the residual files in `data/validation/` and `data/verification/`, and `docs/tools/figures.py` works them out again.

</details>

These are the differences on the engines and rigs that were tested. They are not uncertainty bands for a new engine.

### Models that failed

| Model | What happened | What to do |
|---|---|---|
| [Fuel film cooling](../models/heat-film.md) | over-predicted the benefit with one injector and gave the wrong sign with another | do not take credit for a film |
| [Predicted c\* efficiency](../models/injector-cstar-model.md) | gave 0.98 and 0.99 for fires that measured 0.70 and 0.73 | keep the efficiency as an input |
| [Fires to failure of NASA copper chambers](copper-chamber-life.md) | 75 and 267 fires against 177 for OFHC copper, 590 and 1475 against 679 for NARloy-Z, with two hardening laws. Failed | use both laws as the two ends of an order of size |
| [Roughness by print angle](roughness-by-angle.md) | 0.22 to 0.83 times the roughness of walls by directed energy deposition. Failed | give your own values for that process |
| [Bartz with a published soot layer](copper-chamber-tests.md) | gave 57 % less heat flux than a copper chamber with LOx and RP-1 measured | do not add a soot layer on top of Bartz for RP-1 |
| [Friction of printed channels](printed-channel-friction.md) | 1.43 or 1.14 times the measured pressure drop as built, by the roughness value that is used. Open, read as a fail | keep a margin on the jacket pressure drop and say how the roughness was filtered |
| [Nozzle side load, published screen](../models/nozzle-separation.md#side-loads) | up to 20 times below the loads measured on three small nozzles | read the ceiling beside it, which is a bound |
| [Coolant coefficient of the march](registry.md#coolant-coefficient) | corrected CFD of a channel gives 1.81 to 2.06 times the coefficient at the throat, against a limit of 0.91 to 1.54. No measurement is involved | the march reads the wall hotter than this CFD does, so do not lower a margin because of it |
| [LOx coolant correlations](../models/heat-coolant-oxygen.md) | three of them failed on oxygen data near the pressure of interest | treat LOx cooling as UNVALIDATED |

## Not validated

These results have no measured data behind them. The software marks them UNVALIDATED.

- The hot-wall temperature of any fired engine.
- Gas-side heat flux for LOx and alcohol above 26 bar.
- Life, proof and burst of a printed IN718 chamber.
- Chug limits and high-frequency stability for LOx and IPA.
- Injector elements other than the coaxial swirl element.
- Thrust with a separated nozzle, and side loads of a small rocket engine. Three small test nozzles were compared and the published screen failed.
- Decomposition and coking of IPA in the jacket.
- Critical heat flux of IPA. The correlation was fitted to ethanol and has only been compared with the data it came from.

## Compared with other codes

| Result | Compared with | Difference | Details |
|---|---|---|---|
| Ideal performance | RPA | within 0.07 % | [RPA](tca-rpa-crosscheck.md) |
| Hottest point of the wall | 2-D finite elements on a ring section | the march reads 28 K low on the demo engine and up to 74 K low on the examples. Under wide ribs elsewhere in the wall it reads up to 235 K low, and the [limit checks count that](../models/heat-wall-section.md#the-hot-wall-against-its-limit) | [Wall in two dimensions](wall-2d-conduction.md) |
| Stress on the hot face at the throat | 2-D finite elements | the check reads 4 % low | [Wall in two dimensions](wall-2d-conduction.md) |
| Injector sizes and feed pressures | separate script | equal to the printed digits | [Injector results by hand](../models/injector-checks.md) |
| Limits of repeated yielding | exact Bree diagram | growth within 1.8 %, yielding back and forth within 2.8 % | [Repeated fires](cyclic-fea.md) |
| Flow split between channels | OpenFOAM | within 1.8 % for every branch, against a limit of 1.5 % | [Manifold CFD](manifold-cfd-results.md) |
| Pressure lost in a manifold | OpenFOAM | the CFD is 3.0 to 5.7 % above on one ring, outside its limit of 2 %, and 1.9 to 3.1 % on another | [Manifold CFD](manifold-cfd-results.md) |
| Gain of a ring with two ports | OpenFOAM | the spread falls by 1.5 points, against a mesh difference of 0.4. The ring of least volume misses its pressure limit | [Ring shape](manifold-optimisation.md) |
| Thrust and mass flow of the demo nozzle and three others | OpenFOAM | within 0.2 %, against a limit of 1 % | [Nozzle and plume CFD](plume-cfd.md) |
| Gain of the bell chosen for a longer engine | OpenFOAM | 1.31 %, against 1.30 % from the 2-D nozzle flow | [Chosen bell](bell-cfd.md) |
| First shock of a free air jet, OpenFOAM | measured in NASA TR R-6 | a sonic jet 1.3 % off. Jets at Mach 1.5, 2 and 2.5 are 9.9, 17 and 19 % off and **failed** the limit of 5 %. One at Mach 3 is 3.4 % off | [Nozzle and plume CFD](plume-cfd.md) |
| First shock of 45 air jets, 2-D nozzle flow | measured in NASA TR R-6 | 80 % within 10 %, **failed** its limit of 90 % | [Nozzle and plume CFD](plume-cfd.md) |

[Hand calculations](hand-calcs.md) compares 72 results with a textbook formula. 65 line up and 7 differ for a stated reason.

## Removed results

Earlier versions of this manual had more write-ups. The manual now uses the demo engine throughout, so results on another geometry were taken out. In the table that geometry is called the test case. Its files stay in the repository for anyone who wants to repeat the work. Some of the results were wrong or had failed their own test, and they are listed here so that nobody takes their absence for a pass.

| Removed | Result | Why |
|---|---|---|
| CFD of the gas side of a rocket chamber | **withdrawn** | the turbulent Prandtl number was 1.0 where 0.85 applies, so the heat transfer was too low. The gas constant was wrong too |
| CFD of the coolant channel, and of its shapes | **withdrawn** | the solver created heat at the coolant wall, and the turbulent Prandtl number was wrong |
| 3-D channel sector in Abaqus | first runs partly **withdrawn**, then corrected | heat could not pass between the side faces. It used the test case. [What is left](abaqus-3d-sector.md) |
| Wall section in Abaqus and MATLAB | agreed within 0.22 K and 0.51 % in stress | it used the test case. [What is left](abaqus-wall-cell.md) |
| Break-up of a liquid sheet by particle methods (SPH) | **failed** | two programs did not reproduce the pressure inside a still drop. A third was 38 % high on a coarse grid. No sheet was run |
| CFD of a swirl element | the discharge coefficient came out 23 % above the measured one | one coarse mesh without the inlet holes. [Details](injector-cfd.md#cfd-of-an-element) |
| Hand calculations beside the CFD and the wall sections | 41 results, of which 3 did **not line up** | the CFD was withdrawn, and the wall sections used the test case |

The hand calculations went from 138 results to 71. The other 26 are what is left after removing results that repeated the same formulas on the test case and adding new ones. Of the 5 that did not line up, 3 belonged to the withdrawn CFD. The other 2 are pressure losses in the [manifold CFD](manifold-cfd-results.md). They are still on the page, and an entry loss that the first formula left out explains them. The one that does not line up now is new and concerns the [2-D nozzle flow](hand-calcs.md#does-not-line-up).

## Run the checks

```bash
bsep verify
```

This lists every check with its status, read from the data files. Checks on other teams' engines and queued CFD runs read PENDING in the public repository, because their data files are not in it. The [registry page](registry.md) explains each entry, and [Feature status](../status/index.md) gives every feature a rank from 1 to 5.
