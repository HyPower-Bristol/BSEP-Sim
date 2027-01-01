---
stage: structure
facts:
  Compares: The repeated-fire finite-element model with exact solutions
  Result: Boundaries of the Bree diagram within 2.8 %. One-element loop exact
  Not covered: No fired chamber has been compared. No creep
  Code: "`bsep_sim/structures/cyclic.py`, tests in `tests/test_cyclic_fea.py`, results in `data/verification/cyclic_fea/`"
moved:
  the-model: [what-it-is]
  checks: [1-elastic-limit-against-the-abaqus-matlab-bsep-wall-cell, 2-closed-forms-uniaxial-loop-and-the-bree-plate, hand-calculation-that-goes-with-it, mesh-and-time-step-convergence-this-case-fire-5]
  limits: [gaps, reproduce, 3-the-abaqus-3-d-sector-5-cycles-23x-case-gas-scale-0271]
---
# Repeated fires with plastic strain

The hot face of a chamber usually yields in every fire. What decides its life is how much it strains each time and whether the strain adds up. This model takes a section of the wall through several fires and gives both.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## The model

| Item | Choice |
|---|---|
| Section | half a channel pitch with liner, rib and closeout, in generalised plane strain |
| Elements | 8-node quadrilaterals, 202 of them |
| Material | yields by von Mises. Hardening is none or linear, between yield and ultimate strength |
| Data | wrought IN718 up to 1,255 K |
| Above 1,255 K | run twice, with the last value kept and with the strength falling to zero at the melting point |
| Temperature | conduction with time in the same section, with the start and stop of the [transient](../models/transient-regen.md) |
| Restraint | hoop and axial force, or strain, set at the edges |

The result is the plastic strain in each fire, the strain that remains, the residual stress and the thinning of the liner.

## Three-fire check

The app runs the section through three fires at the throat and at the hottest station, for both treatments of the data above 1,255 K and for both hardening laws. Each fire is the start, burn and stop of the transient block, then 300 s of soak. The coolant film, the pressures and the gas side come from that transient. The code is `bsep_sim/structures/three_fires.py`.

| Check | Survives | Fails | Basis |
|---|---|---|---|
| Limit load | the wall carries more than the pressure | less | plastic collapse of the section, at the hottest moment and at the end of the burn |
| Creep | below 10 % of the life used | 100 % | a test at 900 °C and 25 MPa that had not broken after 117.4 h (Chen, Dong and Yao 2021). Above 900 °C it is extrapolated |
| Fatigue | below 10 % | 100 % | the lowest of the universal slopes and the 300 K test curve of NASA TN D-7532 |
| Ratchet and ductility | below 50 % of the ductility | 100 % | plastic strain added up over the fires against the strain at fracture |
| Melting, as built | below 1,383 K | from 1,438 K | calculated and cited starts of melting of the Laves phase (Zhao 2020) |

Between the two columns the answer is "cannot say". A wall survives only when every check does, at both stations and for both treatments. The corner of the rib root is left out, because its strain has no limit as the mesh gets finer.

## Checks

**One element.** Strained by ±1 % with linear hardening, the stress is ±454.5 MPa on every leg, equal to the exact value.

**Bree diagram.** A plate under constant load \(X\) and a temperature gradient \(Y\) that comes and goes either stays elastic, yields back and forth, or grows with each cycle. Both are given as a stress over the yield strength. The limits between these cases are known exactly [@bree1967elastic].

| Load \(X\) | Elastic limit, model and exact | Start of growth, model and exact |
|---:|---:|---:|
| 0.2 | 0.806, 0.800 | 5.013, 5.000 |
| 0.4 | 0.606, 0.600 | 2.504, 2.500 |
| 0.6 | 0.407, 0.400 | 1.606, 1.600 |
| 0.8 | 0.202, 0.200 | 0.802, 0.800 |

<figure markdown>
![Limits found by the model on the Bree diagram](../img/figures/bree.svg){.diagram}
<figcaption>The points from the model on the exact lines of the Bree diagram.</figcaption>
</figure>

**Other programs.** The section was also compared with Abaqus, in 2-D and in 3-D, on a test case that this manual does not describe. Those write-ups were taken out when the manual moved to the demo engine. The files and the registry entries are still there for the [wall section](abaqus-wall-cell.md) and the [3-D sector](abaqus-3d-sector.md), whose first runs are partly withdrawn. `test_wall_cell_matches_abaqus_at_throat` repeats the 2-D comparison within 0.1 K and 0.2 %.

## Limits

- The metal does not creep in the model and has no effect of strain rate. The three-fire check estimates creep life beside it.
- The start and stop of a fire are assumed shapes, unless a table of the design gives them.
- Printed metal is weaker and less ductile than the wrought data.
- The section is straight, so differences of temperature along the channel are missing.
- Chambers of copper alloys have been fired until they cracked, and the results are [published](external-benchmarks.md#chambers-fired-to-failure). The model was run on two of the metals and [failed its limits](copper-chamber-life.md) by a little.

## References

<!-- references -->
