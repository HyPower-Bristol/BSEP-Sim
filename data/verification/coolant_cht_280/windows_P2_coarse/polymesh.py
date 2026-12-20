# polymesh.py: write an OpenFOAM polyMesh straight from the sweep (P: stations x points x 3 [mm], Mesh2D m with consistently oriented quads m.C, zones m.Z)
import os, numpy as np
def write(dirn, P, m, ang, flip=False):
    os.makedirs(dirn, exist_ok=True); ns, np_, _ = P.shape; C = m.C[:, ::-1] if flip else m.C; nQ = len(C); nl = ns-1
    ed = np.stack([C, np.roll(C, -1, 1)], 2).reshape(-1, 2); q = np.repeat(np.arange(nQ), 4); key = np.sort(ed, 1); o = np.lexsort((q, key[:, 1], key[:, 0])); ed, q, key = ed[o], q[o], key[o]
    same = np.r_[(key[1:] == key[:-1]).all(1), False]; first = np.where(same)[0]; used = np.zeros(len(q), bool); used[first] = used[first+1] = True; bd = np.where(~used)[0]
    assert (ed[first] == ed[first+1][:, ::-1]).all(), 'quad orientation'
    L = np.arange(nl)[:, None]; side = lambda e: np.stack([e[None, :, 0]+L*np_, e[None, :, 1]+L*np_, e[None, :, 1]+(L+1)*np_, e[None, :, 0]+(L+1)*np_], 2).reshape(-1, 4)
    F = [side(ed[first])]; ow = [(q[first][None]+L*nQ).ravel()]; ne = [(q[first+1][None]+L*nQ).ravel()]   # q[first] < q[first+1]: normal of the first quad's edge points out of it
    K = np.arange(1, nl)[:, None, None]; F.append((C[None]+K*np_).reshape(-1, 4)); ow.append((np.arange(nQ)[None]+np.arange(nl-1)[:, None]*nQ).ravel()); ne.append((np.arange(nQ)[None]+np.arange(1, nl)[:, None]*nQ).ravel())
    F, ow, ne = np.concatenate(F), np.concatenate(ow), np.concatenate(ne); o = np.lexsort((ne, ow)); F, ow, ne = F[o], ow[o], ne[o]; nI = len(F)
    lab = {tuple(sorted(e)): l for e, l in zip(m.E.tolist(), m.Elab.tolist())}; bl = np.array([lab[tuple(sorted(e))] for e in ed[bd].tolist()]); pat = []
    for nm, l in (('hotWall', 3), ('outerWall', 4)): s = bd[bl == l]; pat.append((nm, side(ed[s]), (q[s][None]+L*nQ).ravel()))
    lay = np.arange(nl); cov = {'sideL': lay < nl-m.shift, 'sideR': lay >= m.shift}
    for nm, l in (('sideL', 6), ('sideR', 5)):
        s = bd[bl == l]; k = np.repeat(cov[nm], len(s)); f_, w_ = side(ed[s]), (q[s][None]+L*nQ).ravel(); pat.append((nm, f_[k], w_[k])); pat.append((nm+'end', f_[~k], w_[~k]))
    for nm, z, end in (('solidInlet', 0, 0), ('solidOutlet', 0, 1), ('inlet', 1, 0), ('outlet', 1, 1)): s = np.where(m.Z == z)[0]; pat.append((nm, C[s]+(nl*np_) if end else C[s][:, ::-1], s+(nl-1)*nQ if end else s))
    hd = lambda c, o_: 'FoamFile { version 2.0; format ascii; class %s; location "constant/polyMesh"; object %s; }\n' % (c, o_)
    with open(dirn+'/points', 'w') as f: f.write(hd('vectorField', 'points')+'%d\n(\n' % (ns*np_)); np.savetxt(f, P.reshape(-1, 3)*1e-3, fmt='(%.12g %.12g %.12g)'); f.write(')\n')
    FF = np.concatenate([F]+[p[1] for p in pat]); OW = np.concatenate([ow]+[p[2] for p in pat])
    with open(dirn+'/faces', 'w') as f: f.write(hd('faceList', 'faces')+'%d\n(\n' % len(FF)); np.savetxt(f, FF, fmt='4(%d %d %d %d)'); f.write(')\n')
    for nm, v in (('owner', OW), ('neighbour', ne)):
        with open(dirn+'/'+nm, 'w') as f: f.write(hd('labelList', nm)+'%d\n(\n' % len(v)); np.savetxt(f, v, fmt='%d'); f.write(')\n')
    with open(dirn+'/boundary', 'w') as f:
        f.write(hd('polyBoundaryMesh', 'boundary')+'%d\n(\n' % len(pat)); s = nI
        for nm, fc, _ in pat:
            t = 'type patch;' if nm in ('inlet', 'outlet') else 'type wall;'
            if nm in ('sideL', 'sideR'): t = 'type cyclicAMI; neighbourPatch %s; transform rotational; rotationAxis (1 0 0); rotationCentre (0 0 0); rotationAngle %g; requireMatch false; lowWeightCorrection 0.2;' % (('sideR', ang) if nm == 'sideL' else ('sideL', -ang))
            f.write('  %s { %s nFaces %d; startFace %d; }\n' % (nm, t, len(fc), s)); s += len(fc)
        f.write(')\n')
    z = np.tile(m.Z, nl)
    with open(dirn+'/cellZones', 'w') as f:
        f.write(hd('regIOobject', 'cellZones')+'2\n(\n')
        for nm, v in (('fluid', 1), ('solid', 0)): i = np.where(z == v)[0]; f.write('%s { type cellZone; cellLabels List<label> %d\n(\n' % (nm, len(i))); np.savetxt(f, i, fmt='%d'); f.write(');\n}\n')
        f.write(')\n')
    for nm in ('faceZones', 'pointZones'): open(dirn+'/'+nm, 'w').write(hd('regIOobject', nm)+'0\n(\n)\n')
    print('polyMesh: %d cells, %d faces (%d internal), %d points' % (nQ*nl, len(FF), nI, ns*np_))
