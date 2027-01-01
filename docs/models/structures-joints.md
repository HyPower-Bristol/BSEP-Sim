---
stage: structure
facts:
  Predicts: Whether the bolts, the flange ring and the O-ring of a chamber joint hold, and the bolts and thickness that would
  features: [S13]
  Known error: Not known. No joint test is held
  Not covered: UNVALIDATED. Rotation of the flange, bending, shear and fatigue of the bolts, and the leak rate are left out
  Used in: "[Structure stage](../guide/structure.md), `bsep joints`"
  Code: "`bsep_sim/structures/joints.py`, tests in `tests/test_structures_joints.py`"
---
# Bolted joints and seals

A chamber is bolted to its injector, and sometimes to its nozzle. Pressure tries to push the two parts away from each other. The bolts are tightened beforehand so that the faces stay pressed together, because a joint that opens lets hot gas past the seal.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Equations

Tightening gives each bolt a preload. A nominal value is chosen as a share of the yield load, or it follows from a torque ([@chambers1995preloaded], Eqs. 1 to 16).

\[
P_{nom} = 0.65 \, S_y A_t \quad \text{or} \quad \frac{T}{K d}, \qquad P_{max} = 1.25 \, P_{nom}, \qquad P_{min} = \frac{0.75 \, P_{nom}}{1.05} \tag{1}
\]

The spread of 25 % is for a hand torque wrench on a lubricated bolt, and 5 % is lost as the surfaces settle. The nut factor \(K\) lies between 0.11 and 0.15 for a lubricated bolt, and each end of the preload uses the worse one.

The pressure pulls on the parts with the end load of a closed vessel, shared by the bolts.

\[
F = \frac{\pi}{4} \frac{p \, D_s^2}{n} \tag{2}
\]

Bolt and plates are springs. Only a small part of the load reaches the bolt while the faces touch.

\[
\phi = \frac{K_b}{K_b + K_j}, \qquad K_b = \frac{\pi d^2 E_b}{4 L}, \qquad K_j = \frac{\pi E_j d \tan \alpha}{2 \ln \left( 5 \, \dfrac{L \tan \alpha + 0.5 d}{L \tan \alpha + 2.5 d} \right)} \tag{3}
\]

The bolt has to hold its share on top of the preload. If the faces part it holds everything.

\[
P_b = \max \left( P_{max} + f \, n_p \phi F, \; f F \right) \tag{4}
\]

The factor \(f\) is 1.5 against yield and 2.5 against the ultimate load, as for the [pressure test](structures-survival.md#1-s10-proof-and-burst). The joint stays closed when

\[
P_{min} \ge 1.4 \, (1 - n_p \phi) F + \frac{G}{n} \tag{5}
\]

where 1.4 is the value of the report for pressure joints. A difference in temperature changes the preload by

\[
\Delta P = \frac{K_b K_j}{K_b + K_j} L \, (\varepsilon_{flange} - \varepsilon_{bolt}) \tag{6}
\]

and each check takes it only where it hurts. The flange is a flat ring that the bolts pull down. Two loads hold against them. The end load of the pressure at proof comes through the chamber wall at the bore. The rest of the bolt load presses on the other part at the seal. Thin-plate theory gives the hoop stress at the bore for each, and the two are added. Between the holding load and the bolts each metre of circle carries the shear \(W / (2 \pi r)\), so the slope \(\varphi\) of the ring follows

\[
\varphi'' + \frac{\varphi'}{r} - \frac{\varphi}{r^2} = - \frac{W}{2 \pi r D}, \qquad M_r = D \left( \varphi' + \nu \frac{\varphi}{r} \right) \tag{7}
\]

and elsewhere the same with no load. With \(M_r = 0\) at the bore \(r_i\) and the rim \(r_o\), and \(\varphi\) and \(M_r\) continuous at the holding load \(r_1\) and the bolts \(r_2\), the stress at the bore is

\[
\sigma = \frac{3 W}{2 \pi h^2} \, \frac{2 (1 + \nu) \, r_o^2 \ln (r_2 / r_1) + (1 - \nu) (r_2^2 - r_1^2)}{r_o^2 - r_i^2} \tag{8}
\]

with \(h\) the thickness. \(W\) is the end load with \(r_1 = r_i\), and the load of all bolts less the end load with \(r_1\) at the seal.

| Symbol | Meaning | Unit |
|---|---|---|
| \(S_y, A_t, d\) | yield strength, tensile stress area and diameter of the bolt | Pa, m², m |
| \(T, K\) | torque and nut factor | N m, none |
| \(p, D_s, n\) | gauge pressure, seal diameter, number of bolts | Pa, m, none |
| \(L\) | thickness clamped by the bolt | m |
| \(E_b, E_j\) | modulus of bolt and flange | Pa |
| \(\alpha\) | angle of the cone of metal that is squeezed under the bolt head | degrees |
| \(n_p\) | how far apart the loads act, over the grip: 0.5 at the middle of each flange | none |
| \(G\) | load that the seal needs | N |
| \(\varepsilon\) | free thermal strain from the assembly temperature | none |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| The pressure is the highest of `meop_g` and the delivery pressures of fuel and oxidiser, unless `pressure` is given | on the safe side for a joint that only sees the chamber |
| End load of a closed vessel | too high for a joint in front of an open nozzle |
| The report takes \(\alpha\) = 45°, which makes the plates too stiff | the bolts use 30°, "the popular value" of [@nasa2025preloaded], page 20, which quotes 21.8 to 36° from tests. Separation and heat use 45°, the unsafe side for them |
| Metric threads take the stress area of inch threads, 0.9743 pitches off the diameter | about 1 to 2 % too small, the safe side |
| The whole end load pulls at the bore | the longest arm it can have, the safe side. The stiffness of the chamber wall behind the ring is left out, also the safe side |
| The flange ring is loaded evenly round the circle | few bolts far apart let it bow between them, and that is not calculated. NASA advises many bolts ([@nasa1976couplings]) |
| Bolt head 1.5 times the bolt diameter | heads must fit round the circle, and between the seal and the rim |
| The centre of a bolt hole stays 1.5 bolt diameters or more from the rim | from NASA-STD-5020 ([@nasa2012std5020], page 20 and section A.5), where it is a condition for a bolt of low fatigue risk and for assuming that the joint opens before the bolt breaks. It is no strength check: shear-out of the rim is not calculated |
| Bolt strength is your input | it is used at the temperature you had in mind when you gave it |

An O-ring is squeezed by 8 to 32 % of its thickness ([@nasa1976couplings], section 2.5.1.1.1), and it must fill less than the whole groove, because rubber does not compress. Its temperature limit comes from its supplier.

The bolt strengths of the design file are those of a cold bolt. With `T_bolt` they are lowered by the ratio that the held data of `bolt_material` give between that temperature and the start. Where no strength is held at `T_bolt`, a passing bolt check reads NOT CHECKED.

A check without its input reads NOT CHECKED, and the joint then does not pass. The same holds for a flange or bolt at a temperature where no modulus or strength is held, such as a flange at the temperature of liquid oxygen. The rest of the analysis goes on. A proof or burst factor below 1 fails, because the test would load the joint less than it runs. These are the seal load, the hot temperatures of flange and bolts, the groove and the temperature limit of the seal.

## Use in the software

```yaml
structures:
  joints:
  - label: injector to chamber
    bore: 0.062
    seal_diameter: 0.070
    bolt_circle: 0.090
    outer_diameter: 0.114
    thickness: 0.013
    bolt: M8
    n_bolts: 12
    bolt_yield: 640.0e+6
    bolt_uts: 800.0e+6
    gasket_load: 0.0          # an O-ring in a groove
    T_flange: 400.0
    T_bolt: 380.0
    o_ring: {section: 2.62e-3, groove_depth: 2.0e-3, groove_width: 3.6e-3, T_max: 470.0}
```

```bash
bsep joints my_engine.yaml
```

Without `bolt`, `n_bolts` and `thickness` the joint is not checked, and the command lists the smallest number of bolts of each size that passes, with its flange thickness. Checks that did not run, and an O-ring that fails, are named beside these sizes as still open. In the app the Bolted joints branch of the Structure stage shows the same.

The joint above on the demo engine, with a made-up flange, at 71 bar gauge, the fuel delivery pressure:

| Check | Margin |
|---|---:|
| Bolt, yield at proof pressure | +0.05 |
| Bolt, ultimate at burst pressure | +0.29 |
| Joint stays closed | +2.60 |
| Flange ring, yield at proof pressure | +0.23 |
| Bolt holes clear of the rim | 0.00 |

## Verification

| Check | Result |
|---|---|
| Stress area, nominal, smallest and largest preload of 13 bolt sizes in two steels, Tables I and II of the report | within 0.8 % |
| Stiffness of the plates against Eq. F.27 of [@nasa2025preloaded] for two cones in series | same |
| Ring stress, Eq. (8), against a numerical solution of Eq. (7) for five rings | same |
| Eq. (8) with the loads at the two edges against the constants 0.66845 and 5.71690 of the loose ring flange in the [nozzle extension](nozzle-extension.md#structural-checks) | same to five digits |
| Stiffness of the plates against a finite-element solution, grips of 1.5, 3 and 5 diameters. The limit of 30 % was written beforehand | 45°: 1.61, 1.69 and 1.70 times the solution, **FAILED**. 30°: 1.20, 1.16 and 1.11 times, inside |
| Hand calculation of the pressure load, the share on the bolt and the ring stress (`bsep handcalc`) | lines up |

The finite-element solution has a uniform pressure under the head. Doubling the mesh and the width of the plate moves it by less than 0.5 %.

## Validation

None. No test of a joint with known bolt loads or a known opening pressure is held.

## References

<!-- references -->
