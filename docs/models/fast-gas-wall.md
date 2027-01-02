---
stage: cooling
facts:
  Predicts: Heat flux from the gas along the whole wall, using the 2-D flow at the edge of the boundary layer
  features: [H24]
  Known error: On heated air, 1.8 % high on average with a mean absolute error of 19 %
  Not covered: UNVALIDATED for combustion gas. No radiation, roughness, silica or film
  Used in: "Python, `bsep_sim.cfd.gas_wall`. The design results do not use it"
  Code: "`bsep_sim/cfd/gas_wall.py`, tests in `tests/test_cfd_gas_wall.py`"
moved:
  equations: [what-it-solves, model]
  use-in-the-software: [use, server-task-gas_wall]
  assumptions-and-valid-range: [limits, files]
---
# Wall heat flux from the 2-D flow

This model puts the [integral boundary layer](heat-gas-integral.md) on top of the [2-D flow field](fast-cfd.md). It shows how much the curvature of the flow changes the heat flux, mostly just after the throat.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Equations

The pressure along the wall comes from the 2-D solver. With no losses at the edge of the boundary layer, it fixes the other quantities.

\[
M = \sqrt{ \frac{2}{\gamma-1} \left[ \left( \frac{p_0}{p} \right)^{(\gamma-1)/\gamma} - 1 \right] }, \qquad T = T_0 \left( \frac{p}{p_0} \right)^{(\gamma-1)/\gamma}, \qquad U = M \sqrt{\gamma R T} \tag{1}
\]

The boundary layer is then marched from the injector face as on its [own page](heat-gas-integral.md#equations), and the heat flux is

\[
q = St \, \rho U c_p (T_{aw} - T_w), \qquad T_{aw} = T_0 \, \frac{1 + Pr^{1/3} \frac{\gamma-1}{2} M^2}{1 + \frac{\gamma-1}{2} M^2} \tag{2}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(p, T, U, M\) | pressure, temperature, speed and Mach number at the edge of the layer | Pa, K, m/s, none |
| \(p_0, T_0\) | chamber pressure and temperature | Pa, K |
| \(St\) | Stanton number, from the boundary layer | none |
| \(T_{aw}, T_w\) | temperature of an uncooled wall, and of the real one | K |

With `two_way=True` the wall is moved by the displacement thickness of the layer and the flow is solved again.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| The layer starts at the injector face with \(Re_\theta\) of 425 | nothing measured supports a start for a real injector. The barrel depends on it most |
| The layer is thin, even around the sharp curve after the throat | no data show whether this holds there |
| `fast` grid | heat flux up to 17 % off within 5 mm after the throat, and 10 % where the cone starts, against `fine` |
| Convection only | add radiation, and compare walls without silica |
| The wall temperature is an input | it comes from the cooling march and is not solved again |

## Use in the software

```python
from bsep_sim.cfd.gas_wall import solve_gas_wall

g = solve_gas_wall(result)            # result from analyze(). Wall temperatures come from its cooling march
a = g.arrays()                        # x, q, h, tw, and q_1d for the one-dimensional edge
g.summary["q_peak"], g.flags
```

On the demo engine the two edges give nearly the same total, 130 and 132 kW. They differ after the throat.

| Distance from the throat | 2-D edge | One-dimensional edge |
|---:|---:|---:|
| −50 mm | 2.4 MW/m² | 2.4 MW/m² |
| −5 mm | 5.8 MW/m² | 5.7 MW/m² |
| 0 mm | 5.1 MW/m² | 5.5 MW/m² |
| +5 mm | 2.5 MW/m² | 4.5 MW/m² |
| +10 mm | 3.0 MW/m² | 3.6 MW/m² |
| +40 mm | 2.0 MW/m² | 1.5 MW/m² |

<a id="hand-calculation"></a>
## Verification

The edge conditions and a flat plate can be worked out by hand. At each station the area ratio gives the Mach number. The flat plate uses \(St = 0.0296 \, Re^{-0.2} Pr^{-2/3}\) at a reference temperature, with the length measured along the wall from the injector.

| Demo engine | Before the throat, area ratio 2.0 | Throat | After the throat, area ratio 3.0 |
|---|---:|---:|---:|
| Mach number by hand | 0.309 | 1.000 | 2.438 |
| One-dimensional march | 0.309 | 0.999 | 2.438 |
| 2-D edge | 0.278 | 1.170 | 2.339 |
| \(h\) of the flat plate, W/(m² K) | 7,380 | 11,640 | 3,960 |
| \(h\) of the model, one-dimensional edge | 5,740 | 9,260 | 2,690 |

The march reproduces the hand value of the Mach number. The model gives 0.68 to 0.80 of the flat plate, because a cold wall and a strong acceleration both change the layer.

## Validation

The model was run on the JPL nozzle with heated air [@back1965convective], with nothing adjusted.

| Edge | Mean error of \(q\), 700 stations | Mean absolute error | Rms error of wall pressure, 283 taps |
|---|---:|---:|---:|
| 2-D | +1.8 % | 19.0 % | 0.8 % |
| One-dimensional | +8.3 % | 21.0 % | 3.3 % |

The 2-D edge is clearly better on pressure. On heat flux the two are too close to separate, because the measurements have an error of about 8 % at the throat and up to 21 % elsewhere. [Wall heat flux on heated air](../verification/gas-wall-validation.md) has the full tables.

## References

<!-- references -->
