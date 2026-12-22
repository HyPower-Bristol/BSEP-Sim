---
stage: structure
facts:
  Compares: Three wall checks that had no second opinion yet, each with a separate calculation or separate tests
  Result: Not run yet. The plan and its limits are below
  Not covered: A fired wall. None of the three is a validation of a chamber
  Code: Not written yet
---
# Second opinions on three wall checks

Three results of the Structure stage worked but had only their own tests. This page compares each with something that was made separately.

## Plan, written before the first run

Engine: the demo, `configs/demo_3kN_40bar.yaml`. Stations: the hottest one and the throat.

### Stress during start-up

The program takes the wall temperatures of its start-up run, which knows only the depth direction, and puts them into closed formulas at each moment.

**Second opinion.** A finite-element section of the wall with ribs and closeout, given the same heat transfer, gas temperature, coolant temperature and pressures over time. It works out its own temperatures in two directions and its own elastic stress.

The limits hold at every moment with at least 30 % of the chamber pressure, middle of the channel:

- rise of the hot face over the start temperature: within 10 %
- equivalent stress at the hot face: within 25 %

### Fatigue life of the wall over a channel

The program gets the strain range from the procedure of NASA CR-165585 and the life from the strength of the metal.

**Second opinion.** The strain range of the last of three fires in the cyclic finite-element section, with the same life curve.

Set before the first run: the strength table of the demo has no reduction of area, which the life curve needs, so both sides use 20 % here, the lowest value of the wrought table near these temperatures (1500 °F). The first choice was the strength table `wrought_SM_T19`. It ends at 1089 K, below this hot wall, and the program gave no life with it. That was corrected before any fatigue number was seen. The strain compared is the larger of the ranges around and along the wall, at the hot face in the middle of the channel, without the free thermal part. The program's number is a mean over the wall thickness.

The limits are: strain range within 30 %, life within a factor of 2.

### Strength of printed IN718

The program scales the wrought strength with ratios from [@li2024lpbf718ht] and one other paper.

**Second opinion.** Room-temperature tests of printed IN718 by NASA, which the program does not use: Marshall (NTRS 20150016246, several machines, four states of heat treatment) and Glenn (NTRS 20180004161, 16 powders).

The limits are: yield and tensile strength of the state with the nearest heat treatment within 10 % of the mean of the tests. A state without a match in the tests is not checked. Room temperature only, so nothing is said about the hot wall.

A comparison outside its limit has failed and is reported so. Nothing is changed after the first run except mistakes, which are listed.

## Result

Not run yet.

## References

<!-- references -->
