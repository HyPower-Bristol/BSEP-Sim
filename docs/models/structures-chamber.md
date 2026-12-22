---
stage: structure
about:
  Code: "`bsep_sim/structures/` (`allowables.py`, `chamber_wall.py`, `life.py`, `station.py`)"
  Tests: "`tests/test_structures_*.py`"
  Scripts: "`tools/validate_structures_mus_in718.py` (writes `data/validation/structures_mus_in718_residuals.csv`), `tools/validate_structures_porowski_cu.py` (writes `data/validation/structures_porowski_cu_residuals.csv`)"
---
# Thrust-chamber structures: liner/rib stress screen and ratcheting/LCF life

These models screen the liner for yield and estimate its life in cycles. Elastic stress and cyclic life are separate checks, because thermal stress is secondary and a yield factor above 1 does not give a life.

## Status

| Model | Status |
|---|---|
| Elastic stress screen | VERIFIED against closed forms. UNVALIDATED as a predictor, because no stress or strain data for IN718 chambers exist |
| Strain life by universal slopes | VERIFIED. VALIDATED on wrought IN718 at 300 K only. UNVALIDATED at temperature and for printed material |
| Ligament thinning procedure of CR-165585 | VERIFIED against the report's two worked examples and its printed listing. It was calibrated on copper, so it is UNVALIDATED for IN718 |
| Creep | a separate rupture screen, on the [survival page](structures-survival.md) with proof, burst, buckling, printed IN718, throat growth and trapped liquid |

The ratio `shakedown_ratio` decides whether the life code finds any plastic cycling.

<a id="stress-screen"></a>

## 1. Elastic stress screen (`chamber_wall.py`)

Geometry per station: liner thickness t, channel width l (ligament span, normal to the channel), rib width w, hot-wall radius r. Loads: coolant pressure \(p_c\), gas pressure \(p_g\) (\(\Delta p = p_c - p_g\)), \(T_{wg}\), \(T_{wc}\).

| Quantity | Form | Source |
|---|---|---|
| Hoop, tube form | \(\sigma = \Delta p \, r / t\) | SP-125 eq 4-27, first term (thin cylinder). Used by the E4 team script. An upper-bound form for a ribbed liner; reported separately (`sf_yield_tube`) |
| Thermal gradient | \(\sigma_{th} = \dfrac{E \alpha \, \Delta T}{2 (1 - \nu)}\), \(\Delta T = T_{wg} - T_{wc}\) | SP-125 eq 4-27, second term \(E \alpha q t / (2 (1 - \nu) k)\); CR-165585 eq 25 |
| Ligament bending | beam clamped at both ends: \(M(0) = -p l^2/12\), \(M(l/2) = +p l^2/24\), \(S = p l/2\), \(\sigma_b = 6M/t^2\) | CR-165585 eqs 19–20 + beam theory |
| Rib tension | \(\sigma_{rib} = \Delta p \, (l + w)/w\) | static equilibrium of one pitch |
| Jacket hoop | \(\sigma = p_c r_j / t_j\) (optional) | thin cylinder |
| Closeout mismatch (when `Structures.closeout_thickness` is set) | liner, ribs and closeout share one mean strain (hoop and axial); \(\varepsilon_0 = \sum A_i \varepsilon_i / \sum A_i\) over liner \(t(l+w)\) at \((T_{wg}+T_{wc})/2\), ribs \(w h\) at \((T_{wc}+T_{closeout})/2\) (assumption) and closeout \(t_c(l+w)\) at \(T_{closeout} = T_b\). \(\sigma_{mm} = \frac{E}{1-\nu}(\varepsilon_0 - \varepsilon_{liner})\), equibiaxial, uniform through the liner | compatibility + force balance (closed ring, long cylinder) |
| Combined | biaxial von Mises at hot/cold face × rib root/midspan; hoop = bending ± thermal + \(\sigma_{mm}\), axial = ± thermal + \(\sigma_{mm}\) | none |
| Hot-face Melan ratio | largest hot-face von Mises stress over \(S_y(T_{wg}) + S_y(T_{start})\). Above 1 means cyclic plasticity at the hot face | elastic shakedown, stress-free uniform start |

Sign pattern: coolant pressure pushes the ligament toward the gas side, so the rib root is in tension on the coolant face and compression on the hot face, and midspan is in tension on the hot face. Thermal stress is compressive on the hot face. Yield is evaluated with Sy at each face's own temperature.

**Verification** (`tests/test_structures_wall.py`, `tests/test_structures_chamber_wall_mismatch.py`): thin-cylinder hoop to 1e-3; beam M, σ and shear closed forms; rib equilibrium; equibiaxial von Mises identity; mismatch zero when isothermal and exact in the two-member limit.

**Closeout restraint, against 2-D FE** ([verification](../verification/wall-2d-conduction.md)):
- **Without the closeout term:** the screen is 3-4× non-conservative at the hot face.
- **With it, on 1-D march temperatures:** the hot-face hoop stress is within −9 % of the FE at the TC-A throat, −11 % in the chamber, and +15 % (conservative) at the exit, where the ribs are wide.
- **With it, on the FE temperature field:** within −4 % at the throat.
- **If `closeout_thickness` is left None:** the term is omitted and the analysis flags it.

**Cross-check.** This is a comparison with another calculation. The E4 team script (Hot Fire Test Report, table 14) gives a 110 MPa wall hoop at 35/20 bar and 0.8 mm; the tube form gives 110.6 MPa at r = 59 mm. The team's 394 MPa thermal term needs their heat-flux and k inputs and was not reproduced.

<a id="allowables"></a>

## 2. IN718 properties (`allowables.py`)

Every function takes a named condition. Conditions are not blended. Each raises `ValueError` outside the tabulated range unless `allow_extrapolation=True`.

| Property | Condition | Source | Range |
|---|---|---|---|
| E, ν | `wrought_SM_T4` | Special Metals bulletin Table 4, aged hot-rolled flat | 70–2000 F |
| E | `wrought_BAM`, `lpbf_BAM_V/D/H` | BAM Zenodo 14617176, dynamic resonance, mean over specimens; LPBF heat treated 1065C/1.5h + 965C/1h + 720C/8h/620C/8h, build-direction vertical/45°/horizontal | 24–800 C |
| Mean α from 70 F, thermal strain | wrought (aged) | Special Metals Table 5 | 200–1400 F |
| Sy, Su, elong., RA | `wrought_SM_T19` | Table 19, 1950F/1h + 1400F/10h age, single heat | RT–1500 F |
| Sy, Su, elong., RA | `wrought_SM_T20` | Table 20, 1800F/1h + 1325F/8h age (sparse) | −320–1300 F |
| Sy, Su, elong. | `lpbf_AB/ST/STDA_Li2024` | Li et al., Materials 17(15):3735 (2024), load ∥ build, SD stated in `LI24_SD`; no RA | 25 and 650 C only |
| Sy, Su, elong. | `wrought_Haynes_plate`, `wrought_Haynes_sheet` | Haynes H-3055D (2020), mill annealed + 1325F/8h FC 1150F/8h AC, vendor typical; no RA | RT–1800 F (1255 K) |
| Mean α from 25 C, thermal strain | `wrought_Haynes` (expansion condition) | Haynes H-3055D p.3 metric column; heat treatment not stated | 100–900 C (to 1173 K); 10–25 C via the room band |

Points to know:
- **High-temperature data ([source note](../sources/structures/in718-high-temperature.md)).** The Haynes conditions extend tensile to 1255 K and expansion to 1173 K.
  - Haynes plate yield falls from 723 MPa at 1400 F (1033 K) to 236 MPa at 1600 F (1144 K), with no point between. Interpolation across that γ″ loss is a straight line and UNVALIDATED.
  - Overlap with SMC: tensile at 1200 F within 3 %; expansion at 400-1400 F within 1.1 %.
  - The Haynes tables have no RA, so universal-slopes LCF cannot run on them. With `Structures.skip_life_without_ra` the screen reports yield and shakedown and gives life as NaN with a flag.
  - The expansion condition is chosen separately with `Structures.expansion_condition` (default `wrought_SM_T5`).
- LPBF E is strongly anisotropic: horizontal is about 21 % above vertical (BAM cover sheet: about 23 %). A chamber printed vertically has its hoop direction horizontal.
- The LPBF tensile conditions are two-point lines (25 and 650 C). Interpolation between them is UNVALIDATED.
- No held source gives LPBF α or RA. The BAM α column is the laboratory's geometry-correction input, not a measurement, and is not used.
- The "Room" table entries are taken as 70 F (assumption).
- The Li, Wang & Li 2024 values were re-read verbatim from the paper's HTML Tables 3-4 on 2026-12-12 and match the code, standard deviations included. Each point is n = 3, load parallel to the build direction, on an EOS M290. Data exist only at 25 and 650 °C, so the 2-point line has no intermediate data.

<a id="life"></a>

## 3. Life screening (`life.py`)

### 3.1 Universal slopes (fatigue only)

\[
\Delta \varepsilon_t = 3.5 \, \frac{S_u}{E} \, N^{-0.12} + D^{0.6} N^{-0.6}, \qquad D = \ln \frac{100}{100 - RA}
\]

Source: NASA TN D-7532 eqs 2a–2c (PDF p10), after Manson 1965. Constants as published, nothing fitted.

**Held-out validation:** TN D-7532 tables III and IV, wrought IN718 (1950F solution + 1350F age), strain-controlled, tensile properties measured at the test temperature. Transcribed to `data/extracted/structures/19740008106_IN718_tables_III_IV.csv`, image-checked.

| T | n | log10(N_pred/N_meas): mean | rms | range | strain pred/meas |
|---|---|---|---|---|---|
| 300 K | 12 | −0.02 | 0.22 | −0.30 … +0.35 | 0.73–1.23 |
| 78 K | 5 | −0.30 | 0.32 | −0.52 … −0.19 | 0.73–0.87 |
| 4 K | 4 | −0.54 | 0.55 | −0.66 … −0.45 | 0.58–0.76 |

At 300 K the equation predicts life within a factor of 2.3 either way (rms factor 1.6). This is a spread on one lot at one temperature, not a confidence interval. The cryogenic rows are outside any TC-A service temperature and are reported only because the source tested them.
**Not covered by data:** 600–1100 K (where the chamber wall lives), LPBF material, thermal cycling (TMF). Lives there carry UNVALIDATED and no band.

### 3.2 CR-165585 ligament procedure (ratcheting, thinning, fatigue)

Eqs: 21 and 29 (plastic hoop strain range), 15 and 17 plus Appendix A (deflection per cycle), 18 (thinning), 46 (\(t_{cr} = 2H e^{-n}\)), 57 (\(N_T = 750 \, n^{1.25}\)), 53c/55b/56 (local strain at the thinned section), failure rule of Section 5. All equations were checked against page images (PDF pp15–40).

Life is the smaller of:
- tensile instability, \(N = (2H - t_{cr})\) / thinning per cycle;
- \(N_T + N_f(\varepsilon_{eff})\) at \(N_T\), when \(N_T\) is smaller (thinning stops, fatigue governs).

**Elastic branch.** If the mismatch strain is below the elastic range, \(\varepsilon_{mismatch} - (S_{y,max} + S_{y,min})/E \le 0\), the code reports `elastic_shakedown`: no ratcheting, fatigue only, at ε = mismatch. This is the same criterion the report's eq 21 embodies. The report itself applies eq 29 even then; `always_plastic=True` reproduces that literal behaviour.

**Verification against the report** (`tests/test_structures_life.py`):

| Quantity | Source | Code |
|---|---|---|
| OFHC Δε′ (eq 21) | 0.00635 | 0.006351 |
| OFHC Δε″ (eq 29) | 0.00116 | 0.001160 |
| OFHC δ per cycle [in] | 0.000294 | 0.000294 |
| OFHC thinning per cycle [in] | 0.0001263 | 0.0001263 |
| OFHC \(t_{cr}\) (eq 46) [in] | 0.02194 | 0.02194 |
| OFHC cycles to instability | 103 | 103.4 |
| OFHC \(N_{T}\) | 289 | 289.6 |
| NARloy-Z Δε′, Δε″ | 0.004077, 0.000368 | same |
| NARloy-Z cycles to instability, \(N_{T}\) | 90, 88 | 89.4, 87.9 |
| NARloy-Z total life | 835 (text 833) | 834 (n = 0.18) |
| NARloy-Z life if thinning continued | 272 | 273 |
| Appendix C listing, cycle 88: \(\varepsilon_{\mathrm{eff}}\), \(N_{f}\) | 2.2416 %, 747.28 | 2.2416 %, 747.28 |
| Appendix C listing, cycles 1/128/194/260: \(\varepsilon_{\mathrm{eff}}\), \(N_{f}\) | 1.4880/2.7895/4.1032/6.1902 %; 1751.3/474.39/212.72/90.563 | identical to the printed digits |

**Comparison with measured Cu-alloy lives** (`tools/validate_structures_porowski_cu.py`). The inputs are the report's Appendix A inputs, i.e. the report authors' own thermal analysis. One prediction per material is compared with each TM X-73665 cylinder of that material. These are not independent of the authors' knowledge of the test lives. Cylinder 48 (OFHC run-out, cooler wall) is excluded. Amzirc has no published inputs.

| Material | Prediction | n failed | Measured median | log10(N_pred/N_meas): mean | range |
|---|---|---|---|---|---|
| OFHC | 103 | 11 | 177 | −0.24 | −0.90 … +0.27 |
| NARloy-Z | 839 | 3 | 679 | +0.12 | +0.09 … +0.18 |

This shows that the procedure reproduces the Cu data scatter on its own calibration family (OFHC conservative by a factor of about 1.7 on average, NARloy-Z 30 % high). It does not support any IN718 prediction.

**Why IN718 is an extrapolation.**
- \(n = 0.2 \left( (S_u - S_y)/S_y \right)^{0.6}\) and \(N_T = 750 \, n^{1.25}\) are copper correlations. \(N_{T}\) uses Armstrong's NARloy-Z/OFHC data (CR-165241, not held).
- IN718 has low strain hardening (n ≈ 0.06–0.07 from Table 19). The code evaluates this literally.
- High IN718 yield makes most TC-A-type cycles elastic, so the life then comes from the universal-slopes strain range, not from ratcheting.
- Elastic-branch fatigue uses the hoop mismatch strain. The through-thickness bending strain σ_th/E at the hot face (about 0.25–0.3 %) is not added. The source does not add it either; this may be non-conservative.

## 4. Station convenience function (`station.py`)

```python
assess_stations(res, channels, contour, p_gas, *, T_start=294.26, closeout="bulk",
                tensile_condition="wrought_SM_T19", modulus_condition="wrought_SM_T4",
                RA_pct=None, allow_extrapolation=False) -> list[StationMargin]
summary(rows, required_cycles=None) -> dict
```

Takes a `regen.march` `StationResult` (\(T_{wg}\), \(T_{wc}\), \(T_{b}\), p, x), `regen.Channels`, a `Contour` and a gas-pressure profile (float, callable x → Pa, or array). Per station it returns:
- the stress breakdown;
- the yield safety factors (`sf_yield`, `sf_yield_tube`, `sf_rib`);
- the mismatch strain and `shakedown_ratio`;
- the `LigamentResult` and `life_cycles` (with `life_mode`, and `life_extrapolated` when outside the 61–1.7×10⁵ cycle span of the universal-slopes validation data).

It raises `ValueError`, naming the station, if any temperature leaves a property table. For `wrought_SM_T19` that means T above 1089 K (1500 F), which an IN718 hot wall can reach.

Cycle definition (a stated assumption, not a published constant):
- State A is a uniform soak at \(T_{\mathrm{start}}\).
- State B is steady firing: ligament mean \(T_{i}\) = (\(T_{wg}\) + \(T_{wc}\))/2, closeout \(T_{o}\) = coolant bulk T.
- The mismatch is ε_th(\(T_{i}\)) − ε_th(\(T_{o}\)).
- The start-up chilldown overshoot (CR-165585 Fig. 3) is not represented. The published closeout ratio Ā = 0.35 (eq 24) is specific to that chamber and is not used.

## 5. Open issues

1. No LPBF IN718 life, ratcheting or creep data exist. The first tests worth running: LPBF coupon LCF at 300–900 K, and an instrumented proof/hot-fire cycle series.
2. Creep is not modelled. Hot-wall temperatures above about 900 K make this the likely life limiter. CR-168261 needs IN718 Norton constants (not held).
3. Reduction of area and thermal expansion for LPBF IN718 are not available, so universal slopes for LPBF needs a caller-supplied RA.
4. Source conflicts, logged and not resolved:
   - CR-165585 life of 833 vs 835 cycles (835 is arithmetically consistent);
   - fatigue curve at 100 cycles, 5.9 % (table) vs about 6.3 % (Fig. A-4);
   - eq 30 variable-definition erratum;
   - SP-125 eq 4-29 as printed.
5. The thermal strain table is wrought (aged) only, to 1400 F. The LPBF mismatch strain uses wrought α.
6. Wall temperatures come from the regen march, which is verified but not validated.
7. Roughness and as-built surface knockdowns (HCF: Lambert, NTRS 20160006998, about 1/3 for lives < 1e6) apply to high-cycle fatigue only. They are not applied in this LCF screen.

## References

Porowski et al. 1981 (NASA CR-165585); Badlani et al. 1983 (NASA CR-168261, not implemented); Nachtigall 1974 (NASA TN D-7532); Quentmeyer 1977 (NASA TM X-73665); Huzel & Huang (NASA SP-125 section 4); Special Metals INCONEL 718 bulletin; Rehmer et al. (BAM, Zenodo 14617176); Li et al. 2024 (Materials 17(15):3735). Keys are in `docs/references.bib`.
