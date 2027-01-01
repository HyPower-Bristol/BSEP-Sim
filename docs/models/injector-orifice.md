---
stage: injector
facts:
  Predicts: Size or flow of plain round holes for any liquid or gas
  features: [I10]
  Known error: Not known. No orifice of this project has been measured
  Not covered: UNVALIDATED for liquids and gases. Use a measured discharge coefficient when you have one
  Used in: "`bsep orifice`, and the Orifice calculator branch of the [Injector stage](../guide/injector.md)"
  Code: "`bsep_sim/injector/plain_orifice.py`, tests in `tests/test_injector_plain_orifice.py`"
moved:
  discharge-coefficient: [discharge-coefficient-of-a-liquid]
  verification: [printed-injector-example, hand-calculation]
  validation: [not-validated]
---
# Plain orifices, any fluid

This calculator sizes one or more equal round holes. It works for any fluid and needs no engine. Give the flow to get the hole diameter, or the diameter to get the flow.

```bash
bsep orifice --fluid water --T 293.15 --p-up 40 --p-down 30 --mdot 0.5 --n 24 --l-over-d 5
```

Pressures are absolute, in bar. The orifice injector of an engine design has [its own block](injector-n2o.md#sizing).

<figure markdown>
![The orifice calculator with a water flow and the holes it gives](../img/app/injector-orifice.webp)
<figcaption>The same calculator in the app, on the Orifice calculator branch of the Injector stage.</figcaption>
</figure>

## Equations

**Liquid** [@huzel1971design]:

\[
\dot m = C_d A \sqrt{2 \rho (p_1 - p_2)} \tag{1}
\]

**Gas.** The flow is followed at constant entropy with real properties. It chokes at the pressure that gives the largest value.

\[
\dot m = C_d A \, \max_{p_2 \le p \le p_1} \rho(p, s_1) \sqrt{2 \left( h_1 - h(p, s_1) \right)} \tag{2}
\]

The textbook formula with one constant exponent reads too high near the critical point, by 14 % for carbon dioxide at 310 K and 100 bar. At 300 K and 20 bar in nitrogen the difference is 0.2 %.

**Nitrous oxide** uses the [models for a boiling liquid](injector-n2o.md).

### Discharge coefficient

Give `Cd` if you have measured it. Without it, a square-edged hole fed from a large space is estimated from [@lichtarowicz1965discharge].

\[
\frac{1}{C_d} = \frac{1}{C_{d,u}} + \frac{20 (1 + 2.25 \, l/d)}{Re} - \frac{0.005 \, l/d}{1 + 7.5 \left( \log_{10} 0.00015 \, Re \right)^2} \tag{3}
\]

with \(C_{d,u} = 0.827 - 0.0085 \, l/d\).

If the liquid cavitates the value is lower [@nurick1976orifice].

\[
C_d = 0.62 \sqrt{K}, \qquad K = \frac{p_1 - p_v}{p_1 - p_2} \tag{4}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(\dot m, A\) | flow, total hole area | kg/s, m² |
| \(p_1, p_2, p_v\) | pressure before and after the hole, vapour pressure | Pa |
| \(\rho, h, s\) | density, enthalpy, entropy | SI |
| \(l/d\) | length of the hole over its diameter | none |
| \(Re\) | Reynolds number on the hole diameter | none |
| \(K\) | cavitation number | none |

## Assumptions and valid range

| Limit | What happens outside |
|---|---|
| \(l/d\) from 2 to 10 | marked. Between 1.5 and 2 a value of 0.81 is used. Below 1.5 and above 20 there is no estimate |
| \(Re\) from 10 to 2 × 10⁴ | marked |
| \(K\) above 2.6 | marked as cavitating |
| Square edge, no flow across the inlet | a rounded or chamfered inlet passes more. Measure it |
| A fluid above its critical temperature | treated as a gas |

The two papers behind Eqs. (3) and (4) could not be read. The formulas come from open documents that quote them.

<a id="checks"></a>
## Verification

| Sample calculation 4-8 in [@huzel1971design] | Printed | Software |
|---|---:|---:|
| Engine A-1, LOx area | 32.4 in² | 32.40 in² |
| Engine A-1, fuel area | 16.4 in² | 16.42 in² |
| Engine A-1, hole diameters | 0.172 and 0.122 in | 0.1717 and 0.1222 in |
| Engine A-1, jet speeds | 121 and 144 ft/s | 120.8 and 143.7 ft/s |
| Engine A-2, LOx area | 6.43 in² | 6.44 in² |

**By hand.** Water, 24 holes of 1 mm, \(l/d\) of 5, 10 bar pressure drop, 998 kg/m³.

1. \(C_{d,u} = 0.827 - 0.0425 = 0.7845\), and the ideal speed is \(\sqrt{2 \times 10^6 / 998} = 44.77\) m/s.
2. At \(Re = 35{,}000\), \(1/C_d = 1.2747 + 0.0070 - 0.0051\), so \(C_d = 0.7833\).
3. \(\dot m = 0.7833 \times 24 \times \frac{\pi}{4} \times 10^{-6} \times 998 \times 44.77 = 0.660\) kg/s.

Choked nitrogen at 10 bar and 293 K is within 0.5 % of the ideal-gas formula.

## Validation

None. Flow water through the real holes and enter what you measure.

## References

<!-- references -->
