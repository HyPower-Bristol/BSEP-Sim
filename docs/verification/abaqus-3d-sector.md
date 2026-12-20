# Abaqus 3-D sector of the E5 throat: elastic-plastic thermal cycling

!!! warning "Rib-line and hot-spot results withdrawn, 2026-12-17"
    The heat decks never tied the two side faces of the sector in temperature, only the stress decks tied them in displacement. At a 65° spiral those faces are nearly perpendicular to the engine axis, so heat could not flow along the engine across the ribs. Solving the same mesh both ways (`tools/abaqus_sector3d_cyclic_heat_check.py`) gives 1349 K over the rib at x = +3 mm as run and 1159 K with the faces tied, and up to 701 K between faces that should match. The stress deck then forced equal movement on them, which made the 5-21 % plastic strain. **Every rib-line and hot-spot number from runs 1, 2 and 3 is wrong.** Channel-centre values are affected less (+3 to +20 K near the throat) and still agree with the hand calc. Corrected runs (both side faces tied): see "Corrected runs" below.

**Run:** Abaqus/Standard and Abaqus/CAE 2026 HF5 on the University of Bristol engineering remote desktop (AVD), 2026-12-12, 6 CPUs. The wall cell ([2-D check](abaqus-wall-cell.md)) is elastic and shows the hot face far past yield. This model lets it yield and cycles it, to read the strain range and the ratcheting that set cycle life.

**Inputs:** `tools/abaqus_sector3d.py` takes the engine, march and start-up transient and writes `abaqus/sector3d/gen_sector3d.py`, a standalone pure-Python generator (`abaqus python gen_sector3d.py c|m|f`). It was checked byte for byte on the remote host (MD5 909475ed…) before three small fixes made there (amplitude time at cycle boundaries, set lookup in the extraction script, five cycles); the repo copy carries the same fixes. Probe nodes are located by coordinates.

**Results:** `data/verification/abaqus3d_sector_cycles.csv` (production mesh, 5 cycles, 15 probes) and `data/verification/abaqus3d_sector_steady.csv` (three meshes, single load). Both were transcribed from the remote console; the full per-frame histories stay on the remote host. Registry entry `abaqus_3d`.

## Result

E5 at 60 bar, 2.3× residual case (gas scale 0.271), 5 identical start / 5.6 s burn / shutdown / 300 s soak cycles, production mesh. Throat plane x = 0, hot-face probes:

| Probe | Peak T (K) | Plastic strain range per cycle, cycle 5 (%) | Hoop drift per cycle (%) | Axial drift per cycle (%) | Residual after soak, hoop / axial (MPa) |
|---|---|---|---|---|---|
| `hc` hot face behind channel centre | 1202 | 0.78 | −0.001 | −0.026 | +1270 / +1057 |
| `hw` hot face at channel wall line | 1220 | 1.20 | +0.003 | −0.048 | +1251 / +1147 |
| `hr` hot face behind rib centre | 1244 | 1.67 | −0.089 | −0.175 | +1213 / +1109 |

- **The hot face never shakes down.** The equivalent plastic strain range is 4.7 % (rib), 3.2 % (wall), 1.7 % (centre) on the first cycle, then settles within 0.5 % of its cycle-5 value from cycle 3. Cycle 5 values are in the table. Every cycle the hot face is pushed into compression plasticity on start-up and back into tension plasticity on cooling.
- **Channel centre and wall: stable alternating plasticity.** The hoop stress-plastic-strain loop closes; the plastic strain at the end of each cycle moves by under 0.05 % per cycle in either direction.
- **Under the rib: a slow ratchet that has not stopped in five cycles.** Hoop plastic strain drifts −0.0010, −0.0010, −0.0009, −0.0009 per cycle (cycles 2 to 5), a decline of only 3.5 % per cycle. The axial drift is −0.28, −0.22, −0.19, −0.17 % per cycle, declining faster. Five cycles cannot say where it stops. This is model-form dependent (linear kinematic hardening, below).
- **The coolant side shakes down.** `cc_x0` (liner surface on the channel side, 869 K) has a plastic range of 1.3 % on cycle 1 and 0.02, 0.008, 0.004, 0.002 % after that. Only the hot face cycles plastically.
- **Residual stress is tensile and at yield.** After the 300 s soak the hot face carries +1.2 to +1.3 GPa hoop and about +1.1 GPa axial, near the room-temperature yield of the plate table (1157 MPa) with the hardening above it. This is the stress that starts each cycle; it is also what a crack at the hot face sees at ambient.
- **Start-up overshoots the steady plateau.** Peak hot-face temperature is 52 K (centre), 48 K (wall), 46 K (rib) above the steady value, reached about 1.1 s into the start-up and gone by 1.7 s. This is why the Melan screen is worse at the start-up peak (1.39) than steady (1.24).

**Cycle life: not stated.** A stabilised plastic strain range of 0.8 to 1.7 % per cycle at 1200 to 1245 K is deep in the low-cycle regime. A life needs a strain-range–life curve for LPBF IN718 at these temperatures and none is held above 760 °C (see the [safety case](../e5/safety-case.md)). The model supplies the strain range that curve would be entered with, and nothing else. It does not say what a hot fire count is safe.

## Hot spot and channel bulge (same run, gas scale 0.271)

**Basis.** This run used gas scale 0.271. The project now defines the 2.3x case as gas scale 0.247, which is cooler; the numbers below are for the hotter 0.271 basis and have not been rerun at 0.247.

The highest plastic strain in the liner is not at the throat plane. It sits on the hot face on the rib-centre line (the sector edge), at x = +1.5 mm downstream of the throat plane, where the wall reaches 1277 K (1283 K at x = +1.25 mm). That is above the 1255 K end of the Haynes strength table; Abaqus holds the 1255 K values (66 MPa yield) beyond it. Probes `hs_x1.25 … hs_x2.5` in `abaqus3d_sector_cycles.csv`; values are element-nodal extrapolated and node-averaged.

| Cycle at `hs_x1.5` | Accumulated plastic strain (PEEQ, path length) | Net plastic hoop PE22 | Net plastic axial PE33 | Net equivalent plastic strain (signed components) | Net change in that cycle |
|---|---|---|---|---|---|
| 1 | 0.249 | −0.0259 | +0.0094 | 0.026 | |
| 2 | 0.375 | −0.0317 | +0.0219 | 0.033 | +0.006 |
| 3 | 0.502 | −0.0366 | +0.0340 | 0.041 | +0.008 |
| 4 | 0.631 | −0.0407 | +0.0455 | 0.050 | +0.009 |
| 5 | 0.763 | −0.0442 | +0.0561 | 0.059 | +0.009 |

Two different quantities. PEEQ (+0.12 to +0.13 per cycle after cycle 1) counts every reversal and is the damage-like path length; only about 8 % of it is left as net strain, because the hot face goes into compression plasticity on start-up and back into tension on cooling. The net signed strain is the ratcheting quantity: after 3 fires it is −3.7 % hoop and +3.4 % axial (net equivalent 4.1 %); drift per cycle in the hoop is −0.58, −0.49, −0.41, −0.35 % (declining), in the axial +1.25, +1.21, +1.14, +1.06 % (declining slowly), and the net equivalent grows 0.6 to 0.9 % per cycle without levelling off. The net equivalent uses the diagonal plastic components only (PE11 taken as −(PE22 + PE33)); shear plastic components were not read.

- **Ratcheting screen for 3 fires.** Net strain 4.1 % equivalent at 3 cycles (5.9 % at 5) against tabulated elongation of 68 % at 1144 K and 130 % at 1255 K (wrought plate) and 43.2 % (LPBF, 1273 K): a ratcheting failure inside 3 fires is not indicated by this run. This compares to uniaxial ductility only; it says nothing about cyclic damage.
- **Cyclic damage is the open item.** PEEQ path length is 0.50 after 3 cycles and 0.76 after 5, there is no shakedown, and no strain-range life curve for LPBF IN718 above 760 °C is held. Plastic strain range per cycle at the hot spot: 6.0 to 6.2 % at the integration points of the two hottest elements in cycle 5 (6.4 to 6.6 % in cycle 2), and 8.5 % from the node-averaged extrapolated values (which overshoot at the surface). The CSV first carried 14 to 17 % here and 1.78 % at the rib probe; the shear components of the plastic strain in the ODB are engineering shear and the range formula had treated them as tensor shear (checked: with engineering shear the integration-point path length equals the PEEQ increment to five figures). `abaqus3d_sector_cycles.csv` `dEps_p_eq` is re-extracted with the corrected formula for all 21 probes; probes on the symmetry planes at the throat plane changed by under 2 % except the rib probe (−6 %). The coarse-mesh comparison below was not redone.
- **No thinning.** Channel-centre liner thickness (hot-face to coolant-face radial displacement) changes by +20.3 µm at the end of the steady burn (thermal expansion) and by +6.6, +6.7, +6.8, +6.8 µm after the soak in cycles 1 to 4: the liner thickens about 0.8 % and creeps up at about 0.05 µm per cycle. The hot face over the channel sags 4 µm relative to the rib after soak (residual), and the hot-spot node moves outward about +5 µm per cycle (cycles 1 to 3). Displacements read from `disp_tr.csv` on the remote host, not yet copied to the repo.

## Run 2: 2.3x case at gas scale 0.247 (58° design, superseded)

Same method and probes, 58° / earlier channel layout, project 2.3x basis (gas scale 0.247), 30 µm silica deposit, 5 cycles, m mesh (51 744 nodes). **Conductivity label:** this deck carries the older IN718 conductivity table, which is extrapolated above 993 K (28.8 W/m K at 1200 K, 30.1 at 1250 K); the measured Haynes table gives 25.9 and 26.7. The wall is therefore a little too conductive (cooler hot face, smaller thermal gradient) in this run. Runs 3 to 5 use the Haynes table. The design is also not the current 65° split-channel one. Data: `data/verification/abaqus3d_sector_run2_hs.csv` (cycles 1, 3, 5, transcribed from the remote console).

| Probe | Peak T (K) | Plastic strain range, cycle 1 → cycle 5 (%) | Accumulated PEEQ, cycle 5 |
|---|---|---|---|
| `hc_x0` channel centre | 1192 | 1.72 → 0.74 | 0.083 |
| `hw_x0` channel wall line | 1205 | 3.24 → 1.15 | 0.135 |
| `hr_x0` rib centre | 1224 | 3.98 → 1.47 | 0.158 |
| `hs_x1` hot spot, +1 mm | 1256 | 4.28 (c3) → 4.03 | 0.401 |
| `hs_x1.5` hot spot, +1.5 mm (worst) | 1241 | 5.96 (c3) → 5.68 | 0.529 |

Ranges are nodal (extrapolated, node-averaged) and use the corrected engineering-shear convention; at the hot spot in run 1 the integration-point values ran about 27 % below the nodal ones (6.0 to 6.2 % against 8.5 %), see above; run 2 integration-point values were not read. The hot spot at x = +1.5 mm again carries the largest range. Its PEEQ grows about 0.088 per cycle and the net signed strain after 5 cycles is −4.5 % hoop and +4.3 % axial.

## Run 3: current E5 design, 3 to 5 fires (65° split channels, JPL clean gas, 30 µm silica, Haynes k)

!!! warning "Withdrawn: rib-line and hot-spot figures (adiabatic side faces in the heat deck), see the note at the top"
    The `hs_x…` rows, the "hottest wall" paragraph, the per-fire hot-spot table, the rib-stack thinning and the pressure-collapse factor below were computed on the faulty temperature field. They stay for the record and must not be quoted. The channel-centre rows (`hc_x0`, `hc_x-3`) are less affected. The statement below that the channel is 3 mm tall at x = +2 to +3 mm was also wrong: the model has 1.5 mm there (height table: 1.5 mm to x = +3.3 mm, then rising). Corrected runs: `abaqus3d_sector_r2_*` and `abaqus3d_sector_run3b_*` when present.

`configs/e5_60bar_2kN_65split_90bar.yaml` as written: 65° helix, 9 channels, 1.5 × 1.5 mm at the throat, 0.8 mm liner, channels 3.0 mm tall in the chamber and downstream of x = +1.6 mm, 90 bar(g) IPA, as-printed roughness, JPL-matched median clean-gas heat load (`data/gas_side/jpl_matched_median_2026-12-16.csv`) with a 30 µm silica layer (k = 0.62), IN718 Haynes conductivity, strength tables held beyond 1255 K (flat extrapolation: 66 MPa yield at the hot spot). m mesh, 5 cycles requested. The solver stopped inside the cycle-5 soak at 230 s of 300 s (strain-increment limit, "too many attempts"); cycles 1 to 4 are complete and cycle 5 is complete through shutdown and 230 s of the soak. The throat sector is a single channel row; the split into two rows happens outside it (x < −23 mm, x > +21 mm) and is not in the model.

Probe values (nodal, corrected engineering-shear convention; `abaqus3d_sector_run3_probes.csv`, transcribed from the remote console; hot-spot cycles 2 to 4 at x < 2.5 mm not read):

| Probe | Peak T (K) | Plastic strain range, fire 1 → fires 2 to 5 (%) | PEEQ after fire 5 |
|---|---|---|---|
| `hc_x0` throat, channel centre | 1290 | 1.77 → 0.84 | 0.090 |
| `hc_x-3` | 1268 | 2.28 → 1.30 | |
| `hw_x0` throat, channel wall line | 1312 | 2.99 → 1.16 | |
| `hr_x0` throat, rib centre | 1340 | 3.89 → 1.60 | 0.159 |
| `hr_x-3` | 1246 | 2.32 → 1.08 | |
| `hs_x2.5` rib line, hottest probe region | 1399 | 21.4 → 13.4, 13.2, 13.0, 12.9 | 1.02 |
| `hs_x3` rib line, hottest wall | 1404 | 20.7 → 12.6, 12.3, 12.2, 12.1 | 0.95 |

**(Withdrawn) The hottest wall is not at x = −3 mm.** Wall temperature on the rib line peaks at 1389 to 1404 K between x = +1 and +3 mm, where the channel is 3 mm tall: higher fin resistance and a lower coolant film coefficient. At x = −3 mm the peak is 1246 to 1268 K. This is a 3-D effect the 1-D hand calculation cannot see (hand wall 1253 K at x = +3 mm against 1404 K).

**(Withdrawn) Per-fire figures at the hottest wall (`hs_x3`, rib line):**

| Fire | Plastic strain range (%) | PEEQ accumulated | Net hoop (%) | Net axial (%) | Net equivalent (%) | Rib stack change after soak (µm) |
|---|---|---|---|---|---|---|
| 1 | 20.7 | 0.25 | −2.7 | +1.7 | 2.7 | −7.1 |
| 2 | 12.6 | 0.42 | −3.5 | +3.2 | 3.9 | −15.6 |
| 3 | 12.3 | 0.59 | −4.3 | +4.7 | 5.2 | −23.4 |
| 4 | 12.2 | 0.77 | −4.8 | +6.2 | 6.5 | −30.4 |
| 5 (to 230 s of soak) | 12.1 | 0.95 | −5.4 | +7.6 | 7.8 | −36.4 |

Net drift is 1.3 to 1.4 % equivalent per fire and does not level off, PEEQ grows 0.17 to 0.19 per fire (no shakedown). Against uniaxial ductility of 43.2 % (LPBF, 1273 K) and 68 to 130 % (wrought, 1144 to 1255 K), 3 fires (5.2 %) and 5 fires (7.8 %) are not ratcheting failures. Nodal values overshoot the integration-point ones (run 1: 27 %), so 12 % nodal is about 9 % at the integration points. The strain range per fire at the hottest wall is two orders of magnitude above the channel-centre figure, and there is no strain-life curve for LPBF IN718 above 760 °C held, so cycle life is **not** stated.

**Wall thickness (`abaqus3d_sector_run3_thickness.csv`, after soak, fires 1 to 5).** Hot face to the outer end of the rib at x = +3 mm (stack 3.8 mm): −7.1, −15.6, −23.4, −30.4, −36.4 µm (−1.0 %), slowing from 8.5 to 6.1 µm per fire. x = +2 mm: −35 µm at fire 5. Channel-centre liner (hot face to coolant face): +6.4 to +7.0 µm, it thickens. At x = −3 and 0 the rib stack does not thin (+5.9 to +6.9 µm). The hot-face radial plastic strain at the hottest wall is thinning (+1.3 % in fire 1 to −1.8 % at fire 5 at `hs_x2`): the stack measure is the thickness that carries load across the rib, the hot-face strain is local.

### Pressure collapse (run 3 hot field, coolant overpressure scaled; withdrawn, faulty temperature field)

The steady hot field from the first cycle is held fixed and the coolant-side pressure difference (coolant minus gas, per axial zone) is ramped from 1× to 60× its operating value (5.4 MPa at the throat). `abaqus3d_sector_run3_collapse.csv`:

| Multiple of operating pressure difference | Maximum PEEQ | Reading |
|---|---|---|
| 1 to 46 | 0.220 → 0.222 (unchanged) | no new yielding beyond the thermal strain already there |
| 47.2 | 0.237 | new plastic zone starts |
| 50.2 | 0.319 | growing |
| 58.0 | 0.790 | runaway; increments fall to 1e-4 of the step at about 58.8 |

Collapse factor taken as **59×** (about 320 MPa coolant overpressure; onset of plasticity at 47×). The hand calculation is the liner as a clamped strip over the channel width with three hinges, through-thickness yield from the 1-D wall temperature: 90 to 131 MPa, i.e. 13.5 to 24× the local operating difference. It is a lower bound: it has no 0.2 mm corner fillets at the rib junction, no membrane action once the strip deflects, no plane-strain constraint (1.15×) and the rib is rigid. The ratio of 2.5 to 4.4 between Abaqus and the hand figure is of that order but was not decomposed. Neither says anything about a hot-gas-side buckling or burst of a hot, thin skin at a corner: this is a limit-load check on the whole liner and gives no rupture-life prediction.

## Corrected runs: heat deck tied, 3 fires (2026-12-17)

Both side faces are now tied in temperature as well as displacement (`*Equation` on DOF 11 for every cyclic pair, `sec_cyct.inp`, included in both heat decks). The steady solve gives a maximum paired-node difference of 0.0 K. Basis for both runs: `configs/e5_60bar_2kN_65split_90bar_r2.yaml` (R2 = 1.5 r_t, "wide") and the same config with R2 = 0.382 r_t ("tight", the run 3 design), 65° split channels, 90 bar(g) IPA, JPL-matched median clean-gas heat load, 30 µm silica layer, Haynes conductivity, strength tables held above 1255 K, m mesh (51 744 nodes), heat_tr then stress_tr, 3 fires (2.2 s start-up, 3.3 s steady, 2.2 s shutdown, 300 s soak). Data: `abaqus3d_sector_r2_fires.csv`, `abaqus3d_sector_r2_thickness.csv`, transcribed from the remote console.

**Numerical change.** The first attempts stopped in the 300 s soak ("too many attempts", displacement increments near 1e-10 m, so the correction-to-increment test could not pass). The soak steps now carry `*Controls, parameters=field` with C_n raised from 0.01 to 0.5; the residual-force test (0.5 %) is unchanged. At that increment size the displacement test carries no physical information. This is a convergence setting and no fitted factor.

**Steady plateau and start-up peak.** `heat_ss` applies the plateau recovery temperature (T0 = 2772.7 K) everywhere; the transient decks use the measured start-up recovery temperature (ft0, 2935 to 3085 K across the throat region), a mixture-ratio overshoot that settles to 2773 K by about 1.6 to 2.6 s, the same as T0. The two are the same basis at different times: the steady hot-face lines are the plateau (wide: 1226 K at x = +4 mm over the rib; tight: 1242 K at x = 0), the transient values are the start-up peak (wide 1289 to 1293 K, tight 1311 to 1317 K). The strain ranges come from the full cycle, so they carry the peak.

Plastic strain range = equivalent plastic strain range within the fire (element probe values); PEEQ = accumulated path length at the end of the fire; net PE22 / PE33 = signed plastic strain left at the end of the fire.

| Design | Point | Fire 1 | Fire 2 | Fire 3 |
|---|---|---|---|---|
| Wide, R2 = 1.5 r_t | worst hot-face point, x = +4 mm, over the rib (peak 1289 K): range (%) | 3.64 | 1.54 | 1.53 |
| | accumulated PEEQ (%) | 5.13 | 8.15 | 11.17 |
| | net PE22 / PE33 (%) | −0.68 / −1.08 | −0.68 / −1.14 | −0.67 / −1.18 |
| | x = 0 channel centre (1282 K): range (%) | 2.22 | 1.22 | 1.23 |
| | x = 0 channel centre: PEEQ (%) | 3.56 | 5.99 | 8.43 |
| Tight, R2 = 0.382 r_t | worst hot-face point (x = +1.5 mm rib, 1262 K in fire 1; x = +2 mm rib, 1232 K in fires 2, 3): range (%) | 3.93 | 1.84 | 1.84 |
| | accumulated PEEQ (%) | 5.54 | 8.50 | 12.05 |
| | net PE22 / PE33 (%) | −0.76 / −0.81 | −0.64 / −0.15 | −0.64 / −0.07 |
| | hottest point, x = +0.5 mm rib (1317 K): range (%) | 3.41 | 1.20 | 1.16 |
| | x = 0 channel centre (1311 K): range (%) | 1.86 | 0.91 | 0.89 |
| | x = 0 channel centre: PEEQ (%) | 2.50 | 4.09 | 5.69 |

- **Closed loop, no thinning.** Fire 1 is 2 to 2.5 times the later fires (virgin material yields once); fires 2 and 3 agree to within 1 to 3 %. Net hoop plastic strain moves by under 0.01 % per fire; net axial by −0.05 to −0.1 % per fire at most. There is no ratcheting runaway in 3 fires. PEEQ adds about 3 % per fire at the worst rib point because every fire reverses.
- **Liner thickness** (`abaqus3d_sector_r2_thickness.csv`, µm, positive = thicker, hot-face to coolant-face radial displacement; hot at end of steady burn / after soak): wide, x = 0: +24.0 / +7.2, +24.0 / +7.2, +24.0 / +7.3; x = +3: +29.5 / +12.5, +30.0 / +13.0, +30.3 / +13.2. Tight, x = 0: +25.9 / +10.0, +26.7 / +10.7, +27.2 / +11.2 (creeping thicker by 0.6 µm per fire). The liner thickens by about 0.9 % (x = 0) to 1.7 % (x = +3) of 800 µm and nowhere thins.
- **Wide against tight.** The wide curve has the lower worst-point range (1.53 against 1.84 %, 17 % lower) and a cooler hot spot (1289 K against 1317 K); the tight curve is hotter at the throat but better at the channel centre (0.89 against 1.23 %). Neither design shakes down to elastic. Hot-face strains are element probe values; the nodal / coarse-mesh check has not been redone on these runs.
- **Mesh check (wide design, fire 1 only, `abaqus3d_sector_r2_mesh.csv`).** The fine mesh (120 558 nodes, 26 144 elements, probe spacing 0.33 mm in x against 0.5 mm) gives, against the production mesh (51 744 nodes): worst rib point range 3.69 % at x = +3.96 mm against 3.64 % at x = +4 mm (+1.2 %), PEEQ 5.15 against 5.13 % (+0.5 %), net PE22 −0.69 against −0.68 %, net PE33 −1.14 against −1.08 % (+5.6 %); channel centre range 2.21 against 2.22 % (−0.3 %), PEEQ 3.51 against 3.56 % (−1.4 %); peak temperatures within 1.3 K. Strain ranges are converged to about 1 % and the net axial strain to about 6 % between the two meshes; the neighbouring probe at x = +3.63 mm reads 3.55 % so the position of the maximum moves by a fraction of a probe spacing. Fire 1 only: fires 2 and 3 were not rerun on the fine mesh.
- **Cycle life is not stated.** A closed plastic range of 1.2 to 1.8 % at 1230 to 1320 K for 3 fires is inside what the model resolves; no strain-life curve for LPBF IN718 above 760 °C is held, so what a fire count is safe beyond these 3 is open.

### Pressure collapse on the corrected field

Same method as before (hot field held, coolant-minus-gas pressure difference per axial zone ramped from 1x to 40x its operating value, nonlinear geometry), but the temperature field is the transient end-of-steady-burn field of fire 1 (`sec_heat_tr`, step 2) of the corrected run, not the steady one. `abaqus3d_sector_r2_collapse.csv` (every 4th frame, transcribed from the remote console). Umax is in mm.

| Design | Max PEEQ with the thermal load only | Pressure multiple at which new plasticity starts | Max PEEQ at 40x | Reading |
|---|---|---|---|---|
| Wide, R2 = 1.5 r_t | 0.048 | about 30x (0.048 at 29x, 0.063 at 33x) | 0.117 | no collapse to 40x, new plastic zone growing |
| Tight, R2 = 0.382 r_t | 0.071 | about 34x (0.071 at 33x, 0.082 at 37x) | 0.111 | no collapse to 40x, new plastic zone growing |

40x the throat operating difference (4.9 MPa) is about 196 MPa. Collapse was not reached: the factor is greater than 40x on both designs, and the run was not carried further. The hand calculation (clamped strip over the channel width, three hinges, through-thickness yield from the 1-D wall temperature) gives 18.5x at x = 0 and 23.7x at x = -3 (wide parameters) and is the lower bound of the two (no fillets, no membrane action, rigid rib); the first new plasticity in Abaqus comes 1.3 to 1.8 times later than that bound. The earlier 59x figure used the faulty field and is withdrawn. A limit-load check on the whole liner gives no rupture-life prediction: it says nothing about hot-gas-side buckling of a hot thin skin at a corner or about creep under the soak.

### Bare wall, wide design, 3 fires (no deposit)

Same model as the wide-design corrected run (R2 = 1.5 r_t, JPL clean gas, scale 1.0, tied side faces, 3 fires, mesh m) with the 30 µm silica layer removed (`params_s65r2_jpl_bare.json`, `abaqus3d_sector_r2_fires.csv`, design `R2_1.5rt_bare`). The gas-side coefficient and the coolant side are unchanged; only the insulation is gone.

| Point | Peak T (K) | Range, fire 1 / 2 / 3 (%) | PEEQ accumulated after fire 1 / 2 / 3 (%) |
|---|---|---|---|
| Worst hot-face rib point, x = +4 mm | 1544 | 4.07 / 2.98 / 2.99 | 6.8 / 12.5 / 18.3 |
| Hottest rib point, x = +3.5 mm | 1554 | 4.13 / 2.75 / 2.77 | 6.7 / 12.0 / 17.3 |
| Channel centre, x = 0 | 1544 | 2.72 / 1.64 / 1.64 | 4.5 / 7.8 / 11.1 |

All three fires converged (soak-step control as in the corrected runs). Net PE22 −0.99 % at the channel centre after fire 3, PE33 −0.27 %: the cyclic shakedown pattern is the same as with the deposit (closed hoop loop, compressive net hoop drift) at about 1.5 to 2 times the range and PEEQ.

**This result is outside the validity of the material model.** The transient peak 1554 K is above the 1533 K start of melting used elsewhere in this project and above the end of the IN718 yield and hardening table (1255 K, yield 66 MPa; the modulus table runs to 1450 K): Abaqus holds the last tabulated plasticity value beyond the table, so the plastic numbers at those nodes are extrapolated and are not data. The hand calculation of the steady plateau agrees on the temperature (1510 K at x = 0, 14.6 MW/m² through the wall, coolant-side wall 961 K; the transient peak is higher because of the start-up mixture overshoot, as in the other runs) and on the cyclic range (0.59 to 1.57 % hand, 1.64 % Abaqus fires 2 and 3 at the channel centre, +4 %), and its clamped-strip collapse factor is 7.0x at x = 0 against 18.5x with the deposit. What the run says is that without the 30 µm layer the hot wall reaches the melting range in every fire, so the number of fires it survives is not a plastic-fatigue question there; the strain-range numbers are shown for comparison only. The LPBF 1273 K strength variant (`params_s65r2_jpl_bare_lpbf.json`) was generated but not run.

### Ductility use, wide and tight designs, 3 fires (`abaqus3d_sector_duct.csv`)

Method: D_used = sum over every stored frame of dPEEQ / ln(1 + e(T)), T the mean of the two frames' element temperatures, e(T) the 294 K to 1255 K ductility table (0.206, 0.226, 0.218, 0.251, 0.121, 0.68, 1.299), held above. PEEQ is the element-centroid value and T the mean of the element's 8 corner nodes, both stored at every increment (393 frames over 3 fires). The ODB from the first runs stored all-element PEEQ only twice per step (element-nodal, extrapolated), and summing those overshoots by 22 to 34 % (x = +8 mm point 0.671 against 0.4995; tight coolant-face node 0.835 against 0.300), so the numbers below are from a rerun of the same deck with centroid output every increment. The probe-node every-frame sum at hs_x4 after fire 3 (0.4513), the same sum from the 24-row history table by hand (0.4152) and the centroid value (0.4240) agree within 8 %, the table being the subsampled one. The temperatures quoted in the D tables ("T while straining", for example 315 to 1255 K at the rib point x = +4 mm) are element-mean temperatures over the 8 corner nodes of the centroid element, taken while PEEQ is increasing; they are lower than the nodal peak at the hot face of the same place (1288 to 1293 K at the x = +4 mm rib probe in the fires tables), because the element mean includes its cooler nodes below the hot face, and the straining interval does not coincide with the nodal peak. The two are not in conflict. The sum is a damage-ordering indicator and gives no life prediction: it uses a tensile ductility table; no strain-life curve is held for the cooldown strain path.

| Design | Fire | Largest D (element, x mm, depth, off rib line) | PEEQ | T while straining |
|---|---|---|---|---|
| wide | 1 | 0.311 (el8301, +7.75, 0.38 mm, 3.45 mm) | 0.053 | 318 to 1064 K |
| wide | 2 | 0.392 (el8301) | 0.068 | 318 to 1064 K |
| wide | 3 | 0.4995 (el8282, +7.75, 0.19 mm, 2.86 mm) | 0.111 | 318 to 1129 K |
| tight | 1 | 0.258 (el5618, +0.75, 0.40 mm, 1.33 mm) | 0.052 | 314 to 1115 K |
| tight | 2 | 0.380 (el6343, +2.75, 0.04 mm, 1.98 mm) | 0.085 | 315 to 1185 K |
| tight | 3 | 0.521 (el6146, +2.25, 0.04 mm, 0.75 mm) | 0.116 | 315 to 1192 K |

Wide design, fire 3, at the named points: hs_x4 0.424, channel centre hc_x0 0.382, x = +8 mm 0.4995, runner-up more than 3 mm from the top el7687 (+6.25 mm, hot face) 0.490. Tight: hs_x4 0.338, hc_x0 0.289, runner-up el6535 (+3.25 mm) 0.515. Of the wide top element's 3-fire D, 30 % is made below 750 K, 15 % between 750 and 950 K and 56 % between 950 and 1150 K (the 1033 K ductility trough); none above 1150 K. Both designs add 0.11 to 0.15 per fire after fire 1.

Coolant-zone test (wide design, 3 fires, `abaqus3d_sector_duct.csv` design `R2_1.5rt_zinterp`). The coolant-side h_c and T_b come from a march that is averaged over 8 zones (edges at -25, -14, -7, -3, 0, +3, +7, +14, +25 mm) and the first runs applied each zone's values as a step. The test replaces the steps by a linear interpolation in x between the zone mid-points (-19.5, -10.5, -5, -1.5, +1.5, +5, +10.5, +19.5 mm; constant beyond the first and last), with one film surface per element column so every edge is smoothed; the coolant pressure was already one amplitude for all zones. Nothing else changed (`CZ_INTERP=1` in `gen_sector3d_core.py`; the default deck is unchanged). The interpolation is an assumption about how the zone values are distributed and gives no new coolant result.

| Quantity, after fire 1 / 2 / 3 | Stepped zones | Interpolated zones |
|---|---|---|
| Largest D in the liner | 0.311 / 0.392 / 0.4995 (el8301 then el8282, x = +7.75 mm) | 0.250 / 0.379 / 0.506 (el7687, x = +6.25 mm, hot face) |
| x = +8 mm element (el8263) | 0.233 / 0.352 / 0.470 (interpolated run; stepped: 0.271 / 0.386 / 0.4995 at el8282) | |
| hs_x4 | 0.190 / 0.307 / 0.424 | 0.189 / 0.304 / 0.420 |
| Channel centre | 0.164 / 0.273 / 0.382 | 0.165 / 0.274 / 0.384 |
| Channel floor, x = +4.5 ± 1 mm, largest coolant-face element | 0.237 / 0.259 / 0.278 (el6995, 0.72 mm deep) | 0.227 / 0.239 / 0.247 (el7187, then el6995) |
| Channel-centre peak T, plastic range fires 1 / 2 / 3 | 1282 K, 2.215 / 1.223 / 1.229 % | 1282 K, 2.212 / 1.221 / 1.228 % |
| Rib x = +4 peak T, plastic range | 1289 K, 3.64 / 1.54 / 1.53 % | 1288 K, 3.50 / 1.50 / 1.49 % |

The maximum D moves from +7.75 to +6.25 mm (in the stepped run +6.25 mm was the runner-up at 0.490) and its value does not change (+1 %), so the +6 to +8 mm maximum is set by the geometry and the wall temperature there and not by the step at +7 mm. The stepped numbers were re-extracted from a repeat of the stepped centroid run, which reproduces the first one to four digits. The channel floor holds about half the hot-face D and gains about 0.01 to 0.02 per fire after fire 1; the floor value has not been checked on the fine mesh on the centroid basis (the earlier fine-mesh check was on extrapolated nodal values).

Where: the wide maximum is on the hot face over the channel at x = +6 to +8 mm, where the channel height is rising from 1.9 to 2.2 mm (1.5 mm up to x = +3, 3.0 mm at about +13 mm) and 1 mm downstream of the coolant-zone edge at x = +7 mm (h_c, T_b, p are constant per zone and step there). These points are on the smooth hot face, not at a corner; the 0.2 mm channel-corner fillet is about 0.6 mm from the rib line at coolant-face depth. Whether the step at +7 mm contributes is not tested. Mesh, fire 1, element-nodal PEEQ maximum within 0.3 mm of the point, production mesh to fine mesh: x = +8 mm hot face 0.0766 to 0.0782, +7.75 mm 0.0720 to 0.0772, +6 mm 0.0640 to 0.0603, hs_x4 0.0514 to 0.0519, channel centre 0.0363 to 0.0363. The coolant-face maximum at x = +4.5 mm is an extrapolated nodal value on the channel floor and grows with refinement (0.0794 to 0.0914, +15 %); it does not set D and is not used.

### Bare wall at gas scale 0.247, wide design, 3 fires (no deposit)

The lower gas-side coefficient case (scale 0.247 on the JPL clean-gas profile, no 30 µm silica; `params_s65r2_s247_bare.json`, design `R2_1.5rt_s247_bare` in `abaqus3d_sector_r2_fires.csv` and `abaqus3d_sector_duct.csv`) on the wide design, same mesh m, same tied side faces, same 3-fire history. Only the gas-side coefficient and the coolant-side boundary values differ from the 1.0-scale bare run. All three fires converged.

| Point | Peak T (K) | Range, fire 1 / 2 / 3 (%) | PEEQ after fire 1 / 2 / 3 (%) | D_used after fire 1 / 2 / 3 |
|---|---|---|---|---|
| Rib hot face x = +1.0 mm (hottest) | 1175 | 2.64 / 1.17 / 1.16 | 3.8 / 6.1 / 8.4 | |
| Rib hot face x = +1.5 mm (largest range) | 1172 | 2.69 / 1.19 / 1.18 | 3.9 / 6.2 / 8.6 | |
| Channel centre x = 0 | 1174 | 2.10 / 1.17 / 1.17 | 3.3 / 5.6 / 7.9 | 0.145 / 0.236 / 0.327 |
| Rib hot face x = +4 mm | 1124 | 2.22 / 0.86 / 0.85 | 3.1 / 4.7 / 6.4 | 0.134 / 0.202 / 0.271 |

The largest D_used in the liner is 0.161 / 0.251 / 0.343 after fires 1 / 2 / 3 (el6339 / el6351 / el6350, x = +2.75 mm, hot face, 1 mm off the rib line; runner-up more than 3 mm away el5955 at x = +1.75 mm, 0.338 after fire 3), straining at 312 to 1122 K. The +8 mm point reads 0.044 because the hot wall is 150 K cooler at that x. Peak T never reaches 1255 K, so no plastic value is taken beyond the table.

Hand calculation (same tool, same inputs): x = 0 steady hot-wall 1179 K (coolant-side 791 K, 9.03 MW/m²), range 0.52 to 1.21 %, collapse factor 26x. Abaqus 1174 K peak at the channel centre (-0.4 %) and a cyclic range of 1.17 % in fires 2 and 3, inside the hand band at its upper end; fire 1 reads 2.1 % because it includes the first-cycle yield from the stress-free state, which the hand calculation does not treat. The boiling flags from the BSEP transient for this case (wall superheat from 5.65 s, bulk boiling from 7.3 s) fall after the end of burn; nothing after them is modelled.

### Pictures, wide design, fire 3 (Abaqus/Viewer, `sec_stress_tr.odb`)

Slab of elements with centroids at x = +3.5 to +4.6 mm (the hot-spot rib point is at x = +4 mm), looking along the axis; the hot gas face is the lower right, the open hole is the coolant channel. Results: the 30 µm silica case, gas scale 1.0, mesh m. Temperatures in K, displacements in m, PEEQ dimensionless (PEEQ nodal values are averaged across elements at the 75 % threshold, so the maximum in the legend, 0.117, is a smoothed element-nodal value; the integration-point maximum at x = +4 mm is 0.1117).

![T at the end of the fire-3 steady step](img/abaqus3d/r2_NT11_f3_end_P2_x4.png)

Temperature at the end of the fire-3 steady step (t = 3.3 s of the fire): 1238 K at the hot face, about 390 K at the coolant side of the shell.

![PEEQ after fire 3](img/abaqus3d/r2_PEEQ_f3_end_P4_x4.png)

Equivalent plastic strain after the fire-3 soak: confined to the hot-face layer of the liner at this x, with the largest values at the hot face; the shell and the coolant side show none.

![Displacement at the end of the fire-3 steady step, 20x](img/abaqus3d/r2_U_f3_end_P2_x4_x20.png)

Displacement magnitude at the end of the fire-3 steady step, drawn 20 times with the undeformed outline in grey. The 0.10 to 0.12 mm total is mostly the thermal growth of the whole sector; the 0.02 mm spread across the slab (legend 0.102 to 0.122 mm) is what the channel and the temperature gradient add.

## Final design, three fires (`abaqus3d_sector_design_*.csv`)

Basis: `configs/e5_60bar_2kN_design.yaml` as `abaqus/sector3d/params_design_jpl_um30.json` (sha256 `dd6ab99e…5110047a4`, the hash was checked again on the remote host after the file was assembled there): the new bell, 65° split channels, 90 bar(g) IPA, JPL-matched median clean-gas heat load, 30 µm silica layer, Haynes conductivity, 3 fires. The set-up is the corrected one of the tight run above: side faces tied in temperature and displacement, soak controls, restart output, m mesh (51 744 nodes), centroid output at every increment, heat_ss, heat_tr, then stress_tr. The stress run took 40 min on 6 CPUs. Throat arc (0.382 r_t), channels, 0.8 mm liner, closeout and T0 are those of the tight run.

What differs from the tight-run input: the hot-face radius after the throat is smaller (−0.005 mm at x ≤ +1 mm, −0.08 mm at +3, −0.35 at +9, −1.08 at +25); gas-side h_g is +1.3 % at x = +3 mm, +3.9 % at +9, +6.7 % at +15 and +10.5 % at +25 (up to 273 W/m²K); the steady coolant h_c is 2 to 7 % higher in the zones from x = −25 to +7 mm and 22 % higher from +14 to +25 mm, with the transient h_c 1 to 7 % higher around the throat; the coolant bulk temperature is 2.0 to 2.3 K higher; the coolant pressure is within 0.7 %. Times, recovery temperatures and the start-up factors are identical.

### Temperature

| | Final design | Tight run |
|---|---|---|
| Steady plateau (`heat_ss`), hot face over the rib, x = 0 | 1238 K (channel centre 1228 K) | 1242 K |
| Start-up peak, hot-face rib probe | 1306.8 K at x = +0.5 mm | 1316.7 K at x = +0.5 mm |
| Start-up peak, hot face behind channel centre, x = 0 | 1300.3 K | 1311.0 K |
| Hand calculation, steady, x = 0 | 1262.6 K, 10.83 MW/m², 1-D wall | 1266.9 K, 10.81 MW/m² |

The hand calculation is the 1-D wall with the same inputs; it sits 25 to 35 K above the steady solve for both designs, as in the earlier runs. Paired side-face nodes differ by 0.0 K in the steady solve.

### Plastic strain (probe nodes, hot-face rib line unless stated)

| Point | Fire | T peak (K) | Range (%) | Accumulated PEEQ (%) | Tight run: range / accumulated (%) |
|---|---|---|---|---|---|
| Worst range, x = +1.5 (fire 1), +2 (fires 2, 3) | 1 | 1250.0 | 3.662 | 5.291 | 3.934 / 5.543 (x = +1.5) |
| | 2 | 1225.3 | 1.735 | 8.069 | 1.842 / 8.500 (x = +2) |
| | 3 | 1225.3 | 1.728 | 11.433 | 1.836 / 12.049 (x = +2) |
| Largest accumulated, x = +1.5 | 1, 2, 3 | 1250.0 | 3.662, 1.669, 1.669 | 5.291, 8.607, 11.919 | |
| Hottest, x = +0.5 | 1, 2, 3 | 1306.8 | 3.349, 1.180, 1.144 | 4.397, 6.619, 8.809 | 3.409, 1.201, 1.163 (1316.7 K) |
| Channel centre, x = 0 | 1, 2, 3 | 1300.3 | 1.863, 0.908, 0.899 | 2.578, 4.187, 5.811 | 1.856, 0.906, 0.893 / 2.500, 4.088, 5.692 |
| Rib, x = +4 | 1, 2, 3 | 1216.5 | 2.378, 1.181, 1.187 | 3.556, 5.916, 8.280 | |
| Coolant-side centre `cc_x0` | 1, 2, 3 | 918.7 | 1.862, 0.013, 0.022 | 1.760, 1.750, 1.728 | |

Hand calculation at x = 0 (the 1-D band between fully restrained and free-bending liner): range 0.64 to 1.36 %. The channel centre in fires 2 and 3 (0.90 %) is inside it; fire 1 includes the first-cycle yield from the stress-free state, which the hand calculation does not treat. The rib probes at x = +1.5 to +2 mm are above the band (1.67 to 1.73 % against 0.56 to 1.19 % at x = +2): the 1-D wall has no rib restraint, and the tight run showed the same excess (1.84 %). The coolant side shakes down after fire 1.

### Ductility used (`abaqus3d_sector_design_duct.csv`)

Same method as above: per-increment sum of ΔPEEQ / ln(1 + e(T)) at element centroids over the whole liner, T the element mean of the two frames; a damage-ordering index and no life.

| Location | After fire 1 | After fire 2 | After fire 3 | Tight run (fires 1, 2, 3) |
|---|---|---|---|---|
| Worst point in the liner | 0.230 (el6727, x = +3.75 mm, hot face, 2.10 mm from the rib line) | 0.365 (el6343, x = +2.75, hot face) | **0.507** (el6146, x = +2.25, hot face, 0.74 mm from the rib line, 314 to 1186 K while straining) | 0.258, 0.380, 0.521 (el6146 in fire 3) |
| Runner-up more than 3 mm away | 0.230 (el8301, x = +7.75, 0.38 mm deep) | 0.360 (el5954, x = +1.75) | 0.498 (el6535, x = +3.25) | 0.242, 0.365, 0.515 |
| Rib x = +4 | 0.152 | 0.250 | 0.347 | 0.148, 0.243, 0.338 |
| Channel centre x = 0 | 0.134 | 0.213 | 0.294 | 0.133, 0.211, 0.289 |
| x = +7.75 mm | 0.220 | 0.319 | 0.425 | |
| Channel floor (coolant face), near x = +1 (node c1) | 0.193 | 0.202 | 0.210 | 0.240, –, 0.300 |
| Channel floor, x = +3.75 | 0.129 | 0.131 | 0.132 | |

The worst point is the same element as in the tight run in fire 3 and 3 % lower. The channel floor is 20 to 30 % lower than in the tight run. That is a run-to-run difference and is no uncertainty estimate: the coolant-face increment is small (PEEQ 0.04 against 0.11 at the hot face), the input differs from the tight run by 2 to 7 % in h_c and 2 K in bulk temperature there, and the tight-run floor kept straining in fire 3 while this one barely does.

### Thickness (`abaqus3d_sector_design_thickness.csv`)

Liner (hot-face to coolant-face radial displacement), µm, positive = thicker; end of steady burn / after soak. Final design, fires 1, 2, 3: x = 0: +24.9 / +9.4, +25.5 / +9.9, +25.9 / +10.3 (tight +25.9 / +10.0, +26.7 / +10.7, +27.2 / +11.2); x = +3: +21.9 / +7.9, +21.8 / +7.8, +21.8 / +7.8 (tight +21.8 / +7.9, +21.7 / +7.9, +21.8 / +7.9); x = −3: +22.3 / +6.1, +22.0 / +6.0, +22.0 / +6.0. Rib stack at x = +3: +25.4 / +4.9, +25.3 / +4.9, +25.3 / +4.9. Nowhere thinner than at the start.

### Pressure collapse (`abaqus3d_sector_design_collapse.csv`)

Same method as the corrected-field collapse above: transient end-of-steady-burn field of fire 1 held, coolant-minus-gas pressure difference per zone ramped to 40× its operating value, nonlinear geometry. Max PEEQ with the thermal load only 0.0558 (tight 0.071, wide 0.048), unchanged until 34× (0.0558 at 34.2×), new plasticity from about 35× (0.0613 at 36.1×, 0.0654 at 36.8×), 0.0874 at 40×; maximum displacement 0.230 mm and falling. No collapse to 40× (about 196 MPa). Hand calculation (clamped strip over the channel width, three hinges): 17.3× at x = 0 and 24.2× at x = −3 (tight parameters 16.8× and 23.5×), a lower bound without fillets or membrane action. A limit-load check; it gives no rupture-life prediction.

### Pictures, final design, fire 3 (Abaqus/Viewer, `sec_stress_tr.odb`)

Same views as the wide-design pictures: the slab of elements with centroids at x = +3.5 to +4.6 mm looking along the axis, hot-gas face at the lower right, the open hole is the coolant channel. The worst ductility point of this run (x = +2.25 mm) is outside this slab; its strain history is in the duct CSV.

![T at the end of the fire-3 steady step](img/abaqus3d/design_NT11_f3_end_P2_x4.png)

Temperature at the end of the fire-3 steady step: 390 to 1175 K over the slab (hot face to coolant side of the shell).

![PEEQ after fire 3](img/abaqus3d/design_PEEQ_f3_end_P4_x4.png)

Equivalent plastic strain after the fire-3 soak, element-nodal (averaged at 75 %, so the legend maximum 0.120 is a smoothed value; slab range −0.004 to 0.122). Confined to the hot-face layer of the liner at this x; the shell and the coolant side show none.

![Displacement at the end of the fire-3 steady step, 20x](img/abaqus3d/design_U_f3_end_P2_x4_x20.png)

Displacement magnitude at the end of the fire-3 steady step, drawn 20 times: 0.104 to 0.120 mm over the slab, mostly the thermal growth of the whole sector.

## Channel split, local 3-D (x = −23.8 mm; `abaqus3d_split_*.csv`)

Question: at the one place each E5 channel divides in two, does the nose of the dividing wall, or the wider liner opening next to it, concentrate strain enough to use more ductility than the throat's 0.507 after three fires? Answer from this model: no. The worst point in the clean part of the cell is the hot-face liner at the root of the nose, **0.161 ductility used after three fires on the coarse mesh and 0.189 on the finer mesh** (coarse 0.104, 0.133, 0.161 and fine 0.113, 0.151, 0.189 after fires 1, 2, 3), 2.7 to 3.2 times below the throat and 1.7 to 1.8 times the plain channel just upstream (0.090 coarse, 0.113 fine). Strain range is highest at the nose (1.55 % in fire 1 against 1.16 % in the plain channel, coarse mesh) and ratchets by about 0.03 of ductility per further fire. With the gas-side coefficient raised 30 % as an upper bound the nose root reaches 0.453 after three fires (steady hot face 1274.5 K), 0.89 of the throat's main-case value, ratcheting by 0.12 per fire; see the upper-bound subsection.

### Model

Geometry from `abaqus/sector3d/params_split_local.json`, the same shape as `docs/e5/channel-split.md` and `tools/e5_channel_split.py`: 0.8 mm liner, 3.0 mm channel height, 1.0 mm closeout, 0.2 mm fillets, 1.5 mm channel width, pitch 5.2147 mm (single) and 2.6073 mm (branch), 65° helix, nose at s = 3.068 mm with 0.25 mm radius, 10 mm transition. s runs along the channel, n across it, z from the hot face (z = 0) to the outer closeout face. Single channel at s < 0, two branches from s ≈ 11 mm. Loads and tables are those of the final design: gas film h = 3418.7 W/m²K, recovery temperature 2772.7 K, bulk coolant 345.7 K, coolant 7.434 MPa, chamber gas 5.930 MPa (differential 1.505 MPa), IN718 Haynes conductivity, 30 µm silica layer, strength tables of `params_design_jpl_um30.json`, three fires (2.2 s start-up, 3.3 s steady, 2.2 s shutdown, 300 s soak), C3D20R and DC3D20.

The task proposed periodic cuts at n = ±2.607 mm. These pass through the lower branch void for s > 7.1 mm, so a solid-only cut plane does not exist there. The cell instead has its cuts at n = −3.911 and +1.304 mm (0.554 mm of rib either side), a parallelogram whose end faces follow the lattice vector (11.183, 5.2147) mm, so that its two end faces are one lattice translation apart. Paired side-face nodes match exactly and carry identical displacement and temperature (`*Equation`, DOF 11 included).

Mechanics: the macro in-plane strain is free (one dummy node whose displacement is the jump across the cell, so the cell grows with the average wall and the stress is the local one), no macro bending. The cell has no rigid-body restraint from the periodicity, so two pins remove the rigid-body motion: node 80682 in x and y and node 82097 in y, both on the closeout outer face at the cell ends.

Meshes: coarse 86 912 nodes and 18 258 elements with 0.08 mm edges at the nose; fine 111 399 nodes and 24 115 elements with 0.04 mm edges at the nose and layering through the thickness (8, 6, 3) against (5, 6, 3). Fine mesh: minimum corner triple product 1.6 × 10⁻⁵ mm³, no negative element, 2 897 periodic node pairs.

### What the cell ends do (excluded, labelled)

The slanted adiabatic end faces warm the first 3 to 5 mm of liner by 50 to 70 K (global hot-face maximum 1187.9 K at s = −19.1 mm, the same value in the plain-channel check), and the rigid-body pin on the closeout outer face of the right end gives a local stress concentration (element 17008, s = 29.7 mm, 0.423 ductility used, 294 to 441 K, nowhere near the nose). Both are artefacts of the cell, not of the wall. All results below use elements at least 10 mm in s from the cell end of their own n-row (9 514 of the 18 258 elements); the threshold is conservative for the left end. Nothing in the result list is inside that margin.

### Steady heat field (`abaqus3d_split_steady.csv`)

| | Hot face (K) | At |
|---|---|---|
| Local 3-D model, coarse and fine mesh, peak of the window s = 0 to 10 mm | 1149.0 | s = 0.24 mm, n = −3.35 mm |
| Parent estimate at the split | 1135 to 1146 | |
| Plain straight channel, this cell type, rib centre, 0.01 mm fillet | 1117.6 | mid-cell |
| 2-D finite difference, plain channel (hand calculation) | 1115.7 to 1118 | rib centre |
| 2-D finite difference with layer means (`tools/abaqus_split_fd2d.py`) | 1110.4 cell centre, 1115.1 at the face; channel centre 1035.1 and 1040.2 | rib centre |
| Parent plain-channel 3-D FV and 2-D FE | 1109 and 1117 | |

The peak is +3 to +14 K above the parent range. About 9 to 10 K of that is the sector's fillet map (the 0.2 mm fillet map removes 4.2 % of the wetted film area, 369.9 against 386.0 mm², and warms the plain channel by 9 to 10 K against the 0.01 mm fillet; the split run carries the same bias, which has not been resolved). The peak sits on the rib at the cell side face just upstream of the nose (s = 0.24 mm), not at the nose; the hot-face minimum of the window (1037.4 K) is at s = 4.85 mm over the wide channel opening. The temperatures are identical on both meshes, so the heat field is mesh independent at this size.

![Hot-face temperature at the end of the fire-1 steady step](img/abaqus3d/split_NT11_f1_end_P2_hotface.png)

Hot-face temperature at the end of the fire-1 steady step (Abaqus/Viewer, `sp_stress_tr.odb`, step C1P2 time 3.3 s, coarse mesh), looking at the hot-gas face, s increasing to the left, window s = −9.5 to +16.5 mm, n = −3.9 to +1.3 mm, legend 1000 to 1180 K (1187 K is the cell-end artefact). The 1140 to 1160 K region at lower centre-right is the hot rib of the single channel (s ≈ −4 to +1 mm), the cool pocket at centre is over the wide channel opening just past the nose, and the warm and cool bands at the right are the ribs and channels of the branches.

### Strain and ductility used (`abaqus3d_split_fires.csv`)

Same bookkeeping as the sector runs: ductility used = Σ ΔPEEQ / ln(1 + e(T)) over the integration-point history, e(T) the IN718 table (0.206 at 294 K, 0.226 at 700 K, 0.218 at 811 K, 0.251 at 922 K, 0.121 at 1033 K, 0.68 at 1144 K, 1.299 at 1255 K); plastic range is the maximum over frame pairs of the equivalent of ΔPE (engineering shear, weight 0.5). Element-centroid values, coarse mesh, clean region.

| Place (worst element) | Plastic range, fire 1 / 2 / 3 (%) | PEEQ after 3 fires (%) | Ductility used after 1 / 2 / 3 |
|---|---|---|---|
| **Nose root, hot-face liner** (el 1608, s = 3.3, n = −0.31) | 1.55 / 0.23 / 0.22 | 2.67 | **0.104 / 0.133 / 0.161** |
| Transition liner away from the nose (el 726, s = 9.8) | 1.36 / 0.18 / 0.17 | 2.20 | 0.089 / 0.109 / 0.128 |
| Branch channel liner (el 615, s = 17.4) | 1.32 / 0.22 / 0.20 | 2.33 | 0.086 / 0.110 / 0.134 |
| Plain single channel liner (el 61, s = −5.9) | 1.16 / 0.16 / 0.16 | 1.65 | 0.068 / 0.079 / 0.090 |
| Nose, divider-wall side (el 9049, s = 3.1, z = 0.93) | 1.01 / 0.07 / 0.04 | 1.32 | 0.056 / 0.062 / 0.065 |
| Closeout near the nose | 0.22 / 0 / 0 | 0.22 | 0.011 / 0.011 / 0.011 |
| Throat, final design (`abaqus3d_sector_design_duct.csv`) | | | 0.231 / 0.365 / 0.507 |

The nose is 1.8 times the plain channel and 1.2 times the branch channel. About 0.10 of the 0.16 is used in the first fire, as in all the other classes (the first start-up yields the virgin material), and the later fires add 0.03 each. At the nose the element-nodal value at the hot-face corner node (s = 3.36, n = −0.32) is 3.8 % PEEQ against the 2.7 % element-centroid value (1.4 times); scaling the coarse ductility by that gives about 0.23, which is 2.2 times below the throat; the fine-mesh nodal value was not extracted. The throat's 0.507 is on the same centroid basis. The 2-D three-fire slice of the plain channel before the split gave 0.15 in an earlier run; this 3-D plain channel gives 0.090 (the difference was not run down: the 2-D slice has generalised plane strain and a different fillet and mesh).

![Accumulated plastic strain after fire 3](img/abaqus3d/split_PEEQ_f3_end_P4_hotface.png)

Equivalent plastic strain after the fire-3 soak, element-nodal (75 % averaging), hot-gas face, same window and orientation, legend 0 to 0.030 (grey is above). The bright oval at the centre is the nose root (s = 3.3, n = −0.3); the grey streaks along the left are the ribs of the branch channels (s > 7 mm) and of the transition. The legend maximum of the whole cell (0.674) is in the cell-end artefact. Nodal averaging smooths the peak: the highest hot-face nodal value in s = −12 to +18 mm is 0.038 at the nose root corner.

### Hand calculation next to the Abaqus number

`tools/abaqus_sector3d_handcalc.py` has no split case, so `tools/abaqus_split_fd2d.py` solves a 2-D finite-difference cell of the plain single channel (0.8 mm liner, 1.5 mm channel, 1.0 mm closeout, same h and temperatures) gives the mean temperatures of the layers: liner 1024 K (1110 K hot face over the rib, 1035 K over the channel), rib band 661 K, closeout 485 K, so the structure that holds the liner (rib band plus closeout) averages 595 K. A clamped bilayer then fixes the strain the liner must take: liner area 2.09 mm² and structure area 5.93 mm² per half pitch (the structure carries 0.82 of the mismatch), mismatch α(T) integrals 0.45 to 0.52 %, through-thickness gradient 0.14 to 0.22 %, biaxial factor 1/(1 − ν) with ν = 0.29, E(970 K) = 159 GPa, E(600 K) = 183 GPa, σ_y(1110 K) = 385 MPa, minus the yield strain. The steady mechanical plastic strain comes out at **0.57 to 0.58 %**. If the structure is still at 300 K and the liner at 900 K (start-up bound) it is about **1.0 %**. Abaqus first-fire plastic ranges are 1.16 % (plain channel), 1.32 to 1.36 % (branch and transition) and 1.55 % (nose).

The Abaqus numbers sit above the hand bracket of 0.57 to 1.0 %: the plain channel by 16 % above its top (1.16 %), the branches by 32 to 36 %, the nose by 55 % (1.55 %). The hand bracket has no corner constraint at the rib, no hardening and no start-up overshoot, and a clamped bilayer is not a stress concentration at a re-entrant corner. The nose is 34 % above the plain channel in Abaqus (1.55 against 1.16 %), which is the corner effect and is not in the hand calculation. The later fires (0.16 to 0.23 %) are elastic-plastic cycling around the shaken-down state and have no hand counterpart. Pressure bending of the liner strip over the channel is negligible: clamped strip σ = Δp w² / (2 t²) = 2.65 MPa at w = 1.5 mm and 6.2 MPa at a 2.3 mm opening for Δp = 1.505 MPa, so the strain is thermal.

### Pressure collapse

Method as in the corrected-field collapse above: the end-of-steady-burn field of fire 1 is held (coarse mesh, steps C1P1 and C1P2 as in the stress run), then the coolant-minus-gas differential is ramped from its operating value 1.505 MPa to 40 times (60.2 MPa) in one static step (`sp_coll6`, `abaqus3d_split_collapse.csv`).

- **Nonlinear geometry did not run.** The same step with nlgeom switched on stopped at the very first increment in five variants (straight thermal and pressure ramp from 293 K, burn history then ramp, ramp with the temperature field re-read from the heat file, `*Static, stabilize` with the pins removed, the whole left end face held in x with one node held in y): "strain increment exceeded fifty times the strain to cause first yield", negative eigenvalues, residuals at the dummy node and at closeout nodes next to the pins. The cause was not isolated. The step with small displacements runs to 40 times in 62 increments. The result below is therefore a small-displacement result and has no membrane stiffening.
- **Clean region: no collapse to 40 times.** The highest element-nodal plastic strain in the clean region rises from 0.0188 at the start to 0.0194 (3×), 0.0209 (7.5×), 0.0228 (14×), 0.0246 (20.5×), 0.0265 (27×) and 0.031 at 40× (60.2 MPa), always at the divider-wall nose root (element 9049, s = 3.0, n = −0.48, z = 0.86). The curve is smooth, with no change of slope and no load at which the strain runs away.
- **The cell ends do flow.** In the end zones (the 1188 K end faces, the free-jump cell and the pins) the plastic strain grows from about 1.7× on: 0.3 at 10×, 1.5 at 20×, 4.5 at 40× on the s = −12 to +18 mm window, with the largest nodal displacement change of the cell going from 0.13 mm at 1.7× to 13.7 mm at 40×. This is the cell end artefact deforming, not a wall mode, and it is also why the run cannot give a collapse factor: it gives a lower bound of 40 for the clean region and says nothing above that.
- **Hand calculation.** Clamped strip over the opening, three hinges, p_c = 16 M_p / w², M_p from the 0.8 mm liner with the linear temperature profile 1110 K (hot face) to 927 K (coolant side) of the finite-difference hand cell above and the yield table of the deck (385 MPa hot face, 953 MPa coolant side): M_p = 108.7 N. Factor on the 1.505 MPa differential: 514 at the 1.5 mm channel, 218 at 2.3 mm, 128 at 3.0 mm, 72 at 4.0 mm. With the 1149 K peak hot face and 930 K coolant side (σ_y 228 and 948 MPa) M_p = 92.0 N and the factors are 435, 185, 109 and 61. The widest opening at the split, the two branches and the nose between them, is about 3.5 mm: 80 to 94. These are lower bounds (no fillets, no membrane action) and they sit above the 40× tested, so the model is consistent with no collapse to 40×. The throat is the weak point for collapse (17.3 to 24.2× above), not the split.
- **Caution on the cell.** With the macro in-plane strain free the cell carries no hoop membrane stress from the channel pressure (σ_θ ≈ p r / t of the whole ring wall); the full-sector collapse above is the one that includes it. The split cell answers only the local question, the liner and divider wall under the pressure difference.

### Mesh refinement at the nose

Fine mesh: 0.04 mm edges at the nose (coarse 0.08 mm), layering (8, 6, 3) through the thickness against (5, 6, 3), 111 399 nodes against 86 912. `abaqus3d_split_mesh.csv`.

- **Temperature:** the steady hot-face peak and minimum are identical to the digit shown on both meshes (1149.0 K at s = 0.24 mm, n = −3.352 mm; minimum 1037.4 K).
- **Strain, clean region, fires 1 and 2** (fire 3 below the table):

| Class | Ductility used after fire 1, coarse / fine | after fire 2, coarse / fine | Plastic range fire 1 (%), coarse / fine |
|---|---|---|---|
| Nose root, hot-face liner | 0.104 / 0.113 | 0.133 / 0.151 | 1.55 / 1.62 |
| Nose, divider-wall side | 0.056 / 0.072 | 0.062 / 0.091 | 1.01 / 1.19 |
| Plain single channel | 0.068 / 0.075 | 0.079 / 0.094 | 1.16 / 1.23 |
| Transition liner | 0.089 / 0.093 | 0.109 / 0.120 | 1.36 / 1.42 |
| Branch channel liner | 0.086 / 0.093 | 0.110 / 0.124 | 1.32 / 1.40 |

The nose-root liner moves up by 8 % after fire 1 and 14 % after fire 2, the plain channel by 11 % and 19 %, so most of the shift is the finer layering through the thickness (the hot-face element centroid is nearer the hot face), not the nose. The ratio nose root to plain channel is stable (1.51 and 1.61 fine, 1.54 and 1.68 coarse). The divider-wall side of the nose, the sharp internal feature, moves most (29 % and 48 %) and is not converged: its value is small (0.09 after two fires) and its location is not the worst one. Two meshes do not give a convergence order, so no extrapolated value is quoted.

After fire 3 the fine mesh gives, against the coarse values: nose-root liner 0.189 against 0.161 (+17 %, PEEQ 3.16 against 2.67 %, plastic range 0.30 against 0.22 %), plain channel 0.113 against 0.090 (+25 %), transition 0.147 against 0.128, branch 0.155 against 0.134, divider-wall side of the nose 0.109 against 0.065 (+66 %). The nose-root to plain-channel ratio is 1.68 fine and 1.78 coarse. The worst point is the same element region (hot-face liner at the nose root, s = 3.3, n = −0.32) on both meshes. Result to use: nose root **0.19 after three fires** (finer mesh), 2.7 times below the throat's 0.507. The three fine-mesh values (0.113, 0.151, 0.189) are still moving with the mesh (8 to 17 % from one refinement for the liner classes) and are not a converged limit.

### Upper bound: h_g_eff raised by 30 % (`abaqus3d_split_hg30_fires.csv`)

Requested by the E5 design team as an upper bound: the CFD gas-side model reads about 30 % above the JPL measurements at this spot and is known to over-read in the cone. Only h_g_eff changes (3418.7 to 4445 W/m²K); the recovery temperature, coolant side, geometry, mesh (coarse), cell constraints and three fires are those of the main case. The roof lean change (0.1 to 0.4 mm over the channel height, roofs 40 to 45°) is not modelled: vertical side walls as in the main case.

| | Main case | h_g_eff + 30 % |
|---|---|---|
| Steady hot-face peak, window s = 0 to 10 mm (K) | 1149.0 | **1274.5** (s = 0.24, n = −3.35) |
| Hot-face minimum of the window (K) | 1037.4 | 1154.3 |
| 2-D finite-difference hand cell, rib centre, face (K) | 1115.1 | 1236.9 |
| Nose-root liner, plastic range fire 1 / 2 / 3 (%) | 1.55 / 0.23 / 0.22 | 3.71 / 1.37 / 1.37 |
| Nose-root liner, ductility used after fire 1 / 2 / 3 | 0.104 / 0.133 / 0.161 | **0.216 / 0.335 / 0.453** |
| Plain single channel, after fire 1 / 2 / 3 | 0.068 / 0.079 / 0.090 | 0.151 / 0.243 / 0.336 |
| Transition liner | 0.089 / 0.109 / 0.128 | 0.172 / 0.262 / 0.352 |
| Branch channel liner | 0.086 / 0.110 / 0.134 | 0.162 / 0.257 / 0.352 |
| Nose, divider-wall side | 0.056 / 0.062 / 0.065 | 0.076 / 0.099 / 0.122 |

At +30 % the nose-root liner uses 0.453 after three fires, 0.89 of the throat's main-case 0.507, and keeps adding 0.118 per fire (0.216, 0.335, 0.453, PEEQ 5.1, 7.9, 10.7 %), so a linear continuation passes 0.507 during fire 4. The strain range stays at 1.37 % per cycle after the first fire, against 0.22 % in the main case: the high-h wall does not shake down. The nose is still the worst point (1.35 times the plain channel at 0.336, 1.29 times the branch and transition channels); the divider-wall side is 0.12. The steady hot-face peak (1274.5 K) is the same place as in the main case and 125 K above it. The throat was not rerun at +30 %, so the 0.507 it is compared with is a main-case number; at the same upper bound its own value would also be higher and this comparison cannot say which place governs.

Hand calculations next to it. The 2-D finite-difference cell gives +122 K on the rib-centre hot face (1115.1 to 1236.9 K), the 3-D cell +125 K; a lumped 1-D wall from the main-case heat flux (5.55 MW/m², 1.447 × 10⁻⁴ m²K/W of wall and coolant resistance) gives 1296 K. The 3-D cell sits 38 K above the 2-D cell in both cases, the same offset as in the main case (34 K: fillet map and split geometry). The clamped-bilayer steady strain (liner 2.09 mm², structure 5.93 mm², layer means from the finite-difference cell, thermal expansion and E from the deck tables, 1/(1 − ν) with ν = 0.29, minus the yield strain at the hot-face temperature) gives 0.54 % in the main case and 0.94 % at +30 % (liner mean 1135 K, structure 645 K, hot-face yield 102 MPa), ratio 1.7. Abaqus first-fire plastic range for the plain channel is 1.16 and 2.33 % (ratio 2.0), 1.55 and 3.71 % at the nose (2.4); the hand bracket is 2.1 to 2.5 times low on both and moves by about the same factor.

### What is not done or not trusted

- The 9 K fillet-map bias in the steady temperature is not resolved.
- Cell-end artefacts: the end-face temperature effect and the pin concentration are excluded by position, not removed. A longer cell would move them away; the margin of 10 mm in s was set by inspection of the end zones.
- The ductility values are element-centroid. The hot-face corner nodal value at the nose is 1.4 times higher in PEEQ (coarse mesh), so about 0.26 on the finer mesh if the factor carried over (not extracted), still 1.9 times below the throat.
- The mesh is not converged: one refinement raised the nose-root liner value by 8 % (fire 1) to 17 % (fire 3), and the divider-wall side of the nose by 29 to 66 %. A third mesh was not run.
- The plain-channel result of this 3-D cell (0.090) is lower than the earlier 2-D slice (0.15); not run down.
- No uncertainty is attached: the three numbers (0.104, 0.133, 0.161) are one deterministic model with one mesh pair, no held-out residual exists for it.

## Hand calculation next to the Abaqus number

`tools/abaqus_sector3d_handcalc.py` takes the same tables the deck carries (gas h and recovery temperature, coolant h and bulk temperature, wall conductivity, thermal expansion, E and yield) and solves a 1-D steady wall at the channel centre: hot-face and coolant-side wall temperatures from q = h_g (T_aw − T_wg) and the wall conduction, then

Δε_p ≈ α̅ΔT_mismatch − 2 σ_y(T_wg) / E(T_wg)

where the mismatch is the free thermal strain of the hot face relative to the layer that restrains it. Two bounds: restrained by the liner's own coolant-side wall (lower), or by the cold coolant-temperature shell (upper). Nothing in the hand calculation comes from the Abaqus results.

| Case | x (mm) | T_wg (K) | T coolant-side wall (K) | q (MW/m²) | σ_y at T_wg (MPa) | Hand range, lower to upper (%) | Abaqus, channel centre `hc`, cycle 5 (%) |
|---|---|---|---|---|---|---|---|
| Run 2 (58°, 0.247, old k) | 0 | 1233 | 869 | 8.70 | 100 | 0.50 to 1.32 | 0.74 |
| Run 2 | −3 | 1210 | 846 | 8.64 | 135 | 0.49 to 1.27 | 1.16 (`hc_x-3`) |
| Run 3 (65° split, JPL clean gas, 30 µm, Haynes) | 0 | 1267 | 820 | 10.8 | 66 | 0.63 to 1.36 | 0.84 |
| Run 3 | −3 | 1265 | 815 | 10.9 | 66 | 0.64 to 1.36 | 1.30 (`hc_x-3`) |
| Run 3, hot spot on the rib line (3 mm channel zone) | +3 | 1253 | 848 | 9.75 | 69 | 0.58 to 1.36 | 12.1 (`hs_x3`, rib line, not channel centre; **withdrawn**) |
| Corrected, wide (R2 = 1.5 r_t, 30 µm) | 0 | 1266 | 820 | 10.8 | 66 | 0.64 to 1.36 | 1.22 (`hc_x0`, fire 3; 2.22 in fire 1) |
| Corrected, tight (R2 = 0.382 r_t, 30 µm) | 0 | 1267 | 820 | 10.8 | 66 | 0.63 to 1.36 | 0.89 (`hc_x0`, fire 3; 1.86 in fire 1) |
| Corrected, wide, worst rib point | +4 | not computed at x = +4 (hand bracket at x = 0 used) | | | | 0.64 to 1.36 (x = 0) | 1.53 (`hs_x4`, fire 3) |
| Corrected, tight, worst rib point | +2 | 1177 | | | | 0.56 to 1.19 | 1.84 (`hs_x2`, fire 3) |

The corrected channel-centre values lie inside the hand bracket for both designs (1.22 and 0.89 % against 0.64 to 1.36 and 0.63 to 1.36 %). The rib-line worst points sit above the top of the bracket (1.53 % against 1.36 %, +12 %; 1.84 % against 1.19 to 1.36 %, +35 to +55 %): the hand wall is 1-D at the channel centre and has no rib or fillet constraint, and the rib-line Abaqus value also carries the transient temperature, not the steady hand temperature (hand steady 1266 K against Abaqus peak 1282 to 1311 K at x = 0; the 16 to 44 K difference is the start-up overshoot and the local recovery temperature profile). The fire 1 values (2.2 and 1.9 %) are above the bracket because the first fire also yields the virgin material from the as-built state; the hand calculation has no history. The hand calculation was run on `params_s65r2_jpl_um30.json` and `params_s65_jpl_um30.json` (the table rows for x = +2 on the tight design come from the run 3 parameter file, which the corrected tight run reuses).

The Abaqus channel-centre value falls inside the hand bracket. The hot-spot and rib values (4 to 6 % nodal) are far outside it and the hand calculation cannot reach them: it is a 1-D wall at the channel centre, with no corner constraint between the rib and the channel, and the hot spot is where the hot face is pinned by the rib and the fillet. The difference between 0.74 % and the lower bound 0.50 % is the 3-D constraint (the hot face is also restrained axially and the helix), the hardening above yield (hand calculation has none), and the start-up overshoot (46 to 52 K above steady) that the steady wall does not see.

## Agreement with the 2-D cell and the Melan screen

| Quantity at the throat hot face | 2-D Abaqus cell (x = −0.83 mm) | 3-D sector, m mesh (x = 0) |
|---|---|---|
| T, channel centre (K) | 1145.9 | 1150.4 |
| Elastic Mises (MPa) | 2090 | 1777 |
| Elastic hoop S22 (MPa) | −2070 (S11) | −1918 |

The temperatures agree to 0.4 %. The 3-D elastic Mises is 15 % lower. The 3-D model has an axial strain that varies along the throat (the 2-D cell is generalised plane strain, uniform axial strain), 0.2 mm corner fillets, the helix, and it is evaluated at x = 0 and not x = −0.83 mm. These were not separated by runs of their own, so the 15 % is an unexplained difference.

The Melan screen (1.24 steady, 1.39 at the start-up peak) says the hot face cannot shake down elastically. The 3-D model agrees in kind: plastic every cycle at every hot-face probe in the throat region. The screen has no way to give a strain range, and the 3-D run does.

## Mesh convergence

| Mesh | Nodes | Elements | Slices | Steady run time (EP) |
|---|---|---|---|---|
| c | 14,042 | 2,688 | 32 | 11 s |
| m (production) | 51,744 | 10,752 | 56 | 50 s |
| f | 120,558 | 26,144 | 76 | 8 min |

Single start-to-steady load, throat hot face (`abaqus3d_sector_steady.csv`):

| Probe | T c / m / f (K) | Elastic Mises c / m / f (MPa) | Plastic PEEQ c / m / f |
|---|---|---|---|
| `hc_x0` | 1148.3 / 1150.4 / 1150.7 | 1790 / 1777 / 1747 | 0.0140 / 0.0143 / 0.0143 |
| `hr_x0` | 1196 / 1198 / 1198 | 1812 / 1784 / 1745 | 0.0291 / 0.0369 / 0.0365 |
| `hw_x0` | 1170 / 1172 / 1172 | 1928 / 1897 / 1856 | 0.0247 / 0.0251 / 0.0250 |

m against f: T 0.03 % at most, PEEQ 1.1 % at most, elastic Mises up to 2.2 %. The elastic Mises is still falling by about 2 % per refinement, so the elastic peak is not converged; the plastic result is.

The thermal cycle was run on c (3 cycles) and m (5 cycles), not f (several hours). Cycle-3 plastic strain range, c against m: centre 0.845 against 0.797 %, wall 1.32 against 1.23 %, rib 1.79 against 1.80 %. The coarse mesh is 6 to 8 % high at the centre and wall and the same at the rib. The c values were read from the console at three figures.

## What was modelled

One channel pitch (a 40° sector, 1/9 of the circumference) of liner, rib and closeout, x = −25 to +25 mm about the throat. The channel is helical at 65°, so the sector twists about 680° over its length and looks like a spiral in axial views; this is the periodic helical geometry and no mesh fault. The throat radius, channel height (1.5 mm at the throat, rising to 3.0) and the contour are the config's.

| Item | Setting |
|---|---|
| Elements | C3D20R (stress), DC3D20 (heat): quadratic hexahedra |
| Cyclic symmetry | `*Transform` (cylindrical) and `*Equation` on the two sector faces; ends tied to one master node per end (plane sections), one node fixed in the hoop direction |
| Orientation | `*Orientation` cylindrical: S11 radial, S22 hoop, S33 axial |
| Hot-face loads | `*Sfilm` per axial slice, h_g(x) and T0(t) from the march and the start-up transient; gas pressure `*Dsload` |
| Coolant loads | `*Sfilm` in 8 axial zones (edges −25, −14, −7, −3, 0, 3, 7, 14, 25 mm), h_c, T_b and pressure from the transient circuit |
| Cycle | start-up 2.2 s, steady 3.3 s, shutdown 2.2 s (to t = 7.5 s, the transient's own bulk-boiling limit), soak 300 s; five times |
| Heat to stress | sequential: `*Temperature, file=…, bstep, estep` for every step |
| Conductivity | config k(T); ρ = 8170 kg/m³; c_p(T) from the config |
| Elasticity and expansion | E(T), ν(T) Special Metals IN718 (T4); mean α(T) Haynes |
| Plasticity | yield, UTS and elongation of the Haynes wrought plate table at seven temperatures (294 to 1255 K), linear kinematic hardening |
| Reference state | stress-free at 293.15 K |

## Assumptions (every one is a choice, none is fitted)

| Assumption | Why it is there | What it could change |
|---|---|---|
| Corner fillets R = 0.2 mm, in the normal plane | no CAD fillet radius is held for E5 | peak local strain at the channel corners |
| Closeout 1.0 mm | not specified | rib and wall temperatures, hot-face constraint |
| Linear kinematic hardening from yield (plastic strain 0) to UTS at the tabulated elongation, same points at every temperature | the plate table gives three points per temperature, not a cyclic curve | **the ratchet under the rib**: linear kinematic (Prager) hardening is known to ratchet under combined cyclic and mean stress, and no cyclic test is held to bound it. The strain range per cycle is less sensitive |
| Wrought plate properties for LPBF liner | no LPBF elevated-temperature data held | yield and ductility at 1100 to 1250 K |
| Rate-independent plasticity: no creep, no stress relaxation | none modelled | at 1150 to 1250 K and 3 to 5 s the hot face may relax, which would reduce the tensile reload; the model's strain range could be too high or too low |
| Soak: 500 W/m²K film on the channel faces to 293.15 K, hot face adiabatic, 300 s | the transient is invalid beyond 7.5 s (boiling flag); soak returns the section to uniform temperature so the residual stress is read cold | residual stress is insensitive to h as long as the section reaches 293 K; the soak is an assumption |
| No as-built LPBF residual stress | not held | the first cycle only |
| 2.3× residual case, gas scale 0.271 | carried from `tools/e5_startup_stress.py`; no new fit | everything here scales with it |
| Identical cycles | | none |

No uncertainty band is derived. The only held-out comparison is the 2-D cell and the mesh pair above.

## Setup (Abaqus/CAE)

![Mesh](img/abaqus3d/mesh_iso.jpg)
*Production mesh, isometric: the helical sector. 51,744 nodes, 10,752 C3D20R.*

![Mesh section, c](img/abaqus3d/mesh_section_c.jpg)
*Throat cross-section (x = 0.4 mm), coarse mesh c: liner (bottom, hot gas face), channel hole with filleted corners, closeout (top).*

![Mesh section, m](img/abaqus3d/mesh_section_m.jpg)
*Same section, production mesh m: 5 elements through the liner, 6 across the channel height, 3 in the closeout.*

![Mesh section, f](img/abaqus3d/mesh_section_f.jpg)
*Same section, fine mesh f: 7 / 8 / 4.*

![Cyclic constraints and BCs](img/abaqus3d/cyclic_constraints.jpg)
*Constraints and BCs: the cylindrical transform and the equation pairs on the two sector faces (yellow); the axial end ties.*

![Boundary conditions](img/abaqus3d/bcs.jpg)
*BCs alone: the single hoop-direction pin at one end (orange).*

![Heat films](img/abaqus3d/heat_films.jpg)
*Heat model, step P2: the `*Sfilm` conditions (yellow). The hot-face films vary per axial slice; the coolant films step over 8 zones.*

![Pressure loads](img/abaqus3d/loads_steady.jpg)
*Stress model, step C1P2: gas pressure (hot face) and coolant pressure (channel faces, magenta arrows), varying with x.*

## Results (Abaqus/CAE Visualization, cycle 5, x = 0.4 mm plane, hot gas face at the bottom)

Units are SI in the model: stress contours are in pascals. The legend marks "Avg: 75 %" averaging at nodes.

### Temperature through the cycle

![T end of P1](img/abaqus3d/NT11_c5_end_P1.jpg)
*End of start-up (2.2 s): the hot face is just below 1200 K and the gradient has set up through the wall.*

![T end of P2](img/abaqus3d/NT11_c5_end_P2.jpg)
*End of steady burn (5.5 s): 1150 K at the hot face, coolant side and closeout near 300 to 460 K.*

![T end of P3](img/abaqus3d/NT11_c5_end_P3.jpg)
*End of shutdown (7.7 s): the section is nearly uniform, about 430 K.*

![T end of P4](img/abaqus3d/NT11_c5_end_P4.jpg)
*End of the 300 s soak: uniform 293 K.*

![Temperature histories](img/abaqus3d/xy_T_vs_time.jpg)
*Temperature at the throat probes, cycle 5, against time in the cycle: hot face behind channel centre, rib and wall, and the coolant-side surface (lowest). The start-up overshoot at 1.1 s and the 7.7 s shutdown are visible.*

### Stress and plastic strain

![Mises end of P2](img/abaqus3d/Mises_c5_end_P2.jpg)
*Von Mises, end of steady burn: 1.38 GPa peak at the channel corners; the hot face has relaxed to yield.*

![Hoop end of P2](img/abaqus3d/S22hoop_c5_end_P2.jpg)
*Hoop S22, end of steady burn: the closeout is in tension (up to 0.89 GPa) to balance the hot-face compression (to −1.08 GPa at the rib edge).*

![Radial end of P2](img/abaqus3d/S11rad_c5_end_P2.jpg)
*Radial S11, end of steady burn: peaks at the channel corners (1.05 GPa), where the corner fillet concentrates the pressure and thermal load.*

![Axial end of P2](img/abaqus3d/S33ax_c5_end_P2.jpg)
*Axial S33, end of steady burn.*

![Mises end of P4](img/abaqus3d/Mises_c5_end_P4.jpg)
*Von Mises after the soak: the hot-face layer carries 1.2 to 1.3 GPa as residual stress.*

![Hoop end of P4](img/abaqus3d/S22hoop_c5_end_P4.jpg)
*Residual hoop S22 after the soak: tension in the hot-face layer, reaching 1.32 GPa; the closeout is in compression.*

![Axial end of P4](img/abaqus3d/S33ax_c5_end_P4.jpg)
*Residual axial S33 after the soak.*

![PEEQ end of P4](img/abaqus3d/PEEQ_c5_end_P4.jpg)
*Accumulated plastic strain after cycle 5. Only the hot-face layer is plastic. The contour maximum (0.27, at the hot-face corner on the rib edge) is an element-nodal extrapolation to the corner; the probe at the rib centre reads 0.172.*

### Hysteresis and ratcheting

![Hoop stress, rib probe](img/abaqus3d/xy_hr_S22_vs_time.jpg)
*Hoop stress at the rib hot face against time in the cycle, cycles 1 to 5. Cycle 1 starts from zero; cycles 2 to 5 start from the residual +1.2 GPa, drop to −0.95 GPa on start-up, relax to near zero at the steady plateau and return to +1.2 GPa on shutdown.*

![Hoop stress, centre probe](img/abaqus3d/xy_hc_S22_vs_time.jpg)
*The same at the channel-centre hot face (minimum −0.84 GPa).*

![Hysteresis at the channel centre](img/abaqus3d/xy_hc_hoop_loop.jpg)
*Hoop stress against hoop plastic strain at the channel centre: after the first cycle the loop retraces itself (0.46 % width), stable alternating plasticity.*

![Hysteresis under the rib](img/abaqus3d/xy_hr_hoop_loop.jpg)
*The same under the rib: each loop is about 0.8 % wide and the whole loop moves left by about 0.09 % per cycle. This is the ratchet.*

![Plastic strain range](img/abaqus3d/xy_pl_strain_range.jpg)
*Equivalent plastic strain range per cycle (%): the first cycle is the largest, the range is stable from cycle 2.*

![Accumulated PEEQ](img/abaqus3d/xy_peeq_cumulative.jpg)
*Accumulated PEEQ at the end of each cycle (linear growth: 1.5, 2.4 and 2.9 % per cycle for centre, wall and rib). PEEQ counts the path length, so it grows faster than the range.*

![Plastic strain drift](img/abaqus3d/xy_plastic_drift.jpg)
*Residual plastic strain at the end of each cycle, in per cent: rib axial and hoop drift steadily; wall axial drifts more slowly and wall hoop is flat.*

## Reproduce

```
python tools/abaqus_sector3d.py                      # rebuild abaqus/sector3d/gen_sector3d.py (cached boundary data)
abaqus python gen_sector3d.py m                      # decks for mesh level c, m or f
abaqus job=sec_heat_tr cpus=6 interactive            # heat transient
abaqus job=sec_stress_tr cpus=6 interactive          # elastic-plastic, 5 cycles
abaqus python ext_tr.py                              # tr_summary.csv, tr_history.csv
```

`sec_heat_ss`, `sec_stress_ss_el`, `sec_stress_ss_ep` and `ext_ss.py` give the steady convergence set. The production transient took about 1.5 min (heat) and 48 min (stress) on 6 CPUs.
