---
about:
  Code: "`bsep_sim/engine/migrate.py`; `schema_version` fields in `engine/config.py` (`EngineConfig`) and `engine/hardware.py` (`Hardware`); command `bsep migrate`"
  Tests: "`tests/test_schema.py`"
---
# Schema versions and migration of old files

Every config carries a schema version, and `bsep migrate` brings an old file up to the current one.

## Versions

A design config (`configs/*.yaml`) and an as-built engine file (`*.hardware.yaml`) each carry an integer `schema_version`. The hardware file also keeps its `format: bsep-as-built-engine/1` tag, and the design block inside it (`config:`) has its own `schema_version`. A file with no `schema_version` is version 0. Current versions: design config 1, hardware 1.

| Version | Meaning |
|---|---|
| 0 | Files written before versioning: no `schema_version`. |
| 1 | Adds `schema_version`. Nothing else differs: every field, default and unit is as in version 0. |

## What loading does

`io.load` (design configs) and `Hardware.load` upgrade an older file in memory by the steps below and print one line to stderr, once per file and process: `older schema, upgraded in memory (n changes; bsep migrate FILE shows them)`. The file on disk is not touched. A file whose `schema_version` is newer than the code reads is refused. A dict given straight to `EngineConfig.model_validate` (the app, the optimiser) is not migrated; it takes the current version by default.

Upgrade steps change structure only, never a number, so the results of an old file and of its migrated copy are identical (`tests/test_schema.py`; TC-A `bsep run` summary, flags, stations and contour files are byte-identical, the manifest gains only the `schema_version` line).

## Migration rules

| From | Rule | Recorded as |
|---|---|---|
| 0 | `cooling` given as a single mapping becomes a one-circuit list (the form the schema reads) | `cooling: a single mapping became a one-circuit list` |
| 0 | `schema_version: 1` is added (design config, hardware file, and the config inside a hardware file) | `schema_version 0 -> 1`, `config.schema_version 0 -> 1` |

Not migrated, on purpose, because the two forms are different models and a rename would change results: `roof_gable_deg` (one wall turned into a gable, steady march only) and `roof_overhang_deg` (roof shaped along the engine; needs a helix angle). Both remain valid; `roof_overhang_deg` replaces `roof_gable_deg` only where a helix is set. Defaults added later (`fuel_water`, `orifice_injector`, the `structures` survival fields, liner names) need no rule: a file that lacks them gets the default, which is the old behaviour. Add a step to `migrate._CONFIG_STEPS` (or `_HARDWARE_STEPS`) with the next version number when a field is renamed or its meaning changes.

## bsep migrate

```
bsep migrate FILE            # list the changes and the diff; writes nothing
bsep migrate FILE --write    # write the migrated file, original kept as FILE.bak
```

When only version stamps are added, the lines are inserted into the original text, so comments and layout are kept. When a rule changed structure, the file is rewritten from the parsed data and its comments are lost (stated in the output; the `.bak` has them). A file already at the current version, or a flight config, is reported and left alone.

## Files checked

All `configs/*.yaml` design configs (17) and the three `configs/hardware/*.hardware.yaml` files load; `data/uploads/hardware/` holds none. `configs/flight_example.yaml` is a flight config (its own schema) and is not an engine file. None was rewritten.
