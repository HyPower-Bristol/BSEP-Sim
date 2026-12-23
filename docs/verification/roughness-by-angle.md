---
stage: make
facts:
  Compares: The roughness that the software gives each face of a printed channel with walls that NASA printed at several angles
  Result: FAILED. The curves give 0.22 to 0.83 times the measured roughness, and the other side is the rougher one. They must not be used for walls by directed energy deposition
  Not covered: Laser powder bed IN718. The walls were made by another process in another alloy
  Code: "`tools/check_roughness_angle.py`, results in `data/validation/roughness_by_angle.csv`, tests in `tests/test_published_round_4.py`"
---
# Roughness by print angle against printed walls

The software reads the roughness of each channel face from its angle to the build direction ([model](../models/heat-roughness-orientation.md)). The curves come from papers on laser powder bed IN718. This page looks for a measurement that was not used for them.

## What was looked for

| Wanted | Found |
|---|---|
| Pressure drop of printed IN718 channels at several build angles | none in a source that could be opened. The 45 channels of [printed channels on water](printed-channel-friction.md) all stand upright |
| Roughness of printed IN718 faces at several angles, apart from the papers behind the curves | none that could be opened |
| Roughness of printed walls at several angles in another process | NASA walls by laser powder directed energy deposition (NTRS 20210022811) |

## Plan, written before the values were read (2026-12-22)

- Compared: the default curve `composite` at the face angles of the NASA walls, against their mean surface roughness, for the upper and the lower side.
- Limit: every ratio of curve to measurement within a factor of 1.5, and the same side is the rougher one.
- Known beforehand: the summary of the source says that the upper side is the rougher one there. In the curves the lower side is. The second part of the limit is therefore expected to fail.
- What an outcome means: the process is another one, so a pass would not validate the curves for powder bed. A failure says that they must not be used for this process.

## Result

`python tools/check_roughness_angle.py`. Walls 1 mm thick, tilted by 0 to 45° from the build direction. Mean roughness in µm:

| Tilt | Upper side, measured and curve | Lower side, measured and curve |
|---:|---|---|
| 0° | 23.8 and 5.3 | 24.4 and 5.3 |
| 15° | 25.1 and 5.9 | 23.3 and 10.1 |
| 30° | 26.6 and 6.5 | 23.5 and 14.8 |
| 45° | 27.1 and 7.1 | 23.7 and 19.6 |

**FAILED**, both parts of the limit. The curves read 0.22 to 0.83 times the measured value over the 20 faces. In the measurement the upper side is the rougher one and the lower side hardly changes with the angle. The source says itself that this is the opposite of laser powder bed fusion.

Read as `points` of a design, too little roughness gives too little pressure drop, which is the unsafe side for the feed pressure.

## What stays open

The curves for powder bed IN718 are still UNVALIDATED. Two of them were made on different printers and differ by 2.4 times on a face at 135° (19.6 and 47.5 µm), so a design should carry both. A coupon with your own roof angle settles it.

## References

<!-- references -->
