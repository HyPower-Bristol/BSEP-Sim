---
stage: structure
facts:
  Predicts: Proof and burst pressure, margins against buckling, creep life used, growth of the throat, and the pressure of trapped fuel
  features: [S10, S11, S12, S16, E23, S15]
  Known error: Not known. The formulas agree with hand calculations, and no chamber test is held
  Not covered: UNVALIDATED for printed IN718 chambers. Pressure surges when valves close are left out
  Used in: "[Structure stage](../guide/structure.md), `bsep run` with a `structures` block"
  Code: "`bsep_sim/structures/survival.py`, `bsep_sim/structures/printed.py`, `bsep_sim/structures/creep.py`, `bsep_sim/structures/cyclic.py`, `bsep_sim/structures/three_fires.py`, tests in `tests/test_structures_survival.py`"
---
# Proof, burst, buckling and creep

These checks ask whether the chamber survives its pressure test, its fires and what happens after them. The [stress page](structures-chamber.md) covers yield and fatigue. Pressures here are gauge.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="1-s10-proof-and-burst"></a>
<figure markdown>
![Proof and burst margins, buckling, creep, throat growth and trapped liquid of the demo engine](../img/app/structure-survival.webp)
<figcaption>The survival checks of the demo engine.</figcaption>
</figure>

## Proof and burst

The jacket has to hold more than it will ever see. The highest pressure it can see is the maximum expected operating pressure, MEOP. By default that is the delivery pressure of the propellant in the circuit, with the engine side closed.

The result of every check as PASS, FAIL or NOT CHECKED, the split into primary and secondary stress and the wall thickness needed are on [their own page](structures-checks.md).

| | Factor on MEOP | At | Compared with |
|---|---:|---|---|
| Proof | 1.5 | room temperature | yield strength |
| Burst | 2.5 | operating temperature | tensile strength |

The factors are those for pressure components in [@nasa2011jsc65828]. Small pipes and fittings need 4.0 in burst.

| Part | Proof stress | Burst |
|---|---|---|
| Closeout, on its own | \(p \, r_o / t_{co}\) | the same |
| Closeout between ribs | \(p \, l^2 / (2 t^2)\) | collapse at \(4 S_u t^2 / l^2\) |
| Liner between ribs | \(p \, l^2 / (2 t^2)\) | collapse, less the gas pressure |
| Ribs | \(p \, (l + w)/w\) | the same |
| Closeout and ribs as one ring | \(p \, \phi h / A\) | the same, plus the gas pressure |

The margin of safety is the allowed stress over the stress, less 1. Thermal stress is left out, because it goes away when the metal yields. The closeout on its own is a cautious case, since the ribs and liner carry part of the load. It gives the lowest margin in the demo engine, 3.67 in proof and 2.22 in burst.

<a id="2-s11-buckling-under-coolant-over-pressure"></a>
## Buckling

The coolant pushes the liner inwards, and a thin ring under outside pressure can fold. Three cases are checked, at the start (cold wall, full coolant pressure, no gas), in steady firing, and at shutdown (hot wall, full coolant pressure, no gas).

**Between two ribs**, as a clamped strip [@timoshenko1961theory],

\[
\sigma_E = \frac{\pi^2 E t^2}{3 (1 - \nu^2) \, l^2} \tag{1}
\]

with Johnson's curve above half the yield strength.

**As a ring held by the ribs.** The ribs and closeout act as springs of stiffness \(k\), added to the ring of [@timoshenko1961theory].

\[
q_{cr} = 0.75 \, \min_{n \ge 2} \left[ \frac{(n^2 - 1) E I}{R^3} + \frac{k R}{n^2 - 1} \right], \qquad \frac{1}{k} = \frac{(l+w) h}{E w} + \frac{r_o^2}{E t_{co}} \tag{2}
\]

**With no ribs**, from the formulas for cylinders in [@nasa1968buckling].

| Demo engine, margin of safety | Start | Steady | Shutdown |
|---|---:|---:|---:|
| Between ribs | 47 | 37 | 19 |
| Ring held by the ribs | 9.2 | 11.1 | 8.1 |
| No ribs | −0.71 | −0.69 | −0.77 |

The last row shows that the liner depends on its ribs being joined to the closeout. The spring term in Eq. (2) was derived for this software and has not been compared with a textbook. The factor of 0.75 is borrowed from cylinders.

<a id="3-s16-printed-lpbf-in718"></a>
## Printed IN718

Measured strength of printed bars, divided by the wrought Haynes plate at the same temperature:

| `structures.printed` | Temperature | Yield | Tensile | Elongation |
|---|---:|---:|---:|---:|
| `lpbf_HIP_HT_Sufiiarov2022`, pressed hot and heat treated [@sufiiarov2022tic] | 298 K | 1.02 | 1.01 | 0.60 |
| | 973 K | 1.07 | 0.96 | 0.38 |
| | 1,273 K | 1.44 | 1.04 | 0.33 |
| `lpbf_STDA_Li2024`, solution treated and aged twice [@li2024lpbf718ht] | 298 and 923 K | 1.06, 1.07 | 1.01, 1.01 | 0.90, 0.49 |
| `lpbf_ST_Li2024`, solution treated | 298 and 923 K | 0.49, 0.53 | 0.66, 0.66 | 2.3, 1.8 |
| `lpbf_AB_Li2024`, as built | 298 and 923 K | 0.55, 0.59 | 0.70, 0.73 | 1.8, 1.7 |

The ratio scales the wrought table and is never taken above 1. Between the measured temperatures it is a straight line.

The heat-treated printed metal is as strong as wrought and stretches much less before it breaks. Strength margins do not show that. A wall that yields on every fire uses up its ductility, so look at the elongation column as well.

No fatigue, creep, reduction of area or porosity data are held for printed IN718.

<a id="4-s12-creep-and-stress-rupture-for-short-fires"></a>
## Creep

Hot metal under load stretches slowly and breaks in the end. The share of life used is the time at each temperature over the time to rupture there.

\[
D = \sum \frac{\Delta t}{t_r(\sigma, T)} \tag{3}
\]

\(t_r\) comes from rupture tests on wrought IN718 [@chen2021creep718]. A Larson-Miller relation from other tests stands beside it, other liners use their own tests, and the shorter life counts: see [creep rupture](creep.md).

| Temperature | Stress | Time to rupture |
|---:|---:|---:|
| 1,073 K | 150 MPa | 69.6 h |
| 1,073 K | 100 MPa | 172.5 h |
| 1,123 K | 100 MPa | 24.1 h |
| 1,173 K | 75 MPa | 8.3 h |

Two cases are given. One assumes the hot face stays at its yield stress for the whole fire, which is the worst it can be. The other uses the pressure load only. The demo engine uses 0.7 % of its life in three fires of 5 s in the first case and almost nothing in the second. Above 1,173 K the life is extrapolated.

No creep damage is worked out below 1033 K, where the held data end. Such a wall lasts at least as long as a wall of 1033 K under the same stress. The design checks use that wall as a bound. If it would not last for all the fires, the check reads NOT CHECKED.

<a id="5-e23-throat-growth"></a>
## Throat growth

A hot throat is wider than a cold one. At the same flow the chamber pressure falls with the throat area.

| Demo engine | Held by the closeout | Hot face free to grow |
|---|---:|---:|
| Growth of the radius | 0.40 % | 1.55 % |
| Chamber pressure | −0.79 % | |
| Thrust at the same flow | −0.08 % | |

The first column is the best estimate and the second an upper limit. Growth that stays after many fires is not worked out.

<a id="6-s15-trapped-liquid-and-h21-soak-back"></a>
## Trapped fuel

Liquid shut into a stiff jacket cannot expand. Its pressure follows the [equation of state](props-ipa.md) at constant density, about 10 bar for each kelvin.

| Demo engine, from its running pressure | Warming needed |
|---|---:|
| To MEOP, 72 bar | 1.8 K |
| To the proof pressure, 108 bar | 5.4 K |

If the wall and the fuel come to the same temperature after cut-off, the fuel warms by 261 K. That is an upper limit without any heat loss. It is so far above a few kelvin that no closed jacket is safe, whatever its proof pressure. Leave the outlet open or fit a relief valve.

<a id="7-s13-flange-bolts-and-s14-injector-plate"></a>
## Flange and injector plate

Two optional blocks add simple checks.

- `structures.flange` shares the pressure load and the gasket load over the bolts and compares them with their proof and tensile strength.
- `structures.injector_plate` and `structures.injector_dome` are on [their own page](injector-plate.md).

Seal compression is not part of the flange check.

## Symbols

| Symbol | Meaning | Unit |
|---|---|---|
| \(p\) | pressure of the check | Pa |
| \(l, w, h\) | channel width, rib width, channel height | m |
| \(t, t_{co}\) | liner and closeout thickness | m |
| \(r_o, R\) | outer radius of the closeout, mean radius of the liner | m |
| \(\phi, A\) | wet share of the circumference, section of closeout and ribs per length | none, m |
| \(E, \nu, I\) | modulus, Poisson's ratio, second moment \(t^3 / (12 (1 - \nu^2))\) per length | Pa, none, m³ |
| \(S_u\) | tensile strength at the temperature of the part | Pa |
| \(n\) | number of waves around the ring | none |
| \(a\) | radius of the plate | m |

<a id="what-the-web-app-needs"></a>
## Use in the software

The inputs are on the [Structure stage](../guide/structure.md#inputs). Results start with `surv_` in `summary.json`, such as `surv_min_MS_proof`, `surv_creep_fraction_hotface` and `surv_trapped_K_to_MEOP`, and warnings start with `SURVIVAL:`.

<a id="hand-calcs-group-survival"></a>
## Verification

The band for agreement is written in the code before each comparison.

| Check | By hand | Band | Hand over software |
|---|---|---:|---:|
| Closeout hoop stress | thick cylinder | 0.99 to 1.02 | 1.000 |
| Buckling with no ribs | closed form in the same source | 0.97 to 1.03 | 0.979 |
| Ring held by the ribs | \(2 \sqrt{k E I}/R\) with the factor | 0.95 to 1.001 | 0.996 |
| Free thermal strain | mean expansion from the data sheet | 0.95 to 1.05 | 0.983 |
| Warming to reach MEOP | from the slope of density | 0.97 to 1.03 | 1.000 |
| Rupture at 1,173 K and 75 MPa | the printed test | 0.999 to 1.001 | 1.000 |

## Validation

None. No proof, burst, buckling, creep or throat-growth test of a printed chamber is held.

<a id="not-covered-or-unvalidated"></a>
## What is missing

- Pressure surges
- Creep of printed metal, and rupture data above 1,173 K
- The standards AIAA S-080A and NASA-STD-5012, which could not be read. The factors used come from a document marked as a draft

## References

<!-- references -->
