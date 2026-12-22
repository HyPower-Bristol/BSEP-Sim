# Feed system: lines, valves, tanks, pressurant and the burn

Code: `bsep_sim/feed` (`losses.py` parts, `network.py` one line, `gas.py` tank gas and bottle, `system.py` sizing and burn), CLI `bsep feed`, server tasks
`feed_system` and `feed_burn`, Feed stage in the app. Inputs: the config block `feed_system` (`bsep_sim/feed/spec.py`), or a file of the same shape.

```bash
bsep feed configs/demo_3kN_40bar.yaml --example --burn 5         # the made-up system of the demo engine
bsep feed CFG --system my_feed.yaml --burn 8 --gas-model isothermal -o runs/feed
```

A system is one tank and one line per propellant, listed part by part from the tank outlet to the engine inlet, plus one pressurant bottle shared by the
regulated tanks. All pressures are absolute. The engine side comes from the design: injector drop, jacket drop and any engine orifice. The line figure in the
`feed` block (`dp_lines_fuel`, `dp_lines_ox`) is replaced by the parts listed here. *Use in the pressure budget* in the app copies the result back to it.

## <a id="line"></a>Line pressure budget

The total pressure is followed through the parts in order. With velocity head q = rho v² / 2 at the bore of the part:

| Part | Loss | Source |
|---|---|---|
| Pipe | f (L/d) q, f from Colebrook, 64/Re below Re = 2300, plus rho a dz | [@huzel1967design] Table 7-3 for drawn-tube roughness (1.5 µm) |
| Fitting, valve | K q, K below | [@huzel1967design] Table 7-4 |
| Larger bore | (1 - (d1/d2)²)² q1 | Borda-Carnot |
| Smaller bore | K q2, K = 0.50, 0.42, 0.33, 0.19, 0 at d2/d1 = 0, 0.25, 0.5, 0.75, 1 | [@huzel1967design] Table 7-4 |
| Part with a K_v | rho (Q / K_v)² referred to water at 1 bar | definition of K_v (K_v = 0.865 C_v) |
| Filter | the supplier's clean drop, scaled with rho Q² or with mu Q, times a dirt factor | supplier data, an input |
| Orifice | mdot² / (2 rho (C_d A)²) | |

| Fitting | K | Valve, open | K |
|---|---|---|---|
| Entrance | 0.50 | Ball | 0.81 |
| 90° elbow, standard / medium / long | 0.90 / 0.75 / 0.60 | Butterfly | 0.31 |
| 45° elbow | 0.42 | Gate | 0.18 |
| Tee | 1.8 | Poppet | 3.5 (2.5 to 3.5) |
| | | Venturi | 1.5 (0.8 to 1.5) |
| | | Check, poppet / swing | 4.0 (2.0 to 4.0) / 2.5 (1.0 to 2.5) |

Where the table gives a range the high end is used. Part-open ball, butterfly and gate valves are interpolated in log K between the openings in the table. An
opening outside the table is refused. The enlargement column of Table 7-4 agrees with Borda-Carnot at d1/d2 = 1/4 and 1/2 (0.92 and 0.56 against 0.88 and 0.56).
Its entry at 3/4 (0.50) does not (0.19), so the equation is used.

Reported per side: the drop of every part, the pressure that reaches the engine, the pressure the engine needs at the design flow, the spare, the tank pressure
that would leave no spare, and the static pressure at each part less the vapour pressure (a negative value is flagged).

Each part also gets its smallest size: the bore of a pipe, or the K_v of a fitting, valve, filter or orifice, that uses up all the spare pressure with every
other part unchanged. It is a limit for one part at a time. Shrinking two parts to their limits leaves the engine short. The inverse relations (`pipe_diameter`,
`kv_needed`, `venturi_throat`) give the bore, K_v or throat for any chosen drop from Python.

## <a id="venturi"></a>Cavitating venturi

The throat sits at the vapour pressure, so the flow depends on the inlet only: mdot = C_d A_t sqrt(2 rho (p_in - p_v)). It holds while the outlet pressure is at
most `recovery` times the inlet pressure. The default 0.8 is the "20 percent of upstream pressure" of [@huzel1967design] (p. 299). C_d is an input with no
default. In the burn a venturi limits the flow whenever the line and engine would pass more, and takes the rest of the pressure drop.

## <a id="gas"></a>Tank gas, bottle and regulator

Each tank gas and the bottle is one well-mixed volume of real nitrogen or helium [@bell2014pure]:

- Tank: dU = h_in dm - p dV. The liquid that leaves makes the volume dV.
- Bottle: dU = -h dm.
- Regulated: gas enters at the bottle enthalpy (a regulator throttles at constant enthalpy) so that the tank stays at the set pressure less the droop. When
  the bottle pressure less `dp_min` falls below that, the tank follows the bottle.
- Blowdown: dm = 0.

`gas_model` sets the heat exchange. `adiabatic` gives no heat to the gas. `isothermal` holds the start temperature. A real tank lies between the two, so run
both. A cold propellant cools the gas and more is drawn: `collapse` multiplies the gas used and has no default other than 1. No published factor is applied, and
a value above 1 is flagged UNVALIDATED.

The bottle volume needed is the smallest real-gas volume that holds every regulator to the end of the burn. The ideal-gas volume is shown beside it:
V (p0 - p_end) = p_tank dV at constant temperature, times gamma with no heat. The regulator area is the C_d A for the gas flow at the lowest bottle pressure,
from the isentropic mass flux of the real gas, choked where it chokes.

## <a id="burn"></a>Burn

At each step the chamber pressure and both flows are solved together: line, engine orifice, jacket and injector drops on each side, and
Pc A_t = eta c* mdot on the frozen hardware of [test-day mode](test-day.md). The gas is then stepped by the liquid that left. The full cooling march is run at the
start and at the end tank pressures. Between them the jacket drop coefficient and the fuel density at the injector are linear in the fuel flow. The burn ends
at the time asked for, when a propellant is used up, or when the tank pressure no longer runs the engine. Thrust uses the design vacuum thrust coefficient and
the ambient pressure of the design. A regulated tank sits at the set pressure less the droop from the first point.

The burn is quasi-steady. Line filling, valve opening, water hammer, start-up and shutdown are in [start, stop and shut-in liquid](feed-transient.md).

## Demo engine (`configs/demo_3kN_40bar.yaml` with `--example`)

The example system is made up. Both tanks are 6 L at 57.5 bar with 1 bar of droop, fed by one 10 L nitrogen bottle at 300 bar.

| 5 s burn | Regulated | Blowdown (15 L tanks, no bottle) |
|---|---|---|
| Pc, start to end | 40.0 to 40.0 bar | 40.6 to 30.5 bar |
| O/F, start to end | 1.193 to 1.193 | 1.192 to 1.394 |
| Thrust, start to end | 3002 to 3002 N | 3046 to 2217 N |
| Hottest wall, start to end | 1158 to 1158 K | 1158 to 1276 K |
| Injector drop / Pc, lowest, fuel and LOx | 0.202 and 0.200 | 0.135 and 0.159 |
| Tank pressure at the end, fuel and LOx | 56.5 and 56.5 bar | 38.5 and 40.5 bar |
| Bottle | 300 to 194 bar, 0.54 kg used, 3.8 L needed | none |

On these blowdown tanks the mixture moves towards LOx as the pressure falls and the wall ends hotter than at the design point, at a lower chamber pressure.

## Checks

| Check | Method | Result |
|---|---|---|
| Bottle mass and volume, stored helium | [@huzel1967design] sample calculation 5-2, cases b and d | within 1 % |
| Venturi flow | sample calculation 7-1 | 179.9 against 180.2 lb/s |
| Valve drop | sample calculation 7-2 | 24.65 against 24.6 psi |
| Laminar pipe | Hagen-Poiseuille | exact |
| Blowdown, 2 bar, N2 and He | p V^gamma and p V constant | within 0.2 % |
| Blowdown, 60 bar | real-gas state at the start entropy and end density | within 0.01 % |
| Bottle after a regulated burn, 300 bar, N2 and He | energy and entropy balance on the end state only, no stepping | within 0.3 % |
| Smallest part sizes | the line walked again with the part at that size | no spare pressure, within 20 Pa |
| Chamber pressure at the end of the burn | full cooling march at the end pressures | within 0.5 % |

Case a of sample calculation 5-2 prints 3.78 ft³ where its own line, 9.975 / (0.374 x 6.9), gives 3.87. It is not used. At 300 bar nitrogen is far from ideal,
so the ideal-gas end pressure of the bottle differs from the real-gas one by about a quarter. The ideal figure is a hand check on size only.

Source status of the constants:

| Constant | Status |
|---|---|
| Drawn-tube roughness 1.5 µm | the usual Moody-chart value for drawn tubing |
| K of an open butterfly valve | reproduces sample calculation 7-2 |
| K of a standard 90° elbow | 0.9 also appears in general pipe-flow tables |
| Every other K in Table 7-4, and the venturi limit of 0.8 | entered from [@huzel1967design], not yet read against it a second time: UNVALIDATED |

The checks cover the equations and their solution. No measured burn or measured line drop has been compared, so the drops, the bottle use and the drift in Pc and O/F
are UNVALIDATED for a built system.

Inputs left blank or at an ideal value (regulator area, `dp_min`, droop, `collapse`, usable liquid, filter dirt, bottle, bore changes) are listed in the output as NOT CHECKED.

## Limits

- Liquids below their boiling point only. Self-pressurised N2O flows as two phases and is refused: see [N2O orifices](injector-n2o.md). Water blends are refused because no viscosity is held.
- Loss coefficients are for fully turbulent flow through parts far enough apart not to interact.
- No heat flow into lines, tanks or the bottle, and no vapour in the tank gas.
- Velocity heads at bore changes are counted only where a bore change is listed.

## Code

In `bsep_sim/`: `feed/system.py` (budget, sizes and burn), `feed/network.py` (one line), `feed/losses.py` (each part's loss), `feed/gas.py` (pressurant), `feed/spec.py` (inputs), `feed/example.py` (the made-up example) and `server/feed_tasks.py` (the app's tasks).
