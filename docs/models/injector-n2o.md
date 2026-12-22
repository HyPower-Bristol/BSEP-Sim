# Injector: plain orifices, N2O two-phase flow (SPI, HEM, Dyer NHNE)

**Code:** `bsep_sim/injector/n2o.py` (flux models), `bsep_sim/injector/orifice.py` (sizing), `bsep_sim/props/n2o.py` (CoolProp NitrousOxide, Lemmon & Span 2006), `bsep_sim/engine/propellants.py` (feed checks and warnings).
**Tests:** `tests/test_injector_n2o.py`, `tests/test_propellants.py`. **Hand calc:** `bsep_sim/validation/handcalc.py` (`_orifice`, `_n2o_feed`; `bsep handcalc configs/example_2kN_30bar_n2o_ipa.yaml`).
**Source held:** Waxman et al. 2013, NASA NTRS 20190001326 (`data/external/n2o-injector-primaries/`). Dyer et al. 2007 and Solomon are NOT held; their equations are taken as printed in Waxman Eqs 6-9.

**Status:** the flux models are implemented as published. Cd is an input. Held-out validation is ONE quoted point (below): UNVALIDATED as a predictor beyond the source-stated scatter.

## Why N2O is different

N2O is stored saturated: at 15 C the vapour pressure is 45 bar. Any pressure loss between the tank and the holes takes the inlet below that, and part of the liquid boils before it arrives (see [Boiling](#boiling)). The static pressure inside an orifice falls below the vapour pressure, so the liquid flashes or cavitates and the mass flux stops following the single-phase formula (Waxman Sec. I). Waxman's findings used here: (1) critical (choked) flow appears when the downstream pressure falls sufficiently below the vapour pressure, about p2/p_sat < 0.8 (Fig 21), and mass flow is then insensitive to chamber pressure; (2) this was seen for orifices of large L/D and is not expected for thin plates; (3) SPI Cd measured 0.6-0.8, falling with hole diameter and depending on inlet geometry (square, rounded, chamfered), and the effective Cd falls in the two-phase regime; (4) the Dyer model with a single Cd of 0.66 was within +-10 % only for part of the tests, and with a Cd chosen per injector (0.6-0.8) almost all critical flows were within +-10 % and most within +-5 %.

## Equations (per unit flow area, Cd = 1; mdot = Cd A G)

| Model | Form | Source |
|---|---|---|
| SPI | G = sqrt(2 rho1 (p1 - p2)) | Waxman Eq 2 |
| HEM | G = rho2 sqrt(2 (h1 - h2)), s2 = s1, equilibrium two-phase state at p2; critical flux = maximum over p2' in [p2, p1) | Waxman Eqs 3-4 |
| NHNE (Dyer, as corrected by Solomon) | kappa = sqrt((p1 - p2)/(p_v - p2)); G = kappa/(1+kappa) G_SPI + 1/(1+kappa) G_HEM; p_v = p_sat(T1) | Waxman Eqs 8-9 |

Single phase (p2 >= p_v): all three are SPI. Upstream state: liquid at (T1, p1). Below p_sat(T1) there is no liquid at T1. `flux` and `size` then refuse with the vapour pressure in the message, or with `boil=True` take the liquid left after [boiling down](#boiling) to p1. HEM uses CoolProp's isentropic two-phase flash and a bounded optimiser for the critical maximum. `hem_at_p2` (flux at the chamber pressure without the choking maximum) is also reported, since Dyer's original form evaluates HEM at p2.

**Documented default: NHNE.** It is the published model that blends the two limits, and it is the one with source-stated accuracy. The CLI and JSON always show SPI, HEM and NHNE side by side; when their spread is large the sizing is flagged. Choice is `orifice_injector.n2o_model`.

## Held-out check (one point, residuals recorded, nothing tuned)

Waxman Figs 11-12, injector 3, N2O, T1 280 K, P1 4.85 MPa, supercharge 1.17 MPa (equal to p1 - p_sat(280 K) within 1 %): SPI Cd about 0.77 at low dP, effective Cd "approximately 0.6" at dP 2.28 MPa (read from a figure, so the 0.6 is itself rounded). Effective Cd = 0.77 G_model/G_SPI:

| Model | Effective Cd | vs 0.6 |
|---|---|---|
| SPI | 0.770 | +28 % |
| NHNE | 0.686 | +14 % |
| HEM (critical) | 0.568 | -5 % |

On this single point HEM is closest and NHNE over-predicts. One point read from a figure cannot choose a model and is not used to; it is a reason to cold-flow the real injector. The source-stated scatter is the only error band quoted: Dyer +-15 % (Cd 0.66), Waxman +-10 % with Cd per injector.

Other N2O data in the repository (BSEP E1/E2 and CUSF/Cambridge N2O/IPA hot fires) are not usable for this: the as-built hole diameters and the N2O temperature are not held in extractable form. No injector validation was run on them.

## Sizing

`orifice_injector` (config): `n_holes_ox`, `n_holes_fuel`, `cd_ox`, `cd_fuel` (inputs, no defaults; Dyer 0.66 and Waxman 0.6-0.8 are the published values), `n2o_model`. The inlet pressure is Pc (1 + dp_inj_over_pc) from the `feed` block, the N2O temperature is `operating.ox_T`, the fuel temperature is the jacket outlet when fuel-cooled. Holes are equal round holes; L/D and the inlet shape enter only through the Cd input. Fuel and LOx use incompressible mdot = Cd A sqrt(2 rho dP). Run `bsep injector CONFIG`.

## Feed side (self-pressurised N2O)

The tank temperature fixes the vapour pressure (CoolProp). `n2o_p_sat_margin` = p_sat - [Pc (1 + dp/Pc) + orifice + lines]; negative means self-pressurisation cannot deliver the pressure and a pressurant or warmer tank is needed. `feed.p_ox_delivery` above p_sat flags a supercharged tank. Ullage, pressurant mass and blowdown are not modelled: state T_tank and p_sat only. Tank temperature changes during a burn (evaporative cooling lowers p_sat); this is not modelled.

## <a id="boiling"></a>Boiling at the injector

Every injector result, for any propellant and any element type, compares the vapour pressure at the injection temperature with the pressure ahead of the holes and in the chamber. Code: `bsep_sim/injector/boiling.py`.

| Vapour pressure | State | Result |
|---|---|---|
| below the chamber pressure | liquid all the way | holds |
| between chamber and injector pressure | boils in the holes | NOT CHECKED for a liquid formula: less flows. N2O uses the two-phase models above, which cover it, UNVALIDATED for the holes at hand |
| at or above the injector pressure | has boiled before the holes | NOT CHECKED: a mixture arrives and no model held here covers it |
| none, above the critical temperature | gas | isentropic gas flow for plain orifices and the element types with gas passages. The swirl model needs a liquid and says so |

Vapour pressures: the IPA equation of state of this project, CoolProp for the rest. No vapour pressure is held for fuel and water blends, so they read NOT CHECKED.

**Boiled-down N2O.** From saturated liquid at T1 the pressure falls to p1 at constant enthalpy. The liquid left is saturated at p1, at the lower T_sat(p1), and

\[ x = \frac{h_l(T_1) - h_l(p_1)}{h_v(p_1) - h_l(p_1)} \]

of the mass is vapour. The flow given is that of the liquid alone. At 15 C and 36 bar, 10 % of the mass and half of the volume is vapour, so holes sized this way are too small. Raise the tank pressure with a pressurant, cool the N2O, or cold-flow the injector.

## <a id="one-area"></a>One area for one injector

Fixed hardware ([test day](test-day.md)) freezes the area of an N2O injector with the same two-phase flux as the sizing above, CdA = flow / G, so it is the drilled area times Cd. A fire turns the flux round for the pressure drop at its own flow (`injector/n2o.py`, `drop`). LOx and the fuel keep the liquid formula. A fire where one of them boils or is a gas reads NOT CHECKED, and so does N2O that has boiled before the holes.

| 2 kN N2O and IPA example, 15 C, 36 to 30 bar, 0.7957 kg/s | Frozen CdA |
|---|---|
| first version: density of the vapour, 91 kg/m³ | 76.28 mm² |
| second version: liquid formula, 877 kg/m³ | 24.53 mm² |
| now: two-phase flux, 27720 kg/(m² s) | 28.71 mm² |
| the drilled holes, 43.50 mm² at Cd 0.66 | 28.71 mm² |

**Files saved before.** A hardware file is a record and is never changed. A file that holds one of the earlier areas is found by the source text saved with the area and by the area the same design gives now. Every fire, map, plan and cold-flow table on it reads NOT CHECKED with both areas. To clear it freeze it again: open the design, choose Start a new record on the As-built hardware page and save it under a new name, or call `freeze(config).save(path)`. A measured CdA in the as-built block replaces the frozen area, so such a file has no warning.

The chug screen takes the pressure drop as that of a liquid. A choked two-phase flow does not follow the chamber pressure, and that is not modelled.

By hand in `tests/test_injector_boiling.py`: the flux from the saturation tables alone, with the largest of 4000 outlet pressures, within 0.2 %.

Boiling is checked at 1.1, 1.0 and 0.8 times the vapour pressure at 293.15 K in `tests/test_injector_boiling.py`, with the vapour share worked by hand from the saturation enthalpies.

## Hazards and warnings (every N2O run)

- Decomposition: N2O has a positive heat of formation (+81.6 kJ/mol), decomposes exothermically, and runaway decomposition has burst vessels (Waxman 2013 Sec. III-B, citing Karabeyoglu et al. 2008, not held). Mitigations stated there: oxygen-system cleaning, keep vapour out of lines upstream of the injector (this is also why a cavitating venturi is discouraged), avoid adiabatic compression of ullage. A hazard flag only, no propagation or ignition limit is computed.
- Near-critical: T_c = 309.52 K, p_c = 72.45 bar. `operating.ox_T` must be below T_c (config rule) and a warning appears above 0.97 T_c (a convention of this code).
- N2O is NOT offered as a regen coolant: CoolProp has no N2O thermal-conductivity model and no sourced heat-transfer property set is held.

## CEA enthalpy of the N2O card

N2O(g) dfH 81.6 kJ/mol (Gurvich, thermo.inp) + [h(T, p) - h_ideal-gas(298.15 K)] from the EOS; below p_sat the saturated-liquid enthalpy at T (a liquid at 36 bar and at 45 bar differs by under 0.1 % in the card).
