# solidflux.py <case dir> <time>: heat crossing each solid boundary as the solver sees it (k(Tw)*(Tw-Tcell)/normal distance), total and near the throat
import sys, os, re, numpy as np
C=os.path.expanduser('<case-dir>/cht/'+sys.argv[1]); t=sys.argv[2]
def body(p):
    s=open(p,'rb').read(); i=s.index(b'\n(',s.index(b'FoamFile')); return s[i+2:s.rindex(b')')], s
def mesh(reg):
    M=C+'/constant/%s/polyMesh/'%reg
    P=np.array(body(M+'points')[0].replace(b'(',b' ').replace(b')',b' ').split(),float).reshape(-1,3)
    F=[np.array(l[l.index(b'(')+1:l.index(b')')].split(),int) for l in body(M+'faces')[0].split(b'\n') if b'(' in l]
    o=np.array(body(M+'owner')[0].split(),int); n=np.array(body(M+'neighbour')[0].split(),int)
    b=open(M+'boundary').read(); pt={m[0]:(int(m[2]),int(m[1])) for m in re.findall(r'(\w+)\s*\{[^}]*?nFaces\s+(\d+);\s*startFace\s+(\d+);',b)}
    nf=len(F); Cf=np.zeros((nf,3)); Sf=np.zeros((nf,3)); L=np.array([len(f) for f in F])
    for k in np.unique(L):
        I=np.where(L==k)[0]; Q=P[np.array([F[i] for i in I])]
        if k==3: Cf[I]=Q.mean(1); Sf[I]=.5*np.cross(Q[:,1]-Q[:,0],Q[:,2]-Q[:,0]); continue
        c=Q.mean(1); R=np.roll(Q,-1,1); N=np.cross(R-Q,c[:,None]-Q); sN=N.sum(1); a=(N*(sN/np.linalg.norm(sN,axis=1)[:,None])[:,None]).sum(2); Cf[I]=((Q+R+c[:,None])*a[:,:,None]).sum(1)/a.sum(1)[:,None]/3; Sf[I]=.5*sN
    nc=o.max()+1; cE=np.zeros((nc,3)); cnt=np.zeros(nc)
    for a,m in ((o,np.arange(nf)),(n,np.arange(len(n)))): np.add.at(cE,a,Cf[m]); np.add.at(cnt,a,1)
    cE/=cnt[:,None]; V=np.zeros(nc); cc=np.zeros((nc,3))
    for a,m,s in ((o,np.arange(nf),1),(n,np.arange(len(n)),-1)):
        pv=s*(Sf[m]*(Cf[m]-cE[a])).sum(1); np.add.at(V,a,pv); np.add.at(cc,a,pv[:,None]*(.75*Cf[m]+.25*cE[a]))
    return Cf,Sf,o,n,pt,cc/V[:,None],V/3
def field(p,nc,pt):
    s=open(p,'rb').read(); i=s.index(b'internalField'); j=s.index(b'(',i); I=np.frombuffer(s[j+1:j+1+8*nc],float); B={}
    k0=s.index(b'boundaryField',j+8*nc)
    for k,(st,nf) in pt.items():
        a=s.index(b'\n    '+k.encode()+b'\n',k0); m=re.compile(rb'\n\s+value\s+nonuniform List<scalar>\s*\n?(\d+)\s*\n?\(').search(s,a); e=s.find(b'\n    }',a)
        if m and int(m[1])==nf: B[k]=np.frombuffer(s[m.end():m.end()+8*nf],float)
    return I,B
def tab(p,w):
    s=open(p).read(); s=s[s.index(w):]; d=0
    for i,ch in enumerate(s):
        d+=(ch=='(')-(ch==')')
        if ch==')' and d==0: break
    return np.array(re.findall(r'\(\s*([\d.eE+-]+)\s+([\d.eE+-]+)\s*\)',s[:i+1]),float)
Cf,Sf,o,n,pt,cc,V=mesh('solid'); T,B=field(C+'/%s/solid/T'%t,len(V),pt); K=tab(C+'/constant/solid/thermophysicalProperties','kappa'); kf=lambda T: np.interp(T,K[:,0],K[:,1]); A=np.linalg.norm(Sf,axis=1)
print('cells',len(V),'patches',{k:v[1] for k,v in pt.items()},'fields',list(B)); bands=((-40,40),(-5,5),(-15,-5),(5,15))
for p in ('hotWall','solid_to_fluid'):
    s,m=pt[p]; f=slice(s,s+m); d=((Cf[f]-cc[o[f]])*Sf[f]).sum(1)/A[f]; q=kf(B[p])*(B[p]-T[o[f]])/d; x=Cf[f,0]*1e3; ct=np.linalg.norm(Cf[f]-cc[o[f]],axis=1)/d
    print(p,' '.join('x%g..%g:%.1f W'%(a,b,(q*A[f])[(x>a)&(x<b)].sum()) for a,b in bands),'| min normal dist %.3g, nonorth deg mean %.1f max %.1f'%(d.min(),np.degrees(np.arccos(1/ct)).mean(),np.degrees(np.arccos(1/ct)).max()))
I=np.arange(len(n)); D=cc[n]-cc[o[:len(n)]]; co=(D*Sf[I]).sum(1)/A[I]/np.linalg.norm(D,axis=1); print('interior nonorth mean %.1f max %.1f'%(np.degrees(np.arccos(co)).mean(),np.degrees(np.arccos(co.clip(-1,1))).max()))
s,m=pt['hotWall']; h=[x for x in open(C+'/0/solid/hg_hotWall').read().split()] if os.path.exists(C+'/0/solid/hg_hotWall') else None
if h:
    z=open(C+'/0/solid/hg_hotWall').read(); v=np.array(z[z.index('(')+1:z.rindex(')')].split(),float); T0=2772.7114; print('h_g*(T0-Tw)*A total %.1f W'%(v*(T0-B['hotWall'])*A[s:s+m]).sum())
Cf2,Sf2,o2,n2,p2,c2,V2=mesh('fluid'); TF,BF=field(C+'/%s/fluid/T'%t,len(V2),p2); s,m=p2['fluid_to_solid']; f=slice(s,s+m); A2=np.linalg.norm(Sf2[f],axis=1); w=open(C+'/%s/fluid/wallHeatFlux'%t,'rb').read(); a=w.index(b'fluid_to_solid'); mm=re.compile(rb'value\s+nonuniform List<scalar>\s*\n?(\d+)\s*\n?\(').search(w,a); q=np.frombuffer(w[mm.end():mm.end()+8*m],float); x=Cf2[f,0]*1e3; print('fluid wallHeatFlux',' '.join('x%g..%g:%.1f W'%(a,b,(q*A2)[(x>a)&(x<b)].sum()) for a,b in bands))
print('interface area solid %.6g fluid %.6g; T interface max diff (sorted) %.3g'%(A[slice(*(lambda r:(r[0],r[0]+r[1]))(pt['solid_to_fluid']))].sum(),A2.sum(),np.abs(np.sort(BF['fluid_to_solid'])-np.sort(B['solid_to_fluid'])).max()))
TP=C+'/constant/fluid/thermophysicalProperties'; kp=tab(TP,'kappa'); cp=tab(TP,'Cp'); kF=lambda T: np.interp(T,kp[:,0],kp[:,1]); cF=lambda T: np.interp(T,cp[:,0],cp[:,1]); g=np.linspace(250,1800,155001); hh=np.concatenate([[0],np.cumsum(.5*(cF(g[1:])+cF(g[:-1]))*np.diff(g))]); hF=lambda T: np.interp(T,g,hh)
oo=o2[f]; tw=BF['fluid_to_solid']; tc=TF[oo]; d=((Cf2[f]-c2[oo])*Sf2[f]).sum(1)/A2; qT=kF(tw)*(tw-tc)/d; qh=kF(tw)/cF(tw)*(hF(tw)-hF(tc))/d
for nm,qq in (('fluid k*dT/dn',qT),('fluid (k/cp)*dh/dn',qh)): print(nm,' '.join('x%g..%g:%.1f W'%(a,b,(qq*A2)[(x>a)&(x<b)].sum()) for a,b in bands))
at=open(C+'/%s/fluid/alphat'%t,'rb').read(); print('first-cell dT mean %.1f max %.1f K; first normal dist mean %.3g um'%((tw-tc).mean(),(tw-tc).max(),d.mean()*1e6)); i=at.index(b'fluid_to_solid'); print(at[i:i+200])
for lo in range(350,800,50):
    m=(tw>lo)&(tw<=lo+50)
    if m.any(): print('Tw %d-%d: area %.1f%%, wallHeatFlux/kdT %.3f, cp(Tw) %.0f'%(lo,lo+50,100*A2[m].sum()/A2.sum(),(q*A2)[m].sum()/(qT*A2)[m].sum(),cF(lo+25)))
print('cp table',[(a,round(b)) for a,b in cp[::max(1,len(cp)//30)]])
rh=tab(TP,'rho'); p0=1.5e5; Hs=lambda T: hF(T)+p0/np.interp(T,rh[:,0],rh[:,1]); q2=kF(tw)/cF(tw)*(Hs(tw)-Hs(tc))/d; print('fluid (k/cp)*d(h+p/rho)/dn',' '.join('x%g..%g:%.1f W'%(a,b,(q2*A2)[(x>a)&(x<b)].sum()) for a,b in bands)); dv=lambda T: (Hs(T+.5)-Hs(T-.5))/cF(T)
print('effective cp / true cp:',' '.join('%d K:%.3f'%(a,dv(float(a))) for a in (300,320,350,400,450,500,540,560,580,600,650,700,750,900,1100)))
