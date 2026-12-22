---
stage: nozzle
about:
  Code: "`bsep_sim/geometry/moc.py`"
  Tests: "`tests/test_geometry_moc.py`"
---
# Bell contour by the method of characteristics

Setting `chamber.divergent: tic` draws the divergent as a truncated ideal contour (TIC). The method of characteristics (MOC) designs an ideal nozzle, which turns the flow back to uniform and axial at the exit. The TIC is that contour cut at the bell length.

## Method

The gas is calorically perfect with one γ, and the flow is irrotational and isentropic. The compatibility relations are those of Zucrow & Hoffman (*Gas Dynamics* Vol. 2, ch. 16) and Anderson (*Modern Compressible Flow*, sec. 11.13), written per unit dx so they stay finite where θ = μ:

\[
C^+: \quad \frac{dr}{dx} = \tan(\theta + \mu), \qquad d(\theta - \nu) = -\frac{\sin \mu \sin \theta}{r \cos(\theta + \mu)} \, dx
\]

\[
C^-: \quad \frac{dr}{dx} = \tan(\theta - \mu), \qquad d(\theta + \nu) = +\frac{\sin \mu \sin \theta}{r \cos(\theta - \mu)} \, dx
\]

Each point is solved by an Euler predictor followed by three averaged corrector passes.

1. **Start line.** At the throat plane, the flow is uniform and parallel at M = 1.01. This is an assumption: the curved sonic line is not modelled. Its effect is the throat discharge coefficient, already a separate model ([nozzle discharge](nozzle-discharge.md)).
2. **Kernel.** The wall follows the downstream throat arc R2. The characteristic net is marched until the C− line from the latest wall point reaches the axis at the design Mach number \(M_{D}\). That wall point ends the arc, and its angle is \(\theta_{\mathrm{max}}\). The start line is refined until the arc carries at least 20 wall points.
3. **Turning region.** Between the kernel's last C− line and the C+ line of uniform flow at \(M_{D}\), the wall is the streamline from the arc end, traced to the point where it is axial.
4. **Truncation.** The cut is at L = \(l_{\mathrm{frac}}\) × the 15° cone length (Huzel & Huang Eq. 4-7), the same definition as the parabola, so the two can be compared at equal length. \(M_{D}\) is solved so the cut radius equals \(\sqrt \varepsilon \, r_t\).
5. **Divergence efficiency.** λ is the vacuum thrust (start-line momentum and pressure, plus the wall-pressure integral) against the 1-D nozzle with the same mass flow and exit area: \(\lambda = (F_{vac} - p_e A_e)/(\dot m u_e)\), the SP-125 definition.

γ is the CEA frozen chamber value cp/(cp − R), the same γ the 2-D Euler check uses. `chamber.moc_gamma` overrides it.

## Hand checks

Two hand checks come from the method itself:

- **Mass.** Downstream of the last characteristic the flow is uniform at \(M_{D}\). The ideal exit radius must therefore satisfy \((r_E/r_t)^2 = (A/A^*)_{M_D} / (A/A^*)_{1.01}\). The net matches within 0.4 % for γ 1.15–1.4 and \(M_{D}\) 2–4.
- **Ideal-nozzle λ.** An untruncated ideal nozzle has λ = 1. The net gives the following, so its numerical error on λ is about 0.1 % at the default grid:

| Grid (start line / turning region) | λ, ideal nozzle |
|---|---|
| 24 / 80 | 0.9982 |
| 48 / 160 (default) | 0.9990 |
| 96 / 320 | 0.9993 |

The MOC does not work for \(M_{D}\) below about 1.6, where the turning region is too short to trace. A rocket nozzle never needs that range: an area ratio of 1.5 or more already means \(M_{D}\) > 1.8.

A contour whose mass check misses by more than 0.5 % is refused, and the message names the design Mach number. This catches very short bells: in the QA sweep, \(l_{\mathrm{frac}}\) 0.3–0.4 at ε 8–40 needed \(M_{D}\) 7–11 and missed by 0.6–2.8 %. A throat arc that would have to pass 60° is refused too.

## Against the 2-D Euler solver (TC-A)

Both contours are scored the same way: CEA 1-D, less the shape loss from the [2-D Euler solver](fast-cfd.md) on the fine grid, less the boundary-layer and kinetics losses. It also runs the cooling march on each contour. All cases use ε 7.5 and the same throat arc, 0.382 \(r_{t}\).

| \(l_{\mathrm{frac}}\) | Contour | Arc-end angle | Exit angle | Shape loss, s | λ Euler | λ MOC | Delivered Isp SL, s | Peak wall, K |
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

