---
stage: injector
facts:
  Decides: Number of elements, injector pressure drop, LOx post wall and spray angle
  Gives: Element sizes, spray angles, positions on the face, pressure needed upstream, chug screen and acoustic frequencies
  Command line: "`bsep injector`, `bsep coldflow`, `bsep orifice`"
  Theory: "[Element types](../models/injector-types.md), [Swirl elements](../models/injector-swirl.md), [Coaxial sheets](../models/injector-coax-swirl.md), [Face layout](../models/injector-layout.md), [Combustion stability](../models/stability.md)"
---
# Injector

This stage sizes the elements that spray the propellants into the chamber. The default is a coaxial swirl element with LOx in the centre and fuel around it. You can choose [another type](#other-types-of-element). Use the result as the starting size for a water flow test.

<figure markdown>
![The Injector stage with the element table and its inputs](../img/app/injector.webp)
<figcaption>The Injector stage with the demo engine. The amber mark comes from the chug screen.</figcaption>
</figure>

## The pages of this stage

| Branch | What it shows |
|---|---|
| Elements, Element count | the type and size of the elements, and a table over their number |
| Spray and jets, Sheets and recess | films, cone angles, jets, and where the two sheets meet |
| Face layout | the elements on the face, with every clearance |
| Gas at the wall, c\* efficiency | the mixture beside the wall, and the efficiency you entered beside published values |
| Stability: Chug, High frequency | the two stability screens and the chamber modes |
| Boiling at the injector, Face plate, Plate and dome stress | propellant that flashes, and the heat and pressure on the plate |
| Cold flow: Prediction, From a test | what water should give, and what your test gave |
| Orifice calculator | one plain hole, for any fluid |

## How the element works

<figure markdown>
![Section along one element and across the fuel inlets, with the LOx post, films, air core and spray sheets labelled](../img/diagrams/injector-element.svg){.diagram}
<figcaption>One element of the demo engine, drawn to scale. The cones are those of the free-surface formula, which are wider than a visible spray.</figcaption>
</figure>

Each propellant enters through small holes that meet the wall at a tangent, so it spins. It runs along the wall as a thin film around a core of gas, and leaves as a hollow cone. The two cones meet and mix outside the element.

The LOx post is the tube between the two propellants. Its wall is an input. The fuel passage must be wide enough for its own core of gas to clear the post.

## Inputs

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Elements | `injector.n_elements` | 6 | More elements give smaller holes and thinner films |
| Fuel injector Δp / p<sub>c</sub> | `feed.dp_inj_over_pc_fuel` | 0.2 | Injector pressure drop divided by chamber pressure |
| LOx injector Δp / p<sub>c</sub> | `feed.dp_inj_over_pc_ox` | 0.2 | |
| LOx post wall | `injector.t_post` | 0.5 mm | No published value is held for this. Set it from what you can make |
| LOx cone angle | `injector.cone_ox_deg` | 120.7° | Full angle from the free-surface formula |
| LOx inlets | `injector.n_inlets_ox` | 2 | Tangential holes per element |
| Fuel inlets | `injector.n_inlets_fuel` | 3 | |
| LOx inlet radius ratio | `injector.rbar_in_ox` | 1 | Radius at which the holes enter, over the nozzle radius |
| Fuel inlet radius ratio | `injector.rbar_in_fuel` | 1.1 | At 1 the fuel inlets [cut into the LOx post](#the-fuel-inlets-cut-into-the-lox-post) |

### Choosing the pressure drop

The pressure drop is the main choice on this stage. A higher drop makes the engine less likely to chug and costs feed pressure bar for bar.

| Δp/p<sub>c</sub>, both sides | Chug gain sum | Spare fuel pressure | Spare LOx pressure |
|---|---:|---:|---:|
| 0.10 | 5.15 | 16.2 bar | 28.0 bar |
| 0.15 | 3.43 | 14.3 bar | 26.0 bar |
| **0.20** | **2.57** | **12.3 bar** | **24.0 bar** |
| 0.30 | 1.72 | 8.3 bar | 20.0 bar |
| 0.50 | 1.03 | 0.3 bar | 12.0 bar |

These are for the demo engine. The hot-wall temperature does not change.

### Choosing the number of elements

| Elements | LOx nozzle radius | LOx inlet radius | Fuel nozzle radius | Fuel inlet radius | LOx film |
|---:|---:|---:|---:|---:|---:|
| 4 | 2.85 mm | 1.08 mm | 4.06 mm | 0.98 mm | 0.63 mm |
| **6** | **2.32 mm** | **0.88 mm** | **3.41 mm** | **0.80 mm** | **0.51 mm** |
| 8 | 2.01 mm | 0.76 mm | 3.03 mm | 0.69 mm | 0.44 mm |
| 12 | 1.64 mm | 0.62 mm | 2.57 mm | 0.56 mm | 0.36 mm |

Thinner films break into smaller drops. Smaller holes are harder to make and easier to block. The software has no usable model of how much the c\* efficiency gains, because its [efficiency model failed](../models/injector-cstar-model.md) against a fired engine. **Element count** on this stage makes the same table for your own design.

## Results

<figure markdown>
![The element table with the list of types, and a section through one element](../img/app/injector-elements.webp)
<figcaption>Element sizes and a section to scale. The films and the effect of the errors seen on real elements are under <b>Spray and jets</b>.</figcaption>
</figure>

| Result | What to look for |
|---|---|
| Nozzle R, inlet r | the dimensions to draw. These are sized with friction, so the element meets the pressure drop you asked for |
| C<sub>d</sub> | discharge coefficient of the whole element, to compare with a water test |
| Film | thickness of the liquid leaving the element |
| Outer air core minus the LOx post | clearance between the post and the inside of the fuel film. It must be positive |
| Fuel and LOx pressure | pressure needed just upstream of the injector |

**Fuel T** is the temperature at which the coolant leaves the jacket. The demo engine injects IPA at 368 K, where its density is 718 kg/m³. Water tests at room temperature do not cover that state.

### How far to trust the sizes

The discharge coefficient was too high for every element tested with water. The error was 6 to 27 %. A real element then passes less flow than the drawing says, or needs more pressure for the same flow.

**Held cold-flow residual** on the spray card applies those errors to your design. With the largest one the demo engine needs 12.9 bar across the injector in place of 8.0 bar, and spare fuel pressure falls from 12.3 to 7.3 bar.

The cone angle in the table comes from the free-surface formula. It over-predicted the visible cone by 18 to 36°. The exit-angle formula came within 7.2° and was chosen after those data had been seen. The table of elements has both: **Cone at exit** is the one drawn, **Free surface** the one of the formula. [Swirl elements](../models/injector-swirl.md) gives both.

### Where the two sheets meet

If the LOx post ends before the face, the sheets can meet inside the element. **Sheets and recess** compares the recess with the distance at which they meet. A recess number below 1 means outside, above 1 inside.

<figure markdown>
![The sheets card with the recess number, cone angles and the effect of machining errors](../img/app/injector-sheets.webp)
<figcaption>Sheets and recess for the demo engine.</figcaption>
</figure>

The same card shows how much the flow changes when a dimension is off by 0.01 mm. The inlet holes matter most.

### Fit the elements on the face

<figure markdown>
![Positions of six elements on the injector face with the clearances](../img/app/injector-face.webp)
<figcaption>Face layout for the demo engine. Every check passes. The fuel air core clears the LOx post by only 0.07 mm.</figcaption>
</figure>

**Face layout** places the elements and measures the metal between them, to the chamber wall, and to the igniter and seals if you give them. A layout that cannot be built says which input to change. The [layout page](../models/injector-layout.md) lists every check. The inlets are made long enough to leave the smallest web round each swirl chamber.

An injector that cannot be built fails the Injector stage and the design report. The demo engine did with a fuel inlet radius ratio of 1, as [shown below](#the-fuel-inlets-cut-into-the-lox-post).

### Will the face plate hold?

The full feed pressure acts on the plate and the dome in a leak test, or when the flame goes out with the valves open. **Plate and dome stress** compares the stress at proof and burst pressure with the strength, and gives the thickness needed. Add the part first. Its start values are a place to begin, so put in your own. A part without a temperature or a material reads **NOT CHECKED**. See [Face plate and dome](../models/injector-plate.md).

### Gas at the wall

If the outer elements get more fuel, the gas beside the wall is colder. **Gas at the wall** estimates how much the wall gains. On the demo engine, 1.2 times the fuel in the outer five elements lowers the peak from 981 to 948 K. The estimate has been far off in one published test, so do not count on it. See [Gas at the wall](../models/injector-wall-mixture.md).

### Is the efficiency realistic?

**c\* efficiency** puts the value you entered on the Combustion stage beside published values for the same type of element. [This page](../models/injector-cstar-link.md) lists them.

### Other types of element

The type list offers impinging jets, a showerhead, shear and single swirl coaxial elements, two swirlers side by side and a pintle. Each one is sized, drawn and checked on the face in the same way. None has been compared with a test, so cold-flow one element before you make the injector. [Element types](../models/injector-types.md) helps you choose.

### Use an injector you already have

A measured discharge coefficient, cone angle or dimensions go under `injector.external` in the design file. The page **Cold flow: From a test** can also put a measured C<sub>d</sub> into the design. The engine then uses those in place of the sized ones. See [Finished injectors](../models/injector-geometry.md).

### Size plain holes

The **Orifice calculator** works for any liquid or gas and does not depend on the open design. Use it for a trim orifice, a purge hole or a film-cooling ring. The [orifice page](../models/injector-orifice.md) gives the formulas and their limits.

### Test it with water first

<figure markdown>
![Predicted water flow through each circuit against pressure drop](../img/app/injector-cold.webp)
<figcaption>Predicted water flow through each circuit, after a press on Run the cold flow. Compare it with the stand before the first fire.</figcaption>
</figure>

Flow each circuit separately and record the flow at several pressures. **Cold flow: From a test** on this stage, or `bsep coldflow`, turns the readings into a CdA. It takes off the zero reading and the loss in the line, and can put the result into the design. [Reduce a cold-flow test](../models/injector-cold-flow.md) shows how.

## Stability

<figure markdown>
![The chug screen with the gain sum against pressure drop](../img/app/injector-chug.webp)
<figcaption>The chug screen. The frequencies of the chamber are in the card **Chamber modes** of the same page.</figcaption>
</figure>

**Chug** is a slow oscillation in which chamber pressure and propellant flow drive each other. The gain sum measures how strongly they are coupled. Below 1 the engine is stable for any delay between injection and burning. Above 1 the answer depends on that delay, which is not known for LOx and IPA.

**Chamber modes** are the frequencies at which the gas can ring. Both stability pages list the same ones. Compare them with a pressure recording. The predictions were 3 to 27 % above the peaks measured in published test chambers. The **High-frequency screen** says which modes the combustion could drive, and what a cavity or baffle would change. It is a way to rank designs, and only a test shows that an engine is stable. See [High-frequency stability](../models/stability-high-frequency.md).

## When a check fails

### Chug gain sum above 1

This is a warning about something the software cannot settle, because the delay is not known.

- Raise Δp/p<sub>c</sub>, on the LOx side first. The LOx side contributes 2.54 of the 2.57 on the demo engine.
- If the feed system cannot give more pressure, plan the first fire with a fast pressure sensor and an abort on low-frequency oscillation.

### The fuel core is inside the LOx post

The stage reports that the outer air core lies inside the scaled LOx post. The fuel then has no room for its own core of gas. These changes were made one at a time to the demo engine.

| Change | Clearance |
|---|---:|
| None | 0.07 mm |
| LOx post wall 0.3 mm | 0.04 mm |
| LOx post wall 0.8 mm | 0.11 mm |
| LOx inlet radius ratio 0.7 | −0.08 mm, reported, and the fuel inlets cut into the post |
| LOx inlet radius ratio 1.3 | 0.14 mm |
| Fuel inlet radius ratio 0.7 | 0.35 mm |
| Fuel inlet radius ratio 1.3 | −0.01 mm, reported |

Raise the LOx inlet radius ratio or lower the fuel one to gain clearance.

### The fuel inlets cut into the LOx post

The holes that feed the fuel swirler have to pass outside the LOx post. With a fuel inlet radius ratio of 1 they do not on the demo engine, and the layout is marked as one that cannot be built. A larger fuel inlet radius ratio moves them out, at the cost of clearance for the fuel core.

| Fuel inlet radius ratio | Inlets to post | Fuel core to post |
|---:|---:|---:|
| 1 | −0.13 mm, fails | 0.11 mm |
| 1.05 | 0.00 mm | 0.09 mm |
| **1.1** | **0.13 mm** | **0.07 mm** |
| 1.2 | 0.39 mm | 0.03 mm |

The demo engine uses 1.1, which leaves a little of both. The pressure drop, the flow and the predicted water flow stay the same. The 0.07 mm is thin for a printed part, whose errors can be larger, so measure the parts and flow one element with water before you rely on it. A thicker post wall gives more room on both. At 0.8 mm and a ratio of 1.1 the inlets clear the post by 0.21 mm and the fuel core by 0.11 mm.

### Not enough feed pressure

Lower Δp/p<sub>c</sub>, or lower the losses upstream. On the fuel side the [cooling jacket](cooling.md#no-spare-fuel-pressure) is usually the largest one.

## Command line

```bash
bsep injector configs/demo_3kN_40bar.yaml                        # sizes, residuals and chug screen
bsep injector configs/demo_3kN_40bar.yaml --elements 4 6 8       # compare element counts
bsep orifice --fluid water --T 293.15 --p-up 40 --p-down 30 --mdot 0.5 --n 24 --l-over-d 5
```

```yaml
injector:
  n_elements: 6
  t_post: 0.5e-3               # LOx post wall, m
  cone_ox_deg: 120.7           # full angle, free-surface formula
  n_inlets_ox: 2
  n_inlets_fuel: 3
feed:
  dp_inj_over_pc_fuel: 0.2     # injector pressure drop / chamber pressure
  dp_inj_over_pc_ox: 0.2
```
