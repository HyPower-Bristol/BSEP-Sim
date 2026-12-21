#!/bin/bash
# chain_tca_bf.sh: Git Bash. tca_b_r2_silica30 FINE (tca_split_f mesher options): build mesh tca_b_f, set up, run, map the inlet once at 2000, continue until cht_watch.sh stops it. Log: chain_tca_bf.log
export MSYS_NO_PATHCONV=1; H=<work-dir>/coolant_cht/cht_tca_b; D=<work-dir>/coolant_cht; c=tca_b_silica30_f; K=tca_b_r2_silica30
W() { bash "$@" < /dev/null 2>&1 | tr -d '\0\r'; }; L() { echo "$(date +%F_%T) $*" | tee -a $H/chain_tca_bf.log; }
cd $H; L "setting up $c"; L "building fine mesh tca_b_f"; W $D/cht_tca_b/mk_tca_bf.sh | tee -a chain_tca_bf.log | tail -22; W $D/cht_tca_b/sets_tca_bf.sh | tee -a chain_tca_bf.log | tail -8
L "starting $c"; W $D/runnice.sh $c 10 | tee -a chain_tca_bf.log; sleep 60; W $D/shapes/alive.sh $c | grep -q RUN || { L "$c did not start"; exit 1; }
W $D/shapes/wait2000.sh 2000 $c > pause_$c.txt; t=$(W $D/shapes/lastt.sh $c | tr -d ' \n'); L "$c paused at $t"
"/c/Program Files/ParaView 5.12.1/bin/pvpython.exe" mapinlet.py $K $c $t > map_$c.txt 2>&1 < /dev/null; cat map_$c.txt >> chain_tca_bf.log; grep -q "mass-weighted bulk" map_$c.txt || { L "mapping failed"; exit 1; }
W $D/shapes/domap.sh $c >> chain_tca_bf.log; W $D/shapes/alive.sh $c | grep -q RUN || { L "$c not running after mapping"; exit 1; }
W $D/shapes/watchend.sh $c > end_$c.txt; L "$c ended: $(grep "$c STOP" end_$c.txt | tail -1)"; grep -q "$c STOP" end_$c.txt || { L "$c ended without converging"; exit 1; }; touch finished_$c; L "done"
