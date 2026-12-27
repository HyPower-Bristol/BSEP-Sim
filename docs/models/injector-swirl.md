---
stage: injector
facts:
  Predicts: Discharge coefficient, spray angle and film thickness of a swirl element, and the element size for a given flow
  features: [I01, I13]
  Known error: Discharge coefficient 6 to 27 % too high on elements tested with water. Free-surface spray angle 18 to 36° too wide
  Not covered: UNVALIDATED for film thickness, and for the effect of chamber pressure on the spray
  Used in: "[Injector stage](../guide/injector.md), `bsep injector`"
  Code: "`bsep_sim/injector/swirl.py`, tests in `tests/test_injector_swirl.py`"
---
# Swirl element hydraulics

A swirl element spins the liquid so that it leaves as a hollow cone. How much passes depends on how strongly it spins, because the centre of the nozzle is filled with gas. This model gives the flow, the film and the cone from the geometry, and works backwards from a flow to a geometry.

<a id="inviscid-theory"></a>
## Equations

### Without friction

The theory takes the filling of the nozzle that passes the most flow. This form is printed in [@long2003main] and [@bazarov1998liquid].

\[
A = \frac{R_{in} R_n}{n \, r_{in}^2} \cos \beta = \frac{\sqrt 2 \, (1 - \varphi)}{\varphi \sqrt \varphi} \tag{1}
\]

\[
C_d = \varphi \sqrt{\frac{\varphi}{2 - \varphi}}, \qquad h = R_n \left( 1 - \sqrt{1 - \varphi} \right) \tag{2}
\]

The cone has two angles. The first belongs to the liquid at the gas core, which is the widest part [@long2003main]. The second is the mean over the film at the exit [@yoon2018swirl].

\[
\tan \alpha = \sqrt{\frac{2 (1 - \varphi)}{\varphi}} \tag{3}
\]

\[
\tan \alpha_e = \frac{\sqrt 2 \, A \, \varphi_e}{\sqrt{2 - \varphi_e}}, \qquad \varphi_e = \frac{\varphi}{\sqrt{3 - 2\varphi}} \tag{4}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(A\) | geometric characteristic, the strength of the swirl | none | geometry |
| \(\varphi\) | share of the nozzle area filled with liquid | none | Eq. (1) |
| \(C_d\) | discharge coefficient of the whole element | none | result |
| \(h\) | film thickness | m | result |
| \(\alpha\), \(\alpha_e\) | half angle of the cone at the gas core, and at the exit | rad | result |
| \(R_n\) | nozzle radius | m | geometry |
| \(R_{in}\), \(r_{in}\), \(n\) | radius at which the inlets enter, inlet radius, number of inlets | m, m, none | geometry |
| \(\beta\) | tilt of the inlets | rad | geometry |

<a id="viscous-friction-model"></a>
### With friction

Friction at the wall slows the spin, and the inlets and passages lose pressure.

\[
A_{eq} = \frac{R_{in} R_n}{n r_{in}^2 + \frac{\lambda}{2} R_{in} (R_{in} - R_n)}, \qquad C_d = \frac{C_{d,eq}}{\sqrt{1 + \xi \, C_{d,eq}^2 (A R_n/R_{in})^2}}, \qquad \xi = \xi_{in} + \frac{\lambda l_{in}}{2 r_{in}} \tag{5}
\]

\(\lambda\) is the friction factor of a smooth pipe at the inlet Reynolds number \(Re_{in} = 2 \dot m / (\pi \sqrt n \, r_{in} \, \mu)\), and \(l_{in}\) the length of the inlets. The inlet loss \(\xi_{in}\) falls from 0.9 to 0.5 as the passage angle goes from 30° to 90°.

This part was taken from a student design code that cites [@bazarov2004design]. The original equations could not be read.

<a id="back-pressure"></a>
## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| \(Re_{in}\) from 4 × 10³ to 3.4 × 10⁶ | the friction model stops with an error outside |
| Chamber pressure has no effect | in tests up to 4.8 MPa the cone closed from 54 to 38° and the film grew by 15 to 20 % [@kenny2009effect] |
| Liquid only | no boiling in the element. [N2O orifices](injector-n2o.md) have their own model |
| Smooth passages | printed ones are rough |

## Use in the software

The [Injector stage](../guide/injector.md) and `bsep injector` size an element with LOx in the centre and fuel around it. The inner swirler is sized from the cone angle you give with Eq. (3). The outer one is sized around the LOx post. Both are then enlarged until the friction model gives the pressure drop you asked for. The inlets are made longer where the [smallest wall](injector-layout.md#checks) round the swirl chamber needs it.

For your own geometry, use `analyze(geom, rho, dP, mu_visc, model="friction")` from Python.

## Verification

The theory reproduces the identity \(A^2 C_d^2 = 2 (1-\varphi)^2 / (2 - \varphi)\) and the relations printed in both sources. For one published element it gives the \(C_d\) and film of the authors' own calculation, 0.463 and 0.43 mm, within 2.6 %. [@bazarov1998liquid] prints the root in Eq. (2) over \(\varphi\) only, which contradicts its other equations.

<a id="validation-1-kenny-cold-flow-held-out"></a>
<a id="validation-2-e4-cda-held-out"></a>
<a id="validation-3-ahn-lee-2019-single-swirler-cd-held-out"></a>
## Validation

No constant was adjusted to any of these data.

### Discharge coefficient with water

| Element | Measured | Without friction | With friction |
|---|---:|---:|---:|
| Ahn and Lee, element 1, inner | 0.358 | +24 % | +18 to 19 % |
| Ahn and Lee, element 1, outer | 0.0338 | +55 % | +7 to 9 % |
| Ahn and Lee, element 2, inner | 0.377 | +22 % | below the Reynolds range |
| Ahn and Lee, element 2, outer | 0.152 | +63 % | +22 to 27 % |
| Kenny, with three inlets | 0.380 | +25 % | +21 % |

The range in the last column covers inlet lengths of one to four inlet radii. The number of inlets of the Kenny element is not in its source. A drawing shows three, and with two the error would be −4 %.

The model reads high every time. An element built to its size passes too little flow, or needs more pressure. At 20 % too high the pressure drop is 1.56 times the design value. The authors of the first four rows match their data within 5 % with their own version, so a loss is missing here. It cannot be identified without the original equations. The data are described in the [source note](../sources/injector/ahn-yoon-bi-swirl.md).

### Flow area in a fired engine

| BSEP Engine 4 | Measured, mm² | With friction | Error |
|---|---:|---:|---:|
| Fire 3, LOx | 23.0 | 22.2 | −3.2 % |
| Fire 3, IPA | 14.2 | 14.8 | +4.3 % |
| Fire 4, LOx | 22.3 | 22.3 | −0.1 % |
| Fire 4, IPA | 13.7 | 14.8 | +8.0 % |

The dimensions come from a drawing, and the inlet length is assumed. The theory without friction is 54 % too high here. The water tests above are the better guide, because their geometry is known.

### Spray angle

| Element | Measured full angle | Eq. (3), gas core | Eq. (4), exit |
|---|---:|---:|---:|
| Kenny | 53.6° | +36° | +1.1° |
| Ahn, element 1, inner | 65.1° | +28° | −7.2° |
| Ahn, element 1, outer | 126.2° | +18° | −4.8° |

Eq. (4) describes the visible cone. It was adopted after these data had been seen, so this is no independent test of it.

<a id="c-efficiency-of-swirl-coax-and-loxalcohol-injectors-literature-no-model"></a>
## Reported c\* efficiencies

`injector/efficiency.py` holds these published values. Nothing is fitted to them.

| Element and propellants | Chamber pressure | c\* efficiency | Source |
|---|---:|---:|---|
| 40 swirl coaxial, LOx and liquid methane, wide fuel gap | 18 to 26 bar | 90 to 91 % | [@hulka2010performance] |
| The same with a narrow gap | 18 to 26 bar | 95 to 96 % | the same |
| 45 platelet, LOx and ethanol | 13 to 27 bar | 94 to 100 % | [@schoenman1983combustion] |
| 40 triplet, LOx and ethanol. Energy release efficiency from thrust | 14 to 27 bar | 92 to 101 % | the same |

None of these is a swirl element with an alcohol, and none is above 27 bar with an alcohol. The [model that predicts the efficiency](injector-cstar-model.md) failed.

<a id="open-issues"></a>
## What is missing

- The original equations of the friction model
- A measured film thickness
- The effect of chamber pressure

## References

<!-- references -->
