---
stage: structure
facts:
  Compares: Fires to failure of copper thrust chambers that NASA fired until they cracked, with the wall section that is run fire by fire
  Result: FAILED for both hardening laws. Each is inside a factor of 2 for one metal and just outside for the other. Perfect plasticity predicts too few fires, linear hardening too many
  Not covered: Creep, the third copper alloy (no properties are held), and IN718
  Code: "`tools/validate_copper_chambers.py`, results in `data/validation/copper_chamber_life.csv`, tests in `tests/test_copper_chamber_life.py`"
---
# Copper chambers fired to failure

NASA fired small cylindrical chambers with hydrogen and oxygen until the hot wall cracked. The [ratcheting model](../models/structures-ratcheting.md) runs a section of a wall fire by fire. This page asks whether it gives the number of fires.

## Plan, written before the first run

**Tests.** [@quentmeyer1977experimental], Table I. 72 channels 1.69 mm wide and 1.27 mm high, wall 0.889 mm, cycles of 3.5 s. Eleven chambers of OFHC copper lasted 56 to 817 fires, median 177. One more had a cooler wall and did not fail, and is left out. Three of NARloy-Z lasted 556, 679 and 688.

**Input.** Heat transfer, temperatures, pressures and the times of the cycle from Table I of [@arya1991nonlinear], which are those of the tests. Metal properties from [@esposito1975thrust]. Closeout 4.95 mm of the same metal, rib 1.27 mm.

**Outside the property data.** They start at 294 K, and the wall goes down to about 30 K between fires. Strength, modulus and conductivity are held at their 294 K values there, which makes the cold metal too weak. The expansion below 294 K follows the formula in Table II of [@arya1991nonlinear].

**Runs.** Ten fires, with the perfectly plastic and the linear kinematic law. No constants of the nonlinear law are held for these metals, so it is not run.

**Predicted life.** The smaller of two numbers for each law:

1. Fatigue: the fires at which the total strain range of the hot face in the last fire meets the published fatigue curve of the metal at 810 K (NASA CR-165585).
2. Thinning: the thinning in the last fire, carried on until the wall is so thin that the coolant pressure bends it through at the tensile strength of the hot face, \( t = l \sqrt{\Delta p / (4 S_u)} \).

**Limits.** For each metal the predicted life has to be within a factor of 2 of the median of the tests, and NARloy-Z has to outlast OFHC copper. The first law that is outside for either metal has failed. Nothing is changed after the first run except mistakes, which are listed.

## Result

`python tools/validate_copper_chambers.py`

| Metal | Fires in the tests, median and range | Perfectly plastic | Linear kinematic |
|---|---|---:|---:|
| OFHC copper, 11 chambers | 177, 56 to 817 | 75, **outside** (0.43 of the median) | 267, inside (1.5 times) |
| NARloy-Z, 3 chambers | 679, 556 to 688 | 590, inside (0.87) | 1475, **outside** (2.2 times) |

**Both laws FAILED**, because a law had to be inside for both metals. The order of the metals is right with both. The medians of the tests lie between the two laws, which is what the [theory](../models/structures-ratcheting.md) expects: perfect plasticity ratchets too much and linear hardening too little.

| Law and metal | Fires by fatigue | Fires by thinning | Thinning in each fire |
|---|---:|---:|---:|
| Perfectly plastic, OFHC | 75 | 122 | 5.5 µm |
| Perfectly plastic, NARloy-Z | 1240 | 590 | 1.3 µm |
| Linear kinematic, OFHC | 267 | 1122 | 0.6 µm |
| Linear kinematic, NARloy-Z | 1475 | 2901 | 0.3 µm |

The chambers failed by thinning. For OFHC copper the number that decided is fatigue, so there the right order of size came from the wrong cause.

**Hot wall.** The section reaches 829 K in OFHC copper and 847 K in NARloy-Z. The fatigue curves were measured at 810 K.

**Mesh and number of fires.** A mesh with about three times as many elements moves every life by at most 10 %. With perfect plasticity 5, 10 and 20 fires give the same. With linear hardening the thinning is still slowing down after 20 fires, so its life by thinning is only a lower value.

### Looked at afterwards

This was not in the plan, so it has no limit and confirms nothing. Two chambers of each metal with 60 channels and a shorter cycle were cut open after they failed ([@hannum1979some], Table I). Their walls had lost, in each fire:

| Metal | Measured | Perfectly plastic | Linear kinematic |
|---|---|---:|---:|
| OFHC copper | 3.0 and 3.1 µm | 5.5 µm | 0.6 µm |
| NARloy-Z | 1.0 and 1.6 µm | 1.3 µm | 0.3 µm |

## What it means for a design

- The thinning of a wall from this model is an order of size. Take both laws, and read them as the two ends.
- Nothing here says how IN718 behaves. The metals, the temperatures and the way of failing differ.
- Constants of the nonlinear law for copper from cold to 850 K would be the next step. None were found in the sources that could be opened.

## References

<!-- references -->
