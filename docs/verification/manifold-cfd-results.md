---
stage: cooling
facts:
  Compares: "The [manifold model](manifold-distribution.md) with a 3-D flow solution of a ring and nine branches"
  Result: The pattern of the flow agrees. The pressure agrees once the losses at the branch entry and of the inlet jet are added by hand
  Not covered: The CFD did not settle fully, and no measurement is part of the comparison
  Code: "`tools/compare_manifold_cfd.py`, results in `data/verification/manifold_cfd/`"
moved:
  the-case: [what-was-run, transcription-note]
  flow-in-each-branch: [bsep-prediction-written-before-any-cfd-number, result]
  pressure: [what-this-shows]
  limits: [what-this-does-not-show, fields-mesh-m1]
---
# Manifold CFD

A ring with nine branches was solved in OpenFOAM and compared with the one-dimensional model. The model was run first, without knowledge of the CFD result.

## The case

| Item | Value |
|---|---|
| Ring | 6.4 mm square, 30.1 mm mean radius, one port of the same section |
| Branches | nine, 1.5 mm by 3.0 mm and 40 mm long. The last 30 mm is a porous zone that stands for the channel |
| Liquid | 792 kg/m³, 2.0 mPa s, 0.314 kg/s |
| Outlets | open, at the same pressure |
| Turbulence | k-omega SST with wall functions |
| Meshes | 0.41 and 1.18 million cells |

<figure markdown>
![Speed in the plane of the ring, with the jet from the port striking the inner wall](img/manifold_cfd/ring_midplane_U.png)
<figcaption>Speed in the plane of the ring. The jet from the port hits the inner wall and splits.</figcaption>
</figure>

## Flow in each branch

Flow over the mean flow, counted round the ring from the branch at 0°. The port is at 20°.

| Branch | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CFD, fine mesh | 0.989 | 0.984 | 0.998 | 1.003 | 1.004 | 1.006 | 1.007 | 1.007 | 1.001 |
| Model, \(\gamma\) = 0 | 0.991 | 0.991 | 0.998 | 1.002 | 1.005 | 1.006 | 1.005 | 1.002 | 0.998 |

The two branches beside the port get the least in both. The CFD is slightly less even, because the jet does not split equally.

## Pressure

The model as first run gave a total loss 13 to 15 % below the CFD. Two terms were missing, and a [hand calculation](hand-calcs.md#manifold-cfd) with them lines up on both meshes.

| Pressure loss | CFD, coarse and fine | By hand | What the hand value counts |
|---|---:|---:|---|
| Along a branch | 4.64 and 4.72 bar | 4.44 bar | porous zone and wall friction |
| The same | 4.64 and 4.72 bar | 4.66 and 4.76 bar | with the entry loss of 0.19 bar and the uneven speed across the branch |
| From the port to the branches | 0.52 and 0.50 bar | 0.44 bar | the speed of the jet, lost in the ring |
| From the port to the outlets | 5.55 and 5.62 bar | 5.48 and 5.59 bar | all of the above and the speed at the outlets |

At a branch that ends in the open, the model has to be given \(K_{out} = 1\) to count the speed with which the liquid leaves. The first run had 0.

## Limits

- The flow in the CFD keeps swinging by up to 0.4 % in each branch, so differences below 0.3 % mean nothing.
- The pressure still changed by 1.3 % between the two meshes.
- The case has no outlet ring and no spiral channels.
- No flow has been measured in a manifold of this kind for the project.
