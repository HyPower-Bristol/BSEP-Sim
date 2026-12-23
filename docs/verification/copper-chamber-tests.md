---
stage: cooling
facts:
  Compares: Throat heat flux of two published copper chambers burning LOx and RP-1 with the gas side of the software
  Result: 19 % high on average for a clean wall, and 57 % low with a published soot layer, which fails the limit set beforehand. A nozzle with a 13 mm throat at 67 to 105 bar reads 7 % low, inside its limit
  Not covered: Coolant side and wall temperatures. The report does not give the water flow or the passages
  Code: "`tools/check_copper_chamber.py` and `tools/check_aerojet_nozzle.py`, results in `data/validation/copper_calorimeter_residuals.csv` and `data/validation/aerojet_nozzle_residuals.csv`, tests in `tests/test_copper_chamber.py` and `tests/test_published_round_4.py`"
---
# Published copper chambers

A copper calorimeter chamber gives the heat flux at the wall from the flow and warming of its water. This page asks whether the software gives the same flux.

With the default clean wall, the throat heat flux of the NASA Lewis LOx/RP-1 calorimeter is predicted 19 % high in the mean, −3 to +43 % over seven runs. That agreement is partly luck: the real wall was sooted, and the suite has no model for how thick the soot is. With a soot layer inferred on another chamber, of the same throat and chamber diameter and with the same injector type, the prediction is 57 % low and fails the limit written beforehand. The report of the calorimeter gives no thickness.

## Test 1: NASA Lewis water-cooled calorimeter, LOx/RP-1

The source is [@masters1988high] ([notes](../sources/hotgas/19890006608.md)). OFHC copper, throat 65.9 mm, circumferential water passages in 26 separate stations. Heat flux per station from the water flow and its temperature rise. Config: `configs/published/nasa_tp2862_calorimeter.yaml`.

The report does not give the water flow or the size and number of the passages. The coolant side, the wall temperatures and the water temperature rise can therefore not be compared. The heat flux can.

### Plan, written before the comparison

- Compared: throat heat flux of the seven runs with the uniform injector 1 at 4.29 to 4.35 MPa and O/F 2.39 to 3.01 (Fig 8, reading error 0.1 kW/cm², about 3 %). The run at 8.87 MPa is listed and not scored, because the chamber burned through after one second.
- Prediction: the gas side of the engine analysis, Bartz 1957 with frozen CEA properties and T0 = Tc × 0.995², at the mean pressure of the runs (4.33 MPa) and the O/F of each point.
- Case A, clean wall: the default. The report calculates that soot takes about 40 % off a clean wall, so this case should read high. No limit.
- Case B, sooted wall: a layer of 2.1 mil (53 µm) with 0.00125 cal/(cm s °C) (0.523 W/(m K)), the values of [@price1986liquid], Fig 13a, for the throat of its chamber 1: LOx/RP-1 at 4.20 MPa and O/F 2.90, the same throat and chamber diameter and a 37-element triplet injector as here. That chamber is cooled by LOx in 100 axial channels and is 39.4 cm long from injector to throat. The calorimeter is cooled by water and is 27.4 cm long. The limit is −13 to +35 %, the range already held for the throat of the Aerojet LOx/ethanol calorimeter ([gas side](../models/heat-gas-side.md)).
- Assumed: wall temperature 555 K (1000 °R, as in the Aerojet comparison), tried from 450 to 700 K. Throat radius of curvature equal to the throat radius, tried from 0.5 to 2 (0.7 was used, Bartz 1957 does not allow less than 0.67), because the report prints none.
- The thickness in TM-88805 was not measured. Its authors found it by matching a thermocouple in the rib with their own heat transfer calculation, so case B leans on another gas-side model.

### Result (2026-12-22)

`python tools/check_copper_chamber.py`. Heat flux at the throat in MW/m².

| O/F | Measured | A, clean wall | B, soot of 53 µm |
|---|---|---|---|
| 2.39 | 31.8 | 45.5 (+43 %) | 16.1 (−50 %) |
| 2.63 | 38.3 | 45.4 (+19 %) | 16.2 (−58 %) |
| 2.66 | 33.8 | 45.3 (+34 %) | 16.2 (−52 %) |
| 2.79 | 42.0 | 45.1 (+7 %) | 16.2 (−61 %) |
| 2.86 | 37.8 | 44.9 (+19 %) | 16.2 (−57 %) |
| 2.99 | 39.2 | 44.6 (+14 %) | 16.1 (−59 %) |
| 3.01 | 46.0 | 44.5 (−3 %) | 16.1 (−65 %) |
| **Mean** | | **+19 %**, no limit | **−57 %**, limit −13 to +35 %: **FAIL** |
| 3.32, 8.87 MPa, not scored | 79.5 | 80.4 (+1 %) | 20.4 (−74 %) |

The assumptions move the clean mean between +10 % (wall at 700 K) and +25 % (450 K), and between +23 and +11 % for a throat radius of 0.7 to 2. None of them rescues case B.

- The published soot layer cannot apply to these runs, whatever the gas side. 53 µm at 0.523 W/(m K) is 1.02 × 10⁻⁴ m² K/W. With 3590 K on one side and 555 K on the other, it lets through at most 29.8 MW/m² even if the gas side had no resistance at all. The measured values are 32 to 46 MW/m². The thickness in TM-88805 came out of a heat transfer calculation for another chamber, and it does not carry over to this one.
- The trend is missed. The measured flux rises by 45 % from O/F 2.39 to 3.01 and the prediction falls by 2 %. TP-2862 gives no reason. TM-88805 found less soot at higher O/F in its own chamber, at 8.27 MPa and O/F 2 to 3 (summary of results, item 8).
- The clean wall should have read higher. The report calculates 1.64 to 2.87 W/(cm² K) for a wall without soot and measures 1.09 to 1.65 with it. Bartz gives 1.46 to 1.53 for the clean wall, about what was measured on the sooted one. An LOx/RP-1 design that adds a soot layer on top of Bartz can end up on the unsafe side.

### By hand

For O/F 2.8 and a clean wall, G = 8.394 / (π × 0.03295²) = 2461 kg/(m² s). h = 0.026 / 0.0659^0.2 × (1.127 × 10⁻⁴)^0.2 × 1994.5 / 0.6547^0.6 × 2461^0.8 × 2^0.1 × σ, with σ = 1.433 for a wall at 0.1545 T0. That is 14,830 W/(m² K), and times 3592.5 − 555 K it is 45.0 MW/m². The tool gives 45.1 at O/F 2.79.

## Test 2: Aerojet water-cooled calorimeter nozzle, LOx/RP-1

The source is the final report of the Aerojet work on a transpiration-cooled throat ([notes](../sources/hotgas/19920008277.md)). A copper nozzle with a throat of 13 mm, about the size of the demo engine, in 14 separate water circuits. The wall radius at every circuit is printed. Config: `configs/published/aerojet_kee6_calorimeter.yaml`.

The report prints no water flow and no channel height for the tests, so the coolant side cannot be compared. The heat flux can.

### Plan, written before the first run (2026-12-22)

- Compared: throat heat flux (circuit 7) of the ten tests of Table 7 that have one, at 67 to 105 bar and O/F 2.6 to 3.8. Each test counts once, with the mean of its first and last value, or the only one it has.
- Prediction: the gas side of the engine analysis for a clean wall, Bartz 1957, as in test 1.
- Limit: the mean of predicted over measured minus 1 lies between −13 and +35 %, the range already held for the throat of the Aerojet LOx/ethanol calorimeter.
- From the report: throat radius 0.255 in, the wall radii of Table 8, and the wall temperature of the design calculation at the throat, 1178 °F (910 K), which belongs to nearly the measured flux.
- Assumed: c\* efficiency 1, tried at 0.95. Throat curvature 0.76 of the throat radius, the parabola through the wall radii next to the throat in Table 8, tried at 0.67 and 2. Wall temperature tried at 600 K.
- Known beforehand: soot was found with this propellant in other tests and the prediction has none, so it should read high. A film of fuel was available on this hardware and its flow is not stated. The measured values and the prediction of the report (20 to 25 % low at the throat) had been seen, and no value of this software had.
- The profile along the nozzle in test 112 is listed without a limit. The report suspects fuel that burns only in the throat.

### Result

`python tools/check_aerojet_nozzle.py`. Heat flux at the throat in MW/m².

| Test | Pressure, bar | O/F | Measured | Predicted, clean wall |
|---|---:|---:|---:|---:|
| 107 | 68.3 | 3.8 | 70.6 | 74.5 (+6 %) |
| 108 | 67.4 | 2.7 | 86.9 | 79.2 (−9 %) |
| 116 | 66.9 | 3.3 | 86.8 | 76.1 (−12 %) |
| 110 | 103.3 | 3.2 | 128.5 | 111.3 (−13 %) |
| 111 | 103.4 | 3.2 | 132.8 | 111.5 (−16 %) |
| 112 | 103.8 | 3.2 | 124.9 | 111.8 (−10 %) |
| 113 | 104.7 | 2.8 | 123.8 | 115.2 (−7 %) |
| 114 | 102.5 | 2.6 | 118.3 | 113.6 (−4 %) |
| 115 | 102.5 | 3.8 | 104.3 | 105.7 (+1 %) |
| 117 | 103.9 | 3.4 | 121.8 | 110.4 (−9 %) |
| Mean | | | | −7 %, limit −13 to +35 %: inside |

- It is inside the limit and on the unsafe side. A clean wall was expected to read high here, as in test 1, and it reads low in eight of the ten tests. At O/F 3.2 the flux is up to 16 % above the prediction.
- The assumptions decide more than the margin that is left. With a c\* efficiency of 0.95 the mean is −17 % and outside the limit. With a wall at 600 K it is +8 %. A throat curvature of 0.67 or 2 throat radii gives −6 or −16 %.
- Along the nozzle in test 112 the shape differs. The prediction is 1.4 to 1.7 times the measured flux in the first part of the convergent, 0.72 and 0.90 times just before the throat, and 1.3 to 2.2 times behind it. The report suspects fuel that burns only near the throat.

For a small engine at high pressure this means: Bartz with a clean wall is no upper value at the throat, also with LOx and RP-1.

The first run stopped with an error, because the engine analysis has no gas side without a cooling block. The convergent angle of the config was then corrected from 38 to 30°, the slope of the wall radii in Table 8. No flux had been calculated before that.

By hand for test 112, D = 12.95 mm: G = 0.7815 / (π × 0.006477²) = 5930 kg/(m² s). h = 0.026 / 0.01295^0.2 × (1.173 × 10⁻⁴)^0.2 × 1941 / 0.670^0.6 × 5930^0.8 × (1/0.38)^0.1 × σ, with σ = 1.360 for a wall at 0.242 T0. That is 39,170 W/(m² K), and times 3764 − 910 K it is 111.8 MW/m², as the tool gives. The flow of 0.78 kg/s is 1.72 lb/s, and the report states about 1.7 lb/s at 1500 psia. That speaks for a c\* efficiency near 1, but the report rounds too much to decide it.

## Tests that cannot be compared

| Test | Why |
|---|---|
| Price and Masters, NASA TM-88805, 1986. LOx/RP-1, copper liner with 100 channels cooled by LOx, rib temperatures at four stations | The channel width, height and wall thickness are only in AIAA paper 78-1035 (Spencer, Rousar and Price, 1978, NTRS record 19780059655, probably DOI 10.2514/6.1978-1035, not confirmed), which has no open copy. With them, this would be the best test of the whole cooling march |
| Marshall, Pal, Woodward and Santoro, AIAA 2005-3572, Penn State. Copper heat-sink chamber with wall temperatures | The propellants are gaseous oxygen and hydrogen. The suite has no hydrogen fuel. The chamber is not cooled, so there is no coolant outlet temperature either |

## References

<!-- references -->
