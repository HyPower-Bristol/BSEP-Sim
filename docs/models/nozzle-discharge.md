---
stage: nozzle
about:
  Code: "`bsep_sim/nozzle/discharge.py`"
  Tests: "`tests/test_nozzle_discharge.py`"
  Scripts: "`tools/validate_nozzle_discharge.py`, which writes `data/validation/nozzle_discharge_residuals.csv`"
  Source notes: "[sources/nozzle/transonic-series-derivation](../sources/nozzle/transonic-series-derivation.md). Measured-data comparison: [sources/nozzle/kliegel-levine1969](../sources/nozzle/kliegel-levine1969.md)"
---
# Throat discharge coefficient

The discharge coefficient gives the real mass flow through the throat as a fraction of the ideal 1-D flow. It has an inviscid part from the curvature of the throat and a viscous part from the boundary layer.

## Status

- **Inviscid series.** The corrected toroidal form is VERIFIED against an independent symbolic derivation, in 15 tabulated cases and all five printed forms, to 2e-6.
- **Curvature ratio R of 2 or more.** The combined model is 0.004 to 0.007 above the measured Cd. The errors are +0.0073 at R = 2.0, where the source states ±0.01, and +0.0040 to +0.0062 at R = 2.29, where it states ±0.0025. These are two nozzles, so the range is not an uncertainty band, and no multiplier is applied.
- **R = 0.625.** Two measurements give errors of -0.0038 (Cuffel 1969, no stated accuracy) and +0.0006 (Back 1965, stated ±0.01).
- **R from 0.6 to 2, other than 0.625.** UNVALIDATED. No measured Cd at high Reynolds number exists there. `cd_throat` returns the spread of the three printed forms as a diagnostic.
- **Viscous part.** The theory is laminar and was tested up to Re* of 3.4e4. The high Reynolds number cases use it outside that range, which needs `allow_extrapolation=True` and is stated in the result.
- **Adding the two parts** is an assumption of this module, and the laminar Tang-Fenn data reject it (below).

## Model

\[
C_d = C_{d,inviscid}(R, \gamma) - \left( 1 - C_{d,viscous} \right)(Re^*), \qquad R = \frac{r_c}{r_t}
\]

\(R\) is the throat wall radius of curvature in throat radii.

**Inviscid (axisymmetric, circular-arc throat, perfect gas).** The printed series disagree. An independent symbolic derivation (PDE and wall residuals exactly zero; the planar case reproduces Hall Eq. 67; Hall's u1-u3 and Kliegel-Levine's A1-A5 are reproduced) gives the two forms below.

\[
1 - C_d = \frac{\gamma+1}{R^2} \left[ \frac{1}{96} - \frac{8\gamma + 21}{2304 R} + \frac{754 \gamma^2 + 1971 \gamma + 2007}{276480 R^2} \right] \qquad \text{(1/R form)}
\]

\[
1 - C_d = \frac{\gamma+1}{(1+R)^2} \left[ \frac{1}{96} - \frac{8\gamma - 27}{2304 (1+R)} + \frac{754 \gamma^2 - 909 \gamma + 3087}{276480 (1+R)^2} \right] \qquad \text{(toroidal form, used)}
\]

Hall 1962 Eq. 92 has both higher-order terms at half their size. Kliegel-Levine Eq. 13 has wrong R⁻⁴ numerators (2123, 2553). Eq. 14 inherits that error. The printed forms are coded (`cd_hall1962_eq92`, `cd_kl1969_eq13`, `cd_kl1969_eq14`) for the spread report. `cd_inviscid_forms` returns all five.

- **Validity:** R ≥ 0.6 enforced. Levine-Coats (CR-111104 p. 35) find the third-order toroidal solution begins to diverge below R about 0.66. The data point at 0.625 sits at that edge. Hall's 1/R series is unusable below R about 1.5 (R = 0.625 gives 0.73-0.84).
- γ in (1, 1.67]. Measured high-Re data have γ 1.35-1.4. Levine-Coats find variable γ negligible for R ≥ 1.5.

**Viscous: Tang and Fenn, AIAA J. 16(1):41, Eq. (1)-(2).** Laminar boundary layer, Pr = 1, adiabatic wall, β = ∞:

\[
1 - C_{d,v} = \left( \frac{\gamma+1}{2} \right)^{3/4} \left\{ \frac{8 (9 - 4\sqrt 6)}{3 (\gamma+1)} + \frac{4 \sqrt 6}{3} \right\} Re^{*\,-1/2} - \frac{2 \sqrt 2}{3} \, \frac{(\gamma-1)(\gamma+2)}{\sqrt{\gamma+1}} \, Re^{*\,-1}
\]

\[
Re^* = R^{-1/2} \, \frac{\rho^* u^* D}{\mu^*}
\]


- The sign of the \(Re^{*\,-1}\) term was read from the page image, \(C_d = 1 - A \, Re^{*\,-1/2} + B \, Re^{*\,-1}\), so it subtracts from the deficit. The extractor's `tang_fenn_eq1_viscous_deficit_computed` column in `cd_model_comparison_unscored_viscous_regime.csv` adds it instead, a difference of 2B/Re* (3e-4 at Re* 1e4, 1.3e-3 at 2e3). The test records both.
- Stated range: Re* above about 200, R 0.71-2.18, γ 5/3 and 7/5, data to Re* 3.4e4. `viscous_deficit_tang_fenn` raises below 200 and above 3.4e4 unless `allow_extrapolation`.
- The leading coefficients are 2.727 (γ 1.4) and 3.062 (γ 5/3), checked against Emanuel's Table 1.
- The paper's Prandtl-number shift is called empirical by its authors and is not used.

`sonic_reynolds` gives \(\rho^* u^* D / \mu^*\) from stagnation conditions and a caller-supplied \(\mu^*\). `reynolds_star` applies the \(R^{-1/2}\) factor.

## Validation

Declared in the header of the script before the combined model was run. No constant was tuned. Residual = predicted − measured Cd.

| Set | n | Model | AAD | Bias | Range | Within stated accuracy |
|---|---|---|---|---|---|---|
| Declared A, B, C (R 0.625, 2, 0.625; γ 1.4, 1.35, 1.35) | 3 | inviscid | 0.0047 | +0.0031 | -0.0024 to +0.0095 | 2/2 |
| | | **inviscid − viscous** | 0.0039 | +0.0014 | -0.0038 to +0.0073 | 2/2 |
| | | Hall Eq. 92 | 0.1035 | -0.0985 | -0.158 to +0.0075 | 1/2 |
| | | KL Eq. 13 | 0.2022 | -0.1971 | -0.310 to +0.0075 | 1/2 |
| Supplementary, Szaniszlo R = 2.29 | 5 | inviscid | 0.0077 | +0.0077 | +0.0060 to +0.0084 | 0/5 |
| | | **inviscid − viscous** | 0.0053 | +0.0053 | +0.0040 to +0.0062 | 0/5 |
| Tang-Fenn, all Re* ≥ 200 | 54 | inviscid | 0.0442 | +0.0440 | -0.0021 to +0.149 | 13/54 |
| | | inviscid − viscous | 0.0160 | -0.0160 | -0.065 to +0.0007 | 33/54 |
| | | viscous only (authors' model) | 0.0090 | -0.0038 | -0.048 to +0.014 | 45/54 |

The declared set is cases A-C of `cd_model_comparison_measured.csv`. Cases A and C are the same nozzle shape, so they are not independent. Their sonic Reynolds numbers (Re* 1.5e6-3.7e6) were computed by the extractor, not printed in the papers.

The supplementary set was added by this module under a rule fixed in the script header: Szaniszlo NASA TN D-7848 Figs. 4-5, the continuous-curvature N2 nozzle, three digitised and two text-stated Cd values at R = 2.29 (stated RSS ±0.25 %). Its Re uses plenum viscosity, converted with Re* = Re (γ+1)/2. Its wall radius of curvature is not constant, so it is not a circular-arc throat.

Tang-Fenn rows: 57 figure-digitised points. Three heated points below Re* 200 are excluded. The stated maxima are ±1 % (room temperature, Re* ≥ 1e4), ±2 % below, ±3.6 % heated.

**Reading.**
- At high Re the combined model tracks the three declared Cd to 0.4-0.7 %, inside their stated 1 %. The viscous term shifts the prediction by only 0.001-0.002 there.
- Against Szaniszlo the model over-predicts by 0.4-0.6 %, outside the stated ±0.25 % in all five points. A laminar deficit (0.001-0.004) is too small for the turbulent layer of this data. The residual is the evidence that a turbulent boundary-layer correction is missing. None is available from the held primaries (Szaniszlo cites McNally, Cohen-Reshotko and Sasman-Cresci by name only).
- **At laminar low Re the additive model is rejected.** The combined model is biased -0.016 against the Tang-Fenn points, with 33 of 54 inside their stated accuracy. The authors' viscous-only curve is better (bias -0.004, AAD 0.009, 45 of 54). By group, combined/viscous-only AAD: R < 0.95 0.018/0.011 (28 points), 0.95 ≤ R < 1.5 0.014/0.006 (19), R ≥ 2 0.012/0.010 (7). The inviscid deficit that the series assigns at R ≈ 1 (0.01) is not seen in addition to the laminar viscous deficit. So the sum is tested only where the viscous deficit is small, which is the high-Re regime where the data are few.
- The R 0.7-1.9 band has no high-Re data. In the laminar data (R 0.709-1.5) the combined model over-corrects by 1.4-1.8 %.

## Use for TC-A

- A throat with R ≥ 2 keeps the inviscid Cd (0.9963 at R = 2, γ 1.35; three printed forms agree within 0.002) inside the measured band. Expect the model to read about 0.004-0.007 above the measured value; do not correct for it without turbulent-layer data.
- R < 2 means UNVALIDATED. Report `printed_forms_range` next to the value. The corrected toroidal value differs from KL Eq. 14 by at most 0.001 for R ≥ 0.625 (γ 1.2-1.4). The spread of the three printed forms is 0.042 at R = 1 (γ 1.4) and 0.002 at R = 2.
- LPBF throat roughness and out-of-roundness are not in the model. Measured curvature can differ from nominal. Cd for a printed throat comes from a post-print area measurement and a cold-flow or hot-fire mass-flow check.

## Open

- No turbulent boundary-layer displacement correction from a primary source is implemented. The cheapest next step is to obtain Sasman-Cresci or McNally and score against Szaniszlo and the declared set.
- Re* for TC-A needs μ* at the sonic state from a transport model (CEA frozen transport is in `thermochem.cea.chamber_transport`); not wired here.
- Real-gas and heat-capacity-lag effects (Tang-Fenn H2 data lie above theory) are not modelled.
