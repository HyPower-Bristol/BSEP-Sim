---
stage: cooling
facts:
  Predicts: How evenly a ring manifold feeds the cooling channels, and the pressure it costs
  Known error: Against CFD of two rings, flow within 1.8 % and pressure 1.9 to 5.7 % low
  Not covered: UNVALIDATED against a test. The jet from the inlet port and the swirl in the outlet ring are left out
  Used in: "`bsep run`, with a [`manifold` block](../models/engine-sequence-api.md#ring-manifolds)"
  Code: "`bsep_sim/heat/manifold.py`, tests in `tests/test_manifold.py`"
moved:
  the-demo-engine: [findings]
---
# Flow between channels

A ring manifold feeds the channels one after another. The pressure in the ring changes on the way round, so some channels get less coolant than others. This model gives the flow in each one.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Equations

Along the ring the pressure falls by friction. Where a channel takes some of the flow, the rest slows down and the pressure rises.

\[
p_R - p_L = \rho \left( u_L^2 - u_R^2 \right) \left( 1 - \frac{\gamma}{2} \right) \tag{1}
\]

Each channel has the pressure drop of the [cooling march](../models/regen-cooling.md) at its own flow, and a loss at each end.

\[
p_{in} - p_{out} = \Delta p(\dot m) + (K_{in} + K_{out}) \, \frac{\dot m^2}{2 \rho A^2} \tag{2}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(p_L, p_R, u_L, u_R\) | pressure and speed in the ring before and after a channel | Pa, m/s |
| \(\gamma\) | share of the ring speed that the side flow keeps. It is not known, so 0 and 1 are both run | none |
| \(\Delta p(\dot m)\) | pressure drop of a channel at the flow \(\dot m\) | Pa |
| \(K_{in}, K_{out}\) | loss at the entry, 0.5, and at the exit, 1.0 | none |
| \(A\) | area of the channel at that end | m² |

## The demo engine

Rings of different size were added to the demo engine. Its 24 channels have a flow area of 40.7 mm² at the throat.

| Ring area over channel area | Side of a square ring | Least flow in a channel, one port | Two ports | Hottest channel, one port |
|---:|---:|---:|---:|---:|
| 0.5 | 4.5 mm | 95.9 % | 98.5 % | +4.4 K |
| 1 | 6.4 mm | 98.9 % | 99.6 % | +1.2 K |
| 2 | 9.0 mm | 99.7 % | 99.9 % | +0.3 K |
| 4 | 12.8 mm | 99.9 % | not run | +0.1 K |

A ring with the area of the channels is enough. The channels lose far more pressure than the ring, which evens out the flow. The losses at the channel ends cost another 0.35 bar of fuel pressure at every size.

## Checks

Large rings give the same flow in every channel. Even ports give a pattern that repeats, and a mirrored ring gives a mirrored result. Smaller rings always make the flow less even. The model has also been compared with [CFD of a ring](manifold-cfd-results.md).
