---
stage: cooling
facts:
  Predicts: How a bend in a channel changes heat transfer and friction, and whether supercritical coolant loses heat transfer
  features: [H02]
  Known error: Within 20 % on nitrogen in curved channels. Reads the loss on the convex face 6 to 16 % too large
  Not covered: UNVALIDATED for liquid coolants. The demo engine lies outside the measured range
  Used in: "Off by default. Config `cooling[].curvature` and `screens.supercritical_regime`, `bsep run`"
  Code: "`bsep_sim/heat/curvature.py`, tests in `tests/test_heat_curvature.py`"
---
# Coolant curvature factor and supercritical regime check

A bend in a cooling channel changes how well the coolant takes up heat. So does a hot wall next to coolant above its critical pressure. This page covers a factor for the first and a check for the second.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

Both are off by default, and with them off no result changes. The curvature factor is used by the cooling march, the transient, the thermocouple reading, the 2-D wall cell and the jacket pressure drop of the test-day tools. The hand calculations are in `bsep handcalc CONFIG`, group "Cooling".

## Use

```yaml
cooling:
- curvature: taylor             # default: none
screens:
  supercritical_regime: true    # default: false
```

`bsep run config.yaml` writes the keys and flags below with the other results. From Python they are in `EngineResult.summary` and `.flags`, with the factor at each station in `res.regen.psi_floor` and the regime groups in `res.supercritical`.

| Key | Meaning |
|---|---|
| `c0_curv_h_factor_min`, `_max` | factor on the coolant h at the liner face of circuit 1's channels, over the stations |
| `c0_curv_f_factor_max` | largest factor on the friction factor |
| `c0_curv_active_fraction` | share of stations where the bend is strong enough to count |
| `sc_buoyancy_max`, `sc_buoyancy_over_limit` | largest \(B\) of Eq. (3), and that value over 10⁻⁵ |
| `sc_K_max`, `sc_K_heating_max` | largest acceleration parameter, all causes and heating alone |
| `sc_stations` | stations above the critical pressure |

In the app: Cooling, Inputs, Screens, rows Channel curvature and Supercritical regime. Results are on the card of the Screens branch.

## Curvature factor

A channel that bends throws its faster core flow toward the outside of the bend. Heat transfer rises on the concave face and falls on the convex one, and friction rises.

\[
\frac{h}{h_{straight}} = X^{\pm 0.05}, \qquad \frac{f}{f_{straight}} = X^{0.05}, \qquad X = Re_b \left( \frac{r}{R} \right)^2 \tag{1}
\]

The exponent of \(h\) is positive on the concave face and negative on the convex one. Friction rises for both senses of the bend. \(r\) is half the hydraulic diameter \(D_h\), \(R\) the radius of curvature of the path normal to the wall and \(Re_b\) the Reynolds number at the bulk temperature.

The heat transfer is from [@taylor1968method], Eqs 4 and 5, and the friction from [@taylor1970applications], both after [@ito1959friction]. \(X\) is held at 1 or above, so a nearly straight channel keeps the straight-channel values.

### Path curvature

For a channel at the angle \(\beta\) to the generatrix of the wall:

\[
k_n = \frac{\cos\phi \, \sin^2\beta}{r_{mid}} - k_m \cos^2\beta, \qquad k_m = \frac{r''}{(1 + r'^2)^{1.5}} \tag{2}
\]

\(\phi\) is the slope of the wall and \(r_{mid}\) the radius at the middle of the channel height. This is the definition of the [sector solver](fast-cht-sector.md).

- A helix on the barrel bends about the engine axis. The liner face is convex and **loses** heat transfer.
- The throat arcs bend the other way. An axial or shallow helical channel has a concave liner face there and **gains**. A steep helix cancels or reverses this.

### Where it applies

The factor multiplies h on the liner face only. The side walls keep the straight-channel h, because Taylor gives nothing for them. `h_c` in the results stays the straight-channel value. In the 2-D wall cell the closeout face takes the reciprocal. In the transient the factor acts in turbulent flow only.

### Check against curved-channel data

[@meyer1997effect], Figs 4a and 4b, measured gaseous nitrogen in 45 degree bends, aspect ratios 1 and 10, Reynolds numbers of 2.5 × 10⁵ to 1.6 × 10⁶, \(2R/D_h\) of 33 and 58. The values in `data/extracted/coolant/19970012643_fig4_curvature.csv` were read from the page image to about ±0.02. The model does not use them. Predicted factor over the middle of the measured range:

| Face | From mid-bend to the end | First quarter of the bend |
|---|---|---|
| concave | 0.94 to 1.08 | 1.20, 1.21 |
| convex | 0.84 to 0.94 | 0.88, 0.88 |

All 12 developed-bend values are within the 20 % Taylor states for about 90 % of his hydrogen data. The loss on the convex face is over-stated by 6 to 16 %, which raises the predicted wall temperature of a helical jacket. At the bend entry the gain on the concave face is over-stated by about 20 %, which Meyer also reports.

### Limits

- **Throat gain.** The throat arc is short, so a bend-entry error applies there and the predicted wall temperature is likely to be too low. Compare with `curvature: none` before taking credit for it.
- **Range.** The data are hydrogen and nitrogen at high Re. At the stations where the factor acts, the demo engine runs IPA at Reynolds numbers of 8 × 10³ to 7 × 10⁴ with \(2R/D_h\) down to 16, outside Meyer's range at every station. The run flag counts the stations inside that range.
- No upstream or downstream influence of a bend. Meyer saw the effect last 15 to 20 \(D_h\) past the bend.
- UNVALIDATED for liquid coolants. No uncertainty is attached.
- The [sector solver](fast-cht-sector.md) has its own switch for the same factor.

Seban and McLaughlin's and Mori and Nakayama's coil correlations give the mean over the whole tube wall. The liner heats one face, so the one-sided form is used. The papers themselves could not be read, and none of their constants are used.

### Demo engine (3 kN, 40 bar, 120 stations)

| Helix | Hot wall, none | Hot wall, taylor | Jacket drop, none | Jacket drop, taylor |
|---|---|---|---|---|
| 0° | 1202.5 K | 1186.5 K | 4.20 bar | 4.40 bar |
| 30° (as shipped) | 1163.5 K | 1157.8 K | 7.37 bar | 7.69 bar |
| 55° | 1082.8 K | 1087.7 K | 38.88 bar | 42.51 bar |

## Supercritical regime check

Above the critical pressure (47.6 bar for IPA) a heated wall layer is much lighter than the bulk. Two mechanisms can then weaken turbulence and heat transfer. This check reports their size at every station above the critical pressure. It changes no result.

\[
B = \frac{Gr}{Re_b^{2.7}}, \quad Gr = \frac{g \, \rho_b (\rho_b - \rho_m) D_h^3}{\mu_b^2}, \qquad\qquad K = \frac{\nu}{u^2} \frac{du}{ds} \tag{3}
\]

\(\rho_m\) is the mean density between the bulk temperature and that of the wetted wall, and \(s\) runs along the channel.

- Buoyancy \(B\): the effect on heat transfer stays under about 5 % below 10⁻⁵ ([@jackson1979influences], vertical tubes, taken from later papers that quote it). \(g\) is 1 g. In a tight helix the centrifugal acceleration is far larger than 1 g, and the curvature factor is the only account of it.
- Acceleration \(K\): given in total and for heating alone, with the change of area removed. **No verified limit for a heated channel is held**, so no verdict is given. [@ewen1977liquid] Eq 4 quotes 3.3 × 10⁻⁶ for nozzle boundary layers, shown for scale.

Demo engine: \(B\) is at most 5.6 × 10⁻⁷, which is 6 % of the limit, at the coolant inlet. \(K\) is at most 2.9 × 10⁻⁶ at x = 42 mm, nearly all from the narrowing channel. Heating alone gives 1.5 × 10⁻⁷.

The near-pseudo-critical bulk screen (Hendricks region IV) is separate, see [near-critical screening](heat-coolant-oxygen.md#near-critical-screening).

## Hand calculations

The bands were set before comparing. Demo engine with both options on (30°):

| Quantity | Hand route | Hand / sim |
|---|---|---|
| Factor at the throat | arc radius from the config in place of the wall profile | 1.005 |
| Factor at mid barrel | \(\sin^2\beta / r_{mid}\) | 1.000 |
| Jacket pressure drop | four segments with the friction factor by hand | 0.981 |
| Buoyancy group | trapezium-rule mean density | 1.014 |
| K from heating alone | expansion coefficient and heat uptake | 0.991 |

Two first attempts at the hand values fell outside their bands, and the hand method was at fault both times. A three-point mean density gave 1.21 for the buoyancy group, because density falls steeply near the pseudo-critical temperature. Averaging the two throat arcs at a station 0.1 mm past their joint gave 0.969 for the factor. The bands were not changed.

## References

<!-- references -->
