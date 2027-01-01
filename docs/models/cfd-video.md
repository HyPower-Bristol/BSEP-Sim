---
stage: nozzle
no_source: "the page describes a run and views of its results. The flow model and its comparison with measured jets are on the plume pages"
facts:
  Gives: videos of an OpenFOAM nozzle start-up, of the settled flow after it and of streamlines in the built-in fuel manifold
  features: [D10]
  Known error: UNVALIDATED. Settled mass flow and vacuum thrust of the demo run agree with the 2-D solver within 1 %
  Not covered: Valves, ignition, combustion, wall friction and flow separation
  Code: "`bsep_sim/cfd/movie.py`, `bsep_sim/web/cae/js/cfd_video.js`, `clip.js` and `clips.js` beside it, tests in `tests/test_cfd_video.py` and `tests/test_cae_clip.py`"
---
# CFD videos

Results, CFD videos plays a start-up of the nozzle and plume computed with OpenFOAM, and moving views of the settled flow at its end. All of it is UNVALIDATED.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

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
- A coarse mesh. The start-up was run on two meshes only, which is not a mesh study.

The demo video is from the case `demo_startup_fine` (40 cells across the exit radius, 4 ms), stored in
`data/verification/plume_startup/demo.json.gz`. A run of your own uses 20 cells and 4 ms.

## Two meshes

The demo engine on 20 and on 40 cells across the exit radius, both run to 4 ms. Values are means over 2 to 4 ms. Places are in exit diameters behind the exit.

| | 20 cells | 40 cells |
|---|---:|---:|
| Cells in all | 17,030 | 54,196 |
| Exit Mach number, mass averaged | 2.93 | 2.95 |
| Mass flow | 1.327 kg/s | 1.324 kg/s |
| Thrust in vacuum | 3258 N | 3258 N |
| First weak compression on the axis | 0.60 d | 0.51 d |
| Strongest pressure rise on the axis, read from the curve | about 1.85 d | about 1.85 d |

The first compression is weak and moves with the mesh. It is what the reading rule of `bsep outside` picks on both meshes over this window. The strong rise is at the
same place on both. Two meshes are not a mesh study.

## The video data

`bsep_sim/cfd/movie.py` puts pressure, temperature, Mach number and the size of the density gradient of the frames on a regular grid of the half plane, along
straight lines between cell centres, one byte a value. Inside two cells of the axis it holds the value two cells out, because the wedge solution has a thin
numerical streak there. All frames up to 1.05 ms are kept, by when the first shock has left the picture. After that the time between kept frames grows to 48 microseconds. The demo run wrote a frame every 4 microseconds, so a moving shock glides. A run of your own writes one every 33. The highest values are clipped on the colour scale. The settled flow is the
mean of the last fifth of the frames. The page states how much the two halves of that fifth differ in pressure, which is the measure of how settled it is.

Two looks have no scale. **Schlieren look** is brightness from the density gradient. It is not a line-of-sight schlieren image of the round jet. **Glowing plume**
is brightness from temperature, speed and pressure, for presentation. It is not a radiation model.

```bash
python -m bsep_sim.cfd.movie RUN_FOLDER OUT.json.gz
```

## The views

| View | What moves | Changes with time in the flow? |
|---|---|---|
| Start-up over time | The computed frames. The first 1.05 ms plays slower, and the frame says how much flow one second holds | Yes |
| Streamlines | Marks spaced equally in time of flight along streamlines | No, one settled solution |
| Moving slice | A cross-section station along the engine | No |
| Turned cutaway | The view point, swung about the upright axis | No |
| Fuel manifold streamlines | Marks along streamlines of the time-averaged flow. The view turns and holds a close-up of one passage | No |

A cross-section and a cutaway are exact copies of the half plane turned about the axis, because the solution is axisymmetric.

## In the pages

| Page | Video | From |
|---|---|---|
| Nozzle, flow inside | Start-up, settled flow | The newest finished start-up run, or the stored run of the demo engine |
| Make, Fuel outlet, with the built-in manifold | Streamlines in the ring | The stored run of the demo engine |
| Cooling, jacket layout | Coolant along the channels | The cooling run of the open design, no CFD |

A video plays only when asked to, one at a time, and stops when it is out of sight. The stored runs are downloaded at the first Play. A line above the video says when
it is not of the open design. For the stored runs that is a chamber pressure, exit diameter or nozzle length more than 0.5 % off, or another number of channels for the
ring. The wall and the mixture are not compared.

The marks in the cooling video run at the coolant speed of each place of the cooling run, all slowed by the same factor, which stands beside the slider. The tubes lie in the middle
of the channel depth and follow the helix. Their thickness is the smallest channel's, so it does not show the size of the channel at each place.

The end of the start-up is held for 0.8 s and then fades into its first frame. That fade is not flow.

## Fuel manifold

Streamlines of the built-in manifold of the demo engine, from the stored coarse run of the case `demo_collector_coarse` (the
[collector CFD](../verification/collector-cfd.md)), in `data/verification/plume_startup/manifold.json.gz`. They start in the holes of the 24 jacket channels
and follow the time-averaged velocity. Some lines stop inside the ring where the flow is slow. The surface drawn is the design shape of the flow space.

## Colours and axes

Temperature is drawn in inferno and everything else in viridis, or all in the rainbow when Spectrum is set to it. The axes are in mm. The stored points are joined by a smooth curve, which adds no detail to the solution. The schlieren and glow looks are for the eye only.

## Export

A PNG or a video, 1920 x 1080, drawn frame by frame and then recorded by the browser (MP4 where it can, else WebM).
