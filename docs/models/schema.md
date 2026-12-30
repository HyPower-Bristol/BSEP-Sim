---
no_source: "the page describes a file format"
facts:
  Gives: How design files carry a version, and how to bring an old one up to date
  features: [X04]
  Command line: "`bsep migrate`, `bsep schema`"
  Code: "`bsep_sim/engine/migrate.py`, `bsep_sim/engine/hardware.py`, tests in `tests/test_schema.py`"
moved:
  update-a-file: [bsep-migrate]
---
# File versions

Every design file and every as-built engine file has a `schema_version`. A file without one is version 0. The current version is 2 for both.

<a id="what-loading-does"></a>
## Open an old file

The software reads an old file and brings it up to date in memory. The command line lists every change once, and the app writes the same list to its message area. The file on disk stays as it is until you save or migrate it. An update never changes a number.

These files are refused, with the reason:

- a file of a newer version: "this file was saved by a newer version of BSEP-Sim (schema version 3, this program reads up to 2). Update BSEP-Sim to open it"
- a file with a key that the schema does not know
- a file with a key given twice in one block. Plain YAML would keep the last one and drop the first without a word
- a `limits` entry of a version 2 file with a key that nothing reads, such as `maxx`, or an unknown `limits_profile`. Free text goes into `note`

## Update a file

```bash
bsep migrate my_engine.yaml            # show what would change
bsep migrate my_engine.yaml --write    # change it, and keep the old one as my_engine.yaml.bak
```

Before it writes, the command reads the new text back and compares it with the design. If they differ, it writes nothing and says so. If only the version number is added, comments and layout stay. A file with a `---` or `%YAML` line, in one line of braces, or with an indented or quoted first key is written anew from its data. If the structure changes, comments are lost from the new file and remain in the `.bak` copy.

<a id="versions"></a>
<a id="migration-rules"></a>
## What each version changed

| From | To | Change |
|---|---|---|
| 0 | 1 | `cooling` given as one block becomes a list with one circuit |
| 0 | 1 | `schema_version` is added |
| 1 | 2 | A `limits.T_wg_max` above the value held for the liner, or given for another material, stays in the file and is no longer used ([hot-wall limit](test-day.md#hot-wall-limit)). The list of changes says so |
| 1 | 2 | A key in a `limits` entry that nothing reads moves into the `note` of the entry, with its value. The list of changes names it, since it can be a misspelt `max` |
| 1 | 2 | A key given twice in one block is refused. Version 1 kept the last one without a word |
| 1 | 2 | New optional fields. No field was removed or renamed |
| 1 | 2 | Four entries have no value of their own any more when they are left out: `structures.n_fires` (was 3), `structures.burn_time` (5 s), `structures.flange.gasket_load` (0) and `transient.t_after` (6 s). The checks on the first three then read NOT CHECKED, and the transient runs until the coolant cannot get hotter. The list of changes names each one |

Version 1 is release 0.1.0-alpha.1. Some ranges became tighter after it, and a value outside is refused with its range: `chamber.r1_over_rt` above 0, `cooling.n_channels` at least 2, `injector.cone_ox_deg` 1 to 179, `injector.n_elements` up to 1000, `injector.n_inlets_ox` and `n_inlets_fuel` up to 60, `orifice_injector.cd_ox` and `cd_fuel` from 0.001, `orifice_injector.n_holes_ox` and `n_holes_fuel` up to 100,000. The times of the `transient` block have an upper end too (`ox_lead`, `pc_ramp`, `burn`, `shutdown_ramp`, `fuel_lag`, `t_after`): 3600 s.

New fields need no update. A file without them gets the default.

<a id="files-checked"></a>
The example files of release 0.1.0-alpha.1 are kept in `tests/data/release-0.1.0-alpha.1/`. The tests open each one, and compare every entry and the resulting model with its migrated copy.

A version is raised in the first change after a release that adds or alters a field. `tests/test_schema.py` compares the fields with those of the last release and fails when the version was not raised.

`roof_gable_deg` and `roof_overhang_deg` look alike and are left alone. The first makes one pointed roof everywhere. The second shapes the roof along the engine and needs a helix.
