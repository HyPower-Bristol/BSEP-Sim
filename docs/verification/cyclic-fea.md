# Cyclic elastic-plastic FEA of the wall cell (Mac), and how it checks against Abaqus

!!! warning "Section 3 compares with a run that is partly withdrawn"
    Section 3 compares the slice with the Abaqus 3-D sector, run 1. Rib-line and hot-spot numbers of that run are withdrawn (heat decks did not tie the side faces; see [Abaqus 3-D sector](abaqus-3d-sector.md)). The channel-centre rows are affected less (+3 to +20 K near the throat). Corrected 3-D results are in [three fires](../e5/three-fires.md#corrected-3-d-result-2026-12-17). IN718 conductivity was corrected after these runs: older wall temperatures are 7 to 35 K too low.

**Code:** `bsep_sim/structures/cyclic.py`. **Driver:** `tools/e5_three_fires.py` (`--verify` rebuilds every number below). **Tests:** `tests/test_cyclic_fea.py`. **Data:** `data/verification/cyclic_fea/`.

It cycles a 2-D slice of the liner, rib and closeout through N fires and reports the plastic strain range, ratchet, accumulated plastic strain, residual stress and liner thinning. It answers the [three-fire question](../e5/three-fires.md). It is checked here against closed forms, the Abaqus wall cell, the Bree diagram and the Abaqus 3-D sector. Where it differs from the 3-D sector it says by how much and why.

## What it is

| Item | Setting |
|---|---|
| Slice | half channel pitch normal to the channel: liner, rib, closeout; symmetric about the channel and rib centre lines. Sharp corners (no fillet) |
| Elements | 8-node serendipity quadrilaterals, 2x2 Gauss (like CPEG8R), 202 elements in production |
| Kinematics | small strain, generalised plane strain. Axial strain is one uniform unknown. Hoop edge: plane section, one common unknown |
| Restraint | each of the two unknowns is **force-controlled** (target net force, default 0, or ring tension p r) or **strain-controlled** (a stiff closeout that fixes the mean strain). The E5 runs use zero axial force and the ring tension in the hoop |
| Plasticity | J2, backward-Euler radial return, consistent tangent (checked against a numerical derivative), Newton with automatic step bisection |
| Hardening | `epp` elastic perfectly plastic, `kin` linear kinematic (Prager). Slope = (UTS − yield) / elongation at each temperature, the same construction as the Abaqus sector run. **Chaboche not run: no published IN718 Chaboche constants are held at these temperatures** |
| Properties | E, ν(T) Special Metals T4; thermal strain Haynes mean CTE; yield, UTS, elongation Haynes H-3055D plate (wrought) to 1255 K. Wrought stands in for LPBF throughout |
| Above the tables | two labelled brackets. `hold`: everything held at its last value (thermal strain above 1173 K, strength above 1255 K). `pess`: thermal strain continues with Agazhanov 2019 instantaneous α (1200-1400 K) and yield and UTS fall linearly to zero at the 1533 K solidus (a geometric bracket; no measured data). Both are reported |
| Temperatures | 2-D transient conduction in the same mesh, k(T) of the config liner, ρ c_p of Agazhanov 2019, boundary data from the transient circuit (`tools/e5_transient.py`); start, steady, shutdown, 300 s soak to 293 K |
| Pressure | coolant and gas pressure on the channel and hot face. A straight slice has no ring curvature, so the net radial force is removed by a uniform traction on the outer face. (Without it the net force loaded the single pinned node and gave a false 1-2 % ratchet at the channel centre: found and fixed.) |
| Not modelled | creep, rate dependence, isotropic hardening, as-built residual stress, fillets, 3-D effects |

## 1. Elastic limit against the Abaqus / MATLAB / BSEP wall cell

Same inputs as the Abaqus run (the film coefficient, E, ν, the Abaqus conductivity table read from its deck, thermal strain capped at 1173 K as Abaqus had it), steady, generalised plane strain, three stations and the plate.

| | Result |
|---|---|
| Temperature, 12 probes | max \|ΔT\| **0.011 K** |
| von Mises, 12 probes | max \|Δ\| **0.14 %** (chamber and exit cold root worst; throat hot face 0.004 %) |
| Plate benchmark, 900 → 500 K | ±742.857 MPa to 6 digits |

`data/verification/cyclic_fea/v1_wall_cell_elastic.csv`

## 2. Closed forms: uniaxial loop and the Bree plate

**One element, uniaxial.** Strain 0 → +1 % → −1 % → +1 % → −1 %, linear kinematic: stress is ±454.5455 MPa on every leg, equal to the closed form (σy + E_t(ε − σy/E)) to 3e-10 MPa; the lateral stress stays zero; perfectly plastic caps at yield. (`v2a_uniaxial.csv`)

**Bree plate.** Equibiaxial primary stress X (σ/σy) held while a through-thickness temperature gradient with surface thermal stress Y is switched on and off, 16 cycles, elastic-perfectly-plastic Mises. Equibiaxial stress makes Mises equal to the uniaxial Bree problem in stress ratios, so Bree's boundaries apply unchanged. Boundaries were found by bisection, 40 elements through the thickness.

| X | Elastic limit Y, FE / Bree | Reversed plasticity Y, FE / Bree | Ratchet boundary Y, FE / Bree |
|---|---|---|---|
| 0.2 | 0.806 / 0.800 | 2.056 / 2.000 | 5.013 / 5.000 |
| 0.4 | 0.606 / 0.600 | 2.054 / 2.000 | 2.504 / 2.500 |
| 0.6 | 0.407 / 0.400 | – | 1.606 / 1.600 |
| 0.8 | 0.202 / 0.200 | – | 0.802 / 0.800 |

Elastic limit within 1.8 %, ratchet boundary within 0.4 %, reversed plasticity within 2.8 % (the classification needs a threshold; boundaries sit on the high side by the resolution of the bisection).

![Bree](img/cyclic/bree.png)
*FE boundaries (points) on the analytic Bree diagram.*

## 3. The Abaqus 3-D sector, 5 cycles, 2.3x case (gas scale 0.271)

Slice driven by the same boundary data the sector used at the throat plane (x = 0): same h_g(x=0) and T0(t), the same coolant h_c, T_b, pressure (zones 3 and 4 averaged), same 5.6 s burn and 300 s soak, same wrought Haynes plate data, `hold` bracket, linear kinematic. Hot-face probes; cycle 5.

| Probe | Quantity | Abaqus 3-D | Slice | Slice / 3-D |
|---|---|---|---|---|
| hc (behind channel centre) | peak T, K | 1202 | 1209 | |
| | plastic range per cycle, % | 0.78 | 1.12 | 1.43 |
| | PEEQ per cycle, % | 1.54 | 2.22 | 1.44 |
| | residual hoop / axial, MPa | 1270 / 1057 | 1161 / 1205 | 0.91 / 1.14 |
| hw (channel wall line) | peak T, K | 1220 | 1206 | |
| | plastic range, % | 1.20 | 1.15 | 0.96 |
| | PEEQ per cycle, % | 2.35 | 2.30 | 0.98 |
| | residual hoop / axial, MPa | 1251 / 1147 | 1177 / 1191 | 0.94 / 1.04 |
| hr (behind rib centre) | peak T, K | 1244 | 1205 | |
| | plastic range, % | 1.67 | 1.19 | 0.71 |
| | PEEQ per cycle, % | 2.90 | 2.37 | 0.82 |
| | residual hoop / axial, MPa | 1213 / 1109 | 1188 / 1181 | 0.98 / 1.06 |
| | axial drift per cycle, % | −0.175 | −0.003 | |

Cycle 1 range: slice 2.19 / 2.31 / 2.54 % against 3-D 1.73 / 3.24 / 4.68 % (hc / hw / hr). The slice reaches its steady loop from cycle 2, as the 3-D model does. The coolant-side probe `cc` shakes down in both (slice 0.0 %, 3-D 0.002 %).

![Slice against the 3-D sector](img/cyclic/sector3d_comparison.png)
*Left: hoop stress against hoop plastic strain, hot face, five fires. Right: plastic strain range per fire, slice (circles) and Abaqus 3-D (crosses).*

**How close:** the channel-wall probe agrees within 4 % on range and 2 % on PEEQ, and the residual stress within 10 %. The channel centre is 43 % high and the rib centre 29 % low. The slice gets one number (1.1-1.2 %) at all three places, the 3-D model gets 0.8 to 1.7 %.

**Why not exact.** The strain range follows the hot-face temperature and the 3-D sector has temperature differences across the pitch that a slice does not. At the steady plateau the 3-D rib hot face is 48 K above the channel centre. The slice has the rib within 4 K of the channel centre, and the Abaqus 2-D wall cell has it 0.9 K colder, so the difference is a 3-D feature. The 3-D model also has axial strain that varies along the throat (the slice has one uniform axial strain), the helical channel, 0.2 mm corner fillets and the x = 0 plane. None of these was separated by a run of its own. It shows in the axial drift under the rib: 3-D −0.175 % per cycle, slice −0.003 %. The slice cannot represent a place where the 3-D model concentrates strain: see the [three-fire page](../e5/three-fires.md#a-2-d-slice-cannot-see-strain-concentration-along-the-axis).

## Hand calculation that goes with it

The hot face is restrained in hoop and axial at once, so it is equibiaxial. The strain range it must absorb is the free thermal strain of the hot fibre minus the mean strain the whole cell settles at (plane section, zero net force, area × E weighted). Minus the elastic range, the rest is plastic.

| Step (hot-face centre at the start-up peak, 1209 K) | Value |
|---|---|
| Liner mean T 1045 K, mean strain of the cell ε̄ = 0.478 % | |
| Mismatch of the liner mean against the cell, ε_th(1045 K) − ε̄ | 0.729 % |
| Through-wall part, ε_th(1209 K) − ε_th(1045 K) (= α ΔT/2, ΔT over the wall about 330 K) | 0.305 % |
| **Total strain range** | **1.034 %** |
| Elastic range = σy(hot)(1−ν)/E(hot) + σy(293 K)(1−ν)/E(293 K) | 0.480 % |
| Plastic range in plane | 0.554 % |
| **Equivalent plastic range (equibiaxial flow: 2 × in-plane)** | **1.108 %** |
| FE, hot-face centre, fire 5 | **1.120 %** (+1.1 %) |

The elastic form with a single mean σy and a uniaxial 2σy/E gives 0.79 % elastic and 0.49 % equivalent plastic. That form is wrong here for two reasons: the two ends of the cycle have very different E (200 and 154 GPa) and the stress state is biaxial, so the elastic strain is σ(1−ν)/E and the equivalent plastic strain is twice the in-plane value.

## Mesh and time-step convergence (this case, fire 5)

| Mesh | Elements | Range hc / hw / hr, % | PEEQ per fire hc / hw / hr, % | Residual hoop hc, MPa |
|---|---|---|---|---|
| A | 104 | 1.137 / 1.169 / 1.205 | 2.251 / 2.325 / 2.389 | 1161 |
| **B (production)** | **202** | **1.120 / 1.149 / 1.188** | **2.217 / 2.299 / 2.368** | **1161** |
| C | 416 | 1.118 / 1.140 / 1.173 | 2.211 / 2.280 / 2.339 | 1161 |
| D | 808 | 1.117 / 1.139 / 1.169 | 2.211 / 2.278 / 2.331 | 1160 |
| E | 1600 | 1.117 / 1.140 / 1.168 | 2.211 / 2.279 / 2.330 | 1160 |

Production is within 0.3-1.7 % of the finest mesh on every quoted quantity. The rib-root corner (`cw`, a sharp re-entrant corner) does **not** converge (range 0.0008 to 0.0022 % and still rising, residual stress −38 to +187 MPa): it is reported but not used in any verdict. A printed fillet (0.2 mm in the Abaqus run) removes the singularity; the slice has none.

Time step (mesh B): the equivalent plastic strain increment per substep (2e-3 against 5e-4) changes the range by 0.1 % and the residual stress by 0.2 %. The time sampling of the temperature and load history matters more: halving the heat and output steps (production 0.0125 s and 0.05 s) raises the range 3.8 % (hc 1.120 → 1.164 %) and PEEQ per fire 1.5 %, and doubling them lowers it 4.2 %. **The range is therefore converged to about 4 % at best; a quarter step was not run.** The peak temperature also depends on the heat time step (about 20 K between the coarse and production steps at the start-up peak).

## Gaps

- No Chaboche or isotropic hardening. The ratchet follows the hardening law and the cycles run here are linear kinematic and perfectly plastic, as brackets.
- Wrought Haynes plate data for an LPBF wall, and none above 1255 K: both brackets are reported wherever they differ.
- No creep or relaxation in the FE; creep is judged outside it ([three-fire page](../e5/three-fires.md)).
- No as-built residual stress, no fillet, no 3-D effect. A 3-D or axisymmetric check is needed for any design.

## Reproduce

```
python tools/e5_three_fires.py --verify          # about 15 min; writes data/verification/cyclic_fea/*.csv and the two figures
python -m pytest tests/test_cyclic_fea.py        # 13 tests, about 10 s
```
