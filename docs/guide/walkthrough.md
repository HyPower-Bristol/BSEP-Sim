# Design an engine

This walkthrough takes the demo engine from a fresh install to a finished design report. You will open the app, read each stage in order, change one input and see what it breaks, then put it back and build the report.

| At a glance | |
|---|---|
| Time | about 30 minutes |
| You need | Python 3.12, git and a laptop |
| Engine | `configs/demo_3kN_40bar.yaml`, a made-up 3 kN LOx and IPA engine at 40 bar |
| You will have | a design report as one HTML file, and an idea of which checks matter |
| Next | [Predict a test](walkthrough-test.md) on the same engine |

The numbers here are the ones the software gives for the demo engine. If yours differ by more than rounding, check that you opened the demo design and have not changed it.

## 1. Install and open the app

Follow the [install page](../install.md), then start the app.

```bash
bsep app
```

A window opens with the demo engine. The first calculation takes a few seconds. When the bar at the top right says **All stages current**, every number on screen belongs to the inputs shown.

The left side lists the stages in the order you work through them. Each has a mark. A green tick is a pass, an amber triangle asks you to read something, and a red cross is a failed limit. The **Next** button at the top right moves on one stage.

## 2. Combustion

The first stage sets what the engine burns and how hard it runs.

<figure markdown>
![The Combustion stage with inputs on the right and the specific impulse curve below the engine](../img/app/combustion.webp)
<figcaption>Combustion. Inputs are at the top right, results below them.</figcaption>
</figure>

Read these three results.

- **Isp delivered, sea level** is 226.0 s. This is the value to quote.
- **Isp ideal, sea level** is 248.5 s. It assumes perfect combustion and a perfect nozzle.
- **Isp, where it goes** lists the losses between the two. Incomplete combustion takes 17.4 s, more than all the nozzle losses together.

The combustion loss comes from the **c\* efficiency** of 0.93, which is an assumption. No model here can predict it well enough to use, so keep it as an assumption until a fire gives you the real value.

The curve shows that the best mixture ratio for performance is near 1.9. The demo engine runs at 1.2 because a fuel-rich flame is cooler. Step 6 shows what happens when you move it.

The amber triangle on this stage means that part of the result has not been validated. It stays amber for the demo engine whatever you enter. More about this stage is in [Combustion](combustion.md).

## 3. Nozzle, chamber and material

Press **Next**. The nozzle stage draws the contour and plots Mach number, wall pressure and specific impulse with altitude.

<figure markdown>
![The inputs of the Nozzle and chamber stage](../img/app/nozzle-inputs.webp){width=435}
<figcaption>Inputs of the Nozzle and chamber stage. The area ratio, chamber length and bell angles are fixed. The exit pressure is solved, and so is the throat diameter.</figcaption>
</figure>

The throat is 25.21 mm across and the area ratio is 6. The exit pressure is 0.90 bar, a little below the air outside, and the flow stays attached to the wall.

Press **Next** again for the material. The liner is IN718. Its strength data end at 1255 K, so the design uses that as its hot-wall limit.

## 4. Cooling

This is the stage that decides whether the engine survives.

<figure markdown>
![Charts of the wall and coolant temperature, heat flux and coolant pressure along the engine](../img/app/cooling-charts.webp)
<figcaption>Cooling. The dashed line is the 1,255 K limit and the peak is at the throat.</figcaption>
</figure>

| Result | Demo engine | What it tells you |
|---|---|---|
| Hot wall, peak | 1,164 K | 91 K below the limit |
| Coolant out | 404 K | the IPA warms by 111 K in the jacket |
| Heat flux, peak | 10.16 MW/m² | at the throat |
| Δp jacket | 7.4 bar | pressure the feed system must supply |
| Spare fuel pressure | 15.1 bar | what is left of the 72 bar delivery |

The pass depends on a 25 µm layer of silica on the wall, left by an additive in the fuel. Without that layer the peak is 1,373 K and the check fails. See it on the command line:

```bash
bsep fire configs/demo_3kN_40bar.yaml --pc 40 --of 1.2 --eta 0.93 --pdms off
```

The choice **No silica layer** under **Heat-load basis** does not show this, because it changes the heat load at the same time. [Cooling](cooling.md#choosing-the-heat-load-basis) explains it.

The model behind these numbers over-predicted the coolant temperature rise of every engine fire it was compared with. On four engines from the 2026 season the factor was 1.3 to 3.1. [Cooling](cooling.md) explains how to use a result with that history.

## 5. Structure, injector, feed and make

Go through the next four stages with **Next**. Igniter is empty until you add a torch, and nothing else in the design depends on it.

<figure markdown>
![The list of checks on the Structure stage](../img/app/structure-checks.webp)
<figcaption>Structure. <b>Checks at a glance</b> lists every check with its value and state.</figcaption>
</figure>

- **Structure** shows amber. The hot face yields on every fire, with a yield factor of 0.10. This is normal for a cooled chamber, so the number of fires it can take is decided by the life check. Life reads **Not assessed** because the material table has no reduction-of-area data.
- **Injector** shows amber. The [chug screen](../models/stability.md) gives a gain sum of 2.50. A value below 1 would be stable for any combustion delay, so this engine is stable only for some delays.
- **Feed** passes with 15.1 bar to spare on the fuel side and 24.0 bar on the LOx side.
- **Make** checks the smallest wall and channel against printing limits. The liner is 0.80 mm against a minimum of 0.80 mm.

## 6. Change one input and read what fails

Go back to **1 Combustion**. Change **O/F** from 1.2 to 1.4 and press Enter. Every stage recalculates. The header now reads **Fail, 43 K over 1,255 K**.

<figure markdown>
![Wall temperature after the change, with the hot wall above its limit](../img/app/cooling-of14.webp)
<figcaption>Cooling at a mixture ratio of 1.4. The hot wall crosses the limit at the throat.</figcaption>
</figure>

| Result | O/F 1.2 | O/F 1.4 |
|---|---|---|
| Isp delivered | 226.0 s | 238.1 s |
| Fuel flow | 0.602 kg/s | 0.523 kg/s |
| Hot wall, peak | 1,164 K | 1,298 K |
| Coolant out | 404 K | 438 K |
| Δp jacket | 7.4 bar | 5.7 bar |
| Spare fuel pressure | 15.1 bar | 16.8 bar |

The engine gains 12 s and loses its cooling. The gas is hotter, and there is 13 % less fuel to carry the heat away. This trade runs through the design of any engine cooled by its own fuel.

You could try to win the margin back by making the channels smaller at the throat, which speeds the coolant up. Set **Height, throat** from 1.4 to 1.0 mm on the Cooling stage. The wall drops to 1,254 K, which only just passes, and the jacket pressure drop rises to 9.0 bar.

Undo both changes with **Ctrl+Z** until the header reads **Pass, 91 K under 1,255 K** again.

## 7. Build the design report

Open the **Results** tab on the left and choose **Report**. Press **Build the report**.

<figure markdown>
![The Report page with the build buttons](../img/app/report-page.webp)
<figcaption>The two boxes add the slower sections, which cover the residual band and the start-up and shutdown.</figcaption>
</figure>

The residual band needs test data that belong to other teams and are not in the public repository. Without them that section says it was not evaluated.

The command line builds the full report, including the slow sections, in about half a minute on an Apple M2.

```bash
bsep report configs/demo_3kN_40bar.yaml
```

It writes `runs/demo_3kN_40bar_report/`. Open `report.html` in a browser. The file holds its own figures, so you can send it to someone as it is.

<figure markdown>
![The first page of the report with the design checks table](../img/app/report.webp)
<figcaption>The report opens with its checks.</figcaption>
</figure>

## 8. Read the checks table

The first table is the part to discuss at a design review.

| Status | Meaning |
|---|---|
| PASS | inside the limit, according to the model |
| RELIES ON LAYER | passes only if the assumed silica layer forms |
| ASSUMED | an input nobody has measured on this engine |
| REVIEW | needs a decision by a person |
| FAIL | outside the limit |

The demo report has one FAIL. The coolant boils in the jacket from 5.10 s, just after the engine shuts down at 5 s. The fuel flow stops while the wall is still hot. A real design would answer this with a longer fuel lag or a purge, which `bsep shutdown` can compare.

## Where to go next

- [Predict a test](walkthrough-test.md) freezes this engine and works out what to set on the stand.
- To start your own engine, use **File**, **New engine**, then change the thrust, chamber pressure and propellants on the Combustion stage.
- [Combustion](combustion.md) and [Cooling](cooling.md) describe every input and what to do when a check fails.
- [Theory](../models/index.md) has the equations.
