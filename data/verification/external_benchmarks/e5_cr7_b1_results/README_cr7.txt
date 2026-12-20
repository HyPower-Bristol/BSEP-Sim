B1 ON THE NEW E5 CHAMBER (contraction 7), Windows OpenFOAM v2312, 2026-12-19. Spec: SPEC_cr7.txt (artifact fea5acf4, sha256 ad8344cc...). Blind: no Bartz, B1 or B2 numbers are compared.

GEOMETRY AND MESH
- contour_cr7.csv as sent (sha256 22c6805d...), injector face x = -190.301 mm to exit x = +57.098 mm, throat r 8.21402 mm at x = 0. Not edited.
  The mesher drops one exact duplicate point (x = -30.3119733 mm, listed twice at the cone end); nothing else is removed.
- Mesh by the B1 recipe: caseG_mesh.m (the MATLAB mesher that built the B1 G1 mesh) ported to Python (cr7mesh.py). The port reproduces the B1 blockMeshDict
  byte for byte from contour_e5.csv. 2-D axisymmetric 5 deg wedge, wall as polyLine through the contour smoothed by local quadratic least squares over +-0.25 mm
  (max deviation 0.36 um on cr7). Axial spacing law unchanged: knots at the injector face, -40, -16, -3, 0, +3, +16 mm and the exit, with cell sizes
  2.0, 1.0, 0.3, 0.08, 0.08, 0.15, 0.5 and 1.0 mm, geometric between knots. The first face centre is 1.0 mm from the injector face, and barrel faces are
  1.0-2.0 mm apart. Radial: 86 cells, 34 core cells of 0.2 mm and 52 wall cells growing 1.15, the first cell 0.14 um at the throat radius. Grading is
  fractional, so in the barrel the first cell scales with r (0.37 um).
- N1, N2, N3: 33,540 cells (390 axial x 86 radial), 390 wall faces.
- F3: 38,356 cells (446 x 86), 446 wall faces. Axial-only refinement: 0.5 mm cells from the injector face to 24 mm from it and over -44.419..-24.419 mm
  (10 mm either side of the cylinder end, x = -34.419 mm). Outside those zones the spacing grows as 0.5 mm + 0.18 x distance, capped at the coarse spacing,
  so neighbouring cells differ by 1.196 at most (limit 1.2). Blocks the refinement does not touch (-16 mm to the exit) keep the coarse cells exactly.
  Wall-normal layers are as coarse. Built: 48 cells of 0.498 mm from the face to 24 mm, 39 cells of 0.497-0.498 mm inside the cylinder-end zone.
- checkMesh: the only failure is the high-aspect-ratio warning that B1's mesh also gives (wall cells by design). Max non-orthogonality 29.8 deg, max skewness 0.33.

GAS: gas_properties.csv (unchanged from B1): frozen single gamma 1.21154, R 392.549, cp 2248.18 constant, Pr 0.63603 constant, mu = 9.9034e-5 (T/T0)^0.6.
  The constant/ files (thermophysicalProperties, transport.inc polynomial fit, fvOptions viscous-work source) are copied from the B1 case of the same model.

SOLVER AND SETTINGS (fixed before any run; as the A1 runs that passed)
- rhoPimpleFoam with local time stepping (localEuler), transonic, 1 outer corrector, 4 pressure correctors, rDeltaTDampingCoeff 0.05, rDeltaTSmoothingCoeff 0.1.
- Equation relaxation: U and h 0.7, turbulence (nuTilda or k, omega) 0.7, p and rho 1. Pr_t 0.85. Schemes as B1 (linearUpwind U and h, upwind turbulence).
- Iterations: maxCo 0.5 to 2000, then maxCo 0.2 to 8000. Averages over 7000-8000 (fieldAverage), halves 7000-7500 and 7500-8000. 3 MPI ranks per case.
- Start: 1-D isentropic flow from the local area ratio (uniform over each section, velocity along the local wall slope), with the inlet turbulence level
  everywhere. (B1's earlier lineage started from rest at p0 and T0; there is no earlier cr7 solution to start from.) F3 also starts from the 1-D state, not from N3.

BOUNDARY CONDITIONS
- Inlet (injector face), as B1: uniform total pressure 6.000 MPa (totalPressure) and total temperature 2772.711 K (totalTemperature, gamma 1.21154);
  velocity from pressureInletOutletVelocity (zero-gradient flux, normal inflow), so the inlet velocity and mass flow come out of the solution.
  This is the B1 inlet unchanged; only the face position moved.
- Inlet turbulence:
  N1  SA, nuTilda 4.0e-5 m2/s (the B1 SA value). Inlet nu is 1.80e-5, so chi = 2.2 and nut/nu = 0.066 in the core of the first column ("about 0.1").
  N2  SST, 2 % intensity (turbulentIntensityKineticEnergyInlet), 2.6 mm mixing length (turbulentMixingLengthFrequencyInlet): the B1 SST inlet.
  N3  SA, nuTilda 1.7330e-2 m2/s. B2 recipe: equal inlet eddy viscosity to SST at 10 % and 2.6 mm, nuTilda = sqrt(1.5) u I Cmu^0.25 L with I = 0.10 and
      L = 2.6 mm. u = 99.359 m/s is N1's mean core axial velocity at iteration 8000 in the first cell column (x = -189.30 mm, 17 cells with r < 9 mm), the same
      sampling B2 used on B1 (the 1-D isentropic value at A/A* = 7 is 97.34 m/s). The SA damping fv1 is about 1 at this chi (960), so nut is about nuTilda.
  F3  as N3 (1.7330e-2).
- Wall: no slip, isothermal; wall_temperature_cr7.csv interpolated linearly at the wall face centres (633.7..1069.4 K on the faces).
- Outlet: supersonic, p zero gradient, U and T inletOutlet.

ACCEPTANCE CHECKS (SPEC_cr7.txt, applied as written)
1 Flip: four more single iterations written from 8000 (8001-8004) in a copy of the case; three consecutive pairs; worst pair per cell or face.
  Cells: relative change of p, T, |U| (as |dU|/|U|) and nuTilda (SA) or k and omega (SST); share of cells over 2 % in any field <= 0.1 %.
  Wall faces: q_wall and the wall-adjacent cell's p, T, |U| and turbulence fields; share of faces over 2 % in any of these <= 1 %;
  and no face over 2 % within 40 mm of the injector face or within 10 mm of the cylinder end (45 faces coarse, 100 faces F3).
2 Complete exit energy balance (flow enthalpy + kinetic energy + wall heat + axial conduction and viscous work, column by column, at the last full column)
  within 3 % of the total wall heat. The flow-only sum is reported too.
3 y+ at every wall face at 8000; faces above 0.5 listed with x; above 1.0 fails.
4 Halves: region means of q_wall (second half against first) within 1 %; no face beyond 4 mm from the injector face over 5 %.
  Regions: barrel (injector face to x_cyl_end), convergent (x_cyl_end to -0.7 r_t), throat (-0.7 r_t to +0.4 r_t), divergent (+0.4 r_t to exit).
5 Drift: mean total wall heat over 7000-8000 against 6000-7000 (every iteration), within 0.5 %.
6 Reported: inlet p (area average), inlet Mach (rms), p0 from those, inlet T, the core values of the first column, mass flow in and out over the
  single-gamma ideal (0.7933 kg/s, recomputed here from the gas file and r_t), total wall heat to the throat (x < 0) and to the exit.
A failed check would withdraw the case; none failed. Faces above y+ 0.5: N3 one face, x = -189.30 mm (first face, 0.541); F3 one face, x = -190.05 mm
(first face, 0.910). N1 and N2 have none. The very first faces carry the leading-edge peak of the new boundary layer at the injector face, so 'peak q' is
also given beyond the first 4 mm in summary.csv.

NOTE ON THE PROFILE (description only): in every case q_wall falls along the downstream throat arc (radius 1.0 r_t, curvature 0.122-0.132 /mm in the
contour) and levels off where the arc meets the bell, x = 3.21 mm (curvature -0.006 /mm after it). The first one or two faces at the injector face carry the
leading-edge peak of the boundary layer that starts there; summary.csv gives the peak with and without the first 4 mm.

SIGN AND UNITS: q_wall positive into the wall, W/m2. x from the throat, m. Totals are for the full 360 deg (wedge x 72).
h_T0 = q_wall / (T0 - T_wall) is listed only as a convenience on the same basis as B1's files.

FILES
summary.csv                one row per case: inlet values, mass flow, wall heat totals, every check number and verdict
faces_<case>.csv           every wall face: x, r_wall, T_wall, q_wall, p_wall, y+, first cell centre wall distance, face area (wedge), h_T0, q per half, half-to-half %, iteration sd
history_<case>.csv         total wall heat (full engine, kW) every 500 iterations from 500 to 8000
flip_<case>_faces.csv      check 1 per wall face: worst change per quantity; flip_<case>_summary.txt the totals
flip_<case>.log            check 1 printout (per field, cells and faces)
blockMeshDict_cr7.txt, blockMeshDict_cr7_F3.txt   the meshes; cr7mesh.py, cr7case.py, run.sh, cr7flip.py, cr7post.py   the scripts as run

WHAT DIFFERS FROM THE SPEC'S WORDING
- N2 started alongside N1 (cores were free), and N3 and F3 started together after N1 gave the inlet velocity. The spec's order was N3 and N1 first, then N2 and F3.
- F3 starts from the 1-D state, not from N3 interpolated (the spec allowed either); the drift check (5) decides that it settled.
