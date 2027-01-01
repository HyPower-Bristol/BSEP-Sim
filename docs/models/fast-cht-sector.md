---
stage: cooling
facts:
  Predicts: Temperature in three dimensions of the liner, ribs and closeout around one channel
  features: [H22]
  Known error: Within 12 K and 0.8 % of an independent finite-element solution of the metal
  Not covered: UNVALIDATED. No measurement and no published 3-D solution has been compared. The coolant is one-dimensional
  Used in: "Python, `bsep_sim.cfd.cht_sector`"
  Code: "`bsep_sim/cfd/cht_sector.py`, tests in `tests/test_cfd_cht_sector.py`"
moved:
  equations: [what-it-solves]
  validation: [against-the-openfoam-channel-cht]
  use-in-the-software: [server-task-cht_sector, task-cht_jacket, task-coupled_cht]
  assumptions-and-valid-range: [limits, files]
---
# Channel in 3-D

The cooling march gives one wall temperature at each station. In the real part the metal over a rib is hotter than the metal over a channel. This model solves the conduction in one channel pitch, along a stretch of the engine, and shows that difference.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Equations

The wall is unrolled flat and cut along one channel pitch. Heat conducts through the metal,

\[
\nabla \cdot \left( k(T) \, \nabla T \right) = 0 \tag{1}
\]

with the gas on the hot face and the coolant on the walls of the channel.

\[
q_{hot} = h_g (T_{gas} - T_w), \qquad q_{cold} = h_c (T_w - T_b) \tag{2}
\]

The coolant is followed along the channel, and its enthalpy rises with the heat it takes. The coefficient is that of Gnielinski with the friction of [@petukhov1970heat], times a factor for the viscosity at the wall [@sieder1936heat].

\[
Nu = \frac{(f/8)(Re - 1000) Pr}{1 + 12.7 \sqrt{f/8} \, (Pr^{2/3} - 1)} \left( \frac{\mu_b}{\mu_w} \right)^{0.14} \tag{3}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(k\) | conductivity of the metal | W/(m K) |
| \(h_g, T_{gas}\) | gas-side coefficient and driving temperature, from the cooling march | W/(m² K), K |
| \(h_c, T_b, T_w\) | coolant coefficient, coolant temperature and wall temperature | W/(m² K), K, K |
| \(Nu, Re, Pr, f\) | Nusselt, Reynolds and Prandtl numbers, friction factor | none |
| \(\mu_b, \mu_w\) | viscosity in the bulk and at the wall | Pa s |

The channel keeps its true section with gable roof and rounded corners. Neighbouring channels are joined, so the pattern repeats around the engine.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| One coolant coefficient on all walls of the channel | corners and the floor are treated alike |
| Smooth channel | the pressure drop is far below that of a printed channel. Use the march for that |
| Heat from the gas is taken from the march | an error there passes straight to the wall |
| The two ends of the stretch are insulated | ignore the first and last 2 mm |
| Channels do not divide inside the stretch | the jacket is solved in sections between divisions |

<a id="path-curvature-option"></a>
With `curvature: true` the coefficient is raised on the outside of the bend and lowered on the inside [@taylor1968method]. It is off by default, because it has not been shown to help.

<a id="whole-jacket"></a>
## Use in the software

**Results > Heatmaps > Cooled wall, 3-D solve** solves the whole jacket and shows half of the engine cut along its axis, with the hot face behind the cut, the throat enlarged and the cells of the solver in the same place. It takes one to three minutes.

![Temperature in the cooled wall of the demo engine, cut in half, with the throat and the cells enlarged](../img/app/cooled-wall-3d.webp)

- The cut runs through the axis, so it meets the channels where they wind past it.
- A channel has one colour, the mean temperature of its coolant at that place.
- The picture reads the solved values off the grid in straight lines. It adds no result of its own.
- A channel whose width changes along the engine is solved with the width at each place. One width for the whole stretch gave nearly the same hot wall: 1,134 against 1,136 K on the demo engine. The pressure drop was 1.96 against 2.56 bar.

The same from Python:

```python
from bsep_sim.cfd import cht_sector as cs

case = cs.from_engine(result, window_mm=(-22.5, 20.5))    # result from analyze()
res = cs.solve(case, "fast")                              # or "standard"
res.summary["T_wg_max"], res.stations["T_wg_mean"]
jacket = cs.solve_jacket(result, "fast")                  # the whole jacket
```

Around the throat of the demo engine it gives

| Distance from the throat | Hot wall, mean | Hot wall, highest | Channel floor |
|---:|---:|---:|---:|
| −20 mm | 1,011 K | 1,076 K | 615 K |
| −10 mm | 1,081 K | 1,115 K | 650 K |
| −2 mm | 1,113 K | 1,133 K | 663 K |
| +10 mm | 1,043 K | 1,078 K | 648 K |
| +20 mm | 992 K | 1,057 K | 630 K |

The march gives a peak of 1,163 K. It is higher because Eq. (3) has the factor for the hot wall, which raises the cooling, and the march does not. The [2-D section](heat-wall-section.md), which has the coefficient of the march, gives 1,191 K. Without the factor the 3-D solver gives 1,194 K, so the two agree to 3 K and the other 52 K come from the factor. No measurement says which is right, and the checks of the wall use the hotter 2-D value. With the same coolant coefficient a [2-D section](../verification/wall-2d-conduction.md) comes out hotter than the march. The metal over the ribs is 20 to 65 K hotter than the mean at the same station. The gap is smallest at the throat, where the ribs are thinnest.

<a id="hand-calculation"></a>
<a id="independent-2-d-finite-element-check"></a>
<a id="grid-convergence-and-closure"></a>
## Verification

| Check | Result |
|---|---|
| Heat into the metal against heat out of it | equal to 1 part in 10⁷ |
| Heat out against the rise of coolant enthalpy | equal to rounding |
| `fast` against `standard` grid on the demo engine | peak 1,140 and 1,133 K, heat 1,680 and 1,684 W per channel |
| Independent finite elements on a straight cylinder, `standard` grid | hot wall 858.6 against 848.3 K, heat 0.6 % lower |
| The same, `fast` grid | hot wall 11.8 K higher, heat 0.7 % lower |

The cylinder has a very strong coolant flow, so the check tests the conduction and the shape of the channel.

## Validation

None. No measured wall temperature inside a cooled channel is held, and no comparison with a published 3-D solution has been made.

## References

<!-- references -->
