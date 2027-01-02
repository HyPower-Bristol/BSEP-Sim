---
stage: material
facts:
  Decides: Alloy of the liner and closeout, and the strength data used for it
  Gives: Hot-wall limit, melting temperature and which properties are held
  Command line: "`liner` in the config, then `bsep run`"
  Theory: "[Cooling march](../models/regen-cooling.md#wall-material-in718), [Chamber wall stress](../models/structures-chamber.md#allowables)"
---
# Material

This stage assigns a material to the liner. The choice sets how well the wall conducts heat, how hot it may get and how strong it is when it gets there. The closeout and outer shell always take the same material as the liner.

<figure markdown>
![The Material stage with the assigned parts and the library](../img/app/material.webp)
<figcaption>The Material stage with the demo engine. The injector plate is drawn in amber because the model holds no material for it.</figcaption>
</figure>

## Choosing a liner

Two properties pull against each other. Copper alloys conduct heat about 14 times better than nickel alloys at 900 K, so the hot face runs cooler. Nickel alloys keep their strength at temperatures where copper has very little left.

<figure markdown>
![Yield strength against temperature for five liner materials, with the hot-wall limit of each](../img/figures/liner-strength.svg){.diagram}
<figcaption>Yield strength held in the library. Lines end where the data end.</figcaption>
</figure>

The demo engine was run with each material that has strength data. Nothing else was changed.

| Liner | Conductivity at 300 K | Peak hot wall | Hot-wall limit | Proof margin | Burst margin | Shell mass |
|---|---:|---:|---:|---:|---:|---:|
| **IN718, Haynes data** | 11 W/(m K) | **981 K** | 1,255 K | 3.66 | 2.26 | 1.49 kg |
| Haynes 282 | 10 W/(m K) | 966 K | 1,255 K | 1.88 | 1.72 | 1.52 kg |
| Haynes 230 | 9 W/(m K) | 986 K | 1,273 K | 0.54 | 1.01 | 1.64 kg |
| GRCop-84 | 286 W/(m K) | 718 K | 973 K | −0.21, fails | −0.21, fails | 1.61 kg |
| CuCrZr, wrought and aged | 319 W/(m K) | 718 K, over the limit | 673 K | 0.17 | −0.11, fails | 1.63 kg |

A copper liner lowers the hot wall by about 260 K on this engine. The coolant side of the wall stays near 710 K with any material, so copper cannot go lower than that. To cool the wall further, change the [channels](cooling.md).

Only IN718 passes the [shakedown check](structure.md#results) on this design. With each of the other four the hot face yields in every fire.

The proof and burst margins fall with copper because the closeout is copper too. A real engine would use a stronger closeout, which this software cannot describe yet.

## Inputs

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Liner | `liner` | IN718, Haynes data | Pick it here or press **Use** in the library |
| Tensile data | `structures.tensile_condition` | wrought Haynes plate | IN718 only. Other materials use their own entry |
| Modulus data | `structures.modulus_condition` | wrought, Special Metals | IN718 only |
| Expansion data | `structures.expansion_condition` | wrought Haynes | IN718 only |
| As-built Ra | `cooling.ra` | 10 µm | Roughness inside the channels |
| Hot-wall limit | `limits.T_wg_max` | 1,255 K | End of the strength data for this alloy |

The roughness has a large effect on the jacket pressure drop. On the demo engine it is 4.6 bar at 5 µm, 10.2 bar at 10 µm and 18.0 bar at 20 µm. The wall temperature does not change, because the coolant correlation has no roughness term.

!!! note "The hot-wall limit follows the material"
    When you change the liner, the app uses the limit held for the new material. The demo engine with CuCrZr fails, 45 K over 673 K. A limit in the design file still applies if it is stricter, so the demo engine with Haynes 230 stays at 1,255 K. GRCop-42 and the other materials whose limit reads **none** have no limit, and the hot wall reads **not checked**. To give one, add `limits.T_wg_max` with `max` and `material` to the design file. `material` is the alloy that the limit was measured on, for example `GRCop42`.

### The pages of this stage

Each branch of the model tree has its own inputs, picture and main action.

| Branch | What it shows | Main action |
|---|---|---|
| Library | every held material, with a filter by name, alloy and strength data. Each has a page with its property curves, the span the data cover and their source | uses the material |
| Selection and condition | the strength and conductivity the wall is worked with, against its temperature | compares materials |
| Compare: Property curves | one property of any materials on one plot | saves the curves |
| Compare: This design in each | hot wall, margins, yield factor and life with the channels held | takes the material with the largest margin |
| Compare: Best channels for each | the channels optimised again for each material, against its own limit | optimises for each material |

## The library

<figure markdown>
![The material library with thermal and structural data, limits and melting temperatures](../img/app/material-library.webp)
<figcaption>Every material in the library. Select a liner to see its page, then press <b>Use</b> to assign it. Red text names what is missing.</figcaption>
</figure>

| Mark | Meaning |
|---|---|
| a number | The property is held, with a source. The value is for the temperature in **Values at** |
| a dash, and red text under the name | Nothing is held. The checks that need it do not run, and nothing is filled in from another alloy |
| none, in the Limit column | No source gives a hot-wall limit |

GRCop-42, OFHC copper, the printed CuCrZr conditions and AlSi10Mg do not have a complete set of strength data. Some have values at room temperature only. The cooling march runs with them, and the Structure stage reports that it could not assess the wall. AlSi10Mg also has no heat capacity, so the start-up calculation does not run.

Where a property is missing for one condition and taken from another of the same alloy, the run says so in its warnings.

The [nozzle extension](extension.md) has its own list of wall materials.

## How far to trust the data

- Most tables are for wrought material. A printed part can be weaker. For IN718 the [Structure stage](structure.md#printed-material) applies measured ratios for four printed conditions.
- For the nickel alloys the hot-wall limit is the temperature where the strength data end. For GRCop-84 it is the temperature where the source puts the yield strength at 100 MPa. For CuCrZr it is where the stiffness data end. Each one is a limit on what is known, and the real part may fail below it.
- IN718 has no creep or fatigue data above 1,033 K. The app marks this as **Caution** in the results list.
- LOx next to a hot metal is a separate hazard. IN718 rods burned in oxygen gas from 2.8 MPa in published tests. The software makes no check for ignition.

## When a check fails

### The hot wall is over the limit

Look at the [Cooling stage](cooling.md#hot-wall-over-its-limit) first, because the channels and the mixture ratio usually give more than the material does. If you do change the alloy, check the Structure stage again before going on.

### The Structure stage says there is no data

The liner has no strength table. Tick **with strength data** in the library and choose one of those, or treat the design as thermally checked only.

## Command line

```bash
bsep run my_engine.yaml          # after changing `liner`
```

```yaml
liner: IN718_wrought_Haynes            # a name from the library, with underscores
structures:
  tensile_condition: wrought_Haynes_plate
  modulus_condition: wrought_SM_T4
  expansion_condition: wrought_Haynes
```
