---
stage: combustion
facts:
  Compares: Best mixture ratio, characteristic velocity and temperature of the propellant pairs, and of fuel with water, with a second equilibrium solver
  Result: Inside all limits. Characteristic velocity agrees within 0.04 %, temperature within 0.12 %, and the pairs come in the same order
  Not covered: Measured performance. Both sides assume complete combustion
  Code: "`tools/check_equilibrium.py`, results in `data/verification/equilibrium_pairs.csv` and `equilibrium_water.csv`, tests in `tests/test_published_round_4.py`"
---
# Propellant pairs and fuel with water: a second solver

The table of propellant pairs and the performance of fuel with water come from NASA CEA. No other calculation had looked at them.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Plan, written before the first run (2026-12-22)

**Second opinion.** A solver written for this page. It finds the gas composition by minimising the Gibbs energy at given enthalpy and pressure, with the thermodynamic data of GRI-Mech 3.0, which are not those of CEA. The throat is the point of largest mass flow on the expansion at constant entropy, with the composition in equilibrium. The heats of formation of the propellants are those of the [propellant page](../models/propellants.md), because they are inputs of both.

**Pairs.** Every pair that `bsep propellants` lists and whose fuel has a heat of formation on that page, at the pressure of the demo engine. Limits at the best mixture ratio of the software:

- characteristic velocity within 0.5 %
- chamber temperature within 1 %
- best mixture ratio for characteristic velocity within 0.1
- the pairs in the same order of characteristic velocity

**Water in the fuel.** IPA and ethanol with 0, 5, 10, 15 and 30 % water at 40 bar and a mixture ratio of 1.2. Limits:

- characteristic velocity within 0.5 %, temperature within 1 %
- the change against the dry fuel within 0.2 percentage points

## Result

`python tools/check_equilibrium.py`

### Pairs

At 40 bar, each at the mixture ratio of its largest sea-level specific impulse:

| Pair | O/F | c\*, software and second solver, m/s | Temperature, K | Best O/F for c\* |
|---|---:|---|---|---|
| LOx/IPA | 1.90 | 1737.6 and 1738.2 | 3404 and 3407 | 1.74 and 1.74 |
| LOx/ethanol | 1.70 | 1723.9 and 1724.5 | 3350 and 3353 | 1.55 and 1.55 |
| LOx/methane | 3.06 | 1853.7 and 1854.5 | 3422 and 3427 | 2.79 and 2.79 |
| LOx/RP-1 | 2.45 | 1794.7 and 1795.4 | 3567 and 3570 | 2.23 and 2.23 |
| N₂O/IPA | 6.06 | 1563.9 and 1564.2 | 3182 and 3184 | 5.29 and 5.29 |
| N₂O/ethanol | 5.33 | 1559.2 and 1559.4 | 3143 and 3145 | 4.68 and 4.68 |

The second solver is always a little higher. One known difference is the heat of formation of OH, 39.35 kJ/mol in GRI-Mech 3.0.

### Water in the fuel

At 40 bar and O/F 1.2, counted with the water in the fuel:

| Fuel | Water | c\*, m/s | Temperature, K | Change of c\* |
|---|---:|---|---|---|
| IPA | 0 % | 1622.3 and 1622.3 | 2550 and 2551 | |
| IPA | 10 % | 1632.2 and 1632.2 | 2690 and 2690 | +0.61 % and +0.61 % |
| IPA | 30 % | 1635.4 and 1635.7 | 2934 and 2936 | +0.81 % and +0.82 % |
| Ethanol | 0 % | 1669.7 and 1669.8 | 2835 and 2836 | |
| Ethanol | 10 % | 1666.9 and 1667.1 | 2928 and 2931 | −0.17 % and −0.16 % |
| Ethanol | 30 % | 1641.5 and 1642.1 | 3036 and 3039 | −1.69 % and −1.66 % |

All limits hold. The runs also showed something that the propellant page had left out: at a fixed mixture ratio on the fuel-rich side, water makes the gas hotter, because less fuel is left over. The page is corrected.

In the first runs the script stopped with an error on the names of two inputs and on methane, which is a gas at 1 bar. The pressures of the liquids were then set to those of the software. No result had come out before.

## References

<!-- references -->
