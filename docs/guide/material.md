---
stage: material
facts:
  Decides: Alloy of the liner and closeout, and the strength data used for it
  Gives: Hot-wall limit, melting temperature and which properties are held
  Command line: "`liner` in the config, then `bsep run`"
  Theory: "[Cooling march](../models/regen-cooling.md#wall-material-in718), [Chamber wall stress](../models/structures-chamber.md#allowables)"
moved:
  compare-materials: [choosing-a-liner]
  choose-the-liner-and-its-data: [inputs]
---
# Material

This stage assigns a material to the liner. The choice sets how well the wall conducts heat, how hot it may get and how strong it is when it gets there. The closeout and outer shell always take the same material as the liner.

<figure markdown>
![The Material stage with the assigned parts and the library](../img/app/material.webp)
<figcaption>The Material stage with the demo engine. The injector plate is drawn in amber because the model holds no material for it.</figcaption>
</figure>

| Branch | Use it to |
|---|---|
| :app-library: | read what is held for each material, with its curves and sources |
| :app-selection: | assign the liner and choose its strength data |
| :app-compare_materials: | compare the curves, this design in every material, and the best channels for each |

## Compare materials

Two properties pull against each other. Copper alloys conduct heat about 14 times better than nickel alloys at 900 K, so the hot face runs cooler. Nickel alloys keep their strength at temperatures where copper has very little left.

<figure markdown>
![Yield strength against temperature for five liner materials, with the hot-wall limit of each](../img/figures/liner-strength.svg){.diagram}
<figcaption>Yield strength held in the library. Lines end where the data end.</figcaption>
</figure>

### Compare the curves

Open :app-curves:. Tick the materials and choose a property. Each line covers only the temperatures its data cover, and the table below says what is held at your hot-wall temperature and where it comes from.

<figure markdown>
![Conductivity of four materials against temperature, with the source of each](../img/app/material-curves.webp)
<figcaption>Conductivity of four materials. The dashed line is the hot wall of the demo engine, and the two copper alloys have no data there.</figcaption>
</figure>

### Your design in each material

Open :app-each_material:. The software runs your engine with each liner, with the channels, coolant and flows held, and measures the wall against the limit of that material.

<figure markdown>
![Hot wall of the demo engine in eleven materials against the limit of each](../img/app/material-each.webp)
<figcaption>The demo engine in eleven materials. The mark on a bar is the limit of the material, and a grey bar has none.</figcaption>
</figure>

| State | Meaning |
|---|---|
| above the limit | the wall is too hot for this material |
| no limit held | the wall temperature is known, but nothing says how hot this material may get |
| short of fuel pressure | the wall is fine and the jacket takes more pressure than there is |
| stress not checked | no strength data are held |
| limit met, read the notes | inside the limit, with something open that the lines below the table name |

**Use the largest margin** assigns the material with the most room under its limit. That is Haynes 282 for the demo engine, with 116 K. Look at the strength before you take it.

The table below adds the proof and burst margins for the materials that have strength data. Nothing else was changed.

| Liner | Conductivity at 300 K | Peak hot wall | Hot-wall limit | Proof margin | Burst margin | Shell mass |
|---|---:|---:|---:|---:|---:|---:|
| **IN718, Haynes data** | 11 W/(m K) | **1,164 K** | 1,255 K | 4.60 | 2.87 | 1.49 kg |
| Haynes 282 | 10 W/(m K) | 1,139 K | 1,255 K | 2.46 | 2.23 | 1.51 kg |
| Haynes 230 | 9 W/(m K) | 1,162 K | 1,273 K | 0.85 | 1.38 | 1.64 kg |
| GRCop-84 | 286 W/(m K) | 901 K | 973 K | −0.05, fails | −0.09, fails | 1.61 kg |
| CuCrZr, wrought and aged | 319 W/(m K) | 900 K, over the limit | 673 K | 0.40 | 0.02 | 1.62 kg |

A copper liner lowers the hot wall by about 260 K on this engine. The coolant side of the wall stays near 890 K with any material, so copper cannot go lower than that. To cool the wall further, change the [channels](cooling.md).

The proof and burst margins fall with copper because the closeout is copper too. A real engine would use a stronger closeout, which this software cannot describe yet.

### The best channels for each material

The comparison above is unfair to a material that would like other channels. :app-best_channels: runs the [channel optimiser](cooling.md#let-the-optimiser-do-it) again for each one, with the inputs you marked there. It takes minutes per material. Look at the comparison above first, and mark the inputs before you start.

## Choose the liner and its data

Open :app-selection:. **Assigned materials** lists what each part is made of, and the plot below it shows the strength and conductivity that the wall is worked out with.

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Liner | `liner` | IN718, Haynes data | Pick it here, or press **Use** in the library |
| Tensile data | `structures.tensile_condition` | wrought Haynes plate | IN718 only. Other materials use their own entry |
| Modulus data | `structures.modulus_condition` | wrought, Special Metals | IN718 only |
| Expansion data | `structures.expansion_condition` | wrought Haynes | IN718 only |
| As-built Ra | `cooling.ra` | 10 µm | Roughness inside the channels |
| Hot-wall limit | `limits.T_wg_max` | 1,255 K | End of the strength data for this alloy |

The roughness has a large effect on the jacket pressure drop. On the demo engine it is 3.3 bar at 5 µm, 7.4 bar at 10 µm and 12.9 bar at 20 µm. The wall temperature does not change, because the coolant correlation has no roughness term.

!!! note "The hot-wall limit follows the material"
    When you change the liner, the app uses the limit held for the new material. The demo engine with CuCrZr fails, 227 K over 673 K. A limit in the design file still applies if it is stricter, so the demo engine with Haynes 230 stays at 1,255 K. GRCop-42 and the other materials marked **no source** have no limit, and the hot wall reads **not checked**. To give one, add `limits.T_wg_max` with `max` and `material` to the design file. `material` is the alloy that the limit was measured on, for example `GRCop42`.

## The library

:app-library: lists what is held. Each material has a page of its own below it, with all its curves, the temperatures they cover, the state of the metal and the source.

<figure markdown>
![The material library with thermal and structural data, limits and melting temperatures](../img/app/material-library.webp)
<figcaption>Every material in the library. A click on a row opens its page, and **Use** assigns it to the liner.</figcaption>
</figure>

| Mark | Meaning |
|---|---|
| held | The property has a table with a source |
| no data | Nothing is held. The checks that need it do not run, and nothing is filled in from another alloy |
| no source | No hot-wall limit is held, so the app shows none |

GRCop-42, OFHC copper, the printed CuCrZr conditions and AlSi10Mg do not have a complete set of strength data. Some have values at room temperature only. The cooling march runs with them, and the Structure stage reports that it could not assess the wall. AlSi10Mg also has no heat capacity, so the start-up calculation does not run.

Where a property is missing for one condition and taken from another of the same alloy, the run says so in its warnings.

The [nozzle extension](extension.md) has its own list of wall materials.

## How far to trust the data

- Most tables are for wrought material. A printed part can be weaker. For IN718 the [Structure stage](structure.md#allow-for-printed-metal) applies measured ratios for four printed conditions.
- For the nickel alloys the hot-wall limit is the temperature where the strength data end. For GRCop-84 it is the temperature where the source puts the yield strength at 100 MPa. For CuCrZr it is where the stiffness data end. Each one is a limit on what is known, and the real part may fail below it.
- IN718 has no creep or fatigue data above 1,033 K. The app marks this as **Caution** in the results list.
- LOx next to a hot metal is a separate hazard. IN718 rods burned in oxygen gas from 2.8 MPa in published tests. The software makes no check for ignition.

## When a check fails

### The hot wall is over the limit

Look at the [Cooling stage](cooling.md#hot-wall-over-its-limit) first, because the channels and the mixture ratio usually give more than the material does. If you do change the alloy, check the Structure stage again before going on.

### The Structure stage says there is no data

The liner has no strength table. Choose a material marked **held** under Structural, or treat the design as thermally checked only.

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
