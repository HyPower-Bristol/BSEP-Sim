---
stage: injector
facts:
  Predicts: Where the LOx and fuel sheets of a coaxial swirl element meet, the angle of the joint cone, and how much a machining error changes the flow
  features: [I01, I13]
  Known error: Exit angle of a single sheet within 7.2° of water tests
  Not covered: UNVALIDATED for the angle of merged or mixed sheets. Pulsation and mixing efficiency are not covered
  Used in: "[Injector stage](../guide/injector.md), `bsep injector`"
  Code: "`bsep_sim/injector/coax_swirl.py`, tests in `tests/test_injector_coax_swirl.py`"
moved:
  use-in-the-software: [tolerance]
  which-pressure-drop-is-which: [pressure-drop-and-discharge-coefficient, chugging]
  assumptions-and-valid-range: [not-covered]
---
# Coaxial swirl sheets

A coaxial swirl element sends out two cones, LOx on the inside and fuel around it. This page covers what happens where they meet. The size of each swirler comes from the [swirl element model](injector-swirl.md).

<figure markdown>
![Section along one element and across the fuel inlets, with the LOx post, films, air core and spray sheets labelled](../img/diagrams/injector-element.svg){.diagram}
<figcaption>One element of the demo engine. Its two cones meet outside the element.</figcaption>
</figure>

## Equations

The LOx post can end before the face, which is called a recess. The inner sheet reaches the wall of the fuel nozzle after the distance \(l_c\) [@yoon2018swirl].

\[
l_c = \frac{R_{n,o} - R_{n,i}}{\tan \alpha_i}, \qquad RN = \frac{l_{recess}}{l_c} \tag{1}
\]

Below a recess number \(RN\) of 1 the sheets meet outside the element. Above 1 they meet inside it and leave mixed.

The effect of a machining error is the change of flow at the same pressure drop when one dimension moves by 0.01 mm. The three dimensions are the nozzle bore, the diameter of the inlet holes and the radius at which they enter.

The longest delay between injection and burning for which the element stays free of chug follows from the [chug model](stability.md) with one delay for both sides.

\[
\tau_{max} = \frac{\pi - \arctan(\omega \theta_g)}{\omega}, \qquad \omega \theta_g = \sqrt{K^2 - 1} \tag{2}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(R_{n,i}, R_{n,o}\) | nozzle radius of the LOx and the fuel swirler | m |
| \(\alpha_i\) | half angle of the inner sheet at its exit | rad |
| \(l_{recess}\) | distance from the end of the post to the face | m |
| \(K\) | sum of the chug gains | none |
| \(\theta_g\) | time the gas stays in the chamber | s |

### Cone angles

| Angle in the table | When to use it |
|---|---|
| each sheet at its own exit | a water test of one side alone |
| inner sheet after the fuel nozzle | a LOx-side test of the finished element |
| merged outside | recess number below 1 |
| mixed inside | recess number above 1 |

The last three follow from the balance of momentum of the two sheets. The source uses one liquid. With two densities the mixed sheet takes the sum of the two volume flows.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| The sheets merge completely | sheets that only touch give another angle |
| No pulsation | a coaxial element can pulse by itself [@bazarov1998liquid], and nothing here checks for it |
| The post stays cold | it is heated by the fuel in reality |

## Use in the software

```yaml
injector:
  n_elements: 6
  t_post: 0.5e-3
  layout:
    recess: 1.0e-3        # m
    tolerance: 2.0e-5     # m, on every dimension
```

With a tolerance the page also gives the range of flow, mixture ratio and pressure drop when all errors add up in the worst way. The inlet holes matter most, so hold them tightest.

### Which pressure drop is which

The same flow can be shown with several pressure drops, because the size or the discharge coefficient differs. The output lists them together under `pressure_drops` (`bsep_sim/injector/drops.py`).

| Row | Size | Discharge coefficient | Used for |
|---|---|---|---|
| Design value | none | none | your input. Feed budget, the Stability card and cold flow use it. The chug screen of `bsep injector` uses the next row |
| Listed element, with friction | element table | with friction, or your [measured value](injector-geometry.md) | what the element needs |
| Listed element, no friction | element table | without friction | lower limit |
| First size, with friction | before it is enlarged for friction | with friction | shows why the element was enlarged |

The first two are equal unless you set `resize_to_friction: false`. Then the element is too small for the design value, and a note gives both numbers. The pressure drop grows with \(1/C_d^2\).

The table also shows what each side would need if its discharge coefficient were off by as much as on the elements tested with water. Those errors are described on the [swirl element page](injector-swirl.md#validation).

<a id="checks"></a>
## Verification

| Element 1 of [@yoon2018swirl], water | Source | Software |
|---|---:|---:|
| Inner sheet, full angle | 57.9°, read from the figure to 0.4° | 57.9° |
| Outer sheet | 121.4°, read from the figure to 0.2° | 121.4° |
| Inner sheet through the fuel nozzle | 15.6°, read from the figure to 0.4° | 15.56° |
| Recess at which the sheets just meet inside | 3.6 mm, printed | 3.61 mm |

The effect of a machining error agrees with the exact derivative of the theory without friction.

## Validation

The angles of single sheets are compared with water tests on the [swirl element page](injector-swirl.md#spray-angle). No measured angle of a merged or mixed spray is held.

## References

<!-- references -->
