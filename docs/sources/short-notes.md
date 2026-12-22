# Short source notes

One line for each source that a theory page cites and that has no note of its own. **Taken from it** says which equation, table or value the software or the page uses. **Original** says how far the source itself was read.

| Original | Meaning |
|---|---|
| read | the part that is used was read in the source, on the page image where a page is given |
| through another source | the formula was taken from a later paper or a book that prints it. The original was not read |
| not read | the formula is a common one, or it was taken from memory. Compare it with the original before you rely on it |
| not recorded | the repository does not say whether the original was read. Compare it with the original before you rely on it |

## Performance and nozzle

| Source | Taken from it | Original | Used on |
|---|---|---|---|
| [@burkhardt2004evaluation] | Table 8, best mixture ratio and specific impulse of LOx with IPA. It used an earlier CEA | read | [CEA](../models/thermochem-cea.md), [worked examples](../models/worked-examples.md) |
| [@taylor2023rocketcea] | the program that calls CEA2, with its propellant cards | source files read | [CEA](../models/thermochem-cea.md) |
| [@lemmon2006short] | enthalpy and vapour pressure of nitrous oxide, through CoolProp | not recorded | [CEA](../models/thermochem-cea.md), [propellants](../models/propellants.md) |
| [@schroeder2014ethanol] | enthalpy and density of ethanol, through CoolProp | not recorded | [CEA](../models/thermochem-cea.md), [propellants](../models/propellants.md) |
| [@bell2014pure] | the CoolProp library itself | software, checked where it is used | [propellants](../models/propellants.md), [feed system](../models/feed-system.md) |
| [@anderson2003modern] | the equations of characteristics. The section was not checked | not recorded | [Bell contours](../models/nozzle-moc.md) |
| [@back1965prediction] | one measured discharge coefficient, at a throat curvature of 0.625 | read | [Throat flow](../models/nozzle-discharge.md) |
| [@seide1968cones] | Eq. 1 to 8, 17 and 19, buckling of cones under compression, bending and pressure | read | [Nozzle extension](../models/nozzle-extension.md) |
| [@ames1953equations] | Tables I and II, isentropic and normal-shock ratios of air, and the oblique shock used as a check | read, page 635 | [Exhaust loads](../models/exhaust-loads.md), [worked examples](../models/worked-examples.md) |
| [@evans1963deflector] | Eq. 10 to 14 for the forces on a deflector, and the points marked in Figs. 8 to 10 | read | [Exhaust loads](../models/exhaust-loads.md) |
| [@ludwig1973handbook] | Fig. 6-33, emissivity of water vapour | read from the figure | [Exhaust loads](../models/exhaust-loads.md) |

## Fluid properties

| Source | Taken from it | Original | Used on |
|---|---|---|---|
| [@scalabrin2009fundamental] | the equation of state of isopropanol, Eq. 1 to 35 and 51 to 54 with their coefficient tables | read in full | [IPA](../models/props-ipa.md) |
| [@moreau2021viscosities] | Table 3, density and viscosity of isopropanol to 50 MPa. Used as a comparison and in one hand calculation | read | [IPA](../models/props-ipa.md), [IPA transport](../models/props-ipa-transport.md) |
| [@loetgeringlin2018viscosity] | viscosity from the residual entropy, with the parameters of isopropanol | read | [IPA transport](../models/props-ipa-transport.md) |
| [@hopp2019gc] | Eq. 6 and Table S1, conductivity from molecular groups | read | [IPA transport](../models/props-ipa-transport.md) |
| [@ogiwara1982thermal] | Table 1, conductivity of isopropanol. One point sets the level of the model and the rest are a comparison | read | [IPA transport](../models/props-ipa-transport.md) |
| [@chung1988generalized] | Tables I, III and V, a general method that failed for isopropanol | read | [IPA transport](../models/props-ipa-transport.md) |
| [@loetgeringlin2015gc] | viscosity from molecular groups, which failed for isopropanol | not recorded | [IPA transport](../models/props-ipa-transport.md) |
| [@lemmon2004viscosity] | viscosity and conductivity of oxygen, and six printed check values | read | [Oxygen](../models/props-oxygen.md) |

## Heat transfer

| Source | Taken from it | Original | Used on |
|---|---|---|---|
| [@boldman1970heat] | heat transfer of one nozzle smooth and rough, 14 stations | read | [Rough walls](../models/heat-roughness.md) |
| [@flack2010review] | Eq. 27, sand-grain height from the rms height and the skew | not recorded | [Rough walls](../models/heat-roughness.md) |
| [@colebrook1939turbulent] | the friction equation, as printed in the GFSSP manual, Eq. 23 | through another source | [Regenerative cooling](../models/regen-cooling.md), [manifold shape](../models/manifold-shape.md) |
| [@dittus1930heat] | the coolant correlation, 0.023 Re^0.8 Pr^0.4 | not read | [Regenerative cooling](../models/regen-cooling.md) |
| [@humble1951measurements] | the lowest Reynolds number of the coolant correlation, from the measurements in tubes | read, pages 349 and 350 | [Regenerative cooling](../models/regen-cooling.md), [rules of thumb](../models/rules-of-thumb.md) |
| [@petukhov1970heat] | friction in a smooth tube | not read | [Fast sector model](../models/fast-cht-sector.md) |
| [@sieder1936heat] | the factor for the viscosity at the wall | not read | [Fast sector model](../models/fast-cht-sector.md) |
| [@ito1959friction] | friction in curved pipes, as used in two NASA reports by Taylor | through another source | [Curved channels](../models/heat-coolant-curvature.md) |
| [@jackson1979influences] | the buoyancy number below which heat transfer changes by less than 5 % | through another source | [Curved channels](../models/heat-coolant-curvature.md) |
| [@cooper1984saturation] | nucleate boiling against pressure and surface roughness | not read | [Soak-back](../models/heat-soak-back.md) |
| [@lienhard1973extended] | the largest and the smallest flux of pool boiling, with the constants of Zuber and Berenson | read | [Soak-back](../models/heat-soak-back.md) |
| [@aerojet_ome_platelet] | Fig. 106, heat flux on the face of a platelet injector | read from the page image | [Injector face](../models/heat-injector-face.md) |
| [@stimpson2016scaling] | Eq. 9, sand-grain height from the roughness of printed channels, and one set of roughness values | the journal version was read | [Roughness of printed channels](../models/heat-roughness-orientation.md) |
| [@kasperovich2021effectb] | roughness against print angle for one set of printer settings | read in part | [Roughness of printed channels](../models/heat-roughness-orientation.md) |

## Structure

| Source | Taken from it | Original | Used on |
|---|---|---|---|
| [@nachtigall1974strain] | the universal slopes method and the strain-controlled tests of wrought IN718 | read | [Stress and life](../models/structures-chamber.md) |
| [@bree1967elastic] | the regions of the diagram. The software finds the same boundaries with its own plastic calculation | not recorded | [Stress and life](../models/structures-chamber.md) |
| [@rehmer2025bam718] | modulus of printed and wrought IN718 against temperature | data set used directly | [Stress and life](../models/structures-chamber.md) |
| [@nasa2011jsc65828] | Table 3.3.1.6-1, proof and burst factors | read | [Survival checks](../models/structures-survival.md) |
| [@nasa1968buckling] | Eq. 14, 20, 21, 45 and 47, buckling of cylinders with the reduction for real shells | read | [Survival checks](../models/structures-survival.md), [nozzle extension](../models/nozzle-extension.md) |
| [@timoshenko1961theory] | buckling of a clamped strip and of a ring on an elastic support | not read | [Survival checks](../models/structures-survival.md) |
| [@young2002roark] | Table 11.2 case 10a, clamped disc under pressure | not read | [Survival checks](../models/structures-survival.md) |

## Injector and igniter

| Source | Taken from it | Original | Used on |
|---|---|---|---|
| [@lichtarowicz1965discharge] | discharge coefficient of long holes against length and Reynolds number | not read | [Orifices](../models/injector-orifice.md) |
| [@nurick1976orifice] | the contraction at a sharp inlet, 0.62, and the fall in flow when the liquid cavitates | not read | [Orifices](../models/injector-orifice.md) |
| [@bazarov2004design] | part of the outer element, through a student design code that cites it | through another source | [Swirl elements](../models/injector-swirl.md) |
| [@Waxman2013N2OInjectors] | Eq. 8 and 9, three flow models for boiling nitrous oxide, and one measured point from a figure | read | [Orifices and N₂O](../models/injector-n2o.md) |
| [@Dyer2007Feed] | the model between the two limits, with the correction printed in the paper of Waxman | through another source | [Orifices and N₂O](../models/injector-n2o.md) |
| [@elverum1959criteria] | the momentum balance at which unlike jets mix best | read in full | [Element types](../models/injector-types.md) |
| [@burick1972space] | the mixing group for a gas around a liquid | read | [Element types](../models/injector-types.md) |
| [@zajac1972correlation] | drop size of like doublets, measured with hot wax | the table was read | [Element types](../models/injector-types.md) |
| [@priem1958propellant] | evaporation of a spray along the chamber, its drop equations and one published curve | read | [Efficiency model](../models/injector-cstar-model.md) |
| [@lawver1985ignition] | Fig. 52, spark energy against pressure and gap, and Table XVIII, nine torch tests | read from the page images | [Igniter](../models/igniter.md) |
| [@juarez2020determination] | Table 7.0-1, autoignition temperatures of IPA and ethanol | read, page 9 | [Igniter](../models/igniter.md) |
| [@burge1965investigation] | igniter flow and delay of one catalytic igniter | read, pages 90 and 205 | [Igniter](../models/igniter.md) |
| [@repas1994hydrogen] | core and outlet temperature of a hydrogen torch | read | [Igniter](../models/igniter.md) |

## Feed, test stand and flight

| Source | Taken from it | Original | Used on |
|---|---|---|---|
| [@steward1967cooldown] | the flow-limited time to cool a cryogenic line, and its worked example | read | [Test sequence](../models/sequence.md), [worked examples](../models/worked-examples.md) |
| [@varghese1989investigation] | heat capacity of SS-304 from 10 to 1,070 K, Fig. 20 and the listing | read, pages 68 and 90 | [Test sequence](../models/sequence.md) |
| [@balakrishna1979synthesis] | Eq. 10, heat capacity of 6061-T6 | read | [Test sequence](../models/sequence.md) |
| [@nasa1996oxygen] | section 706 and Tables 7-1 to 7-5, distances and TNT equivalents | read | [Test stand](../models/stand.md) |
| [@coesa1976standard] | Table I and the layers of the atmosphere up to 86 km | read | [Flight](../models/flight.md), [optimiser](../models/optimise.md) |
| [@ceotto2021rocketpy] | the form of the equations of motion, from the documentation of the program | abstract and documentation read | [Flight](../models/flight.md) |
| [@deb2002fast] | the search for two goals, NSGA-II | not recorded | [Optimiser](../models/optimise.md) |

## References

<!-- references -->
