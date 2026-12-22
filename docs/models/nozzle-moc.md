# Bell contours: optimum, ideal and parabolic

`chamber.divergent` picks the shape of the bell. All of them have the same area ratio and the same length definition, `l_frac` x the length of a 15° cone.

| Value | Bell | Wall angles |
|---|---|---|
| `toc` | the contour with the greatest thrust for its length and exit radius (Rao 1958) | solved |
| `tic` | an ideal nozzle cut at the bell length | solved |
| `parabola` | Rao's parabola between two angles | given, or from [Rao's chart](#bell-angles) |
| `cone` | straight cone | `alpha_deg` |

`toc` and `tic` come from the method of characteristics (MOC). Code: `bsep_sim/geometry/rao.py`, `bsep_sim/geometry/moc.py`, `bsep_sim/geometry/bell_angles.py`. Tests: `tests/test_geometry_rao.py`, `tests/test_geometry_moc.py`.

![Characteristic nets of the cut ideal bell and of the optimum bell](img/bell_net.png)

Grey lines leave the throat arc, where the gas is turned outwards. Blue lines carry the turn back towards the axis, which the wall is shaped to absorb. The ideal bell absorbs all of it and would only be finished far downstream, so cutting it leaves the flow uneven. The optimum bell turns harder at the throat and spreads what is left over the dashed line D-E in the way that costs the least thrust. The app draws the same net over the nozzle section (`tools/plot_bell_net.py` draws this figure).

## Optimum bell

Rao's conditions hold along the last left-running characteristic, from a point D in the arc expansion to the lip E, with θ the flow angle, α the Mach angle, W the speed and y the radius:

- W cos(θ − α) / cos α is constant (his Eq. 12)
- y ρ W² sin²θ tan α is constant (Eq. 13)
- the mass flow through D-E equals that between the wall and D (Eq. 19)

A choice of D fixes both constants. The line is then drawn outwards until its mass flow is reached, which gives the lip. The two free choices, the end of the throat arc and the place of D, are solved for the wanted area ratio and length. The wall is the streamline from the end of the arc to E. Eq. 14 then gives the ambient pressure at which this exit radius is itself the best one for the length. It is reported with the result.

### Against Rao's own nozzles

Rao printed two nozzles for γ = 1.23, throat arcs 1.5 and 0.45 throat radii, in vacuum. He fixed the exit Mach number. Here only the area ratio and the length are given.

| | Nozzle A | Nozzle B |
|---|---|---|
| area ratio, length / throat radius | 19.36, 8.19 | 4.973, 2.94 |
| exit Mach, Rao / here | 3.50 / 3.497 | 2.60 / 2.601 |
| exit angle from his Eq. 16 / here | 13.22° / 13.26° | 17.63° / 17.69° |
| design ambient pressure / chamber pressure, Rao / here | 0 / −0.00002 | 0 / −0.0001 |
| largest difference in wall radius over his table | 0.012 | 0.006 |
| vacuum thrust coefficient, Rao / here / Euler solver | 1.7676 / 1.7422 / | 1.5829 / 1.5594 / 1.5585 |

His table prints a radius of 3.32 at x = 5.43 for nozzle A, between 3.16 and 3.95. That is a misprint for 3.62.

**His thrust coefficients are about 1.5 percent higher than these.** The contours agree, the thrust here closes between the wall and the control surface to 0.03 percent, and the [2-D Euler solver](fast-cfd.md) agrees with it to 0.06 percent, so the printed coefficients are taken to be the outliers. They were integrated by hand from a coarse net.

### Against the 2-D Euler solver

The demo engine's nozzle (area ratio 6, length 85 %), fine grid, `tools/validate_optimum_bell.py`, stored in `data/validation/optimum_bell_euler.csv`:

| Bell | λ, Euler | λ, MOC |
|---|---|---|
| optimum | 0.98624 | 0.98648 |
| parabola 24° / 9° (the demo engine's) | 0.98605 | |
| parabola with the chart angles | 0.98576 | |
| ideal, cut | 0.98571 | 0.98590 |

The independent solver ranks the optimum bell first. The whole spread is 0.0005 in λ, about 0.1 s of Isp, so at this size the shape matters little once the angles are sensible.

The efficiency chart used for parabolas (SP-125 Fig 4-12, [nozzle losses](nozzle-losses.md)) has one line for all area ratios at 85 and 100 % length. Against the 2-D Euler solver, on parabolas with the angles of Rao's chart (`data/validation/wall_flow_euler.csv`):

| Length | Area ratio | λ, chart | λ, Euler | Chart less Euler |
|---|---|---|---|---|
| 60 % | 10 | 0.9620 | 0.9618 | +0.0002 |
| 60 % | 20 | 0.9670 | 0.9691 | −0.0021 |
| 85 % | 6 | 0.9900 | 0.9865 | +0.0035 |
| 85 % | 20 | 0.9900 | 0.9924 | −0.0024 |
| 100 % | 8 | 0.9915 | 0.9944 | −0.0029 |
| 100 % | 15 | 0.9915 | 0.9956 | −0.0041 |

On the demo engine's own parabola the chart is 0.004 high. The result says this wherever the chart is used.

<a id="bell-angles"></a>

## Bell angles for a parabola

Leave `theta_n_deg` and `theta_e_deg` out and they are taken from Rao's chart (Huzel & Huang SP-125, Fig 4-14) for the area ratio and length in use. The chart covers area ratio 5 to 50 and length 60 to 100 %. Outside it the program stops and says so. It holds for throat arcs of 1.5 and 0.382 throat radii.

The five curves were traced by pixel at 14 area ratios (`data/extracted/nozzle/19710019929_Fig4-14_parabola_wall_angles_traced.csv`), read to about 0.2°. Values between are linear in the logarithm of the area ratio and in length.

The chart and the optimum bells solved here share no numbers. For γ = 1.25, area ratio 5 to 50 and length 70 to 100 %, the solved start angle is 0.7° below the chart on average and the exit angle 0.4° below, with a largest difference of 1.6° at area ratio 5. A parabola is not the exact contour, so its angles need not be the same.

## Ideal bell

`chamber.divergent: tic` draws the divergent as a truncated ideal contour (TIC). The method of characteristics (MOC) designs an ideal nozzle, which turns the flow back to uniform and axial at the exit. The TIC is that contour cut at the bell length.

### Method

The gas is calorically perfect with one γ, and the flow is irrotational and isentropic. The compatibility relations are those of Zucrow & Hoffman (*Gas Dynamics* Vol. 2, ch. 16) and Anderson (*Modern Compressible Flow*, sec. 11.13), written per unit dx so they stay finite where θ = μ:

- along C+ (dr/dx = tan(θ + μ)): d(θ − ν) = −sin μ sin θ / (r cos(θ + μ)) dx
- along C− (dr/dx = tan(θ − μ)): d(θ + ν) = +sin μ sin θ / (r cos(θ − μ)) dx

Each point is solved by an Euler predictor followed by three averaged corrector passes.

1. **Start line.** The net starts on the characteristic that leaves the wall at the throat and runs to the axis. The flow on it is the third-order transonic solution of Kliegel and Levine for a circular throat arc of radius R1, with the coefficients checked in [the derivation](../sources/nozzle/transonic-series-derivation.md). Everything ahead of this line is set by R1 alone, so the upstream throat radius now shapes the bell. It needs `r1_over_rt` of 0.6 or more. `moc_start: uniform` brings back the earlier start, uniform flow at M = 1.01 on the throat plane.
2. **Kernel.** The wall follows the downstream throat arc R2. The characteristic net is marched until the C− line from the latest wall point reaches the axis at the design Mach number M_D. That wall point ends the arc, and its angle is θ_max. The start line is refined until the arc carries at least 20 wall points.
3. **Turning region.** Between the kernel's last C− line and the C+ line of uniform flow at M_D, the wall is the streamline from the arc end, traced to the point where it is axial.
4. **Truncation.** The cut is at L = l_frac × the 15° cone length (Huzel & Huang Eq. 4-7), the same definition as the parabola, so the two can be compared at equal length. M_D is solved so the cut radius equals √ε r_t.
5. **Divergence efficiency.** λ is the vacuum thrust (start-line momentum and pressure, plus the wall-pressure integral) against the 1-D nozzle with the same mass flow and exit area: λ = (F_vac − p_e A_e)/(ṁ u_e), the SP-125 definition.

γ is the CEA frozen chamber value cp/(cp − R), the same γ the 2-D Euler check uses. `chamber.moc_gamma` overrides it.

### Hand checks

Two hand checks come from the method itself:

- **Mass.** Downstream of the last characteristic the flow is uniform at M_D. The ideal exit radius must therefore satisfy (r_E/r_t)² = Cd (A/A*)(M_D), with Cd the throat flow over the 1-D value.
- **Ideal-nozzle λ.** An untruncated ideal nozzle has λ = 1.

| Start of the net (γ 1.2115, M_D 3) | λ, ideal nozzle | Mass check |
|---|---|---|
| transonic, R1 1.5 | 0.99997 | −0.005 % |
| transonic, R1 4 | 0.99997 | −0.007 % |
| uniform at M 1.01 | 0.9990 | −0.19 % |

The flow carried by the transonic start line is itself a check: integrated along the line it gives the [discharge coefficient](nozzle-discharge.md) series, worked out separately, to 0.0002 at R1 1.5 and 0.0008 at 0.8.

With the uniform start the error on λ falls slowly with the grid:

| Grid (start line / turning region) | λ, ideal nozzle |
|---|---|
| 24 / 80 | 0.9982 |
| 48 / 160 (default) | 0.9990 |
| 96 / 320 | 0.9993 |

The MOC does not work for M_D below about 1.6, where the turning region is too short to trace. A rocket nozzle never needs that range: an area ratio of 1.5 or more already means M_D > 1.8.

A contour whose mass check misses by more than 0.5 % is refused, and the message names the design Mach number. This catches very short bells: in the QA sweep, l_frac 0.3–0.4 at ε 8–40 needed M_D 7–11 and missed by 0.6–2.8 %. A throat arc that would have to pass 60° is refused too.

### Against the 2-D Euler solver (TC-A)

These runs used the uniform start. The transonic start raises the λ of the MOC column by about 0.001, to within 0.0003 of the Euler solver.

Both contours are scored the same way: CEA 1-D, less the shape loss from the [2-D Euler solver](fast-cfd.md) on the fine grid, less the boundary-layer and kinetics losses. It also runs the cooling march on each contour. All cases use ε 7.5 and the same throat arc, 0.382 r_t.

| l_frac | Contour | Arc-end angle | Exit angle | Shape loss, s | λ Euler | λ MOC | Delivered Isp SL, s | Peak wall, K |
|---|---|---|---|---|---|---|---|---|
| 0.90 | parabola 23/5.5 | 23.0 | 5.5 | 2.290 | 0.9910 | | 253.94 | 1245.5 |
| 0.90 | TIC | 18.2 | 9.5 | 2.195 | 0.9914 | 0.9907 | 254.08 | 1245.5 |
| 1.00 | parabola 23/5.5 | 23.0 | 5.5 | 1.240 | 0.9952 | | 254.71 | 1244.6 |
| 1.00 | TIC | 17.5 | 7.3 | 1.216 | 0.9952 | 0.9945 | 254.76 | 1244.6 |
| 1.05 (TC-A) | parabola 23/5.5 | 23.0 | 5.5 | 0.932 | 0.9964 | | 254.87 | 1244.2 |
| 1.05 | TIC | 17.2 | 6.4 | 0.895 | 0.9965 | 0.9957 | 254.94 | 1244.1 |
| 1.15 | parabola 23/5.5 | 23.0 | 5.5 | 0.641 | 0.9975 | | 254.89 | 1243.1 |
| 1.15 | TIC | 16.9 | 4.8 | 0.477 | 0.9981 | 0.9974 | 255.07 | 1243.2 |

The MOC's own λ agrees with the Euler solver within 0.0008, inside the MOC grid error above. The two methods are independent: characteristics on one side, a finite-volume Euler solve with the real transonic throat on the other.

At TC-A's length the TIC delivers 0.07 s more than the parabola, with the same wall temperature and fuel margin. Its throat arc ends at 17.2° instead of 23°, so the turn after the throat is gentler.

The parabola rows at lengths other than 1.05 keep TC-A's 23°/5.5° angles. Those angles suit 1.05, so those rows are not the best parabola at their length.

## Boundary-layer allowance

The boundary layer pushes the core flow away from the wall by the displacement thickness δ*, so a nozzle works at a smaller area ratio than it is drawn with. When the losses are worked out, the result gives δ* at the throat and exit and the effective area ratio ((r_e − δ*_e / cos θ_e) / (r_t − δ*_t))².

| Demo engine | |
|---|---|
| δ* at the throat, exit | 0.020 mm, 0.33 mm |
| area ratio, drawn and effective | 6.00, 5.89 |

`bsep export CONFIG --displacement`, or the export with the boundary-layer allowance in the app, moves the wall out by δ* measured normal to it. The core flow then sees the designed contour. The thickness is that of the [boundary-layer loss](nozzle-losses.md) (Bartz 1955, turbulent from the injector face, no measured check on a LOx/IPA engine) and is **UNVALIDATED**. Printing tolerance is usually larger than the throat value.

Checks: a cone with a given displacement is moved by δ* / cos θ, and taking the boundary layer of the displaced wall away again returns the designed contour within 0.05 percent.

## Sources

G. V. R. Rao, *Jet Propulsion* 28(6):377, 1958 ([notes](../sources/nozzle/rao1958.md)). J. R. Kliegel and J. N. Levine, *AIAA J.* 7(7):1375, 1969 ([notes](../sources/nozzle/kliegel-levine1969.md)). Huzel and Huang, NASA SP-125, Figs 4-12 to 4-14. Rao's 1960 paper on the parabola is not held.
