# Design file

Every field of a design file. The app shows the same fields as inputs. The page is written from the code by `docs/tools/reference_tables.py`, so it matches the version it came with.

A design file is written in YAML. Numbers are in the unit given here, which is the SI unit, and the app converts them to the units you choose. A field without a default is off or worked out by the software when you leave it out. **Needed** marks the ones that you have to give.

`[]` marks a list. Fields of `cooling[]` go under `- ` once for each cooling circuit.


## Single fields

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `schema_version` | File schema version. Older files are upgraded on load, `bsep migrate FILE` shows how |  | `2` |
| `name` | Name of the design, used for the result folders |  | **Needed** |

## `operating`

Propellants and the design point. See [Combustion](../guide/combustion.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `operating.pc` | Chamber pressure, Pa (injector-end stagnation) | Pa | **Needed** |
| `operating.of` | Mass of oxidiser over mass of fuel |  | **Needed** |
| `operating.eta_cstar` | C\* efficiency (input value) |  | **Needed** |
| `operating.p_amb` | Ambient pressure, Pa | Pa | `101325` |
| `operating.ipa_dfh_source` | Source of the enthalpy of formation of IPA: `chao_rossini_1965`, `snelson_skinner_1961`, `parks_1950` |  | `chao_rossini_1965` |
| `operating.fuel_T` | Fuel injection temperature, K (after the jacket if fuel-cooled) | K | `293.15` |
| `operating.fuel_p` | Pressure at which the enthalpy of the fuel is taken, Pa, or injector for the pressure ahead of the injector. None = 1 atm, except methane above 111.7 K, where it is the pressure ahead of the injector as long as that changes its state | Pa |  |
| `operating.fuel` | USER: the block user_fuel. RP1: CEA RP-1 card, coolant properties from an n-dodecane surrogate (UNVALIDATED): `IPA`, `ETHANOL`, `METHANE`, `RP1`, `USER` |  | `IPA` |
| `operating.fuel_water` | Water mass fraction of the fuel stream (IPA or ETHANOL blends): performance, sizing and feed only. Cooling unavailable |  | `0` |
| `operating.user_fuel.name` | Name of the propellant |  | **Needed** |
| `operating.user_fuel.components[].formula` | Chemical formula, for example C3H8O |  |  |
| `operating.user_fuel.components[].enthalpy` | Assigned enthalpy at T_ref, J/mol (enthalpy of formation plus the sensible part) |  |  |
| `operating.user_fuel.components[].T_ref` | Temperature of that enthalpy, K |  | `298.15` |
| `operating.user_fuel.components[].thermo_name` | Record of CEA's thermo.inp in place of formula and enthalpy, for example CH3OH(L) |  |  |
| `operating.user_fuel.components[].cp` | Liquid heat capacity, J/(kg K): carries the enthalpy from T_ref to the injection temperature |  |  |
| `operating.user_fuel.components[].mass_fraction` | Mass fraction |  | `1` |
| `operating.user_fuel.card` | CEA reactant lines (fuel/oxid NAME formula wt%= h,cal= t(k)=) in place of components |  |  |
| `operating.user_fuel.density` | Liquid density at the injector, kg/m3 (needed for injector sizing and tank volumes) |  |  |
| `operating.user_oxidizer.name` | Name of the propellant |  | **Needed** |
| `operating.user_oxidizer.components[].formula` | Chemical formula, for example C3H8O |  |  |
| `operating.user_oxidizer.components[].enthalpy` | Assigned enthalpy at T_ref, J/mol (enthalpy of formation plus the sensible part) |  |  |
| `operating.user_oxidizer.components[].T_ref` | Temperature of that enthalpy, K |  | `298.15` |
| `operating.user_oxidizer.components[].thermo_name` | Record of CEA's thermo.inp in place of formula and enthalpy, for example CH3OH(L) |  |  |
| `operating.user_oxidizer.components[].cp` | Liquid heat capacity, J/(kg K): carries the enthalpy from T_ref to the injection temperature |  |  |
| `operating.user_oxidizer.components[].mass_fraction` | Mass fraction |  | `1` |
| `operating.user_oxidizer.card` | CEA reactant lines (fuel/oxid NAME formula wt%= h,cal= t(k)=) in place of components |  |  |
| `operating.user_oxidizer.density` | Liquid density at the injector, kg/m3 (needed for injector sizing and tank volumes) |  |  |
| `operating.oxidizer` | USER: the block user_oxidizer. N2O: self-pressurised, injected as saturated liquid at ox_T: `LOX`, `N2O`, `USER` |  | `LOX` |
| `operating.ox_T` | Oxidiser injection temperature, K. None = CEA LOx at 90.17 K. Required for N2O (tank temperature, below 309.5 K) | K |  |
| `operating.ox_p` | Oxidiser injection pressure, Pa. N2O: None or below p_sat(ox_T) = saturated liquid at ox_T (enthalpy of the CEA card). LOX with ox_T: None = 1.2 times the chamber pressure | Pa |  |
| `operating.frozen` | CEA nozzle expansion: False = shifting equilibrium |  | no |
| `operating.freeze_eps` | Freeze point: equilibrium to this area ratio, composition held from there on (1 = throat, None = no freeze point, not with frozen) |  |  |
| `operating.finite_area` | Finite-area combustor: the gas is heated while it moves, so the nozzle runs from a lower stagnation pressure than the injector end (CEA, at the contraction ratio of the chamber) |  | no |

## `chamber`

Size and shape of the chamber and nozzle. See [Nozzle](../guide/nozzle.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `chamber.thrust` | Sea-level thrust target, N (sizes the throat) | N |  |
| `chamber.r_t` | Throat radius, m (alternative to thrust) | m |  |
| `chamber.eps` | Nozzle exit area ratio |  | **Needed** |
| `chamber.contraction` | Contraction ratio. Chamber/throat area ratio |  | **Needed** |
| `chamber.l_star` | Characteristic length | m | **Needed** |
| `chamber.theta_conv_deg` | Half angle of the cone before the throat | ° | **Needed** |
| `chamber.r_cu_over_rt` | Chamber-to-cone arc radius / r_t |  | **Needed** |
| `chamber.r1_over_rt` | Upstream throat radius / r_t |  | **Needed** |
| `chamber.r2_over_rt` | Downstream throat radius / r_t |  | **Needed** |
| `chamber.divergent` | Shape of the nozzle after the throat: `parabola`, `cone`, `tic`, `toc` |  | `parabola` |
| `chamber.alpha_deg` | Cone half-angle (cone only) | ° |  |
| `chamber.theta_n_deg` | Angle of the bell just after the throat | ° |  |
| `chamber.theta_e_deg` | Angle of the bell at the exit | ° |  |
| `chamber.l_frac` | Bell length fraction of the 15 deg cone |  |  |
| `chamber.moc_gamma` | Gamma for the MOC contour (tic and toc). None = CEA frozen chamber gamma, the value the 2-D Euler check uses |  |  |
| `chamber.moc_start` | Start of the characteristic net (tic): the curved transonic flow of the throat arc, or uniform flow at Mach 1.01: `transonic`, `uniform` |  | `transonic` |
| `chamber.contour_file` | Name of the file contour_xr was read from (a record only) |  |  |
| `chamber.lambda_div` | Divergence efficiency GIVEN for an imported or modified contour. None = the parabola Fig 4-12 node, or none |  |  |
| `chamber.contour_xr` | Imported hot-wall contour [[x, r], ...] m, x increasing. Throat = minimum radius, re-zeroed to x = 0. Replaces the parametric contour (the parametric fields are then unused) |  |  |

## `cooling[]`

One entry for each cooling circuit. Leave the block out for an uncooled engine. Sizes along the engine are given at the chamber, the throat and the exit, or as a list of points. See [Cooling](../guide/cooling.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `cooling[].coolant` | Liquid in the channels: `IPA`, `LOX`, `WATER`, `ETHANOL`, `METHANE`, `RP1` |  | **Needed** |
| `cooling[].mdot` | Coolant mass flow, kg/s. Required for WATER (external coolant). For a propellant it replaces propellant flow x flow_fraction | kg/s |  |
| `cooling[].n_channels` | Number of channels. Channels around the circumference in this circuit's span |  | **Needed** |
| `cooling[].layout` | Path of the coolant through the channels: `single`, `up_and_back`, `multi_pass` |  | `single` |
| `cooling[].passes` | Number of interleaved legs for layout multi_pass |  | `3` |
| `cooling[].x_from` | Span start: name or x [m] from the throat (+ downstream) |  | `injector` |
| `cooling[].x_to` | Span end |  | `exit` |
| `cooling[].width.chamber` | Channel width at the chamber | m | **Needed** |
| `cooling[].width.throat` | Channel width at the throat | m | **Needed** |
| `cooling[].width.exit` | Channel width at the exit | m | **Needed** |
| `cooling[].width.points` | Channel width as a list of points in place of the three values. Each point is a distance from the throat over the throat radius, and the value there in m |  |  |
| `cooling[].height.chamber` | Channel height at the chamber | m | **Needed** |
| `cooling[].height.throat` | Channel height at the throat | m | **Needed** |
| `cooling[].height.exit` | Channel height at the exit | m | **Needed** |
| `cooling[].height.points` | Channel height as a list of points in place of the three values. Each point is a distance from the throat over the throat radius, and the value there in m |  |  |
| `cooling[].wall.chamber` | Liner thickness at the chamber | m | **Needed** |
| `cooling[].wall.throat` | Liner thickness at the throat | m | **Needed** |
| `cooling[].wall.exit` | Liner thickness at the exit | m | **Needed** |
| `cooling[].wall.points` | Liner thickness as a list of points in place of the three values. Each point is a distance from the throat over the throat radius, and the value there in m |  |  |
| `cooling[].helix_deg` | Channel angle to the axis. Constant channel angle to the generatrix | ° | `0` |
| `cooling[].helix_points` | Channel angle profile [x / r_t, deg]. [[x / throat radius, angle deg], ...]: angle varying along the axis. Replaces helix_deg |  |  |
| `cooling[].split_outside` | Channel split span [x1, x2] / r_t. [x1, x2] / throat radius: each channel is split in two upstream of x1 and downstream of x2 (n_channels counts them unsplit, at the throat). Single layout only |  |  |
| `cooling[].roughness` | Equivalent sand-grain roughness | m | `0` |
| `cooling[].ra` | Measured arithmetic roughness Ra, m: ks from Stimpson 2016 Eq 9 (LPBF channels). Replaces roughness | m |  |
| `cooling[].ra_kind` | That roughness was measured as. What `ra` was measured as: line (Ra along a line), areal_filtered (Sa of a scanned surface after a waviness filter) or areal (Sa without a filter, closest to the quantity of Eq 9). None = not known. It decides the flag of a smooth channel, the march does not depend on it |  |  |
| `cooling[].roof_gable_deg` | Printed-roof gable angle, deg (teardrop channel). Steady march only, the transient and wall-stress models keep the rectangle | ° | `0` |
| `cooling[].roof_overhang_deg` | Shallowest channel roof allowed, from horizontal. Channel roof shaped along the engine so that no roof face is closer than this to horizontal, deg. Replaces roof_gable_deg | ° |  |
| `cooling[].roof_overhang_points` | [[x / throat radius, deg], ...]: the roof overhang limit varying along the axis (the printed 3-D channel needs more than the slope rule gives where the wall curves). Replaces the number in roof_overhang_deg, which stays the switch |  |  |
| `cooling[].roof_shape` | Section of a roof_overhang_deg channel: gable (roof wall bent about an apex, liner floor narrowed) or parallelogram (both side walls lean the same way by the smaller roof angle, floor keeps its full width): `gable`, `parallelogram` |  | `gable` |
| `cooling[].roof_helix_at` | Radius at which the roof angle sees the helix: a constant-pitch helix is steeper at the closeout than at the liner, so 'closeout' sizes the roof for the steeper angle: `liner`, `closeout` |  | `liner` |
| `cooling[].build` | Print direction, used with roof_overhang_deg and roughness_orientation: `nozzle_up`, `nozzle_down` |  | `nozzle_up` |
| `cooling[].roughness_orientation.curve` | Published Ra(xi) table: `composite`, `stimpson2016`, `raeymaekers2025_2c`, `kasperovich2021_lsm`, `kasperovich2021_lsm_opt` |  | `composite` |
| `cooling[].roughness_orientation.points` | Profile points [x / r_t, value]. [[xi deg, Ra m], ...] replaces curve. xi is the angle between the outward face normal and the build direction |  |  |
| `cooling[].roughness_orientation.mix` | Ra: Eq 9 of the perimeter-weighted Ra (basis of Eq 9). Ks: mean of per-face ks. F: mean of per-face friction factors: `ra`, `ks`, `f` |  | `ra` |
| `cooling[].corner_fillet` | Channel corner radius, m (steady march only) | m | `0` |
| `cooling[].direction` | Against the gas or with it: `counter`, `co` |  | `counter` |
| `cooling[].p_in` | Coolant inlet pressure, Pa. None = solved so the jacket outlet meets the injector requirement Pc (1 + dp_inj/Pc) from `feed` | Pa |  |
| `cooling[].T_in` | Coolant inlet temperature | K | **Needed** |
| `cooling[].flow_fraction` | Jacket share of the propellant flow. Fraction of that propellant's flow through the jacket |  | `1` |
| `cooling[].correlation` | Heat transfer to the coolant: `dittus_boelter`, `spencer_rousar`, `liu_winterton` |  | `dittus_boelter` |
| `cooling[].curvature` | Path-curvature factor of a helical or contoured channel on the coolant h at the liner face and on friction (Taylor 1968 and 1970 after Ito). UNVALIDATED for liquid coolants: `none`, `taylor` |  | `none` |
| `cooling[].n_stations` | Number of stations in the march |  | `150` |
| `cooling[].manifold.inlet_area` | Inlet header flow area, m2 |  | **Needed** |
| `cooling[].manifold.outlet_area` | Outlet header flow area, m2 |  | **Needed** |
| `cooling[].manifold.inlet_dh` | Inlet header hydraulic diameter, m. None = sqrt(area) |  |  |
| `cooling[].manifold.outlet_dh` | Outlet header hydraulic diameter, m. None = sqrt(area) |  |  |
| `cooling[].manifold.ports_in` | Connections to the inlet ring |  | `1` |
| `cooling[].manifold.ports_out` | Connections to the outlet ring |  | `1` |
| `cooling[].manifold.port_offset_deg` | Angle of the first port from the first channel, deg |  | `0` |
| `cooling[].manifold.gammas` | Side-flow axial momentum fractions (0..1) |  | `[0.0, 1.0]` |
| `cooling[].manifold.K_in` | Loss coefficient where a channel starts |  | `0.5` |
| `cooling[].manifold.K_out` | Loss coefficient where a channel ends |  | `1` |
| `cooling[].manifold.roughness` | Header equivalent sand-grain roughness | m | `0` |

## `feed`

Pressures of the supply and losses on the way to the engine. See [Feed](../guide/feed.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `feed.p_fuel_delivery` | Max fuel delivery pressure at the interface, Pa abs | Pa | **Needed** |
| `feed.p_ox_delivery` | Max oxidiser delivery pressure at the interface, Pa abs | Pa | **Needed** |
| `feed.dp_inj_over_pc_fuel` | Fuel injector pressure drop over chamber pressure |  | **Needed** |
| `feed.dp_inj_over_pc_ox` | Oxidiser injector pressure drop over chamber pressure |  | **Needed** |
| `feed.dp_lines_fuel` | Pressure lost in the fuel lines | Pa | `0` |
| `feed.dp_lines_ox` | Pressure lost in the oxidiser lines | Pa | `0` |
| `feed.dp_lines_note_fuel.dp` | The line loss it belongs to, Pa |  | **Needed** |
| `feed.dp_lines_note_fuel.text` | Text |  | **Needed** |
| `feed.dp_lines_note_ox.dp` | The line loss it belongs to, Pa |  | **Needed** |
| `feed.dp_lines_note_ox.text` | Text |  | **Needed** |
| `feed.dp_orifice_fuel` | Fuel orifice drop. Drop across an orifice between jacket outlet and injector, Pa (raises jacket pressure, e.g. to keep IPA supercritical) | Pa | `0` |
| `feed.dp_orifice_ox` | Pressure lost in an oxidiser orifice | Pa | `0` |
| `feed.path_fuel.inlet_fitting.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_fuel.inlet_fitting.K` | Loss coefficient from another source |  |  |
| `feed.path_fuel.inlet_fitting.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_fuel.inlet_fitting.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_fuel.inlet_fitting.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_fuel.inlet_fitting.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_fuel.inlet_fitting.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_fuel.inlet_fitting.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_fuel.inlet_manifold.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_fuel.inlet_manifold.K` | Loss coefficient from another source |  |  |
| `feed.path_fuel.inlet_manifold.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_fuel.inlet_manifold.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_fuel.inlet_manifold.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_fuel.inlet_manifold.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_fuel.inlet_manifold.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_fuel.inlet_manifold.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_fuel.turn_in.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_fuel.turn_in.K` | Loss coefficient from another source |  |  |
| `feed.path_fuel.turn_in.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_fuel.turn_in.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_fuel.turn_in.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_fuel.turn_in.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_fuel.turn_in.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_fuel.turn_in.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_fuel.pass_turn.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_fuel.pass_turn.K` | Loss coefficient from another source |  |  |
| `feed.path_fuel.pass_turn.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_fuel.pass_turn.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_fuel.pass_turn.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_fuel.pass_turn.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_fuel.pass_turn.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_fuel.pass_turn.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_fuel.turn_out.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_fuel.turn_out.K` | Loss coefficient from another source |  |  |
| `feed.path_fuel.turn_out.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_fuel.turn_out.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_fuel.turn_out.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_fuel.turn_out.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_fuel.turn_out.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_fuel.turn_out.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_fuel.injector_manifold.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_fuel.injector_manifold.K` | Loss coefficient from another source |  |  |
| `feed.path_fuel.injector_manifold.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_fuel.injector_manifold.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_fuel.injector_manifold.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_fuel.injector_manifold.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_fuel.injector_manifold.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_fuel.injector_manifold.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_ox.inlet_fitting.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_ox.inlet_fitting.K` | Loss coefficient from another source |  |  |
| `feed.path_ox.inlet_fitting.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_ox.inlet_fitting.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_ox.inlet_fitting.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_ox.inlet_fitting.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_ox.inlet_fitting.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_ox.inlet_fitting.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_ox.inlet_manifold.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_ox.inlet_manifold.K` | Loss coefficient from another source |  |  |
| `feed.path_ox.inlet_manifold.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_ox.inlet_manifold.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_ox.inlet_manifold.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_ox.inlet_manifold.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_ox.inlet_manifold.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_ox.inlet_manifold.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_ox.turn_in.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_ox.turn_in.K` | Loss coefficient from another source |  |  |
| `feed.path_ox.turn_in.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_ox.turn_in.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_ox.turn_in.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_ox.turn_in.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_ox.turn_in.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_ox.turn_in.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_ox.pass_turn.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_ox.pass_turn.K` | Loss coefficient from another source |  |  |
| `feed.path_ox.pass_turn.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_ox.pass_turn.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_ox.pass_turn.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_ox.pass_turn.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_ox.pass_turn.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_ox.pass_turn.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_ox.turn_out.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_ox.turn_out.K` | Loss coefficient from another source |  |  |
| `feed.path_ox.turn_out.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_ox.turn_out.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_ox.turn_out.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_ox.turn_out.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_ox.turn_out.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_ox.turn_out.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.path_ox.injector_manifold.fitting` | Published coefficient: SP-125 Table 7-4, or exit = Borda-Carnot loss of the whole velocity head: `entrance`, `elbow_90`, `elbow_90_medium`, `elbow_90_long`, `elbow_45`, `tee`, `exit` |  |  |
| `feed.path_ox.injector_manifold.K` | Loss coefficient from another source |  |  |
| `feed.path_ox.injector_manifold.dp` | Measured total pressure drop at mdot_ref, Pa |  |  |
| `feed.path_ox.injector_manifold.mdot_ref` | Flow dp was measured at, kg/s |  |  |
| `feed.path_ox.injector_manifold.rho_ref` | Density of the test liquid, kg/m3 (None: the propellant) |  |  |
| `feed.path_ox.injector_manifold.bore` | Bore the coefficient refers to, m (a passage of another shape: the round bore of the same area) |  |  |
| `feed.path_ox.injector_manifold.paths` | Equal passages side by side that share the flow, for example 2 for the two arms of a ring |  | `1` |
| `feed.path_ox.injector_manifold.source` | Where K or dp comes from (needed with K and dp) |  |  |
| `feed.mdot_fuel_max` | Largest fuel flow of the supply | kg/s |  |
| `feed.mdot_ox_max` | Largest oxidiser flow of the supply | kg/s |  |

## `feed_system`

Tanks, lines, valves and the gas bottle. See [Lines, tanks and burn](../models/feed-system.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `feed_system.fuel.tank.volume` | Total tank volume, m3 |  | **Needed** |
| `feed_system.fuel.tank.liquid` | Liquid volume at the start, m3 |  | **Needed** |
| `feed_system.fuel.tank.p` | Gas pressure at the start (the regulator set pressure when regulated), Pa abs |  | **Needed** |
| `feed_system.fuel.tank.T` | Liquid temperature, K (None: the engine's propellant temperature) |  |  |
| `feed_system.fuel.tank.unusable` | Fraction of the liquid that stays in the tank and lines |  | `0` |
| `feed_system.fuel.tank.head` | Height of the liquid surface above the first part, m |  | `0` |
| `feed_system.fuel.line` | Parts in flow order, tank outlet to engine inlet |  | **Needed** |
| `feed_system.fuel.pressurisation` | Gas supply to the tank: `regulated`, `blowdown` |  | `regulated` |
| `feed_system.fuel.regulator.dp_min` | Smallest inlet minus outlet pressure at which it still holds its set pressure, Pa |  | `0` |
| `feed_system.fuel.regulator.droop` | Fall of the outlet pressure below the set pressure while flowing, Pa |  | `0` |
| `feed_system.fuel.regulator.cda` | Effective flow area (Cd A) fully open, m2. Checked against the area needed |  |  |
| `feed_system.fuel.gas_T` | Gas temperature in the tank at the start, K |  | `293.15` |
| `feed_system.fuel.rating` | Pressure rating of the line, Pa abs. Checked against the start and stop peaks |  |  |
| `feed_system.fuel.collapse` | Gas drawn / gas needed with no heat loss to the propellant |  | `1` |
| `feed_system.fuel.line_factor` | Measured over calculated loss of the pipes, fittings, valves and filters. Orifices, venturis and height are left out |  | `1` |
| `feed_system.fuel.line_factor_source` | The fire or test the factor comes from |  | `` |
| `feed_system.fuel.line_factor_flow` | Lowest and highest flow the factor was measured at, kg/s |  |  |
| `feed_system.ox.tank.volume` | Total tank volume, m3 |  | **Needed** |
| `feed_system.ox.tank.liquid` | Liquid volume at the start, m3 |  | **Needed** |
| `feed_system.ox.tank.p` | Gas pressure at the start (the regulator set pressure when regulated), Pa abs |  | **Needed** |
| `feed_system.ox.tank.T` | Liquid temperature, K (None: the engine's propellant temperature) |  |  |
| `feed_system.ox.tank.unusable` | Fraction of the liquid that stays in the tank and lines |  | `0` |
| `feed_system.ox.tank.head` | Height of the liquid surface above the first part, m |  | `0` |
| `feed_system.ox.line` | Parts in flow order, tank outlet to engine inlet |  | **Needed** |
| `feed_system.ox.pressurisation` | Gas supply to the tank: `regulated`, `blowdown` |  | `regulated` |
| `feed_system.ox.regulator.dp_min` | Smallest inlet minus outlet pressure at which it still holds its set pressure, Pa |  | `0` |
| `feed_system.ox.regulator.droop` | Fall of the outlet pressure below the set pressure while flowing, Pa |  | `0` |
| `feed_system.ox.regulator.cda` | Effective flow area (Cd A) fully open, m2. Checked against the area needed |  |  |
| `feed_system.ox.gas_T` | Gas temperature in the tank at the start, K |  | `293.15` |
| `feed_system.ox.rating` | Pressure rating of the line, Pa abs. Checked against the start and stop peaks |  |  |
| `feed_system.ox.collapse` | Gas drawn / gas needed with no heat loss to the propellant |  | `1` |
| `feed_system.ox.line_factor` | Measured over calculated loss of the pipes, fittings, valves and filters. Orifices, venturis and height are left out |  | `1` |
| `feed_system.ox.line_factor_source` | The fire or test the factor comes from |  | `` |
| `feed_system.ox.line_factor_flow` | Lowest and highest flow the factor was measured at, kg/s |  |  |
| `feed_system.gas` | Gas that presses the tanks: `N2`, `HE` |  | `N2` |
| `feed_system.bottle.volume` | Volume | m³ | **Needed** |
| `feed_system.bottle.p` | Gas pressure in the full bottle at the start, Pa abs |  | **Needed** |
| `feed_system.bottle.T` | Temperature | K | `293.15` |
| `feed_system.gas_model` | Heat exchange of the stored and tank gas: none, or enough to hold the start temperature. The real case lies between: `adiabatic`, `isothermal` |  | `adiabatic` |
| `feed_system.start.fuel.valve` | Index of the main valve in the line (None: the first ball, butterfly, gate or poppet valve) |  |  |
| `feed_system.start.fuel.open_at` | Time at which the valve starts to open |  | `0` |
| `feed_system.start.fuel.open_time` | Stroke time, shut to open. The effective area is linear in time |  | `0.05` |
| `feed_system.start.fuel.close_at` | Time at which the valve starts to shut |  | `0` |
| `feed_system.start.fuel.close_time` | Stroke time, open to shut |  | `0.05` |
| `feed_system.start.fuel.volume` | Volume to fill after the listed pipes: jacket, manifold and dome, m3 (None: not counted, and the hard-start screen is not run) |  |  |
| `feed_system.start.ox.valve` | Index of the main valve in the line (None: the first ball, butterfly, gate or poppet valve) |  |  |
| `feed_system.start.ox.open_at` | Time at which the valve starts to open |  | `0` |
| `feed_system.start.ox.open_time` | Stroke time, shut to open. The effective area is linear in time |  | `0.05` |
| `feed_system.start.ox.close_at` | Time at which the valve starts to shut |  | `0` |
| `feed_system.start.ox.close_time` | Stroke time, open to shut |  | `0.05` |
| `feed_system.start.ox.volume` | Volume to fill after the listed pipes: jacket, manifold and dome, m3 (None: not counted, and the hard-start screen is not run) |  |  |
| `feed_system.start.ignition_at` | Igniter lit, s from the start command (None: taken as lit from 0, and the hard-start screen is not run) |  |  |
| `feed_system.start.ignition_delay` | Time both propellants are in the chamber with the igniter lit before they burn, s (None or 0: taken as 0, and the hard-start screen is not run) |  |  |
| `feed_system.start.duration` | Length of the start run, and of the stop run after the last valve is shut, s |  | `1` |
| `feed_system.sequence.chill.p` | Line pressure while it chills, Pa abs |  | **Needed** |
| `feed_system.sequence.chill.vent_cda` | Effective area the gas leaves through, m2 |  | **Needed** |
| `feed_system.sequence.chill.past_valve` | False: up to the main valve, with a bleed there. true: the whole line, gas leaves through the engine |  | no |
| `feed_system.sequence.chill.wall` | Wall thickness of the pipes that have none of their own | m |  |
| `feed_system.sequence.chill.material` | Material of the pipes: `SS304`, `AL6061` |  | `SS304` |
| `feed_system.sequence.chill.metal[].name` | Name of the metal part |  | `` |
| `feed_system.sequence.chill.metal[].at` | Index of the line part it sits at |  | **Needed** |
| `feed_system.sequence.chill.metal[].mass` | Mass | kg | **Needed** |
| `feed_system.sequence.chill.metal[].material` | Material: `SS304`, `AL6061` |  | `SS304` |
| `feed_system.sequence.chill.T_start` | Pre-fire wall temperature. Temperature of the metal before the chill | K | `293.15` |
| `feed_system.sequence.chill.time` | Planned chill time, s (None: only the lower bound is known, and the chill is reported as not checked) |  |  |
| `feed_system.sequence.purge_fuel.p` | Purge supply pressure, Pa abs |  | **Needed** |
| `feed_system.sequence.purge_fuel.cda` | Effective area of the purge line, m2 |  | **Needed** |
| `feed_system.sequence.purge_fuel.T` | Temperature | K | `293.15` |
| `feed_system.sequence.purge_fuel.volumes` | Volumes of gas passed before the start and after the liquid is out |  | **Needed** |
| `feed_system.sequence.purge_ox.p` | Purge supply pressure, Pa abs |  | **Needed** |
| `feed_system.sequence.purge_ox.cda` | Effective area of the purge line, m2 |  | **Needed** |
| `feed_system.sequence.purge_ox.T` | Temperature | K | `293.15` |
| `feed_system.sequence.purge_ox.volumes` | Volumes of gas passed before the start and after the liquid is out |  | **Needed** |
| `feed_system.sequence.hold` | Wait between the end of the chill and purge and the start command, s |  | **Needed** |
| `feed_system.sequence.burn` | Burn time. Start command to stop command, s | s | **Needed** |
| `feed_system.fires[].name` | Name of the fire |  | **Needed** |
| `feed_system.fires[].fuel.mdot` | Mass flow | kg/s | **Needed** |
| `feed_system.fires[].fuel.p_tank` | Gas pressure in the tank, Pa abs |  | **Needed** |
| `feed_system.fires[].fuel.p_engine` | Static pressure at the engine inlet, in the bore of the last part, Pa abs |  | **Needed** |
| `feed_system.fires[].fuel.T` | Liquid temperature, K (None: the tank liquid) |  |  |
| `feed_system.fires[].fuel.head` | Height of the liquid surface above the first part at that time, m (None: the height at the start) |  |  |
| `feed_system.fires[].fuel.p_orifice_in` | Pressure ahead of the orifice, Pa abs |  |  |
| `feed_system.fires[].fuel.p_orifice_out` | Pressure behind the orifice once it has settled, same bore, Pa abs |  |  |
| `feed_system.fires[].fuel.err_mdot` | Stated error of the flow, share of it |  |  |
| `feed_system.fires[].fuel.err_p` | Stated error of each pressure, Pa |  |  |
| `feed_system.fires[].ox.mdot` | Mass flow | kg/s | **Needed** |
| `feed_system.fires[].ox.p_tank` | Gas pressure in the tank, Pa abs |  | **Needed** |
| `feed_system.fires[].ox.p_engine` | Static pressure at the engine inlet, in the bore of the last part, Pa abs |  | **Needed** |
| `feed_system.fires[].ox.T` | Liquid temperature, K (None: the tank liquid) |  |  |
| `feed_system.fires[].ox.head` | Height of the liquid surface above the first part at that time, m (None: the height at the start) |  |  |
| `feed_system.fires[].ox.p_orifice_in` | Pressure ahead of the orifice, Pa abs |  |  |
| `feed_system.fires[].ox.p_orifice_out` | Pressure behind the orifice once it has settled, same bore, Pa abs |  |  |
| `feed_system.fires[].ox.err_mdot` | Stated error of the flow, share of it |  |  |
| `feed_system.fires[].ox.err_p` | Stated error of each pressure, Pa |  |  |
| `feed_system.trapped[].name` | Name of the line segment |  | `Segment` |
| `feed_system.trapped[].side` | Propellant in the segment: `fuel`, `ox` |  | **Needed** |
| `feed_system.trapped[].volume` | Volume | m³ | **Needed** |
| `feed_system.trapped[].p` | Pressure when shut in, Pa abs |  | **Needed** |
| `feed_system.trapped[].T` | Liquid temperature when shut in, K (None: the tank liquid) |  |  |
| `feed_system.trapped[].T_env` | Hottest the segment can get, K |  | **Needed** |
| `feed_system.trapped[].limit` | Highest pressure the segment may see, Pa abs |  | **Needed** |
| `feed_system.trapped[].heat` | Heat flow into the segment, W |  |  |
| `feed_system.trapped[].gas` | Share of the volume that is gas when shut in |  | `0` |
| `feed_system.trapped[].relief` | Opening pressure of the relief valve, Pa abs (None: no relief) |  |  |
| `feed_system.trapped[].relief_cda` | Effective area of the relief valve, m2 |  |  |
| `feed_system.trapped[].d` | Inside diameter, m (for the growth of the wall) |  |  |
| `feed_system.trapped[].wall` | Wall thickness of the pipe. Left out, the wall is rigid | m |  |
| `feed_system.trapped[].E` | Young's modulus of the wall, Pa |  |  |
| `feed_system.trapped[].nu` | Poisson's ratio of the pipe |  | `0.3` |
| `feed_system.trapped[].alpha` | Linear thermal expansion of the wall, 1/K |  | `0` |
| `feed_system.accel` | Acceleration along the thrust axis, m/s2 |  | `9.80665` |

## `manifold_shape`

Ports and size limits of the ring that feeds the jacket. See [Jacket manifold shape](../models/manifold-shape.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `manifold_shape.ring` | Ring: `inlet`, `outlet` |  | `inlet` |
| `manifold_shape.target` | Largest (max - min) / mean of the channel flows |  | `0.02` |
| `manifold_shape.side_max` | Largest side of the section, m |  | `0.015` |
| `manifold_shape.side_min` | Smallest side of the section, m |  | `0.0015` |
| `manifold_shape.ports_max` | Ring sizes are found for 1 port up to this many |  | `2` |
| `manifold_shape.side_port` | Side at a port, m (None: find the smallest ring) |  |  |
| `manifold_shape.side_end` | Side midway between ports, m (None: constant section) |  |  |
| `manifold_shape.ports` | Number of ports when side_port is given |  | `1` |
| `manifold_shape.gammas` | Share of the ring speed the channel flow keeps, 0 to 1. Every value is run |  | `[0.0, 1.0]` |
| `manifold_shape.K_in` | Channel entry loss on its dynamic head (sharp edge) |  | `0.5` |
| `manifold_shape.K_out` | Channel exit loss on its dynamic head |  | `1` |
| `manifold_shape.roughness` | Sand-grain roughness of the ring | m | `0` |

## `igniter`

The torch or other device that lights the engine. See [Igniter](../guide/igniter.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `igniter.device` | Device |  | **Needed** |
| `igniter.delay` | Time both propellants are in the main chamber with the igniter lit before they burn, s (None or 0: the late-ignition check is not run) |  |  |
| `igniter.T_ignite` | Temperature the main propellants must reach, K (None: published autoignition temperature in air) |  |  |
| `igniter.p_limit` | Highest main chamber pressure allowed at ignition, Pa abs (None: the steady chamber pressure) |  |  |

## `structures`

Material tables and what the stress checks need. See [Structure](../guide/structure.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `structures.tensile_condition` | Material table for yield and ultimate strength |  | `wrought_SM_T19` |
| `structures.modulus_condition` | Material table for the modulus |  | `wrought_SM_T4` |
| `structures.expansion_condition` | Material table for the thermal expansion |  | `wrought_SM_T5` |
| `structures.skip_life_without_ra` | Tensile table without RA: report yield and shakedown, LCF life not assessed (NaN), and the run continues |  | no |
| `structures.T_start` | Pre-fire wall temperature. Uniform pre-fire temperature of the cycle definition | K | `293.15` |
| `structures.closeout_thickness` | Channel closeout thickness, m: adds the closeout-restraint membrane to the yield screen. None leaves it out (screen then non-conservative at the hot face) | m |  |
| `structures.RA_pct` | Reduction of area if the tensile table has none |  |  |
| `structures.required_sf_yield` | Yield factor that a design has to reach |  |  |
| `structures.required_cycles` | Number of fires that a design has to reach |  |  |
| `structures.meop_g` | Survival checks: max expected operating pressure of the jacket, Pa gauge. None = feed.p_fuel_delivery - ambient (zero-flow delivery pressure) |  |  |
| `structures.relief_g` | Opening pressure of a relief valve on the cooling jacket, Pa gauge. Needed when meop_g is below the supply pressure. Its area is not worked out |  |  |
| `structures.proof_factor` | Proof factor x MEOP. None = 1.5 (NASA JSC 65828 Table 3.3.1.6-1) |  |  |
| `structures.burst_factor` | Design burst factor x MEOP. None = 2.5 (same table, pressure components) |  |  |
| `structures.printed` | Survival checks: material condition. Wrought = the tables as they are (default), others scale Sy, Su, elongation by held LPBF/wrought ratios: `wrought`, `lpbf_HIP_HT_Sufiiarov2022`, `lpbf_STDA_Li2024`, `lpbf_ST_Li2024`, `lpbf_AB_Li2024` |  | `wrought` |
| `structures.n_fires` | Fires to survive. Blank: creep is shown for 3 and reads NOT CHECKED |  |  |
| `structures.burn_time` | Seconds at steady wall temperature per fire. Blank: creep is shown for 5 s and reads NOT CHECKED |  |  |
| `structures.header_wall` | Inlet/outlet header wall thickness, m (needs cooling.manifold) |  |  |
| `structures.flange.seal_diameter` | Effective seal diameter, m |  | **Needed** |
| `structures.flange.n_bolts` | Number of bolts |  | **Needed** |
| `structures.flange.bolt_stress_area` | Tensile stress area of one bolt, m2 |  | **Needed** |
| `structures.flange.bolt_proof_strength` | Bolt proof strength, Pa |  | **Needed** |
| `structures.flange.bolt_uts` | Bolt ultimate tensile strength, Pa |  | **Needed** |
| `structures.flange.gasket_load` | Seal compression load, N (0 for a self-energising O-ring). Blank: the bolts read NOT CHECKED |  |  |
| `structures.flange.preload_stress` | Bolt preload stress, Pa (for the separation margin) |  |  |
| `structures.joints[].label` | For example injector to chamber |  | **Needed** |
| `structures.joints[].bore` | Inner diameter of the flange, m |  | **Needed** |
| `structures.joints[].seal_diameter` | Diameter that the pressure acts on, m |  | **Needed** |
| `structures.joints[].bolt_circle` | Bolt circle | m | **Needed** |
| `structures.joints[].outer_diameter` | Outer diameter | m | **Needed** |
| `structures.joints[].thickness` | Layer thickness. Flange thickness, m (None = only the thickness that would pass) | m |  |
| `structures.joints[].mate_thickness` | Thickness of the other part under the bolt head, m (None = the same) |  |  |
| `structures.joints[].bolt` | Coarse metric thread: `M3`, `M4`, `M5`, `M6`, `M8`, `M10`, `M12`, `M16` |  |  |
| `structures.joints[].n_bolts` | Number of bolts, evenly spread |  |  |
| `structures.joints[].bolt_yield` | Yield or proof strength of the bolt, Pa |  | **Needed** |
| `structures.joints[].bolt_uts` | Ultimate tensile strength of the bolt, Pa |  | **Needed** |
| `structures.joints[].bolt_material` | Material for its modulus and expansion |  | `IN718` |
| `structures.joints[].torque` | Tightening torque of a lubricated bolt, N m (None = preload_fraction) |  |  |
| `structures.joints[].preload_fraction` | Nominal preload over the yield load (NASA TM-106943) |  | `0.65` |
| `structures.joints[].preload_spread` | Preload uncertainty: 0.25 for a hand torque wrench on a lubricated bolt, 0.05 with load-sensing bolts |  | `0.25` |
| `structures.joints[].load_plane` | Distance between the loading planes over the grip length |  | `0.5` |
| `structures.joints[].pressure` | Gauge pressure inside the seal, Pa (None = the highest of structures.meop_g and the fuel and oxidiser delivery pressures) |  |  |
| `structures.joints[].gasket_load` | Load the seal needs, N in all (0 for an O-ring in a groove) |  |  |
| `structures.joints[].T_flange` | Flange temperature in service, K |  |  |
| `structures.joints[].T_bolt` | Bolt temperature in service, K |  |  |
| `structures.joints[].T_seal` | Seal temperature in service, K (None = T_flange) |  |  |
| `structures.joints[].o_ring.section` | Cross-section diameter of the ring, m |  | **Needed** |
| `structures.joints[].o_ring.groove_depth` | Groove depth | m | **Needed** |
| `structures.joints[].o_ring.groove_width` | Groove width | m | **Needed** |
| `structures.joints[].o_ring.T_max` | Highest temperature its supplier allows, K |  |  |
| `structures.injector_plate.radius` | Radius to the edge that holds it | m | **Needed** |
| `structures.injector_plate.thickness` | Thickness | m | **Needed** |
| `structures.injector_plate.T` | Plate temperature for the allowables, K. Blank: shown at T_start, reads NOT CHECKED |  |  |
| `structures.injector_plate.material` | Plate material condition. Blank: shown for the liner's, reads NOT CHECKED: `IN718`, `IN718_wrought_Haynes`, `AlSi10Mg_LPBF_asbuilt_0deg`, `AlSi10Mg_LPBF_asbuilt_90deg`, `AlSi10Mg_LPBF_annealed500C`, `AlSi10Mg_LPBF_stressrelief270C_RT`, `CuCrZr_LPBF_asbuilt_RT`, `CuCrZr_LPBF_solution_aged_RT`, `CuCrZr_LPBF_direct_aged_RT`, `CuCrZr_wrought_SAA`, `GRCop42_LPBF_HIP`, `GRCop84_wrought`, `Haynes282_wrought_twostepaged`, `Haynes230_wrought_solutionannealed`, `OFHC_wrought`, `OFHC_annealed`, `NARloyZ_wrought_STA`, `GRCop42_wrought_extruded`, `GRCop84_HIP_powder`, `AlSi10Mg_LPBF_stressrelief350C` |  |  |
| `structures.injector_plate.edge` | How the edge is held. Blank: the worse of the two: `clamped`, `simple` |  |  |
| `structures.injector_plate.ligament_efficiency` | Share of metal between the holes, (pitch - hole) / pitch. Blank: from the element layout |  |  |
| `structures.injector_plate.behind` | Propellant behind the plate. Blank: the one at the higher delivery pressure: `ox`, `fuel` |  |  |
| `structures.flaw.depth` | Depth, m: the largest that your inspection can miss, or that your prints have |  |  |
| `structures.flaw.aspect` | Depth over half the surface length (1 = half circle) |  | `1` |
| `structures.print_strain.strain` | Inherent strain in the plane of a layer, negative for shrinking, measured on a coupon of your machine and treatment |  |  |
| `structures.print_strain.along` | Inherent strain in the direction of the print, from layer to layer |  | `0` |
| `structures.print_strain.tolerance` | Largest movement of the bore that you accept, m |  |  |
| `structures.injector_dome.radius` | Inner radius at the rim | m | **Needed** |
| `structures.injector_dome.thickness` | Wall thickness | m | **Needed** |
| `structures.injector_dome.height` | Inner height, m: the radius for a hemisphere, half of it for a 2:1 head. Blank: a flat plate | m |  |
| `structures.injector_dome.T` | Wall temperature for the allowables, K. Blank: shown at T_start, reads NOT CHECKED |  |  |
| `structures.injector_dome.material` | Material condition. Blank: shown for the liner's, reads NOT CHECKED: `IN718`, `IN718_wrought_Haynes`, `AlSi10Mg_LPBF_asbuilt_0deg`, `AlSi10Mg_LPBF_asbuilt_90deg`, `AlSi10Mg_LPBF_annealed500C`, `AlSi10Mg_LPBF_stressrelief270C_RT`, `CuCrZr_LPBF_asbuilt_RT`, `CuCrZr_LPBF_solution_aged_RT`, `CuCrZr_LPBF_direct_aged_RT`, `CuCrZr_wrought_SAA`, `GRCop42_LPBF_HIP`, `GRCop84_wrought`, `Haynes282_wrought_twostepaged`, `Haynes230_wrought_solutionannealed`, `OFHC_wrought`, `OFHC_annealed`, `NARloyZ_wrought_STA`, `GRCop42_wrought_extruded`, `GRCop84_HIP_powder`, `AlSi10Mg_LPBF_stressrelief350C` |  |  |
| `structures.injector_dome.behind` | Propellant in the dome. Blank: the one at the higher delivery pressure: `ox`, `fuel` |  |  |

## `film`

A film of fuel along the wall. The model failed its test, so take no credit for it. See [Fuel film](../models/heat-film.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `film.fraction` | Film flow as a fraction of total fuel flow |  | **Needed** |
| `film.x_injection` | Place where the film enters, a name or a distance from the throat |  | `injector` |
| `film.state` | Liquid needs X_e inside SP-8124 Fig B-1: `gas`, `liquid` |  | `gas` |
| `film.t_inj` | Film injection temperature, K |  | `293.15` |
| `film.psi_m_inj` | SP-8124 p87 entrainment multiplier at injection, 3-4 (gas film) |  | `3.5` |
| `film.psi_l` | SP-8124 p87 liquid-film downstream constant, 0.025-0.06 |  | `0.04` |
| `film.delta` | SP-8124 p87 liquid-film constant, 1.0-1.6 orifice, 0.4 swirl |  | `1` |
| `film.performance_penalty` | Two-stream-tube c\*/Isp penalty (unmixed film, upper bound) |  | yes |
| `film.slot_height` | Gas film: equivalent slot height s_i (film flow area / circumference), m |  |  |
| `film.u_c` | Gas film: coolant injection velocity, m/s |  |  |

## `deposit`

A layer of silica on the hot wall. See [Regenerative cooling](../models/regen-cooling.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `deposit.thickness` | Thickness of the deposit, published values are 30 to 140 µm | m | **Needed** |
| `deposit.conductivity` | Conductivity of the deposit, 0.62 for porous silica | W/(m K) | `0.62` |

## `coating`

A ceramic coating on the hot wall. See [Extra cooling checks](../models/heat-survival-screens.md#ceramic-coating).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `coating.thickness` | Thickness of the coating | m | **Needed** |
| `coating.conductivity` | Conductivity of the coating | W/(m K) | **Needed** |
| `coating.bond_thickness` | Bond coat thickness, m (0 = bond line at the metal) |  | `0` |
| `coating.bond_conductivity` | Bond coat conductivity, W/(m K). Needed if bond_thickness > 0 |  |  |
| `coating.bond_T_limit` | Bond-line temperature limit, K (user's, none assumed) |  |  |
| `coating.surface_T_limit` | Coating surface temperature limit, K (user's, none assumed) |  |  |

## `channel_fault`

One blocked or rough channel. See [Extra cooling checks](../models/heat-survival-screens.md#one-blocked-or-rough-channel).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `channel_fault.circuit` | Cooling circuit with the fault, counted from 0 |  | `0` |
| `channel_fault.flow_loss` | Fractions in (0, 1) |  |  |
| `channel_fault.ra` | Measured roughness Ra. Alternative channel Ra values | m |  |

## `screens`

Extra checks that change no other result. See [Extra cooling checks](../models/heat-survival-screens.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `screens.axial_conduction` | Axial conduction fin screen at the throat |  | no |
| `screens.ipa_decomposition` | IPA decomposition exposure along the jacket |  | no |
| `screens.supercritical_regime` | Buoyancy and acceleration groups of the coolant above its critical pressure |  | no |
| `screens.head_end` | Wall heat flux near the injector from a chamber measured with LOx/ethanol and GOx/ethanol, beside the march |  | no |
| `screens.wall_section` | Hot-wall temperature from 2-D conduction in the wall section, beside the 1-D wall of the march |  | no |

## `fittings`

Fittings of the coolant ports, drawn on the 3-D view. Their size and thread set the tapped ports of the CAD parts. No solver reads them. See [CAD parts](../models/cad-parts.md#fittings).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `fittings.inlet.size` | Tube and thread size, inches: `1/4`, `3/8`, `1/2`, `3/4` |  | **Needed** |
| `fittings.inlet.thread` | Male thread form: `NPT`, `BSPP` |  | `NPT` |
| `fittings.inlet.file` | Your own STL or STEP model in the fittings folder. Empty draws the plain shape |  |  |
| `fittings.inlet.flip` | Turns a model end for end |  | no |
| `fittings.outlet.size` | Tube and thread size, inches: `1/4`, `3/8`, `1/2`, `3/4` |  | **Needed** |
| `fittings.outlet.thread` | Male thread form: `NPT`, `BSPP` |  | `NPT` |
| `fittings.outlet.file` | Your own STL or STEP model in the fittings folder. Empty draws the plain shape |  |  |
| `fittings.outlet.flip` | Turns a model end for end |  | no |

## `collector`

How the fuel leaves the cooling jacket, drawn on the 3-D view and built into the CAD parts. No solver of the engine reads it. See [CAD parts](../models/cad-parts.md#fuel-outlet).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `collector.route` | Route: `port`, `manifold` |  | `port` |
| `collector.side` | Side of the ring passage at a transfer passage, m. None = from the channel flow area |  |  |
| `collector.side_end` | Side midway between transfer passages, m. None = 60 % of side |  |  |
| `collector.blend` | Blend radius where a transfer passage leaves the ring, m. None = up to 2 mm |  |  |
| `collector.passages` | Transfer passages into the injector. None = 4 |  |  |
| `collector.bore` | Diameter of a transfer passage where it leaves the ring, m. None = the passages carry the channel flow area |  |  |
| `collector.angle` | Half angle at which a transfer passage opens towards the injector, deg. None = straight |  |  |
| `collector.version` | Topology: the stored topology-optimised shape (demo engine only) in place of the settings above: `topology` |  |  |
| `collector.temperature` | Temperature of the manifold shell for its strength check, K. Blank: NOT CHECKED |  |  |

## `body`

Outside features of the body. No solver reads them. The scalloped flange has a strength check, the ribs have none. See [CAD parts](../models/cad-parts.md#body-features).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `body.ribs.count` | Number of ribs, equally spaced |  | `4` |
| `body.ribs.start` | First end, fraction of the length from the injector face |  | `0.55` |
| `body.ribs.end` | Second end, fraction of the length |  | `0.8` |
| `body.ribs.height` | Height off the wall | m | `0.004` |
| `body.ribs.width` | Thickness | m | `0.003` |
| `body.ribs.bridge` | Straight outer edge across the throat |  | yes |
| `body.scallop` | Depth of the flange scallops |  |  |
| `body.fillet` | Blend radius where a rib meets the wall |  | `0.003` |
| `body.temperature` | Flange temperature for its strength check, K. Blank: NOT CHECKED |  |  |
| `body.flange_t` | Flange thickness, m. None = 8 mm |  |  |
| `body.bolts` | Flange bolts. None = 6 |  |  |
| `body.ring_ribs` | Thin ribs round each manifold ring in the full render. A look that the CAD parts leave out. None = by the size of the wall, 0 = none |  |  |
| `body.rib_load` | Axial load the outside ribs are checked to carry by themselves, N. Blank: the thrust |  |  |

## `isogrid`

A rib pattern on the outer shell. No solver reads it. See [CAD parts](../models/cad-parts.md#isogrid).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `isogrid.mode` | Look: appearance only, NOT CHECKED. functional: mass, buckling and stress of the ribbed shell: `look`, `functional` |  | `functional` |
| `isogrid.pattern` | Triangles, rectangles, diamonds or hexagons (hexagons are a look only): `iso`, `ortho`, `diamond`, `hex` |  | `iso` |
| `isogrid.cells` | Cells around the engine. A cell's width follows the wall radius, so the throat cells are smaller |  | `24` |
| `isogrid.aspect` | Rectangles: cell length along the engine over its width |  | `1` |
| `isogrid.angle` | Diamonds: angle of the ribs from the engine axis, deg |  | `45` |
| `isogrid.twist` | Pattern spiralled about the axis, deg |  | `0` |
| `isogrid.rib_w` | Rib thickness, m |  | `0.0015` |
| `isogrid.rib_h` | Rib height above the skin, m |  | `0.003` |
| `isogrid.skin` | Skin added on top of the channel closeout, m |  | `0` |
| `isogrid.fillet` | Blend radius at the foot of a rib, m |  | `0.0008` |
| `isogrid.node_d` | Diameter of a round boss where ribs cross, m. 0 is none |  | `0` |
| `isogrid.self_support` | 45 degree underside on ribs that would overhang when printed injector face down |  | yes |
| `isogrid.start` | First end of the pattern, fraction of the length from the injector face |  | `0.05` |
| `isogrid.end` | Second end, fraction of the length |  | `0.95` |
| `isogrid.throat_gap` | Length left plain each side of the throat, fraction of the engine length |  | `0` |
| `isogrid.fade` | Distance over which ribs die out at the mount lugs and engraved marks, m |  | `0.008` |
| `isogrid.axial_load` | Compression along the engine, N. Blank: the thrust |  |  |
| `isogrid.moment` | Bending moment on the shell, N m |  | `0` |
| `isogrid.pressure` | Internal pressure the shell alone is asked to hold, Pa. 0: left to the liner and channel ribs |  | `0` |
| `isogrid.temperature` | Shell temperature for stiffness and yield, K |  | `400` |
| `isogrid.safety` | Factor on every load |  | `1.5` |
| `isogrid.stiffness` | Least mass search: bending stiffness wanted, times the plain shell |  | `2` |

## `mount`

How the engine is held. No solver reads it. Its strength checks are UNVALIDATED. See [CAD parts](../models/cad-parts.md#mounting).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `mount.type` | Kind of mount: `lugs`, `struts`, `plate`, `gimbal`, `trunnion` |  | `lugs` |
| `mount.station` | Lug bore centre, or the pivot of a trunnion, as a fraction of the length from the injector face |  | `0.45` |
| `mount.actuator_station` | Actuator lug of a trunnion mount, as a fraction of the length |  | `0.25` |
| `mount.angle` | Angle of the first lug, pin or frame hole about the axis, deg |  | `45` |
| `mount.count` | Lugs, struts or frame bolts |  | `2` |
| `mount.bore` | Lug bore or frame hole diameter, m |  | `0.008` |
| `mount.lug_t` | Lug plate thickness, m |  | `0.006` |
| `mount.reach` | Lug bore centre out from the wall, m |  | `0.018` |
| `mount.fillet` | Blend radius where a lug meets the wall, m |  | `0.005` |
| `mount.plate_t` | Thickness of the thrust plate or gimbal ring, m |  | `0.008` |
| `mount.plate_radius` | Outer radius of the thrust plate, m. None = from the flange |  |  |
| `mount.rise` | Height above the flange of the gimbal pivot and of the vehicle ends of struts and actuators, m |  | `0.05` |
| `mount.frame_radius` | Radius of the vehicle ring the struts go to, m |  | `0.09` |
| `mount.pivot_d` | Pivot pin diameter, m |  | `0.01` |
| `mount.rod_d` | Strut or actuator diameter, m |  | `0.012` |
| `mount.anchor_radius` | Radius of the vehicle end of each actuator, m. None = clear of the flange at full swing |  |  |
| `mount.swing` | Largest swing of a gimbal or trunnion mount, deg each way |  | `5` |
| `mount.load_factor` | Strength checks: factor on the thrust for the start transient or flight loads. Safety factors come on top |  | `1` |
| `mount.temperature` | Temperature of the printed lugs and pins, K. Blank: their strength is NOT CHECKED |  |  |
| `mount.actuator_force` | Largest force an actuator can push, N (its stall force). Blank: what it loads is NOT CHECKED |  |  |
| `mount.part_yield` | Yield strength of the separate steel or aluminium parts and pins at service temperature, Pa. Blank: NOT CHECKED |  |  |
| `mount.part_uts` | Their ultimate tensile strength, Pa |  |  |
| `mount.part_E` | Their Young's modulus, Pa, for buckling |  |  |
| `mount.load_share` | Strength checks: load of the busiest lug, strut or screw over an equal share |  | `1` |
| `mount.pin_clamp` | Clamp force of the pin bolt on the lug seating faces, N (0: a pin that does not clamp) |  | `0` |
| `mount.vibration_asd` | Flat random vibration level, g2/Hz. Blank: covered by load_factor only |  |  |
| `mount.natural_frequency` | Lowest natural frequency of the engine on its mount, Hz |  |  |
| `mount.vibration_q` | Amplification at that frequency (10 is the usual assumption) |  | `10` |
| `mount.engine_mass` | Mass of the engine that shakes on the mount, kg |  |  |
| `mount.bolt_proof` | Proof strength of the frame bolts of a thrust plate, Pa (class 8.8: 580 MPa). Blank: NOT CHECKED |  |  |
| `mount.bolt_uts` | Their tensile strength, Pa (class 8.8: 800 MPa) |  |  |
| `mount.vehicle_t` | Thickness of the vehicle's bracket, yoke cheek, bearing or bulkhead at the joint, m. Blank: NOT CHECKED |  |  |
| `mount.vehicle_yield` | Yield strength of that vehicle part, Pa |  |  |
| `mount.vehicle_uts` | Its ultimate tensile strength, Pa |  |  |

## `engraving`

Lettering, logos and patterns on the body. No solver reads them. See [CAD parts](../models/cad-parts.md#engraving).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `engraving.marks[].on` | On |  | yes |
| `engraving.marks[].text` | Lettering, if there is no `svg` |  |  |
| `engraving.marks[].svg` | A logo or pattern as the text of an SVG file |  |  |
| `engraving.marks[].art` | Our own artwork (cad/artwork.py) in place of `text` and `svg`. plate: the numbers of this design |  |  |
| `engraving.marks[].place` | Exit (the nozzle end face), lug, ring and exit_ring (the round of a manifold ring) are drawn in the full render only: `chamber`, `nozzle`, `flange`, `exit`, `lug`, `ring`, `exit_ring` |  | `chamber` |
| `engraving.marks[].mode` | Mode: `raised`, `cut` |  | `raised` |
| `engraving.marks[].size` | Height of the mark, m |  | `0.012` |
| `engraving.marks[].depth` | Height off the surface or depth into it, m |  | `0.0005` |
| `engraving.marks[].station` | Centre along the place, 0 at the injector end |  | `0.5` |
| `engraving.marks[].angle` | Centre about the axis, deg |  | `90` |
| `engraving.marks[].tilt` | Turn of the mark on the surface, deg |  | `0` |
| `engraving.marks[].copies` | Equal copies about the axis, for a pattern. 0: as many as fit |  | `1` |
| `engraving.min_stroke` | Thinnest stroke or gap the printer resolves, m (a workshop setting) |  | `0.0005` |
| `engraving.temperature` | Temperature of the wall under cut marks for its strength check, K. Blank: NOT CHECKED |  |  |
| `engraving.max_depth` | Tallest raised or deepest cut mark before a warning, m (a workshop setting) |  | `0.001` |
| `look` | Look of the 3-D view, pictures and videos (default metal). Display only: no solver reads it: `simple`, `metal`, `full` |  |  |

## `modes`

The state of each input in the app: Solve, Range, Limit or Target, with its values. The app writes it on save. No solver reads it. See [The app](../ui.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `modes.inputs` | State of each input, by the name of its field |  |  |
| `modes.core` | Solve, Fixed or Target of the core quantities |  |  |
| `modes.at` | Values of the core quantities that `core` belongs to. With other values in the file, `core` is left out |  |  |

## `gas_side`

Heat transfer from the gas. See [Gas-side convection](../models/heat-gas-side.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `gas_side.scale` | Multiplies the heat flux of the Bartz equation. 1 leaves it as published |  | `1` |
| `gas_side.ratio_table` | Heat-load table. CSV path relative to the repository: CFD/Bartz ratio along x/r_t |  |  |
| `gas_side.ratio_smooth` | Use the table with the points that sit off their neighbours replaced by the line between them. The raw table is the default |  | no |
| `gas_side.radiation` | Add H2O and CO2 gas radiation to the wall heat flux (Kirchberger et al. 2008 correlation). Off by default, UNVALIDATED |  | no |
| `gas_side.roughness.ks` | Equivalent sand-grain roughness ks, m |  |  |
| `gas_side.roughness.k_rms` | Rms roughness height, m (ks by Flack-Schultz Eq 27) |  |  |
| `gas_side.roughness.ra` | Measured roughness Ra. Arithmetic mean roughness Ra, m (k_rms = sqrt(pi/2) Ra, Gaussian) | m |  |
| `gas_side.roughness.skewness` | Height skewness Sk for the Flack-Schultz conversion (printed walls unknown) |  | `0` |
| `gas_side.roughness.finished_from` | Start of a finished (smooth, ks = 0) hot-wall region: name or x [m] from the throat |  |  |
| `gas_side.roughness.finished_to` | End of the finished region |  |  |
| `gas_side.roughness.smooth_below` | Hydraulically smooth criterion: ks+ &lt; 5 (Nikuradse), ks+ &lt; 20 (sublayer height, Boldman 1970) or none: `nikuradse_5`, `boldman_20`, `none` |  | `nikuradse_5` |
| `gas_side.model` | Gas-side model: Bartz Eq 7 (default) or the integral boundary-layer march from the injector face (Elliott, Bartz and Silver method as described in Bartz 1965): `bartz`, `integral` |  | `bartz` |
| `gas_side.integral_cf` | Integral model skin-friction property basis: adiabatic-wall (JPL TR 32-415 'properties as in Ref. 11') or film temperature: `adiabatic`, `film` |  | `adiabatic` |
| `gas_side.integral_n` | Integral model Stanton interaction exponent n (Bartz 1965 selected 0.1, limits 0 and 0.25) |  | `0.1` |
| `gas_side.integral_re_theta0` | Integral model: momentum-thickness Reynolds number at the injector face (425 = start of the Coles table, an assumption for a combustor face) |  | `425` |

## `transient`

Start and shutdown. See [Transient and manifold settings](../models/engine-sequence-api.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `transient.profile` | Shape of the start and stop: `ramp`, `ael`, `table` |  | `ramp` |
| `transient.ox_lead` | Ramp: oxidiser flow leads t = 0 by this, s |  | `0.5` |
| `transient.pc_ramp` | Pc / flow ramp time. Ramp: rise time of Pc and flows, s | s | `0.25` |
| `transient.burn` | Burn time. Ramp: time Pc starts to fall, s (default 5.0). Ael: stretch the steady part so cut-off is at this time, None = as measured | s |  |
| `transient.shutdown_ramp` | Time for the pressure and flows to fall |  | `0.1` |
| `transient.fuel_lag` | Coolant flow held at nominal this long after Pc &lt; 50 %, s |  | `0` |
| `transient.p_hold` | Floor on the jacket outlet pressure, Pa abs: 1 atm = open to the chamber. Higher = a back-pressure (relief) element at the jacket outlet that keeps the coolant pressurised at shutdown |  | `101325` |
| `transient.t_after` | Time simulated after cut-off, s. None = until the coolant left in the jacket cannot get hotter or boils, at least 6 s. The longest run is 60 s in both cases |  |  |
| `transient.soak_time` | Heat soak-back and boil-off of the coolant left in the jacket: seconds simulated after the coolant flow has stopped, at the pressure p_hold (None = off) |  |  |
| `transient.ael_file` | Ael: HDF5 path |  |  |
| `transient.channels` | Ael: channel ids for pc, fuel_mdot, ox_mdot (inj_p is not used) |  | `{"pc": "PTX101", "fuel_mdot": "M730", "ox_mdot": "M801", "inj_p": "PTX105"}` |
| `transient.n_stations` | Stations along the engine |  | `40` |
| `transient.n_liner` | Rings through the liner |  | `5` |
| `transient.closeout_thickness` | Channel closeout thickness. M. None = structures.closeout_thickness | m |  |
| `transient.re_turb` | Reynolds number above which the coolant is fully turbulent |  | `10000` |
| `transient.table` | Table: columns against time, s (t, and any of pc, fuel, ox as fractions of nominal, or pc_bar, fuel_kg_s, ox_kg_s) |  |  |
| `transient.table_file` | Table: CSV path (header row of those column names) |  |  |

## `injector`

The injector element, one of 11 types, and its layout. See [Injector](../guide/injector.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `injector.n_elements` | Number of injector elements. Number of elements (no default: a design choice) |  | **Needed** |
| `injector.type` | Element type: `coax_swirl`, `single_swirl`, `simplex_swirl`, `shear_coax`, `like_doublet`, `like_triplet`, `unlike_doublet`, `unlike_triplet`, `unlike_pentad`, `showerhead`, `pintle` |  | `coax_swirl` |
| `injector.element.cd_ox` | Oxidiser discharge coefficient on the hole, slot or annulus area |  |  |
| `injector.element.cd_fuel` | Fuel discharge coefficient |  |  |
| `injector.element.l_over_d_ox` | Oxidiser hole length over diameter: gives the hole length, and the Cd of a square-edged hole when cd_ox is left out |  |  |
| `injector.element.l_over_d_fuel` | Fuel hole length over diameter |  |  |
| `injector.element.n2o_model` | N2o model: `nhne`, `spi`, `hem` |  | `nhne` |
| `injector.element.spacing` | Like-impinging: distance between the two impingement points. Showerhead: between neighbouring holes. simplex_swirl: between the two nozzles, m (left out: the smallest that keeps the layout's smallest web) |  |  |
| `injector.element.included_angle_deg` | Angle between the outermost jets, deg (SP-8089 recommends 60) |  | `60` |
| `injector.element.free_length_over_d` | Free jet length to the impingement point over the smallest hole diameter (SP-8089: no more than 5 to 7) |  | `6` |
| `injector.element.outer` | Propellant of the outer jets of a triplet or pentad: `ox`, `fuel` |  | `ox` |
| `injector.element.angle_ox_deg` | Unlike doublet: angle of the oxidiser jet from the axis, deg (left out: the split that makes the combined spray axial) |  |  |
| `injector.element.cant_deg` | Like-impinging: included angle between the two fans, deg (SP-8089: 41 for mixing, 0 near the wall) |  | `0` |
| `injector.element.n_holes_ox` | Showerhead: oxidiser holes per element |  | `1` |
| `injector.element.n_holes_fuel` | Showerhead: fuel holes per element |  | `1` |
| `injector.element.cone_fuel_deg` | simplex_swirl: fuel full cone angle, deg |  |  |
| `injector.element.center` | shear_coax and pintle: propellant in the middle: `ox`, `fuel` |  | `ox` |
| `injector.element.annulus_length` | Length of the annulus, m |  |  |
| `injector.element.pintle_diameter` | Pintle outer diameter, m |  |  |
| `injector.element.pintle_wall` | Pintle sleeve wall, m |  |  |
| `injector.element.n_ports` | Radial ports round the pintle (left out: one continuous gap) |  |  |
| `injector.element.port` | Port shape when n_ports is given: `slot`, `hole` |  | `slot` |
| `injector.element.blockage` | Slot width of all ports over the pintle circumference (slots only) |  |  |
| `injector.element.port_angle_deg` | Port direction from the axis, deg (90 is radial) |  | `90` |
| `injector.element.skip_distance` | Face to the first edge of the ports, m |  |  |
| `injector.cone_ox_deg` | Full cone angle of the LOx sheet, from the free-surface formula, in degrees |  | `120.7` |
| `injector.n_inlets_ox` | Tangential LOx inlets in each element |  | `2` |
| `injector.n_inlets_fuel` | Tangential fuel inlets in each element |  | `3` |
| `injector.rbar_in_ox` | LOx inlet arm radius / nozzle radius |  | `1` |
| `injector.rbar_in_fuel` | Fuel inlet arm radius / nozzle radius |  | `1` |
| `injector.t_post` | Wall of the LOx post with its clearance, m. No published value is held, so there is no default | m |  |
| `injector.resize_to_friction` | Also scale each swirler so the friction model gives the design pressure drop |  | yes |
| `injector.layout.recess` | LOx post recess from the outer nozzle exit, m |  |  |
| `injector.layout.post_wall` | LOx post wall at the tip, m |  |  |
| `injector.layout.tolerance` | Machining tolerance, plus and minus, on bores, holes and inlet arm, m |  |  |
| `injector.layout.min_web` | Smallest wall or web left between features, m (assumed 1 mm: a design choice, check it against the process) |  | `0.001` |
| `injector.layout.min_hole` | Smallest hole the process can make, m |  |  |
| `injector.layout.min_post_wall` | Thinnest LOx post wall the process can make, m |  |  |
| `injector.layout.mixing_efficiency` | Mixing efficiency E_m of one element, from a cold-flow mixing test |  |  |
| `injector.layout.rings[].n` | Elements on this ring |  | **Needed** |
| `injector.layout.rings[].radius` | Ring radius, m (0 = centre) |  | **Needed** |
| `injector.layout.rings[].angle_deg` | Angle of the first element, deg |  | `0` |
| `injector.layout.rings[].ox_scale` | Oxidiser flow of an element on this ring, relative to the other rings |  | `1` |
| `injector.layout.rings[].fuel_scale` | Fuel flow of an element on this ring, relative to the other rings |  | `1` |
| `injector.layout.plate_outer_diameter` | Injector plate outer diameter, m |  |  |
| `injector.layout.plate_thickness` | Injector plate thickness, m |  |  |
| `injector.layout.seals[].name` | Name of the seal |  | **Needed** |
| `injector.layout.seals[].mean_diameter` | Groove centreline diameter, m |  | **Needed** |
| `injector.layout.seals[].width` | Width of the groove | m | **Needed** |
| `injector.layout.seals[].depth` | Groove depth, m |  | **Needed** |
| `injector.layout.igniter.radius` | Distance from the injector axis, m |  | **Needed** |
| `injector.layout.igniter.angle_deg` | Angle, deg |  | `0` |
| `injector.layout.igniter.diameter` | Bore or boss diameter to keep clear, m |  | **Needed** |
| `injector.layout.pressure_port.radius` | Distance from the injector axis, m |  | **Needed** |
| `injector.layout.pressure_port.angle_deg` | Angle, deg |  | `0` |
| `injector.layout.pressure_port.diameter` | Bore or boss diameter to keep clear, m |  | **Needed** |
| `injector.external.source` | Who designed or measured the injector, and where it is recorded |  | **Needed** |
| `injector.external.measured_fluid` | Fluid the discharge coefficient and cone angle were measured with |  |  |
| `injector.external.ox.cd` | Measured discharge coefficient on the flow area: pi R_n^2 of a swirl nozzle, otherwise the total hole, slot or annulus area |  |  |
| `injector.external.ox.cone_deg` | Measured full cone angle, deg |  |  |
| `injector.external.ox.nozzle_diameter` | Nozzle diameter | m |  |
| `injector.external.ox.nozzle_length` | Nozzle length | m |  |
| `injector.external.ox.chamber_diameter` | Swirl chamber diameter, m |  |  |
| `injector.external.ox.inlet_count` | Number of tangential inlets |  |  |
| `injector.external.ox.inlet_diameter` | Tangential inlet hole diameter, m |  |  |
| `injector.external.ox.arm_radius` | Distance of the inlet axis from the element axis, m |  |  |
| `injector.external.ox.inlet_length` | Inlet length | m |  |
| `injector.external.ox.hole_diameter` | Hole diameter | m |  |
| `injector.external.ox.hole_length` | Hole length | m |  |
| `injector.external.ox.hole_count` | Number of holes, or ports round a pintle |  |  |
| `injector.external.ox.slot_width` | Pintle slot width round the circumference, m |  |  |
| `injector.external.ox.slot_height` | Pintle slot or gap height across the flow, m |  |  |
| `injector.external.ox.annulus_inner_diameter` | Annulus inner diameter | m |  |
| `injector.external.ox.annulus_outer_diameter` | Annulus outer diameter | m |  |
| `injector.external.fuel.cd` | Measured discharge coefficient on the flow area: pi R_n^2 of a swirl nozzle, otherwise the total hole, slot or annulus area |  |  |
| `injector.external.fuel.cone_deg` | Measured full cone angle, deg |  |  |
| `injector.external.fuel.nozzle_diameter` | Nozzle diameter | m |  |
| `injector.external.fuel.nozzle_length` | Nozzle length | m |  |
| `injector.external.fuel.chamber_diameter` | Swirl chamber diameter, m |  |  |
| `injector.external.fuel.inlet_count` | Number of tangential inlets |  |  |
| `injector.external.fuel.inlet_diameter` | Tangential inlet hole diameter, m |  |  |
| `injector.external.fuel.arm_radius` | Distance of the inlet axis from the element axis, m |  |  |
| `injector.external.fuel.inlet_length` | Inlet length | m |  |
| `injector.external.fuel.hole_diameter` | Hole diameter | m |  |
| `injector.external.fuel.hole_length` | Hole length | m |  |
| `injector.external.fuel.hole_count` | Number of holes, or ports round a pintle |  |  |
| `injector.external.fuel.slot_width` | Pintle slot width round the circumference, m |  |  |
| `injector.external.fuel.slot_height` | Pintle slot or gap height across the flow, m |  |  |
| `injector.external.fuel.annulus_inner_diameter` | Annulus inner diameter | m |  |
| `injector.external.fuel.annulus_outer_diameter` | Annulus outer diameter | m |  |
| `injector.external.recess` | LOx post recess, m |  |  |
| `injector.external.post_wall` | LOx post wall at the tip, m |  |  |
| `injector.external.impingement_distance` | Face to impingement point along the axis, m |  |  |
| `injector.external.pintle_diameter` | Pintle diameter | m |  |
| `injector.external.skip_distance` | Pintle: face to the first edge of the ports, m |  |  |
| `injector.high_frequency.n` | Combustion interaction index. Without it SP-194's correlation |  |  |
| `injector.high_frequency.tau` | Sensitive time lag, s. Without it SP-194's correlation |  |  |
| `injector.high_frequency.amplitude` | Pressure amplitude over chamber pressure for the cavity resistance. SP-8113 asks for 0.1 to 1 |  | `0.1` |
| `injector.high_frequency.cavity.area_fraction` | Open area of all cavities over the injector face area |  | **Needed** |
| `injector.high_frequency.cavity.depth` | Cavity depth, m |  | **Needed** |
| `injector.high_frequency.cavity.aperture_area_ratio` | Opening area over cavity cross-section, 1 for a plain slot |  | `1` |
| `injector.high_frequency.cavity.aperture_length` | Length of the neck, m, 0 for a plain slot |  | `0` |
| `injector.high_frequency.cavity.aperture_diameter` | Opening diameter or slot width, m, for the end correction |  |  |
| `injector.high_frequency.cavity.sound_speed` | Sound speed of the gas in the cavity, m/s. Without it half the chamber value, as in the LM ascent engine |  |  |
| `injector.high_frequency.baffle.blades` | Number of radial blades |  | **Needed** |
| `injector.high_frequency.baffle.length` | Blade length from the face, m |  | **Needed** |
| `injector.high_frequency.baffle.hub` | A ring joins the blades |  | no |

## `orifice_injector`

An injector with plain holes. See [Orifices and N2O](../models/injector-n2o.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `orifice_injector.n_holes_ox` | Number of oxidiser holes |  | **Needed** |
| `orifice_injector.n_holes_fuel` | Number of fuel holes |  | **Needed** |
| `orifice_injector.cd_ox` | Discharge coefficient of the oxidiser holes |  | **Needed** |
| `orifice_injector.cd_fuel` | Discharge coefficient of the fuel holes |  | **Needed** |
| `orifice_injector.cd_source` | Where the discharge coefficients come from, for example a cold-flow test |  |  |
| `orifice_injector.n2o_model` | Flow model for boiling nitrous oxide: `nhne`, `spi`, `hem` |  | `nhne` |

## `injector_face`

The plate between the fuel gallery and the chamber. See [Injector face](../models/heat-injector-face.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `injector_face.thickness` | Thickness of the plate between the fuel gallery and the chamber | m | **Needed** |
| `injector_face.material` | Plate material condition (None = the liner): `IN718`, `IN718_wrought_Haynes`, `AlSi10Mg_LPBF_asbuilt_0deg`, `AlSi10Mg_LPBF_asbuilt_90deg`, `AlSi10Mg_LPBF_annealed500C`, `AlSi10Mg_LPBF_stressrelief270C_RT`, `CuCrZr_LPBF_asbuilt_RT`, `CuCrZr_LPBF_solution_aged_RT`, `CuCrZr_LPBF_direct_aged_RT`, `CuCrZr_wrought_SAA`, `GRCop42_LPBF_HIP`, `GRCop84_wrought`, `Haynes282_wrought_twostepaged`, `Haynes230_wrought_solutionannealed`, `OFHC_wrought`, `OFHC_annealed`, `NARloyZ_wrought_STA`, `GRCop42_wrought_extruded`, `GRCop84_HIP_powder`, `AlSi10Mg_LPBF_stressrelief350C` |  |  |
| `injector_face.gallery_height` | Height of the fuel gallery behind the plate, m (sets the back-face coefficient) |  |  |
| `injector_face.h_back` | Back-face coefficient, W/(m2 K), in place of gallery_height |  |  |
| `injector_face.heat_flux` | Gas-side heat flux on the face, W/m2 (None = range from the OMS platelet injector data) |  |  |
| `injector_face.T_limit` | Plate temperature limit, K (the user's, none assumed) |  |  |

## `losses`

Losses of specific impulse. See [Delivered Isp losses](../models/nozzle-losses.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `losses.boundary_layer` | Friction and heat-transfer loss (Powell TM 33-548 App. A with the Bartz 1955 integral momentum equation) |  | yes |
| `losses.kinetics` | Finite-rate recombination loss (GRI-Mech 3.0 rates, quasi-1D) |  | yes |
| `losses.t_wall_over_t0` | Hot-wall / stagnation temperature for the boundary layer when there is no cooling block (with a regen march its T_wg is used) |  |  |

## `uncooled`

A chamber without a jacket for a short fire, in place of `cooling`. See [Chambers without a jacket](../models/heat-uncooled.md).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `uncooled.concept` | Concept: `heat_sink`, `radiation`, `ablative` |  | **Needed** |
| `uncooled.thickness.chamber` | At chamber | m | **Needed** |
| `uncooled.thickness.throat` | At throat | m | **Needed** |
| `uncooled.thickness.exit` | At exit | m | **Needed** |
| `uncooled.thickness.points` | Profile points [x / r_t, value]. [[x / throat radius, value], ...], x increasing (throat 0, + downstream). None = chamber/throat/exit |  |  |
| `uncooled.material` | Wall material condition (None = the liner). Not for ablative: `IN718`, `IN718_wrought_Haynes`, `AlSi10Mg_LPBF_asbuilt_0deg`, `AlSi10Mg_LPBF_asbuilt_90deg`, `AlSi10Mg_LPBF_annealed500C`, `AlSi10Mg_LPBF_stressrelief270C_RT`, `CuCrZr_LPBF_asbuilt_RT`, `CuCrZr_LPBF_solution_aged_RT`, `CuCrZr_LPBF_direct_aged_RT`, `CuCrZr_wrought_SAA`, `GRCop42_LPBF_HIP`, `GRCop84_wrought`, `Haynes282_wrought_twostepaged`, `Haynes230_wrought_solutionannealed`, `OFHC_wrought`, `OFHC_annealed`, `NARloyZ_wrought_STA`, `GRCop42_wrought_extruded`, `GRCop84_HIP_powder`, `AlSi10Mg_LPBF_stressrelief350C` |  |  |
| `uncooled.conductivity` | Conductivity of a material that is not in the library, with cp and density | W/(m K) |  |
| `uncooled.cp` | Another material: heat capacity, J/(kg K) |  |  |
| `uncooled.density` | Another material: density, kg/m3 |  |  |
| `uncooled.burn` | Burn time, s (heat sink and ablative) | s | `5` |
| `uncooled.T_start` | Pre-fire wall temperature. Wall temperature before the fire | K | `293.15` |
| `uncooled.emissivity` | Outer surface emissivity (needed for radiation, optional for the heat sink) |  |  |
| `uncooled.T_limit` | Wall temperature limit, K (None = the limit of the material. A higher value does not raise that limit) |  |  |
| `uncooled.n_stations` | Number of stations |  | `41` |
| `limits_profile` | Named set of design limits that travel with this design (server: lpbf_in718). None = no limits beyond the feed margin |  |  |
| `limits` | Design limits by name: {T_wg_max: {max, unit, label, source}, rib_min: {min, ...}}. Overrides the profile. A null entry removes one. T_wg_max: `material` names the liner it was measured on. For another liner the limit held for that liner is used |  |  |

## `stated_errors[]`

Errors of measured or made inputs, each with its source. See [Ranges that have a source](../models/sensitivity-presets.md#stated-ranges).

| Field | Meaning | Unit | Default |
|---|---|---|---|
| `stated_errors[].input` | Input name of the what-if table: pc, of, eta_cstar, channel_width, ... |  | **Needed** |
| `stated_errors[].plus_minus` | Half width, in the unit of the what-if table (bar, mm, um, K, N), or in percent of the value |  | **Needed** |
| `stated_errors[].percent` | plus_minus is in percent of the value |  | no |
| `stated_errors[].kind` | Standard: one standard uncertainty. limit: the value is inside +- plus_minus: `standard`, `limit` |  | `limit` |
| `stated_errors[].source` | Where the number is stated: data sheet, calibration certificate, inspection report |  | **Needed** |
| `liner` | Liner material CONDITION. IN718 conditions use the structures.\*_condition tables. Every other condition takes its structural properties from the registry and says 'no data for &lt;property>' where none is held: `IN718`, `IN718_wrought_Haynes`, `AlSi10Mg_LPBF_asbuilt_0deg`, `AlSi10Mg_LPBF_asbuilt_90deg`, `AlSi10Mg_LPBF_annealed500C`, `AlSi10Mg_LPBF_stressrelief270C_RT`, `CuCrZr_LPBF_asbuilt_RT`, `CuCrZr_LPBF_solution_aged_RT`, `CuCrZr_LPBF_direct_aged_RT`, `CuCrZr_wrought_SAA`, `GRCop42_LPBF_HIP`, `GRCop84_wrought`, `Haynes282_wrought_twostepaged`, `Haynes230_wrought_solutionannealed`, `OFHC_wrought`, `OFHC_annealed`, `NARloyZ_wrought_STA`, `GRCop42_wrought_extruded`, `GRCop84_HIP_powder`, `AlSi10Mg_LPBF_stressrelief350C` |  | `IN718` |
| `gas_side_constant` | Bartz Eq 7 constant: 0.026 (1957, default) or 0.0225 (Bartz 1965, CR-62615). Published alternatives, neither tuned: `bartz_1957`, `bartz_1965` |  | `bartz_1957` |
