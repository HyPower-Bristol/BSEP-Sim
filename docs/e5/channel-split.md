# Channel roofs and the split

Status 2026-12-17. The channel shape E5 will be printed with. Tools: `tools/e5_channel_split.py`, `bsep_sim/heat/regen.py` (`roof_angles`). Data: `data/e5/e5_channel_split.csv`.

## Answer

- **Channel roofs are 45° from horizontal, printed nozzle up.** Ethan's limit is 35°, but 45° is the flattest angle tests show printing well in this alloy ([evidence](printability.md)). The one exception is the round nose of the split, a small spot at 38°.
- **One split per channel instead of two.** Nine channels at the nozzle exit and the throat, each dividing once, 24 mm upstream of the throat, into 18 at the injector.
- **No hot spot at the split.** In 3-D it peaks at about 1140 K with the silica layer. The throat is at 1225 K on the same kind of model.
- **Cost:** 0.7 bar of pressure. Peak wall temperature and Isp do not change.

## What was wrong

A channel at 65° to the engine axis lies 25° from horizontal in the print, so its upper side wall is a roof. The old design gave that roof one gable shape for the whole engine. It was right on the straight chamber and wrong on the cones, where the wall itself leans.

| Where | Wall slope | Old roof, shallowest face | New roof |
|---|---|---|---|
| Straight chamber, throat | 0° | 45° | 45° |
| Cone into the throat | 30° | **22°** | 45° |
| Just after the throat | 22° | **27°** | 45° |
| Bell, 26 mm after the throat | 15° | **32°** | 45° |

A test on the same alloy printed plain roofs at 22.5° and got channels 18 % undersize ([source](printable-channels.md#what-printing-does-to-the-channel)).

The new roof changes shape along the engine so that both faces stay at 45° or more. On the 30° cone an ordinary straight wall is already at 38°. Set with `roof_overhang_deg` and `build` in the config.

| | Old | New |
|---|---|---|
| Shallowest roof | 22° | 45° |
| Thinnest metal between channels | 0.74 mm | 0.95 mm |
| Wall at the throat, with layer | 1204 K | 1203 K |
| Wall at the injector face, same heat load | 1240 K at 40° roofs | 1244 K |

## Why the second split went

Printed nozzle up, two channels that join on the way up are easy: the wall between them just stops. A channel that divides on the way up needs a new wall to start in mid-air. The old split near the nozzle exit was that kind.

It was not needed. Without it the metal between channels near the exit is up to 5.3 mm wide, but little heat arrives there.

| 2-D wall, hottest point, with layer | With the second split | Without |
|---|---|---|
| 27 mm after the throat | 1041 K | 1071 K |
| 40 mm | 979 K | 1028 K |
| Exit | 944 K | 1009 K |
| Throat, for comparison | 1225 K | 1225 K |

It costs 0.5 bar.

## The split that stays

![Split shape and temperature](img/channel_split.png)

The upper channel runs straight on. The lower one moves down by one channel spacing over 10 mm, so no roof has to widen upward. The dividing wall starts 3.1 mm along, with a round nose 0.5 mm thick, where the opening is 2.3 mm.

| Check | Result |
|---|---|
| Shallowest down-facing surface | 38° (nose), 45° or more (roofs) |
| Widest opening over the liner | 2.3 mm, against 1.5 mm in a plain channel |
| Liner bending there, 15 bar across it (hand calc, clamped strip) | 6 MPa |
| Hottest wall, 3-D, with layer | 1139 to 1149 K on three grids |
| Hottest wall, 3-D, 2.3 times less heat and no layer | 857 K |
| Pressure loss, hand calc, upper bound | 0.16 bar |

**Check of the 3-D model:** for a plain straight channel it gives 1113 K; the separate 2-D model is within 10 K of it.

**If the heat there is higher.** The CFD reads about 30 % more heat at this spot than JPL's measurements. It is known to over-read in the cone, so the design uses the measurements. On the CFD value the split would peak at 1234 to 1245 K, still inside the limit.

## Three fires with the new channels

2-D repeated-fire check, silica layer, measured start (`data/e5/e5_three_fires_design_channels.csv`). All failure modes pass at all four places.

| Place | Peak wall | Ductility used after three fires |
|---|---|---|
| Throat | 1293 K | 0.36 to 0.42 |
| Just before the split, 23 mm upstream, wide metal between channels | 1117 K | 0.15 |
| Unsplit exit end, 27 mm downstream | 1063 K | 0.04 |
| Injector end | 1237 K | 0.37 to 0.39 |

A clear pass is below 0.5. This slice is flat along the engine, so it does not include the shape of the split itself.

## Not done

- No stress run on the split. It is about 80 K cooler than the throat and lightly loaded, but the nose is a place where strain can gather.
- The coolant's heat transfer at the split is scaled from flow speed, without a flow simulation.
- Nobody has printed it. A printed sample, flow tested and cut open, is still the proof.
- The 3-D temperature is on the 24 mm upstream position only, with plain 90° channel corners.
