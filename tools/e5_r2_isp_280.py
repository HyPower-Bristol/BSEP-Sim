# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sea-level Isp of the 280 mm design (2-D Euler, fine grid) for downstream throat curves 0.382 / 0.8 / 1.0 r_t and bell start angles 21-25 deg. data/e5/e5_r2_isp_280_fine.csv"""
import sys, warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path[:0]=[str(ROOT)]
warnings.filterwarnings('ignore')
import yaml, pandas as pd
G0=9.80665
def job(a):
    from bsep_sim.cfd import euler2d
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig
    r2,tn=a
    d=yaml.safe_load(open(ROOT/'configs/e5_60bar_2kN_design_280.yaml'))
    d['chamber'].update(r2_over_rt=r2, theta_n_deg=tn); d['chamber'].pop('lambda_div',None)
    c={k:v for k,v in d.items() if k not in ('losses','cooling','structures','deposit','gas_side','limits_profile','feed','injector','transient','limits')}
    try:
        res=analyze(EngineConfig.model_validate(c)); f=euler2d.from_engine(res, quality='fine')
    except Exception as e:
        return dict(r2=r2, theta_n=tn, flags=str(e)[:90])
    s=f.summary
    return dict(r2=r2, theta_n=tn, length_mm=1e3*float(res.contour.x[-1]), isp_sl=s['thrust_amb']/s['mdot']/G0)
if __name__=='__main__':
    jobs=[(r2,tn) for r2 in (0.382,0.8,1.0) for tn in (21.0,23.0,25.0)]
    with ProcessPoolExecutor(5) as ex: rows=list(ex.map(job,jobs))
    t=pd.DataFrame(rows); t.to_csv(ROOT/'data/e5/e5_r2_isp_280_fine.csv',index=False); print(t.round(3).to_string())
