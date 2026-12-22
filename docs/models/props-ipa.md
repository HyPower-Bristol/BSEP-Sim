# IPA (2-propanol) thermodynamic properties

!!! note "Saturation temperature"
    `t_sat(p)` in `props/ipa.py` is a cubic spline of ln p against T through `saturation`, 250 to 506.9 K, held within 1 mK of solving the saturation state directly (tested). It exists so that the jacket and transient models can ask for the boiling temperature quickly. Outside its pressure range it raises an error.

**Code:** `bsep_sim/props/ipa.py`.
**Tests:** `tests/test_props_ipa.py`.
**Validation script:** `tools/validate_ipa_eos.py`, which writes `data/validation/ipa_eos_residuals.csv`.

## Source

The EOS is from Scalabrin and Stringari, "A Fundamental Equation of State for 2-propanol (C3H8O) in the Extended Equation of State Format", *J. Phys. Chem. Ref. Data* 38, 127-170 (2009), doi:10.1063/1.3112608. The local copy is `data/external/manual/AIP__scalabrin-stringari2009-ipa-eos/`. It is publisher copyright: internal use only, not committed.

As far as the survey found, this is the only published fundamental EOS for 2-propanol. CoolProp, REFPROP's open files and teqp have no 2-propanol entry.

## Model

The model is a reduced Helmholtz energy $a = a^{ig}(T,\rho) + a^R(T,\rho)$.

**Residual part** (paper s3, Eqs. 15-18 and 26). This is the Peng-Robinson residual Helmholtz energy evaluated at a conformal state:

$$a^R(T,\rho) = a^R_{PR}\!\left(\frac{T}{\theta(T,\rho)},\ \rho\,\phi(T,\rho)\right)$$

- The shape functions $\theta$ and $\phi$ come from a 3-7-2 feed-forward network with an arctan transfer function, $\beta = 0.01$ (Eqs. 27-35).
- All 37 weights and the normalisation limits are from Table 17.
- The network takes density in mol/L. Its range is 184.7-1000 K and 0-16 mol/L.
- The PR inputs are from Table 1: $T_c$ 508.3 K, $p_c$ 4.764 MPa, $\omega$ 0.667714, $M$ 60.096 g/mol, and the PR constants 0.45724, 0.07780 and $k(\omega)$ (Eq. 23).

**Ideal-gas part** (Eqs. 52-54, Table 15). $c_p^{ig}/R$ is a constant plus four Planck-Einstein terms, fitted by the authors to Chao et al. 1986 at 50-1500 K.

**Reference state.** At the saturated liquid at 273.15 K, $h$ = 200 kJ/kg and $s$ = 1 kJ/(kg K). The code sets the integration constants by solving that saturation state. It does not take $a_1$ and $a_2$ from Eq. 54, because those depend on the authors' own saturation solution; the two routes differ only by a constant.

**Constants.** $R$ = 8.314472 J/(mol K), as in the paper.

**Derivatives.**
- First derivatives use the complex step, exact to round-off.
- Second derivatives use central differences of complex-step first derivatives. Cv converges to 1e-9 relative between steps of 1e-5 and 1e-6.

**Phase handling.**
- `density(T, p)` brackets every root on a 600-point density grid. It keeps the mechanically stable roots and returns the one with the lowest Gibbs energy, unless `phase=` is given.
- `saturation(T)` solves equal pressure and Gibbs energy by Newton iteration in $(\ln\rho_l, \ln\rho_v)$. It starts from the paper's ancillary Eqs. 48-49 (Table 11), and above 470 K it uses temperature continuation.

**Validity** (paper s6.2): 280-600 K, $p \le$ 50 MPa. The authors do not recommend the EOS close to the critical point. The EOS critical point is 508.52 K, 4.746 MPa, 230.65 kg/m³. Outside 278.15-600 K and above 50 MPa every public function raises unless `allow_extrapolation=True`, and `saturation()` refuses to run within 1.5 K of $T_c$.

<a id="cold-ipa"></a>

**Below 280 K.** The module runs down to 278.15 K (5 °C) and refuses anything colder with a message that says so. That is the lowest temperature with a measured liquid density held here, so the gain is 2 K and no more. The same equation is used, so there is no step at 280 K.

| Property | Lowest measurement held | Model against it |
|---|---|---|
| Density | 278.15 K, 797.37 kg/m³ at 0.1 MPa (Kerscher et al. 2024) | 798.37 kg/m³, +0.13 % |
| Viscosity | 273.15 K, 4.625 mPa s (Kerscher et al. 2024) | +7.9 % |
| Heat capacity | 313.15 K (Gomez-Alvarez et al. 2013) | none held below, UNVALIDATED |
| Thermal conductivity | 293.18 K (Ogiwara et al. 1982) | none held below, UNVALIDATED |

- A result with IPA between 278.15 and 280 K carries the flag "IPA below 280 K" with these figures. This covers `bsep run`, fire, plan, envelope and the app.
- Colder fuel needs measured density, heat capacity, viscosity and conductivity from about 255 K. None is held here yet (#268).
- Before this limit the app ran a cooling jacket at any inlet temperature on the extrapolated equation, without saying so. `bsep fire` refused everything below 280 K.

## Verification: implementation against the paper's own computed tables

**Table 27** (single phase, 14 isobars from 0.1 to 50 MPa, 280-600 K): 294 states × 7 properties = 2058 values.
- 2032 values agree to within the printed rounding (at most 1.0-1.15 half-units of the last printed digit).
- The other 26 are all dilute-vapour densities at 0.1-0.5 MPa. The paper's values scatter non-monotonically by up to ±0.02 % around a smooth curve. At the same states, $u$, $h$, $s$, $c_v$, $c_p$ and $w$ still agree to the printed digit. This points to a loose solver tolerance on the paper's side; it is not an implementation difference.

**Table 26** (saturation, 280-506 K, 114 temperatures):
- $p_{sat}$ and all six saturated-liquid properties agree to the printed digit at every temperature.
- Vapour $h$, $c_p$ and $w$ also agree.

Two exceptions, both on the paper's side:
1. **Vapour density below 300 K.** It scatters by up to 0.9 %, non-monotonically. At 280 K the vapour pressure is 1.7 kPa.
2. **Vapour $c_v$ at 324-328 K.** It disagrees with the paper's own $c_p$ column. This implementation reproduces that $c_p$ column exactly, including a 1.2 % dip at 326 K.

**The 326 K dip.** It is a real feature of the published EOS. Hidden neuron $j=1$ switches over a few kelvin centred near 328 K at low density ($w_{11} = -3.86 \times 10^4$). The dip affects only dilute vapour and has no bearing on liquid or supercritical coolant states.

**Thermodynamic consistency** is checked at 300 K/0.1 MPa, 450 K/10 MPa, 550 K/5 MPa and 595 K/49 MPa:
- $c_p = (\partial h/\partial T)_p = T(\partial s/\partial T)_p$ to within 1e-5;
- $(\partial h/\partial p)_T = v - T(\partial v/\partial T)_p$ to within 1e-4.

## Validation: comparison with experimental data

Data sources: NIST TRC ThermoML records, extracted by `tools/extract_thermoml.py` to `data/extracted/props/ipa_thermoml_pure.csv`, and post-2009 liquid densities not in that archive, transcribed by hand to `data/extracted/props/ipa_density_extra.csv` (Moreau et al. 2021 Table 3; Kerscher et al. 2024 ESM Tables S1-S2). Deviation is $100(\text{calc}-\text{exp})/\text{exp}$. "In U" is the share of points where |calc − exp| is no larger than the source's stated expanded uncertainty.

| Source | Role | Property | Region | n | AAD % | Bias % | MAD % | In U |
|---|---|---|---|---|---|---|---|---|
| Stringari et al. 2008 (doi 10.1016/j.jct.2008.12.014) | in the EOS fit | liquid density | valid | 150 | 0.089 | -0.011 | 0.254 | 19 % |
| Alaoui et al. 2012 (doi 10.1016/j.jct.2012.05.016) | independent | liquid density | valid | 67 | 0.202 | +0.197 | 0.430 | 31 % |
| | | | p > 50 MPa | 108 | 0.395 | +0.395 | 0.543 | 1 % |
| Gomez-Alvarez et al. 2013 (doi 10.1016/j.fluid.2013.08.007) | independent | liquid density | valid | 95 | 0.192 | +0.186 | 0.420 | 27 % |
| | | | p > 50 MPa | 90 | 0.413 | +0.413 | 0.525 | 0 % |
| | | liquid $c_p$ | valid | 23 | 0.863 | -0.414 | 2.797 | 100 % |
| Polikhronidi et al. 2019 (doi 10.1016/j.jct.2019.03.023) | independent | saturated liquid density | saturation | 2 | 0.281 | -0.281 | 0.327 | 0 % |
| | | one-phase $c_v$ | valid | 59 | 8.5 | +6.6 | 16.8 | 3 % |
| | | one-phase $c_v$ | near-critical | 199 | 8.1 | -3.1 | 32.0 | 21 % |
| Moreau et al. 2021 (doi 10.1016/j.molliq.2021.117744) | independent | liquid density, 293-373 K | valid | 48 | 0.119 | -0.019 | 0.281 | 40 % |
| | | | p > 50 MPa | 24 | 0.249 | +0.249 | 0.401 | 17 % |
| Kerscher et al. 2024 (doi 10.1007/s10765-023-03294-z) | independent | liquid density, 278-423 K, ≤ 0.9 MPa | valid | 23 | 0.058 | +0.008 | 0.123 | 70 % |
| | | | T < 280 K | 1 | 0.125 | +0.125 | 0.125 | 0 % |

How to read the table:

- **Implementation check.** On its own training data the implementation gives AAD 0.089 % and MAD 0.254 %. The paper's Table 22 gives 0.0884 % and 0.2333 %, and a bias of +0.0100 % (the paper defines deviation as exp − calc).
- **Liquid density, independent data, within the validity range.** Against Alaoui 2012 and Gomez-Alvarez 2013 the EOS reads 0.19-0.20 % high on average (0.43 % maximum). Against the two later independent sets it shows no bias: Moreau 2021 (vibrating tube to 50 MPa) gives bias −0.02 % and AAD 0.12 %, and Kerscher 2024 (vibrating tube near saturation to 423 K) gives bias +0.008 % and AAD 0.058 %. The independent sources disagree with each other by about 0.2 %, so the +0.2 % offset cannot be attributed to the EOS. The observed independent residual envelope is 0.06-0.20 % AAD with a 0.43 % maximum. It is not an uncertainty.
- **Above 50 MPa** (extrapolation) the bias doubles to 0.4 %.
- **Liquid $c_p$.** AAD is 0.86 %, inside the stated uncertainty at every point. The paper's in-fit liquid $c_p$ AAD is about 1.5 % (its Table 23).
- **$c_v$ classification.** The 2019 isochoric data mix one-phase and two-phase points under one ThermoML phase label. Points are classed one-phase only above that isochore's measured phase-transition temperature, taken from the same source.
- **Liquid $c_v$.** On the 697.69 kg/m³ isochore (380-382 K) the EOS is 4.5 % low. On 581.06 kg/m³ (452 K) it is 3 % high. The paper's in-fit $c_v$ AAD against Amirkhanov 1985 is 0.70 % (its Table 24). The independent 2019 data therefore disagree with the EOS by more than the 1985 training data did.
- **Near-critical supercritical $c_v$.** Errors reach 32 %. That is expected for an EOS with no critical crossover, which the paper itself states.

## What this means for the cooling model

**Valid uses.** IPA coolant states for TC-A (300-520 K, 30-100 bar, liquid and supercritical, away from the critical point) are inside the validity range.

**Density.** Observed independent residuals are 0.06-0.20 % mean (source-dependent) and 0.43 % maximum.

**Heat capacity.**
- No independent $c_p$ data exist above 403 K.
- The only independent $c_v$ data near $T_c$ show errors of several percent to tens of percent.
- Coolant states with $|T - T_c| < 10$ K and densities near critical are therefore UNVALIDATED for caloric properties. The validator flags them with the "near-critical" region label.

**Transport properties** (viscosity, thermal conductivity) are not part of this EOS. No reference correlation for 2-propanol was found (JPCRD and IJT searched 2026-12-12). The predictive Chung et al. 1988 method, which uses this EOS's density, is implemented and validated on [IPA transport](props-ipa-transport.md). It fails validation for liquid IPA, so transport remains the main IPA property gap.

## Performance

A full state from (T, p) takes about 13 ms, dominated by the root bracketing. A coolant network marching many stations will need tabulation or a faster root search. Any table must then be verified against this module.
