#!/usr/bin/env python3
# mesh_tca_b.py (from final/finalmesh.py by mk_tca_b.py) <case> <out.msh> [k=v ...]: swept hex mesh of one coolant-channel sector with a rounded-polygon section normal to the channel.
# Section coordinates: n across (normal to the channel, + toward +x), y from the hot wall. The channel section is built in mm in the normal plane.
# 2-D topology: fluid = wall ring (N layers) + core block; solid = 8 blocks (floor, top, two sides, four corners). Sweep: uniform in centreline x, +30 -> -30 mm, conformal.
import sys, csv, numpy as np; sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
SM = float(__import__('os').environ.get('SM', '0.1'))   # mm, smoothing of dtheta/dx
HERE = __file__.rsplit('/', 1)[0] if '/' in __file__ else '.'
def pchip(x, y):
    h = np.diff(x); d = np.diff(y)/h; m = np.zeros_like(y); s = d[:-1]*d[1:] > 0; w1 = 2*h[1:]+h[:-1]; w2 = h[1:]+2*h[:-1]
    with np.errstate(divide='ignore', invalid='ignore'): mm = (w1+w2)/(w1/d[:-1]+w2/d[1:])
    m[1:-1] = np.where(s, mm, 0)
    def e(h0, h1, d0, d1):
        v = ((2*h0+h1)*d0-h0*d1)/(h0+h1); return 0. if v*d0 <= 0 else (3*d0 if d0*d1 <= 0 and abs(v) > 3*abs(d0) else v)
    m[0] = e(h[0], h[1], d[0], d[1]); m[-1] = e(h[-1], h[-2], d[-1], d[-2])
    def f(q, nu=0):
        q = np.asarray(q, float); i = np.clip(np.searchsorted(x, q)-1, 0, len(h)-1); t = (q-x[i])/h[i]; H = h[i]
        if nu == 0: return (1+2*t)*(1-t)**2*y[i]+t*(1-t)**2*H*m[i]+t*t*(3-2*t)*y[i+1]+t*t*(t-1)*H*m[i+1]
        return (6*t*t-6*t)/H*(y[i]-y[i+1])+(1-4*t+3*t*t)*m[i]+(3*t*t-2*t)*m[i+1]
    return f
class Geo:
    def __init__(s, c, geom):
        s.a = np.radians(float(c['helix_deg'])); s.nch = int(float(c['n_channels'])); s.w = float(c['width_normal_mm']); s.rf = float(c['fillet_mm']); s.tl = float(c['liner_mm']); s.tc = float(c['closeout_mm']); s.th = np.pi/s.nch
        G = np.array([[float(v) for v in r] for r in list(csv.reader(open(geom)))[1:]]); i = np.argsort(G[:, 0]); x, r, h = G[i, 0], G[i, 1], G[i, 3]; s.gx, s.gA, s.gf = x, G[i, 4], G[i, 5]
        s.fr, s.fh = pchip(x, r), pchip(x, h); xg = np.linspace(-34., 35.9, 13981); dx = xg[1]-xg[0]; s.xg = xg; r = s.fr(xg); sg = 3.0; kx = np.arange(-round(4*sg/dx), round(4*sg/dx)+1)*dx; kw = np.exp(-.5*(kx/sg)**2); kw /= kw.sum(); pad = len(kx)//2
        rp = np.r_[r[0]-(np.arange(pad, 0, -1))*(r[1]-r[0]), r, r[-1]+np.arange(1, pad+1)*(r[-1]-r[-2])]; rs = np.convolve(rp, kw, 'valid')
        s.b = np.arctan(np.gradient(rs, dx)); s.bt = np.arctan(s.fr(xg, 1)); s.ig = None
        cd = 1/np.cos(s.bt-s.b); k2 = np.exp(-.5*(np.arange(-int(1.5/dx), int(1.5/dx)+1)*dx/.5)**2); k2 /= k2.sum(); s.cd = np.convolve(np.pad(cd, len(k2)//2, 'edge'), k2, 'valid'); s.x0 = float(c['inlet_x_mm']); s.x1 = float(c['outlet_x_mm']); s.helix()   # height compensation for the smoothed offset direction
    def at(s, v, x): return np.interp(x, s.xg, v)
    def helix(s):   # dtheta/dx = tan(a) * (coolant-face meridional stretch)/(coolant-face radius)
        X, r = s.pos(np.ones_like(s.xg), s.xg); D = np.hypot(np.gradient(X, s.xg), np.gradient(r, s.xg)); q_ = D/r; dx_ = s.xg[1]-s.xg[0]; ks = np.exp(-.5*(np.arange(-int(4*SM/dx_), int(4*SM/dx_)+1)*dx_/SM)**2); ks /= ks.sum(); s.dth = np.tan(s.a)*np.convolve(np.pad(q_, len(ks)//2, 'edge'), ks, 'valid'); s.ig = np.r_[0, np.cumsum(.5*(s.dth[1:]+s.dth[:-1])*np.diff(s.xg))]
    def thc(s, x): return s.at(s.ig, s.x0)-s.at(s.ig, x)
    def height(s, eta, x):   # eta: 0-1 liner, 1-2 channel, 2-3 closeout -> offset along the smoothed normal
        c = s.at(s.cd, x); h = s.fh(x); return c*(np.clip(eta, 0, 1)*s.tl+np.clip(eta-1, 0, 1)*h+np.clip(eta-2, 0, 1)*s.tc)
    def pos(s, eta, x): q = s.height(eta, x); b = s.at(s.b, x); return x-q*np.sin(b), s.fr(x)+q*np.cos(b)
    def metric(s, eta, x):   # meridional stretch D = ds/dx at constant eta, radius, local helix angle
        e = .05; X1, r1 = s.pos(eta, x-e); X2, r2 = s.pos(eta, x+e); D = np.hypot(X2-X1, r2-r1)/(2*e); _, rp = s.pos(eta, x); return D, rp, np.arctan(s.at(s.dth, x)*rp/D)
def section(g, h, x):   # pentagon (u, v) from the profile at x: (0,0) (h,0) (h,F) (f h, F+A) (0,F), F = w - A/2. Returns corners and the v extent F+A
    A = float(np.interp(x, g.gx, g.gA)); f = float(np.interp(x, g.gx, g.gf)); F = g.w-A/2; V = [(0, 0), (h, 0), (h, F), (f*h, F+A), (0, F)]; return np.array(V, float), F+A
def area_nominal(g, h, x):
    V, k = section(g, h, x); n = len(V); loss = 0
    for i in range(n):
        a, b = V[i-1]-V[i], V[(i+1) % n]-V[i]; al = np.arccos(a@b/np.linalg.norm(a)/np.linalg.norm(b)); loss += g.rf**2*(1/np.tan(al/2)-(np.pi-al)/2)
    x, y = V[:, 0], V[:, 1]; A = .5*abs((x*np.roll(y, -1)-np.roll(x, -1)*y).sum()); return A-loss, A, loss
def inset(V, d):
    n = len(V); s = np.sign((V[:, 0]*np.roll(V[:, 1], -1)-np.roll(V[:, 0], -1)*V[:, 1]).sum()); out = []
    for i in range(n):
        a = V[i]-V[i-1]; b = V[(i+1) % n]-V[i]; a, b = a/np.linalg.norm(a), b/np.linalg.norm(b); na, nb = s*np.array([-a[1], a[0]]), s*np.array([-b[1], b[0]]); out.append(V[i]+d*(na+nb)/(1+na@nb))
    return np.array(out)
def rounded_side(V, r, i0, i1, N):   # arc-length-uniform points from the middle of fillet i0 to the middle of fillet i1 (through any corner between)
    n = len(V); P = []; i = i0
    def fil(i):
        a, b = V[i-1]-V[i], V[(i+1) % n]-V[i]; a, b = a/np.linalg.norm(a), b/np.linalg.norm(b); al = np.arccos(a@b); c = V[i]+(a+b)/np.linalg.norm(a+b)*r/np.sin(al/2); t = r/np.tan(al/2); p1, p2 = V[i]+a*t-c, V[i]+b*t-c; an = np.pi-al
        return [c+(np.sin((1-q)*an)*p1+np.sin(q*an)*p2)/np.sin(an) for q in np.linspace(0, 1, 41)]
    P += fil(i0)[20:]; i = (i0+1) % n
    while i != i1: P += fil(i); i = (i+1) % n
    P += fil(i1)[:21]; P = np.array(P); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; q = np.linspace(0, s[-1], N+1); return np.c_[np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])]
def line(a, b, t): return np.outer(1-t, a)+np.outer(t, b)
def tfi(S, N_, W, E):   # S,N: (ni,2) at j=0,1; W,E: (nj,2) at i=0,1
    ni, nj = len(S), len(W); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(S, axis=0), axis=1))]; u = (u/u[-1])[:, None, None]; v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(W, axis=0), axis=1))]; v = (v/v[-1])[None, :, None]
    return (1-v)*S[:, None]+v*N_[:, None]+(1-u)*W[None]+u*E[None]-((1-u)*(1-v)*S[0]+u*(1-v)*S[-1]+(1-u)*v*N_[0]+u*v*N_[-1])
class Mesh2D:   # fixed topology; coords(x) returns (n_code, eta) for all 2-D points at a station
    def __init__(s, g, o):
        s.g, s.o = g, o; Nu, Nv, NL = o['Nu'], o['Nv'], o['NL']; s.lay = np.r_[0, np.cumsum(o['dw']*o['q']**np.arange(NL))]; s.ids = {}; s.n = 0; s.quads = []; s.zone = []; s.keys = {}
    def build(s, x):
        g, o = s.g, s.o; h = float(g.fh(x)); V, k = section(g, h, x); nC = len(V); Nu, Nv = o['Nu'], o['Nv']; last = nC-1; ia = 2
        ext = k; off = ext/2; inn = inset(V, s.lay[-1])
        def wpt(i0, i1, N): return rounded_side(V, g.rf, i0, i1, N)
        flat = wpt(0, 1, Nu); top = wpt(1, 2, Nv); gabl = wpt(2, last, Nu)[::-1]; flo = wpt(last, 0, Nv)[::-1]   # flat: u 0->h at v=0; gable: u 0->h; floor, top: v 0->
        tu, tv = np.linspace(0, 1, Nu+1), np.linspace(0, 1, Nv+1); cflat = line(inn[0], inn[1], tu); cflo = line(inn[0], inn[last], tv); ctop = line(inn[1], inn[2], tv)
        if True: Pi = np.array([inn[last], inn[3], inn[2]]); q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Pi, axis=0), axis=1))]; cgab = np.c_[np.interp(tu*q[-1], q, Pi[:, 0]), np.interp(tu*q[-1], q, Pi[:, 1])]
        else: cgab = line(inn[last], inn[2], tu)
        B = {}; f = s.lay/s.lay[-1]
        for nm, w_, c_ in (('rflat', flat, cflat), ('rgab', gabl, cgab), ('rflo', flo, cflo), ('rtop', top, ctop)): B[nm] = (w_[:, None]*(1-f)[None, :, None]+c_[:, None]*f[None, :, None], 1)
        B['core'] = (tfi(cflo, ctop, cflat, cgab), 1)          # i: v, j: u
        Nl, Nc, Nr = o['Nlin'], o['Nclo'], o['Nrib']; tl, tc, tr = np.linspace(0, 1, Nl+1), np.linspace(0, 1, Nc+1), np.linspace(0, 1, Nr+1)
        p00, p10, p11, p01 = flo[0], top[0], top[-1], flo[-1]   # corner mid-fillet points: floor/flat, top/flat, top/gable, floor/gable
        L, H = -g.tl, h+g.tc
        def half(u):   # normal half pitch at this station and height (local helix angle)
            et = np.where(u < 0, 1+u/g.tl, np.where(u <= h, 1+u/h, 2+(u-h)/g.tc)); D, rp, ps = g.metric(et, x); return g.th*rp*np.cos(ps)
        sideF = lambda u: np.c_[u, off-half(u)]; sideG = lambda u: np.c_[u, off+half(u)]
        hwF, hwM = sideF(np.array([L]))[0], None; hot = np.c_[np.full(Nv+1, L), flo[:, 1]]; out = np.c_[np.full(Nv+1, H), top[:, 1]]
        B['sflo'] = (tfi(hot, flo, line(hot[0], flo[0], tl), line(hot[-1], flo[-1], tl)), 0); B['stop'] = (tfi(top, out, line(top[0], out[0], tc), line(top[-1], out[-1], tc)), 0)
        sF, sG = sideF(flat[:, 0]), sideG(gabl[:, 0]); B['sflat'] = (tfi(flat, sF, line(flat[0], sF[0], tr), line(flat[-1], sF[-1], tr)), 0); B['sgab'] = (tfi(gabl, sG, line(gabl[0], sG[0], tr), line(gabl[-1], sG[-1], tr)), 0)
        def corner(p, q0, sd, yend, tt, sfun):   # block: i along rib (channel -> side), j from channel level to hot/outer face
            S = line(p, sd, tr); ye = np.interp(tt, [0, 1], [p[0], yend]); W = line(p, q0, tt); E = sfun(ye); N_ = line(q0, E[-1], tr); return tfi(S, N_, W, E)
        B['cFh'] = (corner(flo[0], hot[0], sF[0], L, tl[::1], sideF), 0); B['cGh'] = (corner(flo[-1], hot[-1], sG[0], L, tl, sideG), 0)
        B['cFo'] = (corner(top[0], out[0], sF[-1], H, tc, sideF), 0); B['cGo'] = (corner(top[-1], out[-1], sG[-1], H, tc, sideG), 0)
        return B, h, k, off
    def topo(s, x):
        B, h, k, off = s.build(x); P = []; tag = []; cell = []; zone = []; base = 0
        for nm, (b, z) in B.items():
            ni, nj = b.shape[:2]; I = base+np.arange(ni*nj).reshape(ni, nj); P.append(b.reshape(-1, 2)); cell.append(np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4)); zone.append(np.full((ni-1)*(nj-1), z)); base += ni*nj
        P = np.concatenate(P); key = np.round(P/2e-6).astype(np.int64); C = np.concatenate(cell)
        # merge by proximity (sort-based, tolerance 4e-6 mm)
        par = np.arange(len(P))
        for sh, d in [(sh, d) for sh in (0., .5e-6) for d in range(1, 8)]:
            o_ = np.lexsort((P[:, 1], np.floor((P[:, 0]+sh)/1e-6))); Q = P[o_]
            m = np.where((np.abs(Q[d:]-Q[:-d]) < 1e-7).all(1))[0]
            for a_, b_ in zip(o_[m], o_[m+d]):
                ra, rb = a_, b_
                while par[ra] != ra: ra = par[ra]
                while par[rb] != rb: rb = par[rb]
                par[max(ra, rb)] = min(ra, rb)
        for i in range(len(par)):
            r = i
            while par[r] != r: r = par[r]
            par[i] = r
        u, inv = np.unique(par, return_inverse=True); s.rep = u; s.C = inv[C]; s.Z = np.concatenate(zone)
        p = P[u]; q = p[s.C]; ar = .5*((q[:, 2, 0]-q[:, 0, 0])*(q[:, 3, 1]-q[:, 1, 1])-(q[:, 3, 0]-q[:, 1, 0])*(q[:, 2, 1]-q[:, 0, 1])); fl = ar < 0; s.C[fl] = s.C[fl][:, ::-1]
        # outer edges (every free edge must belong to a solid quad and lie on the sector outline)
        E = np.sort(np.concatenate([s.C[:, [i, (i+1) % 4]] for i in range(4)]), 1); Ed = np.concatenate([s.C[:, [i, (i+1) % 4]] for i in range(4)]); ue, ix, ct = np.unique(E, axis=0, return_index=True, return_counts=True); bd = Ed[ix[ct == 1]]; mid = p[bd].mean(1)
        hot = np.abs(p[bd][:, :, 0]+s.g.tl).max(1) < 1e-6; out = np.abs(p[bd][:, :, 0]-h-s.g.tc).max(1) < 1e-6; s.E = bd; s.Elab = np.where(hot, 3, np.where(out, 4, np.where(mid[:, 1] < off, 5, 6)))
        oq = np.tile(np.arange(len(s.C)), 4)[ix[ct == 1]]; nb = [int((s.Elab == l).sum()) for l in (3, 4, 5, 6)]; o = s.o; want = [o['Nv']+2*o['Nrib']]*2+[o['Nu']+o['Nlin']+o['Nclo']]*2
        assert (s.Z[oq] == 0).all() and nb == want, ('open edges', (s.Z[oq] == 1).sum(), nb, want); print('2-D outline edges', nb, 'as expected; no open fluid edge'); return len(u)
    def station(s, x):
        B, h, k, off = s.build(x); P = np.concatenate([b.reshape(-1, 2) for b, z in B.values()])[s.rep]; u, v = P[:, 0], P[:, 1]
        eta = np.where(u < 0, 1+u/s.g.tl, np.where(u <= h, 1+u/h, 2+(u-h)/s.g.tc)); n = -(v-off)   # flat side on +n (+x), gable apex on -n (-x, toward the injector)
        return n, eta, .5*k
def sweep(g, m, xs):
    out = []
    for js, x in enumerate(xs):
        n, eta, nc = m.station(x); xf = np.full(len(n), x); side = np.sign(n); D0, r0, p0 = g.metric(eta, xf); half = g.th*r0*np.cos(p0); fr = np.where(np.abs(n) > nc, (np.abs(n)-nc)/(half-nc), 0)
        for it in range(12):
            D, rp, ps = g.metric(eta, .5*(x+xf)); L = rp*np.cos(ps); phe = nc/L; phi = np.where(np.abs(n) <= nc, n/L, side*(phe+fr*(g.th-phe))); xf = x+phi*L*np.sin(ps)/D+fr*(np.where(side > 0, g.up[js], g.dn[js])-side*g.th*L*np.sin(ps)/D)
        th = g.thc(xf)+phi; X, rp = g.pos(eta, xf); out.append(np.c_[X, rp*np.cos(th), rp*np.sin(th)])
    return np.array(out)
def write_msh(fn, P, m):
    ns, np_, _ = P.shape; off = np.arange(ns)[:, None, None]*np_; nC = len(m.C)
    with open(fn, 'w') as f:
        f.write('$MeshFormat\n2.2 0 8\n$EndMeshFormat\n$PhysicalNames\n10\n2 1 "ends0"\n2 2 "ends1"\n2 3 "hotWall"\n2 4 "outerWall"\n2 5 "sideR"\n2 6 "sideL"\n2 7 "inlet"\n2 8 "outlet"\n3 11 "fluid"\n3 12 "solid"\n$EndPhysicalNames\n$Nodes\n%d\n' % (ns*np_)); Q = P.reshape(-1, 3)*1e-3
        np.savetxt(f, np.c_[np.arange(1, len(Q)+1), Q], fmt='%d %.12g %.12g %.12g'); f.write('$EndNodes\n$Elements\n'); hx = []; qd = []
        lo, hi = m.C[None]+off[:-1], m.C[None]+off[1:]; H = np.concatenate([lo, hi], 2).reshape(-1, 8)+1; tg = np.tile(np.where(m.Z == 1, 11, 12), ns-1)
        a, b = P[0][m.C[0]], P[1][m.C[0]]
        e = m.E[None]+off[:-1]; e2 = m.E[None]+off[1:]; S = np.concatenate([e, e2[:, :, ::-1]], 2).reshape(-1, 4)+1; sl = np.tile(m.Elab, ns-1)
        en = np.concatenate([m.C+1, m.C+1+(ns-1)*np_]); el = np.concatenate([np.where(m.Z == 1, 7, 1), np.where(m.Z == 1, 8, 2)]); S = np.concatenate([S, en]); sl = np.concatenate([sl, el]); f.write('%d\n' % (len(S)+len(H)))
        np.savetxt(f, np.c_[np.arange(1, len(S)+1), np.full(len(S), 3), np.full(len(S), 2), sl, sl, S], fmt='%d'); np.savetxt(f, np.c_[np.arange(1, len(H)+1)+len(S), np.full(len(H), 5), np.full(len(H), 2), tg, tg, H], fmt='%d'); f.write('$EndElements\n')
def hexvol(P, m, sel):
    ns, n_, _ = P.shape; C = m.C[sel]; v = np.zeros((ns-1, len(C))); tri = [(0, 1, 2), (0, 2, 3)]
    A, B = P[:-1][:, C], P[1:][:, C]; c = (A.mean(2)+B.mean(2))/2
    def pyr(q): m_ = q.mean(2); t = 0; return sum(np.einsum('...i,...i', np.cross(q[:, :, i]-c, q[:, :, (i+1) % 4]-c), m_-c) for i in range(4))/6
    t = pyr(A)*-1+pyr(B)
    for i in range(4): j = (i+1) % 4; t = t+pyr(np.stack([A[:, :, i], A[:, :, j], B[:, :, j], B[:, :, i]], 2))
    return t, c
def main():
    case, fn = sys.argv[1:3]; o = dict(Nu=24, Nv=24, NL=21, dw=.3e-3, q=1.3, Nlin=8, Nclo=6, Nrib=10, Ns=203)
    for a in sys.argv[3:]: k, v = a.split('='); o[k] = type(o[k])(float(v)) if k in o else v
    c = [r for r in csv.DictReader(open(HERE+'/in/cases.csv')) if r['case'] == case][0]; g = Geo(c, HERE+'/geometry_tca_b.csv'); m = Mesh2D(g, o); m.topo(0.)
    xq = np.linspace(g.x1-6, g.x0+6, 4001); sh = []
    for e_ in (0., 1., 1.5, 2., 3.): D_, r_, p_ = g.metric(np.full_like(xq, e_), xq); sh.append(g.th*r_*np.cos(p_)*np.sin(p_)/D_)
    sm = np.mean(sh, 0); kk = np.exp(-.5*(np.arange(-400, 401)*(xq[1]-xq[0])/1.5)**2); kk /= kk.sum(); sm = np.convolve(np.pad(sm, 400, 'edge'), kk, 'valid'); I_ = np.r_[0, np.cumsum(.5*(1/sm[1:]+1/sm[:-1])*np.diff(xq))]; tot = np.interp(g.x0, xq, I_)-np.interp(g.x1, xq, I_); g.m = int(round(2*o['Ns']/tot)); m.shift = g.m   # station spacing proportional to the natural side offset
    Fx = lambda i: np.interp(np.interp(g.x0, xq, I_)-np.asarray(i, float)*tot/o['Ns'], I_, xq); ii = np.arange(o['Ns']+1); xs = Fx(ii); g.up, g.dn = Fx(ii-g.m/2)-xs, Fx(ii+g.m/2)-xs
    print('side offset: natural %.3f..%.3f mm, used +%.3f..%.3f (%d stations between sides); station spacing %.3f..%.3f mm' % (np.min(sh), np.max(sh), g.up.min(), g.up.max(), g.m, -np.diff(xs).max(), -np.diff(xs).min())); P = sweep(g, m, xs); V, cc = hexvol(P, m, m.Z == 1); Vs, _ = hexvol(P, m, m.Z == 0); sg = np.sign(np.median(V)); print('%s: 2-D points %d quads fluid %d solid %d; 3-D fluid %d solid %d; negative volumes %d/%d; ring %.3f mm' % (case, len(m.rep), (m.Z == 1).sum(), (m.Z == 0).sum(), V.size, Vs.size, (V*sg <= 0).sum(), (Vs*sg <= 0).sum(), m.lay[-1]))
    if sg < 0: m.C = m.C[:, ::-1]
    # area check: slice volume / distance between slice fluid centroids (area-weighted), against the analytic section at the same centroid-line station
    V = np.abs(V); cen = np.array([]); 
    def quadA(Q): d = .5*np.cross(Q[:, 2]-Q[:, 0], Q[:, 3]-Q[:, 1]); return d
    C = m.C[m.Z == 1]; G = []; An = []
    for i in range(len(xs)): Q = P[i][C]; d = quadA(Q); a = np.linalg.norm(d, axis=1); G.append((Q.mean(1)*a[:, None]).sum(0)/a.sum()); An.append(np.linalg.norm(d.sum(0)))
    G = np.array(G); ds = np.linalg.norm(np.diff(G, axis=0), axis=1); A = V.sum(1)/ds; xm = .5*(xs[1:]+xs[:-1]); nom = np.array([area_nominal(g, float(g.fh(x)), x) for x in xm]); R = A/nom[:, 0]
    k = (xm > g.x1+1) & (xm < g.x0-1); print('AREA ratio (achieved/nominal with fillets): rms dev %.4f max %.4f mean %.4f; fillet loss %.4f mm2; nominal at throat %.4f mm2' % (np.sqrt(((R[k]-1)**2).mean()), np.abs(R[k]-1).max(), R[k].mean(), nom[0, 2], np.interp(0, xm[::-1], nom[::-1, 0])))
    with open(fn.rsplit('.', 1)[0]+'_area.csv', 'w') as f:
        f.write('x_mm,A_achieved_mm2,A_nominal_filleted_mm2,ratio,A_nominal_sharp_mm2,fillet_loss_mm2,h_ch_mm\n'); [f.write('%.3f,%.6f,%.6f,%.5f,%.6f,%.6f,%.5f\n' % (xm[i], A[i], nom[i, 0], R[i], nom[i, 1], nom[i, 2], g.fh(xm[i]))) for i in range(len(xm))]
    # width check: perpendicular distance of flat-side midpoints to the opposite wall is reported by widthcheck
    print('ratio by x: '+' '.join('%g:%.4f' % (q, np.interp(q, xm[::-1], R[::-1])) for q in (-20, -12, -10, -4.9, -3.2, -1.6, 0, 4, 10)))
    if fn.endswith('.pm'): import polymesh; polymesh.write(fn[:-3], P, m, 360./g.nch, o.get('flip') == '1')
    np.savez(fn.rsplit('.', 1)[0]+'_sec.npz', P0=P[o['Ns']//2], C=m.C, Z=m.Z)
if __name__ == '__main__': main()
