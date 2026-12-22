# Regenerative cooling: geometry, wall and coolant march

!!! note "IN718 conductivity, 2026-12-17"
    The wall-material section describes the Sweet et al. fit, valid 25 to 720 degrees C. In the engine chain the default liner now **holds the end value** above 993 K and counts the extrapolated calls (`materials/liner.py`); earlier runs extrapolated the quadratic, which read 10 to 25 % high, so earlier wall temperatures were 7 to 35 K too low. The TC-A design uses `IN718_wrought_Haynes`, measured to 1273 K. The demonstration table below (5 kN, LOx-cooled) was run before this change and states that it extrapolated above 993 K.

**Code:**
- `bsep_sim/geometry/contour.py`: chamber and nozzle contour.
- `bsep_sim/materials/in718.py`: wall conductivity (default liner).
- `bsep_sim/materials/liner.py`: other liner conditions, used for validation against other teams' engines.
- `bsep_sim/heat/regen.py`: the march, plus adapters for the gas side, the coolant states and the correlations.

**Tests:**
- `tests/test_geometry_contour.py`
- `tests/test_materials_in718.py`
- `tests/test_heat_regen.py`


**Status:**
- The numerical method is VERIFIED against closed-form limits.
- The integrated model has no held-out validation yet. The E4 AEL case is not scorable yet (see below).
- Every component inherits its own status: gas side, [heat-gas-side](heat-gas-side.md); O2 coolant, [heat-coolant-oxygen](heat-coolant-oxygen.md); IPA transport, [props-ipa-transport](props-ipa-transport.md).

## Contour

The contour is pure geometry built from explicit inputs (Huzel & Huang, SP-125, printed pp. 89-91):
- cylinder;
- chamber-to-cone arc;
- convergent cone;
- throat arcs R1 and R2;
- divergent: a cone (length by Eq. 4-7), the Rao parabolic approximation (Fig. 4-13), or a truncated ideal contour by the method of characteristics ([bell contour by MOC](nozzle-moc.md)).

**Parabolic bell.**
- The parabola is the quadratic Bézier through N and E with end slopes tan θ_n and tan θ_e. A parabola is uniquely fixed by those four conditions.
- Its length is L_f times Eq. 4-7 evaluated at 15°, with the same R_t, R2 and ε (the SP-125 definition of fractional length).
- θ_n and θ_e are inputs. Fig. 4-14 gives them only for ε ≥ 5 (`data/extracted/nozzle/19710019929_Fig4-14_parabola_wall_angles.csv`, figure-digitised, ±0.7°).
- `l_cyl_for_lstar` sizes the cylinder for a target L*.

**Verification:**
- Eq. 4-7 length and exit radius are exact.
- The wall angle is continuous at every junction (to < 1° at n = 200 points per segment).
- The parabola exit angle matches θ_e to 0.1°.
- The chamber volume of a sharp-cornered cylinder plus frustum matches the analytic value to 1e-6.
- The L* round trip holds to 1e-4.

## Wall material: IN718

Sweet, Roth & Moss, *Int. J. Thermophys.* 8 (1987) 593, Eq. 1 (image-checked):

k = 11.45 + 1.156×10⁻² T + 7.72×10⁻⁶ T² W/(m K), with T in °C.

- **Condition.** Aged wrought material: solution treated at 1065 °C, then aged in situ at 620 °C and 720 °C. Data span 25-720 °C.
- **Sign check.** The scan's text layer prints the T² sign as minus. The page image and the stated 25 °C value (11.74 W/m K) both require plus.
- **Source-stated variation.**
  - Repeatability: COV 0.8 %.
  - Thermal history moves k by up to 10 %: 10.59 (solution treated) against 11.74 W/m K (aged) at 25 °C.
  - The paper recommends against using IN718 as a reference material for that reason.
- **LPBF condition is not covered.** As-built, stress-relieved, HIP and aged LPBF IN718 are all UNVALIDATED (structures MISSING item 2).

## Other liner conditions (validation only)

`EngineConfig.liner` names one conductivity CONDITION from `bsep_sim.materials.liner`. Conditions are never blended. The data are in `data/extracted/materials/`; sources and caveats are in [materials-liners](../sources/materials-liners.md).
- **Interpolation:** k is linear in T between table points.
- **Outside the table:** the end value is held, and the screen flags every station where T_wg or T_wc lies outside the table.
  - Conditions measured at room temperature only (LPBF CuCrZr; stress-relieved AlSi10Mg) therefore give a constant k and are always flagged.
- **Structures:** allowables exist for IN718 only (`IN718` and `IN718_wrought_Haynes`). For any other liner the structures check is skipped with a flag.

| Liner key | Condition, source | Data span (K) |
|---|---|---|
| IN718 (default) | wrought aged, Sweet et al. 1987 | 298-993 |
| IN718_wrought_Haynes | wrought, Haynes H-3055D p.3 metric column, vendor typical, heat treatment not stated; within −4.8 to +1.8 % of Sweet at 25-700 C | 298-1273 |
| AlSi10Mg_LPBF_asbuilt_0deg / _90deg | LPBF as-built, Kim 2021 | 298-473 |
| AlSi10Mg_LPBF_annealed500C | after a 500 °C cycle, Yang 2018 | 223-773 |
| AlSi10Mg_LPBF_stressrelief270C_RT | 270 °C 2 h, Van Cauwenbergh 2021 (Wiedemann-Franz) | RT only |
| CuCrZr_LPBF_asbuilt_RT / _solution_aged_RT / _direct_aged_RT | LPBF, by heat treatment | RT only |
| CuCrZr_wrought_SAA | wrought ITER grade (secondary) | 293-623 |
| GRCop42_LPBF_HIP | Chen 2023 eq. 3 | 298-973 |
| GRCop84_wrought | Ellis 2000 eq. 15 | 296-1173 |
| OFHC_wrought | NASA/TM-2005-213566 Fig. 10 | 200-775 |

**Coolants.** `WATER` (IAPWS-95 through CoolProp) and `ETHANOL` (CoolProp reference EOS) use Dittus-Boelter.
- `WATER` needs an explicit `mdot` and `p_in`.
- A two-phase bulk state raises an error.
- Wall superheat above saturation is flagged, but boiling and CHF are not modelled for these fluids.

## March

Each station solves the wall heat balance, in W per metre per channel. Gas side and coolant side are pluggable callables.

| Path | Relation |
|---|---|
| Gas | Q' = q(T_wg) · 2πr/n |
| Liner | Q' = 2π k (T_wg − T_wc) / (n ln((r+t)/r)), exact 1-D radial conduction, k at the mean wall temperature |
| Coolant | Q' = h_c (T_wc − T_b)(w + 2ηh) |

- **Fin efficiency.** η = tanh(mL)/(mL), with m = √(2h_c/(k b)) and L = h. This is the closed-form 1-D fin with an adiabatic tip at the closeout.
- **Root finding.** T_wg is found by Brent's method between T_b and T_drive.
- **Coolant energy.** dH = Q' ds/ṁ_ch, integrated by Heun predictor-corrector. The corrector is iterated to 1e-8, and the step is halved recursively (up to 2⁸ parts) if the corrector does not converge.
- **Momentum.** dp = −(f/D_h)(G²/2ρ) ds − G² d(1/ρ). Darcy f comes from Colebrook (GFSSP v6 Eq. 23) at the given equivalent roughness.
- **Infeasible designs are reported.**
  - If the coolant reaches a two-phase state, the run stops with an error.
  - If the momentum balance has no root at the finest sub-step (pressure collapse or choking), the run stops with an error naming the local p, T, ρ and u.

<a id="smooth-channels"></a>

**Channel roughness and the pressure drop.** Roughness Ra becomes friction through ks/D_h = 18 Ra/D_h − 0.05 (Stimpson et al. 2016, Eq. 9). Below Ra/D_h = 0.0028 this gives a perfectly smooth wall. Compared with water flow measured in 45 printed channels of 2.5 to 3 mm (P. R. Gradl, dissertation, TU Delft and NASA MSFC, 2025, [NTRS 20250001477](https://ntrs.nasa.gov/citations/20250001477), Tables 7.5 and 7.6, Fig 12.3), the pressure drop reads low or high depending on which roughness is entered:

| Roughness entered (`cooling.ra_kind`) | Channels | Pressure drop, predicted over measured |
|---|---|---|
| Sa over the surface, no filter (`areal`) | 45 | from 0.96 to 2.62, medians 1.43 as built to 2.07 polished |
| Sa over the surface, 0.8 mm filter (`areal_filtered`) | 45 | from 0.70 to 1.50, 1.14 in the median as built, 6 channels below 0.8 |
| the same, Sa/D_h below 0.0044 | 25 | median 0.91, from 0.70 to 1.47 |
| Ra along a line, 0.8 mm filter (`line`), Ra/D_h below 0.0044 | 26 | median 0.75, from 0.57 to 0.99 |
| the same, above 0.0044 | 19 | median 1.01, from 0.77 to 1.19 |
| none, a smooth wall | 45 | median 0.45, from 0.22 to 0.99, 0.26 in the median as built |

- **Which one the model takes is open.** Stimpson fitted Eq. 9 to a roughness of the surface from an optical profilometer, with the waviness removed and no cut-off given. That lies between the two areal values, so the drop can read low or high: from 0.70 for the lowest channel with the filter to 2.07 in the median of the polished ones without it. Ra along a line is 1.5 to 4.2 times smaller than the unfiltered Sa on these channels, and with it the drop reads lower still.
- **The flag.** A circuit with a station below Ra/D_h = 0.0044 gets the flag "JACKET PRESSURE DROP CAN READ LOW OR HIGH", with its own pressure drop and what it would be at the median and at the lowest ratio of its kind of roughness. A kind that is not given takes the ratios of the line roughness, the lowest. A line roughness, or no roughness at all, reads "CAN READ LOW". An areal roughness without a filter gets no flag, because no channel was below 0.96. A sand-grain `roughness` in the config does not go through Eq. 9 and gets no flag.
- **`as_built.roughness_kind`** says the same for a measured engine. The march does not depend on either.
- **Where it goes.** The report, the datasheet, the cooling page, studies, sensitivity, throttle map, fire, plan, envelope, cold flow and feed budget. A measured jacket pressure drop in the as-built hardware file replaces the model's, and then the test-day results carry no flag.
- **Spare pressure.** `fuel_jacket_dp_add_median` and `fuel_jacket_dp_add_max` (`ox_…` for a LOX jacket) hold the pressure that the median and the lowest ratio would add. A spare supply pressure smaller than the second is not a clear pass:

| Where | A smaller spare pressure reads |
|---|---|
| Cooling page | Check |
| `bsep fire`, plan, envelope | caution |
| Study, optimiser | within the limits but NOT CHECKED |
| Report | REVIEW |
| Datasheet | NOT A CLEAR PASS |

- **By hand**, LOX/methane example, no roughness set: 17.7 bar at the lowest ratio is 17.7/0.22 = 80.5 bar, 63 bar more. The spare fuel pressure is 6.3 bar. As-built channel AB-57 at 0.095 kg/s: Re = 39,000, Haaland gives f = 0.0219 for a smooth wall against 0.0857 measured on a size of 2.233 mm, so the ratio is 0.0219/2.433 × 2.233/0.0857 = 0.23.
- **What the source does not cover.** The channels were built vertically by powder-fed deposition in NASA HR-1, and the flow was water at Reynolds numbers of 17 000 to 123 000. A machined channel is smooth, and the comparison says nothing about it. No constant of the model is changed. The comparison is on the branch `feat/printed-channel-friction`, and the ratios above were calculated again from its data table.

<a id="coolant-reynolds-number"></a>

**Coolant Reynolds number.** The coolant correlations are for turbulent flow. The march uses them at any Reynolds number, and below their range the coolant side reads NOT CHECKED.

| Correlation | Lowest Reynolds number | Basis |
|---|---|---|
| Dittus-Boelter | 10 000 | tube measurements in NACA Report 1020 (Humble, Lowdermilk and Desmon 1951, [NTRS 19930092075](https://ntrs.nasa.gov/citations/19930092075)) |
| Spencer-Rousar | 180 000 | lowest of the held oxygen tests |

- **Where 10 000 comes from.** Report 1020 measures 0.023 Re^0.8 Pr^0.4, the form used here. Page 349: "For modified Reynolds numbers above about 10,000, the data can be represented very well by equation (14)." Page 350: below about 10 000 the data "cannot be represented by a single line". In its figure 7 the points fall below the line there, so the coefficient there is lower, and the wall hotter, than the correlation gives.
- **What that source does not cover.** Its fluid is air (Prandtl number about 0.7) and its Reynolds number uses the fluid properties at the wall temperature. The march uses the properties at the bulk temperature, with liquids at a higher Prandtl number. No measurement for IPA, ethanol or RP-1 at this limit is held. The 1930 paper of Dittus and Boelter was not read. The [transient model](transient-regen.md) leaves the correlation at the same number.
- The result gives the lowest value, its station and the number of stations below the range: `coolant_Re_min`, `coolant_Re_min_x_mm`, `coolant_not_checked_stations`, `coolant_not_checked_at_hottest`.
- A fire, a plan or an envelope cell with such a station reads unvalidated. A study counts such a design as "within the limits but NOT CHECKED". The report and the datasheet have a row for it that reads NOT CHECKED.
- No number changes. Below 2300 the flow is laminar, and the march can be several times too high in the coefficient. The transient model has the laminar and transition branches.
- The cold inlet of a jacket is where this happens: IPA at 293 K is 4.7 times as viscous as at 350 K. In the public designs with IPA, ethanol or RP-1 the lowest value is 2600 to 5300, over 13 to 28 % of the stations. The hottest point of the wall is above 10 000 in all but one.

**Model-form limits.** These are not uncertainties.
- Conduction is radial only; no circumferential or axial conduction.
- 1-D wall and fin: the hot face reads low where ribs are wide or the coolant coefficient is high. [Wall section](heat-wall-section.md) gives the 2-D value beside it.
- Friction is fully developed.
- No curvature or rib-shadow effect on h_c.
- No radiation; no film cooling.
- Steady state only.

**Verification** (`tests/test_heat_regen.py`):
- **Analytic limit.** With constant properties and constant h_g, h_c and k, the bulk temperature follows T_b = T_d − (T_d − T_in) exp(−UA′ s/(ṁ c_p)), where UA′ is the series conductance of the three paths. The march reproduces it to 1e-4 of the rise.
- **Order of accuracy.** Observed order 2: the error ratio is 4.0 ± 15 % per halving.
- **Energy closure.** Σ Q′ ds n = ṁ (H_out − H_in) to 1e-12.
- **Wall balances** reproduced at a station.
- **Pressure drop.** Incompressible, adiabatic Δp = f (L/D_h) G²/(2ρ) to 1e-6.
- **Colebrook.** Smooth-pipe f at Re 1e5 is 0.0180.
- **Adapters.** The Bartz and Spencer-Rousar adapters equal direct calls.

## Demonstration run (TC-A LOx-cooled; a tool exercise, not a design)

Fixed inputs:
- Thrust 5 kN, O/F 1.6, ε 5, η_c* 1, L* 1.1 m, contraction ratio 4.
- 30° convergence; R1 = 1.5 R_t, R2 = 0.382 R_t.
- 80 % bell with θ_n 23.3° and θ_e 13.4°.
- 60 channels of 1.2 × 2.0 mm, smooth walls.
- LOx inlet at 90 bar and 95 K, counterflow.

Gas side: Bartz with frozen CEA chamber transport. Coolant side: Spencer-Rousar Eq. 7. Wall: IN718 Eq. 1, extrapolated above 993 K.

| Pc bar | Wall mm | q max MW/m² | T_wg max K | T_wc max K | Stations with T_wg > IN718 data | Stations with T_wc > Eq. 7 range (1000 K) |
|---|---|---|---|---|---|---|
| 15 | 0.5 | 7.4 | 1833 | 1756 | 82/120 | 64/120 |
| 20 | 0.5 | 8.6 | 1976 | 1895 | 116/120 | 92/120 |
| 30 | 0.5 | 10.6 | 2166 | 2079 | 118/120 | 117/120 |
| 40 | 0.8 | 12.0 | 2302 | 2154 | 119/120 | 118/120 |

**What the run shows.**
- The wall temperature is set by the coolant side: changing the wall from 0.5 to 0.8 mm moves T_wg by only 4-6 K.
- At G ≈ 8000 kg m⁻² s⁻¹, Eq. 7 lets h_c collapse once the wall-side oxygen becomes gas-like, through its (ρ_b/ρ_w)^−½ term. This is the region-IV impairment the screening flags.
- The predicted wall temperatures lie far outside every component's range, so the numbers are not predictions. The result is that this channel design is infeasible under these models.
- Smaller channels (0.8 × 1.0 and 0.8 × 1.5 mm) raise h_c, but then the coolant pressure falls below the O2 critical pressure at u ≈ 143-193 m/s. The march reports a pressure collapse (choking): the channels cannot pass that flow with that heating.
- A feasible LOx-cooled point therefore needs a coordinated choice of channel area, inlet pressure and heat load. That search belongs to the trade-study layer.

**IPA-cooled counterpart** (`ipa_point()` in the demo; `IPACoolant` adapter).
- **Inputs:** same thrust, O/F and ε; contraction ratio 4; 60 channels of 1.2 × 2.0 mm; 0.5 mm wall; all fuel through the jacket; inlet 80 bar and 293 K; Dittus-Boelter on the coolant side.
- **Results:**

| Pc bar | q max MW/m² | T_wg max K | T_wc max K | T_b in → out K | Δp bar |
|---|---|---|---|---|---|
| 15 | 11.6 | 1246 | 1039 | 293 → 511 | 2.00 |
| 20 | 14.1 | 1369 | 1139 | 293 → 520 | 1.76 |
| 30 | 18.2 | 1549 | 1295 | 293 → 531 | 1.61 |

- **The numbers are not predictions.** Every one of them is outside validated ground:
  - IPA thermal conductivity (ethanol corresponding states) is validated only at 293-323 K and 0.1 MPa; the jacket runs to 530 K. With Chung 1988 the wall temperatures were 26-33 K lower; with Hopp 2019 GC, 5-7 K lower.
  - Viscosity is validated only up to 403 K.
  - The bulk passes 495 K, into Hendricks region IV, where Dittus-Boelter "does not correlate".
  - Wall states exceed the EOS limit of 600 K (about 2250 extrapolated calls).
  - No IPA coking or decomposition limit is held.
- **Not comparable with the LOx run.** The coolant correlations differ (Dittus-Boelter for IPA, Eq. 7 for LOx), so the two runs should not be read against each other.

## E4 AEL hot fires against the march (`tools/e4_regen_case.py`, `data/validation/e4_regen_case.csv`)

**Geometry from CAD** (`tools/extract_e4_cad_channels.py`, `data/extracted/r2s/e4_cad_channels.csv`). The liner and closeout bodies of `Engine 4.0 AEL Assembly.stl` are sliced every 2 mm.

| Item | CAD (as designed) | CDR Table 2/3 |
|---|---|---|
| Channel count | 48 | 48 |
| Hot-wall radial gap to channel floor | 0.78-0.86 mm | wall 0.8 mm |
| Channel height under closeout | 1.99-2.02 mm (ribs are modelled 0.35 mm into the shell) | 2.00 mm |
| Channel width (circumferential, chamber / throat / exit) | 4.11 / 2.10 / 3.24 mm | a = 4.00 / 2.00 / 3.00 mm |
| Rib width (circumferential, chamber / throat) | 3.97 / 1.32 mm | b = 1.00 / 0.90 mm (inconsistent with 48 channels on this diameter) |
| Channel angle | constant lead (dθ/dy = 0.634°/mm): 34.3° to the generatrix in the cylinder, about 16° at the throat, about 21° in the nozzle | "constant 35°" |
| Hot-gas diameter, chamber / throat | 119.5 / 48.13 mm (throat r_curv 20.0 mm, quadratic fit ±6 mm) | 117.8 / 48.10 mm |

- **Injector face.** The y = 0 plane, where the injector body fills the 59.8 mm bore. The A2 coolant thermocouple sits at y = −90 mm (Test Report §4).
- **No film cooling.** Confirmed by CDR §A4.2.2 and Test Report §7. The CDR Table 1 entry and the RPA configuration both carry a 10 % fuel film slot, but that is the design-analysis case, not the hardware.

**Firing inputs** (`E4_hotfire_results.csv`):

| Fire | Pc bar | O/F | Fuel kg/s | η_c\* | Fuel inlet | Delivery p |
|---|---|---|---|---|---|---|
| 3 | 14.31 | 1.59 | 0.831 | 0.699 | 288.7 K | 38.1 bar |
| 4 | 19.81 | 2.24 | 0.901 | 0.730 | 287.9 K | 49.6 bar |

Fires 1-3 ran 2 % PDMS, which left a silica deposit; no new PDMS was added for Fire 4. The deposit is not modelled.

**Models.**
- Gas side: Bartz with frozen CEA chamber transport and the measured total flow.
- Driving temperature T0, two ways:
  - ideal CEA value;
  - T0·η_c\*², the SP-125 p. 102 design practice ("design (Tc)ns = theoretical (Tc)ns × (c\* correction factor)²"). SP-125 states it for a c\* correction of 0.975, so applying it at 0.70 is an extrapolation.
- Coolant: `IPACoolant` with Dittus-Boelter; the helical channels are treated as above.

**Results** (coolant temperature rise from the inlet to A2):

| Fire | T0 treatment | Predicted, steady | Measured, end of burn | Team fit asymptote | Predicted ÷ asymptote |
|---|---|---|---|---|---|
| 3 | ideal (3143 K) | 109.8 K | 12.5 K | 15.5 K | 7.1 |
| 3 | η² (1537 K) | 45.9 K | 12.5 K | 15.5 K | 3.0 |
| 4 | ideal (3351 K) | 122.4 K | 17.3 K | 25.5 K | 4.8 |
| 4 | η² (1784 K) | 57.1 K | 17.3 K | 25.5 K | 2.2 |

**Pressure drop.** The predicted channel Δp is 0.25-0.31 bar. The measured 2.0-2.3 bar is an upper bound, because it includes the AEL line, the fittings and both manifolds; there is no contradiction.

**Transient storage does not explain the gap.**
- The CAD liner is 1.37 kg of IN718 (watertight body, 8190 kg/m³).
- Its time constant against the coolant, ρ c t_eff / h_c,eff, is of order 0.5 s, against an 8.5 s burn.
- Warming the closeout shell by the observed 15-30 K absorbs a few kW over the burn, against the 100-250 kW the steady model puts into the coolant ahead of A2.

**Reading.**
- With either T0 treatment, the steady Bartz-on-core-flow model over-predicts E4's coolant pickup by 2.2-7.1×.
- Causes outside the model:
  - **Fuel-external coaxial swirlers.** The fuel forms the outer sheet of every spray cone, so unburnt fuel reaches the wall, an inadvertent film. This is consistent with η_c\* 0.70 and with LaBotz's mixing-limited, fuel-rich wall.
  - **Laminarisation.** At 14-20 bar the gas side is in the laminarising regime (see [heat-gas-side](heat-gas-side.md)).
  - **The PDMS silica layer.**
  - **A2 may read low.** Insertion depth is unconfirmed (Test Report §12).
- These are listed as published values; none is fitted.
- **What this means.** E4 cannot validate the gas side or the march. It shows that a core-flow Bartz prediction is not usable for an E4-type injector, and it bounds nothing for TC-A with a better injector.
