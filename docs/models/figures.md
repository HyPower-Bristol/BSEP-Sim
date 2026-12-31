---
facts:
  Gives: What each chart and animation in the app shows, and where its numbers come from
  features: [W02, W03, W04, W24, W33]
  In the app: Charts, Heatmaps and 3-D wall on the Results tab, and the cards of each stage
  Code: "`bsep_sim/web/cae/js/results.js`, `bsep_sim/web/cae/js/view3d.js`, `bsep_sim/server/figures.py`. The older app uses `bsep_sim/web/js/p_figs.js` and `bsep_sim/web/js/p_anim.js`"
---
# Figures and animations

Every chart in the app plots numbers that the models have already produced, or repeats the cooling march with one input changed. No chart has a model of its own. Point at a chart to read a value. **CSV** on the cause-and-effect chart and on the station table saves the values at every station.

<figure markdown>
![Four charts along the engine for wall and coolant temperature, heat flux, coolant pressure and speed](../img/app/charts.webp)
<figcaption>Cause and effect along the demo engine. One cursor moves through every panel.</figcaption>
</figure>

## Find a chart

| Question | Chart |
|---|---|
| Where is the wall hottest, and why there? | [Cause and effect](#fig-stacked) |
| What should I change to cool the wall? | [Temperature drop](#fig-wall-budget), [Cooling sweep](#fig-cool-sweep) |
| Could the fuel boil? | [Coolant margin](#fig-coolant-margin) |
| How much does the answer depend on the heat-load model? | [Heat-load bases](#fig-heat-cases) |
| Will the wall survive many fires? | [Bree diagram](#fig-bree), [Life](#fig-fatigue) |
| Can it be printed? | [Printability](#fig-printability) |
| How does it start? | [Start-up animation](#fig-anim-startup) |

## Temperature and heat

<a id="fig-stacked"></a>
### Cause and effect along the engine

Wall and coolant temperature, heat flux, coolant pressure and coolant speed against position. With a structure in the design, the yield factor is added. The numbers come straight from the [cooling march](regen-cooling.md).

<a id="fig-wall-budget"></a>
### Temperature drop, gas to coolant

How the temperature drop is shared between the gas layer, the metal and the coolant layer. The largest share is the best place to improve.

- A large share in the metal calls for a thinner liner or a better conductor.
- A large share in the coolant calls for faster coolant or more channel surface.
- With a silica layer, its share is counted with the gas.

The three parts add up exactly to the difference between gas and coolant. How large the gas share is depends on the heat-load basis.

<a id="fig-coolant-margin"></a>
### Coolant margin

The coolant temperature and the wall temperature on the coolant side, with the temperature at which the coolant changes. Below its critical pressure that is the boiling point. Above it, that is the pseudo-critical temperature, where the heat capacity peaks.

Where the wall is above that line and the coolant below it, the strip is shaded, because heat transfer can get worse there. Below the critical pressure a second panel compares the heat flux with the [boiling limit](heat-boiling.md). No limit for fuel coking is held for IPA.

<a id="fig-heat-cases"></a>
### Hot wall under every heat-load basis

The hot-wall temperature for each heat-load basis in the app, on one chart with the limits. The heat load is the least certain part of a design. Look at the spread before trusting a margin. This chart is in the older app only, at `bsep app --page /old`.

<a id="fig-cool-sweep"></a>
### Cooling sweep: which input buys margin

The peak wall and the jacket pressure drop against one cooling input. Each point is a full cooling march. Points that cannot be solved are counted, with the reason for the first one. This chart is in the older app only, at `bsep app --page /old`.

<a id="fig-gas-side"></a>
### Gas side along the engine

The heat transfer coefficient of the gas, with the Mach number and wall pressure from 1-D flow. See [gas-side convection](heat-gas-side.md#model).

<a id="fig-heat-split"></a>
### Heat flux: convective and radiative

The two parts of the heat flux, and the heat the coolant has taken up so far. [Radiation](heat-radiation.md#what-it-does) is an estimate.

<a id="fig-jacket-flow"></a>
### Flow in the jacket

Reynolds number, Nusselt number, fin efficiency and the pressure lost so far. A fin efficiency near 1 means that the ribs carry heat well.

<a id="fig-coolant-props"></a>
### Where the coolant sits on its property curve

Heat capacity, density, conductivity or viscosity against temperature. The part of the curve that the coolant passes through is shaded, and so is the part next to the wall. Lines mark where the checked data end, at 323 K for conductivity, 403 K for viscosity and 600 K for the equation of state.

<a id="fig-import-overlay"></a>
### Compare with a curve from another tool

Loads a CSV with the position in the first column and one value in the second, and draws it dashed over the chart. Nothing is scaled to fit. Below the chart it gives the largest and mean difference of the file from the design, in the unit of the chart. It judges nothing. For pass or FAIL against a stated limit use [Outside results](outside-results.md#in-the-app).

## Structure

<a id="fig-stress-allow"></a>
### Stress against what the metal can take

<figure markdown>
![Hot-face stress and yield strength along the engine](../img/app/structure-stress.webp)
<figcaption>Stress at the hot face of the demo engine against its yield strength at the local temperature.</figcaption>
</figure>

The parts of the stress at the hot face, and the yield strength at the temperature of that place. The stress is elastic, so it can be far above yield. See the [Structure stage](../guide/structure.md#results).

<a id="fig-bree"></a>
### Bree diagram: does each station shake down?

One dot per station, with pressure stress across and thermal stress up, both divided by the yield strength. The region tells what the metal does over many fires.

| Region | What happens |
|---|---|
| Elastic | nothing yields |
| Shakedown | it yields on the first fires and then stays elastic |
| Plastic cycling | it yields on every fire |
| Ratcheting | it grows a little on every fire |

The stress from the cold closeout holding the liner back is not in this chart. A dot in the elastic region can still yield, and the Melan ratio on the Structure stage includes that part. The regions are those of [@bree1967elastic]. The boundaries were reproduced with a [2-D plastic calculation](../verification/cyclic-fea.md).

<a id="fig-fatigue"></a>
### Life against the requirement

Fires to failure on a logarithmic scale, with the number required. No line is drawn where the material has no reduction of area or the wall is hotter than the fatigue data. See [life](structures-chamber.md#life).

<a id="fig-thick-window"></a>
### Liner thickness window at the throat

Stress and yield strength at the throat against liner thickness. A thicker liner carries pressure better and runs hotter. Thicknesses that push the wall past the end of the material data are left out.

## Shape

<a id="fig-printability"></a>
### Printability along the engine

Overhang, rib, channel and liner size against their limits, and how much of the roof is at each overhang. The [Make stage](../guide/make.md) explains them.

<a id="fig-xs-strip"></a>
### Three stations side by side

The channel at the injector end, the throat and the exit, drawn with its true shape and labelled with the temperatures there.

## Animations

<a id="fig-anim-startup"></a>
### Start-up and shutdown animation

The temperatures along the engine at each moment of the [start-up calculation](transient-regen.md), with chamber pressure and coolant flow below.

<a id="fig-anim-section"></a>
### Channel section along the engine

The channel section as it moves from injector to exit. Press play, or drag the slider.

<a id="fig-anim-flow"></a>
### Coolant flow in the 3-D wall

Dots that move along the channels in the direction of the flow, coloured by coolant temperature. Their number and speed are only for show.

<a id="fig-anim-separation"></a>
### Does the nozzle flow separate?

The wall pressure of the nozzle as the outside pressure falls from sea level to near vacuum, and the point where the flow would come off the wall. It uses the simple rule of 0.4 times the outside pressure, which gives an early warning. The [separation page](nozzle-separation.md#criteria) has better ones. This animation is in the older app only, at `bsep app --page /old`.

<a id="fig-anim-playback"></a>
### After the fire: playback

The measured traces of a fire with the prediction dashed over them. See [After the fire](test-day.md#after-the-fire).

<a id="fig-anim-export"></a>
### Saving an animation as video

The record button of the 3-D view saves what is on screen as a WebM file, or as MP4 in a browser that cannot write WebM.

## References

<!-- references -->
