---
stage: nozzle
facts:
  Predicts: Force, pressure and heating of the exhaust on a deflector or the ground, and the plume radiation on a surface nearby
  features: [D07]
  Known error: Shock on a published deflector within 2 %. The axis velocity is at or above every reading of two large engines. The speed in the core **failed** its check on the demo engine in OpenFOAM, with 0.78 to 1.11 times the exit speed against limits of 0.80 and 1.05
  Not covered: UNVALIDATED for a small engine. No soot, no base heating by turned-back gas, no water cooling
  Used in: "[Nozzle stage](../guide/nozzle.md), Exhaust on the stand. `bsep exhaust`"
  Code: "`bsep_sim/nozzle/exhaust.py`, tests in `tests/test_nozzle_exhaust.py`"
---
# Exhaust on the stand

This page gives the loads that one engine puts on its test stand. The exhaust pushes on a deflector and heats it, and the plume radiates to the surfaces beside it.

## Use

```bash
bsep exhaust configs/demo_3kN_40bar.yaml --distance 0.5 --angle 30 --target 0.5 --plate 25,45,7850,490,1600
```

`--angle` is between the jet and the plate, 90 for flat on. `--plate` is optional: thickness in mm, conductivity, density, specific heat and the highest temperature allowed on the hot face. These are the user's, none is assumed. In the app, use **Exhaust on the stand** on the Nozzle page.

| Demo engine, 0.5 m, 30° | |
|---|---|
| force along the jet, across it | 750 N, 1299 N |
| pressure on the plate | 4.8 bar |
| film coefficient | 5.8 to 10.6 kW/(m² K) |
| time for 25 mm steel to reach 1600 K | 4.8 to 15 s |
| radiation at 0.5 m beside the plume | 0.3 to 3.0 kW/m² |

This plate stands 8.1 exit diameters behind the nozzle. The speed of the exhaust was checked up to 6.7 exit diameters and [failed there](#small-engine), so the pressure and the heat of this example are **NOT CHECKED**.

## Method

### Force

The jet carries the momentum of the thrust F at any distance. A plate at angle δ takes F sin²δ along the jet and F sin δ cos δ across it. A curve behind the plate that turns the gas to 90° brings these to F and F cos δ. A wedge splits the jet and the forces across it cancel ([@evans1963deflector], Eq. 10 to 14).

### Jet

The report plots the velocity contours of two LOx/RP-1 engines. They kept their exit velocity on the axis for 12.5 and 14.6 exit diameters, where Eq. 1 gives 9.4. The longer is used here. Past it the velocity is the highest of three: the straight line between the contour tips of each engine, and 6.17 D / x (Eq. 2).

### Separated nozzle

The loads need a nozzle that flows full. When the nozzle is separated the calculation stops and says NOT CHECKED.

### Pressure

The exit flow passes an oblique shock that turns it along the plate. If the plate is too steep for that, the shock stands off and the pressure is the stagnation pressure behind a normal shock. Past the core the pressure above ambient falls with velocity squared. Later shocks along the plate can locally be stronger than the first.

### Heat

The film coefficient behind the shock is that of a turbulent layer on a flat plate, Nu = 0.0296 Re^0.8 Pr^⅓ (Eq. 3). The report places its peak where the layer turns turbulent, at a Reynolds number of 10⁵ to 2 x 10⁶. Those two give the range. **With the shock standing off, the heat is reported as NOT CHECKED**, since the relation has no stagnation point.

### Plate

The time to the highest temperature is the exact solution for a plate insulated behind it, with constant properties.

### Radiation

The plume is a cylinder of the exit radius, as long as the core. Water vapour has the emissivity of [@ludwig1973handbook], Fig. 6-33, at 1 atm. Carbon dioxide has the relation of the [gas radiation](heat-radiation.md) model. The low value takes the gas at its exit temperature. The high value takes it at the chamber temperature, which stands in for burning with the outside air.

## Checks

### The Saturn C-1 deflector

The report is [@evans1963deflector] ( Mach 3.12, γ 1.2, 30°, 9.3 psia, 3260 °R):

| Behind the shock | Published | Here |
|---|---|---|
| Mach number | 1.87 | 1.875 |
| static pressure | 50.5 psia | 49.6 psia |
| static temperature | 4750 °R | 4760 °R |
| time for 1 in of steel to reach 90 % of melting, at the published film coefficient | 4.3 s | 3.2 to 3.5 s |

The report does not print its steel properties. With room-temperature values the time here is about a quarter shorter, on the safe side.

### Measured exhaust velocity

Two LOx/RP-1 engines at sea level (Figs 1 and 2, `bsep_sim/tables/nozzle/19630004149_Fig1-2_exhaust_axis_velocity.csv`), as a share of exit velocity. The first two rows are read between the contour tips on logarithmic scales, the rest at the tips:

| Exit diameters | Engine | Measured | Here |
|---|---|---|---|
| 14.7 | 150 000 lbf | 0.97 | 0.99 |
| 16.0 | 150 000 lbf | 0.63 | 0.80 |
| 19.0 | 80 000 lbf | 0.24 | 0.32 |
| 20.0 | 150 000 lbf | 0.21 | 0.31 |
| 26.6 | 80 000 lbf | 0.11 | 0.23 |
| 38.3 | 80 000 lbf | 0.04 | 0.16 |

The value used is at or above every tip and every reading between them. Far from the nozzle it is several times higher, because a hot jet slows sooner than the cold jets behind Eq. 2. Both engines are far larger than the ones here and burn another fuel, so another exhaust can lie higher. **UNVALIDATED.**

<a id="small-engine"></a>

### Exhaust of the demo engine in OpenFOAM

This section was written on 2026-12-22, before any speed was read from the runs. The two engines above have several hundred times the thrust of the demo engine, and no measured exhaust of a small one is held. The runs `demo_plume_medium` and `demo_bell_medium` of [Chosen bell in OpenFOAM](../verification/bell-cfd.md) were taken to reach 10 exit diameters behind the exit, which lies inside the core that this page takes. Their line on the axis ends at 6.7, which was seen when the speeds were read. The range and the limits below are those of the plan.

The quantity is the speed on the axis over the speed at the exit of one-dimensional flow, both with the gas of the run, at the last time of the run. The gas around the plume is exhaust gas in the runs, where a real one mixes with air.

| Check, from 1 to 10 exit diameters | Limit |
|---|---|
| Speed on the axis in OpenFOAM, where this page takes 1.00 | at most 1.05 |
| Lowest speed on the axis, away from the subsonic pocket behind a normal shock | at least 0.80 |

The first limit says whether the page is on the safe side. The second says whether a core exists at all.

**Failed**, results of 2026-12-23 on the medium mesh. Three of four values are outside their limits. The runs end at 6.7 exit diameters, so 6.7 to 10 is **NOT CHECKED**.

| Speed on the axis over exit speed, 1 to 6.7 diameters | Limit | Starting nozzle | Longer bell |
|---|---|---|---|
| Highest | at most 1.05 | 1.08 at 1.73 **FAIL** | 1.11 at 1.78 **FAIL** |
| Lowest | at least 0.80 | 0.78 at 1.85 **FAIL** | 0.84 at 1.89 pass |
| Middle value | none | 1.01 | 1.01 |
| Pressure on the axis, bar abs | none | 0.36 to 4.3 | 0.31 to 3.1 |

The core exists. Its speed is not constant, because each shock cell speeds the gas up and then slows it down. Just before the shock the gas is up to 11 % faster than at the exit, at about a third of the ambient pressure. Behind it the flow is 16 to 22 % slower and still supersonic. The page takes the exit speed throughout, so close to a shock the speed of a small engine can be 11 % higher than the page says.

Nearer to the exit it can be higher still. The checked range starts at 1 exit diameter. Before that, the speed on the axis of the starting nozzle reaches 1.14 times the exit speed at 0.45 exit diameters, which is 14 % more than the page takes. The longer bell stays within 2 % there. A plate that close to the exit is **NOT CHECKED**.

The pressure and the heat on a plate near a shock are affected as well, because the pressure in the jet itself runs from a third of the ambient pressure to four times it. The place of the shocks is itself uncertain, see [Nozzle and plume CFD](../verification/plume-cfd.md). The force on the deflector follows from the momentum of the whole jet and does not depend on this. `bsep exhaust` and the card in the app show that the check failed. The speeds are in `data/verification/exhaust/`.

### By hand

- 1000 N at 30°: 1000 x 0.25 = 250 N along and 1000 x 0.5 x 0.866 = 433 N across.
- Exit flow of the demo engine: ρ V² A = 0.1928 x 2291.9² x 0.002995 = 3033 N, less 33 N for the exit pressure below ambient, is 3000 N, the thrust.
- A surface facing an endless cylinder of radius 1 m at 5 m sees 1/5 of its view filled. The code gives 0.200. Both views also agree within 2 % with 400 000 counted rays.
- Oblique shock at Mach 3 and 20°: p₂/p₁ 3.771 and Mach 1.994, as in NACA Report 1135.

## Limits

- Soot is not in it. A kerosene exhaust radiates far more than its gas. The result says so when the fuel is RP-1.
- There is no convective base heating. One engine at sea level draws cold air past its base. Several engines, or altitude, can turn hot gas back onto it, and that is not covered.
- Water cooling, ablation, concrete spalling, noise and gas reflected back to the engine are not covered.
- Emissivity is for a dilute gas at 1 atm. A higher water content raises it by up to about 15 %.

## References

<!-- references -->
