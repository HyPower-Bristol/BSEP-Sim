---
stage: igniter
facts:
  Gives: Size of a spark-lit torch, the ignition margin at the spark, its heat against the engine flow, and its timing
  features: [T15]
  Known error: Pressure before it lights 6 to 19 % low on nine tests. Every test with a margin above 1.9 lit
  Not covered: UNVALIDATED for IPA, and for whether a torch lights a given engine
  Used in: "[Igniter stage](../guide/igniter.md), `bsep igniter`. Config `igniter`"
  Code: "`bsep_sim/igniter/model.py`, `bsep_sim/igniter/gas.py`, `bsep_sim/igniter/data.py`, `bsep_sim/igniter/spec.py`, `bsep_sim/igniter/example.py`, tests in `tests/test_igniter.py`"
---
# Igniter

Sizes a spark-lit torch, checks the mixture at the spark, compares the igniter with the engine flow and times it against the start. Pyrotechnic, hypergolic and direct spark igniters are recorded by the heat they release.

```bash
bsep igniter configs/demo_3kN_40bar.yaml --example --start --feed-example
```

`--example` uses a made-up torch and `--feed-example` the made-up feed system of the demo engine.

<a id="torch"></a>
## Torch

Oxygen gas and part of the fuel burn lean at the spark plug (the core). The rest of the fuel cools the tube and joins ahead of the torch throat or at its outlet.

| Quantity | Relation |
|---|---|
| Gas | CEA at the core and at the overall O/F, with the enthalpy of the feeds at their supply state |
| Throat | \(A_t = \dot m\, \eta\, c^* / p\) with the flow and gas that pass it |
| Oxygen and gaseous fuel orifices | largest isentropic mass flux of the real gas (CoolProp) |
| Liquid fuel orifices | \(C_dA = \dot m / \sqrt{2 \rho\, \Delta p}\) |
| Heat output | \(\dot Q = \eta^2\, \dot m\, [h_{feeds} - h_{products}(T)]\) |

\(T\) is the temperature the main propellants must reach. The products are CO2, CO, H2O vapour, H2 and O2 after the radicals recombine, with heats of formation from the CEA thermo data. A rich mixture keeps the CO2/CO ratio of the chamber. The factor \(\eta^2\) stands for unfinished burning, because gas temperature goes with \(c^{*2}\).

Measured \(c^*\) efficiency of a fuel-cooled oxygen/ethanol torch is 0.52 to 0.78 (nine tests, [@lawver1985ignition] Table XVIII, against the CEA value at the overall O/F). A higher input is flagged.

<a id="spark"></a>
## Spark

Before it lights, cold oxygen fills the torch and sets the pressure. The chamber pressure is lower than in the burn, so the liquid fuel flow is higher and the core O/F lower. Liquid fuel is given no gas volume.

The ignition limit is a pressure times chamber bore against core O/F:

- Oxygen/ethanol: measured curves at 10, 30 and 50 mJ per spark, 300 sparks per second, 0.15 in and 0.30 in chambers ([@lawver1985ignition] Figure 52, printed page 94). The curve at or below the spark energy is used. Read from the page image to about 5 %.
- IPA uses the ethanol curves and is UNVALIDATED.
- Methane: a calculated curve (Figure 31, printed page 52), UNVALIDATED. The report found the same calculation too low for ethanol.
- Hydrogen: no limit is held.

Some tests of the source failed to light at up to 1.9 times the 50 mJ curve (Figure 51), so a margin below 1.9 is flagged. That factor belongs to 50 mJ sparks in chambers of 3.8 and 7.6 mm. An ethanol torch outside them is flagged too.

<a id="engine"></a>
## Against the engine

The heat share is the part of the full engine flow the igniter can bring from its inlet state to the autoignition temperature at ambient pressure:

\[ s = \frac{\dot Q}{\dot m_f\, [h_f(T) - h_f(T_{in})] + \dot m_{ox}\, [h_{ox}(T) - h_{ox}(T_{in})]} \]

The default temperature is the autoignition temperature in air at 1 atm: 672 K for IPA and 636 K for ethanol ([@juarez2020determination], Table 7.0-1). In oxygen at 103 bar the same report measured 472 K for IPA and 466 K for ethanol, so the default asks for more heat. Above 600 K the IPA enthalpy extrapolates its equation of state.

No published rule for the smallest torch was found. Two published igniters that lit an engine are shown next to the design:

| Igniter | Igniter flow, % of engine flow | Source |
|---|---|---|
| Catalytic igniter, 89 kN LOx/LH2 engine. Delay 14 to 60 ms, longer at lower flow | 0.15 to 0.40 | [@burge1965investigation], pages 90 and 205 |
| Oxygen/ethanol torch, 2.8 kN thruster | 1.6 to 2.3 | [@lawver1985ignition], Tables IV and XVIII |

A flow share below the lowest of these is flagged. Whether an igniter lights a given engine is UNVALIDATED.

<a id="delay"></a>
## Late ignition

Propellant that enters before the engine lights can burn at once. The bound \(p = p_{amb} + m\,\gamma\,(\Gamma c^*)^2 / V\) is the one on the [feed start page](feed-transient.md#hard-start). The page gives the mass collected at full flow in the entered delay and the delay that keeps the bound at the pressure limit. The limit is the steady chamber pressure unless one is entered. With no delay entered, or a delay of 0, the check is reported as not run. The demo engine burns 1.32 kg/s, so 10 ms collect 13.2 g and the bound is 331 bar. The made-up 0.6 ms of the demo torch collect 0.79 g and give 21 bar. The flow into an empty chamber is higher than the design flow, so the [start run](#start) can still find a hard start.

<a id="start"></a>
## Start sequence

| Time | Relation |
|---|---|
| Feed reaches the torch | valve opening plus the line volume over the cold flow |
| Mixture at the spark | later feed plus 3 time constants of the cold chamber |
| Lights | the later of that and the spark, plus one spark interval |
| Ready | plus 3 time constants of the hot chamber |

Three time constants reach 95 %. The time constant is \(V / (A_t\, \Gamma^2 c^*)\). The stage badge shows the igniter's own checks: Not run until they have run for the inputs as they are, a fail with its first failed check, and Part checked while anything is listed as NOT CHECKED. A fail stays until the same run is repeated and passes, or an input changes. The start run lights the igniter when it is ready and uses the [feed transient](feed-transient.md#start). It flags an igniter that is late, one that stops before the engine lights, and a torch that is still on when the engine pressure passes the value that unchokes its throat.

In the demo start the engine lights at 132.5 ms and passes 5.6 bar at 133.0 ms. A torch shut between the two clears the flag in the calculation. That window of 0.5 ms moves by 0.7 ms when the LOx valve opens 0.6 ms later, so the demo keeps its torch on and the flag stands. A check valve in the torch lines or a purge is not modelled. A torch whose pressure stays above the engine does not have the problem.

## Checks

Checked in `tests/test_igniter.py`.

Against NASA CR-171884 Table XVIII, with nothing fitted. These tests were not used to draw the ignition curves:

| Quantity | Result |
|---|---|
| Lit or not, margin up to 1.0 | 0 of 5 tests lit |
| Margin 1.0 to 1.9 | 5 of 8 lit |
| Margin above 1.9 | 4 of 4 lit |
| Pressure before it lights, 9 tests | 6 to 19 % low, 13 % rms |

The pressure error is on the safe side for the spark margin. The measured pressure includes fuel that the model gives no volume.

By other routes:

| Quantity | Check | Ratio |
|---|---|---|
| Torch flow, 10.3 bar, 0.2 in throat | methane torch of CR-171884 Table VI | 1.00 |
| Pressure before it lights | same table, 23 psia | 0.99 |
| Ideal \(c^*\), LOx/methane, O/F 1.8 | same table, 5631 ft/s | 0.98 |
| Oxygen orifice | perfect gas, \(\gamma\) 1.4 | 1.015 |
| Heat output | temperature at which it is zero, against the CEA flame temperature of a lean torch | 1.00 |
| Heat of LOx to 298 K | latent heat plus mean \(c_p\) | 1.00 |

[@repas1994hydrogen] describes a hydrogen torch with a core at O/F 40 "approximately 2050 K" and an outlet at O/F 5 of 3100 K. CEA gives 2310 K and about 3000 K for these mixtures.

## Limits

- The torch wall, tube cooling and run time are not calculated.
- Sprays, mixing and the path of the torch flame in the engine are not modelled.
- The ignition delay of the engine is an input.
- Only oxygen gas is available as the torch oxidiser.

Table XVIII is in `data/extracted/igniter/`.

## References

<!-- references -->
