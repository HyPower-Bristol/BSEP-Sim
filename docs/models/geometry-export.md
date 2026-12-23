---
stage: make
no_source: "the page describes files that the software writes"
facts:
  Gives: The inside contour and the cooling channels of a design, as tables, a drawing and STL files
  features: [C01, C02, C04]
  Command line: "`bsep export`"
  Known error: None. The files hold the geometry of the model and are VERIFIED by reading them back
  Code: "`bsep_sim/geometry/export.py`, tests in `tests/test_geometry_export.py`"
---
# Contour and channel export

The export writes the shape of the engine to files that a CAD program or a spreadsheet can open. The same files are on the [Make stage](../guide/make.md) in the app.

```bash
bsep export configs/demo_3kN_40bar.yaml -o my_folder
```

## Files

### `contour.csv`

| Column | Unit | Meaning |
|---|---|---|
| `x_mm` | mm | distance from the throat, positive towards the exit |
| `r_mm` | mm | inside radius |
| `area_ratio` | | local area over throat area |
| `segment` | | part of the contour, such as cylinder or throat arc |

### `gas.stl`, `liner.stl` and `channels.stl`

Closed bodies of the hot gas, the liner and the coolant, in mm. [Printable CAD parts](cad-parts.md#stl-of-the-design-surfaces) describes them. `--no-stl` leaves them out. `--displacement` moves the wall outwards by the displacement thickness of the [boundary layer](nozzle-moc.md#boundary-layer-allowance).

### `channels_c0.csv`

There is one file per cooling circuit, numbered from 0, with one row per station.

| Column | Unit | Meaning |
|---|---|---|
| `x_mm` | mm | distance from the throat, positive towards the exit |
| `r_hot_wall_mm` | mm | radius of the hot face |
| `liner_t_mm` | mm | liner thickness |
| `width_circ_mm`, `height_mm` | mm | channel width around the circumference, and height |
| `land_circ_mm`, `pitch_mm` | mm | metal between channels, and channel to channel, around the circumference |
| `helix_deg` | ° | angle of the channel to the engine axis |
| `r_channel_floor_mm`, `r_channel_roof_mm` | mm | radii of the inside and outside of the channel |
| `area_mm2` | mm² | flow area of one channel, square to the flow |
| `d_hydraulic_mm` | mm | hydraulic diameter |
| `n_channels` | | number of channels |

The width across the flow is `width_circ_mm` times the cosine of the helix angle.

### `contour.dxf`

The drawing is an AutoCAD R12 file in mm. The engine axis lies along x with the throat at 0.

| Layer | What it holds |
|---|---|
| `CONTOUR` | the hot face, above and below the axis. `--no-mirror` leaves out the lower half |
| `AXIS` | the centre line |
| `LINER_COLD` | the coolant side of the liner |
| `CHANNEL_TOP` | the top of the channels |

## Build the part in CAD

1. Import the DXF as a sketch and revolve `CONTOUR` about the axis for the inside of the chamber.
2. Revolve `LINER_COLD` and `CHANNEL_TOP` for the two sides of the cooling jacket.
3. Sweep one channel along a helix with the angle, width and height from the channel table, then repeat it `n_channels` times.
4. Add the closeout, flanges and ports.

Compare the jacket volume of the finished model with the one on the Make stage before sending it to print.

## Check by hand

A throat of 10 mm radius with a 0.8 mm liner and channels 2 mm high has its channel floor at 10.8 mm and its roof at 12.8 mm. The pitch is \(2 \pi \times 10.8 / n\). A test checks these values. Another reads the DXF back and compares every point with the model.

## Not covered

- STEP files
- Arcs and splines. The contour is a line through closely spaced points
