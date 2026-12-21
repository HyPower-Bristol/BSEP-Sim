# kalt-badal1965 - Kalt and Badal, "Conical Rocket Nozzle Performance under Flow-Separated Conditions", J. Spacecraft and Rockets 2(3), May-June 1965, pp. 447-449 (Engineering Notes)

DOI 10.2514/3.28200. Lockheed Missiles and Space Company, Sunnyvale. Received 12 Jun 1964, revised 17 Nov 1964; Navy contract NOW-63-0050c. Held: `data/external/library/kalt-badal1965/kalt_badal1965_jsr.pdf` (3 PDF pp. = printed 447 (no number printed on the header), 448, 449; the pdf also carries the start of Newman's ablation note). Publisher copyright, internal use only. Equation images checked at 250-300 dpi: yes. Data: `data/extracted/nozzle/kalt-badal1965_equations_and_fig3_sources.csv`.

## Scope
Correlation of separation of conical nozzle flow and a thrust model for flow-separated sea-level operation. Data: published results of others plus a series with small 5KS-4500 solid motors (Aerojet-General, about 100 lb aluminized propellant), eps_e = 11 (present series). Fluids in the Fig 1 data include liquid propellant, air and nitrogen with several half-angles and expansion ratios; the Fig 1 inset table giving each series' details is illegible in the held copy (UNREADABLE at 400 dpi), only gamma = 1.2, 1.3, 1.4 curve labels are legible.

## Equations (PDF p2-3)
- Physical model (Fig 2): characteristic boundary-layer velocity ratio u*/U = 0.6 (Gadd; Arens and Spiegler ref 1); p_i = pressure at the initiation of shock-turbulent boundary-layer interaction (upstream of separation point), p_0.95 = where the wall static pressure equals 0.95 p_a; interaction length 10 delta (turbulent) vs about 100 delta (laminar); delta from Tucker's method (ref 7) with arithmetic mean temperature.
- Eq. 1 (p448): eps_0.95 - eps_i = (eps_i - 1)/2.4.
- **Eq. 2 (p448): p_i/p_a = (2/3) (p_c/p_a)^(-0.2)**; "was fitted to the data as shown in Fig. 1". Separation occurs when p_i/p_a so computed exceeds p_e/p_a (the pressure the nozzle would have at exit if flowing full, p_e applies in the absence of separation).
- Eq. 3 (p448): F_sl = p_c A_t c_f,i + int_{A_i}^{A_0.95} p dA + int_{A_0.95}^{A_e} p dA - p_a A_e.
- Int p dA between A_i and A_0.95 set equal to 0.55 (p_i + p_0.95)(A_0.95 - A_i) (0.50 would hold if p varied linearly with area) (p448-449).
- Eq. 4 (p449): eps_0.95 - eps_i = (eps_e - eps_i)/1.45 (case B, interaction region ends at exit plane).
- Eq. 5 (p449): case A for eps_i <= eps_e/1.6 + 0.38; case B for eps_i > eps_e/1.6 + 0.38 (from Eq 1 and Eq 4 simultaneously).
- The pressure in A_0.95 to A_e is taken at the arithmetic average 0.975 p_a.
- Eq. 6 (p449): F_sl = p_c A_t c_f,i + 0.55 (p_i + p_0.95)(A_0.95 - A_i) - p_a (0.975 A_0.95 + 0.025 A_e).
- Fig 4: c_f vs expansion ratio with separation region (gamma 1.18, alpha 15 deg shown); not digitised.

## Validity (as stated)
Conical nozzles (half-angles 20, 25, 30 deg curves in Fig 3), turbulent boundary layer ("data tend to substantiate this"). Fig 3 data series from refs 9-11, eps_e = 10 to 75. Range of p_c/p_a is the Fig 1 axis, 0 to 240 (shown at 5 to 230). No stated range of gamma beyond the 1.2-1.4 curve labels.

## Stated uncertainties
None.

## What this settles
- **N-2 (closed in favour of -0.2)**: the primary's exponent is **-0.2** (and coefficient 2/3), Eq. 2. TM-77396 Eq 10 (-0.2) and Stark 2010 Tab 5.1 (-1/5) agree with the primary. X-64890 PDF p51 printing -1.20 is a source-side misprint (the same document prints -1.195 for Schilling where Stark prints -0.195; an extra leading 1 in both looks systematic, inferred not proven). A numeric check: Eq. 2 at p_c/p_a = 100 gives 0.265, consistent with the plotted Fig 1 trend at the 0.2-0.3 level.
- **N-4 (closed for the attribution)**: the authors are Kalt and Badal (Lockheed), not "Bendall"; "Bendall" in TM-77396/X-64890 is a translation or transcription corruption.
- Note the quantity: Eq. 2 gives p_i, the pressure at the START of the interaction, not the plateau/separation pressure p_s; several secondary sources label it p_sep.

## Not settled
- Fig 1 per-series test conditions (illegible in the held scan). The numeric scatter in Fig 1/3 is not tabulated.
- N-3, N-5, N-6 untouched.
