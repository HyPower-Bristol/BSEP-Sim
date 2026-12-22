# Symbols

Theory pages define their own symbols beside the equations. This page collects the ones that appear in many places.

## Quantities

| Symbol | Meaning | Unit in files | Name in results |
|---|---|---|---|
| \(p_c\) | chamber pressure at the injector end | Pa | `pc` |
| \(O/F\) | oxidiser to fuel mass ratio | none | `of` |
| \(c^*\) | characteristic velocity | m/s | `cstar` |
| \(\eta_{c^*}\) | c\* efficiency, delivered over ideal | none | `eta_cstar` |
| \(I_{sp}\) | specific impulse | s | `isp_sl`, `isp_sl_delivered` |
| \(C_F\) | thrust coefficient | none | |
| \(\varepsilon\) | nozzle exit area over throat area | none | `eps` |
| \(L^*\) | chamber volume over throat area | m | `l_star` |
| \(D_t\), \(A_t\) | throat diameter and area | m, m² | |
| \(\dot m\) | mass flow | kg/s | `mdot_fuel`, `mdot_ox` |
| \(q\) | heat flux into the wall | W/m² | `q`, `q_max` |
| \(h_g\), \(h_c\) | gas-side and coolant-side heat transfer coefficient | W/(m² K) | `h_c` |
| \(T_{wg}\) | wall temperature on the gas side, the hot wall | K | `T_wg` |
| \(T_{wc}\) | wall temperature on the coolant side | K | `T_wc` |
| \(T_b\) | bulk coolant temperature | K | `T_b` |
| \(\Delta p\) | pressure drop | Pa | `dp` |
| \(C_d A\) | effective flow area of an orifice or injector | m² | `cda_fuel`, `cda_ox` |
| \(R_a\) | average surface roughness | m | `ra` |
| \(x\) | distance from the throat, positive towards the exit | m | `x` |

Config and result files use SI units. The app shows bar and millimetres by default, and **Tools** changes that. Pressures are absolute in the app and in files unless marked bar(g).

## Abbreviations

| Term | Meaning |
|---|---|
| CEA | Chemical Equilibrium with Applications, NASA's equilibrium code |
| CHF | critical heat flux, where boiling no longer wets the wall |
| CHT | conjugate heat transfer, a calculation that solves fluid and metal together |
| Chug | low-frequency instability between the feed system and the chamber |
| FE | finite element |
| IPA | isopropyl alcohol, also called 2-propanol |
| LCF | low-cycle fatigue, failure after a small number of large strain cycles |
| LOx | liquid oxygen |
| LPBF | laser powder bed fusion, the metal printing process |
| MEOP | maximum expected operating pressure |
| MOC | method of characteristics |
| PDMS | the silicone fuel additive that leaves the silica layer |
| RANS | Reynolds-averaged Navier-Stokes, the usual form of turbulent CFD |
| Regenerative cooling | cooling the chamber with a propellant that is then burned |
| Shakedown | yielding on the first cycles that then stops |
| TC | thermocouple |
| TC-A | the test engine used in several verification studies |
| TIC | truncated ideal contour, a bell shape |
