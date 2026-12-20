#!/bin/bash
# Build OFF the exFAT drive: sources are copied to ~/picogk-builds/e5/src, obj/bin live in ~/picogk-builds/e5.
#   cad/e5_picogk/build.sh            # build only
#   cad/e5_picogk/build.sh run A --voxel 0.3 --export     # build, then run option A (params/A.json)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
B="$HOME/picogk-builds/e5"
mkdir -p "$B/proj"
rsync -a --delete --exclude '._*' --exclude 'out' --exclude 'params' "$HERE/E5.csproj" "$HERE/src" "$B/proj/"
"$HOME/.dotnet/dotnet" build "$B/proj/E5.csproj" -c Release -o "$B/bin" -v q --nologo 2>&1 | tail -15
if [ "$1" = "run" ]; then
  shift
  OPT="$1"; shift
  # full-resolution STLs (hundreds of MB) stay OFF the exFAT drive; postprocess.py writes the decimated copies to cad/e5_picogk/out
  mkdir -p "$B/out_full"
  "$HOME/.dotnet/dotnet" "$B/bin/e5build.dll" --params "$HERE/params/$OPT.json" --out "$B/out_full" "$@"
fi
