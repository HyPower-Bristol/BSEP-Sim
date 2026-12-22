---
stage: structure
about:
  Code: "`bsep_sim/structures/survival.py` (S10, S11, E23, S15, H21, S13, S14), `printed.py` (S16), `creep.py` (S12)"
  Config: "`structures.meop_g`, `proof_factor`, `burst_factor`, `printed`, `n_fires`, `burn_time`, `header_wall`, `flange`, `injector_plate`. Results: `res.survival`, `res.summary[\"surv_*\"]`, flags starting `SURVIVAL:`"
  Tests: "`tests/test_structures_survival.py`"
  Hand checks: "group \"Survival\" of `bsep_sim/validation/handcalc.py`"
---
# Structural survival checks: proof, burst, buckling, printed IN718, creep, throat growth, trapped liquid

These checks cover proof and burst pressure, buckling, printed IN718, creep, throat growth and trapped liquid.

## Status

Every number is UNVALIDATED for printed IN718 chambers. No proof, burst, buckling or throat-growth test of one is held. The formulas are VERIFIED against hand values and, for creep, against the published test points.

Pressures are gauge unless marked "abs". Properties come from the named IN718 condition in the config, or from the material registry for any other liner. A printed condition scales the strength and has to be chosen.

## 1. S10 Proof and burst

**Factors.** NASA JSC 65828 Rev. A (2011, NTRS 20110023499), Table 3.3.1.6-1, pressurized hardware. This is the only public table held that states proof and burst together.

| Class | Proof | Design burst |
|---|---|---|
| Other pressure components (**default for the jacket**) | 1.5 x MDP | 2.5 x MDP |
| Lines and fittings under 38 mm OD (headers) | 1.5 | 4.0 |
| Metallic pressure vessels | 1.5 | 2.0 |

The jacket is flow hardware, not a storage vessel, so the component class is used (2.5 is above the vessel 2.0). Proof 1.5 is also what Aerospace TR-RS-2023-00005 quotes from ANSI/AIAA S-080A Table 1, and what AEL ICD AEDN-1665 issue 8 p9 asks for when personnel may be in the bay (test to at least 1.5 x working pressure). The S-080A table is paywalled and not held. NASA-STD-5012 is the engine standard JSC 65828 STR0046 points to for engines under 6000 lbf; its text could not be retrieved (the NASA link returned a web page), so its factors are **not used** (`data/download_log.tsv`). Override with `structures.proof_factor` / `burst_factor`.

**MEOP.** The highest pressure the jacket can see: delivery pressure with the valve closed (zero flow). Default `feed.p_fuel_delivery - p_amb`. For a stand with a flow-dependent delivery chart, take the chart value at the engine flow. Take the stand's ICD maximum when the number goes to the stand operator. Valve-closing surge (water hammer) is not modelled; put it in `meop_g`.

**Method.** Proof at room temperature against Sy(\(T_{\mathrm{start}}\)), no yield; no gas pressure. Burst at the operating wall temperatures of the steady march against Su(T) of each member, primary (pressure) stress only, gas pressure of the firing subtracted. Thermal stress is secondary and excluded.

| Member | Proof stress | Burst check |
|---|---|---|
| Closeout hoop (**bound**: closeout alone, no composite action) | \(p r_o / t_{co}\), thin cylinder | same, Su(\(T_{b}\)) |
| Closeout panel between ribs | \(p l^2 / (2 t^2)\), clamped strip | plastic collapse \(4 S_u t^2 / l^2\) (\(M_p = S_u t^2/4\), collapse load \(16 M_p / l^2\)) |
| Liner ligament, coolant pressure with no gas | same | collapse, Su at the liner mean temperature, \(p_{\mathrm{burst}}\) - \(p_{g}\) |
| Ribs | \(p (l + w) / w\) (the repo's form, conservative by (l+w)/l) | Su(\(T_{wc}\)) |
| Closeout + rib composite ring | \(p \, \phi h / A\) (\(A = t_{co}\) + ribs; the liner is left out, hot and soft) | adds \(p_g r\) |
| Inlet / outlet header (only if `cooling.manifold` and `structures.header_wall` are set) | \(p d / (2 t)\), round-tube equivalent | burst factor 4.0 if under 38 mm OD |

**TC-A (wrought Haynes plate allowables, MEOP 90 bar(g)).**

| | Value |
|---|---|
| Recommended proof pressure to give AEL | **135 bar(g)** (1.5 x 90), room temperature, hydrostatic, held per the stand's procedure |
| Design burst pressure | 225 bar(g) at operating temperature |
| Margin of safety, proof (Sy/sigma - 1) | closeout hoop **2.20** (governs, x = 56 mm, 362 MPa); panel 75; liner ligament 48; ribs 36; composite ring 120 |
| First yield in proof | 432 bar(g) (closeout hoop bound): the proof window is 135 to 432 bar(g) |
| Margin of safety, burst (Su/sigma - 1, or collapse/burst - 1) | closeout hoop **1.29** (governs); panel 100; liner 36; ribs 26; composite ring 19 |
| TC-A headers | **not set** (no `cooling.manifold`, no `header_wall`) |

At the default MEOP of 87.5 bar(g): proof 131, margins 2.29 and 1.36. The governing member is a deliberate over-estimate: the real hoop load is shared with the ribs and liner (composite ring, 10 MPa at proof). The closeout hoop bound still passes by a wide margin; the proof is not the design driver.
Under a printed condition (section 3): the as-built and solution-only Li 2024 conditions drop proof MS to 0.77 and 0.58 and burst MS to 0.61 and 0.50, first yield in proof to 238 and 213 bar(g). The HIP + heat treated and fully aged conditions are capped at wrought (no credit) and do not change it.

## 2. S11 Buckling under coolant over-pressure

Scenarios: **start-up** (cold wall, coolant at MEOP, gas at ambient), **shutdown** (steady wall temperatures, coolant at MEOP, gas at ambient: the hot liner under full coolant pressure), **steady** (firing p_c(x) - p_g(x)).

1. **Ligament between ribs**, clamped plate strip:

    \[
    \sigma_E = \frac{\pi^2 E t^2}{3 (1 - \nu^2) l^2}
    \]

    (Timoshenko and Gere, strip with both loaded edges clamped, coefficient 4). Johnson's inelastic curve applies above \(\sigma_E = S_y/2\). The beam-column amplification is \(1/(1 - \sigma_c/\sigma_E)\) and the linear interaction \(\sigma_c/\sigma_{cr} + \sigma_b/S_y \le 1\). The membrane compression \(\sigma_c\) comes from the closeout + rib composite ring, \((p \, \phi h + p_g r)/A\), which is **tension** in every scenario: the liner is tied to the closeout by ribs about 100 times stiffer than its own ring, so it carries no net ring compression from the coolant. The margin is then the bending margin. The closeout-restraint membrane compression (secondary) is compared with \(\sigma_E\) as a reserve factor, not combined with bending; the gradient stress is bending-type and excluded.
2. **Liner with no rib support**, NASA SP-8007 (1968) Sec. 4.2.3: eq (14) minimised over the buckle aspect ratio with the correlation factor 0.75 (eq 20), and the oval mode eq (19) with 0.90 (eq 21). The oval value is a floor (n = 2), so the larger is used. This is not the TC-A case; it exposes the dependence on the ties.
3. **Liner as a ring on an elastic foundation** of the rib ties in series with the closeout hoop membrane: 

    \[
    q_{cr} = 0.75 \, \min_{n \ge 2} \left[ \frac{(n^2 - 1) E I}{R^3} + \frac{k R}{n^2 - 1} \right]
    \]

    \[
    \frac{1}{k} = \frac{1}{k_{rib}} + \frac{1}{k_{co}}, \qquad k_{rib} = \frac{E w}{(l + w) h}, \qquad k_{co} = \frac{E t_{co}}{r_o^2}
    \]

    The ring term is Timoshenko and Gere's; the foundation term is derived here by adding the foundation strain energy and is **not checked against the book**; the 0.75 is the SP-8007 factor applied by analogy.

**TC-A, MEOP 87.5 bar(g):**

| Scenario | Ligament strip MS (primary) | Thermal-membrane reserve factor | Liner on ties MS | Unsupported liner MS |
|---|---|---|---|---|
| Start-up | 72 | none (cold) | 10.8 | **-0.69** |
| Shutdown | **4.3** (hot wall, Sy at 1240 K) | 110 | 9.6 | -0.74 |
| Steady | 17 | 110 | 10.8 | -0.71 |

Unsupported liner: SP-8007 critical pressure 27.9 bar against 87.5 bar. **The 0.8 mm liner depends on its rib ties and the closeout** for external pressure; if the ties are lost it buckles. The tie strength is checked in S10 (rib margin 26 at burst). The ligament is stocky (l/t = 1.9, \(\sigma_{E}\) 156 GPa), so it yields long before it buckles; the hot-compression failure is plastic (Melan ratio 1.62, existing screen), not elastic buckling.

## 3. S16 Printed (LPBF) IN718

`printed.py`, selected by `structures.printed` (**default `wrought`**: the tables as they are, what every earlier TC-A number used). A ratio is (a measured LPBF value in a held source) / (the config's wrought table value at the same temperature), linear in T between the measured points (UNVALIDATED between them), held and flagged `extrapolated` beyond; capped at 1 (a printed condition is never credited above wrought; `cap=False` shows the raw ratio). A measured temperature more than 20 K above the wrought table is dropped.

Ratios to `wrought_Haynes_plate` (raw, before the cap):

| Condition | T | Sy | Su | Elongation |
|---|---|---|---|---|
| HIP + HT (Sufiiarov 2022 Table 7; the recommended route) | 298 K | 1.02 | 1.01 | 0.60 |
| | 973 K | 1.07 | 0.96 | 0.38 |
| | 1273 K | 1.44 (yield definition doubtful, Sy ~ Su) | 1.04 | 0.33 |
| Solution + double age (Li 2024, EOS M290, along build) | 298 / 923 K | 1.06 / 1.07 | 1.01 / 1.01 | 0.90 / 0.49 |
| Solution only (Li 2024) | 298 / 923 K | 0.49 / 0.53 | 0.66 / 0.66 | 2.3 / 1.8 |
| As-built (Li 2024) | 298 / 923 K | 0.55 / 0.59 | 0.70 / 0.73 | 1.8 / 1.7 |

Also held and kept separate: Young's modulus by build direction (BAM, 24-800 C; horizontal about 21 % above vertical; `printed.e_ratio`), and the HCF surface-finish knockdown of Lambert (NTRS 20160006998, 11 to 43 % loss of strength, as-built against ground, R = 0.1; `printed.hcf_surface_knockdown`), which is a high-cycle quantity and is not applied to a 3-fire life.

**Not held for any printed condition (no number is filled in):** reduction of area (so universal-slopes LCF cannot run), strain-life, creep and stress rupture above 760 C, build-direction strength, porosity, thermal expansion.

**Effect on the TC-A three-fire verdict** (case A as written, hottest station, hold bracket, the cyclic slice with Sy, Su and elongation scaled by the ratios above, with `bsep_sim/structures/cyclic.py` unchanged):

| Condition | (a) limit-load factor | (b) creep, hot face at yield, 3 fires | (c) fatigue damage (hold / pess) | (d) ductility used (hold / pess) | Verdict |
|---|---|---|---|---|---|
| wrought (default) | 31 | 0.012 | 0.064 / 0.079 | 0.35 / 0.39 | yes in all modes |
| HIP + HT (Sufiiarov) | 31 | 0.012 | 0.155 / 0.192 | **0.78 / 0.89** | (c) and (d) **cannot say** |
| Solution + double age (Li) | 31 | 0.012 | 0.119 / 0.148 | 0.59 / 0.67 | (c) and (d) cannot say |
| Solution only (Li) | 16 | 0.003 | 0.057 / 0.066 | 0.63 / 0.66 | (d) cannot say |
| As-built (Li) | 18 | 0.004 | 0.056 / 0.067 | 0.59 / 0.62 | (d) cannot say |

Reading: strength is not what changes the answer; **ductility is**. The wrought Haynes plate elongation is large at temperature, while the printed HIP + HT coupons show 7.3 % at 700 C (the ductility trough), so the accumulated plastic strain uses up 0.78 to 0.89 of the estimated ductility instead of 0.35 to 0.39: the three-fire verdict for the ductility mode moves from a clear yes to **cannot say** (our line: yes below 0.5, no at 1). The solution-only and as-built conditions have lower yield (limit-load factor halves, still far above 1) and, with their elongation ratios above 1 capped at 1, use 0.59 to 0.66 of the ductility. Every verdict is a cyclic slice with the printed ratios applied to wrought plate curves: UNVALIDATED, and the elongation ratios rest on single coupons at 3 temperatures (Sufiiarov) or 2 (Li).

## 4. S12 Creep and stress rupture for short fires

`creep.py`. Rupture time from the only held tabulated IN718 rupture tests above 1033 K: Chen, Dong, Yao, Metals and Materials International 27 (2021) 970-984, **wrought** disc material, 25-150 MPa: 800 C 150 MPa 69.6 h and 100 MPa 172.5 h, 850 C 100 MPa 24.1 h, 900 C 75 MPa 8.3 h, n = 1.6, 1.7, 2.3, apparent Q 446-492 kJ/mol. Anchors \(t_0 (\sigma_0/\sigma)^n\) at 1073, 1123 and 1173 K (n at 800 C is the slope of the two printed ruptures, 2.24; at 850 and 900 C the printed creep exponent stands in for the rupture exponent), ln t linear in 1/T between them. Below 1073 K the 1073 K value is held (a lower bound on life); above 1173 K the largest printed Q (491.8 kJ/mol) extrapolates; no credit below 25 MPa. The life fraction is \(\sum \Delta t / t_r\).
No Larson-Miller parameter is used: its constant is not held for IN718 above 1033 K (the ORNL Brinkman equation stops at 760 C). Creep strain uses the Garcia 1994 / Deng 2024 hot-working estimate at 14 MPa, a three-decade spread, and is reported for the primary stress only (it is not anchored above that).

**TC-A** (3 fires x 5 s at the steady hot-face temperature, worst station x = -255 mm, 1243 K, 71 K above the last tested temperature): hot face held at yield (84 MPa, the thermal-stress bound; the stress relaxes) **life fraction 0.011**, \(t_{r}\) 1320 s (extrapolated); primary stress (7 MPa, floored to 25 MPa) 0.0007 and a creep strain of order 1e-7 with a spread of three decades. Using the transient solver's hot-face history at that station (4.35 s above 1033 K, peak 1237 K), 84 MPa: 0.0008 per fire, 0.0023 for three. The data stop at 1173 K: **the TC-A wall temperature is above them**, so these are extrapolations; the printed-condition runs have no creep data at all.

## 5. E23 Throat growth

Free hot-face thermal strain eps(\(T_{wg}\)) is an upper bound; the closeout-restrained ring strain eps0 (liner, ribs and closeout share one mean strain, as in `chamber_wall.py`) is the best estimate. Pressure-induced elastic strain is not added. Effect at **fixed mass flow and c\***: Pc scales with 1/A_t; thrust from the CEA \(C_{f}\) at the new Pc and area ratio (exit grows with its own cooler wall).

| TC-A throat (x = 0, \(T_{wg}\) 1199 K) | Ring-restrained | Free hot face |
|---|---|---|
| Radius growth | 4.8 mm per m = **+40 um** (0.48 %) | +130 um (1.6 %) |
| Throat area | +0.97 % | +3.2 % |
| Pc | **-0.96 %** (5.94 MPa) | -3.1 % (5.82 MPa) |
| Area ratio | 7.48 | 7.41 |
| Thrust at fixed flow | **-0.08 %** (1998 N) | -0.26 % |

Hand check: 17.2e-6 /K (Haynes mean 25-900 C) x 906 K = 1.55 % against 1.58 % (ratio 0.98); the "0.1-0.3 % area per 100 K" rule gives 0.9-2.7 % for this rise. **Permanent growth from ratcheting is not computed**: the 2-D slice gives a local hot-face drift (about 1.7 % equivalent over three fires at the hottest probe, sign and mean-ring share not reported), not the mean ring strain.

## 6. S15 Trapped liquid and H21 soak-back

**Trapped IPA.** Closed in at (T0, p0) and heated, liquid IPA follows the Scalabrin-Stringari equation of state at constant density (`props/ipa.py`; exact for the model, 280-600 K, 50 MPa). The closeout compliance, volume strain \(\frac{p r}{E t} \left( \frac{5}{2} - 2 \nu \right) = 2 \times 10^{-13}\) per Pa, is four decades below IPA's compressibility (about 1e-9 per Pa): the jacket is rigid for this purpose.
TC-A, cold jacket at 82 bar abs: **0.9 K of heating reaches MEOP (91 bar abs), 5.4 K reaches the 135 bar(g) proof pressure**, about 10 bar per K. A jacket closed at both ends after cut-off needs relief or an open outlet.

**Soak-back bound.** Adiabatic equalisation of one rib pitch (liner, ribs, closeout, coolant in the channel) with no heat loss and no gas-side cooling: an upper bound on coolant heating. At all 150 stations the equalised coolant temperature is far above the cold coolant: 53 stations reach 546 to 600 K (a rise of 210 to 280 K) and 97 reach 600 to 715 K, past the EoS limit and above IPA's 508 K critical point, where the liquid model ends and the fluid flashes or decomposes. Every valid station exceeds the 50 MPa EoS ceiling (more than 500 bar) for a rigid closed jacket. So **if liquid is trapped in a closed jacket on a hot wall, the pressure is not bounded by this model and the jacket must not be closed**.
**Transient solver** (`analysis.transient`, the AEL start with the fuel lag): the hot face falls from 1179 K at cut-off to about 710 K in 1 s and the coolant keeps flowing for the lag, so **there is no soak-back rise above the steady wall temperature in the solver**; post-cut-off wall peak 1142 K (the cut-off value), coolant bulk peak 502 K. Bulk boiling starts at 5.45 s and the solver has no boiling model, so its results are invalid after that. The bound above is for the closed-in case the solver does not simulate.

## 7. S13 Flange bolts and S14 injector plate

Functions `flange_check` and `clamped_plate`, optional config `structures.flange` and `structures.injector_plate`. **TC-A values: not set** (no flange, bolt, seal or plate geometry is in the config; `analyze()` reports `survival["optional"] == {}`).
- Flange: bolt load = \(p \frac{\pi}{4} D_{seal}^2\) + gasket load, shared over n bolts; margin to bolt proof and ultimate strength; separation margin if a preload stress is given. Seal compression and thermal mismatch are not modelled.
- Plate: clamped circular plate, uniform pressure, Roark Table 11.2 case 10a: 

    \[
    \sigma_{edge} = \frac{3 p a^2}{4 t^2}, \qquad \sigma_{centre} = \frac{3 (1 + \nu) p a^2}{8 t^2}, \qquad w = \frac{3 (1 - \nu^2) p a^4}{16 E t^3}
    \]

    Dome and thermal stress are not modelled.

## Hand calcs (group "Survival")

Bands fixed in the code before the comparison.

| Check | Hand route | Band | Ratio |
|---|---|---|---|
| Closeout hoop at proof | Lame thick cylinder, inner surface | 0.99-1.02 | 1.000 |
| Unsupported-liner buckling, multi-lobe | SP-8007 eq (16) closed form against the minimisation of eq (14) | 0.97-1.03 | 0.979 |
| Liner on ties | continuous-n minimum \(2 \gamma \sqrt{k E I}/R\) | 0.95-1.001 | 0.996 |
| Throat free thermal strain | Haynes printed mean CTE 25-900 C | 0.95-1.05 | 0.983 |
| Heating to reach MEOP, trapped IPA | \((\partial p / \partial T)_\rho = \beta/\kappa_T\) from density derivatives | 0.97-1.03 | 1.000 |
| Rupture time at 900 C, 75 MPa | the printed test (8.3 h) | 0.999-1.001 | 1.000 |

All six line up. These check that the code computes what the formulas say; they do not validate the formulas for a printed chamber.

## Not covered or UNVALIDATED

- Printed hardware: no proof, burst, buckling, creep or throat-growth test is held. Wrought allowables stand in by default.
- Standards: S-080A Table 1 and NASA-STD-5012 are not held; JSC 65828 (a draft, "does not yet have final NASA approval" on each page) is the source. Ultimate factor 1.4 on combined loads is not applied.
- Transient pressure surge (valve closing); relief valve behaviour.
- The ring-on-foundation foundation term (derived, not checked against Timoshenko and Gere); SP-8007 factors by analogy.
- Rupture data above 1173 K and above 150 MPa; creep strain; any LPBF creep.
- Permanent throat growth from ratcheting; manifold, flange and plate geometry for TC-A.
- Boiling in the transient solver.

## What the web app needs

- **Inputs** (`structures`): `meop_g` (Pa gauge; default feed delivery; give 90e5), `proof_factor`, `burst_factor` (blank = 1.5 / 2.5), `printed` (select of five, default wrought), `n_fires`, `burn_time`, `header_wall`, `flange` block, `injector_plate` block. Show "not set" for the last three on TC-A.
- **Results** (`res.survival`, `res.summary`): `surv_proof_Pa_g` (recommended proof), `surv_burst_Pa_g`, `surv_max_proof_Pa_g`, `surv_min_MS_proof`, `surv_min_MS_burst`; per-member rows in `survival["proof_burst"]` (MS, station x, stress, allowable); `surv_MS_buckle_startup/shutdown/steady`, `surv_MS_ring_on_ties_min`, `surv_MS_unsupported_liner_min`; `surv_throat_growth_ring/free`, `surv_pc_change_ring`, `surv_thrust_change_ring`; `surv_creep_fraction_hotface/primary`; `surv_trapped_K_to_MEOP`.
- **Warnings** (flags beginning `SURVIVAL:`): wrought stands in for printed; negative margin; unsupported-liner buckling (relies on ties); creep above the held data; closed-in IPA heating.
- **Table**: the hand calcs appear through `handcalc.engine_checks` (group "Survival").
