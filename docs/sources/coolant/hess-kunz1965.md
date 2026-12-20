# hess-kunz1965 - Hess and Kunz, "A Study of Forced Convection Heat Transfer to Supercritical Hydrogen", J. Heat Transfer (Trans. ASME Ser. C) 87(1), Feb 1965, pp. 41-46

DOI 10.1115/1.3689046. ASME Paper 63-WA-205 (Winter Annual Meeting, Philadelphia, Nov 17-22 1963). Pratt and Whitney Aircraft, East Hartford. Held: `data/external/library/hess-kunz1965/hess_kunz1965_jht.pdf` (6 PDF pp. = printed pp. 41-46). Publisher copyright, internal use only. Extraction 2026-12-11; every equation checked against page images (130 dpi; Eqs 19, 22 and 23 re-checked at 250 dpi): yes.

## What the paper is
A semiempirical analysis of fully developed turbulent pipe flow with variable properties (Wiederecht-Sonnemann method, ref 4, with the van Driest damping term) compared with supercritical-hydrogen heated-tube data of NASA Lewis (refs 1-3: Szetela 1962; Hendricks, Graham, Hsu, Mederios 1962; unpublished Lewis data). It finds the analysis under-predicts Nu increasingly with wall-to-bulk kinematic viscosity ratio, introduces a viscosity-ratio dependence of the damping constant A+ (Eq. 19), and, for design use, gives the simple film-temperature correlation Eq. 22. No numeric tables of data are printed; the data are plotted as ratios (Figs 4, 6, 8, 9) and not digitised.

## Equations (PDF page = printed page minus 40)
Nomenclature as printed: u+ = u/sqrt(tau_0/rho_0); y+ = y sqrt(tau_0/rho_0)/nu_0; t+ = (1 - t/t_0)/beta; beta = q_0 sqrt(tau_0/rho_0)/(C_p0 tau_0 t_0); A+ = A sqrt(tau_0/rho_0)/nu_0; subscripts 0 wall, b bulk, f film. alpha = eps_H/eps_M (taken 1). n = Diessler constant 0.124; K = Prandtl universal mixing-length constant 0.4.
- Eq. 1 u+ = u+(y+) (printed p41). Eqs 2-3 tau = (mu + rho eps_M) du/dy; q = -(k + rho C_p eps_H) dt/dy (p42).
- Eq. 5 eps_M = K^2 y^2 [1 - exp(-y/A)]^2 du/dy (p42). Eq. 6 tau/tau_0 = (mu/mu_0)(du+/dy+) + K^2 (rho/rho_0) [y+]^2 [1 - exp(-y+/A+)]^2 (du+/dy+)^2 (p43).
- Eq. 7 quadratic solution for du+/dy+; Eq. 8 integral form for u+; Eqs 9-13 temperature profile, Eq. 14 bulk velocity, Eq. 15 bulk temperature (Diessler's bulk definition), Eq. 16 f = 2/(u_b+)^2, Eq. 17 Re_0 = 2 u_b+ r_0+, Eq. 18 Nu_0 = 2 r_0+ Pr_0 / t_b+ (all p43). Eqs 7-18 are the Wiederecht-Sonnemann numerical machinery (about 15 min of 1963 computer time per Nu); NOT transcribed here (not needed by the design correlation; page image PDF p3 is the reference if the numerical method is ever implemented).
- A+ constant: van Driest 26; this study 28 for constant-property reference (p44).
- **Eq. 19 (p44): A+ = 30.2 exp(-0.0285 nu_0/nu_b)** (least-squares fit to A+ values required to make calculation match data; Fig. 5).
- **Eq. 21 (p45): Nu_f = 0.023 (rho_f u_b d / mu_f)^0.8 Pr_f^0.4**, film temperature t_f = (t_0 + t_b)/2. Compared to data in Fig. 8; deviation correlates with nu_0/nu_b.
- **Eq. 22 (p45): Nu_f = 0.0208 (rho_f u_b d / mu_f)^0.8 Pr_f^0.4 (1 + 0.01457 nu_0/nu_b)**, "represents a majority of the data points within +/-20 percent" (least squares with the assumption of a linear dependence of Nu ratio on nu_0/nu_b). Fluid properties: film temperature t_f = (t_0 + t_b)/2 per Eq. 21 text; viscosity ratio nu_0/nu_b is wall over bulk kinematic viscosity.
- Eq. 23 (p45): Nu_exp / Nu_f,m,calc = -0.21 ln chi'_tt + 0.549 (approximation of the pseudo-film-boiling correlation of ref 2 where most data lie; chi'_tt modified Martinelli parameter).

## Test data and conditions (as printed)
- Parahydrogen heated tubes, supercritical pressure. Example runs: Fig 2-3 run 348-8 (ref 2): t_b = 67.2 R, P = 274 psia, t_0 = 653 R, nu_0/nu_b = 100 (p42); Fig 7 run 348: T_b,in = 55.8 R, P_in = 280 psia, w = 0.166 lb/sec, d = 0.335 in, max nu_0/nu_b = 100 (p45).
- Points with x/d < 30 excluded to avoid entrance effects; points near the end of the heated length excluded for end-conduction effects (p44-45). Entrance region extended by property variation: calculated and measured agree within +/-20 percent for x/d > 28 in the run shown (Fig 7).
- Kinematic viscosity ratios as high as 140 were observed (p44; Fig 5 axis to 140). Reynolds above 15000 is the stated range for the universal velocity profile used (p41).
- Property sources: Wooley et al. (NBS 1948), NBS Circ 564, Johnson WADD TR 60-56, Schaefer-Thodos, Brebach-Thodos, King NASA TN D-275 (refs 12-17). Paper notes the specific heat of parahydrogen near t_b of the poorest points was poorly known.
- Pressure and temperature range other than the examples: not stated as limits; "supercritical region" only.

## Stated uncertainties
+/-20 percent scatter band of Nu_exp/Nu_calc for Eq. 22 over "a majority" of the points (Fig 8-9). No uncertainty on the constants 0.0208, 0.01457, 30.2, 0.0285 is stated.

## What this settles
- **C-2 (closed)**: the primary prints **0.0208** (Eq. 22), image-checked at 250 dpi. 0.021 in NASA 19660011645 Table VIII is a rounding of 0.0208 (the same document prints the 0.01457 term). 20050210090 Eq 5 is right.
- The property-ratio form is a multiplicative linear term (1 + 0.01457 nu_0/nu_b) with film-temperature properties, Re exponent 0.8 and Pr exponent 0.4. It is a correlation for heating of supercritical hydrogen only.
- Eq. 21's 0.023 is a separate pipe-flow reference formula, not the Hess-Kunz correlation.

## Not settled / limits
- C-3 (reference temperature 0.4(T_s - T_b) form, Miller-Seader-Trebes) is NOT in this paper; Hess-Kunz uses the arithmetic mean (t_0 + t_b)/2 film temperature.
- Hydrogen only. No IPA, ethanol or any other fluid. Not a model basis for a supercritical alcohol (see C-8).
