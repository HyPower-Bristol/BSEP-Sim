---
stage: injector
about:
  Code: "`bsep_sim/injector/n2o.py` (flux models), `bsep_sim/injector/orifice.py` (sizing), `bsep_sim/props/n2o.py` (CoolProp NitrousOxide, Lemmon & Span 2006), `bsep_sim/engine/propellants.py` (feed checks and warnings)"
  Tests: "`tests/test_injector_n2o.py`, `tests/test_propellants.py`"
  Hand checks: "`bsep_sim/validation/handcalc.py` (`_orifice`, `_n2o_feed`; `bsep handcalc configs/example_2kN_30bar_n2o_ipa.yaml`)"
  Sources: "Waxman et al. 2013, NASA NTRS 20190001326 (`data/external/n2o-injector-primaries/`). Dyer et al. 2007 and Solomon are NOT held; their equations are taken as printed in Waxman Eqs 6-9"
---
# Injector: plain orifices, N2O two-phase flow (SPI, HEM, Dyer NHNE)

Three published models for the mass flux of nitrous oxide through an injector orifice, where the liquid flashes as its pressure falls.

## Status

The flux models are implemented as published, and the discharge coefficient is an input. The only held-out check is one quoted point (below), so the models are UNVALIDATED as predictors beyond the scatter stated by the source. The original papers of Dyer et al. 2007 and Solomon were not available, and their equations are taken as printed in Waxman Eqs 6-9.

## Why N2O is different

N2O is stored saturated: at 15 C the vapour pressure is 45 bar, and the injector inlet sits at or just below it. The static pressure inside an orifice falls below the vapour pressure, so the liquid flashes or cavitates and the mass flux stops following the single-phase formula (Waxman Sec. I). Waxman's findings used here: (1) critical (choked) flow appears when the downstream pressure falls sufficiently below the vapour pressure, about \(p_2/p_{\mathrm{sat}}\) < 0.8 (Fig 21), and mass flow is then insensitive to chamber pressure; (2) this was seen for orifices of large L/D and is not expected for thin plates; (3) SPI Cd measured 0.6-0.8, falling with hole diameter and depending on inlet geometry (square, rounded, chamfered), and the effective Cd falls in the two-phase regime; (4) the Dyer model with a single Cd of 0.66 was within +-10 % only for part of the tests, and with a Cd chosen per injector (0.6-0.8) almost all critical flows were within +-10 % and most within +-5 %.

## Equations (per unit flow area, Cd = 1; mdot = Cd A G)

\(G\) is the mass flux, state 1 the inlet and state 2 the chamber.

| Model | Form | Source |
|---|---|---|
| SPI | \(G = \sqrt{2 \rho_1 (p_1 - p_2)}\) | Waxman Eq 2 |
| HEM | \(G = \rho_2 \sqrt{2 (h_1 - h_2)}\), \(s_2 = s_1\), equilibrium two-phase state at \(p_2\). The critical flux is the maximum over \(p_2'\) from \(p_2\) to \(p_1\) | Waxman Eqs 3-4 |
| NHNE (Dyer, as corrected by Solomon) | \(G = \dfrac{\kappa}{1 + \kappa} G_{SPI} + \dfrac{1}{1 + \kappa} G_{HEM}\), \(\kappa = \sqrt{\dfrac{p_1 - p_2}{p_v - p_2}}\), \(p_v = p_{sat}(T_1)\) | Waxman Eqs 8-9 |

In single phase, \(p_2 \ge p_v\), all three are SPI. The upstream state is liquid at \((T_1, p_1)\), and when \(p_1 \le p_{sat}(T_1)\) (self-pressurised feed, the usual case) the saturated liquid at T1 (the tank liquid; flashing in the lines is isenthalpic so the enthalpy is unchanged). HEM uses CoolProp's isentropic two-phase flash and a bounded optimiser for the critical maximum. `hem_at_p2` (flux at the chamber pressure without the choking maximum) is also reported, since Dyer's original form evaluates HEM at p2.

**Documented default: NHNE.** It is the published model that blends the two limits, and it is the one with source-stated accuracy. The CLI and JSON always show SPI, HEM and NHNE side by side; when their spread is large the sizing is flagged. Choice is `orifice_injector.n2o_model`.

## Held-out check (one point, residuals recorded, nothing tuned)

Waxman Figs 11-12, injector 3, N2O, T1 280 K, P1 4.85 MPa, supercharge 1.17 MPa (equal to p1 - p_sat(280 K) within 1 %): SPI Cd about 0.77 at low dP, effective Cd "approximately 0.6" at dP 2.28 MPa (read from a figure, so the 0.6 is itself rounded). The effective Cd is \(0.77 \, G_{model}/G_{SPI}\).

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

The tank temperature fixes the vapour pressure (CoolProp). `n2o_p_sat_margin` = \(p_{\mathrm{sat}}\) - [Pc (1 + dp/Pc) + orifice + lines]; negative means self-pressurisation cannot deliver the pressure and a pressurant or warmer tank is needed. `feed.p_ox_delivery` above \(p_{\mathrm{sat}}\) flags a supercharged tank. Ullage, pressurant mass and blowdown are not modelled: state \(T_{\mathrm{tank}}\) and \(p_{\mathrm{sat}}\) only. Tank temperature changes during a burn (evaporative cooling lowers \(p_{\mathrm{sat}}\)); this is not modelled.

## Hazards and warnings (every N2O run)

- Decomposition: N2O has a positive heat of formation (+81.6 kJ/mol), decomposes exothermically, and runaway decomposition has burst vessels (Waxman 2013 Sec. III-B, citing Karabeyoglu et al. 2008, not held). Mitigations stated there: oxygen-system cleaning, keep vapour out of lines upstream of the injector (this is also why a cavitating venturi is discouraged), avoid adiabatic compression of ullage. A hazard flag only, no propagation or ignition limit is computed.
- Near-critical: \(T_{c}\) = 309.52 K, \(p_{c}\) = 72.45 bar. `operating.ox_T` must be below \(T_{c}\) (config rule) and a warning appears above 0.97 \(T_{c}\) (a convention of this code).
- N2O is NOT offered as a regen coolant: CoolProp has no N2O thermal-conductivity model and no sourced heat-transfer property set is held.

## CEA enthalpy of the N2O card

N2O(g) dfH 81.6 kJ/mol (Gurvich, thermo.inp) + [h(T, p) - \(h_{\mathrm{ideal}}\)-gas(298.15 K)] from the EOS; below \(p_{\mathrm{sat}}\) the saturated-liquid enthalpy at T (a liquid at 36 bar and at 45 bar differs by under 0.1 % in the card).
