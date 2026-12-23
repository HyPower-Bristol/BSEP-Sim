---
stage: vehicle
facts:
  Decides: Airframe, fins, masses, tanks and launch setting
  Gives: Apogee, speed, dynamic pressure, speed off the rail and static margin
  Command line: "`bsep flight`, `bsep vehicle`, `bsep apogee`"
  Theory: "[Flight and vehicle](../models/flight.md)"
---
# Vehicle

This stage flies a rocket with the engine you designed. It is optional and starts switched off, and the other stages do not depend on it. The flight of a liquid-propellant vehicle is UNVALIDATED, because no flight record with all its inputs is held.

<figure markdown>
![The Vehicle stage after a flight, with the results, the trajectory and the vehicle inputs](../img/app/vehicle.webp)
<figcaption>The Vehicle stage after flying the example vehicle with the demo engine.</figcaption>
</figure>

| Branch | Use it to |
|---|---|
| :app-vehicle_body: | enter the airframe, masses, tanks and launch, or read them from a file |
| :app-flight: | fly it, and read apogee, speeds and static margin |
| :app-vehicle_engine: | choose how the engine burns, and size the tanks for it |
| :app-vehicle_limits: | compare the flight with your own limits |
| :app-apogee: | search for the engine that flies highest |

## Fly a design

1. Press **Switch the vehicle on**. The stage loads an example vehicle with made-up masses.
2. Under :app-vehicle_engine:, set **Thrust** to **Design point held**. Thrust, flow, mixture ratio and exit area then come from the other stages. Tick **Size the tanks for this burn** as well, or the tanks keep the size in the vehicle table. **Start and shutdown** and **Throttled** follow the engine through a changing burn.
3. Change the airframe to yours.
4. Press **Fly**. The answer takes about 15 seconds.

The inputs of the vehicle are in the column on the right. After a flight the picture shows the centre of gravity at lift-off and the centre of pressure behind it. The flutter check reads **not checked** until you enter the **Fin shear modulus**.

## The vehicle

<figure markdown>
![The example vehicle with its nose, tanks, fins and centre of gravity](../img/diagrams/vehicle.svg){.diagram}
<figcaption>The example vehicle. Every position is measured from the tip of the nose.</figcaption>
</figure>

| Group | Inputs | Notes |
|---|---|---|
| Body | nose shape and length, radius, body length | One diameter in the table. A design file or a vehicle file can add body sections of another diameter |
| Fins | number, root and tip chord, span, sweep, thickness | One set in the table. A file can hold more |
| Dry masses | mass, centre of gravity and inertias of each | The example has one for structure, avionics and recovery, and one for the engine |
| Tanks | outlet position, length, radius, density | The propellant mass follows from flow and burn time. Check that it fits |
| Engine | thrust at sea level, flow, O/F, burn time, exit area | |
| Launch | elevation, rail length, wind | A steady wind from one direction |

## An airframe from OpenRocket or RASAero

**Open a vehicle file** reads the airframe from an `.ork` or `.CDX1` file. The motors in the file are not taken. [Vehicle files](../models/vehicle-import.md) lists what is read and what is left out.

## Stages, parachutes and limits

Lower stages, parachutes and your own limits can be added to the vehicle. Each limit gives a row that passes, fails or reads **NOT CHECKED** with the reason. No launch site's rule is built in. The [flight page](../models/flight.md#staging-and-recovery) describes the descent.

## The engine that flies highest

:app-apogee: searches the mixture ratio, chamber pressure and area ratio with the tanks and airframe held. Fill in **Tank wall stress over density** as well, the stress that you allow in the tank wall divided by the density of its metal. Without it a tank costs no mass at higher pressure, and the chamber pressure runs to the end of its range. See [how it is worked out](../models/flight.md#engine-for-the-highest-apogee).

## Results

<figure markdown>
![Flight results and the altitude, Mach number and dynamic pressure against time](../img/app/vehicle-flight.webp)
<figcaption>The flight from the rail to the ground, without a parachute. The kink is engine cut-off.</figcaption>
</figure>

| Result | What to look for |
|---|---|
| Apogee | highest point of the flight |
| Maximum dynamic pressure | sets the load on the airframe and fins |
| Speed leaving the rail | the fins need air speed to steer. Compare it with the wind |
| Static margin at lift-off | distance from the centre of gravity to the centre of pressure, in body diameters. It must be positive |

These flights show how much each input matters. The first row is the example vehicle with the demo engine, its design point held for 8 s. The tanks follow the burn time.

| Change | Apogee | Maximum Mach | Rail speed | Static margin |
|---|---:|---:|---:|---:|
| **None** | **6,481 m** | **1.36** | **26.8 m/s** | **5.8** |
| Burn time 6 s | 4,859 m | 1.13 | 27.8 m/s | 6.0 |
| Burn time 10 s | 8,378 m | 1.58 | 25.8 m/s | 5.7 |
| 5 kg lighter | 7,059 m | 1.54 | 28.8 m/s | 5.5 |
| 5 kg heavier | 5,959 m | 1.22 | 25.1 m/s | 6.1 |
| Body radius 100 mm in place of 76 mm | 5,182 m | 1.22 | 26.8 m/s | 2.9 |
| Fin span 100 mm in place of 150 mm | 6,873 m | 1.39 | 26.8 m/s | 2.9 |
| Rail 3 m in place of 6 m | 6,471 m | 1.36 | 18.9 m/s | 5.8 |
| Elevation 80° in place of 85° | 6,214 m | 1.36 | 26.8 m/s | 5.8 |
| Wind 6 m/s in place of 3 m/s | 6,413 m | 1.36 | 26.8 m/s | 5.8 |

## How far to trust the flight

- **Centre of pressure.** On a sounding rocket in a wind tunnel the model put it too far aft by up to 7.3 % of the body length below Mach 0.8. The real static margin is then smaller than the one shown.
- **Near Mach 1.** The fin and body equations do not hold between about Mach 0.8 and 1.2. The model joins the two sides with a straight line there and marks the result.
- **Not modelled.** Propellant moving in the tanks, drag at the base while the engine burns and roll. Parachutes open at once, and swinging is left out.
- **Thrust.** It is steady for the whole burn unless you give a [start, shutdown or throttle plan](../models/flight.md#engine-history). It is corrected for falling air pressure.

## When a flight fails

### The static margin is small or negative

Make the fins larger or move mass forward. The margin changes during the burn as the tanks empty, so look at the whole flight.

### The rocket leaves the rail too slowly

Lengthen the rail, lighten the vehicle, or raise the thrust. A slow rocket turns into the wind.

## From the command line

```bash
bsep flight configs/flight_example.yaml --engine configs/demo_3kN_40bar.yaml --burn 8 --size-tanks 0.05
```

## From Python

```python
from bsep_sim.engine import io
from bsep_sim.flight.config import FlightConfig, fly

cfg = io.load("configs/flight_example.yaml", FlightConfig)
trajectory, diagnostics, summary, flags = fly(cfg)
print(summary["apogee_m"])
```

The spread of results for uncertain inputs is in [`bsep_sim.flight.dispersion`](../models/flight.md#7-monte-carlo-dispersionpy). A check on fin flutter runs when `fins.shear_modulus_psi` is given.
