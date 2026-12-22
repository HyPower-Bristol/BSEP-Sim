---
stage: structure
facts:
  Compares: Fires to failure of copper thrust chambers that NASA fired until they cracked, with the wall section that is run fire by fire
  Result: Not run yet. The plan and its limits are below
  Not covered: Creep, the third copper alloy (no properties are held), and IN718
  Code: "`tools/validate_copper_chambers.py`"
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

Not run yet.

## References

<!-- references -->
