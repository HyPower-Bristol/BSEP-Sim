TC-A channel, tca_split_jpl_silica30, coarse mesh. Conjugate heat transfer, 17 December 2026. Worst design case: JPL clean-gas level with a 30 um silica layer.
Hot side: q = h_g_eff(x) x (2772.7 K - T_metal hot face). Silica and radiation are already included in h_g_eff(x); no layer is modelled in the mesh, so the hot face here is the metal surface.
 h_g_eff(x) is frozen at BSEP's wall temperature (it does not respond to the CFD wall temperature). No BSEP values or measured data appear in this file set.
Geometry is the meshed one: 65 degrees to the generatrix at the liner coolant face, 9 channels, 1.5 mm wide, gable 38.72 degrees toward the injector, 0.2 mm corners, liner 0.8 mm (1.20 mm floor
 at the throat), closeout 1.0 mm. Window -22.5 to +20.5 mm. The engine roof was reshaped on 17 December (32 degrees, 1.26 mm, split downstream of +26 mm removed); this run does not include that change.
Same mesh, solver and settings as tca_split_2p3x coarse (IPA tables, k-omega SST, Pr_t 0.85, measured Haynes IN718 conductivity held at 27.1 W/m K above 1273 K). Only h_g_eff(x) and the inlet
 temperature (312.55 K) differ. The two cases have different gas sides on purpose: tca_split_2p3x uses Bartz x 0.247 with no layer.

MAIN NUMBERS
 Peak metal hot-face temperature   1173.4 K at x = +0.47 mm
 Channel floor, 0 mm bin, max       754.2 K. Highest floor bin over -20..+19 mm: 789.9 K at +12 mm (inlet-affected zone)
 Pressure drop over the window     1.630 bar
 Coolant, in / out                 312.6 / 342.4 K, 0.034863 kg/s per channel
 Coolant h at the throat, floor basis 30746 W/m2K

HEAT CLOSURE, one channel
 Hot face (h_g_eff x (T0 - Tw) x A)            3101.0 W
 Metal to coolant wall, from k dT/dn          3100.4 W
 Coolant walls, solver run-time sum (qCool, mean of the last 500-iteration window)  3108.7 W
 Coolant walls, recomputed after the run (wallHeatFlux, -postProcess)   3131.0 W  (= Q_cool_W in the scalars file; wall_balance_residual = Q_cool_W / Q_hot - 1 = +0.0097)
 Coolant enthalpy rise, mdot dh               3111.5 W  (= Q_fluid_mdot_dh_W)
 Enthalpy rise against hot-face heat: +0.34 %. Run-time coolant-wall sum against metal side: +0.27 %. Recomputed against metal side: +0.99 %.
 The h_c wetted column uses the recomputed wall flux, so it is slightly high. The floor-basis h_c uses the hot-face heat flux and is not affected.

CONVERGENCE: stopped when outlet temperature, both heats, pressure drop and peak temperature were steady between two 500-iteration windows (peak moved 0.01 K, outlet 0.03 K,
 hot-face heat <0.001 %, coolant-wall heat 0.004 %, pressure drop 0.03 %). Iterations: 2018 with a plain inlet, then 2911 with the mapped inlet (one mapping from +14.5 mm, q scaling 0.8043).
 x > +10 mm is inlet-affected, as for tca_split_2p3x. The mapped inlet carries a hot near-wall layer (inlet T up to 647.8 K, 499.3 K in tca_split_2p3x); the 789.9 K floor bin at +12 mm may come from it (not tested).

MESH: coarse, 526176 fluid + 222488 solid cells, y+ mean 0.49, max 1.71. On tca_split_2p3x the fine mesh gave a 4.2 K lower peak, up to 8.4 K lower hot-wall mean and up to 21.8 K lower floor mean (at -6 mm).

ACHIEVED GEOMETRY (same mesh as tca_split_2p3x coarse; area_tca_split_jpl_silica30_coarse.csv is a copy of area_tca_split_coarse.csv)
 centroid-line path, whole mesh 115.1 mm; x from -21.11 to 19.81 mm
 -20, 8.001, 4.2069, 2.103, 66.2, 69.9, 2.984
 -10, 5.565, 2.2217, 1.597, 66.8, 67.9, 2.676
 -3, 5.566, 2.2219, 1.597, 67.5, 67.6, 2.629
 0, 5.596, 2.2258, 1.591, 68.1, 68.2, 2.695
 10, 7.759, 3.9124, 2.017, 66.6, 68.8, 2.810
 20, 8.397, 4.4759, 2.132, 66.7, 67.9, 2.682

Read before using
- IPA properties are not validated above 403 K (viscosity) and 323 K (conductivity). The channel floor is far above both.
- h_g_eff is an input. Any error in the gas side goes straight into these temperatures.
- The last bins at each end are cut obliquely by the channel ends. Use -20 to +19 mm at most. x > +10 mm is affected by the inlet.
- Metal hot-face max per bin includes the lateral variation across the channel pitch.

FILES: metal_hotface_by_station_silica30.csv (per 1 mm station: hot-face mean/max/min, q, bulk T, floor max, h_c floor basis); scalars_, profile_, profile_floor_, hotwall_, throat_0.25mm_, area_ as for tca_split_2p3x.
Columns: T_wg = metal hot face, T_wc = channel wall, bins of 1 mm centred on whole millimetres. h_c floor basis = hot-face heat flux / (mean floor temperature - bulk). h_c wetted = coolant-wall heat flux / (mean wall temperature - bulk). W/m2K.
