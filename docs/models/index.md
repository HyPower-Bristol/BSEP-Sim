# Theory

Each page here describes one model. It says what the model predicts, gives the equations with every symbol defined, states where the model is valid, and shows how it compares with other codes and with measurements.

## How the models fit together

<figure markdown>
![Section of the engine with each model named at the place where it applies](../img/diagrams/engine-map.svg){.diagram}
<figcaption>Where each model applies. The names are links, coloured by the stage that uses them.</figcaption>
</figure>

1. [Equilibrium chemistry](thermochem-cea.md) gives the gas temperature, its properties and the ideal performance.
2. The throat is sized for the thrust, and the contour is drawn around it.
3. The [cooling march](regen-cooling.md) balances the [heat from the gas](heat-gas-side.md) against conduction through the liner and convection into the coolant, station by station.
4. [Wall stress and life](structures-chamber.md) are worked out from those temperatures and pressures.
5. The [losses](nozzle-losses.md) are taken from the ideal performance to give the delivered value.
6. The pressures are added up from the chamber back to the tanks.

## Performance and nozzle

| Model | Predicts |
|---|---|
| [Ideal performance (CEA)](thermochem-cea.md) | c\*, specific impulse, chamber temperature and gas properties |
| [Gas composition and freezing](thermochem-expansion.md) | exhaust composition, a chamber of finite area, and the loss when the gas freezes |
| [Delivered Isp losses](nozzle-losses.md) | specific impulse lost to divergence, the boundary layer and finite reaction rates |
| [Throat discharge coefficient](nozzle-discharge.md) | real mass flow through the throat against the one-dimensional value |
| [Bell contours](nozzle-moc.md) | shape of the optimum bell and of a cut ideal bell, and the angles of a parabola |
| [Bell inside a length](nozzle-optimise.md) | area ratio and length for the highest thrust at sea level inside a length |
| [Flow separation and side loads](nozzle-separation.md) | where the flow leaves the wall at sea level, and the force it makes |
| [2-D nozzle flow (Euler)](fast-cfd.md) | wall pressure, thrust and flow field without viscosity |
| [Streamlines and the sonic line](flow-lines.md) | where the gas goes, and where it reaches the speed of sound |
| [Exhaust on the stand](exhaust-loads.md) | force and heat on a deflector, and plume radiation |
| [Nozzle extension and swap](nozzle-extension.md) | thrust, separation, joint and mass of a longer, shorter or other nozzle |

## Propellants and properties

| Model | Predicts |
|---|---|
| [Propellant cards](propellants.md) | which propellants can be used, and for what |
| [IPA thermodynamics](props-ipa.md) | density, enthalpy, heat capacity and saturation of IPA |
| [IPA transport](props-ipa-transport.md) | viscosity and thermal conductivity of IPA |
| [Oxygen](props-oxygen.md) | properties of liquid and supercritical oxygen |

## Hot-gas heat transfer

| Model | Predicts |
|---|---|
| [Gas-side convection (Bartz)](heat-gas-side.md) | heat flux from the gas to the wall. The default |
| [Integral boundary layer](heat-gas-integral.md) | the same, with the history of the boundary layer from the injector |
| [Laminar flow in the convergent](heat-laminarisation.md) | how far a strong acceleration lowers the heat flux |
| [Boundary layer on the wall](heat-layer.md) | thickness of the gas layer along the wall, drawn to scale |
| [Euler-edge wall heat flux](fast-gas-wall.md) | the same, with the pressure from the 2-D flow |
| [Gas radiation](heat-radiation.md) | radiation from water vapour and carbon dioxide |
| [Hot-wall roughness](heat-roughness.md) | extra heat into a rough wall |
| [Fuel film cooling](heat-film.md) | effect of a fuel film. Failed its validation as a wall-temperature credit |
| [Injector face](heat-injector-face.md) | heat flux and temperature of the face plate |
| [Chambers without a jacket](heat-uncooled.md) | heat-sink, radiation-cooled and ablative walls in a short fire |

## Cooling jacket

| Model | Predicts |
|---|---|
| [Regenerative cooling march](regen-cooling.md) | wall and coolant temperature and pressure along the engine |
| [Hot wall from a 2-D section](heat-wall-section.md) | the hot face with the heat that spreads sideways to the ribs |
| [Coolant in curved channels](heat-coolant-curvature.md) | effect of a bend on heat transfer and friction |
| [Supercritical oxygen coolant](heat-coolant-oxygen.md) | coolant-side heat transfer for LOx |
| [Boiling and critical heat flux](heat-boiling.md) | margin to burn-out below the critical pressure |
| [Coolant that boils at the wall](heat-flow-boiling.md) | wall temperature and burn-out limit with bubbles at the wall, optional |
| [Channel roughness by orientation](heat-roughness-orientation.md) | friction of a printed channel from the angle of each face |
| [Start-up and shutdown](transient-regen.md) | wall and coolant temperature against time |
| [Heat after shutdown](heat-soak-back.md) | metal temperature and boil-off once the coolant has stopped |
| [Survival screens](heat-survival-screens.md) | effect of a blocked channel, a coating, axial conduction and IPA decomposition |
| [3-D channel sector](fast-cht-sector.md) | temperature in the metal around one channel |
| [Coupled gas side and sector](fast-coupled.md) | the sector with a gas side that responds to it |
| [Thermocouple placement](thermocouple.md) | what a sensor in the wall reads, and what that says about the hot face |
| [Views of a result](result-views.md) | wall map, heat balance, cooling circuit by station and a map over two inputs |

## Structures and mass

| Model | Predicts |
|---|---|
| [Chamber wall stress and life](structures-chamber.md) | yield, ratcheting and fires to failure |
| [Proof, burst, buckling and creep](structures-survival.md) | margins at pressure test and in service |
| [Bolted joints and seals](structures-joints.md) | bolts, flange thickness, joint opening and O-ring |
| [Flaws in the hot wall](structures-crack.md) | fires that a flaw lasts, and the largest one that survives |
| [Ratcheting with nonlinear hardening](structures-ratcheting.md) | thinning of the hot wall from fire to fire |
| [Print distortion and residual stress](structures-print-strain.md) | movement of the bore after the cut from the build plate, and the stress left in the wall |
| [Mass, volumes and purge](mass-volumes.md) | dry mass, trapped coolant, fill and purge time |

## Feed system

| Model | Predicts |
|---|---|
| [Lines, tanks and burn](feed-system.md) | line losses, pressurant bottle, and how the engine drifts as the tanks empty |
| [Start, stop and shut-in liquid](feed-transient.md) | pressure waves in the lines, hard starts, and liquid shut between valves |
| [Test sequence](sequence.md) | order and times of purge, chill-down, start and stop |
| [Jacket manifold shape](manifold-shape.md) | smallest ring that keeps the channel flows even |
| [Ports and header size of the ring](manifold-optimise.md) | port count and header size for even flow, both rings together, checked with 3-D runs |
| [Igniter](igniter.md) | size of a torch, margin at the spark, and timing |
| [Feed calibration from a fire](feed-calibration.md) | line loss and orifice area from measured fires |
| [Test stand](stand.md) | a fire against the limits of a stand, instrument readings and safe distances |

## Injector and stability

| Model | Predicts |
|---|---|
| [Swirl element hydraulics](injector-swirl.md) | element size, discharge coefficient and spray angle |
| [Injector element types](injector-types.md) | sizes, mixing and spray of impinging, showerhead, coaxial and pintle elements |
| [Coaxial swirl sheets](injector-coax-swirl.md) | where the two cones meet, the joint angle, and the effect of machining errors |
| [Jets and spray angle](injector-spray.md) | speed and momentum of the propellants and their ratios |
| [Injector face layout](injector-layout.md) | positions of the elements and whether they fit |
| [Finished injectors and output](injector-geometry.md) | the injector as data for CAD, and the use of one designed elsewhere |
| [Plain orifices, any fluid](injector-orifice.md) | size or flow of round holes |
| [Predicted c\* efficiency](injector-cstar-model.md) | combustion efficiency from the element. Failed its one test against an engine |
| [Orifices and N2O two-phase flow](injector-n2o.md) | flow of a liquid that flashes in the orifice |
| [Is the c\* efficiency realistic?](injector-cstar-link.md) | your efficiency beside published values |
| [Gas at the wall](injector-wall-mixture.md) | mixture ratio beside the wall from the element pattern |
| [Combustion stability](stability.md) | chug screen and acoustic frequencies |
| [High-frequency stability](stability-high-frequency.md) | which acoustic modes could grow, cavities and baffles |

## Vehicle

| Model | Predicts |
|---|---|
| [Flight and vehicle](flight.md) | trajectory, stability, staging, descent, flutter and dispersion |
| [Vehicle files](vehicle-import.md) | airframes from OpenRocket and RASAero |
