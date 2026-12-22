---
stage: cooling
---
# Gas radiation to the wall (H2O and CO2)

**Code:** `bsep_sim/heat/radiation.py`; switched on with `gas_side: {radiation: true}` in the config. **Tests:** `tests/test_heat_radiation.py`. **Source note:** [sources/hotgas/gas-radiation-kirchberger](../sources/hotgas/gas-radiation-kirchberger.md).

**Status: off by default. Code VERIFIED against a hand calculation. UNVALIDATED: the source is secondary (the primary was not retrievable) and has no stated accuracy. Treat the result as an estimate of the size of the effect, not a design number.**

## What it does

Adds a radiative heat flux from the hot H2O and CO2 to the wall, on top of the Bartz convective flux, at every station:

q_rad = [5.74 (p_H2O r)^0.3 + 4 (p_CO2 r)^0.3] (T_g/100)^3.5  W/m2, with p in bar, r the local wall radius in m, T_g in K.

p is the mole fraction (CEA chamber composition, frozen) times the local static pressure; T_g is the local static temperature (1-D isentropic flow at the chamber gamma, from T0 = Tc eta_c*^2). The flux is added to the gas side before the wall balance, so the wall temperature, coolant heating and the structures screen all see it.

## Source and validity

Kirchberger et al., AIAA 2008-1260 (paywalled), as printed in Koehler (TU Delft 2020) Eq 2.6-2.7 and again in two later theses. Basis: 20 to 37 mm diameter chambers, kerosene/GOX, 30 and 60 bar. The demo engine has a 62 mm bore at 40 bar, so its bore is outside the 20 to 37 mm basis. The water relation is stated valid to p L = 600 bar cm and the demo engine is about 36 bar cm. No range for CO2.

## Hand calculation (demo engine injector end, M about 0)

p_H2O = 0.295 x 40 = 11.8 bar, r = 30.9 mm, T = 2206 K. (11.8 x 0.0309)^0.3 = 0.737 and (22.06)^3.5 = 5.04e4, so q_H2O = 5.74 x 0.737 x 5.04e4 = 0.21 MW/m2. p_CO2 = 2.48 bar, (0.0766)^0.3 = 0.462, so q_CO2 = 4 x 0.462 x 5.04e4 = 0.093 MW/m2. The total is 0.307 MW/m2. The code gives 0.305 MW/m2 at the actual injector-end Mach number.

## Demo engine result (`configs/demo_3kN_40bar.yaml`, radiation off then on)

| | off | on |
|---|---|---|
| barrel hot-wall flux, x = -100 mm | 4.11 MW/m2 | 4.33 MW/m2 (+5.4 %) |
| throat flux | 10.08 MW/m2 | 10.16 MW/m2 (+0.8 %, radiation 0.14 MW/m2) |
| barrel T_wg | 902 K | 924 K (+22 K) |
| peak T_wg (throat) | 1158 K | 1163 K (+5 K) |
| peak T_wc | 884 K | 885 K |
| coolant outlet T | 400.8 K | 404.4 K (+3.6 K) |

Radiation matters in the barrel and barely at the throat. The 5.4 % barrel share is inside the 3 to 8 % the source quotes for its own engines.

## Not validated, not modelled

- The unit of r is not printed in any copy. Metres is assumed because it reproduces the quoted 3-8 % share; centimetres would give about four times more.
- No wall-temperature term (the relation is a gross emission), no T^4 form.
- Convergent, throat and divergent sections are extrapolation: the source gives the relation for chambers.
- No soot or luminous particles; the source says these can match the gas radiation in fuel-rich hydrocarbon engines. TC-A runs at O/F 1.5 (fuel-rich).
- Composition frozen at the chamber; no dissociation shift along the nozzle.
- With a film or deposit block the radiation is added after them (it is not blocked by a deposit or reduced by the film).
