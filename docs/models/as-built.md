---
facts:
  Gives: The as-built record of fixed hardware from an inspection table, with each measurement set against the design
  features: [C07]
  Known error: The means and spreads come back to rounding on made-up tables
  Not covered: The errors of the instruments. The spread of repeated readings is shown and is not used
  Used in: "[Test day](test-day.md), As-built in Test mode, `bsep asbuilt`"
  Code: "`bsep_sim/data/asbuilt.py`, tests in `tests/test_data_asbuilt.py`"
no_source: "the page describes a file format"
---
# Measurements of the finished part

A finished chamber is never quite the design. The throat sets the flow and the chamber pressure, and the channels set the wall temperature. This page reads an inspection table and puts it into the as-built record that every prediction on [fixed hardware](test-day.md) uses. The frozen design stays as it was.

```bash
bsep asbuilt configs/demo_3kN_40bar.yaml --template to_measure.csv
bsep asbuilt configs/demo_3kN_40bar.yaml --measured to_measure.csv -o my_engine.hardware.yaml
```

The first line writes a table to fill in, with the design values beside it. The second reads it and writes a new hardware file. An existing file is never overwritten.

In the app: Test mode, As-built, Measurements from a file. Check the table, put it into the record and press Record as built.

## The table

A text file with commas, semicolons or tabs, or a sheet of an `.xlsx` workbook. Lines above the headers are skipped, and so is a row without a value.

```text
quantity,x [mm],value,unit,fluid
throat diameter,,25.30,mm,
throat diameter,,25.34,mm,
channel width,-200,2.05,mm,
channel width,0,1.43,mm,
channel width,59,2.41,mm,
fuel CdA,,17.5,mm2,water
```

| Column | Meaning |
|---|---|
| `quantity` | throat diameter, liner wall, channel width, channel height, roughness Ra, fuel CdA or oxidiser CdA |
| | `channel width` is the width round the engine, as in the design file. For a reading square to a channel that runs at an angle write `channel width across`. It is divided by the cosine of the angle |
| `x` | place along the engine from the throat, positive downstream. In mm unless the header names another unit |
| `value`, `unit` | m, cm, mm, um, in or mil. For a CdA m2, cm2, mm2 or in2. A decimal comma is read |
| `fluid` | what a CdA was measured with. Water when it is blank |

Rows of the same quantity at the same place are averaged. The table shows how many there were and the range between the least and the most, which for a throat measured at several angles is how far it is out of round.

## What is checked

| Case | What happens |
|---|---|
| A reading more than 3 times off the design | refused with its row, because a wrong unit is far more likely than such a part |
| One of three or more readings more than 25 % off the others at its place | refused with its row, because a wrong digit is far more likely than such a part. Roughness is left out of this |
| Readings of the same thing that spread by more than 1 % for the throat, 5 % for a CdA, 10 % for a channel or 15 % for the wall | used, and reported as NOT CHECKED with the row to look at |
| A mean more than 25 % off the design | used, and reported as NOT CHECKED |
| One value for a channel whose design varies along the engine | used everywhere, and reported as NOT CHECKED |
| Places that do not reach the ends of the jacket | the end values are held beyond, and it is reported as NOT CHECKED |
| Some rows of a quantity with a place and some without, or a single place | refused |
| A row that names something else | left out, and listed |

The limits of 3 times, 25 % and the spreads are conventions of this code. The record names the file and the first 12 digits of its SHA-256.

## Verification

By hand, a throat of 25.30, 25.34 and 25.26 mm has a mean of 25.30 mm and a range of 0.08 mm. Against a design of 25.21 mm its area is \((25.30/25.21)^2 - 1 = 0.72\) % larger, so the same flow gives a chamber pressure 0.71 % lower. `tests/test_data_asbuilt.py` runs a fire on the design and on the measured part and gets this change.
