---
facts:
  Gives: The channels of a running test beside the prediction, and which of them leaves its band
  features: [T18]
  Known error: The time of a deviation is right within one sample on made-up fires, after a moving mean of 0.1 s
  Not covered: UNVALIDATED on a real stand. No logger of a stand has been followed
  Used in: "Live in Test mode, `bsep live`"
  Code: "`bsep_sim/data/live.py`, tests in `tests/test_data_live.py`"
no_source: "the page describes how a file is followed. The prediction has its own page"
---
# Watch a running test

The logger writes its file while the engine runs. This page follows that file, compares it with the prediction of the planned fire and names each channel that leaves its band.

!!! danger "For watching only"
    It is late by the delay of the logger and by up to a second. It is no part of the safety of a test. Aborts belong to the control system of the stand.

```bash
bsep live now.csv --map map.yaml --engine my_engine.hardware.yaml --pc 40 --of 1.2 --burn 5 --p-amb 1.013 --band 10
bsep live earlier.csv --map map.yaml --play-to now.csv
```

The command ends with 0 when no compared channel left its band, with 3 when one did or another deviation is listed, and with 1 when a channel could not be compared, for example because there was no ignition. A quantity that the map does not name is not compared.

The second line writes an earlier file again at its own pace, to rehearse with two windows. In the app the page is Live in Test mode. It has a made-up fire to rehearse with. The logger has to write into `data/uploads`, and the [channel map](test-data.md) is made beforehand from an earlier file of the same logger.

## What is compared

| Item | How |
|---|---|
| Expected values | [fixed hardware](test-day.md) at the planned chamber pressure and O/F |
| Now | the mean of the last 0.1 s |
| Band | per cent of the expected value, 10 unless you set another. For a temperature, per cent of its predicted rise |
| Ignition | the chamber pressure has made 10 % of the predicted rise |
| Start of the comparison | 0.5 s after the end of the predicted rise. For the jacket outlet temperature, when its predicted warm-up has made 95 % |
| Outside | the mean has left the band for 0.2 s |
| End | the chamber pressure has fallen below half |

The band is an alarm level that you set. It says nothing of the error of the prediction. The times are conventions of this code.

## What is reported

| Case | Reported |
|---|---|
| A channel outside its band | with its start, its end and how far it went. It stays on the list when the channel comes back |
| Chamber pressure above its band | from ignition on, also during the start |
| Both propellants flow for 0.5 s and the chamber pressure does not rise | as such |
| The chamber pressure falls before 90 % of the planned burn | with the time it lasted |
| No row that can be used for 2 s, or no answer from the server for 4 s | No data for every channel |
| The fire runs on for more than 10 %, and at least 0.5 s, past the planned burn | as such, and it stays red until the pressure falls |
| The chamber pressure rises again after a fire | as a new fire. The table is then that of the new one, and the deviations of both stay on the list |
| A channel without numbers, or one that was never compared because the fire was too short | No data, and later Not checked |
| A quantity that the map does not name | left out of the table |

A channel is never called inside without fresh numbers. A line that the logger has not finished is left for the next look. Up to five rows with a wild time ahead are taken out when the time goes on where it was before them.

If the clock of the logger jumps back, the rows after the jump carry on one step after the last time, and the jump is listed with its size. This takes three rows in order. How long the logger really paused at the jump is not known, so times after it can be short by that pause. A time column that starts again more than 50 times is refused.

If another file comes under the same name, it is read from its start and the page says so. A copy with the same first part and more rows goes on where it was. If the file is away for a moment, the page and the command say No data and keep looking.

The silence is counted on a clock that goes on evenly when the time of the computer is set. The time stamp of the file comes from the logger, and its clock can be wrong. It is used only until a row has been seen to arrive.

The map has to name the chamber pressure. A tared channel stays blank until its tare window is over. A sensor that is stuck at one value inside its band is not noticed.

## Verification

An oxidiser flow that falls by 20 % at 4.00 s leaves a band of 10 % when half of the 0.1 s mean is low, at 4.05 s, and is reported at 4.25 s. The test gets 4.055 s, one sample later. A made-up file that arrives in pieces cut at any byte gives the same series as the [reader of finished files](test-data.md). A rehearsal at ten times the pace passes through waiting, starting, steady and ended. Further tests cover what can go wrong during a fire:

- the server stops and the clock of the computer is set back an hour
- rows with a wild time, and a clock of the logger that jumps back
- another file put in place, and a file that is away for a moment
- a second fire in the same file
