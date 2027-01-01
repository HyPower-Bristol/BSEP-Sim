---
stage: cooling
facts:
  Predicts: Convective heat flux from the combustion gas to the chamber and nozzle wall, station by station
  features: [H01, H06]
  Known error: Over-predicts measured flux in most cases. Region medians are 1.2 to 2.9 times the measurement on JPL air data. Mean errors are +18 to +61 % on ethanol nozzle circuits
  Not covered: UNVALIDATED for LOx and alcohol above 26 bar
  Used in: "[Cooling stage](../guide/cooling.md), `bsep run`, `bsep report`"
  Code: "`bsep_sim/heat/bartz.py`, tests in `tests/test_heat_bartz.py`"
---
# Gas-side convective heat transfer (Bartz 1957)

This model gives the convective heat transfer coefficient between the combustion gas and the wall. It is the closed-form nozzle equation of [@bartz1957simple], and it is the default gas side of the [cooling march](regen-cooling.md). It sets the heat load on the wall, so its error passes straight into the predicted wall temperature.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="model"></a>
## Equations

The coefficient at a station is Eq. 7 of the paper, written here with the throat mass flux \(G^* = \dot m / A^*\) in place of \(p_c g / c^*\) so that SI inputs give W/(m² K).

\[
h_g = \left[ \frac{C}{D_*^{0.2}} \left( \frac{\mu^{0.2} c_p}{Pr^{0.6}} \right)_0 (G^*)^{0.8} \left( \frac{D_*}{r_c} \right)^{0.1} \right] \left( \frac{A^*}{A} \right)^{0.9} \sigma \tag{1}
\]

The factor \(\sigma\) corrects for the change of density and viscosity across the boundary layer (Eq. 5 of the paper).

\[
\sigma = \left[ \frac{1}{2} \frac{T_w}{T_0} \left( 1 + \frac{\gamma - 1}{2} M^2 \right) + \frac{1}{2} \right]^{-(0.8 - \omega/5)} \left[ 1 + \frac{\gamma - 1}{2} M^2 \right]^{-\omega/5} \tag{2}
\]

The heat flux uses the stagnation temperature as its driving temperature, as in Eq. 31 of [@bartz1955approximate].

\[
q = h_g \, (T_0 - T_w) \tag{3}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(h_g\) | gas-side heat transfer coefficient | W/(m² K) | result |
| \(q\) | convective heat flux into the wall | W/m² | result |
| \(C\) | constant, 0.026 | none | the 1957 paper |
| \(D_*\), \(A^*\) | throat diameter and area | m, m² | contour |
| \(r_c\) | throat radius of curvature | m | contour |
| \(A\) | local flow area | m² | contour |
| \(G^*\) | throat mass flux | kg/(m² s) | total flow over throat area |
| \(\mu\), \(c_p\), \(Pr\) | viscosity, specific heat and Prandtl number at the stagnation state, marked 0 | Pa s, J/(kg K), none | CEA frozen chamber transport |
| \(\gamma\) | ratio of specific heats | none | CEA |
| \(M\) | local Mach number | none | isentropic relation at \(A/A^*\) |
| \(\omega\) | viscosity exponent in \(\mu \propto T^{\omega}\), 0.6 | none | the 1957 paper |
| \(T_0\) | stagnation temperature | K | CEA chamber temperature times \(\eta_{c^*}^2\) |
| \(T_w\) | hot-wall temperature | K | solved by the cooling march |

Two choices in this list change the result.

- The constant is the 1957 value, obtained by matching the throat of the 1955 boundary-layer solution. The later value of 0.0225 from [@bartz1965turbulent] is selected with `gas_side_constant: bartz_1965`. Neither has been adjusted to data here.
- Frozen chamber properties are the default because the paper says predictions run low when species recombine at the wall, which implies properties without reaction. The calorimeter data agree. With equilibrium properties the mean error in the nozzle rises to between +275 % and +525 %.

The function `heat_flux` can also use the adiabatic-wall driving temperature of [@huzel1971design], with `driving="Taw"`. No config field selects it.

## Assumptions and valid range

| Condition | Limit | What the software does |
|---|---|---|
| Boundary layer | turbulent and attached | the throat acceleration parameter below can be checked by hand |
| Convergent and divergent half-angle | within 50 % of 30° and 15° | no check |
| \(D_*/r_c\) | about 3 at most | raises an error above 3 |

The paper states no numerical accuracy. It expects low predictions with strong gas radiation, recombination at the wall or high-frequency instability, and high predictions with solid deposits or incomplete combustion.

### Laminarisation

Strong acceleration can turn the layer laminar at the throat. [@ewen1977liquid] gives the acceleration parameter as \(K Re_{D_*} = 2 \sqrt{2 r_t / (R_u (\gamma + 1))}\), where \(r_t\) is the throat radius and \(R_u\) the upstream throat radius of curvature, and expects laminarisation at \(K \ge 3.3 \times 10^{-6}\). It puts the local Stanton number 2 to 3 times below the turbulent value there. The function `acceleration_parameter_throat` returns \(K\). For the demo engine it is 1.9 × 10⁻⁶ at the throat, below the threshold. In the convergent it reaches 7.9 × 10⁻⁶, and the held data show a gradual change with no step at the threshold ([laminar flow in the convergent](heat-laminarisation.md)). \(K\) falls as chamber pressure or throat size rises.

### Not modelled

- Radiation is a [separate model](heat-radiation.md) that can be added.
- Film cooling is a [separate model](heat-film.md) that can be added.
- Carbon deposits and heat transfer close to the injector are not included.
- The equation has no memory of the upstream boundary layer, so the coefficient is constant along a cylindrical chamber. The [integral boundary-layer model](heat-gas-integral.md) marches the layer from the injector face.

## Use in the software

| Config field | Default | Effect |
|---|---|---|
| `gas_side_constant` | `bartz_1957` | `bartz_1965` uses \(C\) = 0.0225 |
| `gas_side.model` | `bartz` | `integral` selects the integral boundary-layer model |
| `gas_side.scale` | 1.0 | multiplies \(h_g\) everywhere |
| `gas_side.ratio_table` | none | CSV of a coefficient ratio along \(x/r_t\), multiplies \(h_g\) |
| `gas_side.radiation` | `false` | adds H2O and CO2 radiation |
| `gas_side.roughness` | none | adds the [rough-wall factor](heat-roughness.md) |

### Heat-load basis in the app

The Cooling stage has a **Heat-load basis** choice that reruns the march with a different gas side. "As in this design" uses the design's own settings. "No silica layer" removes the wall deposit and changes nothing else, so it shows what happens when the layer fails to form. "Measured nozzle, no silica layer" also sets `scale` to 1 and adds a ratio table from a nozzle measured with heated air. On the demo engine that table lowers the heat by more than the missing layer raises it, so this choice is not a test of the layer. "2.3x less heat" sets `scale` to 0.247 and removes the ratio table and the deposit. "Integral boundary layer" changes the model and removes the ratio table. Every option except the design's own is a what-if until you press **Make this the design**.

The 2.3 times reduction comes from the coolant heating of other engines that fired. It reflects their injectors and near-wall flow, so it does not apply to clean gas.

## Verification

These checks show that the code solves the published equations.

| Check | Result |
|---|---|
| Sample calculation 4-3 of [@huzel1971design], engine A-1, LOx and RP-1, 1000 psia | +0.96 % (printed to 2 figures) |
| The same, engine A-2, LOx and LH2, 800 psia | +0.31 % (printed to 3 figures) |
| \(\sigma\) against the values that book reads from its chart | −1.3 to +2.7 %, the precision of reading the chart |
| Throat value of the "Equation 7" curve in Fig. 1 of the 1957 paper, digitised | −1.2 % |
| Other stations of that curve | −4.0 to +6.1 %, largest where the curve is steep |

`tools/verify_bartz.py` runs them.

<a id="validation-aerojet-loxethanol-and-goxethanol-calorimeter-held-out"></a>
<a id="validation-jpl-30-15-nozzle-heated-air-back-massier-gier-tr-32-415-held-out-blind"></a>
## Validation

The equation has been compared with two sets of measured heat flux. Neither set was used to choose any input. The full tables, the choices made before the first run and the sensitivity to published alternatives are on [Bartz against calorimeter data](../verification/bartz-calorimeter.md).

### Heated air in a clean nozzle

[@back1965convective] measured heat flux at 21 stations of a water-cooled nozzle on heated air. The comparison uses 44 runs and 814 stations with attached flow. The authors state an error in \(h\) of about ±8 % in the throat region at the higher pressures and temperatures, and up to ±21 % in the worst case.

<figure class="plot" markdown>
![Median ratio of predicted to measured heat flux along the JPL nozzle for three pressure bands](../img/figures/bartz-jpl.svg){.diagram}
<figcaption>Median ratio at each measuring station. The throat is at 0.60 to 0.70 of the length. Drawn from <code>data/validation/bartz_bmg_TR32-415.csv</code>.</figcaption>
</figure>

| Stagnation pressure | Convergent | Throat | Divergent |
|---|---|---|---|
| Below 75 psia, partly laminarised | 1.95 | 2.90 | 2.09 |
| 75 to 150 psia | 1.40 | 1.82 | 1.81 |
| Above 150 psia, turbulent | 1.20 | 1.81 | 1.78 |

Values are the median of predicted over measured flux. In fully turbulent flow the equation is still about 1.8 times high at the throat and beyond, far outside the measurement error.

### LOx and ethanol calorimeter

[@schoenman1983combustion] reports a water-cooled copper chamber fired on ethanol with LOx and with gaseous oxygen at 6 to 26 bar.

| Propellants and injector | Nozzle points | Mean error | Range |
|---|---|---|---|
| LOx and ethanol, OFO triplet | 20 | +18.0 % | −12.8 to +42.7 % |
| LOx and ethanol, platelet | 30 | +60.6 % | +0.5 to +111.7 % |
| Gaseous oxygen and ethanol | 30 | +38.5 % | −6.0 to +96.5 % |

- The equation is closest at the throat circuit and furthest off just downstream of it.
- In the same chamber at the same pressure and mixture ratio, changing the injector moved the measured flux by 19 to 52 %. An equation for the core flow cannot show that.
- All but one of these runs are above the laminarisation threshold. They barely test the equation in turbulent flow.

<a id="soot-layer"></a>
### Soot layer on LOx and RP-1

A `deposit` layer adds a series resistance under the Bartz coefficient, so the wall reads cooler. On a chamber burning LOx and RP-1 that can be the unsafe side. [Seven runs of a copper calorimeter](../verification/copper-chamber-tests.md) ([@masters1988high]) against the gas side of the software, heat flux at the throat:

| Wall | Predicted against measured |
|---|---|
| Clean, the default | +19 % in the mean, from −3 to +43 % |
| Soot of 53 µm at 0.523 W/(m K), inferred on another chamber | −57 % in the mean, outside the limit of −13 to +35 % set before the comparison |

- **By hand.** 53 µm / 0.523 W/(m K) = 1.01 × 10⁻⁴ m² K/W. With 3590 K on one side and 555 K on the other it lets 30 MW/m² through at most. The runs measured 32 to 46 MW/m².
- **The caution.** A design that burns RP-1 gets it for a `deposit`, for a `coating` and for a gas-side `scale` below 1, because all three cool the wall as a soot layer does. With N2O the caution says that no comparison is held. It is the flag "SOOT LAYER" with these numbers. No number changes and the clean wall stays the default.

| Where | A soot layer on LOx and RP-1 reads |
|---|---|
| Cooling page | Check |
| `bsep fire`, plan, envelope | caution on the hot wall |
| Study, optimiser | within the limits but NOT CHECKED |
| Report | a REVIEW row |
| Datasheet | NOT A CLEAR PASS on the wall, NOT CHECKED on the heat flux |

<a id="leads-for-turbulent-regime-validation"></a>
### What this means for a design

- Wall temperatures computed with the full coefficient lean high in the convergent and divergent. The size of that margin is not established for LOx and alcohol.
- At the throat circuit of the ethanol tests both signs occur, so do not count on a margin there.
- The over-prediction is on the unsafe side for a design that needs a minimum amount of heat in the coolant.
- No uncertainty band is given, because no data exist for LOx and alcohol in turbulent flow above 26 bar.

The coolant heating of four regeneratively cooled engines gives a separate check of the whole march. See [Regenerative cooling](regen-cooling.md#validation).

## Points that sit off their neighbours

`heat/pointcheck.py` marks a point of a heat table that lies further from the straight line between its neighbours than 15 % of the value on that line and four times the median miss of the table. The two thresholds are choices and are UNVALIDATED. The table is used as given. `gas_side.ratio_smooth` replaces the marked points by the line, and the run's flags say so.

## References

<!-- references -->

Source notes with the pages read and the checks made on them: [Bartz 1957](../sources/hotgas/bartz1957.md), [JPL TR 32-415](../sources/hotgas/back-massier-gier1965-TR32-415.md), [NASA CR-171714](../sources/hotgas/19840003250.md).

## Change history

| Date | Change |
|---|---|
| December 2026 | Caution for a soot layer on LOx and RP-1. |
| December 2026 | Detailed calorimeter tables moved to their own validation page. |
| 17 December 2026 | JPL TR 32-415 comparison added over all 44 runs. |
