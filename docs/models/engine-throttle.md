---
no_source: "the two equations are the definition of c\\* and the square law of an orifice"
facts:
  Decides: How far the chamber pressure of a finished engine can be turned down
  features: [E10]
  Gives: Thrust, specific impulse, separation margin, wall and coolant temperature and spare pressure at each chamber pressure
  Command line: "`bsep throttle`"
  Known error: The wall and coolant temperatures carry the errors of the [cooling march](regen-cooling.md)
  Code: "`throttle_map` in `bsep_sim/engine/analysis.py`, tests in `tests/test_engine_throttle.py`"
---
# Throttle map

A throttle map runs one engine at several chamber pressures. The hardware does not change, and the flows are scaled to match. Use it to see how gently an engine could be started or tested.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="what-it-does"></a>
## Run a map

```bash
bsep throttle configs/demo_3kN_40bar.yaml --pc 40 35 30 25
```

In the app it is the **Throttle** card on the **Altitude and throttle design** branch of the [Nozzle stage](../guide/nozzle.md).

<a id="demo-engine-result-configsdemo_3kn_40baryaml-with-losses-on-delivered-thrust"></a>
## Read the result

| Chamber pressure | Thrust | Flow | Delivered Isp | Exit over separation pressure | Peak hot wall | Coolant outlet | Spare fuel pressure |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **40 bar** | **2,933 N** | **1.323 kg/s** | **226.0 s** | **2.72** | **1,163 K** | **404 K** | **15.1 bar** |
| 35 bar | 2,528 N | 1.158 kg/s | 222.6 s | 2.33 | 1,154 K | 410 K | 23.7 bar |
| 30 bar | 2,123 N | 0.993 kg/s | 218.1 s | 1.96 | 1,142 K | 416 K | 31.8 bar |
| 25 bar | 1,717 N | 0.827 kg/s | 211.7 s | 1.59 | 1,128 K | 424 K | 39.4 bar |

- **Thrust** falls faster than chamber pressure, because the nozzle expands the gas too far for the lower pressure.
- **Separation** starts when the exit over separation pressure drops below 1. The demo engine stays above it down to 25 bar.
- **The wall** gets only a little cooler. Less heat arrives, and less coolant flows to take it away.
- **The coolant** gets hotter and its pressure falls, so it comes closer to boiling. Below 47.6 bar in the jacket IPA can boil. The [test walkthrough](../guide/walkthrough-test.md) shows that this rules out a fire at 35 bar unless the jacket is held at a higher pressure.
- **The injector** loses pressure drop faster than the chamber does. Δp/p<sub>c</sub> falls from 0.20 at 40 bar to 0.125 at 25 bar, which makes [chug](../guide/injector.md#stability) more likely.

A pressure that cannot be solved is listed with the reason.

<a id="hand-calculation"></a>
## How it works

The throat, contour, channels, mixture ratio and c\* efficiency are held at the design values. The flow follows from the chamber pressure and the definition of c\*.

\[
\dot m = \frac{p_c A_t}{c^*} \tag{1}
\]

A fixed injector passes a flow that rises with the square root of its pressure drop, so the pressure drop falls with the square of the flow.

\[
\frac{\Delta p_{inj}}{p_c} = \left( \frac{\Delta p_{inj}}{p_c} \right)_{design} \frac{p_c}{p_{c,design}} \tag{2}
\]

The cooling march is then run again at the new flows, with the jacket inlet pressure solved so that the engine reaches its chamber pressure.

**Check by hand.** At 35 bar Eq. (1) gives 0.875 times the design flow of 1.3234 kg/s, or 1.158 kg/s, because c\* hardly changes over this range. The software gives 1.158 kg/s. The test `test_hand_scalings_without_cooling` makes the same check at each pressure.

<a id="not-modelled"></a>
## Not covered

- The c\* efficiency is held at its input value. A real injector mixes less well at a lower flow.
- Starting the engine at a low chamber pressure
- Chug at the lower pressure. `bsep fire` and `bsep envelope` screen it at each pressure
- A jacket that needs a set inlet pressure. The map needs `cooling.p_in` to be blank and a `feed` block

[Test mode](test-day.md) predicts a single fire in more detail and checks every limit.
