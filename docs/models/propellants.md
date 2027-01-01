---
stage: combustion
facts:
  Gives: Which propellants the software can run, and which parts of it work with each pair
  features: [L09, L10, L11, L18, X02]
  Known error: Liquid methane within 18 J/mol of the value built into CEA
  Not covered: Cooling with methane and RP-1 is UNVALIDATED. Water blends cannot be used as coolants
  Used in: "[Combustion stage](../guide/combustion.md). Config `operating.fuel`, `operating.oxidizer`, `operating.fuel_water`"
  Code: "`bsep_sim/thermochem/cea.py`, `bsep_sim/props/fluids.py` (CoolProp loads at its first use, through `bsep_sim/props/lazy.py`), `bsep_sim/engine/propellants.py`, `bsep_sim/thermochem/userprop.py`, `bsep_sim/optimise/propellants.py`, tests in `tests/test_propellants.py` and `tests/test_user_propellant.py`"
---
# Propellant pairs

The software is built around LOx and IPA, and most of its checks were made with that pair. Others can be chosen on the Combustion stage. This page shows how far each one goes.

| Pair | Performance | Cooling | Injector | Feed |
|---|---|---|---|---|
| LOx and IPA | yes | IPA | swirl or orifice | yes |
| LOx and ethanol | yes | ethanol | swirl or orifice | yes |
| N₂O and IPA or ethanol | yes | the fuel only | orifice, with [boiling flow](injector-n2o.md), or an [element type](injector-types.md) other than coaxial swirl | yes, with N₂O pushing itself |
| LOx and methane | yes | methane, UNVALIDATED | orifice or an element type other than coaxial swirl | yes |
| LOx and RP-1 | yes | n-dodecane in its place, UNVALIDATED | orifice or an element type other than coaxial swirl | yes |
| IPA or ethanol with less than 50 % water | yes | refused | refused | pressure budget only, without a jacket |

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
| Methane | CoolProp. Above 111.7 K the enthalpy is taken at the pressure ahead of the injector, which decides whether the methane is liquid or gas. Colder methane, and gas so hot that the pressure hardly counts, is taken at 1 atm, unless you [choose another pressure](thermochem-cea.md#fuel-pressure) |
| RP-1 | n-dodecane, and the result is marked |

Here \(H\) is the molar enthalpy in J/mol, \(\Delta_f H^\circ\) the enthalpy of formation and \(c_p\) the heat capacity.

<a id="water-blends-fuel_water"></a>
## Fuel with water

Water lowers the highest flame temperature: at its best mixture ratio for c\*, IPA burns at 3341 K dry and at 3146 K with 30 % water. At a fixed mixture ratio on the fuel-rich side the opposite happens. The water takes the place of fuel that was left over, and at O/F 1.2 the gas goes from 2550 to 2934 K. Change the mixture ratio with the water if you want a cooler wall. CEA gets the fuel and the water as two liquids, each with its own enthalpy. The small heat of mixing is left out.

Cooling and injector sizing are refused for blends. Both need the density and viscosity of the mixture, and no measured table is held. An estimate from the pure liquids would be wrong, because the viscosity of ethanol and water peaks between the two.

<a id="coolants"></a>
## Other coolants

Ethanol, methane and n-dodecane use the same heat transfer as IPA, for a single phase. Boiling and critical heat flux are not worked out for them. Deposits from RP-1 are marked but not predicted.

## Your own propellant
<a id="user-defined-propellants"></a>

Set `operating.fuel` or `operating.oxidizer` to `USER` and add the block `user_fuel` or `user_oxidizer`. A propellant is one or more components, each given in one of three ways:

```yaml
operating:
  fuel: USER
  user_fuel:
    name: methanol
    density: 791.0                  # kg/m3 at the injector, for injector sizing and tank volumes
    components:
    - {formula: CH4O, enthalpy: -238910.0, T_ref: 298.15, cp: 2530.0}      # J/mol, K, J/(kg K)
    # or a record of CEA's thermo.inp:
    # - {thermo_name: CH3OH(L)}
    # or, in place of components, the reactant lines of a CEA input:
    # card: |
    #   fuel CH3OH(L)  C 1 H 4 O 1  wt%=100.  h,cal=-57101.  t(k)=298.15
```

- The enthalpy is the assigned enthalpy at `T_ref`: enthalpy of formation plus the sensible part, in CEA's convention.
- With `cp` it moves from `T_ref` to the injection temperature. Without `cp` it stays where it is, and a flag says so.
- Mass fractions of a mixture must add to 1. The enthalpy of mixing is left out.
- `thermo_name` reads the `thermo.inp` shipped with RocketCEA. It holds liquid hydrogen, hydrogen peroxide, N₂O₄, hydrazines, ammonia, Jet-A and others. For records tabulated over temperature the enthalpy is the 298.15 K value.
- Ions and elements outside the list in `userprop.ATOMIC` are refused.

Available: performance, sizing, sweeps, feed budget, orifice injector (with a density), hand calculations. Unavailable: cooling with the user's propellant, swirl injector sizing and the fixed-hardware test-day models, which need properties over temperature and pressure. There is no hazard screen for a user's propellant.

| Check | Result |
|---|---|
| All six pairs and ten blends against a second equilibrium solver with other thermodynamic data ([comparison](../verification/equilibrium-second-opinion.md)) | c\* within 0.04 %, temperature within 0.12 % |
| IPA typed in by hand against the built-in card, 298 K and 350 K | c\*, Isp, Tc within 10⁻⁵ |
| `CH3OH(L)` against RocketCEA's own LOX/Methanol | Within 0.1 % |
| 90 % peroxide from two components against RocketCEA's own 90_H2O2/RP1 | Within 0.3 % |
| Ethanol with 25 % water imported as a card against `fuel_water` 0.25 | Within 0.02 % |

## Data in the app

The **Fuel** and **Oxidiser** branches of the Combustion stage, under **Propellants**, list the liquid properties of every held propellant at its inlet temperature and 1.2 times the chamber pressure: density, boiling point at 1 atm, critical point, specific heat and viscosity. They come from the property models of the engine (`bsep_sim/server/propellant_tasks.py`). RP-1 is taken as n-dodecane. No viscosity is held for N2O.

## Comparing pairs

The command is `bsep propellants [CONFIG] --pairs LOX/IPA LOX/ETHANOL N2O/IPA`.

Every pair runs at the same Pc, area ratio and ambient pressure, each at its own best O/F. With a config, those conditions and a user-defined propellant come from it. `--basis` picks what the best O/F maximises, and `--of` sets one O/F for all.

40 bar, area ratio 6, sea level, equilibrium, ideal:

| Pair | Best O/F | Sea-level Isp | c\* | Tc | Bulk density |
|---|---|---|---|---|---|
| LOx/IPA | 1.90 | 275.0 s | 1738 m/s | 3404 K | 994 kg/m³ |
| LOx/ethanol | 1.70 | 273.0 s | 1724 m/s | 3350 K | 986 kg/m³ |
| LOx/methane | 3.06 | 292.3 s | 1854 m/s | 3422 K | 812 kg/m³ |
| LOx/RP-1 | 2.45 | 283.3 s | 1795 m/s | 3567 K | 998 kg/m³ |
| N₂O/IPA | 6.06 | 245.3 s | 1564 m/s | 3182 K | 820 kg/m³ |
| N₂O/ethanol | 5.33 | 244.5 s | 1559 m/s | 3143 K | 820 kg/m³ |

These are ideal values at the best O/F for Isp. An engine cooled by its fuel usually runs richer. RP-1 density is that of n-dodecane at 1.2 Pc, and N₂O is the liquid at 288 K. Water blends have no density model and show none.

The best O/F is checked against a scan in steps of 0.05, and c\* against \(\sqrt{R T_c} / \Gamma\) from the same row, within 3 %.

## Verification

- The blend of fuel and water gives the same result as a single card with the same atoms and enthalpy, to 1 part in 10,000.
- The methane card at its boiling point is within 18 J/mol of the one built into CEA, out of 89,233 J/mol.
- Methane gas and supercritical methane were compared with the tables of [@johnson1972tables], which rest on another equation of state. From 190 to 200 K and up to 100 bar the enthalpy agrees within 1.5 kJ/kg and the density within 0.3 %. From 120 to 180 K, close to the vapour line, the differences reach 9 kJ/kg and 1.3 %.
- The heat of vaporisation from 115 to 180 K agrees within 1.5 % with the slope of the vapour pressure equation in the same report. This checks the liquid.

## Validation

No ideal performance is compared with a measurement for any pair. For LOx and ethanol the [thrust coefficient](nozzle-losses.md#validation) and the [gas-side heat flux](heat-gas-side.md#validation) are compared with tests. Nothing is held for the other pairs.

## References

<!-- references -->
