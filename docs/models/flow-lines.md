---
stage: nozzle
facts:
  Shows: Where the gas goes and where it passes the speed of sound, on the [2-D gas field](fast-cfd.md)
  features: [D01]
  Known error: Sonic point at the wall within 0.01 throat radii on a round throat, and 0.02 to 0.03 too far upstream on a sharp one
  Not covered: Boundary layer and separation
  Used in: "Results, Heatmaps, Gas flow"
  Code: "`bsep_sim/nozzle/flow_lines.py`, tests in `tests/test_nozzle_flow_lines.py`"
---
# Streamlines and the sonic line

The lines on the flow field show how the gas is spread over the nozzle and how the sonic line bends at the throat.

In the app, open **Heatmaps** under Results, pick **Gas flow** and press **Run gas flow**. The **Streamlines and sonic line** box is ticked to start with. The thin lines hold 10, 25, 40, 55, 70, 85 and 95 % of the mass flow inside them. The thick line is Mach 1.

## Method

- For the streamlines, the mass flow is summed from the axis outwards across each radial grid line. A streamline joins the points with the same share inside. No path is followed step by step, so a line cannot drift out of the flow.
- The sonic line is the first point on each lengthwise grid line where the Mach number passes 1. It is flat at the axis by symmetry and is carried on straight to the wall.

One-dimensional flow has Mach 1 on the throat plane. In a real throat the gas at the wall is turned hard and passes Mach 1 early, and the gas on the axis passes it late. That curve is why the throat passes a little less than the 1-D flow ([discharge coefficient](nozzle-discharge.md)).

## Checks

[@back1965comparison] found the sonic point at the wall of two cooled nozzles from the wall pressure. Distances are in throat radii from the throat plane, negative upstream. The series is the third-order throat solution used for the [bell contours](nozzle-moc.md), which shares nothing with the solver.

| Nozzle | Place | Measured | Series | Here, fast grid | Here, fine grid |
|---|---|---|---|---|---|
| 30-15, wall radius 2 | wall | −0.15 to −0.16 | −0.153 | −0.149 | −0.146 |
| 30-15, wall radius 2 | axis | | 0.169 | 0.167 | 0.166 |
| 45-15, wall radius 0.625 | wall | −0.13 to −0.14 | no solution | −0.167 | −0.164 |
| 45-15, wall radius 0.625 | axis | | no solution | 0.244 | 0.244 |

On the sharp throat the line is 0.02 to 0.03 throat radii too far upstream at the wall. The measured point is read at the edge of the boundary layer and the solution has none.

By hand, in source flow from a point, the share inside the ray at angle a is (1 − cos a) / (1 − cos 20°) for a 20° cone. The streamlines found are these rays to 0.05°, and the sonic line is an arc about the source.

The mass flow summed across the grid lines varies by 1 to 2 % along the nozzle on the fast grid and under 1 % on the fine one. The solver's own balance is closer. The difference comes from averaging cell values to the grid lines.

## Limits

The field is inviscid with one γ. The boundary layer and flow separation are not in it.

## References

<!-- references -->
