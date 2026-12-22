# Test stand

A planned fire on a given stand: is it inside the limits, what should the instruments read, and how well will the fire be known afterwards.

Code: `bsep_sim/stand`, CLI `bsep stand`, `bsep readings` and `bsep water`, server tasks in `bsep_sim/server/stand_tasks.py`, page T8 Stand in Test mode. The fire itself comes from [test-day mode](test-day.md).

```bash
bsep stand list
bsep stand check configs/demo_3kN_40bar.yaml --stand "AEL J1" --burn 5
bsep readings configs/demo_3kN_40bar.yaml --example --p-amb 0.98
bsep water configs/demo_3kN_40bar.yaml --example
```

A value that is not on record, or an input left blank, is reported as NOT CHECKED. A stand passes only when nothing is listed that way.

## <a id="library"></a>Stand library

A record holds limits, the source of each limit, the channels of the stand and its instruments. Built in:

| Stand | On record |
|---|---|
| AEL J1 | limits of ICD AEDN-1904 issue 2, channel names of the R2S-25 files. No instrument ranges or errors: the files leave them out |
| AEL J2 | channel names only. No limits |
| Demo stand | made up, complete |

Further stands are saved from the page, or with `bsep stand save --stand file.yaml`, to `data/uploads/stands`, which is not part of the repository.

| Check | Against |
|---|---|
| Delivery pressures the engine needs | the largest delivery pressure of the stand |
| The same at the flow of this fire | p₀ (1 - (ṁ / ṁ₀)²), with p₀ the pressure at no flow and ṁ₀ the flow at no pressure. J1 fuel: 92 bar(g) and 1.41 kg/s |
| Flows, thrust | their limits |
| Run time of each tank | (volume × density - what start and stop take) / flow, against the burn time |

`bsep_sim/engine/hardware.py` keeps its own `Stand` block for the limits used by Predict fire. The J1 record is made from it, so the two agree.

## <a id="readings"></a>Expected readings

| Instrument | Reads | Error of the quantity |
|---|---|---|
| Load cell | thrust + force of the feed lines | its own error and that of the feed line force |
| Mass flow meter | mass flow | its own error |
| Turbine meter | ṁ / ρ, and pulses per second with a K factor | its own error, and the density through the temperature error |
| Orifice meter | (ṁ / C_dA)² / 2ρ | half its own error, the area, half the density |
| Pressure transducer | gauge pressure | its own error and the barometer's |

Errors are those of the data sheets, entered by the user as a share of the reading, of full scale, or both. None is assumed. They are combined as independent (root of the sum of squares) and keep the coverage of the data sheets. The results follow in the same way:

| Result | Made of | Relative error² |
|---|---|---|
| O/F | ṁ_ox / ṁ_f | δ_ox² + δ_f² |
| c* | p_c A_t / ṁ | δ_p² + (2 δ_d)² + δ_ṁ² |
| Isp | F / (ṁ g₀) | δ_F² + δ_ṁ² |
| Thrust coefficient | F / (p_c A_t) | δ_F² + δ_p² + (2 δ_d)² |

δ_d is the relative error of the throat diameter and δ_ṁ that of the total flow. Where two instruments measure the same quantity the more exact one is used.

The thrust falls by the exit area times any rise of the ambient pressure. The page gives it for the ambient pressure of the day and for 1.01325 bar.

The expected values are predictions. Their own error is not known until a fire is compared, and is not in these figures. Response time, temperature drift and mounting are not covered.

## <a id="water"></a>Water in the jacket

Water in place of the fuel measures the heat load: Q = ṁ (h_out - h_in). `bsep water` runs the fire of [test-day mode](test-day.md) with water at a range of flows and marks the ones that work:

| A flow is ruled out when | Side |
|---|---|
| the wet wall is at or above the boiling point of the water at the local pressure, or the bulk of the water boils | too little flow, or too much drop |
| the pressure at the outlet is below the drain pressure | too much flow |
| the flow is above the supply | too much flow |
| the error of the heat load is above the one wanted, √(δ_ṁ² + (δ_T / ΔT)²) | too much flow |
| the hot wall is over its limit | too little flow |

Of the flows that work it takes the largest, which has the coolest wall. Without a wanted error it takes the smallest, which has the best measured rise.

A wet wall above the boiling point is ruled out because the water side of the model has no boiling. Predict fire does not make this check for water.

**Time to settle.** Three times the sum of: one jacket volume over the flow, the heat stored in the wall over the heat load, and the time constant of the thermometer. The whole shell is taken at the mean wall temperature, which makes the time long.

**Heat load factor.** The measured heat over the predicted one gives the multiplier on the gas side. The wall temperature moves with it, so 10 % more gas-side heat transfer gives less than 10 % more heat. The page works out that share and turns the error of the heat load into the error of the factor.

The fuel goes to the injector cold, so its injector pressure drop is lower than in a fuel-cooled fire. Both are shown.

## Checks

`tests/test_stand.py`:

| Check | Agreement |
|---|---|
| Errors of the results | each reading moved by its error and the results worked out again, 1 % |
| The same | 40 000 random draws, 3 % |
| Orifice and turbine readings | worked by hand from the flow and the density |
| Thrust at another ambient pressure | a second prediction at that pressure, 0.1 % |
| J1 delivery pressure at a flow, run times | worked by hand |
| Heat into the water | enthalpy rise from IAPWS-95, 0.1 % |
| Temperature rise | heat over flow and c_p at the mean temperature, 2 % |
| Boiling point at the wall | the water pressure curve at three stations |
