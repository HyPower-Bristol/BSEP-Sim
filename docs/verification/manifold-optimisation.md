---
stage: feed
facts:
  Compares: "The ring shapes chosen by the [1-D model](../models/manifold-optimise.md) with 3-D flow solutions of the same rings"
  Result: Two ports in place of one bring the spread from 2.03 to 0.50 % on the medium mesh. The ring of least volume misses its pressure limit
  Not covered: UNVALIDATED. No measured flow is involved. One engine, inlet ring only
  Command line: "`bsep ring ENGINE --cfd START_COARSE START_MEDIUM CHOSEN_COARSE CHOSEN_MEDIUM`"
  Code: "`tools/compare_manifold_ring.py`, results in `data/verification/manifold_ring/cfd/`"
---
# Ring shape checked with 3-D flow

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Question and answer

Does a ring shape chosen with the 1-D model feed the channels more evenly in a 3-D flow solution, by more than the solution changes with the mesh?

Answered for the demo engine's inlet ring on 2026-12-22. For the even ring the answer is yes. Two ports in place of one bring the spread of the channel flows from 2.03 to 0.50 % on the medium mesh, a gain of 1.53 points against a mesh difference of 0.43. For the small ring the answer is no. It halves the volume and is more even, but it needs more port pressure than the start, so it fails its limit. No measured flow is involved.

The optimiser is described in [Ports and header size of the ring](../models/manifold-optimise.md). The 3-D cases, their settings and the results of the starting ring are in [manifold CFD cross-check](manifold-cfd-results.md).

## Plan, written before the runs (2026-12-22)

The starting ring is the inlet ring of `configs/demo_3kN_40bar.yaml`: 24 channels, one port, header 9.99 mm square. Its time-resolved runs on two meshes exist already and are used as they are. Its results were known when this plan was written. No 3-D run of the two chosen rings exists, so those are blind.

For the chosen rings up to two ports are allowed. Every limit is the value of the starting ring.

| | Start | Even: most even flow, no more volume | Small: least volume, no less even, no more pressure |
|---|---|---|---|
| Ports | 1 | 2 | 2 |
| Header side, mm | 9.99 | 9.99 | 7.05, rounded up to 7.10 |
| Ring volume, cm³ | 25.2 | 25.2 | 12.2 |
| 1-D spread, (highest − lowest) / mean, gamma 0 / 1 | 0.641 / 0.297 % | 0.150 / 0.072 % | 0.582 / 0.279 % |
| Spread by hand, gamma 0 / 1 | 0.642 / 0.301 % | 0.150 / 0.072 % | 0.582 / 0.278 % |
| 1-D lowest channel flow over the mean, worst gamma | 0.9959 | 0.9991 | 0.9965 |
| 1-D port total pressure, worst gamma, bar | 7.910 | 7.761 | 7.905 |
| Port total pressure by hand with the whole port head lost, bar | 7.971 | 7.779 | 7.981 |

### What the 3-D runs are expected to show

The starting ring has a 3-D spread of 2.46 % (coarse) and 2.03 % (medium), about four times the 1-D value, because the port jet disturbs the channels beside it and the 1-D model has no port jet. If that disturbance follows the port dynamic head, a quarter of the head gives a quarter of the spread:

- Even ring: 0.6 % on the coarse mesh and 0.5 % on the medium one.
- Small ring: port head 22.5 kPa against 23.0 kPa, so about the same spread as the start, 2.0 to 2.4 %.

These two figures are estimates and carry no limit.

The cases are `demo_even_coarse_time`, `demo_even_medium_time`, `demo_small_coarse_time`, `demo_small_medium_time`. Same solver, turbulence model, schemes, averaging and number of cells across the header as `demo_ring_coarse_time` and `demo_ring_medium_time`. The time step keeps the same Courant number in the port or the stubs, whichever is the faster.

| Check | Limit |
|---|---|
| Averaged long enough | as in the time-resolved plan: halves within 0.1 % per channel flow and 0.5 % for the port total. A run outside this makes the comparison NOT CHECKED |
| Mesh difference | the largest change of a quantity between the two meshes, of either ring being compared |
| **Even ring: gain in spread** | reported only if it is larger than the mesh difference on both meshes |
| Even ring: gain in port total pressure | same rule. Since a review on 2026-12-22 the check in the suite also fails an even ring whose port pressure is higher than at the start by more than the mesh difference. The ring here needs less |
| **Small ring: volume saved** | reported only if the spread and the port total pressure are no higher than those of the start, within the mesh difference, on both meshes |
| Channel flows against the 1-D rows | within 1.5 % |
| Port total pressure against the 1-D rows | within 5 % |
| Head beyond friction and entry loss | 0.7 to 1.3 q. The starting ring misses this (1.42 to 1.48) |
| Mesh change of each chosen ring | port total below 2 %, lowest channel flow below 0.3 % |

## Results (2026-12-22)

GitHub Actions run 51012190993. One record per run in `data/verification/manifold_ring/cfd/`, checked again by `python tools/compare_manifold_ring.py`. All four runs reached their planned length and met the averaging limits. **Outside** marks a missed limit.

| | Start, coarse | Start, medium | Even, coarse | Even, medium | Small, coarse | Small, medium |
|---|---|---|---|---|---|---|
| Cells | 207,866 | 494,088 | 225,748 | 536,160 | 326,148 | 823,938 |
| Halves differ by, channel flow. Limit 0.1 % | 0.05 % | 0.07 % | 0.07 % | 0.05 % | 0.07 % | 0.08 % |
| Spread of the channel flows | 2.46 % | 2.03 % | 0.59 % | 0.50 % | 1.71 % | 1.08 % |
| Lowest channel flow over the mean | 0.9803 | 0.9839 | 0.9963 | 0.9965 | 0.9882 | 0.9932 |
| Port total pressure, bar | 8.057 | 8.113 | 7.814 | 7.872 | 8.118 | 8.164 |
| Largest difference to the 1-D channel flows. Limit 1.5 % | 1.78 % **outside** | 1.42 % | 0.32 % | 0.30 % | 1.01 % | 0.52 % |
| Port total over the 1-D rows. Limit 5 % | +2.4 / +1.9 % | +3.1 / +2.6 % | +0.8 / +0.7 % | +1.5 / +1.4 % | +3.2 / +2.7 % | +3.8 / +3.3 % |
| Head beyond friction and entry loss, over q. Limit 0.7 to 1.3 | 1.48 **outside** | 1.42 **outside** | 1.33 **outside** | 1.31 **outside** | 1.42 **outside** | 1.36 **outside** |

### Even ring against the start

| | Coarse | Medium | Mesh difference | Reported |
|---|---|---|---|---|
| Spread, lower by | 1.87 points | 1.53 points | 0.43 points | yes |
| Port total pressure, lower by | 24.4 kPa | 24.2 kPa | 5.8 kPa | yes, 3.0 % |

The spread estimated before the runs from the port dynamic head was 0.6 % (coarse) and 0.5 % (medium). The runs gave 0.59 and 0.50 %. The hand calculation of the port pressure gave 19.3 kPa less than the start.

### Small ring against the start

| | Coarse | Medium | Mesh difference | Inside the limit |
|---|---|---|---|---|
| Spread, lower by | 0.76 points | 0.95 points | 0.62 points | yes |
| Port total pressure, **higher** by | 6.1 kPa | 5.0 kPa | 5.6 kPa | no, the coarse mesh is over |

The limit had to hold on both meshes, so the volume saving of 51 % is not claimed. The medium mesh is also above the start, by less than the mesh difference. The 1-D model gave the small ring 0.5 kPa less than the start. It leaves out the port friction and the lost port head. The hand calculation that counts them gave 1.0 kPa more, 7.981 bar against 7.971 bar, and was in the plan. The optimiser now carries that sum as a check of its own, and the small ring fails it before any 3-D run. The spread estimated for the small ring, 2.0 to 2.4 %, was too high.

### Mesh change, coarse to medium

| | Port total, limit 2 % | Lowest channel flow, limit 0.3 % |
|---|---|---|
| Even ring | +0.74 % | +0.02 % |
| Small ring | +0.56 % | +0.50 % **outside** |

![Start: pressure and speed at mid height, medium mesh](img/manifold_optimise/start_ring.png)

![Even ring with two ports: pressure and speed at mid height, medium mesh](img/manifold_optimise/even_ring.png)

One jet at 7.6 m/s strikes the inner wall of the starting ring and runs along it past the first channels. With two ports each jet has half the speed and a quarter of the dynamic head. The colour scales of the two pictures differ. The pictures show the last written time and no average.

## What this does not show

- The outlet ring is not in the 3-D cases. With an outlet ring the best inlet can be another one, see [the outlet ring matters](../models/manifold-optimise.md#the-outlet-ring-matters).
- Two ports with equal flow need a feed line that splits evenly. That split is an input here.
- One engine, one flow, straight stubs with a porous zone in place of the channels, and no measurement.
