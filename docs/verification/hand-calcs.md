---
facts:
  Compares: Results of the software with one to a few lines of textbook formula
  Count: "72 results. 65 line up, 7 differ for a stated reason, 0 not explained"
  Command line: "`bsep handcalc my_engine.yaml --out hand.csv`"
  Code: "`bsep_sim/validation/handcalc.py`, tests in `tests/test_handcalc.py`"
---
# Hand calculations

Each result on this page has been worked out a second time with a formula that needs only a calculator. The hand value does not call the function it checks. Inputs that both share, such as the gas temperature and the geometry, come from the software and are listed under each table.

How close the two should be was written down before they were compared. That band is never widened afterwards.

| Result | Meaning |
|---|---|
| lines up | hand value over software value is inside the band |
| explained difference | outside the band, for a reason that is given |
| does not line up | outside the band, and the reason is not known |

The engine is the demo engine and the vehicle is the example rocket. The transient section leaves out the silica layer and radiation, and has 1 mm of closeout over the channels. To check your own design, run the command in the table above on its file.

## Does not line up

None.

## Performance

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Characteristic velocity c\* (ideal) | c\* = sqrt(R Tc) / Gamma(gamma), Gamma = sqrt(g) (2/(g+1))^((g+1)/(2(g-1))) | 1499 m/s | 1498 m/s | 1.001 | lines up |
| Propellant mass flow | mdot = Pc At / (eta_c\* c\*)  with c\* from the line above | 1.436 kg/s | 1.437 kg/s | 0.999 | lines up |
| Sea-level thrust coefficient (isentropic) | Cf = sqrt(2g^2/(g-1) (2/(g+1))^((g+1)/(g-1)) [1-(pe/pc)^((g-1)/g)]) + (pe-pa)/pc eps,  pe/pc from M_e | 1.498 | 1.499 | 1.000 | lines up |
| Thrust | F = Cf Pc At  (hand Cf, eta_c\* enters only through mdot) | 2999 N | 3000 N | 1.000 | lines up |
| Sea-level specific impulse | Isp = eta_c\* c\* Cf / g0 | 213 s | 212.9 s | 1.000 | lines up |
| Nozzle exit pressure | pe = Pc (1 + (g-1)/2 M_e^2)^(-g/(g-1)),  M_e from the area ratio | 8.738e+04 Pa | 9.149e+04 Pa | 0.955 | lines up |
| Nozzle exit Mach number | A/A\* = (1/M) [2/(g+1) (1 + (g-1)/2 M^2)]^((g+1)/(2(g-1))), solved for M | 3.037 | 3.071 | 0.989 | lines up |

<details><summary>Inputs and expected closeness</summary>

- Characteristic velocity c\* (ideal). Within 3 %: a perfect gas with the chamber gamma ignores the change of composition and gamma between the chamber and the throat that CEA's equilibrium throat state includes. Band for hand/sim: 0.97 to 1.03. Inputs: gamma (CEA chamber) = 1.2566, R = 8314.46 / MW = 484.28 J/(kg K), Tc (CEA, ideal) = 2018.1 K.
- Propellant mass flow. Within 3 %: the sim sizes the throat from thrust, so this checks the throat size and c\* together. The error is the c\* error above. Band for hand/sim: 0.97 to 1.03. Inputs: Pc = 40 bar, throat radius (sizing result) = 12.622 mm, eta_c\* (input) = 0.93, c\* (hand, above) = 1499.5 m/s.
- Sea-level thrust coefficient (isentropic). Within 3 %: constant-gamma isentropic Cf against CEA's shifting expansion (a few percent is the textbook scatter between frozen/constant-gamma and equilibrium). Band for hand/sim: 0.97 to 1.03. Inputs: gamma = 1.2566, area ratio = 6, M_e from A/A\* = 3.0369, pe/pc = 0.021844, pa/pc = 0.025331.
- Thrust. Within 3 %: same Cf error as above. Band for hand/sim: 0.97 to 1.03. Inputs: Cf (hand) = 1.4981, Pc = 40 bar, At = 500.5 mm2.
- Sea-level specific impulse. Within 4 %: c\* and Cf errors, which partly cancel. Band for hand/sim: 0.96 to 1.04. Inputs: eta_c\* = 0.93, c\* (hand) = 1499.5 m/s, Cf (hand) = 1.4981.
- Nozzle exit pressure. Within 6 %: expansion at the chamber gamma against CEA's p_c/p_e. The exponent of the pressure ratio is sensitive to gamma (6 % in pe for 0.02 in gamma at this area ratio). Band for hand/sim: 0.94 to 1.06. Inputs: gamma = 1.2566, area ratio = 6, M_e = 3.0369, Pc = 40 bar.
- Nozzle exit Mach number. Within 2 %: same gamma sensitivity, weaker than pressure. Band for hand/sim: 0.98 to 1.02. Inputs: gamma = 1.2566, area ratio = 6.

</details>

## Geometry

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Chamber radius from the stated contraction ratio | r_c = r_t sqrt(contraction ratio) | 30.92 mm | 30.92 mm | 1.000 | lines up |
| Exit radius | r_e = r_t sqrt(eps) | 30.92 mm | 30.92 mm | 1.000 | lines up |
| Injector face to throat length from L\* | V_c = L\* At,  V_c = pi r_c^2 L_cyl + frustum(r_c -> r_t, 30 deg half angle),  length = L_cyl + L_conv | 0.1957 m | 0.2007 m | 0.975 | lines up |
| Chamber gas volume | V_c = L\* At | 550.5 cm3 | 550.5 cm3 | 1.000 | lines up |
| Printed height | height = sum of the contour segment lengths + 10 mm depowdering base + 8 mm injector flange + 0.3 mm stock | 278.2 mm | 278.2 mm | 1.000 | lines up |

<details><summary>Inputs and expected closeness</summary>

- Chamber radius from the stated contraction ratio. Exact to 0.5 %: pure geometry. Band for hand/sim: 0.995 to 1.005. Inputs: throat radius = 12.622 mm, contraction ratio = 6.
- Exit radius. Exact to 0.5 %: pure geometry. Band for hand/sim: 0.995 to 1.005. Inputs: throat radius = 12.622 mm, area ratio = 6.
- Injector face to throat length from L\*. Within 10 %: a straight cone for the convergent section ignores the throat and chamber-junction arcs (radii 4.0 r_t and 1.0 r_t), which change the volume by a few percent. Band for hand/sim: 0.9 to 1.1. Inputs: L\* = 1.1 m, At = 500.5 mm2, r_c = 30.917 mm, convergent half angle = 35 deg.
- Chamber gas volume. Within 1 %: the sim builds the cylinder length from L\*, so this checks that the built contour returns the L\* it was asked for. Band for hand/sim: 0.99 to 1.01. Inputs: L\* = 1.1 m, At = 500.5 mm2.
- Printed height. Exact to 0.5 %: the segments tile the contour from the injector face to the exit, so this checks the sum against the end points. The 18.3 mm allowance is the 10 mm depowdering base, 8 mm injector flange and 0.3 mm stock. Band for hand/sim: 0.995 to 1.005. Inputs: segments = 6, base + flange + stock = 18.3 mm.

</details>

## Nozzle

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Flow-separation pressure | Summerfield: p_sep = 0.4 p_a | 4.053e+04 Pa | 3.329e+04 Pa | 1.218 | lines up |
| Exit pressure over separation pressure (attached if above 1) | pe / (0.4 p_a), pe from the area ratio (hand) | 2.156 | 2.749 | 0.784 | lines up |
| Throat discharge coefficient | Cd = 1 - (g+1) / (96 (1+R)^2),  R = throat curvature radius / r_t (Kliegel-Levine toroidal series, leading term) | 0.9962 | 0.9945 | 1.002 | lines up |

<details><summary>Inputs and expected closeness</summary>

- Flow-separation pressure. Within 25 %: the criteria differ by this much between sources (Summerfield is a single number from cones, the sim uses Schmucker (1.88 M - 1)^-0.64, held-out scatter 23-26 %). Band for hand/sim: 0.75 to 1.25. Inputs: ambient pressure = 101.33 kPa.
- Exit pressure over separation pressure (attached if above 1). Same sign of the verdict and within 25 %: both say attached when above 1. Band for hand/sim: 0.75 to 1.25. Inputs: pe (hand) = 87.376 kPa, ambient pressure = 101.33 kPa.
- Throat discharge coefficient. Within 0.3 % for R of 1.5 or more: the leading term of the toroidal series against the sim's three-term series. The neglected terms are 0.2 % at R = 1.5, 0.4 % at R = 1 and 0.6 % at R = 0.7. Band for hand/sim: 0.997 to 1.003. Inputs: gamma = 1.2566, R = r1/r_t = 1.5.

</details>

## Stability

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| First tangential mode (1T) | f = 1.8412 c / (pi D) | 1.05e+04 Hz | 1.05e+04 Hz | 1.000 | lines up |
| First longitudinal mode (1L) | f = c / (2 L) | 2761 Hz | 2761 Hz | 1.000 | lines up |
| Chug gain sum /A_o/ + /B_f/ (unconditional stability needs < 1) | with injector flow exponents 1/2 and the c\* slope terms cancelling: A_o + B_f = (1/2)[R/(R+1)/x_o + 1/(R+1)/x_f] (Wenzel-Szuch) | 2.5 | 2.574 | 0.971 | lines up |

<details><summary>Inputs and expected closeness</summary>

- First tangential mode (1T). Within 0.5 %: rigid-wall cylinder. The 1.8412 root of J1' is tabulated. Band for hand/sim: 0.995 to 1.005. Inputs: gamma = 1.2566, MW = 17.169 g/mol, Tc (ideal) = 2018.1 K, chamber diameter = 61.835 mm, injector-to-throat length = 200.72 mm, c = sqrt(g R Tc) = 1108.2 m/s.
- First longitudinal mode (1L). Within 0.5 %: closed-closed tube of the stated length. Band for hand/sim: 0.995 to 1.005. Inputs: gamma = 1.2566, MW = 17.169 g/mol, Tc (ideal) = 2018.1 K, chamber diameter = 61.835 mm, injector-to-throat length = 200.72 mm, c = sqrt(g R Tc) = 1108.2 m/s.
- Chug gain sum /A_o/ + /B_f/ (unconditional stability needs < 1). Within 5 %: the c\* slope terms cancel exactly only in the sum of signed gains. Equal when both gains are positive. Band for hand/sim: 0.95 to 1.05. Inputs: dP_inj/Pc, ox = 0.2, dP_inj/Pc, fuel = 0.2, O/F = 1.

</details>

## Hot gas side

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Gas-side heat flux at the throat station (x = 0.2 mm) | h = [0.026/D^0.2 (mu^0.2 cp/Pr^0.6)0 (pc g/c\*)^0.8 (D/rc)^0.1] (A\*/A)^0.9 sigma x ratio,  q = h (T0 - Ts), Ts from h (T0 - Ts) = (Ts - Twg) t/k + q_rad | 7.663 MW/m2 | 7.663 MW/m2 | 1.000 | lines up |
| Gas-side heat flux at the barrel station (x = -117.7 mm) | h = [0.026/D^0.2 (mu^0.2 cp/Pr^0.6)0 (pc g/c\*)^0.8 (D/rc)^0.1] (A\*/A)^0.9 sigma x ratio,  q = h (T0 - Ts), Ts from h (T0 - Ts) = (Ts - Twg) t/k + q_rad | 3.263 MW/m2 | 3.263 MW/m2 | 1.000 | lines up |

<details><summary>Inputs and expected closeness</summary>

- Gas-side heat flux at the throat station (x = 0.2 mm). Within 3 %: the same equation implemented separately. Differences can only come from an implementation or input mismatch. Band for hand/sim: 0.97 to 1.03. Inputs: D (throat diameter) = 25.244 mm, r_c (throat curvature, 1.5 r_t) = 18.933 mm, mu0, cp0, Pr0 (CEA frozen chamber) = 6.749e-05 Pa s, 2323.7 J/(kg K), 0.5497, pc g / c\* = Pc/(eta c\*) = 2870.6 kg/(m2 s), local A/A\* = 1.0003, local Mach = 1.019, T0 = Tc eta_c\*^2 = 1745.5 K, wall T (sim station) = 979.88 K, C (Bartz constant x gas-side scale) = 0.026, deposit t/k = 0.40323 1e-4 m2 K/W, radiation q (Kirchberger) = 0.050124 MW/m2.
- Gas-side heat flux at the barrel station (x = -117.7 mm). Within 3 %: the same equation implemented separately. Differences can only come from an implementation or input mismatch. Band for hand/sim: 0.97 to 1.03. Inputs: D (throat diameter) = 25.244 mm, r_c (throat curvature, 1.5 r_t) = 18.933 mm, mu0, cp0, Pr0 (CEA frozen chamber) = 6.749e-05 Pa s, 2323.7 J/(kg K), 0.5497, pc g / c\* = Pc/(eta c\*) = 2870.6 kg/(m2 s), local A/A\* = 6, local Mach = 0.098562, T0 = Tc eta_c\*^2 = 1745.5 K, wall T (sim station) = 793.35 K, C (Bartz constant x gas-side scale) = 0.026, deposit t/k = 0.40323 1e-4 m2 K/W, radiation q (Kirchberger) = 0.12133 MW/m2.

</details>

## Cooling

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Total heat into the coolant (4 zones) | Q = sum over cylinder, cone, throat arcs, divergent of q(mid zone) x wetted area (frustum 2 pi r_mean slant) | 160.4 kW | 163.2 kW | 0.983 | lines up |
| Coolant temperature rise | dT = Q / (mdot cp),  cp at the mean of inlet and outlet temperature | 74.57 K | 75.19 K | 0.992 | lines up |
| Dittus-Boelter coolant h at the throat station (x = 0.2 mm) | Nu = 0.023 Re^0.8 Pr^0.4,  h = Nu k / Dh,  Re = (mdot/n)/(A) Dh/mu | 2.089e+04 W/(m2 K) | 2.089e+04 W/(m2 K) | 1.000 | lines up |
| Hot-wall temperature from three series resistances, throat station (x = 0.2 mm) | q = (T0 - Tb) / (1/hg + t/k + 1/(hc (w + 2 eta h)/p_g)),  Bartz hg(Twg), plane wall, fin eta = tanh(mL)/mL. Gas side with deposit and radiation as above, solved for Twg by bisection | 980.6 K | 979.9 K | 1.001 | lines up |
| Coolant-side wall temperature from three series resistances, throat station (x = 0.2 mm) | q = (T0 - Tb) / (1/hg + t/k + 1/(hc (w + 2 eta h)/p_g)),  Bartz hg(Twg), plane wall, fin eta = tanh(mL)/mL. Gas side with deposit and radiation as above, solved for Twg by bisection | 672.1 K | 681.5 K | 0.986 | lines up |
| Hot-wall heat flux from three series resistances, throat station (x = 0.2 mm) | q = (T0 - Tb) / (1/hg + t/k + 1/(hc (w + 2 eta h)/p_g)),  Bartz hg(Twg), plane wall, fin eta = tanh(mL)/mL. Gas side with deposit and radiation as above, solved for Twg by bisection | 7.656 MW/m2 | 7.663 MW/m2 | 0.999 | lines up |
| Dittus-Boelter coolant h at the hottest station (x = -2.0 mm) | Nu = 0.023 Re^0.8 Pr^0.4,  h = Nu k / Dh,  Re = (mdot/n)/(A) Dh/mu | 2.099e+04 W/(m2 K) | 2.099e+04 W/(m2 K) | 1.000 | lines up |
| Hot-wall temperature from three series resistances, hottest station (x = -2.0 mm) | q = (T0 - Tb) / (1/hg + t/k + 1/(hc (w + 2 eta h)/p_g)),  Bartz hg(Twg), plane wall, fin eta = tanh(mL)/mL. Gas side with deposit and radiation as above, solved for Twg by bisection | 981.3 K | 980.6 K | 1.001 | lines up |
| Coolant-side wall temperature from three series resistances, hottest station (x = -2.0 mm) | q = (T0 - Tb) / (1/hg + t/k + 1/(hc (w + 2 eta h)/p_g)),  Bartz hg(Twg), plane wall, fin eta = tanh(mL)/mL. Gas side with deposit and radiation as above, solved for Twg by bisection | 673 K | 682.3 K | 0.986 | lines up |
| Hot-wall heat flux from three series resistances, hottest station (x = -2.0 mm) | q = (T0 - Tb) / (1/hg + t/k + 1/(hc (w + 2 eta h)/p_g)),  Bartz hg(Twg), plane wall, fin eta = tanh(mL)/mL. Gas side with deposit and radiation as above, solved for Twg by bisection | 7.655 MW/m2 | 7.662 MW/m2 | 0.999 | lines up |
| Jacket pressure drop (4 segments) | dp = sum [ L (g_a + 4 g_mid + g_b)/6 + G (u_out - u_in) ],  g = f G^2/(2 rho Dh),  L = arc length / cos(helix), f from Haaland (rough: von Karman limit) | 9.91 bar | 10.24 bar | 0.968 | lines up |

<details><summary>Inputs and expected closeness</summary>

- Total heat into the coolant (4 zones). Within 25 %: four midpoint zones on a profile that peaks at the throat well above the barrel level cannot do better. Band for hand/sim: 0.75 to 1.25. Inputs: zone 1 q, area = 3.26 MW/m2, 320 cm2, zone 2 q, area = 4.08 MW/m2, 43.2 cm2, zone 3 q, area = 7.6 MW/m2, 14.1 cm2, zone 4 q, area = 3.44 MW/m2, 80.6 cm2.
- Coolant temperature rise. Within 15 %: cp of IPA changes strongly up to the near-critical outlet, so one cp at the mean temperature is only a rough average. Band for hand/sim: 0.85 to 1.15. Inputs: Q (sim total) = 163.24 kW, mdot = 0.71838 kg/s, cp at mean T and p = 3047.4 J/(kg K), inlet T = 293.15 K.
- Dittus-Boelter coolant h at the throat station (x = 0.2 mm). Within 5 %: same correlation. Differences come from the hydraulic diameter and area (fillets and gable) and the property state. Band for hand/sim: 0.95 to 1.05. Inputs: Dh = 1.2996 mm, channel section = 1.21 x 1.4 mm, helix 30 deg, bulk T, p (sim station) = 310.6 K, 53.4 bar, rho, mu, k, cp (IPA at that T, p) = 776, 0.00149, 0.1338, 2775, Re, Pr = 15380, 30.89.
- Hot-wall temperature from three series resistances, throat station (x = 0.2 mm). Within 4 %: same equations in plane-wall form. The sim uses the cylindrical wall (about 5 % smaller wall drop), the same fin model and the same Dittus-Boelter h. Band for hand/sim: 0.96 to 1.04. Inputs: T0 = 1745.5 K, bulk T = 310.58 K, hg (Bartz at Twg) = 17946 W/(m2 K), t, k (liner at mean T) = 0.80 mm, 19.9 W/(m K), hc (Dittus-Boelter, above) = 20891 W/(m2 K), fin eta = 0.603.
- Coolant-side wall temperature from three series resistances, throat station (x = 0.2 mm). Within 7 %: same equations in plane-wall form. The sim uses the cylindrical wall (about 5 % smaller wall drop), the same fin model and the same Dittus-Boelter h. Band for hand/sim: 0.93 to 1.07. Inputs: T0 = 1745.5 K, bulk T = 310.58 K, hg (Bartz at Twg) = 17946 W/(m2 K), t, k (liner at mean T) = 0.80 mm, 19.9 W/(m K), hc (Dittus-Boelter, above) = 20891 W/(m2 K), fin eta = 0.603.
- Hot-wall heat flux from three series resistances, throat station (x = 0.2 mm). Within 8 %: same equations in plane-wall form. The sim uses the cylindrical wall (about 5 % smaller wall drop), the same fin model and the same Dittus-Boelter h. Band for hand/sim: 0.92 to 1.08. Inputs: T0 = 1745.5 K, bulk T = 310.58 K, hg (Bartz at Twg) = 17946 W/(m2 K), t, k (liner at mean T) = 0.80 mm, 19.9 W/(m K), hc (Dittus-Boelter, above) = 20891 W/(m2 K), fin eta = 0.603.
- Dittus-Boelter coolant h at the hottest station (x = -2.0 mm). Within 5 %: same correlation. Differences come from the hydraulic diameter and area (fillets and gable) and the property state. Band for hand/sim: 0.95 to 1.05. Inputs: Dh = 1.3027 mm, channel section = 1.22 x 1.4 mm, helix 30 deg, bulk T, p (sim station) = 311.3 K, 53.0 bar, rho, mu, k, cp (IPA at that T, p) = 775, 0.00146, 0.1337, 2784, Re, Pr = 15654, 30.41.
- Hot-wall temperature from three series resistances, hottest station (x = -2.0 mm). Within 4 %: same equations in plane-wall form. The sim uses the cylindrical wall (about 5 % smaller wall drop), the same fin model and the same Dittus-Boelter h. Band for hand/sim: 0.96 to 1.04. Inputs: T0 = 1745.5 K, bulk T = 311.26 K, hg (Bartz at Twg) = 17907 W/(m2 K), t, k (liner at mean T) = 0.80 mm, 19.9 W/(m K), hc (Dittus-Boelter, above) = 20986 W/(m2 K), fin eta = 0.604.
- Coolant-side wall temperature from three series resistances, hottest station (x = -2.0 mm). Within 7 %: same equations in plane-wall form. The sim uses the cylindrical wall (about 5 % smaller wall drop), the same fin model and the same Dittus-Boelter h. Band for hand/sim: 0.93 to 1.07. Inputs: T0 = 1745.5 K, bulk T = 311.26 K, hg (Bartz at Twg) = 17907 W/(m2 K), t, k (liner at mean T) = 0.80 mm, 19.9 W/(m K), hc (Dittus-Boelter, above) = 20986 W/(m2 K), fin eta = 0.604.
- Hot-wall heat flux from three series resistances, hottest station (x = -2.0 mm). Within 8 %: same equations in plane-wall form. The sim uses the cylindrical wall (about 5 % smaller wall drop), the same fin model and the same Dittus-Boelter h. Band for hand/sim: 0.92 to 1.08. Inputs: T0 = 1745.5 K, bulk T = 311.26 K, hg (Bartz at Twg) = 17907 W/(m2 K), t, k (liner at mean T) = 0.80 mm, 19.9 W/(m K), hc (Dittus-Boelter, above) = 20986 W/(m2 K), fin eta = 0.604.
- Jacket pressure drop (4 segments). Within 15 %: Simpson's rule on 4 segments, explicit friction law against Colebrook, straight chords for the arc length. Band for hand/sim: 0.85 to 1.15. Inputs: segments (x_a -> x_b mm: path L mm, mid-segment Dh mm, Re, f) = 59->0: 72, 1.74, 8666, 0.0736, then 0->-36: 47, 1.56, 15453, 0.0814, then -36->-118: 95, 1.86, 20759, 0.0709, then -118->-201: 95, 1.86, 34528, 0.0704, helix angle = 30 deg, roughness = Ra 10.0 um -> ks = 18 Ra - 0.05 Dh, friction / acceleration parts = 9.656 / 0.255 bar.

</details>

## Structures

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Thermal-gradient stress, hottest station (x = -2.0 mm) | sigma = E alpha dT / (2 (1 - nu)),  dT = q t / k | 522.3 MPa | 506.5 MPa | 1.031 | lines up |
| Channel-span pressure bending (clamped strip), hottest station (x = -2.0 mm) | sigma = 6 M / t^2,  M = dp l^2 / 12 at the rib root  ->  dp l^2 / (2 t^2) | 3.184 MPa | 3.184 MPa | 1.000 | lines up |
| Hoop stress (thin tube form), hottest station (x = -2.0 mm) | sigma = dp r / t | 43.89 MPa | 43.89 MPa | 1.000 | lines up |
| Closeout-restraint membrane stress in the liner, hottest station (x = -2.0 mm) | liner, ribs and closeout share one mean strain: e0 = sum A e / sum A,  sigma = E/(1-nu) (e0 - e_liner) | -1165 MPa | -1165 MPa | 1.000 | lines up |

<details><summary>Inputs and expected closeness</summary>

- Thermal-gradient stress, hottest station (x = -2.0 mm). Within 10 %: the sim uses dT = Twg - Twc from the cylindrical wall march. The hand dT uses a plane wall. Band for hand/sim: 0.9 to 1.1. Inputs: E, nu, alpha (sim's table values at the mean wall T) = 169.5 GPa, 0.273, 14.57 1/MK, q = 7.6625 MW/m2, t = 0.8 mm, k at mean wall T = 19.933 W/(m K), dT = q t/k = 307.53 K.
- Channel-span pressure bending (clamped strip), hottest station (x = -2.0 mm). Within 3 %: same clamped-beam result. Only the gas static pressure differs. Band for hand/sim: 0.97 to 1.03. Inputs: dp = coolant p - isentropic gas static p = 27.589 bar, span l (channel width, normal) = 1.2154 mm, t = 0.8 mm.
- Hoop stress (thin tube form), hottest station (x = -2.0 mm). Within 3 %: thin-cylinder formula. Band for hand/sim: 0.97 to 1.03. Inputs: dp = 27.589 bar, r (hot-wall radius) = 12.726 mm, t = 0.8 mm.
- Closeout-restraint membrane stress in the liner, hottest station (x = -2.0 mm). Within 5 %: same compatibility argument. This is the term that was left out of the plain gradient formula. Band for hand/sim: 0.95 to 1.05. Inputs: areas liner / rib / closeout = 2.45 / 2.60 / 4.60 mm2, mean thermal strain liner / rib / closeout (expansion table, from T_start) = 0.007846 / 0.00276 / 0.0002318.

</details>

## Feed

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Fuel feed pressure required at the engine interface | p = Pc (1 + dP_inj/Pc) + orifice + jacket dp (hand, Cooling above) + fittings, manifolds and turns + line losses | 59.41 bar | 59.75 bar | 0.994 | lines up |
| Fuel delivery margin | margin = delivery - required | 12.59 bar | 12.25 bar | 1.027 | lines up |
| Oxidiser feed pressure required | p = Pc (1 + dP_inj/Pc) + orifice + fittings and manifold + lines | 48 bar | 48 bar | 1.000 | lines up |

<details><summary>Inputs and expected closeness</summary>

- Fuel feed pressure required at the engine interface. Within 2 %: a sum, with the jacket drop (8 to 13 % of the total) known to 15 %, so the sum is known to about 2 %. Band for hand/sim: 0.98 to 1.02. Inputs: Pc = 40 bar, dP_inj/Pc = 0.2, jacket dp (hand) = 9.9105 bar, fittings, manifolds and turns = none entered, lines = 1.5 bar.
- Fuel delivery margin. Within 30 %: a difference of two numbers 10x larger. The jacket drop error maps straight into it. Band for hand/sim: 0.7 to 1.3. Inputs: delivery = 72 bar, required (hand) = 59.41 bar.
- Oxidiser feed pressure required. Within 1 %: arithmetic. Band for hand/sim: 0.99 to 1.01. Inputs: Pc = 40 bar, dP_inj/Pc = 0.2, fittings and manifold = none entered.

</details>

## Injector

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| LOx swirl element discharge coefficient (inviscid) | A = R_in R_n / (n r_in^2),  solve A^2 phi^3 = 2 (1 - phi)^2,  Cd = phi sqrt(phi / (2 - phi))  (Abramovich) | 0.1945 | 0.1945 | 1.000 | lines up |
| LOx element mass flow at the design pressure drop | mdot = Cd pi R_n^2 sqrt(2 rho dP) | 119.7 g/s | 119.7 g/s | 1.000 | lines up |
| LOx element pressure drop from CdA (re-sized, as designed) | dP = (mdot / CdA)^2 / (2 rho) | 8 bar | 8 bar | 1.000 | lines up |
| fuel element pressure drop from CdA (re-sized, as designed) | dP = (mdot / CdA)^2 / (2 rho) | 8 bar | 8 bar | 1.000 | lines up |

<details><summary>Inputs and expected closeness</summary>

- LOx swirl element discharge coefficient (inviscid). Within 0.5 %: the theory is closed-form. Only the root solve is shared. Band for hand/sim: 0.995 to 1.005. Inputs: R_n, R_in, r_in, n = 2.136, 2.136, 0.810 mm, 2, A = 3.48, phi = 0.39322.
- LOx element mass flow at the design pressure drop. Within 1 %: the element was sized to pass exactly this flow with the inviscid theory. Band for hand/sim: 0.99 to 1.01. Inputs: Cd (hand, above) = 0.19453, R_n = 2.1365 mm, rho (O2 at 90.2 K, Pc + dP) = 1151.4 kg/m3, dP = 8 bar.
- LOx element pressure drop from CdA (re-sized, as designed). Within 3 %: Cd of a swirler depends weakly on dP (through Re), and the CdA is evaluated at the design dP, which differs from the dP that passes the flow. Band for hand/sim: 0.97 to 1.03. Inputs: CdA (friction model at the design dP) = 2.7895 mm2, mdot per element = 119.73 g/s, rho = 1151.4 kg/m3.
- fuel element pressure drop from CdA (re-sized, as designed). Within 3 %: Cd of a swirler depends weakly on dP (through Re), and the CdA is evaluated at the design dP, which differs from the dP that passes the flow. Band for hand/sim: 0.97 to 1.03. Inputs: CdA (friction model at the design dP) = 3.5333 mm2, mdot per element = 119.73 g/s, rho = 717.66 kg/m3.

</details>

## Survival

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Closeout hoop stress at proof pressure, x = 59.2 mm | Lame thick cylinder, inner surface: p (ro^2 + ri^2)/(ro^2 - ri^2) | 248.3 MPa | 248.2 MPa | 1.000 | lines up |
| Unsupported-liner buckling pressure, multi-lobe mode (cold) | NASA SP-8007 eq (16): 0.855 E sqrt(gamma) / ((1 - nu^2)^0.75 (r/t)^2.5 (L/r)), gamma 0.75 | 20.3 bar | 20.9 bar | 0.971 | lines up |
| Liner-on-ties buckling pressure (cold) | ring on a radial foundation, n treated as continuous: q = 2 gamma sqrt(k E I) / R | 734.1 bar | 734.8 bar | 0.999 | lines up |
| Throat free thermal strain (hot face at T_wg) | eps = alpha_mean (T - 25 C), alpha_mean = 17.2e-6 /K printed for 25-900 C | 0.01214 | 0.01117 | 1.086 | explained difference |
| Heating of closed-in IPA that reaches MEOP (rigid jacket, coldest station) | dT = (p_MEOP - p0) / (beta / kappa_T), beta/kappa from the density derivatives at (T0, p0) | 1.489 K | 1.49 K | 0.999 | lines up |
| Rupture time at 900 C, 75 MPa (printed test) | Chen, Dong, Yao 2021: wrought IN718 ruptured at 8.3 h | 2.988e+04 s | 2.988e+04 s | 1.000 | lines up |

Reasons for the differences:

- Throat free thermal strain (hot face at T_wg): T_wg below 1173 K: the mean CTE from 25 C to T_wg is lower than the 25-900 C mean the hand value uses (CTE rises with temperature)

<details><summary>Inputs and expected closeness</summary>

- Closeout hoop stress at proof pressure, x = 59.2 mm. Within 2 %: for t/r = 1/27 the Lame inner-surface stress and the thin-wall stress at the mean radius differ by about 0.2 %. Band for hand/sim: 0.99 to 1.02. Inputs: proof pressure = 108 bar(g), ri = 33.717 mm, ro = 35.217 mm.
- Unsupported-liner buckling pressure, multi-lobe mode (cold). Within 3 %: eq (16) is the stated straight-line form of the eq (14) minimum for gamma Z > 100. Band for hand/sim: 0.97 to 1.03. Inputs: E, nu (cold) = 199.9 GPa, 0.294, r, t, L = 30.9, 0.80, 260 mm.
- Liner-on-ties buckling pressure (cold). Within 5 %: the integer wave number cannot sit exactly at the continuous minimum, which can only raise the code's value. Band for hand/sim: 0.95 to 1.001. Inputs: k (rib ties in series with closeout hoop) = 251.57 GPa/m, E I = 9.3383 N m, R = 31.317 mm.
- Throat free thermal strain (hot face at T_wg). Within 5 %: the code uses the table's mean CTE at T_wg (extrapolated above 1173 K) from the start temperature. The hand value is one printed constant. Band for hand/sim: 0.95 to 1.05. Inputs: T_wg at the throat = 1003.7 K, alpha_mean 25-900 C (Haynes H-3055D p.3) = 17.2e-6 /K.
- Heating of closed-in IPA that reaches MEOP (rigid jacket, coldest station). Within 3 %: a step of 1.8 K is close to linear in p. The identity uses the same equation of state through different derivatives. Band for hand/sim: 0.97 to 1.03. Inputs: T0, p0 = 293.2 K, 58.2 bar abs, beta/kappa_T = 9.9143 bar/K, target = 73.013 bar abs.
- Rupture time at 900 C, 75 MPa (printed test). Equal to 0.1 %: the anchor is that printed test. Band for hand/sim: 0.999 to 1.001. Inputs: T = 1173.15 K, stress = 75 MPa.

</details>

## Transient

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Time for the throat hot wall to reach 95 % of steady | lumped wall: tau = rho c t / (hg + hc_eff),  linear drive ramp T_r then first-order lag: y(T_r) = 1 - (tau/T_r)(1 - e^(-T_r/tau)), then t95 = T_r + tau ln((1-y)/0.05) | 0.458 s | 0.2 s | 2.290 | explained difference |
| Coolant residence time in the jacket | t = rho A L / mdot_channel,  mean rho (mean bulk T), mean A, path L = arc / cos(helix) | 0.02504 s | 0.02477 s | 1.011 | lines up |
| Steady closeout-to-liner temperature mismatch at the throat | dT = mean liner T - closeout T, closeout taken at the local coolant bulk T | 647.9 K | 656.8 K | 0.986 | lines up |
| Rise of the coolant left in the jacket after the flow has stopped, one station | heat given up by the liner and half the rib, less what the closeout and the other half take, over rho c A of the coolant | 55.44 K | 56.17 K | 0.987 | lines up |

Reasons for the differences:

- Time for the throat hot wall to reach 95 % of steady: Bi is of order 1, so a lumped wall is only a rough guide to the diffusion-limited response. The wall also rises 6 K past its steady value in the start, so it gets to 95 % of it sooner

<details><summary>Inputs and expected closeness</summary>

- Time for the throat hot wall to reach 95 % of steady. Within 50 %: a single lag for a wall with Bi of order 1 and a coolant side that also warms. The 95 % time is set mostly by the Pc ramp. Band for hand/sim: 0.67 to 1.5. Inputs: rho (IN718) = 8170 kg/m3, c at mean wall T = 586.91 J/(kg K), t = 0.8 mm, hg = 17179 W/(m2 K), hc_eff (fin and perimeter, per hot-wall area) = 22257 W/(m2 K), tau (lumped) = 97.273 ms, Biot number = 1.43, diffusion time t^2/alpha = 139.43 ms, Pc ramp: 0.1 -> 0.95 Pc_nom (from the run) = 0.050 -> 0.250 s.
- Coolant residence time in the jacket. Within 10 %: the sim integrates ds/u station by station. The hand value uses one mean density and area. Band for hand/sim: 0.9 to 1.1. Inputs: path length = 309.44 mm, mean section area = 3.2253 mm2, rho at mean bulk T and p = 750.9 kg/m3, mdot per channel = 29.932 g/s.
- Steady closeout-to-liner temperature mismatch at the throat. Within 10 %: the closeout node sits above the bulk temperature because the rib heats it. Band for hand/sim: 0.9 to 1.1. Inputs: mean liner T (hand series resistance) = 961.27 K, bulk T (sim) = 313.39 K.
- Rise of the coolant left in the jacket after the flow has stopped, one station. Within 10 %: the hand value uses one mean heat capacity for each part. Band for hand/sim: 0.9 to 1.1. Inputs: station x = 52.357 mm, from, to = 5.20 s, 6.15 s, liner, half rib, closeout and half rib = 6.3, 5.78, 18.8 mm2, coolant section = 4.5698 mm2, liner mean T, before and after = 820, 808 K, closeout T, before and after = 295, 295 K, heat from the liner, from the rib, into the closeout = 325, 278, 28 J/m, coolant rho, c at the mean T = 756 kg/m3, 3006 J/(kg K).

</details>

## Flow field (2-D Euler)

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Mass flow | mdot = p0 At sqrt(g/(R T0)) (2/(g+1))^((g+1)/(2(g-1))) | 1.438 kg/s | 1.43 kg/s | 1.006 | lines up |
| Throat discharge coefficient | Cd = 1 - (g+1)/(96 R^2),  R = throat curvature radius / r_t | 0.9895 | 0.9939 | 0.996 | explained difference |
| Vacuum thrust | F = Cf_vac p0 At,  Cf from the isentropic relation (Sutton 3-30) | 3264 N | 3232 N | 1.010 | lines up |
| Ambient thrust | F = (Cf_vac - pa/p0 eps) p0 At | 2963 N | 2928 N | 1.012 | lines up |
| Mean exit pressure | pe = p0 (1 + (g-1)/2 M_e^2)^(-g/(g-1)) | 8.607e+04 Pa | 8.91e+04 Pa | 0.966 | lines up |
| Mean exit Mach number | A/A\* = (1/M)[2/(g+1)(1+(g-1)/2 M^2)]^((g+1)/(2(g-1))) | 3.051 | 3.069 | 0.994 | lines up |

Reasons for the differences:

- Throat discharge coefficient: the leading term in R is too coarse at R = 1.5. The form in 1 + R of the Nozzle section is inside the band

<details><summary>Inputs and expected closeness</summary>

- Mass flow. Within 1 % of the 1-D value times Cd: choked ideal flow, the solver resolves the sonic-line curvature, which is the Cd effect (below 0.5 % at R = 4). Band for hand/sim: 0.99 to 1.01508. Inputs: gamma = 1.2633, R = 484.28 J/(kg K), T0 = 1745.5 K, p0 = 40 bar, p_amb = 101.33 kPa, throat radius = 12.622 mm, area ratio = 6.
- Throat discharge coefficient. Within 0.3 %: leading term of the Hall series. Band for hand/sim: 0.997 to 1.003. Inputs: gamma = 1.2633, R = 1.5, T0 = 1745.5 K, p0 = 40 bar, p_amb = 101.33 kPa, throat radius = 12.622 mm, area ratio = 6.
- Vacuum thrust. Within 2 %: a 2-D nozzle loses a little to flow divergence at the exit (cos-lambda effect, about 1 % for a 10 deg exit angle) and the hand has none. The Cd factor is in. Band for hand/sim: 0.98 to 1.03. Inputs: gamma = 1.2633, R = 484.28 J/(kg K), T0 = 1745.5 K, p0 = 40 bar, p_amb = 101.33 kPa, throat radius = 12.622 mm, area ratio = 6, M_e = 3.0514.
- Ambient thrust. Within 2 %: same as vacuum. Ambient pressure term is exact. Band for hand/sim: 0.98 to 1.03. Inputs: gamma = 1.2633, R = 484.28 J/(kg K), T0 = 1745.5 K, p0 = 40 bar, p_amb = 101.33 kPa, throat radius = 12.622 mm, area ratio = 6, M_e = 3.0514.
- Mean exit pressure. Within 5 %: the 2-D solution is non-uniform across the exit plane (wall pressure differs from axis). Band for hand/sim: 0.95 to 1.05. Inputs: gamma = 1.2633, R = 484.28 J/(kg K), T0 = 1745.5 K, p0 = 40 bar, p_amb = 101.33 kPa, throat radius = 12.622 mm, area ratio = 6, M_e = 3.0514.
- Mean exit Mach number. Within 3 %: 1-D against the 2-D plane average. Band for hand/sim: 0.97 to 1.03. Inputs: gamma = 1.2633, R = 484.28 J/(kg K), T0 = 1745.5 K, p0 = 40 bar, p_amb = 101.33 kPa, throat radius = 12.622 mm, area ratio = 6.

</details>

## Flight

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Burnout speed (ideal rocket equation less gravity loss) | dv = Isp g0 ln(m0/mf) - g sin(elev) t_burn,  Isp = F/(mdot g0) | 767 m/s | 614.6 m/s | 1.248 | explained difference |
| Apogee (drag-free upper bound) | h = h_bo + v_vert^2 / (2 g),  v_vert = dv sin(elev),  h_bo = (v_vert/2) t_burn | 3.282e+04 m | 9477 m | 3.463 | explained difference |
| Rail exit speed | v = sqrt(2 a L),  a = F/m0 - g sin(elev) | 31.05 m/s | 31.19 m/s | 0.995 | lines up |
| Dynamic pressure at burnout (sanity check of the max q) | q = rho v^2 / 2 at burnout (speed and altitude from the hand estimate, standard atmosphere density) | 265.9 kPa | 180.3 kPa | 1.475 | lines up |

Reasons for the differences:

- Burnout speed (ideal rocket equation less gravity loss): drag over the burn is not in the hand formula: with a drag coefficient of 0.3-0.6 (an assumption for a slender body, separate from the sim's value), mean q about half of the sim's max q, the loss is 103-207 m/s, giving 560-664 m/s against the sim's 615
- Apogee (drag-free upper bound): a bound need not be tight when drag is large: at burnout the drag deceleration is 3.1-6.3 g for Cd 0.3-0.6 (assumed), against 1 g gravity, so the coast climbs far less than a drag-free coast. For reference the drag-free coast from the sim's own burnout state would reach 21644 m

<details><summary>Inputs and expected closeness</summary>

- Burnout speed (ideal rocket equation less gravity loss). Within 15 % above the sim: drag and the thrust-vs-altitude gain are left out, so the hand value is somewhat high. Band for hand/sim: 0.95 to 1.15. Inputs: thrust = 4000 N, mdot = 1.55 kg/s, Isp (hand) = 263.15 s, lift-off mass = 44.4 kg, propellant = 12.4 kg, burn time = 8 s, elevation = 85 deg.
- Apogee (drag-free upper bound). Between 1 and 1.6 of the sim: a drag-free flight must go higher than a flight with drag. Drag removes 10-40 % for a slender vehicle. Band for hand/sim: 1 to 1.6. Inputs: burnout speed (hand) = 767.02 m/s, elevation = 85 deg.
- Rail exit speed. Within 5 %: constant acceleration over a short rail. Drag and friction are small at these speeds. Band for hand/sim: 0.95 to 1.05. Inputs: thrust = 4000 N, lift-off mass = 44.4 kg, rail length = 6 m.
- Dynamic pressure at burnout (sanity check of the max q). Within a factor 1.5: max q is at or just before burnout for a fast, short burn. The hand uses hand speed and altitude. Band for hand/sim: 0.67 to 1.5. Inputs: speed = 767.02 m/s, altitude (hand) = 3056.4 m, rho (standard atmosphere) = 0.90399 kg/m3.

</details>

## Manifold CFD

| Quantity | Formula | By hand | Software | Ratio | Result |
|---|---|---:|---:|---:|---|
| Stub exit total pressure (= dynamic head), coarse mesh | q = (1/2) rho u^2,  u = (mdot/9)/(rho A) | 3.795e+04 Pa | 3.82e+04 Pa | 0.993 | lines up |
| Stub inlet total to exit total (porous zone + wall friction), coarse mesh | dp = (1/2) rho f_DF L u^2 (30 mm) + f (L/Dh)(rho u^2/2) over the full 40 mm | 4.439 bar | 4.642 bar | 0.956 | explained difference |
| Stub loss with entry loss and velocity profile, coarse mesh | dp = alpha (1/2) rho f_DF L u^2 + f (L/Dh) q + 0.5 q,  alpha = exit total pressure / q | 4.656 bar | 4.642 bar | 1.003 | lines up |
| Port total to stub inlet total, coarse mesh | dp = q_port (1 + f L/D) + (1/3) (q_port / 4) | 0.4445 bar | 0.5227 bar | 0.850 | lines up |
| Total pressure from the port to the outlets, coarse mesh | ring loss + stub loss + exit head | 5.483 bar | 5.547 bar | 0.988 | lines up |
| Stub exit total pressure (= dynamic head), fine mesh | q = (1/2) rho u^2,  u = (mdot/9)/(rho A) | 3.795e+04 Pa | 3.91e+04 Pa | 0.971 | lines up |
| Stub inlet total to exit total (porous zone + wall friction), fine mesh | dp = (1/2) rho f_DF L u^2 (30 mm) + f (L/Dh)(rho u^2/2) over the full 40 mm | 4.439 bar | 4.721 bar | 0.940 | explained difference |
| Stub loss with entry loss and velocity profile, fine mesh | dp = alpha (1/2) rho f_DF L u^2 + f (L/Dh) q + 0.5 q,  alpha = exit total pressure / q | 4.755 bar | 4.721 bar | 1.007 | lines up |
| Port total to stub inlet total, fine mesh | dp = q_port (1 + f L/D) + (1/3) (q_port / 4) | 0.4445 bar | 0.5047 bar | 0.881 | lines up |
| Total pressure from the port to the outlets, fine mesh | ring loss + stub loss + exit head | 5.591 bar | 5.616 bar | 0.995 | lines up |

Reasons for the differences:

- Stub inlet total to exit total (porous zone + wall friction), coarse mesh: two terms are missing. The flow separates at the sharp stub entry and mixes out downstream of the inlet plane (K = 0.5, 0.19 bar), and the porous loss goes with u^3 averaged over the section (profile factor 1.007 from the exit head, 0.03 bar). With both: 4.656 bar, ratio 1.003
- Stub inlet total to exit total (porous zone + wall friction), fine mesh: two terms are missing. The flow separates at the sharp stub entry and mixes out downstream of the inlet plane (K = 0.5, 0.19 bar), and the porous loss goes with u^3 averaged over the section (profile factor 1.030 from the exit head, 0.13 bar). With both: 4.755 bar, ratio 1.007

<details><summary>Inputs and expected closeness</summary>

- Stub exit total pressure (= dynamic head), coarse mesh. Within 5 %: static outlets at 0, so the exit total pressure is the dynamic head of a uniform stub flow. Band for hand/sim: 0.95 to 1.05. Inputs: fluid = rho 792 kg/m3, mu 2e-3 Pa s, stub = 1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m, flow = 0.314 kg/s over 9 stubs, stub speed, head = 9.79 m/s, 37.9 kPa, stub friction factor = 0.033165.
- Stub inlet total to exit total (porous zone + wall friction), coarse mesh. Within 3 %: the porous coefficient was sized to 4.19 bar. Wall friction adds about 0.25 bar. Band for hand/sim: 0.97 to 1.03. Inputs: fluid = rho 792 kg/m3, mu 2e-3 Pa s, stub = 1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m, flow = 0.314 kg/s over 9 stubs, stub speed, head = 9.79 m/s, 37.9 kPa, stub friction factor = 0.033165, porous = 4.1872 bar, friction = 0.25171 bar.
- Stub loss with entry loss and velocity profile, coarse mesh. Within 3 %: every loss between the two planes is counted. alpha comes from the same CFD run (exit plane). Band for hand/sim: 0.97 to 1.03. Inputs: fluid = rho 792 kg/m3, mu 2e-3 Pa s, stub = 1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m, flow = 0.314 kg/s over 9 stubs, stub speed, head = 9.79 m/s, 37.9 kPa, stub friction factor = 0.033165, alpha = 1.0066, K entry = 0.5 (sharp-edged entrance).
- Port total to stub inlet total, coarse mesh. Within 20 %: the port jet head is taken as fully lost in the ring. Band for hand/sim: 0.8 to 1.2. Inputs: port speed, head = 9.68 m/s, 37.1 kPa, port = 6.4 mm square, 30 mm long, ring head = half the flow each way, falling linearly to zero, lost at the turn into each stub: mean 1/3 of q_port/4.
- Total pressure from the port to the outlets, coarse mesh. Within 5 %. Band for hand/sim: 0.95 to 1.05. Inputs: fluid = rho 792 kg/m3, mu 2e-3 Pa s, stub = 1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m, flow = 0.314 kg/s over 9 stubs, stub speed, head = 9.79 m/s, 37.9 kPa, stub friction factor = 0.033165.
- Stub exit total pressure (= dynamic head), fine mesh. Within 5 %: static outlets at 0, so the exit total pressure is the dynamic head of a uniform stub flow. Band for hand/sim: 0.95 to 1.05. Inputs: fluid = rho 792 kg/m3, mu 2e-3 Pa s, stub = 1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m, flow = 0.314 kg/s over 9 stubs, stub speed, head = 9.79 m/s, 37.9 kPa, stub friction factor = 0.033165.
- Stub inlet total to exit total (porous zone + wall friction), fine mesh. Within 3 %: the porous coefficient was sized to 4.19 bar. Wall friction adds about 0.25 bar. Band for hand/sim: 0.97 to 1.03. Inputs: fluid = rho 792 kg/m3, mu 2e-3 Pa s, stub = 1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m, flow = 0.314 kg/s over 9 stubs, stub speed, head = 9.79 m/s, 37.9 kPa, stub friction factor = 0.033165, porous = 4.1872 bar, friction = 0.25171 bar.
- Stub loss with entry loss and velocity profile, fine mesh. Within 3 %: every loss between the two planes is counted. alpha comes from the same CFD run (exit plane). Band for hand/sim: 0.97 to 1.03. Inputs: fluid = rho 792 kg/m3, mu 2e-3 Pa s, stub = 1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m, flow = 0.314 kg/s over 9 stubs, stub speed, head = 9.79 m/s, 37.9 kPa, stub friction factor = 0.033165, alpha = 1.0302, K entry = 0.5 (sharp-edged entrance).
- Port total to stub inlet total, fine mesh. Within 20 %: the port jet head is taken as fully lost in the ring. Band for hand/sim: 0.8 to 1.2. Inputs: port speed, head = 9.68 m/s, 37.1 kPa, port = 6.4 mm square, 30 mm long, ring head = half the flow each way, falling linearly to zero, lost at the turn into each stub: mean 1/3 of q_port/4.
- Total pressure from the port to the outlets, fine mesh. Within 5 %. Band for hand/sim: 0.95 to 1.05. Inputs: fluid = rho 792 kg/m3, mu 2e-3 Pa s, stub = 1.5 x 3.0 mm, 40 mm, last 30 mm Darcy-Forchheimer f = 367.8 1/m, flow = 0.314 kg/s over 9 stubs, stub speed, head = 9.79 m/s, 37.9 kPa, stub friction factor = 0.033165.

</details>

## Not covered

- The speed of the coolant in a ring manifold, because the demo engine has no manifold block. The manifold CFD case has its own table above
- The 3-D finite-element sector and the CFD of the nozzle, plume and injector
- The CFD of the gas side and of the coolant channel, which was withdrawn, and the wall sections of a test case that this manual does not describe. [Removed results](index.md#removed-results) says which of them did not line up
- The shock cells of the plume. The check exists and runs when a design has a plume block

- **Not checked.** Gas-side CFD: the script tools/handcalc_cfd.py is not in the public repository
- **Not checked.** Coolant CFD: the script tools/handcalc_cfd.py is not in the public repository
- **Not checked.** Wall FE: the script tools/handcalc_cfd.py is not in the public repository

## Write this page again

```bash
python -m bsep_sim.validation.handcalc docs
```

The page is generated, so change `bsep_sim/validation/handcalc.py` and not this file. The run takes about a minute.
