---
search:
  exclude: true
---
# Coolant heat transfer CFD

!!! warning "Withdrawn"
    The solver created heat at the coolant wall, and the turbulent Prandtl number was 1.0 where 0.85 applies. The results should not be used. The files are still in `data/verification/coolant_cht_results/`, and `bsep verify` does not read them.

Corrected runs were made from 17 to 19 December 2026. The entry `coolant_cht` of `bsep verify` compares the cooling march with them and reads FAILED. See [Coolant coefficient](registry.md#coolant-coefficient).

The coolant side is described in [Regenerative cooling march](../models/regen-cooling.md), with the [fired engine](e4-regen.md) it was compared with. [Channel in 3-D](../models/fast-cht-sector.md) solves the metal around the channel.
