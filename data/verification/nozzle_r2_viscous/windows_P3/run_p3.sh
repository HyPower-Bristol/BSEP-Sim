#!/bin/bash
# run.sh <case name>: cr7 case in ~/r2s/gs2/cr7, 3 ranks. Leg 1 Co 0.5 to 2000 (from the 1-D start), leg 2 Co 0.2 to 8000, averages 7000-8000 (written 7500, 8000),
# then 4 consecutive iterations from 8000 in a copy (~/r2s/gs2/cr7/consec) for the flip check. Settings fixed before any run. Log: ~/r2s/gs2/cr7/<name>/log.leg*
export OMPI_MCA_hwloc_base_binding_policy=none; source /usr/lib/openfoam/openfoam2312/etc/bashrc; H=/mnt/c~/Documents/abaqus_channel_xcheck/gasside_cfd/study2
n=$1; C=~/r2s/gs2/cr7/$n; cd $C || exit 1; grep -q SpalartAllmaras constant/turbulenceProperties && F='p U h nuTilda' || F='p U h k omega'; grep -q 'simulationType laminar' constant/turbulenceProperties && F='p U h'; YP='yPlus { type yPlus; libs (fieldFunctionObjects); writeControl writeTime; }'; grep -q 'simulationType laminar' constant/turbulenceProperties && YP='// yPlus off: inviscid (nu = 0)'
ctl() { cat > system/controlDict <<EOT
FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }
application rhoPimpleFoam; startFrom latestTime; startTime 0; stopAt endTime; endTime $1; deltaT 1;
writeControl timeStep; writeInterval 500; purgeWrite 0; writeFormat binary; writePrecision 10; timeFormat general; runTimeModifiable yes;
functions
{
  mdot_in { type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 20; log false; regionType patch; name inlet; operation sum; fields (phi); writeFields false; }
  mdot_out { type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 20; log false; regionType patch; name outlet; operation sum; fields (phi); writeFields false; }
  pin { type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 20; log false; regionType patch; name inlet; operation areaAverage; fields (p); writeFields false; }
  twall { type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 20; log false; regionType patch; name wall; operation areaAverage; fields (T); writeFields false; }
  qw { type wallHeatFlux; libs (fieldFunctionObjects); patches (wall); writeControl timeStep; writeInterval 100; log false; }
  $2
  $YP
  $WSS
  residuals { type solverInfo; libs (utilityFunctionObjects); fields ($F); }
}
EOT
}
[ -f system/P3 ] && { WSS='wss { type wallShearStress; libs (fieldFunctionObjects); patches (wall); writeControl writeTime; log false; }'; WSF='wallShearStress { mean on; prime2Mean off; base time; } '; }
A='avg { type fieldAverage; libs (fieldFunctionObjects); timeStart 7000; writeControl writeTime; restartOnRestart false; fields ( T { mean on; prime2Mean on; base time; } U { mean on; prime2Mean off; base time; } p { mean on; prime2Mean off; base time; } rho { mean on; prime2Mean off; base time; } wallHeatFlux { mean on; prime2Mean on; base time; } $WSF); }'; A=${A/\$WSF/$WSF}
if [ ! -d processor0 ]; then ctl 2000 ""; sed -i 's/maxCo [0-9.]*;/maxCo 0.5;/' system/fvSolution; decomposePar -time 0 > log.decompose 2>&1 || { echo "DECOMPOSE FAILED $n"; exit 1; }
 echo "$(date +%F_%T) start $n leg1"; nice -n 10 mpirun --bind-to none -np 3 rhoPimpleFoam -parallel > log.leg1 2>&1 < /dev/null; grep -q '^End' log.leg1 || { echo "FAILED leg1 $n"; grep -A6 FATAL log.leg1 | head -8; tail -2 log.leg1; exit 1; }; fi
sed -i 's/maxCo [0-9.]*;/maxCo 0.2;/' system/fvSolution; ctl 8000 "$A"; echo "$(date +%F_%T) start $n leg2"
nice -n 10 mpirun --bind-to none -np 3 rhoPimpleFoam -parallel > log.leg2 2>&1 < /dev/null; grep -q '^End' log.leg2 || { echo "FAILED leg2 $n"; grep -A6 FATAL log.leg2 | head -8; tail -2 log.leg2; exit 1; }
reconstructPar -time 6000:8000 > log.recon 2>&1; echo "$(date +%F_%T) done $n"
CD=~/r2s/gs2/cr7/consec bash $H/consec.sh $C; echo "$(date +%F_%T) consec done $n"
