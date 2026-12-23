# Held fires: prediction against measurement

Every value measured in a fire that the repository holds, next to what the code predicts for it. The list is made from the comparison files in `data/validation` and drops nothing: a value that the model misses is drawn and listed like one that it meets.

Code: `bsep_sim/validation/fires.py`. In the app: Results, Held fires.

```bash
bsep fires                                    # one line per quantity, the checks, and what is left out
bsep fires --group eta_cstar                  # every row of one quantity
bsep fires --csv fires.csv --png fires.png    # all rows, and the picture
```

## What a row says

| Column | Meaning |
|---|---|
| predicted, measured | in the unit of the source. The measured flows, pressures and O/F go into the prediction, see the note under each plot |
| before | whether the settings of the model were written down before the comparison was run |
| scored | whether the comparison counted the row. The reason stands beside a row that does not count |

**Before the comparison** has three answers. *Fixed before* needs a sentence in the repository that says so, and the export names the file. *After seeing data* is for a model that was chosen on these rows, or a comparison that was added once others were known. *Not recorded* is everything else, which includes all fires of the Bristol engine E4: their pages say that nothing was fitted, and hold no statement of the order.

Each script entered the repository in the same commit as its results, so the history cannot confirm the order. The sentence is the only evidence.

## State of the list

Predicted over measured, of the scored rows, or of all when none is scored.

| Quantity | Rows | Scored | Fixed before | Middle | 10 to 90 % | Within 20 % |
|---|---|---|---|---|---|---|
| Gas-side heat flux, no film | 144 | 80 | 144 | 1.38 | 1.05 to 1.85 | 25 % |
| Throat heat flux, zoned over uniform | 12 | 12 | 12 | 1.07 | 0.77 to 1.79 | 50 % |
| Heat flux with film over without | 70 | 69 | 42 | 0.64 | 0.41 to 0.85 | 22 % |
| c\* efficiency lost to the film | 6 | 0 | 6 | none | | |
| Separation pressure over ambient | 123 | 100 | 100 | 1.02 | 0.96 to 1.16 | 91 % |
| Wall pressure far down the nozzle | 68 | 68 | 68 | 0.35 | 0.33 to 0.46 | 0 % |
| Side load | 4 | 3 | 0 | 0.12 | 0.07 to 0.70 | 33 % |
| Delivered thrust coefficient | 14 | 14 | 14 | 1.00 | 1.00 to 1.01 | 100 % |
| Throat heat flux, clean wall | 8 | 7 | 8 | 1.19 | 1.03 to 1.38 | 71 % |
| Throat heat flux, published soot layer | 8 | 7 | 8 | 0.42 | 0.37 to 0.49 | 0 % |
| Chamber frequency | 7 | 5 | 0 | 1.10 | 1.04 to 1.21 | 80 % |
| Injector CdA, swirl element | 8 | 4 | 0 | 1.02 | 0.98 to 1.07 | 100 % |
| c\* efficiency | 4 | 2 | 0 | 1.38 | 1.36 to 1.40 | 0 % |
| Coolant temperature rise | 2 | 0 | 0 | 2.60 | 2.31 to 2.88 | 0 % |

The 20 % is there for reading. It is no pass mark, and the spread is no uncertainty of a new design. Each quantity has its own page with the discussion.

- The film model, the c\* efficiency model, the published side load screen and the soot layer taken from another chamber fail. The coolant rise of E4 is over-predicted by 2.2 to 3.0 times.
- The heat flux is 38 % high in the middle, on the safe side for a wall.
- The separation criterion was drawn by its author through an earlier list with some of the same engines, so its good agreement is no independent test.
- In two of the six film tests the c\* efficiency rose, so there is no ratio. They stand at the edge of the picture, as do heat fluxes measured at zero or below.

Two outcomes are yes or no: the nozzle runs full at sea level in 9 of 9 fires as predicted, and chugging does not grow in 4 of 4.

## Left out

Heated air and cold flow (JPL TR 32-415, Kenny, Ahn and Lee, Lawrence, the cold Stark nozzle) are no fires. LaBotz test 084 gives neither the wall temperature nor the throat radius, so there is no single prediction. Masters gives one c\* efficiency for all O/F ratios. The Bristol fires of R2S-25 are in the repository as a channel map only. Data of other R2S teams are not public.

## Checks

`bsep fires` repeats one value of a quantity from the number printed in the source and a formula written out in the check. All agree within 0.1 %.

| Value | In the list | By hand | How |
|---|---|---|---|
| Measured throat flux, test 156 | 18.48 MW/m² | 18.48 | 11.30 Btu/(in² s) × 1055.056/0.0254² |
| Predicted throat flux, test 156 | 18.02 MW/m² | 18.02 | h (T0 − 1000 °R) |
| Wall pressure, reading 569 | 4.974 kPa | 4.974 | isentropic expansion to area ratio 100, root by halving |
| Separation pressure, first row | 0.3604 | 0.3604 | wall pressure meets (1.88 M − 1)^−0.64, root by halving |
| Pal, first mode | 2016 Hz | 2016 | a / 2L with L = 11.75 in |
| Thrust coefficient, test 163 without film | 1.4300 | 1.4300 | vacuum impulse × 32.174 / c\* as printed |
| Throat flux, clean wall, O/F 2.8 | 45.06 MW/m² | 45.03 | Bartz 1957 with the gas properties of CEA typed in |
| O/F of E4 fire 4 | 2.237 | 2.237 | from the CdA, density and pressure drop of both sides |

The Aerojet, film, separation, wall pressure, side load, zoned injector, thrust coefficient and calorimeter files were written again with the present code and are unchanged to rounding. The E4 and acoustic files need records that are not in the repository, so they stand as they are.
