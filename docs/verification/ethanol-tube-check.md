---
stage: cooling
facts:
  Compares: Heat transfer coefficient of the coolant side with a heated ethanol tube
  Result: 0.42 of the measured value in the median, which fails the limit set beforehand
  Not covered: Bores near the size of a cooling channel, and isopropanol
  Code: "`tools/check_ethanol_tube.py`, results in `data/validation/ethanol_tube_residuals.csv`, tests in `tests/test_ethanol_tube.py`"
---
# Coolant heat transfer against heated ethanol tubes

This page asks whether the cooling march gives the measured wall temperature of a tube cooled by supercritical ethanol. The march uses Dittus-Boelter with bulk properties.

It does not. The march gives 0.42 times the measured coefficient in the median of the nine scored rows (0.33 to 0.52), against the limit of 25 % in the plan, which is a **FAIL**. The wall would be predicted too hot, which is the safe side for wall temperature. The tube is far smaller than a cooling channel, so the size of the miss does not carry over.

## Is it a fair test of Dittus-Boelter?

The quantity is the right one: the coefficient averaged round the wall, with bulk properties. The conditions are not all inside its usual range. Reynolds number, Prandtl number and x/d (at least 10) are, but it is meant for small to moderate differences between wall and bulk temperature (Incropera and DeWitt), and here the wall is 200 to 400 K hotter. The march uses it under such differences too, in a cooling channel near the throat. So what fails is that use, and the correlation inside its own range is not judged here.

## Data

The data are from J. B. Lopata, S.M. thesis, MIT, 1998 ([notes](../sources/coolant/lopata-mit.md)), run 4017, table D-3. Steel tube of 0.10 mm bore and 0.30 mm outer diameter, heated by current over 4 mm. Ethanol at 300 atm, about 250 mg/s, heat flux 3 to 125 MW/m². Three thermocouples on the outside. Ethanol is the closest fluid to IPA for which the library holds heated-tube tables. No value was used to set anything in the suite.

## What it can and cannot show

- It tests the form of the correlation on a real alcohol, with a hot wall and a large change of properties from the bulk to the wall, at rocket heat fluxes.
- The bore is 20 times smaller than a usual cooling channel, and the tube is only 40 bores long, so the flow is still developing. A miss here does not carry over to a channel by its size.

## Plan

The plan and its limit were set down before the tool was run. The history cannot show that order: the plan was committed 63 seconds before the results.

Known beforehand: the thesis says that at many conditions at 300 atm the measured Nusselt number was above the expected one, by up to a factor of four. The prediction may well be low.

- The thermocouple farthest downstream (x/d = 30) is scored, at every row where the bulk Reynolds number at that place is above 10,000, the usual lower end of Dittus-Boelter. The middle one (x/d = 16) is listed. The first (x/d = 7.5) is left out.
- The measured coefficient is the heat flux of the table over the difference between inner wall and bulk temperature. Bulk temperature from the enthalpy added up to that place, inlet at 300 K. Inner wall from the outer one through a wall with even heating, with the conductivity of AISI 304 from Incropera and DeWitt, table A.1 (14.9, 16.6, 19.8, 22.6, 25.4 W/(m K) at 300, 400, 600, 800, 1000 K).
- The prediction is `coolant.dittus_boelter` with ethanol properties at the bulk temperature and 300 atm (CoolProp).
- The limit is a predicted over measured coefficient within 25 % of 1 in the median. That is the error usually quoted for Dittus-Boelter (Incropera and DeWitt).
- Sieder and Tate with the wall viscosity is listed without a limit, because the conjugate channel solver of the suite uses that factor.

## Results (2026-12-22)

`python tools/check_ethanol_tube.py`. x/d = 30, rows with a bulk Reynolds number above 10,000.

| Heat flux, MW/m² | Bulk, K | Inner wall, K | Re | Measured, kW/(m² K) | March | March over measured | Sieder and Tate over measured |
|---|---|---|---|---|---|---|---|
| 79.8 | 406 | 608 | 11,200 | 395 | 131 | 0.33 | 0.43 |
| 92.6 | 421 | 669 | 13,000 | 373 | 140 | 0.37 | 0.49 |
| 108.0 | 439 | 746 | 15,400 | 352 | 149 | 0.42 | 0.54 |
| 125.1 | 457 | 859 | 18,300 | 311 | 161 | 0.52 | 0.65 |
| **median of 9** | | | | | | **0.42**, limit 0.75 to 1.25: **FAIL** | 0.54 |

At x/d = 16 no row reaches a Reynolds number of 10,000. The rows below it, all under 10,000, lie between 0.33 and 1.33 and are printed by the tool.

- **The direction agrees with the channel CFD.** The conjugate CFD of the TC-A channel gives 1.81 to 2.06 times the throat coefficient of the march, averaged over the wetted wall as here. That figure comes from the row `coolant_cht` of the verification registry on the branch `feat/fast-cfd-registry`, which is not merged yet. Two independent sources then say that the march is low when the wall is much hotter than the coolant. No constant is changed: neither source is a measurement on a channel of the usual size.
- **The wall viscosity explains a part.** Sieder and Tate closes about a fifth of the gap. The wall viscosity is taken at no more than 650 K, the end of the range tried here.
- **The bore matters.** Dittus-Boelter goes with the bore to the power −1.8 at a given flow, so a bore 5 % smaller than the 0.10 mm of the source would raise the ratio by a tenth.
- Three effects are not separated. They are developing flow (usually 10 to 20 % at 30 bores), the roughness of a 0.1 mm drawn tube, and the pressure drop along it.

## Hand calculation

This is the row at 108.0 MW/m².

1. The heat added up to x/d = 30 is 108 × 10⁶ × π × (0.1 × 10⁻³)² × 30 = 101.8 W.
2. On 243 mg/s that is 419 kJ/kg. With a mean heat capacity of 3.0 kJ/(kg K) the bulk rises by 139 K to 439 K.
3. The outer wall is at 918 K. Even heating of the wall, 5.4 × 10¹¹ W/m³ and 23 W/(m K), takes off 172 K, so the inner wall is at 746 K.
4. The measured coefficient is 108 × 10⁶ / (746 − 439) = 352 kW/(m² K).
5. Dittus-Boelter with Re 15,400, Pr 4.63 and 0.157 W/(m K) gives 0.023 × 2233 × 1.846 × 0.157 / 10⁻⁴ = 149 kW/(m² K).
6. The ratio is 0.42.
