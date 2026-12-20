#!/bin/bash
# chain280f2.sh (remainder of chain280f.sh after the manual start): Git Bash. design280_r2_silica30 FINE (split65_f mesher options): build mesh d280_f, set up, run, map the inlet once at 2000, continue until cht_watch.sh stops it. Log: chain280f.log
export MSYS_NO_PATHCONV=1; H=/c~/Documents/abaqus_channel_xcheck/coolant_cht/cht280; D=/mnt/c~/Documents/abaqus_channel_xcheck/coolant_cht; c=d280_silica30_f; K=design280_r2_silica30
W() { wsl.exe -d Ubuntu-24.04 -- bash "$@" < /dev/null 2>&1 | tr -d '\0\r'; }; L() { echo "$(date +%F_%T) $*" | tee -a $H/chain280f.log; }
cd $H; L "$c running (restarted by hand at 03:53:47 after the first launch died with the idle WSL instance; keep-alive session open)"
W $D/shapes/wait2000.sh 2000 $c > pause_$c.txt; t=$(W $D/shapes/lastt.sh $c | tr -d ' \n'); L "$c paused at $t"
"/c/Program Files/ParaView 5.12.1/bin/pvpython.exe" mapinlet.py $K $c $t > map_$c.txt 2>&1 < /dev/null; cat map_$c.txt >> chain280f.log; grep -q "mass-weighted bulk" map_$c.txt || { L "mapping failed"; exit 1; }
W $D/shapes/domap.sh $c >> chain280f.log; W $D/shapes/alive.sh $c | grep -q RUN || { L "$c not running after mapping"; exit 1; }
W $D/shapes/watchend.sh $c > end_$c.txt; L "$c ended: $(grep "$c STOP" end_$c.txt | tail -1)"; grep -q "$c STOP" end_$c.txt || { L "$c ended without converging"; exit 1; }; touch finished_$c; L "done"
