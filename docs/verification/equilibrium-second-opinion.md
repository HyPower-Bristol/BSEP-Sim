---
stage: combustion
facts:
  Compares: Best mixture ratio, characteristic velocity and temperature of the propellant pairs, and of fuel with water, with a second equilibrium solver
  Result: Not run yet. The plan and its limits are below
  Not covered: Measured performance. Both sides assume complete combustion
  Code: Not written yet
---
# Propellant pairs and fuel with water: a second solver

The table of propellant pairs and the performance of fuel with water come from NASA CEA. No other calculation had looked at them.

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

Not run yet.

## References

<!-- references -->
