# CFD videos

Results, CFD videos plays a start-up of the nozzle and plume computed with OpenFOAM, and moving views of the settled flow at its end. All of it is UNVALIDATED.

## The run

`bsep_sim/cfd/plume_case.py` with `startup` (case `demo_startup`, or Results, Solver runs, "Start-up of the nozzle and plume of this engine"): the time-resolved
axisymmetric case of the [plume runs](../verification/plume-cfd.md) (rhoCentralFoam, k-omega SST), started from still gas at ambient pressure. Behind the inlet
is a reservoir: its total pressure rises on a straight line from ambient to the chamber pressure over 0.8 ms, its total temperature is the chamber temperature, and
the run lasts 4 ms. The ramp is a chosen one. It is not a valve, manifold or ignition model.

The settled plume case sets the static pressure at its inlet. In a start-up that reflects pressure waves back and forth in the chamber, and the demo run stopped
on a negative temperature at 0.74 ms, with either of two limiters. The reservoir inlet damps them.

Limits of the model:

- One perfect gas, the combustion gas, everywhere, also as the still air outside. No combustion and no mixing.
- Frictionless walls, so no boundary layer and no flow separation is predicted.
- A coarse mesh (20 cells across the exit radius). No mesh study was made of the start-up.

The demo run is stored in `data/verification/plume_startup/demo.json.gz`.

## The video data

`bsep_sim/cfd/movie.py` puts pressure, temperature, Mach number and speed of every frame on a regular grid of the half plane, taking the nearest cell, one byte a
value. The top 0.2 % of values are clipped on the colour scale. The settled flow is the mean of the last fifth of the frames. The page states how much the two
halves of that fifth differ in pressure, which is the measure of how settled it is.

```bash
python -m bsep_sim.cfd.movie RUN_FOLDER OUT.json.gz
```

## The views

| View | What moves | Changes with time in the flow? |
|---|---|---|
| Start-up over time | The computed frames. The first 1.5 ms are shown 3 times slower than the rest | Yes |
| Streamlines | Marks spaced equally in time of flight along streamlines | No, one settled solution |
| Moving slice | A cross-section station along the engine | No |
| Turned cutaway | The view point | No |

A cross-section and a cutaway are exact copies of the half plane turned about the axis, because the solution is axisymmetric.

## Export

A PNG or a video, 1920 x 1080, drawn frame by frame and then recorded by the browser (MP4 where it can, else WebM).
