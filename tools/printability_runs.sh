#!/usr/bin/env bash
# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
# Reproduces data/e5/printability/*: every engine in both build orientations (docs/e5/printability.md).
# Needs the BSEP engine STLs (set BSEP_CAD_DIR; default is the sibling portfolio repo). About 40 minutes (the 2 M-face E5 meshes run on one core). Outputs: <prefix>_patches.csv, _hist.csv, _summary.json, .png
set -e
cd "$(dirname "$0")/.."
P=${PYTHON:-$HOME/.venvs/bsep-sim/bin/python}
O=data/e5/printability
W=${BSEP_CAD_DIR:-../../05-Web/EthanSheehan-Portfolio}
E4="$W/BSEP-Engine-4/Engine 4.0 AEL Assembly.stl"
for b in nozzle_down nozzle_up; do
  # E4: STL axis +y toward the injector; keep the chamber bodies only; remove faces where liner and closeout touch
  $P -I tools/printability_check.py "$E4" --axis +y --crop-axial -300 8.5 --drop-interfaces --reach 18 --plate-tol 0.3 --build $b --out $O/E4_$b
  # E1, E2, E3 STLs: +y points from the injector to the nozzle exit, so the axis (exit to injector) is -y; the files are in print orientation (nozzle up)
  $P -I tools/printability_check.py "$W/BSEP-Engine-1/24E611-0058 B01-ES.stl" --axis=-y --reach 18 --build $b --out $O/E1_$b
  $P -I tools/printability_check.py "$W/BSEP-Engine-2/25P62-11-0021-ES.stl" --axis=-y --reach 18 --build $b --out $O/E2_$b
  $P -I tools/printability_check.py "$W/BSEP-Engine-3/25P62-13-0026-NH-without outer wall.stl" --axis=-y --reach 18 --build $b --out $O/E3liner_$b
  # E5 PicoGK meshes: axis +z toward the injector, modelled nozzle down
  $P -I tools/printability_check.py cad/e5_picogk/out/E5_At_chamber.stl --axis +z --reach 9 --build $b --out $O/E5At_$b
  $P -I tools/printability_check.py cad/e5_picogk/out/E5_A_chamber.stl --axis +z --reach 9 --build $b --out $O/E5A_$b
done
