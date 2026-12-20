#!/bin/bash
# pp280.sh: Git Bash. Reconstruct d280_silica30_c and run the split65 post steps (cht280 copies), plus stations280.py and geoexport.py.
export MSYS_NO_PATHCONV=1 SHAPE=design280_r2_silica30; cd /c~/Documents/abaqus_channel_xcheck/coolant_cht/cht280
c=d280_silica30_c; L=design280_r2_silica30_coarse; D=data/$c; B="/c/Program Files/ParaView 5.12.1/bin"; mkdir -p $D
wsl.exe -d Ubuntu-24.04 -- bash /mnt/c~/Documents/abaqus_channel_xcheck/coolant_cht/recpp.sh $c < /dev/null 2>&1 | tr -d '\0' | tee $D/recon.txt
T=$(grep -o 'reconstructed time [0-9]*' $D/recon.txt | awk '{print $3}'); echo "T=$T"
F='\\wsl.localhost\Ubuntu-24.04\home\ethan\r2s\cht\'$c'\case.foam'
"$B/pvbatch" post/cht_post.py "$F" $L $D rec < /dev/null > $D/post.log 2>&1; echo "post exit $?"; grep -v '^$' $D/post.log | head -60
"$B/pvbatch" post/hotwall.py "$F" $T $D/hotwall_$L.csv < /dev/null 2>&1 | tail -2
"$B/pvbatch" post/throat25.py "$F" $T $D/throat25_$L.csv $L rec < /dev/null 2>&1 | tail -3
"$B/pvbatch" post/cht_hist.py '\\wsl.localhost\Ubuntu-24.04\home\ethan\r2s\cht\'$c design280_r2_silica30 $D coarse < /dev/null 2>&1 | tail -2
"$B/pvbatch" secT.py design280_r2_silica30 $c $T $D/sections_T.png "Coarse mesh, converged" < /dev/null 2>&1 | tail -3
"$B/pvbatch" stations280.py $c $T $D/coolant_cht_profile_floor_$L.csv $D/coolant_cht_profile_$L.csv $D/stations_floor_rib_$L.csv < /dev/null 2>&1 | grep -v "columns" | tail -6
"$B/pvbatch" geoexport.py $c $D/geometry_planes < /dev/null > $D/geoexport.log 2>&1; tail -3 $D/geoexport.log
wsl.exe -d Ubuntu-24.04 -- python3 /mnt/c~/Documents/abaqus_channel_xcheck/coolant_cht/cht280/post/solidflux_fix.py $c $T < /dev/null 2>&1 | tr -d '\0' | grep -v "^b'\|cp table"
echo ALLDONE
