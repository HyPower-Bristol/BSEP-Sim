# Contour and channel export (CSV, DXF)

**Code:** `bsep_sim/geometry/export.py`, command `bsep export CONFIG [-o DIR] [--no-mirror]`. **Tests:** `tests/test_geometry_export.py`.

**Status: VERIFIED by round trip. Pure geometry, no model assumptions.**

`bsep export` writes `contour.csv` (x, r in mm, area ratio, segment name), `channels_c<N>.csv` per cooling circuit (hot-wall radius, liner thickness, channel width and height, land, pitch, helix angle, channel floor and roof radii, flow area, hydraulic diameter) and `contour.dxf`. The DXF is written by hand as AutoCAD R12 ASCII (POLYLINE/VERTEX/SEQEND records, millimetres, x along the axis from the throat, y radius): layers CONTOUR (mirrored to -y unless `--no-mirror`), AXIS, and, when the config has cooling, LINER_COLD (r + t) and CHANNEL_TOP (r + t + h) for circuit 0. Polyline vertices are the model's contour points, written to 6 decimals.

**Hand check.** At the throat of a 10 mm throat with a 0.8 mm liner and 2 mm channels, the floor is at 10.8 mm, the roof at 12.8 mm and the pitch is 2 pi x 10.8 / n. `test_channel_layers_and_csv` checks those, and `test_dxf_roundtrip_matches_contour` reads the DXF back and compares every vertex.

**Not done.** STEP (needs a CAD kernel; the PicoGK route uses the JSON from `tools/e5_picogk_params.py`), 3-D helical channel solids, DXF arcs (the contour is a dense polyline with no arcs or splines).
