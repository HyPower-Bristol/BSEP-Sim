---
facts:
  Gives: The time of what a camera saw on the clock of the test record, with an error
  features: [R12]
  Known error: Bounded by one frame at each event that ties the clip. The error is printed with each marker
  Not covered: Light and chamber pressure need not start or stop at the same moment. That difference is not in the errors
  Used in: "Test data in Test mode, `bsep clip`"
  Code: "`bsep_sim/data/camera.py`, tests in `tests/test_data_camera.py`"
no_source: "the page describes how a clip is timed, and its checks use made-up clips"
---
# Camera clip on the clock of the test record

A thermal camera or a phone has its own clock. This page ties its clip to the test record by events that both show, and turns what the camera sees into event markers with a stated error.

Code in `bsep_sim`: `data/camera.py`, `data/camera_cli.py`. In the app: the last card of T9 Test data. The clip stays in the browser and only its header goes to the program on your computer.

```bash
bsep clip fire.mp4                                                 # frames, their times, gaps
bsep clip fire.mp4 fire.csv --map map.yaml --p-amb 1.002 --pair 1.33:Ignition --pair 6.34:Shutdown \
          --mark "2.97:hot spot" --write-map with_camera.yaml
bsep clip slow.mov fire.csv --map map.yaml --p-amb 1.002 --slow 8 --pair 4.1:Ignition
```

`--pair` takes the clip time of the first frame that shows an event, and the event's time in the record or the start of its name. `--mark` takes the same for something only the camera sees.

## Frame times

They are read from the header of an MP4, MOV or AVI file. Uneven frames keep their own times. Gaps between frames are listed: a thermal camera stops for a moment when its shutter sets the zero again. An AVI file holds one rate for all frames, so a dropped frame cannot be seen in it.

The time of day that a camera writes into its file is shown and not used. It is often off by seconds.

<a id="fit"></a>
## Tying the clip to the record

\[ t_\text{record} = a + b\, t_\text{clip} \]

An event happened between the first frame that shows it and the frame before. The middle is used, and half the gap is its error.

| Events | What they fix |
|---|---|
| 1 | \(a\). The speed \(b\) is taken as 1, or as 1/n for a clip that plays n times slower than life. NOT CHECKED |
| 2 | \(a\) and \(b\), with nothing left to show whether they belong together. NOT CHECKED |
| 3 or more | \(a\) and \(b\) by least squares, weighted with the gaps. An event further off the line than half its gap is named |

The error of a converted time is the largest that the gaps allow, each with its share. It grows outside the events, so one near the start and one near the end are best. Events too close together to fix the speed are refused.

**Light and pressure.** The ignition of the record is the moment when the chamber pressure has made 10 % of its rise. The camera sees light, which can come earlier or later. That difference is not in the error, and the result says so. A valve or a lamp that both show is better.

**Find the flash** looks for the first frame whose brightness has made 10 % of its rise, first at 60 places along the clip and then frame by frame. The light has to stay on for longer than a sixtieth of the clip. Check the frame before you use it. A thermal camera that sets its own range can change brightness without a change in the scene.

Markers from a clip are named `Camera: ...`. A clip is never tied to one of them.

## Verification

`tests/test_data_camera.py`:

| Check | Agreement |
|---|---|
| Frame times of a clip written byte by byte, with a gap and with frames stored in another order | exact |
| Frame times against `ffprobe`: even and uneven frames, reordered frames, MOV, AVI | to the last digit it prints |
| Offset, speed and error for one, two and three events | by hand |
| 800 made-up clips with uneven frames, three speeds, any offset | no converted time is off by more than its stated error |
| A clip with a flash at frame 41, in the browser | frame 41 |

Not checked: no clip of a real fire is held. The temperature that a thermal camera shows is not used.
