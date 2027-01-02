---
stage: cooling
facts:
  Compares: "The [manifold model](manifold-distribution.md) with 3-D flow solutions of two rings"
  Result: Flow in each branch within 1.8 %. Pressure 3.0 to 5.7 % above the model on one ring, outside its limit of 2 %, and 1.9 to 3.1 % above it on the other, inside its limit
  Not covered: UNVALIDATED. No measured flow or pressure is part of the comparison
  Command line: "`bsep cfd run DIR --case square_ring_coarse`"
  Code: "`tools/compare_manifold_ring.py`, results in `data/verification/manifold_ring/`"
moved:
  the-two-rings: [what-was-run, rerun-plan-written-before-the-runs-2026-12-21]
  has-the-flow-settled: [transcription-note, time-resolved-plan-written-before-those-runs-2026-12-22]
  flow-in-each-branch: [bsep-prediction-written-before-any-cfd-number, result]
  pressure: [what-this-shows, rerun-results-2026-12-22, reading-against-the-plans]
  limits: [what-this-does-not-show, fields-mesh-m1]
  what-the-pressure-is-made-of: [the-missing-acceleration-term-derivation-2026-12-21, hand-calculation-of-the-port-pressure]
---
# Manifold CFD

Two ring manifolds were solved in OpenFOAM with the [runner in BSEP-Sim](../models/openfoam-runner.md) and compared with the one-dimensional model. The limits for each check were written down before the runs. A check that missed its limit is marked **outside**.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## The two rings

| Item | Square ring | Ring of the demo engine |
|---|---|---|
| Section | 6.4 mm square | 9.99 mm square |
| Mean radius | 30.1 mm | 40.2 mm |
| Branches | 9, each 1.5 mm by 3.0 mm | 24, each 2.08 mm by 2.0 mm |
| Port | one, at 20° | one, midway between two branches |
| Known before the run | yes, this repeats an older case | no |
| Meshes | 0.20, 0.55 and 1.44 million cells | 0.21 and 0.49 million cells |

Most of each branch is a porous zone that stands for the cooling channel. The branches end in the open at the same pressure. The turbulence model is k-omega SST with wall functions.

<figure markdown>
![Speed in the plane of the square ring, with the jet from the port striking the inner wall](../img/figures/ring-speed.webp)
<figcaption>Speed in the plane of the square ring, from the older case. The jet from the port hits the inner wall and splits.</figcaption>
</figure>

## Has the flow settled?

A steady solver gives a usable answer only if the flow stops changing. The limit is a change of 0.1 % in every branch.

| Runs | Change in the worst branch | Result |
|---|---:|---|
| Steady, square ring, three meshes | 0.32 to 0.39 % | **outside**, not converged |
| Steady, demo ring, two meshes | 0.20 and 0.78 % | **outside**, not converged |
| Solved in time, square ring, two meshes | 0.08 % | settled |
| Solved in time, demo ring, two meshes | 0.05 and 0.07 % | settled |

The jet from the port keeps swinging. The rings were therefore solved again step by step in time and averaged over eight filling times of the ring. The tables below use those settled runs.

A run that did not finish, or is too short to judge, has every check marked **NOT CHECKED** by the software.

## Flow in each branch

| Settled run | Least flow over the mean | Most | Largest difference from the model, limit 1.5 % |
|---|---:|---:|---:|
| Square ring, coarse | 0.985 | 1.009 | 1.12 % |
| Square ring, medium | 0.983 | 1.010 | 1.38 % |
| Demo ring, coarse | 0.980 | 1.005 | 1.78 %, **outside** |
| Demo ring, medium | 0.984 | 1.004 | 1.42 % |

The two branches beside the port get the least flow in the CFD and in the model. The CFD is less even than the model in every run.

## Pressure

Pressure needed at the port, above the open ends. The model is run with both limits of the ring speed that the side flow keeps.

| Settled run | CFD | Above the model | Limit |
|---|---:|---:|---|
| Square ring, coarse | 5.531 bar | 3.8 and 5.0 % | 2 %, **outside** |
| Square ring, medium | 5.566 bar | 4.5 and 5.7 % | 2 %, **outside** |
| Demo ring, coarse | 8.057 bar | 1.9 and 2.4 % | 5 %, inside |
| Demo ring, medium | 8.113 bar | 2.6 and 3.1 % | 5 %, inside |

### What the pressure is made of

A branch that ends in the open loses the speed of the liquid at its exit. The model counts that with \(K_{out} = 1\), which is the default. An older comparison was run with 0, and that caused 52 to 57 % of the gap it showed.

| Loss | Square ring, by hand | Square ring, CFD, medium | Demo ring, by hand | Demo ring, CFD, medium |
|---|---:|---:|---:|---:|
| Port to ring | 41.4 kPa | 41.0 kPa | 25.9 kPa | 32.0 kPa |
| Ring to exit | 500.7 kPa | 515.7 kPa | 771.3 kPa | 779.3 kPa |
| Total | 542.1 kPa | 556.6 kPa | 797.1 kPa | 811.3 kPa |

The hand value takes the speed of the jet as lost in the ring. It was worked out after the first runs, so it explains them and does not predict them. The model gives part of that speed back as pressure, so it takes less from the port to the ring than the CFD on both rings.

Just after the entry of a branch the pressure falls by more than friction and the entry loss. The check allows 0.7 to 1.3 times the pressure of the branch speed. The square ring gives 1.27 to 1.30. The demo ring gives 1.42 to 1.48, which is **outside**, and the model has no term for the rest.

## Why the square ring misses its limit

The verdict stands: the pressure of the square ring is outside its limit of 2 %. The gap to the model was taken apart with `python tools/ring_branch_study.py`. The model is the one with the smaller gap, in which the side flow keeps the ring speed. The parts add up to the gap.

| Part of the gap, kPa | Coarse | Medium | Fine | Coarse, in time | Medium, in time |
|---|---:|---:|---:|---:|---:|
| Port to ring: the speed of the jet is lost and the port has friction | 8.9 | 7.9 | 9.2 | 8.8 | 8.8 |
| Entry of a branch, above half the pressure of its speed | 4.9 | 3.6 | 0.0 | 4.6 | 3.1 |
| Open part of a branch, above pipe friction | −1.4 | 0.1 | 3.6 | −1.4 | 0.4 |
| Uneven flow at the end of the open part | 8.4 | 6.7 | 6.4 | 8.1 | 6.9 |
| Porous block, above its formula | 0.2 | 4.8 | 8.1 | 0.1 | 4.5 |
| Sum | 21.0 | 23.1 | 27.2 | 20.2 | 23.8 |

The porous block is the only part that keeps growing with a finer mesh, so it is the reason why the pressure does not reach a final value. The block stands for the cooling channel. Its formula adds the friction of a developed pipe flow to the drop of the resistance. A resistance flattens the velocity, so the flow in the block is not developed pipe flow. A layer 28 µm thick is left on the wall, and it needs more pressure than pipe friction does. The nearest cells of the ring meshes lie 87 to 120 µm from the wall and do not see it.

| Second part of one branch by itself | Pressure at its start |
|---|---:|
| Formula of the case | 437.5 kPa |
| By hand, with the layer on the wall | 470.5 kPa |
| OpenFOAM, meshes of the coarse, medium and fine ring | 439.2, 443.2 and 446.1 kPa |
| OpenFOAM, mesh that resolves the wall | 466.1 kPa |

The runs are in `data/verification/manifold_ring/branch_study.json`. A still finer mesh gave 466.9 kPa. It was stopped before its planned end. The value had moved by 2 Pa in its last 70 steps. No loss coefficient follows from this study, because the layer belongs to the porous block and not to a channel.

This is a fault of the test case and not of the 1-D model. It works against the model, because a finer ring mesh would raise the CFD pressure by about 5 % for a reason that a real channel does not have. The ring of the demo engine has the same block. By hand its layer adds 7 %.

### Planned: the block with slip walls

This was written on 2026-12-22, before the runs. The cases `square_ring_slip_coarse_time` and `square_ring_slip_medium_time` give the block slip walls and one resistance that holds its whole drop, 437.5 kPa. Everything else is as before. A trial with 63,000 cells, stopped after 185 steady steps, gave 550 kPa at the port.

| Expected | Value |
|---|---|
| Port pressure on both meshes | 545 to 552 kPa |
| Change of the port pressure between the meshes | below 0.3 % |
| Port pressure against the model, limit 2 % as before | still **outside**, by about 3 % |
| Port pressure against the hand value of 542.1 kPa | within 2 % |

The limit is unchanged. The cases above keep their verdict.

### Results with slip walls (2026-12-23)

GitHub Actions run 51181382612. Both runs met the averaging limits. **The square ring still misses its limit of 2 %, with +3.0 % on both meshes.**

| | Expected | Coarse | Medium |
|---|---|---:|---:|
| Port pressure | 545 to 552 kPa | 548.6 kPa | 548.9 kPa |
| Change between the meshes | below 0.3 % | | +0.04 % |
| Against the model, limit 2 % | about +3 % | +3.0 % **outside** | +3.0 % **outside** |
| Against the hand value of 542.1 kPa | within 2 % | +1.2 % | +1.2 % |

With the slip walls the pressure no longer changes with the mesh. The rest of the miss belongs to the model and is 16.0 kPa on the medium mesh.

| Part of the gap, kPa | Medium, block with walls | Medium, block with slip walls |
|---|---:|---:|
| Port to ring | 8.8 | 8.8 |
| Entry of a branch | 3.1 | 3.1 |
| Open part of a branch | 0.4 | 0.4 |
| Uneven flow at the end of the open part | 6.9 | 6.9 |
| Porous block | 4.5 | −3.3 |
| Sum | 23.8 | 16.0 |

The two largest parts are left out of the 1-D model: the jet of the port loses its speed in the ring, and the flow in a short branch is still uneven when it reaches the block. The hand value counts the lost jet and the friction of the port, and is therefore closer. The model gives a port pressure that is about 3 % too low on this ring.

## Does the mesh matter?

| Change between two meshes | Port pressure, limit 2 % | Least branch flow, limit 0.3 % |
|---|---:|---:|
| Square ring, steady, medium to fine | +0.73 % | +0.07 % |
| Square ring, in time, coarse to medium | +0.64 % | −0.26 % |
| Demo ring, steady, coarse to medium | +1.10 % | +0.12 % |
| Demo ring, in time, coarse to medium | +0.70 % | +0.37 %, **outside** |

The flow split of the demo ring is therefore not shown to be independent of the mesh. The pressure of the square ring still rises with each finer mesh, so it has not been shown to reach a final value.

## Limits

- No measured flow or pressure is held, so the manifold model stays UNVALIDATED.
- The rings have straight branches. The spiral of real channels and the outlet ring are missing.
- An older pair of runs on the square ring, with 0.41 and 1.18 million cells, did not settle either. They are in `data/verification/manifold_cfd/`, and the [hand calculations](hand-calcs.md#manifold-cfd) use them.

## Repeat it

```bash
bsep cfd run my_case --case square_ring_medium_time --nprocs 4
bsep cfd results my_case
python tools/compare_manifold_ring.py          # the checks on the stored results
```
