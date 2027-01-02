// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of a branch. The picture of the whole engine stays at the top of every page. Under it a branch can have views of its own, such as a close-up
   with live dimensions or a section, each to scale and drawn from the open design. Every view has a letter, and a frame with that letter on the engine shows where it is.

   CAE.views.add('2.2/throat', [{           // or '1.4/*': every page under 1.4 that has no views of its own. Its list can be a function of the id
     id: 'thr', title: 'Throat',
     sub: m => 'half section',              // optional, beside the title
     box: m => [x0, r0, x1, r1],            // optional, the frame on the engine: mm from the throat and from the axis. null: no frame yet
     when: m => true,                       // optional, false leaves the view out
     left: true,                            // the letter at the left corner of the frame, where the right one is taken
     h: 260, wide: false,                   // height in px, a tenth less on a phone (the drawing reads d.W and d.H). wide: a row of its own
     noScale: true,                         // a chart or a schematic, which has no scale to state
     x: true, at: true,                     // x: runs along the engine in mm, so it shares the station line. at: a section at the station, drawn again when it moves
     play: { range: m => [0, 5], get: () => t, set: v => { t = v }, s: 8 },   // the view shows a moment: a Play button runs it through the range in s seconds, over and over
     draw(d, m) { ... }                     // d: the drawing kit below, m: CAE.model. Return a text to show it in place of a drawing that cannot be made yet
     cad: m => ({ ... })                    // in place of draw: a picture of the 3-D model, see js/views3.js. With it, draw(d, m) only writes the labels
   }]);

   One drawing serves two designs. While a second design is compared (js/compare.js), draw runs for both: the open design is drawn in full, the other one as a dashed
   outline in one colour over it, with its sizes in brackets, or both side by side at one scale. So a view reads the design from m only, never from engine: m.cfg, m.t1
   and m.t2 are the config and the results, m.task(id, name, params, { run, label }) gives { d, busy, err } of a server task. An open path is the outline of the other design, a
   fill without an edge is left out of it.

   A feature carries the key of its input row (f: 'r1', the k of CAE.ROWS). Pointing at it marks it in every view and in the inputs, and a click goes to its box.
   The kit works in the unit of the drawing (mm). d.frame() sets the scale, equal on both axes, and everything after it is placed in mm. */
(function (C) {
  const { A, H } = C, N = v => (Math.round(v * 10) / 10).toString();

  /* ================================================================ the drawing kit ================================================================ */
  const TONE = { ink: 'var(--ink)', soft: 'var(--ink2)', line: 'var(--axis)', mod: 'var(--mod)', bad: 'var(--crit)' };
  const OTHER = '#a21caf';
  const Kit = function (W, Hh, id) { this.W = W; this.H = Hh; this.g = []; this.boxes = []; this.lines = []; this.defs = {}; this.u = id || ''; this.drags = []; this.said = []; this.nth = {}; };
  const K = Kit.prototype;
  /* o: pad [top, right, bottom, left] in px, free: each axis has its own scale, clip: a close-up, so the outline of the other design ends at the edges of this one */
  K.frame = function (x0, y0, x1, y1, o) {
    if (this.other) return this; o = o || {}; this.ext = [x0, y0, x1, y1]; if (this.fit) [x0, y0, x1, y1] = this.fit;      /* two designs in one frame: it holds both */
    const p = o.pad || [26, 30, 30, 30], w = this.W - p[1] - p[3], h = this.H - p[0] - p[2], sx = w / (x1 - x0), sy = h / (y1 - y0), s = Math.min(sx, sy);
    this.s = o.free ? sx : s; this.sy = o.free ? sy : s; this.ox = p[3] + (w - (x1 - x0) * this.s) / 2; this.oy = p[0] + (h - (y1 - y0) * this.sy) / 2 + (y1 - y0) * this.sy; this.x0 = x0; this.y0 = y0; this.x1 = x1; this.y1 = y1; this.top = Math.min(this.top == null ? this.H : this.top, this.Y(y1)); this.low = Math.max(this.low || 0, this.Y(y0));
    if (o.clip) { const a = this.X(this.ext[0]), b = this.X(this.ext[2]); this.cut = true; this.defs.cut = ['', '<clipPath id="vxo' + this.u + '"><rect x="' + N(a) + '" y="0" width="' + N(b - a) + '" height="' + this.H + '"/></clipPath>']; } return this;
  };
  K.X = function (x) { return this.ox + (x - this.x0) * this.s; };
  K.Y = function (y) { return this.oy - (y - this.y0) * this.sy; };
  K.raw = function (s, f) { if (!this.other) this.g.push(f ? '<g data-f="' + H(f) + '">' + s + '</g>' : s); return this; };
  const tone = c => TONE[c] || c || 'currentColor';
  const D = function (k, pts, close) { return pts.map((p, i) => (i ? 'L' : 'M') + N(k.X(p[0])) + ' ' + N(k.Y(p[1]))).join('') + (close ? 'Z' : ''); };
  /* the outline of the design that is compared. Where it is the same as the open one it adds nothing */
  K.outline = function (d) { if (!this.g.some(s => s.includes(' d="' + d + '"') || s.includes(d))) this.g.push('<path' + (this.cut ? ' clip-path="url(#vxo' + this.u + ')"' : '') + ' d="' + d + '" fill="none" stroke="' + OTHER + '" stroke-width="1.5" stroke-dasharray="6 3" class="oth"/>'); return this; };
  /* what two forms of a label share at the start and at the end, with the number between them whole: 'TC1 923 K' and 'TC1 888 K' give ['TC1 ', '888', ' K'] */
  const split = (t, o) => { let a = 0, b = 0; while (a < t.length && t[a] === o[a]) a++; while (a && /[\w.,\u2212-]/.test(t[a - 1])) a--; while (b < Math.min(t.length, o.length) - a && t[t.length - 1 - b] === o[o.length - 1 - b]) b++; while (b && /[\w.,]/.test(t[t.length - b]) && /[\w.,]/.test(t[t.length - b - 1] || ' ')) b--; return [t.slice(0, a), o.slice(a, o.length - b), t.slice(t.length - b)]; };
  /* the size a label has in the compared design, in brackets behind it. said: the labels of a pass in their order, by feature */
  K.both = function (t, f) { const k = (f || '') + '#' + (this.nth[f || ''] = (this.nth[f || ''] || 0) + 1); this.said[k] = t; const o = this.was && this.was[k]; if (!o || o === t) return t; const [n, v, u] = split(t, o); return t.slice(0, t.length - u.length) + ' <tspan fill="' + OTHER + '">(' + v + ')</tspan>' + u; };
  /* a line through points. o: c colour, w width, dash, f feature, fill, close, op */
  K.path = function (pts, o) {
    o = o || {}; const d = D(this, pts, o.close || o.fill); if (this.other) return o.c === 'none' || o.same ? this : this.outline(d); if (!o.fill && o.c !== 'none') for (let i = 1; i < pts.length; i++) this.lines.push([...pts[i - 1], ...pts[i]].map((v, j) => (j % 2 ? this.Y(v) : this.X(v))));
    return this.raw((o.f && !o.fill ? '<path d="' + d + '" class="hit"/>' : '') + '<path d="' + d + '" fill="' + (o.fill || 'none') + '" stroke="' + (o.c === 'none' ? 'none' : tone(o.c)) + '" stroke-width="' + (o.w || 1.2) + '"' + (o.dash ? ' stroke-dasharray="' + o.dash + '"' : '') + (o.op ? ' opacity="' + o.op + '"' : '') + (o.fill ? ' class="ar"' : '') + '/>', o.f);
  };
  K.circle = function (x, y, r, o) { o = o || {}; if (this.other) { const R = N(r * this.s); return o.c === 'none' || o.same ? this : this.outline('M' + N(this.X(x) - r * this.s) + ' ' + N(this.Y(y)) + 'a' + R + ' ' + R + ' 0 1 0 ' + N(2 * r * this.s) + ' 0a' + R + ' ' + R + ' 0 1 0 ' + N(-2 * r * this.s) + ' 0'); } return this.raw('<circle cx="' + N(this.X(x)) + '" cy="' + N(this.Y(y)) + '" r="' + N(r * this.s) + '" fill="' + (o.fill || 'none') + '" stroke="' + (o.c === 'none' ? 'none' : tone(o.c)) + '" stroke-width="' + (o.w || 1.2) + '"' + (o.dash ? ' stroke-dasharray="' + o.dash + '"' : '') + (o.fill ? ' class="ar"' : '') + '/>', o.f); };
  /* a part that is cut is hatched, as on a drawing. turn: the neighbour part is hatched the other way */
  K.hatch = function (fill, turn) { const id = 'vxh' + this.u + '-' + Object.keys(this.defs).length, k = fill + !!turn; if (!this.defs[k]) this.defs[k] = [id, '<pattern id="' + id + '" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(' + (turn ? 135 : 45) + ')"><rect width="6" height="6" fill="' + fill + '"/><path d="M0 0V6" stroke="#0e1117" stroke-opacity=".28" stroke-width="1.1"/></pattern>']; return 'url(#' + this.defs[k][0] + ')'; };
  K.axis = function (y) { y = y || 0; const a = this.X(this.x0) - 10, b = this.X(this.x1) + 10; return this.raw('<path d="M' + N(a) + ' ' + N(this.Y(y)) + 'H' + N(b) + '" stroke="var(--axis)" stroke-dasharray="14 3 2 3" fill="none"/>'); };
  let pen = null; const plain = t => String(t).replace(/<[^>]+>/g, '').replace(/&[a-z]+;/g, 'x');
  const width = (t, sz) => { if (pen === null && typeof document !== 'undefined') { pen = document.createElement('canvas').getContext('2d'); pen.font = '600 12px ' + getComputedStyle(document.body).fontFamily; } return pen ? pen.measureText(plain(t)).width * (sz || 12) / 11.3 : plain(t).length * (sz || 12) * 0.59; };
  if (typeof document !== 'undefined' && document.fonts) document.fonts.ready.then(() => { pen = null; if (C.views && C.views.draw) C.views.draw(); });
  const hits = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];
  const cover = (a, b) => hits([a[0] + 1.6, a[1] + 1.6, a[2] - 1.6, a[3] - 1.6], [b[0] + 1.6, b[1] + 1.6, b[2] - 1.6, b[3] - 1.6]);      /* two lines 12 px apart do not cover each other */
  /* a kit for the text of one mark: it knows the labels that are placed already, and adds its own to them */
  K.sub = function () { return Object.assign(new Kit(this.W, this.H), { boxes: this.boxes, was: this.was, fit: this.fit }); };
  /* text in px. Every label keeps its box, so that one placed later with K.note can keep clear of it. While a second design is compared, the labels are longer
     and stand closer: one that would cover an earlier one moves up or down. down: tried below first. fix: one that stays with its mark */
  K.textPx = function (x, y, t, o) {
    o = o || {}; const a = o.a || 'middle'; let w = width(t, o.sz); if (w > this.W - 6) { const sz = Math.max(8, Math.floor((o.sz || 11.3) * (this.W - 6) / w * 10) / 10); o = Object.assign({}, o, { sz }); w = width(t, sz); }      /* a line longer than the picture, on a phone, is set smaller */
    x = a === 'start' ? Math.min(x, this.W - w - 3) : a === 'end' ? Math.max(x, w + 3) : Math.max(w / 2 + 3, Math.min(this.W - w / 2 - 3, x)); const l = a === 'start' ? x : a === 'end' ? x - w : x - w / 2;
    if ((this.was || this.fit) && !o.fix) { const free = v => v > 11 && v < this.H - 2 && !this.boxes.some(b => cover([l - 2, v - 11, l + w + 2, v + 4], b)); y = [0, -8, 8, -16, 16, -24, 24].map(k => y + (o.down ? -k : k)).find(free) ?? y; }
    this.boxes.push([l - 2, y - 11, l + w + 2, y + 4]);
    return this.raw('<text x="' + N(x) + '" y="' + N(y) + '" text-anchor="' + a + '" fill="' + tone(o.c) + '"' + (o.b ? ' font-weight="600"' : '') + (o.sz ? ' style="font-size:' + o.sz + 'px"' : '') + '>' + t + '</text>', o.f);
  };
  K.text = function (x, y, t, o) { return this.textPx(this.X(x), this.Y(y), this.both(t, (o || {}).f), o); };
  const arrow = (x, y, a) => 'M' + N(x) + ' ' + N(y) + 'L' + N(x - 7 * Math.cos(a) + 2.4 * Math.sin(a)) + ' ' + N(y - 7 * Math.sin(a) - 2.4 * Math.cos(a)) + 'L' + N(x - 7 * Math.cos(a) - 2.4 * Math.sin(a)) + ' ' + N(y - 7 * Math.sin(a) + 2.4 * Math.cos(a)) + 'Z';
  const LN = (d, x) => '<path d="' + d + '" fill="none" stroke="currentColor" stroke-width="1"' + (x || '') + '/>', AR = d => '<path d="' + d + '" fill="currentColor"/>';
  /* a dimension between two points, off px to the left of the way from p to r. o: f, along 'x' or 'y' measures only that way,
     side 1 or -1 puts the text of an upright one to the right or left, and pos 0 to 1 places it along the line, to keep it off a centre line */
  K.dim = function (p, r, off, t, o) {
    o = o || {}; t = this.both(t, o.f); if (this.other) return this; const a = [this.X(p[0]), this.Y(p[1])], b = [this.X(r[0]), this.Y(r[1])]; let ux, uy;
    if (o.along === 'x') { ux = Math.sign(b[0] - a[0]) || 1; uy = 0; } else if (o.along === 'y') { ux = 0; uy = Math.sign(b[1] - a[1]) || 1; } else { const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; ux = (b[0] - a[0]) / l; uy = (b[1] - a[1]) / l; }
    const nx = uy, ny = -ux, h = q => q[0] * nx + q[1] * ny, base = off >= 0 ? Math.max(h(a), h(b)) + off : Math.min(h(a), h(b)) + off, foot = q => { const k = base - h(q); return [q[0] + nx * k, q[1] + ny * k]; }, A_ = foot(a), B_ = foot(b), sg = Math.sign(off) || 1, L = Math.hypot(B_[0] - A_[0], B_[1] - A_[1]), ang = Math.atan2(uy, ux), w = width(t), flat = Math.abs(uy) < 0.35, short = L < 20;
    const ext = (q, Q) => (Math.hypot(Q[0] - q[0], Q[1] - q[1]) < 4 ? '' : 'M' + N(q[0] + nx * 3 * sg) + ' ' + N(q[1] + ny * 3 * sg) + 'L' + N(Q[0] + nx * 4 * sg) + ' ' + N(Q[1] + ny * 4 * sg));
    let s = LN(ext(a, A_) + ext(b, B_), ' opacity=".55"') + (short ? LN('M' + N(A_[0] - ux * 14) + ' ' + N(A_[1] - uy * 14) + 'L' + N(B_[0] + ux * 14) + ' ' + N(B_[1] + uy * 14)) + AR(arrow(A_[0], A_[1], ang) + arrow(B_[0], B_[1], ang + Math.PI)) : LN('M' + N(A_[0]) + ' ' + N(A_[1]) + 'L' + N(B_[0]) + ' ' + N(B_[1])) + AR(arrow(A_[0], A_[1], ang + Math.PI) + arrow(B_[0], B_[1], ang)));
    const mx = (A_[0] + B_[0]) / 2, my = (A_[1] + B_[1]) / 2, out = flat && L < w + 8, kit = this.sub();      /* a text that does not fit between the arrows stands beside them */
    const xr = Math.max(A_[0], B_[0]) + 18, xl = Math.min(A_[0], B_[0]) - 18, fits = xr + w < this.W - 4; if (flat && (!out || !fits && xl - w < 4)) kit.textPx(mx, my - 5, t); else if (flat) kit.textPx(fits ? xr : xl, my + 4, t, { a: fits ? 'start' : 'end' }); else { const right = o.side ? o.side > 0 : nx * sg > 0; const k = o.pos == null ? 0.5 : o.pos; kit.textPx(A_[0] + (B_[0] - A_[0]) * k + (right ? 7 : -7), A_[1] + (B_[1] - A_[1]) * k + 4, t, { a: right ? 'start' : 'end' }); }
    return this.raw('<path class="hit" d="M' + N(A_[0]) + ' ' + N(A_[1]) + 'L' + N(B_[0]) + ' ' + N(B_[1]) + '"/>' + s + kit.g.join(''), o.f);
  };
  /* a radius: an arrow from the centre to the arc at the angle a (degrees, 0 to the right, 90 up). A centre outside the drawing is left out and the line starts inside */
  K.rad = function (cx, cy, r, a, t, o) {
    o = o || {}; t = this.both(t, o.f); if (this.other) return this; const t_ = a * Math.PI / 180, ex = this.X(cx + r * Math.cos(t_)), ey = this.Y(cy + r * Math.sin(t_)), l = Math.min(r * this.s, o.len || 60), sx = ex - l * Math.cos(t_), sy = ey + l * Math.sin(t_), cen = l >= r * this.s - 0.5, k = this.sub();
    k.textPx(sx + (o.side || (Math.cos(t_) > 0 ? -1 : 1)) * 7, sy + (o.dy == null ? -5 : o.dy), t, { a: (o.side || (Math.cos(t_) > 0 ? -1 : 1)) > 0 ? 'start' : 'end' });
    return this.raw('<path class="hit" d="M' + N(sx) + ' ' + N(sy) + 'L' + N(ex) + ' ' + N(ey) + '"/>' + LN('M' + N(sx) + ' ' + N(sy) + 'L' + N(ex) + ' ' + N(ey)) + AR(arrow(ex, ey, -t_)) + (cen ? '<circle cx="' + N(sx) + '" cy="' + N(sy) + '" r="2.4" fill="currentColor"/>' : '') + k.g.join(''), o.f);
  };
  /* the angle at a point between the direction 0 (or o.from) and a, in degrees, with an arc of R px */
  K.angle = function (x, y, a, t, o) {
    o = o || {}; t = this.both(t, o.f); if (this.other) return this; const f = (o.from || 0) * Math.PI / 180, b = a * Math.PI / 180, R = o.R || 46, cx = this.X(x), cy = this.Y(y), P = (q, r) => N(cx + r * Math.cos(q)) + ' ' + N(cy - r * Math.sin(q)), m = (f + b) / 2, k = this.sub(), right = Math.cos(m) >= 0;
    k.textPx(cx + (R + 6) * Math.cos(m), cy - (R + 6) * Math.sin(m) + (Math.abs(Math.sin(m)) < 0.16 ? (b > f ? -6 : 15) : 4), t, { a: right ? 'start' : 'end' });
    return this.raw(LN('M' + N(cx) + ' ' + N(cy) + 'L' + P(f, R + 10), ' stroke-dasharray="5 3"') + LN('M' + P(f, R) + 'A' + R + ' ' + R + ' 0 0 ' + (b > f ? 0 : 1) + ' ' + P(b, R)) + '<path class="hit" d="M' + P(f, R) + 'A' + R + ' ' + R + ' 0 0 ' + (b > f ? 0 : 1) + ' ' + P(b, R) + '"/>' + k.g.join(''), o.f);
  };
  /* whether a straight line runs through a box, looked at every 3 px */
  const runs = (l, b) => { const n = Math.ceil(Math.hypot(l[2] - l[0], l[3] - l[1]) / 3) || 1; if (Math.max(l[0], l[2]) < b[0] || Math.min(l[0], l[2]) > b[2]) return false; for (let i = 0; i <= n; i++) { const x = l[0] + (l[2] - l[0]) * i / n, y = l[1] + (l[3] - l[1]) * i / n; if (x > b[0] && x < b[2] && y > b[1] && y < b[3]) return true; } return false; };
  /* a name with a line to a point. dx, dy: where the text goes from there, in px. It moves up or down until it is clear of the texts before it, and in a chart of the curves drawn before it too, where there is room for that */
  K.note = function (x, y, dx, dy, t, o) {
    o = o || {}; t = this.both(t, o.f); if (this.other) return this; const px = this.X(x), py = this.Y(y), a = dx < 0 ? 'end' : 'start', w = width(t); let tx = Math.max(a === 'end' ? w + 4 : 4, Math.min(a === 'end' ? this.W - 4 : this.W - w - 4, px + dx)), ty = py + dy;
    const at = v => [a === 'end' ? tx - w - 2 : tx - 2, v - 11, a === 'end' ? tx + 2 : tx + w + 2, v + 4], free = v => v > 11 && v < this.H - 3 && !this.boxes.some(b => hits(at(v), b)); const find = (ok, n) => { for (let i = 0; i < n; i++) { const v = py + dy + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * (n > 24 ? 4 : 8); if (ok(v)) return v; } return null; }, clear = this.chart ? find(v => free(v) && !this.lines.some(l => runs(l, at(v))), 33) : null; ty = clear != null ? clear : find(free, 24) ?? ty;
    const k = this.sub(); k.textPx(tx, ty, t, { a, fix: true });      /* its line is drawn to this place */
    return this.raw(LN('M' + N(px) + ' ' + N(py) + 'L' + N(tx + (a === 'end' ? 3 : -3)) + ' ' + N(ty - 4)) + '<circle cx="' + N(px) + '" cy="' + N(py) + '" r="2" fill="currentColor"/>' + k.g.join(''), o.f);
  };
  /* a handle that can be dragged. o: f feature, axis 'x' or 'y', on(v, done): the place of the handle in the unit of the drawing while it moves and at the end.
     CAE.views.set(path, value) puts a value into the design from there: the cheap results follow while it moves, and the whole drag is one step of Undo */
  K.drag = function (x, y, o) { if (this.other) return this; const i = this.drags.push(Object.assign({ x, y }, o)) - 1; return this.raw('<circle data-drag="' + i + '" class="grip ' + o.axis + '" cx="' + N(this.X(x)) + '" cy="' + N(this.Y(y)) + '" r="5.5"><title>Drag to change</title></circle>', o.f); };
  /* scales of a chart in a free frame: lines and numbers at round values. o: x and y names with their units, ux how many of the unit of the x name make one of the drawing, so that the numbers are round ones in it, nx and ny how many, fx and fy how a number is written */
  K.ticks = function (o) {
    if (this.other) return this; const nice = (a, b, n) => { const s0 = (b - a) / n, p = Math.pow(10, Math.floor(Math.log10(s0))), s = [1, 2, 2.5, 5, 10].map(k => k * p).find(k => k >= s0 * 0.999), t = []; for (let v = Math.ceil(a / s - 1e-9) * s; v <= b + s * 1e-9; v += s) t.push(Math.abs(v) < s * 1e-9 ? 0 : v); return t; };
    const fm = v => String(+v.toPrecision(6)), L = this.X(this.x0), R = this.X(this.x1), B = this.Y(this.y0), T = this.Y(this.y1); let w = 0;
    /* an axis named in a metric unit that the units on the screen replace: ticks at round values of the imperial unit */
    const named_ = s => (s && typeof IMPERIAL !== 'undefined' ? IMPERIAL.named(s, U) : null), hx = named_(o.x), hy = named_(o.y); if (hx) o = Object.assign({}, o, { x: hx.text, ux: (o.ux || 1) * hx.k }); if (hy) o = Object.assign({}, o, { y: hy.text });
    const ky = hy ? hy.k : 1;
    if (o.y != null) nice(this.y0 * ky, this.y1 * ky, o.ny || 4).forEach(s => { const v = s / ky, t = (o.fy || fm)(s); w = Math.max(w, width(t, 11)); this.raw('<path d="M' + N(L) + ' ' + N(this.Y(v)) + 'H' + N(R) + '" stroke="var(--grid)" fill="none"/>').textPx(L - 5, this.Y(v) + 4, t, { a: 'end', sz: 11, c: 'soft' }); });
    const ux = o.ux || 1; if (o.x != null) nice(this.x0 * ux, this.x1 * ux, o.nx || 5).map(v => v / ux).forEach(v => { this.raw('<path d="M' + N(this.X(v)) + ' ' + N(B) + 'v4" stroke="var(--axis)" fill="none"/>').textPx(this.X(v), B + 16, (o.fx || fm)(hx ? v * ux : v), { sz: 11, c: 'soft' }); });
    this.raw('<path d="M' + N(L) + ' ' + N(T) + 'V' + N(B) + 'H' + N(R) + '" stroke="var(--axis)" fill="none"/>'); if (o.x) this.textPx((L + R) / 2, B + 31, o.x, { c: 'soft' }); if (o.y) this.textPx(Math.max(4, L - w - 6), T - 9, o.y, { a: 'start', c: 'soft' }); return this;
  };
  /* a colour key along the top: [[colour, name]] */
  K.key = function (l) { let x = 8; for (const [c, t] of l) { this.raw('<path d="M' + N(x) + ' 12h14" stroke="' + c + '" stroke-width="3"/>'); this.textPx(x + 19, 16, t, { a: 'start', fix: true }); x += 34 + width(t); } return this; };
  K.scale = function () { const k = this.s * 25.4 / 96; return k >= 1 ? sigN(k) + ' : 1' : '1 : ' + sigN(1 / k); };      /* at 96 px to the inch */
  const sigN = v => (v >= 10 ? Math.round(v) : Math.round(v * 10) / 10);
  K.svg = function (label) { return '<svg width="' + this.W + '" height="' + this.H + '" viewBox="0 0 ' + this.W + ' ' + this.H + '" role="img" aria-label="' + H(label) + '"><defs>' + Object.values(this.defs).map(x => x[1]).join('') + '</defs>' + this.g.join('') + '</svg>'; };

  /* the wall of the chamber between two stations, as points in mm */
  const wall = (m, a, b) => [[a, m.rAt(a)]].concat(m.cx.map((x, i) => [x, m.cr[i]]).filter(p => p[0] > a && p[0] < b), [[b, m.rAt(b)]]);

  /* the wall as it is built, cut along the axis: gas, liner, channel and outer wall between two stations, each layer at its true thickness. Returns the outer edge */
  const COL = { gas: '#fdf1e4', fluid: '#a9d3e6', shell: '#cfd4dc', get liner() { return ((C.view3d && C.view3d._build.finishOf(engine.cfg.liner, 'liner', true)) || ['#dba588'])[0]; } };      // gas, coolant, outer wall and liner, the same in every view
  const layers = (d, m, a, b) => {
    const gx = m.gxs, gr = gx.map(m.rAt), jacket = !!m.S, D_ = [x => m.wallAt(x), x => m.wallAt(x) + m.hAt(x), x => m.wallAt(x) + m.hAt(x) + m.shellT].map(f => { const e = WALL_EDGE(gx, gr, gx.map(f), 6); return x => C.interp(gx, e, x); }), xs = wall(m, a, b).map(p => p[0]), R = [m.rAt].concat(jacket ? D_ : [D_[2]]), line = f => xs.map(x => [x, f(x)]), band = (f, g, fill, o) => d.path(line(f).concat(line(g).reverse()), Object.assign({ fill, c: 'none' }, o));
    band(() => 0, R[0], COL.gas); band(R[0], R[1], d.hatch(COL.liner), { f: 'liner' }); if (jacket) { band(R[1], R[2], COL.fluid, { f: 'chan' }); band(R[2], R[3], d.hatch(COL.shell, true), { f: 'shell' }); }
    R.forEach((f, i) => d.path(line(f), { c: 'ink', w: i ? 0.9 : 1.6 })); return R[R.length - 1];
  };

  /* ================================================================ the strip of views ================================================================ */
  /* the wall cut across the axis at a station, true to the real curve: the gas at the bottom, n channels side by side. Sets the frame. Returns the sizes in mm and
     at(t, y, k): the point t along the wall and y out from the hot face, of channel k (0 is the middle one) */
  const cell = (d, m, x, o) => {
    o = o || {}; const mk = C.mkViz, c = m.t1.circuits && m.t1.circuits[0], r = m.rAt(x); if (!c || !c.sections || !mk || c.sections.width_mm.includes(null)) return null; const s = mk.sortSec(c.sections), i = mk.idxNear(s.x_mm, x), ci = ([].concat(m.cfg.cooling || []))[0] || {}, cs = Math.cos((s.helix_deg ? s.helix_deg[i] : 0) * Math.PI / 180) || 1;
    const nch = Math.round(s.n_channels[i]), a = 2 * Math.PI / nch, tw = s.wall_mm[i], h = s.height_mm[i], co = m.shellT, w = s.width_mm[i] / cs, n = o.n || Math.max(1, Math.min(5, Math.round(3.2 * (tw + h + co) / (a * r) + 1)) | 1), half = n * a / 2, H0 = tw + h + co, P = (ang, rr) => [rr * Math.sin(ang), rr * Math.cos(ang) - r], arc = (rr, f, g) => Array.from({ length: 25 }, (_, j) => P(f + (g - f) * j / 24, rr)), at = (t, y, k) => { const b = (k || 0) * a, u = t, v = r + y; return [u * Math.cos(b) + v * Math.sin(b), -u * Math.sin(b) + v * Math.cos(b) - r]; };
    const out = mk.chanOutline(s.width_mm[i], h, ci.roof_gable_deg || 0, (ci.corner_fillet || 0) * 1e3, s.apex_mm && s.apex_mm[i] != null ? [s.apex_mm[i], s.apex_y_mm[i]] : null), e = P(half, r + H0), low = P(half, r)[1], gas = o.gas == null ? 0.35 * H0 : o.gas, mid = out ? (Math.min(...out.map(p => p[0])) + Math.max(...out.map(p => p[0]))) / 2 : 0;
    d.frame(-e[0], low - gas, e[0], H0, { pad: o.pad || [26, 50, 24, 50] }); const sec = (f, g, fill, q) => d.path(arc(r + f, -half, half).concat(arc(r + g, half, -half)), Object.assign({ fill, c: 'none' }, q));
    d.path([[-e[0], low - gas], ...arc(r, -half, half), [e[0], low - gas]], { fill: COL.gas, c: 'none' }); sec(0, tw + h, o.liner || d.hatch(COL.liner), { f: 'liner' }); sec(tw + h, H0, o.shell || d.hatch(COL.shell, true), { f: 'shell' });
    const ks = Array.from({ length: n }, (_, j) => j - (n - 1) / 2), chan = k => out && out.map(p => at((p[0] - mid) / cs, tw + p[1], k)); ks.forEach(k => { const p = chan(k); if (p) d.path(p, { fill: o.fill ? o.fill(k) : COL.fluid, c: 'ink', w: 1, f: 'chan' }); });
    [0, tw + h, H0].forEach((y, j) => d.path(arc(r + y, -half, half), { c: 'ink', w: j ? 0.9 : 1.6 })); return { i, x: s.x_mm[i], r, tw, h, co, w, width: s.width_mm[i], rib: s.rib_mm[i], pitch: a * (r + tw), pitchDeg: a * 180 / Math.PI, nch, n, H: H0, at, arc, half, ks };
  };
  /* the 2-D results are drawn in the colours that the page is set to. v between lo and hi */
  const ramp = (v, lo, hi) => { const nb = C.NB(), p = C.palN(nb); return p[Math.max(0, Math.min(nb - 1, Math.floor((v - lo) / ((hi - lo) || 1) * nb)))]; };
  /* the colour bar of ramp(), upright at the right edge. t: name with its unit, f: how a number is written */
  K.bar = function (lo, hi, t, f) { if (this.other) return this; const h_ = typeof IMPERIAL !== 'undefined' && IMPERIAL.named(t, U); if (h_) { const g = f || (v => String(Math.round(v))); t = h_.text; f = v => g(v * h_.k); } const nb = C.NB(), p = C.palN(nb), x = this.W - 50, y0 = 30, h = this.H - 52; f = f || (v => String(Math.round(v))); if (this.at) this.raw('<rect x="' + (x - 8) + '" y="0" width="58" height="' + (h + 38) + '" fill="#fff" opacity=".82"/>'); for (let i = 0; i < nb; i++) this.raw('<rect x="' + x + '" y="' + N(y0 + h - (i + 1) * h / nb) + '" width="10" height="' + N(h / nb + 0.6) + '" fill="' + p[i] + '"/>'); for (let i = 0; i <= 4; i++) this.textPx(x + 14, y0 + h - h * i / 4 + 4, f(lo + (hi - lo) * i / 4), { a: 'start', sz: 11 }); return this.textPx(this.W - 4, 16, t, { a: 'end' }); };

  const V = C.views = { of: {}, Kit, wall, layers, cell, ramp, COL, OTHER };
  V.add = (id, list) => { V.of[id] = typeof list === 'function' ? list : (V.of[id] || []).concat(list); };
  V.at = id => { const l = V.of[id] || V.of[id.replace(/\/.*/, '/*')] || []; return typeof l === 'function' ? l(id) : l; };
  const now = () => { const k = C.nodeNow && C.nodeNow(), m = C.model; if (!k || k.res || !m || C.gated && C.gated(k.id)) return []; return V.at(k.id).filter(v => !v.when || v.when(m)).map((v, i) => Object.assign({ L: String.fromCharCode(65 + i) }, v)); };
  if (typeof document === 'undefined') return;
  const { q, qa } = C, big = new Set(); let shown = [], stick = '', beside = '';
  /* inputs that sit in a card of the page and not in the table beside the picture: attribute -> the feature of the views that it sets, or the view (v) */
  const CARD = ['mount', 'body', 'iso', 'eng', 'fit', 'col'], INP = CARD.map(k => '#body [data-' + k + ']').join(), feat = e => { const d = e.dataset, k = CARD.find(c => d[c] !== undefined); return k === 'eng' ? { v: 'mark' + parseInt(d.eng, 10) } : k === 'fit' ? { v: 'fit-' + d.fit } : k ? { f: d[k] } : {}; };
  const draw1 = (fig, v, m) => {
    const host = q('.vxb', fig), full = Math.floor(host.clientWidth), on = big.has(v.id); if (full < 60) return; const g = C.compare && C.compare.model(), side = g && (C.compare.side() || v.cad), W = side ? Math.floor((full - 9) / 2) : full, Hh = Math.round(Math.min((v.h || 260) * (W < 420 ? 0.9 : 1), beside === 'beside' ? Math.max(200, (innerHeight - 166) / 2 - 28) : 1e4) * (on ? 1.7 : 1)), kit = k => Object.assign(new Kit(W, Hh, v.id + (k || '')), { chart: v.noScale });
    const run = (d, x) => { try { if (v.cad) { d.frame(0, 0, W, Hh, { pad: [0, 0, 0, 0] }); const t = V.cad(v, x, d); if (typeof t === 'string') return t; } return v.draw ? v.draw(d, x) : null; } catch (e) { console.error(e); return 'Not available for this design.'; } };
    let d = kit(), t, h; const name = T => '<div class="vxn' + (T ? ' o' : '') + '">' + H(T || 'This design') + '</div>', pic = (D_, T, k) => (typeof T === 'string' ? '<div class="empty" style="height:' + (/^(Calculat|Build|Siz|Solv|Runn|Wait)\w*ing\b/.test(T) ? Hh : 90) + 'px">' + H(T) + '</div>' : (v.cad ? '<div class="vxc" style="height:' + Hh + 'px"><canvas data-c="' + (k || 0) + '"></canvas>' : '') + D_.svg(v.title) + (v.cad ? '</div>' : ''));
    if (g) {      /* once for each design to find the frame that holds both, then the picture */
      const a = kit(), b = kit('o'), tb = v.cad ? null : run(b, g); if (!v.cad) { run(a, m); if (a.ext && b.ext) d.fit = [0, 1, 2, 3].map(i => (i < 2 ? Math.min : Math.max)(a.ext[i], b.ext[i])); if (!side) d.was = b.said; }
      t = run(d, m); if (side) { const e = kit('o'); e.fit = d.fit; const te = run(e, g); h = '<div class="vx2"><div>' + name() + pic(d, t, 0) + '</div><div>' + name(C.compare.name()) + pic(e, te, 1) + '</div></div>'; } else { if (typeof t !== 'string' && typeof tb !== 'string') { d.other = true; run(d, g); d.other = false; } h = pic(d, t); }
    } else { t = run(d, m); h = pic(d, t); }
    if (typeof t === 'string' && /^(Drawing|Building)/.test(t) && host._id === engine.cfg.name && q('svg', host)) { fig.classList.add('wait'); q('.sub', fig).textContent = 'drawing the change'; return; }      /* the picture before a change stays, dimmed, until the next one is ready */
    fig.classList.remove('wait'); host._id = engine.cfg.name;
    const sub = typeof t === 'string' ? '' : [v.sub ? v.sub(m, d) : '', d.s && !v.noScale && !v.cad && d.s === d.sy ? d.scale() : ''].filter(Boolean).join(', ');
    if (host._h !== h) { host._h = h; host.innerHTML = h; } fig._d = typeof t === 'string' ? null : d; const s = q('.sub', fig); if (s.textContent !== sub) s.textContent = sub; if (v.cad) V.cadPaint(v, host, W, Hh);
  };
  V.draw = () => {
    const tl = q('#top>.topl'); if (!tl) return; let el = q('#vx'); const m = C.model; shown = A.mode === 'design' && !A.emb ? now() : [];
    const ct = q('#content'), own = shown.length && ct.clientWidth > 860 && !q('.lcol', tl) ? qa(INP).filter(e => e.offsetParent) : [], next = !own.length ? '' : own.some(e => e.dataset.fit || e.dataset.col) ? 'above' : 'beside'; if (next !== beside) { beside = next; ct.classList.toggle('beside', next === 'beside'); ct.classList.toggle('above', next === 'above'); }      /* to see a change as it is typed: the views stay in sight beside the inputs of a card, and a card with few inputs goes above them */
    if (!shown.length) { if (el) el.remove(); return; }
    if (!el) { el = document.createElement('div'); el.id = 'vx'; } let up = q('.lcol', tl) ? q('#vp') : q('#top'); if (up.nextElementSibling && up.nextElementSibling.id === 'vxcmp') up = up.nextElementSibling; if (up.nextElementSibling !== el) up.after(el);      /* the whole width under the picture and the inputs, or under the picture alone where a column of cards stands beside it. Behind the compare bar: a move on every draw takes the focus away */
    const key = shown.map(v => v.id).join() + C.nodeNow().id; if (el._k !== key) { el._k = key; stick = ''; const n = shown.filter(v => !v.wide).length; el.style.setProperty('--n', n === 4 ? 2 : n || 1); el.innerHTML = shown.map(v => '<figure class="vx' + (v.wide ? ' row' : '') + '" data-v="' + v.id + '"><figcaption><i>' + v.L + '</i><b>' + H(v.title) + '</b><span class="sub"></span>' + (v.play ? '<button class="bt sm" data-vxplay="' + v.id + '">Play</button>' : '') + '<button class="bt sm" data-vxbig="' + v.id + '"></button></figcaption><div class="vxb"></div></figure>').join(''); }
    el.dataset.n = shown.length;
    for (const v of shown) { const f = q('figure[data-v="' + v.id + '"]', el), on = big.has(v.id), b = q('[data-vxbig]', f); f.classList.toggle('big', on); if (b.textContent !== (on ? 'Smaller' : 'Larger')) b.textContent = on ? 'Smaller' : 'Larger'; }
    for (const v of shown) draw1(q('figure[data-v="' + v.id + '"]', el), v, m);
    marks(m); mark(stick); station();
  };
  /* a result that arrives is drawn at once */
  let soon = 0; const at0 = C.afterTask; C.afterTask = function () { at0 && at0.apply(this, arguments); if (!shown.length) return; cancelAnimationFrame(soon); soon = requestAnimationFrame(V.draw); };
  /* a view of a moment plays when it is asked to, one at a time, and stops when its page is left or hidden */
  let film = null; const halt = () => { if (!film) return; cancelAnimationFrame(film.raf); const b = q('[data-vxplay="' + film.id + '"]'); if (b) b.textContent = 'Play'; film = null; };
  const play = id => {
    const was = film && film.id === id; halt(); if (was) return; const v = shown.find(x => x.id === id), R = v && v.play.range(C.model); if (!R || !(R[1] > R[0])) return; const s = v.play.s || 8; let t0 = null, last = 0, from = v.play.get(); if (from == null || !(from < R[1])) from = R[0]; film = { id };
    q('[data-vxplay="' + id + '"]').textContent = 'Pause'; const me = film, step = t => { const b = q('[data-vxplay="' + id + '"]'); if (film !== me) return; if (!b || document.hidden) return halt(); if (t0 == null) t0 = t - (from - R[0]) / (R[1] - R[0]) * s * 1000; if (t - last > 45) { last = t; v.play.set(R[0] + (t - t0) / 1000 % s / s * (R[1] - R[0])); V.draw(); } me.raf = requestAnimationFrame(step); }; me.raf = requestAnimationFrame(step);
  };
  /* the frames on the picture of the whole engine */
  const marks = m => {
    const g = q('#vpg'), e = C.vpE; if (!g || !e) return; qa('.vxm', g).forEach(x => x.remove()); const t = document.createElementNS('http://www.w3.org/2000/svg', 'g'), used = qa('text', g).map(x => { const b = x.getBBox(); return [b.x, b.y, b.x + b.width, b.y + b.height]; }); t.setAttribute('class', 'vxm'); const vp = q('#vp'), vw = vp.clientWidth, vh = vp.clientHeight;      /* a frame that runs past the picture is cut at its edge */
    t.innerHTML = shown.map(v => [v, v.box && v.box(m)]).filter(k => k[1]).map(([v, [a, b, c, d]]) => { const x = Math.max(3, e.X(Math.min(a, c))), y = Math.max(3, e.Y(Math.max(b, d))), w = Math.max(6, Math.min(vw - 3, e.X(Math.max(a, c))) - x), h = Math.max(6, Math.min(vh - 3, e.Y(Math.min(b, d))) - y), spot = (v.left ? [[0, 0], [0, h], [w / 2, 0], [w, 0]] : [[w, 0], [0, 0], [w / 2, 0], [w, h]]).map(p => [Math.max(11, Math.min(vw - 11, x + p[0])), Math.max(11, Math.min(vh - 11, y + p[1]))]), box_ = p => [p[0] - 10, p[1] - 10, p[0] + 10, p[1] + 10], [lx, ly] = spot.concat([-20, 20, -40, 40].map(k => [Math.max(11, Math.min(vw - 11, spot[0][0] + k)), spot[0][1]])).find(p => !used.some(u => hits(box_(p), u))) || spot[0]; used.push(box_([lx, ly])); return '<g data-vxto="' + v.id + '"><title>' + H(v.L + ': ' + v.title) + '</title><rect x="' + N(x) + '" y="' + N(y) + '" width="' + N(w) + '" height="' + N(h) + '" rx="3"/><circle cx="' + N(lx) + '" cy="' + N(ly) + '" r="9"/><text x="' + N(lx) + '" y="' + N(ly + 4) + '">' + v.L + '</text></g>'; }).join(''); g.appendChild(t);
  };
  /* a feature, marked in every view and in the inputs */
  const mark = f => { qa(':is(#vx,.vpf) .hot,#inpcol tr.vxhot').forEach(e => e.classList.remove('hot', 'vxhot')); if (!f) return; for (const k of f.split(' ')) { qa(':is(#vx,.vpf) [data-f~="' + CSS.escape(k) + '"]').forEach(e => e.classList.add('hot')); qa('#inpcol tr[data-r="' + CSS.escape(k) + '"]').forEach(e => e.classList.add('vxhot')); } };
  /* a view along the engine (x: true) shows the station that the other pictures and charts show */
  const station = () => { const x = A.cursor; for (const v of shown) { if (!v.x) continue; const f = q('#vx figure[data-v="' + v.id + '"]'), d = f && f._d, s = f && q('svg', f); if (!d || !s) continue; let l = q('.vxst', s); if (x == null || x < d.x0 || x > d.x1) { if (l) l.remove(); continue; } if (!l) { l = document.createElementNS('http://www.w3.org/2000/svg', 'path'); l.setAttribute('class', 'vxst'); s.appendChild(l); } l.setAttribute('d', 'M' + N(d.X(x)) + ' ' + N(Math.max(4, d.top - 12)) + 'V' + N(Math.min(d.H - 4, d.low + 12))); } for (const v of shown) if (v.at) { const f = q('#vx figure[data-v="' + v.id + '"]'); if (f) draw1(f, v, C.model); } };
  const to = v => q('#vx figure[data-v="' + v + '"]'), lit = (v, on) => { const f = to(v), b = q('.vxm [data-vxto="' + v + '"]'); if (f) f.classList.toggle('lit', on); if (b) b.classList.toggle('lit', on); };
  const row = f => f.split(' ').map(k => q('#inpcol tr[data-r="' + CSS.escape(k) + '"]')).find(r => r && r.offsetParent) || qa(INP).find(e => e.offsetParent && f.split(' ').includes(feat(e).f));
  let over = '';
  document.addEventListener('pointerover', e => {
    if (!e.target.closest || !shown.length) return; const f = e.target.closest(':is(#vx,.vpf) [data-f]'), r = !f && e.target.closest('#inpcol tr[data-r]'), k = f ? f.dataset.f : r ? r.dataset.r : ''; if (k !== over) { over = k; mark(k || stick); }
    const v = e.target.closest('#vx figure,[data-vxto]'), id = v ? v.dataset.v || v.dataset.vxto : ''; shown.forEach(s => lit(s.id, s.id === id));
  });
  document.addEventListener('click', e => {
    if (!e.target.closest || !shown.length) return; const pl = e.target.closest('[data-vxplay]'); if (pl) return play(pl.dataset.vxplay); const b = e.target.closest('[data-vxbig]'); if (b) { const id = b.dataset.vxbig; if (!big.delete(id)) big.add(id); V.draw(); return; }
    const t = e.target.closest('[data-vxto]'); if (t) { to(t.dataset.vxto).scrollIntoView({ block: 'nearest', behavior: 'smooth' }); return; }
    const f = e.target.closest(':is(#vx,.vpf) [data-f]'); if (f) { stick = f.dataset.f; mark(stick); const r = row(stick), i = r && (r.matches('input,select') ? r : r.querySelector('input,select')); if (i) { i.focus(); if (i.select) i.select(); } } else if (stick && e.target.closest('#vx')) { stick = ''; mark(''); }
  });
  document.addEventListener('focusin', e => { const r = e.target.closest && e.target.closest('#inpcol tr[data-r]'); if (r && shown.length) { stick = r.dataset.r; mark(stick); } if (!beside || !e.target.matches || !e.target.matches(INP)) return;
    const t = feat(e.target), fig = t.v ? to(t.v) : (q('#vx [data-f~="' + CSS.escape(t.f) + '"]') || { closest() {} }).closest('figure'); if (t.f) { stick = t.f; mark(stick); } if (fig) { const el = q('#vx'), a = fig.getBoundingClientRect(), b = el.getBoundingClientRect(); if (a.top < b.top || a.bottom > b.bottom) el.scrollTop += a.top - b.top; }
  });
  /* a card takes its value when the input is left. Beside the views it takes it a moment after the last key, once the value is a valid one */
  let typing = 0; document.addEventListener('input', e => { let i = e.target; clearTimeout(typing); if (!beside || !i.matches || !i.matches(INP) || !i.matches('input:not([type=checkbox])') || (i.type === 'number' && /^[.,-]$/.test(e.data || ''))) return; typing = setTimeout(() => { if (!i.isConnected) i = document.activeElement; if (!i.matches(INP) || !i.validity) return; const s = i.validity; if (i.value.trim() !== '' && !s.badInput && !s.rangeUnderflow && !s.rangeOverflow) i.dispatchEvent(new Event('change', { bubbles: true })); }, 600); });
  document.addEventListener('change', () => clearTimeout(typing), true);
  document.addEventListener('mousemove', e => { const f = e.target.closest && e.target.closest('#vx figure'); if (!f || !f._d) return; const v = shown.find(s => s.id === f.dataset.v), s = q('svg', f); if (!v || !v.x || !s) return; const r = s.getBoundingClientRect(), x = f._d.x0 + (e.clientX - r.left - f._d.ox) / f._d.s; if (x >= f._d.x0 && x <= f._d.x1) C.setCursor(x, 'vx'); });
  /* an input that a view on the page shows needs no second drawing of itself (ctxvis.js) */
  V.holds = k => shown.length > 0 && !!q('#vx [data-f~="' + CSS.escape(k) + '"]');
  /* dragging a handle */
  V.set = (path, val) => { engine.edit(path, val); };
  let held = null; const moveTo = (e, done) => { const { d, g, x, y } = held, v = g.axis === 'y' ? g.y - (e.clientY - y) / d.sy : g.x + (e.clientX - x) / d.s; held.v = v; if (done) g.on(v, true); else if (!held.raf) held.raf = requestAnimationFrame(() => { if (held) { held.raf = 0; g.on(held.v, false); } }); };
  document.addEventListener('pointerdown', e => { const c = e.target.closest && e.target.closest('#vx [data-drag]'); if (!c) return; halt(); const d = e.target.closest('figure')._d; held = { d, g: d.drags[+c.dataset.drag], x: e.clientX, y: e.clientY }; e.preventDefault(); document.body.classList.add('vxdrag'); });
  document.addEventListener('pointermove', e => { if (held) moveTo(e); }); ['pointerup', 'pointercancel'].forEach(n => document.addEventListener(n, e => { if (!held) return; moveTo(e, true); cancelAnimationFrame(held.raf); held = null; document.body.classList.remove('vxdrag'); }));
  engine.on('tier1', () => { if (held) { C.buildModel(); V.draw(); } });      /* the page follows a little later */
  const dv = C.drawView; C.drawView = () => { dv(); V.draw(); };
  const uc = C.updateViewCursor; C.updateViewCursor = () => { uc(); station(); };
  const ab = C.applyBranch; C.applyBranch = pre => { ab(pre); if (!pre) V.draw(); };
})(typeof CAE === 'undefined' ? module.exports = { A: {}, H: s => String(s) } : CAE);
