# High-frequency stability: acoustic modes, cavities and baffles

**Code:** `bsep_sim/stability/high_frequency.py`. **Tests:** `tests/test_stability_high_frequency.py`. **Validation script:** `tools/validate_high_frequency.py`.

**Status:** UNVALIDATED for LOx/IPA and for this engine. The equations are checked against an independent integration. The limit curves are compared with published curves, and the cavity model with engine firings of another propellant.

It runs with every sized or external injector, in `bsep injector`, the server task `injector` and the Injector page. It answers three questions: which chamber modes the combustion can drive, how much the injector flow can add, and what cavities do.

## The model

**Combustion.** The burning rate answers a pressure oscillation p′ with a gas source n (1 − e^(−iωτ)) p′/p (NASA SP-194 Eq 4.2.2-10). n is the interaction index and τ the sensitive time lag. The combustion is most sensitive at f = 1/(2τ).

**Chamber.** `required` gives the source that keeps a mode at constant amplitude. The cylinder carries two sound waves, a shear wave and an entropy wave at the mean Mach number. All combustion sits at the injector face, where it drives the modes most. Setting this source equal to the combustion response gives the limit curve n(τ) of each mode. A point above the curve grows.

**Nozzle.** `nozzle_admittance` integrates the linear flow equation along the real converging contour from the throat, where only one solution is regular, to the end of the cylinder.

**Injector flow.** With a steady manifold pressure the flow of a circuit oscillates by 1 / |2 Δp/p_c + iωρvl/p_c| of p′/p_c, l being the length of round holes. The passage length of swirl nozzles, annuli and ports is left out, which overstates their flow oscillation. N2O is treated as a liquid, which overstates it as well once the N2O flashes. The time at which that flow burns is not known, so the table gives the part of it that would make the mode grow with the worst timing. 1 or more means the injector flow cannot do it alone.

**n and τ of this injector** come from firings that found the stability limit (SP-194 Sect. 6.3.3), or from `injector.high_frequency.n` and `tau`:

| Element | τ | n |
|---|---|---|
| Coaxial | 0.076 ms × 0.9 / (M^(1/7) β) | 0.5 |
| Unlike impinging | 0.165 ms × (d / 1 in)^(1/2) / (M^(1/3) β) | Fig 6.3.3d, 2.1 at 0.67 mm to 0.59 at 7.6 mm |
| Like impinging, showerhead | Fig 6.3.3c / (M^(1/3) β) | same |
| Simplex swirl, pintle | no published value found | none |

M is the chamber Mach number, d the hole of the less volatile propellant, which is the fuel except for N2O with methane, and β = (p_c / p_crit)^(1/3) of that propellant, at most 1. SP-194 gives n and τ an uncertainty of up to 50 %.

**Result.** *Grows*: the point is above the curve. *May grow*: some point within ±50 % of n and τ is, or the lag is longer than one period of the mode and falls in a later zone. The equation repeats its curve each time the lag grows by one period. The page draws the first zone only. *Decays*: neither.

## Acoustic cavities

`injector.high_frequency.cavity` takes the open area over the face area, the depth, and a neck if there is one. The impedance is the mass of the gas in the opening, the stiffness of the cavity behind it and a resistance that grows with amplitude (SP-8113 Eqs A-4 to A-9, end correction SP-194 Eq 8.3.2-1). The damping follows from an energy balance with one mode shape. Of the two coupled frequencies the less damped one is reported, for the lower of the two results at a resistance coefficient of 0.3 and 0.6. The gas in the cavity is colder than the chamber gas. Without `sound_speed` it is given half the chamber value, as in the LM ascent engine.

The damping is turned into a higher needed response and so into a higher least n. The tuned depth is a quarter wave at the mode's frequency.

## Baffles

`injector.high_frequency.baffle` takes blade count and length. No theory for their damping was found in the sources, so only published rules are checked: length 0.2 to 0.3 of the chamber diameter, a blade count that does not divide the mode order, a ring for the radial mode (SP-194 p. 397), compartments at most 5 blade lengths across, diameter in inches over (blades − 2) at most 5 (SP-8113).

```yaml
injector:
  n_elements: 6
  t_post: 0.5e-3
  high_frequency:
    cavity: {area_fraction: 0.15, depth: 13.0e-3}
    baffle: {blades: 3, length: 15.0e-3}
```

## Checks

**Independent integration.** The tests integrate the full linear equations through a thin combustion zone. Near the limit the needed source agrees within 1.5 %. Far from it, with a needed response of 5, the difference is 8 %, because the pressure falls across the burning zone and the closed form uses the pressure behind it.

**Published limit curves** (`data/validation/high_frequency_limits.csv`). SP-194 uses a low-Mach theory. Its figures print neither γ nor the throat rounding. γ 1.2 and a throat radius of curvature of 2 throat radii are assumed.

| Case | Mode | Least n, SP-194 | Least n, here |
|---|---|---|---|
| Fig 4.2.2f, short nozzle, velocity 0.2 | 1L | 0.45 | 0.54 |
| Fig 4.2.2f, short nozzle, velocity 0.6 | 1L | 0.42 | 0.55 |
| Fig 6.3.4a, 16 in chamber | 1T | 0.63 | 0.53 |
| same | 2T | 0.63 | 0.49 |
| same | 1R | 0.63 | 0.49 |
| same | 3T | 0.62 | 0.49 |
| same | 1L | 1.52 | 1.19 |

The model gives 0.78 to 1.30 times the published n. The time lags at the lowest points agree within 7 %. The 1L value depends on the throat rounding: 1.03 with a radius of curvature of 1 throat radius and 1.33 with 3.

**Cavity firings** (`data/validation/high_frequency_cavities.csv`). SP-8113 Fig 29 gives 27 bomb tests of the LM ascent engine. The figure omits the chamber length, so lengths of 1.0 to 2.0 diameters were tried. A stable test got more predicted damping than an unstable one in 87 to 89 % of the pairs. The ranges of the two groups overlap, so no damping value separates them. Against the damping contours of the same figure the prediction is 0.5 to 0.8 times as large at depths of 1.0 to 1.3 in and up to 2 times as large at 1.55 in. The best depth comes out deeper than published. The cause was not found.

The LOx/ethanol firings of SP-194 Fig 4.2.2b are part of the correlations, so they are no independent test.

## Hand check

Short nozzle, 1L, any Mach number. The nozzle entrance answers with a velocity of (γ − 1)/2 × M × p′/(γp). At resonance the needed response is 1 + (γ − 1)/(2γ), and with ωτ = π the combustion gives 2n, so the least n is (3γ − 1)/(4γ) = 0.542 for γ = 1.2.

Injector flow, Δp/p_c = 0.2, no passage length: 1/(2 × 0.2) = 2.5. A cavity with half of a chamber sound speed of 1090 m/s, tuned to 10 372 Hz: 545 / (4 × 10 372) = 13.1 mm.

## Limits

- Linear theory. It does not predict whether a large disturbance starts an oscillation, or its amplitude.
- Damping by droplets and by combustion spread along the chamber is left out. Both would raise the curves.
- Velocity effects, combined modes and modes above 3T, 1R and 2L are not covered.
- The correlations come from firings with the less volatile propellant in the middle of coaxial elements, without swirl, mostly LOx/hydrogen. An oxidiser-centred LOx/IPA element lies outside them, and a flag says so.
- The screen ranks designs and shows what to test. A bomb or pulse test decides.
