# Engine sequence API: transient and manifold

!!! note "Status, 2026-12-17"
    `configs/e5_60bar_2kN_sequence.yaml` is the first 60 bar design with a transient and a manifold block. The current design, `configs/e5_60bar_2kN_design.yaml`, has a transient block but no manifold block (it carries the predicted ring loss as `feed.dp_lines_fuel`); re-baselining start-up and shutdown for it is item A9 on the GitHub issue tracker.

Two verified component models, run from the engine YAML like everything else. Code: `bsep_sim/engine/config.py` (`Transient`, `Manifold`), `bsep_sim/engine/analysis.py` (`transient`, `_manifolds`), `bsep_sim/engine/io.py` (`write_transient`), `bsep_sim/cli.py`. Physics: `docs/models/transient-regen.md`, `docs/verification/manifold-distribution.md`. Example: `configs/e5_60bar_2kN_sequence.yaml`.

```bash
bsep run configs/e5_60bar_2kN_sequence.yaml          # manifold block is part of analyze()
bsep transient configs/e5_60bar_2kN_sequence.yaml -o runs/e5_seq
bsep verify [ARGS...]                                # bsep_sim.validation.registry.main(ARGS)
```

```python
from bsep_sim.engine import io, analysis
res = analysis.analyze(io.load("configs/e5_60bar_2kN_sequence.yaml"))
run = analysis.transient(res)        # TransientRun: result, summary, flags, inputs
io.write_transient(run, "runs/e5_seq")
```

## Config blocks

**`transient`** (engine level; acts on cooling circuit 0, IPA, single pass).

| Field | Default | Meaning |
|---|---|---|
| `profile` | `ramp` | `ramp`, `ael` or `table` |
| `ox_lead`, `pc_ramp`, `burn`, `shutdown_ramp`, `fuel_lag`, `t_after` | 0.5, 0.25, 5.0, 0.1, 0.0, 6.0 s | ramp: oxidiser rises 0 to 1 over `pc_ramp` starting `ox_lead` before t = 0; Pc and fuel (coolant) flow rise over [0, `pc_ramp`]; hold to `burn`; Pc and oxidiser fall over `shutdown_ramp`; coolant flow is held at nominal `fuel_lag` after Pc passes below 50 % and then falls the same way. `t_after` is simulated after cut-off (both profiles) |
| `ael_file`, `channels`, `burn` | none, PTX101 / M730 / M801 / PTX105 | ael: HDF5 file read with `AELFile`. Pc, fuel and oxidiser flow channels, each divided by its own mean over 2.0-4.5 s after Pc first exceeds 5 (channel units). `burn` (optional) holds the steady part so cut-off is at `burn` s; shorter than measured raises |
| `table`, `table_file` | none | table: your own time table, exactly one of the two (below). `burn` is not used: cut-off is where Pc falls below 50 % |
| `n_stations`, `n_liner`, `re_turb` | 40, 5, 1e4 | `TransientCircuit` discretisation |
| `closeout_thickness` | none | m; falls back to `structures.closeout_thickness`, else an error |

Outlet pressure, both profiles: p_out = Pc(t) + dp_inj (mdot/mdot0)², floored at `p_hold` (default 1 atm; higher = a back-pressure element at the jacket outlet, flagged, relief behaviour not modelled; `bsep shutdown` sweeps it with `fuel_lag`, see [design report](design-report.md)), with dp_inj the steady jacket-outlet pressure minus Pc (injector dP plus any orifice). The AEL injector-pressure channel (`channels.inj_p`) is not read, so start-up does not depend on another stand's plumbing.

**`cooling[i].manifold`** (single-pass circuits only): `inlet_area`, `outlet_area` (m²), `inlet_dh`, `outlet_dh` (m, default √area), `ports_in`, `ports_out` (1), `port_offset_deg` (0), `gammas` ([0, 1], tee momentum-recovery bracket, all run), `K_in` 0.5, `K_out` 1.0, `roughness` 0. Ring radius is the jacket radius at that end (hot wall, liner, channel height, closeout if `structures.closeout_thickness` is set, plus half the header); ring properties are the coolant state at that end.

### User-drawn profile (`profile: table`)

Code: `bsep_sim/engine/profile.py`; the transient only sees fractions of the nominal Pc and flows, so a table is applied exactly as
the `ael` profile is. Columns against time `t` (s), any of `pc`, `fuel`, `ox` (fractions of nominal) or `pc_bar`, `fuel_kg_s`, `ox_kg_s`
(absolute, divided by this engine's nominal values); aliases `time`, `pc_n`, `fuel_mdot`, `ox_mdot`. `t` must increase strictly, values
must be finite and not below -0.1 of nominal (the measured AEL channels dip a few percent below zero after normalising; the transient treats negatives as zero), one column per quantity. Inline as `table: {t: [...], pc: [...]}` or as a CSV (header row, `#` comments)
named in `table_file`. Missing columns follow one stated rule, quasi-steady at the nominal O/F with c* held, and the transient flags say
which was applied: only `pc` -> both flows follow it; flows without `pc` -> Pc follows the total-flow fraction; one flow missing beside
`pc` -> it follows `pc`. Time zero and the first row are yours and the circuit starts at the inlet temperature at the first time. The table is
linear between rows and resampled to the 5 ms profile grid (a table already on that grid is used as it is). The run needs Pc to reach 90 % of
nominal; cut-off for `t_after` and the post-cut-off summary keys is where Pc last falls below 50 %.

```bash
bsep transient CFG --profile start.csv            # keeps the config's other transient settings, replaces its profile
```

Identity with the built-in profiles (`tests/test_sim_extra.py`): the `ramp` profile written out with `profile.to_csv` and read back as a
table gives a bit-identical summary, temperature, pressure, flux and input arrays; the same for the `ael` profile (E5, 12 stations). The
server task `transient_profile` parses an uploaded CSV (`csv` text or `columns`), returns the checked columns, and with `run: true` also
runs the transient on it (`n_stations`, `t_after`, `p_hold_bar` optional) and returns the `transient` task's output. `analysis.transient(res, tcfg,
keep_nodes=True)` additionally keeps the liner node temperatures (`result.T_nodes`, hot face first) for [thermocouple](thermocouple.md) readings; off, the
results are unchanged.

## Outputs

`analyze()` with a manifold adds to `res.summary`: `manifold_min_over_mean`, `manifold_max_over_mean` (worst over gammas), `manifold_dp_entry_exit_bar` (mean branch dp beyond the channel's own: K_in, K_out and header losses; worst gamma), `manifold_dT_wg_K` (hot-wall rise of the starved channel). The dp is added to the feed budget (`fuel_p_required`, `fuel_p_margin`). A flag is raised when (max - min)/mean exceeds 5 %.

`transient()` returns `TransientRun`. `summary` keys: `t_Twg95_s`, `Twg_peak_K`, `Twg_steady_K`, `Twg_overshoot_K`, `t_Tout95_s`, `Tout_steady_K`, `closeout_mismatch_peak_K`, `closeout_mismatch_steady_K`, `superheat_time_s`, `bulk_boiling_t_s` (nan if none), `post_cutoff_Twc_max_K`, `post_cutoff_Tb_max_K`. Times are from t = 0 (start of the Pc rise; first Pc > 5 for AEL). "Steady" is a regen march on the transient's own stations; 95 % times are of the rise from the initial temperature; `Twg_overshoot_K` is the firing peak minus steady, floored at zero; mismatch is max over stations of the liner mean minus closeout temperature. `inputs` holds `t`, `pc_n`, `mdot`, `p_out`, `of` on `result.t`. `io.write_transient` writes `transient.csv`, `transient_summary.json`, `transient_flags.txt`.

## Stated limits

- Gas side: Bartz h scaled as (Pc_n c*_ss / c*(O/F))^0.8 at fixed geometry, T0 = Tc(O/F) eta_c*² from CEA at the design Pc; no heat below 10 % Pc, smoothstep to full over 10-20 % (numerical). The scaling and the start-up sequence are assumptions: every transient run is flagged UNVALIDATED against measured temperatures.
- The ramp is a simple assumed sequence; the AEL profile assumes this engine's start matches that stand and control.
- No boiling model: `BULK BOILING` and `WALL SUPERHEAT` flags mark where results stop being valid (post-cut-off soak-back of stagnant IPA does so at E5 conditions).
- IPA coolant, single-pass circuits, no film. CuCrZr liners use OFHC copper c_p (Chen 2023) and density 8900 as a flagged proxy; liners other than IN718 and CuCrZr raise (no c_p source held).
- Manifold: 1-D ring network, gamma is a bracket not an uncertainty. Swirl, port jets, header curvature, inter-channel conduction (starved dT is an upper bound) are not modelled; the channel curve is the march at 0.6-1.4 flow factors (end-point power law outside, T_wg held, flagged). Port-to-ring losses are in the branch flows, not in the budgeted dp. Not cross-checked by CFD or test: UNVALIDATED. The transient does not see the manifold maldistribution.
