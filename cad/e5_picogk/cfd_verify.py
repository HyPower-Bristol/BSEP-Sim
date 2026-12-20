import json,math,sys
import numpy as np,trimesh
from pathlib import Path
opt=sys.argv[1]; root=Path(sys.argv[2])
P=json.load(open(Path(__file__).parent/'params'/f'{opt}.json')); pr=P['profile']; z=np.arange(len(pr['r_hot']))*pr['dz']
m=json.load(open(root/'cfd_manifest.json'))
w=P['channel']['width_normal']; fil=P['channel']['fillet']; c65=math.cos(math.radians(P['helix_deg']))
tear=P['swept']['roof']=='teardrop'; T=math.tan(math.radians(P['swept']['tear_deg']))
res={}
for d,k in (('inlet','channel_outlet'),('head','head_channel_inlet')):
    dm=m['domains'][d]; zc=dm['z_cut_mm']
    h=float(np.interp(zc,z,np.array(pr['r_top'])-np.array(pr['r_floor'])))
    if tear:
        hh,hw=0.5*h,0.5*w; pts=np.array([(-hh,-hw),(hh,-hw),(hh,hw-0.5*hh*T),(0,hw+0.5*hh*T),(-hh,hw-0.5*hh*T)]); x,y=pts[:,0],pts[:,1]
        an=0.5*abs(np.sum(x*np.roll(y,-1)-np.roll(x,-1)*y))
    else:
        rc=min(fil,0.45*min(h,w)); an=w*h-(4-math.pi)*rc*rc
    nom=an/c65; ar=[c['area_mm2'] for c in dm['channels']]
    wt=[trimesh.load(root/dtag/f).is_watertight for dtag,f in (('in' if d=='inlet' else 'head',('in_all.stl' if d=='inlet' else 'head_all.stl')),)]
    res[d]=dict(z_cut=zc,h_mm=round(h,3),nominal_cut_area_mm2=round(nom,3),measured_min=min(ar),measured_max=max(ar),dev_pct=[round((min(ar)/nom-1)*100,2),round((max(ar)/nom-1)*100,2)],n_faces=len(ar),domain_watertight=dm['watertight'],all_stl_watertight=wt[0],volume_cm3=dm['volume_cm3'])
    print(d,res[d])
ring=m['ring']; print('design ring area',ring['inlet']['area'],ring['head']['area'])
json.dump(res,open(root/'cfd_verify.json','w'),indent=1)
