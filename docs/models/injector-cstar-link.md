# c* efficiency: the input against sources and the prediction

**Code:** `bsep_sim/injector/cstar_link.py`, `bsep_sim/injector/efficiency.py`. **Tests:** `tests/test_injector_cstar_link.py`.

The c* efficiency of a design, `operating.eta_cstar`, is an input. The injector decides most of it, and no model here predicts it well enough to replace the input. The Injector page and `bsep injector CONFIG --cstar` put the input beside what is known for the chosen element.

## What is compared

| Row | Meaning |
|---|---|
| Input | `operating.eta_cstar`, used by every other result |
| Reported | values held sources give for the same [element type](injector-types.md), with source, propellants and pressure |
| Mixing efficiency that alone gives the input | the element mixing efficiency E_m at which the two-stream mixing loss equals the input, with complete vaporisation |
| Predicted | LOx/IPA bi-swirl elements only: the [c* model](injector-cstar-model.md) with its error on the held engine tests |

E_m splits the gas into a stream at O/F times E_m and a stream at O/F divided by E_m. The loss is the mass-weighted c* of the two streams over c* at the mean O/F. E_m is what a cold-flow mixing test measures, so the row is a target for that test. If vaporisation is also incomplete, the element needs a higher E_m than shown.

## Reported values

| Type | Range | Basis |
|---|---|---|
| `coax_swirl` | 0.70 to 0.73 | E4, 5 elements, LOx/IPA, 14 to 20 bar, 2 fires. A LOx surge and a fuel-flow shortfall are on record |
| `single_swirl` | 0.90 to 0.96, one gas-fuelled element 0.984 | Hulka and Jones 2010, LOx/methane. Also listed for `coax_swirl` as the nearest type |
| `shear_coax` | 0.941 to 0.971 | same, Table I, gaseous methane, one element |
| `like_doublet` | 0.934 to 0.957 | Pavli 1979 Table III, LOx/RP-1, 41 bar. LOx/LNG 0.894 to 0.910. Hulka and Jones give 0.956 for LOx/liquid methane |
| `unlike_triplet` | 0.991 to 1.004 | Pavli 1979 Table III, LOx/RP-1, 41 bar. LOx/ethanol, 14 to 27 bar: energy release efficiency 0.918 to 1.008 |
| `pintle` | 0.83 to 0.95 | Calvignac et al., LOx/hydrogen, 13 bar |

No held source reports the other types. None of these values is for LOx/IPA at a high chamber pressure except E4, so they are UNVALIDATED for a new engine.

## The prediction

The model fails the engine tests it can be scored on. It predicts close to 1 where E4 measured 0.70 to 0.73. The page shows the error beside the value. Do not design to it. There is no prediction for other element types or propellants, for an external injector, or for IPA above its critical temperature of 508 K, where it has no surface tension.

## Hand check

Take c* = 1800 - 160 (O/F - 1.6)² as a made-up curve, O/F 1.6 and E_m 0.8. The two streams are at O/F 1.28 and 2.0. The share of the first that keeps the mean O/F is (1 + 1.28) / (1.8 × 2.6) = 0.4872. The c* values are 1783.6 and 1774.4 m/s, the mean is 1778.9 m/s and the efficiency is 0.98827. The code returns E_m = 0.800 for that efficiency.
