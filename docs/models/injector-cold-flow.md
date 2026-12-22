---
stage: test
facts:
  Gives: Measured CdA of each circuit from a water test, beside the design
  features: [I06]
  Known error: Within 0.6 % of the discharge coefficients of a published water test
  Not covered: UNVALIDATED for carrying a water value over to the hot propellant
  Command line: "`bsep coldflow`"
  Code: "`bsep_sim/injector/cold_flow.py`, tests in `tests/test_injector_cold_flow.py`"
moved:
  how-it-is-worked-out: [the-reduction]
  compare-with-the-design: [against-the-design]
  verification: [checks]
---
# Reduce a cold-flow test

Before the first fire you flow water through the injector and measure flow and pressure. This tool takes off the zero reading and the loss in the line, and gives the CdA of each circuit beside the design. Use it on the Cold-flow test card of the [Injector stage](../guide/injector.md) or from the command line.

## Run it

1. Read the sensors with no flow. These are the `zero` rows.
2. Flow water with the injector taken off. These are the `line` rows.
3. Flow each circuit at several pressures. These are the `test` rows.
4. Put the readings in a table and run

    ```bash
    bsep coldflow configs/demo_3kN_40bar.yaml points.csv --fluid WATER --source "water flow 1"
    ```

<a id="the-table"></a>
## The table

```
circuit,kind,p_up_bar,mdot_kg_s,T_C
fuel,zero,0.12,,20
fuel,line,0.37,0.50,20
fuel,test,4.23,0.50,20
fuel,test,8.20,0.70,20
fuel,test,12.55,0.87,20
```

| Column | Meaning |
|---|---|
| `circuit` | `ox` or `fuel` |
| `kind` | `zero`, `line` or `test` |
| `p_up_bar`, `p_down_bar` | gauge pressure before and after the injector. Without the second the water runs into the open |
| `mdot_kg_s` | flow, or the next three in its place |
| `mass_kg`, `tare_kg`, `time_s` | weight of the full and the empty vessel, and the time |
| `T_C` | temperature, 20 °C if left out |
| `thrust_N` | reading of the thrust sensor, if you want to see the load from the pipes |
| `u_mdot_kg_s`, `u_mass_kg`, `u_time_s`, `u_p_bar` | uncertainty of each instrument, if you know it |

A line that starts with `#` is a note. A reading that is impossible is refused with its line number.

## How it is worked out

The line loss is \(K \dot m^2 / \rho\), with \(K\) fitted to the `line` rows. The CdA is the slope of the best line through zero.

\[
\dot m = C_d A \sqrt{2 \rho \, \Delta p} \tag{1}
\]

| Result | Meaning |
|---|---|
| CdA | slope of Eq. (1) in m², where \(\dot m\) is the flow in kg/s, \(\rho\) the density in kg/m³ and \(\Delta p\) the pressure drop in Pa |
| Scatter | standard deviation of the points. It is no uncertainty of the result |
| Instrument part | \(\sqrt{(u_{\dot m} / \dot m)^2 + (u_{\Delta p} / 2 \Delta p)^2}\), if you gave the uncertainties |
| Leftover offset | a note appears if the points do not pass through zero pressure at zero flow |

The table above gives

| Flow | Pressure at the sensor | Line loss | Pressure drop | CdA |
|---:|---:|---:|---:|---:|
| 0.50 kg/s | 4.11 bar | 0.25 bar | 3.86 bar | 18.01 mm² |
| 0.70 kg/s | 8.08 bar | 0.49 bar | 7.59 bar | 17.98 mm² |
| 0.87 kg/s | 12.43 bar | 0.76 bar | 11.67 bar | 18.02 mm² |

The result is 18.01 mm² against 18.34 mm² in the design, so this injector needs 8.3 bar in place of 8.0 bar.

## Compare with the design

You get the pressure drop at the design flow, and the change of O/F if both circuits were tested. **Use in the design**, or `--write-config`, puts the measured coefficients into the design, and every later result uses them.

A result is refused in these cases, because each one usually means a slip.

- The CdA is below half or above twice the design. Pounds for kilograms gives 2.2, and psi for bar gives 3.8.
- The two circuits may be swapped. An error that both share, such as a meter that reads 5 % low, cancels when one ratio is divided by the other. The quotient is 1 for the right labels and the square of the design ratio for swapped ones, and past the design ratio itself a swap is the closer explanation. Two rightly labelled circuits can differ by 8 % as well, the most found in the two scored hot fires of `data/validation/injector_swirl_e4_cda.csv`. A swap that would show no more than this is not refused, and the result reads **NOT CHECKED**. A refusal can be wrong. On the demo engine the designs are 9 % apart, and right labels with readings of 1.10 and 1.00 times the design are refused.
- The discharge coefficient is above 1.
- The propellant is nitrous oxide, which boils in the hole.

If you are sure, give the reason with `--accept "reason"`. It is kept in the design.

## Verification

**By hand.** Water at 998.2 kg/m³ and 0.50 kg/s. The pressure drop is \(4.23 - 0.12 - 0.25 = 3.86\) bar and the CdA is \(0.50 / \sqrt{2 \times 998.2 \times 386{,}000} = 18.01\) mm².

**Published data.** [@kenny2008effect] measured a swirl element on water at 15 back pressures. Reducing their pressure drops gives their discharge coefficients within 0.6 %. The temperature of the water is not stated, and 20 °C was assumed.

## Limits

- Nothing is corrected for viscosity, back pressure or cavitation between the water test and the fire. In the published test the discharge coefficient rose by 4 % from 1 to 48 bar of back pressure.
- A square-edged hole in water can cavitate and then passes less than in the chamber. A note appears when that is possible.
- Files of the AEL test stand are not read. Take the points from them first.

## References

<!-- references -->
