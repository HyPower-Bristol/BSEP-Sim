# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""The 58 deg 60 bar engine fired at lower chamber pressure, same hardware (thrust iterated to hold r_t). See docs/e5/printable-channels.md."""
import warnings; warnings.filterwarnings("ignore")
import sys; sys.path[:0]=['.','tools']
import numpy as np
import compare_gas_side as cg, e5_survival_levers as L
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
from bsep_sim.heat import regen
T={g:L.ratio_table(g) for g in ('SST','SA')}
def mk(X,R):
    class G(cg._BG):
        def q(self,x,t):
            q,e=super().q(x,t); return q*float(np.interp(x/self.contour.r_t,X,R)),e
    return G
def go(pc,F,um,gas):
    d=L.build(60,1.5,58,um); d['operating']['pc']=pc*1e5; d['chamber']['thrust']=F
    regen.BartzGas=cg._BG if gas=='2.3x' else mk(*T[gas])
    try: return analyze(EngineConfig.model_validate(d),gas_scale=.247 if gas=='2.3x' else 1.0)
    finally: regen.BartzGas=cg._BG

def rung(pc):
    r0=go(60,2000.,0,'2.3x').contour.r_t; F=2000.*pc/60
    for _ in range(2):
        r=go(pc,F,0,'2.3x'); F*=(r0/r.contour.r_t)**2
    o=[]
    for um in (0,30):
        for g in ('2.3x','SST','SA'):
            try: o.append((g+('+P' if um else ''),round(float(go(pc,F,um,g).summary['T_wg_max']))))
            except Exception as e: o.append((g,repr(e)[:60]))
    return f"{pc} bar F {F:.0f} r_t {1e3*r.contour.r_t:.3f}/{1e3*r0:.3f} jacket out {r.circuits[0]['p_out']/1e5:.1f} {o}"
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(4) as ex:
        for l in ex.map(rung,(60,50,45,40)): print(l,flush=True)
