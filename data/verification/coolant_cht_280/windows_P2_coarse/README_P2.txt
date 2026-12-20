P2: COOLANT CHT ON THE 280 mm DESIGN THROAT WINDOW, THROAT CURVE 1.0 r_t, COARSE MESH. Windows OpenFOAM v2312, 2026-12-19. Spec: SPEC_cht280.txt (artifact c421565b).
Status: CONVERGED (watcher stop at iteration 4790, 03:34 EST). Coarse mesh only; no fine mesh run. Not compared with the 1-D march or earlier runs; nothing tuned.

METHOD (as split65_2p3x / split65_jpl_silica30 final runs)
chtMultiRegionSimpleFoam, fluid IPA (tables at 76 bar, outlet at the 1 bar level: p/rho fix as the final run), k-omega SST with Pr_t 0.85 in the model block
(solver printout shows "Prt 0.85"), solid IN718 k(T) from in718_conductivity.csv held at 27.1 W/m K above 1273 K, cp 500 constant, smooth walls.
Hot face: q = h_g_eff(x) (2772.71 K - T), h_g_eff from design280_r2_profile.csv (silica 30 um already inside h_g_eff), pchip in x, clamped outside the profile.
Coolant inlet +20.5 mm, mdot 0.0348239 kg/s per channel, T 319.49 K; plain developed start to 2002 iterations, then the inlet mapped ONCE from the section at
+14.5 mm (T - T_b scaled by the q ratio 1.0524; mass-weighted bulk T and mdot matched exactly), continued to 4790. 10 MPI ranks.
MESH: final/finalmesh.py generalised to the x-varying pentagon (mesh280.py, made by mk280.py; section (0,0)(h,0)(h,F)(f h,F+A)(0,F), F = w - A/2, all corners
r 0.2 mm, gable toward -x; helix 65 deg to the generatrix at the liner coolant face; 9 channels; liner 0.8, closeout 1.0). r_hot outside the profile window from
contour_design280_r2.csv (matches the profile r_hot to 1e-4 um). Cells: fluid 526,176, solid 222,488 (total 748,664); checkMesh OK on both regions.

PRE-RUN CHECKS (passed before the run; accepted by the Mac)
- Helix: coolant-face path per meridian mm 2.366 at -20, -10, -3, 0, +10, +20 mm (min 2.3623, max 2.3663 over the window; target 2.366 +- 2 %). helix_report.txt, helix_check.csv.
- Area and w_n at -20, -12, -10, -4.9, -3.2, -1.6, 0, +4, +10 mm: achieved area within 1.0 % of area_mm2 (worst -0.73 % at -20, +0.56 % at +10), w_n within
  0.85 % of 1.5 mm (w_n achieved = (area + fillet loss)/h). prerun_area_check.csv, area_d280_c.csv.

ACCEPTANCE CHECKS
1 Convergence (last two 500-iteration windows): T_out 349.697 -> 349.718 K, Q_hot 3213.105 -> 3213.341 W (0.007 %), Q_cool 3230.38 -> 3230.47 W (0.003 %),
  p_in 259766 -> 259855 Pa (dp change 0.06 %), peak solid T 1166.85 -> 1166.75 K (0.10 K). Limits 0.5 % and 1 K: PASS.
2 Heat closure: Q_hot 3213.3 W against mdot (h_out - h_in) 3243.3 W: -0.92 % (limit 1 %): PASS. Wall balance residual 1.08 % (limit 2 %): PASS.
3 y+ at the coolant wall: max 1.77, mean 0.48 (limit 2.0): PASS. Floor max 1.10; sides max 1.77 (throat sides 1.62).
4 Pr_t 0.85 in the printout; p/rho fix as the final run (outlet 1 bar level): PASS.
5 Inlet mapped once. Hot-wall mean change, plug inlet (2002) to mapped and converged (4791): peak 1166.85 -> 1166.74 K; per-mm means within 2.7 K from
  -16 to +12 mm, within 0.5 K from -12 to +4 mm; +35 K at the inlet bin (+20 mm), -6 K at +14..+16, +11..+14 K at -18..-20 mm. The two times differ in
  iteration count as well as inlet, so the ends mix mapping with late convergence of the first stage (inlet_mapping_change.txt).
6 Cells: fluid 526,176, solid 222,488.

RESULTS (q positive into the metal)
- Peak hot-face temperature (circumferential max over the hot face): 1166.7 K at x = -9.0 mm.
- Hot-face mean, min, max by x every 1 mm: hotwall_design280_r2_silica30_coarse.csv.
- Stations (axial planes; floor centre from the channel loop on the liner face, rib centre = floor centre + 20 deg; h_c from the 1 mm profiles interpolated):
    x mm   hot face under floor centre   under rib centre   mean under floor width   coolant-side floor mean   h_c floor basis   h_c wetted
    -10        1135.9 K                    1162.7 K            1137.3 K                 689.8 K                  32715            42279  W/m2K
    -4.9       1143.2                      1158.9              1144.7                   685.7                    35047            43529
    -3.2       1141.9                      1155.7              1143.1                   683.9                    35174            43540
    -1.6       1141.1                      1151.9              1142.2                   690.6                    34533            42410
     0         1140.2                      1149.6              1141.1                   685.9                    34336            42368
  (stations_floor_rib_design280_r2_silica30_coarse.csv). Under the rib centre the hot face is 9-27 K hotter than under the floor centre at these stations.
- Outlet T (mass average) 349.72 K; window dp (area average p_in - p_out) 1.599 bar; Q_hot 3213 W, Q_cool 3248 W per channel (x 9 for the engine window).
- Throat bin: floor mean 684.1 K, floor max 729.2 K, bulk 333.7 K, h_c floor basis 34336, wetted 42369 W/m2K.
- Section temperature pictures at x = -10, -3, 0, +10 mm: sections_T.png; section_x0_T/U pngs.
- Geometry of what was meshed: geometry_planes/channel_geometry_planes.csv and plane_summary.csv (axial planes -22.5..+20.5 mm every 0.25 mm; channel loop,
  hot face, closeout outer face; closed loops on 158 planes, the end planes -22.5..-20.25 and +19.5..+20.5 cut the helical sector partially and are flagged).
PROPERTY RANGE: IPA viscosity above 403 K and conductivity above 323 K are outside the table data, while the floor runs at 680-730 K near the throat and the
wall-adjacent fluid is far hotter than those limits. The near-wall fluid properties there are extrapolated table values, as in the earlier final runs.

FILES: data/ (all post outputs), prerun checks, inputs (in/), scripts (mesh280.py, mk280.py, mk280.sh, setup280.sh, chain280.sh, sets280.sh, mapinlet.py,
post/, secT.py, stations280.py, geoexport.py, inletfx280.py, report280.py, pp280.sh). The case directory itself is in P2_P3_cases/ with its STATUS.txt.
