# Design an engine

This walkthrough takes the demo engine from a fresh install to a design report and a list of what is still open. You will read each stage, change an input and see what it breaks, find a failure that the stages do not show, repair it, and build the report again.

| At a glance | |
|---|---|
| Time | about an hour, with 10 minutes of it for the install |
| You need | Python 3.12, git and a laptop. No knowledge of the software |
| Engine | `configs/demo_3kN_40bar.yaml`, a made-up 3 kN LOx and IPA engine at 40 bar |
| You will have | a design file of your own, a report as one HTML file, and an idea of which checks matter. The engine still needs work before it can be made |
| Next | [Predict a test](walkthrough-test.md) on the same engine |

The numbers here are the ones the software gives for the demo engine. If yours differ by more than rounding, check that you opened the demo design and have not changed it.

## 1. Install and check

Follow the [install page](../install.md). Its last step runs the demo engine on the command line, and the summary has to show a `T_wg_max` of 981. That is the peak temperature of the hot wall in K. If it does, the install is good.

The commands below assume that the environment is active and that you are in the `BSEP-Sim` folder.

## 2. Open the app

```bash
bsep app
```

A window opens with the demo engine. On Linux, or if no window opens, run `bsep serve` and open <http://127.0.0.1:8765/cae/> in a browser. It is the same app.

<figure markdown>
![The app window with its nine parts numbered](../img/app/window.webp)
<figcaption>The window. The stages are in the list on the left (4). The bar above the page (3) has the verdict of the stage you are on and the button for the next one. Inputs are at the top right (7) and results below (8).</figcaption>
</figure>

The first calculation takes a few seconds. When the bar reads **All stages current**, the numbers belong to the inputs shown. A few slower results, such as the delivered specific impulse, read **calculating** for some seconds more.

Each stage has a mark. A mark compares a result with a limit. It does not say how good the model behind the result is.

| Mark | Meaning |
|---|---|
| :mark-pass: | inside every limit that is set |
| :mark-warn: | something to read before you go on |
| :mark-fail: | outside a limit |

!!! note "A failed check is a result"
    The demo engine opens with no red cross. When a check does fail, its stage gets one. On the command line `bsep run` and `bsep report` then end with a line that begins with `FAILED:` and with [exit code 3](../models/design-report.md#exit-codes). The calculation has finished by then, and its files are complete. You will see this in steps 8 and 9.

## 3. Combustion

The first stage sets what the engine burns and how hard it runs.

<figure markdown>
![The Combustion stage with the inputs on the right and the branches of the stage below the engine](../img/app/combustion.webp)
<figcaption>Combustion. Inputs are at the top right, results below them. The branches of the stage are under the engine.</figcaption>
</figure>

| Result | Demo engine | What it means |
|---|---|---|
| Isp delivered, sea level | 208.5 s | the value to quote |
| Isp ideal, sea level | 228.9 s | perfect combustion and a perfect nozzle |
| Isp, where it goes | 16.0 s lost in combustion | more than all the nozzle losses together |

Open **Sweeps, O/F** in the tree. The curve shows that the best mixture ratio for performance is near 1.9. The demo engine runs at 1.0, because a fuel-rich flame is cooler and the hot wall then stays elastic from fire to fire. Step 8 shows what happens when you move it.

!!! note "Not checked"
    The **c\* efficiency** of 0.93 is an assumption. No model here predicts it well enough to use, so it stays an assumption until a fire gives you the real value. The amber triangle on this stage is a reminder that part of the result has not been validated. It stays amber for the demo engine whatever you enter.

[Combustion](combustion.md) has more.

## 4. Nozzle and material

Press **Next**. The nozzle stage draws the contour and plots Mach number, wall pressure and specific impulse against altitude.

<figure markdown>
![The inputs of the Nozzle and chamber stage](../img/app/nozzle-inputs.webp){width=435}
<figcaption>Inputs of the Nozzle and chamber stage. The area ratio, chamber length and bell angles are fixed. The exit pressure is solved, and so is the throat diameter.</figcaption>
</figure>

The throat is 25.24 mm across and the area ratio is 6. The exit pressure is 0.91 bar, a little below the air outside. It is 2.75 times the pressure at which the flow would leave the wall, so the nozzle runs full.

Press **Next** again for the material. The liner is IN718. Its strength data end at 1,255 K, so the design uses that as its hot-wall limit. If you change the liner, the limit held for the new material applies, unless the design has a stricter one of its own. A material without one reads **not checked** until the design file gives a limit that names this material. [Material](material.md) shows how.

!!! note "Not checked"
    Separation in engines this small. The rule comes from larger nozzles.

## 5. Cooling

This is the stage that decides whether the engine survives while it burns.

<figure markdown>
![Charts of the wall and coolant temperature, heat flux and coolant pressure along the engine](../img/app/cooling-charts.webp)
<figcaption>Cooling. The dashed red line is the 1,255 K limit and the dashed yellow line is the 2-D wall section. The peak is at the throat.</figcaption>
</figure>

| Result | Demo engine | What it means |
|---|---|---|
| Hot wall, peak | 1,005 K | 250 K below the limit. This is the 2-D wall section, which the limit is judged on. The cooling run alone gives 981 K |
| Coolant out | 368 K | the IPA warms by 75 K in the jacket |
| Heat flux, peak | 7.66 MW/m² | at the throat |
| Δp jacket | 10.2 bar | pressure the feed system has to supply |
| Spare fuel pressure | 12.3 bar | what is left of the 72 bar delivery |

The wall is inside its limit, and the bar still reads **Check: Coolant side not checked at 18 of 120 stations**. At the cold inlet the fuel flows too slowly for the formula that gives its cooling, so the wall there may be hotter than shown. The hottest point is not one of those stations.

The result at the throat rests on one assumption. The design counts on a 25 µm layer of silica on the wall, left by an additive in the fuel. Take the layer away and the wall gets hotter:

```bash
bsep fire configs/demo_3kN_40bar.yaml --pc 40 --of 1.0 --eta 0.93 --pdms off
```

The list of limits then has `CAUTION hot wall temperature: 1173 K`. That is still 82 K inside the limit, so the command ends with [exit code 0](../models/design-report.md#exit-codes). In the app, choose **No silica layer** under **Heat-load basis**. Cooling reads the same temperature, but :app-structure: now fails its shakedown check at 1.65 against at most 1. The wall no longer stays elastic from fire to fire. Choose **As in this design** again. [Cooling](cooling.md#choosing-the-heat-load-basis) explains the other choices.

!!! note "Not checked"
    No one has measured a hot-wall temperature to compare with this model. On four engines from the 2026 season it predicted 1.3 to 3.1 times the measured rise of the coolant temperature. The cooling run also reads 24 K below the [2-D wall section](../models/heat-wall-section.md) of the same wall, so the app judges the limit on the section.

## 6. Structure, injector, feed and make

Go through the remaining stages with **Next**. Igniter is empty until you add a torch, and nothing else in the design depends on it. Vehicle and Nozzle extension are optional and switched off, so **Next** passes over them.

<figure markdown>
![The list of checks on the Structure stage](../img/app/structure-checks.webp)
<figcaption>Structure. <b>All checks</b>, under <b>Pressure parts and joints</b>, lists every check with its value and state.</figcaption>
</figure>

| Stage | Demo engine | What it means |
|---|---|---|
| :stage-structure: Structure | amber, yield factor 0.45 | The shakedown check passes, 0.91 against at most 1. The hot face yields on the first fire and then stays elastic from fire to fire. The stage is amber because of that first yield. **What limits the life** gives no value for fatigue on this engine |
| :stage-injector: Injector | amber, chug gain sum 2.57 | A value below 1 is stable whatever the delay in the combustion. This engine is stable only for some delays |
| :stage-feed: Feed | not checked | 12.3 bar to spare on the fuel side and 24.0 bar on the LOx side, before the losses of the fittings and manifolds. They are blank in the demo design, so the true margin is smaller |
| :stage-make: Make | amber | The overhang and the ribs have no print limit in this design, so they are not checked. The liner is 0.80 mm against a least value of 0.80 mm |

!!! note "Not checked"
    The fatigue life reads **NOT CHECKED**, because the material table has no value for the ductility. Nothing on this page says how many fires the chamber takes. The strength is that of wrought metal, and a printed part is weaker. The combustion delay of LOx and IPA is not known. The injector passes its layout checks, but one gap is only 0.07 mm. [Injector](injector.md#the-fuel-inlets-cut-into-the-lox-post) has the details.

## 7. Start and stop

All stages so far describe the engine while it burns steadily. The time after shutdown is a separate case, and the marks in the list cover it only after you have run it.

Open :app-structure:. In the bar at the top, open the list next to **Case** and choose **Shutdown**. The calculation takes about half a minute.

<figure markdown>
![The shutdown summary with the coolant boiling from 5.10 seconds](../img/app/structure-shutdown.webp)
<figcaption>Shutdown of the demo engine. The fire ends at 5 s and the coolant boils from 5.10 s.</figcaption>
</figure>

**Wall superheat** in this list is how long the wall is hotter than the boiling point, added up over the whole run.

The fuel stops while the wall is still hot. What is left in the jacket boils 0.1 s later. The software has no model for that, so nothing after that moment can be trusted. Remember this result, because the report will bring it up again. :app-cooling: now has a red cross for it, which stays until a new run of this case does not boil. Set **Case** back to **Design point**.

## 8. Change one input and read what fails

Go to :app-combustion:. Change **Mixture ratio, O/F** from 1.0 to 1.4 and press Enter. Every stage recalculates, and :app-cooling: and :app-structure: get a red cross. Structure has no stress result there, because the strength data end at 1,255 K. Open :app-cooling:. The bar begins with **Fail, 72 K over 1,255 K**.

<figure markdown>
![Wall temperature after the change, with the hot wall above its limit](../img/app/cooling-of14.webp)
<figcaption>Cooling at a mixture ratio of 1.4. The hot wall crosses the limit at the throat.</figcaption>
</figure>

| Result | O/F 1.0 | O/F 1.4 |
|---|---|---|
| Isp delivered | 208.5 s | 238.1 s |
| Fuel flow | 0.718 kg/s | 0.523 kg/s |
| Hot wall, peak, cooling run | 981 K | 1,298 K |
| Hot wall, peak, 2-D section | 1,005 K | 1,327 K |
| Coolant out | 368 K | 438 K |
| Δp jacket | 10.2 bar | 5.7 bar |
| Spare fuel pressure | 12.3 bar | 16.8 bar |

The engine gains 30 s and loses its cooling. The gas is hotter, and there is 27 % less fuel to carry the heat away. This trade runs through the design of any engine cooled by its own fuel.

Now try to repair it. On the Cooling stage, set **Height, throat** from 1.4 to 1.0 mm. Smaller channels make the coolant faster. The wall of the cooling run drops to 1,254 K, 1 K under its limit. The stage still fails, with **Hot wall 1,290 K > 1,255 K limit** from the 2-D wall section. The spare fuel pressure falls to 13.4 bar.

The cooling run leaves out the heat that has to travel sideways from a rib to the coolant. The app therefore solves the wall in two dimensions as well and shows the hotter value. The silica layer may not form either. Undo both changes with **Ctrl+Z** until **Steady result** in the tree reads 1,005 K again.

## 9. Build the design report

Build the full report on the command line. It takes a minute or two.

```bash
bsep report configs/demo_3kN_40bar.yaml
```

Open `runs/demo_3kN_40bar_report/report.html` in a browser. The file holds its own figures, so you can send it to someone as it is. The command ends with exit code 3, solved with a failed check: the fuel left in the jacket boils after shutdown.

<figure markdown>
![The first page of the report with the design checks table](../img/app/report.webp)
<figcaption>The report opens with its checks.</figcaption>
</figure>

!!! note "The same report from the app"
    :app-report: in the app builds the report too, in the same folder. Tick **Include start-up and shutdown (slow)** first. Without it the failure below is missing from the report.

The first table is the part to discuss at a design review.

| Status | Meaning |
|---|---|
| PASS | inside the limit, according to the model |
| RELIES ON LAYER | passes only if the assumed silica layer forms |
| RELIES ON RESIDUAL | passes only if the model is as far off as it was on other engines |
| NOT CHECKED | a check that could not be made, with the reason |
| ASSUMED | an input nobody has measured on this engine |
| REVIEW | needs a decision by a person |
| INFO | a remark, with nothing to decide |
| FAIL | outside the limit |

The demo report has one FAIL row, the boiling coolant from step 7. The shakedown row from step 6 reads PASS. The rows that read NOT CHECKED include the coolant side from step 5, the life from step 6 and the two feed pressures. Each gives its reason.

<figure markdown>
![Rows of the report, with a FAIL for coolant bulk boiling from 5.10 seconds](../img/app/report-shutdown.webp)
<figcaption>The rows on start and stop. The fire ends at 5 s.</figcaption>
</figure>

The section on the residual band says that it was not evaluated. It needs test data of other teams, which are not in the public repository.

## 10. Repair the failure in your own design

A real design would not end with a FAIL that nobody has decided on. This one can be repaired. The coolant can be kept from boiling by letting the fuel flow on after the fire and by holding pressure in the jacket. Make a design of your own, compare some shutdowns and put the best one in.

1. Copy the file `configs/demo_3kN_40bar.yaml` to `configs/my_engine.yaml` and open the copy in a text editor.
2. Change the name in it to `name: my_engine`, so that the results get their own folder.
3. Compare shutdowns. This tries three times for which the fuel keeps flowing, with the jacket outlet open to the air and held at 20 bar. The six cases take a few minutes.

    ```bash
    bsep shutdown configs/my_engine.yaml --lag 0 1 2 --hold 1.013 20
    ```

    | Fuel kept flowing for | Outlet open to the air | Outlet held at 20 bar |
    |---:|---|---|
    | 0 s | boils at 5.1 s | boils at 8.4 s |
    | 1 s | boils at 8.7 s | no boiling, coolant up to 426 K |
    | 2 s | boils at 16.7 s | no boiling, coolant up to 365 K |

    Times count from the start and the fire ends at 5 s. At 20 bar the coolant boils at 460 K. The 1 s case passes with 34 K to spare. The stand asks for at least 2 s of fuel after the LOx valve closes, so take the 2 s case, which has 95 K to spare. A run of 60 s gives the same highest temperature.

4. Put that case into the design, with two more lines in the `transient` block and the same indent as the others.

    ```yaml
      fuel_lag: 2.0        # the fuel flows on for 2 s
      p_hold: 20.0e5       # the jacket outlet is held at 20 bar, in Pa
    ```

5. Check the file and build its report.

    ```bash
    bsep check configs/my_engine.yaml
    bsep report configs/my_engine.yaml
    ```

A misspelt field is refused by name, so a typing error cannot slip through. The new report is in `runs/my_engine_report/`. The row on boiling now reads PASS, because the calculation goes on until the coolant cannot get hotter. No FAIL row is left, and `bsep report` ends with exit code 0. The coolant side still reads NOT CHECKED, because the shutdown does not change it.

Four things are open.

- **The injector.** Every layout check passes, but the fuel air core clears the LOx post by only 0.07 mm. That is thin for a printed part. [Injector](injector.md#the-fuel-inlets-cut-into-the-lox-post) shows what widens it.
- **The 20 bar.** The calculation assumes that something holds this pressure at the jacket outlet after the fire. It does not say what, and that hardware is not designed here. A relief valve alone does not do it. The outlet is at about 48 bar during the fire, so a valve set to 20 bar would be open through every fire. After the fire the jacket drains through the injector.
- **How many fires the chamber takes.** The fatigue life reads **NOT CHECKED**, because the material table has no value for the ductility. Step 6 has the details.
- **The rows marked REVIEW, ASSUMED and NOT CHECKED.** A person has to look at each one.

Your file is also in the app, under :app-open:.

## 11. How far to trust each result

Every feature has a rank from 1 to 5 that says how it has been checked. A rank of 5 means that the result was compared with measurements. The comparison may have come out badly, so read the last column as well.

| Result | Rank | What is known |
|---|---|---|
| Ideal specific impulse and c\* | :rank-L01: | within 0.07 % of another code |
| Delivered specific impulse | :rank-E07: | depends on the c\* efficiency you enter |
| Wall temperature and heat flux | :rank-H01: | over-predicts the heating of the coolant by 1.3 to 3.1 times |
| Start and stop | :rank-H10: | over-predicts the heating at start-up by 1.15 to 1.91 times |
| Wall stress | :rank-S01: | reads 6 % low at the throat against finite elements |
| Injector sizes | :rank-I01: | predicts 6 to 27 % more flow than water tests gave |
| Chug | :rank-I07: | the delay in the combustion is not known |
| Feed pressures | :rank-E14: | follows a hand calculation |

[Feature status](../status/index.md) has the full list, and [Validation](../verification/index.md) the comparisons.

## 12. When a check fails

| What you see | Where to look |
|---|---|
| Hot wall over its limit | [Cooling](cooling.md#hot-wall-over-its-limit), a table of changes with what each one costs |
| No spare fuel pressure | [Cooling](cooling.md#no-spare-fuel-pressure) and [Feed](feed.md#not-enough-fuel-pressure) |
| The run stops because the coolant boils during the fire | [Cooling](cooling.md#the-run-stops-with-a-boiling-error) |
| Critical heat flux margin below 1 | [Cooling](cooling.md#critical-heat-flux-margin-below-1). Treat it as a burn-through |
| Coolant bulk boiling in the report, after the fire | step 10 of this page, and [Start-up and shutdown](../models/transient-regen.md#shutdown-of-the-demo-engine) |
| The nozzle separates | [Nozzle and chamber](nozzle.md#the-nozzle-separates) |
| Yield, proof, burst or buckling | [Structure](structure.md#when-a-check-fails) |
| Chug gain sum above 1 | [Injector](injector.md#chug-gain-sum-above-1) |
| A stage stays grey, or a value is refused | The line at the bottom of the window gives the reason |
| A command stops with an error | The last lines name the field or the limit. Add `--debug` before the command for the details |

## Where to go next

- [Predict a test](walkthrough-test.md) freezes this engine and works out what to set on the stand.
- [Start your own engine](own-engine.md) from five numbers. The page picks a mixture ratio that is too high for the jacket and shows how to repair it.
- [Theory](../models/index.md) has the equations.
