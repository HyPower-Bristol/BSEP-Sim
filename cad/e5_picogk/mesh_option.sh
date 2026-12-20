#!/bin/bash
# Meshing steps only (no postprocess/render): chamber + fluid full, cut and cutz views, 0.1 mm section windows (exit, head, throat), plates full and cut.
# usage: [VOX=0.15] [VOXF=0.2] [NO_CFD=1] mesh_option.sh OPT   (NO_CFD skips the CFD fluid body)
set -e
OPT="$1"; HERE="$(cd "$(dirname "$0")" && pwd)"; B="$HOME/picogk-builds/e5"
cd "$HERE"
ZCUT=$(python3 -c "import json;P=json.load(open('params/$OPT.json'))['profile'];r=P['r_hot'];print(round(r.index(min(r))*P['dz']+0.5,2))")
rm -f "$B"/out_full/E5_${OPT}_*
./build.sh run "$OPT" --voxel "${VOX:-0.15}" --export --bodies chamber
./build.sh run "$OPT" --voxel "${VOXF:-0.2}" --export --bodies fluid
if [ -z "$NO_CFD" ] && python3 -c "import json,sys;sys.exit(0 if 'swept' in json.load(open('params/$OPT.json')) else 1)"; then
  CUTS=$("$HOME/.venvs/ahtr-cad/bin/python" cfd_export.py "$OPT" --print-cuts)
  ./build.sh run "$OPT" --voxel "${VOXC:-0.15}" --export --bodies fluidcfd --fclip "$CUTS"
fi
./build.sh run "$OPT" --voxel 0.25 --export --bodies chamber,fluid --cut
WIN=$(python3 -c "import json;P=json.load(open('params/$OPT.json'));pr=P['profile'];zt=pr['r_hot'].index(min(pr['r_hot']))*pr['dz'];L=P['length'];print(f'{zt-8:.2f} {zt+0.5:.2f} {L-36:.2f} {L+11:.2f}')")
set -- $WIN
./build.sh run "$OPT" --voxel 0.1 --export --bodies chamber --win -11,36,exit
./build.sh run "$OPT" --voxel 0.1 --export --bodies chamber --win "$3,$4,head"
./build.sh run "$OPT" --voxel 0.1 --export --bodies chamber --win "$1,$2,zthroat"
./build.sh run "$OPT" --voxel 0.1 --export --bodies base,mid,top
./build.sh run "$OPT" --voxel 0.1 --export --bodies base,mid,top --cut
echo MESH_DONE
