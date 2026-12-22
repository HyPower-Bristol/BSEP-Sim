---
stage: injector
about:
  Code: "`bsep_sim/injector/cstar_model.py` (`predict_engine`, `predict`, `max_drop_scale`; option `design.size(res, cstar_model=True)`)"
  Tests: "`tests/test_injector_cstar_model.py`"
  Scripts: "`tools/validate_injector_cstar_e4.py` (writes `data/validation/injector_cstar_e4.csv`)"
---
# Predicted c* efficiency of the swirl-coax injector

This model predicts the \(c^*\) efficiency of a coaxial swirl injector from drop size, vaporisation and mixing.

## Status

The model is UNVALIDATED and fails the one held-out case it can be scored on. It predicts an \(\eta_{c^*}\) of 0.998 for that injector, and the measured values were 0.61 to 0.73. The app reports the prediction beside the input `operating.eta_cstar` and never replaces the input with it. Do not raise a design efficiency because of this page.

## What it does

\[
\eta_{c^*} = \eta_{vap} \, \eta_{mix}
\]

Both factors come from the element geometry, the chamber length and the chamber gas.

1. **Drop size.** Lefebvre's pressure-swirl SMD (Wang and Lefebvre 1987; Lefebvre, *Atomization and Sprays*, 1989) for each circuit:

    \[
    SMD = 4.52 \left( \frac{\sigma \mu_L^2}{\rho_A \Delta P^2} \right)^{0.25} (t \cos \theta)^{0.25} + 0.39 \left( \frac{\sigma \rho_L}{\rho_A \Delta P} \right)^{0.25} (t \cos \theta)^{0.75}
    \]

    \(t\) is the film thickness at the nozzle exit and \(\theta\) the spray half-angle, both from `swirl.analyze` (friction model, exit-angle formula of Yoon and Ahn). ΔP is the circuit pressure drop and \(\rho_{A}\) the chamber gas density (CEA, ideal gas). Radcliffe's \(SMD = 2.25 \, \sigma^{0.25} \mu^{0.25} \dot m^{0.25} \Delta P^{-0.5} \rho_A^{-0.25}\) is reported next to it as a cross-check. The primaries are not held; the constants are entered as the published form. Both are for a liquid sheet leaving a pressure-swirl atomiser into gas. Neither contains the interaction between the LOx sheet and the fuel sheet of a coaxial element, which is the real atomisation process here.
2. **Vaporisation, Priem-Heidmann physics.** NASA TR R-67 is not held, so its generalised-length chart is not reproduced. The model integrates the same physics directly. Monodisperse drops at the SMD follow the D² law, with the Spalding number \(B\) and Ranz-Marshall convection.

    \[
    \frac{d(D^2)}{dt} = -K, \qquad K = \frac{8 k_g}{\rho_l c_{p,g}} \ln(1 + B) \left( 1 + 0.3 \, Re^{0.5} Pr^{1/3} \right)
    \]

    Drag is Schiller-Naumann. The gas is accelerated by the vaporised mass, \(u_g = \dot m_{vap} / (\rho_g A_c)\). The drops start at the inviscid film speed \(\sqrt{2 \Delta P / \rho} \cos \theta\). Integration runs to the effective chamber length \(L_{eff} = V_c / A_c = L^* / CR\). The vaporised fractions of LOx and IPA, \(f_{ox}\) and \(f_f\), give the mixture ratio of the gas and the vaporisation efficiency in the form ROCCID-type tools use.

    \[
    MR_{vap} = MR \, \frac{f_{ox}}{f_f}, \qquad \eta_{vap} = f_{tot} \, \frac{c^*(MR_{vap})}{c^*(MR)}
    \]

3. **Mixing, Rupe.** An element mixing efficiency \(E_{m}\) splits the gas into a lean stream at \(MR \, E_m\) and a rich stream at \(MR / E_m\), with the mass split that conserves MR (the ROCCID/RocketIsp form, test `test_two_stream_conserves_mixture_ratio_and_matches_roccid_form`). \(\eta_{mix}\) is the mass-weighted \(c^*(MR_i)\) over \(c^*(MR)\), with \(c^*\) from CEA at the engine's Pc.

**E_m is an input.** No Rupe correlation for liquid/liquid ox-centred swirl coax is held (Burick CR-120936 and Hulka and Schneider 1993 are missing primaries). The default 0.945 is the cold-flow uni-element value of 94-95 % reported for liquid/liquid swirl coax in Hulka and Jones 2010 (NTRS 20100034924, text). It is a cold-flow number for one element. Hot-fire inter-element mixing is not covered.

**Above the critical pressure.** LOx (50.5 bar) and IPA (47.6 bar) have no latent heat at TC-A's 60 bar. B is then evaluated at 0.9 \(p_{\mathrm{crit}}\). The latent heat there is larger than the real one, so the vaporisation the model gives is slower than the real one. This makes it a bound on vaporisation, not a prediction.

Gas properties (k, \(c_{p}\), μ) are CEA frozen chamber values. Nothing is fitted to a \(c^*\) measurement.

## Validation

Held measured \(\eta_{c^*}\) with element geometry exists for one case in the class of the model.

| Data | Element | Scored? |
|---|---|---|
| E4 fires 3 and 4 (BSEP, LOx/IPA, 5 ox-centred bi-swirl elements, 14-20 bar) | in class | yes, n = 2 |
| E4 fires 1 and 2 | in class | listed only: fire 1 has a 15 % IPA flowmeter leak (mf and O/F wrong), fire 2 has the LOx surge in its window |
| Hulka and Jones 2010 (LOx/LCH4, 40 swirl-coax elements, 18-26 bar) | in class | no: \(c^*\) is stated as ranges (90-91 and 95-96 %), the fuel gap and the per-test Pc and O/F are not given |
| R2S 2026 engines (impinging and unrecorded elements; reduced \(\eta_{c^*}\) from 0.82 to above 1) | impinging or unknown | no, element not recorded or \(\eta_{c^*}\) above 1 (throat area or Pc basis) |
| Pavli 1979 (LOx/RP-1, impinging, 41 bar) | impinging | no |

Other teams' hot-fire data were checked internally and are not published. No impinging-element drop-size or mixing model is implemented, so those fires are out of the model's range, not failures of it.

**E4** (`data/validation/injector_cstar_e4.csv`). Inputs are as measured: Pc, O/F, flows, ΔP, IPA and LOx temperature, drawing geometry (`tools/validate_injector_swirl_e4.py`), CAD chamber (L* 0.805 m, \(L_{\mathrm{eff}}\) 0.130 m, CR 6.17). Measured \(\eta_{c^*}\) is the recorded \(c^*\) over the project CEA \(c^*\)(Pc, O/F) at ε 3.81. The \(c^*\) is referenced to the wall static tap; its instrument uncertainty is unknown and none is attached.

| Fire | Pc (bar) | O/F | \(\eta_{c^*}\) measured | \(\eta_{c^*}\) predicted | \(\eta_{\mathrm{vap}}\) | \(\eta_{\mathrm{mix}}\) | Residual (points) | SMD LOx / IPA (µm) | L95 LOx (mm) | Scored |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 12.5 | 1.59 | 0.609 | 0.998 | 1.000 | 0.998 | +38.9 | 73.9 / 46.6 | 27.8 | no |
| 2 | 15.0 | 1.94 | 0.650 | 0.999 | 1.000 | 0.999 | +34.9 | 53.0 / 40.5 | 16.6 | no |
| 3 | 14.3 | 1.59 | 0.699 | 0.998 | 1.000 | 0.998 | +29.9 | 72.9 / 41.1 | 25.7 | yes |
| 4 | 19.8 | 2.24 | 0.729 | 1.000 | 1.000 | 1.000 | +27.0 | 53.7 / 35.1 | 17.8 | yes |

Scored set: mean residual +28.5 points. All four: +27.0 to +38.9 points. The model over-predicts every fire by 27 points or more. It finds the LOx vaporised within 17-28 mm of a 130 mm chamber, and the \(c^*\) near the optimum is flat in O/F, so neither term produces a loss. The measured loss is not in the model.

The residuals are one injector, as-built dimensions read from a drawing, with a known LOx surge and fuel-flow shortfall in the E4 record. They are residuals as the data give them. They are not an uncertainty and nothing was tuned to them.

**Diagnostic only, not used.** The drop-size multiplier that would put the predicted \(\eta_{c^*}\) on the measured one is 4.0 to 5.1 across the four fires, a SMD of 260-320 µm for LOx. The \(E_{m}\) that would do it is 0.13 to 0.26, which is below any reported Rupe value. If the cause is in this model, it is more likely the drop size (a liquid-liquid coaxial sheet is not a pressure-swirl spray into gas) than the mixing. This is not established: tap bias, throat area and the E4 feed faults are other candidates.

## Hand check

A single-element vaporisation length, independent of the droplet integration. With the D² law and a drop that keeps its injection speed u₀ (the drag relaxation time \(\rho_{l}\) D²/(18 \(\mu_{g}\)) is 5-8 times the drop life, so it does), the 95 % mass vaporisation length is

L95 = u₀ t95, t95 = (1 − 0.05^(2/3)) D₀²/K = 0.864 D₀²/K.

K is evaluated at Re = 0 (upper length bound) and at the Re of the injection slip speed (lower length bound). TC-A element, 60 bar, chamber gas ρ 4.87 kg/m³:

| Propellant | D₀ (µm) | u₀ (m/s) | B | Hand L95 (mm) | Model L95 (mm) |
|---|---|---|---|---|---|
| LOx | 40.0 | 32.4 | 34 | 3.8 to 11.7 | 5.7 |
| IPA | 7.5 | 41.3 | 32 | 0.11 to 0.22 | 0.12 |

The model lands inside both brackets. The test is `test_demo_hand_check_single_element_vaporisation_length`. The lifetime of a drop at rest is also tested against D₀²/K₀ (6 %).

## Result for TC-A

TC-A: 4 elements, L* 1.2 m (\(L_{\mathrm{eff}}\) 0.24 m), \(E_{m}\) 0.945.

| | Input | Predicted |
|---|---|---|
| \(\eta_{c^*}\) | 0.94 | 0.9985 |
| \(\eta_{\mathrm{vap}}\) | | 1.000 |
| \(\eta_{\mathrm{mix}}\) | | 0.9985 |
| SMD LOx / IPA | | 40.0 / 7.5 µm (Radcliffe 33 / 6.4) |
| L95 LOx / IPA | | 5.7 / 0.12 mm of 240 mm |

The fuel is the hot jacket outlet, with low surface tension and viscosity, which is why the IPA drops are small. The prediction is above the input and above every literature value for swirl coax (0.90-0.97). Given the E4 result it is an upper estimate of what this chain can say, not a value to design to.

**L\* 1.0 to 1.4 m.** \(\eta_{c^*}\) stays at 0.9985 at every L*. A 6 mm vaporisation length leaves no L* sensitivity. The model does not say that L* 1.2 m is enough. It says L* 1.2 m is enough if the spray is within 7.8 times the Lefebvre SMD (\(\eta_{\mathrm{vap}}\) ≥ 0.99; 9.3 times for 0.95). With the drop size multiplied by 8:

| L* (m) | 1.0 | 1.1 | 1.2 | 1.3 | 1.4 |
|---|---|---|---|---|---|
| \(\eta_{\mathrm{vap}}\) | 0.964 | 0.977 | 0.986 | 0.992 | 0.997 |

A multiplier of 4 to 5, the size of the E4 diagnostic below, would still leave TC-A at \(\eta_{\mathrm{vap}}\) 1.0.

**Element count.** Elements enter only through the drop size (constant ΔP, so smaller elements give thinner films): \(\eta_{c^*}\) is 0.9985 for 3, 4, 5, 6, 8 and 12 elements, SMD LOx 44.4, 40.0, 36.9, 34.5, 31.1 and 26.9 µm. The model has no inter-element mixing term, so it cannot show the effect that count more likely has on \(E_{m}\).

**Mixing is the only lever in the model.** \(\eta_{c^*}\) with \(E_{m}\) 0.6, 0.7, 0.8, 0.9, 0.945 and 1.0 is 0.902, 0.946, 0.977, 0.995, 0.9985 and 1.000. TC-A's 0.94 corresponds to \(E_{m}\) of about 0.70 in this form (RocketIsp guidance: 0.7 below average, 0.8 average, 0.9 above average). Each 1 % of \(\eta_{c^*}\) is 2.7 s of Isp, so \(E_{m}\) 0.8 against 0.7 is worth about 8 s. \(E_{m}\) is the number to measure (cold-flow Rupe test of the printed element).

## Limits

- Fails E4 by 27-39 points. No in-class data besides E4 are held, so there is no second case.
- Drop size: pressure-swirl correlation applied to a liquid/liquid coaxial element; Lefebvre's constants and range are not checked against a primary.
- Monodisperse spray at the SMD; no size distribution.
- Vaporisation above critical pressure is a bound (latent heat at 0.9 \(p_{\mathrm{crit}}\)); chamber-state gas properties.
- \(E_{m}\) is an input from a cold-flow uni-element value.
- No back-pressure effect on the swirl film, no film cooling flow (a film fraction is excluded from the spray), no heat-loss or flow-measurement definition differences.
- Priem-Heidmann constants are not held; the generalised-length chart is not used.

## Open

- Obtain TR R-67 (Priem and Heidmann 1960) and compare the vaporised fraction against its chart.
- Obtain Burick CR-120936 and Hulka and Schneider 1993 for an \(E_{m}\) correlation of coaxial elements.
- Cold-flow Rupe and drop-size test of the printed TC-A element would replace the two largest assumptions.
- Check the E4 \(c^*\) for the tap and throat-area bias before reading the 27-39 points as all model error.
