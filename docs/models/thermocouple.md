# Thermocouple placement, inversion and lag

Code: `bsep_sim/heat/thermocouple.py` (`forward`, `infer_pair`, `infer_single`, `response`, `lag`, `lumped_tau`), CLI `bsep tc`, server task `tc`. Closes suite row H15.
The package function works for any design. The liner nodes come from `analysis.transient(..., keep_nodes=True)`.

```bash
bsep tc configs/demo_3kN_40bar.yaml --x 0 --depth 0.2 0.5 0.8 1.5 2.5               # rib centreline, 2-D cell
bsep tc CFG --x 0 --depth 0.8 --angle 0 --reading 900                                      # under a channel; invert one reading
bsep tc CFG --x 0 --depth 0.8 --pair 0.16 1100 0.64 900 --tau 0.05 --model 1d             # pair inversion; junction lag in the config's transient
```

## Forward: what a TC reads

At the nearest circuit-0 march station to `--x` (mm from the throat), depth `d` from the hot wall, angle from a channel centreline (0 = under a channel; half the channel pitch angle, 20 deg for 9 channels, = rib centre, the default):

- <a id="tc-model"></a>**2-D** (default where `tools/verify_wall2d.py` and scikit-fem import): the [ring half-cell](heat-wall-section.md) conduction of the app's wall-section view, in the plane normal to the channel: liner, rib and closeout, closeout cooled on its channel face with the outer face adiabatic, Bartz h_g(T) on the hot face, the march's h_c and T_b on the wetted faces. The reading is the nodal field interpolated at (s, d), s = angle x (r + t) x cos(helix). Reports the hot-wall T and flux under the TC, the cell mean flux, and the 1-D reading alongside.
- **1-D**: radial conduction in the liner with the march's wall model (`regen._wall_cold_side`, k(T)); below the liner, the rib as a straight fin from T_wc with an adiabatic tip (rib centreline), the closeout at the fin-tip temperature. No spreading, so the angle makes no difference. At gas scale 1 it returns the march's T_wg and q exactly (tested).

Placement errors are raised: depth outside the wall (liner + channel layer + closeout), or a point in the coolant (a depth inside the channel layer at an angle inside the channel width). Closeout thickness comes from the config; if none, 1 mm is assumed and flagged. A TC hole, its disturbance of the heat flow, contact resistance and radiation are not modelled.

!!! note
    The table below was made with the flat cell used before. The [ring cell](heat-wall-section.md) gives a hot face about 20 K cooler at such a throat.

### TC-A design, throat station (x = 0.01 mm; march T_wg 1198.8 K, q 11.65 MW/m2, T_b 328.9 K, h_c 22.7 kW/m2 K; liner 0.8 mm, channel layer 1.5 mm, closeout 1.0 mm), 2-D cell

| Depth from hot wall | Where | Reading, rib centre | Reading, under channel | 1-D |
|---|---|---|---|---|
| 0.0 mm | hot wall | 1224.9 K | 1222.8 K | 1198.8 K |
| 0.2 mm | liner | 1135.7 K | 1132.9 K | 1107.0 K |
| 0.5 mm | liner | 993.6 K | 987.6 K | 962.5 K |
| 0.8 mm | liner back face | 845.5 K | 826.5 K | 806.7 K |
| 1.5 mm | rib | 563.0 K | in coolant | 521.7 K |
| 2.5 mm | closeout | 407.6 K | 364.3 K | 441.4 K |

The 2-D hot wall is 26 K above the march's 1-D value (planar cell, no liner curvature; local flux 11.44 MW/m2 under the rib); the 1-D column is the march. Heat spreads into the rib, so the back-face reading under a rib is 19 K above the one under a channel. The closeout is 33 to 77 K cooler than the 1-D fin-tip value because it is cooled over its whole channel face. Gas-side scale and `h_c` are not varied here.

## Several stations and heat-load bands

The station field takes a list (`throat`, `hottest`, `cursor` or a position in mm from the throat; up to 6; TC-A default: throat and the hottest station of the march, about x = -252 mm). The server `tc` task takes `x_mm` as a list and returns one readings list per station. With the heat-load bands on, the task also takes `bases`: each entry is a heat-load basis (the four options of the Cooling heat-load menu: as in this design, no silica layer, 2.3x less heat, integral boundary layer) as a patch of `gas_side` and `deposit`. The cooling march is run again on the patched config and the reading at every station and depth is returned under `bands`; the roughness block is kept in every basis.

Two readings tell two heat loads apart when their gap exceeds the sum of their tolerances. The tolerance is the value entered, or else IEC 60584-1 class 2 for type K, the larger of 2.5 K and 0.75 % of the reading in degC. That is the stated class of the sensor, not a calibration of the sensor used, and it leaves out installation error (conduction along the sheath, junction position), so the verdict "separates all" is for the sensor class only.

The card also shows the local gradient in K per 0.1 mm at every reading (the model's difference between two adjacent depths of the list; it needs two depths). With a depth tolerance typed in (mm, no default), each reading under each heat-load basis is widened by that basis's gradient times the tolerance, and the verdict is redone on the widened bands. With the field empty the verdict excludes depth error and says so. The tolerance is the user's number and the gradient is the model's; nothing is assumed.

## Inverse

- **Pair** (`infer_pair`, `--pair d1 T1 d2 T2`, both in the liner): 1-D steady cylindrical Kirchhoff, int k dT from T2 to T1 = q r0 ln((r0+d2)/(r0+d1)), then T_wg from int k dT to the hot face. Exact for 1-D radial conduction with k(T) (tested to 1e-6 on 1-D readings). Read through the 2-D cell of the demo engine at 0.16 and 0.64 mm it gives q -7 % and T_wg -4 K at a rib centre, where heat leaves sideways, and q +3 % and T_wg +2 K under a channel. With the flat cell used before, the rib value looked smaller and a bound of 6 % was stated here; a depth error in either junction enters the gradient directly.
- **Single** (`infer_single`, `--reading K`): the forward model at gas scales 0.25-1.5 interpolated for the reading, giving T_wg, q and the implied gas scale. Raises if the reading is outside the range. The implied gas scale is a model-dependent number, not a measurement of the gas side.

## Junction lag

`dT_j/dt = (T_local - T_j)/tau`, solved exactly for T_local piecewise linear between the transient's output times (`lag`). T_local is the liner interpolated between the transient's nodes (n_liner + 1 of them, hot face first) or its lumped closeout node (`--closeout-node`); the rib is not resolved by the transient. **tau is an input** (a stated response time); `lumped_tau(rho, cp, d_bead, h_contact)` = rho c d / (6 h) gives it for a spherical bead if you supply the contact coefficient. Nothing is assumed. Output: local and junction peak, the largest difference, and the 90 % rise times of both. Checks: step response 63.2 % at one tau and ramp steady lag rate x tau (`tests/test_sim_extra.py::test_junction_lag_analytic`).

## Hand calc

Planar slab through the liner, T(d) = T_wg - q d / k(T mean), against the 1-D reading at 0.5 mm on TC-A's throat. Band for hand/sim, fixed before the comparison: 0.98-1.005 (the planar slab keeps the hot-face flux all the way down; the cylinder lowers it by r0/(r0+d), about 3 % of the drop at this radius). The tested value is inside it.
