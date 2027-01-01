// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the picture of the whole engine follows the page. It marks the part, station or path that the page is about and carries the page's numbers on it. When
   it has scrolled under the header, a strip with the small engine and the same numbers stays in sight.

   CAE.focus.add('7.3 7.3/fuel', {          // pages by id, '7.3/*' for every part without one of its own
     room: m => [top, right, bottom, left], // optional, px kept free around the engine beside the rows of labels
     draw(d, m) { ... },                    // optional, drawn on the section with the kit of js/views.js, in mm from the throat and from the axis. d.e: the section
     tags: m => [{                          // the numbers, the most important first: what does not fit in the width is left out from the end
       t: 'Hot wall', v: '1,191 K',         // its name and its value with the unit. The value may be missing
       x: 0, r: 12,                         // the point it belongs to. Without x it stands in the strip alone
       at: e => [px, py],                   // in place of x and r: a point in px of the section e, for what stands beside the engine. Left out in 3-D
       low: true,                           // in the row under the engine
       bad: true, f: 'wall.throat'          // in red, and the input row that a click goes to
     }],
     note: m => 'Pressures are absolute'    // optional, a line of small print
   }, 'plain');                             // optional: the colour field that the page opens with
   Everything is read from m, as in a view. A page without an entry shows the results of its stage in the strip. */
(function (C) {
  const { q, qa, A, H } = C, V = C.views, N = v => (Math.round(v * 10) / 10).toString(), F = C.focus = { of: {} };
  F.add = (ids, spec, field) => ids.split(' ').forEach(id => { F.of[id] = Object.assign({}, F.of[id], spec); const b = C.BRANCH_VIEW[id]; if (field && b) b.field = field; });
  /* the page on the screen: a branch, a stage, a node of Test mode (T1.2) or a page of Studies and Results (st:board, r:report) */
  F.id = () => { const k = C.nodeNow && C.nodeNow(); return A.mode === 'test' ? (C.TM && C.TM.sub) || A.node || 'T0' : A.emb ? (F.of[A.emb.node] ? A.emb.node : A.emb.page) : k ? k.id : A.stage; };
  const spec = id => F.of[id] || F.of[id.replace(/[/.][^/.]*$/, '/*')] || null;
  const safe = (f, or) => { try { return f() || or; } catch (e) { console.error(e); return or; } };
  F.now = m => { const id = F.id(), s = spec(id); if (!s || !m || C.gated && C.gated(id)) return null; return { s, tags: safe(() => s.tags && s.tags(m), []).filter(Boolean) }; };
  /* the results that matter on any page */
  const P = v => kd('P', v, 1) + ' ' + ku('P');
  const general = m => { const s = (m.t2 || {}).summary || {}, p = m.t1.perf, w = C.wallMargin && C.wallMargin(), f = s.fuel_p_margin; return [{ t: 'Thrust', v: kd('F', p.thrust, 0) + ' ' + ku('F') }, w && { t: 'Hot wall, as judged', v: C.T(w.T), bad: w.margin < 0 }, isNum(f) && { t: f < 0 ? 'Fuel pressure short' : 'Spare fuel pressure', v: P(Math.abs(f)), bad: f < 0 }, { t: 'Throat', v: 'Ø' + C.mmT(2 * m.rt, 2) }].filter(Boolean); };

  /* ================================================================ the labels on the picture ================================================================ */
  let pen; const wide = (t, b) => { pen = pen || document.createElement('canvas').getContext('2d'); pen.font = (b ? '600 12px ' : '11px ') + getComputedStyle(document.body).fontFamily; return pen.measureText(t).width; };
  /* one row: each label above its point, pushed aside where two would touch. Returns the left edge and the width of each */
  const lay = (l, X, a, b) => {
    l = l.map(t => ({ t, w: Math.ceil(Math.max(wide(t.t), t.v ? wide(t.v, true) : 0)) + 14, c: X(t) })); while (l.length > 1 && l.reduce((s, k) => s + k.w + 6, -6) > b - a) l.pop(); l.sort((p, k) => p.c - k.c);
    let x = a; l.forEach(k => { k.l = Math.max(x, Math.min(b - k.w, k.c - k.w / 2)); x = k.l + k.w + 6; }); x = b; for (let i = l.length - 1; i >= 0; i--) { l[i].l = Math.max(a, Math.min(l[i].l, x - l[i].w)); x = l[i].l - 6; } return l;
  };
  const chips = (tags, W, Hh, at, lx, e, y0) => {
    const on = tags.filter(t => t.x != null || t.at && e), put = (l, top, a, b) => lay(l, t => at(t)[0], a, b).map(k => { const [px, py] = at(k.t), h = k.t.v ? 32 : 19, y = top ? y0 || 6 : Hh - 8 - h, c = Math.max(k.l + 6, Math.min(k.l + k.w - 6, px)), e = top ? y + h : y; return ['<path class="ld" d="M' + N(c) + ' ' + N(e) + 'L' + N(px) + ' ' + N(py) + '"/><circle class="ld" cx="' + N(px) + '" cy="' + N(py) + '" r="3"/>', '<g class="ft' + (k.t.bad ? ' bad' : '') + '"' + (k.t.f ? ' data-f="' + H(k.t.f) + '"' : '') + '><rect x="' + N(k.l) + '" y="' + N(y) + '" width="' + k.w + '" height="' + h + '" rx="3"/><text x="' + N(k.l + k.w / 2) + '" y="' + N(y + 13) + '">' + H(k.t.t) + '</text>' + (k.t.v ? '<text class="v" x="' + N(k.l + k.w / 2) + '" y="' + N(y + 27) + '">' + H(k.t.v) + '</text>' : '') + '</g>']; });
    const all = put(on.filter(t => !t.low), true, lx, W - 8).concat(put(on.filter(t => t.low), false, 8, W - 8)); return all.map(k => k[0]).join('') + all.map(k => k[1]).join('');
  };
  F.chips = chips;
  /* what the section leaves free: [top, right, bottom, left]. The labels stand in a row above and a row below */
  F.room = (m, W, legend, thick) => { const n = F.now(m); if (!n) return null; const e = safe(() => n.s.room && n.s.room(m, W), [0, 0, 0, 0]), pts = n.tags.filter(t => t.x != null || t.at), up = pts.some(t => !t.low), lo = pts.some(t => t.low), slim = W < 500, sm = !slim && (thick || n.s.note && safe(() => n.s.note(m), '')) ? 14 : 0; return [(up ? 46 : 20) + sm + e[0] + (slim && legend ? 44 : 0), 24 + e[1], (lo ? 50 : 34) + e[2], (legend && !slim ? 130 : 24) + e[3]]; };
  const small = (n, e, m, W) => { const t = [safe(() => n.s.note && n.s.note(m), ''), e.wk > 1 ? 'wall drawn ×' + e.wk : ''].filter(Boolean).join(', '); return t && W > 500 ? '<text class="sm" x="' + (W - 10) + '" y="' + (q('.ft,.lline', q('#vp')) || n.tags.some(t => !t.low) ? 52 : 16) + '" text-anchor="end">' + H(t[0].toUpperCase() + t.slice(1)) + '</text>' : ''; };
  F.paint = m => {
    const vp = q('#vp'), n = F.now(m), e = C.vpE, W = vp.clientWidth, Hh = vp.clientHeight, slim = W < 500; qa('.vpf', vp).forEach(x => x.remove()); if (!n) return;
    if (e) {
      const on = q('#vpg', vp); if (!on) return;      /* the picture is not drawn yet, such as while a result is on its way */
      const d = new V.Kit(W, Hh, 'main'); d.s = d.sy = e.s; d.ox = e.X(0); d.oy = e.cy; d.x0 = d.y0 = 0; d.x1 = m.xmax; d.y1 = m.rmax; d.top = 0; d.low = Hh; d.e = e; safe(() => n.s.draw && n.s.draw(d, m));
      const g = document.createElementNS('http://www.w3.org/2000/svg', 'g'); g.setAttribute('class', 'vpf'); g.innerHTML = '<defs>' + Object.values(d.defs).map(x => x[1]).join('') + '</defs>' + d.g.join('') + small(n, e, m, W) + chips(n.tags, W, Hh, t => (t.at ? t.at(e) : [e.X(t.x), e.Y((t.low ? -1 : 1) * t.r)]), q('.legend', vp) && !slim ? 128 : 8, e, slim && q('.legend', vp) ? 52 : 6); on.appendChild(g); return;
    }
    const S = C.view3d && C.view3d.stageView(); if (!S || !S.g || !S.cam) return; const tb = q('.tblock', vp); if (tb) tb.hidden = true; const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('class', 'vpf v3'); s.setAttribute('width', W); s.setAttribute('height', Hh);
    const M = S.matrices().MVP, at = t => { const p = [t.x, (t.low ? -1 : 1) * t.r, 0], c = [0, 1, 3].map(i => M[i] * p[0] + M[4 + i] * p[1] + M[8 + i] * p[2] + M[12 + i]); return [(c[0] / c[2] + 1) / 2 * W, (1 - c[1] / c[2]) / 2 * Hh]; }; s.innerHTML = chips(n.tags.slice(0, 5), W - (slim ? 0 : 40), slim ? Hh - 46 : Hh, at, slim ? 8 : 128, null, slim ? 64 : 36); vp.appendChild(s);
  };
  if (C.view3d && C.view3d._Viewer) { const P_ = C.view3d._Viewer.prototype, d0 = P_.draw; let raf = 0; P_.draw = function () { const r = d0.apply(this, arguments); if (this === C.view3d.stageView() && A.view === '3d') { copy3(this); cancelAnimationFrame(raf); raf = requestAnimationFrame(() => { if (A.view === '3d' && C.model && q('#vp')) F.paint(C.model); }); } return r; }; }

  /* ================================================================ the strip that stays in sight ================================================================ */
  let strip = null, on = false, soon = 0;
  const copy3 = S => { const c = on && strip && q('canvas', strip); if (!c || !S.canvas.width) return; const k = S.canvas, w = c.width, h = c.height, z = Math.min(w / k.width, h / k.height); c.getContext('2d').clearRect(0, 0, w, h); c.getContext('2d').drawImage(k, (w - k.width * z) / 2, (h - k.height * z) / 2, k.width * z, k.height * z); };
  /* the height: a page can set its own in BRANCH_VIEW (pin: px, or 0 for none). A low window keeps its room for the page */
  const tall = () => { const k = C.nodeNow && C.nodeNow(), b = k && C.branchView(k.id); if (innerHeight < 700) return 0; return b && b.pin != null ? b.pin : Math.min(innerWidth < 700 ? 96 : 120, Math.round(innerHeight * 0.14)); };
  const fill = () => {
    const m = C.model, e = C.vpE, h = strip._h - 2; if (!m) return; const t = (F.now(m) || { tags: [] }).tags, l = (t.length ? t : general(m)).filter(x => x.v), pic = q('.pv', strip), W = Math.min(300, Math.round(innerWidth * 0.24));
    if (e) { const s = q('#vp svg.eng'); if (s) { const c = s.cloneNode(true), x0 = e.X(e.xa) - 6, x1 = e.X(m.xmax) + 6, b = e.rout * e.s + 6; const g = c.querySelector('#vpg'); g.removeAttribute('transform'); c.querySelectorAll('.ft,text,.vxm,.ld').forEach(x => x.remove()); c.querySelectorAll('[id]').forEach(x => { x.id = 'pin-' + x.id; }); let html = c.innerHTML.replace(/href="#/g, 'href="#pin-').replace(/url\(#(?!pin-)/g, 'url(#pin-'); pic.innerHTML = '<svg viewBox="' + [x0, e.cy - b, x1 - x0, 2 * b].map(N).join(' ') + '" width="' + W + '" height="' + h + '">' + html + '</svg>'; } }
    else if ((q('#vp svg.eng[data-crop]'))) { const c = q('#vp svg.eng[data-crop]').cloneNode(true), box = c.dataset.crop; c.querySelectorAll('.vpf,text').forEach(x => x.remove()); c.querySelectorAll('[id]').forEach(x => { x.id = 'pin-' + x.id; }); pic.innerHTML = '<svg viewBox="' + box + '" width="' + W + '" height="' + h + '">' + c.innerHTML + '</svg>'; }
    else if (!q('canvas', pic)) { const k = Math.min(2, devicePixelRatio || 1); pic.innerHTML = '<canvas width="' + W * k + '" height="' + h * k + '" style="width:' + W + 'px;height:' + h + 'px"></canvas>'; const S = C.view3d && C.view3d.stageView(); if (S) S.invalidate(); }
    const html = l.map(x => '<div' + (x.bad ? ' class="bad"' : '') + '><span>' + H(x.t) + '</span><b>' + H(x.v) + '</b></div>').join(''), nums = q('.pn', strip); if (nums._h !== html) { nums._h = html; nums.innerHTML = html; }
  };
  F.pin = () => {
    const vp = q('#vp'), c = q('#content'), ctx = q('#ctx'); if (!vp || !c) return; const head = ctx ? ctx.getBoundingClientRect().bottom : 0, r = vp.getBoundingClientRect(), h = tall(), was = on; on = h > 0 && r.height > 0 && r.bottom < head + 24 && document.documentElement.scrollHeight > innerHeight + r.height;
    if (on) { if (!strip || !strip.isConnected) { strip = document.createElement('div'); strip.id = 'pin'; strip.innerHTML = '<div class="pin"><button class="pv" title="Back to the picture of the engine" aria-label="Back to the picture of the engine"></button><div class="pn"></div></div>'; q('.pv', strip).onclick = () => window.scrollTo({ top: 0, behavior: 'smooth' }); } if (c.firstChild !== strip) c.prepend(strip); strip._h = h; strip.firstChild.style.height = h + 'px'; if (!was) fill(); }
    if (strip) strip.hidden = !on; if (was !== on) document.documentElement.style.setProperty('--pin', on ? h + 'px' : '0px');
  };
  window.addEventListener('scroll', () => { if (!soon) soon = requestAnimationFrame(() => { soon = 0; F.pin(); }); }, { passive: true }); window.addEventListener('resize', F.pin);
  const dv = C.drawView; C.drawView = () => { dv(); const m = C.model; if (m && q('#vp')) { if (A.view !== '3d' && C.vpE) F.paint(m); F.pin(); if (on) fill(); } const vp = q('#vp'); if (vp) vp.classList.toggle('vpon', !!q('.vpf', vp)); const h = q('#chead'); if (h) h.classList.toggle('nofield', !q('#vp .legend .lsw,#vp .v3root')); };
  const at0 = C.afterTask; let wait = 0; C.afterTask = function () { at0 && at0.apply(this, arguments); clearTimeout(wait); wait = setTimeout(() => { if (C.model && F.now(C.model)) C.drawView(); }, 120); };
})(CAE);
