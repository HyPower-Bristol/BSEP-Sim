---
search:
  exclude: true
---
# Channel sector in Abaqus

!!! warning "Write-up removed, and part of the first runs withdrawn"
    This page described the plastic strain of one cooling channel over several fires, solved in Abaqus on a test case that this manual does not describe. In the first three runs heat could not pass between the side faces of the sector, so their results over the rib are withdrawn. Corrected runs followed. The manual now uses the demo engine throughout, so results on another geometry were taken out. The files stay for anyone who wants to repeat the runs.

| What is left | Where |
|---|---|
| First three runs | `data/verification/abaqus3d_sector_cycles.csv`, `abaqus3d_sector_steady.csv` and the `run2` and `run3` files. Do not use the rows over the rib |
| Corrected runs | `data/verification/abaqus3d_sector_r2_fires.csv` and the other `abaqus3d_sector_r2_` files |
| Input files for Abaqus | `abaqus/sector3d/` |
| Status, worked out from these files | entry `abaqus_3d` of `bsep verify` |

At the throat the 3-D elastic stress is 15 % below that of the 2-D section. No measured or independent result for repeated fires was available.

[Repeated fires with plastic strain](cyclic-fea.md) covers the model in the software and its checks.
