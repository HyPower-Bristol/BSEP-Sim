# Fast conjugate channel solver (3-D metal, 1-D coolant)

**Code:** `bsep_sim/cfd/cht_sector.py`. Server task `cht_sector` in `bsep_sim/server/cfd_tasks.py`.
**Tests:** `tests/test_cfd_cht_sector.py`.
**Verification scripts:** `tools/validate_cht_sector.py` (Windows CHT comparison), `tools/cht_sector_handcalc.py` (hand calculation), `tools/cht_sector_fe2d_check.py` (independent 2-D finite-element check), `tools/plot_cht_sector.py` (figures). Results in `data/verification/cht_sector/`.

**Status:**
- **Held out against the Windows OpenFOAM channel CHT of the final E5 channel** (`split65_2p3x` fine and coarse mesh, `split65_jpl_silica30` coarse mesh), same inputs, nothing tuned. Hot-wall temperature: mean error +11 to +15 K (1.3 to 1.7 %) for the Bartz x 0.247 case and -7 K (-0.6 %) for the silica case over x = -20 to +10 mm. Peak hot-wall temperature 22 to 34 K low (2.1 to 2.9 %), at a station 1.6 to 6.7 mm away from the CFD peak. Coolant temperature rise within 0.2 K, hot-face heat within 0.6 %, pressure drop -5.5 % to +2.9 %.
- **The coolant-side coefficient is the weak part.** Channel-floor temperature is off by +13 to +21 K (Bartz case) and -34 K (silica case) on average, and the sign changes between the two gas sides. A sharp local rise of 20 to 30 K in the CFD hot wall at x = 0 to +1 mm is not reproduced. See Limits.
- **Discretisation:** grid-converged to about 1 K in hot-wall peak between the 0.10 mm and 0.05 mm grids; against an independent 2-D finite-element solution of the same section the hot-wall mean differs by +10 K and the heat by -0.6 %.
- **Path-curvature option (`curvature=True`, off by default):** the published Ito/Taylor factor, evaluated once against these three cases. It moves the peak hot wall closer (-7 / -11 / -17 K) and the silica floor mean from -34 K to +10 K, and doubles the hot-wall mean bias of the Bartz case (+15 K to +30 K). It stays off. See Path curvature.
- **Whole jacket:** `solve_jacket` chains one sector solve per section between the channel splits. E5 injector face to nozzle exit in 41 s (`fast`, 750 000 cells). Only the section between the splits was compared with CFD.
- **Time on an M2:** E5 window x = -22.5 to +20.5 mm, `fast` 6 s (168 000 cells), `standard` 25 to 32 s (570 000 cells), `fine` 143 s (1.7 million cells).

## What it solves

One helical channel of a regenerative jacket and the metal around it, over a window of engine stations where each channel is a single channel (outside the E5 split region the sector solver does not apply).

- **Frame.** The wall is unrolled flat. `s` runs along the channel in the coolant direction, `n` across it, `z` off the hot face. The point (s, n) lies at meridian arc `m = m_in - s cos(b) + n sin(b)`, `b` the channel angle to the generatrix at the coolant face. One pitch is solved. The neighbouring channel at the same engine station is the same field shifted by `P tan(b)` along `s`, joined as a periodic link. The hot-face loading `h_g(m)` is a function of the station only, so on the unrolled wall it varies across the pitch as well as along the channel, which is why a section normal to the channel is not at one engine station.
- **Grid.** Cartesian in (s, n, z). The `n` spacing is scaled per layer so the pitch follows the radius (a wedge, as the metal has more width at the closeout than at the hot face). Channel section: width, height, gable (one value or two facet angles), corner fillet, liner, closeout. The area is `w h` for any gable angle (area-preserving pentagon), as in the Windows mesh.
- **Cut cells.** The gable facets, the fillets and any floor or ceiling that does not fall on a grid plane cut cells. The signed distance to the filleted section is exact. A cell next to the coolant has the true wetted area (each exposed face is weighted by the component of the unit wall normal along that face, which gives the exact length of an inclined staircase) and the true normal distance from the cell centre to the wall, so a flat wall at any height is exact in one dimension. Partly filled cells scale their conductances by the metal fraction.
- **Conduction.** Steady, `k(T)` from the caller (Picard iteration, Jacobi-preconditioned CG). Hot face `q = h_g (T_drive - T_wall)`, with `h_g` and `T_drive` given along the engine. The outer wall and the two window planes are adiabatic.
- **Coolant.** Bulk enthalpy marched along the channel with the heat the metal gives up in each slab. Face coefficient from Gnielinski (1976) with Petukhov friction, times the Sieder-Tate factor `(mu_b / mu_wall)^0.14` with the wall viscosity taken at the local wall surface temperature. The same coefficient is used on every wetted face. Friction from Petukhov (1970), pressure drop from the momentum balance of the 1-D march (friction plus acceleration). Properties from an isobaric table (`FluidTable`), built from any coolant object of the engine or from a CSV.
- **Constants.** Published values only: 0.14 (Sieder and Tate), the Gnielinski and Petukhov forms. Nothing was adjusted to the Windows runs. `mu_exp` is an input; setting it to 0 gives bulk properties only and is reported below as a sensitivity.
- **Path curvature (option).** A helical channel on a surface of revolution is a curved duct. Taylor (NASA TM X-52437, 1968, hydrogen in curved tubes) modifies the straight-tube Nusselt number with the factor of Ito (1959): `[Re (r/R)^2]^0.05` on the concave side, the reciprocal on the convex side (`r` the tube inside radius, `R` the radius of curvature, Re bulk). The solver uses `r = Dh/2` and `R = 1 / |k_n|`, with `k_n` the normal curvature of the surface along the channel path, `k_n = -k_m cos^2(b) + (cos(phi) / r_mid) sin^2(b)` (`k_m` the meridian curvature, positive when the profile bends away from the axis, `phi` the wall slope, `b` the channel angle to the generatrix, `r_mid` the radius of the channel mid-height). Where the centre of curvature lies on the gas side (all of E5: k_n = 42 to 77 1/m, R = 13 to 24 mm) the liner face is convex and the closeout face concave. The factor is applied to each wetted cell in proportion to the share of its coolant face that looks up (floor) or down (roof); side faces are not changed. `X = Re (r/R)^2` is held at 1 or above, so a straight channel gets no factor. Limits of the source: hydrogen and round tubes, symmetric heating. Taylor does not say how the factor splits over a rectangular section.

```python
from bsep_sim.cfd import cht_sector as cs
case = cs.from_engine(result, window_mm=(-22.5, 20.5))      # SectorCase from an engine result (h_g_eff frozen from the 1-D march)
res = cs.solve(case, "fast", progress=lambda f, msg: ..., check=lambda: ..., return_field=True)
res.summary          # T_wg_max, x_T_wg_max, T_floor_max, T_out, dp_window, Q_hot, Q_cool, heat_balance, cells, solve_seconds, converged
res.stations         # 1 mm bins: x, T_wg_mean/max/min, T_floor_mean/max/min, T_wetted_mean, q_hot, T_b, p, h_c_floor_basis, h_c_wetted
cs.hot_wall_map(res, nx, nc)                                 # T and q on x by fraction-of-pitch
cs.section(res, x)                                           # normal section at a station: n, z, T (NaN in the coolant), outline, bulk T
```

`SectorCase` can also be built by hand (arrays of `x`, `r_hot`, `h_ch`, `h_g`, a driving temperature, geometry, mass flow, inlet state, a `FluidTable` and `k_wall(T)`); `tools/validate_cht_sector.py::pack_case` does that for the Windows pack. A channel optimiser only needs `SectorCase`, `solve` and `res.summary` / `res.stations`.

![Throat section and hot-face map](img/fast_cht/section_map.png)

E5 final channel, `split65_2p3x` inputs. Left: normal section at the throat, one pitch. Right: hot-face temperature over one circumferential pitch against x; the helical channel runs steeply across the map.

## Verification

Every row is code minus reference. Nothing is tuned.

### Against the Windows OpenFOAM channel CHT

The Windows runs (OpenFOAM chtMultiRegionSimpleFoam, k-omega SST, 1.3 million fluid cells on the fine mesh, `data/verification/coolant_cht_final/results/`) were given `send/`: the hot-side `h_g_eff(x)`, `T_drive`, the channel geometry, the mass flow per channel, the inlet state, the measured Haynes IN718 conductivity and the 76 bar IPA table. The sector solver is run with exactly those, plus the stated geometry (65 deg to the generatrix, 9 channels, 1.5 mm wide, gable 38.72 deg, 0.2 mm corners, liner 0.8 mm, closeout 1.0 mm). The solver's pressure-drop and temperature outputs were not compared with any CFD number before the first run. The default `mu_exp = 0.14` was fixed before the comparison.

**Scalars.** `standard` grid, `data/verification/cht_sector/scalars.csv`.

| Quantity | CFD fine | code | code - CFD fine | CFD coarse | code - CFD coarse |
|---|---|---|---|---|---|
| `split65_2p3x` peak hot wall [K] | 1061.5 at +0.49 mm | 1039.5 at -1.10 mm | -22.0 | 1065.7 at +0.47 mm | -26.1 |
| coolant outlet [K] (inlet 304.3) | 326.60 | 326.54 | -0.06 | 326.64 | -0.11 |
| hot-face heat [W] | 2222.0 | 2212.8 | -9.2 (-0.4 %) | 2217.7 | -4.9 (-0.2 %) |
| pressure drop over the window [Pa] | 188 223 | 177 960 | -10 263 (-5.5 %) | 184 706 | -6 746 (-3.7 %) |
| highest channel-floor face [K] | 670.6 | 628.5 | -42.2 | 681.1 | -52.7 |

| Quantity | CFD coarse | code | code - CFD |
|---|---|---|---|
| `split65_jpl_silica30` peak metal hot face [K] | 1173.4 at +0.47 mm | 1139.6 at -6.21 mm | -33.8 |
| coolant outlet [K] (inlet 312.55) | 342.38 | 342.22 | -0.17 |
| hot-face heat [W] | 3101.0 | 3118.1 | +17.2 (+0.6 %) |
| pressure drop [Pa] | 163 039 | 167 746 | +4 707 (+2.9 %) |
| highest channel-floor face [K] | 754.2 | 782.2 | +28.0 |

The highest floor face is a single-face maximum and moved by 21 K between the `fast` and `standard` grids in the silica case, so it is not a useful comparison. The CFD peak sits at x = +0.5 mm, where the CFD hot wall rises against the solver (see Limits); the solver peak lies 1.6 to 6.7 mm upstream on a flatter profile.

**By station.** 1 mm bins of the CFD (`profile_floor_*.csv`, `hotwall_*.csv`); the solver is binned the same way. The CFD README advises x = -20 to +19 mm and calls x > +10 mm inlet-affected, so the first row of each pair is the usable range. `data/verification/cht_sector/summary.csv` holds every row.

| Case, mesh | Range [mm] | Hot wall mean, bias / MAE / max [K] | Floor mean, bias / MAE / max [K] | h_c floor basis, bias / MAE [%] | h_c wetted, bias [%] | T_b MAE [K] |
|---|---|---|---|---|---|---|
| `2p3x`, fine | -20..+10 | +15.3 / 17.6 / 28.9 | +20.9 / 25.6 / 45.3 | -7.9 / 9.7 | -18.4 | 0.3 |
| `2p3x`, fine | -20..+19 | +20.5 / 22.2 / 53.4 | +27.5 / 31.1 / 56.7 | -10.2 / 11.6 | -19.8 | 0.3 |
| `2p3x`, coarse | -20..+10 | +11.2 / 14.2 / 25.8 | +12.5 / 20.5 / 40.2 | -4.8 / 8.0 | -16.2 | 0.3 |
| `silica30`, coarse | -20..+10 | -6.8 / 8.5 / 45.0 | -34.4 / 34.4 / 98.3 | +11.5 / 11.5 | -5.5 | 0.4 |
| `silica30`, coarse | -20..+19 | 0.0 / 11.8 / 50.0 | -24.3 / 30.0 / 98.3 | +8.1 / 9.9 | -7.5 | 0.5 |

The bias of the hot-face heat flux is -1.1 % to +0.4 %, which follows from the imposed law `h_g (T_drive - T_wall)` and the hot-wall temperature. Bulk temperature is within 1.2 K at every bin.

![Station comparison](img/fast_cht/stations.png)

Upper row: hot-wall mean (solid) and maximum (dashed) from the CFD (black) and the solver (red), channel-floor mean in grey (CFD) and blue (solver). Lower row: code minus CFD. The vertical line marks x = +10.5 mm.

**Pattern of the error.**
- The solver's coolant coefficient does not respond to wall temperature the way the CFD's does. Going from the Bartz x 0.247 gas side to the hotter silica gas side (both coarse mesh) the CFD floor-basis coefficient at x = -6 mm stays at 34.7 and 34.8 kW/m2K; the solver's rises from 32.2 to 36.8 kW/m2K because the Sieder-Tate factor grows with the wall-to-bulk viscosity ratio. That is why the floor temperature is high in one case and low in the other.
- With `mu_exp = 0` (bulk properties only) the hot-wall mean bias is +81 K (fine), +77 K (coarse) and +58 K (silica), so the wall-viscosity factor is needed and over-corrects in the hot case.
- Downstream of the throat (x = +3 to +19 mm, 3 mm high channel) the solver floor coefficient is 10 to 20 % below the CFD in the Bartz case, the hot wall 20 to 50 K high.

### Path curvature option

Declared before it was run: the option becomes the default only if the hot-wall mean bias and MAE both improve in all three cases. They do not, so `curvature` defaults to false. Same inputs, `standard` grid, range x = -20 to +10 mm, code minus CFD (`data/verification/cht_sector/summary_curv.csv`, `scalars_curv.csv`).

| Case, mesh | Hot wall mean bias / MAE [K], off | on | Floor mean bias / MAE [K], off | on | Peak hot wall [K], off | on |
|---|---|---|---|---|---|---|
| `2p3x`, fine | +15.3 / 17.6 | +29.7 / 30.1 | +20.9 / 25.6 | +54.5 / 54.5 | -22.0 | -7.2 |
| `2p3x`, coarse | +11.2 / 14.2 | +25.7 / 26.6 | +12.5 / 20.5 | +46.0 / 46.4 | -26.1 | -11.3 |
| `silica30`, coarse | -6.8 / 8.5 | +10.6 / 14.2 | -34.4 / 34.4 | +9.8 / 24.3 | -33.8 | -17.1 |

Pressure drop and outlet temperature are unchanged to 0.1 % and 0.3 K. The factor lowers the liner-face coefficient by about 19 % at E5 (X = 80 to 95) and raises the closeout face by the same ratio; the peak improves because the wall at the throat gets hotter, the mean worsens because the Bartz case is already hot on average. The curvature varies smoothly through the throat (R = 13 mm at -3 mm, 21 mm at +1 mm), so the option does not produce the local coefficient drop the CFD shows at x = 0 to +1 mm; the factor goes the other way there. Neither setting is a good coolant-side model. The option stays available for the channel optimiser to test with its own data.

### Hand calculation

`tools/cht_sector_handcalc.py` does not import the solver. A 1-D composite wall at each station along the centre line (liner conduction `q t / k`, straight-fin lands with adiabatic tip, same Gnielinski and Sieder-Tate forms, Petukhov friction) marched from the inlet with the table `h(T)`; the CFD's Re_Dh at x = -10 mm (21 586 fine mesh) is reproduced by the solver at 21 578, with a section area of 2.2252 mm2 against 2.2258 in the Windows mesh.

| Quantity | hand | solver | solver - hand |
|---|---|---|---|
| `2p3x` hot wall at x = -10 / -3 / 0 / +10 mm [K] | 923.3 / 1016.0 / 1023.2 / 837.9 | 944.5 / 1023.5 / 1027.3 / 866.9 | +21.1 / +7.5 / +4.2 / +29.0 |
| `2p3x` floor wall at the same stations [K] | 582.7 / 620.5 / 624.8 / 616.8 | 573.3 / 614.7 / 618.4 / 616.9 | -9.4 / -5.9 / -6.4 / +0.1 |
| `2p3x` coolant outlet [K] | 326.93 | 326.54 | -0.39 |
| `2p3x` pressure drop [Pa] | 178 387 | 177 960 | -427 |
| `2p3x` hot-face heat [W] | 2239.0 | 2212.8 | -26.2 |
| `silica30` hot wall at the same stations [K] | 1093.0 / 1118.3 / 1113.5 / 1012.9 | 1112.0 / 1126.8 / 1117.9 / 1052.9 | +19.0 / +8.5 / +4.4 / +40.0 |
| `silica30` coolant outlet [K] / pressure drop [Pa] | 342.89 / 168 147 | 342.22 / 167 746 | -0.68 / -402 |

The solver is 4 to 9 K hotter than the 1-D hand model at the throat and 19 to 40 K hotter at x = -10 and +10 mm. The 1-D model holds the liner under a land at the floor temperature; in 3-D the hot face above a land is farther from the channel and the heat spreads sideways first. The effect grows with the land width: 1.1 mm at the throat, 2.4 mm at +10 mm. Outlet temperature, pressure drop and heat agree to 0.4 %, 0.3 % and 1.2 %.

### Independent 2-D finite-element check

`tools/cht_sector_fe2d_check.py`. Straight cylinder (r = 10 mm, constant height, constant `h_g`), coolant mass flow large enough that the bulk temperature stays at the inlet value, `k` constant, `mu_exp = 0`, so the problem does not change along the channel. The solver's own face coefficient (145 kW/m2K at that flow) is applied on the coolant side of a scikit-fem solution on 19 076 gmsh triangles of the exact filleted gable and wedge pitch.

| Grid | Hot wall mean, code | FE | difference | Heat per metre of channel, code | FE | difference |
|---|---|---|---|---|---|---|
| `fast` | 860.2 K | 848.3 K | +11.8 K | 29 029 W/m | 29 239 W/m | -0.72 % |
| `standard` | 858.6 K | 848.3 K | +10.3 K | 29 057 W/m | 29 239 W/m | -0.62 % |

The coefficient is high on purpose, so the test sees the conduction and cut-cell treatment and not the coolant film.

### Grid convergence and closure

E5 `split65_2p3x` window: peak hot wall 1039.51 / 1039.52 / 1038.69 K for `fast` / `standard` / `fine`, coolant outlet 326.58 / 326.54 / 326.51 K, pressure drop 179.4 / 178.0 / 177.6 kPa. Heat closure (hot-face heat against coolant-face heat) 2e-8, enthalpy rise against that heat 4e-16. The weighted wetted area is 1.02 (`fast`), 1.015 (`standard`) and 1.011 (`fine`) of the exact section perimeter: the cut-cell weights overstate the wetted area by about 1.5 % at `standard`.

## Whole jacket

`jacket_windows(res)` lists the sections between the channel splits (E5: the single-channel section -23.8 to +22.2 mm, and the two-branch sections either side), highest x first. `solve_jacket(res, quality)` solves them in the coolant direction. Each section is a `from_engine` case with `n_channels * branches` channels and `mdot / (n * branches)` per channel; the outlet temperature and pressure of one section are the inlet of the next. The planes between sections are adiabatic and the first and last 1 to 2 mm of each section are affected by that cut. `from_engine` refuses a window that crosses a split.

E5 `configs/e5_60bar_2kN_65split_90bar.yaml`, `fast` (`data/verification/cht_sector/jacket_e5_*.csv`, `tools/cht_jacket_coupled_report.py`):

| Section [mm] | Channels | Cells | Time [s] | Peak hot wall [K] | Coolant out [K] | dp [kPa] |
|---|---|---|---|---|---|---|
| +22.2 to +50.3 | 18 | 85 000 | 4.9 | 990 | 311.6 | 13.1 |
| -23.8 to +22.2 | 9 | 184 000 | 12.0 | 1158 | 344.3 | 172.4 |
| -252.2 to -23.8 | 18 | 479 000 | 24.2 | 1192 | 496.9 | 73.5 |

The whole chain takes 41 s. Against the 1-D march of the same config: heat 230.2 against 227.3 kW (+1.3 %), coolant outlet 496.9 against 494.8 K, hot-wall mean 44 K below the march, peak 1192 against 1207 K. The peak of the first and last section sits at the section end, so it includes the cut-plane effect. Pressure drop is 259 kPa against 930 kPa in the march: the march uses the roughness model for the as-printed Ra of 13.5 um (Darcy f = 0.104 at Re 20 000) and the sector solver is smooth (f = 0.026), as the Windows CFD was. `SectorCase.friction` takes a callable if a rough-wall value is wanted. Heat transfer is smooth-wall too.

No section other than the one between the splits has been compared with CFD, and no rough-wall CFD exists to compare with.

## Limits

- **No split or manifold flow.** Each window is one section between splits. The split and merge, manifolds, dead-ends and channel faults are not modelled, and heat does not cross the planes between sections.
- **Coolant side.** One uniform coefficient on every wetted face from a straight-duct correlation. There is no corner enhancement, no curvature (Dean) or secondary-flow effect, no roughness, no entrance effect and no heat-transfer deterioration near the pseudo-critical temperature. In the CFD the floor coefficient drops by about 10 % between x = -3 and 0 mm (coarse mesh, both cases), and the hot-wall mean ends up 20 to 26 K (Bartz case) and 38 to 45 K (silica case) above the solver at x = 0 to +1 mm. The cause was not established and the solver does not reproduce it. The Sieder-Tate factor is the published liquid form; it is not validated for IPA at 76 bar with a wall above the pseudo-critical temperature, which is where the sign of the error changes.
- **Gas side is an input.** `h_g_eff(x)` is frozen from the 1-D march (or given) and does not respond to the wall temperature, as in the Windows runs. Errors in the gas side go straight into the temperatures.
- **Properties.** One pressure per run (the window mean). The IPA table above 600 K is the direct model's extrapolation; viscosity is not validated above 403 K and conductivity above 323 K.
- **Geometry.** Constant channel angle and liner thickness in the window (`from_engine` raises otherwise). Curvature enters through the wedge pitch and the channel path factor only; the unrolled wall ignores the metric terms of the cone. The window planes are adiabatic cuts; the first and last 1 to 2 mm of the window are affected, and the Windows data advise x > +10 mm as inlet-affected for the same reason.
- **Face maxima.** A single-face maximum (hot wall or floor) depends on the grid at the 10 to 20 K level; use the bin means for comparisons.
- Windows other than -22.5 to +20.5 mm were not run against any CFD. Time scales with window length (41 s for the whole E5 jacket at `fast`).
- **Resolved cross-section coolant model: not built.** A perimeter-resolved coefficient would move heat between the faces but the face-average level would still come from the correlation, so the 5 to 18 % level error in the coefficient would remain. It needs a resolved reference (the Windows fields, or a published rectangular-duct dataset at this Re and property ratio) to be worth building.

## Server task `cht_sector`

`tier3.run_task("cht_sector", cfg, params, ctx)`. Reports progress through `ctx.progress`, checks cancel through `ctx.check()` between outer iterations (the worker raises on the cancel flag), calls `ctx.own_progress()` after the cooling march.

Params: `window_mm` `[lo, hi]` (default -22.5..20.5, clipped to the circuit span minus 2.5 mm and to the split region), `quality` `"fast"` (default) or `"standard"`, `sections_mm` (up to 6 stations, default `[-10, 0, 10]`), `nx`, `nc` (hot-wall map grid, default 120 x 48), `mu_exp` (default 0.14).

Result (`task = "cht_sector"`):

| Key | Content |
|---|---|
| `window_mm`, `quality`, `flags` | window used; `NOT_CONVERGED` if the outer iteration did not reach 0.05 K |
| `summary` | `T_wg_max`, `x_T_wg_max` (m), `T_wg_max_binned`, `T_floor_max`, `T_in`, `T_out`, `dp_window` (Pa), `Q_hot`, `Q_cool` (W per channel), `heat_balance`, `enthalpy_check`, `cells`, `grid`, `outer_iterations`, `converged`, `solve_seconds`, `section_area_mm2`, `wetted_check` |
| `stations` | arrays on 1 mm bins: `x_mm`, `T_wg_mean`, `T_wg_max`, `T_wg_min`, `T_floor_mean`, `T_floor_max`, `T_wetted_mean`, `q_hot_MW_m2`, `T_b`, `p_bar`, `h_c_floor_basis`, `h_c_wetted` |
| `march` | the 1-D cooling march at the same stations: `x_mm`, `T_wg`, `T_wc`, `T_b`, `h_c`, `q_MW_m2`, `peak_T_wg` |
| `hot_map` | `x_mm` (nx), `c` (nc, fraction of one circumferential pitch), `T` and `q_MW_m2` as (nx, nc) arrays, NaN where the window plane cuts the sector |
| `sections` | per requested station: `x_mm`, `n_mm` (nn x ny), `z_mm` (ny), `T` (nn x ny, NaN in the coolant), `outline_mm` (closed polygon of the coolant region, n and z), `T_bulk` |
| `basis` | one-line statement of the model and where it is validated |

`cht_sector` also takes `curvature` (bool, default false).

### Task `cht_jacket`

Params: `quality` fast|standard, `nx` (default 80) and `nc` (default 32) per section, `mu_exp`, `curvature`. About 45 s on E5. Result: `summary` (`T_wg_max`, `x_T_wg_max`, `T_floor_max`, `T_in`, `T_out`, `dp`, `Q_hot_per_circuit_channel`, `Q_cool_per_circuit_channel`, `windows_mm`, `cells`, `solve_seconds`, `converged`), `windows` (list: `window_mm`, `n_channels`, `mdot_per_channel`, `flags`, `summary`, `hot_map` with `x_mm`, `c`, `T`, `q_MW_m2`), `stations` and `march` (arrays over the whole jacket in ascending x_mm, bins at the section joins merged), `basis`.

### Task `coupled_cht`

See [coupled gas side and sector](fast-coupled.md).

`n_mm` is a 2-D array because the pitch follows the radius; draw `T` with `n_mm`, `z_mm` as a mesh. Typical size at the defaults: 120 x 48 map, three sections of about 44 x 49 values.

## Files

`data/verification/cht_sector/`: `scalars.csv`, `summary.csv`, `stations_<case>.csv` (code and CFD side by side per bin), `code_stations_<case>.csv`, `handcalc.csv`, `fe2d_check.csv`, and the `_mu0` copies of the first three (bulk-property sensitivity). The Windows result files used are in `data/verification/coolant_cht_final/results/`.
