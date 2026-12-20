E5 PART B3 (1300 K WALL) AND B4 (ROUGH WALL), SA 2 %, COARSE MESH. Windows OpenFOAM v2312, rhoPimpleFoam LTS.
5000 iterations from the B2 "SA 2 %" field; averages over 4000-5000. Baseline: B2 SA_tu2 (out/B2/E5_wall_SA_tu2.csv), same mesh, same faces.
Relaxation as B2: turbulence 0.7, U and h 1.0 (no U/h relaxation). Roughness warnings: README_B4_roughness.txt (goes with these results).

PASS CHECKS (limits fixed beforehand)
Flip check: 99 % of wall faces must change q by < 2 % per iteration (iterations 5001-5004, flip_<case>.csv = largest change per face).
  ks 50 um: 84 of 429 faces over 2 % (19.6 %), worst 21.5 % at +2.0 mm. FAILS. Withdrawn, not compared.
  ks 25 um: 5 of 429 faces over 2 % (1.2 %), worst 5.8 % at +1.6 mm, all between +1.5 and +2.1 mm. FAILS (limit 1 %). Withdrawn, not compared.
  ks 10 um: 0 faces over 2 % (max 0.0 %). Passes.
  1300 K:   0 faces over 2 % (max 0.0 %). Passes.
  The 99.9 % cell limit on nuTilda passes in all four (99.9 % at most 0.16 %).
Exit energy balance (complete, % of wall heat): ks10 0.12 %, 1300 K 0.11 %. Both pass (limit 3 %).
Averaging halves, largest face difference 4000-4500 vs 4500-5000: ks10 0.08 %, 1300 K 0.07 %.
Mass flow over ideal: ks10 1.0317, 1300 K 1.0180 (baseline 1.0296).
Theta: not applicable to E5 (no printed value).

RESULTS, difference from SA 2 % smooth, 1062 K-profile wall (plain differences, mean over faces in each region)
                       ks 10 um            1300 K wall
                       q        h_T0       q        h_T0
barrel -230..-80 mm    +12.4 %  +12.4 %    -32.5 %  -6.1 %
converging -80..-10    +24.7 %  +24.7 %    -28.0 %  -4.1 %
throat -10..+10        +43.0 %  +43.0 %    -16.5 %  -1.1 %
diverging > +10        +6.2 %   +6.2 %     -47.5 %  -27.2 %
all faces              +25.1 %  +25.1 %    -28.0 %  -7.0 %
h_T0 at stations, ks10:  -240 +15.8, -60 +10.8, -20 +32.3, -10 +54.4, -5 +53.7, 0 +57.6, +5 +19.7, +15 +11.7, +30 +3.7, +50 +0.2 %
h_T0 at stations, 1300K: -240 -2.3, -60 -6.7, -20 -4.4, -10 +3.2, -5 +6.0, 0 +3.1, +5 -15.3, +15 -23.7, +30 -28.7, +50 -31.0 %
Total wall heat (360 deg): baseline 383.1 kW, ks10 442.3 kW, 1300 K 260.6 kW. Throat h_T0: 14010, 22084, 14438 W/m2K.
h_T0 = q/(T0 - T_wall) with each case's own wall temperature. In the diverging section the recovery temperature is well below T0, so h_T0
understates the gas-side driving difference there; the -27 % for the 1300 K wall in the diverging section may come from that rather than from
a real change in h (not tested; no adiabatic 1300 K case was run).
ks10 vs the Boldman scale in README_B4_roughness.txt: +58 % at the throat here. That comparison is for scale only (rms is not sand grain).

FILES: E5_wall_ks10.csv, E5_wall_tw1300.csv (x, q, T_wall, h_T0, y+, iteration sd), summary.csv, fields_*.npz, flip_*.csv (all four).
The failed ks25 and ks50 runs are not post-processed.
POSSIBLE REMEDY (not done, needs agreement): the flips sit at +1.3 to +3.5 mm, just past the throat. The A1 runs cured the same kind of
two-step flip with U and h relaxation 0.7. Continuing ks25 and ks50 from 5000 with that setting is a changed numerical setting, so it would be a new run.
