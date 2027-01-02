---
stage: combustion
facts:
  Predicts: Exhaust composition, the effect of a chamber of finite area, and the gain lost when the gas freezes
  features: [E21, E22]
  Known error: Within 0.02 % of the output of CEA
  Not covered: The point where the gas freezes is an input. Neither option works with a fuel film
  Used in: "Off by default. Config `operating.finite_area` and `operating.freeze_eps`, `bsep gas`, `bsep run`, `bsep sweep`, the extension study and the exhaust loads"
  Code: "`bsep_sim/thermochem/expansion.py`, tests in `tests/test_thermochem_expansion.py`"
---
# Combustion products, finite-area combustor and freeze point

A real chamber has a finite area, and the exhaust stops reacting somewhere in the nozzle. This page has an option for each, and the composition of the exhaust. It adds to the [CEA layer](thermochem-cea.md). The hand calculations are in `bsep handcalc CONFIG`, group "Performance".

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Use

| What | Command line | Config | App task |
|---|---|---|---|
| Mole fractions at chamber, throat and exit | `bsep gas CONFIG` (`-o` writes a CSV) | | `gas_products` |
| Chamber Mach number and stagnation-pressure loss | `bsep gas CONFIG` | `operating: {finite_area: true}` applies it to the engine | `gas_products` |
| Freeze point | `bsep gas CONFIG --freeze 1 2 3` | `operating: {freeze_eps: 2.0}` applies it to the engine | `gas_products` with `freeze_eps` |

Both config options are off by default, and nothing changes while they are off.

In the app: Combustion, Gas properties, Composition, card Combustion products. The chamber Mach number and the freeze points are on Nozzle and chamber, with the inputs Finite-area chamber and Freeze from area ratio.

## Combustion products

CEA's mole fractions for the engine's Pc, O/F, area ratio and expansion setting. Species below 10⁻⁵ at every station are left out of the list.

### Along the engine

The card Gas along the engine takes its temperature, pressure and velocity from CEA at up to 200 area ratios, with the same expansion as the products. The app task is `gas_products` with `along`, a list of area ratios with the chamber side negative. The exit is then the exit of the products table, 1,229 K on the demo engine at equilibrium. The gas colours of the main view and the field of the cooling run keep one value of gamma for the whole engine and read 1,294 K there. The CEA value is the better one, because gamma changes as the gas cools and reacts.

## Finite-area combustor

The standard CEA chamber has infinite area, so the gas burns at rest. In a real chamber the gas is heated while it moves, and that costs stagnation pressure. CEA's finite-area option [@gordon1994computer] solves the equilibrium state at the end of a cylinder of constant area, where momentum is conserved:

\[
p + \rho u^2 = \text{constant} \tag{1}
\]

With `finite_area: true` the config's `pc` stays the injector-end pressure:

- the nozzle runs from the lower stagnation pressure \(p_{nozzle}\), and CEA gives the ratio \(p_{inj}/p_{nozzle}\),
- c\* and Cf are referred to the injector-end pressure, so c\* rises and Cf falls by the same factor,
- the throat is sized with that c\*.

For the demo mixture (O/F 1.2, 40 bar):

| Contraction ratio | Mach number | \(p_{inj}/p_{nozzle}\) |
|---|---|---|
| 6 (demo) | 0.099 | 1.0059 |
| 3 | 0.202 | 1.0240 |

On the demo engine the throat radius grows from 12.61 to 12.65 mm and the sea-level Isp falls by 0.14 s.

Summary keys: `chamber_mach`, `p_inj_over_p_nozzle`, `p_nozzle_stagnation`. The contraction ratio is that of the imported contour when there is one.

## Freeze point

The composition follows equilibrium to the chosen area ratio and is held from there to the exit. CEA itself can freeze at the chamber or at the throat only. From the freeze point on, the module integrates the isentropic flow of the frozen gas:

- state at the freeze point from CEA, velocity from continuity with the throat mass flux,
- species enthalpy and entropy from the NASA-9 polynomials of CEA's own `thermo.inp`,
- exit temperature at which the mass flux \(\rho u\) fits the exit area, with total enthalpy and entropy constant.

Demo engine, ideal vacuum Isp:

| Expansion | Vacuum Isp | Exit temperature |
|---|---|---|
| Equilibrium | 273.7 s | 1229 K |
| Frozen from area ratio 3 | 273.5 s | 1200 K |
| Frozen from area ratio 1.5 | 273.1 s | 1182 K |
| Frozen from the throat | 272.5 s | 1167 K |
| Frozen at the chamber | 271.7 s | 1158 K |

The freeze area ratio is an input. This model does not predict it. The [kinetic loss](nozzle-losses.md) computes finite-rate recombination instead.

## Limits

- Neither option works with a film block.
- The transient, the boundary-layer and kinetic losses and the flow-field solver keep their own infinite-area expansion. The gas-side heat transfer uses the mass flow of the engine, which includes the finite-area effect.
- A freeze point with a condensed product (graphite in very rich mixtures) stops with a message.
- Heat loss and friction in the chamber are not in the finite-area model.

## Checks

| Check | Result |
|---|---|
| Freeze point at area ratio 1 against CEA's own throat freeze, O/F 1.2, 1.8, 2.4 | Vacuum Isp within 2 × 10⁻⁵, \(p_c/p_e\) within 2 × 10⁻⁴, exit temperature within 0.5 K |
| Freeze point near the exit against equilibrium | Within 0.01 s |
| Species enthalpy rise and entropy against the held GRI-Mech 3.0 thermodynamic file, five species, 600 to 3000 K | 1 %, 0.3 % |
| p + ρu² at both ends of the cylinder | Within 5×10⁻⁴ |
| Contraction ratio 50 against the infinite-area chamber | Pressure ratio within 2×10⁻⁴ of 1 |
| Finite-area c\* and Isp against CEA's own output | 2×10⁻⁴, 10⁻⁴ |
| C, H and O atoms at each station against the propellants | Within 0.2 % |
| Hand calculation of the chamber Mach number and pressure loss (area ratio, momentum, isentropic flow) | Ratios 1.00 and 1.00 |
| Hand calculation of the vacuum Isp with a freeze point (constant-gamma frozen gas) | Ratio 1.00 to 1.005 |

With a freeze point the constant-gamma hand value of the exit pressure reads 10 % high and is listed as an explained difference: it uses the chamber gamma for the whole nozzle.

The species data are the `thermo.inp` shipped with RocketCEA [@mcbride1996computer], checked against `thermo30.dat` of [@smith1999gri].

## References

<!-- references -->
