# Start your own engine

The [design walkthrough](walkthrough.md) uses an engine that is almost finished. This page starts from nothing. You give five numbers, the first design overheats, and you change it step by step until its wall is inside the limit. The order of the steps works for other engines too.

| At a glance | |
|---|---|
| Time | about 45 minutes |
| You need | the software [installed](../install.md), and the walkthrough done once |
| Engine | 2 kN at 30 bar on LOx and IPA, made up for this page |
| You will have | a design file, and a list of what is still open |

The numbers are the ones the software gives for these inputs. No engine like this has been built, so all of them are UNVALIDATED.

## 1. Create it

Choose :app-new_engine:. Give the name `my_engine`, LOx and IPA, a thrust of 2,000 N, a chamber pressure of 30 bar and a mixture ratio of 1.2. Leave the cooling jacket on.

<figure markdown>
![The New engine window with the five answers](../img/app/new-engine.webp){width=500}
<figcaption>New engine. The mixture ratio starts at 1.5. A cooled LOx and IPA engine needs a lower one.</figcaption>
</figure>

The software takes the example engine with the same propellants and scales it. Nobody has designed the cooling for your thrust yet, so expect it to fail. This table shows what the window gives for each propellant pair at 2 kN and 30 bar, with the mixture ratio it offers.

| Propellants | Mixture ratio | Hot wall, peak | Limit |
|---|---:|---:|---:|
| LOx and IPA | 1.5 | 1,805 K | 1,255 K |
| LOx and methane | 3.0 | 1,322 K | 1,255 K |
| LOx and RP-1 | 2.3 | 1,680 K | 1,255 K |
| Nitrous oxide and ethanol | 3.0 | 1,154 K | 1,255 K |
| Nitrous oxide and IPA | 3.5 | 1,192 K | 1,255 K |

With a mixture ratio of 1.2 the engine here starts at 1,524 K. :app-cooling: and :app-structure: have a red cross.

## 2. Keep the coolant from boiling

Look at the pressure before the temperature. IPA can boil at any pressure below 47.6 bar, its critical pressure. The jacket ends at the injector, which needs 6 bar more than the chamber, so the fuel leaves the jacket at 36 bar.

Open :app-charts:. The **Burnout margin** is the heat flux that boiling coolant can carry, over the heat flux it gets. Its lowest value is 0.53. Below 1 the coolant dries out on the wall, and the wall can burn through.

A higher pressure in the jacket prevents it. The engine has 38.6 bar of fuel pressure to spare, so there is room for an orifice between the jacket and the injector. On :app-feed: set **Fuel orifice Δp** to 14 bar. The fuel now leaves the jacket at 50 bar, above the critical pressure, and the burnout margin no longer applies. The wall stays at about 1,525 K.

!!! note "Your feed system decides this step"
    New engine assumes that the stand delivers 75 bar. Enter your own **Fuel delivery** and **LOx delivery** on :app-feed: before you use the spare pressure. If you have less, the coolant boils. Then lower the heat flux until the burnout margin stays well above 1. The mixture ratio of step 4 is the strongest way.

## 3. Cool the throat

The wall is hottest at the throat. Coolant takes up more heat when it moves faster, and it moves faster in narrow channels. Open :app-channels: and change three things.

| Input | From | To |
|---|---:|---:|
| Channels | 16 | 24 |
| Width, everywhere | 2.26 mm | 1.2 mm |
| Height at the throat | 1.98 mm | 1.0 mm |
| Height in the chamber and at the exit | 2.83 mm | 1.4 mm |

The wall falls to 1,320 K. Then set **Helix** to 30°. The channels wind round the engine, which makes them longer and the coolant faster. The wall falls to 1,275 K.

The limit is still 20 K away. Smaller channels would get there, but 1.0 mm is about the smallest that powder can be cleaned out of after printing. The next step is a different one.

## 4. Pay with performance

Go back to :app-combustion: and set the **Mixture ratio, O/F** to 1.1. The gas is cooler and there is 9 % more fuel to cool with. The wall falls to 1,177 K, and the specific impulse with it, by 8 s.

<figure markdown>
![Wall temperature along the engine after step 4, below its limit](../img/app/own-engine-cooling.webp)
<figcaption>The wall after step 4. The peak is at the throat, 78 K below the limit.</figcaption>
</figure>

| After | Hot wall, peak | Burnout margin | Spare fuel pressure | Isp with nozzle divergence |
|---|---:|---:|---:|---:|
| Step 1, as created | 1,524 K | 0.53 | 38.6 bar | 221.2 s |
| Step 2, orifice of 14 bar | 1,525 K | no boiling | 24.6 bar | 221.2 s |
| Step 3, channels | 1,320 K | no boiling | 20.3 bar | 221.2 s |
| Step 3, helix | 1,275 K | no boiling | 17.5 bar | 221.2 s |
| Step 4, mixture ratio 1.1 | 1,177 K | no boiling | 16.2 bar | 213.2 s |

The bar still warns that the wall is only 78 K under its limit. The one-dimensional value reads 28 K low on the demo engine and 80 K low on one of the examples, so this margin is thin. [Cooling](cooling.md#hot-wall-over-its-limit) has more ways to lower the wall, each with its cost.

## 5. Finish the design file

:app-structure: still has a red cross. The strength data that New engine picks end at 1,089 K, below the wall temperature, and the app cannot change them. The design file can.

Use :app-save:. The file is `designs/my_engine.yaml`. Open it in a text editor and change or add these lines. Leave the other lines of each block as they are.

```yaml
limits_profile: lpbf_in718
losses: {}
chamber:
  eps: 5.0
structures:
  tensile_condition: wrought_Haynes_plate
  expansion_condition: wrought_Haynes
  skip_life_without_ra: true
injector:
  rbar_in_fuel: 1.1
```

| Line | Why |
|---|---|
| `limits_profile` | typical limits for a printed IN718 chamber. Without them :app-make: has a warning, because there is nothing to check the dimensions against |
| `losses` | works out the boundary-layer and reaction losses of the nozzle, for the delivered specific impulse |
| `eps` | the area ratio, which was 7. The gas left at 0.54 bar, well below the air outside. At 5 it leaves at 0.86 bar, and the delivered specific impulse rises from 210.2 to 214.1 s. The wall gets 14 K hotter |
| `structures` | strength data up to 1,255 K. They hold no ductility, so the yield is reported without a life in fires. The red cross stays, now for the shakedown ratio of step 7 |
| `rbar_in_fuel` | as created, the fuel inlets cut 0.17 mm into the LOx post. This [moves them clear](injector.md#the-fuel-inlets-cut-into-the-lox-post) |

Check the file, then build the report.

```bash
bsep check designs/my_engine.yaml
bsep report designs/my_engine.yaml
```

## 6. Repair the shutdown

The report has two FAIL rows, so the command ends with [exit code 3](../models/design-report.md#exit-codes). One is the shakedown, which step 7 explains. The other can be repaired. The coolant boils 0.1 s after the fire ends, because the fuel stops while the wall is hot. Add the time after the fire to the `transient` block with `t_after: 30.0`, and compare some shutdowns.

```bash
bsep shutdown designs/my_engine.yaml --lag 0 1 2 --hold 1.013 20
```

| Fuel kept flowing for | Outlet open to the air | Outlet held at 20 bar |
|---:|---|---|
| 0 s | boils at 4.1 s | boils at 4.9 s |
| 1 s | boils at 6.2 s | no boiling |
| 2 s | no boiling | no boiling |

The fire ends at 4 s. Two seconds of fuel are enough here without holding any pressure. Put `fuel_lag: 2.0` in the `transient` block and build the report again. The FAIL for boiling is gone.

## 7. What is still open

The shakedown is the only FAIL left, at 1.75 against a limit of 1. No change on this page removes it, because the hot face of this liner yields in every fire. Its life is then set by fatigue, and someone has to decide how many fires are enough and show them by test. `bsep report` still ends with exit code 3.

The design is a first draft, and these points need an answer before anyone makes it.

| Open point | What to do |
|---|---|
| The hot wall is at 1,191 K, and 1,228 K in the [2-D wall section](../models/heat-wall-section.md), 27 K below the limit | look for more margin |
| The coolant formula is outside its range at 7 of 60 stations | the hottest point is not one of them. [Cooling](cooling.md) explains the range |
| The hot face yields in every fire, and its life is not known | see [Structure](structure.md) |
| The wall is hotter than the held conductivity data, which end at 993 K | the last value is used above that. No better data are held |
| The strength is that of wrought metal | choose the **Printed condition** on :app-structure: |
| Chug depends on a combustion delay that nobody has measured | see [Injector](injector.md#chug-gain-sum-above-1) |
| c\* efficiency of 0.94, delivery pressures and line losses are assumptions | replace them with your own values |

Go on with [Predict a test](walkthrough-test.md), or work through the [stages](index.md) one by one.
