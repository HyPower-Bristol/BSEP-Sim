---
stage: test
facts:
  Gives: A planned fire against the limits of a stand, the instrument readings to expect, a water run and safe distances
  features: [T14, T17, T19, V10]
  Known error: Not known. No instrument errors of a real stand are on record
  Not covered: UNVALIDATED. The safety authority of the site decides the distances. Fire heat, gas bottles and noise are left out
  Used in: "[Test mode](test-day.md), T8 Stand. `bsep stand`, `bsep readings`, `bsep water`, `bsep hazard`"
  Code: "`bsep_sim/stand/library.py`, `bsep_sim/stand/readings.py`, `bsep_sim/stand/water.py`, `bsep_sim/stand/hazard.py`, tests in `tests/test_stand.py`"
---
# Test stand

A planned fire on a given stand: is it inside the limits, what should the instruments read, and how well will the fire be known afterwards.

In the app this is the page **T8 Stand** in Test mode. The fire itself comes from [test-day mode](test-day.md).

```bash
bsep stand list
bsep stand check configs/demo_3kN_40bar.yaml --stand "AEL J1" --burn 5
bsep readings configs/demo_3kN_40bar.yaml --example --p-amb 0.98
bsep water configs/demo_3kN_40bar.yaml --example
bsep hazard configs/demo_3kN_40bar.yaml --ox 90 --fuel 25 --people 250 --road 150 --store 60 --spill 10
```

A value that is not on record, or an input left blank, is reported as NOT CHECKED. A stand passes only when nothing is listed that way. The verdict is about the stand. When the fire itself is over a limit of the engine, close to one, or has checks that are open, the page says so beside it.

<a id="library"></a>
## Stand library

A record holds limits, the source of each limit, the channels of the stand and its instruments. Built in:

| Stand | On record |
|---|---|
| AEL J1 | limits of ICD AEDN-1904 issue 2, channel names of the R2S-25 files. No instrument ranges or errors: the files leave them out |
| AEL J2 | channel names only. No limits |
| Demo stand | made up, complete |

The J1 limits are those of the published interface document of Airborne Engineering, [AEDN-1904](https://www.ael.co.uk/files/AEDN-1904_AEL_R2S_ICD.pdf).

A limit that is typed over is the user's own. It loses the source on record, the page lists it as changed by the user, and a built-in record goes on as "AEL J1, changed". Its check reads NOT CHECKED until a source is entered for that limit. A source belongs to one limit and goes when that limit is changed again. The same holds for a stand file that quotes the source of a built-in record with another value.

Further stands are saved from the page, or with `bsep stand save --stand file.yaml`, to `data/uploads/stands`, which is not part of the repository.

| Check | Against |
|---|---|
| Delivery pressures the engine needs | the largest delivery pressure of the stand |
| The same at the flow of this fire | \(p_0 \left( 1 - (\dot m / \dot m_0)^2 \right)\), with \(p_0\) the pressure at no flow and \(\dot m_0\) the flow at no pressure. J1 fuel: 92 bar(g) and 1.41 kg/s |
| Flows, thrust | their limits |
| Run time of each tank | (volume × density - what start and stop take) / flow, against the burn time. Without a sourced figure for start and stop the time is too long, so it can fail and not pass |

`bsep_sim/engine/hardware.py` keeps its own `Stand` block for the limits used by Predict fire. The J1 record is made from it, so the two agree.

<figure markdown>
![A fire checked against the limits of the demo stand, and the readings to expect](../img/app/test-stand.webp)
<figcaption>The demo engine at 40 bar on the made-up demo stand.</figcaption>
</figure>

<a id="readings"></a>
## Expected readings

| Instrument | Reads | Error of the quantity |
|---|---|---|
| Load cell | thrust + force of the feed lines | its own error and that of the feed line force |
| Mass flow meter | mass flow | its own error |
| Turbine meter | \(\dot m / \rho\), and pulses per second with a K factor | its own error, and the density through the temperature error |
| Orifice meter | \(\dfrac{(\dot m / C_d A)^2}{2 \rho}\) | half its own error, the area, half the density |
| Pressure transducer | gauge pressure | its own error and the barometer's |

Errors are those of the data sheets, entered by the user as a share of the reading, of full scale, or both. None is assumed. They are combined as independent (root of the sum of squares) and keep the coverage of the data sheets. The results follow in the same way:

| Result | Made of | Relative error² |
|---|---|---|
| O/F | \(\dot m_{ox} / \dot m_f\) | \(\delta_{ox}^2 + \delta_f^2\) |
| c\* | \(p_c A_t / \dot m\) | \(\delta_p^2 + (2 \delta_d)^2 + \delta_{\dot m}^2\) |
| Isp | \(F / (\dot m g_0)\) | \(\delta_F^2 + \delta_{\dot m}^2\) |
| Thrust coefficient | \(F / (p_c A_t)\) | \(\delta_F^2 + \delta_p^2 + (2 \delta_d)^2\) |

\(\delta_d\) is the relative error of the throat diameter and \(\delta_{\dot m}\) that of the total flow. An instrument outside its calibrated range gets no error. Where two instruments measure the same quantity the more exact one is used.

The thrust falls by the exit area times any rise of the ambient pressure. The page gives it for the ambient pressure of the day and for 1.01325 bar.

The expected values are predictions. Their own error is not known until a fire is compared, and is not in these figures. Response time, temperature drift and mounting are not covered.

<a id="water"></a>
## Water in the jacket

Water in place of the fuel measures the heat load, from its flow and the rise of its enthalpy:

\[
Q = \dot m \, (h_{out} - h_{in}) \tag{1}
\]

`bsep water` runs the fire of [test-day mode](test-day.md) with water at a range of flows and marks the ones that work:

| A flow is ruled out when | Side |
|---|---|
| the wet wall is at or above the boiling point of the water at the local pressure, or the bulk of the water boils | too little flow, or too much drop |
| the pressure at the outlet is below the drain pressure | too much flow |
| the flow is above the supply | too much flow |
| the error of the heat load is above the one wanted, \(\sqrt{\delta_{\dot m}^2 + (\delta_T / \Delta T)^2}\) | too much flow |
| the hot wall is over its limit | too little flow |

Of the flows that work it takes the largest, which has the coolest wall. Without a wanted error it takes the smallest, which has the best measured rise.

A wet wall above the boiling point is ruled out because the water side of the model has no boiling. Predict fire does not make this check for water.

### Time to settle

Three times the sum of: one jacket volume over the flow, the heat stored in the wall over the heat load, and the time constant of the thermometer. The whole shell is taken at the mean wall temperature, which makes the time long.

### Heat load factor

The measured heat over the predicted one gives the multiplier on the gas side. The wall temperature moves with it, so 10 % more gas-side heat transfer gives less than 10 % more heat. The page works out that share and turns the error of the heat load into the error of the factor.

The fuel goes to the injector cold, so its injector pressure drop is lower than in a fuel-cooled fire. Both are shown.

<a id="hazard"></a>
## Safe distances

A first layout of a site from the tables of the NASA oxygen safety standard NSS 1740.15 ([@nasa1996oxygen]), which takes them from DOD 6055.9 (1992). The rules in force at the site come first, and its safety authority decides.

Count all the propellant on the stand. The tanks usually hold more than one burn uses.

### Explosive equivalent

The equivalent \(W\) is a share of the mass of oxygen and fuel together. Table 7-2 gives the share for static test stands: 10 % for RP-1, alcohols and other hydrocarbons, 60 % for hydrogen. The standard calls the factors very conservative. It has no factor for N₂O, so nothing is given for it.

| Distance to | Rule, \(W\) in lb and distance in ft | From |
|---|---|---|
| people without shelter, buildings in use | the larger of \(40 \, W^{1/3}\) and the fragment distance: 670 ft up to 100 lb, 1,250 ft up to 30,000 lb | Tables 7-3, 7-4 |
| public road or path | 60 % of that | Table 7-3 |
| next stand or propellant store | \(18 \, W^{1/3}\), or \(9 \, W^{1/3}\) behind a barricade | Table 7-5 |
| any of these, from the oxygen alone | the next larger entry of the oxygen storage table | Table 7-1 |

- Up to 100 lb (45 kg) of equivalent the standard gives no distance. It has to be set for the site by its safety authority (Table 7-2 note f, Table 7-3 note e). With oxygen and a hydrocarbon that is up to 454 kg of propellant, so most student stands are in this range. These distances always read NOT CHECKED. The table values are shown as a guide, and a distance shorter than its guide value gets a plain warning beside it.
- The oxygen storage table holds for more than one shipping container, a 55 gal drum or a 227 kg (500 lb) cylinder (Table 7-1 note e). A smaller amount is reported as out of range and NOT CHECKED.
- The text of the standard gives 600 ft for fragments in this range and its table 670 ft. The larger is used.
- The distance to the next store limits an explosion being passed on. People there can be badly hurt.
- The fragment distance may be left out only for propellants held by thin casings or by none.

### Oxygen spill

The gas from the spill at air temperature, and the air it can bring to 23.5 % oxygen when mixed evenly:

\[
V_{mix} = V \, \frac{1 - 0.2095}{0.235 - 0.2095} \tag{2}
\]

The standard allows free entrance to a space between 19.5 and 23.5 %. The half ball on the page only shows the size of that volume. A real cloud is cold, stays low and drifts with the wind, so it reaches further, and where it goes is reported as NOT CHECKED. Clothing holds oxygen: the standard asks for 30 minutes away from ignition sources after exposure. Oxygen on asphalt can explode when struck.

Not covered: heat from a fire, the burst of gas bottles and pressurant tanks, noise and toxic products.

## Checks

`tests/test_stand.py`:

| Check | Agreement |
|---|---|
| Errors of the results | each reading moved by its error and the results worked out again, 1 % |
| The same | 40,000 random draws, 3 % |
| Orifice and turbine readings | worked by hand from the flow and the density |
| Thrust at another ambient pressure | a second prediction at that pressure, 0.1 % |
| J1 delivery pressure at a flow, run times | worked by hand |
| Heat into the water | enthalpy rise from IAPWS-95, 0.1 % |
| Temperature rise | heat over flow and heat capacity at the mean temperature, 2 % |
| Boiling point at the wall | steam table values at 200, 250 and 300 °C, 0.1 K |
| Blast and store distances | the printed distances of Tables 7-3 and 7-5, scaled with the cube root of the mass, 1 % |
| Store distance | the entries of Table 7-5 up to 14,000 lb, within its rounding (3.5 ft, and 7 ft without a barricade) |
| Gas from a spill, oxygen in the mixed air | ideal gas and an oxygen balance, 0.2 % |

## References

<!-- references -->
