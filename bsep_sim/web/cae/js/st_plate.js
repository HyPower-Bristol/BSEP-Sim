// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: Make > Print check, the last page of the stage: the finished engine as it stands on the build plate, with everything on it, and whether it can be printed.
   The verdict comes from the check rows of the built Engine assembly (cad.js) and the print limits of the channels. Without that part the page shows the drawn engine
   and says NOT CHECKED: the drawing leaves out the chamfers and pointed roofs of the real part, so nothing is measured on it. */
(function (C) {
  const { q, H, GL, A, cap } = C, S = { view: null, zc: 1, over: false, cut: false, fits: false, play: 0, sel: -1, marks: [] };
  const open = () => { const e = q('#sec-plate'); return !!(e && e.offsetParent); };
  /* the printer, kept in this browser: it belongs to the workshop and not to the design. mm, or null */
  const KEY = 'bsepCaePrinter', SIDES = [['w', 'Plate width'], ['d', 'Plate depth'], ['h', 'Build height']];
  const printer = (() => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } })();
  const part = () => (C.CADP ? C.CADP.part('assembly') : { res: null, why: 'The CAD parts are not loaded' });

  /* ---------------- the rows, as { g group, t name, v value, lim, st: pass fail open info, note, z height of the place, at the place } ---------------- */
  const GROUPS = { fit: 'Fits the printer', hang: 'Holds itself up', wall: 'Walls and channels', clean: 'Solid, sealed and free of powder', mark: 'Lettering', port: 'Ports and bolts', more: 'Other checks', load: 'Strength, not part of this verdict' };
  const KNOWN = [[/^watertight/, 'clean', 'Closed surface'], [/^one body/, 'clean', 'One piece'], [/^closed internal voids/, 'clean', 'Closed hollows that trap powder'], [/^powder can leave/, 'clean', 'Powder left behind', 'mm³'], [/^coolant sealed/, 'clean', 'Coolant sealed from the gas and the outside'],
    [/^hot wall with no ribs/, 'wall', 'Hot wall without ribs', 'mm'], [/^hot wall with no coolant/, 'wall', 'Hot wall without coolant', 'mm'], [/^overhang area/, 'hang', 'Overhang past the limit', 'mm²'], [/^support needed/, 'hang', 'Support needed', 'mm³'], [/^down-facing/, 'hang', 'Down-facing area past the print limit', '%'],
    [/^min liner/, 'wall', 'Liner, thinnest', 'mm', s => s.liner && s.liner.z], [/^min closeout/, 'wall', 'Outer wall, thinnest', 'mm', s => s.closeout && s.closeout.z], [/^min rib/, 'wall', 'Rib, thinnest', 'mm', s => s.sweep && s.sweep.rib_z], [/^narrowest channel/, 'wall', 'Channel, narrowest', 'mm', s => s.sweep && s.sweep.width_z],
    [/^channels open/, 'wall', 'Every channel open'], [/^engraving /, 'mark'], [/strength$/, 'load', 'Mount, ribs and flange'], [/^(outlet|inlet|fitting)/, 'port']];
  const base = r => { const h = r.checks.find(c => /^build height/.test(c.name)); return h && r.bbox ? Math.max(0, h.value - (r.bbox[1][2] - r.bbox[0][2])) : 0; };      // the base and the stock under the part, which the height counts
  const STATE = { pass: 'pass', fail: 'fail', 'not checked': 'open', 'for information': 'info' };
  const rows = P => {
    const out = [], r = P.res, p = printer, sz = r ? r.sizes || {} : {};
    if (r) {
      const b = r.bbox, [x, y, z] = [0, 1, 2].map(i => b[1][i] - b[0][i]), h = z + base(r), bed = p.w && p.d;
      out.push({ g: 'fit', t: 'Width on the plate', v: fmt(x, 0) + ' x ' + fmt(y, 0), lim: bed ? p.w + ' x ' + p.d : '', u: 'mm', st: !bed ? 'open' : (x <= p.w && y <= p.d) || (x <= p.d && y <= p.w) ? 'pass' : 'fail', note: bed ? 'The outline of the part. The printer needs a margin round it' : 'Give the size of the plate of your printer' });
      out.push({ g: 'fit', t: 'Height', v: fmt(h, 1), lim: p.h || '', u: 'mm', st: !p.h ? 'open' : h <= p.h ? 'pass' : 'fail', note: (p.h ? '' : 'Give the build height of your printer. ') + 'With ' + fmt(base(r), 1) + ' mm under the part, which is cut off after the print' });
      r.checks.filter(c => !/^build height/.test(c.name)).forEach(c => { const k = KNOWN.find(x => x[0].test(c.name)) || [0, 'more'], m = /^engraving '(.*)': /.exec(c.name); const off = m && /^Drawn in the full render only[^.]*\. The CAD parts leave it out\.$/.test(c.note); out.push({ g: k[1], t: m ? m[1] : k[2] || cap(c.name), u: k[3] || '', v: c.value, lim: typeof c.limit === 'boolean' ? null : c.limit, st: off ? 'info' : STATE[c.state] || 'open', note: off ? 'Not on the printed part: this place is for the full render only' : c.note, z: k[4] && c.state !== 'pass' ? k[4](sz) : null, mark: m && !off && c.state === 'fail' ? m[1] : null }); });
      ((r.overhang && r.overhang.patches) || []).forEach(o => out.push({ g: 'hang', t: 'Overhang of ' + fmt(90 - o.min_angle_deg, 0) + '° from vertical', v: fmt(o.area_mm2, 1), u: 'mm²', st: 'fail', note: 'A surface that faces down too flat, ' + fmt(o.span_mm, 1) + ' mm wide', at: o.at_xyz, sub: true }));
    }
    if ((engine.cfg.cooling || []).some(k => k.build === 'nozzle_down')) out.push({ g: 'hang', t: 'Print direction', v: 'nozzle down', st: 'open', note: 'The design is set to print nozzle down. The part is drawn, built and checked nozzle up, so its overhang the other way is not known' });
    const t = engine.s.t1, c = t && t.circuits && t.circuits[0];
    C.printRows(c && c.printability).forEach(k => out.push({ g: 'wall', t: k.name + ', as designed', v: k.over ? fmt(k.v, 0) + '°' : fmt(k.v * 1e3, 2), lim: k.lim == null ? '' : k.over ? fmt(k.lim, 0) + '°' : fmt(k.lim * 1e3, 2), u: k.over ? '' : 'mm', st: k.ok === false ? 'fail' : k.ok === null ? 'open' : 'pass', note: k.ok === null ? 'The design has no limit for it. Set one under Printability' : 'The limit of the design', x: k.ok === false ? k.x : null }));
    const w = c && c.printability && c.printability.rib_warning;      // thick ribs: a limit only where the design sets one, the usual value has no standard behind it
    if (w && w.limit != null) out.push({ g: 'wall', t: 'Widest rib, as designed', v: fmt(w.max_rib * 1e3, 2), lim: w.set ? fmt(w.limit * 1e3, 2) : '', u: 'mm', st: !w.set ? 'info' : w.ok ? 'pass' : 'fail', note: w.set ? 'The limit of the design' : (w.ok ? 'Under' : 'Over') + ' the usual ' + fmt(w.limit * 1e3, 1) + ' mm, a value with no standard behind it (UNVALIDATED). A thick rib adds mass and cools less. Set a limit under Printability, Walls to have it checked', x: w.set && !w.ok ? w.x_mm : null });
    return out;
  };

  /* ---------------- the verdict ---------------- */
  const count = (l, s) => l.filter(r => r.st === s && !r.sub).length, parts = (n, one, many) => n + ' ' + (n === 1 ? one : many);
  const verdict = (P, l) => {
    const own = l.filter(r => r.g !== 'load'), f = own.filter(r => r.st === 'fail' && !r.sub), o = own.filter(r => r.st === 'open'), names = f.slice(0, 3).map(r => r.t.toLowerCase().replace(/^(\w)/, m => m)).join(', ') + (f.length > 3 ? ' and ' + (f.length - 3) + ' more' : '');
    if (!(engine.cfg.cooling || []).length) return ['idle', 'NOT CHECKED', 'This design has no cooling jacket, so there is no printed part to check.'];
    if (f.length) return ['fail', 'Not ready to print', parts(f.length, 'check fails', 'checks fail') + ': ' + names + '.' + (P.res ? o.length ? ' ' + o.length + ' more could not be made.' : '' : ' The rest waits for the built part.')];
    if (!P.res) return ['warn', 'NOT CHECKED', 'The finished engine is not built as a part yet, so there is nothing to measure. The picture is a look model of it: its flange outline, ribs and lips can differ from the part.'];
    if (o.length) return ['warn', 'Not a pass yet', 'Nothing fails, but ' + parts(o.length, 'check is', 'checks are') + ' NOT CHECKED.'];
    return ['pass', 'Ready for a trial print', 'All ' + count(own, 'pass') + ' checks pass on the built part. A print can still go wrong, so inspect the finished part.'];
  };

  /* ---------------- the picture ---------------- */
  const V3 = v => new Float32Array(v), box = (a, b) => { const P = [], N = []; for (let k = 0; k < 3; k++) for (const s of [0, 1]) { const i = (k + 1) % 3, j = (k + 2) % 3, n = [0, 0, 0], c = (u, v) => { const p = []; p[k] = s ? b[k] : a[k]; p[i] = u ? b[i] : a[i]; p[j] = v ? b[j] : a[j]; return p; }; n[k] = s ? 1 : -1; const q_ = [c(0, 0), c(1, 0), c(1, 1), c(0, 1)]; (s ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]).forEach(m => { P.push(...q_[m]); N.push(...n); }); } return { P, N }; };
  let View = null;
  const make = host => {
    View = View || class extends C.CadMesh {
      constructor(h) { super(h, 'Engine on the build plate'); this.look('iso'); }
      look(n) { [this.cam.yaw, this.cam.pitch] = { iso: [-0.75, 0.3], side: [-Math.PI / 2, 0.0], below: [-0.75, -0.5] }[n]; this.fit(); }
      plain(s) { const gl = this.gl, B = d => this.G.buf(gl, gl.ARRAY_BUFFER, d); return { p: B(V3(s.P)), n: B(V3(s.N)), n_: s.P.length / 3 }; }
      kill(l) { (l || []).forEach(m => ['p', 'n', 'i'].forEach(k => m[k] && this.G.delBuf(this.gl, m[k]))); }
      free() { super.free(); if (this.gl) { this.kill(this.sets); this.kill(this.floor); } this.sets = this.floor = null; this.id = null; }
      /* the drawn engine: meshes of the 3-D view, whose axis is x with the injector at the low end, stood on that end */
      drawn(id, list) {
        if (!this.gl || this.id === id) return; this.free(); this.id = id; const gl = this.gl, lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; let low = 1e9; list.forEach(m => { if (m.kind !== 'fit') for (let i = 0; i < m.P.length; i += 3) if (m.P[i] < low) low = m.P[i]; });
        const turn = a => { const o = new Float32Array(a.length); for (let i = 0; i < a.length; i += 3) { o[i] = a[i + 1]; o[i + 1] = a[i + 2]; o[i + 2] = a[i]; } return o; };
        this.sets = list.map(m => { const P = turn(m.P); for (let i = 0; i < P.length; i += 3) { P[i + 2] -= low; if (m.kind !== 'fit') for (let k = 0; k < 3; k++) { if (P[i + k] < lo[k]) lo[k] = P[i + k]; if (P[i + k] > hi[k]) hi[k] = P[i + k]; } } return { kind: m.kind, p: this.G.buf(gl, gl.ARRAY_BUFFER, P), n: this.G.buf(gl, gl.ARRAY_BUFFER, turn(m.N)), i: m.index ? this.G.buf(gl, gl.ELEMENT_ARRAY_BUFFER, m.index) : null, n_: m.index ? m.index.length : P.length / 3 }; });
        this.b = {}; this.lo = lo; this.hi = hi; this.say(''); this.stand(0);
      }
      /* the plate under the part, of the size of the printer where it is given */
      stand(under) {
        const { lo, hi } = this, w = hi[0] - lo[0], d = hi[1] - lo[1], own = 1.45 * Math.max(w, d), W = printer.w && printer.d ? printer.w : own, D = printer.w && printer.d ? printer.d : own, c = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2], z = lo[2] - under, step = Math.max(W, D) > 600 ? 50 : Math.max(W, D) > 250 ? 20 : 10, L = [], m = this;
        this.kill(this.floor); for (let x = Math.ceil(-W / 2 / step) * step; x <= W / 2; x += step) L.push(c[0] + x, c[1] - D / 2, z + 0.05, c[0] + x, c[1] + D / 2, z + 0.05); for (let y = Math.ceil(-D / 2 / step) * step; y <= D / 2; y += step) L.push(c[0] - W / 2, c[1] + y, z + 0.05, c[0] + W / 2, c[1] + y, z + 0.05);
        this.floor = [this.plain(box([c[0] - W / 2, c[1] - D / 2, z - 8], [c[0] + W / 2, c[1] + D / 2, z])), this.plain({ P: L, N: L.map((_, i) => (i % 3 === 2 ? 1 : 0)) })]; if (under > 0.5) this.floor.push(this.plain(C.views.solid.turn([[0, 0], [under - 0.05, 0], [under - 0.05, d / 2], [0, d / 2]], { dir: [0, 0, 1], at: [0, 0, z + 0.05] })));
        this.W = W; this.D = D; this.z0 = z; this.step = step; this.mid = c; this.c = [c[0], c[1], (z + hi[2]) / 2]; this.R = Math.hypot(Math.min(W, 1.6 * w), Math.min(D, 1.6 * d), hi[2] - z) / 2; m.draw();
      }
      async load(url, res) { const had = this.url === url && this.b; await super.load(url, res); if (!had && this.b && this.url === url && this.lo) { this.stand(base(res)); } }
      at(p) { const M = this.M, W = this.host.clientWidth, Hh = this.host.clientHeight; return [(M[0] * p[0] + M[4] * p[1] + M[8] * p[2] + M[12] + 1) * W / 2, (1 - (M[1] * p[0] + M[5] * p[1] + M[9] * p[2] + M[13])) * Hh / 2]; }
      draw() {
        const v3 = this.begin(); if (!v3 || !this.lo || !this.mid || !(this.sets || this.b)) return; /* a built part can be read before the plate is placed */ const { gl, M, u } = v3, built = !this.sets; this.M = M; const top = S.zc >= 1 ? 1e9 : this.lo[2] + S.zc * (this.hi[2] - this.lo[2]), col = (k, c) => gl.uniform3fv(u[k], c);
        const put = (m, big, mode) => { gl.bindBuffer(gl.ARRAY_BUFFER, m.p); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0); gl.bindBuffer(gl.ARRAY_BUFFER, m.n); gl.enableVertexAttribArray(1); if (big) gl.vertexAttribPointer(1, 3, gl.SHORT, true, 0, 0); else gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0); if (m.i) { gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, m.i); gl.drawElements(gl.TRIANGLES, big ? m.nt * 3 : m.n_, gl.UNSIGNED_INT, 0); } else gl.drawArrays(mode || gl.TRIANGLES, 0, m.n_); };
        const a = this.cam.yaw; gl.uniform2fv(u.uAx, [Math.cos(a), Math.sin(a)]); gl.uniform1f(u.uBed, this.lo[2] + 0.3); gl.uniform1f(u.uHot, 0); gl.uniform1f(u.uOn, 0); gl.uniform1f(u.uZ, 1e9); gl.uniform1f(u.uOv, 0);
        if (this.floor && this.cam.pitch > -0.02) { col('uCol', [0.36, 0.4, 0.46]); put(this.floor[0]); col('uCol', [0.62, 0.66, 0.72]); put(this.floor[1], false, gl.LINES); } if (this.floor && this.floor[2] && this.cam.pitch > -0.02) { col('uCol', [0.5, 0.45, 0.38]); put(this.floor[2]); }      // from below the plate would hide the part
        gl.uniform1f(u.uZ, top); gl.uniform1f(u.uHot, S.zc < 1 ? 0.007 * (this.hi[2] - this.lo[2]) : 0); gl.uniform1f(u.uOn, built && S.cut ? 1 : 0); gl.uniform1f(u.uOv, built && S.over ? 1 : 0); col('uCut', built && S.cut ? [0.72, 0.42, 0.24] : [0.78, 0.8, 0.83]); col('uCol', [0.78, 0.8, 0.83]); (this.sets || [this.b]).forEach(m => { if (m.kind === 'fit' && !S.fits) return; col('uCol', m.kind === 'mark' ? [0.6, 0.64, 0.7] : m.kind === 'fit' ? [0.42, 0.47, 0.55] : [0.78, 0.8, 0.83]); put(m, built); });
        if (built && this.x && S.fits) { gl.uniform1f(u.uOv, 0); gl.uniform1f(u.uHot, 0); col('uCol', [0.42, 0.47, 0.55]); put(this.x, true); } this.over_(built);
      }
      /* the build direction and the numbered places, over the picture */
      over_(built) {
        const W = this.host.clientWidth, Hh = this.host.clientHeight, { yaw, pitch } = this.cam, eye = [Math.cos(yaw), Math.sin(yaw)], N = v => v.toFixed(1), rt = [-Math.sin(yaw), Math.cos(yaw)], tx = (x, y, t, a) => '<text x="' + N(x) + '" y="' + N(y) + '" text-anchor="' + (a || 'start') + '">' + t + '</text>'; let g = '';
        if (Math.abs(pitch) < 1.2) { const o = 0.62 * Math.max(this.hi[0] - this.lo[0], this.hi[1] - this.lo[1]), p = [this.mid[0] - rt[0] * o, this.mid[1] - rt[1] * o], a = this.at([...p, this.z0]), b = this.at([...p, S.zc >= 1 ? this.hi[2] : Math.max(this.z0 + 12, this.lo[2] + S.zc * (this.hi[2] - this.lo[2]))]); a[0] = b[0] = Math.max(26, a[0]); g += '<g class="pl-dir"><path d="M' + N(a[0]) + ' ' + N(a[1]) + 'V' + N(b[1] + 8) + '"/><path class="h" d="M' + N(b[0]) + ' ' + N(b[1]) + 'l-6 12h12Z"/><text transform="translate(' + N(a[0] - 8) + ' ' + N((a[1] + b[1]) / 2) + ') rotate(-90)" text-anchor="middle">Build direction' + (S.zc < 1 ? '' : ', ' + C.mmT(this.hi[2] - this.z0, 0)) + '</text></g>'; }
        const hot = reached(); let line_ = 0;      // the names of the places just reached stand in the corner
        S.marks.forEach((k, i) => {
          if (k.hi != null && S.zc < 1 && k.hi > this.lo[2] + S.zc * (this.hi[2] - this.lo[2])) return; let p = k.at, back = false;
          if (p) { const near = (p[0] - this.mid[0]) * eye[0] + (p[1] - this.mid[1]) * eye[1]; back = built && S.cut ? Math.abs(near) > 3 : near < -1; } else { const pts = []; for (let d = -90; d <= 90; d += 6) { const t = yaw + d * Math.PI / 180; pts.push(this.at([k.r * Math.cos(t), k.r * Math.sin(t), k.hi])); } g += '<path class="pl-ring" d="M' + pts.map(a => N(a[0]) + ' ' + N(a[1])).join('L') + '"/>'; p = [k.r * Math.cos(yaw + 1.3), k.r * Math.sin(yaw + 1.3), k.hi]; }
          const [x, y] = this.at(p); g += '<g class="pl-pin' + (back ? ' back' : '') + (hot.includes(i) ? ' hot' : '') + (S.sel === i ? ' on' : '') + '" data-plpin="' + i + '"><title>' + H(k.t) + (back ? (built && S.cut ? ', not in this cut' : ', on the far side') : '') + '</title><circle cx="' + N(x) + '" cy="' + N(y) + '" r="10"/><text x="' + N(x) + '" y="' + N(y + 4) + '" text-anchor="middle">' + (i + 1) + '</text></g>';
          if (hot.includes(i)) { const z = this.lo[2] + S.zc * (this.hi[2] - this.lo[2]), f = (z - k.hi) / (0.05 * (this.hi[2] - this.lo[2])) * 4 % 1; g += '<circle class="pl-glow" cx="' + N(x) + '" cy="' + N(y) + '" r="' + N(11 + 16 * f) + '" opacity="' + (1 - f).toFixed(2) + '"/>' + tx(10, 20 + 17 * line_++, (i + 1) + '  ' + H(k.t)); }
        });
        if (this.cam.pitch > -0.02) g += tx(10, Hh - 10, 'Plate ' + (printer.w && printer.d ? C.mmT(this.W, 0) + ' x ' + C.mmT(this.D, 0) + ', ' : 'size not given, ') + 'a square is ' + C.mmT(this.step, 0)); g += tx(W - 10, 18, built ? 'Built part' : this.id === 'wall' ? (C.HERO && !C.HERO.settled() ? 'Wall only, the finished engine is being drawn' : 'Wall only, a drawing') : 'Drawing of the finished engine', 'end');
        this.mk.innerHTML = '<svg class="pl-o" width="' + W + '" height="' + Hh + '">' + g + '</svg>';
      }
      fly(k) { const t = k.at ? Math.atan2(k.at[1], k.at[0]) : this.cam.yaw, p = k.at || [0, 0, k.hi], c = this.cam, d = p.map((v, i) => v - this.c[i]); c.yaw = t - 0.25; c.pitch = k.under ? -0.35 : 0.12; c.z = 2.4; const s = Math.sin(c.yaw), o = Math.cos(c.yaw), cp = Math.cos(c.pitch), sp = Math.sin(c.pitch); c.px = -s * d[0] + o * d[1]; c.py = -sp * o * d[0] - sp * s * d[1] + cp * d[2]; this.draw(); }
    };
    return new View(host);
  };
  /* of the drawn engine: the metal of one piece, the lettering that is printed with it, and the bought parts that are screwed in afterwards */
  const kind = n => { const m = /^mark(\d+)-raised/.exec(n); if (m) return ['chamber', 'nozzle', 'flange'].includes((((engine.cfg.engraving || {}).marks || []).filter(k => k.on !== false)[+m[1]] || {}).place || 'chamber') ? 'mark' : ''; return /^(body-|isogrid)/.test(n) ? 'body' : /^fit-/.test(n) ? 'fit' : ''; };
  const picture = P => {
    const h = q('#plView'); if (!S.view || S.view.host !== h) { if (S.view) S.view.end(); S.view = make(h); } const v = S.view, r = P.res, m = C.model; if (!v.gl) return;
    if (r && r.urls && r.urls.preview) { if (v.sets) v.free(); v.load(r.urls.preview, r); return; }
    const d = C.HERO && C.HERO.meshes(() => { if (open()) render(); }), l = d && !d.draft ? d.meshes.map(k => Object.assign({ kind: kind(k.name) }, k)).filter(k => k.kind) : [];
    if (l.length) v.drawn(d.key, l); else if (m && m.S && v.id !== 'wall' && !v.sets) { const st = 2, x = m.cx.filter((_, i) => i % st === 0 || i === m.cx.length - 1), o = C.views.solid.turn(x.map(a => [a, m.rAt(a)]).concat(x.slice().reverse().map(a => [a, m.rAt(a) + m.wallAt(a) + m.hAt(a) + m.shellT])), { n: 120 }); v.drawn('wall', [o]); }
  };

  /* places on the metal, numbered as in the list: a point, or a ring round the engine at a height */
  const places = (P, l) => {
    const m = C.model, r = P.res, zc0 = r && m ? r.bbox[1][2] - (m.xmax - m.xmin) : 0, R = z => { const x = Math.max(m.xmin, Math.min(m.xmax, z - zc0 + m.xmin)); return m.rAt(x) + m.wallAt(x) + m.hAt(x) + m.shellT + 0.6; }, eng = r && C.ENGRAVE ? C.ENGRAVE.meshes(() => { if (open()) render(); }) : null; const used = new Set(); S.marks = []; if (!r || !m || !m.S) return;
    for (const k of l) {
      if (!['fail', 'open'].includes(k.st)) continue; let at = k.at || null, hi = k.z != null ? k.z : k.x != null ? k.x - m.xmin + zc0 : null;
      if (k.mark && eng) { const e = eng.find(x => x.name === k.mark && x.positions && !used.has(x)); if (e) { used.add(e); const c = e.positions; at = [c[1], c[2], c[0] + zc0]; } }
      if (at) hi = at[2]; if (hi == null) continue; k.n = S.marks.push({ t: k.t, at, hi, r: R(hi), under: k.g === 'hang' });
    }
  };

  /* ---------------- the page ---------------- */
  const put = (id, h) => { const e = q(id); if (e && e._h !== h) { e._h = h; C.keepFocus(e, () => { e.innerHTML = h; }); } };
  const ICON = { pass: GL.pass, fail: GL.fail, open: GL.warn, info: GL.idle }, WORD = { pass: 'Pass', fail: 'Fail', open: 'NOT CHECKED', info: 'For information' }, word = r => (/^At the limit within/.test(r.note || '') ? 'At the limit' : WORD[r.st]);
  const val = v => (v === true ? 'yes' : v === false ? 'no' : v == null ? '' : typeof v === 'number' ? String(+v.toFixed(2)) : H(v)), near = r => ((r.st === 'fail' || word(r) === 'At the limit') && typeof r.v === 'number' && typeof r.lim === 'number' && r.v !== r.lim && val(r.v) === val(r.lim) ? String(+r.v.toPrecision(4)) : val(r.v));      // a miss by a hair keeps the digits that show it
  /* the checks count from the injector face and call it x_c */
  const from = t => String(t || '').replace(/x_c (-?\d+(?:\.\d+)?(?: to \d+(?:\.\d+)?)?(?: mm)?(?: of \d+(?:\.\d+)?)?)/g, '$1 from the injector');
  const line = r => '<div class="pl-r' + (r.sub ? ' sub' : '') + (r.n ? ' go' : '') + (r.n && S.sel === r.n - 1 ? ' on' : '') + '"' + (r.n ? ' data-plpin="' + (r.n - 1) + '" tabindex="0" role="button"' : '') + '>' + (r.n ? '<i>' + r.n + '</i>' : '<s></s>') + '<span' + (r.st === 'pass' ? ' title="' + H(from(r.note)) + '"' : '') + '>' + H(r.t) + (r.st === 'pass' ? '' : '<small>' + H(from(r.note)) + '</small>') + '</span><b>' + near(r) + (r.v != null && r.v !== '' && r.u && typeof r.v !== 'boolean' ? ' ' + r.u : '') + (r.lim != null && r.lim !== '' ? '<small>limit ' + H(String(r.lim)) + '</small>' : '') + '</b><em>' + ICON[r.st] + word(r) + '</em></div>';
  const list = (P, l) => Object.keys(GROUPS).map(g => { const k = l.filter(r => r.g === g); if (!k.length) return ''; const f = count(k, 'fail'), o = count(k, 'open'), n = k.filter(r => !r.sub && r.st !== 'info').length, s = f ? 'fail' : o ? 'open' : n ? 'pass' : 'info'; return '<details class="pl-g" data-plg="' + g + '"' + ((S.shut || {})[g] === undefined ? (f || k.some(r => r.n) ? ' open' : '') : S.shut[g] ? '' : ' open') + '><summary>' + ICON[s] + '<b>' + GROUPS[g] + '</b><span>' + (f ? f + ' of ' + n + (f === 1 && n === 1 ? ' fails' : ' fail') + (o ? ', ' + o + ' NOT CHECKED' : '') : o ? o + ' of ' + n + ' NOT CHECKED' : n ? (n === 1 ? 'Passes' : 'All ' + n + ' pass') : 'For information') + '</span></summary>' + k.map(line).join('') + (g === 'wall' && C.printLimitsMissing().length ? '<div class="act"><button class="bt sm" data-plusual>Set the usual limits of a laser powder bed</button></div>' : '') + '</details>'; }).join('')
    + (P.res ? '' : '<div class="pl-wait"><b>Waiting for the built part: NOT CHECKED</b>' + ['hang', 'clean', 'mark', 'port'].filter(g => g !== 'mark' || ((engine.cfg.engraving || {}).marks || []).some(k => k.on !== false)).map(g => '<span>' + GL.warn + GROUPS[g] + '</span>').join('') + '<span>' + GL.warn + 'Fits the printer, wall thickness as built</span></div>');
  const fields = () => '<div class="pl-m' + (SIDES.every(s => printer[s[0]]) ? '' : ' ask') + '"><b>Your printer</b>' + SIDES.map(([k, t]) => '<label>' + t + ' <input type="number" min="1" step="any" data-plm="' + k + '" value="' + (printer[k] ? +KIND.Lmm.to(printer[k] / 1e3).toPrecision(6) : '') + '" placeholder="?" class="' + (printer[k] ? '' : 'miss') + '"> ' + ku('Lmm') + '</label>').join('') + '</div>';
  const next = (P, s) => '<b>Next</b>' + (P.res ? '<a class="bt sm" href="' + H(P.res.urls.stl) + '" download>Download the STL to print</a>' : '') + '<button class="bt sm" data-brgo="9.6/assembly">Every number of the part</button><button class="bt sm" data-brgo="9.3">Other files</button><button class="bt sm" data-brgo="9.5">Freeze as built</button>' + (P.res && s === 'fail' ? '<span class="hint">The STL can be downloaded, but this page says it is not ready.</span>' : '');
  const render = () => {
    if (!open()) return; if (C.CADP) C.CADP.ask(); const P = part(), l = rows(P); places(P, l); const [s, w, t] = verdict(P, l), r = P.res;
    put('#plSay', '<div class="pl-v ' + s + '">' + (s === 'idle' ? GL.idle : GL[s]) + '<div><b>' + w + '</b><span>' + H(t) + (!r && P.why ? ' ' + H(P.why) + '.' : '') + (r && r.coarse ? ' Built with coarse voxels, so small gaps and thin walls are not shown.' : '') + '</span></div>' + (P.busy || r || P.why ? '' : '<button class="bt sm def" data-plbuild>Build the engine part</button>') + '</div>' + (P.busy ? C.progBox('cad_part', 'Engine assembly') : ''));
    put('#plList', fields() + list(P, l)); put('#plNext', next(P, s)); const tools = q('#plTools'); tools.querySelectorAll('[data-built]').forEach(e => { e.hidden = !r; }); const ff = q('#plFitL'); picture(P); if (ff) ff.hidden = !(r ? r.urls && r.urls.fittings_preview : S.view && (S.view.sets || []).some(m => m.kind === 'fit')); layer(); if (S.view) S.view.draw();
  };
  const layer = () => { const v = S.view, o = q('#plZo'), b = q('#plPlay'); if (o && v && v.lo) o.textContent = S.zc >= 1 ? 'whole part' : C.mmT(S.zc * (v.hi[2] - v.lo[2]), 0) + ' of ' + C.mmT(v.hi[2] - v.lo[2], 0); if (b) b.textContent = S.play ? 'Stop' : 'Play the print'; const z = q('#plZ'); if (z && document.activeElement !== z) z.value = S.zc; const hot = reached(); document.querySelectorAll('.pl-r[data-plpin]').forEach(e => e.classList.toggle('hot', hot.includes(+e.dataset.plpin))); };
  /* the problem places that the print has just reached: while there is one it goes slower, so that there is time to read it */
  const reached = () => { const v = S.view; if (!v || !v.lo || S.zc >= 1) return []; const h = v.hi[2] - v.lo[2], z = v.lo[2] + S.zc * h; return S.marks.map((k, i) => i).filter(i => S.marks[i].hi <= z && z - S.marks[i].hi < 0.05 * h); };
  let last = 0;
  const step = now => { if (!S.play || !open()) { S.play = 0; layer(); return; } const dt = last ? Math.min(0.1, (now - last) / 1000) : 0; last = now; S.zc = Math.min(1, S.zc + dt / (reached().length ? 40 : 12)); if (S.zc >= 1) { S.play = 0; last = 0; } layer(); if (S.view) S.view.draw(); if (S.play) S.play = requestAnimationFrame(step); };
  const bt = (k, t) => '<button class="bt sm" data-pllook="' + k + '">' + t + '</button>';
  C.PLATE = { render, rows, verdict, kind, html: () => C.card('sec-plate', 'print-check', 'The finished engine on the build plate', 'nozzle up, as it is printed', '<div id="plSay"></div><div class="pl-two"><div><div id="plView" class="cad-v pl-view"></div><div class="act" id="plTools">' + bt('iso', 'Above') + bt('side', 'Side') + bt('below', 'Below') + '<label>Printed up to <input type="range" id="plZ" min="0.02" max="1" step="0.005" value="1" aria-label="Height printed so far"></label><b id="plZo"></b><button class="bt sm" id="plPlay">Play the print</button><label data-built title="Down-facing surfaces by overhang from vertical: 0° is blue, 45° and more is red"><input type="checkbox" id="plOver"> Overhang, 0° blue to 45° red</label><label data-built><input type="checkbox" id="plCut"> Cut open</label><label id="plFitL" title="Bought parts, screwed in after the print"><input type="checkbox" id="plFit"> Fittings</label></div></div><div id="plList"></div></div><div class="act pl-n" id="plNext"></div>') };
  const own = () => verdict(part(), rows(part()));
  C.branch('9.16', { act: { get label() { return part().res ? 'Build it again' : 'Build the engine part'; }, doing: 'Building', run: () => C.CADP.build('assembly'), busy: () => part().busy, off: () => part().why }, key: () => (part().res ? own()[1].toLowerCase() : part().why === 'Reading the CAD tool' ? '' : 'not built'), st: () => { if (!(engine.cfg.cooling || []).length) return ['idle', '']; const [s, w, t] = own(); return [s, w + '. ' + t]; } });
  document.addEventListener('click', e => {
    const t = e.target.closest && e.target.closest('[data-pllook],[data-plbuild],[data-plpin],[data-plusual],#plPlay'); if (!t) return;
    if (t.dataset.pllook) S.view && S.view.look(t.dataset.pllook); else if (t.dataset.plbuild !== undefined) C.CADP.build('assembly'); else if (t.dataset.plusual !== undefined) C.setPrintLimits(); else if (t.id === 'plPlay') { if (S.play) { cancelAnimationFrame(S.play); S.play = 0; layer(); } else { if (S.zc >= 1) S.zc = 0.02; S.play = requestAnimationFrame(step); } }
    else { S.sel = +t.dataset.plpin; if (S.view && S.marks[S.sel]) S.view.fly(S.marks[S.sel]); render(); }
  });
  document.addEventListener('keydown', e => { const r = e.target.matches && e.target.matches('.pl-r[data-plpin]'); if (r && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); e.target.click(); } });
  document.addEventListener('toggle', e => { const d = e.target; if (d.dataset && d.dataset.plg) (S.shut = S.shut || {})[d.dataset.plg] = !d.open; }, true);
  document.addEventListener('input', e => { const i = e.target.id; if (i === 'plZ') { S.zc = +e.target.value; S.play = 0; } else if (i === 'plOver') S.over = e.target.checked; else if (i === 'plCut') S.cut = e.target.checked; else if (i === 'plFit') S.fits = e.target.checked; else return; layer(); if (S.view) S.view.draw(); });
  document.addEventListener('change', e => { const k = e.target.dataset && e.target.dataset.plm; if (!k) return; const v = num(e.target.value); printer[k] = v > 0 ? +(KIND.Lmm.from(v) * 1e3).toFixed(3) : null; try { localStorage.setItem(KEY, JSON.stringify(printer)); } catch (er) { /* private window */ } const P = part(); if (S.view && S.view.lo) S.view.stand(P.res ? base(P.res) : 0); render(); C.renderTree(); });
})(CAE);
