# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Liner stress screen against the floor thickness (docs/e5/channel-floor.md): the design's own station screen (bsep_sim.structures.station,
the clamped-clamped ligament beam + thermal gradient + closeout mismatch, as in the design run) with the liner thickness replaced by a
uniform t at every station. The through-liner temperature drop scales with t at the march's heat flux and hot-wall temperature (a thinner
liner would run cooler at the wall, not taken: conservative). The ligament's root sits at the channel edge, so the edge thickness is
the one that matters for the root stress; the mid-span value uses the centre thickness (stress at both is in the output of wall_stress).
Usage: python tools/e5_channel_floor_stress.py -> data/e5/e5_channel_floor_stress.csv"""
import dataclasses
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from bsep_sim.engine import analysis as an  # noqa: E402
from bsep_sim.engine.config import EngineConfig  # noqa: E402
from bsep_sim.structures import station as stn  # noqa: E402


def main():
    res = an.analyze(EngineConfig.model_validate(yaml.safe_load(open(ROOT / "configs/e5_60bar_2kN_design.yaml"))))
    s = res.config.structures
    pg = an.gas_static_pressure(res)
    from bsep_sim.materials import registry
    mat = registry.structural(res.config.liner)
    if mat is not None:                                              # the branch analysis._structures takes
        mat.reset()
        cond = dict(tensile_condition=res.config.liner, modulus_condition=res.config.liner, expansion_condition=res.config.liner,
                    skip_life_without_ra=True, allow_extrapolation=True)
    else:
        cond = dict(tensile_condition=s.tensile_condition, modulus_condition=s.modulus_condition, expansion_condition=s.expansion_condition,
                    skip_life_without_ra=s.skip_life_without_ra, allow_extrapolation=False)
    ch = res.circuits[0]["channels"]
    leg = res.circuits[0]["legs"][0]
    t0 = 0.8e-3
    rows = []
    for t in (0.80, 0.78, 0.75, 0.73, 0.70, 0.63, 0.55, 0.53, 0.90):
        k = t * 1e-3 / t0
        legk = dataclasses.replace(leg, T_wc=list(np.asarray(leg.T_wg) - (np.asarray(leg.T_wg) - np.asarray(leg.T_wc)) * k))
        chk = dataclasses.replace(ch, wall=lambda x, tt=t * 1e-3: tt)
        st = stn.assess_stations(legk, chk, res.contour, pg, T_start=s.T_start, RA_pct=s.RA_pct, t_closeout=s.closeout_thickness, **cond)
        stn.summary(st, s.required_cycles)
        for name, i in (("throat", int(np.argmin([abs(r.x) for r in st]))), ("max dp", int(np.argmax([r.dp for r in st]))),
                        ("peak T_wg", int(np.argmax([r.T_wg for r in st])))):
            w = st[i].stress
            rows.append(dict(station=name, x_mm=1e3 * st[i].x, t_liner_mm=t, dp_MPa=st[i].dp / 1e6, T_wg=st[i].T_wg,
                             bend_root_MPa=w.sigma_bend_root / 1e6, bend_mid_MPa=w.sigma_bend_mid / 1e6, thermal_MPa=w.sigma_thermal / 1e6,
                             vm_hot_root_MPa=w.vm["hot_root"] / 1e6, vm_cold_root_MPa=w.vm["cold_root"] / 1e6, sf_yield=w.sf_yield,
                             shakedown_ratio=st[i].shakedown_ratio, melan_hot=w.melan_hot))
        print(t, flush=True)
    pd.DataFrame(rows).to_csv(ROOT / "data/e5/e5_channel_floor_stress.csv", index=False)


if __name__ == "__main__":
    main()
