# Missing primaries, thermochemistry and performance-loss domain

Obtained since this list was made, with a record in `docs/references.bib` and no note yet: NACA TN 3985 (`priem1957propellant`), NACA TN 4098 (`priem1957propellanta`), NASA TM-100785 (`gordon1988finite`), NASA TN D-473 (`zeleznik1960analytical`), NASA TN D-6586 (`bittker1972general`), NACA RM E55C22 (`heidmann1955injection`), NASA TM-79319 (`pavli1979design`), NASA CR-191058 (`pieper1993lox`).

Items needed but not in the library or not retrievable. IPA/LOx thermochemistry primaries are listed separately in `MISSING_ipa_lox.md` (Snelson and Skinner 1961, Chao and Rossini 1965, Parks et al. 1950, Majer and Svoboda 1985, Ambrose et al. 1978, Gude and Teja 1995, Scalabrin and Stringari 2009, ATcT site 403, Wiberg et al.).

| Reference | Why it matters | Status |
|---|---|---|
| Priem, R. J., Heidmann, M. F., "Propellant Vaporization as a Design Criterion for Rocket-Engine Combustion Chambers", NASA TR R-67, 1960 | Source of the Generalized Length Correlation (Lgen function, droplet-size/pressure/velocity dependence, validity range) used by ROCCID Eq. 5.2-5.5 and by Schoenman. TN 4219 in the library has no such correlation. | Not in library; NTRS id not established |
| Priem, R. J., NACA TN 3985 (1957) and NACA TN 4098 (1957) | Single-drop and log-probability droplet-distribution vaporisation calculations behind R-67 | Not in library |
| JANNAF CPIA 246, "JANNAF Rocket Engine Performance Prediction and Evaluation Manual", April 1975 | Defines the standard loss-accounting procedure (energy release, kinetics, divergence, boundary layer) that TDK, ROCCID and Schoenman cite as the combination rule | Not in library; cited only as secondary |
| CPIA 178 (Pieper, ICRPG Liquid Propellant Thrust Chamber Performance Evaluation Manual, Sept 1968) | Source of the 2-D divergence efficiency charts used by Schoenman | Not in library |
| CPIA 245 (JANNAF performance test data reduction), CPIA 247 (stability) | Measured-efficiency reduction; stability damp-time definition | Not in library |
| Gordon, S., McBride, B. J. (1988) "Finite area combustor theoretical rocket performance", NASA TM-100785 | Original FAC derivation (Part I references it) | Not in library; Part I Ch.6 read instead |
| Zeleznik, F. J., Gordon, S., (1960 TN D-473; 1968) | Derivation of the Gibbs iteration and the frozen/equilibrium derivative relations | Not in library |
| Gordon, S., Zeleznik, F. J. (1962) rocket-performance derivatives (cited for Eq. 6.23) | Throat/area-ratio iteration derivative | Not in library |
| Bittker, D. A., Scullin, V. J., NASA TN D-6586 (1972) "General chemical kinetics computer program for static and flow reactions" | Kinetics basis of ODK; mechanisms for alcohol/hydrocarbon expansion kinetics are not in the TDK manual's H/O set | Not in library |
| Heidmann, M. F., Auble, C. M., NACA RME55C22 (1955) | Experimental c* vs chamber length data used in TN 4219 Fig. 6 (JP-4/O2) | Not in library |
| Nurick (Ref. 9), Ito and Calhoon (Ref. 11), LISP (Ref. 12), UTRC swirl-coaxial correlation (Ref. 10, 12 of ROCCID) | Em correlation Eq. 2.6, streamtube model, droplet-size models for coaxial swirl | Not in library; reference list of ROCCID not transcribed |
| Pavli, NASA TM-79319 (1979); Pieper and Walker NASA CR-191058 (1993) | Calibration/validation data for ROCCID-type energy-release models (Schoenman cites TM-79319 for calibration) | Outside the stated source list; may be in another domain folder |
| Rao, G. V. R., "Exhaust nozzle contour for optimum thrust", Jet Propulsion 28(6), 1958 | Divergence-efficiency charts for Rao contours (cited by Davidian) | held: data/external/library/rao1958/, but it contains NO divergence-efficiency charts (those are in Rao ARS J 30:561, 1960, still missing) |
| Scalabrin and Stringari 2009 (IPA EOS) | Liquid IPA enthalpy/density near critical at 50-80 bar for regen exit state | See MISSING_ipa_lox.md |
| TDK manual sections not read: ODE/ODK/TRANS/MOC engineering chapters, kinetics tables 6-10/6-11, regenerative-coolant enthalpy return (near PDF p.380), computational procedure Sec. 3.3 | Complete loss definitions; ODK finite-rate loss for CxHyOz; enthalpy-return model | In library (19860007470) but NOT extracted in this pass |
| Schoenman 1982 Appendix C and the Isp-vs-Pc figures (printed p.27+, PDF p.239+) | Tabulated predicted Isp for LOx/RP-1 at 445-4448 N, Pc to 6894 kPa | In library (19820014435); tables are rotated/OCR-poor, NOT digitised |
