# IN718 failure-mode data hunt, 2026-12-16

Purpose: find data that says which failure mode and which limit to design E5 (LPBF IN718, ~1090-1140 K liner) to. Downloads kept outside the repository (not in `data/external`); numbers below are transcribed from text layers, not digitised. "Mine" = arithmetic on printed values.

## 1. Result: no public IN718 regen-channel failure dataset exists
Nothing found with measured gas-side wall temperature plus cycles-to-failure for an IN718 channel wall. Closest is item 2. Survivors and the one other-team IN718 failure are already in `survival-cases.md`.

## 2. Closest relevant: Huracan LOX/LNG LPBF IN718 chamber (DLR P8), EUCASS 2025-706
- Ref: "Cycling thermo-mechanical behavior of a reusable LOX-LNG regeneratively cooled thrust chamber", EUCASS2025-706, DOI 10.13009/EUCASS2025-706, https://elib.dlr.de/215134/1/EUCASS2025-706.pdf. Heat-treated LPBF IN718 chamber, TBC-coated, 20 consecutive hot-fire cycles survived; only 4 TBC delaminations at instrumented throat locations (p.10-11).
- Method (p.5-7): 2D generalised plane strain FE; second-order Chaboche kinematic + Voce isotropic hardening calibrated on the team's own LPBF IN718 LCF and tensile tests at the chamber's temperature range; damage D = sum(1/Nf_LCF from a temperature-specific Coffin-Manson on hoop strain range) + sum(max(0, hoop ratchet strain per cycle) / 0.25); failure at D >= 1. The 0.25 is the ROOM-TEMPERATURE tensile elongation to fracture (stated p.6), after Riccius et al.
- Findings: coated, the liner stays elastic (high yield at the low metal temperature) and the TBC bond interface is life-limiting; uncoated (numerical only, not tested), LCF damage saturates and ratcheting damage grows linearly, so ratcheting is the dominant life-limiting mechanism (p.12-13). Coffin-Manson constants, wall temperatures and cycle counts are plotted or withheld; none are tabulated.
- Caveat (mine): using RT elongation as the ratcheting limit is not conservative if hot ductility is lower (LPBF IN718 at 650 C ~8 % per Sci. Rep. 2021, already noted in 05-structures-materials.md).

## 3. NASA MSFC thin-section study, SLM IN718, MPFR-19-004 (NTRS 20205006448)
- Flat thin specimens 0.015-0.1 in (0.38-2.5 mm), fully heat treated per AMS 5664E after stress relief/HIP, ASTM E8, room temperature. Apparent UTS falls with thickness if area is measured by calipers/micrometers, but is flat if area is taken from a destructive section (roughness inflates measured area). Conclusion: only a small knockdown down to 0.015 in; elongation did tend to fall with thinner specimens (slide 12, plotted). RT only; no hot or cyclic thin-wall data. The sibling IN625 study (MPFR-22-009) shows a 20 % UTS drop at 0.02 in with micrometer areas.
- Bearing on E5: the 0.8 mm liner (0.031 in) is inside the tested range, so thin-wall RT strength is not the issue; hot ductility and surface condition are.

## 4. Wrought IN718 creep-rupture, 427-760 C: Brinkman, Booker, Ding (ORNL, CONF-910614, OSTI 5901443)
- 18 heats, plate/bar/forging, solution 954 C; most data 593-704 C, lives to ~87 000 h; model stated valid 427-760 C only.
- Eq.(2) as printed (text layer, constants matched my reproduction below): log10 tr = C - 193.662 log s + 88.117 (log s)^2 - 12.807 (log s)^3 - 0.01052 T log s; tr in h, s in MPa, T in K; mean lot constant C = 162.319, estimated minimum 161.73 (mean - 1.65 SE in log time), R2 0.937, SE of estimate 0.357 in log10 t.
- Mine, mean C: 650 C: 600 MPa 639 h, 700 MPa 107 h. 704 C: 500 MPa 95 h, 600 MPa 17 h. 760 C: 300 MPa 50 h, 500 MPa 2.4 h, 600 MPa 0.39 h, 700 MPa 0.05 h (180 s). The 650 C / 700 MPa ~100 h point agrees with common IN718 rupture strength.
- The data and the equation stop at 760 C. E5's 1091-1140 K liner is 1033 K + 58-107 K beyond it: not covered, and IN718 overages there (gamma'' dissolution), which is why strength falls ~64 % UTS between 1400 and 1600 F in the Haynes data already held.

## 5. Not found (still gaps)
- IN718 (wrought or LPBF) LCF, creep or stress rupture at 800-900 C, tabulated. Highest found remains 730 C (Bartosak 2025).
- LPBF IN718 tensile at 800-900 C by build direction. Only Sufiiarov 1000 C control and Haynes wrought are held.
- NASA GRX-810 hot-fire deck (NTRS 20240000067): says local wall temperature >1000 C and "greater life than Inconel 625/718 equivalent" (slides 13-14), with a photo comparison of IN625 injector erosion after 10 starts; no IN718 chamber cycle numbers or wall data. Not a failure dataset.
- Brunel/Swansea 650 C LPBF IN718 creep and rupture (May 2025 etc.): below the E5 temperature, not read in full.

## 6. E5 throat cell damage check, 2026-12-16 (tools/e5_damage_check.py, cyclic.damage_summary; UNVALIDATED)
2-D wall cell at the throat, 8 fires, boundary histories from the Abaqus-sector params (tools/abaqus_sector3d.py), wrought Haynes properties above 1255 K held ('hold') or decaying to zero at the solidus ('pess', a geometric bracket, not data). Hot face at channel centre ('hc'); N_fail = last-cycle damage extrapolated; LCF from Manson universal slopes (no IN718 curve above 730 C held).
| case | Tmax hc | hot-face plastic range, fire 1 -> 8 | N_fail hold / pess | ratchet share (RT 0.25 limit) |
|---|---|---|---|---|
| adopted 65 deg, gas x0.18 | 1041 K | 1.4 -> 0.28 % | 612 / 612 | 0 |
| adopted 65 deg, 2.3x basis (x0.271) | 1208 K | 4.2 -> 2.3 % | 175 / 154 | 0 |
| hx58, 2.3x | 1203 K | 4.4 -> 2.3 % | 180 / 161 | 0 |
| hx58, clean gas + 30 um PDMS | 1258 K | 7.2 -> 3.2 % | 136 / 86 | 0 |
| hx58, clean gas bare | 1467 K | 19.9 -> 5.6 % | 56 / fire 1 fails | 0 |
- Hot-face hoop drift is compressive (inward bulge, 7 um thinning after 8 fires at 2.3x; 15 -> 27 um at clean-gas bare, +1.65 um/fire), which the Huracan ratchet term (tensile drift only) scores as zero. Rib probe drifts +0.01-0.24 %/cycle tensile, share up to 0.3-0.7 of a small damage.
- 'pess' clean-gas bare: 787 % equivalent plastic strain in fire 1, damage_summary raises (strain outside the curve). Interpretation: with strength decaying toward the solidus, one fire does not survive. 'hold' is optimistic by construction.
- The existing monotonic ductility-exhaustion measure (fire_metrics 'exhaustion', accumulated PEEQ / ln(1+elongation), no reversal credit) gives 0.67 (2.3x) and 0.63 (clean bare) after 8 fires, i.e. a life of order 10 fires, against 150-175 from the strain-life route. The two differ by >10x; neither is validated at these temperatures. The strain-life route needs a hot IN718 curve; the exhaustion route is crude.

## 7. Recommended 60 bar design (e5_60bar_2kN_65split_90bar), rerun 2026-12-17 (tools/e5_damage_check_65split.py)
Supersedes section 6 for E5: section 6 used the earlier hx58/65 deg params, the withdrawn SST/SA gas tables and the old IN718 liner conductivity. This run uses the config as written (Haynes liner conductivity, JPL-measured gas tables, 30 um silica k 0.62), 8 fires, hot face at channel centre, 'hold' / 'pess' bracket above 1255 K. Cell Tmax is the peak over the whole fire in my simplified cell (constant throat h_g x fh(t) from the AEL start sequence) and is 60-120 K above the 2-D steady peaks quoted in docs/e5/survival-60bar.md (1235, 1140, 1465 K): treat the cell as hotter than the CHT model.
| case | cell Tmax | plastic range fire 1 -> 8 | N_fail, strain-life + ratchet (hold / pess) | N_fail, ductility exhaustion (hold / pess) |
|---|---|---|---|---|
| A as written (JPL median + 30 um silica) | 1312 K | 2.3 -> 1.3 % | 303 / 228 | 10.3 / 8.2 |
| B JPL highest + 30 um silica | 1316 K | 2.4 -> 1.3 % | 298 / 222 | 10.3 / 8.2 |
| C 2.3x less heat, no layer | 1191 K | 2.2 -> 1.1 % | 338 / 335 | 11.0 / 10.8 |
| D bare clean gas | 1583 K | 2.4 -> 1.4 % | 229 (RT limit 166) / fire 1 does not converge | 9.9 / n.a. |
Ratcheting share is 0 except D hold (0.09 hot limit, 0.35 RT limit). Hot-face thinning after 8 fires: 12, 12, 6.7, 27 um. Exhaustion life = last-fire increment extrapolated (0.09-0.12 per fire). The strain-life and exhaustion measures differ by 20-30x in every case; neither is validated above 730 C (universal slopes, wrought tables, no creep).

## 8. Gap hunt at 800-1000 C, 2026-12-17 (requested by the team)
**(1) Huracan strain-life curve: not readable.** EUCASS2025-706 gives the Coffin-Manson form (p.6) but no constants and no strain-life plot. Fig. 8 (p.6) is a cyclic stress-strain and ratcheting calibration with unnumbered axes; Figs. 15-17 (p.12-13) plot damage against cycles with no axis values. Nothing can be read off, so no reading error exists to state. Its 6 references (Sun 2014, Fassin 2016, Liu 2020, Pizzarelli 2020, Riccius 2001 and 2014) are FE and life-method papers, not IN718 data; Riccius 2014 and Pizzarelli 2020 are the two to read for the damage model. Only quantities in the paper: 20 survived coated cycles, RT elongation 0.25, damage criterion D >= 1. The data is "available from the authors" in practice: Huracan is The Exploration Company's, tests at DLR Lampoldshausen.

**(2) Creep / relaxation at 800-1000 C.** One real data set, plus bounds below it.
- **Chen, Dong, Yao, Metals and Materials International 27 (2021) 970-984, doi 10.1007/s12540-019-00447-4** (read in full via the Bristol proxy). Wrought IN718 from a turbine disc, VIM+VAR, solution 975 C/1 h AC, age 720 C/8 h FC to 620 C/8 h, grain 8.3 um; air, constant stress, 25 mm x 5 mm gauge. Printed times (h): 800 C: 150 MPa rupture 69.6; 100 MPa rupture 172.5; 75 MPa stopped at 350.4 (past minimum rate, not ruptured); 50 MPa stopped at 479.2. 850 C: 100 MPa rupture 24.1; 50 MPa stopped at 168.4; 25 MPa stopped at 404.1. 900 C: 75 MPa rupture 8.3; 25 MPa stopped at 117.4. All elongations >30 %. Stress exponent n = 1.6, 1.7, 2.3 at 800, 850, 900 C; apparent Q 446.3-491.8 kJ/mol (modified Dorn law, eq.1). Creep-curve shape: primary + tertiary at 800/850, a steady stage only at 900. gamma' dissolves above ~850 C and gamma'' above ~900 C (JMatPro solvus 845 and 895 C); gamma'' gone after 350 h at 800 C. Failure by void linkage at 800 C, necking to a point at 850-900 C. Strain fraction < 1 (eps/eps* with eps* = min rate x t_r) stays "stable" at 800-900 C. Minimum creep rates, lambda (Table 2) and the creep curves are in figures only; not transcribed. Stresses are 25-150 MPa.
- Mine (stress extrapolation 2-4x beyond the tested range, assuming the rupture-stress slope equals the printed n; the real law probably bends further down at higher stress, so these are optimistic): rupture time at 300 MPa about 15 h at 800 C (slope 2.24 from the two 800 C ruptures), 3.7 h at 850 C, 0.34 h (1200 s) at 900 C. Against a 5.6 s burn, constant-stress creep rupture is not the life limiter at 800-850 C; at 900 C and 300 MPa one fire is about 0.5 % of rupture life. The wall stress relaxes, so this is an upper bound on creep damage per fire and no creep model.
- **Cirigliano et al., J. Global Power Propulsion Soc. (DLR elib 199758):** Norton + damage law for IN718, temperature-dependent coefficients fitted to the ORNL rupture data (Table 4 at 649, 704, 760 C); validated 750-973 K. Stops at 760 C.
- **Rahimi, King, Dumont, Mater. Sci. Eng. A (2017), Strathclyde:** stress relaxation of IN718, 620-770 C, 1 h solution then ageing temperatures; hyperbolic relaxation curve with non-zero asymptotic stress sigma_inf, sigma_inf/sigma_0 falling rapidly with temperature, empirical fit per temperature. Stops at 770 C.
- **LPBF at 760 C:** MDPI Materials 2023 (PMC10254543): PBF-LB IN718, 760 C, 130-250 MPa, SA980+age vs HIP+age, n = 2.245-3.55, HIP clearly better, build direction a slight effect (horizontal better than 30 degrees); rupture times plotted only. Gives the heat-treatment sensitivity that decides which E5 condition to test.
- **Leads not read:** Manchester in-situ relaxation to 1000 C (Springer MMTA 2019 s11661-019-05302-0; relaxation during ageing heating ramps); UPC relaxation tests 800-950 C used to track precipitation (core.ac.uk/download/81571863, blocked); Kim et al., MSEA 483-484 (2008) 262, ramjet combustor stress rupture (n = 2.2 at 760 C); Imperial IJF paper and ResearchGate "Isothermal and thermomechanical fatigue behavior of Inconel 718" (328863219), possible LCF at 800 C, unread. Not found: any isothermal LCF constants at 800-1000 C, any creep-fatigue with holds above 650 C, any LPBF data above 760 C.

**Conclusion:** the creep side is now bounded at 800-900 C for wrought IN718 at 25-150 MPa (hours to hundreds of hours), but nothing at the several-hundred-MPa stresses a 0.8 mm hot wall sees and nothing cyclic above 730 C. Plan to close it: docs/e5/coupon-test-plan.md.
