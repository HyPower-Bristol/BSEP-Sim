---
stage: injector
facts:
  Predicts: Stress in the injector face plate and in the propellant dome under feed pressure, and the thickness they need
  features: [S14]
  Known error: "Against CalculiX, the plate stress is within 3 % and the stress of the domes compared between 3 % low and 7 % high"
  Not covered: UNVALIDATED for a built injector. Heat, welds, bolts and the bending where the dome meets its flange are left out
  Used in: "[Injector stage](../guide/injector.md), [Structure stage](../guide/structure.md), `bsep checks`"
  Code: "`bsep_sim/injector/plate.py`, tests in `tests/test_injector_plate.py`, `tools/validate_injector_plate.py`"
---
# Face plate and dome

The face plate closes the chamber and carries the elements. The dome closes the propellant space behind it. Both have to hold the feed pressure, and the holes take away part of the metal of the plate.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Load

The worst moment is not the fire. While the engine runs, the chamber pushes back and the plate carries only the injector pressure drop. In a leak test, just before ignition, or when the flame goes out with the valves open, the full propellant pressure acts with nothing on the other side.

The pressure is the delivery pressure of the propellant behind the part, or the higher of the two if you do not say which one that is. `structures.meop_g`, the highest pressure you expect in the jacket, takes its place when it is higher. Proof is 1.5 times this pressure against yield, and burst is 2.5 times against tensile strength, as for the [jacket](structures-survival.md) [@nasa2011jsc65828]. Both strengths are taken at the temperature of the part.

## Face plate

A flat round plate of radius \(a\) and thickness \(t\) bends under the pressure \(p\). Its largest stress depends on how the edge is held.

\[
\sigma_{clamped} = \frac{3 p a^2}{4 t^2}, \qquad \sigma_{simple} = \frac{3 (3 + \nu) p a^2}{8 t^2} \tag{1}
\]

The first is at the edge and the second at the centre. A real edge lies between the two. If you leave `edge` blank, the larger stress is used.

The holes leave the share \(e\) of the metal between them. The same force goes through less metal, so the mean stress there is

\[
\sigma = \frac{\sigma_{solid}}{e}, \qquad e = 1 - \frac{d}{s} \tag{2}
\]

with \(d\) the width of a hole and \(s\) the distance to the next one. The software takes \(e\) from the [face layout](injector-layout.md). It draws one circle round every passage of an element and treats it as one hole, which is a lower bound. The igniter port and the pressure port count too, so give them in the layout. Give `ligament_efficiency` to use your own.

The edge of each hole is stressed more than this mean. That does not lower the pressure a ductile plate can hold, but it counts for fatigue, which is not checked. Stiffness matters as well. An injector whose natural frequency meets that of the combustion can flex in time with it, and SP-8089 reports one that buzzed until its dome bolts were put back [@gill1976liquid]. That is not checked here.

## Dome

A dome is flat, or half an ellipsoid of inner radius \(a\) and height \(b\). A flat one is a plate without holes. The wall of the other two carries mostly tension.

\[
\sigma_{crown} = \frac{p a^2}{2 b t}, \qquad \sigma_{meridian} = \frac{p a}{2 t}, \qquad \sigma_{hoop} = \frac{p a}{t} \left(1 - \frac{a^2}{2 b^2}\right) \tag{3}
\]

The last two are at the rim. The stress compared with the strength is the largest difference between two of the three principal stresses, the third being \(-p\) on the inside face.

A dome lower than 0.7 of its radius squeezes its rim inwards and bends. Equation (3) then reads up to 14.5 % low, so the stress is multiplied by 1.17. The step makes a dome just below 0.7 read up to about 15 % high.

## Symbols

| Symbol | Meaning | Unit |
|---|---|---|
| \(a\) | radius of the plate, inner radius of the dome | m |
| \(b\) | inner height of the dome | m |
| \(t\) | thickness | m |
| \(p\) | proof or burst pressure, gauge | Pa |
| \(\nu\) | Poisson's ratio | |
| \(e\) | share of metal between the holes | |

## Assumptions and valid range

- Thin plate theory. A plate thicker than 0.3 of its radius reads **NOT CHECKED**, and so does a dome thicker than 0.1 or lower than half its radius.
- The deflection leaves out shear. It reads 1 to 4 % low at \(t/a\) of 0.1, and up to 15 % low at 0.2.
- A part without `T` or `material` is shown for the start temperature and the liner material, and reads **NOT CHECKED**.
- With an [injector face](heat-injector-face.md) in the design, the hot face that check finds is compared with `T`. A plate entered colder than its hottest face, or with another thickness than the face check has, reads **NOT CHECKED** and names both values. A FAIL stays a FAIL. The real plate is cooler at its back, so the hot face is the safe side for `T`.
- Strength used outside its data does not give a pass. For a printed engine, a part of the liner material has its strength multiplied by the [printed ratio](structures-survival.md). It can fail, and otherwise reads **NOT CHECKED**.
- No thermal stress. A face plate that is hot on one side carries more than this.

## Use in the software

```yaml
structures:
  injector_plate: {radius: 0.031, thickness: 0.009, T: 600, material: IN718_wrought_Haynes}
  injector_dome: {radius: 0.031, thickness: 0.003, height: 0.031, T: 293.15, material: IN718_wrought_Haynes, behind: ox}
```

```bash
bsep checks my_engine.yaml
```

In the app the fields are on the **Plate and dome stress** branch of the Injector stage. **Set the thickness needed** puts in the smallest thickness that holds proof and burst. The four checks are also in the [check list](structures-checks.md) of the Structure stage, so a FAIL fails both stages and is named in the report. An engine without a jacket has these checks too.

## Verification

**By hand.** Demo engine with the plate of the example. The delivery pressure of 72 bar absolute is higher than its `meop_g` of 60 bar, so it counts. Proof is \(1.5 \times 7.099 = 10.65\) MPa. With \(\nu = 0.272\) at 600 K, the simple edge gives \(1.227 \times 10.65 \times (31 / 9)^2 = 155\) MPa in a plate without holes. The six elements stand 18.25 mm apart and each takes a circle of 10.91 mm, so \(e = 0.40\) and the stress is 385 MPa. Yield at 600 K is 1059 MPa, which leaves a margin of 1.75. While firing the plate carries 8 bar and 29 MPa.

The hemisphere of 3 mm carries \(10.65 \times 31 / 6 + 10.65 = 65.7\) MPa at proof. The exact solution of a thick sphere, \(3 p r_o^3 / (2 (r_o^3 - r_i^3))\), gives 66.0 MPa.

**CalculiX 2.21**, axisymmetric bricks with 80 elements along the radius, 10 MPa on parts of 40 mm radius (`data/verification/injector_plate_calculix.csv`, written by `tools/validate_injector_plate.py`):

| Part | \(t/a\) | Formula over CalculiX |
|---|---|---:|
| Plate, clamped edge | 0.05 to 0.3 | 1.000 to 1.024 |
| Plate, simple edge | 0.05 to 0.3 | 1.000 to 1.002 |
| Hemisphere | 0.02 to 0.1 | 0.995 to 1.000 |
| Dome, height 0.7 to 0.9 of the radius | 0.02 to 0.1 | 0.977 to 1.057 |
| Dome, height 0.5 to 0.6, with the factor 1.17 | 0.02 to 0.1 | 1.001 to 1.071 |

## Validation

None. No measured strain or burst pressure of an injector plate or dome is held.

## References

<!-- references -->
