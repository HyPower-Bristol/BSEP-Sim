---
stage: cooling
facts:
  Predicts: Metal temperatures and coolant boil-off after the engine has stopped
  features: [H21]
  Known error: Not known. No soak-back measurement with known probe depths is held
  Not covered: UNVALIDATED. Heat to the surroundings, purge gas and conduction along the wall are left out
  Used in: "Off by default. Config `transient.soak_time`, `bsep transient --soak`, `bsep shutdown`"
  Code: "`bsep_sim/heat/soakback.py`, tests in `tests/test_heat_soakback.py`"
---
# Heat soak-back and coolant boil-off after cut-off

After cut-off the coolant stops in the jacket while the liner is still hot. The liner heat then flows into the standing coolant and through the ribs into the closeout. This model follows both until the metal is at one temperature at each station.

Demo engine results in the text of this page are for its [design before alpha 2](../index.md#the-demo-engine-before-alpha-2), at a mixture ratio of 1.2.

## Use

- Config: `transient: {soak_time: 60, p_hold: 101325}`. Off when `soak_time` is not given. The transient result itself does not change.
- Command line: `bsep transient CONFIG --soak 60`. The curves go to `soak_back.csv`.
- App: the start-up and shutdown task returns the summary keys below and the curves in `soak` when the option is set.
- `bsep shutdown CONFIG --lag 0 2 --hold 1 20` lists the same keys for each fuel lag and hold pressure when the config sets `soak_time`.

In the app: Cooling, Start-up and shutdown, Soak-back, card Soak-back after cut-off. Give the time and run it, about 20 s on the demo engine.

## Model

The march starts when the coolant flow has fallen to 2 % of its largest value and the chamber pressure to 10 %. It takes the liner node, closeout and coolant temperatures of the [transient run](transient-regen.md) at that time.

| Part | Treatment |
|---|---|
| Jacket pressure | Constant at `p_hold`. The channel is open, so vapour leaves at saturation and nothing refills it. |
| Liner and closeout | The nodes and heat capacities of the transient run. |
| Rib | Conduction \(k b / h\) per metre of channel between the cold face and the closeout, with \(b\) the land width and \(h\) the channel height. The transient leaves this path out. |
| Coolant | Warms along the saturated-liquid enthalpy to the boiling point, then boils. The liquid left follows from Eq. (1). |
| Coolant above the boiling point at the start | Flashes: the heat above saturation turns into vapour at once. |
| Wall to liquid | Laminar conduction with a fully developed Nusselt number. Above the boiling point nucleate boiling by [@cooper1984saturation] for a surface roughness of 1 μm is added, up to the peak flux of Eq. (2). |
| Wetted area | Shrinks in proportion to the liquid fraction. A dry channel takes no heat. |

\[
x_l = 1 - \frac{E - E_{sat}}{m \, h_{fg}} \tag{1}
\]

\[
q_{peak} = \frac{\pi}{24} h_{fg} \, \rho_v^{1/2} \left[ \sigma g (\rho_l - \rho_v) \right]^{1/4}, \qquad q_{min} = 0.09 \, \rho_v h_{fg} \left[ \frac{\sigma g (\rho_l - \rho_v)}{(\rho_l + \rho_v)^2} \right]^{1/4} \tag{2}
\]

| Symbol | Meaning | Unit |
|---|---|---|
| \(x_l\) | share of the coolant that is still liquid | none |
| \(E\), \(E_{sat}\) | heat taken up, and that at which boiling starts | J |
| \(m\), \(h_{fg}\) | mass of coolant and its heat of evaporation | kg, J/kg |
| \(q_{peak}\), \(q_{min}\) | largest flux of nucleate boiling, after Zuber as given in [@lienhard1973extended], and smallest of film boiling | W/m² |
| \(\rho_l\), \(\rho_v\), \(\sigma\) | density of liquid and vapour, surface tension | kg/m³, N/m |

### Two bounds beyond the peak flux

The wall is far hotter than the temperature at the peak flux when the coolant stops, and no boiling curve for a liquid standing in a 1 to 3 mm channel is held. The model runs twice:

- `fast`: the flux stays at the peak value,
- `slow`: the flux falls to the minimum of film boiling. The constant 0.09 is Berenson's correction of Zuber's 0.177, as given in [@lienhard1973extended].

The drop from peak to minimum is spread over 5 % of the excess temperature for the integrator. That width is numerical and has no source.

These are left out: heat to the surroundings, conduction along the wall, heat to the vapour, liquid pushed out as it expands or by vapour, pressure rise in a closed jacket (see [survival checks](structures-survival.md)), purge gas, decomposition and residue. Without losses and axial conduction the end temperatures are upper values for the hottest stations.

## Results on the demo engine

3 kN, 40 bar, made up. Burn 5 s, no fuel lag, 60 s of soak-back.

| Quantity | Open at 1 atm | Held at 20 bar |
|---|---|---|
| Saturation temperature | 355 K | 460 K |
| Coolant left in the jacket | 17.5 g | 17.4 g |
| Hottest coolant-side wall | 1065 K | 1065 K |
| Hottest closeout | 607 to 623 K | 603 K |
| First station dry, fast to slow | 1.7 to 31 s | 0.8 to 2.9 s |
| Largest vapour flow, slow to fast | 1.7 to 29 g/s | 18 to 44 g/s |
| Hottest metal at the end | 607 K | 603 K |

The closeout is near the coolant temperature while the engine fires and rises by about 200 K after cut-off. Anything bonded or sealed to the closeout sees that temperature. All of the coolant left in the jacket boils off in both cases. A higher hold pressure delays the start of boiling by less than half a second and makes it more violent, because the peak flux rises with vapour density.

Holding the fuel flow for a few seconds removes the heat first. A 3 s lag on a 1 s burn lowers the hottest wall at the start of the soak-back by more than 300 K and more than halves the boiled mass (tested).

## Summary keys

`soak_start_s`, `soak_T_sat_K`, `soak_T_wc_max_K`, `soak_T_closeout_max_K`, `soak_T_end_max_K` (larger of the two bounds), `soak_boil_start_s`, `soak_dry_start_s` (earlier of the two, seconds after the flow has stopped), `soak_coolant_g`, `soak_boiled_min_g`, `soak_boiled_max_g`, `soak_vapour_rate_max_g_s` (flash at the start not included).

## Checks

| Check | Result |
|---|---|
| Heat given up by the metal against heat taken up by the coolant | Within 0.1 % (test bound), 3e-5 on the demo engine |
| End temperature of a uniform tube against the closed-form energy balance | Within 1 K |
| Liner and closeout joined by the rib alone, decay time against C₁C₂/(C₁ + C₂)/G | Within 25 % (test bound) |
| Flash fraction against the enthalpy above saturation | Exact |
| Cooper and Zuber equations against printed example values | Within 0.1 % |
| IPA boiling point, heat of vaporisation and surface tension against handbook values | 0.5 K, 2 %, 3 % |
| Hand calculation, end temperature at the hottest station of the demo engine | Ratio 0.98, lines up |
| Hand calculation, peak flux at 1 atm from handbook properties | Ratio 0.97, lines up |

## Range

The boiling correlation holds for 0.001 to 0.9 of the critical pressure, which is 0.05 to 43 bar for IPA. The model stops with a message outside it. The coolant must be IPA, as in the transient run.

The Cooper equation and a check value come from the open-source package `ht`, because the paper is not held. The surface tension is the VDI Heat Atlas equation from the data files of the package `chemicals` 1.5.2, checked against Jasper 1972 from the same package.

## References

<!-- references -->
