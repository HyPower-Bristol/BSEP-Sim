---
stage: cooling
---
# Fuel film cooling (SP-8124 entrainment model)

**Code:** `bsep_sim/heat/film.py`. **Tests:** `tests/test_heat_film.py` (21, analytic). **Validation script:** `tools/validate_film_cr171714.py`, writing `data/validation/film_cr171714_residuals.csv` and `data/validation/film_performance_checks.csv`.

**Status: implementation VERIFIED. Held-out validation on LOX/ethanol calorimeter data FAILS to support use as a wall-temperature credit: the model over-predicts the film benefit (EDM injector) or predicts the wrong sign (PAT injector). UNVALIDATED for TC-A (IPA, 30-70 bar). The SP-8124 liquid-film length correlation is outside its published range at TC-A pressures.** No uncertainty band is assigned.

<a id="film-model"></a>

## Model (all equations from NASA SP-8124, Ewen and Evensen 1977, NTRS 19780013268, `ewen1977liquid`; checked against page renders)

- **Gas film, App. A (printed p89-90).** Entrainment ratio W_E/W_c = (W−W_c)/W_c · [2y − y²], y = ψ_r x̄/(r_i − s_i), x̄ = ∫(r_i/r)ψ_m dx; ψ_r = 0.1(u_c/u_e)/[(ρ_c/ρ_e)^0.15 (ρ_c u_c s_i/μ_c)^0.25 f]; f(u_c/u_e) = (u_c/u_e)^1.5 up to 1 (Fig. A-1); effectiveness η(W_E/W_c) from Fig. A-2 (1 below 0.06, 1.32/(1+W_E/W_c) above 1.4, graphical between). Non-reactive T_aw = T_o,e − [η c_p,c (T_o,e − T_c) + (1−Pr^(1/3))(H_o,e − H_e)]/[η c_p,c + (1−η) c_p,e].
- **Liquid film, App. B (p95-98).** L = (1/A) ln(1 + A W_c/V); X_e = δ(ρ_e/g)^0.5 u_e (T_e/T_if)^0.25/σ; A, a from Fig. B-1; V = π D (ρ_e u_e) St B a; B = [H_o,e − H_e(T_if)]/(H_c,sv − H_c); T_if = T_sat(p_v), p_v = p_ch/(1 + MW_c/(B MW_e)), solved by iteration. Downstream: η = 1/[θ(1+W_E/W_c)], (W_E)_L/W_c = 1/(0.6η_L) − 1, η_L = B/(1+B), θ = 0.6 + 0.263 (W_E−(W_E)_L)/W_c ≤ 0.758, W_E/W_c from eq. (3) with ψ_L, T_aw from eq. (5b) with f_v = 1 (the decomposition constant ξ is published for MMH only).
- **Constants used as published, none fitted:** ψ_m = 3-4 at injection falling linearly to 1.75 at the throat then Fig. 17 (p87); δ = 1.0-1.6 (orifice injection), 0.4 for swirl; ψ_L = 0.025-0.06 (rocket data, ψ_m = 1). Fig. B-1 was re-digitised (pixel extraction against the axis ticks, ±0.02 in⁻¹); it differs from the earlier CSV by up to 0.04 in A.
- **Not in the source (stated assumptions):** (ρu)_2D/(ρu)_1D = 1, frozen constant-γ isentropic core; non-reactive T_aw (film vapour does not burn at the wall); H_o,e − H_e(T_if) with frozen c_p; core-property h from the base Bartz model; wall at T_if inside the liquid length.
- **Optional reactive bound** (`react_tc=`): SP-8124 App. A (3) wall-layer mixture ratio MR_w = MR_e(1−η)/(1+η MR_e) with the CEA equilibrium temperature there, scaled by T_0/T(MR_e). Added post hoc, see validation.
- **Stechman** (survey 03 §3.3) is not implemented: only secondary descriptions are held, and it was built for 40-4000 N N2O4/MMH hardware.

**Validity enforced (raises `FilmValidityError`):** δ, ψ_L, ψ_m outside the published ranges; u_c/u_e > 10; area ratio beyond Fig. 17 (28); X_e outside Fig. B-1 (0-20e4) unless `extrapolate_fig_b1=True` (holds A, a at the 20e4 values: UNVALIDATED, gives a longer film, optimistic); vapour partial pressure above the coolant's saturation limit (IPA EOS: 506.9 K, about 46 bar). Flags (not errors): η < 0.02 (below the validated range of the model), u_c/u_e < 0.28 (below Fig. A-1 data).

**IPA at TC-A pressures.** With IPA properties the liquid-film correlation gives X_e = 4e5 at 30 bar and 2.5e6 at 50 bar (low surface tension, dense gas): beyond Fig. B-1 by 2-12x. At 70 bar the IPA vapour partial pressure exceeds the EOS saturation limit, so no liquid film can exist (IPA critical pressure 47.6 bar). Use `state="gas"` (film as a dense supercritical stream, App. A) for TC-A and treat the result as UNVALIDATED. IPA surface tension has no EOS source: Guggenheim-Katayama form anchored to 21.7 mN/m at 293.15 K, a value recalled from handbooks and not checked against a primary.

## Integration

`FilmCooledGas(base, film_fraction, mdot_total, of, *, x_injection, pc, mw_core, cp_e, pr_e, coolant, t_inj, state="liquid"|"gas", ...)` exposes `q(x, T_wg) -> (q, flag)` and `t_drive(x)`; `film_fraction` is the film flow as a fraction of total fuel flow. T_drive = T_drive,base − (T_aw,0 − T_aw,f), h = h_base, so film_fraction = 0 returns the base exactly. `base` must be the core gas at the CORE O/F. No change to `regen.py` is needed. Cautions: inside the liquid length T_drive = T_if (`q` is then small or negative when T_wg > T_if); `regen.march` brackets T_wg in [T_bulk, T_drive], so a film T_drive at or below the coolant bulk temperature (immediately downstream of injection with a cold coolant) raises in `brentq`.

## Validation: CR-171714 (held out, no tuning)

Pre-registered in the script header before the first film comparison. Data: NASA CR-171714 Vol II (`michel1983combustion`), LOX/ethanol, 8.7 in water-cooled calorimeter, film from a 36-orifice ring at the injector rim. **The fuel is ethanol (CoolProp EOS); no IPA proxy is used.** Scored: PAT platelet tests 163, 165-169 (8.7 and ~17 % film, 13-27 bar), film samples at 20.3-20.85 s against the same test's film-off samples at 28.3-30.3 s (same core O/F), stations A-2 to D-3 where the no-film flux ≥ 1.0 Btu/in²-s (n = 41 of 42; R and A-3 are blown-apart head-end circuits with ~0 flux). Quantity: q_film/q_no-film, with Bartz set up exactly as in `heat-gas-side.md` (so its +60 % bias on this data cancels in the ratio). The four published corners (ψ_L 0.025, 0.06 × δ 1.0, 1.6) are all scored; test 168 at δ = 1.6 has X_e = 2.06e5 and is skipped by the range check.

| Dataset | Variant | n | AAD % | Bias % | Range % | Measured ratio | Predicted ratio |
|---|---|---|---|---|---|---|---|
| PAT | ψ_L 0.025, δ 1.0 | 41 | 52.7 | −52.7 | −78 to −32 | 1.06-2.38 | 0.44-0.79 |
| PAT | ψ_L 0.06, δ 1.0 | 41 | 41.6 | −41.6 | −70 to −17 | 1.06-2.38 | 0.60-0.88 |
| PAT | ψ_L 0.06, δ 1.6 | 34 | 40.9 | −40.9 | −68 to −17 | | 0.62-0.88 |
| EDM (post hoc) | ψ_L 0.025, δ 1.0 | 28 | 29.3 | −29.3 | −54 to −14 | 0.81-1.05 | 0.48-0.81 |
| EDM (post hoc) | ψ_L 0.06, δ 1.0 | 28 | 14.9 | −14.1 | −36 to +4 | 0.81-1.05 | 0.64-0.90 |

Deviation = ratio_pred/ratio_meas − 1; the other δ = 1.6 rows differ by under 1 point. The measured ratio lay inside the four-corner prediction range for 0 of 34 PAT points and 4 of 28 EDM points.

**Findings.**

1. **PAT: the film raised the measured flux at every scored station (ratio 1.06-2.38) while every film model variant predicts a reduction (0.44-0.88).** Aerojet attribute this to oxidiser-rich "blowapart" at the PAT wall: the wall layer is oxygen-rich and cold without film, and film fuel burns there (CR-171714 Vol II, PDF pp. 22 and 171-172; source md). A model that mixes film fuel into a homogeneous core cannot represent this. The PAT data are therefore a test of injector behaviour the model does not contain, not of film entrainment. The post-hoc reactive bound (equilibrium wall layer) also gives ≤ 1.0 (0.56-1.01 at ψ_L 0.06).
2. **EDM OFO (tests 156-159, 7.8-14 % film), added after seeing the PAT result and labelled post hoc:** measured ratios 0.81-1.05 (throat circuit D-1: 0.89-1.01, the report notes ethanol film is "ineffective at the throat"). Predicted D-1 ratios 0.77-0.88: the film benefit is over-predicted. With ψ_L = 0.06 the bias is −14 % by ratio (−12 % at D-1, −2 to −3 % at D-2/D-3, −30 % at A-2); ψ_L = 0.025 gives −29 %. **The model is non-conservative for wall temperature at every published constant on this data.**
3. **SP-8124's own statement is borne out.** The flat-plate reference entrainment fraction ψ_r (App. A, s_i = 0.085 in cavity width and Cd = 1 orifice velocity, both unmeasured) is 0.005-0.010 for these tests; the published ψ_L range is 2.5-12.6 times that. The source says rocket mixing was 2-4x faster than the flat-plate model near injection and 1.5-2x at the throat; using ψ_m = 1 (unmodified) is therefore non-conservative, and even the published ψ_L upper bound (0.06) remained non-conservative here.
4. The predicted liquid length is 0.2-0.6 in of an 8.7 in chamber (B = 4.8-5.0, T_if 424-452 K, η_L = 0.83): the result is dominated by the entrainment constant ψ_L, which is empirical.
5. Absolute flux (carries the Bartz bias) for the film rows: PAT bias −21 % to +1 %, AAD 17-24 %; EDM bias −20 % to −3 %, AAD 20-26 %. These are not a separate test of the film model.

Caveats: the station datum (printed axial distance, "unconfirmed") and film injection point (x = 0) are assumptions; the wall temperature of 1000 R is the source's assumption; film-on and film-off samples are 8-10 s apart in the same test (transient warm-up of the calorimeter water not corrected); the EDM fuel injection temperature (300 K) is assumed. Combustion-front effects (Aerojet: coolant burn-off within 3-4 in) are excluded by the non-reactive model.

## Performance cost

`film_performance_penalty(pc, of_core, film_fraction, eps, *, of_film=0.0, basis="fuel", ...)`: parallel stream tubes at common Pc expanding to a common exit pressure, each a CEA run; c* = Σ w_i c*_i, ε = Σ ṁ_i c*_i ε_i(p_e)/Σ ṁ_i c*_i fixes p_e, Isp_vac = Σ w_i Isp_vac,i(p_e). Returned efficiencies are against uniform mixing at the overall O/F. This is the stream-tube approach Aerojet used in CR-171714 (Vol II, "Two Stream Tube Mixing Model") with the film as an explicit stream instead of a fitted mixing efficiency. `of_film = 0` (unmixed fuel) is the upper bound on the loss; a film that mixes and burns lies between that and zero.

IPA/LOx, Pc 50 bar, ε = 8, snelson_skinner_1961 dfH (the three liquid-IPA dfH values are an open conflict, T-1), film O/F 0, overall O/F held at 1.9:

| Film (of fuel) | Core O/F | c* (m/s) | η_c* vs uniform | Isp_vac (s) | η_Isp | ΔIsp_vac vs no-film 1.9 | ΔIsp SL |
|---|---|---|---|---|---|---|---|
| 0 | 1.90 | 1741 | 1.0000 | 310.7 | 1.000 | 0 | 0 |
| 5 % | 2.00 | 1715 | 0.9853 | 307.3 | 0.9889 | −1.1 % | −3.0 s |
| 10 % | 2.11 | 1687 | 0.9692 | 302.9 | 0.9748 | −2.5 % | −7.0 s |
| 15 % | 2.24 | 1657 | 0.9519 | 297.8 | 0.9584 | −4.2 % | −11.6 s |

Sea-level Isp at 101325 Pa ignores separation (p_e = 0.97 bar). At 10 % film (overall O/F 1.9) the c* loss falls from 3.1 % (film O/F 0) to 2.5 % (film O/F 0.3) and 2.2 % (0.6).

Checks (`data/validation/film_performance_checks.csv`; not scored):

- **Masters (TP-2862) zoned injector.** The unmixed two-zone bound gives c* efficiency 96.1-98.4 % (13.8 MPa, O/F 1.8-2.8) against the stated 96.3 % for the zoned injector versus 99.5 % uniform; at 8.3 MPa the bound gives a 2.4-4.0 point loss against the 4.5 % in the summary (summary statement only, not image-checked). The bound is of the measured size.
- **CR-171714 PAT.** The model gives η_c* 94.3-97.2 % for ~17 % film (99.0 % for the low-O/F test 166), but measured c* efficiency and %Isp changed by −0.6 to +0.1 points (test 166: +4.4, +4.7) when film was added. The model over-predicts the penalty here because the no-film baseline already has poor mixing (Aerojet E_m 0.64-0.68) and the film fuel goes to the oxidiser-rich wall layer, improving uniformity. For TC-A with a good injector the unmixed bound is the appropriate conservative number; the measured evidence is that it can be much too high for a poorly mixing baseline.

## Open issues

- Reactive wall-layer treatment (burning film vapour, mixture-property h) is only a bound; a validated wall-layer model for LOx/alcohol is missing.
- No film data above 27 bar; no IPA film data. IPA surface tension anchor unverified. Fig. B-1 A and a are digitised.
- X_e for IPA at 30-70 bar is outside Fig. B-1; liquid film length is not predictable by this source there.
- HOCOOL RCE film cases (19820022536) are model outputs with no temperature profile in the extract and were not used as a cross-check.
- Reviewer step (independent check of the digitised Fig. A-1/A-2/B-1/17 values) outstanding.
