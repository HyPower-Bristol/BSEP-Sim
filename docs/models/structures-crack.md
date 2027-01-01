---
stage: structure
facts:
  Predicts: How many fires a flaw in the hot wall lasts, and the largest flaw that survives the fires you need
  features: [S17]
  Known error: Not known. The growth data were not measured on printed metal
  Not covered: UNVALIDATED for printed walls. No growth data are held above 649 °C (922 K), and hot walls are often above it
  Used in: "[Structure stage](../guide/structure.md), `bsep flaw`"
  Code: "`bsep_sim/structures/crack.py`, tests in `tests/test_structures_crack.py`"
---
# Flaws in the hot wall

Printed metal has pores and places where layers did not fuse. Every fire strains the hot face, and a flaw there can grow until coolant leaks into the chamber. This page follows one flaw through the wall. It answers how large a flaw may be at the start, so that it can be compared with what your inspection can find.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Equations

The flaw is half an ellipse at the hot face, with depth \(a\) and half length \(c\). In a fire the hot face wants to expand, and the cold closeout holds it back. The strain range is the difference in free expansion between the hot face and the coolant. In both directions of the wall it gives a stress range

\[
\Delta\sigma = \min \left( \frac{E \, \Delta\varepsilon}{1 - \nu}, \; S_{y,hot} + S_{y,cold} \right), \qquad \Delta\varepsilon_p = \Delta\varepsilon - \frac{(1 - \nu) \Delta\sigma}{E} \tag{1}
\]

What drives a crack in metal that yields is the range of the J-integral.

\[
\Delta J = 2 \pi \frac{F^2}{Q} \, a \left( \frac{\Delta\sigma^2}{2 E} + h_0 \, \Delta\sigma \, \Delta\varepsilon_p \right), \qquad h_0 = \frac{3 \sqrt{n}}{4} \tag{2}
\]

\(F\) and \(Q\) are the equations of [@newman1984stress] for a surface crack in tension. The worse of the deepest point and the surface is taken. The plastic part is Eq. 42 with Eq. 41b of [@dowling1986jintegral], which the report compares with finite elements for a half-circular surface crack. The equation asks for the effective plastic strain. In a wall held in both directions that is twice \(\Delta\varepsilon_p\), and the 2 is already in Eq. (2).

The exponent \(n\) says how the metal hardens, \(\varepsilon_p \propto \sigma^n\). It follows from the yield strength at 0.2 % and the tensile strength \(S_u\), which a bar reaches when its plastic strain is \(1/n\).

\[
\frac{1}{n} \left( \ln \frac{500}{n} - 1 \right) = \ln \frac{S_u}{S_y} \tag{3}
\]

The larger value of the cold and the hot wall is taken. IN718 has 13 to 18.

The growth in one fire follows from lines through tests on wrought IN718 ([@orange1994elevated], Fig. 12), each of the form

\[
\frac{da}{dN} = r_0 \left( \frac{\Delta J}{J_0} \right)^{m} \tag{4}
\]

| Line | \(J_0\), MPa m | \(r_0\), mm | \(m\) | Used |
|---|---:|---:|---:|---|
| 538 °C, 0.6 cycles a minute | 0.00261 | 0.000372 | 1.54 | up to 538 °C |
| 650 to 480 °C along the crack, slow cycles | 0.00728 | 0.0196 | 1.02 | above 538 °C, when it is the faster of the two |
| 593 °C and 649 °C, 10 cycles a minute | 0.0043 | 0.0010 and 0.0017 | 1.17 and 1.02 | not used, because a fire is a slow cycle |

Near 650 °C slow cycles let the crack grow about seven times faster than quick ones. The number of fires is the sum over the depths from the start to 0.8 of the wall, where the equations of \(F\) end.

| Symbol | Meaning | Unit |
|---|---|---|
| \(E, \nu\) | modulus and Poisson's ratio | Pa, none |
| \(S_y\) | yield strength at the hot face and before the fire | Pa |
| \(F, Q\) | shape factors of the crack | none |
| \(N\) | number of fires | none |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| No growth data above 922 K | hotter stations read NOT CHECKED, and the app does not start the run when every station is hotter. The wall there is weaker and the crack grows faster |
| The whole cycle opens the crack | a bound. The hot half of the cycle presses the crack shut |
| Only the tensile part opens it | given beside the bound, for comparison |
| The exponent comes from a single pull, and cycles can change it | not known by how much |
| The report asks for care when the metal is also pulled along the crack, as here | no finite-element result for that case is held |
| The closeout does not give way | the strain is on the high side for a thin closeout |
| Below the lowest measured growth the line is carried on | the check reads NOT CHECKED, with the share of the depths where this happens. Very small cracks can grow faster than such a line |
| Above the highest measured growth the count stops | the flaw counts as through the wall there |
| Wrought metal | printed metal has other grains and more flaws, and its growth is not known here. A design with a printed `tensile_condition` or `printed` never passes, and it can fail |
| One flaw, open to the hot gas | flaws that join up, pores inside the wall and the channel side are not covered |

The wall can also break before it leaks. The stress intensity at the end depth is compared with 93 MPa m^0.5, from tests of wrought sheet at room temperature ([@pettit1969flaw], Table 22).

## Use in the software

```yaml
structures:
  n_fires: 3
  flaw: {depth: 0.05e-3, aspect: 1.0}      # aspect: depth over half the surface length
```

```bash
bsep flaw configs/demo_3kN_40bar.yaml --depth 0.05
```

Without a number of fires the result is shown for 3 and reads NOT CHECKED. Without a depth the command gives only the largest flaw that survives, and the check reads NOT CHECKED. No flaw size is assumed. Use the smallest one that your inspection cannot miss.

At its own mixture ratio of 1.2 every station of the demo engine has metal above 922 K once the heat that spreads sideways in the wall is counted, so the command gives no flaw size. The same engine at a mixture ratio of 1.0, 3 fires:

| Result | Whole cycle | Tensile part only |
|---|---:|---:|
| Largest flaw that survives, at the stations below 922 K | 0.36 mm of 0.80 mm | 0.52 mm |
| Fires that a flaw of 0.05 mm lasts there | 17 | 56 |

22 of 120 stations are still hotter than 922 K, so the check reads NOT CHECKED there too.

## Verification

| Check | Result |
|---|---|
| Shape factors for a long shallow crack and a small half circle, by hand | 1.13 and 0.73, same |
| Eq. (2) against the five finite-element points of Fig. 9 of [@dowling1986jintegral], half circle, \(n\) = 10 | 3 to 5 % below them |
| Elastic part against Table and Eq. 29 of the same report, deepest point | 0.439 against 0.434 |
| Fires for a power law without thickness, against the closed form | within 0.2 % |
| Hand calculation in four steps (`bsep handcalc`) | lines up |

## Validation

None for a wall. One comparison with growth measured at 538 °C and 0.5 % strain, from another figure of the same report (Fig. 9, 8 points), shows what the two ways of counting mean:

| Part of the cycle counted | Line over measured growth |
|---|---|
| All of it | 4.4 to 15 |
| Tensile half | 0.5 to 1.8 |

The points belong to the same tests as the line, so this does not confirm the line. No limit was set beforehand.

## References

<!-- references -->
