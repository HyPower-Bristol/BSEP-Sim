---
stage: combustion
facts:
  Compares: Ideal performance from CEA with RPA 2.3.2
  Result: Within 0.07 %
  Code: "Results in `data/verification/tca_rpa_crosscheck.csv`"
moved:
  ideal-performance: [second-contour-2026-12-17]
---
# Ideal performance against RPA

RPA is an independent program for rocket performance. It was run for LOx and liquid IPA at 60 bar with an area ratio of 9.07, without sight of the results of this software. Both assume chemical equilibrium along the nozzle.

## Ideal performance

| Quantity | RPA | BSEP-Sim | Difference |
|---|---:|---:|---:|
| Chamber temperature | 3,137.3 K | 3,138.0 K | 0.02 % |
| \(\gamma\) in the chamber | 1.16940 | 1.16936 | 0.004 % |
| Ideal c\* | 1,724.5 m/s | 1,724.8 m/s | 0.01 % |
| Specific impulse, vacuum | 303.47 s | 303.52 s | 0.02 % |
| Specific impulse, sea level | 276.40 s | 276.58 s | 0.07 % |

This confirms the propellant data and the use of CEA. It says nothing about the efficiency of a real engine.

## Repeat it in RPA

Define liquid IPA as a new species with an enthalpy of formation of −318.10 kJ/mol at 298.15 K. The 2-propanol built into RPA is a gas and gives a specific impulse about 2 % too high.

## Heat flux

RPA's Bartz equation gives 36 % more heat flux at the throat. Half of that comes from the gas temperature, which RPA takes as ideal and this software lowers by the square of the c\* efficiency. The rest comes from the temperature at which the gas properties are taken. The second method in RPA, by Ievlev, comes out 6 % below this software.
