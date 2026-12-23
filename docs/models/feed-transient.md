---
stage: feed
facts:
  Predicts: Pressure waves in the lines when valves open and close, the rise of chamber pressure, the danger of a hard start, and the pressure of liquid shut between valves
  features: [T15, S15, T20]
  Known error: Not known. No measured start, stop or shut-in line has been compared
  Not covered: UNVALIDATED for a built system. Chilling the LOx line and collapsing vapour pockets are left out
  Used in: "[Feed stage](../guide/feed.md), `bsep feed --transient`"
  Code: "`bsep_sim/feed/transient.py`, `bsep_sim/feed/trapped.py`, `bsep_sim/feed/relief.py`, tests in `tests/test_feed_transient.py`"
moved:
  verification: [checks]
  assumptions-and-valid-range: [limits]
  hard-start: [hard-start-screen]
  the-demo-engine: [demo-engine]
---
# Start, stop and shut-in liquid

A valve that moves quickly sends a pressure wave through the line. The peak can be several times the tank pressure. This model follows those waves through a start and a stop. It also screens for two dangers, propellant that collects before it lights and liquid shut between two valves.

<a id="start"></a>
## Start and stop

### Equations

A change of flow and a change of pressure travel together at the wave speed \(a\).

\[
dp = \mp \frac{a}{A} \, d\dot m \; \text{along} \; \frac{dx}{dt} = \pm a, \qquad a = \frac{c}{\sqrt{1 + \dfrac{\rho c^2}{E} \, \dfrac{d}{t} \, (1 - \nu^2)}} \tag{1}
\]

Friction is taken off along the way. Stopping a flow of speed \(v\) at once gives the rise \(\rho a v\). A valve counts as sudden if it closes in less than \(2L/a\), the time for a wave to travel to the end and back.

**Start.** The lines are empty after the valves. The liquid runs in as one body until it has filled the pipes and the jacket or manifold behind them. Then it meets the injector, slows down and sends a wave back.

**Chamber.** Once lit, the chamber pressure follows the flow with the time the gas stays in it.

\[
\tau \frac{dp_c}{dt} = \frac{\eta_{c^*} c^* \dot m}{A_t} - p_c, \qquad \tau = \frac{L^*}{\Gamma^2 c^*} \tag{2}
\]

**Stop.** Both valves close from steady flow. The flow holds until a valve is nearly shut, so even a stroke several times longer than \(2L/a\) can give a large part of the full rise.

<a id="hard-start"></a>
## Hard start

Propellants that arrive before the igniter works collect in the chamber. If they all burn at once, before any gas can leave, the pressure is

\[
p = p_{amb} + \frac{m \, \gamma \, (\Gamma c^*)^2}{V} \tag{3}
\]

This is an upper limit. Liquid that has not evaporated burns slowly. It is worked out only if you give the time of the igniter, a delay above 0 and the volume behind the pipes. Without them the result says that the screen did not run.

<a id="trapped"></a>
## Shut-in liquid

Liquid shut between two valves cannot expand when it warms. Its pressure rises at about

\[
\frac{dp}{dT} = \frac{\beta - 3 \alpha}{\kappa + \kappa_{wall}} \tag{4}
\]

and the model follows the real equation of state. It gives the warming that reaches your limit, the time that takes at a given heat flow, and the relief valve needed to hold an opening pressure. The relief is sized for whatever may reach it, liquid, vapour or a boiling mixture. The mixture is usually the worst.

A [hot cooling jacket](structures-survival.md#trapped-fuel) that is shut in is a separate and more serious case.

| Symbol | Meaning | Unit |
|---|---|---|
| \(c, \rho\) | speed of sound and density of the liquid | m/s, kg/m³ |
| \(E, \nu, d, t\) | modulus and Poisson's ratio of the pipe, its bore and wall | Pa, none, m, m |
| \(\tau\) | time the gas stays in the chamber | s |
| \(m, V\) | propellant that can burn, volume of the chamber | kg, m³ |
| \(\Gamma\) | function of \(\gamma\) for choked flow | none |
| \(\beta, \kappa\) | expansion and compressibility of the liquid | 1/K, 1/Pa |
| \(\alpha, \kappa_{wall}\) | expansion of the pipe, and its give under pressure | 1/K, 1/Pa |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Tank pressures stay as they are | true for the short time of a start or stop |
| The gas ahead of the liquid leaves freely | trapped gas softens the peak, or raises it in a dead end |
| LOx does not boil in a warm line | a real first start is different until the line is cold |
| A gap that opens where the pressure falls to the vapour pressure is marked, and its collapse is left out | the real peak may be higher |
| Friction as in steady flow | ringing after a stop lasts longer than it would |
| A pipe without a wall thickness is stiff | the wave speed is then at its highest |

## Use in the software

This runs a start and a stop of the demo engine with a made-up feed system. It takes a few seconds and prints the numbers of [the demo engine](#the-demo-engine) below.

```bash
bsep feed configs/demo_3kN_40bar.yaml --example --no-march --transient both
```

In the app open :app-feed_start:. Without a feed system in the design its button loads the same made-up one. For your own engine leave `--example` out and give the pipes and valves in the design file, with these lines for the timing and the shut-in liquid.

```yaml
feed_system:
  start:
    ox: {open_at: 0.0, open_time: 0.05, close_at: 0.0, close_time: 0.02, volume: 0.5e-4}
    fuel: {open_at: 0.10, open_time: 0.05, close_at: 0.02, close_time: 0.02, volume: 1.0e-4}
    ignition_at: 0.0
    ignition_delay: 0.01
    duration: 0.6
  trapped:
  - {name: LOx run, side: ox, volume: 1.2e-4, p: 48.0e5, T_env: 300.0, limit: 100.0e5, heat: 200.0, relief: 70.0e5}
```

### The demo engine

The feed system is made up. The LOx valve opens first and the fuel valve 100 ms later, both in 50 ms.

| | Fuel | LOx |
|---|---:|---:|
| Wave speed | 1,193 m/s | 930 m/s |
| Reaches the chamber | 158 ms | 66 ms |
| Highest pressure in the start | 192 bar | 178 bar |
| Rise for a sudden stop | 37 bar | 34 bar |
| Highest pressure in a stop of 20 ms | 73 bar | 72 bar |
| Collected before it lights at 168 ms | 12 g | 135 g |
| Warming of the shut-in line to 100 bar | 4.6 K | 2.3 K |

**The peaks in the start** are more than three times the tank pressure of 57.5 bar. They come from liquid running through an empty line and hitting the injector. A slower valve, a restriction near the valve or a filled line brings them down.

**The hard-start limit** is 1,295 bar for the 55 g that can burn. Only 1.7 g gives the normal chamber pressure. A delay of 10 ms with both propellants flowing collects about thirty times that.

## Verification

| Check | Result |
|---|---|
| Sudden stop, \(\rho a v\), and its return after \(4L/a\) | exact without friction |
| Opening of a long line, against the closed form | within 3 % |
| Time to fill a line | within 2 % |
| Peak at the end of filling | within 0.5 % |
| Peak and rise time on a grid twice as fine | within 5 % and 2 % |
| Shut-in isopropanol against the [structural check](structures-survival.md) | within 0.01 % |
| Flow of a boiling liquid through a relief valve | within 1 % |
| Choked flux of boiling isopropanol, against a simple formula | within 25 % |

The wave speed and friction follow the usual method of characteristics. Pipe data are those of the [line model](feed-system.md) [@huzel1967design].

## Validation

None. Put a fast pressure sensor near the valve and the injector on the first water test.

## References

<!-- references -->
