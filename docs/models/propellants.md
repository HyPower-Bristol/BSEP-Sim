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

## User-defined propellants

**Code:** `bsep_sim/thermochem/userprop.py`. **Tests:** `tests/test_user_propellant.py`.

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
| IPA typed in by hand against the built-in card, 298 K and 350 K | c\*, Isp, Tc within 10⁻⁵ |
| `CH3OH(L)` against RocketCEA's own LOX/Methanol | Within 0.1 % |
| 90 % peroxide from two components against RocketCEA's own 90_H2O2/RP1 | Within 0.3 % |
| Ethanol with 25 % water imported as a card against `fuel_water` 0.25 | Within 0.02 % |

## Comparing pairs

**Code:** `bsep_sim/optimise/propellants.py`. Command: `bsep propellants [CONFIG] --pairs LOX/IPA LOX/ETHANOL N2O/IPA`. App task: `propellant_compare`.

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

The best O/F is checked against a scan in steps of 0.05, and c\* against √(R Tc)/Γ from the same row, within 3 %.
