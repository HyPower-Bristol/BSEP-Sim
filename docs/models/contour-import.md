---
stage: nozzle
facts:
  Gives: The analysis of a gas-side wall read from a CSV or DXF file
  features: [C06]
  Known error: The divergence efficiency agrees with the 2-D flow solver within 0.0007
  Not covered: UNVALIDATED. No measurement of an imported wall is held
  Used in: "[Nozzle stage](../guide/nozzle.md), Contour from a file. `bsep contour`"
  Code: "`import_contour` in `bsep_sim/engine/hardware.py`, `bsep_sim/geometry/export.py`, `bsep_sim/geometry/rao.py`, tests in `tests/test_contour_import.py`"
no_source: "the page describes a file import. The equations and their sources are on the [bell contours](nozzle-moc.md) page"
---
# Contour from a file

This page takes the shape of the chamber and nozzle from a drawing. The software then treats it as the engine's own. The divergence efficiency is CROSS-CHECKED with the 2-D Euler solver, to 0.0007 on the walls below. No measurement is held, so the result is UNVALIDATED.

## Use

```bash
bsep contour configs/demo_3kN_40bar.yaml my_wall.csv -o my_engine.yaml
```

This prints the sizes read, the thrust and the divergence efficiency, and saves a design that `bsep run`, `bsep size` and the app open. In the app, press **Contour from a file** on the Nozzle page. **Remove the file contour** brings the drawn shape back.

| File | What is read |
|---|---|
| CSV | two columns, x and r, from injector face to exit, in mm unless `--unit` says m or in |
| DXF | ASCII, lines, polylines, arcs and splines, on layer CONTOUR if there is one. The unit comes from the drawing. If the drawing has none, give it |

The throat is the smallest radius and becomes x = 0. Throat, area ratio, contraction and L* are taken from the file, and thrust follows from the throat and the chamber pressure. The upstream throat radius is a parabola fitted to the points just ahead of the throat. The cooling jacket and the wall of the design stay as they are and follow the new contour.

The file is refused when x does not increase, when it has fewer than 10 points, or when the smallest radius is at an end. A design whose area ratio differs from its imported contour by more than 2 % is refused as well.

## Divergence efficiency of the wall

The flow is followed along the wall by the [method of characteristics](nozzle-moc.md), starting on the transonic flow of the throat. Pressure on the wall then gives the vacuum thrust \(F_{vac}\), and

\[
\lambda = \frac{F_{vac} - p_e A_e}{\dot m \, u_e} \tag{1}
\]

with the 1-D exit state for the same mass flow. Where two characteristics of one family meet, which is a weak shock, they are merged and the flow stays isentropic.

Mass flow and thrust are summed again across the last whole characteristic. **If either differs by more than 0.3 %, or the net breaks down, no divergence loss is given.** The result says so and points to the 2-D Euler solver.

### Against the 2-D Euler solver

γ 1.2115, upstream arc 1.5 throat radii, parabola angles from [Rao's chart](nozzle-moc.md#bell-angles), fine grid, `tools/validate_wall_flow.py`, stored in `data/validation/wall_flow_euler.csv`.

| Wall | Area ratio | Length | λ, Euler | λ, here |
|---|---|---|---|---|
| 15° cone | 6 | 100 % | 0.98440 | 0.98447 |
| parabola | 5 | 70 % | 0.96789 | 0.96844 |
| parabola | 8 | 80 % | 0.98541 | 0.98596 |
| parabola | 15 | 80 % | 0.98910 | 0.98957 |
| parabola | 6 | 85 % | 0.98648 | 0.98695 |
| parabola | 20 | 85 % | 0.99239 | 0.99281 |
| parabola | 10 | 60 % | 0.96181 | 0.96245 |
| parabola | 20 | 60 % | 0.96914 | 0.96983 |
| parabola | 8 | 100 % | 0.99442 | not given |
| parabola | 15 | 100 % | 0.99564 | not given |

Two more checks:

- The [optimum bell](nozzle-moc.md#optimum-bell) is found from a control surface. Following its finished wall gives its λ back to 0.0001.
- The textbook value for a 15° cone, (1 + cos 15°) / 2 = 0.9830, assumes source flow. Both methods here give 0.0014 more.

The demo engine's parabola gives 0.9860 this way. The same nozzle entered as a parabola uses the SP-125 chart, which gives 0.990.

## Hand check

A chamber of two cones, 30 mm to 12 mm at 30° and 12 mm to 27 mm at 15°:

| Quantity | By hand | Read from the file |
|---|---|---|
| area ratio, \((27/12)^2\) | 5.0625 | 5.0625 |
| contraction, \((30/12)^2\) | 6.250 | 6.250 |
| \(L^* = x \, (R^2 + R r + r^2) / (3 r^2)\) with \(x = 18 / \tan 30° = 31.177\) mm | 101.3 mm | 101.3 mm |

## Limits

- The file must hold the whole gas path. A nozzle alone is a [nozzle change](nozzle-extension.md).
- Rounding matters: radii to 0.001 mm on a 25 mm throat are fine.
- One γ is used through the nozzle, and the boundary layer is separate.
