P2 FINE MESH (design280_r2_silica30), 2026-12-19. Status: CONVERGED (watcher stop at 07:48 EST, 3098 iterations after the inlet mapping; latest time 5107).
Same set-up as the coarse case (README_P2.txt in P2_cht280_coarse); mesh with the split65_f mesher options (Nu=34 Nv=34 NL=25 dw=0.0002 q=1.25 Nlin=11 Nclo=8
Nrib=14 Ns=284): fluid 1,293,904 cells, solid 604,920; checkMesh OK on both regions. Started from rest at 03:53 (the first launch at 03:52 died with the idle
WSL instance; restarted by hand), inlet mapped once at 2002 from +14.5 mm, run to the watcher stop.
CHECKS: 1 convergence (last two 500-iteration windows) T_out 349.677 -> 349.648 K, Q_hot 3224.07 -> 3223.47 W (0.019 %), Q_cool 0.021 %, dp 0.025 %,
peak solid T 1162.94 -> 1162.89 K: PASS. 2 Q_hot 3223.4 W against mdot dh 3242.6 W: -0.60 %; wall balance residual 0.90 %: PASS. 3 y+ max 1.21, mean 0.32: PASS.
4 Pr_t 0.85, p/rho fix: as coarse. 5 mapped once (map_d280_silica30_f.txt); the plug-to-mapped hot-wall change was not computed for the fine case (cutoff).
6 cells above.
RESULTS: peak hot-face T 1162.8 K at x = -9.06 mm; outlet T 349.70 K; window dp 1.640 bar; Q_hot 3223 W, Q_cool 3252 W per channel; throat floor mean 672.9 K,
floor max 716.7 K, h_c floor basis 35600, wetted 44024 W/m2K.
Stations (as coarse):  x mm  floor centre / rib centre / floor-width mean / coolant-side floor mean K, h_c floor, wetted W/m2K
  -10: 1130.7 / 1158.1 / 1132.5 / 680.0, 34029, 43860   -4.9: 1137.9 / 1154.7 / 1139.4 / 674.2, 36108, 44983   -3.2: 1136.4 / 1151.2 / 1137.8 / 673.1, 36225, 45084
  -1.6: 1135.7 / 1147.4 / 1136.8 / 679.9, 35659, 44057     0: 1133.8 / 1144.0 / 1134.9 / 673.9, 35600, 44024
PLAIN CHANGE FINE vs COARSE (no GCI): peak hot-face T -3.9 K (1166.7 -> 1162.8, same x), throat h_c floor basis +3.7 %, wetted +3.9 %, window dp +2.6 %,
outlet T -0.01 K, Q_hot +0.3 %.
Not produced for the fine case because of the 08:00 cutoff: section pictures and channel_geometry_planes.csv (the coarse ones describe the same geometry).
