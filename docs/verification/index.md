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
<figcaption>Every comparison with measurements that the repository holds. A bar covers the 10th to 90th percentile of the points, or the full range when there are fewer than 20. The dot is the median. A red cross marks a model that failed and should not be used for a design.</figcaption>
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
| :mark-fail: Injector | [c\* efficiency](../models/injector-cstar-model.md) | Engine 4 hot fires | 4 | 1.37 | 1.48 | 1.64 |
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
| [Predicted c\* efficiency](../models/injector-cstar-model.md) | gave 0.998 for an engine that measured 0.61 to 0.73 | keep the efficiency as an input |
| [LOx coolant correlations](../models/heat-coolant-oxygen.md) | three of them failed on oxygen data near the pressure of interest | treat LOx cooling as UNVALIDATED |

## Not validated

These results have no measured data behind them. The software marks them UNVALIDATED.

- The hot-wall temperature of any fired engine.
- Gas-side heat flux for LOx and alcohol above 26 bar.
- Life, proof and burst of a printed IN718 chamber.
- Chug limits for LOx and IPA.
- Side loads and thrust with a separated nozzle.
- Decomposition and coking of IPA in the jacket.
- Critical heat flux of IPA. The correlation was fitted to ethanol and has only been compared with the data it came from.

## Compared with other codes

| Result | Compared with | Difference | Details |
|---|---|---|---|
| Ideal performance | RPA | within 0.07 % | [RPA cross-check](tca-rpa-crosscheck.md) |
| Bartz heat flux at the throat | RPA's own Bartz | BSEP-Sim is lower. RPA is 36 % higher, for reasons given there | [RPA cross-check](tca-rpa-crosscheck.md) |
| 2-D wall temperature and stress | Abaqus | 0.22 K and 0.12 % | [Abaqus wall cell](abaqus-wall-cell.md) |
| 2-D wall temperature and stress | MATLAB | 0.17 K and 0.51 % | [Wall 2-D FE](wall-2d-conduction.md) |
| Flow split between channels | OpenFOAM | the pattern agrees. The pressure loss is 13 to 15 % higher in the CFD and the meshes did not converge | [Manifold CFD](manifold-cfd-results.md) |
| Coolant heat transfer | OpenFOAM | withdrawn. The first runs had a set-up error | [Coolant CHT](coolant-cht.md) |
| Gas-side heat flux | OpenFOAM | withdrawn. The first runs had a set-up error | [Gas-side 2-D CFD](gas-side-cfd.md) |
| 3-D channel plasticity | Abaqus | part of the first run is withdrawn | [Abaqus 3-D sector](abaqus-3d-sector.md) |

[Hand calculations](hand-calcs.md) compares 138 results with a textbook formula. 105 line up, 28 differ for a stated reason and 5 do not line up.

## Run the checks

```bash
bsep verify
```

This lists every check with its status, read from the data files. Checks on other teams' engines and queued CFD runs read PENDING in the public repository, because their data files are not in it. The [registry page](registry.md) explains each entry, and [Feature status](../status/index.md) gives every feature a rank from 1 to 5.
