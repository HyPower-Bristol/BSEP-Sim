# Combustion stability screening: chug and chamber acoustics

**Code:** `bsep_sim/stability/chug.py`, `bsep_sim/stability/acoustics.py`.
**Tests:** `tests/test_stability_chug.py`, `tests/test_stability_acoustics.py`.
**Validation scripts:** `tools/validate_stability_chug.py` (writes `data/validation/stability_chug_screen.csv`), `tools/validate_stability_acoustics.py` (writes `data/validation/stability_acoustic_modes.csv`).

**Status:**
- Chug model algebra: VERIFIED (closed form vs Nyquist, derived gain vs finite difference, unconditional bound).
- Chug stability boundary for LOx/IPA: UNVALIDATED and not predicted. A total combustion lag is now held for LOX/ethanol (Matthews, 21-41 bar, unlike doublet, 0.11-0.25 ms) and the conditional criterion for a shared lag is implemented; nothing is held for LOx/IPA swirl coax or for 60 bar, so TC-A's verdict at ΔP/Pc 0.2 depends on which published lag applies (below).
- Limit row of a fire prediction (`bsep fire`, envelope, plan, app):

  | Gain sum and lag | Row | Overall |
  |---|---|---|
  | At or below 1 | OK, for any lag | may pass |
  | Above 1, stable for a lag of the same propellant and injector type (LOX with neat ethanol, unlike doublets) | OK | may pass |
  | Above 1, stable for a lag of another propellant or injector | UNVALIDATED, with the lag, its propellant and its injector | unvalidated, not a pass |
  | Above 1, unstable for the held lag | FAIL | fail |
  | Above 1, chamber pressure outside 21 to 41 bar | UNVALIDATED | unvalidated, not a pass |
  | No injector flow area | NOT CHECKED | unvalidated, not a pass |

- Acoustic modes: VERIFIED (Bessel roots); predicted frequencies are equilibrium upper estimates and are compared with data below. The E4 3.3 kHz line is not identified.

<a id="chug"></a>

## Chug: Wenzel-Szuch double dead-time model

Source: Wenzel & Szuch, NASA TN D-3080 (1965), NTRS 19650026240, Eqs 22-31. Feed system decoupled; injection rate depends on injector ΔP and chamber pressure only.

0 = 1 + e^{−sσ_m}/(θ_g s + 1) · [A_o e^{−sσ_vo} + B_f e^{−sσ_vf}]

- A_o = a/(ΔP_o/Pc) · [R/(R+1) + ν]
- B_f = b/(ΔP_f/Pc) · [1/(R+1) − ν]
- ν = dln c*/dln R from CEA; a, b = dln ṁ/dln ΔP of each circuit (0.5 for a fixed-area orifice)
- θ_g = c* L*/(R_gas T_c) = L*/(Γ² c*)

**Erratum.** Eq 31 as printed has a minus sign on the c* term of the oxidiser bracket. Eqs 25-30 give plus; the bracket above was derived from them, checked by finite differences of Pc = (c*(R)/A_g)(W_o + W_f) (test `test_derived_bracket_against_finite_difference`), and is the default. `printed_sign=True` gives the printed form. Hulka & Jones 2010 say they corrected Eq 31 without stating how.

**Unconditional stability.** |A_o| + |B_f| < 1 gives stability for any dead times. The c* terms cancel in the sum, so at equal ΔP/Pc = x with a = b = ½ the gain is 1/(2x): x ≥ 0.5 is stable regardless of dead times.

**Single dead time** (σ = σ_m + σ_v, gain K = A_o + B_f): neutral at ωτ + atan(ωθ_g) = π, K_n = √(1 + ω²θ_g²). For K > 1 the stable dead time is τ < τ_crit(K, θ_g). Double-dead-time neutral curves: `neutral_points`. Root counting by Nyquist: `n_unstable_roots`.

**Dead times are not defaulted.** Results are maps in (ΔP/Pc, τ/θ_g) unless a published lag is passed in. Nothing is fitted.

### E4 (measured dP/Pc 1.04-2.28)

Chamber from CAD: L* 0.82 m, A_t 18.2 cm². θ_g 1.2 ms (ideal) to 1.9 ms (at measured η_c*).

| Fire | ΔP_ox/Pc | ΔP_f/Pc | K = A_o + B_f | Observed Pc rms (10-200 Hz) | Peak |
|---|---|---|---|---|---|
| 1 | 1.25 | 1.26 | 0.40 | 0.78 % | 30 Hz |
| 2 | 2.28 | 1.42 | 0.28 | 1.23 % | 20 Hz |
| 3 | 1.04 | 1.52 | 0.43 | 0.75 % | 30 Hz |
| 4 | 1.80 | 1.39 | 0.32 | 1.44 % | 25 Hz |
| design (0.75) | 0.75 | 0.75 | 0.67 | | |

K < 1 on every fire: the model predicts stability for any dead time. This agrees with E4 showing no growth to a limit cycle, but the check is weak because E4 was far too stiff to test the boundary. The 20-30 Hz content (0.7-0.87 coherent with the IPA feed, rising from tank to chamber) is feed-system coupled and outside this model. A combustion chug at 25-55 Hz would need a lag of 8-18 ms, 4-9× θ_g, so it is not a combustion-lag chug.

### TC-A map (Pc 60 bar, O/F 1.9, ε 9, equal dP/Pc, a = b = ½)

| ΔP/Pc | K | τ_crit/θ_g | Neutral frequency, L* 1.0 m (θ_g 1.4 ms) |
|---|---|---|---|
| 0.10 | 5.0 | 0.36 | 548 Hz |
| 0.15 | 3.3 | 0.59 | 356 Hz |
| 0.20 | 2.5 | 0.87 | 256 Hz |
| 0.30 | 1.7 | 1.66 | 149 Hz |
| ≥ 0.50 | ≤ 1 | unconditional | none |

At the 0.15-0.20 reached with TC-A (rule of thumb from SP-8089/Huzel: 10-20 %), stability requires the total combustion dead time to be below 0.6-0.9 of the gas residence time (about 0.8-1.2 ms at L* 1 m). Whether it is cannot be said without LOx/IPA dead times. The mechanism lists in the held rules are SP-8089 (50-250 Hz band, ΔP/Pc 5-20 %) and Hulka 150-250 Hz for a 28-element LOx/LCH4 swirl coax; the model's neutral frequency (212-226 Hz there) is of the same order.

### Conditional criterion with a published total lag (TC-A)

With one lag shared by both circuits (σ_vo = σ_vf, total τ = σ_m + σ_v) Eq 22 reduces exactly to K e^{−sτ}/(θ_g s + 1) with K = A_o + B_f (tested against the double-dead-time Nyquist count). `stable_for_total_lag` and `min_dp_over_pc_equal` implement it; at equal ΔP/Pc and a = ½, K = 1/(2x). TC-A (60 bar, O/F 1.5, L* 0.8 m): θ_g = 1.12 ms ideal, 1.20 ms with η_c* 0.94; τ_crit = 0.97-1.03 ms at x = 0.2, 1.9-2.0 ms at 0.3.

Published lags (sources: [SP-194 note](../sources/injector/19720026079.md), [Fastrac](../sources/injector/20020050537.md), [Szuch D-5303](../sources/injector/19690020027.md)):

| Lag | τ ms | Minimum equal ΔP/Pc | At ΔP/Pc 0.2 (τ_crit/τ) |
|---|---|---|---|
| Matthews LOX/ethanol, 21 / 29 / 41 bar (unlike doublet, measured) | 0.25 / 0.17 / 0.11 | 0.06 / 0.04 / 0.03 | stable (4.2 / 6.1 / 9.2) |
| same law extended to 60 bar (no data; extrapolation) | 0.07 | 0.02 | stable (14.6) |
| supercritical coaxial total lag, SP-194 Fig 6.2.2b (1000-2500 psia, propellants not read) | 0.86 / 2.5 | 0.18 / 0.34 | stable (1.2) / unstable (0.41) |
| Fastrac LOX/RP-1 50 % vaporisation lag, Fig 8 or text reading | 3.0-3.6 or 30-36 | 0.36-0.39 or 0.50 | unstable (0.3 or 0.03) |
| LOx/GH2 mixing time only (Szuch D-5303) | 0.2-0.5 | n/a, part of a total lag | context |

**Reading:**
- **Below LOx's critical pressure (50 bar) the held LOX/ethanol lag says 0.2 is stable by a factor 4-9.** That is the only measured lag for an alcohol, and it is an unlike doublet.
- **TC-A at 60 bar is above LOx's critical pressure.** The one supercritical total-lag set held (0.86-2.5 ms) straddles τ_crit (about 1.0 ms), so 0.2 is not settled; ΔP/Pc 0.3 (τ_crit 1.9-2.0 ms) covers all of it except the highest point, and 0.35 would cover that too.
- **The Fastrac vaporisation lags are estimates,** not measurements, with a factor-10 unit conflict in the source. The engine itself ran stable in mainstage at ΔP/Pc 0.19-0.20 (chug only in start-up and shutdown), which the decoupled criterion would not predict with those lags. So they overstate the sensitive lag, or feed-system coupling and damping (not in this model) are doing the work. The decoupled criterion is the conservative bound.
- **Verdict:** UNVALIDATED. The criterion is verified; the lags do not belong to this injector or pressure. The result is a bracket on the required ΔP/Pc (0.03-0.50), not a prediction. The cold-flow and first hot fires should measure the chamber-pressure response (see the ladder: the low-Pc steps run at ΔP/Pc 0.07-0.13).

## Acoustics

Rigid-wall cylinder, uniform sound speed: f = (c/2π) √((α_mn/R)² + (qπ/L)²), α from the zeros of J_m′ (1T 1.8412, 2T 3.0542, 3T 4.2012, 1R 3.8317), 1L = c/(2L). Sound speed from CEA equilibrium (equals √(γRT) with CEA γ). The convergent section and nozzle admittance are not modelled, so L is an effective length chosen by the caller. Growth of the modes is screened on [its own page](stability-high-frequency.md).

| Case | Mode | Predicted Hz | Measured Hz | Measured/predicted |
|---|---|---|---|---|
| Pal 2004 GO2/RP-1, 11.75 in | 1L | 2016 | ~1950 | 0.967 |
| same | 2L | 4033 | ~3800 | 0.942 |
| Hulka 28-el, 5.66 in, MR 3.0 | 1T | 5081 | ~4000 (rounded peak) | 0.787 |
| same | 1L | 1215 | ~1100 | 0.906 |
| Hulka 40-el | 1T | 5081 | ~4500 | 0.886 |
| E4 Fire 3, ideal speed, L 180 mm | 1L | 3267 | 3310 line | 1.013 |
| E4 Fire 3, ideal speed | 1T | 5850 | no 1T line to 4.9 kHz | n/a |
| E4 Fire 3, T0·η² basis | 1L | 2285 | 3310 line | 1.449 |

Real chambers fall 3-21 % below equilibrium prediction in held data (about 0.9 typical), so equilibrium predictions are upper estimates. The E4 team's η²-scaled speed is a convention, not a published model; the 3.3 kHz narrow line (present only with combustion) matches the ideal 1L, but also the quarter-wave resonance of the 22.5 mm LOx post gas core at O2 gas ~250 K (3333 Hz); the mode identity is unresolved. Sound speeds for E4 use the bsep_sim CEA module and agree with the E4 team's 1180.98 m/s to 0.4 %.

## Open issues

- LOx/IPA dead times at 60 bar are not held; see the bracket above. The split of a total lag into vaporisation and mixing parts has never been measured (SP-194 p.269).
- E4 steady-window stability data cannot test the boundary (K ≪ 1).
- Feed-system coupling (the E4 20-30 Hz content) is not modelled.
- No transverse-mode driving model (Hewitt ΔV, d/V constants not held).
- The effective acoustic length through the convergent section is user-supplied.
