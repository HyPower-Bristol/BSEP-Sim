# Start your own engine

The [design walkthrough](walkthrough.md) uses an engine that is almost finished. This page starts from nothing. You give five numbers, the app finds a first set of cooling channels, and you check what it did not check. The order of the steps works for other engines too.

| At a glance | |
|---|---|
| Time | about 45 minutes |
| You need | the software [installed](../install.md), and the walkthrough done once |
| Engine | 2 kN at 30 bar on LOx and IPA, made up for this page |
| You will have | a design file, and a list of what is still open |

The numbers are the ones the software gives for these inputs. No engine like this has been built, so all of them are UNVALIDATED.

## 1. Create it

Choose :app-new_engine:. Give the name `my_engine`, LOx and IPA, a thrust of 2,000 N, a chamber pressure of 30 bar and a mixture ratio of 1.2. Leave the cooling jacket on and press **Create**.

The app scales the example engine with the same propellants, and tries whether its cooling holds. Here it does not, and neither does any of six other channel sizes. The window stays open and says so.

<figure markdown>
![The New engine window saying that no jacket holds at a mixture ratio of 1.20 and offering 1.08](../img/app/new-engine.webp){width=500}
<figcaption>The coolest wall at a mixture ratio of 1.2 is over the limit. The app has entered 1.08.</figcaption>
</figure>

A lower mixture ratio makes the gas cooler and leaves more fuel to cool with. Press **Create** again to take 1.08. The engine has 40 straight channels, and its hot wall is at 1,174 K, below the limit of 1,255 K.

This is what the window does for each propellant pair at 2 kN and 30 bar, with the mixture ratio that it offers first.

| Propellants | Offered first | Cooling holds | Entered instead | Hot wall then |
|---|---:|---|---:|---:|
| LOx and IPA | 1.5 | no | 1.05 | 1,140 K |
| LOx and methane | 3.0 | no | 2.10 | 1,176 K |
| LOx and RP-1 | 2.3 | no | 1.38 | 1,188 K |
| Nitrous oxide and ethanol | 3.0 | yes | | 1,181 K |
| Nitrous oxide and IPA | 3.5 | no | 3.15 | 1,189 K |

## 2. Keep the coolant from boiling

The window looks at the wall temperature and the fuel pressure. It does not look at boiling, so do that first. IPA can boil at any pressure below 47.6 bar, its critical pressure. The jacket ends at the injector, which needs 6 bar more than the chamber, so the fuel leaves the jacket at 36 bar.

Open :app-charts:. The **Burnout margin** is the heat flux that boiling coolant can carry, over the heat flux it gets. Its lowest value is 0.79. Below 1 the coolant dries out on the wall, and the wall can burn through. No mark in the tree says this.

A higher pressure in the jacket prevents it. The engine has 31.8 bar of fuel pressure to spare, so there is room for an orifice between the jacket and the injector. On :app-feed: set **Fuel orifice Δp** to 14 bar. The fuel now leaves the jacket at 50 bar, above the critical pressure, and the burnout margin no longer applies. The wall stays at 1,174 K.

!!! note "Your feed system decides this step"
    New engine assumes that the stand delivers 75 bar. Enter your own **Fuel delivery** and **LOx delivery** on :app-feed: before you use the spare pressure. If you have less, the coolant boils. Then lower the heat flux until the burnout margin stays well above 1. A lower mixture ratio is the strongest way.

## 3. Cool the throat better

The wall is hottest at the throat. Coolant takes up more heat when it moves faster. Channels that wind round the engine are longer and narrower, so the same fuel moves faster in them. Open :app-channels: and change three things.

| Input | From | To |
|---|---:|---:|
| Channels | 40 | 32 |
| Width, throat | 1.0 mm | 1.2 mm |
| Helix | 0° | 30° |

The width has to grow with the angle. A channel at 30° to the axis is narrower across, so 1.2 mm round the engine becomes 1.04 mm. About 1.0 mm is the smallest that powder can be cleaned out of after printing. Fewer channels keep the ribs between them thick enough.

The wall falls to 1,161 K, and the jacket takes 8.8 bar more pressure. That is a high price for 14 K. It is worth paying here only because the pressure is there. Every bar that you need elsewhere is a reason to stay with straight channels.

<figure markdown>
![Wall temperature along the engine after step 3, below its limit](../img/app/own-engine-cooling.webp)
<figcaption>The wall after step 3. The peak is at the throat, 94 K below the limit.</figcaption>
</figure>

| After | Hot wall, peak | Burnout margin | Spare fuel pressure |
|---|---:|---:|---:|
| Step 1, as created | 1,174 K | 0.79 | 31.8 bar |
| Step 2, orifice of 14 bar | 1,174 K | no boiling | 17.9 bar |
| Step 3, spiral channels | 1,161 K | no boiling | 9.1 bar |

The one-dimensional wall temperature reads 28 K low on the demo engine and 80 K low on one of the examples, so do not spend the 94 K on performance. [Cooling](cooling.md#hot-wall-over-its-limit) has more ways to lower the wall, each with its cost.

## 4. Give it strength data and print limits

:app-structure: has a red cross. The strength data that New engine picks end at 1,089 K, below the wall temperature, so the stage has no result.

<figure markdown>
![The Wall stress page without a result, with the button that takes other strength data](../img/app/own-engine-structure.webp)
<figcaption>5.2 before the change. The button beside the name takes data that reach higher.</figcaption>
</figure>

1. Open :app-wall_stress: and press **Use the Haynes tables, to 1,173 K**. The hot face yields in every fire, which is [normal for a cooled chamber](structure.md#see-whether-the-hot-face-yields). These data hold no ductility, so its life in fires is not worked out. The button is there only while the wall is below 1,173 K.
2. Open :app-printability: and press **Set the usual print limits**. Without them :app-make: reads NOT CHECKED. All of them are met. The channels and the liner are right at their limits.

## 5. Match the nozzle to the air outside

The gas leaves at 0.54 bar, well below the air outside, so the nozzle is too large for sea level.

1. Open :app-losses: and set **Boundary-layer loss** and **Reaction-rate loss** to **Included**. The delivered specific impulse is 208.4 s.
2. Open :app-expansion: and set the area ratio from 7 to 5. The gas now leaves at 0.86 bar, and the delivered specific impulse rises to 212.4 s. The wall gets 9 K hotter, 1,170 K.

## 6. Save it and repair the shutdown

Use :app-save:. The window offers the name `my_engine_copy`. Change it to `my_engine`, so that the commands below find the file `designs/my_engine.yaml`.

Two things can only be changed in the file. Open it in a text editor. Both lines are already there with other values.

```yaml
injector:
  rbar_in_fuel: 1.1
transient:
  t_after: 30.0
```

| Line | Why |
|---|---|
| `rbar_in_fuel` | as created, the fuel inlets cut 0.17 mm into the LOx post. This [moves them clear](injector.md#the-fuel-inlets-cut-into-the-lox-post) |
| `t_after` | the calculation goes on for 30 s after the fire. The hot metal can take longer than the usual 6 s to boil the coolant |

Check the file, then build the report.

```bash
bsep check designs/my_engine.yaml
bsep report designs/my_engine.yaml
```

The report has one FAIL. The coolant boils 0.1 s after the fire ends, because the fuel stops while the wall is hot. Compare some shutdowns.

```bash
bsep shutdown designs/my_engine.yaml --lag 0 1 2 3 --hold 1.013 20
```

| Fuel kept flowing for | Outlet open to the air | Outlet held at 20 bar |
|---:|---|---|
| 0 s | boils at 4.1 s | boils at 5.3 s |
| 1 s | boils at 6.0 s | no boiling |
| 2 s | boils at 8.8 s | no boiling |
| 3 s | no boiling | no boiling |

The fire ends at 4 s. Three seconds of fuel are enough here without holding any pressure. Change `fuel_lag` in the `transient` block to 3.0 and build the report again. The FAIL is gone.

## 7. What is still open

The report has no FAIL left. The design is a first draft, and these points need an answer before anyone makes it.

| Open point | What to do |
|---|---|
| The hot wall is at 1,170 K, 85 K below the limit | run the [2-D wall section](../models/heat-wall-section.md) and look for more margin |
| The coolant formula is outside its range at 21 of 120 stations | the hottest point is not one of them. [Cooling](cooling.md) explains the range |
| The hot face yields in every fire, and its life is not known | see [Structure](structure.md) |
| The wall is hotter than the held conductivity data, which end at 993 K | the last value is used above that. No better data are held |
| The strength is that of wrought metal | choose the **Printed condition** on :app-structure: |
| Chug depends on a combustion delay that nobody has measured | see [Injector](injector.md#chug-gain-sum-above-1) |
| c\* efficiency of 0.94, delivery pressures and line losses are assumptions | replace them with your own values |

Go on with [Predict a test](walkthrough-test.md), or work through the [stages](index.md) one by one.
