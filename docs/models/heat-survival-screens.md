---
stage: cooling
facts:
  Predicts: The effect of a blocked channel, of heat conducted along the liner, of a ceramic coating, and how much of the fuel breaks down
  features: [H09, H19, H18, H13]
  Known error: Not known
  Not covered: UNVALIDATED. All four are off unless you switch them on
  Used in: "Extra checks on the [Cooling stage](../guide/cooling.md), `bsep run`"
  Code: "`bsep_sim/engine/screens.py`, `bsep_sim/heat/axial.py`, `bsep_sim/heat/decomposition.py`, tests in `tests/test_heat_survival.py`"
---
# Extra cooling checks

Four optional checks sit on top of the [cooling march](regen-cooling.md). Switching them on changes no other result, apart from the coating, which is part of the wall.

<a id="h09-one-blocked-partly-blocked-or-rougher-channel"></a>
## One blocked or rough channel

A printed channel can be partly closed by powder. The other channels keep their pressure drop, so the faulty one gets less flow and its wall gets hotter.

```yaml
channel_fault:
  circuit: 0
  flow_loss: [0.1, 0.3, 0.5]    # share of the flow lost
  ra: [20.0e-6]                 # or a rougher channel, m
```

The flow is shared so that every channel has the same pressure drop between perfect manifolds. The blockage is a local loss \(K\) in the faulty channel.

\[
\Delta p(\dot m) + K \frac{\dot m^2}{2 \rho A^2} = \Delta p(\dot m_{others}) \tag{1}
\]

| Demo engine | Flow in that channel | Peak hot wall there |
|---|---:|---:|
| No fault | 100 % | 1,163 K |
| 10 % less flow | 90 % | 1,174 K |
| 30 % less flow | 71 % | 1,199 K |
| 50 % less flow | 51 % | 1,235 K |
| Ra of 20 µm in that channel | 75 % | 1,193 K |

The other channels gain at most 2 % of flow. No heat passes to the neighbours in this check, so the real channel is cooler than shown. A channel that is fully closed has no cooling at all and is not covered.

<a id="h19-axial-conduction-at-the-throat-screen"></a>
## Heat along the liner

The march takes heat straight through the wall. At the throat some heat also flows along it to cooler places. The liner is treated as a fin with the length

\[
\lambda = \sqrt{\frac{k t}{h_g' + U}} \tag{2}
\]

and the difference \(d\) from the march follows \(d'' - d / \lambda^2 = -T''\).

Switch it on with `screens: {axial_conduction: true}`. On the demo engine \(\lambda\) is 0.95 mm and the peak falls by 1.2 K, so the effect can be ignored there. The reported wall temperature stays that of the march. Use at least 100 stations.

<a id="h18-thermal-barrier-coating"></a>
## Ceramic coating

A coating is a layer between the gas and the metal that conducts badly.

```yaml
coating:
  thickness: 0.1e-3        # m
  conductivity: 0.9        # W/(m K)
```

Both values are yours to give, and there is no default. Sprayed zirconia has been measured at 0.6 to 1.0 W/(m K).

| Demo engine, 0.9 W/(m K) | Metal | Surface of the coating | Heat into the jacket |
|---|---:|---:|---:|
| No layer | 1,372 K | | 248 kW |
| 25 µm of silica, as designed | 1,163 K | | 216 kW |
| 0.1 mm coating in place of the silica | 961 K | 1,748 K | 176 kW |
| 0.2 mm coating | 834 K | 1,885 K | 140 kW |

The gain is large and it is lost at once where the coating flakes off. `bond_T_limit` and `surface_T_limit` raise a warning when a layer gets too hot. Whether the coating stays on is not predicted.

<a id="h13-ipa-decomposition-exposure"></a>
## Fuel breaking down

Hot IPA slowly breaks down into other molecules, and deposits can follow. The share that reacts on its way through the jacket is

\[
X = 1 - \exp \left( -\sum k(T) \, \Delta t \right) \tag{3}
\]

with the rate \(k\) of [@trenwith1975thermal] and [@heyne2015decomposition]. Switch it on with `screens: {ipa_decomposition: true}`. The demo engine gives nothing at the temperature of the bulk. If all the fuel were at the temperature of the wall, 885 K, 0.16 % would react.

No limit for deposits on the wall is held, so this number does not pass or fail anything. The rates were measured at far lower pressure than in a jacket.

| Symbol | Meaning | Unit |
|---|---|---|
| \(\Delta p, \dot m, \rho, A\) | pressure drop, flow, density and area of one channel | Pa, kg/s, kg/m³, m² |
| \(k, t\) in Eq. (2) | conductivity and thickness of the liner | W/(m K), m |
| \(h_g', U\) | how the heat flux changes with wall temperature on the gas side, and on the coolant side | W/(m² K) |
| \(k, \Delta t\) in Eq. (3) | reaction rate, and time spent at a station | 1/s, s |

## Verification

The fin length, the drop through the coating and the share of fuel that reacts are each compared with a hand value in `tests/test_heat_survival.py`. They agree within the bands set beforehand.

## Validation

None.

## References

<!-- references -->
