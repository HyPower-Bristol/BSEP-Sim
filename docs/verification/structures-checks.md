---
stage: structure
facts:
  Compares: Three wall checks that had no second opinion yet, each with a separate calculation or separate tests
  Result: Inside the limits. Start-up stress is 7 % low to 16 % high, fatigue life 1.1 times, printed strength up to 6 % high
  Not covered: A fired wall. Printed strength was compared for one heat treatment, at room temperature only
  Code: "`tools/check_structures.py`, results in `data/verification/structures_checks_*.csv`, tests in `tests/test_structures_second_opinions.py`"
---
# Second opinions on three wall checks

Three results of the Structure stage worked but had only their own tests. This page compares each with something that was made separately.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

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

`python tools/check_structures.py`

### Stress during start-up

Program over finite elements, 99 moments from 0.10 s to 5.0 s at each station:

| Station | Rise of the hot face | Equivalent stress | Verdict |
|---|---|---|---|
| Hottest | 0.94 to 0.98 | 0.94 to 1.16 | inside |
| Throat | 0.94 to 0.98 | 0.94 to 1.16 | inside |

| Time, s | Chamber pressure | Hot face, program and finite elements, K | Stress, program and finite elements, MPa |
|---:|---:|---|---|
| 0.10 | 40 % | 641 and 658 | 1050 and 1090 |
| 0.25 | 100 % | 1004 and 1050 | 1840 and 1960 |
| 0.50 | 100 % | 1133 and 1160 | 2110 and 2050 |
| 5.0 | 100 % | 1163 and 1192 | 2150 and 1860 |

The stresses are elastic and far above yield, as in the screen itself. In the first 0.3 s the program is on the unsafe side by up to 7 %, because its wall runs up to 45 K colder. The middle of a channel is hotter than the mean that the program works with. Later it is on the safe side.

**Mistakes corrected.** The first run gave a rise of 1.19 times at 0.10 s, outside the limit. The finite elements had been given a constant gas temperature. The oxidiser leads in this start, so the mixture and the gas temperature change, and the plan asked for the same gas temperature on both sides. No other input was changed.

Both sides scale the whole heat transfer with chamber pressure, the fixed silica layer included. At part pressure that is an approximation which this comparison cannot see.

### Fatigue life of the wall over a channel

| Station | Strain range, program and finite elements | Life, program and finite elements | Verdict |
|---|---|---|---|
| Hottest | 1.08 and 1.10 % | 3250 and 3030 fires | inside |
| Throat | 1.08 and 1.10 % | 3260 and 3020 fires | inside |

The first run gave 1.05 % and 4000 fires, with the hot face of the cooling run at 1163 K. The program now takes the hottest metal of the [2-D wall section](../models/heat-wall-section.md), 1191 K. The finite elements had that temperature from the start.

Only the strain range is tested here. The life curve is the same on both sides, and it knows nothing about creep, gas attack or a printed surface. The [copper chambers](copper-chamber-life.md) show how far a life from such a model can be off.

### Strength of printed IN718

One state of the program has a match in the tests: hot isostatic press, solution near 1060 °C and ageing at 760 and 650 °C (`lpbf_HIP_HT_Sufiiarov2022`).

| Tests at room temperature | Yield, test and program, MPa | Tensile strength, test and program, MPa | Verdict |
|---|---|---|---|
| Marshall, 2 machines, 20 bars | 1152 and 1156 | 1383 and 1380 | inside |
| Glenn, ground surface, 17 bars | 1139 and 1156 | 1364 and 1380 | inside |
| Glenn, surface as printed, 16 bars | 1087 and 1156 | 1307 and 1380 | inside, 6 % high |

This is a weak check, for three reasons:

- At this temperature the program takes nothing off the wrought strength in this state. The tests confirm that, and say nothing about a state where it does take something off.
- The weakest single bar yielded at 999 MPa, 14 % below the program. The program has no scatter and does not know the surface.
- As built, solution treated only and the 980 °C treatment have no match in these tests, and no temperature above ambient has one either. They are not checked.

## References

<!-- references -->
