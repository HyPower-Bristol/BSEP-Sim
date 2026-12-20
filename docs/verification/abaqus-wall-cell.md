# Abaqus cross-check of the E5 wall cell

!!! note "Status, 2026-12-17"
    This is a 2-D elastic cross-check of the wall cell on the first design. The Abaqus 3-D results that followed it had a fault in part; see [Abaqus 3-D sector](abaqus-3d-sector.md) and [three fires](../e5/three-fires.md).

**Run:** Abaqus/Standard and Abaqus/CAE 2026 HF5 on the University of Bristol engineering remote desktop (AVD), 2026-12-12. Licence from the university FlexNet server.

**Inputs:** decks generated on the remote host by `abaqus/wall_cell/make_decks.py`, a standalone pure-Python generator written by `tools/abaqus_wall_cell.py`. The file was checked byte for byte against the repo copy (MD5 69150f69…). Probe nodes are located by coordinates.

**Results:** `abaqus/wall_cell/abaqus_results.csv`, transcribed from the remote console. The comparison is in `data/verification/wall_cell_bsep_vs_abaqus.csv` and the registry entry `abaqus`.

## What was modelled

Half a channel pitch of the E5 liner at three stations, 2-D, quadratic elements:

| Station | x | Heat job | Stress job |
|---|---|---|---|
| max_q (throat) | −0.83 mm | DC2D8 steady conduction | CPEG8 generalised plane strain |
| chamber | −146.9 mm | DC2D8 | CPEG8 |
| exit | 52.8 mm | DC2D8 | CPEG8 |
| plate benchmark | – | – | linear gradient 900 → 500 K, exact ±742.857 MPa |

**Heat job:**
- Hot face: surface film `*SFILM` with h_g and T0.
- Channel walls: `*SFILM` with h_c and T_b.
- The 1.0 mm closeout is included.
- k(T) is the config liner's.

**Stress job:**
- Temperatures read from the heat ODB.
- Symmetry on the left edge; the right edge is held straight by `*EQUATION`.
- Coolant pressure `*DSLOAD` on the channel walls.
- Expansion α(T) from the wrought IN718 table.

**Deck fix found on first run:** the generator wrote `*FILM` with surface names. Abaqus needs `*SFILM` for a surface film condition. Fixed in `tools/abaqus_wall_cell.py`, `make_decks.py` and the shipped decks.

## Agreement with BSEP's own FE (`tools/verify_wall2d.py`, values in `abaqus/wall_cell/expected.csv`)

| Station | Point | T Abaqus / BSEP (K) | Mises Abaqus / BSEP (MPa) |
|---|---|---|---|
| max_q | hot_mid | 1145.90 / 1145.83 | 2090.3 / 2090.2 |
| max_q | hot_root | 1145.03 / 1144.98 | 2105.0 / 2104.7 |
| max_q | cold_mid | 808.80 / 808.69 | 525.8 / 525.3 |
| chamber | hot_mid | 713.58 / 713.49 | 812.1 / 811.9 |
| exit | hot_mid | 658.42 / 658.31 | 590.4 / 590.4 |
| plate | hot / cold | – | −742.857 / +742.857 (exact) |

Over all 14 probes, the maximum |ΔT| is 0.22 K and the maximum |ΔMises| is 0.12 %. This verifies BSEP's 2-D thermo-elastic solver against an industry code. It says nothing about whether h_g is right: that is the residual band in the [safety case](../e5/safety-case.md).

## Setup (Abaqus/CAE)

![Throat cell mesh](img/abaqus/01_max_q_heat_mesh.jpg)
*Throat (max_q) cell, heat model: DC2D8 mesh of liner (bottom), rib (right) and closeout (top). The channel void is the notch.*

![Section assignment](img/abaqus/02_max_q_heat_property_section.jpg)
*Property module: the liner section assigned to the whole cell.*

![Film surfaces](img/abaqus/03_max_q_heat_film_surfaces.jpg)
*Interaction module, step HEAT: the two `*SFILM` surfaces highlighted, the hot gas face (bottom) and the channel walls.*

![Initial temperature](img/abaqus/04_max_q_stress_initial_temperature.jpg)
*Stress model, Load module, Initial step: the predefined initial temperature (stress-free reference) on all nodes.*

![Mesh, BCs and constraints](img/abaqus/05_max_q_stress_mesh_bcs_constraints.jpg)
*Stress model: symmetry BC on the left edge (orange) and the `*EQUATION` straight-edge constraint on the right (yellow).*

![Pressure and BCs](img/abaqus/06_max_q_stress_pressure_bcs.jpg)
*Stress model, step LOAD: coolant pressure on the channel walls (magenta arrows) with the symmetry BCs.*

## Results (Abaqus/CAE Visualization)

![Throat temperature](img/abaqus/07_max_q_NT11.jpg)
*Throat temperature: 1145.9 K hot face, 348 K at the closeout.*

![Throat Mises](img/abaqus/08_max_q_Mises.jpg)
*Throat von Mises stress (Pa): 2.106 GPa at the hot face. This is elastic; the hot face yields in reality (see the safety case: secondary stress).*

![Throat S11](img/abaqus/09_max_q_S11_hoop.jpg)
*Throat S11 (circumferential): −2.07 GPa compressive at the hot face, tensile in the cool closeout.*

![Throat S33](img/abaqus/10_max_q_S33_axial.jpg)
*Throat S33 (axial, generalised plane strain).*

![Deformed](img/abaqus/11_max_q_Mises_deformed_x20.jpg)
*Throat deformed shape ×20 with Mises: the hot liner expands against the cool closeout.*

![Chamber temperature](img/abaqus/12_chamber_NT11.jpg)
*Chamber station temperature: 807 K maximum.*

![Chamber Mises](img/abaqus/13_chamber_Mises.jpg)
*Chamber station Mises.*

![Chamber S11](img/abaqus/14_chamber_S11.jpg)
*Chamber station S11.*

![Exit temperature](img/abaqus/15_exit_NT11.jpg)
*Exit station temperature: 736 K maximum.*

![Exit Mises](img/abaqus/16_exit_Mises.jpg)
*Exit station Mises.*

![Plate benchmark](img/abaqus/17_plate_S11.jpg)
*Plate benchmark: linear 900 → 500 K through 0.8 mm, free to bend but restrained in-plane. S11 is exactly ±742.857 MPa, the closed-form value.*
