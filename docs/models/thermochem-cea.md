# Ideal performance: CEA with sourced reactant cards

**Code:** `bsep_sim/thermochem/cea.py`.
**Tests:** `tests/test_thermochem_cea.py`.

## Method

The solver is NASA CEA2: Gordon and McBride, NASA RP-1311 Parts I and II (1994, 1996). It is called through RocketCEA 1.2.3, which compiles the CEA2 Fortran source and its `thermo.inp`.
- **Chamber:** Gibbs-energy minimisation at the assigned enthalpy and Pc, for an infinite-area chamber.
- **Expansion:** isentropic, either shifting equilibrium (`frozen=False`) or frozen at the chamber composition.
- **Physics:** ideal-gas mixture with no kinetics. Real-gas effects at 50-80 bar are not captured (RP-1311 Part I).

**Reactant cards are built here.** RocketCEA's built-in "Isopropanol" card uses the gas-phase $\Delta_f H$ (−272.5 kJ/mol) for a liquid ([conflict T-3](../sources/conflicts.md)), so it is not used. Card species names are chosen so that they do not appear in `thermo.inp`. CEA therefore takes the formula and the assigned enthalpy from the card.

**Liquid IPA:**

$$h = \Delta_f H^\circ_{liq}(298.15\,\text{K}) + [h(T,p) - h(298.15\,\text{K}, 0.101325\,\text{MPa})]_{EOS}$$

- The sensible term comes from the Scalabrin-Stringari EOS ([IPA properties](props-ipa.md)).
- Three calorimetric $\Delta_f H^\circ_{liq}$ primaries disagree beyond their stated uncertainties ([conflict T-1](../sources/conflicts.md)):

| Primary | $\Delta_f H^\circ_{liq}$ (kJ/mol) |
|---|---|
| Chao and Rossini 1965 | −317.02 |
| Snelson and Skinner 1961 | −318.15 |
| Parks et al. 1950 | −318.74 |

None is chosen. The caller names one, and `performance_spread()` runs all three.

**LOx:**

$$h = -12979\ \text{J/mol} + [h(T,p) - h_{sat,liq}(90.17\,\text{K})]_{EOS}$$

- The anchor is CEA's O2(L) value (`thermo.inp`, McBride 1996). The sensible term comes from Schmidt-Wagner ([oxygen properties](props-oxygen.md)).
- The two sources differ slightly. Schmidt-Wagner gives $h_{sat,liq}(90.17\,\text{K}) - h^{ig}(298.15\,\text{K}) = -12948.6$ J/mol, 30 J/mol above CEA's value. This is [conflict T-5](../sources/conflicts.md) and amounts to about 1 J/g of oxygen.
- Only the EOS difference is used, so the CEA anchor stays consistent with the product data.

**Validation propellants (other teams' engines only).** `fuel="ETHANOL"` and `ox="N2O"` exist so that LOx/ethanol and N2O/IPA/ethanol engines can be run through the same chain for blind comparison. TC-A results do not use them.
- Liquid ethanol: $\Delta_f H^\circ_{liq}(298.15\,\text{K}) = -277.510$ kJ/mol, from the CEA `thermo.inp` C2H5OH(L) entry (TRC 12/87). The sensible term is from the CoolProp reference EOS for ethanol (Schroeder et al. 2014).
- N2O: the gas $\Delta_f H^\circ(298.15\,\text{K}) = +81.600$ kJ/mol, from `thermo.inp` (Gurvich 1989). The injection state is required (`ox_T`, `ox_p`). The card enthalpy is that value plus $h(T,p) - h^{ig}(298.15\,\text{K})$ from the CoolProp N2O EOS (Lemmon and Span 2006), so a liquid injection state carries the vaporisation deficit.
- The single-primary anchors are not cross-checked against other calorimetry. A conflict, if one is found, is an open item and gives no reason to choose.

## Verification

1. **Card path.** Cards built here with RocketCEA's own enthalpies reproduce its built-in LOX/Isopropanol results bit for bit.
2. **Identity.** $I_{sp,vac} g_0 = c^* C_{F,vac}$ holds to round-off.
3. **Benchmark: DLR SART TN-003/2004** (Burkhardt et al. 2004, Table 8; CEA86, open at elib.dlr.de/1716). The case is LOx/IPA, Pc 1.034214 MPa, ε 40, equilibrium. IPA is liquid at −317 kJ/mol and 298.15 K, and LOx is at its normal boiling point.

| Quantity | Report | This module |
|---|---|---|
| R_opt (O/F at maximum Ivac) | 2.03 | 2.03 |
| Ivac at R_opt | 344.7 s | 344.43 s |
| Tc | 3266 K | 3260 K |

4. **Validation cards** (`tests/test_validation_configs.py`). At 298.15 K and 1 atm the ethanol card reproduces RocketCEA's built-in LOX/Ethanol c* to within 0.2%, and the N2O card reproduces its built-in N2O/Ethanol c* to within 0.5%. At 280 K and 50 bar, liquid N2O gives a lower c* than the gas card, as it should.

The pass criterion (±0.5 s) was set in the internal survey before this code existed. The −0.27 s residual is within it and is not adjusted. SART does not tabulate its LOx enthalpy, and its code version (CEA86) and thermo data differ from CEA2's.

## Ideal sea-level performance over the TC-A Pc range (prediction, not validated)

**Conditions.** Shifting equilibrium, ideal expansion to 1 atm, IPA at 298.15 K, LOx at 90.17 K. O/F was scanned in steps of 0.02 for maximum sea-level Isp. The last two Isp columns compare two of the T-1 enthalpy primaries.

| Pc (bar) | O/F at max SL Isp | eps (pe = 1 atm) | SL Isp (s), Chao-Rossini | Parks | c* (m/s) | Tc (K) |
|---|---|---|---|---|---|---|
| 20 | 1.82 | 3.92 | 251.6 | 251.4 | 1731 | 3300 |
| 40 | 1.90 | 6.60 | 275.2 | 275.1 | 1738 | 3405 |
| 60 | 1.96 | 9.07 | 287.5 | 287.4 | 1740 | 3469 |
| 80 | 2.00 | 11.38 | 295.6 | 295.5 | 1742 | 3514 |

**What the table shows:**
- The $\Delta_f H$ spread across the three primaries moves sea-level Isp by about 0.1-0.2 s. That is small next to any loss model.
- These are ideal values and upper bounds. Phase 3 compares measured c* and Isp with them under the frozen split (calibration set empty).
- The numbers match the survey's earlier independent RocketCEA and Cantera runs: 251.5 s at 20 bar and O/F 1.8, and 295.6 s at 80 bar and O/F 2.0.

## Limits

The module raises outside the property layers' validity: IPA 280-600 K up to 50 MPa, and LOx up to 300 K and 80 MPa.

Not modelled:
- non-ideal-gas effects on the products;
- condensed carbon at low O/F;
- kinetic or two-phase losses.

## Shifting and frozen expansion side by side

`bsep sweep of CONFIG --frozen both` and the O/F study in the app give both. Shifting lets the composition follow equilibrium all the way to the exit and is the upper bound. Frozen keeps the chamber composition and is the lower one. The [reaction-rate loss](nozzle-losses.md) places a real nozzle between them.

**Independent check.** The same 39 cases were solved again with Cantera 3.2.0, a separate equilibrium solver with its own property file (`nasa_gas.yaml`, NASA TM-4513 polynomials, where CEA uses the later nine-term fits). Both start from the same reactant enthalpies. LOx with IPA, methane and RP-1, two or three mixture ratios each, 20 to 80 bar, area ratio 4 to 60. `tools/validate_expansion.py`, stored in `data/validation/expansion_shifting_frozen.csv`.

| Quantity | Mean difference | Largest difference |
|---|---|---|
| vacuum Isp, shifting | +0.012 % | +0.032 % |
| vacuum Isp, frozen | +0.035 % | +0.056 % |
| c*, shifting | +0.022 % | +0.035 % |
| c*, frozen | +0.031 % | +0.047 % |
| shifting Isp less frozen Isp | | 0.16 s |

Cantera solves the chamber at fixed enthalpy and pressure, expands at fixed entropy, finds the throat as the greatest mass flux, and finds the exit from the area ratio. None of that code is shared with CEA. The check covers the solver and the property data. It does not cover the assumption of chemical equilibrium or a real engine. Cantera is needed only to repeat the check and is not a dependency.
