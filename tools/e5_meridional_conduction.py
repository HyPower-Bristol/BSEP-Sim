# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Planar meridional conduction at the throat curve: does the tight downstream radius heat the wall? Liner + a homogenised channel layer
(conductivity k_rib*rib/pitch, volumetric sink h_c*perimeter/pitch area) + closeout. Steady, JPL median + 30 um layer, Haynes k."""
import sys;sys.path[:0]=['.','tools']
import warnings;warnings.filterwarnings('ignore')
import numpy as np,yaml
from skfem import *
from skfem.helpers import dot,grad
from bsep_sim.engine.analysis import analyze
from bsep_sim.engine.config import EngineConfig
def run(f):
    r=analyze(EngineConfig.model_validate(yaml.safe_load(open(f)))); q=r.circuits[0]; a=q['legs'][0].arrays(); ch=q['channels']; o=a['x'].argsort(); con=r.contour
    s=np.linspace(-.016,.016,321); rr=con.radius(s); t=np.gradient(np.c_[s,rr],axis=0); t/=np.linalg.norm(t,axis=1)[:,None]; nrm=np.c_[-t[:,1],t[:,0]]
    ys=np.r_[np.linspace(0,.8e-3,9),np.linspace(.8e-3,1.8e-3+1.5e-3,17)[1:]]   # liner, then channel layer 1.5 mm + closeout 1 mm
    m=MeshQuad1.init_tensor(np.arange(len(s),dtype=float),ys); P=np.array(m.p); i=P[0].astype(int); xy=np.c_[s[i],rr[i]]+nrm[i]*P[1][:,None]
    M=MeshQuad1(xy.T,m.t); depth=m.p[1]; xi=s[i]
    V=Basis(M,ElementQuad1()); D=V.interpolate(depth); X=V.interpolate(xi)
    inter=lambda k:(lambda x:np.interp(x,a['x'][o],a[k][o]))
    hc,Tb=inter('h_c'),inter('T_b'); w,b=1.5e-3,np.array([ch.section(v,float(con.radius(v)))[4] for v in a['x'][o]]); bf=lambda x:np.interp(x,a['x'][o],b)
    hot=M.facets_satisfying(lambda p:np.zeros(p.shape[1],bool)) if False else np.array([f for f in M.boundary_facets() if np.all(depth[M.facets[:,f]]<1e-9)])
    FB=FacetBasis(M,ElementQuad1(),facets=hot); floor=np.array([f for f in range(M.nfacets) if np.all(abs(depth[M.facets[:,f]]-.8e-3)<1e-9)]); FF=FacetBasis(M,ElementQuad1(),facets=floor)
    T=np.full(V.N,900.)
    for it in range(40):
        Tq=np.asarray(V.interpolate(T)); kq=np.vectorize(r.liner.conductivity)(Tq); Dq,Xq=np.asarray(D),np.asarray(X); bb=bf(Xq); lay=(Dq>.8e-3)&(Dq<2.3e-3); frac=np.where(lay,bb/(bb+w),1.)
        sink=np.where(lay,2*hc(Xq)/(bb+w),0.)
        K=BilinearForm(lambda u,v,e:e['k']*dot(grad(u),grad(v))+e['s']*u*v).assemble(V,k=kq*frac,s=sink)
        F=LinearForm(lambda v,e:e['s']*e['tb']*v).assemble(V,s=sink,tb=Tb(Xq))
        Th=np.asarray(FB.interpolate(T)); Xh=np.asarray(FB.interpolate(xi)); hg=np.vectorize(lambda x,t:r.gas.q(x,t)[0]/(r.gas.t0 if hasattr(r.gas,'t0') else r.gas.t_drive(x)) )(Xh,Th) if False else np.vectorize(lambda x,t:r.gas.q(x,t)[0])(Xh,Th)
        dq=(np.vectorize(lambda x,t:r.gas.q(x,t+5)[0])(Xh,Th)-hg)/5
        K=K+BilinearForm(lambda u,v,e:e['g']*u*v).assemble(FB,g=-dq); F=F+LinearForm(lambda v,e:e['q']*v).assemble(FB,q=hg-dq*Th)
        Xf=np.asarray(FF.interpolate(xi)); bb=bf(Xf); hf=hc(Xf)*w/(bb+w)
        K=K+BilinearForm(lambda u,v,e:e['h']*u*v).assemble(FF,h=hf); F=F+LinearForm(lambda v,e:e['h']*e['t']*v).assemble(FF,h=hf,t=Tb(Xf))
        Tn=solve(K,F); d=abs(Tn-T).max(); T=T+.7*(Tn-T)
        if d<.05: break
    h=np.where(depth<1e-9)[0]; hx=xi[h]; 
    print(f.split('2kN_')[1],'iters',it,[(v,round(float(np.interp(v*1e-3,hx[np.argsort(hx)],T[h][np.argsort(hx)])),0),round(float(np.interp(v*1e-3,a['x'][o],a['T_wg'][o])))) for v in (-8,-5,-3,-1,0,1,1.5,2,2.5,3,4,6,8)])
for f in ('configs/e5_60bar_2kN_65split_90bar.yaml','configs/e5_60bar_2kN_65split_90bar_r2.yaml'): run(f)
