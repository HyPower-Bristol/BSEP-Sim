#!/bin/bash
# pp_tca_b.sh: Git Bash. Reconstruct tca_b_silica30_c and run the tca_split post steps (cht_tca_b copies), plus stations_tca_b.py and geoexport.py.
export MSYS_NO_PATHCONV=1 SHAPE=tca_b_r2_silica30; cd <work-dir>/coolant_cht/cht_tca_b
c=tca_b_silica30_c; L=tca_b_r2_silica30_coarse; D=data/$c; B="/c/Program Files/ParaView 5.12.1/bin"; mkdir -p $D
bash <work-dir>/coolant_cht/recpp.sh $c < /dev/null 2>&1 | tr -d '\0' | tee $D/recon.txt
T=$(grep -o 'reconstructed time [0-9]*' $D/recon.txt | awk '{print $3}'); echo "T=$T"
F='<case-dir>\cht\'$c'\case.foam'
"$B/pvbatch" post/cht_post.py "$F" $L $D rec < /dev/null > $D/post.log 2>&1; echo "post exit $?"; grep -v '^$' $D/post.log | head -60
"$B/pvbatch" post/hotwall.py "$F" $T $D/hotwall_$L.csv < /dev/null 2>&1 | tail -2
"$B/pvbatch" post/throat25.py "$F" $T $D/throat25_$L.csv $L rec < /dev/null 2>&1 | tail -3
"$B/pvbatch" post/cht_hist.py '<case-dir>\cht\'$c tca_b_r2_silica30 $D coarse < /dev/null 2>&1 | tail -2
"$B/pvbatch" secT.py tca_b_r2_silica30 $c $T $D/sections_T.png "Coarse mesh, converged" < /dev/null 2>&1 | tail -3
"$B/pvbatch" stations_tca_b.py $c $T $D/coolant_cht_profile_floor_$L.csv $D/coolant_cht_profile_$L.csv $D/stations_floor_rib_$L.csv < /dev/null 2>&1 | grep -v "columns" | tail -6
"$B/pvbatch" geoexport.py $c $D/geometry_planes < /dev/null > $D/geoexport.log 2>&1; tail -3 $D/geoexport.log
python3 <work-dir>/coolant_cht/cht_tca_b/post/solidflux_fix.py $c $T < /dev/null 2>&1 | tr -d '\0' | grep -v "^b'\|cp table"
echo ALLDONE
