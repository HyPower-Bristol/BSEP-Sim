---
stage: injector
facts:
  Predicts: Hole and gap sizes, mixing criterion, spray angle and drop size of impinging, showerhead, coaxial and pintle elements
  features: [I09]
  Known error: Not known. The relations agree with a hand calculation, and no element of these types has been compared with a test
  Not covered: UNVALIDATED for these propellants. Mixing efficiency, vaporisation and heat to the face are left out
  Used in: "[Injector stage](../guide/injector.md), `bsep injector`. Config `injector.type`"
  Code: "`bsep_sim/injector/types.py`, `bsep_sim/injector/elements.py`, tests in `tests/test_injector_types.py`"
moved:
  assumptions-and-valid-range: [limits-of-validity]
  verification: [hand-calculation]
  limits: [two-checks-to-know, not-covered]
  use-in-the-software: [orientation-on-the-face]
---
# Injector element types

The default element is the [coaxial swirl element](injector-swirl.md). Nine other types can be sized in its place, with the same flows and pressure drops.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

| `type` | Oxidiser | Fuel |
|---|---|---|
| `like_doublet`, `like_triplet` | 2 or 3 jets that meet at one point | the same, at a second point |
| `unlike_doublet` | one jet | one jet, and both meet |
| `unlike_triplet`, `unlike_pentad` | 2 or 4 outer jets, or the centre jet | the other. `outer` names the one outside |
| `showerhead` | straight holes | straight holes |
| `shear_coax` | round hole in the middle | ring around it |
| `single_swirl` | swirler in the middle | ring around it |
| `simplex_swirl` | swirler | a second swirler beside it |
| `pintle` | slots, holes or a gap that send it outwards | ring along the pintle |

For `shear_coax` and `pintle`, `center: fuel` swaps the two.

<a id="sizing"></a>
## Sizing

Each passage passes its design flow at the pressure drop of the [feed block](../guide/feed.md) [@huzel1971design].

\[
\dot m = C_d A \sqrt{2 \rho \, \Delta p} \tag{1}
\]

A gas uses the real-gas flow of the [orifice model](injector-orifice.md), nitrous oxide the [boiling models](injector-n2o.md), and a swirler the [swirl model](injector-swirl.md). \(C_d\) is an input. For round holes you can give the length over diameter instead. Slots and rings always need a value.

A swirler fed with a gas or nitrous oxide is refused. So is alcohol above its critical temperature.

## Mixing

Unlike jets mix best when their momentum is balanced [@elverum1959criteria]. The software gives each element's value over its best value.

| Element | Criterion | Best value |
|---|---|---|
| Unlike doublet | \(\dfrac{\rho_1 V_1^2}{\rho_2 V_2^2} \left( \dfrac{A_1}{A_2} \right)^{0.5}\) | 1 |
| Unlike triplet | \(\dfrac{\rho_1 V_1^2}{\rho_2 V_2^2} \left( \dfrac{2 A_1}{A_2} \right)^{0.25}\) | 0.66 at 60°, 0.42 at 90° |
| Unlike pentad | \(\dfrac{\rho_1 V_1^2}{\rho_2 V_2^2} \left( \dfrac{4 A_1}{A_2} \right)^{0.75}\) | 2.90 at 60°, 2.75 at 90° |

Stream 1 is the outer one. The result also gives the mixture ratio at which the holes mix best, and the fuel pressure drop that would meet the criterion at your mixture ratio. A second criterion from [@gill1976liquid] is shown beside it.

For a gas around a liquid the group of [@burick1972space] is used. For a slotted pintle the balance of [@gill1976liquid] is worked out. It holds a length whose source could not be read, so it sets no target. No relation is held for like jets or a showerhead.

## Spray

Two jets that meet leave together at the angle \(\beta\).

\[
\tan \beta = \frac{\sum \dot m V \sin \alpha}{\sum \dot m V \cos \alpha} \tag{2}
\]

The software chooses the angles of an unlike doublet so that \(\beta\) is zero, unless you give them.

The drop size of a like doublet is

\[
D = \frac{1.6 \times 10^5 \, d^{0.57}}{V} \, K \, (1.44 - 0.00734 \, \theta), \qquad K = \left[ \frac{\mu \sigma / \rho}{(\mu \sigma / \rho)_{wax}} \right]^{0.25} \tag{3}
\]

with \(D\) in µm, \(d\) in inches and \(V\) in ft/s [@gill1976liquid]. It comes from tests with hot wax [@zajac1972correlation]. A similar relation gives the fuel drops of an unlike doublet at 60°. The cone of a single swirl element follows [@strakey1999mixing].

| Symbol | Meaning | Unit |
|---|---|---|
| \(\dot m, \rho, V, A\) | flow, density, speed and area of a stream | kg/s, kg/m³, m/s, m² |
| \(C_d, \Delta p\) | discharge coefficient, pressure drop | none, Pa |
| \(\alpha, \theta\) | angle of a jet to the axis, angle between two jets | ° |
| \(D, d\) | drop size that halves the mass, hole diameter | µm, in |
| \(\mu, \sigma\) | viscosity, surface tension | Pa s, N/m |

## Assumptions and valid range

The result is marked when an element leaves the range of the tests.

| Quantity | Tested or advised range |
|---|---|
| Ratio of the two densities | 0.54 to 1.85 |
| Centre area over outer area | triplet 0.3 to 1.0, pentad 0.25 to 0.75 |
| Ratio of the holes in a doublet | up to 1.5 |
| Angle between the jets | 60° advised. Above 90° the face got hot |
| Free length of a jet | at most 5 to 7 diameters |
| Recess of a coaxial post | at most one bore |
| \(\Delta p / p_c\) against chug | like 15 to 25 %, unlike 10 to 15 %, coaxial 5 % |

The mixing tests used jets from long pipes. Short drilled holes behave differently. The source advises against unlike elements next to the chamber wall.

## Use in the software

```yaml
injector:
  type: unlike_triplet
  n_elements: 6
  element: {cd_ox: 0.75, cd_fuel: 0.75, outer: ox, included_angle_deg: 60}
```

```bash
bsep injector my_engine.yaml --svg my_injector.svg
```

This prints the sizes and draws the element and the face. In the app, choose the type on the Injector stage. It opens with start values, and the page names the ones you have not changed. If the elements do not fit the face, the start values are changed until they do, and the page says which: a longer fuel inlet arm on a bi-swirl element, a shorter free jet (SP-8089 allows no more than 5 to 7 hole diameters) or a 90° angle on impinging jets, then the number of elements. If nothing fits, the page names the check that fails and what would clear it. `bsep_sim/injector/start.py` does this.

The demo engine with other elements, at 8 bar on both sides and \(C_d\) of 0.75:

| Element | Number | LOx holes | Fuel holes | Mixing over its best value |
|---|---:|---:|---:|---:|
| Unlike doublet | 4 | 2.67 mm | 2.79 mm | 0.96 |
| Unlike triplet | 6 | 1.54 mm | 2.28 mm | 1.48 |
| Unlike pentad | 4 | 1.34 mm | 2.79 mm | 0.32 |
| Like doublet | 4 | 1.89 mm | 1.97 mm | no criterion |
| Showerhead | 6 | 2.18 mm | 2.28 mm | no criterion |

Only the doublet is close to its best mixing. The triplet would need a fuel pressure drop of 0.31 of the chamber pressure.

## Verification

A separate script works every type out by hand without the injector code. All sizes, criteria and angles agree to the printed digits.

```bash
python tools/injector_types_handcalc.py
```

**Unlike doublet, LOx side.** One of four elements passes 0.18047 kg/s of LOx at 1,151 kg/m³ and 8 bar. The jet has \(\sqrt{2 \times 1151.4 \times 8 \times 10^5} = 42{,}920\) kg/(m² s) and the hole is \(\sqrt{4 \times 0.18047 / (\pi \times 0.75 \times 42{,}920)} = 2.67\) mm.

**Published example.** Sample calculation 4-8 of [@huzel1971design], with 1,400 holes on each side, comes out within 1 %.

## Validation

None. These checks show that the relations are applied as printed. They do not show how well a real element mixes, so test it with water.

## Limits

- The [c\* model](injector-cstar-model.md) covers the coaxial swirl element only.
- `resize_to_friction: false` leaves a swirler at the size without friction. It then needs more pressure than the design value, and a note gives the amount.
- The post of a single swirl element is as long as its nozzle. A longer ring runs into the swirl chamber and fails the build check.
- Fuel with water is refused, because its density is not held.
- The [CAD parts](cad-parts.md) draw the coaxial swirl element only.

## References

<!-- references -->
