# Engine mass, volumes, trapped coolant, fill and purge

Code: `bsep_sim/engine/mass.py` (`mass_report`, `purge_estimate`, `hand_checks`), CLI `bsep mass`, server task `mass`. Closes suite rows E17, C08, H16.
Nothing in `analyze()` changes: the numbers live in `mass_report(res)["summary"]` (and the CLI and server task), not in `res.summary`.

```bash
bsep mass configs/e5_60bar_2kN_design.yaml --purge-mdot 0.002 --purge-p 5            # N2 at 2 g/s, jacket at 5 bar abs
bsep mass CFG --material rib=CuCrZr_wrought_SAA --extra rings:20 --extra-kg "injector body:0.5" -o parts.csv
```

## Model

Per circuit, integrated over the circuit's x range (outside it no wall thickness is defined and nothing is counted; flagged). At station x the hot
wall is at r(x); the layers are radial: liner r to r+t, channel layer r+t to r+t+h, closeout r+t+h to r+t+h+t_c.

- A radial layer a to b of a surface of revolution has volume pi (b² - a²) per unit x (exact for the piecewise-linear contour table; thin-shell limit 2 pi r t dx).
- Jacket (coolant) volume = integral of n_phys area path_factor dx, n_phys = channels around the circumference x branches(x), area = normal width x height less the corner-fillet cut, path_factor = 1/cos(helix). The config width is circumferential, so the normal width is w cos(helix) and w_n h / cos(helix) = w h: the helix angle cancels, and the textbook V = integral(w h dx / cos helix) x n is right only for a width measured normal to the channel.
- Rib metal = channel layer minus the jacket volume. Closeout needs a thickness (`structures.closeout_thickness`, else `transient.closeout_thickness`, else `--closeout`; none = not counted, flagged).
- Injector plate = disc pi R² t from `structures.injector_plate`; its material is not in the config, so the liner's is assumed and flagged (override with `materials`). `structures.flange` has no thickness: its body is not counted (flagged); give it, rings, ports, the injector body and fittings through `extras` (volume and material, or mass).
- Density per part from the material registry (`materials.liner.thermal_mass`: IN718 conditions 8170 kg/m3 as the transient uses; other conditions from the held tables, a proxy density is flagged; no data raises).
- <a id="mass-trapped"></a>Trapped coolant: `trapped_coolant_cold_g` = rho(T_in, p_in) x jacket volume (jacket full, standing at the inlet state); `trapped_coolant_design_g` = the integral of rho(T_b, p) n_leg area path_factor dx on the march's own stations (the hold-up while flowing at the design point); `jacket_transit_time_s` = design hold-up / mdot.
- <a id="mass-fill"></a>`jacket_fill_time_s` = one jacket volume / design volumetric flow (mdot / rho at the inlet state): the time to displace one volume at design flow, not a stand fill time.
- <a id="mass-purge"></a>Purge (`purge_estimate`): the N2 pushes the liquid out as an ideal piston, t = V rho_N2(p, T) / mdot with the CoolProp real-gas density at the jacket state you state (`--purge-p`, `--purge-T`); `n_volumes` sweeps several volumes; N2 to fill the jacket with gas = rho V. The N2 flow and jacket pressure are inputs: no stand value is assumed. It is a lower bound on the time to dry a jacket (film, dead volume and gas bypass through the first channels to clear are not modelled; stand supply and line losses are not modelled).

Summary keys: `mass_dry_kg`, `mass_shell_kg`, `mass_liner_kg`, `mass_ribs_kg`, `mass_closeout_kg`, `metal_volume_cm3`, `jacket_volume_mL`, `trapped_coolant_cold_g`,
`trapped_coolant_design_g`, `jacket_fill_time_s`, `jacket_transit_time_s`, and with a purge `purge_time_s`, `purge_n2_fill_g`. `circuits` has the same per circuit, `parts` per part.

The mass is the regeneratively cooled shell plus what you name: a lower bound on a built engine, never a weighed mass (rings, ports, fittings, injector body, bolts, seals are not in the geometry).

## E5 design (`configs/e5_60bar_2kN_design.yaml`, 150 stations)

| Quantity | Value |
|---|---|
| Cooled span | x = -254.7 to +56.4 mm from the throat; 9 channels, 18 upstream of x = -24 mm (`split_outside`); path length per channel 736 mm |
| Metal: liner / ribs / closeout (1.0 mm) | 28.0 / 62.7 / 42.4 cm3 = 133.1 cm3 |
| Dry mass of the shell (IN718, 8170 kg/m3) | 1.088 kg (0.229 / 0.513 / 0.346) |
| Jacket volume (channels only) | 50.3 mL (43.8 mL of it upstream of x = -24 mm, where the channels are split in two) |
| Trapped IPA, jacket full at 293.15 K, 82.1 bar (792.7 kg/m3) | 39.9 g |
| IPA hold-up at the design flow state (T_b, p along the jacket) | 33.0 g; transit 0.105 s at 0.3134 kg/s |
| Jacket volume at design flow (0.3954 L/s) | 0.127 s |
| Purge, N2 at 0.002 kg/s, jacket at 5 bar abs, 293.15 K (5.75 kg/m3) | 0.145 s per jacket volume; 0.29 g N2 fills the jacket |

Against the CAD (`cad/e5_picogk/out/E5_At_checks.json`, earlier than the design file): the coolant body there is 46.1 mL with both rings and ports and 24.5 mL channels only (cut about 30 mm from the rings), below this model's 50.3 mL of channels. The same channels without the upstream split are 28.4 mL here, which is near the CAD channels-only figure, so the CAD body probably carries unsplit channels; not confirmed. The 17 mL in `tools/e5_ael_sequence.py` is the superseded 0.80 m layout. Trapped mass and purge figures follow the volume: re-run when the CAD of the adopted layout is settled, or add the rings with `--extra`.

## Hand calcs (`bsep mass` prints them; `ms.hand_checks`)

Bands for hand/sim fixed in the source before the comparison.

| Check | Method | Band | E5 ratio |
|---|---|---|---|
| Liner volume, sectioned shell | frusta between the contour table's own nodes, t linear between nodes, closed form (not the 1001-point trapezoid) | 0.997-1.003 | 1.0000 |
| Jacket volume | n w h less fillets, trapezoid on the contour nodes (not the uniform grid) | 0.995-1.005 | 0.9998 |
| Trapped IPA, cold | 785.5 kg/m3 (2-propanol, 293.15 K, 1 atm, handbook) carried to 82 bar with kappa_T about 1.0e-9 1/Pa (an order of magnitude from handbook values, not a held table) | 0.985-1.015 | 0.9988 |
| Purge time | ideal gas p M / (R T) for N2 | 0.995-1.005 | 0.9989 |

The first two share the contour table and the channel dimensions with the code, so they check the integration and the layer algebra, not the geometry itself; the CAD comparison above is the only independent geometry check, and it is not closed. A closed-form straight-tube test (`tests/test_sim_extra.py::test_layers_of_a_straight_tube_in_closed_form`) checks every layer area to 1e-13.
