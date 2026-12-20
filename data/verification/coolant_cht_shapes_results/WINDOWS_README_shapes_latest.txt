E5 coolant CHT on printable channel shapes: README
Blind: no BSEP result was used or compared. Walls smooth. x = 0 at the throat, coolant flows toward -x.

STATUS
Only cases listed under KEY NUMBERS are finished. Others in the spec are still running or queued.

KEY NUMBERS
hx65_teardrop_2p3x coarse: T_wg peak 1047.58 K at x 0.51 mm; floor T_wc 662.506 K and h_c 27737.1 W/m2K in the +0.5 mm bin; dp 196269 Pa; T_out 330.461 K; coolant enthalpy rise / hot-face heat +2.3%; wall heat / hot-face heat +2.6%; y+ max 1.72831
hx45_square_2p3x coarse: T_wg peak 1130.35 K at x 0.36 mm; floor T_wc 815.748 K and h_c 18085.6 W/m2K in the +0.5 mm bin; dp 33673.8 Pa; T_out 329.444 K; coolant enthalpy rise / hot-face heat +3.9%; wall heat / hot-face heat +4.4%; y+ max 1.05151
hx58_teardrop_2p3x coarse: T_wg peak 1079.77 K at x 0.43 mm; floor T_wc 723.703 K and h_c 22972.1 W/m2K in the +0.5 mm bin; dp 97596.2 Pa; T_out 330.006 K; coolant enthalpy rise / hot-face heat +2.9%; wall heat / hot-face heat +3.6%; y+ max 1.38485
hx58_teardrop_cleanSA coarse: T_wg peak 1470.73 K at x -13.45 mm; floor T_wc 902.691 K and h_c 22614.9 W/m2K in the +0.5 mm bin; dp 71638.7 Pa; T_out 360.985 K; coolant enthalpy rise / hot-face heat +3.2%; wall heat / hot-face heat +4.2%; y+ max 1.46313
hx45_square_cleanSA coarse: T_wg peak 1520.43 K at x -12.84 mm; floor T_wc 1027.7 K and h_c 17576.4 W/m2K in the +0.5 mm bin; dp 23291.3 Pa; T_out 358.841 K; coolant enthalpy rise / hot-face heat +3.9%; wall heat / hot-face heat +4.5%; y+ max 1.02452

COMPARISON WITH THE EARLIER 65 DEG RECTANGULAR RUN
The page tables compare with the rectangular coarse-mesh run with a developed inlet (artifact 90192591). That mesh differs: sharp corners, first-cell y+ up to 3.3, and a width correction table instead of a directly built width. Treat differences of a few K between the rectangle and the 65 deg teardrop as not resolved.

SETTINGS
OpenFOAM v2312 chtMultiRegionSimpleFoam, steady, k-omega SST integrated to the wall, turbulent Prandtl number 0.85. Same IPA table (76 bar, isobaric) and IN718 k(T) as the earlier CHT. Solid cp constant 500 J/kg K: a numerical setting with no effect on the steady state. Hot face: q = h_g(x) (T0 - T_wall), h_g and T0 from the supplied files. Closeout outer face adiabatic. Sector sides periodic.
Pressure solver changed from multigrid to conjugate gradient with a multigrid preconditioner, because the old one stalled on these meshes at start-up. This changes speed, not the equations.

INLET
Developed inlet. Each case first ran with a uniform inlet, then its own field on the section x = +17.5 mm, normal to the channel, was mapped onto its inlet at x = +30 mm: velocity scaled to the case mass flow, bulk temperature set to the case inlet T, temperature profile scaled by h_g(+30 mm)/h_g(+17.5 mm).
Source of each profile: that same case on that same mesh. Nothing was reused from another case or mesh.
hx65_teardrop_2p3x coarse: plug-inlet run to iteration 2226, then inlet mapped from its own field there; converged at 4370; (T - T_b) scaled by 0.6445
hx45_square_2p3x coarse: plug-inlet run to iteration 2006, then inlet mapped from its own field there; converged at 4397; (T - T_b) scaled by 0.6434
hx58_teardrop_2p3x coarse: plug-inlet run to iteration 2015, then inlet mapped from its own field there; converged at 4159; (T - T_b) scaled by 0.6440
hx58_teardrop_cleanSA coarse: plug-inlet run to iteration 2025, then inlet mapped from its own field there; converged at 3987; (T - T_b) scaled by 0.6391
hx45_square_cleanSA coarse: plug-inlet run to iteration 2006, then inlet mapped from its own field there; converged at 4594; (T - T_b) scaled by 0.6378

MESH
Section: fluid = 21-layer wall ring plus a core block; solid = 8 blocks. Coarse: 748,664 cells (526,176 fluid, 222,488 solid), 203 stations along the channel, first cell 0.3 um. Every OpenFOAM mesh check passes.
Corners rounded 0.2 mm, apex included. Teardrop: the area-preserving pentagon of SPEC.txt, apex toward -x (injector).

GEOMETRY CHOICES
SPEC.txt's "radial height" was implemented as height along the hot-wall normal in the meridional plane (smoothed over 3 mm, height corrected for the smoothing), as in the earlier CHT and as agreed with the CFD cross-checks session.
Width 1.5 mm is built normal to the channel, including contour slope and curvature. No correction table.

FLOW AREA, achieved against nominal including the fillet loss, x = -29 to +29 mm (tables: area_*.csv)
hx65_teardrop_2p3x coarse: rms deviation 0.49%, max 1.14%, mean ratio 0.9974; fillet loss 0.0248 mm2, nominal 2.225 mm2 at the throat
hx45_square_2p3x coarse: rms deviation 0.22%, max 1.11%, mean ratio 0.9987; fillet loss 0.0343 mm2, nominal 2.216 mm2 at the throat
hx58_teardrop_2p3x coarse: rms deviation 0.40%, max 1.01%, mean ratio 0.9979; fillet loss 0.0238 mm2, nominal 2.226 mm2 at the throat
hx58_teardrop_cleanSA coarse: rms deviation 0.40%, max 1.01%, mean ratio 0.9979; fillet loss 0.0238 mm2, nominal 2.226 mm2 at the throat
hx45_square_cleanSA coarse: rms deviation 0.22%, max 1.11%, mean ratio 0.9987; fillet loss 0.0343 mm2, nominal 2.216 mm2 at the throat

WIDTH, along the flat side wall's normal to the opposite wall, averaged over 9 heights, divided by nominal
x [mm]        -3      -2      -1       0      +1      +2      +3      +4
65 teardrop 0.9969  0.9964  0.9961  0.9785  0.9847  0.9814  0.9820  1.0014
58 teardrop 0.9977  1.0010  0.9950  0.9905  0.9860  0.9835  0.9851  0.9994
45 square   0.9995  0.9988  0.9971  0.9945  0.9943  0.9886  0.9955  0.9978
Single points differ by up to -0.26/+0.20 mm (65 teardrop) and -0.21/+0.15 mm (58 teardrop), most likely because the section shears slightly where the contour curves at the throat. The square stays within 0.03 mm.

CONVERGENCE
Stopped when, between successive 500-iteration windows: outlet T changes < 0.03 K, hot-face heat, coolant-wall heat and pressure drop < 0.1%, peak solid T < 0.1 K.

DEFINITIONS
Floor: channel faces from mid-fillet to mid-fillet on the liner side, by height above the liner face. (The earlier rectangular tables chose floor faces by direction. On a teardrop that rule wrongly picks up the sloped roof downstream of the throat.)
h_c floor basis = q_hot/(T_wc,floor mean - T_b). Bins are 1 mm in x. The two bins nearest the inlet are only partly filled: do not use them.

LIMITS
The coolant takes up about 2 to 4.5% more heat than enters the hot face (see KEY NUMBERS). The earlier rectangular runs showed the same kind of gap. Its cause was not established.
The wall peak at x = 0 to +1 mm, where the throat contour curvature jumps, also appears in the earlier rectangular runs.
IPA viscosity is supported by data only to 403 K and conductivity only to 323 K; near-wall coolant is hotter than that in every case.
CLEAN-GAS CASES (cleanSA): IPA properties are far outside their data at those wall temperatures. Treat the results as indicative only. IN718 k(T) is linearly extrapolated above 1300 K, and the hot wall exceeds that here. No property or strength limit of the metal is modelled.
