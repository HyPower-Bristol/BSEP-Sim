# Feature status

Every feature has a validation rank from 1 to 5.

| Rank | Name | Meaning |
|---|---|---|
| 5 | Validated | Compared against measured test data, with the held residual stated. |
| 4 | Verified | Agrees with an independent code, an exact solution or a hand calculation that was run. |
| 3 | Works, unchecked | Implemented and runs. No independent check yet, so results are UNVALIDATED. |
| 2 | Partial | Partly built, or its check disagrees or was withdrawn. |
| 1 | Not built | Listed so someone can pick it up. |

The rank measures how well a result has been checked. Accuracy is a separate question. A rank-5 model can still be far off, and the notes give the residual. The regen march, for example, over-predicts coolant temperature rise by 1.3 to 3.1 times.

Ranks are kept in `docs/status/features.csv`. A rank of 4 or 5 must name its evidence there (a `bsep verify` registry check, a test, or a hand calculation), and CI checks that it does.

## Summary

| Area | 5 | 4 | 3 | 2 | 1 |
|---|---|---|---|---|---|
| CAD and manufacturing | 0 | 8 | 12 | 1 | 0 |
| CFD and FEA | 0 | 4 | 3 | 2 | 1 |
| Cooling and thermal | 1 | 11 | 6 | 7 | 0 |
| Cross-cutting | 0 | 8 | 8 | 10 | 0 |
| Data reduction and comparison with a fire | 0 | 11 | 1 | 1 | 0 |
| Design modes (fixed / solved / range / target / limit) | 0 | 7 | 3 | 1 | 0 |
| Engine designer: sizing, contour, performance | 0 | 20 | 1 | 2 | 2 |
| Injector and stability | 1 | 11 | 1 | 1 | 0 |
| Learning and basic performance | 0 | 14 | 2 | 2 | 0 |
| Optimisation and studies | 0 | 12 | 1 | 1 | 0 |
| Reports, review, sponsor | 0 | 3 | 6 | 1 | 0 |
| Structures and life | 0 | 11 | 2 | 5 | 0 |
| Test day (fixed hardware) | 0 | 12 | 8 | 0 | 0 |
| Vehicle and flight | 0 | 7 | 0 | 1 | 0 |
| Views of results | 0 | 3 | 40 | 3 | 0 |
| tools/ scripts that should become features | 1 | 3 | 2 | 4 | 0 |
| **All** | **3** | **145** | **96** | **42** | **3** |

## Learning and basic performance

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| L01 | Ideal c*, Isp, Tc, gamma, molar mass for a propellant pair at given Pc, O/F, eps | 4 Verified | registry:rpa<br>handcalc:docs/verification/hand-calcs.md#Performance | thermochem within 0.07 % of RPA. Bartz h/q differs 36 % (see H01) |
| L02 | O/F sweep with the optimum O/F marked for Isp and for c* | 4 Verified | test:tests/test_optimise.py::test_sweep_of_cstar_hand_check_and_speed | c* hand ratio 0.995-1.03 over the sweep |
| L03 | Pc sweep (Isp, c*, Cf vs chamber pressure) | 4 Verified | test:tests/test_performance_checks.py::test_pressure_sweep_against_a_perfect_gas | against a perfect gas at 15 to 60 bar |
| L04 | Area-ratio sweep with the optimum expansion (Pe = Pa) marked | 4 Verified | test:tests/test_optimise.py::test_case6_optimum_expansion_is_pe_equals_pa<br>test:tests/test_optimise.py::test_hand_eps_formula_perfect_gas |  |
| L05 | Altitude sweep (hardware sized on the ground, flown higher) | 4 Verified | test:tests/test_performance_checks.py::test_altitude_sweep_against_the_thrust_equation_and_the_standard_atmosphere | thrust equation with the printed standard atmosphere |
| L06 | Shifting versus frozen expansion side by side | 4 Verified | test:tests/test_expansion_shifting_frozen.py::test_cea_against_cantera | 39 cases against Cantera, within 0.06 % in Isp |
| L07 | Throat or thrust sweep (size of everything vs thrust target) | 4 Verified | test:tests/test_performance_checks.py::test_thrust_sweep_scales_with_the_throat_area | scaling with the throat area, and throat size and flow within 2 and 3 % of a perfect gas |
| L08 | L* sweep (chamber length and volume, geometry only) | 4 Verified | handcalc:docs/verification/hand-calcs.md#Geometry<br>test:tests/test_geometry_contour.py::test_volume_analytic_sharp_corners<br>test:tests/test_geometry_contour.py::test_lstar_solver_roundtrip | geometry only |
| L09 | Compare propellant pairs in one table (LOx/IPA, LOx/ethanol, N2O/IPA) | 4 Verified | registry:equilibrium<br>test:tests/test_verify_performance.py::test_pair_table_ethanol_row_against_sp125 | Ideal values. A second equilibrium solver agrees on every listed pair with a known heat of formation, and the ethanol row agrees with NASA SP-125 |
| L10 | More propellants: LOx/RP-1, LOx/methane, LOx/H2, H2O2, N2O/ethanol and others | 2 Partial | test:tests/test_verify_performance.py::test_ideal_performance_against_sp125 | LOx/methane, LOx/RP-1 and N2O pairs run. H2 and H2O2 only as a user-defined propellant, without cooling or swirl injector. LOx with RP-1 and H2, and H2O2 with RP-1, are within 1 % of NASA SP-125 |
| L11 | Fuel blends (IPA or ethanol with 5-15 % water, any mass fraction) | 4 Verified | registry:equilibrium<br>test:tests/test_verify_performance.py::test_ideal_performance_against_sp125 | Ethanol or IPA with up to 50 % water, performance only. Cooling and injector sizing are refused. Checked up to 30 % water |
| L12 | Combustion product list (mole fractions chamber, throat, exit) | 3 Works, unchecked | test:tests/test_verify_performance.py::test_product_list_keeps_the_atoms_of_the_feed | bsep gas prints them and writes a CSV. The app shows them under Gas properties, Composition, and saves them as CSV. The report does not. The atom balance holds. No second source for the split between species |
| L13 | A hand calculation beside every number | 3 Works, unchecked |  | view only. Of 72 hand checks 65 line up and 7 differ for a stated reason. They cover the demo engine, the example rocket and the manifold CFD |
| L14 | Plain-language help, glossary, guided 'new engine' wizard | 2 Partial |  | No guided wizard |
| L15 | Unit switch (bar/psi, N/lbf, mm/in, K/C), with ksi, ft/s, lb, US gal, in2, ft, miles and Btu/(h ft2 F) in imperial | 4 Verified | test:tests/test_performance_checks.py::test_unit_switch_of_the_app<br>test:tests/test_imperial.py::test_factors_are_the_exact_definitions_and_go_back | against the exact definitions. g and kN and GPa and heat flux and specific heat stay metric |
| L16 | Worked-example library with expected answers (textbook cases) | 4 Verified | test:tests/test_examples.py::test_every_example_agrees_with_its_source | 16 examples from 10 sources: bsep examples, the Results tab and the wiki |
| L17 | 'What does this input do' one-at-a-time sensitivity | 4 Verified | test:tests/test_sensitivity.py::test_closed_form_derivatives_line_up | bsep sensitivity and the Studies tab. The derivatives with a closed form are checked |
| L18 | User-defined propellant: import a thermo card or enter formula, enthalpy and density | 4 Verified | test:tests/test_user_propellant.py::test_thermo_record_against_rocketceas_methanol | No cooling, swirl sizing or test-day use, and no hazard screen |

## Engine designer: sizing, contour, performance

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| E01 | New design: thrust, Pc, O/F, eps, L*, contraction -> throat, flows, contour, performance | 4 Verified | handcalc:docs/verification/hand-calcs.md#Performance<br>handcalc:docs/verification/hand-calcs.md#Geometry<br>test:tests/test_optimise.py::test_case1_new_design_sizes_the_throat<br>registry:rpa | sizing and ideal performance, not a hot-fire comparison |
| E02 | Design from a throat radius instead of a thrust | 4 Verified | test:tests/test_performance_checks.py::test_design_from_a_throat_radius | returns the thrust of the design it came from |
| E03 | Thrust AND throat both given (solve Pc, or O/F, or eta): 'same thrust but my throat tool is 16 mm' | 4 Verified | test:tests/test_optimise.py::test_case3_same_thrust_on_a_16_mm_throat_solves_pc | hand At = F/(Pc Cf) |
| E04 | Contour: parabolic bell or cone, convergent arcs, L* | 4 Verified | handcalc:docs/verification/hand-calcs.md#Geometry<br>test:tests/test_geometry_contour.py::test_cone_length_eq_4_7_and_exit<br>test:tests/test_geometry_contour.py::test_parabola_endpoints_and_angles<br>test:tests/test_geometry_contour.py::test_volume_analytic_sharp_corners |  |
| E05 | Start and exit angle of the bell from the chart of Rao | 4 Verified | test:tests/test_geometry_rao.py::test_chart_nodes_and_ends<br>test:tests/test_geometry_rao.py::test_chart_against_the_optimum_solved_here | Rao's chart for area ratios of 5 to 50 when both angles are left out |
| E06 | Method-of-characteristics / truncated ideal contour | 4 Verified | test:tests/test_geometry_moc.py::test_ideal_mass_check<br>test:tests/test_geometry_moc.py::test_moc_hand_checks_line_up<br>test:tests/test_geometry_rao.py::test_rao_1958_nozzles | Optimum and truncated ideal bells, started on the transonic flow of the throat. No measured nozzle is held |
| E07 | Delivered Isp: divergence, boundary-layer and kinetic losses | 4 Verified | test:tests/test_performance_checks.py::test_delivered_thrust_coefficient_against_measured_lox_ethanol | Delivered thrust coefficient 0 to 1 % above 14 measured LOx and ethanol windows at area ratio 2. The c* efficiency is an input and is not checked. Below 0.909, the lowest in those windows, the thrust carries a caution |
| E08 | Separation and overexpansion check at any ambient | 4 Verified | test:tests/test_nozzle_separation.py::test_criteria_hand_values<br>test:tests/test_nozzle_separation.py::test_stark_fig52_crosscheck_independent_computation | also scored on 124 hot-fire rows, aad 19-26 %. Not a registry check |
| E09 | Nozzle side-load screen | 2 Partial |  | The published screen is up to 20 times too low against three small nozzles. The ceiling is a bound. UNVALIDATED for small engines |
| E10 | Throttle map on fixed hardware (lower Pc) | 4 Verified | test:tests/test_engine_throttle.py::test_hand_scalings_without_cooling | scaling hand check. Wall temperature not checked |
| E11 | Altitude performance of a given engine (thrust and Isp vs altitude) | 4 Verified | test:tests/test_performance_checks.py::test_altitude_sweep_against_the_thrust_equation_and_the_standard_atmosphere | thrust equation with the printed standard atmosphere |
| E12 | Throat and exit sizing against an owned tool or machining limit (min throat, max exit diameter, max length) | 4 Verified | test:tests/test_contour_import.py::test_fit_by_hand<br>test:tests/test_contour_import.py::test_thrust_range_against_a_sized_engine | Wall, flange and jacket thickness are outside the limits |
| E13 | Geometry trade: contraction, L*, convergent angle against wall temperature and pressure drop | 4 Verified | test:tests/test_performance_checks.py::test_geometry_trade_changes_by_hand | five geometries by hand: wall within 0.3 %, heat load within 1 %, pressure drop within 5 % and its change within 3 %. A 5 % error in either heat transfer coefficient fails the test |
| E14 | Feed pressure budget: delivery - Pc(1+dp/Pc) - jacket - orifice - lines = margin | 4 Verified | handcalc:docs/verification/hand-calcs.md#Feed |  |
| E15 | Highest Pc or thrust the feed supports | 4 Verified | test:tests/test_optimise.py::test_case23_feed_limited_pc | 44.6 bar at 62 bar of delivery pressure, equal to the hand value |
| E16 | Sizing checks against rules of thumb (dp/Pc, L*, contraction, velocities, Re) | 4 Verified | test:tests/test_rules_of_thumb.py::test_demo_rows_by_hand | The source has no L* row for alcohol |
| E17 | Engine dry mass from contour, wall and channel volumes | 4 Verified | checked-column<br>test:tests/test_sim_extra.py::test_layers_of_a_straight_tube_in_closed_form |  |
| E18 | Engine cycles (GG, staged, expander) | 1 Not built |  | Pressure-fed only |
| E19 | Solid and hybrid motors | 1 Not built |  | Out |
| E20 | Fast local sensitivity (dOutput/dInput table, tornado) | 4 Verified | test:tests/test_sensitivity.py::test_closed_form_derivatives_line_up | bsep sensitivity |
| E21 | Finite-area combustor (contraction ratio in c* and Isp) and chamber Mach number | 4 Verified | test:tests/test_thermochem_expansion.py::test_finite_area_combustor_momentum<br>test:tests/test_thermochem_expansion.py::test_engine_options | Off by default. Not used by the transient |
| E22 | Freeze point: frozen from a chosen area ratio onward | 4 Verified | test:tests/test_thermochem_expansion.py::test_freeze_point_at_the_throat_is_ceas_own_throat_freeze | The freeze point is an input |
| E23 | Throat area growth with wall temperature and pressure (hot throat is not the printed throat) | 4 Verified | test:tests/test_performance_checks.py::test_hot_throat_growth | elastic growth only |
| E24 | Alternative cooling concepts: heat sink, radiation, ablative, film only (short fires) | 2 Partial | test:tests/test_heat_uncooled.py | Heat sink, radiation and ablative agree with hand calculations. The film-only chamber uses the fuel film model, which fails against two measured injectors (H04). UNVALIDATED: no wall temperature or char depth near this size and pressure is held |
| E25 | High-frequency combustion instability: damping devices (baffles, acoustic cavities) and mode coupling | 3 Works, unchecked | test:tests/test_verify_feed_injector.py::test_cavity_damping_against_the_exact_duct | Cavities and the published baffle rules. The needed response agrees with the full equations, and with published limits within 0.78 to 1.30. No coupling criterion for this injector type |

## Cooling and thermal

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| H01 | Steady regenerative march: wall temperatures, heat flux, coolant T and p along x | 5 Validated | registry:bartz_jpl<br>registry:aerojet_bartz | coolant dT pred/meas 1.31-3.10 on four 2026 engines, whose data are not in the public repository. Gas-side q pred/meas median 1.38-1.93 (JPL), +0.32 (Aerojet) |
| H02 | Coolants: IPA, LOx, water, ethanol, methane, RP-1 | 2 Partial | test:tests/test_verify_cooling.py::test_saturated_density_conductivity_latent_heat_against_handbook<br>test:tests/test_verify_cooling.py::test_compressed_water_against_wasp<br>test:tests/test_verify_cooling.py::test_supercritical_methane_against_sp3074 | IPA, LOx and water agree with published tables. Methane agrees except liquid viscosity, which reads 11 % above a 1979 handbook at 140 K, 8 % at 150 K and 1 % at 170 K. The software takes it from a 2025 reference correlation and no third source settles it. Ethanol is checked for density, heat capacity and saturation only. RP-1 (taken as n-dodecane) is unchecked |
| H03 | Multi-circuit, up-and-back, multi-pass, split channels, helical | 4 Verified | handcalc:docs/verification/hand-calcs.md#Cooling<br>test:tests/test_heat_regen.py::test_helix_pressure_drop_and_bulk_temperature<br>test:tests/test_heat_regen.py::test_split_channels_match_doubled_count_and_conserve_energy<br>test:tests/test_heat_regen.py::test_interleaved_leg_strip_analytic |  |
| H04 | Fuel film cooling | 2 Partial |  | Failed. It credits the film with too much on two measured injectors. Python only |
| H05 | Gas radiation, and PDMS deposit as series resistance | 4 Verified | test:tests/test_heat_radiation.py::test_hand_calculation_tca_barrel<br>test:tests/test_heat_regen.py::test_deposit_series_resistance |  |
| H06 | Choose the gas-side heat-load basis (Bartz 1957/1965, scale, CFD ratio table) | 4 Verified | test:tests/test_verify_cooling.py::test_gas_side_selector_by_hand | Bartz 1957, 1965, scale and ratio table by hand. Bases validated separately (bartz_jpl). The integral model is not covered |
| H07 | Printable channel shapes (teardrop roof, fillet, Ra roughness) | 2 Partial |  | Roughness to friction reads 1.43 or 1.14 times the measured pressure drop of printed channels, by the kind of roughness. Open, read as a fail |
| H08 | Ring-manifold flow distribution among channels | 4 Verified | registry:manifold_tests<br>registry:manifold_cfd | Flow in each branch within 1.8 % of CFD of two rings, against a limit of 1.5 %. The CFD pressure is 3.8 to 5.7 % above the model on one ring, outside its limit, and 1.9 to 3.1 % on the other. No measured flow is held |
| H09 | One channel blocked or partly blocked, uneven flow, one channel rougher | 2 Partial | test:tests/test_verify_cooling.py::test_parallel_channel_split_is_exact<br>test:tests/test_verify_cooling.py::test_blocked_channel_flows_from_mass_conservation | In the config and on the Cooling stage. A fully blocked channel is not modelled, and the header loss is left out. The flow split is checked, the wall temperature of the starved channel is not |
| H10 | Start-up, firing and shutdown transient (ramp and measured AEL profiles) | 4 Verified | registry:transient_model | T-rise pred/meas 1.15-1.91 (n=5), but the measured data are not in the public repository, so rank 5 cannot be followed. Start-up stress not covered |
| H11 | User-drawn Pc / flow time profile (table in, wall response out) | 4 Verified | test:tests/test_verify_cooling.py::test_profile_table_units_fill_and_interpolation<br>test:tests/test_verify_cooling.py::test_profile_table_reaches_the_transient | Checks the table input. The wall response is feature H10 |
| H12 | Boiling, CHF and pseudo-critical (region IV) screens | 3 Works, unchecked | test:tests/test_verify_cooling.py::test_chf_against_meyer_measurements<br>test:tests/test_verify_cooling.py::test_pseudocritical_point_and_region_iv | The CHF check is against the data the correlation was fitted to. The flow-boiling option is not covered |
| H13 | IPA decomposition exposure along the jacket | 2 Partial | test:tests/test_verify_cooling.py::test_decomposition_exposure_by_hand | Exposure number only. The rate constants are not checked against their papers |
| H14 | Wall-temperature inverse: 'what gas-side ratio keeps T_wg at or below X' | 4 Verified | test:tests/test_verify_cooling.py::test_gas_ratio_for_a_wall_temperature_by_hand |  |
| H15 | Thermocouple placement: reading at a back-face depth vs wall T and q | 4 Verified | checked-column<br>test:tests/test_sim_extra.py::test_1d_slab_hand_calc_band<br>test:tests/test_sim_extra.py::test_junction_lag_analytic |  |
| H16 | Jacket volume, trapped coolant mass, purge time | 4 Verified | checked-column<br>test:tests/test_sim_extra.py::test_purge_ideal_gas_and_validation |  |
| H17 | Conjugate 2-D wall section (temperature and von Mises) | 4 Verified | registry:wall_fe_matlab<br>registry:abaqus<br>registry:wall_fe_solver | dT within 0.22 K, Mises within 0.5 %. The Abaqus and MATLAB files are listed in docs/verification/abaqus-wall-cell.md. All for a plain rectangular channel: a roof or rounded corners are solved too, UNVALIDATED |
| H18 | Thermal-barrier coating on the hot face (any k, thickness, bond layer, spall limit) | 2 Partial | test:tests/test_verify_cooling.py::test_coating_over_deposit_is_the_series_wall<br>test:tests/test_verify_cooling.py::test_bond_coat_is_part_of_the_series_wall | Bond-line and surface temperature check against the user's limits. No spall model |
| H19 | Axial (meridional) conduction in the wall at the throat | 2 Partial | test:tests/test_verify_cooling.py::test_axial_screen_against_the_conservative_ring_equation | Screen is 1-2 K at the throat of a 2 kN 60 bar test case |
| H20 | Injector face and head-end heat flux and face-plate temperature | 3 Works, unchecked | test:tests/test_verify_cooling.py::test_face_plate_against_the_annular_fin | UNVALIDATED: the flux range comes from another propellant and pressure. The plate conduction is checked by hand |
| H21 | Heat soak-back and coolant boil after cut-off (trapped coolant) | 3 Works, unchecked | test:tests/test_verify_cooling.py::test_soak_back_end_state_by_hand | UNVALIDATED: no soak-back measurement is held. Two bounds stand in for the boiling curve |
| H22 | 3-D temperature of the liner, ribs and closeout around one channel | 4 Verified | registry:fast_cht_sector<br>test:tests/test_verify_cooling.py::test_sector_against_an_independent_finite_element_solution | Within 6 K of a finite-element solution on a straight rectangular channel. Helix, gable and fillet are not covered |
| H23 | Gas side and 3-D channel solved together | 3 Works, unchecked | test:tests/test_cfd_cht_sector.py::test_coupled_gas_side_consistency | The two solvers agree at their shared wall. Each is checked on its own (H22, H24). No reference solves the coupled problem |
| H24 | Wall heat flux from the 2-D flow at the edge of the boundary layer | 3 Works, unchecked | registry:fast_gas_wall<br>test:tests/test_verify_cooling.py::test_gas_wall_against_jpl_heat_flux | On two heated-air runs the median difference in wall heat flux is 9 to 11 %, the worst 47 %. No combustion gas is covered |
| H25 | Split and unsplit channels compared at one jacket pressure drop | 3 Works, unchecked | test:tests/test_verify_cooling.py::test_split_channel_pressure_drop_by_hand | Split and merge loss by GFSSP v6 Eqs 38-41 (test:tests/test_heat_regen.py::test_march_takes_one_loss_per_split_and_merge). UNVALIDATED against a measured channel |

## Injector and stability

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| I01 | Size ox-centred bi-swirl coax elements at the design point | 5 Validated | registry:swirl_cd<br>registry:swirl_angle<br>handcalc:docs/verification/hand-calcs.md#Injector | Cd over-predicted +6 to +27 % (friction model). Cone angle +18 to +29 deg |
| I02 | Element-count scan | 4 Verified | test:tests/test_verify_feed_injector.py::test_element_count_scan | Inviscid sizing checked. The friction discharge coefficient has no independent check |
| I03 | Reuse an existing injector: given CdA (or geometry), what flow at this dP | 4 Verified | test:tests/test_offdesign.py::test_mode_a_flows_hand |  |
| I04 | Change dP/Pc, see Cd, chug margin, feed margin together | 3 Works, unchecked | test:tests/test_verify_feed_injector.py::test_dp_over_pc_moves_cd_chug_and_feed_margin | The chug gains are checked. The feed margin is not checked independently |
| I05 | Cold flow with water or other simulant: flow vs dP, Cd factor to propellant | 4 Verified | test:tests/test_offdesign.py::test_cold_flow_and_blowdown_hand |  |
| I06 | Cold-flow data reduction: measured CdA vs design CdA, with tare | 4 Verified | test:tests/test_injector_cold_flow.py::test_hand_check<br>test:tests/test_injector_cold_flow.py::test_published_water_flow_of_a_swirl_element | bsep coldflow and the Test mode. One published water test reproduced |
| I07 | Chug (low-frequency) stability screen and map over dP/Pc and lag | 4 Verified | handcalc:docs/verification/hand-calcs.md#Stability<br>test:tests/test_stability_chug.py::test_single_lag_closed_form_vs_nyquist |  |
| I08 | Acoustic modes (1L, 1T, 2T, 1R) and quarter-wave | 4 Verified | handcalc:docs/verification/hand-calcs.md#Stability<br>test:tests/test_stability_acoustics.py::test_bessel_roots<br>test:tests/test_stability_acoustics.py::test_e4_design_modes_reproduce_team_table |  |
| I09 | Other injector types: impinging, showerhead, pintle, single swirl, shear coax | 4 Verified | test:tests/test_injector_types.py::test_independent_hand_calculation_of_every_type<br>test:tests/test_injector_types.py::test_sp125_impinging_injector_worked_example | Sizes and mixing criteria against a separate hand calculation. No test of these types compared, spray and drop size UNVALIDATED |
| I10 | Plain orifice sizing (any fluid, any dP, count, Cd) | 4 Verified | test:tests/test_injector_plain_orifice.py::test_huzel_and_huang_sample_calculation_4_8<br>test:tests/test_injector_plain_orifice.py::test_choked_and_subsonic_gas_against_ideal_gas | bsep orifice. Liquids and gases against a printed example and ideal gas flow |
| I11 | Fuel temperature effect on injector flow and O/F (fuel at 5 C) | 4 Verified | test:tests/test_verify_feed_injector.py::test_fuel_at_5_c_and_warm_lox | The fuel density is the software's own |
| I12 | Injector efficiency / c* efficiency guidance from literature | 2 Partial |  | Reported values are listed. The model that predicts the efficiency failed on Engine 4 |
| I13 | Spray angle, momentum ratio, injection velocity, film thickness | 4 Verified | test:tests/test_injector_spray.py::test_momentum_ratio_of_the_printed_examples<br>test:tests/test_injector_spray.py::test_swirl_sheet_matches_angular_momentum_from_the_inlets | Momentum ratio and velocities verified. The spray angle of merged sheets is UNVALIDATED |
| I14 | Mixture ratio and temperature of the gas at the wall from the outer elements | 4 Verified | test:tests/test_injector_wall_mixture.py::test_ring_mixture_ratios_by_hand<br>test:tests/test_injector_wall_mixture.py::test_wall_temperature_by_hand | Heat flux ratio 0.16 low to 0.40 high on 12 published points |

## Structures and life

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| S01 | Wall stress and yield screen at every station (steady) | 4 Verified | registry:wall_fe_matlab<br>registry:abaqus<br>handcalc:docs/verification/hand-calcs.md#Structures<br>test:tests/test_structures_wall.py::test_thin_cylinder_hoop_analytic |  |
| S02 | Start-up stress at each transient snapshot | 4 Verified | test:tests/test_verify_structures.py::test_startup_snapshot_stress_by_hand | The stress arithmetic is checked. The temperatures come from the transient (H10) |
| S03 | Low-cycle fatigue life of the ligament | 3 Works, unchecked | test:tests/test_verify_structures.py::test_universal_slopes_against_copper_alloy_tests_at_811K | Within a factor of 2.3 on 12 held-out tests at 300 K and 1.7 on 7 copper alloy tests at 811 K. No data between 600 and 1,100 K for IN718 |
| S04 | Three-fire cyclic elastic-plastic wall cell (limit load, creep screen, LCF, ratchet, melt) | 4 Verified | registry:abaqus_3d<br>test:tests/test_cyclic_fea.py::test_wall_cell_matches_abaqus_at_throat<br>test:tests/test_cyclic_fea.py::test_uniaxial_kinematic_loop_matches_closed_form | No cyclic reference. 3-D vs 2-D throat Mises -15 %. The 3-D files are listed in docs/verification/abaqus-3d-sector.md |
| S05 | Other materials (CuCrZr, AlSi10Mg, Inconel 625, GRCop, stainless): conductivity AND allowables | 2 Partial | test:tests/test_verify_structures.py::test_grcop84_conductivity_against_the_1997_measurements<br>test:tests/test_verify_structures.py::test_narloyz_strength_against_independent_tests<br>test:tests/test_verify_structures.py::test_in718_strength_and_modulus_against_a_forged_bar_at_649C | Strength against temperature is held for GRCop-84, OFHC copper, wrought CuCrZr, Haynes 230 and Haynes 282. Printed CuCrZr and AlSi10Mg have room-temperature strength at most, and GRCop-42 has none. Extruded GRCop-84 yield reads 13 to 15 % below a NASA regression, and its ultimate strength follows the lower of the two sources |
| S06 | Outer shell, closeout, flange and bolt sizing, burst and proof pressure | 2 Partial | test:tests/test_verify_structures.py::test_closeout_sizing_against_lame_and_the_clamped_strip<br>test:tests/test_verify_structures.py::test_flange_bolts_and_clamped_plate_by_hand | Outer shell sizing |
| S07 | Material browser (property curves with source and valid range) | 4 Verified | test:tests/test_verify_structures.py::test_browser_shows_the_rows_of_its_files | Library on the Material stage, with the span and source of each property. Checks that the curves are the rows of the data files |
| S08 | 3-D sector of the wall with its helix, solved here, with Abaqus and CalculiX decks | 4 Verified | test:tests/test_verify_structures.py::test_3d_sector_solver_against_the_exact_thick_cylinder | bsep sector and the page 3-D sector of the app. Displacement within 0.2 % and stress within 4.2 % of CalculiX on the demo engine (piece without the extra pitch at each end), elastic, UNVALIDATED for a chamber. The decks of tools/ were run in Abaqus, see the registry checks abaqus and abaqus_3d |
| S09 | Primary versus secondary load split (burst vs thermal-strain) | 4 Verified | test:tests/test_verify_structures.py::test_load_split_keeps_pressure_and_heat_apart | bsep checks lists pressure and thermal loads apart |
| S10 | Proof and burst pressure of chamber and jacket with allowables at temperature and a required factor | 4 Verified | test:tests/test_structures_survival.py::test_proof_burst_matches_hand_values |  |
| S11 | Liner and closeout buckling under coolant over-pressure (hot liner in compression) | 4 Verified | test:tests/test_structures_survival.py::test_sp8007_multilobe_matches_closed_form<br>test:tests/test_structures_survival.py::test_ligament_buckling_is_bending_limited |  |
| S12 | Creep and stress-rupture screen for short hot fires (Larson-Miller, seconds at temperature) | 2 Partial | test:tests/test_verify_structures.py::test_rupture_life_is_short_of_the_bar_tests_within_its_stated_spread | Held rupture data stop at 1173 K and 150 MPa, wrought. Lives read 5 to 13 times short of IN718 bar tests at 922 K, once just outside the stated spread |
| S13 | Flange and bolt sizing, seal compression and joint separation (injector-chamber, chamber-nozzle) | 2 Partial | test:tests/test_structures_joints.py::test_preload_and_area_against_the_printed_tables<br>test:tests/test_structures_joints.py::test_ring_stress_against_a_numerical_plate<br>test:tests/test_verify_structures.py::test_flange_ring_theory_against_solid_finite_elements | UNVALIDATED. Rotation of the flange, bending and fatigue of the bolts, shear-out of the rim and the leak rate are not calculated. Bolt holes are held 1.5 diameters from the rim (NASA-STD-5020). The demo config has no joint |
| S14 | Injector face-plate and propellant dome stress under feed pressure | 4 Verified | test:tests/test_injector_plate.py::test_demo_plate_by_hand<br>test:tests/test_injector_plate.py::test_hemisphere_against_the_exact_thick_sphere | Hand calculation and CalculiX agree. UNVALIDATED: no strain or burst test of a built plate or dome. Heat and holes' local stress left out |
| S15 | Trapped-liquid pressure rise and relief after valve closure | 4 Verified | test:tests/test_feed_transient.py::test_relief_flow_from_a_mass_and_energy_balance<br>test:tests/test_feed_transient.py::test_flashing_flux_against_the_coolprop_flash<br>handcalc:docs/verification/hand-calcs.md#Survival | No test of a shut-in line compared |
| S16 | Printed (LPBF) IN718 knockdown: as-built against wrought, surface roughness, build direction, porosity | 3 Works, unchecked | test:tests/test_verify_structures.py::test_printed_heat_treated_strength_against_nasa_specimens | Heat-treated strength at room temperature agrees with NASA bars. Hot knockdowns are unchecked |
| S17 | Defect and crack-growth margin (porosity, lack of fusion) for printed walls | 2 Partial | test:tests/test_structures_crack.py::test_life_against_the_closed_form<br>test:tests/test_verify_structures.py::test_crack_shape_factor_against_the_finite_elements | The growth data are of wrought IN718 and end at 922 K, so a printed or hotter wall reads NOT CHECKED. Pores that join up are not covered |
| S18 | Print distortion and residual stress of the chamber wall (inherent strain) | 4 Verified | test:tests/test_structures_print_strain.py::test_cylinder_against_shell_theory<br>test:tests/test_structures_print_strain.py::test_hand_calculation | UNVALIDATED for a printed part. The strain is an input from a coupon, without it the check reads NOT CHECKED |

## CAD and manufacturing

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| C01 | Contour CSV and DXF | 4 Verified | test:tests/test_verify_files.py::test_C01_cone_contour_files_lie_on_the_circles_and_lines_of_the_inputs<br>test:tests/test_verify_files.py::test_C01_stl_of_the_export_against_its_contour_table |  |
| C02 | Channel path CSV and DXF layers | 4 Verified | test:tests/test_verify_files.py::test_C02_channel_table_against_the_config<br>test:tests/test_verify_files.py::test_C02_dxf_liner_layer_stands_the_liner_thickness_from_the_wall |  |
| C03 | PicoGK parameter JSON for the printed build | 3 Works, unchecked | test:tests/test_verify_files.py::test_C03_K10_parameter_file_against_the_config_and_plane_geometry | The wall tables are checked. Ring, port, flange and injector entries are not |
| C04 | STL of the hot-gas volume, liner and channels | 4 Verified | test:tests/test_cad.py::test_surface_stl_volumes_match_the_hand_integrals | No STEP |
| C05 | Printability checks (overhang angle, min wall, min channel, powder escape) | 4 Verified | test:tests/test_printability.py<br>test:tests/test_printcheck.py::test_barrel_overhang_is_the_helix_effect | Overhang along the engine is checked against a hand value in a test |
| C06 | Import a contour (DXF or CSV) and analyse it as the hardware | 4 Verified | test:tests/test_contour_import.py::test_cone_by_hand<br>test:tests/test_contour_import.py::test_wall_flow_against_the_euler_record | CSV or DXF as a design or as finished hardware. UNVALIDATED |
| C07 | Import as-built measurements (throat diameter, wall, channel section, Ra) | 3 Works, unchecked |  | As-built measurements in Test mode |
| C08 | Metal volume and mass, coolant volume | 4 Verified | checked-column<br>test:tests/test_sim_extra.py::test_layers_of_a_straight_tube_in_closed_form |  |
| C09 | 3-D engine view with channels | 3 Works, unchecked |  | view only |
| C10 | Dimensioned drawing sheet (PDF) with key dimensions | 2 Partial |  | The app draws the chamber with its lengths, diameters and cone angles under Geometry, Drawing, and saves it as SVG. The injector has its own drawing. The datasheet PDF shows the contour on millimetre axes without dimensions. No dimensioned sheet as PDF |
| C11 | Reconstruct geometry from CAD STL (E4 liner and ribs) | 4 Verified | test:tests/test_cad_stl_geometry.py::test_a_jacket_by_hand<br>test:tests/test_verify_files.py::test_C11_a_chamber_drawn_and_meshed_by_gmsh_comes_back | In the app and as bsep readstl. The demo engine comes back within 0.02 mm. No drawing of another program was tried |
| C12 | Mesh printability check from an STL (overhang, wall gap, powder escape) as a feature | 4 Verified | test:tests/test_cad_stl_check.py::test_a_tube_by_hand<br>test:tests/test_cad_stl_check.py::test_overhang_of_a_lying_tube_by_hand<br>test:tests/test_cad_stl_check.py::test_a_tilted_plate_and_a_slot | Runs on any STL file in the app and as bsep printcheck. The overhang angle agrees with known cones in a test |
| C13 | Printable parts of the cooled engine as solid meshes | 3 Works, unchecked |  | bsep cad, needs PicoGK on a Mac or Windows |
| C20 | Strength checks of mounts, their vehicle side, flange, ribs, cut marks and the manifold shell | 3 Works, unchecked |  | Hand formulas, UNVALIDATED. Bolt holes of a scalloped flange are held 1.5 diameters from the edge. Shell bending of the chamber wall under lugs, bending of ribs and bulkhead, and fatigue NOT CHECKED |
| C14 | Body features: outside throat ribs and a scalloped flange | 3 Works, unchecked |  | View and CAD solids. Rib strength is a hand check (C20). Built with PicoGK on the demo engine. All part checks pass |
| C15 | Engine mounting: lugs, struts, thrust plate, gimbal or trunnions, with static loads and a swing check | 3 Works, unchecked |  | Loads are statics only. Strength checks are feature C20 and UNVALIDATED. Built with PicoGK on the demo engine with every mount. All part checks pass |
| C16 | Isogrid and other rib patterns on the outer shell, with buckling and stress checks and a least-mass search | 3 Works, unchecked | test:tests/test_verify_structures.py::test_orthogrid_stresses_pocket_and_knockdown_by_hand | UNVALIDATED. No test is held. 9 % under the handbook's worked cylinder with the knockdown the app uses. Built with PicoGK on the demo engine in every pattern. All part checks pass |
| C17 | Engraving: lettering, SVG logos and patterns on the body, raised or cut | 3 Works, unchecked |  | Print warnings come from workshop settings with no standard behind them. Strength is checked only for cut marks under coolant pressure (C20). Built with PicoGK on the demo engine. All part checks pass |
| C18 | Coolant inlet and outlet fittings and the tapped ports for them | 3 Works, unchecked |  | The size sets the tapped hole and boss in the CAD parts. The fittings are a separate mesh in place, a plain shape unless a maker's file is given. Boss stress is NOT CHECKED and the mass leaves them out |
| C19 | Built-in fuel outlet manifold in simple, shape-tuned and topology-optimised versions | 3 Works, unchecked |  | UNVALIDATED. The simple and shape-tuned versions are in the CAD parts, with passages through the flange and holes in the injector face plate. The topology version cannot be printed and exists for the demo engine only. The shell stress is a hand bound (C20). Pressure drop and sealing are NOT CHECKED |
| C21 | Print check of the finished engine on the build plate: verdict, problem places on the metal, fit in the printer | 3 Works, unchecked | test:tests/test_cae_print_check.py::test_print_check_passes_only_when_everything_was_checked | Gathers the checks of the built Engine assembly and the print limits. Needs the part, so PicoGK on a Mac or Windows. Warping, residual stress and printer settings are not part of it |

## Test day (fixed hardware)

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| T01 | Fixed hardware: give flows, tank or delivery pressures, or Pc and O/F, and get everything else | 4 Verified | test:tests/test_offdesign.py::test_mode_a_flows_hand<br>test:tests/test_offdesign.py::test_mode_c_pc_of_hand | hand cases. No hot-fire residual |
| T02 | 'I have a printed chamber, what happens at O/F 1.8 and 45 bar' | 4 Verified | test:tests/test_offdesign.py::test_case13_14_printed_chamber_45_bar |  |
| T03 | Pressures needed at the stand for a target Pc and O/F | 4 Verified | handcalc:docs/verification/hand-calcs.md#Feed |  |
| T04 | Test envelope: map of allowed (Pc, O/F, ambient) under wall, feed, separation, chug limits | 3 Works, unchecked | test:tests/test_verify_feed_injector.py::test_envelope_edge_at_the_oxidiser_supply | Only the oxidiser supply edge is checked |
| T05 | Test plan: sequence of cold flow, ignition, steps and shutdown with predicted traces | 3 Works, unchecked | test:tests/test_verify_feed_injector.py::test_plan_set_points_and_red_lines<br>test:tests/test_fire_sheets.py::test_a_planned_fire_says_why_it_is_not_within_every_limit | Set points and the reasons under each fire checked, the predicted traces are not |
| T06 | Compare a fire with the prediction (Pc, mdot, thrust, eta_c*, coolant dT, wall TC) | 3 Works, unchecked |  | tested against a held R2S fire record. No residual check on the comparison itself |
| T07 | Longest fire from tank volumes (20 L of fuel) | 4 Verified | test:tests/test_verify_feed_injector.py::test_longest_fire_from_the_tank_volumes |  |
| T08 | Tank blowdown or regulated pressurant: Pc and O/F drifting over the burn | 4 Verified | test:tests/test_verify_feed_injector.py::test_blowdown_drift_of_pc_and_of | bsep feed and the Feed stage. The drift agrees with a separate solution of the tank equations without a jacket |
| T09 | Cold flow with water, before the real fire | 4 Verified | test:tests/test_offdesign.py::test_cold_flow_and_blowdown_hand |  |
| T10 | Fuel or oxidiser temperature different from design (fuel at 5 C, warm LOx) | 4 Verified | test:tests/test_verify_feed_injector.py::test_fuel_at_5_c_and_warm_lox |  |
| T11 | Different ambient pressure on the day (site elevation, weather) | 4 Verified | test:tests/test_offdesign.py::test_case16_and_30_ambient_pressure | thrust change vs (p0-pa)Ae hand number |
| T12 | Different nozzle on the day (shorter nozzle, no nozzle) with the same chamber | 4 Verified | test:tests/test_extension.py::test_extension_thrust_changes_by_the_hand_formula<br>test:tests/test_extension.py::test_cut_back_geometry_hand<br>test:tests/test_extension.py::test_conical_extension_geometry_hand |  |
| T13 | Red lines and abort criteria table for the stand crew | 4 Verified | test:tests/test_verify_feed_injector.py::test_plan_set_points_and_red_lines | Limit values and gauge pressures checked |
| T14 | Stand library (AEL J1/J2 limits, channels, delivery pressures and flows) | 4 Verified | test:tests/test_stand.py::test_j1_by_hand | J1 limits from the published interface document. J2 has channel names only |
| T15 | Ignition and start-up pressure spike, hard-start screen | 3 Works, unchecked | test:tests/test_verify_feed_injector.py::test_hard_start_bound | Pressure waves agree with exact solutions in tests. The hard-start pressure is an even-pressure estimate, 1 to 5 % above an equilibrium at constant volume. A wave can go higher, and it rests on the ignition delay that the user gives. Lighting of an engine is UNVALIDATED |
| T16 | Pre-fire sheet (one printable page: expected numbers, limits, sensor map) | 3 Works, unchecked | test:tests/test_fire_sheets.py::test_the_warning_follows_the_design | The trapped-fuel warning comes from the open design, the rest is a view |
| T17 | Cooling-water or external calorimetric run (WATER coolant) planning | 3 Works, unchecked | test:tests/test_verify_feed_injector.py::test_water_run_plan | Heat into the water, its temperature rise and the boiling point agree with hand values. The choice of the flow has no independent check. UNVALIDATED until such a run is made |
| T18 | Live compare during a run (stream data, overlay prediction, flag deviations) | 3 Works, unchecked |  | The logger's file is followed in the app and by bsep live. Tried on made-up fires only, no logger of a stand has been followed |
| T19 | Load-cell and flow-meter expectations at the site (thrust at ambient, flow uncertainty) | 4 Verified | test:tests/test_stand.py::test_readings_by_hand<br>test:tests/test_stand.py::test_errors_against_random_draws | The errors of the instruments are the user's own |
| T20 | Chill-down, prime and purge sequence timing (valve order, line volumes, LOx chill-down) | 3 Works, unchecked | test:tests/test_verify_feed_injector.py::test_purge_and_chill_times | Filling and ignition times come from the start run. The chill-down time is a lower bound. UNVALIDATED as a whole sequence |

## Data reduction and comparison with a fire

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| R01 | Open AEL HDF5, list channels, units, sample rates | 4 Verified | test:tests/test_data_checks.py::test_stand_file_against_the_bytes_on_disk | Tried on made-up files only |
| R02 | Find the steady interval and reduce Pc, mdot, thrust, c*, eta_c* with uncertainty | 4 Verified | test:tests/test_reduce.py::test_reduce_synthetic_recovers_inputs | synthetic data with known inputs |
| R03 | Site ambient pressure from METAR | 4 Verified | test:tests/test_reduce.py::test_qnh_to_site_and_metar | ICAO standard atmosphere value |
| R04 | Generic CSV or other-DAQ import with a channel map | 4 Verified | test:tests/test_data_daq.py::test_the_known_values_come_back<br>test:tests/test_data_sheet.py::test_the_sheets_and_cells_of_another_program | Text files and xlsx through a channel map, in the app and bsep testdata. Tried on made-up files only |
| R05 | Compare a reduced fire with the prediction and show residuals | 4 Verified | test:tests/test_verify_feed_injector.py::test_compare_fire_residuals_and_injector_area | Checked on made-up readings |
| R06 | Infer gas-side heat-load scale from coolant rise or back-face TC | 3 Works, unchecked | test:tests/test_verify_feed_injector.py::test_back_face_thermocouple_against_the_exact_slab | The back-face thermocouple route agrees with the exact slab. The coolant-rise route is unchecked |
| R07 | Measured CdA from a fire or cold flow | 4 Verified | test:tests/test_verify_feed_injector.py::test_cold_flow_area_by_the_orifice_equation<br>test:tests/test_verify_feed_injector.py::test_compare_fire_residuals_and_injector_area | Checked on made-up readings |
| R08 | Feed model calibration from a fire (line loss, orifice) as labelled inputs | 4 Verified | test:tests/test_verify_feed_injector.py::test_calibration_recovers_the_line_factor_and_orifice | Checked on made-up readings only. No fire measured on a real feed system is held |
| R09 | Calibrate eta_c*, CdA, roughness from a fire and carry as 'inferred' inputs | 2 Partial |  | Roughness not inferred |
| R10 | Plot time series with event markers, zoom, steady-window selection | 4 Verified | test:tests/test_verify_feed_injector.py::test_events_and_steady_window | Events, zoom and a window to drag, on the Test data page. The plot itself is not checked |
| R11 | Export reduced results (CSV/xlsx) with provenance (file hash, channel map) | 4 Verified | test:tests/test_verify_feed_injector.py::test_export_reads_back | CSV and xlsx with the hash, the map and the code version. A test works the results out again from each |
| R12 | Thermal-camera clip timing and event markers | 4 Verified | test:tests/test_data_camera.py::test_frame_times_against_ffprobe<br>test:tests/test_data_camera.py::test_offset_and_speed_by_hand | In the app and as bsep clip. No clip of a real fire has been compared |
| R13 | Batch reduce a whole campaign | 4 Verified | test:tests/test_data_checks.py::test_batch_against_known_fires_and_plain_means<br>test:tests/test_data_checks.py::test_one_bad_file_does_not_stop_the_batch | Tried on made-up fires only |

## Reports, review, sponsor

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| V01 | Full design report (HTML + Markdown + data folder) | 3 Works, unchecked |  | view only |
| V02 | PDF report | 3 Works, unchecked |  | bsep report --pdf, drawn with matplotlib so nothing else is installed |
| V03 | One-page datasheet (headline numbers, limits, status per number) | 3 Works, unchecked | test:tests/test_datasheet.py::test_the_sheet_and_the_report_give_one_rank | bsep datasheet writes HTML and PDF. Same ranks and counts as the report |
| V04 | Verification table: every check with status and doc page | 3 Works, unchecked |  | view only |
| V05 | Design diff report: two designs side by side with changed inputs highlighted | 4 Verified | test:tests/test_report_checks.py | bsep diff and Compare designs under Results |
| V06 | Figure export: SVG for slides, PNG, and the data as CSV | 3 Works, unchecked |  | view only |
| V07 | Reproducibility record: inputs, code version, data and model versions, registry status | 4 Verified | test:tests/test_verify_files.py::test_V07_manifest_against_git_hashlib_and_the_files | manifest.json of every written run, and the last section of the report |
| V08 | Trust label on every number (validated / cross-checked / UNVALIDATED / input) rather than only flags | 2 Partial |  | No per-number label on every value |
| V09 | Safety case page assembled from results | 3 Works, unchecked |  | bsep safety-case and a page under Results. It lists what failed and what is open, and gives no approval |
| V10 | Hazard numbers for the stand: blast and fragment distances, LOx spill, safe distances | 4 Verified | test:tests/test_stand.py::test_distances_against_the_printed_tables | Up to 45 kg of explosive equivalent the standard gives no distance and the rows read NOT CHECKED |

## Vehicle and flight

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| F01 | Fly the engine: trajectory to apogee, 6-DOF or 3-DOF | 4 Verified | handcalc:docs/verification/hand-calcs.md#Flight<br>test:tests/test_flight_trajectory.py::test_vacuum_ballistic_closed_form<br>test:tests/test_flight_trajectory.py::test_vertical_vacuum_tsiolkovsky_with_gravity<br>test:tests/test_flight_trajectory.py::test_rail_exit_closed_form | placeholder vehicle |
| F02 | Engine thrust history from transient or throttle into flight | 4 Verified | test:tests/test_flight_vehicle_stage.py::test_transient_impulse_by_the_trapezoid_areas<br>test:tests/test_flight_vehicle_stage.py::test_flight_with_a_history_equals_the_constant_block<br>test:tests/test_flight_vehicle_stage.py::test_schedule_against_the_throttle_map | no measured flight or throttled thrust history is held |
| F03 | Dispersion Monte Carlo, landing ellipse | 4 Verified | test:tests/test_flight_dispersion.py::test_landing_ellipse_known_covariance<br>test:tests/test_flight_vehicle_stage.py::test_spread_of_the_landing_point_follows_single_flights | The spread of your own inputs. No measured flight is held |
| F04 | Fin flutter screen | 4 Verified | test:tests/test_flight_flutter.py::test_eq19_matches_extracted_table_and_worked_example |  |
| F05 | Tank sizing from burn time and flows | 4 Verified | test:tests/test_flight_vehicle_stage.py::test_tank_sizing_hand_numbers<br>test:tests/test_flight_vehicle_stage.py::test_tank_sizing_against_the_burn_sweep |  |
| F06 | Import an OpenRocket or RASAero vehicle, recovery, staging, NAR and IREC checks | 2 Partial | test:tests/test_verify_feed_injector.py::test_two_stages_and_parachute | Import, recovery and staging run from the command line and the app. Limits are the user's own: the NAR and IREC rules read NOT CHECKED because their texts are not held. No real RASAero file is held |
| F07 | Optimise engine for apogee (O/F, Pc, eps vs flight) | 4 Verified | test:tests/test_flight_vehicle_stage.py::test_apogee_without_air_is_the_rocket_equation<br>test:tests/test_flight_vehicle_stage.py::test_best_mixture_agrees_with_a_scan_of_the_hand_formula | one engine on fixed tanks. No measured flight is held |
| F08 | Pressure-fed feed components: lines, valves, regulators, filters, cavitating venturis, pressurant mass | 4 Verified | test:tests/test_feed_system.py::test_sp125_bottle_example_5_2<br>test:tests/test_feed_system.py::test_sp125_venturi_and_valve_examples_7_1_and_7_2<br>test:tests/test_feed_system.py::test_regulator_area_against_ideal_choked_flow | Lines, valves, venturi, bottle and regulator against printed examples and closed forms. No built system compared |

## Optimisation and studies

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| O01 | Single-objective optimiser with bounds (maximise Isp, minimise peak wall T, ...) | 4 Verified | test:tests/test_optimise.py::test_constrained_quadratic_known_optimum | known-optimum test problem |
| O02 | Limits as inequality constraints (T_wg, SF, margin, dP, separation) | 4 Verified | test:tests/test_optimise.py::test_constrained_quadratic_known_optimum |  |
| O03 | Targets as equality constraints (thrust, Pc, margin = 0, T_wg = X) | 4 Verified | test:tests/test_optimise.py::test_case2_inverse_gives_the_thrust<br>test:tests/test_optimise.py::test_case3_same_thrust_on_a_16_mm_throat_solves_pc |  |
| O04 | Two- and three-objective Pareto front | 4 Verified | test:tests/test_optimise.py::test_zdt1_pareto_front_and_hypervolume | ZDT1 benchmark |
| O05 | Discrete variables (channel count, element count, integer passes) | 4 Verified | test:tests/test_optimise.py::test_mixed_kinds_grid_exact_and_crash_recorded |  |
| O06 | Objective library (Isp, thrust, mdot, T_wg_max, q_max, margins, jacket dP, mass, burn time, life) | 3 Works, unchecked | test:tests/test_verify_modes_optimise.py::test_objective_metrics_by_hand | Thrust, flow, Isp, margins, burn time and lift-off mass checked by hand. Wall temperature, heat flux, life, apogee and chug are not |
| O07 | Robust optimisation: designs that also work when the model over-predicts the coolant rise, or at every corner of the ranges that have a source | 4 Verified | test:tests/test_optimise.py::test_a_robust_study_takes_the_worst_case_of_each_limit<br>test:tests/test_global_sensitivity.py::test_a_robust_design_passes_at_every_corner<br>test:tests/test_verify_modes_optimise.py::test_robust_study_finds_what_trying_every_design_in_every_case_finds | Each worst case equals a separate analysis. Only the corners of the ranges are run |
| O08 | Progress view, stop, resume, explain why infeasible, closest feasible point | 4 Verified | test:tests/test_verify_modes_optimise.py::test_closest_feasible_point_of_a_disc_and_the_count_of_violations | A stopped study ends with the table of an unbroken one. The closest design is checked against a projection by hand on one analytic problem |
| O09 | Parallel evaluation | 4 Verified | test:tests/test_verify_modes_optimise.py::test_parallel_and_saved_study_against_the_formula | Results checked against the formula. The speed-up is not measured |
| O10 | Fast evaluation tiers for optimisation (sizing/CEA < 50 ms, 1-D march < 1 s) | 2 Partial |  | Measured on a 4-core cloud machine: the sizing tier takes 46 ms against 50 ms, the cooling march 1.1 s at 40 stations and 3 s at 120 against 1 s |
| O11 | Study runner: one-off study scripts as named studies producing CSV and plot | 4 Verified | test:tests/test_verify_modes_optimise.py::test_parallel_and_saved_study_against_the_formula<br>test:tests/test_verify_modes_optimise.py::test_trade_table_of_a_study_file |  |
| O12 | Sensitivity: Sobol or Morris on stated input ranges (not uncertainty) | 4 Verified | test:tests/test_global_sensitivity.py::test_sobol_on_a_function_with_known_indices<br>test:tests/test_global_sensitivity.py::test_morris_on_functions_worked_by_hand | Ishigami function against its closed form. Inputs without a sourced range are held |
| O13 | Known part of the uncertainty from stated measurement errors and held residuals | 4 Verified | test:tests/test_verify_modes_optimise.py::test_stated_errors_are_propagated_as_by_hand | Standard errors agree with a Monte Carlo run on the sizing tier. Always partial: the errors of the models are in it only where a held residual exists. No made-up distributions |
| O14 | Surrogate or response-surface model for fast what-if on cooling results | 4 Verified | test:tests/test_verify_modes_optimise.py::test_surrogate_surface_is_the_cubic_spline_solved_here | Error at held-out points is stated with every answer. It is the error against the cooling march and not against a test |

## Design modes (fixed / solved / range / target / limit)

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| M01 | State per quantity: Fixed / Solved / Range / Target / Limit, any combination | 2 Partial | test:tests/test_verify_modes_optimise.py::test_solved_states_invert_the_hand_calculation<br>test:tests/test_verify_modes_optimise.py::test_new_design_range_target_and_limit_states<br>test:tests/test_verify_modes_optimise.py::test_a_range_on_a_result_is_refused | A range on a result (thrust, Isp, flow) is refused. The other states agree with a hand calculation |
| M02 | Preset: new design (thrust, Pc, O/F and eps fixed, size and flows solved) | 4 Verified | test:tests/test_verify_modes_optimise.py::test_new_design_range_target_and_limit_states |  |
| M03 | Preset: resize only (keep the shape ratios, new thrust or Pc) | 4 Verified | test:tests/test_verify_modes_optimise.py::test_resize_at_a_new_thrust_and_pressure | bsep preset resize |
| M04 | Preset: change nozzle only (chamber, injector, cooling physically fixed) | 3 Works, unchecked | test:tests/test_verify_modes_optimise.py::test_change_nozzle_only_and_channels_only | Checked through the area ratio input. No preset of this name is checked |
| M05 | Preset: change channels only | 3 Works, unchecked | test:tests/test_verify_modes_optimise.py::test_change_nozzle_only_and_channels_only | Checked through the channel count input. No preset of this name is checked |
| M06 | Preset: reuse the injector (CdA fixed, flows solved) | 4 Verified | test:tests/test_verify_modes_optimise.py::test_reused_injector_and_hardware_on_test_day<br>test:tests/test_verify_modes_optimise.py::test_reused_injector_in_a_resized_engine | bsep preset, or an as-built engine. The oxidiser side is checked, not the fuel pressure drop |
| M07 | Preset: as-built hardware on test day | 4 Verified | test:tests/test_verify_modes_optimise.py::test_reused_injector_and_hardware_on_test_day |  |
| M08 | Preset: match a measured fire (infer eta_c*, CdA, gas-side scale) | 3 Works, unchecked | test:tests/test_verify_modes_optimise.py::test_a_made_up_fire_gives_back_its_efficiency_and_flow_area | The efficiency and oxidiser flow area come back from a made-up fire. The gas-side scale is unchecked |
| M09 | Per-field state chips in the UI, live count of free variables vs targets | 4 Verified | test:tests/test_free_count.py::test_count_of_the_app | Every input has a chip, and the app counts free inputs, targets and limits |
| M10 | Plain-language message for over- and under-determined sets, with the fix list | 4 Verified | test:tests/test_verify_modes_optimise.py::test_every_set_of_givens_is_counted_as_by_hand<br>test:tests/test_verify_modes_optimise.py::test_the_fix_list_names_what_is_free<br>test:tests/test_verify_modes_optimise.py::test_the_over_determined_fix_list_leaves_out_what_cannot_move_thrust<br>test:tests/test_verify_modes_optimise.py::test_a_limit_does_not_free_the_size<br>test:tests/test_verify_modes_optimise.py::test_a_target_that_holds_no_size_keeps_the_design_size |  |
| M11 | Solve for any one quantity (what Pc gives 1800 N, what throat gives 1.0 kg/s, what dP/Pc gives margin 5 bar) | 4 Verified | test:tests/test_optimise.py::test_case2_inverse_gives_the_thrust<br>test:tests/test_optimise.py::test_case3_same_thrust_on_a_16_mm_throat_solves_pc |  |

## CFD and FEA

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| D01 | Fast axisymmetric gas flow (Mach, T, p, speed), fast and fine quality, cached | 4 Verified | handcalc:docs/verification/hand-calcs.md#Flow field (2-D Euler)<br>test:tests/test_cfd_euler2d.py::test_taylor_maccoll_cone_surface_and_shock_angle<br>test:tests/test_cfd_euler2d.py::test_conical_source_flow_second_order | plume not checked |
| D02 | Exhaust plume with shock diamonds | 2 Partial |  | Indicative only, per the doc |
| D03 | Export CFD case packs (gas side, coolant CHT, nozzle, manifold, injector) for OpenFOAM | 2 Partial | test:tests/test_cfd_gas_case.py<br>test:tests/test_cfd_coolant_case.py<br>test:tests/test_cfd_orifice_case.py | bsep cfd and Solver runs write ring manifold, duct, nozzle, gas side, coolant channel and plain injector passage cases. UNVALIDATED. Swirl and pintle elements need a two-phase case |
| D04 | Ingest CFD/FE results and compare to the prediction, registry row | 3 Works, unchecked | test:tests/test_outside_results.py<br>test:tests/test_outside_app.py | Results, Outside results and bsep outside: difference and pass, FAIL or NOT CHECKED against the stated limit, registry row |
| D05 | Three-fire FEA as a design check | 4 Verified | registry:abaqus_3d<br>test:tests/test_cyclic_fea.py::test_wall_cell_matches_abaqus_at_throat | same as S04 |
| D06 | Injector VOF and SPH, full plume DDES | 1 Not built |  | The 3-D CFD of manifolds is row D08 |
| D07 | Plume radiation, base heating and stand impingement (flame trench, deflector) | 4 Verified | test:tests/test_nozzle_exhaust.py::test_the_published_saturn_deflector<br>test:tests/test_nozzle_exhaust.py::test_plate_forces_by_hand | UNVALIDATED for a small engine. No soot, base heating by turned-back gas or water cooling |
| D08 | Run, stop and read OpenFOAM cases from the software | 4 Verified | test:tests/test_verify_openfoam.py::test_stored_duct_run_against_the_fourier_series<br>test:tests/test_verify_openfoam.py::test_a_real_run_ends_or_stops_as_its_log_says | A real run and stop agree with the solver log, and the stored duct runs agree with the exact answers. The run test is skipped where OpenFOAM is missing |
| D09 | 3-D CFD of the built-in fuel manifold | 3 Works, unchecked |  | UNVALIDATED. Stored runs for the demo engine. The shape-tuned version did not settle on the fine mesh. The topology version did not settle and its two meshes do not agree |
| D10 | CFD videos: nozzle start-up over time and views of the settled flow, saved as picture or video and played in the nozzle flow, jacket layout and fuel outlet pages | 3 Works, unchecked |  | UNVALIDATED. One gas, frictionless walls, chosen pressure ramp. Stored run for the demo engine |

## Views of results

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| W01 | Contour, true scale, mirrored | 3 Works, unchecked |  | view only |
| W02 | Wall temperature (hot, coolant side, bulk) along x with material limits | 3 Works, unchecked |  | view only |
| W03 | Heat flux and coolant pressure along x | 3 Works, unchecked |  | view only |
| W04 | Structures margin along x | 3 Works, unchecked |  | view only |
| W05 | Residual band curve | 3 Works, unchecked |  | view only |
| W06 | Transient traces, and start-up stress against time | 3 Works, unchecked |  | view only |
| W07 | Gas-flow heatmap with plume (Mach, T, p, speed) | 3 Works, unchecked | test:tests/test_cfd_euler2d.py | View only, drawn on the cells of the solver |
| W08 | Whole-engine temperature picture (gas, liner, channel, closeout) | 3 Works, unchecked |  | view only |
| W09 | Wall cross-section 2-D temperature and von Mises at a station (slider) | 3 Works, unchecked |  | view only |
| W10 | 3-D wall surface (T, q, coolant T) with helical channels | 3 Works, unchecked |  | view only |
| W11 | CFD gallery with 'withdrawn' tags | 3 Works, unchecked |  | view only |
| W12 | Standard sweep plots with optimum marked and the current design shown | 3 Works, unchecked |  | view only |
| W13 | Two-variable colour map with limit contours and feasible region (Isp over Pc and O/F, wall T over angle and height) | 3 Works, unchecked | test:tests/test_result_views.py::test_map_points_are_the_results_of_the_design_itself | Any two inputs under Results, Map over two inputs, or bsep view. A line where each limit is reached, the region outside hatched, points not fully checked marked, the best Isp or thrust point with everything checked, and a CSV. Points agree with the design run on its own |
| W14 | Pareto plot, click a point to load that design | 3 Works, unchecked |  | view only |
| W15 | Operating-point map on (Pc, O/F) or (p_ox, p_fuel) with limit lines and the current point | 3 Works, unchecked |  | view only |
| W16 | Throttle chart (thrust, Isp, T_wg, margins vs Pc) | 3 Works, unchecked |  | view only |
| W17 | Test envelope map | 3 Works, unchecked |  | view only |
| W18 | Feed-pressure waterfall: delivery, lines, jacket, orifice, injector, Pc, with margin | 3 Works, unchecked |  | view only |
| W19 | Isp loss waterfall (ideal, divergence, boundary layer, kinetics, c* efficiency, separation) | 3 Works, unchecked |  | view only |
| W20 | Cooling-circuit schematic and channel table by station (velocity, Re, dP share) | 4 Verified | test:tests/test_result_views.py::test_circuit_table_adds_up_and_follows_the_flow | Results, Cooling circuit, or bsep view. Share of the pressure drop by part, channel sizes, speed, Reynolds number, pressure and temperatures by station, each circuit, a warning below the Reynolds range and a CSV. Speeds agree with flow over open area and the pressure drops add up |
| W21 | Channel section drawing at a station (rectangle, teardrop, fillet, true shape) | 3 Works, unchecked |  | view only |
| W22 | Unrolled wall map (T_wg vs x and channel-to-rib position) | 4 Verified | test:tests/test_result_views.py::test_wall_map_agrees_with_the_finite_element_cell_of_the_app | Results, Wall map, or bsep view. Names the hottest point, draws the limit where it is passed, compares with the one-dimensional march and saves a CSV. Within 1 K of the app's second wall solver. No measured wall map is held |
| W23 | Energy balance diagram (heat in from gas, radiation, coolant pickup, wall storage) | 4 Verified | test:tests/test_result_views.py::test_steady_heat_balance_closes_and_agrees_with_hand_values | Results, Heat balance, or bsep view. A flow diagram and table for steady firing or a whole fire, each circuit on its own, and a CSV. Closes to 0.01 % steady and 0.2 % over a whole fire. No measured balance is held |
| W24 | Property plots (coolant cp, rho, k, mu against T and p, and material curves) | 3 Works, unchecked |  | Liner curves on the Material stage, coolant curve at the pressure of the design |
| W25 | Stability map (chug gains against dP/Pc and lag, acoustic modes) | 3 Works, unchecked |  | view only |
| W26 | Injector element drawing and section, spray cone | 3 Works, unchecked |  | view only |
| W27 | Flight plots (altitude, speed, acceleration, q, margin) | 3 Works, unchecked |  | view only |
| W28 | Time-series viewer for a reduced fire with prediction overlay, steady window shown | 2 Partial |  | Only for the chosen set of channels (pc, thrust, T_jacket_out, delivery p) |
| W29 | Overlay of kept designs (hot-wall curves) and table | 3 Works, unchecked |  | view only |
| W30 | Hand-check tables | 3 Works, unchecked |  | view only |
| W31 | Flags sorted by severity (violated, UNVALIDATED, extrapolated) | 3 Works, unchecked |  | view only |
| W32 | Data table behind every plot with CSV download | 3 Works, unchecked |  | view only |
| W33 | Animation: wall temperature along x versus time through start-up and shutdown | 3 Works, unchecked |  | view only |
| W34 | Animation: plume and shock-diamond change with Pc or altitude (slider on cached solutions) | 3 Works, unchecked | test:tests/test_server_plume_view.py | View only. UNVALIDATED, the plume is D02 (indicative) |
| W35 | Prediction against all held fires scatter (R2S-26 residuals) | 2 Partial |  | No scatter of prediction against all held fires |
| W36 | Sensitivity tornado | 3 Works, unchecked |  | view only |
| W37 | Engine dashboard (hybrid UI: inputs left, KPIs, wall curve, flags, hand check) | 3 Works, unchecked |  | view only |
| W38 | Print and light/dark, colour-blind-safe lines and heat ramp | 2 Partial |  | Colour-blind safety not audited |
| W39 | 3-D view looks (simple, metal, full render) and export of a picture or turntable video | 3 Works, unchecked |  | View only. A look model that the CAD parts do not build. Pictures and videos were checked in Chromium and Firefox 162 and WebKitGTK 2.52 with a software renderer. Safari on a Mac and a real graphics card are untested |
| W40 | Path-traced picture, turntable and build-up video of the finished body with Blender | 3 Works, unchecked |  | Needs Blender 4.0 or later. A look model that the CAD parts do not build |
| W41 | Build-up animation of the engine with coolant flow from the cooling results, played in the 3-D view and saved as video | 3 Works, unchecked |  | First cooling circuit only. Flow is slowed by a stated factor. Saved as video in Chromium and Firefox 162 and WebKitGTK 2.52. Safari on a Mac is untested |
| W42 | One solid engine with true surfaces for the Full render look, Blender renders and the build-up | 3 Works, unchecked |  | Not validated against anything. A look model, not the CAD parts, and nothing decorative is strength checked. Needs build123d (-e '.[solid]') |
| W43 | Cooled wall in 3-D: half of the engine cut along its axis, the throat and the cells of the solver | 3 Works, unchecked | test:tests/test_cfd_cht_sector.py | View only, of the solver in H22. Channel places follow the helix. Straight channels are covered by a test. Divided channels were looked at, no test |
| W44 | Views made for each page of the tree: sections to scale, 3-D cuts and charts that follow the inputs, with labels that lead to the input | 3 Works, unchecked |  | Schematic views say so. Looked at in Chromium on a laptop and a phone size. Numbers come from the same results as the tables, not checked one by one |
| W45 | Engine picture that marks what the page is about, with its numbers, and a small copy that stays in sight while scrolling | 3 Works, unchecked |  | Design, Studies, Results and Test mode. In Test mode the numbers are those of the frozen copy |
| W46 | Compare the open design with an earlier version, an optimised design or an example, drawn over it or side by side, on every page | 3 Works, unchecked |  | One other design at a time |

## Cross-cutting

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| X01 | Units: SI core, display units at the edge, labelled quantities | 4 Verified | test:tests/test_verify_files.py::test_X01_unit_tables_against_their_definitions |  |
| X02 | Propellant choice and property source visible and swappable | 2 Partial |  | IPA, ethanol, methane, RP-1, LOx, N2O, water in the fuel, and a user-defined propellant. Only the enthalpy source of IPA can be swapped |
| X03 | Save and load a design (YAML/JSON), presets list | 4 Verified | test:tests/test_verify_files.py::test_X03_saved_design_and_presets_read_with_yaml |  |
| X04 | Schema version and migration of old files | 4 Verified | test:tests/test_schema.py::test_a_release_file_opens_and_keeps_every_entry | schema_version and bsep migrate |
| X05 | Project file: design + hardware record + measured data + results + notes, in one folder or zip | 4 Verified | test:tests/test_verify_files.py::test_X05_the_zip_holds_the_sources_and_its_own_checksums | bsep project and the app write and open one zip, searched for private folders and passwords |
| X06 | Version history of a design and diff of two versions | 4 Verified | test:tests/test_project_files.py::test_every_save_is_a_version_and_going_back_loses_nothing<br>test:tests/test_project_files.py::test_diff_of_two_designs_sees_values_and_not_spelling | Every save in the app is kept, compared and put back. bsep versions does the same in a terminal |
| X07 | Undo and redo of edits | 4 Verified | test:tests/test_app_checks.py |  |
| X08 | Share: self-contained report HTML, zip of project, read-only link | 2 Partial |  | No read-only link |
| X09 | Import: AEL HDF5, reduced CSV, DXF and CSV contour, OpenFOAM results, OpenRocket and RASAero files | 2 Partial |  | STL and xlsx are read too. No STEP or RPA project |
| X10 | Export: CSV, DXF, STL, YAML, JSON, PicoGK parameters, report | 3 Works, unchecked |  | Abaqus decks come from tools. No STEP or RPA input |
| X11 | API and CLI parity: every capability reachable from Python, CLI and UI | 2 Partial |  | Parity not yet checked for every capability |
| X12 | Docs: command lists in README and `docs/reference/commands.md` complete | 4 Verified | test:tests/test_cli_docs.py::test_the_command_lists_match_the_program | docs/reference/commands.md is written from the parser, and a test keeps it, the README and the reference index complete |
| X13 | Speed tiers: live (< 50 ms), fast (< 1 s), full (< 10 s), background (minutes) with progressive refinement | 2 Partial |  | The live result takes about 20 ms. The full analysis takes 5 to 13 s on a 4-core cloud machine against 10 s, about twice as long since the sideways heat check was added |
| X14 | Warnings and trust labels: status per number, severity, source | 2 Partial |  | No status on every number |
| X15 | Offline use at a test site (no internet, laptop only) | 3 Works, unchecked |  |  |
| X16 | Accessibility: keyboard use, contrast, screen-reader labels, colour-blind safe, text >= 13 px | 2 Partial |  | No audit run |
| X17 | Live recalculation from any input, including station count, no lookup tables | 3 Works, unchecked | test:tests/test_verify_modes_optimise.py::test_recalculation_follows_the_thrust_and_the_station_count | The live server path is not checked |
| X18 | Job queue: cancel, background, notify, cached results keyed by config hash | 4 Verified | test:tests/test_job_list.py | Tools, Jobs in the app, and bsep jobs |
| X19 | Console script `bsep` installed, one-command start for new users | 3 Works, unchecked |  | The CI install job runs it in a fresh environment |
| X20 | Windows/Mac/Linux, ARM and x86 parity | 2 Partial |  | The CI install job covers Linux x86, Mac and Windows. ARM Windows needs x64 Python, ARM Linux has no feos build |
| X21 | Tests and registry: every new module ships tests, a docs/models page, a hand check, and a registry row | 3 Works, unchecked |  | docs/status/modules.csv is enforced for new modules of every package, and the wiki build checks that every model page has a rank and a source. Older modules have gaps, and those may only shrink |
| X22 | Scripting and automation API (RPA scripting equivalent) | 3 Works, unchecked | test:tests/test_verify_files.py::test_X22_X25_server_command_line_and_python_give_the_same_files | Python, command line and server agree with each other, which is not an independent check |
| X23 | Click-test of every page and control with a recorded result | 2 Partial |  | No stored run |
| X24 | Every number links to its model page and source in the wiki | 2 Partial |  | Card titles, many input names, their symbols and rows of several tables open the wiki. A result value has no link of its own |
| X25 | Local calculation server for other programs (REST and WebSocket) | 3 Works, unchecked | test:tests/test_verify_files.py::test_X22_X25_server_command_line_and_python_give_the_same_files | bsep serve. The server, command line and Python give the same files, which is not an independent check |
| X26 | Mesh check of the cooling march, the wall cell and the 3-D sector on three meshes | 3 Works, unchecked | test:tests/test_verify_files.py::test_X26_grid_convergence_index_against_the_published_example | Grid convergence index, the peak wall read between stations and the sector read at one place on every mesh. It judges the mesh only and says nothing about the model. It reproduces quoted values of the Celik 2008 example, not re-read from the paper |

## tools/ scripts that should become features

| Id | Feature | Rank | Evidence | Notes |
|---|---|---|---|---|
| K01 | Transient, start-up stress, shutdown back-pressure | 4 Verified | registry:transient_model | same as H10 |
| K02 | Injector sizing and re-size | 5 Validated | registry:swirl_cd<br>registry:swirl_angle | same as I01 |
| K03 | Layout studies | 2 Partial |  | Reports and figures stay tools |
| K04 | Survival searches and optimisers | 2 Partial |  | partly built |
| K05 | Performance and trade studies | 4 Verified | test:tests/test_verify_modes_optimise.py::test_performance_sweeps_by_hand<br>test:tests/test_verify_modes_optimise.py::test_trade_table_of_a_study_file |  |
| K06 | Test planning | 3 Works, unchecked | test:tests/test_verify_modes_optimise.py::test_plan_settings_by_hand | Set points checked. Fuel supply, abort limits and traces are not |
| K07 | Three-fire checks | 4 Verified | registry:abaqus_3d<br>test:tests/test_cyclic_fea.py::test_wall_cell_matches_abaqus_at_throat | same as S04 |
| K08 | CFD packs and comparisons (gas_side_*, coolant_cht_*, compare_*, handcalc_cfd*) | 2 Partial |  | Gas side, coolant and injector cases are built from the app. The compare and hand-calculation scripts are still tools only |
| K09 | Data reduction of hot fires (reduce_campaign, r2s25/26 reducers, h5_index) | 2 Partial |  | partly built |
| K10 | CAD parameter export | 3 Works, unchecked | test:tests/test_verify_files.py::test_C03_K10_parameter_file_against_the_config_and_plane_geometry | bsep cad --params, same as C03 |
