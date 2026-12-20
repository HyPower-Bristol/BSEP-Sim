# report.py: helix check before running (angles to the generatrix, path per meridian mm), final channel
import csv, numpy as np, mesh280 as m
c=[r for r in csv.DictReader(open('in/cases.csv')) if r['case']=='design280_r2_silica30'][0]; g=m.Geo(c,'geometry_280.csv'); x=np.arange(-24,22.001,.02); d=np.degrees; xq=(-20,-10,-3,0,10,20); R=[]
for lab,eta in (('hot_face',0.),('coolant_face',1.),('mid_height',1.5)):
    X,r=g.pos(np.full_like(x,eta),x); Xs=np.gradient(X,x); D=np.hypot(Xs,np.gradient(r,x)); t=r*g.at(g.dth,x); at=lambda v,q:np.interp(q,X,v); ds=np.hypot(D,t); S=np.r_[0,np.cumsum(.5*(ds[1:]+ds[:-1])*np.diff(x))]; i=(X>=-22.5)&(X<=20.5); pm=ds/D
    for q in xq: R.append([lab,q,'%.2f'%d(at(np.arctan(t/D),q)),'%.2f'%d(at(np.arctan(t/Xs),q)),'%.4f'%at(pm,q),'%.4f'%at(ds/Xs,q)])
    print('%-13s angle to generatrix '%lab+' '.join('%g:%.1f'%(q,d(at(np.arctan(t/D),q))) for q in xq)+' | path/meridian mm '+' '.join('%g:%.3f'%(q,at(pm,q)) for q in xq)+' | min %.4f max %.4f | total path -22.5..20.5 %.1f mm'%(pm[i].min(),pm[i].max(),at(S,20.5)-at(S,-22.5)))
w=csv.writer(open('helix_check.csv','w',newline='')); w.writerow(['line','x_mm','angle_to_generatrix_deg','angle_to_axis_deg','path_per_meridian_mm','path_per_axial_mm']); w.writerows(R)
# land (rib) thickness at the coolant face
D,rp,ps=g.metric(np.ones(6),np.array(xq,float)); print('rib thickness at coolant face, mm:',' '.join('%g:%.2f'%(q,2*g.th*r_*np.cos(p_)-1.5) for q,r_,p_ in zip(xq,rp,ps)))
