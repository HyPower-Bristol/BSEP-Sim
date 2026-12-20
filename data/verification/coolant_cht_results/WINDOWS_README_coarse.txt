E5 coolant CHT (one helical channel, 40 deg periodic sector), Windows OpenFOAM v2312 chtMultiRegionSimpleFoam. Blind: no BSEP numbers used.

STATUS: 2.3x COARSE CONVERGED (iteration 6669, watcher criteria met). 2.3x fine and as built (fine) still running; their sets are added when converged.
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
  T              290 to 1200 K
  heat flux q    0 to 4.5e7 W/m2 (chosen to cover the as-built case, so the 2.3x maps look faint by design)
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
