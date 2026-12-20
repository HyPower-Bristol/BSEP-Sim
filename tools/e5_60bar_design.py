# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""E5 at the design targets: IN718, 60 bar, ~2 kN, liner 0.8 mm, 1.5 x 1.5 mm channels, no film.

Hardware is the stage D layout that is feed-feasible at 2 kN / 60 bar (tools/e5_stage_d_highpc.py, grid thrust60):
1 pass IPA counterflow, 65 deg helix, constant 1.5 mm normal channel width, 1.5 mm tall at the throat growing to 3 mm
off the throat, 1.1 mm normal rib, R1 4 r_t, 85 % bell, eta_c* 0.94, injector dP/Pc 0.2 (the AEL 81 bar fuel
delivery cannot supply 0.6 at 60 bar).

Grids (data/e5/e5_60bar_<grid>.csv):
  pred   ratio 1 (the model as built): Pc 20-60 bar x O/F 1.2-1.75. This is the prediction.
  band   O/F 1.5, Pc 20-60 bar x gas-side scale s = 0.15-0.77 on the Bartz constant. Post-processed into
         data/e5/e5_60bar_residual.csv: for each Pc, s is chosen so that the predicted jacket coolant rise falls by the
         held-out residual measured on the R2S 2026 fires (pred/meas coolant rise 3.1, 2.3, 1.5, 1.3;
         docs/data/r2s26-blind-regen.md), i.e. the residual is matched in the quantity it was measured in, and T_wg max
         is read at that s. A uniform scale along the wall is assumed; CR-171714 says Bartz over-predicts more away
         from the throat, so the throat values are optimistic. It is a residual band, not a correction.
  levers liner 0.5 / 0.6 mm (below the 0.8 mm limit) and O/F 1.2, each across the residual band: the price of
         the limits, not candidate designs.
  thrust 60 bar, O/F 1.5, thrust 1.5-8 kN x layouts (1 pass 30/45/55/65 deg, 2 pass 40/50 deg) x gas-side scale
         1.0-0.15. Post-processed into data/e5/e5_60bar_thrust_summary.csv: per thrust, the best feed-feasible layout
         as built, at the 2026 residuals (matched in coolant rise) and the residual needed for T_wg <= 1033 K.
  haynes the released hardware at 40/50/60 bar x gas-side scale 1.0-0.15 with the Haynes H-3055D wrought conditions
         (liner conductivity to 1273 K, expansion to 1173 K, plate tensile to 1255 K; no RA, so LCF is not assessed)
         and the structures screen; residuals matched in coolant rise as for `band`.
         -> data/e5/e5_60bar_haynes.csv, e5_60bar_haynes_residual.csv
  ladder ONE piece of hardware (throat and channels of the 60 bar / 2 kN design) fired at Pc 20-60 bar x the same
         ratios plus 1.0: the hot-fire step-up gate. Injector dP scales with flow^2 (dP/Pc = 0.2 Pc/60 bar at fixed
         O/F); a removable fuel orifice holds the jacket outlet >= 52 bar (IPA critical 47.6 bar).
  design writes configs/e5_60bar_2kN.yaml, runs/e5_60bar_2kN/ and data/e5/design_point_60bar.json (injector input).
"""
import copy
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import pandas as pd

from e5_stage_d_highpc import make_config, run_case

JACKET_OUT_MIN = 52e5

BASE = dict(thrust=2e3, wall=0.8e-3, w_n=1.5e-3, h=1.5e-3, h_far=3.0e-3, constant_width=True, helix=65.0, passes=1, l_star=1.2, contraction=5.0)
# L* 1.2 m / CR 5 baseline (L* >= 1.2 m; CR 5 best inside the AEL delivery, e5_geometry_summary_lstar12.csv);
# the earlier L* 0.80 m / CR 6.17 baseline is configs/e5_60bar_2kN_lstar08.yaml, data/e5/lstar08/. The thrust grid is not re-run.
PCS = (20, 30, 40, 50, 60)


def grid(name):
    if name == "pred":
        return [dict(BASE, pc_bar=P, of=of) for P in PCS for of in (1.2, 1.35, 1.5, 1.75)]
    if name == "band":
        return [dict(BASE, pc_bar=P, of=1.5, ratio=r) for P in PCS for r in (0.15, 0.2, 0.32, 0.5, 0.77)]
    if name == "levers":          # what the limits cost: liner below 0.8 mm, O/F 1.2 (each with the residual band)
        return ([dict(BASE, pc_bar=P, of=1.5, wall=t, ratio=r) for P in (40, 60) for t in (0.5e-3, 0.6e-3)
                 for r in (1.0, 0.5, 0.32)]
                + [dict(BASE, pc_bar=P, of=1.2, ratio=r) for P in (40, 50, 60) for r in (0.5, 0.32)])
    if name == "thrust":
        return [dict(BASE, pc_bar=60, of=1.5, thrust=F, helix=hx, passes=n, ratio=r)
                for F in (1.5e3, 2e3, 3e3, 4e3, 6e3, 8e3)
                for hx, n in ((30.0, 1), (45.0, 1), (55.0, 1), (65.0, 1), (40.0, 2), (50.0, 2))
                for r in (1.0, 0.77, 0.5, 0.32, 0.2, 0.15)]
    raise ValueError(name)


def thrust_summary():
    import numpy as np
    d = pd.read_csv(ROOT / "data/e5/e5_60bar_thrust.csv")
    d = d[d.error.isna() | (d.error == "")]
    rows = []
    for (F, hx, n), g in d.groupby(["thrust", "helix", "passes"]):
        g = g.sort_values("ratio")
        if len(g) < 6 or (g.fuel_p_margin < 0).any():
            continue
        r, Tw, dT = g.ratio.values, g.T_wg_max.values, (g.c0_IPA_T_out - 293.15).values
        frac = dT / dT[-1]
        row = dict(thrust=F, helix=hx, passes=n, n_channels=int(g.n_channels.iloc[0]), mdot_fuel=g.mdot_fuel.iloc[0],
                   fuel_p_margin_bar=g.fuel_p_margin.iloc[-1] / 1e5, jacket_dp_bar=g.c0_IPA_dp.iloc[-1] / 1e5,
                   u_max=g.u_max.iloc[-1], T_wg_built=Tw[-1], T_wc_built=g.T_wc_max.iloc[-1])
        for k in RESIDUALS:
            row[f"T_wg_at_{k}x"] = float(np.interp(np.interp(1 / k, frac, r), r, Tw))
        s_req = float(np.interp(1033.0, Tw, r))
        row["needed_for_1033K"] = float(dT[-1] / np.interp(s_req, r, dT))
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "data/e5/e5_60bar_thrust_layouts.csv", index=False)
    best = df.loc[df.groupby("thrust").needed_for_1033K.idxmin()].sort_values("thrust")
    best.to_csv(ROOT / "data/e5/e5_60bar_thrust_summary.csv", index=False)
    print(df.sort_values(["thrust", "needed_for_1033K"]).round(2).to_string())
    print(best.round(2).to_string())


RESIDUALS = (3.1, 2.3, 1.5, 1.3)      # pred/meas coolant rise on the R2S 2026 fires (nominal max, nominal min, IPSA 103, Glasgow)


def residual_map():
    import numpy as np
    p = pd.read_csv(ROOT / "data/e5/e5_60bar_pred.csv")
    b = pd.read_csv(ROOT / "data/e5/e5_60bar_band.csv")
    d = pd.concat([b, p[p["of"] == 1.5].assign(ratio=1.0)])
    rows = []
    for P, g in d.groupby("pc_bar"):
        g = g.sort_values("ratio")
        dT = (g.c0_IPA_T_out - 293.15).values
        frac = dT / dT[-1]                                  # coolant rise relative to the model as built
        for k in RESIDUALS:
            s = float(np.interp(1 / k, frac, g.ratio.values))
            rows.append(dict(pc_bar=P, pred_over_meas=k, gas_scale=s,
                             T_wg_max=float(np.interp(s, g.ratio.values, g.T_wg_max.values)),
                             T_wc_max=float(np.interp(s, g.ratio.values, g.T_wc_max.values)),
                             dT_coolant=float(np.interp(s, g.ratio.values, dT))))
        rows.append(dict(pc_bar=P, pred_over_meas=1.0, gas_scale=1.0, T_wg_max=float(g.T_wg_max.values[-1]),
                         T_wc_max=float(g.T_wc_max.values[-1]), dT_coolant=float(dT[-1])))
        s_req = float(np.interp(1033.0, g.T_wg_max.values, g.ratio.values))
        rows.append(dict(pc_bar=P, pred_over_meas=float(dT[-1] / np.interp(s_req, g.ratio.values, dT)),
                         gas_scale=s_req, T_wg_max=1033.0, note="needed for T_wg <= 1033 K",
                         dT_coolant=float(np.interp(s_req, g.ratio.values, dT))))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "data/e5/e5_60bar_residual.csv", index=False)
    print(df.round(3).to_string())


DESIGN = dict(thrust=2e3, helix=65.0, passes=1)      # the released point (thrust study: e5_60bar_thrust_summary.csv)
NAME = "e5_60bar_2kN"


def design_dict(n_stations=150):
    d = make_config(pc_bar=60, of=1.5, dp_inj=0.2, n_stations=n_stations, **dict(BASE, **DESIGN))
    d["name"] = NAME
    d["injector"] = dict(n_elements=4, t_post=0.5e-3)      # as configs/e5_60bar_2kN.yaml (software-audit session); open item 6
    return d


def export_channels(res, out):
    """CAD table: hot-wall contour, liner, channel section (normal to the channel) and helix at every contour station."""
    import math
    con, ch = res.contour, res.channels
    rows = []
    for x, r in zip(con.x.tolist(), con.r.tolist()):
        w, h, t = ch.width(x), ch.height(x), ch.wall(x)
        pitch = 2 * math.pi * (r + t) / ch.n_wall
        c = 1.0 / ch.path_factor(x)
        rows.append(dict(x_m=x, r_hot_m=r, liner_m=t, r_channel_floor_m=r + t, r_channel_top_m=r + t + h,
                         channel_height_m=h, width_circ_m=w, width_normal_m=w * c, rib_normal_m=(pitch - w) * c,
                         pitch_circ_m=pitch, helix_deg=math.degrees(ch.helix(x)) if ch.helix else 0.0))
    pd.DataFrame(rows).to_csv(out / "channels.csv", index=False)


def ladder_case(args):
    d, ratio = args
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.heat import bartz
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    bartz.C_BARTZ_1957 = 0.026 * ratio
    r = analyze(EngineConfig.model_validate(d))
    s = r.summary
    keep = ("thrust_sl", "isp_sl_div", "mdot", "mdot_fuel", "T_wg_max", "T_wc_max", "q_max", "c0_IPA_Q", "c0_IPA_T_out",
            "c0_IPA_p_out", "c0_IPA_dp", "fuel_p_margin")
    return dict(pc_bar=d["operating"]["pc"] / 1e5, ratio=ratio, dp_inj_over_pc=d["feed"]["dp_inj_over_pc_fuel"],
                dp_orifice_fuel=d["feed"]["dp_orifice_fuel"], **{k: float(s[k]) for k in keep if k in s})


def run_design():
    import yaml
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    d = design_dict()
    d["structures"] = dict(HAYNES_STRUCT)
    d["transient"] = dict(profile="ael", ael_file="data/r2s_drive/R2S-26/test_data/20260707_AEL_J1_IPSA/20260707-102.h5")
    yaml.safe_dump(d, open(ROOT / f"configs/{NAME}.yaml", "w"), sort_keys=False)
    res = analyze(EngineConfig.model_validate(d))
    export_channels(res, io.write_run(res, ROOT / f"runs/{NAME}"))
    s = res.summary
    print({k: round(float(v), 4) for k, v in s.items() if isinstance(v, float)})
    for f in res.flags:
        print(" -", f[:220])
    dp = dict(source=f"runs/{NAME} (configs/{NAME}.yaml)", pc=d["operating"]["pc"], of=1.5,
              eps=d["chamber"]["eps"], mdot_ox=float(s["mdot_ox"]), mdot_fuel=float(s["mdot_fuel"]),
              dp_inj_over_pc_ox=0.2, dp_inj_over_pc_fuel=0.2, T_ox_inj=90.17, T_fuel_inj=float(s["c0_IPA_T_out"]))
    (ROOT / "data/e5/design_point_60bar.json").write_text(json.dumps(dp, indent=2))
    return res


HAYNES_STRUCT = dict(tensile_condition="wrought_Haynes_plate", modulus_condition="wrought_SM_T4",
                     expansion_condition="wrought_Haynes", skip_life_without_ra=True,
                     closeout_thickness=1.0e-3)   # closeout 1.0 mm: assumption (not yet set by the CAD)


def haynes_case(args):
    d, ratio = args
    import warnings
    warnings.filterwarnings("ignore")
    from bsep_sim.heat import bartz
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    bartz.C_BARTZ_1957 = 0.026 * ratio
    r = analyze(EngineConfig.model_validate(d))
    s = r.summary
    keep = ("thrust_sl", "T_wg_max", "T_wc_max", "q_max", "c0_IPA_Q", "c0_IPA_T_out", "fuel_p_margin", "structures_ok",
            "min_sf_yield", "x_min_sf_yield", "min_sf_yield_tube", "min_sf_rib", "max_shakedown_ratio", "max_melan_hot")
    row = dict(pc_bar=d["operating"]["pc"] / 1e5, ratio=ratio, **{k: float(s[k]) for k in keep if k in s})
    row["flags"] = " | ".join(f[:200] for f in r.flags if f.startswith(("STRUCT", "liner")))
    return row


def run_haynes(r_t):
    import numpy as np
    d0 = design_dict(n_stations=60)
    d0["liner"] = "IN718_wrought_Haynes"
    d0["structures"] = dict(HAYNES_STRUCT)
    cases = []
    for P in (40, 50, 60):
        d = copy.deepcopy(d0)
        d["chamber"]["thrust"] = None
        d["chamber"]["r_t"] = r_t
        d["operating"]["pc"] = P * 1e5
        dp = 0.2 * P / 60
        d["feed"].update(dp_inj_over_pc_fuel=dp, dp_inj_over_pc_ox=dp,
                         dp_orifice_fuel=max(0.0, JACKET_OUT_MIN - P * 1e5 * (1 + dp)))
        cases += [(d, r) for r in (1.0, 0.77, 0.5, 0.32, 0.2, 0.15)]
    with ProcessPoolExecutor(8) as ex:
        df = pd.DataFrame(list(ex.map(haynes_case, cases)))
    df.to_csv(ROOT / "data/e5/e5_60bar_haynes.csv", index=False)
    rows = []
    cols = ("T_wg_max", "T_wc_max", "min_sf_yield", "min_sf_yield_tube", "min_sf_rib", "max_shakedown_ratio", "max_melan_hot")
    for P, g in df.groupby("pc_bar"):
        g = g.sort_values("ratio")
        r, dT = g.ratio.values, (g.c0_IPA_T_out - 293.15).values
        for k in (1.0, *RESIDUALS):
            s_ = float(np.interp(1 / k, dT / dT[-1], r))
            row = dict(pc_bar=P, pred_over_meas=k, gas_scale=s_)
            for c in cols:                    # interpolate only between computed points (screen stops outside tables)
                v = g[c].values if c in g else np.full(len(r), np.nan)
                ok = np.isfinite(v)
                row[c] = (float(np.interp(s_, r[ok], v[ok])) if ok.sum() >= 2 and r[ok][0] <= s_ <= r[ok][-1]
                          else float("nan"))
            rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "data/e5/e5_60bar_haynes_residual.csv", index=False)
    print(df.drop(columns=["flags"]).round(3).to_string())
    print(out.round(3).to_string())
    print(df["flags"].drop_duplicates().to_string())


def run_ladder(r_t):
    d0 = design_dict(n_stations=60)
    cases = []
    for P in PCS:
        d = copy.deepcopy(d0)
        d["name"] = f"{NAME}_at_{P}bar"
        d["chamber"]["thrust"] = None
        d["chamber"]["r_t"] = r_t
        d["operating"]["pc"] = P * 1e5
        dp = 0.2 * P / 60
        d["feed"].update(dp_inj_over_pc_fuel=dp, dp_inj_over_pc_ox=dp,
                         dp_orifice_fuel=max(0.0, JACKET_OUT_MIN - P * 1e5 * (1 + dp)))
        cases += [(d, r) for r in (1.0, 0.77, 0.5, 0.32, 0.2, 0.15)]
    with ProcessPoolExecutor(8) as ex:
        df = pd.DataFrame(list(ex.map(ladder_case, cases)))
    df.to_csv(ROOT / "data/e5/e5_60bar_ladder.csv", index=False)
    print(df.round(3).to_string())


def main(names=("pred", "band")):
    if names == ("residual",):
        return residual_map()
    if names == ("thrust_summary",):
        return thrust_summary()
    if {"design", "ladder", "haynes"} & set(names):
        res = run_design()
        if "ladder" in names:
            run_ladder(res.summary["r_t_mm"] / 1e3)
        if "haynes" in names:
            run_haynes(res.summary["r_t_mm"] / 1e3)
        names = tuple(n for n in names if n not in ("design", "ladder", "haynes"))
    for name in names:
        with ProcessPoolExecutor(8) as ex:
            rows = list(ex.map(run_case, grid(name)))
        df = pd.DataFrame(rows)
        df.to_csv(ROOT / f"data/e5/e5_60bar_{name}.csv", index=False)
        cols = [c for c in ("pc_bar", "of", "wall", "ratio", "isp_sl_div", "mdot_fuel", "T_wg_max", "T_wc_max", "q_max",
                            "u_max", "c0_IPA_dp", "c0_IPA_T_out", "fuel_p_margin", "error") if c in df]
        print(name)
        print(df[cols].round(3).to_string())
        if name == "band":
            residual_map()
        if name == "thrust":
            thrust_summary()


if __name__ == "__main__":
    main(tuple(sys.argv[1:]) or ("pred", "band"))
