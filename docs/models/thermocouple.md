---
stage: cooling
facts:
  Predicts: What a thermocouple in the wall reads, and the hot-wall temperature that belongs to a reading
  features: [H15]
  Known error: Not known. No wall thermocouple of a fired engine has been compared
  Not covered: UNVALIDATED. The hole, the contact of the junction and heat along the sheath are left out
  Used in: "`bsep tc`, Thermocouples on the [Cooling stage](../guide/cooling.md)"
  Code: "`bsep_sim/heat/thermocouple.py`, tests in `tests/test_sim_extra.py`"
---
# Wall thermocouples

A sensor on the hot face would change the wall it is meant to measure, so the hot-wall temperature has to be worked out from a reading deeper in the wall. This tool gives the reading to expect at a depth, and turns a reading back into a hot-wall temperature.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

<a id="forward-what-a-tc-reads"></a>
## Reading at a depth

```bash
bsep tc configs/demo_3kN_40bar.yaml --x 0 --depth 0 0.2 0.5 0.8 1.5 2.5
```

`--x` is the distance from the throat in mm and `--depth` the distance from the hot face. `--angle 0` puts the sensor under a channel. Without it the sensor is under a rib. A point inside a channel is refused.

<a id="tc-model"></a>
Two models are available. The 2-D one solves the conduction in the [ring section](heat-wall-section.md) of the wall with its channel, rib and closeout. The 1-D one follows the cooling march, with the rib as a fin.

| Depth at the throat of the demo engine | Part | 2-D | 1-D |
|---:|---|---:|---:|
| 0 | hot face | 1,190 K | 1,163 K |
| 0.2 mm | liner | 1,113 K | 1,081 K |
| 0.5 mm | liner | 998 K | 952 K |
| 0.8 mm | back of the liner | 886 K | 812 K |
| 1.5 mm | rib | 673 K | 592 K |
| 2.5 mm | closeout | 532 K | 531 K |

In the liner the temperature falls by 38 K for each 0.1 mm. An error of 0.1 mm in the depth of the hole therefore matters more than the error of the sensor.

<a id="inverse"></a>
<figure markdown>
![Predicted readings at three depths in the liner](../img/app/cooling-tc.webp)
<figcaption>The card on the Thermocouples branch of the Cooling stage. Each reading is given for every heat-load basis.</figcaption>
</figure>

## Hot wall from readings

**Two sensors in the liner** at different depths give the heat flux without any model of the gas.

\[
\int_{T_2}^{T_1} k \, dT = q \, r_0 \ln \frac{r_0 + d_2}{r_0 + d_1} \tag{1}
\]

The same integral from the first sensor to the hot face gives \(T_{wg}\).

```bash
bsep tc configs/demo_3kN_40bar.yaml --x 0 --depth 0.8 --pair 0.16 1080 0.64 940
```

These two readings give a hot wall of 1,125 K and a heat flux of 6.9 MW/m².

**One sensor** needs the gas-side model. The software changes the heat from the gas until the prediction matches the reading. With 850 K at 0.8 mm the hot wall is 1,140 K and the heat from the gas is 0.89 of the prediction.

```bash
bsep tc configs/demo_3kN_40bar.yaml --x 0 --depth 0.8 --reading 850
```

<a id="several-stations-and-heat-load-bands"></a>
## Tell two heat loads apart

The Thermocouples card can show the reading for several assumptions about the heat load, such as with and without silica. Two assumptions can be told apart when their readings differ by more than the tolerance of both. The tolerance is the class 2 limit for a type K sensor, the larger of 2.5 K and 0.75 % of the reading in °C, unless you enter your own. Enter a tolerance for the depth as well, or it is left out.

The methods above hold for a steady wall. For a heat flux through a whole burn see [heat flux from wall thermocouples](inverse-heat-flux.md).

<a id="junction-lag"></a>
## Delay of the sensor

A sensor follows the metal with a time constant \(\tau\).

\[
\frac{dT_j}{dt} = \frac{T_{metal} - T_j}{\tau} \tag{2}
\]

Give \(\tau\) with `--tau` to see the reading during a [start](transient-regen.md). There is no default.

| Symbol | Meaning | Unit |
|---|---|---|
| \(T_1, T_2, d_1, d_2\) | the two readings and their depths | K, m |
| \(r_0, q, k\) | radius of the hot face, heat flux, conductivity of the liner | m, W/m², W/(m K) |
| \(T_j, T_{metal}\) | temperature of the junction and of the metal round it | K |

<a id="hand-calc"></a>
## Verification

| Check | Result |
|---|---|
| Eq. (1) on readings from the 1-D model | exact |
| Eq. (1) on readings from the 2-D model, at a rib centre | hot wall 4 K low, heat flux 7 % low, because heat leaves sideways |
| The same under a channel | hot wall 2 K high, heat flux 3 % high |
| Flat slab by hand at 0.5 mm | within 2 % |
| Step and ramp of Eq. (2) | exact |

The conductivity comes from the [liner material table](../sources/materials-liners.md). The gas side follows [@bartz1957simple].

## Validation

None. A pair of sensors at the throat would be the first measurement of a hot wall that this software can be compared with.

## References

<!-- references -->
