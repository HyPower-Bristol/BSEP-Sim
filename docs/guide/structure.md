---
stage: structure
facts:
  Decides: Liner and closeout thickness, maximum jacket pressure and the number of fires to survive
  Gives: Stress and yield margins, proof and burst pressures, buckling margins, creep life and throat growth
  Command line: "`bsep run`, `bsep report`"
  Theory: "[Chamber wall stress and life](../models/structures-chamber.md), [Proof, burst, buckling and creep](../models/structures-survival.md)"
moved:
  set-the-pressure-it-has-to-hold: [choosing-the-maximum-pressure]
  choose-the-thicknesses: [choosing-the-thicknesses]
  see-whether-the-hot-face-yields: [results]
  read-the-bree-diagram: [repeated-fires]
  allow-for-printed-metal: [printed-material]
  look-at-one-section-in-two-dimensions: [a-closer-look-at-one-section]
  ask-how-many-fires-it-lasts: [creep-over-many-fires]
  keep-fuel-from-being-trapped: [trapped-liquid]
---
# Structure

This stage checks whether the cooled wall survives. It covers the stress while firing, the pressure tests before it, and what happens when hot fuel is trapped after it. Every number is UNVALIDATED for a printed IN718 chamber, because no test of one is held.

<figure markdown>
![The 3-D page of the Structure stage with the liner and the ribs coloured by stress](../img/app/structure.webp)
<figcaption>The 3-D page of this stage with the demo engine, cut open and coloured by stress. The outer wall is hidden, so the ribs can be seen. The stress is highest at the throat.</figcaption>
</figure>

| Branch | Use it to |
|---|---|
| :app-loads: | set the pressure the jacket has to hold, and see what acts on the wall in each case |
| :app-wall_stress: | see whether the hot face yields, what repeated fires do, and what the printed metal changes |
| :app-wall_fe: | look at one section in two dimensions, and choose the liner thickness |
| :app-fires_life: | ask how many fires the wall lasts |
| :app-pressure_parts: | plan the proof test, and check buckling, creep, throat growth, trapped fuel and the flange bolts |
| :app-model3d: | turn the engine with its stress on it |

## What loads the wall

<figure markdown>
![Section through the liner, two channels and the closeout with the loads on each part](../img/diagrams/wall-loads.svg){.diagram}
<figcaption>The parts of the cooled wall and what each one carries.</figcaption>
</figure>

Two kinds of load act together. They fail the wall in different ways, so they have separate checks.

| Load | Where it comes from | What limits it |
|---|---|---|
| Pressure | the coolant pushes on the liner, the ribs and the closeout | proof, burst and buckling margins |
| Heat | the hot face wants to expand and the cold closeout stops it | yield factor, shakedown and life |

The stress from heat is by far the larger one. At the throat of the demo engine the pressure in the wall gives 47 MPa, while the cold outer wall holds the hot liner back with 1,544 MPa.

## Set the pressure it has to hold

Open :app-loads: and set **MEOP**, the maximum expected operating pressure. With the fuel valves shut the jacket sees the full delivery pressure, so use that when the feed system can apply it.

| MEOP | Proof test | Design burst | Proof margin | Burst margin |
|---:|---:|---:|---:|---:|
| **60 bar(g)** | **90 bar(g)** | **150 bar(g)** | **4.60** | **2.87** |
| 71 bar(g), from the delivery pressure | 106 bar(g) | 177 bar(g) | 3.73 | 2.27 |
| 80 bar(g) | 120 bar(g) | 200 bar(g) | 3.20 | 1.90 |
| 100 bar(g) | 150 bar(g) | 250 bar(g) | 2.36 | 1.32 |

A margin of 0 means the part just meets its limit. MEOP does not include pressure surges. **Start and stop** on the [Feed stage](feed.md) gives the highest line pressure. Add the surge to MEOP yourself.

The table on the page lists the load cases. Each one has its own pressure and wall temperature.

| Case | Jacket | Chamber | Wall | Used for |
|---|---|---|---|---|
| Start-up | MEOP | empty | cold | buckling |
| Steady firing | the pressure of the cooling run | 40 bar and less | hot | stress, creep and life |
| Shutdown | MEOP | empty | hot | buckling |
| Proof test | 1.5 × MEOP | empty | cold | first yield |
| Burst | 2.5 × MEOP | empty | hot | breaking |

## See whether the hot face yields

Open :app-wall_stress:. The yield factor is the yield strength at the wall temperature divided by the elastic stress. Below 1 the hot face yields on every fire.

<figure markdown>
![Hot-face stress against yield strength along the engine, and the ratio of the two](../img/app/structure-stress.webp)
<figcaption>Stress and yield strength at the hot face. The dip in the dashed line is the metal losing strength at the throat.</figcaption>
</figure>

A yield factor below 1 is normal for a cooled chamber. The elastic stress at the throat of the demo engine is above 2,000 MPa, which no metal carries. The face yields a small amount instead, and life is decided by how much it yields each time.

:app-hot_face: also splits the stress at the worst station into its parts. :app-utilisation: is the same comparison turned over, stress divided by strength. It is 1.24 at the least loaded station of the demo engine and 10.4 at the throat, so the whole hot face yields.

## Read the Bree diagram

A wall that yields once may settle, or it may yield at every start and stop. :app-bree: has a dot for each station and shows which of these happens.

| Region | What the wall does |
|---|---|
| Elastic | never yields |
| Shakedown | yields in the first fires, then settles |
| Plastic cycling | yields back and forth at each fire, and cracks in the end |
| Ratcheting | grows a little at each fire |

The diagram leaves out the restraint by the cold outer wall, which is the largest part of the stress. It therefore shows only 13 of the 120 stations of the demo engine outside the elastic region, although all of them yield. Read the **Melan ratio** on :app-wall_stress: as well, which includes the restraint. Above 1 the hot face yields again when it cools. The demo engine has 1.58. The [stress page](../models/structures-chamber.md#repeated-yielding) explains both.

## Allow for printed metal

Open :app-printed: and press **Compare every condition**. It runs the pressure checks five times and takes about 30 s. The strength is scaled by ratios measured on printed test bars.

| Condition | Proof margin | Burst margin |
|---|---:|---:|
| Wrought table | 4.60 | 2.87 |
| Printed, hot isostatically pressed and heat treated | 4.60 | 2.87 |
| Printed, solution treated and aged | 4.60 | 2.87 |
| Printed, solution treated only | 1.76 | 1.53 |
| Printed, as built | 2.09 | 1.73 |

A printed condition is never credited with more strength than the wrought table, which is why two rows equal the first. Printed bars stretched less before breaking, by up to 67 %, and this table does not show that.

Click a row to use it. It changes the pressure checks only. The hot-face stress has its own input, **Tensile data**.

## Look at one section in two dimensions

The cooling run treats the liner as one-dimensional. :app-wall_fe: solves half a channel in two dimensions, where the metal over a rib is further from the coolant than the metal over a channel.

<figure markdown>
![Temperature and stress in a section of the wall from the finite-element cell](../img/app/structure-fe.webp)
<figcaption>Wall FE solves conduction and stress in the section at the hottest station.</figcaption>
</figure>

| Station of the demo engine | Peak, two dimensions | Cooling run | Difference |
|---|---:|---:|---:|
| Injector end | 1,047 K | 899 K | 149 K |
| Throat | 1,190 K | 1,163 K | 27 K |
| Exit | 1,025 K | 994 K | 30 K |

At the hottest station the peak is 28 K above the cooling run. Allow for that when the wall is close to its limit. The injector end shows more, because its ribs are three times as wide as those at the throat. A jacket with wide ribs can therefore be hottest somewhere else than the cooling run says.

## Choose the thicknesses

| Change | Peak hot wall | Yield factor | Melan ratio | Proof margin | Creep life used | Shell mass |
|---|---:|---:|---:|---:|---:|---:|
| **Demo engine** | **1,164 K** | **0.10** | **1.58** | **4.60** | **0.3 %** | **1.49 kg** |
| Liner 1.0 mm | 1,206 K | 0.06 | 1.71 | 4.57 | 0.9 % | 1.58 kg |
| Liner 1.2 mm | 1,245 K | 0.04 | 1.84 | 4.54 | 1.1 % | 1.66 kg |
| Closeout 0.8 mm | 1,164 K | 0.11 | 1.41 | 2.02 | 0.3 % | 1.20 kg |
| Closeout 2.0 mm | 1,164 K | 0.09 | 1.66 | 6.41 | 0.3 % | 1.71 kg |
| Closeout 3.0 mm | 1,164 K | 0.09 | 1.77 | 9.96 | 0.3 % | 2.14 kg |

A thicker liner makes the hot face hotter and weaker. The pressure margins barely move, because the closeout sets them. A thicker closeout helps in proof and burst but holds the liner back harder when it expands. At a liner of 1.5 mm the wall passes 1,255 K, and the checks stop because no strength data are held above that.

:app-liner_window: repeats the liner part of this table for your own design. **Run the thickness window** fills it.

## Ask how many fires it lasts

Open :app-fires_life: and enter **Fires required**. The page lists what can end the life of the wall.

| Limit | Demo engine |
|---|---|
| Fatigue of the hot face | NOT CHECKED. It needs a reduction of area, which the Haynes tensile table does not have |
| Creep | 870 fires of 5 s, from rupture tests that stop below the stress of this wall |
| Three fires with plastic strain | NOT CHECKED. It calls a study that is not part of the public release |

The demo engine therefore has no life that can be relied on. To get a fatigue life choose another set under **Tensile data**, and check that it belongs to the metal you use. The theory of the third check is in [repeated-fire plastic analysis](../verification/cyclic-fea.md).

| Fires | Burn time | Creep life used |
|---:|---:|---:|
| **3** | **5 s** | **0.3 %** |
| 10 | 5 s | 1.1 % |
| 3 | 20 s | 1.4 % |
| 10 | 20 s | 4.6 % |
| 100 | 5 s | 11.5 % |

This assumes the hot face stays at its yield stress for the whole fire, which is the worst case. The rupture tests behind it stop at 1,173 K.

## Plan the proof test

Open :app-proof:. It gives the pressure for the test and the margin of every part of the wall. The demo engine has a proof pressure of 90 bar(g). Its outer wall would begin to yield at 504 bar(g), and it has the smallest margin in both tests. A margin of 0 means the part just meets its limit.

<figure markdown>
![Share of the strength that each part of the wall uses in the proof test and in the burst case](../img/app/structure-margins.webp)
<figcaption>How much of its strength each part uses on the demo engine. 100 % is at the limit.</figcaption>
</figure>

:app-buckling: looks at the opposite load, the coolant pressing the liner inwards while the chamber is empty. The smallest margin of the demo engine is 10, at shutdown, when the liner is still hot. The row **Liner alone** is negative for most cooled chambers. It means that the liner needs the ribs and the outer wall, so inspect that joint on the printed part.

## See how much the throat opens

:app-throat_growth: gives the opening of the hot throat. On the demo engine the area grows by 0.8 % if the cold outer wall holds the liner, and by 3.0 % if it does not. The chamber pressure falls by 0.8 % or 2.9 %. Compare that with your pressure reading before you blame the injector.

## Keep fuel from being trapped

Fuel shut into the jacket after cut-off is heated by the hot metal and cannot expand. :app-trapped: shows how little heating it takes. On the demo engine 0.6 K brings it from the running pressure to MEOP, and 3.6 K to the proof pressure. The hot wall could heat it by up to 261 K. Leave the jacket outlet open, or fit a relief valve.

## Check the flange bolts and the injector plate

:app-joints: needs your sizes, because the design does not hold them. Enter the seal diameter, the bolts and their strength for the joint, and the clamped radius and the thickness for the plate. Both are checked at MEOP. [Flange and injector plate](../models/structures-survival.md#flange-and-injector-plate) lists the equations.

## Turn the engine with its stress on it

:app-model3d: draws the liner and the ribs in 3-D, coloured by stress. The outer wall is hidden at the start, because it would cover them. Drag to turn, scroll to zoom, and choose another colour or another part under the picture. The stress is that of the wall screen, wrapped round the engine. It is not a 3-D stress calculation.

## Read the summary

<figure markdown>
![The branches of the Structure stage with the value and the state of each](../img/app/structure-checks.webp)
<figcaption>The first table of the stage has every branch with its value and its state. Click a row to open it.</figcaption>
</figure>

| Check | What it means |
|---|---|
| Yield factor, hot face | Below 1 the hot face yields on every fire |
| Melan ratio, hot face | Above 1 it yields again when it cools, so each start and stop damages it |
| Shakedown ratio | Above 1 the average strain in the liner also cycles past yield |
| Life | Fires to failure from fatigue |
| Proof and burst margin | Smallest margin of any part of the wall |
| Buckling margin | Reserve against the liner folding inwards |
| Creep life used | Share of the time to rupture used by all the fires |
| Throat growth | How much the hot throat opens |

## Inputs

These are the inputs of the whole stage. Each branch shows the ones it uses.

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Fires required | `structures.required_cycles` | not set | Turns the life result into a pass or fail |
| Yield factor required | `structures.required_sf_yield` | not set | |
| MEOP, gauge | `structures.meop_g` | 60 bar | Highest pressure the jacket can see. Blank uses the fuel delivery pressure |
| Proof factor | `structures.proof_factor` | 1.5 | From NASA JSC 65828 |
| Burst factor | `structures.burst_factor` | 2.5 | Same source |
| Printed condition | `structures.printed` | wrought table | Scales the strength to a printed condition |
| Fires, creep screen | `structures.n_fires` | 3 | |
| Burn time | `structures.burn_time` | 5 s | Time at full temperature in each fire |
| Outer wall (closeout) thickness | `structures.closeout_thickness` | 1.5 mm | Leave it out and the hot-face check is too optimistic |
| Start wall T | `structures.T_start` | 293 K | |

The liner thickness is set on the [Cooling stage](cooling.md).

## When a check fails

### Yield factor or Melan ratio

Both follow the wall temperature. Lower it on the [Cooling stage](cooling.md#hot-wall-over-its-limit). A thinner liner helps, down to the limit of 0.8 mm that can be printed.

### Proof or burst margin below 0

Thicken the closeout, or lower MEOP with a relief valve that is set below the delivery pressure.

### Trapped fuel passes MEOP

The jacket is safe while its outlet is open. [Keep fuel from being trapped](#keep-fuel-from-being-trapped) has the remedy.

## Command line

```bash
bsep run configs/demo_3kN_40bar.yaml        # the checks are in summary.json and flags.txt
bsep report configs/demo_3kN_40bar.yaml     # with charts and tables
```

```yaml
structures:
  meop_g: 6.0e6                  # Pa gauge
  closeout_thickness: 1.5e-3
  n_fires: 3
  burn_time: 5.0
  printed: wrought
```

The printed conditions are `lpbf_HIP_HT_Sufiiarov2022`, `lpbf_STDA_Li2024`, `lpbf_ST_Li2024` and `lpbf_AB_Li2024`, in the order of the table above.
