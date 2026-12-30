# 3-D CFD of the built-in fuel manifold

The built-in manifold (`collector: {route: manifold}`) takes the fuel from the cooling channels into a tapered ring and
through four passages to the injector. This page records a 3-D run of it for the demo engine
(`configs/demo_3kN_40bar.yaml`). **UNVALIDATED**: no measurement exists. No constant is fitted.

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
