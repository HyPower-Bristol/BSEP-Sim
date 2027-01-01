---
stage: cooling
facts:
  Predicts: How much a rough hot wall raises the heat flux
  features: [H07]
  Known error: Mean of 7 % high on heated-air data at high pressure. Up to 24 % high at the throat and 23 % low in the convergent
  Not covered: UNVALIDATED for combustion gas. Not for design numbers
  Used in: "[Cooling stage](../guide/cooling.md), Hot-wall roughness. Config `gas_side.roughness`, off by default"
  Code: "`bsep_sim/heat/roughness.py`, tests in `tests/test_heat_survival.py`"
---
# Hot-wall roughness

A printed wall is rough. Where the bumps are taller than the slow layer next to the wall, they stir the gas and let more heat through. This option multiplies the [gas-side heat flux](heat-gas-side.md) by a factor for that. The roughness of the cooling channels is a separate input on the Cooling stage.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="model"></a>
## Equations

\[
F = \frac{h_{rough}}{h_{smooth}} = \left( \frac{f_{rough}}{f_{smooth}} \right)^{n}, \qquad n = 0.68 \, Pr^{0.215} \tag{1}
\]

The friction factors come from the Colebrook equation [@colebrook1939turbulent] for a pipe as wide as the nozzle at that station. Their ratio is capped at 4.

\[
k_s^+ = \frac{k_s}{D} \, Re_D \sqrt{\frac{f_{rough}}{8}} \tag{2}
\]

A profile height is turned into a sand-grain height with [@flack2010review].

\[
k_s = 4.43 \, k_{rms} (1 + Sk)^{1.37}, \qquad k_{rms} = \sqrt{\pi/2} \; Ra \tag{3}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(F\) | factor on the heat transfer coefficient | none | result |
| \(f\) | Darcy friction factor | none | Colebrook equation |
| \(Pr\) | Prandtl number at the stagnation state | none | CEA |
| \(k_s\) | sand-grain height that gives the same friction | m | input, or Eq. (3) |
| \(k_s^+\) | that height over the thickness scale of the wall layer | none | Eq. (2) |
| \(Re_D\), \(D\) | Reynolds number on the local diameter, and that diameter | none, m | 1-D flow, contour |
| \(k_{rms}\), \(Ra\), \(Sk\) | root-mean-square height, mean height, skewness | m, m, none | input |

<a id="smooth-criterion-smooth_below"></a>
### When the wall counts as smooth

| `smooth_below` | Smooth below | Source |
|---|---|---|
| `nikuradse_5`, the default | \(k_s^+ = 5\) | textbook limit |
| `boldman_20` | \(k_s^+ = 20\) | [@reshotko1970effects] |
| `none` | never | Eq. (1) alone |

The factor jumps from 1 at the limit you choose. The authors of the second one call it "not well defined".

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Friction and heat transfer as in a pipe | a nozzle accelerates the gas, which thins the layer |
| Eq. (1) is a textbook form, named after Norris | his paper of 1971 could not be read |
| Eq. (3) for heights of 2.5 to 26 µm | it was up to 113 % too high at the small end and 28 % too low at the large end |
| Skewness of 0 unless given | not known for printed walls |
| No laminar flow | rough walls trip a laminar layer, and the measured heat flux then rises 3 to 4 times |
| The roughness stays as it was built | copper chambers have been seen to take 12 to 24 % more heat as they age |

<a id="inputs"></a>
<a id="outputs"></a>
## Use in the software

```yaml
gas_side:
  roughness:
    ra: 10.0e-6                # or ks, or k_rms, in m
    skewness: 0.0
    smooth_below: nikuradse_5
    finished_from: -0.02       # x in m. This part is treated as smooth
    finished_to: exit
```

The demo engine has a smooth wall unless you add this block. A rough wall gives

| Sand-grain height | Factor at the throat | Peak hot wall | Jacket outlet |
|---|---:|---:|---:|
| Smooth | 1.00 | 1,163 K | 404 K |
| 10 µm | 1.21 | 1,205 K | 406 K |
| 25 µm | 1.36 | 1,227 K | 412 K |
| 50 µm | 1.50 | 1,245 K | 416 K |

The summary gives the factor at the throat and its largest value as `gas_rough_F_throat` and `gas_rough_F_max`.

<a id="hand-calculation-and-what-the-numbers-do-and-do-not-show"></a>
## Verification

The factor at the throat agrees within 1 % with one worked out by hand from the explicit friction formula of Haaland.

<a id="validation-against-boldman-1970-tn-d-5887-held-out"></a>
## Validation

[@boldman1970heat] measured the same nozzle smooth and rough, with heated air and heights of 3.0, 4.4 and 8.3 µm. Nothing in the model was set from these data. At 300 psia, the case closest to a rocket:

| Part of the nozzle | Predicted over measured factor | Range |
|---|---:|---:|
| Convergent inlet | 0.88 | 0.57 to 1.19 |
| Rest of the convergent | 0.77 | 0.63 to 0.91 |
| Throat | 1.24 | 1.08 to 1.34 |
| Divergent | 1.24 | 1.04 to 1.37 |
| **All** | **1.07** | |

The model gives too much effect where the gas is fast and too little where it is slow. At 30 and 75 psia it fails, because roughness turns the layer turbulent there and the measured factor reaches 3.7 against 1.4 predicted.

The choice of smooth limit changes the overall mean by 0.03.

## References

<!-- references -->
