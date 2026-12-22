---
search:
  exclude: true
---
# Wall section in Abaqus

!!! note "Write-up removed"
    This page compared the finite-element wall of the software with Abaqus and MATLAB on a test case that this manual does not describe. The manual now uses the demo engine throughout, so results on another geometry were taken out. The result was not withdrawn, and the files stay for anyone who wants to repeat it.

The largest differences were 0.22 K and 0.12 % in von Mises stress against Abaqus, and 0.17 K and 0.51 % against MATLAB.

| What is left | Where |
|---|---|
| Comparison with Abaqus | `data/verification/wall_cell_bsep_vs_abaqus.csv` |
| Comparison with MATLAB | `data/verification/wall_cell_bsep_vs_matlab.csv` |
| Input files for Abaqus | `abaqus/wall_cell/` |
| Status, worked out from these files | entries `abaqus` and `wall_fe_matlab` of `bsep verify` |

[Wall in two dimensions](wall-2d-conduction.md) runs the same finite-element wall on the demo engine and compares it with exact solutions.
