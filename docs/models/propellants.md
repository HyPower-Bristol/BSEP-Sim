---
stage: combustion
---
# Propellants beyond LOx/IPA: N2O, ethanol, water blends, methane, RP-1

**Code:** `bsep_sim/thermochem/cea.py` (cards), `bsep_sim/props/fluids.py`, `bsep_sim/props/n2o.py`, `bsep_sim/engine/propellants.py`, config `operating.fuel`, `operating.fuel_water`, `operating.oxidizer`, `cooling[].coolant`.
**Tests:** `tests/test_propellants.py`. TC-A (LOx/IPA) is untouched: its config, `Operating.prop`, CEA card and flags are identical (identity check in the task report).

| Pair | Performance | Cooling | Injector | Feed | Status |
|---|---|---|---|---|---|
| LOx/IPA | CEA | IPA regen | swirl or orifice | yes | TC-A |
| N2O/IPA, N2O/ethanol | CEA (EOS enthalpy card) | fuel regen (IPA, ETHANOL); N2O never a coolant | orifice: SPI/HEM/NHNE | yes, self-pressurised | working, hand-calcs line up, N2O flow model UNVALIDATED beyond one point |
| LOx/ethanol | CEA | ethanol regen (CoolProp) | swirl or orifice | yes | working |
| IPA or ethanol with 0-50 % water by mass | CEA mixture card, exact by composition | unavailable (config rejects) | unavailable (no honest density) | feed budget without a jacket | performance and sizing only |
| LOx/methane | CEA (liquid card) | methane regen (CoolProp Methane) | orifice | yes | cooling UNVALIDATED |
| LOx/RP-1 | CEA RP-1 card | n-dodecane surrogate | orifice | yes | cooling UNVALIDATED |

## Cards

All reactant cards are built in `cea.py` and use CEA's assigned enthalpy at the injection temperature. Liquid ethanol, N2O and methane: dfH (gas or liquid, from the CEA thermo.inp values) plus the real-fluid enthalpy change from CoolProp (Schroeder 2014 ethanol, Lemmon & Span 2006 N2O, Setzmann & Wagner 1991 methane). Held-out check: the methane liquid card at 111.643 K is within 18 J/mol of CEA's own CH4(L) record (-89233 J/mol, McBride 1996). RP-1: the NASA card C1H1.9423, h = -5430 cal/mol at 298.15 K; off 298.15 K the sensible term is taken from n-dodecane (surrogate) and flagged. Methane above its critical temperature is evaluated at 1 atm unless a pressure is given: the real-gas departure at 460 K and 40 bar is 259 J/mol, under 0.4 % of the sensible term.

## Water blends (fuel_water)

`fuel_water` is the water mass fraction of the fuel stream (O/F counts the whole stream). The CEA input is two fuel components, ethanol or IPA and liquid water (dfH(298.15) -285.830 kJ/mol, thermo.inp; sensible term IAPWS-95), each at its own enthalpy: exact by composition. Test: identical (1e-4) to one pseudo-species card carrying the blend's atoms and summed enthalpy. The excess enthalpy of mixing is not included (not held; small against the formation enthalpy).

Cooling is refused. CoolProp's HEOS has no ethanol-water or IPA-water binary parameters (checked: "could not match the binary pair"), so there is no mixture EOS, and the mixing rules for viscosity and conductivity of these strongly non-ideal mixtures are not honest without data (ethanol-water viscosity passes through a maximum at intermediate composition, so it is not a mixing-rule quantity). The injector (density) and fixed-hardware (test-day) models are refused for the same reason. To add them, hold a measured density and transport table (e.g. a handbook table) and interpolate it.

## Coolants

`props/fluids.py` maps coolant names to CoolProp fluids: Ethanol, Methane, n-Dodecane (RP1 surrogate). All use the existing CoolProp coolant path with Dittus-Boelter and single-phase states; boiling and CHF are not modelled for them. RP-1 coking and methane near-critical enhancement are flagged. Neither is validated: no held data.
