---
stage: extension
facts:
  Decides: Length, shape, material, cooling and joint of a nozzle extension
  Gives: Thrust and specific impulse against altitude, separation, wall temperature, and checks of the wall, buckling, flange and seal
  Command line: "`bsep extension`"
  Theory: "[Nozzle extension and swap](../models/nozzle-extension.md), [wall materials](../sources/materials-extension.md)"
  Not covered: UNVALIDATED. No extension that was built and tested is held
---
# Nozzle extension

This stage bolts a longer nozzle onto the finished engine. The chamber, throat, injector and jacket stay as they are. It is optional and starts switched off.

## Add an extension

1. Switch the stage on. It takes the chamber pressure and mixture ratio of the design.
2. Say how far to extend: to an area ratio, an exit pressure or a length.
3. Choose the contour, the wall material and its thickness, and how the wall is cooled.
4. Press **Evaluate** and read the checks.

Cut-backs and swaps are on the [Nozzle stage](nozzle.md), because they change the nozzle itself.

After a run the section and the 3-D view draw the extension on the engine, with its flange and bolts. With **Bolted flange** set to **Check it** they have the diameters, ring thickness, bolt count, angles and stress area you entered. Bolt heads and nuts are a sketch. With no flange entered the whole joint is a sketch, and is labelled so. The drawing changes no check and no result. Change an input and it goes until you run again.

## Read the result

| Card | What to look for |
|---|---|
| Thrust and separation | the altitude above which the extension pays, and whether it flows full on the ground |
| Wall temperature | the hottest wall against the limit of the material. For IN718 that is 1,255 K. Take care above 1,033 K, where its creep and fatigue data end |
| Strength, buckling and joint | strength, buckling, bolts and seal, each with a margin |

<figure markdown>
![The cards of the Nozzle extension stage after a run, with a failed temperature check](../img/app/extension.webp)
<figcaption>The demo engine with a cone of bare C-103 to an area ratio of 12.</figcaption>
</figure>

The demo engine with a cone to an area ratio of 12 loses 5.1 % of its thrust at sea level and gains above 5.4 km. The exit pressure there is only 1.13 times the separation pressure, so the flow separates below a chamber pressure of 36 bar.

A radiation-cooled wall of bare C-103 on this extension reaches 1,520 K, and the strength data end at 1,366 K. The temperature check fails, and the strength and buckling checks read **NOT CHECKED**, because there are no data to check against.

IN718 passes up to 1,255 K, but its creep and fatigue data end at 1,033 K. The stage gives no warning between the two.

## When a check reads NOT CHECKED

| Reason | What to do |
|---|---|
| The wall is hotter than the held data | choose another material or cooling, or a shorter extension |
| No flange is given | switch the bolted flange on and enter the bolts, the seal and the preload |

A blank bolt angle or offset counts as 0, the round and centred pattern.

A radiation-cooled wall of any material other than bare C-103 or carbon-carbon needs an emissivity. The stage reads **Needs input** until you enter one.

The factors on strength, buckling and joint start at 1. Enter the ones your rules ask for.
