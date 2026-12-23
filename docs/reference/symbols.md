# Symbols

Theory pages define their own symbols beside the equations. This page collects the ones that appear in many places.

## Quantities

| Symbol | Meaning | Unit in files | Name in files |
|---|---|---|---|
| <a id="sym-pc"></a>\(p_c\) | chamber pressure at the injector end | Pa | `pc` |
| <a id="sym-pe"></a>\(p_e\) | static pressure at the nozzle exit | Pa | `pe` |
| <a id="sym-pinj"></a>\(p_{inj}\) | pressure of a propellant at the inlet of the injector | Pa | |
| <a id="sym-psat"></a>\(p_{sat}\) | saturation pressure of a liquid at its temperature | Pa | `n2o_p_sat` |
| <a id="sym-pdown"></a>\(p_2\) | pressure behind an orifice | Pa | |
| <a id="sym-of"></a>\(O/F\) | oxidiser to fuel mass ratio | none | `of` |
| <a id="sym-cstar"></a>\(c^*\) | characteristic velocity | m/s | `cstar` |
| <a id="sym-tc"></a>\(T_c\) | temperature of the gas in the chamber | K | `tc_ideal` |
| <a id="sym-gamma"></a>\(\gamma\) | ratio of the heat capacities of the gas | none | `gamma` |
| <a id="sym-tr"></a>\(T_r\) | temperature of a fluid over its critical temperature | none | `n2o_T_reduced` |
| \(\eta_{c^*}\) | c\* efficiency, delivered over ideal | none | `eta_cstar` |
| <a id="sym-isp"></a>\(I_{sp}\) | specific impulse | s | `isp_sl`, `isp_sl_delivered` |
| \(C_F\) | thrust coefficient | none | `cf_amb`, `cf_sl_delivered` |
| <a id="sym-eps"></a>\(\varepsilon\) | nozzle exit area over throat area | none | `eps` |
| <a id="sym-lstar"></a>\(L^*\) | chamber volume over throat area | m | `l_star`, `l_star_m` |
| <a id="sym-throat"></a>\(D_t\), \(A_t\) | throat diameter and area | mm, m² | `d_t_mm` for the diameter |
| <a id="sym-mdot"></a>\(\dot m\) | mass flow | kg/s | `mdot_fuel`, `mdot_ox` |
| \(q\) | heat flux into the wall | W/m² | `q`, `q_max` |
| \(h_g\), \(h_c\) | gas-side and coolant-side heat transfer coefficient | W/(m² K) | `h_c` |
| \(T_{wg}\) | wall temperature on the gas side, the hot wall | K | `T_wg` |
| \(T_{wc}\) | wall temperature on the coolant side | K | `T_wc` |
| \(T_b\) | bulk coolant temperature | K | `T_b` |
| <a id="sym-dp"></a>\(\Delta p\) | pressure drop | Pa | `dp` |
| <a id="sym-rho"></a>\(\rho_1\), \(\rho_{liquid}\) | density in front of an orifice, density of the liquid | kg/m³ | `n2o_rho_liquid` |
| <a id="sym-gain"></a>\(A_o\), \(B_f\) | chug gain of the oxidiser side and of the fuel side | none | |
| \(C_d A\) | effective flow area of an orifice or injector | m² | `cda_fuel`, `cda_ox` |
| \(R_a\) | average surface roughness | m | `ra` |
| \(x\) | distance from the throat, positive towards the exit | m | `x` |

Design files use SI units. A result name that ends in a unit, such as `d_t_mm`, is in that unit. The app shows bar and millimetres by default, and **Tools** changes that. Pressures are absolute in the app and in files unless marked bar(g).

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
| TIC | truncated ideal contour, a bell shape |
