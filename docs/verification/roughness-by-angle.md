---
stage: make
facts:
  Compares: The roughness that the software gives each face of a printed channel with walls that NASA printed at several angles
  Result: Not run yet. The plan and its limit are below
  Not covered: Laser powder bed IN718. The walls were made by another process in another alloy
  Code: Not written yet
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

Not run yet.

## References

<!-- references -->
