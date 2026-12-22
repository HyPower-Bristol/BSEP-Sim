# Plain orifice sizing, any fluid

**Code:** `bsep_sim/injector/plain_orifice.py`. **Tests:** `tests/test_injector_plain_orifice.py`.

Sizes one or more equal round holes for any fluid at any pressure drop, without an engine config. Give the total mass flow to get the hole diameter, or the diameter to get the flow. The orifice injector of an engine design uses its own block and is described in [orifices and N2O](injector-n2o.md).

```
bsep orifice --fluid water --T 293.15 --p-up 40 --p-down 30 --mdot 0.5 --n 24 --l-over-d 5
```

The same sizing is the "Orifice calculator" card on the Injector page of the app. Pressures are absolute.

## Equations

| Case | Form | Source |
|---|---|---|
| Liquid | mdot = Cd A sqrt(2 rho (p1 - p2)), mean velocity V = mdot / (rho A) | Huzel and Huang, NASA SP-125 (`huzel1971design`), Eqs 4-39 and 4-40 |
| Gas | mdot = Cd A max over p2 <= p <= p1 of rho(p, s1) sqrt(2 (h1 - h(p, s1))). The search starts at the inlet and stops past the throat. Choked when the largest value is above p2 | isentropic nozzle flow with CoolProp properties |
| N2O | SPI, HEM or NHNE flux | [orifices and N2O](injector-n2o.md) |

A state above the critical temperature is treated as a gas. Where the expansion crosses into the two-phase region the mixture is taken in equilibrium and the result says so. The closed form with a constant exponent k = rho a^2 / p is not used, because it reads high near the critical point:

| Inlet, outlet | Closed form with k at the inlet over the real isentrope |
|---|---|
| CO2 310 K, 100 to 60 bar | 1.14 |
| N2 140 K, 60 to 20 bar | 1.13 |
| CH4 220 K, 80 to 30 bar | 1.06 |
| N2 300 K, 20 to 1 bar | 1.002 |

## Discharge coefficient of a liquid

Cd is either an input or, for a square-edged hole fed from a large plenum, correlated:

| Quantity | Form | Range |
|---|---|---|
| High-Re value | Cdu = 0.827 - 0.0085 l/d | 2 <= l/d <= 10 (Lichtarowicz et al. 1965) |
| Short holes | Cdu = 0.81 | 1.5 <= l/d < 2 |
| Reynolds number | 1/Cd = 1/Cdu + 20 (1 + 2.25 l/d)/Re - 0.005 (l/d) / (1 + 7.5 (log10 0.00015 Re)^2) | Re 10 to 2e4 |
| Cavitation number | K = (p1 - pv)/(p1 - p2) | (Nurick 1976) |
| Cavitating | Cd = Cc sqrt(K), Cc = 0.62 | square edge |

Re is taken on the hole diameter and the mean velocity. The cavitating value replaces the correlated one when it is lower. A flag is raised below K = 2.6, Nurick's inception value for a square edge. Outside l/d 2 to 10 or Re 10 to 2e4 the result is flagged. Below l/d 1.5 and above 20 no correlation is used.

Neither primary paper was read. The Lichtarowicz expressions were taken from a transcription in an open code repository and the high-Re form and Nurick's relations from an open accepted manuscript that quotes them, as recorded in `docs/references.bib` (`lichtarowicz1965discharge`, `nurick1976orifice`). A rounded or chamfered inlet, crossflow at the inlet and hydraulic flip are not modelled: give a measured Cd.

## Checks

### Printed injector example

Huzel and Huang, Sample Calculation 4-8 (A-1 and A-2 engines). The book's flows, densities, pressure drops and Cd are the inputs.

| Quantity | Printed | BSEP-Sim |
|---|---|---|
| A-1 oxidiser area, in² (Cd 0.75) | 32.4 | 32.40 |
| A-1 fuel area, in² (Cd 0.75) | 16.4 | 16.42 |
| A-1 hole diameters, in (1400 holes each) | 0.172 and 0.122 | 0.1717 and 0.1222 |
| A-1 injection velocities, ft/s | 121 and 144 | 120.8 and 143.7 |
| A-2 oxidiser area, in² (Cd 0.62) | 6.43 | 6.44 |
| A-2 oxidiser velocity, ft/s | 89.6 | 89.4 |

The book treats the A-2 gaseous hydrogen as incompressible, so its fuel side is not compared.

### Hand calculation

Water, rho 998 kg/m³, mu 1.0e-3 Pa s, 24 holes of 1 mm, l/d 5, pressure drop 10 bar:

- Cdu = 0.827 - 0.0425 = 0.7845, ideal velocity sqrt(2 x 10e5 / 998) = 44.77 m/s
- at Re = 35 000: 1/Cd = 1.2747 + 0.0070 - 0.0051 = 1.2766, Cd = 0.7833
- mdot = 0.7833 x 24 x (pi/4) x 1e-6 x 998 x 44.77 = 0.6597 kg/s

A choked nitrogen orifice at 10 bar and 293.15 K is within 0.5 % of the ideal-gas value with k = 1.4.

## Not validated

Liquid and gas results and the momentum ratios built on them are marked UNVALIDATED. No measured orifice flow from this project is held against the correlation. Cold-flow the real hole and use the measured Cd.
