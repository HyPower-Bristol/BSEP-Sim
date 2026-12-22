# Coolant-channel roughness by print orientation

Code: `bsep_sim/heat/roughness_orientation.py`, friction mixing in `regen.Channels.friction`. Config: `cooling[].roughness_orientation` (default off; `cooling.ra` stays the default path). Tests: `tests/test_roughness_orientation.py`. Hand calc: `validation/handcalc.py` (`_face_friction`). Plan item A3.

Status: the face roughness values are published IN718 measurements, nothing fitted. UNVALIDATED for TC-A: no printed sample has been measured, the TC-A channels (Dh about 2 mm) are larger than every source's channels, and the sources disagree on the downskin face by a factor of 2.5 to 3 (see Sources).

## What it does

One Ra for the whole channel is replaced by one Ra per face. Each face of a printed channel has its own angle ξ between its outward normal (metal to channel) and the build direction: ξ = 0 is a horizontal upskin face, 90° a vertical wall, 180° a horizontal downskin face. A roof held 45° from horizontal has ξ = 135°. Ra comes from a published Ra(ξ) table, ks from Stimpson et al. 2016 Eq 9 as in the single-Ra path, and the faces combine by perimeter into the friction factor of the march.

## Face angles

In the section normal to the channel (c across, n radial outward) the wall slope b = atan(dr/dx) and the helix angle h give the build direction (+x for `nozzle_up`) the components U_c = sin h cos b and U_n = −sin b (+sin b for `nozzle_down`), the same as `regen.roof_angles`. With the metal-outward face normal M, cos ξ = U·M:

| Face | M (c, n) | cos ξ |
|---|---|---|
| liner (floor) | (0, +1) | U_n |
| closeout | (0, −1) | −U_n |
| plain side wall | (+1, 0) | U_c |
| roof facet 1 (liner to apex) | (−cos g1, +sin g1) | −U_c cos g1 + U_n sin g1 |
| roof facet 2 (apex to closeout) | (−cos g2, −sin g2) | −U_c cos g2 − U_n sin g2 |

g1 and g2 are the roof facet angles of `roof_overhang_deg` (or `roof_gable_deg`). Face lengths come from the same section as D_h (`heat_widths`), so they add to the perimeter in D_h. Fillet arcs are not resolved: their length is taken off the faces they join.

TC-A, 65° helix on a straight wall (x ≥ 0.1 m and the barrel):

| Face | ξ | Share of perimeter | Ra, composite curve |
|---|---|---|---|
| liner | 90° | 9.8 % | 5.3 µm |
| closeout | 90° | 9.8 % | 5.3 µm |
| plain side wall | 25° (acos sin 65°) | 35.1 % | 16.5 µm |
| roof facet 1 | 135° | 22.6 % | 19.6 µm |
| roof facet 2 | 135° | 22.6 % | 19.6 µm |

The 45° roof limit puts both roof facets exactly at 135°. The plain side wall is the upskin face of the 65° helix, 25° from horizontal, and carries the largest share of the perimeter. In the throat region the liner and closeout lean with the wall slope (ξ 70° to 110° at x = 10 mm) and the plain wall moves to 32°. Across the TC-A jacket ξ runs 25° to 135°; no face leaves the 0° to 135° range of the default curve.

## Sources

Every value is read from the cited figure or table. No source states an error for the read-offs: about 0.5 µm on the Stimpson bars, about 1 µm on the Raeymaekers curve.

| Curve (`curve`) | Source | Quantity | ξ range | Values (µm) |
|---|---|---|---|---|
| `stimpson2016` | Stimpson, Snyder, Thole, Mongillo 2016, J. Turbomach. 139(2) 021003, Fig 8 | Ra, optical profilometer, IN718, 45° build, 40 µm layer, cut-open channel faces | 45, 90, 135 | 7.1, 5.3, 19.6 |
| `raeymaekers2025_2c` | Raeymaekers and Berfield 2025, Rapid Prototyping J. 31(1) 200, Fig 5a, specimen 9 | Sa, white-light interferometer, IN718, EOS M290, 40 µm layer, two contour passes, upskin only | 0 to 90 in 5° steps | 17.5, 33, 28, 21, 16, 16.5, 14, 11.3, 8.6, 10.2, 7.0, 8.2, 5.9, 5.7, 6.0, 5.7, 6.5, 6.5, 6.3 |
| `kasperovich2021_lsm` | Kasperovich et al. 2021, Mater. Des. 207, 109858, Sec 3.1 | Sa, confocal laser scanning, IN718, flat external faces, unoptimised contour (line energy 0.113 J/mm), bulk before contour, linear hatching | 45, 90, 135 | 7.4, 10.0, 57.7 |
| `kasperovich2021_lsm_opt` | same paper, Sec 3.1.3 and Fig 8, optimised contour (P 180 W, v 1000 mm/s, 0.18 J/mm), chess hatching | Sa | 45, 90, 135 | 6.8, 7.2, 47.5 |
| `composite` (default) | Raeymaekers up to 40°, Stimpson from 45° | Sa and Ra | 0 to 135 | the two lists above joined at 40° to 45° (8.6 to 7.1) |

Other published data used for context, not as a curve:

- Stimpson Fig 8 also gives, for the same three IN718 faces, Rq 9.5, 7.4, 25 µm; Rz 85, 67, 185 µm; skewness Rsk 1.13, 1.57, 0.19. The downward-facing face has almost no positive skew. Skewness is not used by the coolant-side model.
- Kasperovich Fig 18b: Ra from CT along the channel wall against ξ, 45° and 22.5° builds. About 12 to 17 µm for ξ 45° to 105°, rising to 25 to 33 µm at 135° (45° build) and about 50 µm at 150° (22.5° build). The CT resolution is about 22 µm, so the paper says the values need care and the low end is at the resolution. Used only as the 30 µm downskin sensitivity case.
- Hajnys et al. 2026, Technologies 14(10) 606: IN718, 35° from horizontal (ξ = 145°), Sa 50.75 to 84.72 µm over 25 parameter sets (remelting, power, speed), the lowest at one remelt. Renishaw RenAM 500S.
- Snyder et al. 2016, J. Turbomach. 138(5) 051006 (CT Ra of round channels: vertical 8.4, 45° 16.3, horizontal 16.1, horizontal teardrop 13.5 µm). 13.5 µm is the single Ra the TC-A design uses today.

What the sources say about the downskin face at 135°:

| Source | Method | Ra or Sa, µm |
|---|---|---|
| Stimpson 2016 | optical profilometer on cut-open faces | 19.6 (±4.9, the paper's statistical error) |
| Kasperovich 2021, channel | CT | 25 to 33 |
| Kasperovich 2021, flat face, optimised contour | confocal | 47.5 |
| Kasperovich 2021, flat face, unoptimised contour | confocal | 57.7 |

Stimpson states that its profilometer cannot see overhanging features and undercuts, so the 19.6 µm is probably the low end. It is also the value on the same basis as Eq 9 (below). The spread between 20 and 58 µm is a spread between sources and methods. It is not an uncertainty of the model.

Valid ranges: Stimpson's faces are for a 45° build of rectangular channels with Dh 0.4 to 1.3 mm; Raeymaekers is for flat external upskin faces; Kasperovich Sa are for flat external faces. Nothing here is for IN718 faces with ξ between 135° and 180°, except Hajnys at 145° (Sa 51 to 85 µm). Below 45° the default curve rests on the Raeymaekers upskin data alone.

## Conversion to ks

`ks/Dh = 18 Ra/Dh − 0.05` (Stimpson Eq 9, clipped at zero, which is the paper's rule for Ra/Dh below 0.0028; the paper's text prints 0.028, and 0.05/18 = 0.0028). It is the conversion `Cooling.ra` uses now. The fit data cover Ra/Dh 0.0085 to 0.030. TC-A's faces have Ra/Dh 0.0025 to 0.0094 on a 2.1 mm D_h, so most of the TC-A jacket is below the fit range, and the 5.3 µm faces fall under the zero-crossing. This is true of the single-Ra path too.

Eq 9 was fitted on the Ra of the whole coupon channel. The paper's own friction prediction (Fig 10) feeds Eq 9 the area-weighted profilometer Ra of Table 2, which is the perimeter-weighted mean of the face values (see the check below). So the basis-consistent use is mix `ra`: Eq 9 on the perimeter-weighted Ra. Applying Eq 9 face by face (`ks`) and averaging the friction factors face by face (`f`) are not what the fit was built on; they are kept to show the spread.

| `mix` | Friction factor |
|---|---|
| `ra` (default) | Colebrook at ks/Dh = max(0, 18 Σ wᵢ Raᵢ/Dh − 0.05) |
| `ks` | Colebrook at Σ wᵢ max(0, 18 Raᵢ/Dh − 0.05) |
| `f` | Σ wᵢ Colebrook(Re, max(0, 18 Raᵢ/Dh − 0.05)) |

wᵢ is the face's share of the perimeter. Heat transfer takes no roughness credit: the coolant coefficient (Dittus-Boelter) does not depend on roughness, as in the single-Ra path, so every face has the same h_c. Stimpson's heat-transfer fit (Eq 12) is for air at Pr about 0.7, and the paper reports the standard rough-wall formula reading 2 to 8 times too high on these channels. The peak wall temperature therefore moves only through the coolant state. The transient and off-design models still use the single Ra.

## Hand checks

1. One angle reproduces the single-Ra result. The same Ra on every face gives the single-Ra friction factor to 1e-12 in all three mixes, including where Eq 9 clips to zero (`test_one_angle_reproduces_single_ra_friction`). On the whole TC-A march, 13.5 µm at every angle gives jacket Δp 10.147 bar, spare 4.696 bar and peak 1242.804 K, identical to the single-Ra case to the printed digits.
2. Face angles by vectors. `face_angles` is closed form; the test recomputes every angle from 3-D vectors in (x, r, θ) for five helix, slope and build cases (`test_face_angles_match_vector_calculation`). `handcalc._face_friction` uses the vector form in the hand-calc path.
3. The face data against Stimpson Table 2. The three IN718 face values weighted by each coupon's own perimeter (Table 1 measured width and height; two long faces up and down, two short faces vertical) give the area-weighted Ra of Table 2:

| Coupon | Predicted Ra, µm | Table 2 Ra, µm | Difference |
|---|---|---|---|
| L-1x-In | 10.92 | 10.83 | +0.8 % |
| L-2x-In | 10.89 | 10.79 | +0.9 % |
| M-1x-In | 10.62 | 10.52 | +0.9 % |
| M-2x-In | 10.72 | 10.63 | +0.8 % |
| S-2x-In | 9.35 | 9.27 | +0.9 % |

This checks the bar read-offs and the area weighting. It is not an independent validation of the face values: both come from the same paper.

4. Jacket Δp hand calc (`handcalc.py`, four segments, Haaland friction): hand/sim ratio 1.092 with single Ra, 1.088 with face roughness (`ra`), against an offset that exists in the single-Ra case already. The hand calc gives +0.480 bar for the face model and the march +0.483 bar.

5. Eq 9 against measured water flow in 45 printed channels of 2.5 to 3 mm from another process and alloy ([printed-channel friction](../verification/printed-channel-friction.md)): **open, read as a fail**. Eq 9 was fitted to a surface Ra with the waviness taken out by a fit of unstated cut-off. The two nearest values of the source give 1.43 (Sa without a filter) and 1.14 (Sa with a 0.8 mm filter) times the measured pressure drop in the median of the 11 as-built channels, against a limit of 20 %. With the filtered value 6 of the 45 channels read below 0.8, down to 0.70, which is the unsafe side for the feed pressure. The tables of this page are surface values from several instruments, with filters that are not all known. The Ra by print angle stays unvalidated.

## TC-A result

TC-A, 60 bar, IPA delivery 90 bar(g), counter-flow jacket, 150 stations.

| Case | Jacket Δp, bar | Fuel spare, bar | Peak hot wall, K | Mean Ra, µm |
|---|---|---|---|---|
| single Ra 13.5 µm (current) | 10.147 | 4.696 | 1242.80 | 13.5 |
| 13.5 µm at every angle (hand check) | 10.147 | 4.696 | 1242.80 | 13.5 |
| composite curve, mix `ra` (default) | 10.630 | 4.213 | 1242.80 | 15.4 |
| composite, mix `ks` | 10.651 | 4.192 | 1242.80 | 15.4 |
| composite, mix `f` | 10.278 | 4.566 | 1242.80 | 15.4 |
| `stimpson2016` table only (the 25° face takes the 45° value 7.1 µm) | 9.176 | 5.667 | 1242.81 | 12.4 |
| composite, 135° face 30 µm (Kasperovich CT) | 13.294 | 1.549 | 1242.78 | 20.1 |
| composite, 135° face 47.5 µm (Kasperovich confocal, optimised contour) | 17.614 | −2.770 | 1242.74 | 28.0 |
| composite, 135° face 57.7 µm (Kasperovich confocal, unoptimised contour) | 20.140 | −5.297 | 1242.71 | 32.6 |
| every face at 5.3 µm (vertical value) | 3.339 | 11.504 | 1242.86 | 5.3 |
| every face at 19.6 µm (135° value) | 13.849 | 0.995 | 1242.77 | 19.6 |

- On the Stimpson and Raeymaekers data the face model raises jacket Δp by 0.48 bar and lowers the fuel spare from 4.70 to 4.21 bar. The mean Ra is 15.4 µm against 13.5 µm. The 25° plain side wall (35 % of the perimeter, 16.5 µm) and the 135° roof (45 %, 19.6 µm) outweigh the 5.3 µm liner and closeout.
- The peak hot wall moves by 0.003 K. The hot wall is 1242.8 K against the 1255 K limit in every case, because the coolant side takes no roughness credit.
- The spare is the sensitive number. The jacket Δp is 3 to 20 bar across the published downskin values and the spare goes negative at the confocal Sa values (a 90 bar(g) supply would not pass the flow). The result depends on which source describes the TC-A roof at 135°, and nothing in hand settles that. A coupon with TC-A's roof and helix, flow-tested, would. No printed sample will be made, so the TC-A margin on this item is carried as UNVALIDATED, with 4.2 bar as the value on the same basis as Eq 9.
- Mix `ra` against `f`: 0.35 bar of Δp between the two ways of combining the same face data.

## Use

```yaml
cooling:
- coolant: IPA
  helix_deg: 65.0
  roof_overhang_deg: 45.0
  build: nozzle_up
  roughness_orientation:      # replaces ra / roughness in the friction
    curve: composite          # or stimpson2016, raeymaekers2025_2c, kasperovich2021_lsm, kasperovich2021_lsm_opt
    mix: ra                   # or ks, f
    # points: [[45, 7.1e-6], [90, 5.3e-6], [135, 19.6e-6]]   # xi in deg, Ra in m; replaces curve
```

The run adds `c0_ra_eff_mean_um`, `c0_xi_min_deg` and `c0_xi_max_deg` to the summary and one flag that states the curve, the mix, the angle range, and any face outside the table's valid range (which takes the table's end value).

## Not done

- Heat-transfer enhancement by face. No published relation for IN718 channels with a liquid fuel was found.
- Fillet arcs and the facet radius at the roof apex take the angles of the faces they join.
- The transient, off-design and wall-stress models use the single Ra.
- The hot (gas) side is a separate model (`gas_side.roughness`).
- Printed coupons: the table would be replaced by measured Ra against ξ on TC-A's own machine and powder.
