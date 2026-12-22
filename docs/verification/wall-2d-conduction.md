# Wall model checks: 2-D conduction and thermo-elastic FE vs the 1-D march and the stress screen

!!! warning "TC-A numbers use the old conductivity and the first design"
    The TC-A sections ran on the TC-A config, the first 60 bar design (bell area ratio 9.07, 9 channels at 65 degrees and not split, no measured heat-load table, no silica layer) at the 2.3 times less heat case. IN718 conductivity was corrected afterwards, so wall temperatures here are 7 to 35 K too low. The 2-D versus 1-D comparison method stands. Current TC-A results are on 60 bar design and three fires.

**Question:** does the regen march's wall model (1-D radial liner conduction plus a straight-fin rib, `bsep_sim/heat/regen.py`) give the hot-wall temperature that a 2-D conduction solution gives for the same inputs?

**Tool:** `tools/verify_wall2d.py`.
- A scikit-fem (12.0.2) Q1 finite-element conduction solve in one half channel pitch, cut normal to the channel.
- Gas side: the march's own `BartzGas` object, with h_g iterated on the local wall temperature.
- Coolant side: the march's h_c and bulk temperature at that station.
- The same liner conductivity condition as the march.

**Variant A** uses the march's adiabatic fin-tip assumption. **Variant B** adds a 1.0 mm closeout (assumed thickness) cooled on its channel face.

!!! note "The flat cell reads high"
    The cell on this page is flat, so its hot face has the pitch at the channel floor. In the chamber the hot face is narrower by r/(r + t). At the demo engine's hottest point that is 19 K of the 47 K between this cell and the march. The [ring section](../models/heat-wall-section.md) has the right area and gives 28 K. The app's cell uses the ring since then. The numbers below are those of the flat cell.

## Solver verification
- **Exact slab** (liner only, coolant on the whole floor, constant k and h): FE T_wg 1818.182 K against an exact 1818.182 K; flux exact to 0.1 W/m².
- **Mesh convergence** (throat cell, constant properties): T_wg max 1952.31 / 1952.49 / 1952.53 K at 24 / 48 / 96 elements across. The 48-element default is converged to within 0.05 K.

## 1-D model vs 2-D, identical constant inputs
Inputs: h_g 20 kW/m²K, T0 3000 K, k 20 W/mK, liner 0.8 mm, planar geometry on both sides.

| TC-A cell | 1-D T_wg | 2-D T_wg max / mean | 1-D q | 2-D q |
|---|---|---|---|---|
| throat (w 1.5, rib 1.16, h 1.5 mm) | 1931 K | 1953 / 1947 K | 21.4 MW/m² | 21.1 MW/m² |
| chamber (w 1.5, rib 4.76, h 3.0 mm) | 2468 K | 2570 / 2492 K | 10.6 MW/m² | 9.8 MW/m² |
| exit (w 1.5, rib 6.03, h 3.0 mm) | 2460 K | 2612 / 2483 K | 10.8 MW/m² | 9.6 MW/m² |

## TC-A design (the TC-A config), at the 2.3× residual (gas scale 0.271)
Real properties; the march uses the cylindrical liner, the FE is planar (`data/verification/wall2d_tca_s0.271.csv`).

| Station | march T_wg | 2-D T_wg max (A / B) | march T_wc | 2-D floor mean | march q | 2-D q |
|---|---|---|---|---|---|---|
| max q (x = −0.8 mm) | 1105 K | 1148 / 1146 K | 750 K | 806 K | 10.35 MW/m² | 10.01 MW/m² |
| chamber (x = −146.9 mm) | 709 K | 813 / 805 K | 580 K | 572 K | 2.75 MW/m² | 2.64 MW/m² |
| exit (x = 52.8 mm) | 657 K | 754 / 734 K | 575 K | 578 K | 1.69 MW/m² | 1.62 MW/m² |

## Findings
1. **The 1-D wall model is non-conservative on peak hot-wall temperature.**
   - At the throat cell it reads 21 K low with identical inputs. On the TC-A design it reads 44 K low, of which about 16 K is the planar-vs-cylindrical liner difference.
   - Under wide ribs (4.8-6 mm, where the constant 1.5 mm channels leave wide lands) it reads 100-150 K low, because the hot face under the rib centre is far from the coolant.
2. **It slightly over-predicts heat flux**, by 1-11 %, which is conservative for the coolant rise.
3. **For TC-A the throat governs**: 1148 K against 813 K in the chamber at the 2.3× residual.
   - The throat correction (+44 K) moves TC-A's requirement for T_wg ≤ 1033 K from 2.63× to roughly 2.8× over-prediction (an estimate from the slope of the residual table; no rerun).
   - The wide off-throat ribs are not limiting, but widening the channels off the throat would remove that error.
4. **The closeout barely changes the peak** (≤ 20 K). The issue is lateral conduction in the liner; the fin-tip assumption is not involved.

## Stress screen vs 2-D thermo-elastic FE

**Tool:** `tools/verify_wall_fea.py`. Same cell, with the closeout, carrying the 2-D temperature field.
- Q2 elements, generalized plane strain, linear elastic.
- Boundary conditions: left edge u_x = 0; right edge u_x common (the cell is free to grow in hoop but cannot bend, as in a closed ring); axial strain uniform with zero axial force.
- Loads: the coolant-gas pressure difference on the channel faces.
- Material: E and ν constant at the screen's values; Haynes expansion; Haynes plate yield.

**Solver verification:**
- Liner-only plate with a linear 900 → 500 K gradient: FE hot-face hoop and axial stress −742.857 MPa against the exact −EαΔT/(2(1−ν)) = −742.857 MPa.
- Mesh: hot-face von Mises 3950.2 / 3949.9 / 3949.8 MPa at 24 / 48 / 96 elements across. Cold-face corner, read t/4 from the singular corner: 514 / 527 / 526 MPa.

TC-A design at the residual-matched gas scales (`data/verification/wall_fea_tca_s*.csv`):

| Residual | Station | Screen hot-face von Mises | FE hot-face von Mises | Screen yield SF | FE yield SF | FE shakedown ratio (Melan, hot face) |
|---|---|---|---|---|---|---|
| 2.3× | throat (max q) | 614 MPa | 2105 MPa | 0.67 | 0.11 | 1.51 |
| 2.3× | chamber | 224 MPa | 840 MPa | 4.57 | 1.22 | 0.39 |
| 2.3× | exit | 150 MPa | 625 MPa | 6.96 | 1.66 | 0.28 |
| 3.1× | throat (max q) | 502 MPa | 1614 MPa | 1.80 | 0.51 | 0.81 |

**Findings:**
1. **The elastic stress screen is non-conservative by a factor of 3-4 at the hot face.** The cause is the cool closeout restraining the liner's mean expansion (hoop and axial).
   - The screen's thermal term assumes a liner free to expand on average. In a monolithic channel wall the liner shares hoop and axial strain with the closeout through the ribs, so the mean mismatch strain becomes a large compressive membrane in the liner.
   - Ligament bending is negligible in both models (≤ 13 MPa), and the gas-pressure ring membrane is 1-30 MPa.
2. **The mismatch is not missing from BSEP-Sim, only from the first-yield SF.** `station.py` carries it in the CR-165585 eq 21 shakedown ratio. That ratio uses the ligament mean temperature, and it read 0.73 at the 2.3× residual.
   - The FE's local Melan check (elastic range ≤ Sy hot + Sy at start) gives 1.51 at the throat hot face. That means cyclic plasticity, so life has to be assessed with an LCF method.
   - At 3.1× the FE ratio is 0.81 (the wall shakes down).
3. **Consequence for TC-A.** At the 2.3× residual case the throat hot face yields in compression on the first fire and does not shake down. The yield SF and shakedown values in the stage E Haynes table are optimistic for the throat.
   - At 3.1× the wall shakes down.
   - The chamber and exit are within yield at both residuals.

## Abaqus pack (for the CFD host)

`tools/abaqus_wall_cell.py` writes `abaqus/wall_cell/`:
- **Thermal decks:** DC2D8 steady heat transfer per station, with a k(T) table, *Film on the hot face (h_g at the converged mean) and *Film on the channel faces.
- **Stress decks:** CPEG8 generalized plane strain reading the heat job's temperatures. Reference node axial DOF free, rotations fixed; right edge tied by *Equation; dp by *Dsload; Haynes *Expansion table with zero at 294.26 K (70 F, the allowables reference).
- **Solver check:** a plate deck with exact answer −742.857 MPa.
- **Comparison data:** `expected.csv` holds the scikit-fem answers for exactly these problems, with constant h_g. `extract.py` (abaqus python) writes `abaqus_results.csv`. `run.bat` runs it all.

The deck was checked by an independent parse:
- all elements counter-clockwise;
- midside nodes on the edges to 5e-16 m;
- channel surface length 3.000 / 4.500 mm, matching the geometry;
- 128 tie equations.

`make_decks.py` (pure Python, generated by `tools/abaqus_make_decks.py`) rebuilds the same decks on a machine without BSEP-Sim, and it reproduces the nodes, elements and tie equations exactly. On 2026-12-12 the case was also sent as a written specification to the CFD host, so that it builds an independent model.

## Independent cross-check: MATLAB PDE Toolbox (the CFD host)

Abaqus is blocked: the CFD host has only the 3DEXPERIENCE cloud build and no standalone licence. The same written specification was therefore solved independently, and blind, in MATLAB R2025b PDE Toolbox 25.2 by the CFD host:
- T6 elements at Hmax = t/16 throughout;
- nonlinear steady heat with k(T) clamped at the table ends;
- plane strain with the thermal strain as the load;
- generalized plane strain by a uniform axial shift for zero net force;
- the right-edge "all u1 equal" tie reproduced exactly by superposing two solutions.

At t/32 the temperatures moved by at most 0.08 K and the stresses by at most 0.17 %. The plate check is exact (−742.857 MPa to 7 significant figures).

Results are in `data/verification/wall_cell_matlab_pde.csv`; the comparison is in `wall_cell_bsep_vs_matlab.csv`.

| Station | max abs ΔT [K] | max abs ΔS11 | max abs ΔS33 | max abs ΔMises | Δ mean hot-face flux |
|---|---|---|---|---|---|
| max_q (throat) | 0.15 | 0.07 % | 0.07 % | 0.09 % | 0.006 % |
| chamber | 0.16 | 0.54 % | 0.96 % | 0.51 % | 0.004 % |
| exit | 0.18 | 0.45 % | 0.96 % | 0.44 % | 0.003 % |

The BSEP-Sim scikit-fem wall FE is confirmed by an independent code and mesh to within 0.2 K and 1 % in stress. That includes the hot-face von Mises of 2.10 GPa at the throat for the 2.3× case, the result behind the non-conservative-screen finding above.

## Status
- **Thermal:** the march's 1-D wall is VERIFIED-WITH-BIAS against 2-D conduction. The hot-wall peak reads low by 1-4 % of T_wg at throat-like cells and by up to 6 % under wide ribs.
- **Structural:** the elastic first-yield screen is NON-CONSERVATIVE at the hot face by a factor of 3-4, because it omits the closeout mismatch.
- **Code:** the stress screen now carries a closeout-restraint membrane and a hot-face Melan ratio when `Structures.closeout_thickness` is set (closed form, within 9-11 % of this FE where it is non-conservative, see [structures](../models/structures-chamber.md)). The 1-D wall temperature bias is not corrected; it is stated here and in the design page.
- **Independent FE:** confirmed by MATLAB PDE Toolbox (0.2 K, 1 %). Abaqus itself is blocked until a licence route exists (3DX sign-in or the university RDP); the decks are ready.
