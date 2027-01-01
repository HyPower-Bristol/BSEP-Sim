---
stage: nozzle
facts:
  Shows: "Pressure and speed in the OpenFOAM runs behind the CFD pages"
  Not covered: "A picture is the last moment of a run and no average. The numbers come from averages, on the pages linked below"
  Command line: "`bsep cfd fields DIR OUT` draws them again from a run"
  Code: "`bsep_sim/cfd/fields.py`, pictures in `docs/verification/img/cfd_runs/`"
---
# Pictures of the CFD runs

The full results of a run on GitHub are deleted after seven days. These small pictures are kept. Each shows the pressure on the left and the speed on the right, for the finest mesh of the plan of that comparison. The coarser meshes are in the same folder.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

Two runs on a finer mesh have no picture here. The Mach 1.5 jet was run once more with 64,845 cells, after its results were known. It was 4.6 % off, reads **NOT CHECKED** and is on [its page](plume-cfd.md). The square ring has a steady run with 1.44 million cells, whose flow did not settle. The pictures of the rings are from the runs in time.

All runs use the demo engine, made-up rings or published air jets.

## Rings that feed the cooling channels

The cut goes through the ring at half its height. The pressure is above that of the channel exits. Results are in [Manifold CFD](manifold-cfd-results.md) and [Ring shape](manifold-optimisation.md).

![Demo ring, one port: pressure and speed](img/cfd_runs/demo_ring_medium_ring.png)

Ring of the demo engine with one port, 494,088 cells, run 50974457524. The jet of the port strikes the inner wall and disturbs the channels beside it.

![Demo ring, two ports: pressure and speed](img/cfd_runs/demo_even_medium_ring.png)

The same ring with two ports, 536,160 cells, run 51012190993. Each jet has half the speed.

![Demo ring of least volume, two ports: pressure and speed](img/cfd_runs/demo_small_medium_ring.png)

The ring of least volume, 823,938 cells, the same run. It missed its pressure limit.

![Square test ring: pressure and speed](img/cfd_runs/square_ring_medium_ring.png)

The square test ring, 552,764 cells, run 50973054976. **Failed** its pressure limit of 2 %.

![Square test ring with slip walls in the porous block: pressure and speed](img/cfd_runs/square_ring_slip_medium_ring.png)

The same ring with slip walls in the block that stands for the channels, 552,764 cells, run 51181382612. It still **failed**, 3.0 % above the model.

### One channel

The cut goes along the first channel after the port, with the ring at the bottom.

![Channel of the demo ring: pressure and speed](img/cfd_runs/demo_ring_medium_branch.png){ width="48%" }
![Channel of the square ring: pressure and speed](img/cfd_runs/square_ring_slip_medium_branch.png){ width="48%" }

Demo ring on the left, square ring with slip walls on the right. The flow turns into the channel and clings to one side of it.

## Air jets with a measured shock

The jets of NASA TR R-6, exit at the lower left, axis along the bottom. The pressure is absolute. Results are in [Nozzle and plume CFD](plume-cfd.md).

![Sonic jet: pressure and speed](img/cfd_runs/jet_sonic_medium.png)

Sonic jet at 9.8 times ambient pressure, 33,517 cells, run 51024379836. The shock across the axis is 1.3 % from the measured place.

![Jet at Mach 1.5: pressure and speed](img/cfd_runs/jet_mach15_medium.png)

Mach 1.5 at 5.99 times ambient pressure, the same run. **Failed**, 9.9 % too far downstream.

![Jet at Mach 2: pressure and speed](img/cfd_runs/jet_mach20_fine.png)

Mach 2 at 3.13 times ambient pressure, 64,845 cells, run 51188764761. **Failed**, 17 % too far downstream. The shock closes to a point on the axis, where the test had a normal shock 0.7 exit diameters wide. The turbulence model causes that.

![Jet at Mach 2.5: pressure and speed](img/cfd_runs/jet_mach25_fine.png)

Mach 2.5 at 4.13 times ambient pressure, the same run. **Failed**, 19 % too far downstream.

![Jet at Mach 3: pressure and speed](img/cfd_runs/jet_mach30_fine.png)

Mach 3 at 2.66 times ambient pressure, the same run. 3.4 % from the measured place.

## Demo engine and its longer bell

Chamber, nozzle and plume at sea level, absolute pressure, run 51176942384. Results are in [Chosen bell](bell-cfd.md).

![Demo engine as it is: pressure and speed](img/cfd_runs/demo_plume_medium.png)

The starting nozzle with area ratio 6, 63,904 cells.

![Demo engine with the chosen bell: pressure and speed](img/cfd_runs/demo_bell_medium.png)

The bell that `bsep nozzle` chose for a length of 290 mm, 65,092 cells. It gives 1.31 % more thrust.
