---
stage: cooling
about:
  Code: "`bsep_sim/heat/gas_integral.py`"
  Config: "`gas_side.model: integral` (default `bartz`)"
  Tests: "`tests/test_heat_gas_integral.py`"
  Validation: "`tools/validate_gas_integral_jpl.py` writes `data/validation/gas_integral_jpl_TR32-415.csv`"
  Hand checks: "`tools/gas_integral_handcalc.py`"
---
# Gas-side heat transfer, integral boundary-layer method

This is the integral boundary-layer alternative to the [Bartz gas side](heat-gas-side.md). It follows the growth of the boundary layer along the wall, so it responds to acceleration and to the wall temperature upstream.

## Status

The model was compared with JPL TR 32-415 heated-air data, 700 stations from 36 runs, with nothing tuned. It is UNVALIDATED for combustion gas. The start of the layer at the injector face is an assumption.

The original source, Elliott, Bartz and Silver, JPL TR 32-387 (1963), was not available. The method is implemented from Bartz's description of it in Adv. Heat Transfer 2 (1965) and from the comparison method of Back, Massier and Gier (TR 32-415).

## What it does

Bartz Eq 7 gives h at a station from the local area ratio and has no history. The integral method marches the momentum thickness θ and the energy thickness φ of the boundary layer from the injector face to the exit. At each station it sees the free-stream acceleration, the change in wall radius and the wall temperature upstream. The heat flux follows from θ, φ and the local Reynolds numbers.

## Model

Axisymmetric thin boundary layer, x axial, r(x) the wall radius, edge state from one-dimensional isentropic flow (the same Mach number and mass flux as Bartz in `BartzGas`), \(\sec = \sqrt{1 + r'^2}\).


Momentum, with \(H = \delta^* / \theta\):

\[
\frac{d\theta}{dx} = \sec \frac{C_f}{2} - \theta \left[ -\frac{r'}{r} + (1 + H) \frac{U'}{U} \right]
\]

Energy, with \(\Delta T = T_{aw} - T_w(x)\). The last term is the wall-temperature history.

\[
\frac{d\varphi}{dx} = \sec \, St + \varphi \left[ \frac{r'}{r} - \frac{1}{\Delta T} \frac{d \Delta T}{dx} \right]
\]

Heat flux:

\[
q = St \, \rho_e U_e c_p (T_{aw} - T_w)
\]

\(T_{aw}\) uses the recovery factor \(Pr^{1/3}\). The driving temperature in the cooling march is therefore \(T_{aw}\), not \(T_0\).

Closures, all published values:

| Item | Form | Source |
|---|---|---|
| Shape | 1/7-power velocity and stagnation-temperature profiles, Crocco density, numerical integrals; φ/θ fixes Δ/δ and so H | Bartz 1965 Appendix B |
| Skin friction | \(C_f = 0.0256 \, Re_\theta^{-1/4} (T^*/T)^{-0.6}\), \(T^* = T_{aw}\) (default) or \((T + T_w)/2\) | Bartz 1965 Eq 35, 37 |
| Stanton | \(St = \dfrac{(\varphi/\theta)^n \, C_f(Re_\varphi)/2}{1 + 5 \sqrt{C_f(Re_\varphi)/2} \left[ Pr - 1 + \ln \frac{5 Pr + 1}{6} \right]}\), \(n = 0.1\) | Bartz 1965 Eq 38, A-7, A-8 |
| Viscosity | \(\mu = \mu_0 (T/T_0)^{0.6}\), with \(c_p\), \(Pr\) and \(\gamma\) constant at the stagnation values | Bartz 1957 Eq 9 |

H goes negative in a strongly cooled accelerating layer. The source says the same, and the model keeps the negative value.

The source states Cf within about 10 % of the Coles correlation over \(Re_{\theta}\) 400 to 15 000. The OCR of the equations in the held copy is partly garbled, so the forms above were re-derived from the stated assumptions and checked against the surviving text.

### Inputs

| Input | Default | Meaning |
|---|---|---|
| `gas_side.model` | `bartz` | `integral` selects this model |
| `gas_side.integral_n` | 0.1 | Stanton interaction exponent; the source gives 0 and 0.25 as limits |
| `gas_side.integral_cf` | `adiabatic` | skin-friction property basis, or `film` |
| `gas_side.integral_re_theta0` | 425 | \(Re_{\theta}\) at the injector face (see below) |
| `gas_side.scale`, `ratio_table`, `radiation`, `roughness`, `deposit`, `coating` | as before | applied around the integral heat flux in the same order as for Bartz |

Entrance. The layer starts at \(Re_{\theta}\) = 425, the first row of the Coles table in the source (Cf \(Re_{\theta}\) = 2.51), with φ = θ. The source gives no rule for a combustor face. The start sets the heat flux over the first centimetres (\(h\) falls roughly as \(x^{-0.2}\) from it), so it is an assumption and the TC-A results below show how much it matters.

Composition. The ratio table holds measured JPL heat flux divided by Bartz. Applied to the integral flux it counts the same data twice, so the run flags it as an UNVALIDATED combination. The roughness wrapper scales the integral q by its Norris factor. The deposit wrapper solves the surface temperature the gas sees from the integral q, which is linear in \(T_{w}\).

Wall-temperature history. The march needs T_w(x), which the cooling march produces. `engine.analysis` iterates: march the cooling circuits with the current history, set the new gas-side surface temperatures (hot wall plus q times the deposit and coating resistance), repeat until the change is under 1 K. TC-A converges in 4 passes. A flag reports how far the final wall differs from the history the layer was marched over (0.3 K for TC-A). Calls made later by the manifold sweep and by off-nominal runs use the converged history for the nominal flow.

Diagnostics. The run reports the lowest \(Re_{\theta}\) downstream of the entrance, and flags it when below 600, the value at which the JPL layers left fully turbulent flow (TR 32-415 Section VIII). The model has no transition or laminarisation closure.

## Validation

JPL TR 32-415: heated air in the water-cooled 30-15 conical nozzle, \(p_{t}\) 30 to 254 psia, \(T_{to}\) 1030, 1500 and 2000 R, 21 plugs per run. The inputs are those of the blind Bartz check (`data/validation/bartz_bmg_TR32-415.csv`): measured plug wall temperature, air transport from CoolProp at (\(p_{t}\), \(T_{to}\)), the report's γ per temperature class, G* = ṁ/A*, one-dimensional isentropic edge flow from the printed area ratios, separated stations excluded. The integral march also needs a starting layer and a wall history, and both are measured. The starting layer is the θ and φ of the traverse 1.25 in upstream of the inlet (Table B-1). The wall history is the plug thermocouple temperature. The six runs with an uncooled approach print φ as about 0, and for them the source's own start (φ = 0.001 in at the inlet) is used. Runs with no printed traverse are left out.

The method settings were fixed from the sources before the comparison: n = 0.1, adiabatic-wall properties, Blasius friction, von Karman analogy. Nothing was adjusted afterwards. The comparison is not independent of the method's authors: TR 32-415 itself compared its own version of the method with these data. It is held out of this implementation.

Mean absolute error in q, |\(q_{\mathrm{pred}}/q_{\mathrm{meas}}\) − 1|, on the same 700 stations as the Bartz check:

| Region | n | Integral MAE | Bartz MAE | Integral median \(q_{\mathrm{pred}}/q_{\mathrm{meas}}\) | Bartz median |
|---|---|---|---|---|---|
| All | 700 | 21.0 % | 73.5 % | 1.03 | 1.70 |
| Convergent (z/L < 0.543) | 282 | 21.0 % | 48.8 % | 1.02 | 1.33 |
| Throat | 107 | 31.9 % | 103.5 % | 1.19 | 1.87 |
| Divergent | 311 | 17.4 % | 85.6 % | 0.96 | 1.82 |

Stagnation pressure bands, convergent region only:

| \(p_{t}\) | n | Integral MAE | Bartz MAE | Integral median | Bartz median |
|---|---|---|---|---|---|
| below 75 psia | 77 | 38.0 % | 90.3 % | 1.36 | 1.89 |
| 75 to 150 psia | 102 | 16.6 % | 46.2 % | 1.04 | 1.40 |
| above 150 psia | 103 | 12.6 % | 20.4 % | 0.91 | 1.18 |

By group: the 579 stations with a measured φ give MAE 21.8 % (Bartz 78.8 %); the 121 stations of the uncooled-approach runs give 17.6 % (Bartz 48.4 %). 65 % of the integral predictions fall within ±21 %, the authors' stated worst-case error in the measured h, against 13 % for Bartz. By temperature class the MAE is 18.1, 20.6 and 28.8 % for 1030, 1500 and 2000 R.

Sensitivity to the source's alternatives, reported and not selected: n = 0 gives MAE 20.6 % (convergent median 0.94), n = 0.25 gives 32.6 %, film-temperature properties give 36.6 %. TR 32-415 reports n near 0 above 75 psia; that finding is from the same data, so n = 0.1 stays as the published value.

### Does it reproduce the lower flux in the convergent?

Partly. Over the whole convergent region the integral method brings the median ratio from 1.33 (Bartz) to 1.02, and the MAE from 48.8 % to 21.0 %. It is lower than Bartz at 77 % of the convergent stations. The reduction comes from the energy thickness: in the accelerating, cooled flow φ grows to several times θ, which lowers St through the \(Re_{\varphi}\) dependence and the (φ/θ)^n factor. Bartz Eq 7 has no such history.

At \(p_{t}\) below 75 psia the method still over-predicts the convergent flux by a median 36 % (Bartz 89 %). The per-run medians there run from 1.17 to 1.59. That remainder is the size expected from laminarisation or reverse transition, which no turbulent closure contains. The data do not isolate it: runs with minimum \(Re_{\theta}\) above 1000 (for example run 266, minimum 1278, median ratio 1.48) are over-predicted as much as the runs that fall below 600 (run 293, minimum 525, ratio 1.17; run 315, minimum 551, ratio 1.51). Whether the remaining excess at low pressure is laminarisation is therefore still untested here. For TC-A the question does not arise in the convergent: \(Re_{\theta}\) is above 600 beyond x = −245 mm and above 2000 from x = −150 mm to the exit.

## Hand checks

`tools/gas_integral_handcalc.py`.

1. Shape constants, constant density, equal thicknesses: θ/δ = 0.097222 (7/72), δ*/δ = 0.125 (1/8), H = 1.285714 (9/7). The numerical integrals match the closed forms to 1e-9.

2. Flat-plate limit against Colburn. With no gradients, dθ/dx = Cf/2 = 0.0128 \(Re_{\theta}\)^−1/4 integrates to \(Re_{\theta}\) = (1.25 · 0.0128)^0.8 \(Re_{x}\)^0.8, which gives Cf/2 = 0.0293 \(Re_{x}\)^−0.2 against the textbook 0.0296. The marched Cf/2 is within 1.5 %. Colburn gives St = (Cf/2) Pr^(−2/3). The model uses the von Karman analogy, which at Pr 0.72 is 9 % below Colburn at equal Cf; with the \(Re_{\varphi}\) and (φ/θ)^n terms the hand value is 0.89 of Colburn. Marched against Colburn at \(Re_{x}\) 3e5, 1e6 and 2.4e6: 0.904, 0.885, 0.875. Marched against the hand evaluation of the von Karman form from the same φ/θ: 1.0000 at all three.

3. Throat value against Bartz Eq 7. The integral throat flux is about 0.6 of Bartz in every comparison:

| Case | Integral over Bartz at the throat |
|---|---|
| JPL air, held-out throat plugs (median of \(q_{\mathrm{int}}/q_{\mathrm{Bartz}}\), 107 stations) | 0.61 |
| Bartz 1955 Table 3 sample nozzle, the case Eq 7's constant was matched to, same two-resistance water-cooled wall | 0.66 (film-temperature option 0.82) |
| TC-A at the design point, same gas-side wall temperature | 0.57 to 0.61 |

The 1955 case, for Bartz's own integral solution: printed peak \(h_{g}\) = 2.60e-3 Btu/(in² s °F) (case 2a, read from Fig 4 to about ±0.05e-3). Eq 7 at the throat gives 2.39e-3 (0.92 of printed). The integral method gives 1.58e-3 (0.61), or 1.96e-3 (0.75) with film-temperature properties. The 1965 chapter says its iterative solution lowers the 1955 peak by about 15 %, so some of the gap is the revision of the method. On the JPL air data the lower throat value is the closer one (median 1.19 against 1.87 for Bartz). On a combustion-gas case it sits 25 to 40 % under Bartz's own 1955 solution, and nothing held shows which is right at TC-A's conditions. The model can under-predict the throat flux for combustion gas. This is why the TC-A throat peak below is not a safe-side number.

## TC-A result

TC-A with `gas_side.model: integral` and `ratio_table` removed (the ratio table already holds the measured JPL flux; see Composition). The roughness finish to x = +20 mm, the 30 µm silica deposit and gas radiation are unchanged. Wall limit 1255 K.

| Gas side | Peak hot-wall T | Where | Hot-wall T at the injector end (x = −253 mm) | q max |
|---|---|---|---|---|
| Design basis: Bartz × JPL measured ratio table | 1242.8 K | x = −252.6 mm, injector end | 1242.6 K | 11.78 MW/m² |
| Bartz alone | 1340.5 K | x = 0.0 mm, throat | 1114.9 K | 14.79 MW/m² |
| Integral, n 0.1, adiabatic, \(Re_{\theta 0}\) 425 | 1222.8 K | x = −2.1 mm, just upstream of the throat | 1156.2 K | 12.05 MW/m² |
| Integral, \(Re_{\theta 0}\) 100 | 1284.6 K | x = −254.7 mm, injector end | 1284.6 K | 12.10 MW/m² |
| Integral, \(Re_{\theta 0}\) 1500 | 1212.7 K | x = −2.1 mm | below peak | 11.85 MW/m² |
| Integral, n 0 | 1183.2 K | x = −2.1 mm | below peak | 11.29 MW/m² |
| Integral, film-temperature properties | 1244.5 K | x = −2.1 mm | below peak | 12.66 MW/m² |
| Integral × ratio table (double count, not independent) | 1297.1 K | x = −254.7 mm | 1290.8 K | 9.95 MW/m² |

Layer at the default settings: \(Re_{\theta}\) 437 at the face, 620 at x = −245 mm, 2807 at −100 mm, 3120 at the throat; φ/θ 1.0 at the face, 1.1 in the barrel, 5.3 at the throat; H −0.7 at the throat. The wall history converged in 4 passes with a final miss of 0.3 K.

Integral over Bartz heat flux at the same gas-side surface temperature: 1.12 at the face, 1.01 at x = −245 mm, 0.79 at −200 mm, 0.60 over the barrel, 0.58 at the throat, 0.48 at +20 mm, 0.43 at +60 mm.

What it implies for the injector-end peak (1242.8 K against 1255 K):

- With the integral gas side the limiting point moves from the injector end to just upstream of the throat. The peak is 1222.8 K, 32 K under the limit, and the injector end reads 1156 K, 99 K under.
- The integral march does not reproduce the injector-end excess of the design basis. That excess comes from the ratio table, whose barrel part is a CFD value of 1.54 times Bartz at the hottest inlet turbulence. A boundary layer growing from the face has no such excess. The march does not confirm the injector-end peak and does not refute it; it contains no near-wall mixture or injector effect.
- The injector-end value depends on the entrance assumption. \(Re_{\theta 0}\) of 100 puts the injector end at 1284.6 K, over the limit, and 1500 puts it below the throat. No held data fixes the start of a layer at a combustor face.
- The throat peak of 1222.8 K is 26 K above the design basis there (1197 K, measured JPL ratio) and about 120 K below Bartz alone. Given the throat comparison above, the integral throat flux can be low for combustion gas, so the margin to the limit is not a validated number.
- Net: a boundary-layer-growth model puts the TC-A limit at the throat entrance with 32 K margin and leaves the injector-end question to the near-wall gas, the A2 item in the upgrades list.

## Limits

- Turbulent closures only; no laminarisation, transition, or roughness effect on the boundary-layer growth (the roughness factor is applied to q afterwards).
- Edge flow one-dimensional; JPL measured wall pressures were not used, so two-dimensional throat effects are absent, as in the Bartz check.
- Frozen chemistry; constant \(c_{p}\), Pr, γ at the stagnation values; μ ∝ T^0.6.
- The held copy of Bartz 1965 has garbled equation OCR; Coles' full correlation (Appendix A) is replaced by the Blasius form the source gives as its approximation.
- The off-nominal and manifold sweeps use the nominal wall history.
- The hand calculation in the validation module (`validation/handcalc.py`) reproduces Bartz only, and is switched off for the integral model.
