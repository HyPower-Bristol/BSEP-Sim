# Reference

| Page | Contents |
|---|---|
| [Commands](commands.md) | every command with its options |
| [Design file](design-file.md) | every field of a design, with its unit and default |
| [Python interface](../models/engine-api.md) | run a design from a script, and the order of the calculation |
| [Code map](code-map.md) | where each part of the software lives in the repository |
| [Transient and manifold settings](../models/engine-sequence-api.md) | start-up, shutdown and ring manifolds |
| [Calculation server](../models/live-server.md) | connect your own program to the server behind the app |
| [Project files and versions](../models/project-files.md) | send a design with all that belongs to it, and go back to an earlier state |
| [Job list](../models/job-list.md) | long calculations that go on while you work |
| [File versions](../models/schema.md) | bring an old design file up to date |
| [Symbols](symbols.md) | symbols and abbreviations in this manual and in the app |
| [Bibliography](bibliography.md) | sources cited in this manual |
| [Source notes](../sources/index.md) | what was read in each source and how it was checked |
| [Feature status](../status/index.md) | what is built and how well it has been checked |
| [Writing wiki pages](writing-pages.md) | how to change this manual |

## Commands

<figure markdown>
![The engine file goes into four commands, each with the files it writes](../img/diagrams/files-flow.svg){.diagram}
<figcaption>What the main commands read and write. NAME is the name of the engine in its file.</figcaption>
</figure>

Most commands take a design file. [Commands](commands.md) lists the options of each one.

| Command | What it does |
|---|---|
| `bsep app` | opens the app in its own window |
| `bsep serve` | starts the server for use in a browser |
| `bsep check` | validates a config and lists what it will compute |
| `bsep run` | steady analysis, writes a run folder |
| `bsep report` | full design report in HTML and Markdown |
| `bsep datasheet` | one-page summary in HTML and PDF |
| `bsep safety-case` | what failed and what is still open, for a review. It gives no approval |
| `bsep diff` | two designs side by side |
| `bsep transient` | start-up, firing and shutdown |
| `bsep shutdown` | compares fuel lag and jacket pressure at shutdown |
| `bsep band` | applies the known errors on other engines to the cooling result |
| `bsep injector` | sizes every type of injector element |
| `bsep orifice` | sizes plain holes for any liquid or gas |
| `bsep feed` | line losses, tanks, burn, start and stop of the feed system |
| `bsep manifold` | smallest jacket ring that keeps the channel flows even |
| `bsep ring` | port count and header size of the jacket ring, checked with 3-D runs |
| `bsep igniter` | torch size, spark margin, heat and start timing |
| `bsep joints` | bolts, flange thickness, joint opening and O-ring |
| `bsep flaw` | growth of a flaw in the hot wall over the fires |
| `bsep ratchet` | thinning of the hot wall from fire to fire |
| `bsep printstrain` | distortion and residual stress of the printed wall |
| `bsep materials` | property tables of liners and other metals, compared |
| `bsep checks` | pressure-part checks, load split and wall thickness needed |
| `bsep sector` | 3-D stress in one channel pitch, with Abaqus and CalculiX files |
| `bsep mass` | dry mass, volumes, fill and purge time |
| `bsep tc` | thermocouple reading at a station, and the wall temperature it implies |
| `bsep rules` | sizing checks against published rules of thumb |
| `bsep layer` | gas boundary layer drawn on the wall |
| `bsep uncooled` | a chamber without a jacket for a short fire |
| `bsep view` | wall map, heat balance, cooling circuit by station, or a map over two inputs |
| `bsep gas` | combustion products and freeze point along the nozzle |
| `bsep propellants` | propellant pairs side by side |
| `bsep sensitivity` | effect of each input, one at a time |
| `bsep global-sensitivity` | effect of every input with a stated range, moved together, and the worst case |
| `bsep surrogate` | fast what-if from a surface fitted to the cooling march |
| `bsep uncertainty` | the part of the uncertainty that has a source |
| `bsep preset` | resizes an engine from a preset |
| `bsep sweep` | ideal performance over a range of inputs |
| `bsep throttle` | the same hardware at other chamber pressures |
| `bsep solve` | give some quantities of a design and solve for others, with a count of what is free |
| `bsep optimise`, `bsep trade` | searches or tabulates designs from a study file |
| `bsep extension` | nozzle extension, cut-back or swap |
| `bsep export` | contour and channels as CSV and DXF, and solids as STL |
| `bsep contour` | reads the chamber and nozzle wall from a file and analyses it |
| `bsep size` | throat, exit and length against what can be made |
| `bsep print-limits` | cooling channels against what the printer can make, and channels that fit |
| `bsep nozzle` | bell with the highest thrust at sea level inside a length |
| `bsep exhaust` | exhaust on a deflector, and plume radiation |
| `bsep sideload` | side load of the nozzle over a start |
| `bsep flight` | flies a vehicle, with the thrust of an engine design if you give one |
| `bsep vehicle` | reads an OpenRocket or RASAero file |
| `bsep apogee` | searches mixture ratio, chamber pressure and area ratio for the highest apogee |
| `bsep cad` | printable parts with their mesh checks |
| `bsep printcheck` | checks any STL file for printing: overhang, walls, gaps and trapped powder |
| `bsep readstl` | reads the contour and the channels of a chamber back from its STL file |
| `bsep fire` | predicts a fire on fixed hardware |
| `bsep envelope` | map of what the hardware allows |
| `bsep plan` | test plan with expected readings and abort limits |
| `bsep coldflow` | reduces a water test of the injector and compares it with the design |
| `bsep live` | follows the file of a running test and names each channel that leaves its band |
| `bsep compare-fire` | compares a fire with its prediction |
| `bsep testdata` | reads the file of any data logger, finds the steady window and exports the results |
| `bsep asbuilt` | puts an inspection table of the finished part into the hardware file |
| `bsep heatflux` | heat flux at the hot wall from thermocouples in the wall |
| `bsep firefilter` | flows and c* efficiency through a burn, with the noise filtered out |
| `bsep clip` | puts a camera clip on the clock of the test record |
| `bsep stand` | test stands on record, and a planned fire against their limits |
| `bsep readings` | instrument readings to expect, and the errors of the results |
| `bsep water` | plan of a run with water in the jacket |
| `bsep hazard` | separation distances of a stand and the size of an oxygen spill |
| `bsep handcalc` | hand calculations beside the simulation |
| `bsep examples` | worked examples from books, with the printed answer beside the program's own |
| `bsep verify` | verification registry |
| `bsep outside` | compares results of an outside CFD, FE or test program with the prediction |
| `bsep fires` | every value measured in a held fire beside its prediction |
| `bsep cfd` | writes, runs and reads OpenFOAM cases |
| `bsep project` | one file with a design, its as-built engine, test data, results and notes |
| `bsep versions` | earlier versions of a design saved in the app |
| `bsep jobs` | jobs of the running app: list, add, cancel, result |
| `bsep schema` | prints the config schema as JSON |
| `bsep migrate` | upgrades an old design file |
| `bsep ui` | starts the oldest interface, which will be removed |

[Design file](design-file.md) lists the fields that a design can have.
