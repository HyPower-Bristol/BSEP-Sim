# Coolant heat transfer against heated ethanol tubes

**Question:** does the coolant coefficient of the cooling march (Dittus-Boelter with bulk properties) give the measured wall temperature of a tube cooled by supercritical ethanol?

**Status:** plan written, comparison not done yet.

**Data:** J. B. Lopata, S.M. thesis, MIT, 1998 ([notes](../sources/coolant/lopata-mit.md)), run 4017, table D-3. Steel tube of 0.10 mm bore and 0.30 mm outer diameter, heated by current over 4 mm. Ethanol at 300 atm, about 250 mg/s, heat flux 3 to 125 MW/m². Three thermocouples on the outside. Ethanol is the closest fluid to IPA for which the library holds heated-tube tables. No value was used to set anything in the suite.

## What it can and cannot show

- It tests the form of the correlation on a real alcohol, with a hot wall and a large change of properties from the bulk to the wall, at rocket heat fluxes.
- The bore is 20 times smaller than a usual cooling channel, and the tube is only 40 bores long, so the flow is still developing. A miss here does not carry over to a channel by its size.

## Plan, written before the comparison

Known beforehand: the thesis says that at many conditions at 300 atm the measured Nusselt number was above the expected one, by up to a factor of four. The prediction may well be low.

- **Scored:** the thermocouple farthest downstream (x/d = 30), at every row where the bulk Reynolds number at that place is above 10,000, the usual lower end of Dittus-Boelter. The middle one (x/d = 16) is listed. The first (x/d = 7.5) is left out.
- **Measured coefficient:** heat flux of the table over the difference between inner wall and bulk temperature. Bulk temperature from the enthalpy added up to that place, inlet at 300 K. Inner wall from the outer one through a wall with even heating, with the conductivity of AISI 304 from Incropera and DeWitt, table A.1 (14.9, 16.6, 19.8, 22.6, 25.4 W/(m K) at 300, 400, 600, 800, 1000 K).
- **Predicted:** `coolant.dittus_boelter` with ethanol properties at the bulk temperature and 300 atm (CoolProp).
- **Limit:** predicted over measured coefficient within 25 % of 1 in the median. That is the error usually quoted for Dittus-Boelter (Incropera and DeWitt).
- Listed without a limit: Sieder and Tate with the wall viscosity, because the conjugate channel solver of the suite uses that factor.
