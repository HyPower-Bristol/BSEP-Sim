---
stage: cooling
facts:
  Compares: "The [cooling march](../models/regen-cooling.md) with two fires of the BSEP Engine 4"
  Result: Coolant temperature rise over-predicted by 2.2 to 7.1 times, for causes that lie mostly outside the march
  Code: "`tools/e4_regen_case.py`, results in `data/validation/e4_regen_case.csv`"
---
# Engine 4 hot fires against the cooling march

BSEP's Engine 4 fired on LOx and IPA at the AEL stand. This page compares its coolant temperature rise with the [cooling march](../models/regen-cooling.md). The comparison cannot validate the march, for the reasons given at the end. The calculation is `tools/e4_regen_case.py` and the rows are in `data/validation/e4_regen_case.csv`.

## Geometry

The channels were measured from the CAD bodies of the engine assembly, sliced every 2 mm (`tools/extract_e4_cad_channels.py`). The design review table does not agree with the CAD on rib width and channel angle, so the CAD is used.

| Item | CAD, used here | Design review |
|---|---|---|
| Channel count | 48 | 48 |
| Hot wall to channel floor | 0.78 to 0.86 mm | 0.8 mm |
| Channel height | 1.99 to 2.02 mm, with ribs modelled 0.35 mm into the shell | 2.00 mm |
| Channel width around the circumference, chamber, throat, exit | 4.11, 2.10, 3.24 mm | 4.00, 2.00, 3.00 mm |
| Rib width, chamber, throat | 3.97, 1.32 mm | 1.00, 0.90 mm, which does not fit 48 channels on this diameter |
| Channel angle to the generatrix | 34.3° in the cylinder, about 16° at the throat, about 21° in the nozzle (constant lead, 0.634°/mm) | 35° constant |
| Hot-gas diameter, chamber, throat | 119.5, 48.13 mm | 117.8, 48.10 mm |
| Throat radius of curvature | 20.0 mm, quadratic fit, ±6 mm | |

The injector face is at y = 0 and the coolant thermocouple A2 is at y = −90 mm. The hardware has no film cooling. A 10 % fuel film appears in the design review's analysis case only.

## Fires

| Fire | Chamber pressure, bar | O/F | Fuel, kg/s | c* efficiency | Fuel inlet, K | Delivery pressure, bar |
|---|---|---|---|---|---|---|
| 3 | 14.31 | 1.59 | 0.831 | 0.699 | 288.7 | 38.1 |
| 4 | 19.81 | 2.24 | 0.901 | 0.730 | 287.9 | 49.6 |

Fires 1 to 3 ran with 2 % PDMS in the fuel, which left a silica deposit. No new PDMS was added for Fire 4. The deposit is not modelled here.

## Model settings

- The gas side is Bartz with frozen CEA chamber transport and the measured total flow.
- The driving temperature is taken two ways. One is the ideal CEA value. The other multiplies it by the square of the c* efficiency, the design practice of [@huzel1971design], p. 102. The book states that for an efficiency of 0.975, so using it at 0.70 is an extrapolation.
- The coolant is IPA with the Dittus and Boelter correlation in helical channels.

## Results

Coolant temperature rise from the inlet to thermocouple A2.

| Fire | Gas temperature | Predicted, steady | Measured, end of burn | Steady value fitted by the team | Predicted over fitted |
|---|---|---|---|---|---|
| 3 | ideal, 3143 K | 109.8 K | 12.5 K | 15.5 K | 7.1 |
| 3 | corrected, 1537 K | 45.9 K | 12.5 K | 15.5 K | 3.0 |
| 4 | ideal, 3351 K | 122.4 K | 17.3 K | 25.5 K | 4.8 |
| 4 | corrected, 1784 K | 57.1 K | 17.3 K | 25.5 K | 2.2 |

The predicted channel pressure drop is 0.25 to 0.31 bar. The measured 2.0 to 2.3 bar includes the stand line, the fittings and both manifolds, so it is an upper bound and does not contradict the prediction.

Heat stored in the metal does not explain the difference. The liner is 1.37 kg of IN718 and responds in about 0.5 s, against a burn of 8.5 s. Warming the closeout by the observed 15 to 30 K takes a few kW, against 100 to 250 kW that the steady model puts into the coolant ahead of A2.

## Why this does not validate the march

These causes lie outside the model. None has been fitted.

- The injector is a coaxial swirler with the fuel on the outside. The fuel forms the outer sheet of each spray, so unburnt fuel reaches the wall and acts as an unintended film. This agrees with the c* efficiency of 0.70.
- At 14 to 20 bar the gas side is in the laminarising regime described on the [gas-side page](../models/heat-gas-side.md#assumptions-and-valid-range).
- The silica deposit insulates the wall.
- A2 may read low, because its insertion depth is not confirmed.

The comparison shows that a core-flow Bartz prediction is not usable for an injector of this type. It sets no bound for an engine with a better injector.

## References

<!-- references -->
