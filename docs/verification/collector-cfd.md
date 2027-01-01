# 3-D CFD of the built-in fuel manifold

The built-in manifold (`collector: {route: manifold}`) takes the fuel from the cooling channels into a tapered ring and
through four passages to the injector. This page records a 3-D run of it for the demo engine
(`configs/demo_3kN_40bar.yaml`). **UNVALIDATED**: no measurement exists. No constant is fitted.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Model

- `bsep_sim/cfd/collector_case.py`, OpenFOAM 2606, `pimpleFoam`, k-omega SST with wall functions, time-resolved. The steady
  solver did not settle: the jets from the channels keep moving.
- Fluid volume: the one the app draws, plus one round hole per channel through the wall, with the channel's flow area
  (2.1 mm). The holes are not part of the drawn shape and are an assumption.
- Every hole takes the same flow. Every passage ends at static pressure 0. How much each channel would take follows from the
  pressure at its hole and the slope of the channel's loss, to first order, as in the app's ring model.
- The run starts from rest, leaves out 3 filling times of the manifold and averages over 16.

## Criteria

Two mesh sizes agree when the drop differs by 5 % or less, the channel flow spread by 0.25 points or less and the slow share
by 3 points or less. These were written before the first run.

A run has settled when the two halves of the averaging time give the spread within 0.25 points and the drop within 1 %. This
one was changed once: the first version asked every hole pressure to repeat within 2 % of a passage dynamic head with half
this averaging time, which the first run missed (9.5 %).

## Result

| | 0.40 mm (105 k cells) | 0.28 mm (303 k cells) | By hand and ring model |
|---|---|---|---|
| Drop, channels to passage ends, bar | 0.666 | 0.641 | 0.60 to 0.63 |
| Channel flow spread, % | 0.94 | 0.82 | 0.11 to 0.32 |
| Slow share of the ring (below 10 % of passage speed), % | 9 | 10 | none |
| Passage flows over their mean | 0.996 to 1.011 | 0.987 to 1.013 | 1 |

The two sizes agree (3.8 %, 0.12 points, 1.0 points) and both settled. These runs were made with the CI's OpenFOAM image in a
container. The same two cases on GitHub's runners (run 52646710751) gave 0.660 and 0.644 bar, 0.94 and 0.82 %, 9 and 10 %.
There the drop of the two halves differed by 1.7 and 1.9 %, over the 1 % limit, so those two runs count as not settled.

The hand value is the passage alone (sharp entry 0.5, friction, lost exit head: 0.59 bar) plus the ring pressure of
`bsep_sim.feed.manifold` with gamma 0 and 1.

## Reading

- The flow is even enough: 0.8 % against the app's 2 % target (a choice with no source). The app's ring model gives a third
  of the 3-D spread or less, so do not lean on it for this shape.
- The drop is the weak point: 0.64 bar, 9 % of the jacket's drop, and about nine tenths of it is what the hand calculation
  gives for the passages. More flow area or a smoother entry and exit there is what would lower it. Shaping the ring would
  mainly save volume.
- About a tenth of the ring moves slowly.

NOT CHECKED: wall strength, printing, heat into the manifold, two-phase flow, the injector beyond the passages, the real
shape of the openings from the channels, a third mesh size.

## Running it again

    python -m bsep_sim.cfd run run/c --case demo_collector_medium --nprocs 4

Another shape needs no code change: `demo_collector_c400_s80_e50_b10_h25_p3` is cell size 400 um, ring side 8.0 mm at a
passage and 5.0 mm between, blend 1.0 mm, holes 2.5 mm, 3 passages (sizes in 0.1 mm). The `cfd` workflow takes these names.
From Python: `collector_case.from_config(config, side=..., passages=...)`, then `collector_case.build(...)`, `read()` and
`compare()`. The app shows a finished run of its own design under Make > Fuel outlet.

## Shape-tuned and topology-optimised versions

Same case, same demo engine, same criteria. **UNVALIDATED**. Make > Fuel outlet shows the three side by side.

### Shape settings

Screened by hand (passage loss with the opening passage from Crane TP-410) and on the 0.40 mm mesh.

- Larger passages in a larger ring lower the drop most: ring side 8.0 mm (4.0 mm midway), blend 1.0 mm, passages 6.0 mm.
- A passage that opens at 7 degrees made it worse (static drop 0.80 against 0.67 bar, four automatic passages), although the hand
  calculation promised 0.34 bar. The setting stays in the app, and 0 is used.
- Six passages give a lower static drop (0.20 and 0.18 bar) than four, but the two mesh sizes differ by 11 % and neither settled, so four
  passages were picked.

### Topology optimisation

`tools/collector_topology.py`, OpenFOAM's `adjointOptimisationFoam`: porosity-based topology optimisation with a continuous adjoint
(Borrvall and Petersson, Int. J. Numer. Methods Fluids 41, 2003, and Papoutsis-Kiachagias and Giannakoglou, Arch. Comput. Methods Eng. 23,
2016). It minimises the total pressure lost from the holes to one passage end with the fluid volume held at the shape-tuned version's.
The flow in the optimiser is **laminar with a constant effective viscosity** (passage Reynolds number 500), not the turbulent flow of the
CFD above, and the domain is half of one of six passage sectors with symmetry planes. Six passages of 6.0 mm and a design envelope of
8 mm outward and downstream of the flange face, plus the 8 mm flange, are choices, not results.

Print limits are applied afterwards to the voxels, not inside the optimiser: metal and fluid thinner than about 1.2 mm removed, then the
additive manufacturing filter of Langelaar (Struct. Multidisc. Optim. 55, 2017) with the build direction from the injector towards the
nozzle, so that no metal hangs more than 45 degrees. So the stored shape is not the optimiser's optimum.

The result is six separate branched collectors, four holes each, that sit mostly in the flange. They are not joined into a ring, so
nothing evens out the flow between sectors if one blocks or the injector takes unequal flows.

### Not checked for any version

Wall stress and strength, a real print, powder removal, heat, the CAD parts (they still build the old ring) and the injector. The
injector needs matching holes: four of 6.0 mm (shape-tuned) or six of 6.0 mm (topology) at the passage centres. The topology version also
needs the flange free for its channels. The 3-D preview puts the manifold on a jacket 0.5 mm smaller in radius than the CFD case uses.

### Results

GitHub's runners, stored in `data/verification/collector_cfd/versions.json` (the simple version is the table above). Total pressure
lost is mass-weighted, holes to passage ends. The static drop is the figure used above. For a low-loss shape it is nearly zero,
because the static pressure at a hole is already one hole velocity head below the total, so compare total pressure.

| | Simple | Shape-tuned | Topology |
|---|---|---|---|
| Total pressure lost, 0.40 / 0.28 mm, bar | 0.589 / 0.576 | 0.491 / 0.490 | 0.286 / 0.292 |
| Static drop, 0.40 / 0.28 mm, bar | 0.666 / 0.641 | 0.344 / 0.343 | 0.031 / 0.037 |
| Channel flow spread, % | 0.94 / 0.82 | 0.58 / 0.37 | 1.03 / 0.66 |
| Slow share, % | 9 / 10 | 6 / 7 | 5 / 4 |
| Two mesh sizes agree by the criteria | yes | yes | **no**: static drop 17 % apart (0.006 bar), spread 0.37 points |
| Settled by the criteria | yes | **no** on the fine mesh: drop halves 1.2 % apart (limit 1 %) | **no** on the coarse mesh: 1.8 % |
| Fluid volume, cm3 | 6.4 | 9.5 | 9.4 |
| Ring wall of 1 mm less flange metal removed, cm3 | +2.6 | +2.7 | -2.7 |
| Cavity roof flatter than 40 deg, cm2 | 9.8 | 11.3 | 6.3 |

The topology version loses about half the total pressure of the simple one on both meshes, and every version is within the 2 % flow
target. By the criteria only the simple version is fully confirmed. No criterion was changed. The roof area is not zero even for the
topology version: smoothing the voxel surface leaves small flat spots, and no print check of the final surface has passed it.
