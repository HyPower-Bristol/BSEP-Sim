#!/bin/bash
# Full pipeline for one option whose params/<OPT>.json exists: meshes (mesh_option.sh), repair + checks + decimation, renders, CFD export.
# usage: run_option.sh OPT   (set SKIP_MESH=1 to reuse ~/picogk-builds/e5/out_full)
set -e
OPT="$1"; HERE="$(cd "$(dirname "$0")" && pwd)"; B="$HOME/picogk-builds/e5"; PY="$HOME/.venvs/ahtr-cad/bin/python"
cd "$HERE"
[ -z "$SKIP_MESH" ] && ./mesh_option.sh "$OPT"
rm -f "$B"/out_render/E5_${OPT}_*
mkdir -p "$B/out_render"
"$PY" postprocess.py --option "$OPT"
cp out/E5_${OPT}_{chamber,base_plate,mid_plate,top_plate}.stl "$B/out_render/"
[ -f "$B/out_full/E5_${OPT}_fluid.stl" ] && cp "$B/out_full/E5_${OPT}_fluid.stl" "$B/out_render/"
cp "$B"/out_full/E5_${OPT}_build_*.json out/ 2>/dev/null || true
"$PY" render.py --option "$OPT" --stl-dir "$B/out_render"
"$PY" scan_checks.py "$OPT" --json out/E5_${OPT}_scan.json || SCANFAIL=1
if python3 -c "import json,sys;sys.exit(0 if 'swept' in json.load(open('params/$OPT.json')) else 1)"; then
  "$PY" stack_check.py "$OPT" --json out/E5_${OPT}_stack_check.json
  [ -z "$NO_CFD" ] && "$PY" cfd_export.py "$OPT" --fluid "$B/out_full/E5_${OPT}_fluid_cfd.stl"
fi
[ -n "$SCANFAIL" ] && { echo "PIPELINE_FAILED_LIMITS"; exit 1; }
echo PIPELINE_DONE
