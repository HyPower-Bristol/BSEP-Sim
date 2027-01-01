---
stage: structure
facts:
  Predicts: Stress in the cooled wall at each station, how close it is to yield, and the number of fires to failure where the data allow it
  features: [S01, S03]
  Known error: Not known for the stress. Fatigue life within a factor of 2.3 on wrought IN718 at room temperature
  Not covered: UNVALIDATED for a printed IN718 chamber. No stress, strain or life of one has been measured
  Used in: "[Structure stage](../guide/structure.md), `bsep run` with a `structures` block"
  Code: "`bsep_sim/structures/` in `chamber_wall.py`, `life.py`, `allowables.py` and `station.py`, tests in `tests/test_structures_*.py`"
moved:
  assumptions-and-valid-range: [5-open-issues]
  use-in-the-software: [4-station-convenience-function-stationpy]
---
# Chamber wall stress and life

The hot face of a cooled wall wants to expand by more than one percent, and the cold closeout does not let it. The stress that results is far above yield in most engines. The wall survives because it yields a little and stays in place. This page covers the stress, the check for repeated yielding and the life. [Proof, burst, buckling and creep](structures-survival.md) have their own page.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<figure markdown>
![Section through the liner, two channels and the closeout with the loads on each part](../img/diagrams/wall-loads.svg){.diagram}
<figcaption>The parts of the wall and what loads them.</figcaption>
</figure>

<a id="stress-screen"></a>
<a id="1-elastic-stress-screen-chamber_wallpy"></a>
## Stress

### Equations

**Pressure.** The liner between two ribs acts as a beam clamped at both ends [@porowski1981development].

\[
\sigma_b = \frac{\Delta p \, l^2}{2 t^2} \; \text{at the rib}, \qquad \sigma_b = \frac{\Delta p \, l^2}{4 t^2} \; \text{midway}, \qquad \sigma_{rib} = \Delta p \, \frac{l + w}{w} \tag{1}
\]

**Temperature difference through the liner** [@huzel1971design].

\[
\sigma_{th} = \frac{E \alpha \, (T_{wg} - T_{wc})}{2 (1 - \nu)} \tag{2}
\]

**Restraint by the closeout.** Liner, ribs and closeout must stretch together. Their common strain is the mean of the free strains, weighted by area.

\[
\varepsilon_0 = \frac{\sum A_i \varepsilon_i}{\sum A_i}, \qquad \sigma_{mm} = \frac{E}{1 - \nu} (\varepsilon_0 - \varepsilon_{liner}) \tag{3}
\]

This term is usually the largest. It is left out if no closeout thickness is given, and the stress at the hot face is then three to four times too low.

**Together.** The von Mises stress is worked out at the hot and the cold face, at the rib and midway. The largest is compared with the yield strength at the temperature of that face.

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(\Delta p\) | coolant less gas pressure | Pa | cooling march, 1-D gas flow |
| \(l, w, t\) | channel width, rib width, liner thickness | m | design |
| \(T_{wg}\) | hottest metal of the hot face | K | [wall section](heat-wall-section.md#which-checks-use-the-hotter-wall), never below the cooling march |
| \(T_{wc}\) | wall temperature on the coolant side | K | [cooling march](regen-cooling.md) |
| \(E, \nu, \alpha\) | modulus, Poisson's ratio, expansion | Pa, none, 1/K | material tables |
| \(\varepsilon_i, A_i\) | free thermal strain and section area of each part | none, m² | temperatures, design |

### Repeated yielding

| Check | Meaning |
|---|---|
| Yield factor | yield strength over the elastic stress at the hot face |
| Melan ratio | the elastic stress over the sum of the yield strengths hot and cold. Above 1 the hot face yields again on every start and stop |
| Shakedown ratio | the same for the mean strain of the liner. Above 1 it takes plastic strain on each fire |
| Bree diagram | whether the wall stays elastic, settles, cycles or grows [@bree1967elastic] |

<figure markdown>
![Every station of the demo engine on the Bree diagram, with the throat ringed](../img/app/structure-bree.webp)
<figcaption>The Bree diagram of the demo engine. Near the throat the wall yields back and forth.</figcaption>
</figure>

<a id="life"></a>
<a id="3-life-screening-lifepy"></a>
<a id="31-universal-slopes-fatigue-only"></a>
## Life

**Fatigue.** The universal slopes method gives the number of cycles \(N\) from the strain range [@nachtigall1974strain].

\[
\Delta \varepsilon = 3.5 \, \frac{S_u}{E} \, N^{-0.12} + D^{0.6} N^{-0.6}, \qquad D = \ln \frac{100}{100 - RA} \tag{4}
\]

\(S_u\) is the tensile strength and \(RA\) the reduction of area in percent. Without a reduction of area no life is given. The Haynes data that the demo engine uses have none.

<a id="32-cr-165585-ligament-procedure-ratcheting-thinning-fatigue"></a>
**Thinning.** If the liner strains plastically on every fire it bulges and gets thinner in the middle until it tears. The procedure of [@porowski1981development] follows that. It was made for copper chambers, and two of its constants are fitted to copper.

If the strain stays inside the elastic range, only fatigue counts.

<a id="allowables"></a>
<a id="2-in718-properties-allowablespy"></a>
## Material data for IN718

Each table belongs to one named condition, and conditions are never mixed. Outside its temperatures the stress screen gives no result and says so. The [proof and burst checks](structures-survival.md) keep the value at the end of the table and mark it. Liners from the material library are extrapolated and marked.

| Property | Condition in the config | Source | Range |
|---|---|---|---|
| Strength | `wrought_Haynes_plate`, `wrought_Haynes_sheet` | Haynes data sheet H-3055D | to 1,255 K. No reduction of area |
| Strength | `wrought_SM_T19`, the default, and `wrought_SM_T20` | Special Metals data sheet | to 1,089 K and 978 K |
| Strength | `lpbf_AB_Li2024`, `lpbf_ST_Li2024`, `lpbf_STDA_Li2024` | [@li2024lpbf718ht], printed, three heat treatments | 298 and 923 K only |
| Modulus | `wrought_SM_T4` | Special Metals data sheet | to 1,366 K |
| Modulus | `wrought_BAM`, `lpbf_BAM_V`, `_D`, `_H` | [@rehmer2025bam718], printed in three directions | to 1,073 K |
| Expansion | `wrought_SM_T5`, the default | Special Metals data sheet | to 1,033 K |
| Expansion | `wrought_Haynes` | Haynes data sheet | to 1,173 K |

- Between 1,033 and 1,144 K the Haynes yield strength falls from 723 to 236 MPa with no value between. The straight line used there is a guess.
- Printed IN718 is about 21 % stiffer across the build direction than along it.
- No expansion or reduction of area is held for printed IN718.

Any other liner uses its entry in the [material library](../guide/material.md#the-library).

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Elastic stress | it shows how hard the wall is strained. The real stress stops near yield |
| The closeout is at the coolant temperature | true in steady firing. During the start it is colder |
| Each fire starts from an even temperature | the chill before the start is not covered |
| The bending strain at the hot face is not added to the fatigue strain | the life may be too long |
| Eq. (4) has data from 61 to 170,000 cycles | lives outside are marked as extrapolated |
| Copper constants in the thinning procedure | it cannot support a life for IN718 |

## Use in the software

```yaml
structures:
  closeout_thickness: 1.5e-3
  tensile_condition: wrought_Haynes_plate
  modulus_condition: wrought_SM_T4
  expansion_condition: wrought_Haynes
  skip_life_without_ra: true
  required_sf_yield: 1.0       # optional
  required_cycles: 10          # optional
```

`bsep run` reports the lowest yield factor, the largest Melan and shakedown ratios and the shortest life, with their positions. From Python, `structures.station.assess_stations` gives every term at every station.

## Verification

| Check | Result |
|---|---|
| Hoop, beam, rib and von Mises formulas | equal to the closed forms |
| Restraint | zero for an even temperature, and exact with two parts |
| Two worked examples of [@porowski1981development] | 103.4 cycles to tearing against 103 printed, and a life of 834 against 835 |
| Its printed computer listing | equal to all printed digits at four cycles |

## Validation

### Fatigue

[@nachtigall1974strain] tested wrought IN718 under controlled strain. These data were kept apart, and the constants are the published ones.

| Temperature | Tests | Predicted over measured life, geometric mean | Range |
|---|---:|---:|---|
| 300 K | 12 | 0.95 | 0.5 to 2.2 |
| 78 K | 5 | 0.50 | 0.3 to 0.65 |
| 4 K | 4 | 0.29 | 0.22 to 0.35 |

No test covers 600 to 1,100 K, where a chamber wall works.

### Thinning

| Copper alloy | Predicted fires | Fired cylinders | Measured median |
|---|---:|---:|---:|
| OFHC | 103 | 11 | 177 |
| NARloy-Z | 839 | 3 | 679 |

The measured lives are from [@quentmeyer1977experimental]. The authors of the method knew them, so the comparison is not independent. The inputs are the authors' own. The life of cylinder 42 (OFHC) reads as 56 or 58 fires in the scan, and 56 is used here. With 58 the ratio for that cylinder is 1.78 in place of 1.85, and no median changes.

## What is missing

- Fatigue tests of printed IN718 between 300 and 900 K. These would help most
- Any measured strain or life of an IN718 chamber
- Growth of the wall over many fires. The [plastic study](../verification/cyclic-fea.md) looks at three

## References

<!-- references -->
