# Manifold optimisation, checked with 3-D flow

**Question:** does a ring shape chosen with the 1-D model feed the channels more evenly in a 3-D flow solution, by more than the solution changes with the mesh?

**Status:** plan and 1-D answers written. The 3-D runs of the chosen rings are NOT CHECKED yet.

The optimiser is described in [manifold optimisation](../models/manifold-optimise.md). The 3-D cases, their settings and the results of the starting ring are in [manifold CFD cross-check](manifold-cfd-results.md).

## Plan, written before the runs (2026-12-22)

**Starting ring.** The inlet ring of `configs/demo_3kN_40bar.yaml`: 24 channels, one port, header 9.99 mm square. Its time-resolved runs on two meshes exist already and are used as they are. Its results were known when this plan was written. No 3-D run of the two chosen rings exists, so those are blind.

**Chosen rings.** Up to two ports are allowed. Every limit is the value of the starting ring.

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

**What the 3-D runs are expected to show.** The starting ring has a 3-D spread of 2.46 % (coarse) and 2.03 % (medium), about four times the 1-D value, because the port jet disturbs the channels beside it and the 1-D model has no port jet. If that disturbance follows the port dynamic head, a quarter of the head gives a quarter of the spread:

- Even ring: 0.6 % on the coarse mesh and 0.5 % on the medium one.
- Small ring: port head 22.5 kPa against 23.0 kPa, so about the same spread as the start, 2.0 to 2.4 %.

These two figures are estimates and carry no limit.

**Cases.** `demo_even_coarse_time`, `demo_even_medium_time`, `demo_small_coarse_time`, `demo_small_medium_time`. Same solver, turbulence model, schemes, averaging and number of cells across the header as `demo_ring_coarse_time` and `demo_ring_medium_time`. The time step keeps the same Courant number in the port or the stubs, whichever is the faster.

| Check | Limit |
|---|---|
| Averaged long enough | as in the time-resolved plan: halves within 0.1 % per channel flow and 0.5 % for the port total. A run outside this makes the comparison NOT CHECKED |
| Mesh difference | the largest change of a quantity between the two meshes, of either ring being compared |
| **Even ring: gain in spread** | reported only if it is larger than the mesh difference on both meshes |
| Even ring: gain in port total pressure | same rule |
| **Small ring: volume saved** | reported only if the spread and the port total pressure are no higher than those of the start, within the mesh difference, on both meshes |
| Channel flows against the 1-D rows | within 1.5 % |
| Port total pressure against the 1-D rows | within 5 % |
| Head beyond friction and entry loss | 0.7 to 1.3 q. The starting ring misses this (1.42 to 1.48) |
| Mesh change of each chosen ring | port total below 2 %, lowest channel flow below 0.3 % |
