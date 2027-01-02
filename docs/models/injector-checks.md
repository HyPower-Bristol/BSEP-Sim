---
stage: injector
facts:
  Compares: Four injector results with a script that has its own equations, and the reported efficiencies with their tables
  features: [I01, I02, I04, I11, I12]
  Result: Sizes and pressures agree to the printed digits. The effect of cold fuel agrees within 0.005 points
  Code: "`tools/injector_checks_handcalc.py`, tests in `tests/test_injector_checks.py`"
moved:
  cold-fuel: [reported-c-efficiency]
---
# Injector results by hand

The script works out swirl elements, the chug screen and the feed pressures a second time. It uses nothing from the software. The chug screen follows [@szuch1965analysis]. Both take the same demo engine, the same ideal c\* and the same densities.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

```bash
python tools/injector_checks_handcalc.py
```

<a id="element-count-scan"></a>
## Number of elements

With 3, 6 and 12 elements, at two pressure drops, the nozzle and inlet radii of both swirlers agree to every printed digit. The flow through each finished size is the design flow within 0.001 %.

The same scan with drilled holes (unlike doublet, unlike triplet, showerhead) and with a shear coaxial element agrees to six digits. There the hand value is \(\dot m = C_d A \sqrt{2 \rho \Delta p}\) for each hole, and the annulus lies round the wall of the post.

<a id="changing-the-injector-pressure-drop"></a>
## Pressure drop

| Pressure drop over \(p_c\), LOx and fuel | Quantity | By hand | Software |
|---|---|---:|---:|
| 0.20 and 0.20 | Chug gain sum | 2.500 | 2.500 |
| 0.20 and 0.20 | Spare fuel pressure | 15.13 bar | 15.13 bar |
| 0.30 and 0.25 | Discharge coefficient, fuel | 0.0862 | 0.0862 |
| 0.30 and 0.25 | Chug gain sum | 1.697 | 1.697 |
| 0.30 and 0.25 | Spare fuel pressure | 13.13 bar | 13.13 bar |
| 0.30 and 0.25 | Spare LOx pressure | 20.00 bar | 20.00 bar |

The jacket pressure drop is taken from the software in both.

## Reported efficiencies

The [c\* page](injector-cstar-link.md) sets your c\* efficiency against the range that published tests report for the same kind of element. Seven of those ranges come from printed tables. A test works out the lowest and highest value again from the rows read from [@hulka2010performance] and from two other reports, and all seven agree. The five ranges taken from running text or an abstract have no rows to compare with.

## Cold fuel

The finished engine without its jacket, at 60 bar of fuel and 50 bar of LOx. The hand value uses the densities of IPA measured by [@kerscher2024viscosity] at 1 bar, raised to the pressure of the injector with the measurements of [@moreau2021viscosities]. Fuel at 5 °C raises the fuel flow by 0.742 % and lowers O/F by 0.542 % by hand. A test compares the software with that wherever its properties of IPA reach 5 °C.

| Fuel at 10 °C in place of 20 °C | By hand | Software |
|---|---:|---:|
| Fuel flow | +0.499 % | +0.494 % |
| O/F | −0.365 % | −0.360 % |

With the jacket the software gives +0.64 % and −0.60 %, because the injector then gets heated fuel. The hand value does not cover that.

!!! note "Fuel below 7 °C"
    Below 280 K the properties of IPA come from [handbook equations](props-ipa.md#cold-fuel), and the result says so. Fuel below 255 K stops with an error.

## References

<!-- references -->
