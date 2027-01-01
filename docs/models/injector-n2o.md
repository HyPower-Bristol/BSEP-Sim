---
stage: injector
facts:
  Predicts: Flow of nitrous oxide through an injector hole, where it boils on the way through
  features: [I10]
  Known error: On the one point held, the default model is 14 % high. Its authors state ±15 %
  Not covered: UNVALIDATED for your injector. The discharge coefficient is an input
  Used in: "[Injector stage](../guide/injector.md) with nitrous oxide, `bsep injector`"
  Code: "`bsep_sim/injector/n2o.py`, `bsep_sim/injector/orifice.py`, `bsep_sim/injector/boiling.py`, `bsep_sim/props/n2o.py`, tests in `tests/test_injector_n2o.py` and `tests/test_injector_boiling.py`"
---
# Orifices and nitrous oxide

Nitrous oxide is stored as a liquid at its boiling point. When its pressure falls inside an injector hole, part of it turns to vapour. The mixture takes more room, so less mass passes than for an ordinary liquid, and the flow can choke. This page also covers plain round holes for fuel and LOx.

<a id="why-n2o-is-different"></a>
<a id="equations-per-unit-flow-area-cd-1-mdot-cd-a-g"></a>
## Equations

The flow is \(\dot m = C_d A G\). Three models give the flux \(G\), as printed in [@Waxman2013N2OInjectors].

**Liquid only.** Correct for fuel and LOx, and the upper limit for nitrous oxide.

\[
G_{SPI} = \sqrt{2 \rho_1 (p_1 - p_2)} \tag{1}
\]

**Equilibrium.** The liquid and vapour stay in balance all the way. The flow chokes at the outlet pressure that gives the largest flux.

\[
G_{HEM} = \rho_2 \sqrt{2 (h_1 - h_2)}, \qquad s_2 = s_1 \tag{2}
\]

**Between the two.** The default, from [@Dyer2007Feed] with a later correction.

\[
G_{NHNE} = \frac{\kappa \, G_{SPI} + G_{HEM}}{1 + \kappa}, \qquad \kappa = \sqrt{\frac{p_1 - p_2}{p_v - p_2}} \tag{3}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(G\) | mass flux | kg/(m² s) | result |
| \(C_d\), \(A\) | discharge coefficient, hole area | none, m² | input |
| \(p_1\), \(p_2\) | pressure before the injector and in the chamber | Pa | feed block |
| \(p_v\) | vapour pressure at the inlet temperature | Pa | equation of state [@lemmon2006short] |
| \(\rho, h, s\) | density, enthalpy, entropy | SI | the same |

Where the chamber pressure is above the vapour pressure nothing boils, and all three agree.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| \(C_d\) is given | published values are 0.6 to 0.8, lower for larger holes and dependent on the shape of the inlet |
| Hole length does not enter | long holes choke when the chamber falls below about 0.8 times the vapour pressure. Thin plates may not |
| The liquid enters saturated or colder | |
| Below the critical point, 309.5 K and 72.5 bar | a warning appears above 0.97 of that temperature |
| The papers by Dyer and by Solomon could not be read | their equations are used as Waxman prints them |

<a id="sizing"></a>
<a id="feed-side-self-pressurised-n2o"></a>
<a id="cea-enthalpy-of-the-n2o-card"></a>
## Use in the software

```yaml
orifice_injector:
  n_holes_ox: 40
  n_holes_fuel: 20
  cd_ox: 0.66
  cd_fuel: 0.7
  n2o_model: nhne        # or spi, hem
```

`bsep injector` prints all three models beside each other and always gives the spread between them. Fuel and LOx always use Eq. (1).

A tank of nitrous oxide pushes itself out at its vapour pressure, 45 bar at 15 °C. `n2o_p_sat_margin` is that pressure less what the engine needs. A negative value means that you need another gas to push, or a warmer tank. The tank cools as it empties, which lowers the pressure and is not modelled.

The [propellant card](propellants.md) gives CEA the enthalpy of the liquid at the temperature you set.

<a id="boiling"></a>
## Boiling at the injector

Every injector result compares the vapour pressure at the injection temperature with the pressure before the holes and in the chamber. This holds for any propellant and any element type. The code is in `bsep_sim/injector/boiling.py`.

| Vapour pressure | State | Result |
|---|---|---|
| below the chamber pressure | liquid all the way | holds |
| between chamber and injector pressure | boils in the holes | NOT CHECKED for a liquid formula, because less flows. Nitrous oxide uses Eq. (3), which covers it, UNVALIDATED for the holes at hand |
| at or above the injector pressure | has boiled before the holes | NOT CHECKED: a mixture arrives and no model held here covers it |
| none, above the critical temperature | gas | isentropic gas flow for plain orifices and the element types with gas passages. The swirl model needs a liquid and says so |

The vapour pressures come from the IPA equation of state of this project and from CoolProp. None is held for blends of fuel and water, so they read NOT CHECKED.

A loss between the tank and the holes takes nitrous oxide below its vapour pressure, and part of it boils before it arrives. The pressure falls from the tank state to \(p_1\) at constant enthalpy. The liquid left is saturated at \(p_1\), at a lower temperature, and the share of the mass that is vapour is

\[
x = \frac{h_l(T_1) - h_l(p_1)}{h_v(p_1) - h_l(p_1)} \tag{4}
\]

The flow given is that of the liquid alone. At 15 °C and 36 bar, 10 % of the mass and half of the volume is vapour, so holes sized this way are too small. Raise the tank pressure with another gas, cool the nitrous oxide, or cold-flow the injector.

[Fixed hardware](test-day.md) takes LOx and the fuel as liquids. A fire where one of them boils or is a gas reads NOT CHECKED, and so does nitrous oxide that has boiled before the holes.

<a id="one-area"></a>
### One area for one injector

Fixed hardware freezes the area of a nitrous oxide injector with the same flux as the sizing above, \(C_d A = \dot m / G\). This is the drilled area times \(C_d\). A fire turns the flux round for the pressure drop at its own flow (`drop` in `injector/n2o.py`). LOx and the fuel keep Eq. (1).

| 2 kN nitrous oxide and IPA example as it was at O/F 3.0, 15 °C, 36 to 30 bar, 0.7957 kg/s | Frozen CdA |
|---|---:|
| First version, density of the vapour, 91 kg/m³ | 76.28 mm² |
| Second version, liquid formula, 877 kg/m³ | 24.53 mm² |
| Now, two-phase flux, 27,720 kg/(m² s) | 28.71 mm² |
| The drilled holes, 43.50 mm² at \(C_d\) 0.66 | 28.71 mm² |

A hardware file is a record and is never changed. A file that holds one of the earlier areas is found by the source text saved with the area and by the area the same design gives now. Every fire, map, plan and cold-flow table on it reads NOT CHECKED with both areas. To clear it, freeze it again: open the design in the older app (`bsep app --page /old`), choose Start a new record on the As-built hardware page and save it under a new name, or call `freeze(config).save(path)`. A measured CdA in the as-built record replaces the frozen area, so such a file has no warning.

The chug screen takes the pressure drop as that of a liquid. A choked two-phase flow does not follow the chamber pressure, and that is not modelled.

<a id="hazards-and-warnings-every-n2o-run"></a>
!!! danger "Nitrous oxide can decompose violently"
    It releases heat as it breaks down, and the reaction has burst tanks. Clean every part as for oxygen, keep vapour out of the lines before the injector, and do not compress the gas quickly. The software prints this warning and does not calculate whether it can happen.

Nitrous oxide is not offered as a coolant, because no conductivity data are held for it.

## Verification

`bsep handcalc configs/example_2kN_30bar_n2o_ipa.yaml` works out the nitrous oxide flow of Eq. (3), the fuel flow of Eq. (1), the vapour pressure and the feed margins by hand and compares them.

`tests/test_injector_boiling.py` checks the boiling states at 1.1, 1.0 and 0.8 times the vapour pressure at 293.15 K, with the vapour share of Eq. (4) worked by hand from the saturation enthalpies. It also works out the flux of Eq. (3) from the saturation tables alone, as the largest of 4000 outlet pressures. The frozen area agrees within 0.2 %.

<a id="held-out-check-one-point-residuals-recorded-nothing-tuned"></a>
## Validation

One point can be read from a figure of [@Waxman2013N2OInjectors], at 280 K, 48.5 bar and a pressure drop of 22.8 bar. The effective discharge coefficient there is about 0.6.

| Model | Predicted | Error |
|---|---:|---:|
| Liquid only | 0.77 | +28 % |
| Between the two, the default | 0.69 | +14 % |
| Equilibrium | 0.57 | −5 % |

One rounded value cannot choose a model. The default was kept because its authors state its scatter, ±15 %. Measure the flow of your own injector with nitrous oxide before relying on any of them.

## References

<!-- references -->
