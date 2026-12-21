P3: VISCOUS NOZZLE THRUST, R2 1.0 r_t AGAINST 0.382 r_t, TC-A case B contour. OpenFOAM v2312, 2026-12-19. Spec: SPEC_nozzle_r2.txt (artifact 1ad18eab).
Status: T1, T2, T3, T4 all run to 8000 iterations; every applicable check passes. Not compared with the Euler result, Bartz or earlier runs; nothing tuned.

SET-UP
- Meshes by the CR7/B1 recipe (cr7mesh.py; same knots from the throat, same radial grading; no extra knot needed at the parabola start, the wall is a polyLine
  through the smoothed contour): R2 1.0 = contour_r2_1p0.csv (identical file to contour_cr7.csv, so the mesh is the CR7 coarse mesh), 33,540 cells;
  R2 0.382 = contour_r2_0p382.csv, 33,454 cells (389 x 86; one duplicate contour point dropped in each; wall smoothing max deviation 0.36 / 0.82 um).
- T1, T2: as CR7 N2 (rhoPimpleFoam LTS, SST, inlet 2 % and 2.6 mm, B1 inlet p0 6 MPa and T0 2772.71 K uniform, U/h relaxation 0.7, turbulence 0.7, Pr_t 0.85,
  Co 0.5 to 2000 then 0.2 to 8000, averages 7000-8000), wall isothermal 1000 K everywhere, wallShearStress averaged too.
- T3, T4: inviscid on the same meshes: laminar with mu = 0 and kappa = 0 (transport polynomial coefficients zeroed), slip wall, adiabatic wall (zeroGradient T),
  no viscous-work source, no turbulence fields; same inlet, schemes, iteration plan. yPlus is not computed (nu = 0).
- Thrust F = integral over the exit plane of (rho u_x^2 + p - p_a) dA x 72, p_a 101325 Pa (0 for vacuum), from the averaged fields at the exit faces.
  Isp = F / (mdot g0), g0 9.80665, mdot = the solver's own outlet flux sum (phi), averaged 7000-8000.
- Axial momentum balance (fluid control volume, n outward): inlet and outlet (rho u_x (u.n) + p n_x) dA plus wall pressure and viscous traction; the viscous normal
  stress on the inlet and outlet planes is not included. The wall-shear sign is fixed by physics (in the barrel the wall must pull the gas toward -x), not by the balance.

RESULTS (4 significant figures; p3_summary.csv)
case  R2/rt  mdot kg/s  F_sl N  F_vac N  Isp_sl s  Isp_vac s  exit p (mass avg) Pa  exit Mach  exit u_x m/s  wall pressure force x N  wall shear force x N
T1    1.0    0.8052     1957    2118     247.9     268.3      1.146e5               3.029      2411          6777                     36.12
T2    0.382  0.8052     1958    2119     248.0     268.4      1.137e5               3.030      2412          6776                     35.72
T3    1.0    0.7914     1987    2148     256.1     276.8      1.116e5               3.092      2497          6782                     0
T4    0.382  0.7914     1988    2149     256.1     276.9      1.107e5               3.093      2498          6781                     0
(wall forces are those of the gas on the wall, x-components, full engine; positive = toward +x.)
ONE LINE, viscous: T1 (R2 1.0) F_sl 1957.4 N, Isp_sl 247.89 s | T2 (R2 0.382) F_sl 1958.2 N, Isp_sl 247.98 s | T2 - T1 = +0.785 N (+0.040 %), +0.091 s.
ONE LINE, inviscid: T3 (R2 1.0) F_sl 1987.3 N, Isp_sl 256.06 s | T4 (R2 0.382) F_sl 1987.8 N, Isp_sl 256.12 s | T4 - T3 = +0.476 N (+0.024 %), +0.060 s.
Viscous increment on the same mesh (viscous minus inviscid): R2 1.0: -29.9 N, -8.17 s; R2 0.382: -29.6 N, -8.14 s. This includes the 1000 K wall's heat
removal (about 230 kW) and its effect on mass flow (0.8052 against 0.7914 kg/s), not friction alone.

CHECKS (CR7 checks 1-5 plus the P3 additions)
- 1 flip: all four PASS (no cell and no wall face over 2 %; local zones max 3.7e-8 viscous, 1.7e-6 inviscid). flip_T*.log, flip_T*_faces.csv.
- 2 energy: T1 +0.10 %, T2 +0.11 % of the wall heat (complete balance); T3 +0.013 %, T4 +0.012 % (total-enthalpy flux out over in, adiabatic). PASS.
- 3 y+: T1 max 0.398, T2 max 0.415, no face above 0.5. PASS. T3, T4: not applicable (slip wall, nu = 0).
- 4 halves: T1, T2 region means within 0.003 %, faces within 0.004 % (q_wall); T3, T4 on wall pressure, within 4e-5 %, faces within 0.007 %. PASS.
- 5 drift: T1 -0.0039 %, T2 -0.0038 % (total wall heat); T3, T4 on outlet mass flow and inlet pressure, within 0.0002 %. PASS.
- mass flow in/out (phi sums): T1 0.0002 %, T2 0.0002 %, T3 0.00002 %, T4 0.00004 % (limit 0.05 %): PASS. From the averaged exit/inlet fields instead the
  difference is 0.049 % (T1), 0.048 % (T2), 0.013 % (T3), 0.012 % (T4): product of averages, cell-centre patch values; reported, not used for the check.
- momentum balance: residual -0.007 % (T1), -0.016 % (T2), +0.013 % (T3), +0.001 % (T4) of F_sl (limit 0.2 %): PASS, so thrust is given.
FILES: p3_summary.csv, p3_thrust.csv (all terms), p3_checks_phi_and_inviscid.csv, summary.csv rows T1/T2 (CR7 post: balance, y+, halves, drift, inlet values),
faces_T1.csv, faces_T2.csv, history_T1/T2.csv, flip files, scripts (cr7mesh.py, cr7case.py, mkeuler.py, run_p3.sh, p3run2.sh, cr7flip.py, cr7post.py, p3thrust.py, p3inv.py),
blockMeshDict_cr7 (R2 1.0) and blockMeshDict_r2_0p382.
