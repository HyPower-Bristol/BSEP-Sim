# Injection velocity, momentum ratio and spray angle

**Code:** `bsep_sim/injector/spray.py`. **Tests:** `tests/test_injector_spray.py`.

Every sized injector (`bsep injector CONFIG`, the server task `injector`, the Injector page) carries a jet table: velocity of each circuit, momentum of each circuit, the ratios between them and, for swirl elements, the cone angle.

## Equations

| Quantity | Form | Source |
|---|---|---|
| Plain jet velocity | V = mdot / (rho A), mean over the hole area | Huzel and Huang SP-125 (`huzel1971design`) Eq 4-39 |
| Momentum ratio | R = (mdot V)_ox / (mdot V)_fuel | SP-125 Eq 4-42 |
| Axial momentum ratio | the same with the axial velocity of each swirled sheet | definition |
| Momentum flux ratio | J = (rho V^2)_fuel / (rho V^2)_ox | definition |
| Swirl exit filling | phi_e = phi / sqrt(3 - 2 phi) | Yoon and Ahn 2018 Eqs 4-8 |
| Swirl axial velocity | Vx = mdot / (rho phi_e pi R_n^2) | same |
| Swirl cone half-angle | tan a = sqrt(2) A phi_e / sqrt(2 - phi_e), Vt = Vx tan a | same |
| Resultant angle of two streams | tan b = sum(mdot Vr) / sum(mdot Vx) | SP-125 p. 129, Yoon and Ahn 2018 Eqs 13-14 |

A is the geometric characteristic of the swirler with the friction term, and phi its filling coefficient ([swirl hydraulics](injector-swirl.md)). Each swirler is evaluated with the friction model at the pressure drop that passes the design flow.

Two cone angles are listed for a swirl element. The exit angle is the visible cone: on the held cold-flow data it is within 1 to 7 degrees, while the free-surface angle used to size the element is 18 to 36 degrees wide of the measurements ([swirl hydraulics](injector-swirl.md)).

## Ranges and flags

- The sheet model takes the axial velocity from the exit filling and the tangential velocity from angular momentum, and it does not conserve energy at the exit. For inviscid flow the resultant is up to 3.5 % above sqrt(2 dP / rho). A result above that value is flagged.
- Velocities of swirl elements inherit the swirl model's discharge coefficient, which over-predicts held data by 6 to 63 % ([injector CFD and SPH](../verification/injector-cfd.md)). Read them as design values until the elements are cold-flowed.
- The combined angle of the two swirled sheets is the momentum balance of Yoon and Ahn Eqs 13-14, which they attribute to earlier work and describe as assuming that the sheets combine completely outside the injector. No merged-spray angle is held to score it, so it is UNVALIDATED.
- N2O jets use the inlet liquid density. Flashing in the hole raises the true velocity, so the value and the momentum ratio are low.
- A gas-like fuel density (below 200 kg/m3) makes the incompressible jet velocity wrong, and is flagged.
- No cone angle is given for plain round jets. Their spread by break-up is not modelled.

## Checks

- SP-125 Sample Calculation 4-8 prints momentum ratios of 1.97 (A-1) from velocities of 121 and 144 ft/s. The same inputs give 1.97 here.
- A-2: (285.2 x 89.6) / (54.5 x 790) = 0.594.
- Swirl tangential velocity against angular momentum from the inlets, inviscid: Vt r_ma = V_in R_in, with V_in = mdot / (rho n pi r_in^2) and r_ma = R_n sqrt((2 - phi_e) / 2). For every geometry tested the two routes agree to rounding.

The last check confirms the algebra of the source's model, not a measurement. No jet velocity or momentum ratio from a test is held.
