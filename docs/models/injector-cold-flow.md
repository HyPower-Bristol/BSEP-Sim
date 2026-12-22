# Cold-flow test against design CdA

**Code:** `bsep_sim/injector/cold_flow.py`. **Tests:** `tests/test_injector_cold_flow.py`.

**Status:** the reduction is checked by hand and against published water-flow data. Using a water CdA for the hot propellant is UNVALIDATED.

It turns the points of a cold-flow test into the measured CdA of each circuit and sets it beside the design. It runs as `bsep coldflow`, as the server task `cold_flow_reduction` and in the Cold-flow test card of the Injector page.

```
bsep coldflow configs/demo_3kN_40bar.yaml points.csv --fluid WATER --source "water flow 1" --write-config measured.yaml
```

<a id="the-table"></a>
## The table

A CSV with a header. Lines that start with `#` are comments. Empty rows and trailing commas from a spreadsheet are skipped. A reading outside the possible range, such as a gauge pressure below −1.02 bar or a negative tare, is refused with its line number.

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
| `kind` | `zero`: no flow. `line`: flow with the injector taken off. `test`: flow through the injector |
| `p_up_bar`, `p_down_bar` | pressure readings before and after the injector, gauge. Without the second one the outlet is the room |
| `mdot_kg_s` | flow meter reading, or instead: |
| `mass_kg`, `tare_kg`, `time_s` | weighed catch, the empty vessel and the time |
| `T_C` | fluid temperature, 20 °C when left out |
| `thrust_N` | thrust channel, optional |
| `u_mdot_kg_s`, `u_mass_kg`, `u_time_s`, `u_p_bar` | instrument uncertainties, optional |

## The reduction

- **Zero reading.** The mean of the `zero` rows of a circuit is taken off its pressure and thrust readings.
- **Line loss.** The `line` rows give K in Δp = K ṁ²/ρ by least squares. That loss is taken off each test point at its own flow. Without line rows the loss stays in the result, and a flag says so.
- **CdA** of one point is ṁ / √(2ρΔp). The value used is the least-squares line through the origin of ṁ against √(2ρΔp), which gives points at higher flow more weight.
- **Scatter** is the standard deviation of the points' CdA. It is no uncertainty of the result.
- **Instrument part.** With instrument uncertainties in the table each point shows √((u_ṁ/ṁ)² + (u_Δp/2Δp)²). A catch with a tare counts as two weighings, and two pressure sensors as two readings. Nothing is assumed when they are left out.
- **Leftover offset.** With three or more points over a range of pressures, a line of ṁ²/2ρ against Δp shows a pressure offset that the zero rows did not remove. Above 2 % of the lowest pressure drop a flag asks for a check.
- **Thrust reading.** The change of the thrust channel during cold flow shows loads from the feed lines. It is reported only and corrects nothing.

## Against the design

- Design CdA = design flow / √(2ρΔp) at the propellant's density and the feed block's pressure drop.
- The measured CdA gives the pressure drop at the design flow, and the change of O/F at the design pressure drops when both circuits were tested.
- The discharge coefficient is the measured CdA over the flow area of the sized or external injector: πR_n² of swirl nozzles, the hole, slot or annulus area otherwise.
- **Use in the design:** the button on the page and `--write-config` put the measured coefficients in `injector.external`, or in `orifice_injector.cd_ox` and `cd_fuel`. All later results then use them. The JSON file also has an `as_built` block for the hardware file.
- **When it is refused:** a measured CdA below 0.5 or above 2 times the design, a possible swap of the two circuits, a coefficient above 1, and any cold-flow coefficient for N2O. The largest held error of the swirl model is 27 % in the discharge coefficient, so a real test lies well inside a factor of 2. The usual slips lie outside it: pounds for kilograms give 2.2, psi for bar gives 3.8. To use the values all the same, give a reason in the card or with `--accept "reason"`. The reason is kept in the source text of the design.
- **Swapped circuits:** an error that both circuits share, such as a meter that reads 5 % low, cancels when the two ratios are divided. The result is 1 for the right labels and the square of the design ratio for swapped ones. Past the design ratio itself a swap is the closer explanation, and it is named. When the two design CdA values are the same within 2 % a swap cannot be seen, and the result reads NOT CHECKED.
- A coefficient measured earlier on the other circuit keeps its own source and fluid.
- N2O flashes in the hole. A cold-flow CdA in another fluid is shown, without a pressure drop for N2O.

## Checks

**Hand check.** Water at 998.2 kg/m³, 0.50 kg/s, sensor 4.23 bar, zero 0.12 bar, line loss 0.25 bar at the same flow: Δp = 3.86 bar and CdA = 0.50 / √(2 × 998.2 × 386 000) = 18.01 mm².

**Published data.** Kenny et al. 2008 (NTRS 20090001890, Fig. 17) measured the pressure drop of a swirl element at 0.09 kg/s of water for 15 back pressures and give the discharge coefficient. Reducing their pressure drops here gives their coefficients within 0.6 %. The water temperature is not stated, and 20 °C is assumed.

## Limits

- The effects of Reynolds number, back pressure and cavitation between cold flow and hot fire are not corrected. In Kenny's data the discharge coefficient rises by 4 % from 1 bar to 48 bar of back pressure.
- For round holes in water a flag shows when the cavitation number is below 2.6, where a square-edged hole can cavitate (Nurick 1976). Such a hole passes less in the test than at chamber pressure.
- AEL files are not read. Reduce them to points first.
