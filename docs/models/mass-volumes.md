---
stage: make
about:
  Code: "`bsep_sim/engine/mass.py` (`mass_report`, `purge_estimate`, `hand_checks`), CLI `bsep mass`, server task `mass`"
---
# Engine mass, volumes, trapped coolant, fill and purge

This report adds up the mass of the printed parts, the coolant held in the jacket, and the time to fill and purge it.

```bash
bsep mass configs/demo_3kN_40bar.yaml --purge-mdot 0.002 --purge-p 5            # N2 at 2 g/s, jacket at 5 bar abs
bsep mass CFG --material rib=CuCrZr_wrought_SAA --extra rings:20 --extra-kg "injector body:0.5" -o parts.csv
```

## Model

Per circuit, integrated over the circuit's x range (outside it no wall thickness is defined and nothing is counted; flagged). At station x the hot
wall is at r(x); the layers are radial: liner r to r+t, channel layer r+t to r+t+h, closeout r+t+h to r+t+h+t_c.

- A radial layer a to b of a surface of revolution has volume pi (b² - a²) per unit x (exact for the piecewise-linear contour table; thin-shell limit 2 pi r t dx).
- Jacket (coolant) volume:

    \[
    V = \int n_{phys} \, A_n \, \frac{1}{\cos \beta} \, dx
    \]

    \(n_{phys}\) is the number of channels around the circumference times the branches at \(x\), \(A_n\) the normal width times the height less the corner-fillet cut, and \(\beta\) the helix angle. The config width \(w\) is circumferential, so the normal width is \(w \cos \beta\) and the helix angle cancels. The textbook \(V = n \int w h / \cos \beta \, dx\) is right only for a width measured normal to the channel.
- Rib metal = channel layer minus the jacket volume. Closeout needs a thickness (`structures.closeout_thickness`, else `transient.closeout_thickness`, else `--closeout`; none = not counted, flagged).
- Injector plate = disc \(\pi R^2 t\) from `structures.injector_plate`; its material is not in the config, so the liner's is assumed and flagged (override with `materials`). `structures.flange` has no thickness: its body is not counted (flagged); give it, rings, ports, the injector body and fittings through `extras` (volume and material, or mass).
- Density per part from the material registry (`materials.liner.thermal_mass`: IN718 conditions 8170 kg/m3 as the transient uses; other conditions from the held tables, a proxy density is flagged; no data raises).
- <a id="mass-trapped"></a>Trapped coolant: `trapped_coolant_cold_g` = \(\rho(T_{in}, p_{in})\) times the jacket volume (jacket full, standing at the inlet state); `trapped_coolant_design_g` = \(\int \rho(T_b, p) \, n_{leg} A_n / \cos \beta \, dx\) on the march's own stations (the hold-up while flowing at the design point); `jacket_transit_time_s` = design hold-up / mdot.
- <a id="mass-fill"></a>`jacket_fill_time_s` = one jacket volume / design volumetric flow (mdot / rho at the inlet state): the time to displace one volume at design flow, not a stand fill time.
- <a id="mass-purge"></a>Purge (`purge_estimate`): the N2 pushes the liquid out as an ideal piston, \(t = V \rho_{N_2}(p, T) / \dot m\) with the CoolProp real-gas density at the jacket state you state (`--purge-p`, `--purge-T`); `n_volumes` sweeps several volumes; N2 to fill the jacket with gas is \(\rho V\). The N2 flow and jacket pressure are inputs: no stand value is assumed. It is a lower bound on the time to dry a jacket (film, dead volume and gas bypass through the first channels to clear are not modelled; stand supply and line losses are not modelled).

Summary keys: `mass_dry_kg`, `mass_shell_kg`, `mass_liner_kg`, `mass_ribs_kg`, `mass_closeout_kg`, `metal_volume_cm3`, `jacket_volume_mL`, `trapped_coolant_cold_g`,
`trapped_coolant_design_g`, `jacket_fill_time_s`, `jacket_transit_time_s`, and with a purge `purge_time_s`, `purge_n2_fill_g`. `circuits` has the same per circuit, `parts` per part.

The mass is the regeneratively cooled shell plus what you name: a lower bound on a built engine, never a weighed mass (rings, ports, fittings, injector body, bolts, seals are not in the geometry).

## Demo engine (`configs/demo_3kN_40bar.yaml`, 120 stations)

| Quantity | Value |
|---|---|
| Cooled span | x = -200.7 to +59.1 mm from the throat, 24 channels, path length per channel 300 mm |
| Metal: liner / ribs / closeout (1.5 mm) | 36.7 / 69.6 / 76.3 cm3 = 182.5 cm3 |
| Dry mass of the shell (IN718, 8170 kg/m3) | 1.491 kg (0.300 / 0.568 / 0.623) |
| Jacket volume (channels only) | 23.2 mL |
| Trapped IPA, jacket full at 293.15 K, 55.4 bar (790.6 kg/m3) | 18.3 g |
| IPA hold-up at the design flow state (\(T_{b}\), p along the jacket) | 17.0 g, transit 0.028 s at 0.602 kg/s |
| Jacket fill at design flow (0.761 L/s) | 0.030 s |
| Purge, N2 at 0.002 kg/s, jacket at 5 bar abs, 293.15 K | 0.067 s per jacket volume, 0.13 g N2 fills the jacket |

Rings, ports and the injector body are not in these figures. Add them with `--extra`.

## Hand calcs (`bsep mass` prints them; `ms.hand_checks`)

Bands for hand/sim fixed in the source before the comparison.

| Check | Method | Band | Demo engine ratio |
|---|---|---|---|
| Liner volume, sectioned shell | frusta between the contour table's own nodes, t linear between nodes, closed form (not the 1001-point trapezoid) | 0.997-1.003 | 1.0000 |
| Jacket volume | n w h less fillets, trapezoid on the contour nodes (not the uniform grid) | 0.995-1.005 | 1.000 |
| Trapped IPA, cold | 785.5 kg/m3 (2-propanol, 293.15 K, 1 atm, handbook) carried to the jacket inlet pressure with kappa_T about 1.0e-9 1/Pa (an order of magnitude from handbook values, not a held table) | 0.985-1.015 | 0.999 |
| Purge time | ideal gas p M / (R T) for N2 | 0.995-1.005 | 0.9989 |

The first two share the contour table and the channel dimensions with the code, so they check the integration and the layer algebra. They do not check the geometry itself. A closed-form straight-tube test (`tests/test_sim_extra.py::test_layers_of_a_straight_tube_in_closed_form`) checks every layer area to 1e-13.
