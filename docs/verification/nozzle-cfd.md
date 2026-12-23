---
stage: nozzle
facts:
  Gives: The file format for comparing your own nozzle CFD with the software
  Status: No nozzle CFD has been returned in this format, so there are no results here
  Command line: "`python -m bsep_sim.validation.cfd_ingest`"
  Code: "`bsep_sim/validation/cfd_ingest.py`"
moved:
  files: [return-format-copy-this-section-to-the-cfd-host]
---
# Compare nozzle CFD

If you run a nozzle in a CFD program, this tool compares it with the software and, for the test nozzle of [@back1965convective], with the measurements. Put the files in `data/verification/nozzle_cfd` and run

```bash
python -m bsep_sim.validation.cfd_ingest
```

The result is `data/verification/nozzle_cfd_comparison.csv`.

## Files

Each case has up to three CSV files. They use SI units and one header row. Lines that start with `#` are notes.

| File | Rows | Columns |
|---|---|---|
| `CASE_wall.csv` | points along the wall, finest mesh | `x_m`, `p_over_p0`, and if you have them `q_w_W_m2`, `T_w_K` |
| `CASE_scalars.csv` | one number each | `quantity`, `value`, `unit`, `mesh` |
| `CASE_centreline.csv` | points on the axis, finest mesh | `x_m`, `mach`, `p_Pa`, `T_K` |

`x_m` is the distance from the throat and must rise from row to row. `mesh` is `coarse` or `fine`. A wrong name or unit is refused.

| Case | What it is |
|---|---|
| `A_250psia`, `A_75psia` | the test nozzle on heated air, at two pressures |
| `A2_run275`, `A2_run262` | two of its runs with a cooled wall |
| `B_eq_adiabatic`, `B_eq_isothermal`, `B_fr_adiabatic` | an engine nozzle with reacting or frozen gas |
| `B_sweep_10bar` to `B_sweep_40bar` | the same at low pressure, for separation |

| Quantity | Unit | Meaning |
|---|---|---|
| `Cd` | - | mass flow over the ideal one-dimensional value |
| `mdot_kg_s`, `thrust_N`, `Isp_s`, `Cf` | kg/s, N, s, - | mass flow, thrust, specific impulse, thrust coefficient |
| `sonic_line_xi_over_rth` | - | how far the sonic line bends, over the throat radius |
| `x_sep_m`, `p_sep_over_pa` | m, - | where the flow leaves the wall, and the pressure there over ambient |
| `mach_disk_x_over_De`, `mach_disk_d_over_De` | - | position and size of the Mach disk over the exit diameter |
| `first_cell_length_over_De`, `x_u50_over_De` | - | length of the first cell of the jet, and where the speed on the axis has halved, over the exit diameter |
| `theta_in`, `delta_star_in` | m or in | momentum and displacement thickness of the boundary layer at the inlet |

```
quantity,value,unit,mesh
Cd,0.9951,-,fine
Cd,0.9946,-,coarse
```

## What is compared

Your discharge coefficient, mass flow, specific impulse and thrust coefficient are compared with the ideal one-dimensional values of the software. The point of separation is compared with [each criterion](../models/nozzle-separation.md). For the two cooled runs the pressure and heat flux are compared at each measuring point.

The change between two meshes is reported as it is. It is no measure of the error.

## References

<!-- references -->
