# E5 injector cold-flow CdA plan (water surrogate)

!!! note "Status, 2026-12-17"
    The plan was written for the earlier design's feed budget and 12 bar injector size. Pressure delivered by AEL is now taken from their 16 December 2026 interface document (90 bar(g) maximum for IPA and LOx). Current feed numbers are in [60 bar design](survival-60bar.md).

Closes design-study open item 6 once run. Numbers: `tools/e5_coldflow_plan.py` → `data/e5/e5_coldflow_points.csv`, `e5_coldflow_band.csv`, `e5_coldflow_trim.csv`; feed margin from `data/e5/e5_feed_budget.csv`. Geometry is the 12 bar friction-model re-size ([element table](design-study.md#design-point-model-as-built)), 3, 4 and 6 elements; the plan below quotes 4 (total circuit flows do not depend on element count, only the inlet Re does).

**What the test decides.** The held swirl models over-predict Cd on every measured swirler (+2 to +27 %, [injector swirl](../models/injector-swirl.md)). The printed CdA of each circuit sets its ΔP at design flow: ΔP = 12 bar × (CdA_design / CdA_measured)². The fuel margin then follows from that ΔP (below), and the series orifice plate or any port trim is sized from it. The IPA ΔP also moves with the fuel inlet temperature, which the cold-flow test cannot set: at design flow the re-sized swirler runs at 11.4, 12.0, 13.8 and 15.3 bar for the 3.1×, 2.3×, 1.5× and 1.3× residual fuel temperatures (373-486 K; as built, 541 K, is supercritical and outside the swirl model; [design study](design-study.md), `e5_injector_fuel_temp.csv`). The first fire's measured fuel inlet temperature and injector ΔP are therefore a calibration requirement on top of the cold-flow CdA.

## Rig and procedure

- **Each circuit alone.** Feed the LOx manifold with the IPA manifold closed, then the reverse. Every element of a circuit shares its manifold, so the rig flows the whole circuit (4 elements: 8.9 mm² LOx, 7.8 mm² IPA CdA total at the design point).
- **Then both together,** and a cross-leak check: pressurise one manifold, close the other, and confirm no flow into the closed circuit. LPBF porosity or a lost wall between the circuits would show here.
- **ΔP taken** from a tap in the injector inlet plenum to ambient discharge; a stand sensor upstream of lines and valves is not used. Flow by weigh-tank or a flowmeter calibrated on the same rig; water temperature logged at every point (293 K water: μ moves about 2 % per kelvin, so Re moves with it).
- **Water** at 293 K, and warm water at 333 and 353 K as an optional Reynolds extension (below).
- **Per circuit, ΔP points (bar):** 4, 6, 8, 10, 12, 14, 16, 18, 20, 24, each held until the flow is steady, taken upward and then downward, the whole sweep three times (repeatability and hysteresis). The 10, 12 and 14 bar points set CdA at the design operating point and its local ΔP exponent (1/2 for a constant CdA). The model's expected water flow, 293 K, 4 elements:

| ΔP bar | 4 | 6 | 8 | 10 | 12 | 14 | 16 | 20 | 24 |
|---|---|---|---|---|---|---|---|---|---|
| LOx circuit kg/s | 0.252 | 0.309 | 0.357 | 0.399 | **0.437** | 0.472 | 0.505 | 0.564 | 0.618 |
| IPA circuit kg/s | 0.219 | 0.268 | 0.310 | 0.346 | **0.379** | 0.410 | 0.438 | 0.490 | 0.537 |
| IPA circuit L/min | 13.2 | 16.1 | 18.6 | 20.8 | 22.8 | 24.6 | 26.3 | 29.4 | 32.3 |

  The full table, including 3 and 6 elements, is in `e5_coldflow_points.csv`.
- **CdA** = ṁ / √(2 ρ ΔP) per circuit, from the measured flow. Report it at each ΔP, including 12 bar.

## Scaling water to LOx and IPA

**Rule:** predicted propellant CdA = F × measured water CdA, F = Cd_model(propellant, 12 bar) / Cd_model(water, ΔP of the point). It applies the held friction model's Reynolds dependence, and assumes the printed part's residual against the model is the same in water and in propellant. **No held data test that assumption.** Kenny and Ahn & Lee are water-only.

- **F is 1.000-1.003** over 4-24 bar at all three water temperatures (IPA: 1.0000-1.0029; LOx: 1.0001-1.0016). The model's Re dependence at these Re is negligible. So the model-based scaling does nothing: CdA_prop ≈ CdA_water.
- **The Re gap is real.** Inlet Re (4 elements): water at 293 K reaches 3.5e4-8.7e4. LOx at design is 3.2e5 and the 402 K IPA (2.3× fuel temperature) is 2.4e5. Warm water at 353 K reaches 9.9e4-2.4e5, which is 0.8× the LOx Re and 1.0× the IPA Re at the top of the sweep. The IPA circuit matches Re at 353 K and about 23 bar (inside the sweep) and the LOx circuit at 353 K and about 41 bar; at the as-built fuel state (541 K, supercritical) there is no Re to match.
- **So measure the Re slope, do not assume it.** Run one common ΔP (12 bar) at 293, 333 and 353 K: Re changes by 2.8× at constant ΔP. The model slope is about zero. If the measured Cd moves with Re, extrapolate log-linearly from the highest-Re point to the propellant Re, CdA_prop = CdA_w,max × (Re_prop / Re_max)^slope, and flag it as an extrapolation of 0.1-0.4 decades. LPBF wall roughness would make the real part differ from the smooth-pipe friction law, and the slope is how it shows.
- **Not covered by water at all:** the IPA is injected at 402 K at the 2.3× basis (373-486 K across the residual band; viscosity extrapolated above 403 K, UNVALIDATED; the as-built 541 K is supercritical and outside the swirl model), the LOx at 90 K, and the sheet discharges into 60 bar chamber gas. The one held back-pressure data set (Kenny, one geometry, water into N₂, 0.1-4.8 MPa) shows Cd +3.7 % and the cone angle −15° over that range, and no model of it is in the suite. So the 60 bar hot-fire CdA may be a few percent above the cold-flow value. This cannot be tested on the water rig.

## Acceptance band (fuel margin, 4 elements)

Margin = 1.85 bar − (ΔP − 12 bar), 1.85 bar being the march margin 2.42 less the 0.57 bar BSEP manifold loss at ΔP 12 bar (`e5_feed_budget.csv`, L* 1.2 m chamber; with the real-ring prediction of 1.67 bar, pending CFD, the margin at 12 bar is 0.75 bar and every row below moves down by 1.1 bar). It is what is left for lines and valves, which are not yet budgeted; "0" is the hard floor.

| Fuel margin kept | ΔP at design flow | Measured CdA / design | Cd below the model by | Water flow at 12 bar, IPA circuit |
|---|---|---|---|---|
| +1.0 bar | 12.9 bar | ≥ 0.966 | ≤ 3.5 % | ≥ 0.366 kg/s |
| +0.5 bar | 13.4 bar | ≥ 0.948 | ≤ 5.5 % | ≥ 0.359 kg/s |
| **0 bar** | **13.9 bar** | **≥ 0.931** | **≤ 7.4 %** | **≥ 0.353 kg/s** |

The held residuals fall on both sides of the floor: E4 +2.2 % passes (+1.3 bar), Ahn & Lee +6 % only just (+0.4 bar), +27 % fails (−5.2 bar). IPA swirler A ≈ 10 lies between their K = 2.5 (+22-27 %) and K = 16.5 (+7-9 %) open swirlers. Treat the floor as live.

The LOx circuit does not bind: its 24.0 bar margin allows ΔP 36 bar, so CdA ≥ 0.577 × design (water flow at 12 bar ≥ 0.252 kg/s). A lower CdA there raises LOx ΔP/Pc above 0.2, which helps chug stability.

## What to do with the result

- **IPA CdA above 0.931 × design, ΔP below 13.9 bar:** accept (margin per the table).
- **IPA CdA below 0.931 × design:** the margin is negative. Options: (i) open the IPA inlet ports after printing (model: +10 % CdA needs r_in × 1.053, +20 % × 1.105, +30 % × 1.155; the exit full angle falls from 112° to 110, 108 and 106°; `e5_coldflow_trim.csv`; the model over-predicts Cd, so this is a first step to be re-measured); (ii) route (b), Pc about 52.7 bar at ΔP/Pc 0.3 (5 bar margin; 56.8 bar at zero) ([open item 6](design-study.md)); (iii) re-print.
- **CdA above design (ΔP below 12 bar):** a series orifice plate upstream of the manifold takes the difference. Plate ΔP = 12 bar − 12 bar / ratio²; for ratio 1.05, 1.10, 1.20 the plate takes 1.1, 2.1, 3.7 bar (IPA circuit plate CdA 25, 19, 14 mm² total). Calibrate the plate on the same rig in series with the injector, and keep the swirler ΔP in the range the swirl theory was sized for: a swirler run at much less than 12 bar atomises less, and no held model says by how much.
- **Design choice for the print, for the team:** a plate can only add ΔP and ports can only be opened. Printing the IPA circuit slightly small (in r_in) and opening the ports to the measured CdA is therefore the only trim that works from either side. It needs a way to open 1.2 mm bores in IN718 after printing; whether the team can do that is not known to this study.
