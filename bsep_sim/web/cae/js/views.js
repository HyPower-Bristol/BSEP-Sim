// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of a branch. The picture of the whole engine stays at the top of every page. Under it a branch can have views of its own, such as a close-up
   with live dimensions or a section, each to scale and drawn from the open design. Every view has a letter, and a frame with that letter on the engine shows where it is.

   CAE.views.add('2.2/throat', [{
     id: 'thr', title: 'Throat',
     sub: m => 'half section',              // optional, beside the title
     box: m => [x0, r0, x1, r1],            // optional, the frame on the engine: mm from the throat and from the axis
     when: m => true,                       // optional, false leaves the view out
     left: true,                            // the letter at the left corner of the frame, where the right one is taken
     h: 260, wide: false,                   // height in px. wide: a row of its own
     x: true, at: true,                     // x: runs along the engine in mm, so it shares the station line. at: a section at the station, drawn again when it moves
     draw(d, m) { ... }                     // d: the drawing kit below, m: CAE.model. Return a text to show it in place of a drawing that cannot be made yet
   }]);

   A feature carries the key of its input row (f: 'r1', the k of CAE.ROWS). Pointing at it marks it in every view and in the inputs, and a click goes to its box.
   The kit works in the unit of the drawing (mm). d.frame() sets the scale, equal on both axes, and everything after it is placed in mm. */
(function (C) {
  const { A, H } = C, N = v => (Math.round(v * 10) / 10).toString();

  /* ================================================================ the drawing kit ================================================================ */
  const TONE = { ink: 'var(--ink)', soft: 'var(--ink2)', line: 'var(--axis)', mod: 'var(--mod)', bad: 'var(--crit)' };
  const Kit = function (W, Hh, id) { this.W = W; this.H = Hh; this.g = []; this.boxes = []; this.defs = {}; this.u = id || ''; };
  const K = Kit.prototype;
  /* o: pad [top, right, bottom, left] in px, sx and sy: a drawing that is stretched on purpose gives both scales itself */
  K.frame = function (x0, y0, x1, y1, o) {
    o = o || {}; const p = o.pad || [26, 30, 30, 30], w = this.W - p[1] - p[3], h = this.H - p[0] - p[2], sx = w / (x1 - x0), sy = h / (y1 - y0), s = Math.min(sx, sy);
    this.s = o.free ? sx : s; this.sy = o.free ? sy : s; this.ox = p[3] + (w - (x1 - x0) * this.s) / 2; this.oy = p[0] + (h - (y1 - y0) * this.sy) / 2 + (y1 - y0) * this.sy; this.x0 = x0; this.y0 = y0; this.x1 = x1; this.y1 = y1; return this;
  };
  K.X = function (x) { return this.ox + (x - this.x0) * this.s; };
  K.Y = function (y) { return this.oy - (y - this.y0) * this.sy; };
  K.raw = function (s, f) { this.g.push(f ? '<g data-f="' + H(f) + '">' + s + '</g>' : s); return this; };
  const tone = c => TONE[c] || c || 'currentColor';
  const D = function (k, pts, close) { return pts.map((p, i) => (i ? 'L' : 'M') + N(k.X(p[0])) + ' ' + N(k.Y(p[1]))).join('') + (close ? 'Z' : ''); };
  /* a line through points. o: c colour, w width, dash, f feature, fill, close, op */
  K.path = function (pts, o) {
    o = o || {}; const d = D(this, pts, o.close || o.fill);
    return this.raw((o.f && !o.fill ? '<path d="' + d + '" class="hit"/>' : '') + '<path d="' + d + '" fill="' + (o.fill || 'none') + '" stroke="' + (o.c === 'none' ? 'none' : tone(o.c)) + '" stroke-width="' + (o.w || 1.2) + '"' + (o.dash ? ' stroke-dasharray="' + o.dash + '"' : '') + (o.op ? ' opacity="' + o.op + '"' : '') + (o.fill ? ' class="ar"' : '') + '/>', o.f);
  };
  K.circle = function (x, y, r, o) { o = o || {}; return this.raw('<circle cx="' + N(this.X(x)) + '" cy="' + N(this.Y(y)) + '" r="' + N(r * this.s) + '" fill="' + (o.fill || 'none') + '" stroke="' + (o.c === 'none' ? 'none' : tone(o.c)) + '" stroke-width="' + (o.w || 1.2) + '"' + (o.dash ? ' stroke-dasharray="' + o.dash + '"' : '') + (o.fill ? ' class="ar"' : '') + '/>', o.f); };
  /* a part that is cut is hatched, as on a drawing. turn: the neighbour part is hatched the other way */
  K.hatch = function (fill, turn) { const id = 'vxh' + this.u + '-' + Object.keys(this.defs).length, k = fill + !!turn; if (!this.defs[k]) this.defs[k] = [id, '<pattern id="' + id + '" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(' + (turn ? 135 : 45) + ')"><rect width="6" height="6" fill="' + fill + '"/><path d="M0 0V6" stroke="#0e1117" stroke-opacity=".28" stroke-width="1.1"/></pattern>']; return 'url(#' + this.defs[k][0] + ')'; };
  K.axis = function (y) { y = y || 0; const a = this.X(this.x0) - 10, b = this.X(this.x1) + 10; return this.raw('<path d="M' + N(a) + ' ' + N(this.Y(y)) + 'H' + N(b) + '" stroke="var(--axis)" stroke-dasharray="14 3 2 3" fill="none"/>'); };
  const width = (t, sz) => String(t).replace(/<[^>]+>/g, '').length * (sz || 12) * 0.59;
  const hits = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
  /* text in px. Every label keeps its box, so that one placed later with K.note can keep clear of it */
  K.textPx = function (x, y, t, o) {
    o = o || {}; const a = o.a || 'middle', w = width(t, o.sz); x = a === 'start' ? Math.min(x, this.W - w - 3) : a === 'end' ? Math.max(x, w + 3) : Math.max(w / 2 + 3, Math.min(this.W - w / 2 - 3, x)); const l = a === 'start' ? x : a === 'end' ? x - w : x - w / 2;
    this.boxes.push([l - 2, y - 11, l + w + 2, y + 4]);
    return this.raw('<text x="' + N(x) + '" y="' + N(y) + '" text-anchor="' + a + '" fill="' + tone(o.c) + '"' + (o.b ? ' font-weight="600"' : '') + (o.sz ? ' style="font-size:' + o.sz + 'px"' : '') + '>' + t + '</text>', o.f);
  };
  K.text = function (x, y, t, o) { return this.textPx(this.X(x), this.Y(y), t, o); };
  const arrow = (x, y, a) => 'M' + N(x) + ' ' + N(y) + 'L' + N(x - 7 * Math.cos(a) + 2.4 * Math.sin(a)) + ' ' + N(y - 7 * Math.sin(a) - 2.4 * Math.cos(a)) + 'L' + N(x - 7 * Math.cos(a) - 2.4 * Math.sin(a)) + ' ' + N(y - 7 * Math.sin(a) + 2.4 * Math.cos(a)) + 'Z';
  const LN = (d, x) => '<path d="' + d + '" fill="none" stroke="currentColor" stroke-width="1"' + (x || '') + '/>', AR = d => '<path d="' + d + '" fill="currentColor"/>';
  /* a dimension between two points, off px to the left of the way from p to r. o: f, along 'x' or 'y' measures only that way,
     side 1 or -1 puts the text of an upright one to the right or left, and pos 0 to 1 places it along the line, to keep it off a centre line */
  K.dim = function (p, r, off, t, o) {
    o = o || {}; const a = [this.X(p[0]), this.Y(p[1])], b = [this.X(r[0]), this.Y(r[1])]; let ux, uy;
    if (o.along === 'x') { ux = Math.sign(b[0] - a[0]) || 1; uy = 0; } else if (o.along === 'y') { ux = 0; uy = Math.sign(b[1] - a[1]) || 1; } else { const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; ux = (b[0] - a[0]) / l; uy = (b[1] - a[1]) / l; }
    const nx = uy, ny = -ux, h = q => q[0] * nx + q[1] * ny, base = off >= 0 ? Math.max(h(a), h(b)) + off : Math.min(h(a), h(b)) + off, foot = q => { const k = base - h(q); return [q[0] + nx * k, q[1] + ny * k]; }, A_ = foot(a), B_ = foot(b), sg = Math.sign(off) || 1, L = Math.hypot(B_[0] - A_[0], B_[1] - A_[1]), ang = Math.atan2(uy, ux), w = width(t), flat = Math.abs(uy) < 0.35, short = L < 20;
    const ext = (q, Q) => (Math.hypot(Q[0] - q[0], Q[1] - q[1]) < 4 ? '' : 'M' + N(q[0] + nx * 3 * sg) + ' ' + N(q[1] + ny * 3 * sg) + 'L' + N(Q[0] + nx * 4 * sg) + ' ' + N(Q[1] + ny * 4 * sg));
    let s = LN(ext(a, A_) + ext(b, B_), ' opacity=".55"') + (short ? LN('M' + N(A_[0] - ux * 14) + ' ' + N(A_[1] - uy * 14) + 'L' + N(B_[0] + ux * 14) + ' ' + N(B_[1] + uy * 14)) + AR(arrow(A_[0], A_[1], ang) + arrow(B_[0], B_[1], ang + Math.PI)) : LN('M' + N(A_[0]) + ' ' + N(A_[1]) + 'L' + N(B_[0]) + ' ' + N(B_[1])) + AR(arrow(A_[0], A_[1], ang + Math.PI) + arrow(B_[0], B_[1], ang)));
    const mx = (A_[0] + B_[0]) / 2, my = (A_[1] + B_[1]) / 2, out = flat && L < w + 16, kit = new Kit(this.W, this.H);      /* a text that does not fit between the arrows stands beside them */
    const xr = Math.max(A_[0], B_[0]) + 18, xl = Math.min(A_[0], B_[0]) - 18, fits = xr + w < this.W - 4; if (flat && (!out || !fits && xl - w < 4)) kit.textPx(mx, my - 5, t); else if (flat) kit.textPx(fits ? xr : xl, my + 4, t, { a: fits ? 'start' : 'end' }); else { const right = o.side ? o.side > 0 : nx * sg > 0; const k = o.pos == null ? 0.5 : o.pos; kit.textPx(A_[0] + (B_[0] - A_[0]) * k + (right ? 7 : -7), A_[1] + (B_[1] - A_[1]) * k + 4, t, { a: right ? 'start' : 'end' }); }
    this.boxes.push(...kit.boxes); return this.raw('<path class="hit" d="M' + N(A_[0]) + ' ' + N(A_[1]) + 'L' + N(B_[0]) + ' ' + N(B_[1]) + '"/>' + s + kit.g.join(''), o.f);
  };
  /* a radius: an arrow from the centre to the arc at the angle a (degrees, 0 to the right, 90 up). A centre outside the drawing is left out and the line starts inside */
  K.rad = function (cx, cy, r, a, t, o) {
    o = o || {}; const t_ = a * Math.PI / 180, ex = this.X(cx + r * Math.cos(t_)), ey = this.Y(cy + r * Math.sin(t_)), l = Math.min(r * this.s, o.len || 60), sx = ex - l * Math.cos(t_), sy = ey + l * Math.sin(t_), cen = l >= r * this.s - 0.5, k = new Kit(this.W, this.H);
    k.textPx(sx + (o.side || (Math.cos(t_) > 0 ? -1 : 1)) * 7, sy + (o.dy == null ? -5 : o.dy), t, { a: (o.side || (Math.cos(t_) > 0 ? -1 : 1)) > 0 ? 'start' : 'end' }); this.boxes.push(...k.boxes);
    return this.raw('<path class="hit" d="M' + N(sx) + ' ' + N(sy) + 'L' + N(ex) + ' ' + N(ey) + '"/>' + LN('M' + N(sx) + ' ' + N(sy) + 'L' + N(ex) + ' ' + N(ey)) + AR(arrow(ex, ey, -t_)) + (cen ? '<circle cx="' + N(sx) + '" cy="' + N(sy) + '" r="2.4" fill="currentColor"/>' : '') + k.g.join(''), o.f);
  };
  /* the angle at a point between the direction 0 (or o.from) and a, in degrees, with an arc of R px */
  K.angle = function (x, y, a, t, o) {
    o = o || {}; const f = (o.from || 0) * Math.PI / 180, b = a * Math.PI / 180, R = o.R || 46, cx = this.X(x), cy = this.Y(y), P = (q, r) => N(cx + r * Math.cos(q)) + ' ' + N(cy - r * Math.sin(q)), m = (f + b) / 2, k = new Kit(this.W, this.H), right = Math.cos(m) >= 0;
    k.textPx(cx + (R + 6) * Math.cos(m), cy - (R + 6) * Math.sin(m) + (Math.abs(Math.sin(m)) < 0.16 ? (b > f ? -6 : 15) : 4), t, { a: right ? 'start' : 'end' }); this.boxes.push(...k.boxes);
    return this.raw(LN('M' + N(cx) + ' ' + N(cy) + 'L' + P(f, R + 10), ' stroke-dasharray="5 3"') + LN('M' + P(f, R) + 'A' + R + ' ' + R + ' 0 0 ' + (b > f ? 0 : 1) + ' ' + P(b, R)) + '<path class="hit" d="M' + P(f, R) + 'A' + R + ' ' + R + ' 0 0 ' + (b > f ? 0 : 1) + ' ' + P(b, R) + '"/>' + k.g.join(''), o.f);
  };
  /* a name with a line to a point. dx, dy: where the text goes from there, in px. It moves up or down until it is clear of the texts before it */
  K.note = function (x, y, dx, dy, t, o) {
    o = o || {}; const px = this.X(x), py = this.Y(y), a = dx < 0 ? 'end' : 'start', w = width(t); let tx = Math.max(a === 'end' ? w + 4 : 4, Math.min(a === 'end' ? this.W - 4 : this.W - w - 4, px + dx)), ty = py + dy;
    const at = v => [a === 'end' ? tx - w - 2 : tx - 2, v - 11, a === 'end' ? tx + 2 : tx + w + 2, v + 4], free = v => v > 11 && v < this.H - 3 && !this.boxes.some(b => hits(at(v), b)); for (let i = 1; i < 24 && !free(ty); i++) { const v = py + dy + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 8; if (free(v)) { ty = v; break; } }
    const k = new Kit(this.W, this.H); k.textPx(tx, ty, t, { a }); this.boxes.push(...k.boxes);
    return this.raw(LN('M' + N(px) + ' ' + N(py) + 'L' + N(tx + (a === 'end' ? 3 : -3)) + ' ' + N(ty - 4)) + '<circle cx="' + N(px) + '" cy="' + N(py) + '" r="2" fill="currentColor"/>' + k.g.join(''), o.f);
  };
  /* a colour key along the top: [[colour, name]] */
  K.key = function (l) { let x = 8; for (const [c, t] of l) { this.raw('<path d="M' + N(x) + ' 12h14" stroke="' + c + '" stroke-width="3"/>'); this.textPx(x + 19, 16, t, { a: 'start' }); x += 34 + width(t); } return this; };
  K.scale = function () { const k = this.s * 25.4 / 96; return k >= 1 ? sigN(k) + ' : 1' : '1 : ' + sigN(1 / k); };      /* at 96 px to the inch */
  const sigN = v => (v >= 10 ? Math.round(v) : Math.round(v * 10) / 10);
  K.svg = function (label) { return '<svg width="' + this.W + '" height="' + this.H + '" viewBox="0 0 ' + this.W + ' ' + this.H + '" role="img" aria-label="' + H(label) + '"><defs>' + Object.values(this.defs).map(x => x[1]).join('') + '</defs>' + this.g.join('') + '</svg>'; };

  /* the wall of the chamber between two stations, as points in mm */
  const wall = (m, a, b) => [[a, m.rAt(a)]].concat(m.cx.map((x, i) => [x, m.cr[i]]).filter(p => p[0] > a && p[0] < b), [[b, m.rAt(b)]]);

  /* the wall as it is built, cut along the axis: gas, liner, channel and outer wall between two stations, each layer at its true thickness. Returns the outer edge */
  const COL = { gas: '#fdf1e4', fluid: '#a9d3e6', shell: '#cfd4dc', get liner() { return ((C.view3d && C.view3d._build.finishOf(engine.cfg.liner, 'liner', true)) || ['#dba588'])[0]; } };
  const layers = (d, m, a, b) => {
    const gx = m.gxs, gr = gx.map(m.rAt), jacket = !!m.S, D_ = [x => m.wallAt(x), x => m.wallAt(x) + m.hAt(x), x => m.wallAt(x) + m.hAt(x) + m.shellT].map(f => { const e = WALL_EDGE(gx, gr, gx.map(f), 6); return x => C.interp(gx, e, x); }), xs = wall(m, a, b).map(p => p[0]), R = [m.rAt].concat(jacket ? D_ : [D_[2]]), line = f => xs.map(x => [x, f(x)]), band = (f, g, fill, o) => d.path(line(f).concat(line(g).reverse()), Object.assign({ fill, c: 'none' }, o));
    band(() => 0, R[0], COL.gas); band(R[0], R[1], d.hatch(COL.liner), { f: 'liner' }); if (jacket) { band(R[1], R[2], COL.fluid, { f: 'chan' }); band(R[2], R[3], d.hatch(COL.shell, true), { f: 'shell' }); }
    R.forEach((f, i) => d.path(line(f), { c: 'ink', w: i ? 0.9 : 1.6 })); return R[R.length - 1];
  };

  /* ================================================================ the strip of views ================================================================ */
  const V = C.views = { of: {}, Kit, wall, layers, COL };
  V.add = (id, list) => { V.of[id] = (V.of[id] || []).concat(list); };
  const now = () => { const k = C.nodeNow && C.nodeNow(), m = C.model; if (!k || k.res || !m || C.gated && C.gated(k.id)) return []; return (V.of[k.id] || []).filter(v => !v.when || v.when(m)).map((v, i) => Object.assign({ L: String.fromCharCode(65 + i) }, v)); };
  if (typeof document === 'undefined') return;
  const { q, qa } = C, big = new Set(); let shown = [], stick = '';
  const draw1 = (fig, v, m) => {
    const host = q('.vxb', fig), W = Math.floor(host.clientWidth), on = big.has(v.id); if (W < 60) return; const d = new Kit(W, Math.round((v.h || 260) * (on ? 1.7 : 1) * (W < 420 ? 0.9 : 1)), v.id);
    let t; try { t = v.draw(d, m); } catch (e) { console.error(e); t = 'Not available for this design.'; }
    const sub = typeof t === 'string' ? '' : [v.sub ? v.sub(m, d) : '', d.s && !v.noScale && d.s === d.sy ? d.scale() : ''].filter(Boolean).join(', '), h = typeof t === 'string' ? '<div class="empty">' + H(t) + '</div>' : d.svg(v.title + (sub ? ', ' + sub : ''));
    if (host._h !== h) { host._h = h; host.innerHTML = h; } fig._d = typeof t === 'string' ? null : d; const s = q('.sub', fig); if (s.textContent !== sub) s.textContent = sub;
  };
  V.draw = () => {
    const tl = q('#top>.topl'); if (!tl) return; let el = q('#vx'); const m = C.model; shown = A.mode === 'design' && !A.emb ? now() : [];
    if (!shown.length) { if (el) el.remove(); return; }
    if (!el) { el = document.createElement('div'); el.id = 'vx'; } const up = q('.lcol', tl) ? q('#vp') : q('#top'); if (up.nextElementSibling !== el) up.after(el);      /* the whole width under the picture and the inputs, or under the picture alone where a column of cards stands beside it */
    const key = shown.map(v => v.id).join() + C.nodeNow().id; if (el._k !== key) { el._k = key; stick = ''; el.innerHTML = shown.map(v => '<figure class="vx' + (v.wide ? ' row' : '') + '" data-v="' + v.id + '"><figcaption><i>' + v.L + '</i><b>' + H(v.title) + '</b><span class="sub"></span><button class="bt sm" data-vxbig="' + v.id + '"></button></figcaption><div class="vxb"></div></figure>').join(''); }
    el.dataset.n = shown.length;
    for (const v of shown) { const f = q('figure[data-v="' + v.id + '"]', el), on = big.has(v.id), b = q('[data-vxbig]', f); f.classList.toggle('big', on); if (b.textContent !== (on ? 'Smaller' : 'Larger')) b.textContent = on ? 'Smaller' : 'Larger'; }
    for (const v of shown) draw1(q('figure[data-v="' + v.id + '"]', el), v, m);
    marks(m); mark(stick); station();
  };
  /* the frames on the picture of the whole engine */
  const marks = m => {
    const g = q('#vpg'), e = C.vpE; if (!g || !e) return; qa('.vxm', g).forEach(x => x.remove()); const t = document.createElementNS('http://www.w3.org/2000/svg', 'g'); t.setAttribute('class', 'vxm');
    t.innerHTML = shown.filter(v => v.box).map(v => { const [a, b, c, d] = v.box(m), x = e.X(Math.min(a, c)), y = e.Y(Math.max(b, d)), w = Math.abs(c - a) * e.s, h = Math.abs(d - b) * e.s, lx = v.left ? x : x + w, ly = y; return '<g data-vxto="' + v.id + '"><title>' + H(v.L + ': ' + v.title) + '</title><rect x="' + N(x) + '" y="' + N(y) + '" width="' + N(w) + '" height="' + N(h) + '" rx="3"/><circle cx="' + N(lx) + '" cy="' + N(ly) + '" r="9"/><text x="' + N(lx) + '" y="' + N(ly + 4) + '">' + v.L + '</text></g>'; }).join(''); g.appendChild(t);
  };
  /* a feature, marked in every view and in the inputs */
  const mark = f => { qa('#vx .hot,#inpcol tr.vxhot').forEach(e => e.classList.remove('hot', 'vxhot')); if (!f) return; for (const k of f.split(' ')) { qa('#vx [data-f~="' + CSS.escape(k) + '"]').forEach(e => e.classList.add('hot')); qa('#inpcol tr[data-r="' + CSS.escape(k) + '"]').forEach(e => e.classList.add('vxhot')); } };
  /* a view along the engine (x: true) shows the station that the other pictures and charts show */
  const station = () => { const x = A.cursor; for (const v of shown) { if (!v.x) continue; const f = q('#vx figure[data-v="' + v.id + '"]'), d = f && f._d, s = f && q('svg', f); if (!d || !s) continue; let l = q('.vxst', s); if (x == null || x < d.x0 || x > d.x1) { if (l) l.remove(); continue; } if (!l) { l = document.createElementNS('http://www.w3.org/2000/svg', 'path'); l.setAttribute('class', 'vxst'); s.appendChild(l); } l.setAttribute('d', 'M' + N(d.X(x)) + ' 4V' + (d.H - 4)); } for (const v of shown) if (v.at) { const f = q('#vx figure[data-v="' + v.id + '"]'); if (f) draw1(f, v, C.model); } };
  const to = v => q('#vx figure[data-v="' + v + '"]'), lit = (v, on) => { const f = to(v), b = q('.vxm [data-vxto="' + v + '"]'); if (f) f.classList.toggle('lit', on); if (b) b.classList.toggle('lit', on); };
  const row = f => f.split(' ').map(k => q('#inpcol tr[data-r="' + CSS.escape(k) + '"]')).find(r => r && r.offsetParent);
  let over = '';
  document.addEventListener('pointerover', e => {
    if (!e.target.closest || !shown.length) return; const f = e.target.closest('#vx [data-f]'), r = !f && e.target.closest('#inpcol tr[data-r]'), k = f ? f.dataset.f : r ? r.dataset.r : ''; if (k !== over) { over = k; mark(k || stick); }
    const v = e.target.closest('#vx figure,[data-vxto]'), id = v ? v.dataset.v || v.dataset.vxto : ''; shown.forEach(s => lit(s.id, s.id === id));
  });
  document.addEventListener('click', e => {
    if (!e.target.closest || !shown.length) return; const b = e.target.closest('[data-vxbig]'); if (b) { const id = b.dataset.vxbig; if (!big.delete(id)) big.add(id); V.draw(); return; }
    const t = e.target.closest('[data-vxto]'); if (t) { to(t.dataset.vxto).scrollIntoView({ block: 'nearest', behavior: 'smooth' }); return; }
    const f = e.target.closest('#vx [data-f]'); if (f) { stick = f.dataset.f; mark(stick); const r = row(stick), i = r && r.querySelector('input,select'); if (i) { i.focus(); if (i.select) i.select(); } } else if (stick && e.target.closest('#vx')) { stick = ''; mark(''); }
  });
  document.addEventListener('focusin', e => { const r = e.target.closest && e.target.closest('#inpcol tr[data-r]'); if (r && shown.length) { stick = r.dataset.r; mark(stick); } });
  document.addEventListener('mousemove', e => { const f = e.target.closest && e.target.closest('#vx figure'); if (!f || !f._d) return; const v = shown.find(s => s.id === f.dataset.v), s = q('svg', f); if (!v || !v.x || !s) return; const r = s.getBoundingClientRect(), x = f._d.x0 + (e.clientX - r.left - f._d.ox) / f._d.s; if (x >= f._d.x0 && x <= f._d.x1) C.setCursor(x, 'vx'); });
  /* an input that a view on the page shows needs no second drawing of itself (ctxvis.js) */
  V.holds = k => shown.length > 0 && !!q('#vx [data-f~="' + CSS.escape(k) + '"]');
  const dv = C.drawView; C.drawView = () => { dv(); V.draw(); };
  const uc = C.updateViewCursor; C.updateViewCursor = () => { uc(); station(); };
  const ab = C.applyBranch; C.applyBranch = pre => { ab(pre); if (!pre) V.draw(); };
})(typeof CAE === 'undefined' ? module.exports = { A: {}, H: s => String(s) } : CAE);
