---
stage: nozzle
about:
  Code: "`bsep_sim/nozzle/separation.py` (criteria, state, location), `performance.py` (sea-level thrust), `sideload.py` (side-load screening)"
  Tests: "`tests/test_nozzle_separation.py`, `tests/test_nozzle_performance.py`"
  Scripts: "`tools/validate_nozzle_separation.py` (hot-fire and cold-flow scoring), `tools/validate_nozzle_wallpressure.py` (1-D wall-pressure check), `tools/validate_nozzle_sideload.py`. They write `data/validation/nozzle_separation_*.csv`, `nozzle_wallpressure_residuals.csv`, `nozzle_sideload_stark_check.csv`"
---
# Nozzle flow separation, sea-level performance with separation, side-load screening

These models say whether the flow separates from the nozzle wall at a given ambient pressure, where it separates, and what thrust and side load follow.

## Status

- **Criteria.** The equations are VERIFIED against hand values, the page images and an independent recomputation of Stark's Fig. 5.2.
- **Adopted criterion.** Schmucker, \(p_i/p_a = (1.88 M_i - 1)^{-0.64}\). It had the lowest error on the selection subset declared in advance. It errs towards earlier separation on the small-model tables A-7 and A-10.
- **Accuracy.** No criterion is validated to better than about ±20 % in \(p_{i}/p_{a}\) on bell nozzles. The held-out bell tables give a mean absolute error of 23 to 26 % for every criterion, which agrees with the 20 % margin rule of SP-8120.
- **Separated-flow thrust** (Kalt-Badal) is UNVALIDATED, because no data are held.
- **Side loads** (Schmucker) are UNVALIDATED. No data for small engines are held. Two coarse values from Stark are the only check, and the location of the peak is not reproduced.

The scatter in the tables below is held-out error. No uncertainty band is issued.

## Criteria

All return `p_sep/p_a`, with `p_sep` the wall pressure at the start of the pressure rise ("i" in Schmucker). Each has the validity range its source states and raises `ValueError` outside it. \(M_i\) comes from the isentropic Eq. (6) of TM-77396, which is Eq. 8 of TM X-64890.

\[
M = \sqrt{ \frac{2}{\gamma - 1} \left[ \left( \frac{p_c}{p} \right)^{(\gamma-1)/\gamma} - 1 \right] }
\]

| Name | Equation | Source (page image checked) | Validity enforced |
|---|---|---|---|
| `summerfield` | 0.4 | Schmucker TM-77396 Eq. 7; range Stark Tab. 5.1 | \(M_{\mathrm{sep}}\) 2.84-3.36 |
| `schilling` | \(0.583 \, (p_c/p_a)^{-0.195}\) | TM-77396 Eq. 9, Stark Tab. 5.1 | none stated |
| `kalt_badal` | \(\frac{2}{3} (p_c/p_a)^{-0.2}\) | Kalt and Badal 1965 Eq. 2 | \(p_{c}/p_{a}\) 5-230 (Fig. 1 data span, no limit printed) |
| `schmucker` | \((1.88 M_i - 1)^{-0.64}\) | TM-77396 Eq. 11 (Fig. 25) | \(M_{i}\) 1-5 ("not to exceed 5") |
| `stark` | \(1/Ma_{sep}\) | Stark 2010 Gl. 5.1 | \(Ma_{\mathrm{sep}}\) ≥ 2.4; raises for cone half-angle above 10° |
| `stark_relaminarised` | \(2/Ma_{sep}^{1.8}\) | Stark Gl. 5.4 | M < 2.4, cold gas only (raises if `hot_gas`) |
| `morrisette` | \(1.082 - 0.363 M + 0.0386 M^2\) | Morrisette-Goldberg TP-1207 Eq. 10 | \(M_{s}\) 2.4-4.5, contoured nozzles |

Plateau-form criteria (`p_sep/p_plateau`: Zukoski 2/(M+2), Frey, Arens-Spiegler from Stark Tab. 5.1, Lawrence Eq. 24) are coded in `PLATEAU`. They predict a different quantity, need a plateau pressure the nozzle model does not give, and are scored only on Lawrence's Fig. 40.

Source details settled while coding:
- The `(1.88 M - 1)^-0.64` form is TM-77396 Eq. 11 (and TM-77395 Eq. 13). It is **not** in TM X-64890 despite what the survey says. Eq. 11 was drawn through *averaged* data of this same chemical-engine compilation (Fig. 25), so every Schmucker score on Tables A-1..A-11 is in-sample.
- Lawrence Eq. 24 as printed disagrees with the exact oblique-shock relation. The (γ+1)² and B²M₁² form matches it to 9 digits for four test cases (`test_oblique_shock_eq24_corrected_is_exact`). The corrected form is used.
- Summerfield was drawn through the JPL 0.75K data (Table A-1): in-sample there.

## Separation state and location

`separation_state(criterion, p_c/p_a, gamma)` returns the self-consistent (\(M_{\mathrm{sep}}\), \(p_{\mathrm{sep}}/p_{a}\), A/A*): the point where the 1-D isentropic wall pressure falls to the criterion. For `p_c/p_a` criteria M follows from \(p_{\mathrm{sep}}\). If no root lies inside the criterion's validity range it raises.

`separation_location(contour, pc, p_amb, gamma, criterion, wall_pressure=None)` applies this to a `Contour` and returns `Separation(separated, mach_sep, psep_over_pa, eps_sep, x_sep, ...)`. `max_full_flow_exit_ratio` gives the largest exit A/A* that flows full (Stark Fig. 5.2 construction).

**The default wall pressure is 1-D isentropic with constant γ, and it is biased low for a bell.** Two held-out checks show this.

1. GH2/LOX Rao nozzle (Jankovsky TP-1999-208522 Table IX, 68 wall taps at A/A* 100-1000, attached flow): predicted/measured wall pressure is -42 to -71 % for CEA shifting or frozen profiles and -47 to -69 % for γ pinned to CEA's exit pressure. A constant chamber γ (-21 to -40 %) is closer only by luck.
2. In the hot-fire tables the isentropic \(M_{i}\) implies a separation area ratio 36-50 % lower than the measured \(\varepsilon_{i}\) for bells (bias in the table below). Cones are within about 10 %.

Schmucker TM-77396 notes the same thing: 2-D MOC wall pressure for the SSME is 2-3 times the 1-D value in the wide part of the nozzle. **For a location estimate the caller must pass a `wall_pressure(x)` from a viscous MOC.** That solver is not in the repository yet. The criterion in terms of the local wall pressure and Mach number is what the MOC output needs. Treat the 1-D location as a conservative (too early) bound.

## Sea-level performance

`sea_level_performance(contour, pc, of, p_amb, criterion="schmucker", dfh_source=..., frozen=False, gamma=None, eta_cstar=1.0, wall_pressure=None)`.

- \(c^*\), \(C_{F,\mathrm{vac}}\) and the \(p_{c}/p_{e}\) at the exit come from `thermochem.cea.performance` (LOx/IPA). With `gamma=None` the profile uses the constant γ that reproduces CEA's \(p_{c}/p_{e}\) at the exit area ratio (`gamma_equivalent`).
- Full flow: \(C_F = C_{F,vac} - p_a \varepsilon_e / p_c\), the same number as CEA's own ambient estimate (tested).
- Separated, per Kalt and Badal 1965 (Eq. 3 closed by Eqs. 1, 4, 5 and the 0.55 and 0.975 rules), Eq. 6:

    \[
    F = p_c A_t c_{f,i} + 0.55 \, (p_i + p_{0.95}) (A_{0.95} - A_i) - p_a (0.975 A_{0.95} + 0.025 A_e)
    \]

    Here \(c_{f,i}\) is CEA's vacuum \(C_F\) at the separation area ratio and \(p_{0.95} = 0.95 \, p_a\). The interaction length has two cases, and continuity at \(\varepsilon_i = \varepsilon_e\) is tested.

    \[
    \varepsilon_{0.95} - \varepsilon_i = \begin{cases} (\varepsilon_i - 1)/2.4 & \varepsilon_i \le \varepsilon_e/1.6 + 0.38 \\ (\varepsilon_e - \varepsilon_i)/1.45 & \text{otherwise} \end{cases}
    \]

- Ideal-nozzle thrust only: no divergence, friction or boundary-layer loss. `eta_cstar` is a caller input.
- Kalt-Badal was derived and shown for conical nozzles. **Separated-flow Isp is UNVALIDATED**: the repository holds no measured separated-flow thrust. The result carries a status string saying so.

## Side-load screening

`side_load_at(contour, pc, p_amb, gamma, k_g=1, k_fl=0.05)` implements Schmucker TM-77395 Eqs. 20-21:

\[
\Delta l_{fl} = \frac{K_{fl} \, r_t \, (p_w/p_c)}{\dfrac{d(p_w/p_c)}{d(x/r_t)}} \left[ 1 - \frac{\left( 1 + \frac{\gamma-1}{2} M^2 \right) \frac{1.2}{\gamma}}{(1.88 M - 1) M} \right]^{-1}
\]

\[
F_{sl} = 2 r K_g \, \Delta l_{fl} \, p_a \left( 1 - \frac{p_i}{p_a} \right)
\]

- \(K_{fl}\) = 0.05 (±20 %, from J-2D start-transient wall-pressure fluctuations, Fig. 22). \(K_{g}\) = 1 is the maximum; 0.3-0.4 is the effective value; π/4 an inclined plane.
- Printed Eq. 19 carries \(p_{a}/p_{c}\) where the chain rule from Eq. 16 gives \(p_{c}/p_{a}\). Eq. 20, which follows from Eq. 16, is self-consistent and is used. The test compares the code with Eq. 22 as printed (algebraically the same).
- The ±20 % is the source's scatter on \(K_{fl}\), not a model uncertainty band.
- `side_load_sweep`, `peak_side_load` and `full_flow_pc_over_pa` support start-up screening.

Checks, none of which is validation:
- **Shi 2005 (NTRS 20050204019) Table 1:** SSME hatband and actuator loads, predicted/measured 1.19, 1.29, 1.26, 1.05, 1.00 (mean 1.16, all ≥ 1, conservative). That method has no equations in the source, so it cannot be recomputed. It says only that the Boeing-Rocketdyne method with J-2S forcing scaled by 0.13 was conservative for the SSME.
- **Stark 2010 envelope values** (parabola bells built from Tab. 3.1 with an assumed 0.5 r* downstream arc; \(p_{a}\) = 101325 Pa assumed): cold TIC peak 51 N measured, 55 N predicted (ratio 1.07); hot CALO config. C 0.83 kN measured, 0.40 kN predicted (ratio 0.48). **The peak pressure ratio is not reproduced.** Eq. 21 rises up to the full-flow pressure ratio (about 105-120), whereas Stark measures the peaks at \(p_{c}/p_{a}\) of 35 and 45-60. The Schmucker text itself says the computed loads are considerably above measured effective values. Two points with a ratio of 0.5-1.1 give no band and show the magnitude is plausible, nothing more.
- Rocketdyne's empirical model and the maximum-at-half-separated rule (TM-77395 appendix) are not transcribed.

## Data and pre-registered protocol

Declared in the header of `tools/validate_nozzle_separation.py` before any residual was computed.

- **Data A:** Schmucker TM X-64890 Tables A-1..A-11, 124 hot-fire rows (\(M_{i}\) 2.79-4.79, \(p_{c}/p_{a}\) 12-214; HNO3/aniline, H2O2/kerosene, O2/kerosene, O2/H2; cones 9-30° and bells). The isentropic exponent per propellant is TM-77396 Table 2 (1.23, 1.20, 1.24, 1.26). The mapping of kerosene to the benzene row is an assumption. The exponent implied by each row's printed \(p_{i}\), \(p_{c}\) and \(M_{i}\) agrees within 0.01-0.02 per table (A-1 mean 1.247 against 1.23).
- **Direct test:** \(p_{i}/p_{a}\) from the criterion at the printed \(M_{i}\) (or \(p_{c}/p_{a}\)). **Full test:** `separation_state` at \(p_{c}/p_{a}\) with Table 2 γ, giving \(p_{i}/p_{a}\) and \(\varepsilon_{i}\). Rows outside a criterion's validity are excluded and counted.
- **Split:** SELECTION = bell tables A-5, A-7, A-9 (23 rows). TEST = bell tables A-6, A-8, A-10 (24 rows). CONE stratum = A-1..A-4, A-11 (reported, not used for selection). Adoption rule: lowest full-test AAD on SELECTION among criteria with at least 15 rows inside validity.
- **Data B:** Lawrence CR-92587 Fig. 40, 30 figure-digitised points (±0.04 M, ±0.02 \(p_{s}/p_{2}\)), air.
- **Data C:** Jankovsky Table VIII, 9 atmospheric full-flow firings (ε 4-10.7, \(p_{a}\) 98 kPa). A criterion fails a row if it predicts separation.

## Results

Deviation = predicted/measured − 1 of \(p_{i}/p_{a}\) (full test), in %. Range is min to max over rows.

| Criterion | Stratum | n (excl.) | AAD | Bias | Range |
|---|---|---|---|---|---|
| Schmucker | SELECTION (bells) | 23 | 19.4 | +10.1 | -19 to +50 |
| | TEST (bells) | 24 | 26.1 | +22.8 | -11 to +105 |
| | CONE | 76 | 4.5 | +2.9 | -6 to +16 |
| Stark 1/Ma | SELECTION | 23 | 20.8 | -11.7 | -38 to +25 |
| | TEST | 24 | 23.3 | +2.7 | -24 to +75 |
| | CONE | 76 | 14.0 | -14.0 | -26 to -6 |
| Schilling | SELECTION | 23 | 22.6 | -8.0 | -37 to +32 |
| | TEST | 24 | 23.8 | +8.6 | -20 to +84 |
| | CONE | 76 | 11.0 | -11.0 | -26 to -2 |
| Kalt-Badal | SELECTION | 23 | 24.2 | +3.0 | -30 to +49 |
| | TEST | 24 | 26.0 | +22.1 | -10 to +108 |
| | CONE | 76 | 4.6 | 0.0 | -18 to +10 |
| Morrisette | SELECTION | 11 (12) | 11.3 | +6.0 | -26 to +24 |
| | TEST | 24 | 23.3 | +2.2 | -24 to +76 |
| | CONE | 72 (5) | 12.9 | -12.9 | -23 to -4 |
| Summerfield | SELECTION | 4 (19) | 51.5 | +51.5 | +39 to +61 |
| | TEST | 10 (14) | 50.2 | +50.1 | -0.5 to +129 |

Morrisette and Summerfield have fewer than 15 SELECTION rows inside their validity (A-9 is at M 4.6-4.8, above Morrisette's 4.5; Summerfield spans only M 2.84-3.36), so they cannot be adopted by the rule.

Per table, full test, bias of \(p_{i}/p_{a}\) (Schmucker / Stark / Kalt-Badal): A-1 JPL cones +1 / -13 / +2; A-2 NASA-Lewis cones +6 / -15 / -2; A-6 J-2 -2 / -19 / -3; A-8 RL-10 -2 / -19 / -4; A-9 P&W high pressure -7 / -29 / -19; **A-7 J-2 model +32 / +10 / +31; A-10 SSME models +52 / +28 / +52**.

- **The TEST bias is driven by one table.** A-10 (SSME model nozzles) separates at far lower pressure than the full-scale engines: Schmucker (TM X-64890 findings) reports that small contoured model nozzles (J-2 model, SSME models) separate far lower, with separation and reattachment. A-6 and A-8 are within ±3 % for Schmucker.
- Direct test (criterion at printed \(M_{i}\)), Schmucker over all 124 rows: AAD 9.8 %, bias +6.7 %. In-sample, as stated.
- Location \(\varepsilon_{i}\) (full test, bias): Schmucker -50 % (SELECTION bells), -36 % (TEST), -8 % (cones). All criteria under-predict the separation area ratio on bells by 27-50 %. This is the wall-pressure effect above.

**Held-out ranking on bells is not resolved.** Stark, Morrisette and Schilling match Schmucker's TEST AAD (23-26 %) within the row scatter of three engines. Stark has the smallest TEST bias (+2.7 %). Schmucker was drawn through this compilation and so cannot be called independently validated here. It is adopted because the pre-declared rule selects it and because it errs toward earlier separation on the small-model tables. **A designer wanting a central estimate should run `stark` beside it.** The spread between criteria is a model-form diagnostic, not an uncertainty.

**Lawrence Fig. 40** (p_s/p_2, plateau form, air):

| Criterion | n (excl.) | AAD % | Bias % | Range % |
|---|---|---|---|---|
| Frey (M 2.5-4.5) | 19 (11) | 5.9 | -3.6 | -12 to +14 |
| Arens-Spiegler | 30 | 7.7 | -6.1 | -32 to +8 |
| Zukoski | 29 (1) | 10.0 | -8.7 | -36 to +8 |
| Eq. 24, B = 0.762 (published, held out) | 30 | 13.3 | -13.3 | -37 to -2 |
| Eq. 24, B = 0.8 (Lawrence's own choice, in-sample) | 30 | 7.9 | -1.5 | -30 to +14 |

These data do not enter the adoption decision. They compare plateau-form criteria on one cold-air data set.

**Full-flow check:** none of the six criteria predicts separation for any of the 9 atmospheric Table VIII firings (some are excluded by validity: Summerfield all, Morrisette one).

## Implications for TC-A

- At 70-80 bar and 1 atm, \(p_{c}/p_{a}\) ≈ 70-80. For γ 1.2-1.25 the largest wall Mach number that does not separate under Stark 1/Ma is 4.0-4.2 (recomputed Fig. 5.2). That is inside the Schmucker (≤ 5) and Stark ranges and above Morrisette's 4.5 limit at the top end. Kalt-Badal (5-230) is not binding.
- There are no LOx/IPA separation data and no hot-fire data at the TC-A size and cooled wall. The criteria are unvalidated for that case beyond the bell-nozzle scatter above.
- Small-model tables (A-7, A-10) are the closest in thrust class. Schmucker is conservative there (+32 to +52 % in \(p_{\mathrm{sep}}\)).
- Predicted location needs a viscous MOC wall pressure; the 1-D default is an early-separation bound.

## Open

- Crocco-Probstein (SP-8120 Fig. 39, Schmucker X-64890 Eqs. 29-36) is not implemented: constants listed in the source notes, algebra not transcribed.
- Stark's Fig. 5.11 point values are plotted only, so Stark's own data cannot be scored. Morrisette Table I is not transcribed.
- A viscous MOC (Guentert-Neumann variable γ) is the natural source of `wall_pressure`; not built.
- The Kalt-Badal thrust model needs a measured separated-flow thrust to be scored. None is held.
- Wall-cooling effect on \(p_{\mathrm{sep}}\) (JPL: 5-10 % lower; Schmucker: none) is open; not modelled.
