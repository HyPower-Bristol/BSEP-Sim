# Pressure-part checks, load split and wall sizing

**Code:** `bsep_sim/structures/checks.py`, on the results of `survival.py`. **Tests:** `tests/test_structures_checks.py`.

**Status:** UNVALIDATED for a chamber. The formulas are checked by hand and by numerical integration. No proof, burst or collapse test of a printed chamber is held.

It runs with every cooled design that has a `structures` block, in `bsep checks CONFIG`, the server task `survival` and the Structure page.

<a id="what-is-checked"></a>
## What is checked

Each check reads PASS, FAIL or NOT CHECKED. The verdict is FAIL when one fails and INCOMPLETE when none fails but one was not checked. It is PASS only when every check ran and passed.

| Check | Runs when |
|---|---|
| Jacket and closeout at proof and burst pressure | always |
| Inlet and outlet manifold at proof and burst | `cooling.manifold` and `structures.header_wall` are set |
| Liner buckling between the ribs, and as a ring held by the ribs | always |
| Collapse while firing, shakedown, ratcheting | always |
| Creep rupture of the hot face | rupture tests are held for the liner ([creep](creep.md)) |
| Low-cycle fatigue | the material condition has a reduction of area |
| Flange bolts, injector plate | `structures.flange`, `structures.injector_plate` |
| Pressure surge when a valve closes | never here: add the surge to `structures.meop_g` |

A strength used beyond the temperatures it is held for cannot give a PASS. A negative margin fails in any case.

## Primary and secondary stress

- **Primary** stress carries the pressure: the membrane stress of the wall ring and the bending of the liner between the ribs. It does not relax. Too much of it bursts the wall.
- **Secondary** stress comes from held-back thermal expansion: the gradient through the liner, and the restraint of the liner by the cooler closeout. It relaxes when the metal yields, so it cannot burst the wall. It can yield the wall at every fire.

**Limit for primary stress.** A rectangular section with yield strength σ_y carries a membrane stress P_m and an elastic bending stress P_b until (P_m/σ_y)² + P_b/(1.5 σ_y) = 1. The reference stress is σ_y divided by the factor on the load that reaches this limit. Its ratio to σ_y must stay below 1.

**Limits for secondary stress.** The elastic range, primary reference plus secondary, must stay within the sum of the yield strengths hot and cold. Then the wall shakes down to elastic cycles. The Bree diagram (Bree 1967) gives the ratchet region from the primary reference stress and the through-wall thermal stress.

Demo engine, worst stations while firing, MPa:

| Member | Membrane | Bending | Gradient | Restraint | Yield | Pressure / limit | Range / limit |
|---|---|---|---|---|---|---|---|
| Liner, x −2 mm | 14 | 3 | 613 | −1543 | 207 | 0.07 | 1.59 |
| Rib | 8 | 0 | 0 | 0 | 979 | 0.01 | 0.00 |
| Closeout, x 59 mm | 125 | 5 | 0 | 1043 | 1157 | 0.11 | 0.51 |

Pressure uses 7 % of what the liner can carry. The temperature takes it past shakedown, so it yields at every fire and fatigue sets its life. A thicker liner would make that worse.

The closeout row leaves the whole gas and coolant pressure to the closeout, which is an upper bound.

## Wall sizing

The thinnest closeout and header wall that pass proof and burst:

- hoop: p (r_i + t/2) / t = S gives t = p r_i / (S − p/2), with σ_y cold at proof and σ_u at temperature at burst
- panel between the ribs: t = l √(p / 2σ_y) at first yield, and t = l √(p / 4σ_u) at plastic collapse
- header, as a round tube: t = p d / 2S

Demo engine: 0.38 mm of closeout is needed for the burst pressure of 150 bar(g), against 1.5 mm given.

## Hand checks

- Closeout at burst: p 15.0 MPa, r_i 33.68 mm in the chamber, σ_u 1331 MPa: 15.0 × 33.68 / (1331 − 7.5) = 0.382 mm.
- Reference stress, P_m 100 and P_b 150 MPa at σ_y 200 MPa: k² × 0.25 + k × 0.5 = 1 gives k = 1.236, so the reference stress is 161.8 MPa.
- The tests also find the collapse load of that section by integrating the stress over its thickness, and get the same factor.

## Limits

- Elastic stresses and simple collapse formulas. Welds, ports, corners and defects are not covered.
- The restraint of the closeout is not in the Bree diagram.
- Proof and burst factors are those of the [survival page](structures-survival.md).
