# Near-wall mixture ratio from the element layout

**Code:** `bsep_sim/injector/wall_mixture.py`. **Held test:** `tools/validate_wall_mixture.py`, rows in `data/validation/wall_mixture_tp2862.csv`. **Tests:** `tests/test_injector_wall_mixture.py`.

The cooling model uses fully mixed gas along the wall. The gas beside a real wall comes from the outer elements. This page estimates its mixture ratio, its temperature and the change of wall temperature, so that an outer ring with more fuel can be compared with equal elements. It does not change the cooling result.

## The model

- Each ring of elements makes its own gas. The gas at the wall is that of the outer ring, with no mixing with the rings inside it.
- With a fuel film the elements run at O/F / (1 − film fraction), and every ratio here starts from that value. The gas shown is that of the elements, under the film.
- `injector.layout.rings` takes `ox_scale` and `fuel_scale` for each ring, the flow of its elements relative to the other rings. The engine flows stay fixed. Ring O/F = engine O/F × oxidiser share / fuel share.
- `injector.layout.mixing_efficiency` is E_m of one element from a cold-flow mixing test. The outer ring then splits into a fuel-rich stream at O/F × E_m and an ox-rich stream at O/F / E_m. Fuel surrounds the oxidiser in the coaxial types, so their fuel-rich stream faces the wall. For other types take the hotter stream.
- Gas temperature is T_c(O/F) × η_c*², from CEA. Heat flux over that beside mixed gas is the ratio of Bartz's closed form for the two gases at the same place and pressure: μ^0.2 c_p Pr^-0.6 (p_c / c*)^0.8 σ × (T_0 - T_wall).
- The new wall temperature keeps the coolant temperature and the resistance from the wall to the coolant from the cooling march, at the injector end, the throat and the hottest station.

```yaml
injector:
  n_elements: 6
  t_post: 0.5e-3
  layout:
    rings:
    - {n: 1, radius: 0.0}
    - {n: 5, radius: 20.0e-3, fuel_scale: 1.2}
```

The element table and drawing show the mean element. Rings with different flows need passages sized for their own flow, and a flag says so.

## Held test

NASA TP-2862 (Masters, Armstrong and Price 1988) measured throat heat flux with 61-element LOx/RP-1 triplet injectors whose 24 outer elements were fuel-rich, and compared it with uniform mixing (Fig. 15). The outer O/F was 0.51 of the engine O/F for injector 3 and 0.58 for injector 4. The settings were fixed in the script before its first run, and all 12 points read from the figure are scored.

| Chamber pressure | Measured ratio | Predicted ratio | Mean error | Range of error |
|---|---|---|---|---|
| 4.14 MPa, injector 3 | 0.23 to 0.28 | 0.40 to 0.67 | +0.23 | +0.15 to +0.40 |
| 8.3 MPa, injector 3 | 0.37 to 0.65 | 0.41 to 0.65 | -0.02 | -0.09 to +0.05 |
| 13.8 MPa, injector 4 | 0.59 to 0.64 | 0.44 to 0.74 | -0.06 | -0.16 to +0.10 |

The direction is right in every case. The size of the effect is close at 8.3 MPa and wrong by up to 0.40 at 4.14 MPa, where the real wall got less heat than predicted. Soot lies on the wall in both cases of the test and is not modelled. Fuel-rich RP-1 gas leaves more of it, which would lower the measured ratio. The report gives no wall temperature, so 1000 R is assumed. The prediction can be too low as well as too high, so it is no safe bound on wall temperature.

## Hand check

With a film of 5 % of the fuel at an engine O/F of 1.4, the elements run at 1.4 / 0.95 = 1.474. Element fuel plus film fuel is the engine's fuel flow.

Six equal elements on a centre and a ring of five, O/F 1.2, the five with 1.2 times the fuel: fuel shares 1/7 and 6/7, oxidiser shares 1/6 and 5/6. The outer ring is at 1.2 × (5/6) / (6/7) = 1.167 and the centre at 1.2 × (1/6) / (1/7) = 1.400.

## Limits

- UNVALIDATED for LOx/IPA and for any element type except the triplet of the test.
- Injection-end recirculation, the start of the boundary layer and unburnt spray at the wall are not modelled. The entrance assumption of the [integral gas-side model](heat-gas-integral.md) stays open.
- The held [film-cooling data](heat-film.md) are for a liquid film from a ring, which this model does not describe. They are not used here.
- No wall temperature is given with film cooling on or without a cooling jacket.
