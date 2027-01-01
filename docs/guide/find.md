# Find a feature

Every branch of the app and what it is for, in the order of the tree on the left. The numbers are the ones the tree shows. Search this page with Ctrl+F, or the whole wiki with the search box at the top.

The name of a stage opens an overview with a few cards and a list of its branches. A click on a branch shows its own inputs and results. Some branches open further, for example Pressure parts and joints into proof, buckling and creep.

How to read the pictures, and how to compare two designs, is in [Read the pictures of a page](views.md).

## Design

### 1 Combustion

The guide is [Combustion](combustion.md).

| Branch | Use it to | Theory |
|---|---|---|
| 1.1 Propellants | choose the fuel and the oxidiser, and compare pairs at their best mixture ratio | [Propellants](../models/propellants.md) |
| 1.2 Operating point | set thrust, chamber pressure, mixture ratio and c\* efficiency | [Combustion chemistry](../models/thermochem-cea.md) |
| 1.3 Gas properties | read temperature, molar mass and composition of the gas along the engine | [Expansion](../models/thermochem-expansion.md) |
| 1.4 Sweeps | plot specific impulse, c\* and gas temperature over the mixture ratio and the pressure | [Combustion chemistry](../models/thermochem-cea.md) |
| 1.5 Operating window | see which mixture ratios and pressures the cooled wall allows | [Cooling march](../models/regen-cooling.md) |

### 2 Nozzle and chamber

The guide is [Nozzle and chamber](nozzle.md).

| Branch | Use it to | Theory |
|---|---|---|
| 2.1 Expansion | set the area ratio, and read the Mach number and the wall pressure | [Expansion](../models/thermochem-expansion.md) |
| 2.2 Chamber and contour | shape the chamber, throat and bell, fit a bell inside a length, and check what can be made | [Nozzle inside a length](../models/nozzle-optimise.md), [Size limits](../models/size-limits.md) |
| 2.3 Performance and losses | see where the specific impulse goes: divergence, boundary layer, reactions | [Nozzle losses](../models/nozzle-losses.md) |
| 2.4 Altitude and throttle design | find thrust and separation at other altitudes and chamber pressures | [Separation](../models/nozzle-separation.md), [Throttle](../models/engine-throttle.md) |
| 2.5 Flow field | solve the flow inside the nozzle, the exhaust and the plume | [2-D flow](../models/fast-cfd.md) |
| 2.6 Sweeps | plot the performance over area ratio and pressure | [Expansion](../models/thermochem-expansion.md) |
| 2.7 Chamber Mach and freeze point | allow for the pressure lost in a narrow chamber, or freeze the composition at a point | [Expansion](../models/thermochem-expansion.md) |
| 2.8 Sizing checks | compare the design with published rules of thumb | [Rules of thumb](../models/rules-of-thumb.md) |
| 2.9 Cut-back and swap | cut the nozzle shorter, or put another one on the same throat | [Extension and cut-back](../models/nozzle-extension.md) |

### 3 Material

The guide is [Material](material.md).

| Branch | Use it to | Theory |
|---|---|---|
| 3.1 Library | see which alloys are held and how complete their data are | [Materials](../models/materials.md) |
| 3.2 Selection and condition | choose the liner and the source of its strength data | [Materials](../models/materials.md) |
| 3.3 Compare materials | plot properties, and run this design in each alloy | [Materials](../models/materials.md) |

### 4 Cooling

The guide is [Cooling](cooling.md).

| Branch | Use it to | Theory |
|---|---|---|
| 4.1 Coolant | choose the coolant and its inlet temperature | [Cooling march](../models/regen-cooling.md) |
| 4.2 Channels | set the sizes by hand at the chamber, the throat and the exit, let the app search for better ones, compare the two, and check every limit | [Print limits](../models/print-limits.md), [Studies](../models/optimise.md) |
| 4.3 Manifolds and jacket | set how many passes the coolant makes and which way it flows | [Cooling march](../models/regen-cooling.md) |
| 4.4 Coating | put a thermal barrier on the hot wall | [Coating](../models/heat-survival-screens.md) |
| 4.5 Gas side | choose the heat-load basis, film cooling, soot or silica layer and radiation | [Gas side](../models/heat-gas-side.md), [Film cooling](../models/heat-film.md) |
| 4.6 Steady result | read wall temperature, coolant temperature, heat flux and pressure along the engine | [Cooling march](../models/regen-cooling.md), [Wall section](../models/heat-wall-section.md) |
| 4.7 Start-up and shutdown | follow the wall and the coolant through a start and a stop, and the heat that soaks back afterwards | [Start and stop](../models/transient-regen.md), [Soak-back](../models/heat-soak-back.md) |
| 4.8 Sweeps and sensitivity | vary one input, or find which input moves the wall most | [Sensitivity](../models/sensitivity-presets.md) |
| 4.9 Boundary layer | see how thick the hot gas layer is and where it may turn laminar | [Boundary layer](../models/heat-layer.md) |
| 4.10 Chamber without a jacket | work out a heat-sink, radiation-cooled or ablative wall | [Uncooled walls](../models/heat-uncooled.md) |
| 4.11 Hot-wall roughness | add the extra heat of a rough printed wall | [Roughness](../models/heat-roughness.md) |
| 4.12 Wall near the injector | check the wall at the head end of the chamber | [Injector face heat](../models/heat-injector-face.md) |
| 4.13 Screens | switch on extra checks: heat along the liner, fuel breaking down, curved channels, boiling | [Survival screens](../models/heat-survival-screens.md) |
| 4.14 Channel fault | see what one blocked, narrowed or rough channel does | [Survival screens](../models/heat-survival-screens.md) |
| 4.15 Thermocouples | correct a thermocouple reading for where it sits in the wall | [Thermocouples](../models/thermocouple.md) |

### 5 Structure

The guide is [Structure](structure.md).

| Branch | Use it to | Theory |
|---|---|---|
| 5.1 Loads | set the maximum pressure, the test factors and the number of fires | [Survival checks](../models/structures-survival.md) |
| 5.2 Wall stress | read hot-face stress against yield, the Bree diagram and the effect of a printed condition | [Wall stress](../models/structures-chamber.md) |
| 5.3 Wall FE | solve a section or a 3-D sector of the wall by finite elements, and see which liner thicknesses work | [3-D sector](../models/structures-sector3d.md) |
| 5.4 Fires and life | take the wall through three fires, and see what limits its life | [Repeated fires](../verification/cyclic-fea.md) |
| 5.5 Pressure parts and joints | see all checks in one list, then proof, burst, buckling, creep, throat growth and trapped liquid | [Survival checks](../models/structures-survival.md) |
| 5.6 3-D model | look at the stress on the whole engine | [Wall stress](../models/structures-chamber.md) |
| 5.7 Bolted joints | size bolts, gaskets and preload | [Joints](../models/structures-joints.md) |
| 5.8 Flaw in the wall | see how large a crack can be and still survive the fires | [Flaw growth](../models/structures-crack.md) |
| 5.9 Print distortion | estimate how far the part warps when it is printed | [Print distortion](../models/structures-print-strain.md) |

### 6 Injector

The guide is [Injector](injector.md).

| Branch | Use it to | Theory |
|---|---|---|
| 6.1 Elements | choose the type and number of elements and read their sizes | [Element types](../models/injector-types.md) |
| 6.2 Element count | compare counts side by side | [Coaxial swirl](../models/injector-coax-swirl.md) |
| 6.3 Spray and jets | read spray angle, jet speed and drop size | [Spray](../models/injector-spray.md) |
| 6.4 Sheets and recess | see how the two swirling sheets meet | [Coaxial swirl](../models/injector-coax-swirl.md) |
| 6.5 Face layout | place the elements and check the gaps between them | [Layout](../models/injector-layout.md) |
| 6.6 Gas at the wall | estimate the mixture that reaches the chamber wall | [Mixture at the wall](../models/injector-wall-mixture.md) |
| 6.7 c* efficiency | estimate the combustion efficiency from the spray | [c\* model](../models/injector-cstar-model.md) |
| 6.8 Stability | screen for chug and for high-frequency modes, and size absorbers | [Chug](../models/stability.md), [High frequency](../models/stability-high-frequency.md) |
| 6.9 Boiling at the injector | check for a propellant that flashes in its holes | [Injector checks](../models/injector-checks.md) |
| 6.10 Face plate | work out the heat and temperature of the plate | [Injector face heat](../models/heat-injector-face.md) |
| 6.11 Plate and dome stress | check the plate and the dome against pressure | [Plate stress](../models/injector-plate.md) |
| 6.12 Cold flow | predict a water test, or read the flow coefficients from one | [Cold flow](../models/injector-cold-flow.md) |
| 6.13 Orifice calculator | work out one hole on its own | [Orifice](../models/injector-orifice.md) |

### 7 Feed

The guide is [Feed](feed.md).

| Branch | Use it to | Theory |
|---|---|---|
| 7.1 Pressure budget | see what is left of the delivery pressure on each side | [Supply losses](../models/supply-losses.md) |
| 7.2 Stand tanks | check that the stand's tanks hold enough for the fire | [Stand](../models/stand.md) |
| 7.3 Lines and valves | list the pipes, bends and valves and add up their losses | [Feed system](../models/feed-system.md) |
| 7.4 Tanks and pressurant gas | size the tanks and the gas that pushes the propellant | [Feed system](../models/feed-system.md) |
| 7.5 Jacket ring manifold | size the ring around the jacket so that every channel gets its share | [Manifold shape](../models/manifold-shape.md) |
| 7.6 Burn | run the tanks down over a whole burn | [Feed system](../models/feed-system.md) |
| 7.7 Start and stop | find the pressure surge when the valves open and close | [Feed transients](../models/feed-transient.md) |
| 7.8 Test sequence | time the purge, chill-down, start and stop of a fire | [Sequence](../models/sequence.md) |
| 7.9 Shut-in liquid | find the pressure of a liquid that warms between two closed valves | [Feed system](../models/feed-system.md) |
| 7.10 Calibrate from a fire | fit the line losses to measured pressures | [Feed calibration](../models/feed-calibration.md) |

### 8 Igniter

The guide is [Igniter](igniter.md).

| Branch | Use it to | Theory |
|---|---|---|
| 8.1 Igniter | size a torch, its spark and the time until it is ready | [Igniter](../models/igniter.md) |
| 8.2 Against the engine | compare the torch with the engine, and see what a late start costs | [Igniter](../models/igniter.md) |
| 8.3 Start sequence | put torch and main valves in order | [Igniter](../models/igniter.md) |

### 9 Make

The guide is [Make](make.md).

| Branch | Use it to | Theory |
|---|---|---|
| 9.1 Printability | check overhangs, ribs, channels and liner | [Print limits](../models/print-limits.md) |
| 9.2 Geometry | see the main dimensions, a section at any station, areas and volumes | [Geometry export](../models/geometry-export.md) |
| 9.3 Mass and volume | read the mass of each part, and the volumes to fill and purge | [Mass and volumes](../models/mass-volumes.md) |
| 9.4 Mounting | choose how the engine is held | [CAD parts](../models/cad-parts.md) |
| 9.5 Fittings | put ports with standard threads on the parts | [CAD parts](../models/cad-parts.md) |
| 9.6 Fuel outlet | shape the collector where the fuel leaves the jacket | [CAD parts](../models/cad-parts.md) |
| 9.7 Body features | add throat supports, a scalloped flange and ribs | [CAD parts](../models/cad-parts.md) |
| 9.8 Isogrid | put a stiffening or decorative grid on the outside | [CAD parts](../models/cad-parts.md) |
| 9.9 Engraving | put text and a logo on the part | [CAD parts](../models/cad-parts.md) |
| 9.10 CAD parts | build printable solids of the chamber, injector and other parts | [CAD parts](../models/cad-parts.md) |
| 9.11 CAD export | download the contour, the channels and an STL | [Geometry export](../models/geometry-export.md) |
| 9.12 Pictures and video | render the engine, and film how it is built up | [Figures](../models/figures.md) |
| 9.13 Check an STL | find holes and thin walls in a mesh from any program | [STL check](../models/stl-check.md) |
| 9.14 Read a chamber from an STL | turn a mesh back into a contour | [STL geometry](../models/stl-geometry.md) |
| 9.15 As-built and Freeze | lock a copy of the design for a test | [As-built engine](../models/as-built.md) |
| 9.16 Print check | see the finished engine on the build plate, and whether it can be printed | [CAD parts](../models/cad-parts.md#checks) |

### 10 Vehicle

Optional, and off in a new design. The guide is [Vehicle](vehicle.md).

| Branch | Use it to | Theory |
|---|---|---|
| 10.1 Vehicle | enter masses, shape and parachutes, or read them from an OpenRocket or RASAero file | [Vehicle import](../models/vehicle-import.md) |
| 10.2 Flight | fly it to apogee and down | [Flight](../models/flight.md) |
| 10.3 Engine and tanks | set the propellant load and how the engine runs | [Flight](../models/flight.md) |
| 10.4 Limits | set the lowest rail speed and the highest load, and compare | [Flight](../models/flight.md) |
| 10.5 Highest apogee | search mixture ratio, pressure and area ratio for the highest flight | [Flight](../models/flight.md) |
| 10.6 Spread | see how uncertain inputs spread the apogee | [Flight](../models/flight.md) |

### 11 Nozzle extension

Optional, and off in a new design. The guide is [Nozzle extension](extension.md).

| Branch | Use it to | Theory |
|---|---|---|
| 11.1 Extension | set its length, material and cooling | [Extension](../models/nozzle-extension.md) |
| 11.2 Thrust and separation | see what it gains with altitude, and where the flow separates | [Extension](../models/nozzle-extension.md) |
| 11.3 Wall temperature | check the wall of the extension | [Extension](../models/nozzle-extension.md) |
| 11.4 Structure and joint | check the flange, the bolts and the wall | [Extension](../models/nozzle-extension.md) |

## Studies

The Studies tab, above the tree.

| Entry | Use it to | More |
|---|---|---|
| Study board | see every input that may vary and every result with a goal | [Studies](../models/optimise.md) |
| Optimise | search for the best design inside your limits | [Studies](../models/optimise.md) |
| Sweeps | run a grid over one or more inputs | [Studies](../models/optimise.md) |
| What-if sensitivity | find which inputs matter most | [Sensitivity](../models/sensitivity-presets.md) |
| Stated ranges | move every input inside a range that has a source, and read the worst case | [Stated ranges](../models/global-sensitivity.md) |
| Fast what-if | move sliders over a surface fitted to the cooling march | [Fast what-if](../models/surrogate.md) |
| Solve to a target | find the value of one input that gives the result you want | [Studies](../models/optimise.md) |
| Range, Target and Limit chips | see what the state beside each input does | [The app](../ui.md#change-an-input) |
| Couplings: Cooling limits O/F and p_c | see which operating points the wall allows. It opens 1.5 Operating window | [Combustion](combustion.md) |
| Saved studies | open a study that ran from the command line | [Studies](../models/optimise.md) |
| Resize | scale the design to another thrust | [Studies](../models/optimise.md) |

## Results

The Results tab first lists the stages again, each with its results only. These entries under **Whole engine** follow.

| Entry | Use it to | More |
|---|---|---|
| Charts | plot any quantity along the engine, and lay a curve from another tool over it | [Figures](../models/figures.md) |
| Heatmaps | see a quantity as colour on the section | [Figures](../models/figures.md) |
| 3-D wall | turn the wall in 3-D | [Figures](../models/figures.md) |
| Renders | make pictures of the engine coloured by a result | [Figures](../models/figures.md) |
| CFD cross-checks | see results of other flow solvers beside this one | [Fast flow solver](../models/fast-cfd.md) |
| Solver runs | write, run and read OpenFOAM cases | [OpenFOAM runner](../models/openfoam-runner.md) |
| CFD videos | film a steady or a starting flow | [CFD video](../models/cfd-video.md) |
| Outside results | judge the results of another program or a test | [Outside results](../models/outside-results.md) |
| Wall map | see the wall temperature along the engine and across a channel | [Result views](../models/result-views.md) |
| Heat balance | check that the heat from the gas arrives in the coolant | [Result views](../models/result-views.md) |
| Cooling circuit | follow the coolant from inlet to outlet | [Result views](../models/result-views.md) |
| Map over two inputs | map one result over two inputs, with the limits drawn in | [Result views](../models/result-views.md) |
| Compare designs | put two designs side by side | [The app](../ui.md) |
| What-if sensitivity | see which inputs matter for this design | [Known uncertainty](../models/uncertainty.md) |
| Report | write the design report | [Design report](../models/design-report.md) |
| Datasheet | write the design on one page | [Design report](../models/design-report.md) |
| Safety case | collect what failed and what is open for a review | [Safety case](../models/safety-case.md) |
| Hand checks | compare the results with hand calculations | [Structure hand checks](../models/structures-checks.md) |
| Warnings | read every warning in one place | [The app](../ui.md) |
| Station data | read and download the numbers at each station | [The app](../ui.md) |
| Verification | see how each model was checked | [Validation](../verification/index.md) |
| Worked examples | see book problems with the printed answers | [Worked examples](../models/worked-examples.md) |
| Held fires | see the predictions beside every measured value that is held, misses included | [Test data](../models/test-data.md) |

## Test mode

Press **Test** in the bar above the page. The [test walkthrough](walkthrough-test.md) goes through it.

| Entry | Use it to | More |
|---|---|---|
| T0 As-built | enter the sizes measured on the finished part | [As-built engine](../models/as-built.md) |
| T1 Predict fire | predict a fire from any two set-points | [Test day](../models/test-day.md) |
| T2 Envelope | map what the hardware allows | [Test day](../models/test-day.md) |
| T3 Test plan and red lines | write set-points, expected readings and abort limits | [Test day](../models/test-day.md) |
| T4 Pre-fire sheet | print one page for the stand | [Test day](../models/test-day.md) |
| T5 Cold flow | enter a water test | [Cold flow](../models/injector-cold-flow.md) |
| T6 After the fire | compare the fire with the prediction | [Test day](../models/test-day.md) |
| T7 Calibration | carry what a fire taught into the next prediction | [Test day](../models/test-day.md) |
| T8 Stand | check the test stand: tanks, thrust measurement, distances | [Stand](../models/stand.md) |
| T9 Test data | open a recording, find the steady part and compare it with a prediction | [Test data](../models/test-data.md) |
| T10 Live | watch a fire beside its prediction | [Live test](../models/live-test.md) |

## On the command line

Most of this also runs without the app. `bsep --help` lists the commands and `bsep COMMAND --help` explains one. The [command reference](../reference/commands.md) has them all.
