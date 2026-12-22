# Reference

| Page | Contents |
|---|---|
| [Commands, API and UI](../models/engine-api.md) | the `bsep` command, the Python functions and the config blocks |
| [Transient and manifold API](../models/engine-sequence-api.md) | start-up, shutdown and header calculations from a script |
| [Live calculation server](../models/live-server.md) | the protocol between the app and the solver |
| [Schema versions](../models/schema.md) | how old design files are upgraded |
| [Symbols](symbols.md) | symbols and abbreviations used in this wiki and in the app |
| [Bibliography](bibliography.md) | sources cited by the pages of this wiki |
| [Source notes](../sources/index.md) | what was read in each source and how it was checked |
| [Feature status](../status/index.md) | what is built and how well it has been checked |
| [Writing wiki pages](writing-pages.md) | how to change this wiki |

## Commands

<figure markdown>
![The engine file goes into four commands, each with the files it writes](../img/diagrams/files-flow.svg){.diagram}
<figcaption>What the main commands read and write. NAME is the name of the engine in its file.</figcaption>
</figure>

Every command takes an engine config, and `bsep COMMAND --help` lists its options.

| Command | What it does |
|---|---|
| `bsep app` | opens the app in its own window |
| `bsep serve` | starts the server for use in a browser |
| `bsep check` | validates a config and lists what it will compute |
| `bsep run` | steady analysis, writes a run folder |
| `bsep report` | full design report in HTML and Markdown |
| `bsep datasheet` | one-page summary in HTML and PDF |
| `bsep transient` | start-up, firing and shutdown |
| `bsep shutdown` | compares fuel lag and jacket pressure at shutdown |
| `bsep band` | applies the known errors on other engines to the cooling result |
| `bsep injector` | sizes swirl elements |
| `bsep mass` | dry mass, volumes, fill and purge time |
| `bsep tc` | thermocouple reading at a station, and the wall temperature it implies |
| `bsep sensitivity` | effect of each input, one at a time |
| `bsep preset` | resizes an engine from a preset |
| `bsep sweep` | ideal performance over a range of inputs |
| `bsep throttle` | the same hardware at other chamber pressures |
| `bsep optimise`, `bsep trade` | searches or tabulates designs from a study file |
| `bsep extension` | nozzle extension, cut-back or swap |
| `bsep export` | contour and channels as CSV and DXF |
| `bsep fire` | predicts a fire on fixed hardware |
| `bsep envelope` | map of what the hardware allows |
| `bsep plan` | test plan with expected readings and abort limits |
| `bsep compare-fire` | compares a fire with its prediction |
| `bsep handcalc` | hand calculations beside the simulation |
| `bsep verify` | verification registry |
| `bsep schema` | prints the config schema as JSON |
| `bsep migrate` | upgrades an old design file |
| `bsep ui` | starts the older interface |

`bsep schema` is the complete list of config fields with their units and defaults.
