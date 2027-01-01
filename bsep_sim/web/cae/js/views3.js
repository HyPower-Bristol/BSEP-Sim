// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the 3-D pictures among the views of a branch (js/views.js): a close-up, a cutaway or a part on its own, drawn by the 3-D viewer of the engine (js/view3d.js)
   from the open design. Dragging turns the picture, a double click puts it back. One hidden viewer draws them all, a second one the design that is compared.

   cad: m => ({
     look: [yaw, pitch],                    // degrees. 0, 0 looks at the side of the engine with the injector at the left, 90 into the nozzle
     at: [x, y, z], span: 60,               // what is in the middle, mm from the throat and from the axis, and how many mm the height of the picture holds
     cut: 90,                               // takes off the half of the engine on this side: 0 above, 90 in front. cross: x takes off everything after x
     hide: ['closeout'],                    // of liner, chan, closeout, inj. alpha: 0.3 makes the outer wall clear, gas: true shows the gas
     field: 'T_wg',                         // a result in colour, of the fields of the 3-D view
     flip: true,                            // the picture upside down, for lettering on the far side
     whole: true,                           // the finished engine with its fittings and mounts
     solids: () => [{ id, key, P, N, group | fin | paint }]   // parts of your own in the same axes, made with CAE.views.solid. key: changes when the shape does.
                                            // group 'body' (printed like the wall), 'mach' (machined), 'fit' (steel), 'col' (fuel). fin: [colour, roughness, grain, layers, turning marks]. paint: [r, g, b] flat
     asPart: true                           // with whole: never the finished engine, which smooths over small raised marks and adds its own ribs and fittings
     engine: false                          // only the solids
   })
   draw(d, m) then writes the labels: d.note(...d.at([x, y, z]), dx, dy, text, { f }). Return a text from cad(m) when there is nothing to show yet. */
(function (C) {
  const V = C.views, V3 = C.view3d, D2R = Math.PI / 180, TAU = 2 * Math.PI, { q } = C;
  const sub = (a, b) => a.map((v, i) => v - b[i]), cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = a => { const l = Math.hypot(...a) || 1; return a.map(v => v / l); };

  /* ================================================================ solids ================================================================ */
  const area = p => p.reduce((s, a, i) => { const b = p[(i + 1) % p.length]; return s + a[0] * b[1] - b[0] * a[1]; }, 0) / 2;
  /* triangles of a closed outline without holes, as indices: ears cut off one by one */
  const ears = pts => {
    const ix = pts.map((_, i) => i); if (area(pts) < 0) ix.reverse(); const out = [], turn = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    for (let guard = 0; ix.length > 3 && guard < 20000; guard++) {
      let done = false;
      for (let i = 0; i < ix.length && !done; i++) {
        const n = ix.length, a = pts[ix[(i + n - 1) % n]], b = pts[ix[i]], c = pts[ix[(i + 1) % n]], t = turn(a, b, c); if (t < -1e-9) continue;
        if (t > 1e-9 && ix.some((k, j) => { const p = pts[k]; return j !== i && j !== (i + 1) % n && j !== (i + n - 1) % n && turn(a, b, p) > 1e-9 && turn(b, c, p) > 1e-9 && turn(c, a, p) > 1e-9; })) continue;
        if (t > 1e-9) out.push([ix[(i + n - 1) % n], ix[i], ix[(i + 1) % n]]); ix.splice(i, 1); done = true;
      }
      if (!done) break;
    }
    if (ix.length === 3) out.push(ix.slice()); return out;
  };
  const soup = () => { const P = [], N = []; return { P, N, tri(a, b, c, n) { const m = n || (k => [k, k, k])(unit(cross(sub(b, a), sub(c, a)))); [a, b, c].forEach((p, i) => { P.push(...p); N.push(...m[i]); }); } }; };
  /* a basis with its first axis along d */
  const basis = d => { const e = unit(d), u = Math.abs(e[0]) > 0.99 ? [0, 1, 0] : unit(cross(Math.abs(e[1]) < 0.9 ? [0, 1, 0] : [0, 0, 1], e)); return [e, Math.abs(e[0]) > 0.99 ? [0, 1, 0] : cross(e, u), Math.abs(e[0]) > 0.99 ? [0, 0, e[0]] : u.map(c => -c)]; };      // right-handed
  const solid = {
    ears,
    /* an outline [[x, r], ...] turned about an axis. o: from, to degrees (0 up, 90 to the front; a part that is cut is turned only 180 to 360 behind the cut: cut + 90 to cut + 270), at the origin, dir the axis */
    turn(pts, o) {
      o = o || {}; const a = (o.from == null ? 0 : o.from) * D2R, b = (o.to == null ? 360 : o.to) * D2R, n = Math.max(6, Math.round((o.n || 72) * (b - a) / TAU)), [e, u, v] = basis(o.dir || [1, 0, 0]), at = o.at || [0, 0, 0], S = soup(), p3 = (x, r, t) => at.map((c, i) => c + e[i] * x + r * (Math.cos(t) * u[i] + Math.sin(t) * v[i])), n3 = (x, r, t) => e.map((c, i) => c * x + r * (Math.cos(t) * u[i] + Math.sin(t) * v[i]));
      const q_ = area(pts) < 0 ? pts.slice().reverse() : pts;
      q_.forEach((p, i) => { const r = q_[(i + 1) % q_.length], dx = r[0] - p[0], dr = r[1] - p[1], l = Math.hypot(dx, dr); if (l < 1e-9 || (p[1] < 1e-9 && r[1] < 1e-9)) return; for (let k = 0; k < n; k++) { const s = a + (b - a) * k / n, t = a + (b - a) * (k + 1) / n, A_ = p3(p[0], p[1], s), B = p3(r[0], r[1], s), C_ = p3(r[0], r[1], t), D = p3(p[0], p[1], t), na = n3(dr / l, -dx / l, s), nb = n3(dr / l, -dx / l, t); S.tri(A_, B, C_, [na, na, nb]); S.tri(A_, C_, D, [na, nb, nb]); } });
      if (b - a < TAU - 1e-6) { const T = ears(q_); for (const [t, sg] of [[a, 1], [b, -1]]) { const nn = [0, 1, 2].map(i => sg * (Math.sin(t) * u[i] - Math.cos(t) * v[i])); T.forEach(k => S.tri(...(sg > 0 ? k.slice().reverse() : k).map(j => p3(q_[j][0], q_[j][1], t)), [nn, nn, nn])); } }
      return { P: S.P, N: S.N };
    },
    /* an outline [[u, v], ...] pushed along dir by len, from the origin at. u is up for a part along the engine */
    push(pts, len, o) {
      o = o || {}; const [e, u, v] = basis(o.dir || [1, 0, 0]), at = o.at || [0, 0, 0], S = soup(), p3 = (p, x) => at.map((c, i) => c + e[i] * x + u[i] * p[0] + v[i] * p[1]), q_ = area(pts) < 0 ? pts.slice().reverse() : pts;
      q_.forEach((p, i) => { const r = q_[(i + 1) % q_.length], l = Math.hypot(r[0] - p[0], r[1] - p[1]); if (l < 1e-9) return; const n = u.map((c, k) => (c * (r[1] - p[1]) - v[k] * (r[0] - p[0])) / l), nn = [n, n, n]; S.tri(p3(p, 0), p3(r, 0), p3(r, len), nn); S.tri(p3(p, 0), p3(r, len), p3(p, len), nn); });
      const T = ears(q_), m = e.map(c => -c); T.forEach(k => { S.tri(...k.slice().reverse().map(j => p3(q_[j], 0)), [m, m, m]); S.tri(...k.map(j => p3(q_[j], len)), [e, e, e]); }); return { P: S.P, N: S.N };
    },
    /* a round bar or a tube from a to b, r and the bore ri in mm */
    bar(a, b, r, ri, o) { const d = sub(b, a), l = Math.hypot(...d); return solid.turn([[0, ri || 0], [l, ri || 0], [l, r], [0, r]], Object.assign({ n: 40 }, o, { dir: d, at: a })); },
    join(...l) { const P = [], N = []; l.forEach(s => { for (let i = 0; i < s.P.length; i++) { P.push(s.P[i]); N.push(s.N[i]); } }); return { P, N }; }
  };
  V.solid = solid;

  /* ================================================================ the pictures ================================================================ */
  const S2 = [null, null], turned = {}; let timer = 0, quiet = false; const again = () => { if (quiet) return; clearTimeout(timer); timer = setTimeout(V.draw, 80); };
  const viewer = i => {
    if (S2[i]) return S2[i]; const S = S2[i] = new V3._Viewer('views'); S.opts = {}; S.autoCut = null; S.camSet = true; S.shot = [64, 64]; S.invalidate = () => { if (!quiet) S.n = (S.n || 0) + 1; again(); };      // a part that has loaded since: the picture is drawn again
    S.tone = d => tone(S, d); S.drawShadow = () => { }; S.updateBar = S.syncPanel = S.renderLegend = () => { }; S.hero = () => !!(S.spec && S.spec.whole && !S.spec.asPart && C.HERO && !S.F && i === 0); return S;
  };
  /* a cut face is matt and in the colours of the sections, so that a 3-D picture and a drawing read the same. The walls of the channels are blue */
  const dark = h => '#' + [1, 3, 5].map(i => Math.round(parseInt(h.slice(i, i + 2), 16) * 0.72).toString(16).padStart(2, '0')).join('');
  const tone = (S, d) => { if (d.base === 'coolant' && d.group !== 'col') return ['#3f86ad', 0.8, 0, 0, 0]; if (d.cap) return d.base === 'shell' ? ['#77808f', 0.95, 0, 0, 0] : [dark(V.COL.liner), 0.95, 0, 0, 0]; return null; };
  const geom = m => { if (![].concat(m.cfg.cooling || []).length) return { d: V3._build.fallbackG(m) }; return m.task('g3d', 'geom3d', { nx: 220 }, { run: true, label: '3-D geometry' }) || {}; };
  const camera = (v, s, W, H) => { const t = turned[v.id] || [0, 0, 1], fov = 24 * D2R, yaw = (s.look[0] + t[0]) * D2R, pitch = Math.max(-89.9, Math.min(89.9, s.look[1] + t[1])) * D2R; return { yaw, pitch, fov, ortho: !!s.flat, dist: Math.max(s.span, (s.wide || 0) * H / W) / 2 / Math.tan(fov / 2) * t[2], target: s.at.slice() }; };
  /* before the labels: the camera of the picture, so that d.at() finds a point of the model on it */
  V.cad = (v, m, d) => {
    const s = v.cad(m); if (typeof s === 'string') return s; const g = geom(m); if (!g.d && s.engine !== false) return g.err || 'Building the 3-D geometry'; const S = V3._Viewer.prototype, cam = camera(v, s, d.W, d.H), me = { cam, size: () => [d.W, d.H], g: { x0: m.xmin, x1: m.xmax }, basis: S.basis, halfH: S.halfH }, M = S.matrices.call(me).MVP;
    d.spec = s; d.at = p => { const c = [0, 1, 3].map(i => M[i] * p[0] + M[4 + i] * p[1] + M[8 + i] * p[2] + M[12 + i]); const k = s.flip ? -1 : 1; return [(k * c[0] / c[2] + 1) / 2 * d.W, (k * c[1] / c[2] + 1) / 2 * d.H]; };
  };
  const paint = (v, cv, m, i, W, H) => {
    const s = v.cad(m), g = geom(m), x = cv.getContext('2d'), k = Math.min(window.devicePixelRatio || 1, 2), w = Math.round(W * k), h = Math.round(H * k); if (typeof s === 'string' || (!g.d && s.engine !== false)) return;
    const S = viewer(i), parts = s.solids ? s.solids() : [], cam = camera(v, s, W, H), G = g.d || V3._build.fallbackG(m), key = JSON.stringify([w, h, cam, Object.assign({}, s, { solids: 0 }), parts.map(p => [p.id, p.key]), V3._build.geomSig(G), m.cfg.liner, C.A.cmap, C.NB(), s.whole && engine.cfg, s.field && m.L && [m.L.T_wg, m.L.p_bar], S.n]); if (cv._k === key) return;
    quiet = true;
    try {
      S.model = m; S.liner = m.cfg.liner; S.spec = s; S.shot = [w, h]; S.setGeometry(G, V3._build.geomSig(G)); if (!S.gl || !S.g) return; const t = S.st, hid = s.hide || [], on = s.engine !== false; Object.assign(t, { liner: on && !hid.includes('liner'), chan: on && !hid.includes('chan'), closeout: on && !hid.includes('closeout'), inj: on && !hid.includes('inj'), gas: !!s.gas, alpha: s.alpha == null ? 1 : s.alpha, axial: s.cut != null, ang: s.cut || 0, cross: s.cross != null, xc: s.cross || 0, edges: !!s.edges });
      if (S.fid !== (s.field || 'plain') || S.fm !== m) { S.fid = s.field || 'plain'; S.fm = m; S.setField(S.fid, m); }
      S.solids = s.whole ? null : () => Object.fromEntries(parts.map(p => [v.id + '-' + p.id, { key: [v.id, p.id, p.key, S.sceneKey].join('|'), group: p.group || 'fit', fin: p.fin, paint: p.paint, P: p.P, N: p.N, turn: n => n, shift: [0, 0, 0] }]));
      S.cam = cam; S.lodUntil = 0; S.draw(); if (S.glFailed) return;
      cv.width = w; cv.height = h; const b = x.createLinearGradient(0, 0, 0, h); b.addColorStop(0, '#f6f8fb'); b.addColorStop(1, '#d5dde8'); x.fillStyle = b; x.fillRect(0, 0, w, h); if (s.flip) x.setTransform(-1, 0, 0, -1, w, h); x.drawImage(S.canvas, 0, 0); cv._k = key;
    } finally { quiet = false; }
  };
  V.cadPaint = (v, host, W, H) => { const m = [C.model, C.compare && C.compare.model()]; host.querySelectorAll('canvas').forEach(c => { c.style.width = W + 'px'; c.style.height = H + 'px'; const i = +c.dataset.c; if (m[i]) try { paint(v, c, m[i], i, W, H); } catch (e) { console.error(e); } }); };
  V.cadStats = () => S2.filter(Boolean).length;

  /* turning */
  let held = null; const viewOf = e => { const c = e.target.closest && e.target.closest('#vx .vxc'); return c && !e.target.closest('[data-f]') ? c.closest('figure').dataset.v : null; };
  document.addEventListener('pointerdown', e => { const id = viewOf(e); if (!id || e.pointerType === 'touch') return; held = { id, x: e.clientX, y: e.clientY, t: (turned[id] || [0, 0, 1]).slice() }; e.preventDefault(); });
  document.addEventListener('pointermove', e => { if (!held) return; turned[held.id] = [held.t[0] - (e.clientX - held.x) * 0.5, held.t[1] + (e.clientY - held.y) * 0.4, held.t[2]]; if (!held.raf) held.raf = requestAnimationFrame(() => { if (held) held.raf = 0; V.draw(); }); });
  document.addEventListener('pointerup', () => { held = null; });
  document.addEventListener('dblclick', e => { const id = viewOf(e); if (id) { delete turned[id]; V.draw(); } });
})(CAE);
