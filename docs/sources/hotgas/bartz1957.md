# bartz1957 - Bartz, "A Simple Equation for Rapid Estimation of Rocket Nozzle Convective Heat Transfer Coefficients", Jet Propulsion 27(1), Jan 1957, pp. 49-51

DOI 10.2514/8.12572. Held: `data/external/library/bartz1957/jetprop27_1_technotes.pdf` (Technical Notes pages of the issue, 5 PDF pp.; the Bartz note is PDF pp.1-3 = printed pp.49-51; PDF pp.4-5 are other items and not used). Publisher copyright, internal use only. Extraction 2026-12-11; every equation below checked against 130-300 dpi page images: yes. Author affiliation: Jet Propulsion Laboratory, Caltech; work sponsored by Army Ordnance (DA-04-495-Ord 18).

## Equations (PDF p1 = printed p49 unless stated)
Symbols and units as printed: A local flow area; C_p Btu/lb degF; C constant coefficient (dimensionless); C* fps; D in.; g fps^2 (printed unit; consistent use requires in/s^2 with p_c in lb/in^2 and h_g in Btu/in^2 s degF - see doubts); h_g Btu/in^2 sec degF; k thermal conductivity; m-bar average molecular weight of combustion gases; M Mach number; p_c lb/in^2; Pr = mu C_p/k; r_c throat radius of curvature; T static temperature degR; T_0 stagnation temperature; U free-stream velocity; mu lb/in sec; rho' free-stream density; sigma dimensionless property-variation factor; omega temperature exponent of viscosity. Subscripts: am arithmetic mean, 0 stagnation, * throat, w wall.

- Eq. 1: h_g ~ (rho' U)^m
- Eq. 2: Nu = C (Re)^m (Pr)^n, "Nu = h_g D/k", "Re = rho' U D/mu"
- m shown to be 0.8 (text: the (1/theta)^(1/4) factor in Eq. 31 of ref 2 is proportional to Re^0.05); n = 0.4 "arbitrarily selected" as the value frequently used in Reynolds-analogy modifications.
- Property evaluation: arithmetic mean (am) of bulk and wall temperature, chosen following the high-temperature-difference low-speed (ref 3, Humble et al.) and high-speed low-temperature-difference (ref 4, Eckert) experience.
- Eq. 3: h_g = (C/D^0.2) (mu^0.2 C_p / Pr^0.6)_am (rho_am U)^0.8   [printed as (rho_am U)^0.8 with the group evaluated at am]
- Eq. 4: h_g = (C/D^0.2) (mu^0.2 C_p / Pr^0.6)_0 (rho' U)^0.8 sigma, with sigma = (rho_am/rho')^0.8 (mu_am/mu_0)^0.2. C_p and Pr assumed constant at stagnation values; mu_am and rho_am expressed through T_0, T_w, M (T_am = 1/2 (T + T_w); rho ~ 1/T; mu ~ T^omega).
- Eq. 5: sigma = 1 / { [ (1/2)(T_w/T_0)(1 + (gamma-1)/2 M^2) + 1/2 ]^(0.8 - omega/5) * [ 1 + (gamma-1)/2 M^2 ]^(omega/5) }
- Eq. 6: h_g = [ (C/D*^0.2) (mu_0^0.2 C_p / Pr^0.6)_0 (p_c g / C*)^0.8 ] (A*/A)^0.9 sigma   (the bracket is constant through the nozzle)
- C determined (PDF p2 = printed p50) by equating Eq. 6 at the throat with the turbulent boundary-layer method of ref 2 (Bartz 1955 Trans. ASME, "sample calculation, Reference 2, case 2a") for the same mass flow and gas properties: **C = 0.026**. The paper remarks this is "coincidentally" close to the pipe-flow value.
- Eq. 7 (final form, p50): h_g = [ (0.026 / D*^0.2) (mu^0.2 C_p / Pr^0.6)_0 (p_c g / C*)^0.8 (D*/r_c)^0.1 ] (A*/A)^0.9 sigma. The (D*/r_c)^0.1 factor "was suggested by the nozzle similarity considerations of (2)"; in print the subscript 0 sits on the whole parenthesis (mu^0.2 C_p / Pr^0.6), not on mu alone. (CR-62615 Eq. 50 subscripts only mu; see hotgas/19650013685.md.)
- Eq. 8 (p50): Pr = 4 gamma / (9 gamma - 5)  (kinetic theory, ref 5, when Pr and mu data are unavailable).
- Eq. 9 (p50): mu = 46.6e-10 (m-bar)^(1/2) (T degR)^omega lb/in sec with omega = 0.60 (NBS air data, ref 6; molecular-weight factor from ref 7).
- Fig. 2 (p50): sigma plotted vs A/A* (log, both sides of the throat) for gamma = 1.2, 1.3, 1.4, omega = 0.6, T_w/T_0 = 0, 1/8, 1/4, 1/2, 3/4, 1. Figure only; not digitised. Eq. 5 reproduces it.

## Validity and test conditions (as stated)
- Not stated as Re, Pr or pressure ranges. Derived for turbulent attached nozzle flow. The paper says the simplified equation is "probably sufficiently accurate for its intended purpose" if contraction and expansion angles do not change by more than 50 percent from 30 and 15 degree half-angles and D*/r_c is not greater than about 3 (p50). The comparison nozzle had D*/r_c about 1 with 30 deg convergent and 15 deg divergent half angles.
- Fig. 1 comparison conditions: `data/extracted/hotgas/bartz1957_fig1_conditions_and_test_adjustments.csv` (p_c g/C* = 1.92 lb/in^2 s, T_0 = 4500 R, gamma 1.2, C_p 0.567, Pr 0.83, D* = 1.77 in, D*/r_c about 1). Data points are RFNA-N2H4 calorimetric semilocal h_g (ref 8, tests 230-246, ref 9 for the RFNA-NH3 chamber data). Agreement of Eq. 7 with the boundary-layer method: shown in Fig. 1 over the whole nozzle (figure only).
- Measured data were adjusted to the common mass flow and gas properties via Eq. 7's dependence (maximum adjustment 11 percent). Wall temperatures calculated from water-cooling conditions and wall temperature drop.
- The author states the data "should not be construed as supporting or denying" either method, and the agreement near the entrance is strongly dependent on the assumed entrance boundary-layer conditions (p50).
- Chamber heat flux (p50-51): Eq. 6/7 applied to the RFNA-NH3 chamber data gave only 40-50 percent of measured values. Predictions expected too low when (a) strong gaseous radiators, (b) substantial dissociation with recombination at the wall, (c) strong high-frequency instability; too high when (a) combustion gases deposit insulating solids on the walls, (b) combustion not complete in the chamber (p51).

## Stated uncertainties
None stated as numbers. The 11 percent maximum data adjustment is a correction, not an uncertainty.

## What this settles
- **H-1 (closed for the 1957 paper)**: the 1957 closed-form constant is 0.026, printed in Eq. 7, and obtained by matching the throat value of the author's own turbulent boundary-layer solution (ref 2 case 2a). This paper contains no 0.0225 anywhere. 0.0225 is therefore a later (1963/1965, CR-62615) value from the iterative simultaneous boundary-layer solution for a "typically thick" inlet boundary layer (CR-62615 PDF p33-34), carried into Huzel eq 4-13; it is not in the 1957 note.
- **H-2 (sigma exponents, closed)**: the primary prints exponents 0.8 - omega/5 and omega/5 (Eq. 5), with omega = 0.6 giving 0.68 and 0.12 (the Huzel/Huang numbers). Pr exponent 0.6 in the group is Pr^-0.6 from Re^0.8 Pr^0.4 with D^-0.2 (Eq. 3). The 1957 note evaluates mu^0.2 and C_p, Pr at stagnation (subscript 0) in Eq. 4, 6, 7; sigma carries the property variation. The 'mu_0 only' subscript in CR-62615 Eq. 50 differs from the 1957 note, where the whole group carries subscript 0 (matching Huzel). Pr^0.4 in Eq. 2 is the 1957 choice (n = 0.4); no alternative Pr exponent appears.
- Eq. 7 power on area ratio is 0.9 and on (D*/r_c) 0.1.

## Transcription doubts
- Printed unit of g is fps^2 in the nomenclature; Eq. 6 consistency with h_g in Btu/in^2 s degF and D in inches needs g in in/s^2 (386.4). Not an extraction error; a unit-hygiene issue the model must handle explicitly.
- The exponent sign of mu in the Fig. 1 inset is not visible in the scan (reads 3.48 x 10^6 lb/in.sec); 3.48e-6 is the only physically sensible value. Recorded as 3.48e-6 with the flag in the CSV.
- Eq. 3 prints "(rho_am U)^0.8" with the property group at subscript am; Eq. 4 converts to the stagnation group times sigma. Both transcribed as printed.
