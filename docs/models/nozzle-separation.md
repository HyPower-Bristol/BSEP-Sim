---
stage: nozzle
facts:
  Predicts: Whether the flow leaves the nozzle wall at a given outside pressure, where, and the thrust and side load that follow
  features: [E08, E09]
  Known error: Separation pressure within 4.5 % on cones and 26 % on bells, on average
  Not covered: UNVALIDATED for thrust with separated flow, for side loads, and for small cooled bells with LOx and IPA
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

The [extension study](nozzle-extension.md) reports the side load. `separation_location(..., criterion="stark")` tries another criterion from Python.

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

None of this is a validation. Against two values from [@stark2010beitrag] the calculated peak was 1.07 and 0.48 times the measured one, and it came at the wrong pressure ratio. Use the number as an order of magnitude.

## What is missing

- Any separation data for LOx and IPA, or for a small cooled bell
- A measured thrust with separated flow
- A wall pressure from a viscous calculation

## References

<!-- references -->
