# Transient regen (start-up, firing, shutdown)

!!! warning "TC-A cases on this page are older"
    The TC-A start-up and shutdown results use the 2.3 times less heat case and earlier TC-A configs. IN718 conductivity was corrected after these runs, so older wall temperatures are 7 to 35 K too low.

`bsep_sim/heat/transient.py`, `TransientCircuit`. This is the same circuit physics as the steady march (`heat/regen.py`), made time-dependent and integrated with scipy `solve_ivp` (BDF, block-sparse Jacobian pattern).

## Why it exists

The TC-A liner time constant is about 0.4 s, from ρ c_p t (1/h_g + 1/h_c + t/k) at 0.8 mm IN718. The hot wall therefore reaches its steady value within about 1 s of full chamber pressure. The coolant outlet temperature, the rib/closeout temperature and the instrumented temperatures do not: they are set by the much larger rib and closeout metal mass. Shutdown soak-back is not a steady question at all. The transient model answers three things:
- how long until each quantity is steady;
- whether start-up overshoots the steady hot-wall temperature;
- what the closeout lag does to the liner/closeout mismatch strain;
- what happens to the stagnant coolant after cut-off.

## Model

| Part | Treatment |
|---|---|
| Stations | The march's grid: `n_stations` equally spaced in x over the circuit's range, in flow order. Cell lengths are contour arc length (half segments either side). |
| Liner | `n_liner` cylindrical finite-volume segments per station, one channel sector. Conductance is 2π k(T) / (n ln(r_b/r_a)), with k at the segment mean temperature. Capacity is ρ c_p(T) V. Nodes sit on the hot face, in the interior and on the cold face. |
| Rib | Half the rib metal is lumped into the liner cold-face node. The other half goes into the closeout node. This split is an assumption. |
| Closeout | One node per station holding the closeout shell (thickness `t_closeout`) plus the other half of the rib. It exchanges heat with the coolant only, through h_c (w + h) × path factor (closeout underside plus upper half of the rib sides; assumption). The outer surface is adiabatic. In steady firing this node carries no heat and sits at T_b. |
| Liner to coolant | The march's fin path, h_c (w + 2ηh) × path factor, with η from the straight-fin efficiency at k(T_wc). The steady limit is therefore the march. |
| Coolant | Upwind finite volumes with their liquid hold-up. The energy equation is in temperature form, with enthalpy from the property table. Pressure is quasi-steady: from the outlet pressure p_out(t) upstream by Colebrook friction, 64/Re below Re 2300, and no acceleration term. |
| h_c | Caller's correlation (Dittus-Boelter for TC-A) for Re ≥ `re_turb` (default 10⁴). Gnielinski 1976 for 2300 ≤ Re < `re_turb`, with Darcy f from Colebrook. The larger of that and laminar Nu is used. Below 2300, fully developed laminar Nu_T for rectangular ducts at constant wall temperature (Shah & London 1978, as tabulated in Incropera & DeWitt Table 8.1; not re-read from a held copy). Natural convection in stagnant coolant is not modelled. |
| Boiling | Not modelled. The IPA table (`IPATable`, from `regen.IPACoolant` on a p-T grid) is liquid only. Wherever T_b or T_wc reaches T_sat(p) − 0.5 K, the state is held at saturated liquid and the run is flagged `BOILING`. Results after that flag are not valid. |
| Gas side | `gas_q(x, T_wg, t)` is supplied by the caller. |
| IN718 c_p, ρ | From Agazhanov, Samoshkin & Kozlovskii 2019 (J. Phys.: Conf. Ser. 1382 012175, Table 2; DSC, stated error 2-3 %), via `materials.liner.in718_cp` and `RHO_IN718 = 8170`. The source prints no values at 800-1100 K (transformation region), so c_p is taken linear across that gap without the transformation enthalpy. That span is UNVALIDATED. |

## Verification (tests/test_transient.py)

| Check | Result |
|---|---|
| Flux step on a slab with a pinned cold face against the exact series (Carslaw & Jaeger) at t = 0.02-0.3 s | within 0.5 % |
| Steady limit against `regen.march` on the same 25 stations: cone contour, 40° helix, k(T) | T_wg within 1.2 K and coolant rise within 0.07 K, both independent of `n_liner` (4/8/16). The remainder is the first-order upwind coolant cell (outlet-valued T_b) against the march's Heun step. |
| Steady energy closure, coolant heat against gas heat | 1e-4 (test bound); 2e-10 at 10 s |
| Laminar Nu table | exact at the table points |
| TC-A steady limit (60 bar, 2 kN, 2.3× case, 40 stations, Dittus-Boelter everywhere) | see below |

The TC-A steady limit (`data/verification/tca_transient_steady_check.csv`; constant nominal inputs from 293 K, the same 40 stations as a 40-station march, Dittus-Boelter everywhere):

| Gas-side scale | max abs ΔT_wg | max abs ΔT_wc | Coolant outlet, transient / march |
|---|---|---|---|
| 0.271 (2.3× residual case) | 2.7 K | 3.2 K | 371.98 / 372.03 K |
| 1.0 (as built) | 7.9 K | 9.9 K | 475.54 / 475.20 K |

## Blind check against R2S 2026 fires

The transient march was run blind (nothing tuned) against jacket-outlet temperature rise on the R2S 2026 regen fires held internally, with measured flows, chamber pressure and inlet temperature as inputs and the Bartz flux scaled by (Pc c\*_ss/c\*(O/F))^0.8. Other teams' data are not published, so per-fire values are not given here.

Findings:
- **Amplitude.** The predicted rise is over-predicted by about 1.2-1.9x, never under. That is the same sign and range as the steady blind runs; the transient adds no new bias.
- **Timing.** The predicted outlet rises earlier than the thermocouple in every fire, by a few tenths of a second.
  - The model leaves out the thermocouple's own response, the transport through the injector manifold, and the manifold's metal. All three can only delay the measurement, so the sign is the expected one.
  - The size cannot be attributed without the sensor's time constant, which is not held. **The timing is therefore not validated.** It is only shown not to be contradicted, since the model never rises later than the measurement.
- **Wall superheat.** T_wc above T_sat(p) is flagged for a minority of output times, during start-up and the cut-off pressure drop, while the coolant pressure is still low.

Not covered:
- channel thermocouples, whose axial positions and probe depths are not held;
- post-cut-off soak-back, where the model's bulk boiling flag ends validity. [How much can boil away](#soak-back) is a balance and has not been compared with a test.

<a id="shutdown-window"></a>

## How long the run goes on after cut-off

The coolant that is left in the jacket heats for longer than the wall takes to cool. A run that stops while it still heats says nothing about boiling. So the run goes on until no station can get hotter (`transient.t_after` not set):

- at least 6 s and at most 60 s after cut-off, and at least until the coolant flow has stopped;
- up to there, steps of 0.01 s at most. After it, steps of up to 0.2 s.
- **The rule.** A station whose coolant still heats is settled when the heat left in its liner and rib cannot take the coolant to its boiling point, nor past the highest temperature seen. That is an energy balance: the metal and the coolant come to one temperature, and a colder closeout takes nothing. It is an upper bound, so it can only make the run longer.
- A `t_after` that is set is kept, with the same rule for the verdict.

| Boiling check | When |
|---|---|
| PASS | no boiling, and no station can get hotter |
| FAIL | the coolant reaches saturation, with the time and the place |
| NOT CHECKED | the run ends while the coolant still heats, with its temperature, rate, margin to boiling and the highest temperature it can reach |

`TransientRun.boiling_check` holds the result: `status`, `before_cutoff`, `after_cutoff`, `text`, `t_cutoff_s`, `t_end_s`, `after_cutoff_s`, `settled`, `t_boil_s`, `x_mm`, `T_K`, `T_boil_K`, `rate_K_s`, `margin_K`, `T_most_K`, `p_hold_bar`, `hold`. The server payload of the `transient` task carries it under the same name, `bsep transient` prints it, `bsep shutdown` has it as a column and the report shows it in the check table and beside the results.

**The held outlet pressure is an assumption.** `p_hold` is a floor on the jacket outlet pressure. The result says so, because it needs hardware that is not modelled. A relief valve alone does not do it: the outlet runs above the held pressure during the fire, and after it the jacket drains through the injector.

**Demo engine** (`configs/demo_3kN_40bar.yaml`, cut-off at 5.05 s), start of bulk boiling:

| Fuel lag | 1 atm | 5 bar | 10 bar | 20 bar | 40 bar |
|---|---|---|---|---|---|
| 0 s | 5.10 s | 5.10 s | 5.40 s | 6.50 s | 7.85 s |
| 0.5 s | 6.15 s | 7.60 s | 8.30 s | 9.30 s | 10.80 s |
| 1 s | 7.40 s | 8.80 s | 9.90 s | **11.60 s** | **14.65 s** |
| 2 s | 9.40 s | **13.25 s** | **19.05 s** | none, 437 K | none, 440 K |
| 4 s | none, 399 K | none, 399 K | none, 399 K | none, 399 K | none, 399 K |

The four bold cases boil after the end of a 6 s window, where the check used to read PASS.

**Steps.** With 0.01 s to the end instead of 0.2 s, at 20 bar and 1 or 2 s of lag: the coolant differs by 0.02 K at most, the wall by 0.005 K, and boiling starts at the same time. The longer window adds about 4 s to a run of 14 s.

**Natural convection** in the stagnant coolant is not modelled, and it would raise the heat transfer. With 2, 5 and 20 times the coefficient after the flow has stopped, at 20 bar and 2 s of lag, the highest temperature is 436.8, 436.2 and 433.4 K against 437.0 K, because the closeout takes the heat faster too.

**By hand**, one station at x = 59 mm, 1 s of lag, 20 bar, from 6.20 s (no flow) to 11.55 s: per metre and channel the liner gives 8170 × 6.55 mm² × c × (772 − 729 K) = 1207 J, half the rib 1121 J, and the closeout with the other half takes 437 J. The coolant, 4.80 mm² at 701 kg/m³ and 3596 J/(kg K), rises by 1891 / 12.1 = 156 K. The solver gives 163 K. `bsep handcalc --transient` prints this check for any run.

<a id="soak-back"></a>

## How much of the coolant can boil away

After a station has reached saturation the solver goes on with a liquid that does not exist. `heat/soakback.py` takes over with two balances at the held pressure:

- **Mass.** The heat of the metal above T_sat over the heat of evaporation of the equation of state. The most is all of that heat, the least is that heat less what warms a colder closeout to T_sat.
- **Time.** Not faster than Zuber's peak pool boiling flux on the whole channel perimeter, q_max = (π/24) ρ_g^½ h_fg [σ g (ρ_f − ρ_g)]^¼ ([@lienhard1973extended], NASA CR-2270, Eq 1). It is a result for a horizontal flat plate in a wide pool, UNVALIDATED for a narrow channel. The surface tension is a recalled value (UNVALIDATED), and the flux goes with its fourth root.

Demo engine, no lag, 1 atm: all 17 g of coolant can boil away, a station not sooner than 0.4 s after it starts to boil. With 1 s of lag and 20 bar it is 0.2 to 1.0 g at 3 of 40 stations.

`TransientRun.boil_off` holds the totals and the stations. The server payload, the report and `bsep transient` show it.

**Left out**, because no published value is held or because it needs a two-phase flow model:

- the liquid that the vapour pushes out of the jacket, and the pressure that the vapour builds up in it;
- the superheat that nucleate boiling needs (no constant for 2-propanol on IN718 is held), film boiling and condensation;
- the wall after a station has run dry, heat from the chamber wall outside the station, and heat lost to the surroundings;
- residue and coking of the IPA.

A closed jacket is another case: [trapped liquid](structures-survival.md).

## TC-A start-up and shutdown

!!! warning "These cases ran for a fixed time"
    The tables below were made with a run that stopped 10 s after cut-off. "None within 10 s" says nothing about later. See [the window](#shutdown-window) for the rule that is used now.


**Layout note.** The TC-A numbers in this section and the two shutdown sections below were computed on a 0.80 m L* and contraction 6.17 chamber at gas scale 0.271. This page's tables are not regenerated for other chambers.

A typical closed-loop mass-flow start sequence on the AEL stand is applied to TC-A, scaled to TC-A nominal:
- LOx leads by about 0.5 s;
- Pc rises 10 % → 92 % in about 0.25 s;
- during the first second the fuel flow runs at 0.8-0.96 of nominal while the LOx flow runs at 1.05-1.09, so O/F is 10-30 % above design.

Whether TC-A's start matches this sequence is an assumption. The burn is 4.96 s (Pc above 50 %). Here the steady part is held so that cut-off falls at 5.6 s or at 15 s.

| Quantity | 2.3× case (scale 0.271) | As built (scale 1.0) |
|---|---|---|
| T_wg steady (max) | 1091 K | 1607 K |
| T_wg start-up peak | **1140 K at 0.9 s (+49 K)** | **1719 K at 0.65 s (+112 K)** |
| T_wg within 5 % of steady | 0.50 s | 0.40 s |
| Coolant outlet within 5 % of its rise | 2.2-2.35 s | 1.65 s |
| Closeout lag: max (T_liner,mean − T_closeout), peak / steady | 656 / 597 K (+10 %) | 1133 / 973 K (+16 %) |
| Wall superheat during firing | none | 0.15-0.25 s at start (low coolant p) |
| Bulk boiling after cut-off (cut-off at 5.6 s) | from 7.55 s (1.95 s after cut-off) | from 6.35 s (0.75 s after) |
| T_wc max after cut-off | 632 K | about 1010 K |

The start-up T_wg overshoot comes from the sequence: it is the O/F excursion and the reduced coolant flow while the LOx leads. The coolant pressure p_in reaches 75 bar only by about 0.7 s.

The overshoot and the closeout lag add to the steady stress screen. The mismatch membrane scales with (T_liner − T_closeout), so the peak is about 10-16 % above steady. The hot-face Melan ratio uses the start-up peak T_wg; see the design page.

## TC-A shutdown: fuel lag against soak-back boiling



Setup:
- 2.3× case, a 4.96 s burn (cut-off at Pc < 50 %);
- the gas side follows the assumed cut-off decay;
- the coolant flow is held at nominal for `lag` seconds after Pc falls below 50 %, then follows the assumed flow decay;
- outlet pressure p_out = Pc(t) + Δp_inj (ṁ/ṁ₀)², floored at 1 atm;
- no purge.

| Fuel lag | T_wc when the flow stops | Bulk boiling after cut-off | Wall superheat after cut-off |
|---|---|---|---|
| 0 s | 562 K | from +1.6 s | 10.6 s |
| 0.5 s | 498 K | from +4.1 s | 10.6 s |
| 1 s | 446 K | from +6.7 s | 10.4 s |
| 2 s | 378 K | none within 10 s | 9.4 s |
| 4 s | 319 K | none within 10 s | 1.2 s |

With no lag, the stagnant IPA in the jacket boils within about 1.6 s of cut-off: soak-back takes the cold wall to 632 K against T_sat 355 K at 1 atm.

R2S 2026 channel thermocouples recorded a soak-back of the same kind after shutdown, above IPA's 1 atm boiling point. This is qualitative support only, because the probe depths are not known.

Holding fuel flow for at least 2 s prevents bulk boiling over the 10 s modelled. Later boiling was not checked. Wall superheat remains, which is subcooled nucleate boiling at the wall of a liquid that is otherwise below saturation; 4 s brings that down to about 1 s.

The alternatives, not modelled here, are an N₂ purge that displaces the IPA, or a reduced-flow tail. Either is a sequencing decision for the team, and the AEL stand sequence must allow it.

Boiling after cut-off matters for re-use, for the IPA residue and coking on a hot IN718 wall, and for pressure spikes in a closed jacket. Wall temperatures are not at risk: the hot wall is already falling below 750 K.

## TC-A start-up stress

The station stress screen (`structures/station.py`) is applied to every output time of the 2.3× start-up. It uses the transient's own T_wg, T_wc, T_b, coolant p and closeout temperature, and scales the gas pressure by Pc_n(t).

Results at the worst station (x = −3.5 mm):
- Minimum yield SF: 0.13 at 0.9 s, against 0.25 quasi-steady.
- Hot-face Melan ratio: 1.39 at 0.9 s, against 1.13 quasi-steady.
- The steady 150-station screen gives SF 0.26 and Melan 1.24.

The structural conditions are the design-study set: Haynes plate tensile and expansion, SM-T4 modulus, closeout 1.0 mm (assumed). Each snapshot is treated as the end of a cycle from the uniform start temperature. UNVALIDATED.

## TC-A shutdown: jacket back-pressure

The back-pressure case holds the jacket outlet at p_hold after cut-off, as an outlet valve or check valve would. It traps the IPA under pressure. There is no fuel lag and flow decays as measured. The IPA saturation temperature is 355 K at 1 atm, 429 K at 10 bar, 461 K at 20 bar and 498 K at 40 bar; the critical point is 508 K, 47.6 bar.

| p_hold | 2.3× (scale 0.271): bulk boiling after cut-off | As built: bulk boiling after cut-off |
|---|---|---|
| 1 atm | +1.65 s | +0.54 s |
| 5 bar | +5.25 s | +0.54 s |
| 10 bar | none in 10 s | +1.25 s |
| 20 bar | none in 10 s | +2.7 s |
| 40 bar | none in 10 s | +4.6 s |

As built, the stagnant bulk reaches about 520-527 K, above the critical temperature, so no hold below critical pressure prevents boiling on its own. Combining a fuel lag (full flow held after cut-off) with a hold does prevent it:

| As built | Bulk boiling | Wall superheat samples (s) |
|---|---|---|
| 2 s lag + 20 bar | none in 10 s (T_b max 442 K) | 10.5 |
| 4 s lag + 20 bar | none | 2.5 |
| 2 s lag + 40 bar | none | 0.85 |
| 4 s lag + 40 bar | none | 0.85 |

Wall superheat (T_wc above T_sat at the local p) is not bulk boiling: the bulk stays subcooled. It marks nucleate boiling at the wall, which the single-phase model does not represent. UNVALIDATED.
