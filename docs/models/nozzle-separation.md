---
stage: nozzle
facts:
  Predicts: Whether the flow leaves the nozzle wall at a given outside pressure, where, and the thrust and side load that follow
  features: [E08, E09]
  Known error: Separation pressure within 4.5 % on cones and 26 % on bells, on average
  Not covered: UNVALIDATED for thrust with separated flow, for side loads, where the published screen is up to 57 times too low and the ceiling is compared with four nozzles only, and for small cooled bells with LOx and IPA
  Used in: "[Nozzle stage](../guide/nozzle.md), [throttle map](engine-throttle.md), [test mode](test-day.md)"
  Code: "`bsep_sim/nozzle/separation.py`, `performance.py` and `sideload.py`, tests in `tests/test_nozzle_separation.py`"
moved:
  equations: [separation-state-and-location]
  thrust: [sea-level-performance]
  side-load: [side-load-screening]
  what-is-missing: [open]
---
# Flow separation and side loads

A nozzle that expands the gas well below the outside pressure cannot keep the flow on its wall. The outside air pushes in, the flow comes off, and it does so unevenly, which pushes the nozzle sideways. An engine passes through this state each time it starts at sea level.

<figure markdown>
![Separation pressure against Mach number for three criteria and for fired nozzles](../img/figures/separation.svg){.diagram}
<figcaption>Wall pressure at which the flow separated on fired nozzles, against three criteria. Drawn from <code>data/validation/nozzle_separation_hotfire_residuals.csv</code>.</figcaption>
</figure>

## Equations

### Criteria

Each criterion gives the wall pressure at which the flow separates, \(p_{sep}\), as a share of the outside pressure \(p_a\).

| Name in the code | \(p_{sep}/p_a\) | Range | Source |
|---|---|---|---|
| `schmucker`, the default | \((1.88 M - 1)^{-0.64}\) | \(M\) 1 to 5 | [@schmucker1984flow] |
| `stark` | \(1/M\) | \(M\) 2.4 and above | [@stark2010beitrag] |
| `summerfield` | 0.4 | \(M\) 2.84 to 3.36 | as given in [@schmucker1984flow] |
| `schilling` | \(0.583 \, (p_c/p_a)^{-0.195}\) | none stated | as given in [@schmucker1984flow] |
| `kalt_badal` | \(\frac{2}{3} (p_c/p_a)^{-0.2}\) | \(p_c/p_a\) 5 to 230 | [@kalt1965conical] |
| `morrisette` | \(1.082 - 0.363 M + 0.0386 M^2\) | \(M\) 2.4 to 4.5 | [@morrisette1978turbulent] |

The Mach number follows from the wall pressure.

\[
M = \sqrt{ \frac{2}{\gamma - 1} \left[ \left( \frac{p_c}{p} \right)^{(\gamma-1)/\gamma} - 1 \right] } \tag{1}
\]

The flow separates where the wall pressure along the nozzle falls to the criterion.

### Thrust

With full flow \(C_F = C_{F,vac} - p_a \varepsilon_e / p_c\). With separated flow the wall beyond the separation point sits close to the outside pressure [@kalt1965conical].

\[
F = p_c A_t C_{F,i} + 0.55 \, (p_i + p_{0.95}) (A_{0.95} - A_i) - p_a (0.975 A_{0.95} + 0.025 A_e) \tag{2}
\]

\[
\varepsilon_{0.95} - \varepsilon_i = \begin{cases} (\varepsilon_i - 1)/2.4 & \varepsilon_i \le \varepsilon_e/1.6 + 0.38 \\ (\varepsilon_e - \varepsilon_i)/1.45 & \text{otherwise} \end{cases} \tag{3}
\]

### Side load

[@schmucker1984flowb] treats the separation line as moving back and forth by a length \(\Delta l\), further on one side than on the other.

\[
\Delta l = \frac{K_{fl} \, r_t \, (p_w/p_c)}{\dfrac{d(p_w/p_c)}{d(x/r_t)}} \left[ 1 - \frac{\left( 1 + \frac{\gamma-1}{2} M^2 \right) \frac{1.2}{\gamma}}{(1.88 M - 1) M} \right]^{-1}, \qquad F_{sl} = 2 r K_g \, \Delta l \, p_a \left( 1 - \frac{p_i}{p_a} \right) \tag{4}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(p_c\), \(p_a\), \(p_w\) | chamber, outside and wall pressure | Pa | design, wall pressure from 1-D flow |
| \(M\), \(\gamma\) | Mach number at the wall, ratio of specific heats | none | Eq. (1), CEA |
| \(\varepsilon\), \(A\) | area ratio, area. The marks are \(i\) at separation, \(e\) at the exit and 0.95 where the wall reaches 0.95 \(p_a\) | none, m² | contour |
| \(C_{F,i}\) | vacuum thrust coefficient at the separation point | none | CEA |
| \(K_{fl}\) | size of the pressure fluctuation, 0.05 | none | the source, from J-2D starts |
| \(K_g\) | how lopsided the separation is. 1 is the worst case, 0.3 to 0.4 the effective one | none | the source |

### Ceiling of one-sided separation

`side_load_ceiling` takes one-sided separation at its worst. It is compared with [four nozzles](#more-nozzles), which does not prove a bound. From the separation point to the exit, one half of the wall is at ambient pressure and the other half still has the attached flow, at the 1-D wall pressure p_w:

F = ∫ 2 r (p_a − p_w) dx, from x_sep to x_exit

The factor 2 r is the projected width of half the circumference. No constant is fitted. `start_ramp` gives both loads over the chamber pressures of a start.

`bsep sideload CONFIG`, or **Side load at start** on the Nozzle page. For the demo engine at sea level the ceiling is 230 N at 2 bar, 101 N at 9.7 bar and zero from 16.2 bar, where the nozzle flows full. These are the largest values within the range. The ceiling still rises towards lower pressures, and below 2 times ambient the criterion does not hold, so the first moments of a start are NOT CHECKED. A chamber pressure below that is refused.

Just before the nozzle flows full the screen is above the ceiling: Eq. 21 moves the separation point by a length that no longer fits inside the nozzle.

By hand, a 15° cone from a 10 mm to a 20 mm radius with p_w = 0 is 37.32 mm long, so F = p_a × 2 × 15 mm × 37.32 mm = 113.4 N at 101325 Pa. The test takes the wall pressure away and gets the same.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| The wall pressure comes from 1-D flow | it is too low in the wide part of a bell, so the predicted point of separation is too far upstream |
| One \(\gamma\), chosen to match the exit pressure of CEA | |
| Eq. (2) was derived for cones | its use on bells is untested |
| Eq. (4) looks at a steady moment | it is not a calculation of the start |
| Wall cooling has no effect | one source found the pressure 5 to 10 % lower with a cold wall, and another found no change |

On a nozzle with 68 wall taps at area ratios of 100 to 1,000 [@jankovsky1999high] the 1-D wall pressure was 42 to 71 % too low. A pressure from a better flow solution can be passed in as `wall_pressure=`.

## Use in the software

`bsep run` reports the exit pressure over the separation pressure as `pe_over_psep`. Above 1 the nozzle flows full. NASA SP-8120 asks for a margin of 20 % [@nasa1976liquid], so aim for 1.2 or more. The demo engine has 2.72 at 40 bar and reaches 1 at a chamber pressure of 16.8 bar.

`bsep sideload CONFIG` gives the side load over a start. The [extension study](nozzle-extension.md) reports it too. `separation_location(..., criterion="stark")` tries another criterion from Python.

## Verification

Every criterion was checked by hand and against images of the printed equations, and a figure of the Stark thesis was recomputed. Thrust is continuous where separation starts, and with full flow it equals the value from CEA.

Two sources needed a correction. The oblique-shock relation printed as Eq. 24 of [@lawrence1967symmetrical] disagrees with exact theory, and the form that agrees to nine digits is used. The Schmucker criterion is in the 1984 translation, and it is missing from the 1974 report [@schmucker1974status] that surveys often cite for it.

<a id="results"></a>
<a id="data-and-pre-registered-protocol"></a>
## Validation

### Fired nozzles

[@schmucker1974status] lists 124 measurements on fired cones and bells. The data were split before any error was worked out. One set of bells chose the default criterion, and another was kept back to test it.

| Criterion | Cones, 76 rows | Bells used to choose, 23 rows | Bells kept back, 24 rows |
|---|---:|---:|---:|
| Schmucker | 4.5 % | 19.4 % | 26.1 % |
| Stark | 14.0 % | 20.8 % | 23.3 % |
| Schilling | 11.0 % | 22.6 % | 23.8 % |
| Kalt-Badal | 4.6 % | 24.2 % | 26.0 % |
| Morrisette | 12.9 % | 11.3 %, 11 rows | 23.3 % |
| Summerfield | outside its range | 51.5 %, 4 rows | 50.2 %, 10 rows |

These are mean absolute errors in the separation pressure. Schmucker had the lowest error on the first set of bells among criteria that covered at least 15 rows, which was the rule. It was drawn through these same data, so its result here does not count as an independent test.

- **Full-size bells** of the J-2 and RL-10 engines are within 3 %.
- **Small models** of the J-2 and SSME bells separated at a pressure 24 to 34 % lower than predicted. A small engine may therefore flow full below the pressure the software gives, which makes the prediction cautious.
- **No criterion is clearly best on bells.** Run `stark` beside the default for a middle estimate.
- **The place of separation** is predicted too early on bells, at an area ratio 36 to 50 % too small.

Nine firings at sea level at area ratios of 4 to 10.7 all flowed full, and no criterion predicted otherwise.

### Side loads

The published screen, Eq. (4), failed this comparison. Against three small nozzles it is up to 20 times too low at the pressure ratio of the measurement. The ceiling lies above all eight of these readings. It also lies above the four of a [fourth nozzle](#more-nozzles). It must not be read as an estimate.

Every held reading, at its own pressure ratio (`tools/validate_nozzle_sideload.py`, stored in `data/validation/nozzle_sideload_readings.csv`). The first two nozzles are from Stark 2010, the third is cone A-1 of [Lawrence](../sources/nozzle/19680006505.md).

| Nozzle | Throat radius | p_c/p_a | Measured | Screen, Eq. 21 | Ceiling |
|---|---|---|---|---|---|
| ideal contour, cold nitrogen | 10 mm | 5 | 25 N | 1.3 N | 821 N |
| | | 26 | 40 N | 6.7 N | 603 N |
| | | 35 | 51 N | 9.0 N | 530 N |
| | | 55 | 10 N | 15 N | 383 N |
| ideal contour, LOx and hydrogen | 25.3 mm | 10 | 250 N | 15 N | 6255 N |
| | | 55 | 830 N | 100 N | 3576 N |
| | | 80 | 200 N | 169 N | 2301 N |
| 9° cone, air | 5.2 mm | 2.95 | 4.3 N | 0.33 N | 88 N |

The screen must not be used as the load at a given pressure: seven of eight readings are above it. Its largest value over a start is within a factor of about two for the two Stark nozzles. The measured load is 3 to 23 % of the ceiling. Eight readings from three nozzles give no factor to design with, and none is offered. Stark's cold stand pressure is not stated and is taken as 1 atm. The pressure ratio of the cone is worked back from the printed momentum.

The largest load of the screen over a whole start was 1.07 and 0.48 times the largest one measured by [@stark2010beitrag], at the wrong pressure ratio.

<a id="more-nozzles"></a>

### Side loads on more nozzles

The plan was written on 2026-12-22, before any load was read from the reports below. The three nozzles above were known when the ceiling was built, so they do not test it.

| Choice | Value |
|---|---|
| Reports | Ruf, McDaniels and Brown 2010 (NASA Marshall, NTRS 20100017649), Brown, Ruf and McDaniels 2009 (NTRS 20090023551), Baars and others 2012 (NTRS 20120014182), and any other that prints a side load in newtons with the nozzle size and the pressure ratio |
| Quantity | sideways force on the nozzle wall at its own pressure ratio, or the largest one over a start. A bending moment counts only when the report gives its lever arm |
| Left out | loads printed without a scale |

| Check | Limit |
|---|---|
| Ceiling of one-sided separation against each measured load, at the same pressure ratio | the ceiling is above every load |
| Largest value of the published screen over a start against the largest measured load | between 0.5 and 2 times, for every nozzle |

One nozzle has a scale. It is a [thrust-optimised bell](../sources/nozzle/20120014182.md) in cold gas with a throat radius of 19 mm and an area ratio of 38. The first report divides its loads by their own maximum. The second prints no nozzle size. The bell was measured with a bending moment 280 mm ahead of the throat, so the moments of the calculated loads about that point are compared. The wall angles are not printed, and a wide range of them gives the two ends of the ceiling.

The report multiplies all its strain-gauge data by \((p_c/p_a) \, p_{atm} / p_0\), its Eq. (1), with \(p_{atm}\) = 1 atm and \(p_0\) = 9.2 atm. That turns the reading at the low pressure of the vacuum chamber into one at sea level. The ceiling is worked out at the pressure of the test, so the printed moments are divided by that factor first.

| p_c/p_a | Flow behind the separation | Largest moment as printed | Factor | As measured | Ceiling | Measured over ceiling |
|---|---|---:|---:|---:|---:|---:|
| 25 | free | 708 N m | 2.72 | 261 N m | 832 to 957 N m | 0.27 to 0.31 |
| 30 | back on the wall | 324 N m | 3.26 | 99 N m | 675 to 783 N m | 0.13 to 0.15 |
| 40 | back on the wall | 327 N m | 4.35 | 75 N m | 479 to 565 N m | 0.13 to 0.16 |
| 50 | back on the wall | 602 N m | 5.43 | 111 N m | 362 to 435 N m | 0.25 to 0.31 |

The first check **passes** for this nozzle, the only one with a scale. The ceiling now lies above twelve readings of four small nozzles. That does not prove a bound. Where the flow comes back to the wall behind the separation it can press on it harder than ambient air does, and the ceiling leaves that out.

The second check is NOT CHECKED, because the report holds the pressure ratio still and has no start. At its four pressure ratios the screen gives less than 5 N m, which is 16 to 57 times too low.

!!! note "Correction, 2026-12-23"
    An earlier version of this section compared the printed moments with the ceiling without the factor of Eq. (1). It said that the ceiling was exceeded at a pressure ratio of 50. That was wrong.

## What is missing

- Any separation data for LOx and IPA, or for a small cooled bell
- A measured thrust with separated flow
- A wall pressure from a viscous calculation

## References

<!-- references -->
