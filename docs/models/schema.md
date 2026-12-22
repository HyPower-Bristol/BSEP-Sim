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

Every design file and every as-built engine file has a `schema_version`. A file without one is version 0. The current version is 1 for both.

<a id="what-loading-does"></a>
## Open an old file

The software reads an old file and brings it up to date in memory. It prints one line and leaves the file as it is. The results do not change, because an update never touches a number. A file that is newer than the software is refused.

## Update a file

```bash
bsep migrate my_engine.yaml            # show what would change
bsep migrate my_engine.yaml --write    # change it, and keep the old one as my_engine.yaml.bak
```

If only the version number is added, comments and layout stay. If the structure changes, comments are lost from the new file and remain in the `.bak` copy.

<a id="versions"></a>
<a id="migration-rules"></a>
## What each version changed

| From | To | Change |
|---|---|---|
| 0 | 1 | `cooling` given as one block becomes a list with one circuit |
| 0 | 1 | `schema_version` is added |

New fields need no update. A file without them gets the default.

<a id="files-checked"></a>
`roof_gable_deg` and `roof_overhang_deg` look alike and are left alone. The first makes one pointed roof everywhere. The second shapes the roof along the engine and needs a helix.
