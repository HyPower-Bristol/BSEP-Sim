---
search:
  exclude: true
---
# Coolant heat transfer CFD

!!! warning "Withdrawn"
    The solver created heat at the coolant wall, and the turbulent Prandtl number was 1.0 where 0.85 applies. The results should not be used. The files are still in `data/verification/coolant_cht_results/`, and `bsep verify` lists the entry `coolant_cht` as PENDING.

The coolant side is described in [Regenerative cooling march](../models/regen-cooling.md), with the [fired engine](e4-regen.md) it was compared with. [Channel in 3-D](../models/fast-cht-sector.md) solves the metal around the channel.
