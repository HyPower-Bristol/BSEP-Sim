# Published copper-chamber tests

**Question:** does the gas side of the suite give the measured heat flux of a published sub-scale copper chamber?

**Status:** plan written, comparison not done yet.

## Test 1: NASA Lewis water-cooled calorimeter, LOx/RP-1

**Source:** Masters, Armstrong and Price, NASA TP-2862, 1988 ([notes](../sources/hotgas/19890006608.md)). OFHC copper, throat 65.9 mm, circumferential water passages in 26 separate stations. Heat flux per station from the water flow and its temperature rise. Config: `configs/published/nasa_tp2862_calorimeter.yaml`.

**What is missing:** the water flow and the size and number of the passages. The coolant side, the wall temperatures and the water temperature rise can therefore not be compared. The heat flux can.

### Plan, written before the comparison

- **Compared:** throat heat flux of the six resolved runs with the uniform injector 1 at 4.29 to 4.35 MPa and O/F 2.39 to 2.99 (Fig 8, reading error 0.1 kW/cm², about 3 %). The run at 8.87 MPa is listed and not scored, because the chamber burned through after one second.
- **Prediction:** the gas side of the engine analysis, Bartz 1957 with frozen CEA properties and T0 = Tc × 0.995², at the mean pressure of the runs (4.33 MPa) and the O/F of each point.
- **Case A, clean wall:** the default. The report calculates that soot takes about 40 % off a clean wall, so this case should read high. No limit.
- **Case B, sooted wall:** a layer of 2.1 mil (53 µm) with 0.00125 cal/(cm s °C) (0.523 W/(m K)), the values of NASA TM-88805 (Price and Masters, 1986, Fig 13a) for the throat of a chamber of the same size, injector, pressure and propellants. **Limit: between −13 and +35 %**, the range already held for the throat of the Aerojet LOx/ethanol calorimeter ([gas side](../models/heat-gas-side.md)).
- **Assumed:** wall temperature 555 K (1000 °R, as in the Aerojet comparison), tried from 450 to 700 K. Throat radius of curvature equal to the throat radius, tried from 0.5 to 2, because the report prints none.
- The thickness in TM-88805 was not measured. Its authors found it by matching a thermocouple in the rib with their own heat transfer calculation, so case B leans on another gas-side model.

## Tests that cannot be compared

| Test | Why |
|---|---|
| Price and Masters, NASA TM-88805, 1986. LOx/RP-1, copper liner with 100 channels cooled by LOx, rib temperatures at four stations | The channel width, height and wall thickness are only in AIAA paper 78-1035 (Spencer, Rousar and Price, 1978, DOI 10.2514/6.1978-1035), which has no open copy. With them, this would be the best test of the whole cooling march |
| Marshall, Pal, Woodward and Santoro, AIAA 2005-3572, Penn State. Copper heat-sink chamber with wall temperatures | The propellants are gaseous oxygen and hydrogen. The suite has no hydrogen fuel. The chamber is not cooled, so there is no coolant outlet temperature either |
