# Schema versions and migration of old files

**Code:** `bsep_sim/engine/migrate.py`; `schema_version` fields in `engine/config.py` (`EngineConfig`) and `engine/hardware.py` (`Hardware`); command `bsep migrate`. **Tests:** `tests/test_schema.py`. **Capability:** X04.

## Versions

A design config (`configs/*.yaml`) and an as-built engine file (`*.hardware.yaml`) each carry an integer `schema_version`. The hardware file also keeps its `format: bsep-as-built-engine/1` tag, and the design block inside it (`config:`) has its own `schema_version`. A file with no `schema_version` is version 0. Current versions: design config 2, hardware 2.

| Version | Meaning |
|---|---|
| 0 | Files written before versioning: no `schema_version`. |
| 1 | Release 0.1.0-alpha.1. Adds `schema_version`. Nothing else differs: every field, default and unit is as in version 0. |
| 2 | After release 0.1.0-alpha.1. New optional fields: injector element types, face layout, finished injector, high-frequency screen, `cd_source`, `feed_system`, and `limits.T_wg_ceiling` of the hardware file. No field was removed or renamed and no default changed. |

A version is raised in the first change after a release that adds or alters a field. The released program then refuses the newer file by its number. `tests/test_schema.py` compares every field with the list of the last release (`tests/data/release-0.1.0-alpha.1/fields.json`) and fails when a field goes, a default changes or a field is added without a higher version.

## What loading does

`io.load` (design configs), `Hardware.load` and the app upgrade an older file in memory by the steps below. The command line lists every change on stderr, once per file and process, and the app writes the same list to its log. The file on disk is not touched until it is saved or migrated.

- A file of a newer version is refused: "this file was saved by a newer version of BSEP-Sim (schema version 3, this program reads up to 2). Update BSEP-Sim to open it".
- A key that the schema does not know is refused with its name.
- A key given twice in one block is refused with its line. Plain YAML would keep the last one and drop the first without a word.
- A dict given straight to `EngineConfig.model_validate` (the optimiser) is not migrated. It takes the current version by default.
- A design saved by the app carries the current version.

Upgrade steps change structure only, never a number, so the results of an old file and of its migrated copy are identical (`tests/test_schema.py`; TC-A `bsep run` summary, flags, stations and contour files are byte-identical, the manifest gains only the `schema_version` line).

## Migration rules

| From | Rule | Recorded as |
|---|---|---|
| 0 | `cooling` given as a single mapping becomes a one-circuit list (the form the schema reads) | `cooling: a single mapping became a one-circuit list` |
| 0 | `schema_version: 1` is added (design config, hardware file, and the config inside a hardware file) | `schema_version 0 -> 1`, `config.schema_version 0 -> 1` |
| 1 | `limits.T_wg_max` stays in the file. When it is above the value held for the liner, or was given for another material, it is no longer used ([hot-wall limit](test-day.md#hot-wall-limit)) | `limits.T_wg_max is kept in the file and read in another way: ...` |
| 1 | `schema_version: 2` replaces the old number (design config, hardware file, and the config inside a hardware file) | `schema_version 1 -> 2`, `config.schema_version 1 -> 2` |

Ranges that became tighter after release 0.1.0-alpha.1. A value outside them is refused with its range: `injector.cone_ox_deg` 1 to 179, `injector.n_elements` up to 1000, `injector.n_inlets_ox` and `n_inlets_fuel` up to 60, `orifice_injector.cd_ox` and `cd_fuel` from 0.001, `orifice_injector.n_holes_ox` and `n_holes_fuel` up to 100,000. Also refused by name since then: a key of a `limits` entry that nothing reads, such as `maxx`, and an unknown `limits_profile`. The app of that release dropped such a key without a word.

Not migrated, on purpose, because the two forms are different models and a rename would change results: `roof_gable_deg` (one wall turned into a gable, steady march only) and `roof_overhang_deg` (roof shaped along the engine; needs a helix angle). Both remain valid; `roof_overhang_deg` replaces `roof_gable_deg` only where a helix is set. Defaults added later (`fuel_water`, `orifice_injector`, the `structures` survival fields, liner names) need no rule: a file that lacks them gets the default, which is the old behaviour. Add a step to `migrate._CONFIG_STEPS` (or `_HARDWARE_STEPS`) with the next version number when a field is renamed or its meaning changes.

## bsep migrate

```
bsep migrate FILE            # list the changes and the diff; writes nothing
bsep migrate FILE --write    # write the migrated file, original kept as FILE.bak (or .bak2 when that is taken)
```

When only version stamps are added, the lines are inserted into the original text, so comments and layout are kept. When a rule changed structure, the file is rewritten from the parsed data and its comments are lost (stated in the output; the `.bak` has them). A file already at the current version, or a flight config, is reported and left alone.

## Files checked

The example designs and the hardware file as they were in release 0.1.0-alpha.1 are kept in `tests/data/release-0.1.0-alpha.1/` and never edited. Each opens, keeps every entry and gives the same model as its migrated copy. For the demo and the E4-like engine the results and flags are identical too. The files in `configs/` were migrated to version 2.

`configs/flight_example.yaml` is a flight config with its own schema and has no version.
