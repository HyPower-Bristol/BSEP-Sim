---
stage: make
facts:
  Predicts: Mass of the cooled shell, volume of the jacket, fuel held in it, and the time to fill and purge it
  features: [E17, C08, H16]
  Known error: Volumes agree with hand calculations within 0.1 %. No built part has been weighed against it
  Not covered: Rings, ports, fittings, injector body, bolts and seals, unless you add them
  Used in: "[Make stage](../guide/make.md#mass-and-volume), `bsep mass`"
  Code: "`bsep_sim/engine/mass.py`, tests in `tests/test_sim_extra.py`"
---
# Mass, volumes and purge

The software knows the shape of the liner, ribs, channels and closeout, so it can add up their volumes. The result is the mass of the cooled shell. A finished engine weighs more.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="model"></a>
## Equations

Each part is a ring around the axis. A layer from radius \(a\) to \(b\) has the volume

\[
V = \int \pi (b^2 - a^2) \, dx \tag{1}
\]

The channels hold

\[
V_{jacket} = \int n \, \frac{A_n}{\cos \beta} \, dx, \qquad A_n = w \cos \beta \; h - A_{fillet} \tag{2}
\]

The rib is what is left of the channel layer. Mass is volume times density.

<a id="mass-trapped"></a>
**Fuel held.** The jacket volume times the density of the fuel, once cold and standing at the inlet pressure, and once with the temperatures of the running engine.

<a id="mass-fill"></a>
**Fill time.** The jacket volume over the volume flow at the design point. A real fill is slower, because the lines before the jacket have to fill too.

<a id="mass-purge"></a>
**Purge time.** Nitrogen pushes the fuel out like a piston.

\[
t = \frac{N \, V_{jacket} \, \rho_{N_2}(p, T)}{\dot m_{N_2}} \tag{3}
\]

| Symbol | Meaning | Unit | Source of the value |
|---|---|---|---|
| \(a, b\) | inner and outer radius of a layer | m | contour, liner, channel height, closeout |
| \(n\) | number of channels at the station | none | design |
| \(w, h\) | channel width around the circumference, and height | m | design |
| \(\beta\) | helix angle | rad | design |
| \(A_{fillet}\) | area lost to rounded corners | m² | design |
| \(N\) | jacket volumes swept | none | input, 1 by default |
| \(\rho_{N_2}\) | density of nitrogen at the pressure in the jacket | kg/m³ | CoolProp [@bell2014pure] |
| \(\dot m_{N_2}\) | nitrogen flow | kg/s | input, no default |

## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| Only the span with a cooling circuit is counted | an uncooled part of the wall has no thickness in the design |
| No closeout thickness given | the closeout is left out, with a warning |
| The gas pushes all the liquid ahead of it | a real purge takes longer. Gas breaks through the first empty channel and a film stays on the walls |
| Density at room temperature | |

## Use in the software

```bash
bsep mass configs/demo_3kN_40bar.yaml --purge-mdot 0.002 --purge-p 5
bsep mass configs/demo_3kN_40bar.yaml --extra rings:20 --extra-kg "injector body:0.5" -o parts.csv
```

`--extra` takes a name and a volume in cm³, and `--extra-kg` a name and a mass. `--material rib=CuCrZr_wrought_SAA` changes the material of one part.

<a id="demo-engine-configsdemo_3kn_40baryaml-120-stations"></a>
### The demo engine

| | Volume | Mass |
|---|---:|---:|
| Liner | 36.7 cm³ | 0.300 kg |
| Ribs | 69.6 cm³ | 0.568 kg |
| Closeout, 1.5 mm | 76.3 cm³ | 0.623 kg |
| **Shell** | **182.5 cm³** | **1.491 kg** |

| Jacket | Value |
|---|---:|
| Volume | 23.2 mL |
| Cold fuel in it, at 293 K and 55 bar | 18.3 g |
| Fuel in it while running | 17.0 g |
| Time for the fuel to pass through | 0.028 s |
| Fill time at the design flow | 0.030 s |
| Purge time with 2 g/s of nitrogen at 5 bar | 0.067 s |

<a id="hand-calcs-bsep-mass-prints-them-mshand_checks"></a>
## Verification

`bsep mass` prints these beside its results.

| Check | By hand | Band | Hand over software |
|---|---|---:|---:|
| Liner volume | sum of truncated cones | 0.997 to 1.003 | 1.000 |
| Jacket volume | \(n \, w \, h\) summed over the contour points | 0.995 to 1.005 | 1.000 |
| Cold fuel | handbook density with a correction for pressure | 0.985 to 1.015 | 0.999 |
| Purge time | nitrogen as an ideal gas | 0.995 to 1.005 | 0.999 |

The first two use the same contour as the software, so they test only the sums. The areas of a straight tube agree with the exact formula.

## Validation

None. Weigh your part and compare.

## References

<!-- references -->
