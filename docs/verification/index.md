# Validation

This section shows how far each model has been from measurements and from other codes.

Verification
:   The code solves its equations correctly. The evidence is an exact solution, a hand calculation or an independent code.

Validation
:   The equations describe a real engine. The evidence is measured data that were not used to build the model.

A model can pass the first and fail the second. No constant in the software has been adjusted to reduce any of the differences below.

## Compared with measurements

| Model | Measured data | Result | Details |
|---|---|---|---|
| Cooling march | Coolant temperature rise of four engines from 2026, blind | 1.31 to 3.10 times too high, never low | [Cooling march](../models/regen-cooling.md#validation) |
| Cooling march | Engine 4 hot fires | 2.2 to 7.1 times too high. The engine reached 70 to 73 % of ideal c\*, so this does not validate the march | [Engine 4](e4-regen.md) |
| Start-up transient | Temperature rise in five cases | 1.15 to 1.91 times too high | [Start-up and shutdown](../models/transient-regen.md) |
| Gas-side convection (Bartz) | Heated air, 814 stations | median 1.38 times in the convergent, 1.93 at the throat, 1.83 in the divergent | [Bartz](bartz-calorimeter.md) |
| Gas-side convection (Bartz) | LOx and ethanol calorimeter, 139 points | median +32 %, 10th to 90th percentile −6 to +100 % | [Bartz](bartz-calorimeter.md) |
| Euler-edge heat flux | Heated air, 700 stations | mean error +1.8 %, mean absolute error 19 % | [Gas-side heat flux tables](gas-wall-validation.md) |
| Swirl injector discharge coefficient | Water flow through four elements | +6 to +27 % with the friction model | [Swirl elements](../models/injector-swirl.md) |
| Swirl injector spray angle | Water flow | +18 to +29° for the free-surface formula, −7.2 to −4.8° for the exit-angle formula, which was chosen after seeing these data | [Swirl elements](../models/injector-swirl.md) |
| Throat discharge coefficient | Nozzles with a throat curvature ratio of 2 or more | +0.004 to +0.007 | [Throat discharge](../models/nozzle-discharge.md) |
| Flow separation | Bell nozzles | mean absolute error 23 to 26 % for every criterion | [Separation](../models/nozzle-separation.md) |
| IPA viscosity | Liquid from 273 to 403 K, 51 points | −17.5 to +7.9 % | [IPA transport](../models/props-ipa-transport.md) |
| IPA conductivity | 293 to 323 K, six points | +0.09 to +1.37 % | [IPA transport](../models/props-ipa-transport.md) |

The Bartz and injector rows are medians and ranges of the differences themselves. They are not uncertainty bands for a new engine.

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
