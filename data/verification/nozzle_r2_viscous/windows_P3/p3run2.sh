#!/bin/bash
# p3run2.sh: T1/T2 from leg 2 (leg 1 done), then T3/T4 inviscid, 3 ranks each at nice 15. Uses the frozen copy run_p3.sh.
H=/mnt/c~/Documents/abaqus_channel_xcheck/gasside_cfd/study2/cr7; G=~/r2s/gs2/cr7
nice -n 5 bash $H/run_p3.sh T1 > $G/T1.out2 2>&1 &
sleep 20; nice -n 5 bash $H/run_p3.sh T2 > $G/T2.out2 2>&1 &
wait; cat $G/T1.out2 $G/T2.out2
nice -n 5 bash $H/run_p3.sh T3 > $G/T3.out 2>&1 &
sleep 20; nice -n 5 bash $H/run_p3.sh T4 > $G/T4.out 2>&1 &
wait; cat $G/T3.out $G/T4.out
