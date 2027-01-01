---
stage: nozzle
facts:
  Gives: The throat, exit and length against what can be made, and the thrust, area ratio and pressure that would fit
  features: [E12]
  Known error: Agrees with hand values
  Not covered: Wall, flange and jacket thickness
  Used in: "[Nozzle stage](../guide/nozzle.md), Size limits. Config `limits`, `bsep size`"
  Code: "`bsep_sim/engine/size_limits.py`, tests in `tests/test_contour_import.py`"
no_source: "it compares sizes with the user's own limits"
---
# Size limits

A design can be right on paper and too small to bore or too long for the machine. This check compares the throat, the exit and the length with your own limits, and works out what would fit.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Use

```bash
bsep size configs/demo_3kN_40bar.yaml --min-throat 20 --max-exit 55 --max-length 250
```

In the app, open **Nozzle and chamber**, **Chamber and contour**, **Size limits** and enter the limits. They are saved with the design, and a limit that is broken fails the Nozzle stage.

| Limit | In the design file | Example of where it comes from |
|---|---|---|
| Throat diameter, at least | `limits.throat_diameter.min` | the smallest boring bar or reamer owned |
| Exit diameter, at most | `limits.exit_diameter.max` | the bed or the lathe chuck |
| Injector face to exit, at most | `limits.length.max` | build height less the flange |

Values in the file are in metres, or give `unit: mm`, `cm` or `in` beside the value. An unknown entry or unit, or a smallest value where a largest is meant, is refused. No limit is assumed: every number is the user's.

## What would fit

- **Thrust.** At a fixed chamber pressure and area ratio, throat and exit area grow in proportion to thrust. The limits give a range: \(F \, (d_{limit} / d)^2\).
- **Area ratio.** The largest area ratio at this thrust that keeps both the exit diameter and the length inside.
- **Chamber pressure.** The highest pressure at this thrust that keeps the throat large enough.

The last two repeat the engine sizing until the limit is met, so the change of thrust coefficient is included.

## Hand check

Demo engine, 3000 N, 40 bar, area ratio 6: throat 25.211 mm, exit 61.754 mm.

| Quantity | By hand | `bsep size` |
|---|---|---|
| least thrust for a 20 mm throat, 3000 (20 / 25.211)² | 1888 N | 1888 N |
| most thrust for a 55 mm exit, 3000 (55 / 61.754)² | 2380 N | 2380 N |
| largest area ratio for a 55 mm exit, if thrust coefficient were unchanged, (55 / 25.211)² | 4.76 | 4.75 |

The tests size an engine at each answer and find it on the limit.

## Limits

Wall, flange and jacket thickness are outside these numbers. Take them off the machine's limit first.
