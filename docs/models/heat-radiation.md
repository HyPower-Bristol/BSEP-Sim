# Gas radiation to the wall (H2O and CO2)

!!! warning "E5 example from the first design"
    The E5 result below was run on `configs/e5_60bar_2kN.yaml`, the first 60 bar design (bell area ratio 9.07, 9 channels at 65 degrees and not split, no measured heat-load table, no silica layer). The current design switches radiation on in its gas-side block (`gas_side.radiation: true`). Current numbers are on [main design decisions](../e5/decisions.md).

**Code:** `bsep_sim/heat/radiation.py`; switched on with `gas_side: {radiation: true}` in the config. **Tests:** `tests/test_heat_radiation.py`. **Source note:** [sources/hotgas/gas-radiation-kirchberger](../sources/hotgas/gas-radiation-kirchberger.md).

**Status: off by default. Code VERIFIED against a hand calculation. UNVALIDATED: the source is secondary (the primary was not retrievable) and has no stated accuracy. Treat the result as an estimate of the size of the effect, not a design number.**

## What it does

Adds a radiative heat flux from the hot H2O and CO2 to the wall, on top of the Bartz convective flux, at every station:

q_rad = [5.74 (p_H2O r)^0.3 + 4 (p_CO2 r)^0.3] (T_g/100)^3.5  W/m2, with p in bar, r the local wall radius in m, T_g in K.

p is the mole fraction (CEA chamber composition, frozen) times the local static pressure; T_g is the local static temperature (1-D isentropic flow at the chamber gamma, from T0 = Tc eta_c*^2). The flux is added to the gas side before the wall balance, so the wall temperature, coolant heating and the structures screen all see it.

## Source and validity

Kirchberger et al., AIAA 2008-1260 (paywalled), as printed in Koehler (TU Delft 2020) Eq 2.6-2.7 and again in two later theses. Basis: 20 to 37 mm diameter chambers, kerosene/GOX, 30 and 60 bar. E5 is 37 mm bore and 60 bar, so it sits on the edge of the basis. The water relation is stated valid to p L = 600 bar cm; E5 is about 44 bar cm. No range for CO2.

## Hand calculation (E5 injector end, M about 0)

p_H2O = 0.395 x 60 = 23.7 bar, r = 18.4 mm, T = 2773 K. (23.7 x 0.0184)^0.3 = 0.780, (27.73)^3.5 = 1.12e5, so q_H2O = 5.74 x 0.780 x 1.12e5 = 0.50 MW/m2. p_CO2 = 6.24 bar: (0.115)^0.3 = 0.522, q_CO2 = 4 x 0.522 x 1.12e5 = 0.23 MW/m2. Total 0.735 MW/m2. The code gives 0.731 MW/m2 at the actual injector-end Mach number (0.15). `test_hand_calculation_e5_barrel` checks this.

## E5 result (configs/e5_60bar_2kN.yaml, radiation off then on)

| | off | on |
|---|---|---|
| barrel hot-wall flux, x = -120 mm | 8.79 MW/m2 | 9.31 MW/m2 (+5.8 %, radiation 0.73 MW/m2) |
| throat flux | 22.27 MW/m2 | 22.43 MW/m2 (+0.7 %, radiation 0.37 MW/m2) |
| barrel T_wg | 1163 K | 1194 K (+32 K) |
| peak T_wg (throat) | 1680 K | 1689 K (+9 K) |
| peak T_wc | 1042 K | 1046 K |
| coolant outlet T | 539.6 K | 546.3 K (+6.7 K) |

Radiation matters in the barrel, not at the throat. The 5.8 % barrel share is at the top of the 3-8 % the source quotes for its own engines.

## Not validated, not modelled

- The unit of r is not printed in any copy. Metres is assumed because it reproduces the quoted 3-8 % share; centimetres would give about four times more.
- No wall-temperature term (the relation is a gross emission), no T^4 form.
- Convergent, throat and divergent sections are extrapolation: the source gives the relation for chambers.
- No soot or luminous particles; the source says these can match the gas radiation in fuel-rich hydrocarbon engines. E5 runs at O/F 1.5 (fuel-rich).
- Composition frozen at the chamber; no dissociation shift along the nozzle.
- With a film or deposit block the radiation is added after them (it is not blocked by a deposit or reduced by the film).
