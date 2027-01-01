---
stage: structure
facts:
  Decides: Liner and closeout thickness, maximum jacket pressure and the number of fires to survive
  Gives: Stress and yield margins, proof and burst pressures, buckling margins, creep life and throat growth
  Command line: "`bsep run`, `bsep report`"
  Theory: "[Chamber wall stress and life](../models/structures-chamber.md), [Proof, burst, buckling and creep](../models/structures-survival.md)"
---
# Structure

This stage checks whether the cooled wall survives. It covers the stress while firing, the pressure tests before it, and what happens when hot fuel is trapped after it. Every number is UNVALIDATED for a printed IN718 chamber, because no test of one is held.

<figure markdown>
![The Structure stage with the wall coloured by von Mises stress and the list of its branches](../img/app/structure.webp)
<figcaption>The Structure stage with the demo engine. The amber marks are checks to read. The hot face yields in the first fire and then stays elastic.</figcaption>
</figure>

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

## The pages of this stage

Each branch of the model tree has its own inputs, picture and main action.

| Branch | What it shows | Main action |
|---|---|---|
| Loads | the pressures and test factors | runs every check |
| Wall stress: Hot-face stress, Utilisation, Bree diagram, Printed condition | stress against yield along the engine | |
| Wall FE: Wall cell, 3-D sector, Liner thickness window | a section of the wall in 2-D and 3-D, and which liner thicknesses work | solves it |
| Fires and life: Three fires, Life | what limits the life, and what three fires do to the wall | runs the life checks |
| Pressure parts and joints | **All checks** in one list, then a page for each: proof and burst, load split, buckling, creep, throat growth, trapped liquid, joint and face plate | runs the pressure checks |
| 3-D model | the stress wrapped round the engine | saves the picture |
| Bolted joints | bolts, seals and preload of the joints in the design file | runs the joint checks |
| Flaw in the wall | the largest crack that survives the fires | runs the flaw check |
| Print distortion | how far the part warps in printing | runs the estimate, about 40 s |

## Inputs

| Input | Config field | Demo engine | Notes |
|---|---|---|---|
| Fires required | `structures.required_cycles` | not set | Turns the life result into a pass or fail. The larger of this and the fires of the creep screen counts |
| Yield factor required | `structures.required_sf_yield` | not set | |
| MEOP, gauge | `structures.meop_g` | 72 bar | Highest pressure the jacket can see. Blank uses the fuel delivery pressure |
| Relief valve opens at, gauge | `structures.relief_g` | not set | Only needed when MEOP is below the supply pressure |
| Proof factor | `structures.proof_factor` | 1.5 | From NASA JSC 65828 |
| Burst factor | `structures.burst_factor` | 2.5 | Same source |
| Printed condition | `structures.printed` | wrought table | Scales the strength to a printed condition |
| Fires, creep screen | `structures.n_fires` | not set | The creep check shows 3 fires until you give a number, and reads NOT CHECKED |
| Burn time | `structures.burn_time` | not set | Time at full temperature in each fire. 5 s is shown until you give it |
| Outer wall (closeout) thickness | `structures.closeout_thickness` | 1.5 mm | Leave it out and the hot-face check is too optimistic |
| Start wall T | `structures.T_start` | 293 K | |

The liner thickness is set on the [Cooling stage](cooling.md).

### Choosing the maximum pressure

MEOP is the maximum expected operating pressure. With the fuel valves shut the jacket sees the full delivery pressure, so use that when the feed system can apply it.

| MEOP | Proof test | Design burst | Proof margin | Burst margin |
|---:|---:|---:|---:|---:|
| 60 bar(g), below the supply | 90 bar(g) | 150 bar(g) | 4.59 | 2.91 |
| 71 bar(g), left blank | 106 bar(g) | 177 bar(g) | 3.73 | 2.30 |
| **72 bar(g)** | **108 bar(g)** | **180 bar(g)** | **3.66** | **2.26** |
| 80 bar(g) | 120 bar(g) | 200 bar(g) | 3.20 | 1.93 |
| 100 bar(g) | 150 bar(g) | 250 bar(g) | 2.36 | 1.35 |

The demo engine uses 72 bar(g), the full supply pressure of 72 bar. The supply is stated as an absolute pressure, so this value also holds where the air outside is thin. The part has strength to spare for it, and no relief valve has to be relied on.

When MEOP is below the supply pressure, the check **Maximum expected pressure covers the supply** reads **NOT CHECKED**, because a closed valve puts the whole supply on the jacket. The margins are then for the lower pressure only.

- Raise MEOP to the supply pressure. The proof test pressure rises with it.
- Or fit a relief valve that opens below MEOP and above the pressure in firing, and enter its opening pressure. The check then says by how much the valve opens below MEOP. It still reads NOT CHECKED, since the valve has to pass the full flow of the supply and its size is not worked out here.

A margin of 0 means the part just meets its limit. MEOP does not include pressure surges. **Start and stop** on the [Feed stage](feed.md) gives the highest line pressure. Add the surge to MEOP yourself.

### Choosing the thicknesses

| Change | Peak hot wall, section | Yield factor | Melan ratio | Proof margin | Creep life used | Shell mass |
|---|---:|---:|---:|---:|---:|---:|
| **Demo engine** | **1,005 K** | **0.45** | **0.90** | **3.66** | **4.3 %** | **1.49 kg** |
| Liner 1.0 mm | 1,035 K | 0.40 | 0.95 | 3.64 | 5.9 % | 1.58 kg |
| Liner 1.2 mm | 1,063 K | 0.33 | 1.03 | 3.61 | 5.8 % | 1.67 kg |
| Closeout 0.8 mm | 1,006 K | 0.50 | 0.81 | 1.51 | 4.3 % | 1.20 kg |
| Closeout 2.0 mm | 1,005 K | 0.43 | 0.94 | 5.17 | 4.3 % | 1.71 kg |
| Closeout 3.0 mm | 1,005 K | 0.40 | 1.00 | 8.13 | 4.3 % | 2.15 kg |

A thicker liner makes the hot face hotter and weaker. The pressure margins barely move, because the closeout sets them. A thicker closeout helps in proof and burst but holds the liner back harder when it expands. Both changes can cost the shakedown check. It fails at a liner of 1.2 mm, and only just at a closeout of 3.0 mm, where the Melan ratio rounds to 1.00. All checks on this stage use the hottest point of the [wall section](../models/heat-wall-section.md#which-checks-use-the-hotter-wall).

**Liner thickness window** on the stage repeats the liner part of this table for your own design.

## Results

<figure markdown>
![The list of all checks with the yield factor, shakedown, proof, burst, buckling, creep, throat growth and trapped liquid](../img/app/structure-checks.webp)
<figcaption>Every check on one page, under Pressure parts and joints, All checks.</figcaption>
</figure>

| Check | What it means |
|---|---|
| Yield factor, hot face | Yield strength at the wall temperature divided by the elastic stress. Below 1 the hot face yields when it is first fired |
| Melan ratio, hot face | Above 1 the hot face yields again when it cools, so it is damaged by each start and stop |
| Shakedown ratio | Above 1 the average strain in the liner also cycles past yield |
| Life | Fires to failure from fatigue. It needs a reduction of area, which the Haynes tensile table does not have |
| Proof and burst margin | Smallest margin of any part of the wall. The hoop load in the closeout sets it here |
| Buckling margin | Reserve against the liner folding inwards |
| Creep life used | Share of the time to rupture used by all the fires |
| Throat growth | How much the hot throat opens, and what that does to chamber pressure and thrust |

A yield factor below 1 is normal for a cooled chamber. The elastic stress at the throat of the demo engine is about 1,750 MPa, more than twice the yield strength of the metal there. The face yields a small amount instead. The Melan ratio then says whether it yields again on later fires. Below 1, as on the demo engine, it stays elastic from fire to fire.

<figure markdown>
![Hot-face stress against yield strength along the engine, and the ratio of the two](../img/app/structure-stress.webp)
<figcaption>Stress and yield strength at the hot face. The dip in the dashed line is the metal losing strength at the throat.</figcaption>
</figure>

### Repeated fires

The **Bree diagram** shows for every station whether the wall stays elastic, settles after the first fires, yields back and forth, or grows with each fire. **Life against requirement** gives the number of fires to failure along the engine and compares it with **Fires required**. The [stress page](../models/structures-chamber.md) explains both.

### A closer look at one section

<figure markdown>
![Temperature and stress in a section of the wall from the finite-element cell](../img/app/structure-fe.webp)
<figcaption>Wall FE solves conduction and stress in the section at the hottest station.</figcaption>
</figure>

The cooling march treats the liner as one-dimensional. **Wall FE** solves the same section in two dimensions and finds a peak of 1,005 K on the demo engine, against 981 K from the march. The tree shows the two-dimensional value at **Steady result**, because the limit is judged on it. The metal over a rib is further from the coolant than the metal over a channel. The checks above already count that difference. The second picture switches between von Mises, hoop and axial stress and stress over yield. The third shows the mesh at the ringed channel corner. Tick **Shape under load** to see how the section moves, drawn larger than it is, with the cold shape dashed. The picture above them is the whole wall cut through the middle of a rib, with this section ringed. Behind the cut is the hot face, with the highest value across the channel at each place. About 40 stations are solved in 25 s and marked along the bottom, with straight lines in between. The colours follow **Spectrum** and **Bands** above the engine picture. Grey marks a place hotter than the strength data, which is NOT CHECKED.

A channel with a roof or rounded corners is drawn and solved with that shape. **Channel** switches to the plain rectangle, and the table gives the peaks of both. The printed shape is UNVALIDATED. On the demo engine with a corner radius of 0.3 mm the section is about 16 K hotter than the rectangle, because less metal touches the coolant. The hot-wall limit does not judge that shape: it reads NOT CHECKED where the wall comes close, and the note beside it says so.

<figure markdown>
![Three channel pitches of the wall in 3-D, coloured by von Mises stress, hot face on top](../img/app/structure-sector.webp)
<figcaption>The 3-D sector of the demo engine at its hottest station.</figcaption>
</figure>

**3-D sector** solves one channel pitch with its helix, at the hottest station or at a place you give. Drag the picture to turn it and choose the colour above it. The channels beside the solved one are copies of it. It peaks at 1,018 K on the demo engine. The two cut ends are solved and left out, because the stress there comes from the cut. The page compares it with the section and judges the peak against the hot-wall limit. A finer mesh takes about twice as long and moves the hot-face stress by less than 1 %. The stress is elastic, so a value above yield only measures the strain. The [model page](../models/structures-sector3d.md) has the checks and the limits.

**Check the mesh** under **Wall FE** and under **3-D sector** solves each on three meshes and says whether the result settles. On the demo engine the peak temperature and the highest stress of the wall cell settle. The cell still reads unclear, because no error band can be given for its stress at the channel centre, which the three meshes put within 1 MPa. The 3-D sector also reads unclear. Its peak temperature still falls by about 1 K from mesh to mesh, and its highest von Mises moves by 4 MPa in 1,640 without a pattern that gives an error band. Read the peak temperature to about 5 K and the hot-face stress to about 1 %. The check judges the mesh only.

### Printed material

**Printed IN718 condition** scales the strength by ratios measured on printed test bars.

| Condition | Proof margin | Burst margin |
|---|---:|---:|
| Wrought table | 3.66 | 2.26 |
| Printed, hot isostatically pressed and heat treated | 3.66 | 2.26 |
| Printed, solution treated and aged | 3.66 | 2.26 |
| Printed, solution treated only | 1.30 | 1.13 |
| Printed, as built | 1.57 | 1.29 |

A printed condition is never credited with more strength than the wrought table, which is why two rows equal the first. Printed bars stretched less before breaking, by up to 67 %, and this table does not show that. The shakedown check changes too. It fails for the solution treated only and as built conditions, and reads NOT CHECKED for solution treated and aged.

### Creep over many fires

| Fires | Burn time | Creep life used |
|---:|---:|---:|
| **3** | **5 s** | **4.3 %** |
| 10 | 5 s | 14 % |
| 3 | 20 s | 17 % |
| 10 | 20 s | 57 % |
| 100 | 5 s | 143 %, over the limit |

These are the values of the app, which uses the rupture tests of the alloy itself. It assumes that the hot face stays at its yield stress for the whole fire, which is the worst case. The first row reads NOT CHECKED because the design gives no number of fires and no burn time. In every row the largest value is 2 mm upstream of the throat, where the wall is at its hottest, 1,005 K. Life scatters by a factor of 12 between tests, so the check already fails when the value comes within that factor of 100 %. The other four rows all fail.

`bsep run` prints both. `surv_creep_fraction_hotface` in the summary uses a general curve for the alloy at one station. That curve assesses no damage below 1,033 K, so it gives 0 % for the first row. The line under the summary gives the value that the app and the creep check judge, with the verdict of the check.

## When a check fails

### Yield factor or Melan ratio

Both follow the wall temperature. Lower it on the [Cooling stage](cooling.md#hot-wall-over-its-limit). A thinner liner helps, down to the limit of 0.8 mm that can be printed.

### Proof or burst margin below 0

Thicken the closeout, or lower MEOP with a relief valve that is set below the delivery pressure.

### The liner alone would buckle

The card notes that the liner cannot stand the coolant pressure without its ribs. This is true of most cooled chambers. It means that the joint between ribs and closeout has to hold, so inspect it on the printed part.

### Trapped liquid

Fuel shut into the jacket after cut-off is heated by the hot metal and cannot expand. On the demo engine a rise of 1.5 K takes it from the running pressure to MEOP. Leave the jacket outlet open, or fit a relief valve.

### Three-fire check

The page **Three fires** takes a section of the wall through three starts, burns and stops with plastic strain, at the throat and at the hottest station. It gives a verdict on limit load, creep, fatigue, ratcheting and melting. A run takes 2 to 3 minutes. The liner has to be IN718 and the coolant IPA in a single pass, and the page says which of these is missing. The demo engine survives. It uses about 1 % of its fatigue life and 5 % of its ductility.

The result is unvalidated. The start and stop are assumed shapes unless you give a table. The method is in [repeated-fire plastic analysis](../verification/cyclic-fea.md#three-fire-check).

## Command line

```bash
bsep run configs/demo_3kN_40bar.yaml        # the checks are in summary.json and flags.txt, exit code 0: none fails
bsep report configs/demo_3kN_40bar.yaml     # with charts and tables, exit code 3: the coolant also boils after shutdown
```

```yaml
structures:
  meop_g: 7.2e6                  # Pa gauge
  closeout_thickness: 1.5e-3
  n_fires: 3
  burn_time: 5.0
  printed: wrought
```

The printed conditions are `lpbf_HIP_HT_Sufiiarov2022`, `lpbf_STDA_Li2024`, `lpbf_ST_Li2024` and `lpbf_AB_Li2024`, in the order of the table above.
