# Gas radiation correlation (Kirchberger et al. 2008), read via Koehler 2020

Primary: C. Kirchberger, R. Wagner, H.-P. Kau, S. Soller, P. Martin, M. Bouchez, C. Bonzom, "Prediction and analysis of heat transfer in small rocket chambers", AIAA 2008-1260. Paywalled, not held. The 2014 TUM dissertation (Kirchberger) was tried on mediaTUM and returned a bot-protection page; not bypassed.

Read from: S. T. Koehler, MSc thesis, TU Delft 2020, `data/external/european-teams/tudelft__koehler-am-active-cooling/thesis.pdf`, PDF p39 (printed p15), Eq 2.6 and 2.7, checked on a 130 dpi page render:

q_rad,H2O = 5.74 (p_H2O/1e5 . r)^0.3 (T_g/100)^3.5 ; q_rad,CO2 = 4 (p_CO2/1e5 . r)^0.3 (T_g/100)^3.5 (the thesis labels the second one "H2O" by a typing slip). P in Pa, r the chamber radius at the location, no unit for q or r printed. Text: "determined by experiments with 20 mm to 37 mm diameter combustion chambers using kerosene and gaseous oxygen at 30 bar and 60 bar"; "valid up to P . L values of 600 bar.cm" for water, no CO2 range, no accuracy given; Kirchberger's radiation share 3 to 8 % of total heat flux.

Same equations printed in Kramer (TU Delft 2026, Eq 2.23-2.24, "W/m2") and the ISAE 4 kN EUCASS paper (Eq 6-7) with T_aw. The Barrere form (4.07 p^0.8 L^0.6 ((T/100)^3 - (Tw/100)^3)) is printed in Perakis (TUM 2020) Eq 2.9-2.10 and Carotti (TU Delft 2025) without units; not used (units not recoverable from the copies held).

Unit inference: q in W/m2, p in bar, r in m. Check: with r in m the TC-A barrel radiation is 8 % of the convective flux, inside the quoted 3-8 % band's neighbourhood; with r in cm it would be about 33 %.
