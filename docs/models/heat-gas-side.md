# Gas-side convective heat transfer (Bartz 1957)

!!! note "Gas-side basis, 2026-12-17"
    The TC-A design takes its heat load from measured JPL nozzle runs (a ratio table, `gas_side.ratio_table`) from the convergent to the exit, with gas radiation on. The barrel part comes from CFD that has been withdrawn and will change. The 2.3 times less heat case below is an injector and near-wall assumption seen on other teams' engines. It is not a property of clean gas.

**Code:** `bsep_sim/heat/bartz.py`.
**Tests:** `tests/test_heat_bartz.py`.
**Verification script:** `tools/verify_bartz.py`.
**Validation script:** `tools/validate_bartz_aerojet.py`, which writes `data/validation/bartz_aerojet_ethanol_residuals.csv`.

**Status: implementation VERIFIED. Held-out validation on LOX/ethanol and GOX/ethanol calorimeter data (13-26 bar) shows systematic over-prediction outside the throat circuit. UNVALIDATED for TC-A conditions:** every validation run but one is in the laminarising regime by the SP-8124 criterion, and TC-A will run fully turbulent at 30-80 bar. No uncertainty band is assigned for TC-A.

## Model

D. R. Bartz, "A Simple Equation for Rapid Estimation of Rocket Nozzle Convective Heat Transfer Coefficients", *Jet Propulsion* 27(1):49-51, 1957, doi:10.2514/8.12572. Local copy: `data/external/library/bartz1957/` (publisher copyright, internal only). Extraction notes: [sources/hotgas/bartz1957](../sources/hotgas/bartz1957.md).

Eq. 7:

h_g = [C / D\*^0.2 · (μ^0.2 c_p / Pr^0.6)₀ · (p_c g / c\*)^0.8 · (D\*/r_c)^0.1] · (A\*/A)^0.9 · σ

Eq. 5, the property-variation factor, with T_am = (T + T_w)/2, ρ ∝ 1/T and μ ∝ T^ω:

σ = 1 / ( [½ (T_w/T₀)(1 + (γ−1)/2 M²) + ½]^(0.8 − ω/5) · [1 + (γ−1)/2 M²]^(ω/5) ), with ω = 0.6.

- **C** = 0.026, the 1957 value. Bartz obtained it by matching the throat value of his 1955 boundary-layer solution (case 2a). His later value 0.0225 (CR-62615, 1965) is carried as a published alternative; neither is tuned.
- **SI form.** The equation is dimensionally homogeneous. With p_c g/c\* written as the throat mass flux G\* = ṁ/A\*, SI inputs give W m⁻² K⁻¹ with the same C. The verification below checks this conversion against a printed English-unit example.
- **Properties.** μ, c_p and Pr are evaluated at the stagnation state. Bartz's own fallbacks, Eq. 8 (Pr = 4γ/(9γ−5)) and Eq. 9 (μ ∝ M^0.5 T^0.6), are coded but not used by default. The default for combustion gas is CEA frozen chamber transport. Bartz states that predictions are too low when there is recombination at the wall, which implies frozen (non-reacting) properties. The validation confirms this: CEA equilibrium c_p over-predicts by 200-500 %.
- **Driving temperature.** Bartz 1955 Eq. 31 defines h_g = q_w/(T₀ − T_w). The 1957 note reduces measured data with T₀ = T_c,theory × η_c\*². Huzel & Huang (SP-125 Eq. 4-10) use T_aw − T_wg instead. Both are coded; `driving="T0"` is Bartz's definition.
- **Validity as stated.** Turbulent attached flow; convergent and divergent half-angles within 50 % of 30° and 15°; D\*/r_c not above about 3. The code raises an error when D\*/r_c > 3. Bartz states predictions will be low with strong gas radiators, wall recombination or high-frequency instability, and high with solid deposits or incomplete combustion. No numerical accuracy is stated.
- **Laminarisation screen.** NASA SP-8124 (Ewen & Evensen 1977) gives the acceleration parameter K = μ_e/(ρ_e u_e²) du_e/dx, with laminarisation expected at K ≥ 3.3e-6 (eq. 4, after Kays and Moretti-Kays). At the throat, K·Re_D = 2[2r_t/(R_u(γ+1))]^0.5 (eq. 5b). This is coded as `acceleration_parameter_throat` and used as a regime flag only. SP-8124 says laminarisation lowers the local Stanton number 2-3x below the turbulent value; Eq. 7 assumes a turbulent layer.

Not modelled here: radiation, film cooling, carbon deposits, injector near-field effects, and boundary-layer development (Eq. 7 has no history; for example, h is constant along a cylindrical barrel). The [integral boundary-layer model](heat-gas-integral.md) (`gas_side.model: integral`) marches the layer from the injector face and does include history.

### Heat-load basis in the app

Cooling has a Heat-load basis selector. Each option is a config patch and the page reruns: as in this design (clean-gas JPL table with the silica layer), no silica layer (the same table, `deposit` removed), 2.3x less heat (`gas_side.scale` 0.247, table and `deposit` removed) and integral boundary layer (`gas_side.model: integral`, table removed; unvalidated at the injector end). The roughness block is kept in every option. Any option other than the design is a what-if until "Make this the design" is pressed, and the stage pill names the basis next to the margin to the hot-wall limit.

## Verification

`tools/verify_bartz.py`:

**Huzel & Huang SP-125, Sample Calculation 4-3** (PDF pp. 111-113, image-checked). The printed English-unit inputs are converted to SI, Eq. 7 is evaluated in SI, and the result is converted back:

| Case | Computed bracket (Btu/in² s °F) | Printed | Deviation | Printed precision |
|---|---|---|---|---|
| A-1 LOX/RP-1, 1000 psia | 0.00273 | 0.0027 | +0.96 % | 2 s.f. |
| A-2 LOX/LH2, 800 psia | 0.00386 | 0.00385 | +0.31 % | 3 s.f.; their factor 0.0828 is itself rounded |

The σ values SP-125 read off its chart (Fig. 4-24) agree with Eq. 5 to within −1.3 to +2.7 %, which is chart-reading precision.

**Bartz 1957 Fig. 1.** The "Equation 7" curve was digitised at the labelled stations, with the plotted T_w/T₀ curve read at the same stations. The data are in `data/extracted/hotgas/bartz1957_fig1_eq7_curve_digitised.csv`, and the inset conditions were used as inputs. The throat value is reproduced to −1.2 %. The other stations deviate by −4.0 to +6.1 %. The largest deviation is at A/A\* = 4.35, where the curve is steep and the station's x-position dominates the reading error. Bartz evaluated the curve on the actual contour, while the labels give section-centre area ratios.

## Validation: Aerojet LOX/ethanol and GOX/ethanol calorimeter (held out)

**Data.** NASA CR-171714 Vol. II (Michel, Schoenman et al., Aerojet 1983, NTRS 19840003250). A water-cooled copper calorimeter with nine circuits, 8.7 in L′, contraction ratio about 4, and A\* = 2.20 in². Series V uses a 40-element EDM OFO triplet; Series VI a 45-element platelet PAT. GOX/ethanol tests used the same chamber. Extraction notes: [sources/hotgas/19840003250](../sources/hotgas/19840003250.md). No value from these data was used to set any input.

**Pre-registered choices** (written into the script header before the first run):

- **Geometry.**
  - D\* = 1.674 in, from the stated 2.20 in²; this is also what the report's c\* uses.
  - Throat radius of curvature r_c = 0.850 in, read from the chamber drawing (Fig. 34, sheet 2). The scan is poor; ".850 R" could be read as ".550 R". Contour closure with the legible 1.700 in upstream radius, 30° cone and 2.160 in convergent length gives 0.87-0.89 in, which supports 0.850. Choosing 0.55 would raise h by 4.5 %.
  - Station area ratio from the source's printed circuit-mean diameters. C-2, C-1 and D-1 use the subsonic branch; D-2 and D-3 the supersonic branch. Aerojet's own tabulated T_e puts D-1 on the subsonic side.
- **Operating point.** Measured Pc (injector-face tap), engine MR and total flow are used, with G\* = ṁ/A\*. Following Bartz's own practice, T₀ = T_c,CEA (c\*_meas/c\*_CEA)², where c\*_meas = Pc A\*/ṁ.
- **Gas.** CEA2 built-in cards (O2(L) at 90.18 K or O2 gas at 298.15 K; C2H5OH(L), −66370 cal/mol), with frozen chamber transport and chamber γ_s.
- **Wall.** T_wg = 1000 R. This is the source's stated assumption; the wall temperature was not measured.
- **Rows.** No-film samples only. Excluded: film-cooled rows; GOX cold-propellant tests 141 and 142, whose injection states are outside the card set and where liner damage was reported at test 141.
- **Scored region.** Nozzle circuits C-2 to D-3. Barrel and resonator circuits are reported but not scored: Eq. 7 has no injector or boundary-layer-history model, and the PAT injector's head-end flux is near zero ("blowapart").

**Results** (deviation = q_pred/q_meas − 1, base model):

| Dataset | Region | n | AAD % | Bias % | Range % |
|---|---|---|---|---|---|
| LOX/ethanol EDM OFO | nozzle | 20 | 20.8 | +18.0 | −12.8 to +42.7 |
| LOX/ethanol PAT platelet | nozzle | 30 | 60.6 | +60.6 | +0.5 to +111.7 |
| GOX/ethanol (5.9-19.9 bar) | nozzle | 30 | 38.9 | +38.5 | −6.0 to +96.5 |
| LOX/ethanol EDM OFO | barrel/head | 16 | 9.2 | +0.7 | −14.2 to +47.1 |
| LOX/ethanol PAT platelet | barrel/head | 19 | 860 | +860 | head-end flux near zero (injector) |
| GOX/ethanol | barrel/head | 24 | 19.6 | +10.6 | −24.3 to +70.4 |

By station in the nozzle (bias %):

| Station | EDM OFO | PAT | GOX |
|---|---|---|---|
| C-2 (convergent entry) | +20.5 | +90.7 | +26.1 |
| C-1 | +11.5 | +44.5 | +27.5 |
| D-1 (throat circuit) | −7.0 | +15.0 | +36.5 |
| D-2 (just supersonic) | +28.9 | +71.4 | +55.8 |
| D-3 | +36.3 | +81.3 | +46.8 |

**Reading.**

1. **Near the throat Eq. 7 is closest.** At D-1 it is within −13 to +35 % for LOX/ethanol. Elsewhere it over-predicts, and most strongly just downstream of the throat. Measured D-2/D-1 flux ratios are 0.49-0.65; Eq. 7 gives 0.84.
2. **Injector dependence is large.** At matched Pc and MR in the same chamber (EDM run 158 against PAT runs 163 and 169), PAT flux is 19-26 % lower from C-1 to D-3 and 34-52 % lower at C-2 and A-1. A core-flow correlation cannot represent this.
3. **Regime.** The throat acceleration parameter is 3.0e-6 to 5.7e-6 for the LOX/ethanol runs and 3.9e-6 to 12.8e-6 for the GOX runs. Only PAT run 168 (26 bar) is below the 3.3e-6 laminarisation threshold. Within the PAT series, D-1 over-prediction falls as K falls:

   | Run | Pc (bar) | K | D-1 deviation |
   |---|---|---|---|
   | 167 | 13.4 | 5.7e-6 | +35 % |
   | 163, 169 | 19.7 | 3.9e-6 | +12 %, +17 % |
   | 168 | 26.0 | 3.0e-6 | +1.5 % |

   The GOX runs below 10 bar are 29-70 % high at D-1. This matches the SP-8124 statement that laminarisation lowers the Stanton number. The report's own Fig. 15 annotation says the same ("laminar below ~150 psia, reverse transition 150-300 psia"). The stratification was added after the first run had shown the Pc trend; it uses the published threshold and adjusts nothing.
4. **Coverage.** The data therefore barely test Eq. 7 in its intended turbulent regime: one run with nine circuits.

**Sensitivity to published alternatives** (nozzle region, bias %; for information, not used to select a model):

| Variant | EDM OFO | PAT | GOX |
|---|---|---|---|
| Base (C = 0.026, T₀ driving, η_c\*-corrected T₀, frozen props) | +18.0 | +60.6 | +38.5 |
| C = 0.0225 (Bartz 1965) | +2.1 | +38.9 | +19.9 |
| T_aw driving (SP-125) | +16.5 | +58.8 | +36.8 |
| T₀ = T_c,CEA (no c\* correction) | +40.9 | +85.5 | +60.3 |
| CEA equilibrium c_p, Pr | +275 | +525 | +437 |

C = 0.0225 lowers the bias but leaves the station-to-station shape unchanged. The dominant residual is the shape error.

## Validation: JPL 30-15 nozzle, heated air (Back, Massier & Gier, TR 32-415; held out, blind)

This is a clean nozzle with no injector, no combustion and no film. The air is heated by methanol combustion upstream and treated as air. The nozzle is water-cooled, 30°/15° conical, D\* 1.803 in, r_c/r_t 2.0, contraction 7.75. The data set is 44 runs at p_t 30-254 psia (2.1-17.5 bar) and T_to 1030/1500/2000 R, with 21 heat-flux plugs (`data/extracted/hotgas/back_massier_gier1965_TR32-415_*`, typed from page images).

The authors' stated error in h is about ±8 % maximum in the throat region at the higher p_t and T_to, up to ±21 % worst case (p. 28). Above about 75 psia they call the boundary layer turbulent; below it, partially laminarised by acceleration.

Method (`tools/validate_bartz_bmg.py`, rows in `data/validation/bartz_bmg_TR32-415.csv`), with nothing fitted:
- Eq. 7 with C = 0.026 and q = h(T0 − T_w), using the measured wall temperature;
- CoolProp air stagnation transport;
- the report's class γ;
- G\* = ṁ/A\* (measured);
- 814 attached-flow stations.

| p_t band | Convergent (median q_pred/q_meas) | Throat (±) | Divergent |
|---|---|---|---|
| < 75 psia (partly laminarised) | 1.95 | 2.90 | 2.09 |
| 75-150 psia | 1.40 | 1.82 | 1.82 |
| > 150 psia (turbulent) | 1.20 | 1.81 | 1.78 |

The throat-peak ratio per run is 1.37-3.77, median 1.68. Even in the fully turbulent runs the closed form over-predicts the throat and divergent flux by about 1.8×, well outside the ±8 % data error. The report says the same of its "eq. (12) of ref. 22": up to 80 % above the data at the throat.

**Relevance to TC-A.** TC-A's throat acceleration parameter, K = 1.6e-6 at Re_D\* 6.1e5 with R_u = 4 r_t (`bartz.acceleration_parameter_throat`), lies inside this data set's range. The runs near 75 psia (K about 1.6e-6) give 1.6-1.8× at the throat.

This is independent support for what the R2S 2026 blind runs show for the jacket heat pickup (1.3-3.1×, never under). The over-prediction comes from the Bartz closed form itself. The march and the injector do not cause it.

The constant is **not** re-fitted ("predict, don't fit"). The residuals stand as held-out evidence. The TC-A design cases at reduced gas-side scale (2.3×, 3.1×) are bracketed by them. The as-built C = 0.026 case remains the conservative bound for wall temperature.

Not covered:
- air at 2-17 bar against combustion gas at 60 bar;
- T_w/T0 0.4-0.8 here against about 0.35 at the TC-A throat;
- conical against bell divergent.

## Implications for TC-A

- Eq. 7 is the only gas-side model coded. Its held-out residuals on LOX/ethanol at 13-26 bar (above) are the only evidence for an alcohol/LOx chamber, and they come almost entirely from the laminarising regime.
- At TC-A conditions (Pc 30-80 bar, larger G\*), the throat K is well below 3.3e-6, so laminarisation does not apply. Turbulent-regime accuracy for LOx/alcohol is untested. The clean-nozzle turbulent data above (TR 32-415) show Eq. 7 over-predicting by about 1.8× at the throat at an acceleration parameter matching TC-A's. Wall-temperature margins computed with Eq. 7 at full C are therefore conservative, by an amount that is not established for LOx/alcohol.
- The data show over-prediction in the divergent section and at the convergent entry. Using Eq. 7 there is conservative for wall temperature and non-conservative for coolant-side heat-pickup budgets. At the throat circuit both signs occur.

<a id="soot-layer"></a>

## Soot layer on LOX/RP-1

A `deposit` layer adds a series resistance under the Bartz coefficient, so the wall reads cooler. On a LOX/RP-1 chamber that can be the unsafe side. Seven runs of a water-cooled copper calorimeter at 4.3 MPa, with a uniform injector ([@masters1988high], NASA TP-2862), against the gas side of the suite, throat heat flux:

| Wall | Predicted against measured |
|---|---|
| Clean, the default | +19 % in the mean, from -3 to +43 % |
| Soot of 53 µm at 0.523 W/(m K), inferred on another chamber, cooled with LOX (NASA TM-88805) | -57 % in the mean, outside the limit of -13 to +35 % set before the comparison |

- **By hand.** 53 µm / 0.523 W/(m K) = 1.01 × 10⁻⁴ m² K/W. With 3590 K on one side and 555 K on the other it lets 30 MW/m² through at most. The runs measured 32 to 46 MW/m².
- **The layer does not belong to this hardware.** Its thickness was found on the LOX-cooled chamber by matching a rib temperature with a heat transfer calculation. It was not measured, and none is held for the calorimeter.
- **The clean result is partly luck.** The real wall was sooted, and the prediction misses the rise of the flux with O/F.
- **The caution.** A design with fuel RP-1, oxidiser LOX and a `deposit` gets the flag "SOOT LAYER" with these numbers. No number changes and the clean wall stays the default.

| Where | A soot layer on LOX/RP-1 reads |
|---|---|
| Cooling page | Check |
| `bsep fire`, plan, envelope | caution on the hot wall |
| Study, optimiser | within the limits but NOT CHECKED |
| Report | a REVIEW row |
| Datasheet | NOT A CLEAR PASS on the wall, NOT CHECKED on the heat flux |

The comparison was made on the branch `feat/copper-chamber-tests`.

## Leads for turbulent-regime validation

- **LaBotz, Rousar & Valler, NASA CR-165177: throat check done, not discriminating** (`tools/labotz_throat_bracket.py`, `data/validation/labotz084_throat_bracket.csv`).
  - **Case.** Test 084, 7.5-8.0 s: Pc 13.65 MPa, O/F 2.58, LOX/RP-1, D\* 6.25 cm, 13° convergence.
  - **Measured throat flux.** 108.7 MW/m² on the figure's Btu axis, or 64.3 MW/m² on its printed W/cm² axis (the unresolved ×1.69 axis conflict).
  - **Prediction.** Bartz Eq. 7 (C = 0.026, q = h(T0 − Tw)) with frozen CEA chamber transport gives 87-130 MW/m².
    - The source states neither the hot-wall temperature nor the throat radius of curvature, so the prediction is tabulated over Tw 500-1100 K and r_c/r_t 0.75-2. This is a tabulation, not an uncertainty band.
    - The prediction brackets the Btu-axis value and over-predicts the printed-axis value by 36-101 %. **No accuracy statement follows.**
  - **What the data do discriminate.**
    - With *equilibrium* chamber cp (5721 J/kg K against 2043 frozen), Bartz gives 282-419 MW/m², 2.6-6.5× either reading. Equilibrium-cp Bartz is rejected at these conditions, and the code's frozen default stands.
  - **Confounders the source names.**
    - A mixing-limited injector (E_m 0.73, fuel-rich wall);
    - possible soot roughness;
    - a throat flux about 70 % above the contractor's own design prediction.
  - **Status.** The case stays a consistency check, not a validation.
- **LaBotz, Rousar & Valler, NASA CR-165177 (remaining inputs).** LOX/RP-1 at 136 bar, D\* 6.25 cm, flux profiles digitised. Throat K is well below the threshold. Needs the propellant flow, throat radius and contour, and the stated flux-axis conflict needs resolving. Light soot was observed but no thermal barrier.
- **May & Burkhardt 1991.** LOX/RP-1 throat-circuit flux at 67-105 bar, D\* 0.51 in. Needs the throat radius and the film-coolant rate.
- **Smith 1970 (NASA TM X-61900).** AP/PBAA solid motor at 15-51 bar, with the thesis's own Bartz comparison: over-prediction of 1.3-5x, strongly time-dependent.
- **BSEP E4 (AEL, LOx/IPA, 12-20 bar).** A regen coolant energy balance would give the integrated gas-side load. It needs the coolant temperature channels reduced, and runs at c\* efficiency 0.61-0.73, so incomplete combustion dominates.
