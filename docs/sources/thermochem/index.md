# Phase 0b extraction index: thermochemistry and performance (domain `thermochem`)

Protocol: the Phase 0b extraction protocol (internal, not published). Survey written from abstracts (internal, not published). Extraction is partial: the TDK manual (494 p.), RP-1311 Part II, BLIMP-J (388 p.), SP-273, ODK, DER, TP-2002 and TM-4513 were NOT read cover to cover (see "Not extracted"). Everything marked "image checked: yes" was viewed as a page image.

## What was extracted

| Source (NTRS id) | Items extracted | PDF pages | Image-checked | Page doc |
|---|---|---|---|---|
| RP-1311 Part I, CEA analysis (19950013764) | EOS, Gibbs minimisation (2.1-2.28), derivatives and $c_p$, $\gamma_s$, $a$ (2.49-2.75), thermo data forms (4.1-4.11), rocket IAC/FAC/frozen equations (6.1-6.40) | 9-18, 25-26, 31-38 | yes (Ch.4 polynomial forms verified on images by independent verifier) | [19950013764.md](19950013764.md) |
| RP-1311 Part II (19960044559) | Rocket examples 8 and 9 (H2/O2 IAC and FAC), CSV | 75-77, 149-155 | yes | [19960044559.md](19960044559.md) |
| SP-273 (19780009781), TM-4513 (19940013151), TP-2002 (20020085330) | Scope only; IPA/O2(L) entries via sub-extraction | summary pages | n/a | per-id md files; [ipa-lox-thermochem.md](ipa-lox-thermochem.md) |
| TDK manual (19860007470) | Module loss definitions, performance-summary definitions incl. BLM thrust loss, BLM boundary-layer and Cebeci-Smith equations, RL10 and ASE sample outputs (CSV) | 64-68, 98, 450, 456, 461-463 | yes | [19860007470.md](19860007470.md) |
| TDK shock (19850011050), ODK 1965 (19660011697), DER (19740025271) | Scope and flagged limits only | few | no | per-id md files |
| BLIMP-J (19760066866), BLIMP verification (19740023639) | Thrust-loss and thickness definitions; verification summary | 336-337 (BLIMP-J) | yes | [19760066866.md](19760066866.md) |
| Davidian comparison (19870010946) | Full paper incl. Table 8 (CSV), result percentages | 2-6, 8, 11 | yes | [19870010946.md](19870010946.md) |
| Heidmann and Priem TN 4219 (19930085136) | Eq. 1-7, vaporised-percent table (CSV) | 4-6 | yes | [19930085136.md](19930085136.md) |
| ROCCID vol.1 (19910014917) and TM (19900015033) | Delivered-Isp rule (5.1), ERE model (2.4-2.11), Priem-length implementation (5.2-5.5, 3.16-3.19) | 25-26, 48, 83-84; TM 4-6 | yes | [19910014917.md](19910014917.md) |
| Schoenman low-thrust Isp (19820014435) | Loss method, calibration point, loss ranges, Pc trend | 202-204, 24-26 | partly (p.203 yes) | [19820014435.md](19820014435.md) |
| Huzel and Huang SP-125 (19710019929) | Correction factors (1-39..1-44), LOX/RP-1 design c* and CF factors, Table 1-9 (CSV) | 25, 34-36, 94-95 | yes | [19710019929.md](19710019929.md) |
| IPA/LOx thermochemical data (web and TP-2002 / RP-1311 tables) | 181-row value table with uncertainties and sources | see page | yes for tables read | [ipa-lox-thermochem.md](ipa-lox-thermochem.md); CSV `data/extracted/thermochem/ipa_lox_values.csv` |

CSV outputs in `data/extracted/thermochem/`: 19870010946_table8.csv, 19860007470_table7-3_7-5_TDK_summary.csv, 19960044559_ex8_ex9_rocket.csv, 19710019929_table1-9_LOX_RP1.csv, 19930085136_TN4219_vaporization_table.csv, ipa_lox_values.csv.

## Key findings for the loss model
1. CEA performance equations are one-dimensional, ideal-gas, isentropic-nozzle; c* is defined with the fictitious infinite-area pressure, and FAC differs from IAC by about 0.02% in Isp (RP-1311 II Ex. 8/9). There is no real-gas correction in CEA at any pressure.
2. The JANNAF combination used by TDK/ROCCID is: $I_{sp,del}=I_{sp,ODK}\cdot\eta_{ERE}\cdot\eta_{div}-\Delta I_{sp,BL}$ (ROCCID Eq. 5.1), with $\Delta I_{sp,BL}=\Delta F_{BLM}/\dot m$, $\Delta F_{BLM}=2\pi r_e\cos\alpha_e[\rho_eU_e^2\theta-(P_e-P_{amb})\delta^*]$ (TDK p.7-71; same form as BLIMP-J p.7-7). Divergence and kinetic losses come from MOC/ODK, energy release is an external input.
3. RL10 TDK sample: ODE 477.5 s, ODK -3.1 s, TDK 2D -4.8 s, BLM -11.7 s; ASE: -1.4, -2.7, -13.6 s. LOX/LH2 only.
4. Schoenman (LOX/RP-1, 445-4448 N, up to 6.9 MPa) quotes loss ranges: kinetic 2-15%, divergence 0.1-1.5%, BL 0.3-4.0%, energy release 0.2-12%; one calibration point 99.1% measured c* vs 99.0% predicted; a predicted Isp maximum near 2.8 MPa at constant thrust because ERE falls with Pc.
5. Priem-type vaporisation: only the c*-vs-percent-vaporised algebra (TN 4219) is in the library. The correlation with Pc, droplet size and velocity is only available as implemented in ROCCID (Eq. 5.2-5.5) with an undefined $L_{gen}$.
6. DER is limited to subcritical chamber pressure by its own foreword; IPA critical pressure about 49 bar.

## Conflicts and flags (recorded, not resolved)
1. Davidian Table 8: Isp(BL) is 4.4-7.4 s below Isp(ODE) minus the listed BL decrement, unexplained in the text (disjoint and integrated).
2. ROCCID: Eq. 5.5 uses $V_j^{0.75}$ but Eq. 3.18 inverts with exponent $1/1.75$; unit of $E_m$ (fraction in 2.5, percent in 2.6) unstated; $L_{gen}$ undefined.
3. Huzel: c* 5953 ft/s (Table 1-9, shifting, O/F 2.40) vs 5810 ft/s (Fig. 4-3 frozen, O/F 2.35, Pc 1000 psia) used in Sample Calculation 4-1; design factors 0.975 (c*) and 0.98 ($C_F$) are assumptions.
4. Schoenman: thrust range stated as 150-200 lbf in one place and a 700 lbf engine in the same task list.
5. BLIMP-J thrust-loss equation: symbol P in $(1-P\delta^*_B/(\theta\rho_eu_e^2))$ is undefined on the page; TDK's version uses $(P_e-P_{amb})$.
6. Liquid IPA dfH(298.15): -317.0 +/- 0.3 (Chao and Rossini 1965), -318.2 +/- 0.71 (Snelson and Skinner 1961), -318.7 (Parks 1950), read in the three papers, see [chao-rossini1965](chao-rossini1965.md), [snelson-skinner1961](snelson-skinner1961.md) and [parks-mosley-peterson1950](parks-mosley-peterson1950.md); Chao/Rossini vs S/S differ by 1.2 kJ/mol, outside the quoted 0.3. Gas dfH: -271.1 to -272.8 kJ/mol across sources; CEA carries -272.700 (TRC 6/87) and RocketCEA's IPA card uses this gas value for a liquid. dvapH(298.15): 45.39-45.9 kJ/mol; the liquid-gas closure fails for some pairs by up to 0.5 kJ/mol. Liquid cp at 298 K: 149.75-180.3 J/(mol K), about 20% spread. Tc 508.3-509 K; rho_c 268.8-272.8 kg/m3; Pc only as 49 +/- 5 bar average. Details and all other values: ipa-lox-thermochem.md (Conflicts section).
7. LOx dfH(l): CEA -12.979 kJ/mol at 90.17 K vs EOS-derived -12.948 (0.03 kJ/mol); LOx NBP density 1.149 g/cm3 (RP-1311 Table C.1) vs 1.1412 (EOS), 0.7%.
8. TM-4513 MW for C3H8O 60.09592 vs TP-2002 60.09502.

## Not extracted (honest gaps)
- Item (2): the TDK manual's ODE/ODK/MOC engineering chapters and the "divergence efficiency" definition (only the printed name nDIV found); kinetic-loss definition is inferred from ODK vs ODE only.
- Item (4): no stated validity ranges for Priem-Heidmann in the available documents; ROCCID gives none.
- Item (5): no measured-vs-predicted validation table in the sources read, except Schoenman's one calibration point and the code-vs-code tables (Davidian; RL10/ASE output). No LOx/alcohol or LOx/IPA performance data in this domain's sources.
- Schoenman Appendix C, SP-273 equations, ODK equations, DER equations, BLIMP-J method chapters, RP-1311 Part II inputs and 12 other examples, thermodynamic-coefficient tables beyond IPA/O2.
- Real-gas corrections: none of these sources cover them.

Missing primaries: see [MISSING.md](MISSING.md) and [MISSING_ipa_lox.md](MISSING_ipa_lox.md).
