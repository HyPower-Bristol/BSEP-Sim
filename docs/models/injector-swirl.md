---
stage: injector
about:
  Code: "`bsep_sim/injector/swirl.py`, `bsep_sim/injector/efficiency.py`"
  Tests: "`tests/test_injector_swirl.py`"
  Scripts: "`tools/validate_injector_swirl_coldflow.py` (writes `data/validation/injector_swirl_kenny_residuals.csv`), `tools/validate_injector_swirl_e4.py` (writes `data/validation/injector_swirl_e4_cda.csv`)"
---
# Injector hydraulics: coaxial swirl (ox-centred, fuel-external)

This model sizes a pressure-swirl element and gives its discharge coefficient, spray angle and film thickness.

## Status

| Quantity | Status |
|---|---|
| Inviscid theory | VERIFIED against the identities of Long 2003 and Bazarov-Yang 1998, and against a published prediction to 0.5 % in Cd and 2.6 % in film thickness |
| Cd, angle and back-pressure trend in water flow | fails as a predictor for the one geometry held. The result depends on the number of inlets, which the source does not give |
| Cd of four single swirlers (Ahn & Lee 2019, water) | over-predicted, by 22 to 63 % with the inviscid model and 7 to 27 % with friction |
| Effective flow area of a fired injector | compared for one pair of geometries, 4 scored points, with the geometry read from a drawing |
| Film thickness | UNVALIDATED in absolute terms. Only a normalised trend is held |
| Friction model | taken from a secondary source, a student team's code that cites Bazarov, Yang and Puri 2004, Eqs 99-102 |

## Inviscid theory

The theory rests on the maximum-flow principle of Abramovich. \(\varphi\) is the filling coefficient of the nozzle, \(A\) the geometric characteristic and \(\mu\) the discharge coefficient \(C_d\). The equations are those printed in Long, NTRS 20030066110 (Eqs 8-11) and Bazarov & Yang 1998 (Eqs 13-15).

| Quantity | Form |
|---|---|
| Geometric characteristic | \(A = \dfrac{R_{in} R_n}{n r_{in}^2} = \dfrac{\sqrt 2 \, (1 - \varphi)}{\varphi \sqrt \varphi}\), and \(A_{eff} = A \cos(\text{tilt})\) with tilt |
| Discharge coefficient | \(\mu = \varphi \sqrt{\dfrac{\varphi}{2 - \varphi}}\) |
| Spray half-angle | \(\tan \alpha = \sqrt{\dfrac{2 (1 - \varphi)}{\varphi}}\) |
| Gas-core radius | \(r_{mn} = R_n \sqrt{1 - \varphi}\) |
| Film thickness | \(h = R_n \left( 1 - \sqrt{1 - \varphi} \right)\) |
| Check identity | \(a = A^2 \mu^2 = \dfrac{2 (1 - \varphi)^2}{2 - \varphi}\) |

Bazarov-Yang 1998 p. 797 prints the radical in \(\mu\) over \(\varphi\) only; this contradicts its own Eqs 13-15. The standard form above is used and tested against the identity.

Functions:
- `analyze(geom, rho, dP, mu_visc=None, model="inviscid"|"friction", p_back=None, allow_extrapolation=False) -> SwirlResult` (geometry in, Cd, φ, angle, film, mdot out).
- `size(mdot, dP, rho, half_angle_deg, n, Rbar_in, lbar_in, lbar_n, lbar_s, tilt_deg, model, mu_visc)` (design parameters in, geometry out).
- `size_outer_stage_fixed_core(...)` (fuel-external stage constrained by the core radius of the inner stage).
- `cda(result, geom)`, plus `A_from_phi`, `phi_from_A`, `mu_from_phi`, `half_angle_from_phi`, `film_thickness`.

**Exit spray angle** (`half_angle_exit`, reported as `SwirlResult.half_angle_exit_deg`), from Yoon & Ahn 2018 Eqs 4-8, which cite Bazarov et al. 2004:
- the Skobelkin exit filling \(\varphi_e = \varphi / \sqrt{3 - 2 \varphi}\);
- the axial velocity over the film;
- the tangential velocity at the mass-averaged radius \(r_{ma} = R_n \sqrt{(2 - \varphi_e)/2}\).

\[
\tan \alpha_e = \frac{\sqrt 2 \, A \varphi_e}{\sqrt{2 - \varphi_e}}
\]

The free-surface formula above gives the angle at the gas-core surface, which is the widest streamline. Held data show it over-predicts the visible cone by 18-36° (full), while the exit angle is within 1-7°: Kenny n = 3 +1.1°; Ahn & Lee Inj 1 inner −7.2°, outer −4.8°. Use the exit angle for the visible spray cone. The free-surface angle is kept, because the sizing (`size`) and the TC-A design used it.

## Viscous (friction) model

The model is ported from the E4 sizing code and labelled SECONDARY. The inlet Reynolds number is

\[
Re_{in} = \frac{2 \dot m}{\pi \sqrt n \, r_{in} \mu}
\]

Friction lowers the geometric characteristic, and the inlet and passage losses lower the discharge coefficient.

\[
A_{eq} = \frac{R_{in} R_n}{n r_{in}^2 + \frac{\lambda}{2} R_{in} (R_{in} - R_n)}, \qquad \xi = \xi_{in} + \frac{\lambda l_{in}}{2 r_{in}}, \qquad \mu = \frac{\mu_{eq}}{\sqrt{1 + \xi \mu_{eq}^2 \left( A / \bar R_{in} \right)^2}}
\]

The inlet loss \(\xi_{in}\) falls linearly from 0.9 (30°) to 0.5 (90°) with the passage angle. The friction factor is Blasius (4e3-1e5) then Prandtl-Kármán smooth pipe (to 3.4e6, Schlichting); the E4 code uses Blasius throughout. The function raises outside 4e3-3.4e6.

## Back pressure

No model. Kenny et al. 2008 (NTRS 20090001890) tabulate one geometry, water into N2, 0.1-4.83 MPa: Cd 0.380 → 0.394 (+3.7 %), spray angle 53.6° → 38.2°, film +15-20 %. `analyze(p_back=...)` raises above 4.83 MPa unless `allow_extrapolation=True`, and does not alter Cd.

## Validation 1: Kenny cold flow (held out)

Hardware: \(R_{n}\) 1.04 mm, \(R_{in}\) 1.55 mm, \(r_{in}\) 0.79 mm, \(l_{in}\) 3.73 mm; water at 20 °C (assumed). Measured at 0.10 MPa: Cd 0.3798, ΔP 2.443 MPa, spray angle θ 53.6°.

θ is the FULL cone angle. Slide 4 draws θ between the two sheet edges, so this page's earlier comparison with the model half-angle was wrong; corrected 2026-12-12.

n is not tabulated. Slide 8 shows three inlets, so n = 3 is primary; n = 2 is shown as a sensitivity and was NOT chosen by the data.

| n | Model | A | Cd | Cd vs 0.3798 | Full angle, free-surface formula | Full angle, exit (Yoon & Ahn Eq 8) | Film (mm) |
|---|---|---|---|---|---|---|---|
| 3 | inviscid | 0.861 | 0.473 | +24.5 % | 89.9° (+36.3°) | 54.7° (+1.1°) | 0.441 |
| 3 | friction | 0.861 | 0.461 | +21.3 % | 89.7° (+36.1°) | 54.6° (+1.0°) | 0.441 |
| 2 | inviscid | 1.291 | 0.380 | −0.1 % | 99.6° (+46.0°) | 64.9° (+11.3°) | 0.373 |
| 2 | friction | 1.291 | 0.366 | −3.6 % | 99.5° (+45.9°) | 64.7° (+11.1°) | 0.374 |

Kenny's published Bazarov numbers for n = 3 are Cd 0.463, film 0.43 mm and a free-cone angle of 49° (full). Cd and film are reproduced. The free-surface angle (89.9° full) is far from 49°; the exit-angle formula (54.7°) is close to it, but its basis is not printed on the slide.

Reading: with n = 3 the theory over-predicts Cd by 21-25 %, consistent with Kenny's own finding that measured Cd lies 17.6 % below Bazarov. The free-surface angle is 36° too wide; the exit angle is within 1.1°. The n = 2 agreement is coincidental until n is established. The pressure trend (Cd +3.7 %, angle −15°, film +15 %) is not predicted, as there is no back-pressure term.

## Validation 2: E4 CdA (held out)

Geometry (injector drawing 26P16212-0001-VT Rev A; E4 material read-only): LOx stage nozzle Ø6.48 mm, 2 tangential holes Ø1.93 mm, tilt 30°; IPA stage nozzle Ø11.79 mm, 3 holes Ø1.30 mm, tilt 30°; 5 elements; \(R_{in}\) = \(R_{n}\) − \(r_{in}\). This reproduces the design fan angles (120.4° vs 120.7°, 147.1° vs 147.1°). Passage length is not dimensioned; E4-code defaults (2 \(r_{in}\), 3 \(r_{in}\)) are used and 1-4 \(r_{in}\) swept (±2 % in CdA). The E4 test document lists the hole diameters swapped between circuits and the CDR lists a third set; the drawing is used.

Measured CdA is from `E4_hotfire_results.csv`. Flowmeters sit upstream, so leaks inflate it: Fire 1 IPA carries a 15 % leak (excluded); Fire 2 includes the LOx surge (flagged); Fire 3 LOx steps +14 % at ~6 s (window average); LOx CdA also moves ±3 % with temperature. Fluid properties use the per-fire density and the oxygen/IPA property modules for viscosity.

| Fire / circuit | Measured mm² | Inviscid | Friction | Residual (friction) |
|---|---|---|---|---|
| 3 LOx | 23.0 | 32.4 | 22.2 | −3.2 % |
| 3 IPA | 14.2 | 22.9 | 14.8 | +4.3 % |
| 4 LOx | 22.3 | 32.4 | 22.3 | −0.1 % |
| 4 IPA | 13.7 | 22.9 | 14.8 | +8.0 % |

Scored set (n = 4): friction mean residual +2.2 %, mean absolute 3.9 %, range −3.2 to +8.0 %; inviscid +54 %. The inviscid model is unusable at these Reynolds numbers and passage lengths. The unscored rows (Fire 1 LOx −0.7 %, Fire 2 LOx +17.9 % with surge, Fire 2 IPA +3.1 %) are in the CSV. The E4 design CdA (IPA 17.1 mm²) is 17 % above the as-built prediction (14.8), which agrees with the measured fuel shortfall: dimensions, not leakage, explain the IPA deficit.

These residuals are one geometry pair with drawing-read dimensions and an assumed \(l_{in}\). No uncertainty is derived from them.

## Validation 3: Ahn & Lee 2019 single-swirler Cd (held out)

**Source and data:**
- Ahn & Lee 2019, JAFM 12(5):1439, open access: liquid-liquid bi-swirl coaxial injectors, tap water at 285 K.
- Table 1 gives the geometry. The swirlers have K = 0.91, 0.98, 2.50 and 16.48, which brackets TC-A's LOx swirler (A ≈ 3.5) and IPA swirler (A ≈ 9.1) at TC-A scale.
- Measured ΔP against ṁ for single injection is digitised from Fig 4 into `data/extracted/injector/ahn_lee2019_fig4_fig5_summary_exact.csv`. Reading resolution is about 0.3 bar; the paper states no measurement error.

The predictions were frozen before digitising (`data/verification/injector_cfd/bsep_predictions.csv`). The comparison, from `tools/compare_injector_cfd.py`, is in `data/verification/injector_cfd/caseA_cd_residuals.csv`.

| Swirler | K | Cd measured | Inviscid | Friction (\(l_{in}\) 1-4 \(r_{in}\)) |
|---|---|---|---|---|
| Inj 1 inner (closed) | 0.98 | 0.358 | 0.443 (+24 %) | 0.423-0.427 (+18-19 %) |
| Inj 1 outer (open) | 16.48 | 0.0338 | 0.0526 (+55 %) | 0.036-0.037 (+7-9 %) |
| Inj 2 inner (closed) | 0.91 | 0.377 | 0.460 (+22 %) | outside Re range (2.8e3) |
| Inj 2 outer (open) | 2.50 | 0.152 | 0.248 (+63 %) | 0.186-0.193 (+22-27 %) |

**Findings:**
- **Sign.** Both models over-predict Cd in every swirler. This matches Kenny (+21-25 % at n = 3).
- **Size.** The friction model's +7-27 % is larger than the E4 CdA residual (+2.2 %, n = 4, geometry read from a drawing); E4 is now the outlier.
- **Consequence.** A swirler sized with this model passes less flow than designed at the design ΔP, or needs more ΔP for the design flow: (1/0.8)² ≈ 1.56× for a 20 % Cd shortfall.
- **For TC-A.** The LOx swirler (closed type, A ≈ 3.5) sits inside this range. The 60 bar sizing must take either a CdA calibration from cold-flow tests of the printed parts, or ΔP margin in the feed budget. The friction model's own TC-A prediction is already 17-19.5 bar against the 12 bar design.
- **Cone angle** (Yoon & Ahn 2018 Fig 7, Inj 1, flush). The free-surface formula over-predicts the full angle: inner 93.0° against 65.1° measured (+28°), outer 144.3° against 126.2° (+18°). The exit-angle formula (Eq 8) gives 57.9° (−7.2°) and 121.4° (−4.8°). The source gives an angle standard deviation of 2-10°.
- **The papers' own model lines are much closer.** Their Bazarov 2004 / Ahn & Choi 2017b curves are within 5 % on Cd, and Yoon & Ahn Eq 8 is within 7.2° on angle. So BSEP is not reproducing the published model for these geometries. Trace (`data/verification/injector_cfd/trace_bazarov_vs_bsep.csv`): K/A, φ, ideal μ and the Cd reference area agree to 1e-4. The ANGLE difference is the formula, now fixed with `half_angle_exit`. The Cd difference is in the loss stage: closed swirlers (R_in/R_n 1.40-1.49) need ξ ≈ 5.6-7.4 against the port's 0.90-0.96, and open swirlers need 1.4-2.2 against 0.93-1.03. That points to a missing loss term for closed swirlers. It cannot be identified without Bazarov-Yang-Puri 2004 Eqs 99-102 (not held), so no fix is made and the Cd stays biased high.
- **Digitising.** All the figures are vector graphics, so markers were read from the PDF geometry. The calibration RMS is ≤ 2e-5 in Cd and about 0.4° in angle (`docs/sources/injector/ahn-yoon-bi-swirl.md`).
- **Not tested.** Neither paper measures film thickness or air-core radius, so those stay unvalidated (CFD comparison pending).

No constant is refitted.

## c* efficiency of swirl-coax and LOx/alcohol injectors (literature, no model)

A predictive chain (Lefebvre drop size, Priem-Heidmann-physics vaporisation, Rupe mixing) is in [injector-cstar-model.md](injector-cstar-model.md). It is UNVALIDATED and over-predicts the E4 fires by 27-39 points; the table below is still the cited range.

`bsep_sim/injector/efficiency.py` stores the reported values with locators; `swirl_coax_statement()` returns the ranges. No correlation is fitted. Hulka & Jones needed a ×0.17 droplet-size and ×0.2 atomisation-length adjustment on ROCCID to match their own tests, so no predictive model is claimed.

| Source | Propellants / element | Pc (bar) | \(\eta_{c^*}\) (%) | Basis |
|---|---|---|---|---|
| Hulka & Jones 2010 (20100034924) p. 12-13 | LOx/LCH4, 40-el ox-centred swirl coax, large fuel gap | 18-26 | 90-91 | text |
| same | same, reduced fuel gap | 18-26 | 95-96 | text; gap cut raised \(c^*\) ~5 points |
| same | LOx/LCH4 like-doublet | n/s | 95.6 | text |
| Greene & Casiano 2013 (20130014167) | LOx/RP-1 swirl coax | n/s | 95-97 | abstract only |
| CR-171714 (19840003250) Table XVIII | LOx/ethanol 45-el PAT platelet, 0-17 % film | 13.4-27.3 | 94.2-100.3 | table, 12 rows; "\(\eta_{\mathrm{comb}}\)" as printed |
| same, Table XIII | LOx/ethanol 40-el OFO triplet, ERE (thrust-based) | 13.9-27.0 | 91.8-100.8 | table, 24 rows |
| Hulka & Jones Table I | LOx/GCH4 single swirl coax | 70 | 98.4 | table; no heat-loss correction, authors call it suspect |

**Statement for TC-A (replaces E4's measured 0.61-0.73):** a well-designed liquid/liquid swirl-coax or LOx/alcohol element reaches \(\eta_{c^*}\) of about 0.90-0.97 in held data, with 0.94 as a central analog value; 0.88 is the downside if the fuel gap is too large (the large-gap 40-element result is 0.90-0.91). The evidence is for LOx/LCH4 and LOx/RP-1 swirl coax and for LOx/ethanol on different element types, at 13-27 bar. No source gives ox-centred LOx/IPA swirl coax data, and none gives any alcohol data near 80-100 bar. The entire range is UNVALIDATED for TC-A. Values above 1.00 are measurement error in the source, not performance. Definitions differ (heat-loss correction, film flow counted or not).

## Open issues

- The number of tangential inlets for the Kenny hardware must be confirmed; it controls the cold-flow verdict.
- Bazarov-Yang-Puri 2004 (friction model), Doumas-Laster, Khavkin and Hewitt (ΔV/atomisation) constants are not held; no Hewitt-type mixing model is implemented.
- The E4 passage lengths are assumed; the E4 documents disagree on hole diameters.
- Film thickness has no absolute measurement.
- No model of back-pressure effect, two-phase flow, or fuel-gap effect on \(\eta_{c^*}\).
