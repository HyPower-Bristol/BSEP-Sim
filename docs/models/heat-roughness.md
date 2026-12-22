---
stage: cooling
about:
  Code: "`bsep_sim/heat/roughness.py`; config `gas_side.roughness` (off by default)"
  Tests: "`tests/test_heat_survival.py`"
  Hand checks: "`validation/handcalc.py`, group \"Survival options\""
  Source notes: "[hot-wall roughness](../sources/hotgas/hot-wall-roughness.md)"
---
# Hot-gas-side wall roughness

This option raises the gas-side heat transfer coefficient to account for a rough hot wall, such as an as-printed surface.

## Status

The option is off by default and is UNVALIDATED for combustion gas. The sources cover heated air (TM X-52864) and hydrogen and oxygen in copper chambers (EUCASS 3996). Do not use it for design numbers.

## Model

The Bartz coefficient is multiplied by a rough-wall factor, per station:

\[
F = \frac{h_{rough}}{h_{smooth}} = \left( \frac{f_{rough}}{f_{smooth}} \right)^{n}, \qquad n = 0.68 \, Pr^{0.215}
\]

The ratio \(f_{rough}/f_{smooth}\) is capped at 4.

f is the Darcy friction factor from the Colebrook equation for a pipe of the local diameter D = 2r, at \(Re_D = (\dot m / A) D / \mu_0\) (Bartz's stagnation viscosity, the free-stream basis of the source notes) and ks/D. Pr is the Bartz stagnation Prandtl number. The exponent and the cap are the secondary-source textbook form already used for the coolant-side sensitivity in an internal recreation script; **the Norris primary (ASME 1971) is not held**. Dipprey and Sabersky 1963 is not implemented: the primary is not held, and the open secondary (Peeters and Sandham 2019, Eq. 22, CC BY, `data/external/roughness-hotgas-2026-12/tudelft_dns_grit_2018/`) does not define its constant \(k_{f}\) in the text. That paper also says the Dipprey-Sabersky relation "yields an unsatisfactory result at k+ = 0", which is why a smooth cut-off is needed anyway.

### Smooth criterion (`smooth_below`)

\[
k_s^+ = \frac{k_s}{D} \, Re_D \sqrt{\frac{f_{rough}}{8}}
\]

This is the free-stream basis of the source notes, \(\rho U / \mu\) at the local flow with \(u_\tau = U \sqrt{C_f / 2}\).

| option | rule | source |
|---|---|---|
| `nikuradse_5` (default) | F = 1 if ks+ < 5 | textbook Nikuradse limits (5 smooth, 70 fully rough); not from a held source |
| `boldman_20` | F = 1 if ks < the sublayer height, y+ = 20, i.e. ks+ < 20 | Reshotko, Boldman, Ehlers 1970 (NASA TM X-52864), Eq. 9; the authors call the criterion "not well defined" |
| `none` | Colebrook ratio only | continuous, never exactly 1 for ks > 0 |

The step at the threshold is real in the model (F jumps from 1 to the Colebrook value). At TC-A's throat ks+ = 17.8 at 10 um, 49 at 25 um, 108 at 50 um.

### Inputs

`ks` (equivalent sand grain), or `k_rms`, or `ra`. `k_rms` and `ra` are converted with Flack and Schultz 2010 (J. Fluids Eng. 132, 041203) Eq. 27: \(k_s = 4.43 \, k_{rms} (1 + Sk)^{1.37}\). Their Table 1 shows the conversion over-predicts ks by +113 % and +106 % at \(k_{\mathrm{rms}}\) 2.5 and 5.0 um and under-predicts by 28 % at 26.4 um. At 8 to 15 um the size and sign of the error are unknown, and the skewness of printed walls is unknown (default 0), so a converted ks is an assumption of unknown size. Ra to \(k_{rms}\) uses \(\sqrt{\pi/2} \, Ra\), exact for Gaussian heights only. Example: Ra 13.5 um (the coolant-side figure used as a stand-in, TC-A's hot wall is unmeasured) gives \(k_{\mathrm{rms}}\) 16.9 um and ks 75 um at Sk = 0.

`finished_from` / `finished_to` mark a region treated as smooth (ks = 0), e.g. a machined or polished convergent-to-throat.

## Validation against Boldman 1970 (TN D-5887), held out

`tools/boldman_roughness_1d.py`, output `data/verification/boldman_roughness_1d.csv`. The model is compared against measured h(rough)/h(smooth) at the same station, stagnation pressure and inlet condition. The data are air at 30, 75 and 300 psia; rms roughness 3.0, 4.4 and 8.3 µm; cooled and adiabatic inlets; 14 stations each.

Nothing in the model was set from these data:
- ks comes from Flack-Schultz Eq 27 at skewness 0, since the paper gives no skewness.
- Re uses the model's own free-stream basis.

**At 300 psia** (turbulent, ks+ 14–210, the case nearest a rocket throat), F/measured by region:

| Stations | Mean | Range | Reading |
|---|---|---|---|
| 2–5, convergent inlet, acceleration K > 3.3e-6 | 0.88 | 0.57–1.19 | under-predicts |
| 6–7, convergent, not laminarisation-prone | 0.77 | 0.63–0.91 | under-predicts |
| 8–10, throat | 1.24 | 1.08–1.34 | over-predicts (conservative) |
| 11–15, divergent | 1.24 | 1.04–1.37 | over-predicts (conservative) |

The model over-predicts the roughness penalty where the gas is fast and under-predicts it where the gas is slow.

The under-prediction is largest at stations 6–7, which are not laminarisation-prone. So a smooth reference partly laminarised by acceleration does not explain it.

At 30 and 75 psia the measured ratios reach 2.9–3.7: roughness trips a laminar boundary layer. The model has no laminarisation and reads 1.1–1.4 there. That regime is not TC-A's.

The smooth criterion matters little at 300 psia. Mean F/measured − 1 over all stations:

| Criterion | Mean F/measured − 1 |
|---|---|
| Nikuradse 5 | +0.07 |
| Boldman 20 | +0.04 |
| None | +0.07 |

These held-out residuals are the model's error band for design use.

The CFD check of the same data did not meet its own smooth-wall test, so it does not validate or refute the model ([external benchmark checks](../verification/external-benchmark-checks.md), section 7).

## Outputs

Summary keys `gas_rough_ks`, `gas_rough_F_max`, `gas_rough_F_throat`, `gas_rough_ks_plus_max`, `gas_rough_ks_plus_throat`. Flags: one with the inputs and the UNVALIDATED statement, one with the throat regime (hydraulically smooth / transitionally rough / fully rough) and the Boldman threshold in um. `EngineResult.rough_gas.profile(x)` gives F, ks+ and the friction ratio along the wall.

## Hand calculation and what the numbers do and do not show

At the TC-A throat (D 16.4 mm, \(Re_{D}\) 6.5e5, Pr 0.64) the model gives F = 1.25, 1.42, 1.59 for ks 10, 25, 50 um. The pending CFD sweep (SA model, coarse) gives throat +43, +66, +77 %; nothing here was tuned to it, and the model is below it at every point, as expected for a pipe analogy that omits acceleration and the cold-wall effect. The hand calc (Haaland in place of Colebrook, same exponent) agrees with the code within 1 % at the throat; it checks the implementation, not the model.

**Model-form limits (not uncertainties):** pipe-friction analogy on an accelerating nozzle boundary layer; no laminarisation (TM X-52864 finds roughness has no effect in the laminarising regime, and TC-A's \(Re_{D}\) sits at the bottom of their range); no wall-viscosity factor in ks+ (it would raise ks+ by about 2 at a 1300 K wall, mine, not sourced); no roughness growth in service (EUCASS 3996 sees +12 to +24 % heat load growth in copper chambers); coolant-side roughness is a separate input and unchanged.
