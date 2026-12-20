#!/bin/bash
# mkshape.sh <geometry case> <mesh dir> [builder options]: build polyMesh, split regions, check
CASE=$1; M=$2; shift 2; OPT="$@"; set --; source /usr/lib/openfoam/openfoam2312/etc/bashrc
D=/mnt/c~/Documents/abaqus_channel_xcheck/coolant_cht/cht280; C=~/r2s/cht/$M; [ -e $C ] && mv $C ~/r2s/cht/old_${M}_$(date +%H%M%S)
mkdir -p $C/system $C/constant; cp ~/r2s/cht/mesh2/system/{controlDict,fvSchemes,fvSolution} $C/system/; cd $C
python3 $D/mesh280.py $CASE $C/constant/polyMesh.pm $OPT || exit 1; cp $C/constant/polyMesh_area.csv $D/area_$M.csv
checkMesh -constant > log.checkMesh.full 2>&1; grep -E "cells:|Max non-orth|Mesh non-orth|Max skew|Max aspect|Mesh OK|Failed|\*\*\*|FATAL" log.checkMesh.full
splitMeshRegions -cellZones -overwrite > log.split 2>&1 || { tail -5 log.split; exit 1; }
for r in fluid solid; do checkMesh -region $r -constant > log.cm.$r 2>&1; echo "== $r"; grep -E "cells:|Mesh non-orth|Max skew|Max aspect|Mesh OK|Failed|\*\*\*|sum\(weights\)" log.cm.$r; done
grep -hE "^ {4}[a-zA-Z_]+$" constant/fluid/polyMesh/boundary constant/solid/polyMesh/boundary | tr -s ' \n' ' '; grep -c lowWeight constant/solid/polyMesh/boundary; touch case.foam
