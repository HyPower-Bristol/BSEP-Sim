E5 coolant CHT (one helical channel, 40 deg periodic sector), Windows OpenFOAM v2312 chtMultiRegionSimpleFoam. Blind: no BSEP numbers used.

STATUS: ALL CASES CONVERGED. 2.3x coarse (6669 iterations), 2.3x fine (11845), as built fine (18923, restarted from the 2.3x fine field at 5000 and run 18903 further iterations), and the combined coarse rerun (6876, files only, see *_mapped_s5.*).
Convergence criteria (all over successive 500-iteration windows): outlet bulk T within 0.03 K, hot-face and coolant-wall heat integrals and inlet-outlet dp within 1e-3 relative, peak solid T within 0.1 K, and at least 1500 iterations after the hot-face fix.

NUMERICAL SETTING: solid cp is constant, 500 J/kg K. This is not a tuned model parameter.
- Why: OpenFOAM's external-wall condition (q = h_g (T0 - T_wg), mixed form with refValue T0 = 2772.71 K) is applied to the solid enthalpy. With a temperature-dependent cp, the applied flux becomes h_g (T0 - T_wg) x [mean cp over (T_wg..T0) / cp(T_wg)]. That inflated the earlier run by 1.25-1.30x.
- Effect: constant cp makes the conversion exact. A steady solution does not depend on solid cp otherwise.
- Check (fine mesh): per face, solver flux / (h_g_table x (T0 - T_wg)) = 0.993-1.008 at x = +24.5, +10.5, +0.5, -0.5, -10.5 and -24.5 mm.

File names: <case>_<tag>_<view>.png. Cases: resid2p3_fine, resid2p3_coarse, asbuilt_fine. Tags: interim_it<N> or converged.
Views:
  throat_section_T_full            axial plane x = 0 through liner, channels, ribs and closeout (the solved sector plus 8 rotated copies)
  throat_section_T_zoom_mesh       same plane, zoomed on the solved channel with the mesh edges (fluid and solid cells)
  channelnormal_section_T / _U     section normal to the channel at x = 0. T in fluid and solid. |U| in the fluid, with arrows for the in-plane (secondary) velocity at 0.04 mm per m/s.
  longitudinal_section_T           section along the channel centreline with the helix unwrapped: x [mm] horizontal, radius r [mm] vertical
  3d_hotwall_T / 3d_hotwall_q      gas-side wall T and heat flux on the liner, x = -25..+25 mm (sector plus 8 rotated copies)
  3d_coolantwall_q                 heat flux into the coolant on the wetted walls of one channel
  3d_streamlines_U                 coolant streamlines through the helix, coloured by |U|
  convergence                      initial residuals, outlet bulk T, wall heat integrals and peak solid T (= peak T_wg) against iteration

COMMON COLOUR SCALES (fixed and identical in every case):
  T              290 to 1750 K (widened from 1200 K so as built is not saturated; all figure sets re-rendered on it)
  heat flux q    0 to 3.0e7 W/m2 (covers as built, whose peak bin is 2.37e7)
  |U|            0 to 30 m/s
All use the Turbo colour map.

DATA (1 mm axial bins, bin centres, x = -25..+25 mm):
lineplot_<case>.csv (all-wetted-wall basis):
  T_wg_mean_K    area-mean gas-side wall T
  T_wc_mean_K    area-mean over ALL wetted walls (floor, sides, ceiling)
  q_hot_W_m2     area-mean gas-side heat flux
  T_b_K          mass-flow-weighted bulk T
  p_b_Pa         volume-mean static p
  h_c_W_m2K      q_cool_wetted_mean / (T_wc_mean - T_b)
floorprofile_<case>.csv (BSEP basis plus breakdown), x = -30..+30 mm:
  floor faces    wetted faces whose fluid-outward normal has radial component < -0.7, i.e. facing the hot wall. Ceiling: > +0.7. Sides: the rest.
  T_wc_floor_mean / _centre / _min / _max   floor area-mean; floor faces within +-15 % of the floor width of its mid-line; min; max
  T_wc_wetted_mean                          area-mean over all wetted walls
  h_c_floor_basis_W_m2K                     q_hot / (T_wc_floor_mean - T_b), BSEP's basis
  h_c_wetted_W_m2K                          q_wetted_mean / (T_wc_wetted_mean - T_b)
  q_floor, q_sides, q_ceiling, q_wetted_mean   area-mean heat flux into the coolant on each wall class
  Q_coolant_per_axial_m, Q_coolant_per_path_m  heat into the coolant per metre of x and per metre of channel path
  Q_hot_sector_per_axial_m                     heat into the liner through the hot face of the 40 deg sector, per metre of x
  path_factor_ds_dx                            path length of the mass-weighted centreline per unit x
  A_floor / A_sides / A_ceiling / A_wetted_per_path_m   wetted area per metre of channel path
key_numbers.csv (per case):
  - peak T_wg and its x; throat q_hot
  - throat T_wc on the floor basis (mean and centre) and the wetted basis, with h_c on each basis
  - outlet T, window dp, iterations
  - energy balance: Q_hot (into liner), Q_coolant_walls (into fluid), Q_mdot_dh = mdot (h_out - h_in) from the IPA table, and residual (Q_mdot_dh - Q_hot) / Q_hot

Setup in brief:
- Inlet x = +0.030 m: 300.826 K, 0.03486 kg/s. Fixed outlet p 74.555 bar.
- Hot face: h_g from gas_side_profile_residual_2.3x.csv; T0 = 2772.71 K.
- IPA: isobaric 76 bar tables. IN718: k(T). k-omega SST.
- Mesh flow area matched to 1.5*h(x) within 0.3 % rms (v2 geometry).

ENERGY BALANCE AND THE FLUID-SOLID INTERFACE (2.3x coarse, converged)
  Q_hot (into the liner through the hot face)   2888.4 W
  Q_coolant (into the fluid at the wetted walls) 3043.0 W
  mdot (h_out - h_in), IPA table                 3009.4 W
  - The liner's end faces and outer wall are adiabatic and its sides are periodic, so Q_coolant should equal Q_hot.
  - The +5.4 % excess is the same enthalpy-form conversion as at the hot face, now acting in the coupled fluid-solid condition: IPA cp varies strongly between the wall-adjacent cells.
  - It bounds the interface effect at about +5 % of heat into the coolant (coolant-side heat flux and dh slightly high).
  - The fluid itself closes: mdot*dh against Q_coolant is -1.1 %.

MESH GEOMETRY FILES: cht_mesh_geometry_fine.csv, cht_mesh_geometry_coarse.csv, per 0.5 mm axial bin. Columns:
  - as-meshed flow area A (fluid volume per centreline length) against nominal 1.5*h(x)
  - wetted perimeter, Dh against nominal, implied width and height
  - centreline angle from the axis, centreline and hot-wall radius, width-correction factor
  Local helix angle per radius as built: tan(phi) = tan(65 deg) * r / r_hot (65 deg at the hot wall).
  checkMesh:
  - fine: fluid max non-orthogonality 55.6 deg, max skewness 0.289, max aspect ratio 388; solid max non-orthogonality 70.3 deg (1 face, in the closeout at x = -0.75 mm, r = 11.4 mm, 1 mm below the adiabatic outer wall), max skewness 0.486, max aspect ratio 476.
  - coarse: fluid max non-orthogonality 66.0 deg, max skewness 0.287, max aspect ratio 274; solid max non-orthogonality 40.8 deg, max skewness 0.511, max aspect ratio 378.
  All Mesh OK.

WALL TREATMENT: wall-resolved low-Re k-omega SST. nutLowReWallFunction (nut = 0 at the wall), omegaWallFunction (v2312 blended, viscous-sublayer value at y+ ~ 1), k = 1e-10 at the wall. The y+ statistics and floor first-cell height are in the scalars file.

MESH CHANGE, 2.3x (coarse -> fine; both converged)
  peak T_wg                      1038.5 -> 1033.1 K  (x = +0.49 / +0.45 mm)
  throat T_wc floor mean/centre  658.2 / 680.8 -> 646.8 / 668.1 K
  throat h_c floor basis         27928 -> 28959 W/m2K (+3.7 %)
  throat h_c wetted basis        33798 -> 34852 W/m2K (+3.1 %)
  T_out                          331.20 -> 330.96 K
  window dp                      214.2 -> 221.4 kPa (+3.4 %)
  Q_hot / Q_coolant / mdot*dh    2888 / 3043 / 3009 -> 2896 / 3022 / 2984 W
  interface excess (Q_coolant - Q_hot)/Q_hot   +5.4 % -> +4.3 %
  y+ floor mean/max (window)     1.89 / 3.45 -> 1.00 / 1.76
  y+ sides mean/max (window)     0.81 / 2.90 -> 0.40 / 1.52
  first cell on floor            0.59-1.15 um -> 0.30-0.58 um
  cells fluid/solid              375,347 / 259,434 -> 859,100 / 610,600
  iterations to the criteria     6669 -> 11845
Fine scalars include Dean number (3749 at x = 0), centreline helix angle (69.9 deg at x = 0), liner thickness as meshed (min 0.785, mean 0.799 mm), and secondary velocity at x = 0 (max 0.65, mean 0.21 of u_b).
0.25 mm throat profiles over x = -2..+3 mm for both meshes: throat25_resid2p3_coarse.csv and throat25_resid2p3_fine.csv.

INLET CONDITION
- Coolant inlet at x = +30 mm: uniform plug velocity (flowRateInletVelocity, 0.03486 kg/s), uniform T (fixedValue: 300.826 K for 2.3x, 313.764 K for as built), k from 5 % intensity, omega from a 0.12 mm mixing length. Not mapped, recycled or developed.
- The inlet face is the helix-normal end cut of the channel: at x = +30 mm on the hot-wall centreline, oblique to x.
- Path length from the inlet to x = +25 mm is about 12.9 mm (about 7 Dh).
- The wall-averaged h_c entrance transient is over by x = +27.5 mm (about 6.5 mm of path, about 3.5 Dh).
- The +29.5 and +28.5 mm bins are only partly filled because the oblique inlet cut crosses them (ds/dx 1.70 and 2.10 against about 2.58). Do not use them.

THROAT BUMP AT x = 0 to +1 mm (geometry artefact of the CFD model)
- A local bump of about +30 K in T_wg and floor T_wc, with h_c_floor_basis dipping about 10 %. It peaks at x = +0.5 mm, is about 1.5 mm long, spans the whole channel width, and is reproduced on both meshes at the same x.
- Not a block or cell-count artefact: each mesh is a single block along the flow at uniform axial spacing, with constant cell counts across the channel and liner.
- It coincides with the steepest part of the as-meshed width correction (circumferential half-angle factor from 1.13 at x = -0.25 mm to 0.99 at +1.75 mm, floor lateral extent shrinking from 1.41 to 1.27 mm) and with the throat contour curvature jump (upstream throat arc R1 = 4.0 rt to downstream 0.382 rt; corrected wording, the mesh follows BSEP r_hot(x)).
- Flow area remains matched to 1.5*h within about 1 %. Exclude x = 0 to +1 mm from point-wise comparison, or treat it as a model artefact.
- 0.25 mm data: throat25_<case>.csv

AS BUILT (fine mesh, converged)
  - Inlet 313.764 K, outlet 76.118 bar, h_g from gas_side_profile_as_built.csv. Started from the 2.3x fine field at iteration 5000 via mapFields, with inlet T and outlet p values reset.
  - Six-station h_g check after 20 iterations: ratio 0.994-1.010, totals 9455 against 9450 W.
  - Peak T_wg 1694.2 K at x = +0.39 mm. Throat floor T_wc mean / centre / min / max: 1185.8 / 1242.1 / 1104.5 / 1269.1 K.
  - Throat h_c: floor basis 26497 W/m2K; wetted basis 31503 W/m2K, with wetted-mean T_wc 630.2 K.
  - T_out 381.16 K, window dp 156.8 kPa, p_in 77.686 bar.
  - Energy: Q_hot 7435.8 W, Q_coolant 7677.3 W, mdot*dh 7578.1 W. Residual +1.9 %; interface excess (Q_coolant - Q_hot)/Q_hot +3.2 %.
  - y+ floor in the window (min / mean / max): 0.0024 / 0.39 / 0.63; sides: 0.0027 / 0.73 / 1.80.
  - Dean number: 8424 at x = 0, 10836 at -20 mm, 3506 at +20 mm. Secondary velocity at x = 0: max 0.62, mean 0.25 of u_b.
  - Wall temperatures are far beyond the IPA property validity (viscosity to 403 K, conductivity to 323 K): UNVALIDATED.
  - Throat bump: also present here, with T_wg 1636 K at x = -1.5 mm, 1676 K peak at +0.5 mm and 1632 K at +1.5 mm.
COMBINED COARSE RERUN (5 mm-smoothed width plus developed inlet): files *_resid2p3_coarse_mapped_s5.*, hc_ratio_vs_path_*, inletmap_report_*, cht_mesh_geometry_coarse_s5.csv. The throat step is unchanged (not the width correction); the developed inlet changes window h_c by 1 % or less.
