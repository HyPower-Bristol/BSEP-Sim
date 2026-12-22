# Nozzle extensions, cut-backs and swaps on fixed hardware

!!! note "Status, 2026-12-17"
    The worked examples were run on TC-A with a bell of area ratio 9.07. A `lambda_div` given in the config takes priority over the SP-125 chart in the engine analysis ([nozzle losses](nozzle-losses.md)). `extension.swap_nozzle` re-solves the engine on the new throat and contour with full boundary-layer and kinetics losses unless `fast=True` is passed.

**Code:** `nozzle/extension.py` (all of it), `nozzle/extension_structure.py` (wall, buckling, flange and seal checks), `materials/extension.py` (wall materials), `engine/hardware.py` (as-built channels, contour files), `geometry/export.py` (DXF import), `engine/offdesign.py` (traces, regulated tank, one IPA table). **Commands:** `bsep extension`, and `--extend / --cut / --swap` on `bsep fire` and `bsep envelope`. In the app: stage 11, Nozzle extension. Cut-backs and swaps are in stage 2. **Tests:** `tests/test_extension.py`, `tests/test_extension_structure.py`. **Examples:** `tools/nozzle_extension_examples.py` (numbers in `docs/data/nozzle-extension-tca.json`).

**Status:** the geometry, the thrust bookkeeping, the heat-sink and radiation balances, the joint loads and the hand checks below are exact algebra and tested. Separation, side loads and the divergence loss of a modified nozzle are **UNVALIDATED** (no small-engine data; the divergence loss is an estimate checked against the 2-D Euler solver). Wall temperatures are the engine's 1-D gas-side model on a surface it was not calibrated for. Nothing here is fitted.

## In one paragraph

The chamber, injector, throat and nozzle are frozen. You say what you bolt on (a cone, a continuation of the existing parabola, or a new bell section), how far (area ratio, exit pressure or length) and how the added wall is cooled. The engine is solved as it is today, so Pc, O/F and mass flow do not change. Only what the nozzle does with the gas changes. The answer is thrust and Isp against altitude with and without it, where it pays off, whether the nozzle separates on the stand and when it did not before, what the joint has to carry, what it weighs and how hot it gets.

## What you give it

| You give | How |
|---|---|
| the engine and the fire | a hardware file or config, and any two of Pc, O/F, flows, delivery pressures (as `bsep fire`) |
| the change | `--extend eps=25` (or `pe_bar=0.3`, or `length_mm=90`), `--cut eps=6`, `--swap eps=6,divergent=cone,alpha_deg=15` |
| shape of an extension | `shape=conical` (default, tangent to the exit angle, or `alpha_deg=`), `parabola` (the existing Rao parabola continued), `bell` (new section from the exit angle to `theta_e_deg=`) |
| how it is cooled | `cooling=radiation` (`emissivity=`, needed unless the material has a held value), `heat_sink` (needs `thickness_mm=` and `burn=`), `regen` (the frozen jacket continued) |
| wall | `material=` one of `IN718`, `CuCrZr`, `C103`, `Ti6Al4V`, `Graphite_ATJS`, `CarbonCarbon`, and `thickness_mm=` for mass, heat sink and the structural checks |
| structural checks | `--checks fs_strength=1.25,fs_buckling=1.5,exit_ring=yes` and `--joint n_bolts=12,bolt_circle_mm=85,...` (see [Structural checks](#structural-checks)) |

Materials are only those held in the repo with a source. The four extension materials, their spans and their gaps are in [Nozzle extension wall materials](../sources/materials-extension.md). CuCrZr uses a flagged proxy for c_p. Steel and L-605 are not offered.

Emissivity is held for bare C-103 (0.28 to 0.40) and uncoated carbon-carbon (0.76), and is used when you leave it out. For the other materials you give it. Reference values: 0.70 for silicide-coated C-103 (Materion), 0.85 for a coated wall, "typical" (Gross, NASA CR-160874 p15, and Hart, CR-167714 p108), and 0.86 for a ZrC coating (NASA SP-8124 PDF p39).

## What comes out

- Thrust and Isp against altitude for the existing nozzle, the extension and a full new nozzle of the same area ratio; sea-level penalty; the altitude above which the extension wins (and the ambient pressure at which thrust is equal).
- Separation at sea level and while throttling: pe/p_sep, where the flow detaches, the lowest Pc that flows full, the steady side load and the peak while Pc ramps up.
- Joint (the old exit): wall pressure, Mach number, gas static and adiabatic-wall temperature, heat flux and wall temperature on each side, the wall-pressure step if the angle changes.
- Added divergence loss, boundary-layer loss and kinetic loss, in Isp seconds.
- Mass from thickness, density and wall area; axial force through the joint at vacuum and sea level; hoop stress at the joint; bending moment and stress from the side load.
- Wall temperature along the extension (radiation balance), or temperature against burn time and the time to the limit (heat sink), or the whole jacket's coolant outlet, jacket dP and wall temperature (regen).
- Optional: the 2-D Euler solver on both contours (`--euler`, about 20 s).

## Which contours are poor, and what is flagged

Extending a finished bell is not designing a longer bell from the throat. The flow at the old exit is already shaped by the old wall, so waves that a throat-designed bell would cancel are not cancelled. SP-8120 sec 2.1.2.1.4 (p19) says the extension is contoured from the exit-plane flow, and that above area ratio 15 a straight-wall extension performs nearly as well as an optimised one. That is why the default is a tangent cone.

| Contour | Why it is poor | Flag |
|---|---|---|
| cone steeper than the exit angle | convex kink: expansion fan, wall pressure falls at the lip, larger divergence loss | `SLOPE MISMATCH`, `CONVEX KINK`, pressure step |
| cone or bell flatter than the exit angle at the joint | concave turn: compression waves, a shock in a real flow, thick boundary layer, early separation | `SLOPE MISMATCH`, `RE-COMPRESSION RISK` |
| bell that keeps flattening | continued turning toward the axis, compression not cancelled | "wall angle keeps falling" |
| continuing the existing parabola | its slope reaches zero: TC-A's parabola cannot reach area ratio 15 (limit 12.4, after 48 mm); refused with that message | error with the limit |
| any extension of a shallow exit angle | area grows slowly (TC-A: 10.3 degrees) | "existing exit angle is shallow", area ratio per 100 mm |
| cut-back | wall is cut where it is still steep, exit is no longer the end of the designed bell | `CUT-BACK` |

The wall-pressure step across a joint is the isentropic Prandtl-Meyer turning through the angle difference. It is a textbook relation (the book is not held, so no page is claimed); it is checked against the Euler solver below.

## How the extension is cooled

**Radiation-cooled.** Each station solves h (T_aw - T_w) = sigma eps (1 + f_i)(T_w^4 - T_sink^4), the balance of Gross (CR-160874 p15) and Hart (CR-167714 p108), with h from the engine's Bartz basis at that wall temperature and the adiabatic wall temperature as driving potential. f_i (view factor to the end planes) has no held value, so it defaults to 0. The sink defaults to 0 K as in the source; give `T_sink=300` for a ground stand. No axial conduction, no flange, no gas radiation, no silica deposit (conservative).

**Heat sink.** A thin wall with lumped capacity: rho c delta dT/dt = h (T_aw - T). c_p and density are the held tables of the wall material. The result is the temperature against burn time at each station and the time at which the material's limit is reached (1255 K for IN718, 1033 K caution). The Biot number is reported with the held conductivity. Above 0.1 the gas-side face is hotter than the lumped temperature.

**Regen.** The frozen jacket is continued over the extension: same flows, injector and channel dimensions (held at their old exit values), coolant entering at the new exit. The engine march is re-run on the whole jacket, so coolant outlet temperature, jacket dP and wall temperature of the whole engine are reported. This is a new jacket section, not something already built.

Film dump is out of scope.

## Structural checks

These run when a wall thickness is given. Each check has a margin, limit / (factor x value) - 1, and reads Pass, Fail or NOT CHECKED. NOT CHECKED means that an input is missing, a load could not be worked out, or the wall is outside the held material data. With no flange given, the joint itself reads NOT CHECKED. The factors on strength, buckling and joint are inputs and default to 1. No standard's factor is assumed.

**Status: UNVALIDATED.** No buckling, flange or seal test of an extension is held. The formulas are checked by hand and against independent derivations.

Three load cases are used.

| Case | Wall pressure | Ambient | Side load |
|---|---|---|---|
| vacuum | 1-D, full flow | 0 | none |
| ambient | 1-D up to separation, ambient after it | set value | steady |
| start-up | the separation pressure up to the peak side-load station | set value | peak |

**Force direction.** Gas pressure on a diverging wall pushes the extension forward, onto the engine. The joint is then in compression. When ambient pressure is above the wall pressure the force is aft and the bolts carry it. The axial force in the results is positive forward.

**Wall.** Hoop stress (p_w - p_a) r / (t cos a). Meridional stress (-F +- 2 M / r) / (2 pi r t cos a), with F and M the force and moment aft of the station. Metals use von Mises against yield at the wall temperature. Graphite and carbon-carbon use the largest tension and compression against their ultimate strengths.

**Buckling.** NASA SP-8019 for a truncated cone of half-angle a, thickness t and radii r1 and r2:

| Load | Critical value | Factor |
|---|---|---|
| axial | 0.33 x 2 pi E t^2 cos^2 a / sqrt(3 (1 - nu^2)) | eqs 1 and 2, 10 to 75 degrees |
| bending | 0.41 x pi r1 E t^2 cos^2 a / sqrt(3 (1 - nu^2)) | eqs 5 and 6, 10 to 60 degrees |
| external pressure | 0.75 x 0.92 E / ((L / rho)(rho / t)^2.5) | eqs 7 and 8, L the slant length, rho the mean radius of curvature |

The check adds the three load ratios. SP-8019 gives this straight line for axial load with bending (eq 17) and for axial load with pressure (eq 19). Using it for all three together is an extension made here. Below 10 degrees the axial and bending factors are those of the equivalent cylinder (SP-8007 eqs 45 and 47, with data for r/t up to 1500).

The pressure formula needs both ends held round. Tick the exit ring only when a stiffening ring is fitted. Without it the oval collapse of a long tube is used (SP-8007 eq 19), which is a lower bound for any length. The modulus is taken at the hottest station. Plasticity is not included, so read this check with the wall strength.

**Flange.** Bolt load F/n + 4 M/(n D) on a rigid flange, where F includes the wall pressure acting on the face inside the seal. The preload changes with temperature by E_b (e_flange - e_bolt), with free thermal strains and a rigid joint. The checks are the bolt stress against its proof strength, the clamp stress left against the external load plus the gasket load, and the hoop bending stress of a loose ring flange, Y M / (h^2 B), with the factor Y of ASME VIII-1 Appendix 2. Without a preload none of the three is checked, since the outside load is a small part of the bolt stress. Without a seal load the separation is not checked. Give 0 for a seal that needs none.

**Seal.** The seal temperature against the limit you give. The seating load is part of the separation check. Leakage is not calculated.

| Quantity | Independent check | Test (`tests/test_extension_structure.py`) |
|---|---|---|
| cone buckling | hand values for a 20 degree cone | `test_cone_buckling_hand_calculation` |
| small angle | the classical cylinder load 2 pi E t^2 / sqrt(3 (1 - nu^2)) | `test_shallow_cone_uses_the_equivalent_cylinder` |
| no exit ring | long tube, E / (4 (1 - nu^2)) (t/r)^3 | `test_buckling_without_a_ring_is_the_long_tube_value` |
| force and its direction | p pi (r2^2 - r1^2) | `test_wall_force_sign_and_balance_on_a_cone` |
| flange factor Y | annular plate theory, both edges free, within 0.2 percent at K = 1.2, 1.5 and 2 | `test_flange_factor_from_plate_theory` |
| bolt load | sum over the bolts, M y / sum(y^2) | `test_bolt_tension_matches_the_bolt_by_bolt_sum` |
| preload change | strains of the two tables by hand | `test_joint_thermal_preload_and_separation` |
| whole chain | vacuum joint force equals the thrust-coefficient integral, wall heat balance closes | `test_extension_of_the_demo_engine_end_to_end` |

Not included: thermal stress at the joint, conduction into the flange, creep, oxidation, vibration, vehicle acceleration, and the bending of the shell where it meets the flange.

## Worked example (a): TC-A with a conical extension to 15, 25 and 40

TC-A at O/F 1.5, c* efficiency 0.94, a tangent cone (10.3 degrees), IN718 shell 1.5 mm (an illustrative thickness, not a design value). The engine side is unchanged by the extension. At 40 bar the jacket reaches saturation without a back-pressure element, so the jacket outlet was held at 70 bar abs for that row.

| 60 bar | existing | to 15 | to 25 | to 40 |
|---|---|---|---|---|
| added length, mm / shell mass, kg | 0 | 39 / 0.09 | 90 / 0.23 | 150 / 0.45 |
| sea-level thrust, N | 1947 | 1884 (-3.2 %) | 1797 (-7.7 %) | 1766 (-9.3 %) |
| sea-level Isp, s | 253.1 | 244.9 | 233.6 | 229.6 |
| pe / p_sep at sea level (separated below 1) | 2.60 | 1.33 | 0.68 separated | 0.37 separated |
| Isp gain at 10 / 20 km / vacuum, s | - | +4.0 / +7.5 / +8.4 | +3.8 / +13.0 / +15.4 | -1.7 / +16.2 / +20.9 |
| extension pays above | - | 5.4 km | 8.1 km | 10.5 km |
| lowest Pc that flows full at sea level, bar | 25.8 | 46.6 | 84.8 | 146 |
| side load, steady / start-up peak, N (UNVALIDATED) | none / 9 | none / 16 | 21 / 21 | 21 / 21 |
| axial force through the joint, vacuum / sea level, N | - | 74 / -54 | 137 / -103 | 187 / -103 |

Sea-level thrust and pe/p_sep at the other pressures:

| Pc, bar | existing pe/p_sep | to 15 | to 25 | to 40 |
|---|---|---|---|---|
| 50 | 2.12 (1589 N) | 1.08 (-4.7 %) full flow but under the 1.2 margin | 0.55 (-8.5 %) separated | 0.30 (-9.3 %) separated |
| 40 | 1.65 (1230 N) | 0.84 (-5.3 %) separated | 0.43 (-7.9 %) separated | 0.24 (-8.9 %) separated |

What this says: TC-A is already close to the sea-level optimum, so any extension costs thrust on the stand (3 to 9 per cent). Only the extension to 15 flows full, and only above about 47 bar; at 40-50 bar it is at or below the SP-8120 20 per cent margin. Throttling an extended TC-A on the stand separates the flow: area ratio 25 needs 85 bar to flow full, 40 needs 146 bar, beyond what the stand gives. Per SP-8120 sec 2.2.4 (p41), little sea-level testing is done with an extension fitted, and the steady wall temperatures differ from space. Above 6 to 10 km the extension wins: +7.5 s at 20 km for area ratio 15, +16 s for 40, up to +8 / +15 / +21 s in vacuum (3.0, 5.5, 7.5 per cent).

The sea-level shell is also at **external pressure**: at the joint the wall pressure is 0.83 bar against 1.01 bar ambient, so the thin shell is in hoop compression. The buckling check of the next section covers this case.

Cooling of the extension at 60 bar: a radiation-cooled IN718 wall settles at 2006 K at the joint (1916-1966 K at 40-50 bar), far above IN718's 1255 K limit, so IN718 cannot be radiation-cooled here. As a heat sink (1.5 mm, 5 s) the joint wall reaches 1816 K at the end of the fire and passes 1255 K after 2.1 s. A regen-cooled extension to 15 solves: the extension wall peaks at 840 K, the coolant leaves 13 K hotter and the jacket dP rises 0.44 bar.

**Full new nozzle of the same area ratio** (Rao parabola, Lf 85 %, angles from SP-125 Fig 4-14): 75 / 105 / 139 mm long against 92 / 143 / 202 mm for the existing nozzle plus extension (17 / 38 / 63 mm shorter). Isp (vacuum / sea level, model): to 25, extension 293.8 / 233.6 s, new nozzle 294.1 / 233.9 s; the difference is under 0.3 s. The Euler solver puts the new bell 0.2 per cent above the extension in vacuum.

## Worked example (b): swaps on the same chamber (60 bar, O/F 1.5)

The injector CdA, the chamber cylinder and the jacket channels are frozen. These results use the divergence-corrected thrust basis (no boundary-layer or kinetics loss), so the existing nozzle reads 1980 N, 257.3 s.

| Swap | Thrust, N | Isp, s | Flow, kg/s | Fuel / LOx delivery, bar(g) | pe / p_sep |
|---|---|---|---|---|---|
| existing (eps 9.07, parabola) | 1980 | 257.3 | 0.784 | 80.2 / 71.0 | 2.60 |
| 15 degree cone, eps 6 | 1962 | 255.0 | 0.784 | 79.6 / 71.0 | 4.57 |
| 15 degree cone, eps 9.07 | 1965 | 255.5 | 0.784 | 80.3 / 71.0 | 2.60 |
| throat 17.5 mm diameter (was 16.4), parabola eps 9.07 | 2246 | 257.3 | 0.890 | 87.3 / 74.4 | 2.60 |
| cut back to eps 6 (jacket cut with it) | 1955 | 254.1 | 0.784 | 79.3 / 71.0 | 4.57 |

The cone's lower thrust is its divergence loss, (1 + cos 15)/2 = 0.983 against 0.99 (SP-125 Eq 4-8, p90). Cutting to area ratio 6 costs 1.2 per cent at sea level (the exit is then above ambient) and raises the separation margin from 2.6 to 4.6, so the stand can be throttled to about 16 bar before it separates (existing: 26 bar). A larger throat on the same injector raises flow by the area ratio (13.5 %), Pc stays as set, and the injector needs 3.4 to 7.1 bar more delivery pressure for the same Pc: check the stand limit.

## The demo engine in two figures

The public demo engine (`configs/demo_3kN_40bar.yaml`, 40 bar, area ratio 6) with a tangent-cone extension to area ratio 10, 15 and 25. Both figures hold the divergence loss and leave out the boundary-layer and kinetic losses. `python tools/plot_nozzle_extension.py` draws them and prints the numbers.

![Isp gain of an extension against altitude](img/nozzle_extension/isp_gain.png)

At sea level every extension costs Isp: 6, 14 and 19 s. It pays above 4.0, 6.2 and 8.8 km. At 40 km the gain is 9.5, 15.9 and 22.9 s. Below the bend in the curves for 15 and 25 the flow in the extension has separated, and the thrust there is the Kalt-Badal estimate (**UNVALIDATED**).

![Separation margin on the stand against chamber pressure](img/nozzle_extension/separation_margin.png)

Exit wall pressure over the Schmucker separation pressure, at sea level. Below 1 the nozzle separates. The existing nozzle flows full above 16.8 bar. The extensions need 30.8, 49.4 and about 89 bar, so at 40 bar only the one to area ratio 10 can be fired on the stand without separation. The line of the existing nozzle ends where its exit pressure reaches ambient, above which it cannot separate.

## Does it agree with the 2-D Euler solver?

Euler solutions of the existing and the extended contour with the engine's own gas (perfect gas, frozen chamber gamma 1.21, T0 = Tc eta^2), at area ratio 25.

| | Euler | model | ideal 1-D |
|---|---|---|---|
| vacuum Isp gain of the tangent cone to 25 | +6.37 % | +6.23 % | +6.30 % |
| lambda of the existing nozzle | 0.9899 | 0.990 (SP-125 node) | |
| lambda of the extended nozzle | 0.9905 | 0.990 | |
| sea-level thrust, flow forced attached, N | 1768 | 1773 | |

A convex kink (cone at 18 degrees to area ratio 15, 7.7 degrees steeper than the exit): vacuum gain Euler +2.73 %, model +1.74 %. The model's exit-angle estimate of lambda is conservative by about 1 point there (it takes 0.974, Euler gives 0.984). Wall pressure across the joint: Euler 0.437, Prandtl-Meyer times the 1-D gradient 0.494 (13 % apart; the 1-D wall pressure is known to be biased). A shallow bell (5 degrees exit angle): Euler +4.23 %, model +3.96 %.

## Hand checks (all in `tests/test_extension.py`)

| Quantity | Hand calculation | Test |
|---|---|---|
| exit pressure | SP-125 Eq 1-20 (p7) gives eps from pe/pc at the equivalent gamma | `test_exit_pressure_from_isentropic_relations` |
| thrust coefficient | perfect-gas closed form, SP-125 Eqs 1-18 to 1-20 | `test_thrust_coefficient_from_isentropic_relations` |
| thrust gain | d(mdot u + pA) = p dA, so CF(eps2) - CF(eps1) = integral (p/pc - pa/pc) d eps | `test_thrust_gain_equals_wall_pressure_integral` |
| thrust of the extended nozzle | F = mdot c* [lambda (dCF_vac - d(pe eps)/pc) + d(pe eps)/pc - (pa/pc) d eps] | `test_extension_thrust_changes_by_the_hand_formula` |
| zero extension | equals `predict_fire` to round-off, fast and delivered | `test_zero_extension_*` |
| equal-thrust altitude | the ambient pressure equals the mean wall pressure over the added area | `test_sea_level_penalty_crossover_and_vacuum_gain` |
| joint axial force | integral of p dA over the extension = A_t pc (CF(eps2) - CF(eps1)) | `test_joint_axial_force_is_a_t_pc_times_the_cf_difference` |
| radiation balance | pick T, derive h, the solver returns T | `test_radiation_balance_hand` |
| heat-sink rise | T = T_aw - (T_aw - T0) exp(-h t / rho c delta); early rise q t / rho c delta | `test_heat_sink_temperature_rise_hand` |
| mass | rho t pi (r1 + r2) slant | `test_extension_mass_is_density_thickness_cone_area` |
| hoop stress, bending | (p_w - p_a) r / t; M = F x arm, sigma = M / (pi r^2 t) | `test_evaluate_extension_contract`, `test_side_load_inside_extension_gives_a_bending_moment` |
| parabola limit | t* = (qy - yn)/(2 qy - yn - ye) on the Bezier through N, Q, E | `test_parabola_continuation_limit_is_the_parabola_hand` |
| swap throat | mdot = Pc A_t / (eta c*) scales with A_t | `test_swap_throat_changes_flows_by_area_ratio` |
| cone lambda | (1 + cos alpha)/2 | `test_swap_divergent_part_only_keeps_what_is_frozen` |
| Euler | thrust and joint wall pressure | `test_euler_thrust_and_joint_wall_pressure` |

## Family view and a trajectory

`bsep extension HW --pc ... --of 1.5 --eta 0.94 --option existing=existing --option ext15=extend:eps=15 --option cone6=swap:eps=6,divergent=cone,alpha_deg=15 --pcs 50,60 [--flight flight.yaml]` compares nozzles on one chamber over altitude and chamber pressure and names the best option at each point (highest Isp, and highest thrust in the JSON). With a flight config, it gives each option's burn-averaged Isp along that trajectory, and the bound if the best nozzle could be used at every instant. The trajectory is the one given: it is not re-flown with each nozzle's thrust. For flight, `flight_engine_inputs` gives thrust and exit area, and says when the sea-level thrust is separated and the flight code's linear back-pressure correction does not apply.

## Optimiser

`@extension.eps`, `@extension.length`, `@extension.alpha_deg`, `@extension.theta_e_deg` and `@extension.length_fraction` are macro variables (`optimise/macros.py`; `shape` is a fixed macro parameter). The macro keeps the config's own throat (thrust-sized at its area ratio), replaces the nozzle by the extended contour with its divergence efficiency given (`chamber.lambda_div`), and freezes the channels by position. The design's thrust, Isp and separation then follow the extension.

## Leftover hardware inputs

- **DXF contour import.** `read_contour_file` / `freeze(contour_csv=file.dxf)` / `NozzleSwap(contour_file=...)` read an ASCII DXF: LINE, LWPOLYLINE (with bulge arcs), POLYLINE, ARC, SPLINE (non-rational, from knots and control points; fit points alone are joined by chords). Unsupported entities (CIRCLE, ELLIPSE, ...), binary DXF, a missing unit, a closed outline, a gap between pieces, a vertical run inside the profile each raise an error that says which. A profile on both sides of the axis is reduced to the upper half; the axis line and the injector-face line are dropped. The repo's own `bsep export` DXF round-trips.
- **As-built wall thickness, channel width and height, Ra.** `as_built.channel_width`, `channel_height`, `wall_thickness`, `roughness_ra`: one value, or `[(x m from the throat, value m), ...]` per station. They replace the design values in every jacket march, cold-flow table and prediction, and each prediction says so in its flags. A per-station Ra is averaged (the march takes one), and said so.
- **Predicted time traces in the test plan.** `plan_fires(..., traces=True)` / `bsep plan --traces` adds, for each fire at the as-published heat load, Pc, the two flows, thrust, jacket outlet pressure, hot-wall and coolant-side wall maxima and coolant outlet temperature against time, in `<out>_traces.csv` and as small charts in the HTML. Thrust is steady thrust x Pc(t)/Pc. Start-up transient model: UNVALIDATED against measured start-up temperatures.
- **Regulated-tank pressurisation.** `tank_regulated(hw, setting, side=, p_set=, v_tank=, v_liquid0=, ...)`. A regulator holds the tank at p_set, so flow, Pc and O/F are steady; pressurant used is p dV / (R T / M) (ideal gas, isothermal ullage, N2 by default). With a bottle (`v_bottle`, `p_bottle0`, `regulator_margin`) the tank pressure falls once the bottle reaches the regulator's minimum inlet. Ullage cooling, droop and lock-up are not modelled.
- **One IPA table.** `ipa_table=True` (the optimiser, the design studies) and the test-day code now use `IPATableWide` (10-150 bar, 280-600 K), which reproduces the old optimiser table node for node over its 50-150 bar range (tested). `heat.regen.IPATableCoolant` is kept only for the live server's own comparison.

## Limits and what is missing

- Separation uses the 1-D wall pressure (biased low for bells) and the Schmucker criterion (held-out error 23-26 %). Separated thrust is Kalt-Badal (cones only) with the full-flow loss decrement scaled by the attached momentum thrust, an assumption for continuity at the onset.
- The divergence loss of a modified nozzle is an exit-angle estimate (SP-125 Eq 4-8 as a difference), conservative against Euler by 0.1 to 1 point. Euler is inviscid and perfect-gas: no separation, no kinetics.
- The wall temperature of an extension uses the engine's Bartz basis; the CFD ratio table ends at x/r_t = 1.3 and its end value is held. No axial conduction, flange heat path, gas radiation or silica deposit.
- Mass is for the shell only, without flange, bolts, seal or ring. The structural checks list what they leave out in their own section. The side-load bending uses the unvalidated side-load model at K_g = 1.
- A swapped throat copies the jacket channels by position: a real throat insert would be built with its own.
- Not available: L-605 and steel (no cited property table held), an emissivity of oxidised IN718, titanium or graphite, f_i, seal leakage, transient conduction through the wall thickness, a measured extension case to compare with.

## Sources

NASA SP-8120 (nozzles) sec 2.1.2.1.4 p19, sec 2.2.4 p40-41, sec 3.2.4 p77; Huzel & Huang SP-125 Eqs 1-18 to 1-20 (p7), 4-7 and 4-8 (p89-90), Figs 4-12 and 4-14 (p90-91); Gross, NASA CR-160874, p15; Hart, NASA CR-167714, p108; NASA SP-8124 PDF p39; Kalt and Badal 1965; Schmucker, NASA TM-77395; Bartz 1955 and 1957; Powell, NASA TM 33-548; Agazhanov et al. 2019 (IN718 c_p and density); Seide and Weingarten, NASA SP-8019 (1968), secs 4.2.1 to 4.2.5; NASA SP-8007 (1968); material sources in [Nozzle extension wall materials](../sources/materials-extension.md). The models underneath are described in [test day](test-day.md), [nozzle separation](nozzle-separation.md), [nozzle losses](nozzle-losses.md) and [fast CFD](fast-cfd.md).
