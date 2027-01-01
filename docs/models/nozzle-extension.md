---
stage: extension
facts:
  Decides: Whether to bolt a longer nozzle onto a finished engine, cut its nozzle back, or fit a different one
  features: [T12]
  Gives: Thrust and specific impulse against altitude, separation, side load, wall temperature, mass and the load on the joint
  Command line: "`bsep extension`, and `--extend`, `--cut` and `--swap` on `bsep fire`"
  Known error: Separation and side loads are UNVALIDATED, because no data for small engines are held
  Code: "`bsep_sim/nozzle/extension.py`, `bsep_sim/nozzle/extension_structure.py`, `bsep_sim/materials/extension.py`, tests in `tests/test_extension.py` and `tests/test_extension_structure.py`"
---
# Nozzle extension and swap

This study changes the nozzle of an engine that already exists. The chamber, throat, injector and flow stay as they are, so only what the nozzle does with the gas changes. It answers whether a longer nozzle pays, from what altitude, and whether it can be fired on the ground.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="in-one-paragraph"></a>
<figure markdown>
![Specific impulse against altitude for the demo engine as built and with extensions to area ratios of 8, 12 and 20](../img/figures/extension.svg){.diagram}
<figcaption>The demo engine at 40 bar with three bolt-on cones. Each longer nozzle loses at sea level and wins higher up.</figcaption>
</figure>

## Run it

In the app, stage 11 [Nozzle extension](../guide/extension.md) adds a bolt-on extension. Cut-backs and swaps are on the **Cut-back and swap** branch of the [Nozzle stage](../guide/nozzle.md). From the command line, say how the engine runs and what changes.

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
| Cooling | `radiation` needs `emissivity=`, unless the material has a held value. `heat_sink` needs `thickness_mm=` and `burn=`. `regen` continues the cooling jacket |
| Wall | `material=` one of `IN718`, `CuCrZr`, `C103`, `Ti6Al4V`, `Graphite_ATJS` and `CarbonCarbon`, and `thickness_mm=` |
| Structural checks | `--checks fs_strength=1.25,fs_buckling=1.5,exit_ring=yes` and `--joint n_bolts=12,bolt_circle_mm=85,...` |

Emissivity is held for bare C-103 (0.28 to 0.40) and uncoated carbon-carbon (0.76), and is used when you leave it out. For the other materials you have to give it. Published values are 0.70 for C-103 with a silicide coating ([wall materials](../sources/materials-extension.md)) and 0.85 for a coated wall [@gross1980combustion].

The sources of the wall materials, their temperature spans and their gaps are in [Nozzle extension wall materials](../sources/materials-extension.md). CuCrZr uses a flagged stand-in for its heat capacity. Steel and L-605 are not offered.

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

For IN718 there are two temperatures to watch. Its strength data end at 1,255 K, which is the limit. Its creep and fatigue data end at 1,033 K, and a wall above that needs caution. The temperature check uses the limit only, so read the wall temperature against both.

An uncooled extension of this engine needs a refractory metal or a composite, or a much shorter burn. The Biot number of a heat sink is reported. Above 0.1 its hot face is hotter than the one temperature of the model.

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

## Extensions to area ratios of 10, 15 and 25

The public demo engine (`configs/demo_3kN_40bar.yaml`, 40 bar, area ratio 6) with a tangent-cone extension to area ratio 10, 15 and 25. Both figures hold the divergence loss and leave out the boundary-layer and kinetic losses. `python tools/plot_nozzle_extension.py` prints the numbers.

<figure markdown>
![Isp gain of an extension against altitude](../img/figures/extension-gain.svg){.diagram}
<figcaption>Gain in specific impulse over the nozzle as built, at 40 bar.</figcaption>
</figure>

At sea level every extension costs Isp: 6, 14 and 19 s. It pays above 4.0, 6.2 and 8.8 km. At 40 km the gain is 9.5, 15.9 and 22.9 s. Below the bend in the curves for 15 and 25 the flow in the extension has separated, and the thrust there is the Kalt-Badal estimate (**UNVALIDATED**).

<figure markdown>
![Separation margin on the stand against chamber pressure](../img/figures/extension-separation.svg){.diagram}
<figcaption>Exit wall pressure over the Schmucker separation pressure, at sea level.</figcaption>
</figure>

Below 1 the nozzle separates. The existing nozzle flows full above 16.8 bar. The extensions need 30.8, 49.4 and about 89 bar, so at 40 bar only the one to area ratio 10 can be fired on the stand without separation. The line of the existing nozzle ends where its exit pressure reaches ambient, above which it cannot separate.

## Structural checks

These run when a wall thickness is given. Each check has a margin, which is the limit over the value and its factor, less 1. It reads Pass, Fail or NOT CHECKED. NOT CHECKED means that an input is missing, a load could not be worked out, or the wall is outside the held material data. With no flange given, the joint itself reads NOT CHECKED. The factors on strength, buckling and joint are inputs and default to 1. No standard's factor is assumed.

The checks are UNVALIDATED. No buckling, flange or seal test of an extension is held. The formulas are checked by hand and against independent derivations.

Three load cases are used.

| Case | Wall pressure | Ambient | Side load |
|---|---|---|---|
| vacuum | 1-D, full flow | 0 | none |
| ambient | 1-D up to separation, ambient after it | set value | steady |
| start-up | the separation pressure up to the peak side-load station | set value | peak |

### Force direction

Gas pressure on a diverging wall pushes the extension forward, onto the engine. The joint is then in compression. When ambient pressure is above the wall pressure the force is aft and the bolts carry it. The axial force in the results is positive forward.

### Wall

\[
\sigma_h = \frac{(p_w - p_a) \, r}{t \cos\alpha}, \qquad \sigma_m = \frac{-F \pm 2M/r}{2 \pi r t \cos\alpha} \tag{5}
\]

\(\sigma_h\) is the hoop stress and \(\sigma_m\) the stress along the wall. \(t\) is the thickness, \(\alpha\) the half angle of the wall, and \(F\) and \(M\) are the force and moment aft of the station. Metals use von Mises against yield at the wall temperature. Graphite and carbon-carbon use the largest tension and compression against their ultimate strengths.

### Buckling

NASA SP-8019 [@seide1968cones] for a truncated cone of half angle \(\alpha\), thickness \(t\) and radii \(r_1\) and \(r_2\):

| Load | Critical value | Source and range |
|---|---|---|
| axial | \(0.33 \, \dfrac{2 \pi E t^2 \cos^2\alpha}{\sqrt{3 (1 - \nu^2)}}\) | Eqs. 1 and 2, 10 to 75° |
| bending | \(0.41 \, \dfrac{\pi r_1 E t^2 \cos^2\alpha}{\sqrt{3 (1 - \nu^2)}}\) | Eqs. 5 and 6, 10 to 60° |
| external pressure | \(0.75 \, \dfrac{0.92 \, E}{(L/\rho) (\rho/t)^{2.5}}\) | Eqs. 7 and 8, \(L\) the slant length, \(\rho\) the mean radius of curvature |

The check adds the three load ratios. SP-8019 gives this straight line for axial load with bending (Eq. 17) and for axial load with pressure (Eq. 19). Using it for all three together is an extension made here. Below 10° the axial and bending factors are those of the equivalent cylinder (SP-8007 [@nasa1968buckling] Eqs. 45 and 47, with data for r/t up to 1500).

The pressure formula needs both ends held round. Tick the exit ring only when a stiffening ring is fitted. Without it the oval collapse of a long tube is used (SP-8007 Eq. 19), which is a lower bound for any length. The modulus is taken at the hottest station. Plasticity is not included, so read this check with the wall strength.

### Flange

The bolt load \(P_b\) is that of a rigid flange with \(n\) bolts on the circle \(D\). \(F\) includes the wall pressure acting on the face inside the seal. The preload stress changes with temperature by \(\Delta\sigma_b\), for a rigid joint with free thermal strains \(\epsilon\).

\[
P_b = \frac{F}{n} + \frac{4 M}{n D}, \qquad \Delta\sigma_b = E_b \left( \epsilon_{flange} - \epsilon_{bolt} \right), \qquad \sigma_{ring} = \frac{Y M_r}{h^2 B} \tag{6}
\]

The checks are the bolt stress against its proof strength, and the clamp stress left against the external load plus the gasket load. The third is the hoop bending stress \(\sigma_{ring}\) of a loose ring flange of thickness \(h\) and bore \(B\). \(M_r\) is the moment of two loads about the bolt circle, with the factor \(Y\) of ASME VIII-1 Appendix 2. The outside load \(n P_b\) pulls at the bore, half of \(D - B\) from the bolts, and the preload presses at the seal, half of \(D\) less the seal diameter from them. Without a preload none of the three is checked, since the outside load is a small part of the bolt stress. Without a seal load the separation is not checked. Give 0 for a seal that needs none.

### Seal

The seal temperature against the limit you give. The seating load is part of the separation check. Leakage is not calculated.

| Quantity | Independent check | Test (`tests/test_extension_structure.py`) |
|---|---|---|
| cone buckling | hand values for a 20° cone | `test_cone_buckling_hand_calculation` |
| small angle | the classical cylinder load \(2 \pi E t^2 / \sqrt{3 (1 - \nu^2)}\) | `test_shallow_cone_uses_the_equivalent_cylinder` |
| no exit ring | long tube, \(E (t/r)^3 / (4 (1 - \nu^2))\) | `test_buckling_without_a_ring_is_the_long_tube_value` |
| force and its direction | \(p \, \pi (r_2^2 - r_1^2)\) | `test_wall_force_sign_and_balance_on_a_cone` |
| flange factor Y | annular plate theory, both edges free, within 0.2 % at K = 1.2, 1.5 and 2 | `test_flange_factor_from_plate_theory` |
| bolt load | sum over the bolts, \(M y / \sum y^2\) | `test_bolt_tension_matches_the_bolt_by_bolt_sum` |
| preload change | strains of the two tables by hand | `test_joint_thermal_preload_and_separation` |
| whole chain | vacuum joint force equals the thrust-coefficient integral, wall heat balance closes | `test_extension_of_the_demo_engine_end_to_end` |

Not included: thermal stress at the joint, conduction into the flange, creep, oxidation, vibration, vehicle acceleration, and the bending of the shell where it meets the flange.

<a id="what-comes-out"></a>
With `bolt_angles` or `bolt_offset` set, each bolt is worked out as part of an elastic bolt group on a rigid flange. The load of bolt i is F/n + F (r_i · I⁻¹ (−c)) + M |I⁻¹ r_i|, where c is the centre of the group from the thrust axis, r_i the bolt from that centre and I the sum of r_i r_iᵀ. Even, centred bolts give F/n + 4 M/(n D). The flange ring formula assumes even spacing, so for these patterns the flange row reads NOT CHECKED. No measured bolt loads have been compared: UNVALIDATED.

## Results

| Result | What to look for |
|---|---|
| Thrust and Isp against altitude | the altitude where the change starts to pay |
| Exit over separation pressure | at least 1.2 on the ground, the margin of NASA SP-8120 [@nasa1976liquid] |
| Throttle table | the lowest chamber pressure that still flows full. The start passes through it |
| Side load | a sideways force while the flow is separated. UNVALIDATED |
| Joint | wall temperature on each side, pressure step, axial force and bending |
| Wall temperature | against the limit of the material |
| Creep and fatigue data | for IN718, whether the wall is colder than 1,033 K. The creep, rupture and fatigue data end there. A hotter wall reads **not checked**, although its strength is held up to 1,255 K |
| Loss change | the change in divergence, boundary-layer and kinetic loss |

For IN718 the limit is 1,255 K, where the strength data end. Creep and fatigue data end at 1,033 K already. The extension check gives no warning between the two, so read a wall above 1,033 K as **not checked** for creep and life.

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

- Heat that flows through the flange, thermal stress at the joint, creep, oxidation and vibration
- Leakage of the seal
- Conduction along the extension wall, gas radiation and the silica layer
- Film cooling of an extension
- A measured extension to compare with

<a id="sources"></a>
## References

<!-- references -->
