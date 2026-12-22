---
stage: nozzle
facts:
  Decides: Whether to bolt a longer nozzle onto a finished engine, cut its nozzle back, or fit a different one
  features: [T12]
  Gives: Thrust and specific impulse against altitude, separation, side load, wall temperature, mass and the load on the joint
  Command line: "`bsep extension`, and `--extend`, `--cut` and `--swap` on `bsep fire`"
  Known error: Separation and side loads are UNVALIDATED, because no data for small engines are held
  Code: "`bsep_sim/nozzle/extension.py`, tests in `tests/test_extension.py`"
---
# Nozzle extension and swap

This study changes the nozzle of an engine that already exists. The chamber, throat, injector and flow stay as they are, so only what the nozzle does with the gas changes. It answers whether a longer nozzle pays, from what altitude, and whether it can be fired on the ground.

<a id="in-one-paragraph"></a>
<figure markdown>
![Specific impulse against altitude for the demo engine as built and with extensions to area ratios of 8, 12 and 20](../img/figures/extension.svg){.diagram}
<figcaption>The demo engine at 40 bar with three bolt-on cones. Each longer nozzle loses at sea level and wins higher up.</figcaption>
</figure>

## Run it

In the app, open **Extension and swap** on the [Nozzle stage](../guide/nozzle.md). From the command line, say how the engine runs and what changes.

```bash
bsep extension configs/demo_3kN_40bar.yaml --pc 40 --of 1.2 \
     --extend eps=12,thickness_mm=1.5,cooling=radiation,emissivity=0.85
bsep extension configs/demo_3kN_40bar.yaml --pc 40 --of 1.2 --cut eps=4
bsep extension configs/demo_3kN_40bar.yaml --pc 40 --of 1.2 --swap eps=6,divergent=cone,alpha_deg=15
```

<a id="what-you-give-it"></a>
## Inputs

| You give | Options |
|---|---|
| How far | `eps=` for the new area ratio, `pe_bar=` for an exit pressure, or `length_mm=` for a length |
| Shape of an extension | `shape=conical` carries on at the exit angle, or at `alpha_deg=`. `parabola` continues the bell. `bell` adds a new curved section that ends at `theta_e_deg=` |
| Cooling | `radiation` needs `emissivity=`. `heat_sink` needs `thickness_mm=` and `burn=`. `regen` continues the cooling jacket |
| Wall | `material=IN718` or `CuCrZr`, and `thickness_mm=` |

No emissivity is held for oxidised IN718, so you have to give one. Published reports use 0.85 for a coated wall [@gross1980combustion].

Only IN718 and CuCrZr are offered. The usual materials for extensions, such as niobium C-103 and carbon composites, have no property table here.

## Worked example: a longer nozzle

The demo engine at 40 bar, with a cone that carries on at the exit angle of 9.0° in 1.5 mm IN718.

| | As built, ε 6 | To ε 8 | To ε 12 | To ε 20 |
|---|---:|---:|---:|---:|
| Added length | 0 | 30 mm | 80 mm | 160 mm |
| Added mass | 0 | 0.08 kg | 0.23 kg | 0.55 kg |
| Sea-level thrust | 2,933 N | 2,897 N | 2,774 N | 2,667 N |
| Vacuum Isp | 249.4 s | 254.4 s | 260.5 s | 267.1 s |
| Gives more Isp above | | 3.6 km | 5.8 km | 8.6 km |
| Exit over separation pressure at sea level | 2.72 | 1.83 | 1.06 | 0.54, separated |
| Lowest chamber pressure that flows full at sea level | 16.8 bar | 23.6 bar | 38.1 bar | 68.8 bar |
| Force through the joint, vacuum | | 74 N | 166 N | 268 N |

The extension to 8 costs 1.2 % of the thrust on the ground and is safe to fire there. The one to 12 flows full only just, and separates if the chamber pressure drops below 38 bar during the start. The one to 20 cannot be tested at sea level.

A new bell of the same area ratio is shorter, 100 mm in place of 140 mm at ε 12, and gives 0.5 s more in vacuum.

### Can the wall take it

| Cooling of the extension to ε 12 | Hottest wall |
|---|---|
| Radiation, emissivity 0.85 | 1,804 K. IN718 is limited to 1,255 K, so this does not work |
| Heat sink, 1.5 mm IN718 | 1,739 K after 5 s. It passes 1,255 K after 1.9 s |
| Jacket continued over an extension to ε 8 | 957 K |

An uncooled extension of this engine needs a refractory metal or a composite, or a much shorter burn.

<a id="worked-example-b-swaps-on-the-same-chamber-60-bar-of-15"></a>
## Worked example: other nozzles on the same chamber

| Nozzle | Sea-level thrust | Sea-level Isp | Vacuum Isp | Exit over separation pressure |
|---|---:|---:|---:|---:|
| **As built, bell, ε 6** | **2,933 N** | **226.0 s** | **249.4 s** | **2.72** |
| 15° cone, ε 6 | 2,909 N | 224.2 s | 247.5 s | 2.72 |
| Cut back to ε 4 | 2,884 N | 222.2 s | 237.8 s | 4.83 |
| New throat of 27 mm, ε 6 | 3,365 N | 226.0 s | 249.4 s | 2.72 |

- **The cone** loses thrust because more of its flow leaves at an angle.
- **The cut-back** loses 1.7 % at sea level and lets the engine run down to 10 bar without separating. Cut the jacket with it, and the coolant then enters at the new exit.
- **The larger throat** passes 15 % more flow through the same injector. That needs 5.2 bar more fuel pressure and 2.5 bar more LOx pressure, so check the [Feed stage](../guide/feed.md).

<a id="what-comes-out"></a>
## Results

| Result | What to look for |
|---|---|
| Thrust and Isp against altitude | the altitude where the change starts to pay |
| Exit over separation pressure | at least 1.2 on the ground, the margin of NASA SP-8120 [@nasa1976liquid] |
| Throttle table | the lowest chamber pressure that still flows full. The start passes through it |
| Side load | a sideways force while the flow is separated. UNVALIDATED |
| Joint | wall temperature on each side, pressure step, axial force and bending |
| Wall temperature | against the limit of the material |
| Loss change | the change in divergence, boundary-layer and kinetic loss |

`--euler` also solves the 2-D flow in both nozzles, which takes about 20 s, and compares the two answers.

<a id="which-contours-are-poor-and-what-is-flagged"></a>
## Shapes to avoid

An extension is not the same as a longer bell. The gas at the old exit has already been turned by the old wall. A new wall that bends the wrong way sends a pressure wave across the flow.

| Shape | Problem | Warning |
|---|---|---|
| Cone steeper than the exit angle | the gas expands around a corner, and the wall pressure falls | `SLOPE MISMATCH`, `CONVEX KINK` |
| Cone or bell flatter than the exit angle | the gas is compressed, which thickens the boundary layer and can separate it | `RE-COMPRESSION RISK` |
| Continued parabola | the bell flattens out and cannot reach a large area ratio | error, with the largest one it can reach |
| Extension of a shallow bell | the area grows slowly, so the extension gets long | `existing exit angle is shallow` |
| Cut-back | the wall is still steep where it is cut | `CUT-BACK` |

The default is a cone at the exit angle, which has no kink. SP-8120 found that above an area ratio of 15 a straight extension performs nearly as well as a shaped one.

## Compare several nozzles at once

```bash
bsep extension configs/demo_3kN_40bar.yaml --pc 40 --of 1.2 --pcs 30,40 \
     --option existing=existing --option ext8=extend:eps=8 --option cut4=cut:eps=4
```

This prints Isp against altitude for each option at each chamber pressure and names the best. Add `--flight configs/flight_example.yaml` to average each one along a flight.

<a id="how-the-extension-is-cooled"></a>
<a id="does-it-agree-with-the-2-d-euler-solver"></a>
<a id="hand-checks-all-in-teststest_extensionpy"></a>
## How it works

Thrust follows from the pressure on the added wall, so the thrust coefficient changes by

\[
C_F(\varepsilon_2) - C_F(\varepsilon_1) = \int_{\varepsilon_1}^{\varepsilon_2} \left( \frac{p}{p_c} - \frac{p_a}{p_c} \right) d\varepsilon \tag{1}
\]

The [boundary-layer and kinetic losses](nozzle-losses.md) are worked out again for the longer nozzle. The divergence loss is estimated from the change of the exit angle [@huzel1971design].

\[
\lambda_2 = \lambda_1 + \tfrac{1}{2} \left( \cos \alpha_2 - \cos \alpha_1 \right) \tag{2}
\]

A **radiation-cooled** wall settles where the heat from the gas equals the heat it radiates [@gross1980combustion].

\[
h \, (T_{aw} - T_w) = \sigma \epsilon \, (1 + f_i) \left( T_w^4 - T_{sink}^4 \right) \tag{3}
\]

A **heat-sink** wall warms up through the burn.

\[
\rho \, c_p \, \delta \, \frac{dT}{dt} = h \, (T_{aw} - T) \tag{4}
\]

\(h\) comes from the engine's own [gas-side model](heat-gas-side.md), \(T_{aw}\) is the adiabatic wall temperature, \(\epsilon\) the emissivity, \(\delta\) the wall thickness and \(f_i\) a view factor, taken as 0. The sink is at 0 K unless `T_sink=` is given.

A **continued jacket** runs the [cooling march](regen-cooling.md) again over the longer wall.

Separation uses the Schmucker criterion of the [separation page](nozzle-separation.md).

**Against the 2-D flow solver.** For the extension to ε 12 the [Euler solver](fast-cfd.md) gives a vacuum gain of 5.9 % without losses. The method above gives 5.0 % on the same basis, so it is on the low side here. The pressure step at the joint agrees within 2 %.

Every formula has a hand check in `tests/test_extension.py`.

| Quantity | Hand calculation |
|---|---|
| Thrust gain | the integral of the wall pressure over the added area |
| Force through the joint | \(A_t \, p_c\) times the change in \(C_F\) |
| Altitude of equal thrust | where the ambient pressure equals the mean wall pressure of the added part |
| No extension | the same answer as `bsep fire` |
| Heat-sink wall | \(T = T_{aw} - (T_{aw} - T_0) \, e^{-h t / \rho c_p \delta}\) |
| Larger throat | flow grows with the throat area |

<a id="family-view-and-a-trajectory"></a>
<a id="optimiser"></a>
<a id="leftover-hardware-inputs"></a>
## Related inputs

- **In the optimiser** the variables `@extension.eps`, `@extension.length`, `@extension.alpha_deg` and `@extension.theta_e_deg` vary an extension. See [Studies](optimise.md).
- **A nozzle from CAD** can be fitted with `--swap file=nozzle.dxf,unit=mm`. The DXF has to be an ASCII file with one open profile.
- **On a predicted fire** `bsep fire`, `bsep envelope` and test mode take the same `--extend`, `--cut` and `--swap`.

<a id="limits-and-what-is-missing"></a>
## Not covered

- The flange, bolts and seal of the joint, and heat that flows through it
- Buckling. Below the crossover altitude the air pushes the extension inwards
- Conduction along the extension wall, gas radiation and the silica layer
- Film cooling of an extension
- A measured extension to compare with

<a id="sources"></a>
## References

<!-- references -->
