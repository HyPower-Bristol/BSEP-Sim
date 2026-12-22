---
stage: make
about:
  Status: "VERIFIED by round trip. The files hold geometry only, with no model assumptions"
  Command: "`bsep export CONFIG [-o DIR] [--no-mirror]`"
  Code: "`bsep_sim/geometry/export.py`"
  Tests: "`tests/test_geometry_export.py`"
---
# Contour and channel export (CSV, DXF)

`bsep export` turns a design into files for CAD, with the wall contour and the cooling channels.

## Files

`bsep export` writes `contour.csv` (x, r in mm, area ratio, segment name), `channels_c<N>.csv` per cooling circuit (hot-wall radius, liner thickness, channel width and height, land, pitch, helix angle, channel floor and roof radii, flow area, hydraulic diameter) and `contour.dxf`. The DXF is written by hand as AutoCAD R12 ASCII (POLYLINE/VERTEX/SEQEND records, millimetres, x along the axis from the throat, y radius): layers CONTOUR (mirrored to -y unless `--no-mirror`), AXIS, and, when the config has cooling, LINER_COLD (r + t) and CHANNEL_TOP (r + t + h) for circuit 0. Polyline vertices are the model's contour points, written to 6 decimals.

## Hand check

At a throat of 10 mm radius with a 0.8 mm liner and 2 mm channels, the floor is at 10.8 mm, the roof at 12.8 mm and the pitch is \(2 \pi \times 10.8 / n\). `test_channel_layers_and_csv` checks those, and `test_dxf_roundtrip_matches_contour` reads the DXF back and compares every vertex.

## Not covered

STEP (needs a CAD kernel), 3-D helical channel solids, DXF arcs (the contour is a dense polyline with no arcs or splines).
