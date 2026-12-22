---
stage: cooling
facts:
  Compares: Pressure drop of 45 printed channels on water with the friction of the cooling march
  Result: Open, read as a fail. As built it reads 1.43 or 1.14 times the measured value, by the kind of roughness that is entered. The limit was 20 %
  Not covered: The change of roughness with print angle. Every channel was built vertically, by another process and in another alloy
  Code: "`tools/check_printed_friction.py`, results in `data/validation/printed_channel_friction_residuals.csv`, tests in `tests/test_printed_friction.py`"
---
# Printed channels on water

The cooling march turns the roughness of a printed channel into friction. This page asks whether that gives the pressure drop of printed channels that were not used to make the formula.

The answer is open, and it is read as a FAIL until it is settled. Eq 9 was fitted to the mean roughness over the surface of printed channels, with the waviness taken out by a fit whose order and cut-off the paper does not give. That lies between two columns of the source used here. With one of them the as-built channels are outside the limit of 20 % written beforehand, with the other they are inside:

| Mean roughness of Table 7.6 | As built (11), median and range | All 45 below 0.8 | Limit, 0.8 to 1.2 |
|---|---|---|---|
| Sa [P], over the surface, waviness left in, 38 mm long field | **1.43** (0.96 to 1.62) | none | **outside** |
| Sa [R], over the surface, 0.8 mm filter | **1.14** (0.70 to 1.27) | 6, down to 0.70 | inside |
| Ra [R], along lines, 0.8 mm filter. Named in the plan. Eq 9 uses another kind | 0.94 (0.57 to 1.10) | 17, down to 0.57 | inside |

The registry shows FAILED, which is the cautious reading of an open question.

What it means for the feed pressure depends on the same choice. With Sa [P] the march asks for more pressure than is needed. With Sa [R], 6 of the 45 channels need 1.30 to 1.44 times the predicted pressure drop, which is the unsafe side.

A design has to state which roughness its Ra is, and how waviness was taken out. The change of roughness with print angle is still UNVALIDATED.

The data are from [@gradl2025directed], chapter 7. They cover 45 straight channels of 600 mm, nominal 2.54 mm square (one 2.95 mm square, three 2.95 mm round), printed vertically by laser powder directed energy deposition in NASA HR-1, as built or smoothed inside by abrasive flow, chemical milling or chemical mechanical polishing. Deionised water, Reynolds number 17,000 to 123,000. Area, perimeter and roughness are tabulated for every channel (Tables 7.5 and 7.6). The measured Darcy friction factor, averaged over three fixed flows (0.069, 0.095 and 0.13 kg/s), is a bar chart (Fig 12.3).

## What it can and cannot show

- It tests the step from Ra to pressure drop at the size of rocket cooling channels, on data independent of Eq 9.
- It does not test the change of roughness with print angle, because every channel was built vertically. The alloy and the process differ from powder bed IN718.
- Eq 9 was fitted for Ra/Dh from 0.0085 to 0.030. With Sa [P] the channels run from 0.004 to 0.013, and 17 of the 45 lie inside that range (median 1.54 for them). With Ra [R] they run from 0.001 to 0.008, all below it.

## Plan, written before the comparison

Known beforehand: the bar chart had been looked at, and so had the author's own fit to these data, ks/Dh = 10.535 Ra/Dh − 0.0169. It crosses Eq 9 at Ra/Dh = 0.0044. Eq 9 should therefore read high on the rough channels and low on the smooth ones.

- Prediction: `Channels.friction` with the single Ra of Table 7.6, column Ra [R]. Dh is that of a smooth channel of the measured area: the side of the square, or the diameter of the round one. Friction is averaged over the three flows. Water at 20 °C is assumed, because the temperature is not given.
- Compared: pressure drop per length at the measured area and flow, predicted over measured. The author's friction factor uses Dh2 = A^½ − 2 Sk, so the ratio is (f/Dh) of the prediction over (f/Dh2) of the measurement.
- Limit for as-built channels (the surface the model is meant for): median ratio within 20 % of 1. That is the deviation the author states for the fit made to these data.
- Smoothed channels are reported apart, with no limit.
- The author's fit and ks = 5.863 Ra are listed for context. Neither is adopted here, whatever the outcome.

## Corrections after review (2026-12-22)

The plan named the column Ra [R], and the first version of this page answered "yes for rough as-built channels" from it. It is not the kind of roughness Eq 9 was fitted to. The paper [@stimpson2016scaling] was then read by a reviewer, who reports:

- Page 021003-7, Table 2: area-weighted Ra of the surfaces, from an optical profilometer. Page 021003-8 puts that table into Eq 9.
- Page 021003-3: a low-order polynomial fit was applied to "remove any waviness". No order and no cut-off are given. The field was about 1.7 mm across.

A low-order fit over 1.7 mm should take out less than a 0.8 mm filter, and more than no filter on a 38 mm field. So the quantity of Eq 9 lies between Sa [R] and Sa [P]. Which one is nearer is not known. The second version of this page called Sa [P] the closest and gave a plain "no", which said too much.

The first version also said that the march reads low on smooth channels. That holds for Ra [R], for some channels with Sa [R], and for none with Sa [P].

## Results (2026-12-22)

`python tools/check_printed_friction.py`, data in `data/extracted/coolant/20250001477_printed_channel_friction.csv`, one row per channel in `data/validation/printed_channel_friction_residuals.csv`. Predicted over measured pressure drop, median and range.

| Channels | n | Sa [P] | Sa [R] | Ra [R] | Author's fit, on Ra [R] |
|---|---|---|---|---|---|
| **As built** | 11 | **1.43** (0.96 to 1.62), outside | **1.14** (0.70 to 1.27), inside | 0.94 (0.57 to 1.10) | 0.83 |
| Abrasive flow | 11 | 1.68 (1.50 to 2.37) | 1.33 (1.14 to 1.50) | 1.03 (0.91 to 1.19) | 0.98 |
| Chemical milling | 9 | 1.85 (1.64 to 2.19) | 0.99 (0.83 to 1.31) | 0.84 (0.59 to 0.99) | 1.05 |
| Chemical mechanical polishing | 14 | 2.07 (1.82 to 2.62) | 0.98 (0.70 to 1.47) | 0.71 (0.59 to 0.91) | 1.01 |

The author's fit was made to these same channels, so its agreement is no test of it.

- Why Sa [P] reads high is a hypothesis and was not tested. It includes the waviness of the bead layers. Long shallow waves may drag less than grains of the same mean height. On the polished channels the waviness Wa of Table 7.6 is larger than the roughness Ra, and there Sa [P] reads highest.
- For a design: with a roughness that still holds waviness, Eq 9 asked for 1.4 times the measured pressure drop here on as-built walls and about twice on polished ones, which wastes margin. With a filtered surface roughness it was right to about 14 % in the median as built, but 6 of the 45 channels, one as built and five polished, needed 1.30 to 1.44 times what it gave. With a filtered line roughness the shortfall reaches 43 %. So keep a margin on the jacket pressure drop when the roughness was filtered. The process and alloy are not those of powder bed IN718, so none of these figures is a correction to apply. No constant is changed.
- Water at 15 or 25 °C moves the as-built median by less than 0.01.

### By hand

Channel AB-57 at 0.095 kg/s with Sa [P] = 31.6 µm: Dh = 5.92^½ = 2.433 mm, ratio 31.6/2433 = 0.01299, ks/Dh = 18 × 0.01299 − 0.05 = 0.1838, Re = 39,000. Haaland gives f = 0.1478, speed 16.08 m/s, so 44.0 bar over 562 mm. The measured friction factor 0.0857 on Dh2 = 2.233 mm is 27.8 bar. Ratio 1.58.

### Check of the reading

The measured friction factors turned back into pressure give 14.7, 27.8 and 52.1 bar for AB-57. The highest square as-built points of the author's raw pressure plot (Fig 7.21) are at about 14.5, 27.5 and 53 bar. For the round channels the same formula gave 23 % too much, and the plain diameter gives 16.3, 30.9 and 57.9 bar against about 16, 31 and 59 plotted. The text does not say which size was used for them. The plain diameter was adopted after the first run of the comparison. Every bar was read twice from separate images, and the readings differ by at most 0.0007. Area and perimeter agree with the differences from the design that the source prints beside them.

## References

<!-- references -->
