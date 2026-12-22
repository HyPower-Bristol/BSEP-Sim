# Printed-channel friction against measured water flow

**Question:** does the roughness path of the cooling march (Ra, then ks/Dh = 18 Ra/Dh − 0.05 of Stimpson et al. 2016 Eq 9, then Colebrook) predict the pressure drop of printed channels that were not used to make it?

**Status:** plan written, comparison not done yet.

**Data:** P. R. Gradl, dissertation, TU Delft and NASA Marshall, 2025, NTRS 20250001477, chapter 7. 43 straight channels of 600 mm, nominal 2.54 mm square (one 2.95 mm square, three 2.95 mm round), printed vertically by laser powder directed energy deposition in NASA HR-1, as built or smoothed inside by abrasive flow, chemical milling or chemical mechanical polishing. Deionised water, Reynolds number 17,000 to 123,000. Area, perimeter and Ra are tabulated for every channel (Tables 7.5 and 7.6). The measured Darcy friction factor, averaged over three fixed flows (0.069, 0.095 and 0.13 kg/s), is a bar chart (Fig 12.3).

## What it can and cannot show

- It tests the step from Ra to pressure drop at the size of rocket cooling channels, on data independent of Eq 9.
- It does not test the change of roughness with print angle, because every channel was built vertically. The alloy and the process differ from powder bed IN718.
- Ra/Dh runs from about 0.001 to 0.008. Eq 9 was fitted from 0.0085 to 0.030, so every channel here is below its range. So are most cooling channels of 2 mm and more with the same roughness, which is why the comparison is worth making.

## Plan, written before the comparison

Known beforehand: the bar chart had been looked at, and so had the author's own fit to these data, ks/Dh = 10.535 Ra/Dh − 0.0169. It crosses Eq 9 at Ra/Dh = 0.0044. Eq 9 should therefore read high on the rough channels and low on the smooth ones.

- **Prediction:** `Channels.friction` with the single Ra of Table 7.6, column Ra [R]. Dh is that of a smooth channel of the measured area: the side of the square, or the diameter of the round one. Friction is averaged over the three flows. Water at 20 °C is assumed, because the temperature is not given.
- **Compared:** pressure drop per length at the measured area and flow, predicted over measured. The author's friction factor uses Dh2 = A^½ − 2 Sk, so the ratio is (f/Dh) of the prediction over (f/Dh2) of the measurement.
- **Limit for as-built channels** (the surface the model is meant for): median ratio within 20 % of 1. That is the deviation the author states for the fit made to these data.
- Smoothed channels are reported apart, with no limit.
- The author's fit and ks = 5.863 Ra are listed for context. Neither is adopted here, whatever the outcome.
