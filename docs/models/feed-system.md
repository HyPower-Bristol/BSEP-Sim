---
stage: feed
facts:
  Predicts: Pressure lost in the lines, size of the pressurant bottle, and how chamber pressure and mixture ratio drift during a burn
  features: [F08, T08, E14, F05]
  Known error: Not known. No measured line drop or burn has been compared
  Not covered: UNVALIDATED for a built system. Self-pressurised nitrous oxide and water blends are refused
  Used in: "[Feed stage](../guide/feed.md), `bsep feed`"
  Code: "`bsep_sim/feed/`, tests in `tests/test_feed_system.py`"
moved:
  the-demo-engine: [demo-engine-configsdemo_3kn_40baryaml-with-example]
  verification: [checks]
  assumptions-and-valid-range: [limits]
  line-pressure: [line-pressure-budget]
  tank-gas-and-bottle: [tank-gas-bottle-and-regulator]
---
# Lines, tanks and burn

The feed system is everything between the tanks and the engine. This model takes a list of parts and follows the pressure through them. It then empties the tanks and shows what the engine does while they empty.

<figure markdown>
![Pressure path from delivery to the chamber on the fuel and LOx sides with the demo engine's values](../img/diagrams/feed-path.svg){.diagram}
<figcaption>Without a feed system the lines are one number on each side. The model on this page works that number out.</figcaption>
</figure>

There is one tank and one line per propellant, and one bottle of nitrogen or helium for the tanks. Pressures are absolute.

<a id="line"></a>
## Line pressure

The parts are taken in order from the tank to the engine. With \(q = \rho v^2 / 2\) in the bore of each part, its loss is

| Part | Loss |
|---|---|
| Pipe | \(f \, (L/d) \, q\) and the change of height, with \(f\) from Colebrook, or \(64/Re\) below \(Re = 2300\) |
| Fitting or valve | \(K \, q\) |
| Step to a larger bore | \(\left( 1 - (d_1/d_2)^2 \right)^2 q_1\) |
| Step to a smaller bore | \(K \, q_2\), with \(K\) from 0.50 for a very small bore down to 0 for no step |
| Part with a \(K_v\) from its supplier | \(\rho \, (Q / K_v)^2\), scaled from water at 1 bar |
| Filter | the supplier's drop when clean, scaled with the flow, times a factor for dirt |
| Orifice | \(\dot m^2 / \left( 2 \rho \, (C_d A)^2 \right)\) |

| Fitting | \(K\) | Valve, open | \(K\) |
|---|---:|---|---:|
| Entrance | 0.50 | Ball | 0.81 |
| 90° elbow, standard, medium, long | 0.90, 0.75, 0.60 | Butterfly | 0.31 |
| 45° elbow | 0.42 | Gate | 0.18 |
| Tee | 1.8 | Poppet | 3.5 |
| | | Venturi | 1.5 |
| | | Check, poppet, swing | 4.0, 2.5 |

The values are from Table 7-4 of [@huzel1967design]. Where it gives a range, the high end is used. Ball, butterfly and gate valves can be part open.

Each part also gets its **smallest size**, the one that would use up all the spare pressure on its own. Do not shrink two parts to that size at once.

<a id="venturi"></a>
### Cavitating venturi

A venturi whose throat boils passes a flow that depends only on the pressure before it.

\[
\dot m = C_d A_t \sqrt{2 \rho (p_{in} - p_v)} \tag{1}
\]

That holds while the pressure after it is below 0.8 of the pressure before it. \(C_d\) is an input.

<a id="gas"></a>
## Tank gas and bottle

The gas in each tank and in the bottle is one mixed volume of real gas [@bell2014pure].

\[
dU_{tank} = h_{in} \, dm - p \, dV, \qquad dU_{bottle} = - h \, dm \tag{2}
\]

| Way to press the tanks | What happens |
|---|---|
| Regulated | gas flows in so that the tank stays at its set pressure. When the bottle gets too low, the tank falls with it |
| Blowdown | no gas flows in, and the pressure falls as the tank empties |

No one knows how much heat the gas takes from the walls. `adiabatic` gives it none and `isothermal` keeps it at its first temperature. The truth lies between, so run both.

The bottle size is the smallest that still feeds the regulators at the end of the burn. A cold propellant cools the gas and more is needed. `collapse` multiplies the gas used to allow for that. It is 1 unless you change it, and no published value is held.

<a id="burn"></a>
## Burn

At each moment the chamber pressure and both flows are solved together, with every loss from tank to chamber and

\[
p_c A_t = \eta_{c^*} c^* \dot m \tag{3}
\]

on the finished engine, as in [test mode](test-day.md). The [cooling march](regen-cooling.md) runs at the first and last tank pressure. Between them the jacket losses change in a straight line with the flow.

The burn ends at the time you ask for, when a tank is empty, or when the pressure can no longer run the engine. Filling the lines and opening the valves have [their own model](feed-transient.md).

| Symbol | Meaning | Unit |
|---|---|---|
| \(f, K, K_v\) | friction factor, loss coefficient, flow coefficient | none, none, m³/h at 1 bar |
| \(L, d, v, Q\) | length, bore, speed, volume flow | m, m, m/s, m³/s |
| \(p_v\) | vapour pressure of the propellant | Pa |
| \(U, h, m, V\) | energy, enthalpy, mass and volume of the gas | J, J/kg, kg, m³ |
| \(A_t\) | throat area | m² |

## Use in the software

```bash
bsep feed configs/demo_3kN_40bar.yaml --example --burn 5
bsep feed my_engine.yaml --system my_feed.yaml --burn 8 --gas-model isothermal -o runs/feed
```

`--example` uses a made-up system for the demo engine. For your own, put a `feed_system` block in the design or in a file of its own.

```yaml
feed_system:
  gas: N2                          # or HE
  gas_model: adiabatic
  bottle: {volume: 0.010, p: 300.0e5, T: 293.15}
  fuel:
    pressurisation: regulated      # or blowdown
    tank: {volume: 6.0e-3, liquid: 5.0e-3, p: 60.8e5, unusable: 0.03, head: 0.4}
    regulator: {dp_min: 10.0e5, droop: 1.0e5}
    line:
    - {kind: fitting, type: entrance, d: 15.75e-3}
    - {kind: pipe, name: Tank outlet, d: 15.75e-3, length: 0.4, dz: -0.4}
    - {kind: valve, name: Main fuel valve, type: ball, d: 12.7e-3}
    - {kind: filter, name: Fuel filter, dp_ref: 0.5e5, mdot_ref: 0.6, rho_ref: 998.0}
  ox: {}                           # the same fields
```

These parts replace `dp_lines_fuel` and `dp_lines_ox` of the [feed block](../guide/feed.md). In the app, **Use in the pressure budget** copies the result back there. An input you leave blank is listed as **NOT CHECKED**.

<a id="demo-engine-configsdemo_3kn_40baryaml-with---example"></a>
### The demo engine

Regulated tanks of 6 L, the fuel at 60.8 bar and the LOx at 57.5 bar, with a 10 L bottle at 300 bar, against blowdown tanks of 15 L.

| Burn of 5 s, start to end | Regulated | Blowdown |
|---|---:|---:|
| Chamber pressure | 40.1 to 40.1 bar | 40.6 to 30.7 bar |
| O/F | 1.00 to 1.00 | 1.00 to 1.26 |
| Thrust | 2,975 to 2,975 N | 3,019 to 2,208 N |
| Peak hot wall | 979 to 979 K | 982 to 1,191 K |
| Tank pressure at the end, fuel and LOx | 59.8 and 56.5 bar | 38.8 and 40.6 bar |
| Bottle | 300 to 181 bar. 4.5 L would do | none |

The blowdown engine drifts towards more LOx as the pressure falls. Its wall ends 209 K hotter than it starts, although the chamber pressure is lower. A blowdown engine has to be checked at the end of its burn.

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Liquids below their boiling point | self-pressurised [nitrous oxide](injector-n2o.md) flows as a mixture and is refused |
| Turbulent flow through parts well apart | two elbows close together lose more or less than twice one |
| No heat into lines, tanks or bottle | LOx warms up and boils in a real line |
| No vapour in the tank gas | a little less gas is needed in reality |

### Code

In `bsep_sim/`: `feed/system.py` (budget, sizes and burn), `feed/network.py` (one line), `feed/losses.py` (the loss of each part), `feed/gas.py` (pressurant), `feed/spec.py` (inputs) and `feed/example.py` (the made-up example).

## Verification

| Check | Result |
|---|---|
| Stored helium, sample calculation 5-2 of [@huzel1967design] | within 1 % |
| Venturi, sample calculation 7-1 | 179.9 against 180.2 lb/s |
| Valve, sample calculation 7-2 | 24.65 against 24.6 psi |
| Laminar pipe | exact |
| Blowdown at 60 bar against the real-gas state at the same entropy | within 0.01 % |
| Bottle after a regulated burn, from its end state only | within 0.3 % |
| Chamber pressure at the end, with a full cooling march | within 0.5 % |

At 300 bar the ideal-gas law is off by about a quarter for the end pressure of the bottle. The software shows it only for comparison.

The roughness of drawn tube, the open butterfly valve and the standard elbow were confirmed elsewhere. The values of \(K\) from Table 7-4 (printed page 286) and the limit of 0.8 (page 299) were read against the book a second time, and all agree. In sample calculation 7-2 the valve comes within 1 % and the duct within 3 %.

## Validation

None. Measure the pressure drop of your lines with water and enter it.

## References

<!-- references -->
