# Feed start, stop and shut-in liquid

Code: `bsep_sim/feed/transient.py` and `bsep_sim/feed/trapped.py`, CLI `bsep feed`, server tasks `feed_transient` and `feed_trapped`, Feed stage in the app.
Inputs: `start` and `trapped` in the [feed system](feed-system.md) block.

```bash
bsep feed configs/demo_3kN_40bar.yaml --example --no-march --transient both      # start, stop and the shut-in segments
```

## <a id="start"></a>Start and stop

**Waves.** In each pipe the liquid follows the one-dimensional momentum and mass balances of a slightly compressible liquid. Along lines dx/dt = ±a they become
dp = ∓(a / A) dṁ less friction, and are stepped on a grid where each reach takes one time step (method of characteristics). Friction uses the friction factor of the
steady flow. The wave speed is

a = c / sqrt(1 + (rho c² / E)(d / t)(1 - nu²))

with c the speed of sound of the liquid from its equation of state. The second term is the growth of a thin wall held against axial movement. A pipe with no wall
thickness given is rigid, which gives the highest wave speed. The time step puts a whole number of reaches in every pipe. The change of wave speed this needs is
reported and is at most 3 % where a step can be found.

**Parts.** Fittings, filters and orifices are quadratic losses between pipes. The main valve is the first ball, butterfly, gate or poppet valve of the line, or
the one chosen. Its effective area is linear in time over the stroke. The engine is a quadratic loss from its inlet to the chamber, set at the steady flow.

**Start.** The valves are shut and the lines are empty past them. The liquid past the valve moves as one body with its friction until it has filled the pipes and the
`volume` after them (jacket, manifold, dome). It then meets the injector, slows, and sends a pressure wave back. The losses of the jacket and manifold are left out
while they fill, so the filling is fast and the spike is high.

**Chamber.** After ignition p_c follows tau dp_c/dt = eta c* ṁ / A_t - p_c with tau = L* / (Γ² c*), the same gas residence time as in [stability](stability.md).

**Stop.** Steady flow, then both valves close. A valve shut within 2 L / a gives the sudden-stop pressure rho a v. A slower valve gives less. The flow holds until
the valve is nearly shut, so a stroke several times 2 L / a can still give a large part of it.

Pressures stored for the plots are the highest in each interval. The peak is taken from every time step.

## <a id="hard-start"></a>Hard-start screen

Both propellants collect in the chamber from the time they arrive until they burn. The run adds up each one. The part that can burn is limited by the scarcer
propellant at O/F 0.7 to 3.6, the range of the c* map. If it all burns at constant volume before any gas leaves:

p = p_amb + m gamma (Γ c*)² / V

because R T = (Γ c*)² at constant pressure and a perfect gas is gamma times hotter at constant volume. It is an upper bound: liquid that has not evaporated burns
slowly and gas leaves through the throat. It covers the moment of ignition only: a surplus of one propellant burns later with what follows, and is flagged with its mass.

The screen runs only when the igniter time, a delay above 0 and the volume after the pipes of both sides are entered, and the engine lights within the run. Otherwise the result says that it was not run.
A delay of 0 would find nothing to burn. The mass that gives the steady p_c by this equation is shown beside it. A bound above the steady p_c is flagged. No published
limit on the collected mass is applied.

## <a id="trapped"></a>Shut-in liquid

A line segment closed at both ends and warmed holds its mass. Its pressure follows the equation of state at the density left by the growth of the wall,
Δp (d / (E t))(5/4 - nu) + 3 alpha ΔT for a thin pipe with closed ends. Gas in the segment is squeezed as an ideal gas at the liquid temperature. The first-order rise
is (beta - 3 alpha) / (kappa + wall growth). Reported: the warming and heat that reach the limit, and the time at a given heat flow.

The relief has to hold its opening pressure in every state between the shut-in temperature and `T_env`:

- One phase: beta Q / c_p leaves, the mass that leaves a fixed volume held at constant pressure. This covers the liquid, the vapour once all the liquid is gone, and
  the fluid above its critical pressure.
- Boiling (opening pressure below critical): the vapour made, Q / h_fg, pushes out its own volume. What reaches the valve may be liquid, vapour or any mixture, and all are tried.

The area is the largest of these, and the result names the state that sets it. Liquid reaching the valve while the segment boils is usually the worst, because it flashes on
the way through. The mass flux is the largest along the isentrope with both phases in equilibrium and at one speed (homogeneous equilibrium). The isentrope is built from
the saturation line, in the same way for IPA and the CoolProp fluids.

The relief is not sized, and the result says why, when no heat flow is entered, when `T_env` is above the range of the property model, or when the opening pressure is
within about 2 % of the critical pressure. A relief with no area entered is reported as not checked. A hot jacket is a separate case: see [structural survival checks](structures-survival.md).

## Demo engine

The example system is made up: LOx valve at 0 ms, fuel valve at 100 ms, 50 ms strokes, igniter lit throughout and 10 ms before the propellants burn.

| | Fuel | LOx |
|---|---|---|
| Wave speed, rigid wall | 1193 m/s | 930 m/s |
| Reaches the chamber | 158 ms | 66 ms |
| Highest pressure, start | 192 bar at 159 ms | 175 bar at 37 ms |
| Sudden-stop pressure rise at the steady flow | 37 bar | 34 bar |
| Highest pressure, stop in 20 ms | 73 bar | 72 bar |
| Collected before ignition at 168 ms | 12.1 g | 134.8 g |
| Shut-in segment, warming to 100 bar | 4.6 K | 2.3 K |
| Relief area at 70 bar and 200 W | | 0.069 mm² at 172 K, 0.004 mm² cold |

90 % of p_c is reached at 170 ms. 55 g can burn, with a bound of 1295 bar. 1.7 g gives the steady p_c.

The spikes come from filling the empty line through a wide-open valve. The fuel spike is the liquid meeting the injector and the LOx spike is the liquid meeting the
trim orifice. Both are more than three times the tank pressure. A slower valve, a restriction near the valve or a prefilled line lowers them. 10 ms of both propellants is about thirty times the mass whose bound is the steady p_c.

## Checks

| Check | Method | Result |
|---|---|---|
| Sudden closure | rho a v, and return after 4 L / a | exact without friction |
| Wave speed | compressibilities of liquid and wall added | exact |
| Opening of a long line | rigid column, ṁ = ṁ1 tanh(t / T) | within 3 % |
| Filling time | volume over the flow set by the valve | within 2 % |
| Spike at the end of filling | a / A times the flow lost | within 0.5 % |
| Chamber pressure after the start | steady balance solved without time steps | within 0.1 % |
| Peak and rise time on a grid twice as fine | grid change | within 5 % and 2 % |
| Shut-in IPA | separate routine of the structural checks, and beta / kappa | within 0.01 % and 2 % |
| Wall growth, gas cushion | first-order balance, volume left by the liquid | within 3 % and 0.1 % |
| Relief flow | mass and energy balance of a small warming from the property tables | within 0.2 % |
| Boiling relief flow | mass and energy balance of a boiling volume that loses liquid | within 1 % |
| Choked flux | ideal gas | within 0.5 % |
| Flashing flux | CoolProp's own isentropic flash, LOX, ethanol and methane | within 1 % |
| Flashing flux of boiling IPA | equilibrium rate, (h_fg / v_fg) / sqrt(T c_p) | within 25 % |

No measured start, stop or shut-in line has been compared. All results on this page are UNVALIDATED for a built system.

## Limits

- Tank pressures are held.
- Gas ahead of the liquid leaves freely. Trapped gas would soften the spike or, in a dead end, raise it.
- LOx does not boil in a warm line. Chill-down is not modelled.
- Where the pressure falls to the vapour pressure it is held there and flagged. The pressure rise when the gap closes is not modelled, so the peak reported may be low.
- Friction of the steady flow damps waves too little, so ringing after a stop lasts longer than in a real line.
- A venturi is a plain loss, without its cavitating limit.

## Code

In `bsep_sim/`: `feed/transient.py` (start and stop), `feed/trapped.py` (shut-in liquid) and `feed/relief.py` (relief valve area).
