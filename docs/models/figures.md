# Figures and animations in the app

Code: `bsep_sim/web/js/p_figs.js` (figures), `bsep_sim/web/js/p_anim.js` (animations), `bsep_sim/server/figures.py` (the extra columns). Tests: `tests/test_web.py`, `tests/test_figures.py`.

Status: every figure plots numbers the solver already produces, or re-runs the same cooling march with one input changed. No figure adds a physics model or a fitted constant. Where a figure rests on an unvalidated model, the card carries a status word and this page lists what is missing. Each figure has a hover readout, a CSV of the plotted values and a PNG.

Every title in the app links to the section below. The app pages keep the number, unit and status word; the explanation lives here.

<a id="fig-coolant-margin"></a>

## Coolant margin

Coolant-side wall temperature, bulk coolant temperature, and either the saturation temperature (jacket below the critical pressure) or the pseudo-critical temperature (above it), against x. Where the wall is above and the bulk below the pseudo-critical temperature the strip is shaded: the film crosses the region where heat transfer can deteriorate. Below the critical pressure a second panel gives burnout heat flux over wall heat flux wherever the wall is above saturation.

Station temperatures and pressures come from the march (`heat/regen.py`). Saturation: `props/ipa.t_sat`. Burnout heat flux: Meyer 1998 (`heat/boiling.py`, ethanol data, scatter of 20 % in sample), as the engine's own screen uses it (`engine/analysis.py`, `_screen_ipa`). Pseudo-critical temperature: the cp maximum on the isobar (`heat/screening.t_pseudocritical`) on the 5 K by 5 bar property table, so it is quantised to 5 K.

The columns are the march's own, so they agree with the Charts page. The pseudo-critical straddle test is the screen the engine applies. No coking limit is held for IPA: UNVALIDATED, and the card says so.

<a id="fig-wall-budget"></a>

## Temperature drop, gas to coolant

The drop spent in the gas film, the liner and the coolant film, along x, and as one bar at the chosen station. It shows which resistance to attack: liner thickness, finish, coolant coefficient or the gas-side basis.

Gas film: driving temperature minus hot wall; the driving temperature is the Bartz model's stagnation temperature with the c* shortfall (`BartzGas.t_drive`). Liner: hot wall minus coolant-side wall. Coolant film: coolant-side wall minus bulk coolant. All three come from the same station solve, so they sum to the gas-to-coolant difference exactly.

The sum identity. The gas film share depends on the heat-load basis (see [heat-load cases](#fig-heat-cases)); with the silica layer on, the layer's resistance sits inside the "gas film" figure.

<a id="fig-printability"></a>

## Printability along the engine

Roof angle from horizontal as printed, rib between channels, channel width and height, and liner thickness against x, each with its limit and the failing side shaded. A histogram gives the share of roof area in each 5 degree bin, with the limit marked.

The section table of `server/compute.tier1` (`_section_arrays`, `_roof`): the same values and limits as the printability checks, which carry their sources ([printable channels](../e5/printable-channels.md)). The histogram weights each station by channel width times length along the axis times the number of channels, an approximation of the roof area.

Values equal the check values at their minimum stations. The area weighting approximates the roof area.

<a id="fig-xs-strip"></a>

## Three stations side by side

The true channel shape (two channels and the rib between, roof facets, fillet) at the injector end, the throat and the exit end, with the three wall and coolant temperatures at each.

Shape: `chanOutline`, a port of the server's channel outline. Temperatures: the march. The 2-D temperature field at a station is on Heatmaps (wall section).

<a id="fig-cool-sweep"></a>

## Cooling sweep: which input buys margin

Peak hot wall and jacket pressure drop against one cooling input (channel count, angle, width, height, liner thickness, roughness, inlet pressure, share of fuel), as three views: the two numbers against the input; the whole hot-wall curve along x for each value (light to dark = low to high); and the path of peak wall against jacket drop.

Each point is a full cooling march (150 stations) of this design with that one input changed, run by `server/figures.fig_sweep`. Points that do not solve are counted and the first reason is shown.

The "this design" point equals the Charts peak exactly (same march, same cache key). The set is a what-if on the model. No source gives an uncertainty band for these inputs.

<a id="fig-heat-cases"></a>

## Hot wall under every heat-load basis

Hot-wall temperature along x for Bartz as published, Bartz scaled, and each held CFD or measured heat-flux table, on one axis with the strength and melting limits. The gas-side basis is the largest unvalidated assumption in the design; this shows its spread.

One march per held case (`server/figures.fig_cases`), the same cases as the heat-load menu. Withdrawn runs are left out. Labels give the basis. No band is drawn: none is sourced.

<a id="fig-stacked"></a>

## Cause and effect along the engine

Wall and coolant temperature, heat flux, coolant pressure, speed and (when a structures block exists) yield factor in panels that share the x axis and one cursor.

The march and the structures screen; no derived columns.

<a id="fig-gas-side"></a>

## Gas side along the engine

The effective gas-side coefficient (wall heat flux over driving temperature minus hot wall), Mach number and wall static pressure along x.

Heat flux and hot wall from the march. Mach and pressure: 1-D isentropic flow at the chamber gamma (`analysis.gas_static_pressure`, `heat/bartz.mach_from_area_ratio`); the 2-D flow field is on Heatmaps. See [gas-side heat transfer](heat-gas-side.md#model).

<a id="fig-heat-split"></a>

## Heat flux: convective and radiative

Total, convective and radiative heat flux along x, and the heat the coolant has absorbed so far.

Radiation: `heat/radiation.RadiatedGas.q_rad` (Kirchberger 2008 correlation, [radiation](heat-radiation.md#what-it-does)); convective = total minus radiative. Cumulative heat is the coolant enthalpy rise times the circuit flow; its outlet value is compared with the jacket heat on the card (they differ by the integration of the march, shown as a percentage).

<a id="fig-jacket-flow"></a>

## Flow in the jacket

Reynolds number, Nusselt number, fin efficiency and the pressure lost so far, along x, for the first leg of the circuit.

Re from flow per channel, hydraulic diameter and the viscosity at the bulk state; Nu = h_c D_h / k at the bulk state; fin efficiency and h_c from the march. The manifold drop is quoted separately.

<a id="fig-coolant-props"></a>

## Where the coolant sits on its property curve

Specific heat, density, conductivity or viscosity of the coolant at the mean jacket pressure against temperature, with the bulk and wall-side ranges met along the jacket shaded, and the temperatures where the property data stop being checked (conductivity 323 K, viscosity 403 K, equation of state 600 K).

`props/ipa` through the same property table the march uses; validity limits are those the engine's own warnings quote.

<a id="fig-import-overlay"></a>

## Compare with a curve from another tool

A CSV the user loads (x in the display length unit, then one value column), dashed over the model's curve, labelled by its file name. No scaling or fitting.

<a id="fig-stress-allow"></a>

## Stress against what the metal can take

Hot-face von Mises stress, the pressure hoop, thermal gradient and closeout-mismatch stresses, and the yield strength at the local wall temperature, in MPa against x.

`structures/chamber_wall.wall_stress` per station through `assess_stations`, as the Structures page runs it. Elastic. The closeout mismatch dominates the hot face (without it the stress is 3 to 4 times too low); see [stress screen](structures-chamber.md#stress-screen).

Closed-form checks in the structures tests; no IN718 chamber stress data exist, so as a predictor it is UNVALIDATED.

<a id="fig-bree"></a>

## Bree diagram: does each station shake down?

One dot per station at X = pressure stress / yield and Y = thermal-gradient stress / yield (hot-face yield at the local wall temperature), over the Bree regions: elastic, shakedown, plastic cycling, ratcheting. Dots run light to dark from the injector to the exit end; the throat is marked.

Boundaries as coded in `tools/e5_three_fires.py` (Bree 1967): elastic Y = 1 - X; shakedown limit Y = 2 for X up to 0.5; ratchet Y = 1/X up to 0.5 and 4(1 - X) above. X and Y use the pressure hoop and the thermal-gradient stress only; the closeout mismatch is not in them, so a station inside the elastic region here can still cycle plastically (the Melan ratio on the Structures page includes it).

The boundaries were reproduced by the 2-D cyclic FE ([cyclic FE](../verification/cyclic-fea.md)). The plot is a screening view.

<a id="fig-fatigue"></a>

## Life against the requirement

Estimated fires to failure along x (log scale) with the required number. When the data condition has no reduction of area, or the wall is past the fatigue data, no number is drawn.

Universal-slopes life of the rib ligament (`structures/life.py`); outside 61 to 168,000 fires it is an extrapolation. See [life](structures-chamber.md#life).

<a id="fig-thick-window"></a>

## Liner thickness window at the throat

Hot-face stresses at the throat and the yield at the hot-face temperature against liner thickness, one cooling march and stress screen per thickness. Thicker liners carry pressure better and run hotter: thermal stress rises and yield falls.

`server/figures.fig_sweep` with the liner thickness varied; the stress screen as above. Thicknesses whose hot wall passes the end of the held material data are left out (the screen refuses to extrapolate).

<a id="fig-anim-startup"></a>

## Start-up and shutdown animation

Hot wall, coolant-side wall, coolant and closeout temperature along x at each instant of the transient run, the temperature through the liner at the chosen station, and chamber pressure and coolant flow against time with a playhead.

The transient solver's (time, x) arrays (`heat/transient.py`, [transient](transient-regen.md)), sampled to 120 instants. The solver is 1-D in x with a lumped liner: the section is drawn as a straight line between the two faces, the coolant film thickness is not resolved and the closeout is a marker.

<a id="fig-anim-section"></a>

## Channel section along the engine

The channel cross-section (true width, height, split, roof facets) as the station moves from the injector to the exit, with the hot-wall marker moving on the temperature chart. Play moves the station; the slider scrubs it.

<a id="fig-anim-flow"></a>

## Coolant flow in the 3-D wall

Dots moving along the helical channels of the 3-D wall, coloured by the bulk coolant temperature at their position. Direction follows the circuit (exit to injector for counter-flow). Dot positions and speed are schematic; the temperature along the path is the march.

<a id="fig-anim-separation"></a>

## Does the nozzle flow separate?

The nozzle wall pressure against the ambient pressure as the ambient pressure falls from sea level to near vacuum, and the point where the wall pressure drops to 0.4 times ambient (Summerfield), downstream of which the flow would be separated.

1-D isentropic wall pressure at the chamber gamma; Summerfield factor from `nozzle/separation.py`. This is an early bound ([separation](nozzle-separation.md#criteria)). The 2-D gas-flow solver takes about 10 seconds a frame and has no ambient-pressure input in its task, so no frame sequence is built.

<a id="fig-anim-playback"></a>

## After the fire: playback

A playhead over the measured traces (chamber pressure, thrust, coolant outlet temperature, fuel delivery pressure) with the prediction as dashed lines. See [after the fire](test-day.md#after-the-fire).

<a id="fig-anim-export"></a>

## Saving an animation as video

The Save video button records what is on screen frame by frame into a WebM file with the browser's own recorder (no library; the file stays on the computer). The video plays at the speed chosen; it is made from the same drawing as the screen, so light and dark schemes carry over.
