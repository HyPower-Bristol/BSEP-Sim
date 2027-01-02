---
stage: structure
facts:
  Predicts: How far the printed bore ends up from the drawn one after the cut from the build plate, and the stress left in the wall before the first fire
  features: [S18]
  Known error: Not known. No measured distortion of a printed chamber is held
  Not covered: UNVALIDATED. The strain of your print is an input. Without it the numbers are an estimate and nothing passes
  Used in: "`bsep printstrain`, the Print distortion branch of the Structure stage"
  Code: "`bsep_sim/structures/print_strain.py`, tests in `tests/test_structures_print_strain.py`"
---
# Print distortion and residual stress

A printed layer shrinks as it cools, and the metal below holds it back. The chamber therefore comes off the build plate with a slightly smaller bore and with stress in the wall. This model gives both from one number, the inherent strain of your machine.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Method

The wall is built up in layers. Each new layer sits at its drawn place, wants to shrink by the inherent strain \(\varepsilon^*\) and is held by the layers below, which move a little in turn. The build plate does not move. At the end the part is cut off, and the reaction of the plate goes away. This is the order of steps of [@silva2020geometric], with a given strain in place of a calculated laser path.

The solution is elastic, with finite elements of second order in a section through the axis. The wall is three rings: liner, ribs with channels, and closeout. The ribs carry load up and through the wall in proportion to their share of the pitch, and none around it.

For a long thin cylinder of radius \(R\) and thickness \(t\) the sum over all layers can be written down with shell theory. A distance \(s\) below the top edge the wall has moved by

\[
w(s) = R \, \varepsilon^* \left[ 1 - e^{-\beta s} (\cos \beta s - \sin \beta s) \right], \qquad \beta = \frac{[3 (1 - \nu^2)]^{1/4}}{\sqrt{R t}} \tag{1}
\]

Far from the ends the cylinder shrinks by \(R \varepsilon^*\). The last layers have nothing above them that pulls, so the top edge stays where it was drawn. The same sum gives a bending stress in the wall along the axis,

\[
\sigma = \pm \frac{3 E t \varepsilon^*}{\beta^2 R \, t^2} = \pm \sqrt{\frac{3}{1 - \nu^2}} \, E \varepsilon^* \tag{2}
\]

tension on one face and compression on the other.

| Symbol | Meaning | Unit |
|---|---|---|
| \(\varepsilon^*\) | inherent strain in the plane of a layer, negative for shrinking | none |
| \(\nu, E\) | Poisson's ratio and modulus of the wall as printed | none, Pa |

### The strain

It depends on the machine, the laser settings and the treatment. Print a coupon, cut it from the plate, measure how far it moves, and find the strain that gives the same movement in a model of the coupon. No value for IN718 was found in a source that could be opened.

Without your value the program takes the strain that makes a layer pull with its as-built yield strength when it is held in both directions,

\[
\varepsilon^* = - \frac{(1 - \nu) \, S_y}{E} \tag{3}
\]

which is −0.23 % for IN718 as printed. That is a size to start from. The real one can be smaller or larger.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Elastic | in the examples the bending stress is above the as-built yield strength. The wall then yields, moves somewhat differently and keeps less stress. The check reads NOT CHECKED |
| One strain for the whole part | thin ribs and thick flanges cool differently |
| No support structures, no flange, no plate bending | the lowest few millimetres are not reliable |
| Smeared ribs, no helix | the roofs of the channels do not show |
| The movement uses layers of up to 1.6 mm, at two heights, carried on to zero | the difference is printed as the numerical error. A movement that is under the tolerance by less than this error reads NOT CHECKED |
| The stress uses layers of 0.04 mm at the station and thicker ones further away | within 4 % of a run with thin layers everywhere |
| No heat treatment | a stress relief takes most of the stress away, and this model does not say how much |

## Use in the software

```yaml
structures:
  print_strain:
    strain: -3.0e-3       # from your coupon
    along: 0.0            # in the direction of the print
    tolerance: 0.10e-3    # largest movement of the bore that you accept, m
```

```bash
bsep printstrain configs/demo_3kN_40bar.yaml --strain -0.003 --tolerance 0.1 --fires 3
```

The print direction is `cooling.0.build`. In the app the card "Print distortion", on the branch of the same name of the Structure stage, has fields for the strain and the tolerance. It reads NOT CHECKED until you give both. The check fails when the bore moves more than the tolerance. It passes only with your strain, your tolerance and a stress below the yield strength.

These cases also read NOT CHECKED: a strain of 0, a wall with more than one cooling circuit, because only the first is calculated, and a liner whose strength is held for treated metal only, such as GRCop-84.

The demo engine, printed with the nozzle up:

| Inherent strain | Throat radius, 12.63 mm | Throat area | Largest movement of the bore |
|---|---:|---:|---:|
| −0.23 %, estimate | −0.030 mm | −0.5 % | −0.10 mm |
| −0.30 %, as an example | −0.039 mm | −0.6 % | −0.13 mm |

A throat that is 0.5 % smaller raises the chamber pressure by about the same share at the same flow. You can draw the bore larger by the movement at each station.

### Does it matter for the first fire?

With the estimate, the residual stress at the hottest station is cut off at the yield strength and put into the [cyclic wall section](structures-ratcheting.md) before the first fire.

| Plastic strain range of the hot face | Fire 1 | Fire 2 | Fire 3 |
|---|---:|---:|---:|
| Without the stress of the print | 2.05 % | 1.16 % | 1.16 % |
| With it | 1.92 % | 1.17 % | 1.17 % |

The wall yields so far in the first fire that the stress of the print is gone after it. For this engine it changes the first fire by 6 % and the later ones by less than 1 %.

## Verification

| Check | Result |
|---|---|
| Movement along a long thin cylinder against Eq. (1), layers carried on to zero height | within 2 % of the far value |
| Bending stress against Eq. (2) | 4 % above |
| Free ring with the same strain everywhere | shrinks by \(R \varepsilon^*\), no stress |
| Forces after the cut | in balance, no reaction left at the plate |
| Middle of the barrel of the demo by hand: strain times the mean radius of liner and closeout (`bsep handcalc`) | lines up within 5 % |

## Validation

None. A printed chamber that was measured before and after the cut would be the test.

## References

<!-- references -->
