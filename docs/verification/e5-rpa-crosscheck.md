# E5 performance and gas-side heat flux: RPA cross-check

The first run and its table below date from 2026-12-12 and were computed at the geometry of that day: contraction 6.17 (L* 0.80 m) and the first bell (area ratio 9.07). That geometry is now `configs/e5_60bar_2kN_lstar08.yaml`. The final design has contraction 5, L* 1.2 m and area ratio 7.5 (`configs/e5_60bar_2kN_design.yaml`). The table cannot be recomputed here because RPA runs on the Windows host and its files stay there. The current-design numbers are in the section "Current bell, 2026-12-17" below.

RPA 2.3.2 Standard was run blind on the Windows host, through the `rpas.exe` scripting utility (first run, 2026-12-12):
- LOx O2(L) at 90 K;
- liquid IPA defined as a user species, Hf(298.15 K) = −318.10 kJ/mol (RPA's gas Hf minus ΔHvap 45.4 kJ/mol);
- shifting equilibrium, finite-area combustor Ac/At 6.17 (the 2026-12-12 chamber; the final design is 5);
- E5 contour of 2026-12-12 (R_u 1.0 r_t, R1 4.0 r_t, R2 0.382 r_t, 30°, parabolic bell θN 25.15°, θE 10.29°, 0.85 length: the first bell, area ratio 9.07).

BSEP-Sim side: the E5 config of 2026-12-12, then named `configs/e5_60bar_2kN.yaml` (CEA through RocketCEA, Chao-Rossini 1965 dfH). The full table is `data/verification/e5_rpa_crosscheck.csv`.

| Quantity | RPA | BSEP-Sim | Difference |
|---|---|---|---|
| T_c | 3137.3 K | 3138.0 K | −0.02 % |
| γ (chamber) | 1.16940 | 1.16936 | 0.004 % |
| c* (ideal) | 1724.5 m/s | 1724.8 m/s | −0.01 % |
| Isp vacuum (ideal) | 303.47 s | 303.52 s | −0.02 % |
| Isp sea level (ideal) | 276.40 s | 276.58 s | −0.07 % |
| h_g at the throat, T_wg 1100 K (Bartz) | 26 198 W/m² K | 22 912 W/m² K | +14 % |
| q at the throat, T_wg 1100 K (Bartz) | 52.2 MW/m² | 38.3 MW/m² | +36 % |
| q at the throat, RPA Ievlev method | 36.1 MW/m² | 38.3 MW/m² (Bartz) | −6 % |

**Thermochemistry and ideal performance agree to within 0.07 %.**

**Gas-side heat flux differs, and the cause is identified.** Both use Bartz with C = 0.026. RPA drives with the adiabatic wall temperature at the ideal T_c (Taw 3094 K at the throat). BSEP-Sim drives with T_c η_c*² = 2773 K, which accounts for +19 %. RPA's property reference raises h by a further 10-15 %. RPA's own second method (Ievlev) lands within 6 % of BSEP-Sim.

These are model choices and no code errors, so nothing in BSEP-Sim changes. The measured-data residual applies to them all: BSEP-Sim's Bartz already over-predicts R2S 2026 coolant pickup by 1.3-3.1×, so RPA-Bartz would over-predict by more (see blind regen runs vs R2S 2026 fires).

The throat diameter differs by 1.6 % (16.70 vs 16.43 mm) only because each code sized the throat for 2 kN with its own delivered efficiency: RPA 0.959 overall, BSEP-Sim η_c* 0.94.

## Current bell, 2026-12-17

Run again for the final design's bell (area ratio 7.5, contraction 5; design file `configs/e5_60bar_2kN_design.yaml`) by the Windows host, same liquid IPA species. Reported by message; RPA files stay on the Windows machine. No gas-side heat flux figures for this design are held on this page.

| Isp, s | RPA | BSEP-Sim |
|---|---|---|
| Ideal, sea level, shifting | 276.67 | 276.9 |
| Ideal, sea level, frozen from the throat | 275.08 | 274.3 |
| Ideal, sea level, frozen from the chamber | 274.30 | 272.0 |
| Ideal, vacuum, shifting | 299.12 | 299.3 |
| Delivered, sea level, RPA default efficiencies (reaction 0.983, nozzle 0.977) | 265.51 | 266.4 at the same 0.983 |
| Delivered, sea level, our assumed 94 % c* efficiency | not run | 254.9 |

The frozen figures differ by up to 2.3 s; not traced. RPA's efficiencies did not respond to bell angle, thrust or size in these runs, so its delivered figure is generic. RPA's only built-in 2-propanol is the gas: it gives 282.1 s ideal, about 2 % high for a liquid fuel.

Sources for this section: the table of [main design decisions](../e5/decisions.md#rpa-and-our-model-agree) (2026-12-17). The same page reports that Ethan's 269 s from RPA was an ethanol result: RPA gives 270.0 to 270.3 s for liquid ethanol at 60 bar and O/F 1.5 with its default losses, and the last 1 s is not traced.
