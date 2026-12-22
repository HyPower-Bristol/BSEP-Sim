# Materials: library, comparison and other liners

**Code:** `bsep_sim/materials/library.py`, `registry.py`, `liner.py`, `bsep_sim/server/cae_studies.py` (`st_materials`). **Tests:** `tests/test_materials_library.py`, `tests/test_materials.py`. **Sources:** [liner alloy tables](../sources/materials-liners.md).

**Status:** the library shows held data and invents nothing. Results of a design with any liner except the validated heat-transfer cases are UNVALIDATED.

<a id="the-library"></a>
## The library

The Material stage lists every liner condition with its conductivity, yield, tensile strength and modulus at one temperature. Selecting a row shows a preview first: each property with its value, the temperatures it is held for, its source and whether it is borrowed from another condition. **Use this liner** then puts it into the design.

A value is shown only inside its held temperatures. A property held at one temperature only is shown with that temperature. "Not held" means no source was found.

```
bsep materials                                  list every liner and table
bsep materials GRCop84_wrought --T 700          preview at 700 K
```

**Heat flux × thickness at first yield** is a figure for comparing liners. A flat wall that cannot bend or expand, heated on one side, carries E α (q t / k) / (2 (1 − ν)) at its faces from the gradient alone. Setting that to the yield strength gives q t = 2 (1 − ν) k σ_y / (E α). It leaves out the pressure and the restraint by the cold closeout, which governs in a real jacket.

<a id="comparing"></a>
## Comparing

Up to six materials on one property. Two kinds of entry can be mixed: the liner conditions, and every table in `data/extracted/materials` as it was read from its source, such as cold-worked CuCrZr or a second print direction. Points are joined by straight lines and nothing is drawn beyond the first and last point.

```
bsep materials NARloyZ_wrought_STA OFHC_annealed cucrzr_wrought_coldworked44_ARIES --property yield
```

<a id="other-liners-in-a-design"></a>
## Other liners in a design

Runs one cooling march of the design for each liner, with the same channels and firing, and then the yield screen of [the structures page](structures-chamber.md) with that liner's own properties.

- **Wall temperature** is set against the limit of that liner. The limit of an IN718 design is the end of the IN718 data, so it is not used for another alloy. Before 2026-12-22 it was, and a copper wall could read as safe up to 1255 K.
- **Stress screen** gives the lowest yield factor and the highest shakedown ratio. It says NOT CHECKED with the reason when a property is missing.
- A liner that would stay below yield only on properties outside their data reads NOT CHECKED. One that yields says so and names them.
- "Beyond the held data of" a property means that the end value of a property was used above its last temperature. Strength and modulus fall with temperature, so such a result is too favourable.

```
bsep materials --design configs/demo_3kN_40bar.yaml
```

Demo engine, 40 bar, 0.8 mm liner, geometry unchanged:

| Liner | Hot wall, K | Limit, K | Yield factor | Shakedown ratio | Stress screen |
|---|---|---|---|---|---|
| `GRCop84_wrought` | 901 | 973 | 0.11 | 2.30 | yields, no shakedown |
| `Haynes282_wrought_twostepaged` | 1139 | 1255 | 0.22 | 1.20 | yields, no shakedown |
| `Haynes230_wrought_solutionannealed` | 1162 | 1273 | 0.09 | 2.57 | yields, no shakedown |
| `OFHC_annealed` | 900 | 755 | 0.03 | 11.90 | yields, no shakedown, beyond the held data of Young's modulus, thermal strain, tensile strength, yield strength |
| `NARloyZ_wrought_STA` | 900 | 807 | 0.16 | 2.59 | yields, no shakedown, beyond the held data of Young's modulus, thermal strain, tensile strength, yield strength |
| `GRCop42_wrought_extruded` | 901 | 973 | 0.13 | 2.24 | yields, no shakedown |
| `GRCop84_HIP_powder` | 902 | 973 | 0.12 | 2.62 | yields, no shakedown |
| `CuCrZr_wrought_SAA` | 900 | 673 | 0.13 | 2.39 | yields, no shakedown, beyond the held data of Young's modulus |
| `IN718` | 1153 | 1255 | 0.11 | 0.83 | yields, shakes down |
| `IN718_wrought_Haynes` | 1164 | 1255 | 0.10 | 0.84 | yields, shakes down |

No liner stays below first yield at the hot face in this geometry, because the closeout holds back the expansion of the liner. The copper alloys cut the wall temperature by about 260 K and still yield. IN718 is the only one that shakes down to elastic cycles here. The channels were sized for IN718, so this is no comparison of the best engine with each alloy.

## Hand check

GRCop-84 at 700 K: k 304.3 W/(m K), σ_y 126.7 MPa, E 74.72 GPa, ν 0.402, local expansion coefficient 19.0e-6 /K. q t = 2 × 0.598 × 304.3 × 126.7e6 / (74.72e9 × 19.0e-6) = 32.5 kW/m, as in the code. At a flux of 30 MW/m² that is a wall of 1.1 mm.

## Limits

- Typical values from publications. None is a design allowable with a stated probability.
- Printed liners are represented by wrought or HIPed powder data where no printed data are held, and the preview says so.
- AlSi10Mg has no Poisson's ratio or specific heat from a source that could be reached, so its stress screen stays NOT CHECKED.
