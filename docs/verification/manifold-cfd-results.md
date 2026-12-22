# Manifold CFD cross-check (OpenFOAM)

**Question:** does the 1-D manifold model (`bsep_sim/heat/manifold.py`, see [manifold distribution](manifold-distribution.md)) predict the same channel-to-channel flow split and the same pressure budget as a 3-D RANS solution of the same ring header?

**Status:** two archived meshes (m1, m2) and a rerun with the runner in BSEP-Sim (2026-12-22), on the same square ring and on the demo engine's inlet ring. No steady run settled. The time-resolved reruns settled. The flow split agrees within 1.5 % per stub on the square ring and, once settled, on the finer demo mesh. The port total pressure is 3.8 to 5.7 % above the 1-D model on the square ring, outside the 2 % limit, and 1.9 to 3.1 % above it on the demo ring, inside the 5 % limit. No measured data, so the manifold model stays unvalidated.

**Files:** `tools/compare_manifold_cfd.py` (`predict`, `compare`), `data/verification/manifold_cfd/bsep_predictions.csv` (blind), `comparison.csv` (every row, per mesh), `mesh_change.csv`, `coarse/` and `fine/` (CFD inputs to the comparison).

## What was run

**Geometry (as built on the CFD host):**
- Square ring header, 6.4 x 6.4 mm, centreline radius 30.1 mm, z = 0 to 6.4 mm.
- One radial port, 6.4 x 6.4 mm, at 20 deg, 30 mm long.
- Nine stubs at 0, 40, ... 320 deg, 1.5 mm tangential x 3.0 mm radial, rising axially from the ring top face for 40 mm.
- The last 30 mm of every stub is an isotropic Darcy-Forchheimer zone (d = 0, f = 367.80 1/m), sized so the porous zone alone gives 4.19 bar at 0.0349 kg/s per stub. Stub wall friction adds to that.
- Each stub exit is its own static p = 0 outlet. There is no outlet header.
- Fluid rho 792 kg/m3, mu 2.0e-3 Pa s, 0.314 kg/s at the port.

**Solver:** OpenFOAM v2406, simpleFoam (SIMPLEC), k-omega SST, nutUSpaldingWallFunction, linearUpwind with cellLimited gradients. Same settings on both meshes.

| | m1 (coarse) | m2 (fine) |
|---|---|---|
| base cell | 0.8 mm | 0.55 mm |
| cells | 409,912 | 1,176,917 |
| iterations | 3000 | 2500 |
| flows averaged over | iterations 2000-3000 | iterations 2000-2500 |
| per-stub flux swing, peak to peak | 0.06-0.35 % (last 1000 it.) | 0.08-0.42 % (2000-2500) |
| worst initial residual | 4.3e-3 | 3.8e-3 |
| y+ max (wall function) | 70.2 | 49.2 |

The averaging windows differ (m2's end time was cut from 3000 to 2500 to save time), which adds to the mesh-to-mesh differences below by an amount that was not separated.

## BSEP prediction (written before any CFD number)

Same geometry in the 1-D model: inlet ring only (the outlet ring is made large so it adds no loss), branch = porous-zone dp + Darcy friction over the 40 mm stub + K_in 0.5 on the stub dynamic head, K_out 0. Run at both tee-momentum bounds gamma 0 and 1; the two are physical bounds; they are no uncertainty estimate. A first version used the TC-A regen channel curve instead of the porous zone because the CFD geometry had not been confirmed; it was replaced after the CFD host described the as-built case, before any CFD result was seen, and is kept as `superseded/bsep_predictions_v0_superseded.csv`.

## Result

| Quantity | CFD m1 | CFD m2 | m1 to m2 | BSEP gamma 0 | BSEP gamma 1 |
|---|---|---|---|---|---|
| min channel flow / mean | 0.9837 (stub 1) | 0.9843 (stub 1) | +0.06 % | 0.9914 | 0.9961 |
| max channel flow / mean | 1.0074 (stub 5) | 1.0071 (stub 7) | -0.03 % | 1.0063 | 1.0029 |
| port total pressure (outlets static 0) | 5.547 bar | 5.616 bar | +1.3 % | 4.888 bar | 4.949 bar |
| port static pressure | 5.176 bar | 5.240 bar | +1.3 % | 4.517 bar | 4.578 bar |
| mean stub-inlet total pressure | 5.024 bar | 5.112 bar | +1.7 % | 4.818 bar | 4.818 bar |
| port total to stub-inlet total (ring + entry) | 0.523 bar | 0.505 bar | -3.4 % | 0.071 bar | 0.132 bar |
| stub-inlet total to exit total (porous + friction) | 4.642 bar | 4.721 bar | +1.7 % | 4.438 bar | 4.438 bar |
| mean exit total pressure (= dynamic head) | 0.382 bar | 0.391 bar | +2.4 % | 0.379 bar | 0.379 bar |

Post-hoc observation (no prediction): the BSEP branch law (`bsep_sim/heat/manifold.py`) balances static pressure between the ring node and the branch outlet with friction and K_in only. It has no Bernoulli acceleration term, so the static pressure it assigns to the port is low by about one stub dynamic head (0.379 bar here, for a stagnant header; less where the ring velocity is still high), and the port-to-stub-inlet total-pressure loss derived from it is low by the same amount. Adding 0.379 bar to BSEP's two derived losses gives 0.450 bar (gamma 0) and 0.511 bar (gamma 1), against CFD 0.523 and 0.505 bar. That is consistent with the missing term but is a single geometry and a single flow, so it is a hypothesis; the real-geometry manifold CFD (`manifold-real-cfd.md`) is the next test of it, with the term added as a labelled variant in the prediction made before that CFD.

Per-channel flows over the mean, stubs 0 to 8:

| | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| CFD m1 | 0.9901 | 0.9837 | 0.9992 | 1.0038 | 1.0051 | 1.0074 | 1.0070 | 1.0052 | 0.9984 |
| CFD m2 | 0.9891 | 0.9843 | 0.9979 | 1.0030 | 1.0041 | 1.0063 | 1.0070 | 1.0071 | 1.0012 |
| BSEP gamma 0 | 0.9914 | 0.9914 | 0.9978 | 1.0024 | 1.0053 | 1.0063 | 1.0053 | 1.0024 | 0.9978 |

All per-channel differences are in `comparison.csv` and `mesh_change.csv`. On the fine mesh the largest flow residual against BSEP is stub 1 at -0.71 % (gamma 0) and -1.18 % (gamma 1).

## The missing acceleration term: derivation (2026-12-21)

Take one stub from the ring node to its exit. The header is treated as still fluid at static pressure p_node, the stub has constant area and velocity u, and q = ½ρu². Friction and the porous zone take Δp, and the sharp entry takes K_in q. The energy balance is

p_node = p_exit + q + Δp + K_in q, so p_node − p_exit = Δp + (K_in + 1) q.

The extra q is the head the flow leaves with. The branch law in `bsep_sim/heat/manifold.py` is p_node − p_out = Δp + (K_in + K_out) q. With p_out the static pressure at the exit the two agree when K_out = 1, for a stub that ends at a fixed static pressure and equally for one that ends in a large still header, where the same head is lost by mixing. The comparison above was run with K_out = 0 (`tools/compare_manifold_cfd.py`), so the term was left out by an input of the comparison. The model carries it, and the engine config default is K_out = 1.

The size of the effect, from the same geometry and flow with K_out = 1:

| Port total pressure, bar | gamma 0 | gamma 1 | CFD m2 |
|---|---|---|---|
| K_out = 0 (as compared above) | 4.888 | 4.949 | 5.616 |
| K_out = 1 | 5.268 | 5.329 | 5.616 |
| CFD above the K_out = 1 value | 6.6 % | 5.4 % | |

The term is 0.379 bar, which is 52 to 57 % of the old gap of 0.67 to 0.73 bar. By derivation it cannot explain the rest, 0.29 to 0.35 bar.

A second point about the old budget: the stub-inlet plane lies 0.1 mm above the ring, ahead of the separated entry, so the entry loss of 0.190 bar happens downstream of it. Placed there, the 1-D value from stub inlet to exit is 4.628 bar against 4.642 (m1) and 4.721 bar (m2). The part left over then sits mainly between the port and the stub inlets, where the port flow strikes the inner ring wall and splits.

## Rerun plan, written before the runs (2026-12-21)

The same square ring is run again with the runner in `bsep_sim/cfd` on hosted Linux machines (`.github/workflows/cfd.yml`), OpenFOAM v2606. The physics settings are those of m1 and m2. The mesh is new: hexahedra only, with block edges on every wall corner, at three sizes (198,440, 552,764 and 1,437,912 cells). Pressures are averaged over the last 1000 iterations and are no longer read from one final field.

The 1-D values are in `data/verification/manifold_ring/square_ring_prediction.json`. The old CFD numbers were known when these limits were set, so this is a repeat and not a blind test.

| Check | 1-D value | Limit |
|---|---|---|
| Flow settled: peak to peak of every stub flow over the last 200 iterations | | below 0.1 % of the mean |
| Acceleration term: ring node static minus static 10 mm up the stub, mean of nine | 63.2 kPa with the term, 25.2 kPa without | term present if (CFD − 25.2 kPa) is 0.7 to 1.3 of q = 37.9 kPa |
| Acceleration term explains the whole port pressure gap | port total 5.268 to 5.329 bar | yes if the CFD is within 2 %. Expected: no, 5 to 7 % above |
| Static drop from 10 mm up the stub to the exit | 437.5 kPa | within 3 % |
| Flow of every stub over the mean | gamma 0 and 1 rows | within 1.5 % |
| Mesh change between the two finest meshes | | port total below 2 %, lowest stub flow below 0.3 % |

If the flow does not settle on a mesh, that is recorded as not converged and the averages are quoted with the swing.

**Demo engine ring.** The inlet ring of `configs/demo_3kN_40bar.yaml`, which has no manifold block: 24 channels, header area equal to the total channel area (9.99 mm square), centreline radius 40.2 mm, one port midway between two channels, straight stubs of 2.08 x 2.0 mm with a porous zone sized to the calculated jacket drop. No CFD of this ring exists, so this one is blind. Values in `demo_ring_prediction.json`.

| Check | 1-D value | Limit |
|---|---|---|
| Flow settled, as above | | below 0.1 % |
| Ring node static minus static 10.2 mm up the stub | 38.8 kPa with the term, 15.8 kPa without | term present if (CFD − 15.8 kPa) is 0.7 to 1.3 of q = 23.0 kPa |
| Port total pressure above the exits | 7.872 to 7.910 bar | within 5 % |
| Lowest stub flow over the mean | 0.996 to 0.998 | within 1.5 % |
| Mesh change between two meshes | | port total below 2 %, lowest stub flow below 0.3 % |

**Runner check, run first.** Laminar flow in a square duct has the exact value f Re = 56.908, and a slip-walled porous block has the exact drop ½ρfu²L. Limits at 32 cells across: f Re within 1 %, porous drop within 0.5 %, and the finer mesh closer than the coarser one. Speed is compared with m1 above, which took 3195 s for 3000 iterations on 6 processes (15.6 µs per cell, iteration and core). Result: passed, see [OpenFOAM runner](../models/openfoam-runner.md).

## Time-resolved plan, written before those runs (2026-12-22)

The steady runs of both coarse meshes ended without settling: the stub flows still moved by 0.32 % (square ring) and 0.20 % (demo ring) over the last 200 iterations, against the limit of 0.1 %. A steady solver has no physical time, so its average over a moving solution is not a time average. The same rings are therefore run again time-resolved (`pimpleFoam`, second order in time) on the same meshes, with the same turbulence model, space schemes and boundaries. Named cases: `square_ring_coarse_time`, `square_ring_medium_time`, `demo_ring_coarse_time`, `demo_ring_medium_time`.

| Setting | Value | Reason |
|---|---|---|
| Ring filling time (ring volume over volume flow) | 19.5 ms square, 33.1 ms demo | the slowest time in the flow: port 0.7 ms per side, stub 4 ms |
| Start | from rest, first 2 filling times left out | |
| Average | the next 8 filling times, in two halves of 4 | |
| Step | the port flow moves 1.5 header cells | 62 and 45 µs square, 120 and 87 µs demo |

| Check | Limit |
|---|---|
| Averaged long enough: mean of the first half against the second, every stub flow | below 0.1 % of the mean flow |
| Same, port total pressure | below 0.5 % |
| All other checks | the limits of the rerun plan, applied to the time averages |

The length was chosen on a 24,484-cell test mesh of the square ring, where the stub flows swing by 0.5 to 2.3 % and two halves of 2 filling times differed by up to 0.24 %. That mesh is too coarse to be compared with the 1-D values.

## Rerun results (2026-12-22)

Every number comes from `data/verification/manifold_ring/cfd/`, one file per run with the number of its GitHub Actions run. `python tools/compare_manifold_ring.py` works the checks out again from the plane averages and the 1-D records. Values marked **outside** missed a limit set in the two plans above. The steady runs took 3000 iterations each.

**Square ring** (repeat of known data)

| | steady, coarse | steady, medium | steady, fine | time-resolved, coarse | time-resolved, medium |
|---|---|---|---|---|---|
| Cells | 198,440 | 552,764 | 1,437,912 | 198,440 | 552,764 |
| Settled: largest stub flow swing over 200 iterations, or difference between halves. Limit 0.1 % | 0.32 % **outside** | 0.39 % **outside** | 0.34 % **outside** | 0.08 % | 0.08 % |
| Port total pressure, bar | 5.539 | 5.560 | 5.600 | 5.531 | 5.566 |
| Port total over the 1-D value, gamma 0 / 1. Limit 2 % | +5.1 / +3.9 % **outside** | +5.5 / +4.3 % **outside** | +6.3 / +5.1 % **outside** | +5.0 / +3.8 % **outside** | +5.7 / +4.5 % **outside** |
| Head beyond friction and entry loss, over q. Limit 0.7 to 1.3 | 1.31 **outside** | 1.27 | 1.26 | 1.30 | 1.27 |
| Static drop from 10 mm up the stub to the exit, over the 1-D value. Limit 3 % | +0.0 % | +1.1 % | +1.8 % | +0.0 % | +1.0 % |
| Largest stub flow difference to either 1-D row. Limit 1.5 % | 1.19 % | 1.35 % | 1.28 % | 1.12 % | 1.38 % |
| Lowest / highest stub flow over the mean | 0.9846 / 1.0092 | 0.9830 / 1.0086 | 0.9836 / 1.0091 | 0.9852 / 1.0085 | 0.9826 / 1.0095 |

**Demo engine ring** (blind)

| | steady, coarse | steady, medium | time-resolved, coarse | time-resolved, medium |
|---|---|---|---|---|
| Cells | 207,866 | 494,088 | 207,866 | 494,088 |
| Settled: largest stub flow swing over 200 iterations, or difference between halves. Limit 0.1 % | 0.20 % **outside** | 0.78 % **outside** | 0.05 % | 0.07 % |
| Port total pressure, bar | 8.063 | 8.152 | 8.057 | 8.113 |
| Port total over the 1-D value, gamma 0 / 1. Limit 5 % | +2.4 / +1.9 % | +3.6 / +3.1 % | +2.4 / +1.9 % | +3.1 / +2.6 % |
| Head beyond friction and entry loss, over q. Limit 0.7 to 1.3 | 1.48 **outside** | 1.44 **outside** | 1.48 **outside** | 1.42 **outside** |
| Static drop from 10.2 mm up the stub to the exit, over the 1-D value. Limit 3 % | -0.8 % | -0.2 % | -0.9 % | -0.2 % |
| Largest stub flow difference to either 1-D row. Limit 1.5 % | 1.77 % **outside** | 1.65 % **outside** | 1.78 % **outside** | 1.42 % |
| Lowest / highest stub flow over the mean | 0.9804 / 1.0048 | 0.9816 / 1.0046 | 0.9803 / 1.0050 | 0.9839 / 1.0042 |

**Mesh change**

| Change | Port total, limit 2 % | Lowest stub flow, limit 0.3 % |
|---|---|---|
| Square, steady, medium to fine | +0.73 % | +0.07 % |
| Square, time-resolved, coarse to medium | +0.64 % | -0.26 % |
| Demo, steady, coarse to medium | +1.10 % | +0.12 % |
| Demo, time-resolved, coarse to medium | +0.70 % | +0.37 % **outside** |

### Reading against the plans

- **Settling.** All five steady runs missed the 0.1 % limit, so they are recorded as not converged. All four time-resolved runs met both averaging limits. On the same mesh the steady averages and the time averages of the port total differ by 0.1 to 0.5 %.
- **Exit head.** On the square ring the static pressure falls from the ring to 10 mm up the stub by friction, the sharp-entry loss (K = 0.5) and a further 1.27 to 1.30 q in the settled runs, inside the 0.7 to 1.3 band. The exit head is present. On the demo ring the further drop is 1.42 to 1.48 q, above the band. The band was missed there, and the 1-D model has no term for the extra 0.4 to 0.5 q.
- **Port pressure of the square ring.** The exit head does not explain the whole gap. The CFD is 3.8 to 5.7 % above the 1-D model in the settled runs, against a limit of 2 %. This was the expected outcome of the plan.
- **Port pressure of the demo ring.** 1.9 to 3.1 % above the 1-D model in the settled runs, inside the 5 % limit.
- **Flow split.** The two stubs beside the port are lowest in both models. The square ring is inside 1.5 % on every mesh. The demo ring misses it in both coarse runs and in the steady medium run (1.65 to 1.78 %). The settled medium run is inside it (1.42 %). The CFD split is wider than the 1-D split in every run.
- **Mesh.** The port total changes by less than 2 % everywhere. The lowest stub flow of the settled demo runs moves by 0.37 % against a limit of 0.3 %, so the demo flow split is not shown to be independent of the mesh. The steady square ring port total rises by 0.4 % and then by 0.7 % over the three meshes. A solution near its mesh limit would change less at each step, so the pressure is not shown to have reached a final value either.

### Hand calculation of the port pressure

`hand_budget()` in `bsep_sim/cfd/manifold_case.py` adds the losses for equal stub flows without the network solution. It was written after the coarse and medium steady results were known, so it explains them and does not predict them. For the square ring:

- The port flow at 9.68 m/s has q = ½ x 792 x 9.68² = 37.1 kPa. Wall friction over the 30 mm port with f = 0.0246 is 0.0246 x 30 / 6.4 x 37.1 = 4.3 kPa. The jet strikes the inner ring wall and its whole head is taken as lost, which gives 41.4 kPa from the port total to the ring static pressure.
- Each stub takes 418.7 kPa in the porous zone, 25.1 kPa of wall friction, 19.0 kPa of sharp-entry loss and 37.9 kPa of exit head, together 500.7 kPa.

| kPa | Square, by hand | Square, steady, fine | Square, time-resolved, medium | Demo, by hand | Demo, time-resolved, medium |
|---|---|---|---|---|---|
| Port total to ring static | 41.4 | 41.3 | 41.0 | 25.9 | 32.0 |
| Ring static to exit | 500.7 | 518.7 | 515.7 | 771.3 | 779.3 |
| Port total above the exits | 542.1 | 560.0 | 556.6 | 797.1 | 811.3 |

The CFD is 2.0 to 3.3 % above this sum on the square ring and 1.1 to 2.3 % above it on the demo ring over all runs. On the square ring the port part agrees within 3.3 % and the rest of the difference is in the stubs. On the demo ring the CFD loses 4 to 9 kPa more between the port and the ring than the port head and its friction together, which this calculation does not explain.

The 1-D model has no port wall friction and returns part of the port head to the ring as static pressure. From the port total to the static pressure at the ring it therefore takes 26.0 to 32.1 kPa on the square ring and 15.9 to 19.8 kPa on the demo ring, less than the CFD on both.

Two further readings, made after the runs:

- The flow 10 mm up the stub has not become uniform. The mean total pressure there is 1.18 to 1.28 q above the mean static pressure, where a uniform flow would have 1.00 q. This velocity-profile factor supplies 0.6 to 0.7 of the part above 1.00 q in the exit head check.
- The total pressure at the exits is 1.00 q within 1 % on both rings, as the exit head requires.

The static drop along the rest of the stub grows with each finer mesh of the square ring, from +0.0 to +1.8 % above porous drop plus friction. The archived runs showed the same trend. The cause is not shown.

## Fields (mesh m1)

Ring mid-plane (z = 3.2 mm), static pressure and speed; the port jet strikes the inner ring wall and splits unevenly, with a stagnation peak on the wall just upstream of the port axis.

![Ring mid-plane static pressure, m1](img/manifold_cfd/ring_midplane_p.png)
![Ring mid-plane speed, m1](img/manifold_cfd/ring_midplane_U.png)

Plane y = 0 through stub 0 (and the diametrically opposite ring section on the left): static pressure and speed along the stub, showing the porous zone pressure drop and the non-uniform velocity entering the stub.

![Stub 0 axial plane, static pressure, m1](img/manifold_cfd/stub0_axial_plane_p.png)
![Stub 0 axial plane, speed, m1](img/manifold_cfd/stub0_axial_plane_U.png)

## What this shows

**Rerun, 2026-12-22**

- The 1-D model gives the flow of every stub within 1.5 % on the square ring and on the finer mesh of the demo ring. It is more even than the CFD. The lowest stub is 0.983 to 0.985 of the mean in the settled square ring runs against 0.992 to 0.996 in the model, and 0.980 to 0.984 against 0.996 to 0.998 on the demo ring.
- The 1-D model gives a port pressure that is too low in every run. The settled runs lie 1.9 to 5.7 % above it. On the square ring 37 to 57 % of the gap lies between the port and the ring, where the hand calculation accounts for it with the lost port head and port friction. The rest is in the stubs, where about 0.3 q is found by the 10 mm plane and the remainder below it has no demonstrated cause.
- The exit head belongs in the model, and the default K_out = 1 carries it.
- No uncertainty is taken from this comparison, because no measured flow or pressure is involved.

**Archived runs m1 and m2**

- **The flow split agrees in shape and size, and is stable under mesh change.** The two stubs flanking the port are lowest in both models. Per-stub flows move by -0.12 to +0.28 % between m1 and m2, the same order as the limit-cycle flux swing, and the minimum is unchanged to 0.06 %. The CFD spread (max minus min) is 2.3 % of the mean on the fine mesh; BSEP gives 1.5 % (gamma 0) and 0.7 % (gamma 1). Every channel is within 1.6 % of the mean in CFD, which supports the design-study finding that distribution is not an TC-A design driver for a header of at least the total channel area.
- **BSEP is more uniform than CFD at the worst stub** by 0.7 to 1.2 percentage points (fine mesh). The CFD is not symmetric about the port (stub 1 at 0.984, stub 0 at 0.989 on the fine mesh), because the port jet strikes the inner ring wall; the 1-D model is symmetric by construction. Which stub holds the maximum moved from 5 (m1) to 7 (m2) by 0.0001 of the mean; that is a tie and no change of pattern.
- **The pressure budget does not agree, and the gap grew on the finer mesh.** CFD port total pressure is 0.67 to 0.73 bar (13.5 to 14.9 %) above BSEP on the fine mesh, against 0.60 to 0.66 bar on the coarse mesh. About 0.28 bar (6.4 %) of the fine-mesh gap is inside the stubs: stub-inlet to exit total pressure is 4.721 bar against 4.438 bar for the porous zone plus full-length Darcy friction. The remaining 0.37 to 0.43 bar (not exactly additive: the exit dynamic heads differ by 0.01 bar) is between the port and the stub inlets (0.505 bar in CFD against 0.07 to 0.13 bar in BSEP). The 1-D model has no representation of the port jet decelerating and mixing in the ring, nor of the 90 degree turn into each stub; K_in 0.5 on the stub dynamic head is 0.19 bar.
- **The CFD stub loss is not mesh-converged either.** It moved from 4.642 to 4.721 bar between meshes. The porous coefficient was sized for 4.19 bar, so the part of the CFD loss above the analytic porous plus friction value (0.20 bar coarse, 0.28 bar fine) is growing with refinement; the cause was not investigated here.
- **This does not check the TC-A 0.57 bar entry and exit loss.** The CFD has no outlet header, and the channel pressure drop is a porous zone, not the TC-A channel. The ring-and-entry loss measured here (0.51 to 0.52 bar) includes the port-jet dynamic head (0.37 bar at 9.7 m/s), which depends on how the feed line joins the port; it is not the same quantity as the model's K_in + K_out.

## What this does not show

The first two points are about the archived runs m1 and m2. The mesh and settling results of the rerun are in the section above.

- **Neither run is converged to the agreed criterion.** Flux per stub is not flat to 0.1 % over 200 iterations on either mesh; steady RANS sits in a small limit cycle (port jet on the inner ring wall). Reported flows are means over the windows in the table, pressures are from the final iteration. The mesh-to-mesh changes and the CFD-BSEP flow residuals are of the same order as the swing, so the flow comparison cannot resolve differences much below 0.3 % per stub. The swing is reported as a number only.
- **Mesh dependence is two points.** The 0.3 % flow agreement between meshes does not show mesh independence of the pressures: the port pressure rose 1.3 % and the ring-to-stub loss fell 3.4 % on refinement, and the averaging windows also differ.
- **No measured data.** This is a CFD-to-model comparison. CFD with a wall function (y+ up to 70) and a porous zone replaces the real channels; it shows the 1-D network is consistent with a 3-D solution on the flow split; it does not show that either matches a hot-fire or cold-flow measurement.
- **Not the helical swirl.** The 65 degree channel swirl entering the outlet header is not in this case.

## Transcription note

The CFD numbers were transcribed from the CFD host's messages into `data/verification/manifold_cfd/coarse/` and `fine/` (`NOTES.txt` in each). Originals, README, flux-history files and the fine-mesh `stub_pressures.csv` remain on the CFD host in `openfoam\manifold_cfd\`. The images shown are from m1.
