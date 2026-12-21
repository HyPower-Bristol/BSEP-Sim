# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
import json, os, numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import spsolve
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','abaqus','sector3d')+'/'
P=json.load(open(R+'params_tca_jpl_um30.json', encoding='utf-8')); S=json.load(open(R+'params_tca_branch_local.json', encoding='utf-8'))
kT=np.array([a for a,b in P['k']]); kv=np.array([b for a,b in P['k']])
pit=S['pitch_single']; w=S['width']; tl,hc_,clo=S['wall'],S['channel_height'],S['closeout']
hg,T0,Tb=S['h_g_eff']*float(os.environ.get('HGSCALE','1')),S['T0'],S['T_b']; hcool=S['h_c_vs_s']['h'][0]
d=0.04
nn=int(round(pit/2/d)); ny=int(round((tl+hc_+clo)/d))
n=(np.arange(nn)+0.5)*(pit/2)/nn; y=(np.arange(ny)+0.5)*(tl+hc_+clo)/ny
dn=(pit/2)/nn; dy=(tl+hc_+clo)/ny
N,Y=np.meshgrid(n,y,indexing='ij')
void=(N<w/2)&(Y>tl)&(Y<tl+hc_)
idx=-np.ones(N.shape,int); idx[~void]=np.arange((~void).sum()); m=(~void).sum()
T=np.full(m,900.)
for it in range(60):
    k=np.interp(T,kT,kv)
    rows=[];cols=[];vals=[];diag=np.zeros(m);rhs=np.zeros(m)
    def link(a,b,area,dist):
        ok=(a>=0)&(b>=0); i,j=a[ok],b[ok]
        c=2*k[i]*k[j]/(k[i]+k[j])*area/dist
        rows.extend([i,j]);cols.extend([j,i]);vals.extend([-c,-c]);np.add.at(diag,i,c);np.add.at(diag,j,c)
    link(idx[:-1],idx[1:],dy*1e-3,dn*1e-3)   # along n  (area dy, per unit s)
    link(idx[:,:-1],idx[:,1:],dn*1e-3,dy*1e-3)
    # film faces
    def film(i,area,h,Tinf,half):
        c=area/(1/h+half*1e-3/k[i]); np.add.at(diag,i,c); np.add.at(rhs,i,c*Tinf)
    film(idx[:,0],dn*1e-3,hg,T0,dy/2)
    # coolant faces: solid cell adjacent to void
    a=idx[:-1][...]; 
    # n-direction: solid at n index i, void at i+1
    A=idx[1:]; B=idx[:-1]; ok=(A>=0)&(B<0); film(A[ok],dy*1e-3,hcool,Tb,dn/2)
    A=idx[:,:-1]; B=idx[:,1:]; ok=(A>=0)&(B<0); film(A[ok],dn*1e-3,hcool,Tb,dy/2)
    A=idx[:,1:]; B=idx[:,:-1]; ok=(A>=0)&(B<0); film(A[ok],dn*1e-3,hcool,Tb,dy/2)
    M=sp.csr_matrix((np.concatenate(vals+[diag]),(np.concatenate(rows+[np.arange(m)]),np.concatenate(cols+[np.arange(m)]))),shape=(m,m))
    Tn=spsolve(M,rhs); 
    if abs(Tn-T).max()<0.01: T=Tn;break
    T=Tn
F=np.full(N.shape,np.nan);F[~void]=T
hot=F[:,0]
print('hot-face cell-centre T: max %.1f at n=%.2f; centre-of-channel %.1f; min %.1f'%(np.nanmax(hot),n[np.nanargmax(hot)],hot[0],np.nanmin(hot)))
# extrapolate to the face
kk=np.interp(hot,kT,kv); q=hg*(T0-hot)/(1+hg*dy/2*1e-3/kk) ; Tw=hot+q*dy/2*1e-3/kk
print('face temp max %.1f, channel centre %.1f'%(Tw.max(),Tw[0]))
print('iterations',it, 'k at 1000K', np.interp(1000,kT,kv))
qin=(hg*(T0-Tw)).sum()*dn*1e-3
print('qin per half cell W/m',qin)
iy=int(round(tl/dy))
def colmean(i,y0,y1):
    a=int(round(y0/dy)); b=int(round(y1/dy)); return np.nanmean(F[i,a:b])
for lab,i in (('channel centre',0),('rib centre',nn-1)):
    print(lab,'liner mean %.1f hot %.1f liner cold face %.1f'%(colmean(i,0,tl),F[i,0],F[i,iy-1]))
rib=F[int(round((w/2+0.3)/dn)):,int(round(tl/dy)):int(round((tl+hc_)/dy))]
print('rib mean (channel-height band) %.1f'%np.nanmean(rib))
print('closeout mean %.1f'%np.nanmean(F[:,int(round((tl+hc_)/dy)):]))
print('structure (rib band + closeout) mean %.1f'%np.nanmean(F[:,int(round(tl/dy)):]))
