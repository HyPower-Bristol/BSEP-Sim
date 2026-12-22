# Printed-channel friction against measured water flow

**Question:** does the roughness path of the cooling march (Ra, then ks/Dh = 18 Ra/Dh − 0.05 of Stimpson et al. 2016 Eq 9, then Colebrook) predict the pressure drop of printed channels that were not used to make it?

**Answer:** yes for rough as-built channels, no for smoother ones. As built, the predicted pressure drop is 0.94 times the measured one (median of 11, range 0.57 to 1.10), inside the limit of 20 % written beforehand. Below Ra/Dh of about 0.0044 it reads 25 % low in the median and up to 43 % low, which is the unsafe side for a feed pressure budget. The change of roughness with print angle is still UNVALIDATED.

**Data:** P. R. Gradl, dissertation, TU Delft and NASA Marshall, 2025, NTRS 20250001477, chapter 7. 45 straight channels of 600 mm, nominal 2.54 mm square (one 2.95 mm square, three 2.95 mm round), printed vertically by laser powder directed energy deposition in NASA HR-1, as built or smoothed inside by abrasive flow, chemical milling or chemical mechanical polishing. Deionised water, Reynolds number 17,000 to 123,000. Area, perimeter and Ra are tabulated for every channel (Tables 7.5 and 7.6). The measured Darcy friction factor, averaged over three fixed flows (0.069, 0.095 and 0.13 kg/s), is a bar chart (Fig 12.3).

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

## Results (2026-12-22)

`python tools/check_printed_friction.py`, data in `data/extracted/coolant/20250001477_printed_channel_friction.csv`. Predicted over measured pressure drop, median and range.

| Channels | n | Ra/Dh | Cooling march (Eq 9) | Author's fit | ks = 5.863 Ra |
|---|---|---|---|---|---|
| **As built** | 11 | 0.0035 to 0.0079 | **0.94** (0.57 to 1.10), **pass** | 0.83 | 0.75 |
| Abrasive flow | 11 | 0.0038 to 0.0068 | 1.03 (0.91 to 1.19) | 0.98 | 0.87 |
| Chemical milling | 9 | 0.0013 to 0.0034 | 0.84 (0.59 to 0.99) | 1.05 | 1.42 |
| Chemical mechanical polishing | 14 | 0.0014 to 0.0032 | 0.71 (0.59 to 0.91) | 1.01 | 1.28 |

The author's fit was made to these same channels, so its agreement is no test of it.

| Ra/Dh, all surfaces | n | Cooling march (Eq 9) |
|---|---|---|
| below 0.0028, where Eq 9 gives a smooth wall | 19 | 0.75 (0.59 to 0.99) |
| 0.0028 to 0.0044 | 7 | 0.75 (0.57 to 0.93) |
| 0.0044 to 0.0085 | 19 | 1.01 (0.77 to 1.19) |

- **Why it fails on smoother walls.** Eq 9 subtracts 0.05, so it reaches a perfectly smooth wall at Ra/Dh = 0.0028. The measured channels there still have up to 1.7 times the friction of a smooth wall. The split at 0.0044 is where the two relations cross, noted in the plan.
- **Fine powder.** The three as-built channels made from fine powder (AB-53, AB-54-L, AB-55-R) are the worst of their group, 0.77, 0.75 and 0.57. The eight made from coarse powder lie between 0.90 and 1.10.
- **For a design.** At Dh = 2.1 mm, Ra/Dh = 0.0044 is an Ra of 9 µm. A channel rougher than that is in the range where the march holds here. For a polished channel or a very good print, add margin to the pressure drop. No constant is changed.
- **Temperature.** Water at 15 or 25 °C moves the as-built median by less than 0.01 and the polished ones by up to 0.03.

**Hand calculation, channel AB-57 at 0.095 kg/s:** Dh = 5.92^½ = 2.433 mm, Ra/Dh = 19.3/2433 = 0.00793, ks/Dh = 18 × 0.00793 − 0.05 = 0.0928, Re = 39,000. Haaland gives f = 0.0983, speed 16.08 m/s, so 29.3 bar over 562 mm. The measured friction factor 0.0857 on Dh2 = 2.233 mm is 27.8 bar. Ratio 1.05, as in the table of the tool.

**Check of the reading.** The measured friction factors turned back into pressure give 14.7, 27.8 and 52.1 bar for AB-57. The highest square as-built points of the author's raw pressure plot (Fig 7.21) are at about 14.5, 27.5 and 53 bar. For the round channels the same formula gave 23 % too much, and the plain diameter gives 16.3, 30.9 and 57.9 bar against about 16, 31 and 59 plotted. The text does not say which size was used for them. The plain diameter was adopted after the first run of the comparison. It moved the lowest as-built value from 0.49 to 0.57 and left the median at 0.94.
