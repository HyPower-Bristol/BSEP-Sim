---
stage: test
---
# Predict a test

In this walkthrough the demo engine is treated as built. You choose what the stand will deliver, and the software works out the thrust, the pressures to set, the wall temperature and which limit is closest. It follows on from [Design an engine](walkthrough.md).

| At a glance | |
|---|---|
| Time | about 20 minutes |
| You need | the demo engine open in the app |
| You will have | a predicted fire, a map of safe operating points and a one-page sheet for the stand |
| Next | [Test day](../models/test-day.md) for every input, file format and command |

## 1. Freeze the hardware

The geometry of a built engine is fixed, so test mode works on a locked copy of the design.

Open :app-make:, find :app-freeze_card: and press :app-freeze:. Then press **Test** in the bar at the top. The list on the left changes to the steps of a test, and the bar reads **Frozen**.

Without a frozen copy the pages of a fire say so and the design shown is the open one, which can still change. Only a frozen copy reads **Frozen** or **Locked**.

<figure markdown>
![Test mode with the frozen copy of the demo engine and the as-built measurements](../img/app/test-as-built.webp)
<figcaption>T0 As-built. The geometry is locked. Measurements of the real part go in at the top right.</figcaption>
</figure>

Measured values go in **As-built measurements**. The two that matter most are the throat diameter and the CdA of each injector side from a water flow test. A blank field keeps the design value, so you can leave them all blank here.

## 2. Predict a fire

Open :app-predict_fire:. Under **Give two of**, choose the pair of values you will control. This can be the chamber pressure and mixture ratio, the two flows, or the two delivery pressures. The software solves the rest.

Leave the chamber pressure at 40 bar and O/F at 1.2, and press **Predict fire**.

<figure markdown>
![The predicted fire at 40 bar with thrust, pressures and wall temperature](../img/app/test-predict.webp)
<figcaption>The predicted fire at the design point.</figcaption>
</figure>

| Result | At 40 bar |
|---|---|
| Thrust | 2,933 N |
| Isp | 226.0 s |
| Fuel pressure to set at the stand | 55.9 bar(g) |
| LOx pressure to set at the stand | 47.0 bar(g) |
| Peak hot wall | 1,191 K |

The verdict is **Not fully checked, see the checks**. The table of limit checks under the results gives the value, the limit and its source for each one.

| State | On this fire |
|---|---|
| Close | the hot wall, 64 K below 1,255 K. The [2-D wall section](../models/heat-wall-section.md) gives this value, and the cooling run alone gives 1,164 K |
| Not checked | the coolant side at the cold inlet, where the flow is below the range of its formula |
| Not checked | the two delivery pressures, because the losses of the fittings and manifolds are blank in the demo design |
| UNVALIDATED | chug. The gain sum is 2.5, and the only delay that was measured belongs to ethanol and another injector |
| No limit held | the coolant-side wall and the coolant outlet, where decomposition of IPA is the concern |

The software cannot call such a fire safe. Someone has to judge the open rows before it is lit.

## 3. Try a gentler first fire

It is natural to plan the first fire at a lower pressure. Change the chamber pressure to 35 bar and predict again. The command line gives the same answer.

```bash
bsep fire configs/demo_3kN_40bar.yaml --pc 35 --of 1.2 --eta 0.93
```

| Result | 40 bar | 35 bar |
|---|---|---|
| Thrust | 2,933 N | 2,528 N |
| Fuel pressure to set | 55.9 bar(g) | 47.0 bar(g) |
| Peak hot wall | 1,191 K | 1,178 K |
| Critical heat flux margin | not needed | 0.63, below 1 |
| Verdict | a check is open | **fail** |

A fire that fails a limit ends the command with [exit code 3](../models/design-report.md#exit-codes).

The lower pressure is worse. At 40 bar the IPA stays above its critical pressure of 47.6 bar all through the jacket and cannot boil. At 35 bar it falls below, and the heat flux is higher than the wall can pass into a boiling liquid without burning out.

Raising the pressure in the jacket fixes this without raising the chamber pressure. **Jacket restrictor** adds an orifice at the jacket outlet, at the cost of more delivery pressure. The low-pressure fires of a real campaign should be checked this way before anyone plans to start gently.

## 4. Map the envelope

Open :app-envelope: and press **Draw the map** to see every combination of chamber pressure and mixture ratio at once. Each cell is marked as allowed, close to a limit, not shown to be safe or over a limit, with the limit that decides it. The first map takes a minute or so. Changing a limit afterwards redraws it straight away.

<figure markdown>
![Map of chamber pressure and mixture ratio, coloured by the result of each cell](../img/app/test-envelope.webp)
<figcaption>The map of the demo engine. The circle is the fire of step 2.</figcaption>
</figure>

The map fills in between the fires it has solved, and it takes the worse of two neighbours where one of them can boil. The design point itself is always one of the solved fires. On the first map it reads **Not shown to be safe**, as in step 2, and the cells just below 40 bar read **Over a limit**, because the next fire solved below it is at 32 bar and fails. No cell is marked as allowed, since chug is not shown to be stable anywhere. Predict every fire you plan on its own, as in step 2.

```bash
bsep envelope configs/demo_3kN_40bar.yaml --pc 30:45:7 --of 1.0:1.4:5 --eta 0.93
```

## 5. Write the test plan

:app-test_plan: takes a list of fires and gives, for each one, the settings, the range of readings to expect, the values at which to abort and the condition for going on to the next.

Press **Build the plan** with the fires it suggests, which are at 24, 32 and 40 bar. This takes a few minutes, because every fire is solved at four heat loads.

<figure markdown>
![The test plan with three fires, two of which fail](../img/app/test-plan.webp)
<figcaption>The suggested plan for the demo engine. The first two fires fail for the reason found in step 3.</figcaption>
</figure>

The plan marks the 24 and 32 bar fires as failed, and the lines under each fire say which limit it passes and which checks are open. The jacket needs a restrictor, or the campaign needs a different first step.

The fuel lag starts at 2 s, or at the value the design holds. A plan with a shorter lag is never marked as within every limit, because the stand asks for at least 2 s of fuel after the LOx valve closes. The fuel used in that time is on the pre-fire sheet beside the amount set aside for start and stop.

**Fast mode** leaves out the boundary-layer and kinetics losses, so its thrust reads a little higher than Predict fire.

The range of readings comes from how far the model missed on other engines. It is not an uncertainty for this engine. The model has not under-predicted the coolant heating on any engine so far, so a reading above the top of the range is a reason to stop.

:app-pre_fire_sheet: puts the settings, expected readings, red lines and sign-off lines on one page to print. Each red line has the predicted value beside its limit, and reads **Not checked** with the reason where the prediction could not judge it. The peak hot wall is the value held to the limit, with the heat that spreads sideways in the wall, and the value of the 1-D run stands beside it.

<figure markdown>
![The pre-fire sheet for the demo engine](../img/app/test-sheet.webp)
<figcaption>The top of the pre-fire sheet, built from the prediction and the plan. The red lines and sign-off follow below it.</figcaption>
</figure>

!!! warning "After cut-off, never close the fuel jacket"
    Liquid trapped in a hot jacket can pass the maximum design pressure after a kelvin or two of warming. The plan and the sheet work it out for your design: 1.6 K for the demo engine, against up to 265 K that its hot metal can give. Where the numbers cannot be worked out, the sheet says so and prints none. The sequence needs a vent, a relief valve or a flowing purge.

## 6. Compare with the measurement

After the fire, load the data in :app-after_the_fire:, or use the command line.

```bash
bsep compare-fire HARDWARE fire.csv --p-amb 1.013
```

You get two comparisons. The first is blind. It uses the measured flows and the assumptions made before the fire, and it shows how good the prediction was. The second works out the c\* efficiency and a heat-load factor from the fire and uses them to predict the rest.

Take the values from the second comparison to the next fire through :app-calibration:. They are labelled with the fire they came from and are never written into a model.

## The other two steps

:app-cold_flow: takes the readings of a water test and gives the C<sub>d</sub>A of each side of the injector and the friction of the jacket. Do it before the first fire and put the results in T0.

:app-stand: holds the limits and the instruments of your stand. It checks the predicted fire against them, gives the reading to expect on each instrument, and works out the water run for the jacket and the safe distances. See [Test stand](../models/stand.md).

## Where to go next

- [Test day](../models/test-day.md) lists every input, the hardware file format and the hand checks.
- [Thermocouple placement](../models/thermocouple.md) helps to choose sensor positions that can tell a hot wall from a cool one.
- [Cooling](cooling.md) explains what to do about a wall temperature that is too high.
