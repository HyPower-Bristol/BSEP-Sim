---
stage: cooling
facts:
  Predicts: How far a film of fuel along the wall lowers the gas temperature the wall sees, and what it costs in specific impulse
  features: [H04]
  Known error: Fails. It gave 0.8 times the measured flux ratio with one injector and 0.55 with the other, so it credits the film with too much
  Not covered: UNVALIDATED for IPA. The liquid film formula is outside its data for IPA at 30 bar and above
  Used in: "Config `film`, off by default. `bsep run`, `bsep uncooled`"
  Code: "`bsep_sim/heat/film.py`, tests in `tests/test_heat_film.py`"
moved:
  equations: [model-all-equations-from-nasa-sp-8124-ewen-and-evensen-1977-ntrs-19780013268-ewen1977liquid-checked-against-page-renders]
---
# Fuel film cooling

A film of fuel sprayed along the chamber wall keeps the hot gas away from it for a while. This model estimates how far the protection reaches and what the unburnt fuel costs. It failed its test against measured heat flux, so it must not be used to accept a hotter design.

<a id="film-model"></a>
## Equations

The equations are those of [@ewen1977liquid], NASA SP-8124.

### Gas film

The film mixes with the core as it runs along the wall. The entrainment ratio says how much core gas it has taken in.

\[
\frac{W_E}{W_c} = \frac{W - W_c}{W_c} \left( 2y - y^2 \right), \qquad y = \frac{\psi_r \bar x}{r_i - s_i}, \qquad \bar x = \int \frac{r_i}{r} \psi_m \, dx \tag{1}
\]

\[
\psi_r = \frac{0.1 \, (u_c/u_e)}{\left( \rho_c/\rho_e \right)^{0.15} \left( \rho_c u_c s_i / \mu_c \right)^{0.25} f}, \qquad f = \min\left[ \left( \frac{u_c}{u_e} \right)^{1.5}, 1 \right] \tag{2}
\]

The effectiveness \(\eta\) is 1 for \(W_E/W_c\) below 0.06 and \(1.32/(1 + W_E/W_c)\) above 1.4. Between them it is read from a curve in the source. The wall then sees the temperature

\[
T_{aw} = T_{o,e} - \frac{\eta \, c_{p,c} (T_{o,e} - T_c) + \left( 1 - Pr^{1/3} \right) (H_{o,e} - H_e)}{\eta \, c_{p,c} + (1 - \eta) \, c_{p,e}} \tag{3}
\]

### Liquid film

The liquid lasts for a length \(L\) before it has all evaporated. \(A\) and \(a\) are read from a chart at \(X_e\).

\[
L = \frac{1}{A} \ln \left( 1 + \frac{A W_c}{V} \right), \qquad X_e = \frac{\delta}{\sigma} \left( \frac{\rho_e}{g} \right)^{0.5} u_e \left( \frac{T_e}{T_{if}} \right)^{0.25} \tag{4}
\]

\[
V = \pi D \, \rho_e u_e \, St \, B \, a, \qquad B = \frac{H_{o,e} - H_e(T_{if})}{H_{c,sv} - H_c} \tag{5}
\]

\[
T_{if} = T_{sat}(p_v), \qquad p_v = \frac{p_{ch}}{1 + MW_c / (B \, MW_e)} \tag{6}
\]

Beyond the liquid the vapour is treated as a gas film with

\[
\eta = \frac{1}{\theta \, (1 + W_E/W_c)}, \qquad \theta = 0.6 + 0.263 \, \frac{W_E - (W_E)_L}{W_c} \le 0.758 \tag{7}
\]

### Cost in performance

The film and the core are expanded side by side to the same exit pressure, each with its own CEA run.

\[
c^* = \sum_i w_i c^*_i, \qquad I_{sp,vac} = \sum_i w_i I_{sp,vac,i}(p_e) \tag{8}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(W_c\), \(W_E\), \(W\) | flow of the film, of the core gas it has taken in, and in total | kg/s |
| \(u, \rho, \mu, c_p\) | speed, density, viscosity, heat capacity. Marked \(c\) for the film and \(e\) for the core | SI |
| \(s_i\), \(r_i\), \(r\) | film thickness and wall radius at injection, local radius | m |
| \(\psi_m\) | how much faster a rocket mixes than a flat plate, 3 to 4 at injection falling to 1.75 at the throat | none |
| \(\psi_L\) | the same for the vapour of a liquid film, 0.025 to 0.06 | none |
| \(H\) | enthalpy. \(H_o\) is the stagnation value and \(H_{c,sv}\) that of saturated vapour | J/kg |
| \(T_{if}\), \(p_v\) | temperature and vapour pressure at the surface of the liquid | K, Pa |
| \(\sigma\), \(\delta\) | surface tension, and a factor for the injection holes. 1.0 to 1.6 for holes along the wall, down to 0.4 for swirl | N/m, none |
| \(St\), \(MW\) | Stanton number, molar mass | none, kg/mol |
| \(w_i\) | share of the total flow in each stream | none |

<a id="constants-and-assumptions"></a>
<a id="open-issues"></a>
## Assumptions and valid range

| Assumption or limit | Consequence |
|---|---|
| The film does not burn | in one test it burned at the wall and raised the heat flux |
| The core is evenly mixed | a real injector leaves oxygen-rich streaks at the wall |
| \(\psi_m\), \(\psi_L\) and \(\delta\) as published | \(\psi_L\) and \(\delta\) outside the published ranges are refused. \(\psi_m\) at injection is accepted from 1 to 4. A value under 3 is below the published range and gives the film too much credit |
| \(X_e\) up to 2 × 10⁵ | IPA gives 4 × 10⁵ at 30 bar and 2.5 × 10⁶ at 50 bar, so the length of a liquid IPA film cannot be predicted |
| Vapour pressure below the critical pressure | near 70 bar and above no liquid IPA film can exist. Use `state="gas"` there |
| Surface tension of IPA from a handbook value | not checked against a primary source |

<a id="integration"></a>
## Use in the software

The config block `film` switches the model on for the cooling march, the performance and the chamber without a jacket. The fuel must be IPA. Every result with a film is flagged UNVALIDATED. From Python the class can be used directly.

```python
from bsep_sim.heat.film import FilmCooledGas
gas = FilmCooledGas(base, film_fraction=0.10, mdot_total=..., of=..., x_injection=..., pc=..., state="gas", ...)
```

`film_fraction` is the share of the fuel in the film. With 0 the result is exactly that of the base model.

<a id="performance-cost"></a>
`film_performance_penalty` gives the cost for a film that never mixes, which is the most it can be. For IPA and LOx at 50 bar, area ratio 8 and an overall O/F of 1.9:

| Share of the fuel in the film | O/F of the core | c\* | Vacuum Isp | Change in sea-level Isp |
|---:|---:|---:|---:|---:|
| 0 | 1.90 | 1,741 m/s | 310.7 s | |
| 5 % | 2.00 | 1,715 m/s | 307.3 s | −3.0 s |
| 10 % | 2.11 | 1,687 m/s | 302.9 s | −7.0 s |
| 15 % | 2.24 | 1,657 m/s | 297.8 s | −11.6 s |

## Verification

The code reproduces the closed forms and the limits of the source in 21 tests. The charts were read again from the scan, to about 0.02 of an axis unit.

<a id="validation-cr-171714-held-out-no-tuning"></a>
## Validation

[@schoenman1983combustion] fired LOx and ethanol in a water-cooled chamber with a ring of 36 film holes. The test is the heat flux with the film divided by the flux without it, so the error of the base model cancels. All constants were the published ones.

| Injector | Points | Measured ratio | Predicted ratio | Mean error, low and high mixing constant |
|---|---:|---|---|---|
| Platelet | 41 | 1.06 to 2.38 | 0.44 to 0.88 | −53 %, −42 % |
| Triplet | 28 | 0.81 to 1.05 | 0.48 to 0.90 | −29 %, −14 % |

**Platelet injector.** The film raised the heat flux everywhere. The authors explain that the wall was cold and rich in oxygen without a film, and that the film fuel burned there. The model has no way to show this. The rule for scoring was fixed before the comparison.

**Triplet injector.** The film helped a little, and not at all at the throat. The model promised more at every published setting. This set was added after the first result had been seen.

**Performance.** The unmixed limit of Eq. (8) agrees in size with the loss reported for a zoned injector in NASA TP-2862, at 96.1 to 98.4 % c\* efficiency against 96.3 % stated. In the ethanol tests the film cost almost nothing, because the injector mixed badly without it.

No film data above 27 bar are held, and none with IPA.

## References

<!-- references -->
