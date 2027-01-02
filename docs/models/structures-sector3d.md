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

One channel pitch of the wall with its contour, channel section and helix, over an axial length of 1.5 pitches. It is solved in BSEP-Sim with scikit-fem, on Mac, Linux and Windows, in about 20 s. The same model can be saved as input files for Abaqus or CalculiX.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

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
- **Mesh.** Bricks with 27 nodes: 10 round the pitch, 9 through the wall, 8 along x in the part that is reported. The channel is a rectangle. Roof shape and corner fillets are left out, and a flag says so.
- **Cut faces.** One pitch apart and tied by cyclic symmetry, u(+) = R u(−), with R the rotation by one pitch. A helical channel keeps its real shape.
- **Ends.** The first plane does not move along x. The second stays plane and carries no net force. Both cuts bend the stress and the heat flow near them, so one more pitch is solved at each end and left out of the result and of the picture. Where the jacket ends sooner, or the channels split, less is added and a flag says so.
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

These runs had the cut right at the ends of the reported part, on a mesh of 6 bricks along x. They compare two solvers on one mesh, which the longer piece does not change. It was not run in CalculiX.

A finer mesh (`--fine`) moves the stress on the hot face by 0.1 %, over the rib and at the channel floor by about 1 %, and the peak temperature by 1 K.

**The cut ends.** Demo engine, x −2 mm. The stress at the cut is a product of the cut: it grows with the length of the piece and with a finer mesh, while the middle settles.

| Solved length, pitches | Hot face over the channel, MPa | Highest at the cut, MPa |
|---|---|---|
| 1.5, as before | 2012 | 3122 |
| 3 | 2057 | 3515 |
| 4 | 2062 | 3785 |
| 4, finer along x | 2060 | 4178 |

**Exact cases.** A uniform temperature rise gives free expansion without stress in the twisted sector. Gas pressure p alone gives a hoop force of p r per unit length across the cut. Heat into the hot face equals heat into the coolant within 0.1 %.

**2-D cell** ([wall conduction](../verification/wall-2d-conduction.md)) of the same station (`data/verification/sector3d_vs_2d.csv`):

| Demo engine, helix 30° | x −50 mm, 3-D | 2-D | x −2 mm, 3-D | 2-D |
|---|---|---|---|---|
| Hot face, highest, K | 1059 | 1068 | 1208 | 1191 |
| Hot face, mean, K | 984 | 979 | 1188 | 1180 |
| Von Mises over the channel, MPa | 1112 | 1122 | 2060 | 2161 |
| Von Mises at the channel floor, MPa | 252 | 336 | 663 | 527 |

The temperatures agree within 1.4 %. The stress on the hot face is 1 % lower in 3-D in the chamber and 5 % lower at the throat. At the channel floor the two differ by up to 26 %. With straight channels the mean temperature differs by up to 2.3 %, the hot-face stress by up to 7 % and the channel floor by up to 33 % (`sector3d_vs_2d.csv`). An earlier Abaqus sector of another design was 15 % below its 2-D cell at the throat. The 2-D cell takes one modulus for the whole wall.

Where the wall is outside the strength data, the comparison with yield reads NOT CHECKED. A flag says so too when the modulus or the expansion is outside its data.

## Limits

- Elastic, one steady state. The three-fire life still comes from the 2-D cyclic slice.
- Rectangular channel, one channel per pitch, no branch or manifold.
- The mean strain along x is that of a long wall, so the sector says nothing about flanges or the start of the channels.
