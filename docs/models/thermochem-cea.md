---
stage: combustion
facts:
  Predicts: Ideal c*, specific impulse, chamber temperature and gas properties for a propellant pair at a chamber pressure, mixture ratio and area ratio
  features: [L01, L02]
  Known error: Within 0.07 % of RPA and within 0.3 s of a published LOx and IPA study. These are comparisons with other codes
  Not covered: Results are ideal. Combustion, nozzle and boundary-layer losses are added by other models
  Used in: "[Combustion stage](../guide/combustion.md), `bsep run`, `bsep sweep`, `bsep report`"
  Code: "`bsep_sim/thermochem/cea.py`, tests in `tests/test_thermochem_cea.py`"
---
# Ideal performance (CEA)

This model gives the performance of an engine that burns completely and expands without loss. It finds the equilibrium composition of the combustion gas with NASA's CEA2 program ([@gordon1994computer], [@mcbride1996computer]), called through RocketCEA ([@taylor2023rocketcea]). Every other stage starts from its results, which set the throat size, the propellant flow and the gas temperature that the wall sees.

<a id="method"></a>
## Equations

The chamber composition is the one that minimises the Gibbs energy at the chamber pressure, with the enthalpy of the injected propellants held fixed. The chamber is treated as infinitely wide, so the gas there is at rest. The gas then expands at constant entropy. With shifting equilibrium the composition follows the local pressure and temperature. With frozen flow it keeps its chamber value.

The characteristic velocity and the specific impulse follow from that expansion.

\[
c^* = \frac{p_c A_t}{\dot m} \tag{1}
\]

\[
I_{sp} = \frac{u_e}{g_0} + \frac{(p_e - p_a) A_e}{\dot m g_0} \tag{2}
\]

The enthalpy of each liquid is its heat of formation at a reference state plus the change to the injection state, taken from an equation of state. For IPA:

\[
h_{IPA}(T, p) = \Delta_f H^\circ_{liq}(298.15\ \mathrm{K}) + \left[ h(T,p) - h(298.15\ \mathrm{K},\ 0.101325\ \mathrm{MPa}) \right]_{EOS} \tag{3}
\]

For LOx the reference is the saturated liquid at 90.17 K.

\[
h_{LOx}(T, p) = -12979\ \mathrm{J/mol} + \left[ h(T,p) - h_{sat,liq}(90.17\ \mathrm{K}) \right]_{EOS} \tag{4}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(c^*\) | characteristic velocity | m/s | result |
| \(I_{sp}\) | specific impulse at the ambient pressure | s | result |
| \(p_c\) | chamber pressure | Pa | input |
| \(A_t\), \(A_e\) | throat and exit area | m² | area ratio is an input |
| \(\dot m\) | total propellant flow | kg/s | sizing |
| \(u_e\), \(p_e\) | gas velocity and pressure at the exit | m/s, Pa | CEA |
| \(p_a\) | ambient pressure | Pa | input |
| \(g_0\) | standard gravity, 9.80665 | m/s² | constant |
| \(h\) | molar enthalpy at the injection state | J/mol | Eq. 3 and 4 |
| \(\Delta_f H^\circ_{liq}\) | heat of formation of the liquid at 298.15 K | J/mol | table below |
| \([\;]_{EOS}\) | enthalpy change from the equation of state | J/mol | [IPA](props-ipa.md) and [oxygen](props-oxygen.md) pages |

### Propellant enthalpies

The IPA card built into RocketCEA gives the liquid the heat of formation of the gas, −272.5 kJ/mol. BSEP-Sim therefore writes its own cards. The species names on them do not occur in CEA's library, which makes CEA use the formula and enthalpy on the card.

Three calorimetric values for liquid IPA disagree by more than their stated uncertainties. No one value has been shown to be right. The design names the one to use with `ipa_dfh_source`, and `performance_spread()` runs all three.

| Measurement | Heat of formation of liquid IPA, kJ/mol | Config value |
|---|---|---|
| [@chao1965heats] | −317.02 | `chao_rossini_1965`, the default |
| [@snelson1961heats] | −318.15 | `snelson_skinner_1961` |
| [@parks1950thermochemical] | −318.74 | `parks_1950` |

The LOx value is the one CEA uses for O2(L). The equation of state of [@schmidt1985oxygen] gives −12948.6 J/mol at the same state, which is 30 J/mol higher, or about 1 J per gram of oxygen. Only a difference is taken from the equation of state, so the anchor stays consistent with CEA's product data.

Two more cards let the software run engines on other propellants.

| Propellant | Heat of formation at 298.15 K, kJ/mol | Change to the injection state |
|---|---|---|
| Liquid ethanol | −277.510, from CEA's library | [@schroeder2014ethanol] |
| N2O | +81.600 for the gas, from CEA's library | [@lemmon2006short]. The injection temperature is required, so a liquid state carries its heat of vaporisation |

Each of these two rests on a single source and has not been compared with other calorimetry. The open disagreements are listed as T-1, T-3 and T-5 in [Conflicts between sources](../sources/conflicts.md). [Propellant cards](propellants.md) covers water blends, methane and RP-1.

<a id="fuel-pressure"></a>
### Pressure of the fuel enthalpy

The enthalpy of a liquid hardly depends on pressure. Near its boiling point that is no longer true, because the pressure decides whether the fuel is a liquid or a gas. The enthalpy is kept as the fuel passes the injector, so the state that counts is the one ahead of the injector.

| `operating.fuel_p` | Enthalpy taken at |
|---|---|
| left out | 1 atm. Methane is the exception and uses the pressure ahead of the injector from 111.7 K up, until the two enthalpies are within 20 kJ/kg |
| `injector` | the pressure ahead of the injector, \(p_c (1 + \Delta p_{inj}/p_c)\) |
| a number | that pressure in Pa. A value below the chamber pressure is refused, because the fuel could not flow in |

The temperature at which hot methane returns to 1 atm depends on the pressure. It is about 395 K at 36 bar and 535 K at 72 bar. The step in specific impulse there is about 0.05 s. Exactly on the vapour line the fuel is taken as a liquid. A design without a feed block has no injector pressure drop, so the chamber pressure is used and a note says so.

The film on the wall uses the same enthalpy as the rest of the fuel when its loss of performance is worked out.

The software warns when the two states differ by more than 20 kJ/kg of fuel. RP-1 and your own propellants have no pressure term.

All engines with a stored baseline and `e4_like` were run both ways. The changes are those from 1 atm to `injector`. The LOx engines are the [designs before alpha 2](../index.md#the-demo-engine-before-alpha-2).

| Engine | Fuel at, K | Isp, s | change | c\*, m/s | change | Hot wall, K | change | Flow, % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `demo_3kN_40bar` | 293 | 226.01 | +0.04 | 1622.3 | +0.3 | 1163.5 | +0.2 | −0.02 |
| `example_1kN_50bar` | 293 | 251.42 | +0.04 | 1699.7 | +0.2 | 1790.7 | +0.4 | −0.02 |
| `example_2kN_30bar_lox_methane` | 460 | 257.72 | −0.04 | 1873.0 | −0.2 | 1313.6 | −0.1 | +0.01 |
| `example_2kN_30bar_lox_rp1` | 580 | no pressure term | | | | | | |
| `example_2kN_30bar_n2o_ethanol` | 293 | 198.04 | +0.02 | 1483.0 | +0.1 | 1181.5 | +0.1 | −0.01 |
| `example_2kN_30bar_n2o_ethanol90` | 293 | 199.04 | +0.02 | 1487.6 | +0.1 | no jacket | | −0.01 |
| `example_2kN_30bar_n2o_ipa` | 293 | 192.22 | +0.02 | 1443.9 | +0.1 | 1154.9 | +0.2 | −0.01 |
| `example_3kN_40bar_injector_cad` | 293 | 226.01 | +0.04 | 1622.3 | +0.3 | 1163.5 | +0.2 | −0.02 |
| `e4_like` | 293 | 236.73 | +0.01 | 1730.4 | +0.1 | 1555.3 | +0.1 | 0.00 |

The two N2O examples with a jacket were run at an O/F of 3.0 here. They ship at 2.5 and 2.4 now.

The demo engine with hotter fuel shows where the choice matters. IPA at 1 atm is kept as a superheated liquid up to 470 K. Above that no liquid state is left at 1 atm and the enthalpy jumps to that of vapour, although at 48 bar the fuel is still liquid.

| Fuel | Fuel at, K | Isp, s | change | c\*, m/s | change | Hot wall, K | change | Flow, % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| IPA | 293 | 226.01 | +0.04 | 1622.3 | +0.3 | 1163.5 | +0.2 | −0.02 |
| IPA | 350 | 227.47 | +0.03 | 1632.7 | +0.2 | 1173.6 | +0.2 | −0.01 |
| IPA | 400 | 229.01 | +0.01 | 1643.7 | +0.1 | 1184.2 | +0.1 | 0.00 |
| IPA | 450 | 230.74 | −0.05 | 1656.0 | −0.3 | 1196.1 | −0.3 | +0.02 |
| IPA | 470 | 231.55 | −0.14 | 1661.8 | −1.0 | 1201.7 | −1.0 | +0.06 |
| IPA | 480 | 235.35 | −3.57 | 1688.7 | −25.3 | 1227.3 | −24.1 | +1.55 |
| IPA | 500 | 235.71 | −3.08 | 1691.3 | −21.8 | 1229.8 | −20.8 | +1.33 |

Ethanol at 1 atm stops with an error above its boiling point. With `injector` the example engine on N₂O and ethanol runs with fuel at 400 K (199.7 s) and at 450 K (200.7 s).

| Published case | Printed | Fuel at 1 atm | Fuel at its own pressure |
|---|---:|---:|---:|
| LOx and IPA, vacuum Isp [@burkhardt2004evaluation] | 344.7 s | 344.43 s | 344.43 s |
| LOx and methane torch, c\* [@lawver1985ignition] | 5,631 ft/s | 5,538 ft/s | 5,538 ft/s |
| Methane at 200 K: fall of its enthalpy from the ideal gas to 60 bar [@johnson1972tables] | 253.4 kJ/kg | 2.0 kJ/kg | 253.7 kJ/kg |

The first two cases use cold liquid, so they do not tell the two choices apart. The third one does. No fired engine with hot fuel is held to compare with.

The tables are written by `python tools/fuel_pressure_table.py`.

<a id="limits"></a>
## Assumptions and valid range

| Condition | Limit | What the software does |
|---|---|---|
| IPA injection state | 255 to 600 K, up to 50 MPa. An engine run takes the enthalpy at 1 atm, so above about 470 K the value is that of vapour and the Isp reads up to 4 s high | raises an error outside it, and a flag [below 280 K](props-ipa.md#cold-fuel) |
| LOx injection state | up to 300 K and 80 MPa. Give `ox_p` together with `ox_T` | raises an error outside it |
| Combustion | complete, at equilibrium | losses enter through the c* efficiency |
| Combustion gas | mixture of ideal gases | real-gas effects at 50 to 80 bar are not captured |

### Not modelled

- Condensed carbon appears in the equilibrium result at low mixture ratio, from about O/F 0.8 down for LOx and IPA. Slow soot chemistry and the lag of the particles are not included.
- Finite reaction rates in the nozzle are a [separate loss](nozzle-losses.md).
- Droplets and other two-phase losses are not included.

## Use in the software

| Config field | Default | Effect |
|---|---|---|
| `operating.pc`, `operating.of` | required | chamber pressure in Pa and mixture ratio |
| `operating.eta_cstar` | required | c* efficiency. An input, and marked as assumed in the app until a fire gives it |
| `operating.fuel`, `operating.oxidizer` | `IPA`, `LOX` | propellant pair |
| `operating.fuel_T` | 293.15 | fuel injection temperature in K |
| `operating.fuel_p` | none | pressure of the fuel enthalpy, see [above](#fuel-pressure) |
| `operating.ipa_dfh_source` | `chao_rossini_1965` | heat of formation used for IPA |
| `operating.frozen` | `false` | `true` freezes the composition at its chamber value |

The c* efficiency multiplies both the ideal c* and the ideal specific impulse. Its square multiplies the chamber temperature that drives the [gas-side heat flux](heat-gas-side.md). For the demo engine the ideal 248.5 s becomes 231.2 s at an efficiency of 0.93, and the [nozzle losses](nozzle-losses.md) bring the delivered value to 226.0 s.

### Ideal performance of LOx and IPA at sea level

<figure class="plot" markdown>
![Ideal sea-level specific impulse of LOx and IPA against mixture ratio at 20, 40, 60 and 80 bar](../img/figures/cea-of.svg){.diagram}
<figcaption>Ideal specific impulse at sea level with the nozzle expanded to 1 atm. Shifting equilibrium, IPA at 298.15 K, LOx at 90.17 K. The dots mark the best mixture ratio.</figcaption>
</figure>

| Chamber pressure, bar | Best O/F | Area ratio for 1 atm at the exit | Isp, s | Isp with the Parks value, s | c*, m/s | Chamber temperature, K |
|---|---|---|---|---|---|---|
| 20 | 1.82 | 3.92 | 251.6 | 251.4 | 1731 | 3300 |
| 40 | 1.90 | 6.60 | 275.2 | 275.1 | 1738 | 3405 |
| 60 | 1.96 | 9.07 | 287.5 | 287.4 | 1740 | 3469 |
| 80 | 2.00 | 11.38 | 295.6 | 295.5 | 1742 | 3514 |

The mixture ratio was scanned in steps of 0.02. The values are upper bounds and no engine test has been compared with them here. The choice between the three heats of formation moves the specific impulse by 0.1 to 0.2 s, which is small next to any loss.

<a id="verification"></a>
## Verification

| Check | Result |
|---|---|
| RocketCEA's built-in LOx and IPA case, run through a card written here with the same enthalpies | identical to the last bit |
| Vacuum \(I_{sp} g_0\) against \(c^*\) times the vacuum thrust coefficient | equal to round-off |
| LOx and ethanol card at 298.15 K and 1 atm against the built-in card | c* within 0.2 % |
| N2O and ethanol card at 298.15 K and 1 atm against the built-in card | c* within 0.5 % |
| Liquid N2O at 280 K and 50 bar against the gas card | lower c*, as expected |
| [RPA on a 60 bar LOx and IPA engine](../verification/tca-rpa-crosscheck.md) | ideal c*, Isp and chamber temperature within 0.07 % |

A published study of LOx and IPA gives an outside benchmark ([@burkhardt2004evaluation]). Its Table 8 was computed with an earlier version of CEA at 1.034 MPa and an area ratio of 40, with liquid IPA at −317 kJ/mol.

| Quantity | Published | BSEP-Sim |
|---|---|---|
| Mixture ratio at the highest vacuum Isp | 2.03 | 2.03 |
| Vacuum Isp there | 344.7 s | 344.43 s |
| Chamber temperature | 3266 K | 3260 K |

A pass limit of ±0.5 s was fixed before the code was written. The study does not state its LOx enthalpy, and its thermodynamic data are older than those of CEA2. The difference of −0.27 s has been left as it is.

### Shifting and frozen expansion side by side

`bsep sweep CONFIG --kind of --frozen both` and the O/F study in the app give both. Shifting lets the composition follow equilibrium all the way to the exit and is the upper bound. Frozen keeps the chamber composition and is the lower one. The [reaction-rate loss](nozzle-losses.md) places a real nozzle between them.

The same 39 cases were solved again with Cantera 3.2.0, a separate equilibrium solver with its own property file (`nasa_gas.yaml`, NASA TM-4513 polynomials, where CEA uses the later nine-term fits). Both start from the same reactant enthalpies. LOx with IPA, methane and RP-1, two or three mixture ratios each, 20 to 80 bar, area ratio 4 to 60. `tools/validate_expansion.py`, stored in `data/validation/expansion_shifting_frozen.csv`.

| Quantity | Mean difference | Largest difference |
|---|---|---|
| vacuum Isp, shifting | +0.012 % | +0.032 % |
| vacuum Isp, frozen | +0.035 % | +0.056 % |
| c*, shifting | +0.022 % | +0.035 % |
| c*, frozen | +0.031 % | +0.047 % |
| shifting Isp less frozen Isp | | 0.16 s |

Cantera solves the chamber at fixed enthalpy and pressure, expands at fixed entropy, finds the throat as the greatest mass flux, and finds the exit from the area ratio. None of that code is shared with CEA. The check covers the solver and the property data. It does not cover the assumption of chemical equilibrium or a real engine. Cantera is needed only to repeat the check and is not a dependency.

## Validation

No measured data are compared with this model directly. An engine test measures the delivered c\*, which includes the combustion loss. The ratio of the measured to the ideal value is the c\* efficiency, and [After the fire](test-day.md#after-the-fire) works it out from test data.

## References

<!-- references -->

## Change history

| Date | Change |
|---|---|
| December 2026 | Page rewritten. Figure added. |
