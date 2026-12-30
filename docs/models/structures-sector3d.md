---
stage: structure
facts:
  Predicts: Temperature, displacement and elastic stress in one channel pitch of the cooled wall
  features: [S08]
  Known error: Within 0.2 % in displacement and 4.2 % in stress of CalculiX on the demo engine
  Not covered: UNVALIDATED for a chamber. Plastic strain, roof shape and fillets are left out
  Used in: "[Structure stage](../guide/structure.md), `bsep sector`"
  Code: "`bsep_sim/structures/sector3d.py`, tests in `tests/test_structures_sector3d.py`, `tools/validate_sector3d.py`"
no_source: "the page describes a finite-element model of this software and its comparison with another code"
---
# 3-D sector of the cooled wall

One channel pitch of the wall with its contour, channel section and helix, over an axial length of 1.5 pitches. It is solved in BSEP-Sim with scikit-fem, on Mac, Linux and Windows, in about 10 s. The same model can be saved as input files for Abaqus or CalculiX.

```
bsep sector configs/demo_3kN_40bar.yaml                                  the hottest station
bsep sector configs/demo_3kN_40bar.yaml --x-mm -50 --decks out           also write mesh.inp, heat.inp, stress.inp
bsep sector configs/demo_3kN_40bar.yaml --decks out --solver calculix
bsep sector configs/demo_3kN_40bar.yaml --check                          run CalculiX and compare
```

The app has the same on the page Wall FE > 3-D sector: the solved sector as a picture that turns, coloured by temperature, von Mises, hoop or axial stress, or stress over yield, with the peak judged against the hot-wall limit and the finer mesh as an option. Grey marks a place outside the strength data. The server task is `sector3d`.

<a id="the-model"></a>
## The model

- **Pitch.** The wall over the number of channels at that place, with every leg and branch counted. The sector takes the hottest leg, and a flag says that its neighbours belong to another one. A place where channels split or join is refused, and so is one outside the jacket.
- **Mesh.** Bricks with 27 nodes: 8 round the pitch, 8 through the wall, 6 along x. The channel is a rectangle. Roof shape and corner fillets are left out, and a flag says so.
- **Cut faces.** One pitch apart and tied by cyclic symmetry, u(+) = R u(−), with R the rotation by one pitch. A helical channel keeps its real shape.
- **Ends.** The first plane does not move along x. The second stays plane and carries no net force.
- **Heat.** Steady conduction with k(T). The hot face takes the heat flux of the engine's gas-side model, the four channel walls the coolant film of the cooling march.
- **Stress.** Elastic with E(T), thermal strain from `structures.T_start`, gas and coolant pressure over ambient.

Where the stress passes yield, the real wall yields. The number then measures the strain, and [the check list](structures-checks.md) says what follows from it.

## The input files

`heat.inp` and `stress.inp` read `mesh.inp`, so the three stay in one folder. Units are SI and K. Bricks have 20 nodes. The heat file uses `DC3D20` for Abaqus and `C3D20R` for CalculiX. The films in it are constant, taken at the solved wall temperature. The stress file holds the temperatures found here at every node. No motion is made dependent twice, which Abaqus would refuse.

The files were run in CalculiX 2.21. They were not run in Abaqus, for lack of a licensed machine.

## Checks

**CalculiX**, demo engine, two stations, helix 30° and straight channels (`data/verification/sector3d_calculix.csv`):

| Quantity | Difference |
|---|---|
| Displacement, anywhere | up to 0.2 % of the largest |
| Temperature at the four points | up to 1.0 K |
| Von Mises stress, hot face over the channel | −0.8 to +0.8 % |
| Von Mises stress, the other three points | −4.2 to +0.0 % |

A finer mesh (`--fine`) moves the stress on the hot face by about 1 % and at the channel floor by up to 6 %.

**Exact cases.** A uniform temperature rise gives free expansion without stress in the twisted sector. Gas pressure p alone gives a hoop force of p r per unit length across the cut. Heat into the hot face equals heat into the coolant within 0.1 %.

**2-D cell** ([wall conduction](../verification/wall-2d-conduction.md)) of the same station (`data/verification/sector3d_vs_2d.csv`):

| Demo engine, helix 30° | x −50 mm, 3-D | 2-D | x −2 mm, 3-D | 2-D |
|---|---|---|---|---|
| Hot face, highest, K | 1071 | 1068 | 1202 | 1191 |
| Hot face, mean, K | 985 | 979 | 1174 | 1180 |
| Von Mises over the channel, MPa | 1164 | 1122 | 2012 | 2161 |
| Von Mises at the channel floor, MPa | 284 | 336 | 673 | 527 |

The temperatures agree within 1 %. The stress on the hot face is 4 % higher in 3-D in the chamber and 7 % lower at the throat. At the channel floor the two differ by up to 28 %. An earlier Abaqus sector of another design was 15 % below its 2-D cell at the throat. The 2-D cell takes one modulus for the whole wall.

Where the wall is outside the strength data, the comparison with yield reads NOT CHECKED. A flag says so too when the modulus or the expansion is outside its data.

## Limits

- Elastic, one steady state. The three-fire life still comes from the 2-D cyclic slice.
- Rectangular channel, one channel per pitch, no branch or manifold.
- The ends are planes of a long wall, so the sector says nothing about flanges or the start of the channels.
