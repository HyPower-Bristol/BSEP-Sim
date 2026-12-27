---
stage: structure
facts:
  Gives: Every pressure-part check as PASS, FAIL or NOT CHECKED, the split into primary and secondary stress, and the wall thickness needed
  features: [S06, S09, S10]
  Known error: Not known. The formulas agree with hand calculations
  Not covered: UNVALIDATED for a chamber. No proof, burst or collapse test of a printed chamber is held
  Used in: "[Structure stage](../guide/structure.md), `bsep checks`"
  Code: "`bsep_sim/structures/checks.py`, tests in `tests/test_structures_checks.py`"
---
# Pressure-part checks, load split and wall sizing

It runs with every cooled design that has a `structures` block, in `bsep checks CONFIG`, the server task `survival` and the Structure page.

<a id="what-is-checked"></a>
## What is checked

Each check reads PASS, FAIL or NOT CHECKED. One row, the supply pressure, can also read ASSUMED. The verdict is FAIL when one fails and INCOMPLETE when none fails but one was not checked. It is PASS only when every check ran and passed.

| Check | Runs when |
|---|---|
| Maximum expected pressure covers the running jacket | always. Each circuit is held to `structures.meop_g`, or without it to the delivery pressure of its own propellant |
| Maximum expected pressure covers the supply | the design has a feed block. A closed valve puts the full supply pressure on the jacket. Below it this row, and every row at proof, burst or buckling that would pass, reads NOT CHECKED. With a relief valve that opens between the running pressure and the maximum (`structures.relief_g`) the row reads ASSUMED and the others count |
| Proof and burst factors | always. Below 1 fails. Below the standard passes and says so |
| Jacket and closeout at proof and burst pressure | always |
| Inlet and outlet manifold at proof and burst | `cooling.manifold` on every circuit and `structures.header_wall` are set |
| Liner buckling between the ribs, and as a ring held by the ribs | always |
| Collapse while firing, shakedown, ratcheting | always |
| Creep rupture of the hot face | `structures.n_fires` and `burn_time` are set, and rupture tests are held for the liner ([creep](creep.md)) |
| Low-cycle fatigue | an unprinted IN718 liner whose data have a reduction of area, a wall below 1033 K, the hottest fatigue test, and `required_cycles` or `n_fires` set. The larger of the two counts |
| Flange bolts at proof and burst | `structures.flange` with `gasket_load` (0 for a self-energising O-ring). A preload above the proof strength fails |
| Flange stays closed at proof pressure | the same with `preload_stress` |
| Injector plate at proof pressure | `structures.injector_plate` with its temperature `T` and `material` |
| Joint, one row for each | the design has a `structures.joints` list ([joints](structures-joints.md)). A joint that fails also shows when the jacket has no result |
| Flaw in the hot wall | `structures.flaw.depth` is set ([flaw](structures-crack.md)) |
| Print distortion | listed as NOT CHECKED when `structures.print_strain` is set, because it takes about 40 s: `bsep printstrain` |
| Wall outside the cooling jacket | listed as NOT CHECKED when part of the contour has no jacket |
| Pressure surge when a valve closes | never here: add the surge to `structures.meop_g` |

A check reads NOT CHECKED when

- an input it needs is blank. The value is still shown where a stand-in allows it, and the reason names the input
- strength, modulus, thermal expansion or the printed strength ratio is used outside the temperatures it is held for, and the check would otherwise pass. A negative margin stays FAIL
- the data belong to another condition, such as wrought rupture and fatigue tests for printed metal
- the calculation gives no number.

The report, the datasheet and the pages read their fatigue verdict and their pressure-part results from the same list. A FAIL fails the Structure stage and is named there.

The same rule holds in the module, `bsep checks`, the server and the page. When nothing can run, for example for a liner without strength data, the verdict itself is NOT CHECKED and `bsep checks` ends with exit code 1. A FAIL ends with exit code 3.

## Primary and secondary stress

- **Primary** stress carries the pressure: the membrane stress of the wall ring and the bending of the liner between the ribs. It does not relax. Too much of it bursts the wall.
- **Secondary** stress comes from held-back thermal expansion: the gradient through the liner, and the restraint of the liner by the cooler closeout. It relaxes when the metal yields, so it cannot burst the wall. It can yield the wall at every fire.

**Limit for primary stress.** A rectangular section with yield strength σ_y carries a membrane stress P_m and an elastic bending stress P_b until (P_m/σ_y)² + P_b/(1.5 σ_y) = 1. The reference stress is σ_y divided by the factor on the load that reaches this limit. Its ratio to σ_y must stay below 1.

**Limits for secondary stress.** The elastic range, primary reference plus secondary, must stay within the sum of the yield strengths hot and cold. Then the wall shakes down to elastic cycles. The Bree diagram (Bree 1967) gives the ratchet region from the primary reference stress and the through-wall thermal stress. The restraint by the closeout is not part of that diagram. If adding it to the wall gradient would move a member into the ratchet region, the check reads NOT CHECKED.

Demo engine, worst stations while firing, MPa:

| Member | Membrane | Bending | Gradient | Restraint | Yield | Pressure / limit | Range / limit |
|---|---|---|---|---|---|---|---|
| Liner, x −2 mm | 14 | 3 | 664 | −1588 | 164 | 0.09 | 1.72 |
| Rib | 8 | 0 | 0 | 0 | 979 | 0.01 | 0.00 |
| Closeout, x 59 mm | 125 | 5 | 0 | 1061 | 1157 | 0.11 | 0.51 |

The liner is taken at the hottest metal of the [wall section](heat-wall-section.md#which-checks-use-the-hotter-wall), 1,191 K, where the cooling run gives 1,163 K. With the restraint of the closeout added it reaches the ratchet region, so ratcheting reads NOT CHECKED.

Pressure uses 9 % of what the liner can carry there. The temperature takes it past shakedown, so it yields at every fire and fatigue sets its life. A thicker liner would make that worse.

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
- The closeout and ribs are taken to be the material of the liner.
- The bolts of `structures.flange` are checked at the strength given, with no loss at temperature. Those of `structures.joints` lose strength with `T_bolt`.
- The creep row shows a station that fails, with the spread of the tests counted, before one that is only outside the tests.
- Proof and burst factors are those of [@nasa2011jsc65828], as on the [survival page](structures-survival.md).

## References

<!-- references -->
