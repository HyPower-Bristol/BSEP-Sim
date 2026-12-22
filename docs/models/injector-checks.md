# Independent checks of the injector features

**Code:** `tools/injector_checks_handcalc.py`. **Tests:** `tests/test_injector_checks.py`.

The tool repeats four injector results with its own equations and prints them beside BSEP-Sim. Its hand side imports nothing from `bsep_sim`. It holds its own swirl equations, inlet friction iteration, chug gains and pressure balance. Both sides use the same demo engine, the same ideal c* from CEA and, for the element sizes, the same densities and viscosities.

```bash
python tools/injector_checks_handcalc.py
```

## Element-count scan

Three, 6 and 12 elements at an injector drop of 0.2 Pc on both sides, and again at 0.3 Pc (LOx) and 0.25 Pc (fuel). The inviscid nozzle and inlet radii of both swirlers agree to every printed digit. The hand friction iteration passes the design flow through each final size at the design drop, to 0.001 %.

## Changing the injector pressure drop

The same runs give the discharge coefficient, chug gain sum and feed margins.

| Drop, LOx and fuel | Quantity | Hand | BSEP-Sim |
|---|---|---|---|
| 0.2 and 0.2 Pc | chug gain sum | 2.500 | 2.500 |
| 0.2 and 0.2 Pc | fuel feed margin, bar | 15.13 | 15.13 |
| 0.3 and 0.25 Pc | fuel C_d, 6 elements | 0.0852 | 0.0852 |
| 0.3 and 0.25 Pc | chug gain sum | 1.697 | 1.697 |
| 0.3 and 0.25 Pc | fuel feed margin, bar | 13.13 | 13.13 |
| 0.3 and 0.25 Pc | LOx feed margin, bar | 20.00 | 20.00 |

The jacket pressure drop in the fuel margin is taken from the cooling model. It has its own checks.

## Cold fuel

The demo engine without its cooling jacket, fixed hardware, 60 bar fuel and 50 bar LOx delivery. The hand side uses measured IPA densities (Kerscher et al. 2024, Moreau et al. 2021).

| Change from 20 C to 10 C fuel | Hand | BSEP-Sim |
|---|---|---|
| fuel flow | +0.499 % | +0.494 % |
| O/F | -0.365 % | -0.360 % |

With the cooling jacket the injector sees the heated fuel. BSEP-Sim then gives +0.64 % fuel flow and -0.60 % O/F for the same change. The hand calculation does not cover that case.

**IPA at 5 C is the coldest that runs.** The equation of state is stated from 280 K, which is 7 C. The property model runs to 278.15 K, where the coldest measured density is held, flags a result below 280 K and [refuses anything colder](props-ipa.md#cold-ipa). At 278.15 K it is 0.13 % above the measured density of 797.37 kg/m³, the same error as at 283 K and 293 K.

## Reported c* efficiency

The values of `injector/efficiency.py` were read again from the source reports (NTRS 20100034924 Table I and pages 11 to 13, 19840003250 Tables XIII and XVIII, 20030067582 page 8). They agree. Pavli's Table III (NTRS 19800004908) was read from the page image into `data/extracted/injector/19800004908_table3_cstar_efficiency.csv`, and the test compares the stored ranges with it. See [c* efficiency: the input against sources](injector-cstar-link.md).
