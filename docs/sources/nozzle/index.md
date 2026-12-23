# Nozzle domain: Phase 0b full-text extraction index
CSVs in `data/extracted/nozzle/`. "Image-checked" = equations/tables compared against page images.
| Source | Items extracted | Pages | Image-checked |
|---|---|---|---|
| [19750003989](19750003989.md) Schmucker TM X-64890 | separation theories (eqs 1-41 listed), Tables A-1..A-11 CSV (124 rows), Table 1 source list | PDF 25, 38-48, 56-63 | yes (tables, key eqs) |
| [19840011402](19840011402.md) Schmucker TM-77396 | criteria eqs 7-11, Crocco-Probstein constants, SSME prediction | 44, 49 | partial (eq 11, Fig 27) |
| [19840011403](19840011403.md) Schmucker TM-77395 | side-load model eqs 13-23, K_fl, K_g | 43-47, 49 | yes (eqs) |
| [19780022611](19780022611.md) Morrisette-Goldberg | eqs 7-10, Fig 5 CSV | 11, 13, 24, 30, 40 | yes |
| [19770009165](19770009165.md) SP-8120 | separation margins, Cd Figs 3 and 8 CSV, design numbers | 25, 31, 34, 81 | yes (coarse figs) |
| [19650001801](19650001801.md) JPL TR 32-654 | geometry CSV, Hall/Cd equations, sonic line | 8-20, 24 | yes |
| [19750006921](19750006921.md) / 19740021542 Szaniszlo | Cd vs Re CSV, method | Fig 4-5 | partial |
| [19980227347](19980227347.md) Campbell-Farley | text findings, Mach-ratio 0.76-0.77 | text only | no |
| [19980232191](19980232191.md) Guentert-Neumann | MOC variable-gamma equations and algorithm | 4-7, 9, 18, 19 | yes |
| [19990051032](19990051032.md) Jankovsky | Tables II, VIII, IX CSVs, geometry, fits | 11, 12, 20, 22 | yes (tables) |
| [20050204019](20050204019.md) Shi | Table 1 CSV, method | 2 | yes (fax quality) |
| [19680006505](19680006505.md) Lawrence | separation model eqs 19-24, Fig 40 ps/p2 vs Ms CSV, Tables 1-3, flow regimes, side-thrust example | Ch. V-VI, Tab 1-3, Fig 40 | yes (partial: no App. B, Ch. VII, Figs 14-38, tap lists) |
| [19670009614](19670009614.md) Kliegel-Quan | throat series coefficients eqs 2-39..2-67, Tables 2-1..2-4, 4-1..4-3 CSV, App. B | Ch. 2, 4, App. B | yes (no Ch. 5, App. A) |
| [19710000970](19710000970.md) Levine-Coats | divergence limits in R, variable-gamma B, Table 2 CSV, Table 1 p.1 CSV, Fig 4 data CSV | Tab 1 p.1, Tab 2, Fig 4, p. 35-41 | yes (Table 1 pp. 2-5, derivations not done) |
| [19710019929](19710019929.md) Huzel-Huang SP-125 | eqs 1-17..1-24, 4-7..4-9, Figs 4-12, 4-14, 4-15 CSV | PDF 16, 98-103 | yes (nozzle sections only; rest of book not extracted) |
| [stark2010](stark2010.md) Stark dissertation (German) | criteria Gl 5.1-5.4, Gl 1.1, Tab 3.1, 5.1, 5.2 CSV, side-load Figs 4.22/4.74 CSV, test conditions, Fig 5.2 recomputed CSV | printed 6, 51-52, 101-124 | yes (Fig 5.11 point values not tabulated: UNREADABLE) |
| [cuffel-back-massier1969](cuffel-back-massier1969.md) Cuffel-Back-Massier, AIAA J 7(7):1364 | measured C_d 0.985 (R = 0.625, 45-15 air), geometry, Fig 3 wall/axis Mach CSV, sonic-line note, predictions | PDF 1-3 | yes |
| [back-gier-massier1965](back-gier-massier1965.md) Back-Massier-Gier, AIAA J 3(9):1606 | nozzle geometry (30-15 R=2, 45-15 R=0.625, Fig 2 family), Fig 6 flow coefficients CSV (figure-digitised), Table 1 sonic line, Eq 4 (Hall) reprint, Eq 6 erratum | PDF 1-8 | yes (pressure/mass-flux Figs 1-4, 7-8 not digitised) |
| [tang-fenn1978](tang-fenn1978.md) Tang-Fenn, AIAA J 16(1):41 (+ Emanuel Comment and Reply, AIAA J 17(1):125-126) | viscous Cd theory Eq 1-3, six nozzles + heated nozzle geometry, measured Cd vs Re* (Ar, He, N2, H2; Re* 1e2-3.4e4; rc/rt 0.71-2.18) CSV (figure-digitised, 57 points), stated uncertainty, Pr/beta/slip discussion, Comment and Reply content | PDF 1-6; note PDF 1-2 | yes (Figs 3-5, 7-8 partial digitisation; Fig 6 H2 and low-Re parts not digitised; Fig 2 labels UNREADABLE) |
| [thornock-brown1972](thornock-brown1972.md) Thornock-Brown, J. Basic Eng. 94(4):926 | convergent-conical nozzles (15/25/40 deg, 3.0 in. exit), Cd choked region CSV (figure-digitised), calibration against a cited 0.993, theory and viscous-correction statement (none) | PDF 1-5 | yes (Fig 1 choked region; Figs 2-6 and discussions/closure not extracted) |
| [19980228067](19980228067.md) Love et al., NASA TR R-6 | shock position on the axis of free jets Fig 8 CSV (figure-digitised, M_j 1.0 and 1.5, two points at θ_N 10 deg), primary wavelength Fig 7(b) CSV and Eqs 1 and 2 | PDF 11, 12, 83, 84, 88, 89 | yes (other Mach numbers and angles, Fig 9 and jet boundaries not extracted) |

Measured Cd comparison of Hall Eq 92, KL Eq 13, KL Eq 14: see the section "Comparison with measured Cd (declared 2026-12-11)" in [kliegel-levine1969](kliegel-levine1969.md) and `data/extracted/nozzle/cd_model_comparison_measured.csv`. Extension 2026-12-11 adds Tang-Fenn 1978 and Thornock-Brown 1972: no new scored case (viscous-dominated Re*, or no throat arc); unscored per-point list `cd_model_comparison_unscored_viscous_regime.csv`; bands R 0.7-1.9 and above 2.2 still uncovered by scored data.

Remaining gaps: [not-extracted](not-extracted.md). Missing primaries: [MISSING.md](MISSING.md).
## Key conflicts (both recorded, not resolved)
1. Hall Cd series: JPL TR 32-654 (errata) $(\gamma+1)(r_{th}/r_c)^2[1/96-(8\gamma+21)/4608\,(r_{th}/r_c)+(754\gamma^2+1971\gamma+2007)/552960\,(r_{th}/r_c)^2]$ vs research doc/Cao 2019 $(\gamma+1)/(96R^2)-(8\gamma+21)/(2304R^3)+(754\gamma^2+2123\gamma+2553)/(552960R^4)$. JPL form reproduces 0.9943 for gamma 1.35, rc/rth=2. Settled: Hall prints the JPL form ([hall1962](hall1962.md)), and Kliegel and Levine correct its last two terms ([kliegel-levine1969](kliegel-levine1969.md)).
2. JPL eq (6) sonic-line offset: body prints (gamma+1)/2, errata (gamma+1)/32; Table 1 consistent with /32.
3. Crocco-Probstein report date 1954 (Schmucker) vs 1964 (SP-8120).
4. Summerfield 0.4 rule: "pc/pa 15-20" (TM-77396) vs "60 percent below ambient" (TM X-64890). Kalt & Badal vs "Bendall".
5. Wall-temperature effect: JPL cooling delays separation (5-10 percent lower ps/pa) vs Schmucker no effect.
6. (1.88 Mi - 1)^-0.64 is in TM-77396 eq 11 and TM-77395 eq 13, not TM X-64890 (research doc says both). Provenance checked: Stark 2010 only cites it (Gl 1.1, Tab 5.1, ref [75] Schmucker 1973 = CR-143044 = TUM-LRT-TB-7); absent from Lawrence, Levine-Coats, Kliegel-Quan, Huzel-Huang. Original is Schmucker 1973 (TM-77396 is its translation).
7. LOX/H2 gamma 1.20 (TM X-64890 Fig 14) vs 1.26 (TM-77396 Table 2).
8. SP-8120 prints Schilling as 0.583 (p_amb/p_c)^0.195, equivalent to p_i/p_a = 0.583 (pc/pa)^-0.195 form.
9. Lawrence eq (24) (p2/p1 across the oblique shock, printed form with (gamma+1) first power and B M1^2) disagrees by 2-8 percent with the exact oblique-shock relation for gamma 1.4; the (gamma+1)^2, B^2 M1^2 form reproduces it to 4 digits and the drawn Fig 40 curve. Probable print erratum; printed form recorded in 19680006505.md.
10. Stark 1/Ma_sep vs Schmucker (1.88 Ma-1)^-0.64: p_sep/p_a 0.249 vs 0.300 at gamma 1.2, pc/pa 80 (Ma_sep 4.02). Stark says Schmucker's fit is dominated by cone data (half angle above 10 deg) and must be replaced; both retained.
11. Date: Stark cites Schmucker 1973 (CR-143044); library holds TM X-64890 (1974) and TM-77396/7 (1984 translations). Stark lists Nave as 1973.
12. Huzel-Huang p. 7: separation "rarely occurs" in conventional nozzles within design region, qualitative; conflicts in emphasis with all quantitative criteria above (separation at p/pa about 0.25-0.4 for overexpanded operation).
13. Back-Massier-Gier 1965 Eq (6) (sonic-line offset) prints [(gamma+1)/2]^(1/2)(rth/rc)^(1/2) but its Table 1 values are reproduced only by the (gamma+1)/32 form (0.19, 0.34); supports (gamma+1)/32 in conflict 2 (print erratum in the 1965 paper).

## Other notes in this folder

- [kalt-badal1965](kalt-badal1965.md): Kalt and Badal, "Conical Rocket Nozzle Performance under Flow-Separated Conditions", J. Spacecraft and Rockets 2(3), May-June 1965, pp. 447-449 (Engineering Notes)
- [powell-tm33-548-and-gri-mech30](powell-tm33-548-and-gri-mech30.md): Sources for the delivered-Isp losses
- [rao1958](rao1958.md): Rao, "Exhaust Nozzle Contour for Optimum Thrust", Jet Propulsion 28(6), June 1958, pp. 377-382
- [transonic-series-derivation](transonic-series-derivation.md): Transonic throat discharge-coefficient series: independent symbolic derivation (2026-12-11)
