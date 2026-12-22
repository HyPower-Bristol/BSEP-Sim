---
stage: cooling
about:
  Code: "`bsep_sim/props/oxygen.py`, a thin wrapper on CoolProp HEOS \"Oxygen\""
  Tests: "`tests/test_props_oxygen.py`"
  Scripts: "`tools/verify_oxygen_table.py`"
---
# Oxygen properties

Properties of oxygen as a propellant and coolant, from the reference equation of state in CoolProp.

## Sources

**Equation of state.** Schmidt and Wagner, *Fluid Phase Equilib.* 19, 175 (1985). It is tabulated and assessed against experiment in Stewart, Jacobsen and Wagner, *J. Phys. Chem. Ref. Data* 20, 917 (1991), doi:10.1063/1.555897. The local copy (NIST reprint) is in `data/external/library/stewart1991-oxygen/`.
- **Validity** (Stewart et al. s7): freezing line to 300 K, $p \le$ 80 MPa. They state "extrapolation beyond estimated limits is not recommended".
- **Uncertainty outside the critical region:** density 0.1 %, heat capacities 2 %, speed of sound 1 %.

**Transport.** Lemmon and Jacobsen, *Int. J. Thermophys.* 25, 21 (2004), doi:10.1023/B:IJOT.0000022327.04529.f3. The local copy is in `data/external/library/lemmon-jacobsen2004-transport/`. The equations are stated "valid over all liquid and vapor states". The uncertainties for oxygen (paper s5) are:

| Property | Condition | Uncertainty |
|---|---|---|
| Viscosity | dilute gas above 200 K | 1 % |
| Viscosity | dilute gas below 200 K | 5 % |
| Viscosity | dense phase, 270-300 K | 2 % |
| Viscosity | dense phase elsewhere | 5 %, possibly higher in the liquid near the triple point |
| Thermal conductivity | 270-300 K | 3 % |
| Thermal conductivity | elsewhere | 5 % |
| Either | above 100 MPa | unknown |
| Either | critical region | higher |

## Guard

CoolProp evaluates the Schmidt-Wagner equation up to 2000 K. This module raises for T > 300 K or p > 80 MPa unless `allow_extrapolation=True`, and the returned state then carries `extrapolated=True`.

This matters for a LOx-cooled chamber. Coolant states above 300 K are outside the EOS's stated validity. Experimental transport coverage of dense oxygen above 300 K is also thin (paper Table VI):
- viscosity to 566 K (Timrot et al. 1974, AAD 12.9 %) and to 473 K (Makita 1955, AAD 3.6 %);
- thermal conductivity to 341 K at up to 49 MPa (Ivanova et al. 1967, AAD 3.6 %).

Results in that region are therefore UNVALIDATED until a source covering it is found.

## Verification

**EOS against Stewart et al. 1991 Table 11.** Table 11 has 33 isobars from 0.02 to 80 MPa. 3147 rows were extracted from the OCR layer (`data/extracted/props/stewart1991_O2_table11.csv`).
- 3027 rows are compared at the tabulated (T, p).
- 120 rows were skipped because the printed density does not match the isobar header. These are OCR header misreads and saturation-line rows.
- u, h and s each have one constant reference-state offset (u and h: -2.00 J/mol; s: +0.006 J/(mol K)).

Share of values within the printed rounding:

| Property | Within rounding |
|---|---|
| ρ | 99.4 % |
| u | 99.0 % |
| h | 99.0 % |
| s | 99.9 % |
| \(c_{v}\) | 99.9 % |
| \(c_{p}\) | 99.7 % |
| w | 99.97 % |

The remaining misses are OCR digit misreads, triple-point and saturation-boundary rows, and a few near-pseudo-critical \(c_{p}\) values at 5 MPa.

The table's speed of sound is truncated to 1 m/s, not rounded: every CoolProp value lies 0 to 0.99 m/s above it, so the check uses that rule.

**Saturation against Table 10** at 90 K: $p_{sat}$ 0.09935 MPa and saturated liquid 35.692 mol/dm³ are both reproduced.

**Transport against Lemmon and Jacobsen 2004 Table V.** All six oxygen program-verification states agree to the printed digits, with relative differences up to 2e-6. The exception is the near-critical conductivity (154.6 K), which agrees to 1.2e-5.

## Validation

**Not repeated here.** The source papers compare their equations with the experimental data they cite: Stewart et al. Tables 5-6 and Figs. 4-14, and Lemmon and Jacobsen Table VI. Those comparisons are their own, since those data were used to fit the equations.

**Still open.** Independent post-2004 oxygen data for the TC-A operating region:
- LOx at 90-130 K and up to 10 MPa;
- supercritical O2 at 155-600 K and up to 15 MPa.
