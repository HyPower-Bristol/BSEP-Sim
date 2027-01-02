---
stage: cooling
facts:
  Predicts: Hot-wall and coolant-side wall temperature, heat flux, and coolant temperature and pressure along the engine, in steady firing
  features: [H01, H03, E04]
  Known error: Over-predicted the coolant temperature rise on every engine fire it was compared with, by 1.3 to 3.1 times on four engines from 2026
  Not covered: Wall temperature has not been compared with a fired engine. UNVALIDATED
  Used in: "[Cooling stage](../guide/cooling.md), `bsep run`, `bsep report`, `bsep fire`"
  Code: "`bsep_sim/heat/regen.py`, `bsep_sim/geometry/contour.py`, `bsep_sim/materials/liner.py`, `bsep_sim/materials/in718.py`, tests in `tests/test_heat_regen.py`"
---
# Regenerative cooling: geometry, wall and coolant march

The coolant enters the jacket at one end and is followed station by station to the other. At each station the model finds the wall temperature at which the heat arriving from the gas equals the heat crossing the liner and the heat taken by the coolant. The coolant then moves on, warmer and at lower pressure.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<figure class="plot" markdown>
![Hot-wall, coolant-side wall and coolant temperature along the demo engine](../img/figures/regen-demo.svg){.diagram}
<figcaption>The march on the demo engine, <code>configs/demo_3kN_40bar.yaml</code>. The coolant enters at the nozzle exit, on the right, and leaves at the injector. These temperatures are UNVALIDATED.</figcaption>
</figure>

<a id="march"></a>
## Equations

### Wall heat balance

All three heat flows are written per metre of engine and per channel. \(T_{wg}\) is found with Brent's method so that they agree.

\[
Q' = q(T_{wg}) \, \frac{2 \pi r}{n} \tag{1}
\]

\[
Q' = \frac{2 \pi k}{n \ln\left( (r + t)/r \right)} \, (T_{wg} - T_{wc}) \tag{2}
\]

\[
Q' = h_c \, (T_{wc} - T_b) \, (w + 2 \eta h) \tag{3}
\]

Equation 1 is the gas side, by default the [Bartz equation](heat-gas-side.md). Equation 2 is exact radial conduction through the liner, with \(k\) at the mean wall temperature. Equation 3 is the coolant side. The ribs act as fins with an insulated tip at the closeout.

\[
\eta = \frac{\tanh(mL)}{mL}, \qquad m = \sqrt{\frac{2 h_c}{k b}}, \qquad L = h \tag{4}
\]

For a helical channel at angle \(\alpha\) to the wall generatrix, the width and rib normal to the channel are \(w \cos\alpha\) and \(b \cos\alpha\), and the channel length per metre of wall is \(1/\cos\alpha\).

### Coolant

\[
dH = \frac{Q'}{\dot m_{ch}} \, ds \tag{5}
\]

\[
dp = -\frac{f}{D_h} \frac{G^2}{2 \rho} \, ds - G \, du, \qquad u = \frac{G}{\rho} \tag{6}
\]

The Darcy friction factor \(f\) is that of [@colebrook1939turbulent], in the form given by [@majumdar2016generalized], Eq. 23. The energy and momentum equations are integrated with a predictor and corrector step (Heun). The corrector is iterated to 10⁻⁸, and the step is halved up to eight times if it does not converge.

The coolant coefficient \(h_c\) comes from the correlation chosen in the config. `dittus_boelter` is [@dittus1930heat]. `spencer_rousar` is Eq. 7 of [@spencer1977supercritical] for [supercritical oxygen](heat-coolant-oxygen.md).

### Symbols

| Symbol | Meaning | Unit |
|---|---|---|
| \(Q'\) | heat flow per metre of engine, per channel | W/m |
| \(q\) | gas-side heat flux | W/m² |
| \(T_{wg}\), \(T_{wc}\), \(T_b\) | hot-wall, coolant-side wall and bulk coolant temperature | K |
| \(r\), \(t\) | gas-side wall radius and liner thickness | m |
| \(n\) | number of channels at the station | none |
| \(k\) | liner conductivity | W/(m K) |
| \(h_c\) | coolant heat transfer coefficient | W/(m² K) |
| \(w\), \(h\), \(b\) | channel width, channel height and rib width | m |
| \(\eta\), \(m\), \(L\) | fin efficiency, fin parameter and fin length | none, 1/m, m |
| \(\alpha\) | channel angle to the wall generatrix | rad |
| \(H\) | coolant specific enthalpy | J/kg |
| \(\dot m_{ch}\) | coolant flow in one channel | kg/s |
| \(s\) | distance along the channel | m |
| \(G\), \(\rho\), \(u\) | coolant mass flux, density and speed | kg/(m² s), kg/m³, m/s |
| \(f\), \(D_h\) | Darcy friction factor and hydraulic diameter | none, m |
| \(p\) | coolant pressure | Pa |

<a id="contour"></a>
### Contour

The march runs on a contour made of a cylinder, a chamber arc, a convergent cone, two throat arcs and a divergent section, following [@huzel1971design], pp. 89 to 91. The divergent is one of four shapes, or an [imported wall](contour-import.md).

| `chamber.divergent` | Shape |
|---|---|
| `cone` | cone with the length of Eq. 4-7 in that book |
| `parabola` | parabola through the end of the throat arc and the exit, with the wall angles `theta_n_deg` and `theta_e_deg` at its ends. Its length is `l_frac` times that of a 15° cone |
| `tic` | [truncated ideal contour](nozzle-moc.md) by the method of characteristics |
| `toc` | [optimum bell](nozzle-moc.md#optimum-bell) by the same method |

The two parabola angles are inputs. Leave both out and they are taken from [Rao's chart](nozzle-moc.md#bell-angles), for area ratios of 5 to 50. The cylinder length is solved so that the chamber volume matches `l_star`.

<a id="smooth-channels"></a>
### Channel roughness and the pressure drop

Roughness Ra becomes friction through ks/D_h = 18 Ra/D_h − 0.05 (Stimpson et al. 2016, Eq. 9). Below Ra/D_h = 0.0028 this gives a perfectly smooth wall. Compared with water flow measured in 45 printed channels of 2.5 to 3 mm (P. R. Gradl, dissertation, TU Delft and NASA MSFC, 2025, [NTRS 20250001477](https://ntrs.nasa.gov/citations/20250001477), Tables 7.5 and 7.6, Fig 12.3), the pressure drop reads low or high depending on which roughness is entered:

| Roughness entered (`cooling.ra_kind`) | Channels | Pressure drop, predicted over measured |
|---|---|---|
| Sa over the surface, no filter (`areal`) | 45 | from 0.96 to 2.62, medians 1.43 as built to 2.07 polished |
| Sa over the surface, 0.8 mm filter (`areal_filtered`) | 45 | from 0.70 to 1.50, 1.14 in the median as built, 6 channels below 0.8 |
| the same, Sa/D_h below 0.0044 | 25 | median 0.91, from 0.70 to 1.47 |
| the same, above 0.0044 | 20 | median 1.24, from 0.85 to 1.50 |
| Ra along a line, 0.8 mm filter (`line`), Ra/D_h below 0.0044 | 26 | median 0.75, from 0.57 to 0.99 |
| the same, above 0.0044 | 19 | median 1.01, from 0.77 to 1.19 |
| none, a smooth wall | 45 | median 0.45, from 0.22 to 0.99, 0.26 in the median as built |

- **Which one the model takes is open.** Stimpson fitted Eq. 9 to a roughness of the surface from an optical profilometer, with the waviness removed and no cut-off given. That lies between the two areal values, so the drop can read low or high: from 0.70 for the lowest channel with the filter to 2.07 in the median of the polished ones without it. Ra along a line is 1.5 to 4.2 times smaller than the unfiltered Sa on these channels, and with it the drop reads lower still.
- **The flag.** A circuit with a station below Ra/D_h = 0.0044 gets the flag "JACKET PRESSURE DROP CAN READ LOW OR HIGH". The flag gives the pressure drop of the circuit, and what it would be at the median and at the lowest ratio of its kind of roughness. A kind that is not given takes the ratios of the line roughness, the lowest. A line roughness, or no roughness at all, reads "CAN READ LOW". An areal roughness without a filter gets no flag from Sa/D_h = 0.0039 up, because no channel was below 0.96. Under that it is smoother than any channel of the comparison, and the flag takes the lowest ratios of all kinds. A sand-grain `roughness` does not go through Eq. 9. It gets the flag below 0.0008 of the channel size. The measured friction of 44 of the 45 channels stands for more than that.
- **Nothing stated against a smooth wall stated.** The demo engine has a jacket drop of 2.56 bar with no roughness and with a drawn wall of Ra 1.6 µm, since both count as smooth. The first can be any printed wall, so up to 2.56 × (1/0.22 − 1) = 9.1 bar more is stated. The second is known to be smooth, and 2.56 × (1/0.57 − 1) = 1.9 bar more is stated.
- **Above the limit.** From Ra/D_h = 0.0044 up there is no flag. The lowest channel still counts: 0.77 along a line or for a kind that is not given, 0.85 with the filter. The demo engine at Ra 10 µm has 7.4 bar, and 7.4 × (1/0.77 − 1) = 2.2 bar more is held against the spare pressure.
- **`as_built.roughness_kind`** says the same for a measured engine. The march does not depend on either.
- **Where it goes.** The report, the datasheet, the cooling page, studies, sensitivity, throttle map, fire, plan, envelope, cold flow and feed budget. A measured jacket pressure drop in the as-built hardware file replaces the model's, and then the test-day results carry no flag.
- **Spare pressure.** `fuel_jacket_dp_add_median` and `fuel_jacket_dp_add_max` (`ox_…` for a LOX jacket) hold the pressure that the median and the lowest ratio would add. A spare supply pressure smaller than the second is not a clear pass:

| Where | A smaller spare pressure reads |
|---|---|
| Cooling page | Check |
| `bsep fire`, plan, envelope | caution |
| Study, optimiser | within the limits but NOT CHECKED |
| Report | REVIEW |
| Datasheet | NOT A CLEAR PASS |

- **By hand**, LOX/methane example, no roughness set: 17.7 bar at the lowest ratio is 17.7/0.22 = 80.5 bar, 63 bar more. The spare fuel pressure is 6.3 bar. As-built channel AB-57 at 0.095 kg/s: Re = 39,000, Haaland gives f = 0.0219 for a smooth wall against 0.0857 measured on a size of 2.233 mm, so the ratio is 0.0219/2.433 × 2.233/0.0857 = 0.23.
- **What the source does not cover.** The channels were built vertically by powder-fed deposition in NASA HR-1, and the flow was water at Reynolds numbers of 17 000 to 123 000. A machined channel is smooth, and the comparison says nothing about it. No constant of the model is changed. The [comparison](../verification/printed-channel-friction.md) has its own page.

<a id="coolant-reynolds-number"></a>
### Coolant Reynolds number

The coolant correlations are for turbulent flow. The march uses them at any Reynolds number. Below their range no number changes, and the coolant side reads **NOT CHECKED**.

| Correlation | Lowest Reynolds number | Basis |
|---|---|---|
| Dittus-Boelter | 10,000 | tube measurements in NACA Report 1020, pages 349 and 350 [@humble1951measurements] |
| Spencer-Rousar | 180,000 | lowest of the held oxygen tests |

The report measured the same form of the equation. It found that the data follow the line above about 10,000 and fall below it under that value. The real coefficient there is lower than the correlation gives, and the wall is hotter. The report used air, with a Prandtl number of about 0.7 and properties at the wall temperature. The march uses liquids with properties at the bulk temperature. No measurement for IPA, ethanol or RP-1 at this limit is held.

The result gives `coolant_Re_min`, `coolant_Re_min_x_mm`, `coolant_not_checked_stations` and `coolant_not_checked_at_hottest`. A fire, a plan or an envelope cell with such a station reads unvalidated. A study counts such a design as within the limits but NOT CHECKED, and the report and the datasheet have a row for it.

It happens at the cold inlet of the jacket, because IPA at 293 K is 4.7 times as viscous as at 350 K. In the public designs with IPA, ethanol or RP-1 the lowest value is 2,600 to 5,300, over 13 to 28 % of the stations. The demo engine has about 4,800. The hottest point of the wall is above 10,000 in all but one of them. Below 2,300 the flow is laminar, and the coefficient of the march can be several times too high. The [transient model](transient-regen.md) has the laminar and transition branches.

## Assumptions and valid range

| Assumption | Consequence |
|---|---|
| Steady state | start-up and shutdown are in the [transient model](transient-regen.md) |
| Radial conduction only | no heat spreads around or along the liner. [Axial conduction](heat-survival-screens.md) is available as a screen |
| Ribs are one-dimensional fins | the corner between liner and rib is not resolved. The hot face reads low where ribs are wide or the coolant coefficient is high. The limit checks [add it](heat-wall-section.md#the-hot-wall-against-its-limit). The [wall section](heat-wall-section.md) gives the 2-D value beside it |
| Friction is fully developed | entrance effects are left out |
| Channel curvature and the rib shadow do not change \(h_c\) | this is the default. `curvature: taylor` adds a [factor for the bend](heat-coolant-curvature.md) |
| The coolant stays single phase | the run stops with an error if the bulk coolant boils |

The software reports a design it cannot solve. If the coolant reaches two-phase conditions the run stops. If the pressure collapses or the channel chokes, the error names the local pressure, temperature, density and speed.

Several inputs leave their validated range in ordinary designs, and the run lists each one as a flag.

- IPA conductivity is validated from 293 to 323 K at 0.1 MPa.
- IPA viscosity is validated up to 403 K.
- The IPA equation of state ends at 600 K, and the coolant-side wall is often hotter.
- Above its critical pressure IPA passes through a region at about 495 K where [@hendricks1970survey] reports that Dittus and Boelter does not correlate.
- No limit is held for coking or decomposition of IPA at the wall.

Water and ethanol coolants use the same correlation. Wall superheat above saturation is flagged for them. Boiling at the wall and the critical heat flux are left out unless you choose [`liu_winterton`](heat-flow-boiling.md). Water needs an explicit `mdot` and `p_in`.

<a id="wall-material-in718"></a>
### Liner conductivity

The liner is chosen by material and condition, and conditions are never blended. Conductivity is linear between table points. Outside the table the end value is held and the station is flagged. The data are in `bsep_sim/tables/materials/`. Sources and caveats are in the [liner material notes](../sources/materials-liners.md).

<a id="other-liner-conditions-validation-only"></a>

| `liner` | Condition and source | Data span, K |
|---|---|---|
| `IN718` (default) | wrought and aged, [@sweet1987in718] | 298 to 993 |
| `IN718_wrought_Haynes` | wrought, Haynes H-3055D typical values, heat treatment not stated. Within −4.8 to +1.8 % of Sweet from 25 to 700 °C | 298 to 1273 |
| `AlSi10Mg_LPBF_asbuilt_0deg`, `_90deg` | printed, as built, Kim 2021 | 298 to 473 |
| `AlSi10Mg_LPBF_annealed500C` | after a 500 °C cycle, Yang 2018 | 223 to 773 |
| `AlSi10Mg_LPBF_stressrelief270C_RT` | 270 °C for 2 h, Van Cauwenbergh 2021 | room temperature |
| `CuCrZr_LPBF_asbuilt_RT`, `_solution_aged_RT`, `_direct_aged_RT` | printed, by heat treatment | room temperature |
| `CuCrZr_wrought_SAA` | wrought, ITER grade, from a secondary source | 293 to 623 |
| `GRCop42_LPBF_HIP` | printed and HIP, Chen 2023 | 298 to 973 |
| `GRCop84_wrought` | Ellis 2000 | 296 to 1173 |
| `OFHC_wrought` | NASA/TM-2005-213566, Fig. 10 | 200 to 775 |
| `Haynes282_wrought_twostepaged` | wrought, solution annealed and aged in two steps, Haynes H-3173F | 293 to 1273 |
| `Haynes230_wrought_solutionannealed` | wrought, solution annealed, Haynes H-3000 | 293 to 1273 |

The default IN718 fit is \(k = 11.45 + 1.156 \times 10^{-2}\,T + 7.72 \times 10^{-6}\,T^2\) in W/(m K), with \(T\) in °C from 25 to 720 °C. The paper gives a repeatability of 0.8 % and reports that heat treatment alone moves \(k\) by up to 10 %. Printed IN718 is not covered by either IN718 table, so its conductivity is UNVALIDATED.

## Use in the software

One entry in the `cooling` list is one coolant circuit.

| Config field | Meaning |
|---|---|
| `coolant` | `IPA`, `LOX`, `WATER`, `ETHANOL`, `METHANE` or `RP1` |
| `n_channels`, `width`, `height`, `wall` | channel count, and the section at the chamber, throat and exit |
| `helix_deg`, `helix_points` | constant or varying channel angle |
| `split_outside` | splits each channel in two outside the throat region |
| `layout`, `passes`, `direction` | single pass, up and back, or several passes, and the flow direction |
| `p_in` | jacket inlet pressure. `null` solves it from the pressure the injector needs |
| `T_in`, `flow_fraction` | inlet temperature and the share of the propellant in the jacket |
| `ra` or `roughness` | measured Ra of a printed channel, or an equivalent sand-grain roughness |
| `correlation` | `dittus_boelter`, `spencer_rousar`, or `liu_winterton` for a coolant that [boils at the wall](heat-flow-boiling.md) |
| `n_stations` | number of stations, 150 by default |

The results are `T_wg_max`, `T_wc_max`, `q_max`, `Q_jacket` and the coolant outlet state in `summary.json`, and every station in `stations.csv`. The [cooling page of the user guide](../guide/cooling.md) explains what to do with them.

Cooling > Channels > Split compares a jacket with and without `split_outside` at the same pressure drop. The channel depth away from the throat is scaled until the two drops match (`heat/layouts.py`). 

### Split and merge loss

Where `split_outside` changes the channel count, the total flow area doubles or halves, because every branch has the full channel width. The march recovers the pressure of that step without loss, and then takes off \(\Delta p = K_1 \rho u_1^2 / 2\), with 1 the upstream side. \(K_1\) is from the GFSSP v6 manual ([NTRS 20160005401](https://ntrs.nasa.gov/citations/20160005401), sections 3.1.7.7 and 3.1.7.8, after Hooper 1988), with \(r = A_1/A_2\):

| Step | Re above the limit | Re at or below it | Limit |
|---|---|---|---|
| merge, \(r>1\) | \((0.6+0.48f)\,r(r-1)\) | \((1.2+160/Re)(r^2-1)\) | 2,500 |
| split, \(r<1\) | \((1+0.8f)(1-r)^2\) | \(2(1-r^2)\) | 4,000 |

Eq 39 is printed in the manual with its bracket squared, which grows without bound for a large contraction, so Hooper's form without the square is used. The two agree at \(r = 2\), the value of a channel split. By hand at \(f = 0.03\): a split loses 1.024 x 0.25 = 0.256 upstream velocity heads, a merge 0.6144 x 2 = 1.229. The abrupt step is the worst case, and no channel measurement is held: UNVALIDATED. Results of every design with `split_outside` changed when this was added: the jacket pressure drop rises. The `..._dp_split` entry of the summary gives the amount.

### Finding the inlet pressure
<a id="finding-the-inlet-pressure-and-refusing-a-jacket-that-cannot-work"></a>

With `p_in: null` the inlet pressure is found from what the injector needs. The search tries 5, 10, 20 and so on up to 320 bar above it until the march passes the flow. It then closes in on the outlet pressure. A jacket that cannot work is refused in three stages.

1. **Fit.** Channels wider than their pitch are named with the station, before any march.
2. **Least friction.** The drop cannot be lower than the friction of a straight channel at an infinite Reynolds number, with the density of cold coolant at the highest pressure, less the dynamic pressure at the inlet. When this uses up the highest pressure the design is refused with the number. Lower steps that it uses up are skipped. It lies below the march's own drop in 400 random channels (`tests/test_review_round2.py`).
3. **Coarse marches.** After a first march that fails, the next steps run on 30 stations. The full march runs at the step they find, or once more at the highest step before the design is refused.

The steps are the same as without these stages, so an engine that solves gives the same result to the last digit. The tests are in `tests/test_fast_reject.py`.

## Verification

These are in `tests/test_heat_regen.py` and `tests/test_geometry_contour.py`.

| Check | Result |
|---|---|
| Constant properties: \(T_b = T_d - (T_d - T_{in}) \exp(-UA' s / (\dot m c_p))\), with \(T_d\) the driving temperature and \(UA'\) the three paths in series | within 10⁻⁴ of the rise |
| Order of accuracy | second order, error ratio 4.0 ± 15 % per halving of the step |
| Heat into the coolant against its enthalpy rise | within 10⁻¹² |
| Pressure drop of an incompressible, unheated channel | within 10⁻⁶ |
| Colebrook friction for a smooth pipe at a Reynolds number of 10⁵ | 0.0180 |
| Cone length and exit radius against Eq. 4-7 | exact |
| Wall angle across every junction of the contour | continuous within 1° at 200 points per segment |
| Parabola exit angle | within 0.1° |
| Volume of a cylinder and cone against the exact value | within 10⁻⁶ |
| L* recovered from the solved cylinder length | within 10⁻⁴ |

## Validation

### Four engines, blind

The march was run on engines from the 2026 Race to Space season with the as-built geometry and measured flows, before looking at the coolant data. It over-predicted the coolant temperature rise by 1.31 to 3.10 times and was never low. Only this range is published, because the data belong to the teams. With the data files present, a report applies the range to your wall as the [residual band](design-report.md#residual-band). The files are not in the public repository, so there that section reads "Not evaluated".

### Engine 4 hot fires

The march over-predicts the coolant temperature rise by 2.2 to 7.1 times, depending on how the gas temperature is corrected for incomplete combustion. That engine reached only 70 to 73 % of ideal c*, so it does not validate the march. Details are on [Engine 4 hot fires](../verification/e4-regen.md).

### Gas side alone

The same direction of error appears when [Bartz is compared with calorimeter data](../verification/bartz-calorimeter.md), with no jacket involved.

### What has not been validated

No fired engine has given a wall temperature to compare with. The hot-wall temperature is UNVALIDATED.

## References

<!-- references -->

<a id="e4-ael-hot-fires-against-the-march-toolse4_regen_casepy-datavalidatione4_regen_casecsv"></a>
## Change history

| Date | Change |
|---|---|
| December 2026 | A 5 kN exercise with LOx and IPA jackets was removed. It extrapolated the IN718 fit above 993 K and its wall temperatures were far outside every model's range. |
| December 2026 | The Engine 4 comparison moved to its own validation page. |
| 17 December 2026 | The default IN718 liner holds its end value above 993 K. Earlier runs extrapolated the fit, which read 10 to 25 % high, so their wall temperatures were 7 to 35 K too low. |
