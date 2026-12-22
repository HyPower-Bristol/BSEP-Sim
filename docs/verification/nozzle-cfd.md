---
stage: nozzle
---
# Nozzle CFD: return format and comparison

!!! note "Status"
    Return format and comparison of the nozzle CFD runs. Gas-side CFD heat-transfer results are withdrawn separately; see [gas-side CFD](gas-side-cfd.md).

**Question:** how do the OpenFOAM nozzle runs on the CFD host compare with the blind BSEP predictions (`data/verification/nozzle_cfd_bsep_predictions.csv`) and with the JPL TR 32-415 measurements?

**Tool:** `bsep_sim/validation/cfd_ingest.py`. `python -m bsep_sim.validation.cfd_ingest` validates every file present and writes `data/verification/nozzle_cfd_comparison.csv`.

## Return format (copy this section to the CFD host)

Put the results under `data/verification/nozzle_cfd/`. Plain CSV, UTF-8, comma separator, one header row, SI units, no thousands separators. Leading lines starting with `#` are ignored (use them for solver, mesh and date notes). Blank cell = not available (only where marked optional). Column names are exact and no other columns are allowed. Files are validated on ingest; a wrong name, unit, mesh label, non-numeric or non-finite value, duplicate row or non-increasing `x_m` is an error.

**Cases:** `A_250psia`, `A_75psia`, `A2_run275`, `A2_run262`, `B_eq_adiabatic`, `B_eq_isothermal`, `B_fr_adiabatic`, `B_sweep_10bar`, `B_sweep_20bar`, `B_sweep_30bar`, `B_sweep_40bar`.

Per case, up to three files, named `{case}_wall.csv`, `{case}_scalars.csv`, `{case}_centreline.csv`.

**`{case}_wall.csv`** (finest mesh), wall profile on the nozzle hot surface:

| column | unit | required | meaning |
|---|---|---|---|
| `x_m` | m | yes | axial position from the throat plane, positive downstream; strictly increasing |
| `p_over_p0` | - | yes | wall static pressure over inlet stagnation pressure, > 0 |
| `q_w_W_m2` | W/m2 | optional | wall heat flux into the wall, positive from gas to wall |
| `T_w_K` | K | optional | wall temperature (the imposed value for isothermal cases) |

**`{case}_scalars.csv`**, one row per quantity per mesh:

| column | meaning |
|---|---|
| `quantity` | one of the names below |
| `value` | finite number |
| `unit` | exactly as in the table below |
| `mesh` | `coarse` or `fine` |

Give both meshes wherever the run exists on both. Each (`quantity`, `mesh`) pair appears once. Leave out a quantity that was not computed or that does not exist (for example `x_sep_m` for attached flow).

| quantity | unit | definition |
|---|---|---|
| `Cd` | - | discharge coefficient, mdot over ideal 1-D mdot at the same p0, T0, gamma, R |
| `sonic_line_xi_over_rth` | - | wall-to-axis sonic-line offset over throat radius |
| `mdot_kg_s` | kg/s | mass flow through the nozzle |
| `thrust_N` | N | axial thrust, momentum plus pressure terms, against the ambient pressure of the case |
| `Cf` | - | thrust over (p0 x throat area) |
| `Isp_s` | s | thrust over (mdot x g0), g0 = 9.80665 m/s2 |
| `x_sep_m` | m | wall separation onset, from the throat plane (same origin as `x_m`) |
| `p_sep_over_pa` | - | wall pressure at the separation onset over ambient pressure |
| `mach_disk_x_over_De` | - | Mach disk axial position over exit diameter (origin as in the case specification) |
| `mach_disk_d_over_De` | - | Mach disk diameter over exit diameter |
| `first_cell_length_over_De` | - | first-cell length at the wall over exit diameter |
| `x_u50_over_De` | - | as defined in the case specification, over exit diameter |
| `theta_in` | m (or `in`) | inlet boundary-layer momentum thickness |
| `delta_star_in` | m (or `in`) | inlet boundary-layer displacement thickness |

Dimensionless quantities use unit `-`. Only `theta_in` and `delta_star_in` may be given in `in`; they are not compared.

**`{case}_centreline.csv`** (finest mesh), axis profile:

| column | unit | required |
|---|---|---|
| `x_m` | m, from the throat plane, strictly increasing | yes |
| `mach` | -, >= 0 | yes |
| `p_Pa` | Pa, > 0 | yes |
| `T_K` | K, > 0 | yes |

Example `A_250psia_scalars.csv`:

```
quantity,value,unit,mesh
Cd,0.9951,-,fine
Cd,0.9946,-,coarse
sonic_line_xi_over_rth,0.158,-,fine
mdot_kg_s,3.912,kg/s,fine
```

## What is compared

`compare()` writes `data/verification/nozzle_cfd_comparison.csv` with columns `case, quantity, cfd_fine, cfd_coarse, mesh_change_pct, bsep, measured, cfd_vs_bsep_pct, cfd_vs_meas_pct`. Percentages are `100 (a / b - 1)`.

- **Mesh change** is `100 (fine / coarse - 1)`. It is reported as a number and is not used as an uncertainty. The CFD-vs-BSEP and CFD-vs-measured columns use the fine mesh only.
- **BSEP value** comes from the blind predictions file, matched by case and condition. A_250psia and A_75psia use the A rows at `p_t 250 psia` and `p_t 75 psia`. The B_sweep cases use `p0 10/20/30/40 bar`. B_eq_adiabatic, B_eq_isothermal and B_fr_adiabatic use `p0 59.35 bar` (the design-point condition; the only other B condition in the file). A2 has no blind prediction, so `bsep` is empty.
- **Quantity pairing:** `Cd` with `Cd`; `sonic_line_xi_over_rth` with `sonic_line_offset_xi_over_rth`; `mdot_kg_s` with `mdot_ideal_kg_s`; `Isp_s` with `Isp_full_flow_1D_s`; `Cf` with `Cf_full_flow_1D` (row `Cf`) and with `Cf_full_flow_x_lambda` (row `Cf|x_lambda`). The BSEP rows are ideal 1-D definitions; the comparison reports the difference as it is and does not correct for the definition.
- **Separation:** `x_sep_m` is compared with each BSEP criterion row, as `x_sep_m|schmucker`, `x_sep_m|summerfield`, `x_sep_m|schilling`, `x_sep_m|kalt_badal`, `x_sep_m|stark`, `x_sep_m|morrisette` (predicted mm converted to m). The same pairing is made for `p_sep_over_pa` from the predicted `p_sep/p_a` in the row note. A criterion that predicts attached flow or is outside its validity range has an empty `bsep`.
- **Measured (A2 only):** the CFD wall profile is interpolated to the JPL TR 32-415 stations of the run (275 or 262; taps `z/L` and plugs `z/L`, `x = (z/L x 5.925 in - 3.573 in) x 0.0254`), rows `p_over_p0@tap{N}` (measured `p/p_t`) and `q_w@{plug}` (measured `q_w`, BTU/s/in2 x 1.6354e6 = W/m2). Stations outside the CFD span are dropped. Run 275 has no tabulated wall pressure in the source (`pressure_table_B2` = no), so it gets heat-flux rows only.
- Other scalars (thrust, Mach disk, first-cell length, `x_u50`, inlet thickness) are carried through with no BSEP or measured value. Centreline files are validated and kept without comparison.

The registry entries `nozzle_cfd_A`, `nozzle_cfd_A2` and `nozzle_cfd_B` (see [registry](registry.md)) stay PENDING until the files exist and report CROSS-CHECKED, with median and maximum |CFD vs BSEP| and |CFD vs measured|, when every case of the group is present.
