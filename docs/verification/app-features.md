# App features against an independent answer

**Tests:** `tests/test_app_checks.py`, `tests/test_schema.py`. **Issue:** the rank 3 features of the app. A feature reaches rank 4 when its result agrees with a hand calculation, an exact answer or another program. The ranks are kept in `docs/status/features.csv`; this page holds the evidence and proposes them.

The other side of each comparison is worked out in the test from a published constant, a closed form, or the raw CEA and CoolProp programs. It does not call the function that is checked. Bands were written down before the comparison, and a comparison that failed is listed as failed. Its test is marked as an expected failure and turns red when the fault is fixed, so that the row here is updated.

## Agree

| Feature | Independent answer | Band |
|---|---|---|
| T04, W17 Envelope map | Flows from the throat equation, oxidiser supply pressure from the orifice equation, and the state of 24 points (20 fail, 2 caution, 2 ok) from the limits written in the test. The hot wall temperature itself is taken from the map | 1 % flow, 2 % pressure, 3 % thrust, same state |
| T06 Comparison with a fire | A record made from chosen values, compared with the untouched hardware. c* efficiency by hand from Pc A_t / (flow x c*) | 0.2 % efficiency, 2 % heat load, 2 % on every re-predicted reading |
| T07 Longest burn | Tank volume x density / flow, less the start and stop use. Densities from the CRC Handbook and CoolProp | 2 % fuel, 0.5 % oxidiser |
| T13 Abort limits | The numbers of the stand's interface document, in the units of the stand | exact |
| M01, M02 Given and solved quantities | Raw CEA with a separate least-squares solution, four sets of givens | 0.3 % |
| M07 As-built hardware | Pc goes with 1 / throat area at a held flow, the injector drop with 1 / CdA squared | 0.2 % |
| M10 Open and over-determined sets | All 127 sets of the seven quantities against the rank of the raw CEA derivatives | same answer, except for sets that are nearly dependent |
| W01 Contour | Circle arcs, cone angle, area ratios, bell length from its cone, and the chamber volume from trapezoids | 2 um on the arcs, 0.2 % on lengths and volume |
| W18 Feed pressure steps | Sum by hand from the feed block. The page code runs in node | exact |
| W19 Isp losses | Sum by hand. The page code runs in node | exact |
| W25 Stability map | Gains of NASA TN D-3080 with raw CEA, acoustic modes from the zeros of the Bessel derivative | 1 to 2 % gains, 0.1 % modes, 0.5 % sound speed |
| X01 Units | Definitions of the pound, inch, pound-force and psi (NIST SP 811). The page code runs in node | 1e-6 |
| X03 Save and load | Every entry of the release 0.1.0-alpha.1 files is read back as written (`tests/test_schema.py`) | exact |
| X07 Undo and redo | 600 random steps against a plain list of states. The page code runs in node | exact |
| X17 Live recalculation | The live result, which uses a table of the coolant, against the property model itself for five designs, one with twice the stations | 0.5 K hot wall, 0.02 bar margin |

## Failed

| Feature | Independent answer | Result |
|---|---|---|
| M08 Match a measured fire | The same made-up record | The fuel injector CdA comes back as 1.114 for a true 1.080. `compare_fire` takes the fuel density at the coolant outlet temperature it predicted before the heat load was inferred, and not at the measured one. The c* efficiency, oxidiser CdA and heat load come back right |
| T10 Other propellant temperatures, gaseous fuel | Raw CEA and CoolProp in two orifice equations and the throat equation, methane gas at 298 K | The injector density of an uncooled engine's fuel is taken at 40 bar, whatever the supply pressure. The fuel flow of methane gas is 5 % low at 45 bar supply, 17 % low at 60 bar and 4 % high at 36 bar. Liquid propellants agree within 1 % between 90 and 110 K of oxidiser and 100 and 112 K of fuel |

## In part

X10 Export: the contour in CSV and DXF, the channel table and the design file agree. The report files, STEP and RPA inputs were not compared.

## Not compared yet

T05, T16, M04, M05, W02 to W12, W14 to W16, W21, W27, W29 to W32, W37, X13, X15, X22, K05 and K06.
