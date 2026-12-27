---
facts:
  Gives: Published measurements to test the software or your own CFD against
  Status: Each entry says whether it has been used
moved:
  gas-side-and-nozzle: [cheap-checks-first-hours-no-combustion-no-new-geometry, hot-gas-side-and-nozzle]
  coolant-side: [coolant-side-conjugate-heat-transfer]
  chambers-fired-to-failure: [structure-fea]
  plume-manifold-and-injector: [plume-separation-manifold-injector]
  how-to-use-a-case: [already-used-not-repeated-here, suggested-run-order, what-this-page-does-not-say]
---
# Published test cases

Measurements from other people's rigs that are open to use. Those marked as used are compared with the software on the page linked.

## How to use a case

1. Build the case as published, with its own shape, fluid and conditions.
2. Write down what would count as a pass.
3. Run it before you look at the measured result.
4. Report the difference as it is and adjust nothing.

## Gas side and nozzle

| Source | What was measured | Used |
|---|---|---|
| [@back1965convective] | heat flux and wall pressure on a cooled nozzle, heated air, 44 runs | [Bartz](../models/heat-gas-side.md#validation), [boundary layer](gas-wall-validation.md), [CFD](gas-side-cfd.md) |
| [@masters1988high] | throat heat flux of a copper chamber burning LOx and RP-1 | [Copper chambers](copper-chamber-tests.md) |
| [@schoenman1983combustion] | heat flux in a chamber burning LOx and ethanol | [Bartz](bartz-calorimeter.md) |
| [Masters 1988](https://ntrs.nasa.gov/citations/19890006608) | throat heat flux of a copper chamber burning LOx and RP-1 | [Copper chambers](copper-chamber-tests.md) |
| [@boldman1970heat] | heat transfer on smooth and sandblasted nozzle walls | [CFD](gas-side-cfd.md#rough-walls), smooth wall failed |
| [Boldman 1966](https://ntrs.nasa.gov/citations/19660010301) | boundary layer in a nozzle with a controlled inlet | no |
| [Jankovsky 1999](https://ntrs.nasa.gov/citations/19990051032) | hydrogen engine with area ratios up to 1,025 | no |
| [Coleman, rough plates](https://ntrs.nasa.gov/citations/19920006135) | heat transfer and friction on five rough plates | no |

## Coolant side

| Source | What was measured | Used |
|---|---|---|
| [@gradl2025directed] | pressure drop of 45 printed channels with water | [Printed channels](printed-channel-friction.md) |
| [Fagherazzi 2023](https://www.mdpi.com/2226-4310/10/4/403) | printed nozzle cooled with water, hot fires | no |
| [Sturgis and Mudawar 1999](https://engineering.purdue.edu/mudawar/files/articles-all/1999/1999_1.pdf) | heat transfer in a curved rectangular channel | no |
| [Friedman 1966](https://ntrs.nasa.gov/citations/19660011645) | hydrogen in a heated tube near its critical pressure | no |
| Lopata, MIT thesis, 1998 | wall temperature and heat flux of a heated ethanol tube, to 125 MW/m² | [Ethanol tube](ethanol-tube-check.md), failed |
| [Gradl 2025](https://ntrs.nasa.gov/citations/20250001477) | area, roughness and friction of 45 printed channels, water | [Printed channels](printed-channel-friction.md) |
| [RP-1 tube, NASA Glenn](https://ntrs.nasa.gov/citations/20050204031) | rating of fuels by deposit, no heat transfer coefficient | no use as a coolant test |

The printed nozzle of Fagherazzi would help most, because its channels are real ones and the properties of water are well known.

## Chambers fired to failure

| Source | Hardware | Result |
|---|---|---|
| [Quentmeyer 1977](https://ntrs.nasa.gov/citations/19770024295) | 22 chambers with copper-alloy liners, hydrogen and oxygen at 41 bar, 54 MW/m² at the throat | cracked at the throat after 56 or 58 to 944 fires. One lasted 2,044 without a crack |
| [Hannum and Price 1981](https://ntrs.nasa.gov/citations/19810011648) | five chambers with three alloys, 60 channels, 41 bar | cracked after 154 to 301 fires |

The liner got thinner with every fire, bulged into the chamber and tore. The [thinning method](../models/structures-chamber.md#thinning) was compared with 14 of the first set, whose lives its authors knew. The last digit of the lowest life of that set, cylinder 42, cannot be read with certainty in the scan. It is 58 here and 56 in the data of that comparison, and neither has been preferred. The number of fires did not follow from strain tests on bars, so do not use these as a simple fatigue curve. The tables are in `data/verification/external_benchmarks/`. The [repeated-fire model](cyclic-fea.md) has not been run on them.

## Plume, manifold and injector

| Source | What was measured | Used |
|---|---|---|
| [Ahn and Lee 2019](https://www.jafmonline.net/article_849_b93aea50821253aa53b4e707a4c0a0bf.pdf) and [@yoon2018swirl] | flow and spray angle of swirl elements on water | [Swirl elements](injector-cfd.md) |
| [Heated jets, NASA](https://ntrs.nasa.gov/citations/20230006779) | speed in a jet at a pressure ratio of 2 | no |
| [Manifold with nine tubes](https://link.springer.com/article/10.1007/s13369-020-04691-4) | share of the flow in each tube, on water | no |

## Opened and not used

| Source | Why |
|---|---|
| [Price 1986](https://ntrs.nasa.gov/citations/19870004993) | rib temperatures of a LOx-cooled copper chamber. The channel sizes are only in AIAA 78-1035. Its soot thickness is used |
| [NASA GRCop chambers, 2021](https://ntrs.nasa.gov/citations/20210018268) | heat load and pressure drop are scaled, and no channel sizes are given |
| [Kasperovich and others, 2021](https://doi.org/10.1016/j.matdes.2021.109858) | shape and roughness of printed channels against the print direction, open access. It gives no friction. Its roughness is used in [Roughness of printed channels](../models/heat-roughness-orientation.md) |
| [NASA calorimeter, 2025](https://ntrs.nasa.gov/citations/20240015605) | a rotating detonation engine, which the software does not model |

## Papers that would help

If you can open one of these, tell us in an issue what tables it holds.

| Paper | For |
|---|---|
| Spencer, Rousar and Price 1978, AIAA 78-1035 | channel sizes of the LOx-cooled chamber, which would test the whole cooling march |
| Snyder and others 2016, 10.1115/1.4032168 | friction of printed channels by print angle |

## References

<!-- references -->
