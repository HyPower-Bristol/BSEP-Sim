---
stage: combustion
facts:
  Gives: Which propellants the software can run, and which parts of it work with each pair
  features: [L10, L11, X02]
  Known error: Liquid methane within 18 J/mol of the value built into CEA
  Not covered: Cooling with methane and RP-1 is UNVALIDATED. Water blends cannot be used as coolants
  Used in: "[Combustion stage](../guide/combustion.md). Config `operating.fuel`, `operating.oxidizer`, `operating.fuel_water`"
  Code: "`bsep_sim/thermochem/cea.py`, `bsep_sim/props/fluids.py`, `bsep_sim/engine/propellants.py`, tests in `tests/test_propellants.py`"
---
# Propellant pairs

The software is built around LOx and IPA, and most of its checks were made with that pair. Others can be chosen on the Combustion stage. This page shows how far each one goes.

| Pair | Performance | Cooling | Injector | Feed |
|---|---|---|---|---|
| LOx and IPA | yes | IPA | swirl or orifice | yes |
| LOx and ethanol | yes | ethanol | swirl or orifice | yes |
| N₂O and IPA or ethanol | yes | the fuel only | orifice, [boiling flow](injector-n2o.md) | yes, with N₂O pushing itself |
| LOx and methane | yes | methane, UNVALIDATED | orifice | yes |
| LOx and RP-1 | yes | n-dodecane in its place, UNVALIDATED | orifice | yes |
| IPA or ethanol with up to 50 % water | yes | refused | refused | without a jacket |

```yaml
operating:
  oxidizer: LOX          # or N2O
  fuel: ETHANOL          # or IPA, METHANE, RP1
  fuel_water: 0.25       # share of water in the fuel by mass
```

The mixture ratio counts the water as fuel.

<a id="cards"></a>
## Enthalpy of each propellant

[CEA](thermochem-cea.md) needs the enthalpy of each propellant at the temperature at which it is injected. The software takes the enthalpy of formation from the CEA data [@mcbride1996computer] and adds the change to the injection temperature from an equation of state [@bell2014pure].

\[
H(T) = \Delta_f H^\circ + \int_{298.15}^{T} c_p \, dT + \left( H_{real} - H_{ideal} \right) \tag{1}
\]

| Propellant | Source of the change with temperature |
|---|---|
| Ethanol | [@schroeder2014ethanol] |
| N₂O | [@lemmon2006short] |
| Methane | CoolProp. Above its critical temperature at 1 atm, which is within 0.4 % at 40 bar |
| RP-1 | n-dodecane, and the result is marked |

Here \(H\) is the molar enthalpy in J/mol, \(\Delta_f H^\circ\) the enthalpy of formation and \(c_p\) the heat capacity.

<a id="water-blends-fuel_water"></a>
## Fuel with water

Water lowers the flame temperature and makes the wall easier to cool. CEA gets the fuel and the water as two liquids, each with its own enthalpy. The small heat of mixing is left out.

Cooling and injector sizing are refused for blends. Both need the density and viscosity of the mixture, and no measured table is held. An estimate from the pure liquids would be wrong, because the viscosity of ethanol and water peaks between the two.

<a id="coolants"></a>
## Other coolants

Ethanol, methane and n-dodecane use the same heat transfer as IPA, for a single phase. Boiling and critical heat flux are not worked out for them. Deposits from RP-1 are marked but not predicted.

## Verification

- The blend of fuel and water gives the same result as a single card with the same atoms and enthalpy, to 1 part in 10,000.
- The methane card at its boiling point is within 18 J/mol of the one built into CEA, out of 89,233 J/mol.

## Validation

None for pairs other than LOx and IPA.

## References

<!-- references -->
