E5 B4 RERUN AT U/h RELAXATION 0.7 (B34r), SA 2 %, coarse mesh. Agreed with the CFD Mac session as a new run with the setting change disclosed.
Each case continued from its own iteration-5000 fields (old means removed) to 7000, averages 6000-7000. Changed: U and h relaxation 1.0 -> 0.7.
Nothing else changed (p, rho 1.0; turbulence 0.7; Co 0.2; mesh, inlet, wall as B2/B4). Cases: ks50, ks25, ks10, and the smooth baseline SA_tu2 (copied from B2).
The 1300 K case was not rerun.

FLIP CHECK: all four pass. Faces over 2 % change per iteration: 0 of 429 in each; largest face change ks50 0.0005 %, ks25 0.0003 %, ks10 0.0002 %, SA_tu2 0.0002 %.
nuTilda 99.9 % of cells under 0.008 % per iteration in all four. No alternation.
The ks25 and ks50 results below replace the withdrawn U/h 1.0 runs. Pass or fail was decided by the flip check alone.

SETTING CHECK: U/h 0.7 (B34r, avg 6000-7000) minus U/h 1.0 (avg 4000-5000), same case. h_T0 = q here (same wall temperature), so one column.
SA_tu2:
  barrel -230..-80       mean -0.041 %  (face min -0.185, max +0.024)
  converging -80..-10    mean +0.032 %  (face min -0.062, max +0.163)
  throat -10..+10        mean +0.081 %  (face min -0.057, max +0.344)
  diverging > +10        mean +0.168 %  (face min +0.012, max +0.252)
  all faces              mean +0.052 %  (face min -0.185, max +0.487)
  stations: -240:-0.070 -150:-0.022 -60:+0.025 -20:+0.037 -10:+0.064 -5:+0.042 0:+0.183 5:+0.097 15:+0.219 30:+0.161 50:+0.055
  Q_total kW 383.11 -> 383.11; mdot/ideal 1.02961 -> 1.02960
ks10:
  barrel -230..-80       mean -0.041 %  (face min -0.221, max +0.031)
  converging -80..-10    mean +0.011 %  (face min -0.454, max +0.109)
  throat -10..+10        mean +0.070 %  (face min -0.082, max +0.408)
  diverging > +10        mean +0.175 %  (face min -0.003, max +0.270)
  all faces              mean +0.044 %  (face min -0.454, max +0.434)
  stations: -240:-0.096 -150:-0.016 -60:+0.031 -20:+0.041 -10:+0.033 -5:+0.033 0:+0.082 5:+0.106 15:+0.235 30:+0.158 50:+0.047
  Q_total kW 442.33 -> 442.33; mdot/ideal 1.03174 -> 1.03173

ROUGHNESS SWEEP at U/h 0.7: rough minus smooth baseline (B34r SA_tu2), h_T0 = q (same wall temperature)
ks10:
  barrel -230..-80       mean +12.4 %  (face min +11.1, max +14.9)
  converging -80..-10    mean +24.7 %  (face min +1.3, max +54.2)
  throat -10..+10        mean +43.0 %  (face min +16.1, max +61.3)
  diverging > +10        mean +6.2 %  (face min -0.1, max +15.8)
  all faces              mean +25.1 %  (face min -0.1, max +61.3)
  stations: -240:+15.8 -150:+12.2 -60:+10.8 -20:+32.3 -10:+54.4 -5:+53.6 0:+57.5 5:+19.7 15:+11.7 30:+3.7 50:+0.2
ks25:
  barrel -230..-80       mean +39.9 %  (face min +35.1, max +51.3)
  converging -80..-10    mean +51.9 %  (face min +2.9, max +84.0)
  throat -10..+10        mean +65.8 %  (face min +41.3, max +87.7)
  diverging > +10        mean +21.7 %  (face min +3.8, max +41.1)
  all faces              mean +49.5 %  (face min +2.9, max +87.7)
  stations: -240:+56.7 -150:+39.0 -60:+34.1 -20:+78.2 -10:+79.5 -5:+75.3 0:+82.5 5:+43.4 15:+35.7 30:+16.9 50:+4.6
ks50:
  barrel -230..-80       mean +71.1 %  (face min +62.7, max +94.0)
  converging -80..-10    mean +74.2 %  (face min +12.2, max +100.8)
  throat -10..+10        mean +77.0 %  (face min +52.2, max +100.3)
  diverging > +10        mean +40.1 %  (face min +17.1, max +57.3)
  all faces              mean +70.4 %  (face min +12.2, max +159.0)
  stations: -240:+108.0 -150:+69.1 -60:+61.3 -20:+100.3 -10:+91.5 -5:+85.8 0:+94.9 5:+56.0 15:+54.1 30:+37.1 50:+19.1

CHECKS (B34r)
case, Q_total_kW, mdot/ideal, exit balance complete % of Q, halves max %, iteration sd max %, y+ max, throat h_T0
SA_tu2, 383.11, 1.02960, 0.087, 0.0537, 0.0286, 0.422, 14036
ks10, 442.33, 1.03173, 0.091, 0.0656, 0.0351, 0.545, 22102
ks25, 547.98, 1.03927, 0.123, 0.1032, 0.0613, 0.636, 25609
ks50, 664.33, 1.04845, 0.244, 0.1731, 0.0988, 0.704, 27359

h_T0_basis.csv was not kept (it uses one wall-temperature profile for all cases; all four here share it, but E5_wall_*.csv is the file to use).
Roughness warnings in README_B4_roughness.txt apply in full: rough-wall heat transfer is unvalidated; the ks values are a sweep, not measured roughness.
The setting check (0.7 minus 1.0) is a check on the relaxation setting, not an error bar. The 1300 K comparison used the U/h 1.0 baseline,
which differs from the 0.7 baseline by at most 0.49 % at any face.
