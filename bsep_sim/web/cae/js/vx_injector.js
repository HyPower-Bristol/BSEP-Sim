// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the views of stage 6 Injector, size and spray pages (see js/views.js). Every dimension comes from the geometry block of the injector result, the same one
   the server draws from (injector/drawing.py). Element axes in mm: z along the axis, 0 at the face and positive into the chamber, u across, positive away from the
   chamber axis (face.elements[].angle_deg turns each element so). One description of the element, elem(), serves the 2-D sections and the 3-D parts. */
(function (C) {
  const V = C.views, OX = '#3b7dd8', FU = '#c9702b', TINT = { ox: '#c3d8f6', fuel: '#f4d9bf' }, INK = { ox: OX, fuel: FU }, GAS = '#fdf1e4', RGB = { ox: [0.23, 0.49, 0.85], fuel: [0.79, 0.44, 0.17] }, RAD = Math.PI / 180;
  const inj = m => m.cfg.injector || {}, kind = m => (m.cfg.orifice_injector ? 'orifice' : inj(m).type || 'coax_swirl');
  const has = m => !!(m.cfg.injector || m.cfg.orifice_injector) && !(m.cfg.operating || {}).fuel_water, els = m => has(m) && !m.cfg.orifice_injector;
  const NAME = m => (m.cfg.operating.oxidizer === 'N2O' ? 'N2O' : 'LOx'), name = (m, k) => (k === 'ox' ? NAME(m) : 'fuel'), Cap = s => s[0].toUpperCase() + s.slice(1);
  const mm = (v, dp) => C.mmT(v, dp == null ? 2 : dp), dia = (v, dp) => 'Ø' + mm(v, dp), deg = v => fmt(v, 1) + '°', flow = v => (v < 1 ? fmt(v * 1e3, 1) + ' g/s' : C.flowT(v, 3));
  const IMP = /^(like|unlike)/, CID = { ox: 'e_cdo cdo', fuel: 'e_cdf cdf' };

  /* a server task of the views */
  const task = (m, id, name, params, label) => { const t = m.task(id, name, params, { run: true, label, stage: 'injector' }) || {}; return t; };
  /* the sized injector, or a sentence where there is none yet. Same task as the cards of the stage */
  const res = m => {
    const t = task(m, 'injector', 'injector', {}, 'Injector sizing'), d = t.d || t.prev;
    if (t.err) return 'The injector sizing has no result for this design. The cards below say why.';
    return d && d.geometry && d.geometry.type === kind(m) ? d : 'Sizing the injector.';
  };
  const withRes = f => (d, m) => { const r = res(m); return typeof r === 'string' ? r : f(d, m, r); };

  /* ================================================================ one element ================================================================ */
  const elem = (m, r, geo, face) => {
    const g = geo || r.geometry, el = g.element, k = g.type, f = face === undefined ? r.face : face, lay = inj(m).layout || {}, rows = r.resized && r.resized.length ? r.resized : r.elements || [], jet = (r.jets && r.jets.circuits) || [];
    const mid = k === 'coax_swirl' ? 'ox' : el.center || null, E = { kind: k, mid, out: mid && (mid === 'ox' ? 'fuel' : 'ox'), swirls: [], holes: [], ann: null, post: null, pintle: null, guess: [], imp: el.impingement_points || null, el };
    const shape = p => p.shape || (k === 'orifice' ? 'round' : 'swirl'), recess = el.recess_mm != null ? el.recess_mm : null, tip = mid && k !== 'pintle' ? -(recess || 0) : 0;
    E.tip = tip; E.recess = recess;
    const film = i => { const a = rows[i] && rows[i].film_mm, b = jet[i] && jet[i].film_mm; return a != null ? a : b != null ? b : null; };
    const swirl = (key, u, exit) => { const p = el[key], i = key === 'ox' ? 0 : 1, din = p.inlet_hole_d_mm, w = { key, u, r: p.nozzle_bore_d_mm / 2, Rc: p.swirl_chamber_d_mm / 2, din, n: p.inlet_count, arm: p.inlet_arm_radius_mm, Ln: p.nozzle_length_mm, linl: p.inlet_length_mm, exit, film: film(i), angle: g.circuits[key].cone_full_deg }; w.z1 = exit - w.Ln; w.z0 = w.z1 - din; E.swirls.push(w); return w; };
    const holes = (key, u0) => { const p = el[key], l = p.holes || [{ x_mm: u0 || 0, y_mm: 0, angle_deg: 0, azimuth_deg: 0 }]; l.forEach(h => E.holes.push({ key, d: p.hole_d_mm, L: p.hole_length_mm, x: h.x_mm, y: h.y_mm, a: h.angle_deg * RAD, az: h.azimuth_deg * RAD })); };
    if (k === 'pintle') {
      const port = el[mid], ann = el[E.out], D = el.pintle_d_mm, w = el.pintle_wall_mm != null ? el.pintle_wall_mm : D / 8, skip = el.skip_distance_mm != null ? el.skip_distance_mm : D / 2, h = port.port_d_mm || port.port_height_mm, a = port.port_angle_deg * RAD;
      if (el.pintle_wall_mm == null) E.guess.push('wall'); if (el.skip_distance_mm == null) E.guess.push('skip'); const span = h / Math.sin(a);
      E.pintle = { key: mid, D, w, skip, h, span, run: port.port_angle_deg < 90 ? w / Math.tan(a) : 0, end: skip + span + Math.max(w, 0.08 * D), half: el.combined_half_angle_deg, port };
      E.ann = { key: E.out, ro: ann.outer_d_mm / 2, ri: D / 2, L: ann.length_mm, z0: -(ann.length_mm != null ? ann.length_mm : 0.8 * D) };
    } else if (mid) {
      const p = el[E.out], q = el[mid], sw = shape(q) === 'swirl', bore = (sw ? q.nozzle_bore_d_mm : q.hole_d_mm) / 2;
      let rear;
      if (shape(p) === 'swirl') rear = swirl(E.out, 0, 0).z0;
      else { const L = p.length_mm != null ? p.length_mm : sw ? 0.6 * q.nozzle_length_mm : 4 * q.hole_d_mm; if (p.length_mm == null) E.guess.push('annulus'); rear = -L; E.ann = { key: E.out, ro: p.outer_d_mm / 2, ri: Math.max(p.inner_d_mm, el.post_outer_d_mm || 0) / 2, L: p.length_mm, z0: rear }; }
      /* the post: its outer diameter from the block, or for a bi-swirl element from the input 'post wall', which the layout check uses as well */
      const wall = lay.post_wall != null ? lay.post_wall * 1e3 : inj(m).t_post != null ? inj(m).t_post * 1e3 : null, ro = el.post_outer_d_mm != null ? el.post_outer_d_mm / 2 : wall != null ? bore + wall : null;
      E.post = { ri: bore, ro: ro || bore, known: ro != null, tip };
      if (sw) { const w = swirl(mid, 0, tip); if (w.z1 > rear) { w.z1 = rear; w.z0 = rear - w.din; } } else { holes(mid); E.holes.forEach(h => { if (h.L == null) h.zb = rear - 1; }); }
    } else {
      for (const key of ['ox', 'fuel']) {
        const p = el[key];
        if (shape(p) === 'swirl') swirl(key, p.x_mm || 0, 0);
        else holes(key, k === 'orifice' ? 0.4 * (el.ox.hole_d_mm + el.fuel.hole_d_mm) * (key === 'ox' ? -1 : 1) : 0);
      }
    }
    const dmax = Math.max(0, ...E.holes.map(h => h.d));
    E.holes.forEach(h => { if (h.zb == null) h.zb = h.L != null ? -h.L * Math.cos(h.a) : -4 * dmax; });
    const back = Math.min(0, ...E.swirls.map(w => w.z0), ...E.holes.map(h => h.zb), E.ann ? E.ann.z0 : 0);
    const reach = Math.max(1, ...E.swirls.map(w => Math.abs(w.u) + Math.max(w.Rc, w.r)), ...E.holes.map(h => Math.hypot(h.x, h.y) + h.d / 2 + Math.tan(h.a) * -h.zb), E.ann ? E.ann.ro : 0);
    E.Rb = f && f.body_radius_mm && k !== 'orifice' ? Math.max(f.body_radius_mm, reach + 0.3) : reach * 1.25 + 0.5; E.reach = reach;
    E.back = back - Math.max(1, 0.12 * -back);
    return E;
  };

  /* a section through the element on the plane of its u axis, drawn at (z + oz, u + ou). o: zmin cuts it off, plate false leaves the metal out, cones is their reach */
  const drawElem = (d, E, o) => {
    o = o || {}; const oz = o.oz || 0, ou = o.ou || 0, cz = z => Math.max(z, o.zmin == null ? -1e9 : o.zmin) + oz, P = l => l.map(p => [cz(p[0]), p[1] + ou]);
    const poly = (pts, fill, q) => d.path(P(pts), Object.assign({ fill, c: 'ink', w: 1 }, q)), rect = (a, b, u0, u1, fill, q) => poly([[a, u0], [b, u0], [b, u1], [a, u1]], fill, q), metal = () => d.hatch(V.COL.shell);
    const line = (a, b, q) => d.path(P([a, b]), q), dash = E.guess.length;
    if (o.plate !== false) rect(E.back, 0, -E.Rb, E.Rb, metal(), { w: 1.4 });
    if (E.ann) { const a = E.ann; rect(a.z0, 0, -a.ro, a.ro, TINT[a.key], { f: 'e_ann', dash: a.L == null ? '4 3' : null }); if (a.ri > E.post_r) rect(a.z0, 0, -a.ri, a.ri, metal()); }
    for (const w of E.swirls.filter(w => !E.mid || w.key === E.out).concat(E.swirls.filter(w => E.mid && w.key === E.mid))) {
      const u = w.u, inner = E.mid && w.key === E.mid, p = [[w.z0, u + w.Rc], [w.z1, u + w.Rc], [w.z1, u + w.r], [w.exit, u + w.r], [w.exit, u - w.r], [w.z1, u - w.r], [w.z1, u - w.Rc], [w.z0, u - w.Rc]];
      if (inner) { const s = E.post; rect(E.swirls.concat([{ z0: 0 }])[0].z0, s.tip, -s.ro, s.ro, metal(), { f: 'tp pw l_pw', dash: s.known ? null : '4 3' }); if (s.tip < 0) rect(s.tip, 0, -s.ro, s.ro, GAS, { c: 'none' }); }
      poly(p, TINT[w.key], { f: w.key === 'ox' ? 'nio rbo' : 'nif rbf' });
      if (w.film != null && w.film < w.r) { const a = w.r - w.film; rect(w.z0, w.exit, u - a, u + a, GAS, { c: 'none' }); }
      for (const s of [1, -1]) if (o.zmin == null || (w.z0 + w.z1) / 2 > o.zmin) d.circle((w.z0 + w.z1) / 2 + oz, u + s * w.arm + ou, w.din / 2, { fill: TINT[w.key], c: 'ink', w: 1, f: w.key === 'ox' ? 'nio rbo' : 'nif rbf' });
    }
    if (E.mid && E.holes.length && E.post) { const s = E.post; rect(E.back, s.tip, -s.ro, s.ro, metal(), { f: 'pw l_pw', dash: s.known ? null : '4 3' }); if (s.tip < 0) rect(s.tip, 0, -s.ro, s.ro, GAS, { c: 'none' }); }
    if (E.pintle) {
      const p = E.pintle, R = p.D / 2, rb = R - p.w, a = p.skip, b = p.skip + p.span;
      rect(E.back, p.end, -R, R, metal(), { f: 'e_pd', w: 1.4, dash: dash ? '4 3' : null }); rect(E.back, Math.max(b - p.run, a), -rb, rb, TINT[p.key], { f: 'e_pw' });
      for (const s of [1, -1]) poly([[a - p.run, s * rb], [a, s * R], [b, s * R], [b - p.run, s * rb]], TINT[p.key], { f: 'e_np e_ps e_bl e_pa' });
    }
    const slope = h => Math.tan(h.a) * Math.cos(h.az);
    for (const h of E.holes.slice().sort((a, b) => Math.abs(b.y) - Math.abs(a.y))) {
      const k = slope(h), half = h.d / 2 * Math.hypot(1, k), u = (E.xsec ? h.y : h.x), s = E.xsec ? Math.tan(h.a) * Math.sin(h.az) : k, off = !E.xsec && Math.abs(h.y) > h.d / 2, at = z => u + s * (z - E.tip);
      poly([[h.zb, at(h.zb) + half], [E.tip, u + half], [E.tip, u - half], [h.zb, at(h.zb) - half]], off ? 'none' : TINT[h.key], { dash: off || h.L == null ? '4 3' : null, c: off ? INK[h.key] : 'ink', f: CID[h.key] });
    }
    if (o.plate !== false) line([0, E.Rb], [0, Math.max(0, E.ann ? E.ann.ro : E.swirls.length && E.mid ? Math.max(...E.swirls.map(w => w.r)) : E.Rb)], { c: 'ink', w: 2 });
    if (o.cones) for (const w of E.swirls) { if (w.angle == null) continue; const t = Math.tan(Math.min(w.angle, 170) * RAD / 2); for (const s of [1, -1]) line([w.exit, w.u + s * w.r], [w.exit + o.cones, w.u + s * (w.r + o.cones * t)], { c: INK[w.key], dash: '6 3', w: 1.5, f: w.key === 'ox' ? 'cone' : 'e_cf' }); }
  };
  /* like-impinging holes lie in the y direction of the element: their section is the y-z plane, one fan above the other */
  const fans = E => (/^like/.test(E.kind) ? ['ox', 'fuel'].map((k, i) => { const H = E.holes.filter(h => h.key === k); return Object.assign({}, E, { holes: H, xsec: true, key: k, ou: (i ? -1 : 1) * E.Rb * 1.08, imp: E.imp.filter(p => p.circuit === k) }); }) : [Object.assign({}, E, { ou: 0, imp: E.imp })]);
  /* the jets from the holes to where they meet, and the spray that leaves that point */
  const jets = (d, E, o) => {
    o = o || {}; const oz = o.oz || 0, ou = o.ou || 0;
    for (const h of E.holes) {
      const u = E.xsec ? h.y : h.x, p = E.imp && E.imp.find(q => !q.circuit || q.circuit === h.key); if (E.imp && !E.xsec && Math.abs(h.y) > h.d / 2) continue;
      const zt = p ? p.z_mm : o.len, ut = p ? (E.xsec ? p.y_mm : p.x_mm) : u;
      d.path([[oz + E.tip, u + ou], [oz + zt, ut + ou]], { c: INK[h.key], w: Math.max(2, h.d * d.s * 0.45), op: 0.75, f: CID[h.key] });
    }
    for (const p of E.imp || []) { const u = E.xsec ? p.y_mm : p.x_mm, t = p.circuit ? 0 : Math.tan((E.el.resultant_angle_deg || 0) * RAD); d.path([[oz + p.z_mm, u + ou], [oz + o.len, u + ou + (o.len - p.z_mm) * t]], { c: 'ink', w: 2, dash: '7 4' }); d.circle(oz + p.z_mm, u + ou, 0.18, { fill: 'var(--ink)', c: 'ink' }); }
  };
  const flowKey = (d, m, r, per) => {
    const g = r.geometry, n = per ? g.operating.n_elements : 1;
    ['ox', 'fuel'].forEach((k, i) => say(d, 8, 16 + 16 * i, Cap(name(m, k)) + ' ' + flow(g.circuits[k].mdot_kg_s / n) + (per && d.W >= 300 ? (kind(m) === 'orifice' ? ' per hole' : ' per element') : '') + (d.W < 200 ? '' : ', Δp ' + C.barT(g.circuits[k].dp_bar, 1)), { a: 'start', c: INK[k], f: k === 'ox' ? 'dpo' : 'dpf' }));
  };
  /* text fixed in px that still takes part in a comparison */
  const say = (d, px, py, t, o) => d.textPx(px, py, d.both(t, (o || {}).f), o);

  /* ---- the element cut along its axis, with its sizes ---- */
  const section = (d, m, r) => {
    const E = elem(m, r), g = r.geometry, narrow = d.W < 560, side = narrow ? 14 : 150;
    if (IMP.test(E.kind)) return impinging(d, m, r, E);
    const front = E.pintle ? E.pintle.end + 0.8 * E.Rb : Math.max(0.55 * E.Rb, 2.5), rightDims = narrow ? 120 : 190;
    const U = E.pintle ? 1.5 * E.Rb : E.Rb;
    d.frame(E.back, -U, front, U, { pad: [46, rightDims, E.swirls.length ? 66 : 44, side] });
    drawElem(d, E, { cones: E.swirls.length ? front : 0 }); d.axis(); flowKey(d, m, r, true);
    const X = z => d.X(z), s = d.s, beyond = (front - 0) * s + 12, ud = (p, off, text, f, pos) => d.dim([0, -p], [0, p], -off, text, { f, side: 1, pos });
    const note = (z, u, dx, dy, t, f) => d.note(z, u, dx, dy, t, { f });
    const dims = [];
    for (const w of E.swirls) {
      const K = w.key === 'ox' ? { f: 'nio rbo', c: 'cone' } : { f: 'nif rbf', c: 'e_cf' }, zc = (w.z0 + w.z1) / 2, up = E.mid ? w.key === E.mid : w.u < 0;
      note(zc, w.u + w.arm, narrow ? 8 : -44, narrow ? (up ? 62 : 48) - d.Y(w.u + w.arm) : up ? -30 : -14, w.n + ' ' + (narrow ? '' : name(m, w.key) + ' ') + 'inlets ' + dia(2 * w.din / 2), K.f);
      if (E.mid) dims.push([w.r, Cap(name(m, w.key)) + ' ' + dia(2 * w.r), K.f]);
      else d.dim([0, w.u - w.r], [0, w.u + w.r], -beyond, Cap(name(m, w.key)) + ' ' + dia(2 * w.r), { f: K.f, side: 1 });
    }
    if (E.ann) dims.push([E.ann.ro, (narrow ? '' : 'Annulus ') + dia(2 * E.ann.ro), 'e_ann']);
    if (E.mid && E.holes.length) dims.push([E.holes[0].d / 2, Cap(name(m, E.mid)) + ' ' + dia(E.holes[0].d), CID[E.mid]]);
    if (E.pintle) dims.push([E.pintle.D / 2, 'Pintle ' + dia(E.pintle.D), 'e_pd']);
    dims.sort((a, b) => a[0] - b[0]).forEach((q, i) => ud(q[0], beyond + i * (narrow ? 20 : 34), q[1], q[2], i ? 0.06 : 0.94));
    /* nozzle lengths below */
    E.swirls.forEach((w, i) => d.dim([w.z1, -E.Rb], [w.exit, -E.Rb], -17 - i * 21, (narrow ? '' : Cap(name(m, w.key)) + ' nozzle ') + mm(w.Ln), { along: 'x', f: w.key === 'ox' ? 'nio' : 'nif' }));
    /* walls and films, named at the lower left */
    const low = [];
    for (const w of E.swirls) if (w.film != null) low.push([E.back * (w.key === 'ox' ? 0.5 : 0.3), w.u - (w.r - w.film / 2), Cap(name(m, w.key)) + ' film ' + mm(w.film), w.key === 'ox' ? 'nio cone' : 'nif']);
    if (E.post && E.post.known) low.push([E.post.tip + E.back * 0.4, -(E.post.ri + E.post.ro) / 2, (narrow ? 'Wall ' : 'Post wall ') + mm(E.post.ro - E.post.ri), 'tp pw l_pw']);
    if (!narrow) low.sort((a, b) => b[1] - a[1]).forEach((q, i) => note(q[0], q[1], d.X(E.back) - d.X(q[0]) - 8, (q[1] + E.Rb) * s - (low.length - 1 - i) * 18 - 2, q[2], q[3]));
    if (E.holes.length && !E.mid) {
      const seen = {}; for (const h of E.holes) { if (seen[h.key]) continue; seen[h.key] = 1; const n = E.holes.filter(q => q.key === h.key).length, tot = g.element[h.key].hole_count; note(h.zb * 0.55, h.x, narrow ? -8 : d.X(E.back) - d.X(h.zb * 0.55) - 8, h.x < 0 || h.key === 'fuel' ? 30 : -24, (tot > 1 ? tot + ' ' : '') + name(m, h.key) + (tot > 1 ? ' holes ' : ' hole ') + dia(h.d), CID[h.key] + ' e_no e_nf nho nhf'); }
      if (E.kind === 'showerhead' && g.element.spacing_mm) { const xs = E.holes.map(h => h.x), a = Math.min(...xs); d.dim([0, a], [0, a + g.element.spacing_mm], -beyond, 'Spacing ' + mm(g.element.spacing_mm), { f: 'e_sp', side: 1 }); }
    }
    if (E.ann) note(E.ann.z0 * 0.5, (E.ann.ro + (E.ann.ri || (E.post && E.post.ro) || 0)) / 2, narrow ? -6 : -50, -(E.Rb - E.ann.ro) * s - 20, Cap(name(m, E.ann.key)) + ' gap ' + mm(E.ann.ro - (E.ann.ri || (E.post && E.post.ro) || 0), 3), 'e_ann ' + CID[E.ann.key]);
    if (E.pintle) {
      const p = E.pintle, n = p.port.port_count, shape = p.port.port === 'gap' ? 'Gap ' + mm(p.h) : n + (p.port.port === 'slot' ? ' slots ' + mm(p.port.port_width_mm) + ' × ' : ' holes Ø') + mm(p.h);
      note(p.skip + p.span / 2, p.D / 2, -40, -(E.Rb - p.D / 2) * s - 20, shape, 'e_np e_ps e_bl e_pa');
      d.dim([0, -E.Rb], [p.skip, -E.Rb], -10, 'Skip ' + mm(p.skip) + (E.guess.includes('skip') ? ' assumed' : ''), { along: 'x', f: 'e_sk' });
      if (p.half != null) { const t = Math.tan(Math.min(p.half, 85) * RAD), len = Math.min(front - p.skip - p.span / 2, (1.5 * E.Rb - p.D / 2) / t); for (const sg of [1, -1]) d.path([[p.skip + p.span / 2, sg * p.D / 2], [p.skip + p.span / 2 + len, sg * (p.D / 2 + len * t)]], { c: INK[p.key], dash: '6 3', w: 1.6 }); d.angle(p.skip + p.span / 2, p.D / 2, p.half, deg(p.half) + ' half-angle', { R: 34 }); }
    }
    through(d, E);
    say(d, d.W - 6, d.H - 6, 'Chamber side →', { a: 'end', c: 'soft' });
  };
  const through = (d, E) => { if (E.holes.some(h => h.L == null)) say(d, 6, d.H - 6, 'Hole length not given: drawn dashed, through the plate', { a: 'start', c: 'soft', f: 'e_ldo e_ldf' }); };
  const impinging = (d, m, r, E) => {
    const g = r.geometry, F = fans(E), like = F.length > 1, zi = Math.max(...E.imp.map(p => p.z_mm)), front = zi * 1.6, U = like ? 2.08 * E.Rb : E.Rb, narrow = d.W < 560;
    d.frame(E.back, -U, front, U, { pad: [46, narrow ? 16 : 120, 46, narrow ? 16 : 110] }); flowKey(d, m, r, true);
    F.forEach(e => {
      drawElem(d, e, { ou: e.ou }); jets(d, e, { ou: e.ou, len: front }); d.axis(e.ou);
      const seen = {};
      for (const h of e.holes) { if (seen[h.key] || (!e.xsec && Math.abs(h.y) > h.d / 2)) continue; seen[h.key] = 1; const u = e.xsec ? h.y : h.x, slope = Math.tan(h.a) * (e.xsec ? Math.sin(h.az) : Math.cos(h.az)), tot = g.element[h.key].hole_count;
        d.note(h.zb * 0.6, u + slope * h.zb * 0.6 + e.ou, narrow ? -8 : d.X(E.back) - d.X(h.zb * 0.6) - 8, u >= 0 && h.key === 'ox' ? -14 : 22, tot + ' ' + name(m, h.key) + (tot > 1 ? ' holes ' : ' hole ') + dia(h.d), { f: CID[h.key] }); }
      const p = e.imp[0]; if (!p) return; const pu = (e.xsec ? p.y_mm : p.x_mm) + e.ou;
      d.dim([0, -e.Rb + e.ou], [p.z_mm, -e.Rb + e.ou], -12, (narrow ? '' : 'Jets meet at ') + mm(p.z_mm), { along: 'x', f: 'e_fl' });
      const ends = e.holes.filter(h => e.xsec || Math.abs(h.y) <= h.d / 2).map(h => Math.atan2((e.xsec ? h.y : h.x) + e.ou - pu, -p.z_mm) / RAD).map(a => (a + 360) % 360);
      if (ends.length > 1) d.angle(p.z_mm, pu, Math.max(...ends), deg(g.element.included_angle_deg), { from: Math.min(...ends), R: Math.max(24, Math.min(46, p.z_mm * d.s * 0.55)), f: 'e_inc e_ao' });
    });
    if (like && g.element.spacing_mm) say(d, d.W - 6, d.H - 24, 'Fans ' + mm(g.element.spacing_mm) + ' apart', { a: 'end', f: 'e_sp' });
    through(d, E);
    say(d, d.W - 6, d.H - 6, 'Chamber side →', { a: 'end', c: 'soft' });
  };
  const secTitle = m => (/^like/.test(kind(m)) ? 'the two fans, cut through their holes' : kind(m) === 'orifice' ? 'one hole of each side, positions not given' : 'cut along its axis');
  const elemView = { id: 'el', title: 'One element', sub: secTitle, h: 380, wide: true, draw: withRes(section) };
  /* the element without its sizes and spray cones, in a frame with the room a page asks for, for the pages that write their own beside it. Returns its extent
     [z0, -u, z1, u], or a sentence while there is no result */
  C.injElement = (d, m, pad) => {
    const r = res(m); if (typeof r === 'string') return r; const E = elem(m, r), imp = IMP.test(E.kind), front = E.pintle ? E.pintle.end + 0.8 * E.Rb : imp ? 1.6 * Math.max(...E.imp.map(p => p.z_mm)) : Math.max(0.55 * E.Rb, 2.5);
    const U = (E.pintle ? 1.5 : /^like/.test(E.kind) ? 2.08 : 1) * E.Rb; d.frame(E.back, -U, front, U, { pad });
    if (imp) fans(E).forEach(e => { drawElem(d, e, { ou: e.ou }); jets(d, e, { ou: e.ou, len: front }); d.axis(e.ou); }); else { drawElem(d, E); d.axis(); }
    return d.ext;
  };

  /* ---- the element in 3-D, cut open ---- */
  const S = () => V.solid;
  const elemParts = (E, o) => {
    o = o || {}; const T = S().turn, x0 = o.x0 || 0, off = o.off || 0, half = { from: 180, to: 360, n: 64, at: [x0, off, 0] }, parts = [], add = (id, s, group, paint) => parts.push(Object.assign({ id: id + (o.tag || ''), P: s.P, N: s.N }, paint ? { paint } : { group }));
    const back = E.back, ring = (a, b, ri, ro) => T([[a, ri], [b, ri], [b, ro], [a, ro]], half);
    const out = E.mid && E.swirls.find(w => w.key === E.out), inr = E.mid && E.swirls.find(w => w.key === E.mid);
    if (E.mid && !E.pintle) {
      const s = E.post, hole = E.holes[0], ro = E.ann ? E.ann.ro : out.r, z0 = E.ann ? E.ann.z0 : out.z0;
      const prof = [[back, 0]];
      if (inr) prof.push([inr.z0, 0], [inr.z0, inr.Rc], [inr.z1, inr.Rc], [inr.z1, s.ri], [z0, s.ri]);
      else prof.push([back, s.ri], [z0, s.ri]);
      if (out) prof.push([z0, out.Rc], [out.z1, out.Rc], [out.z1, out.r], [0, out.r]); else prof.push([z0, ro], [0, ro]);
      prof.push([0, E.Rb], [back, E.Rb]); add('body', T(prof, half), 'body');
      add('post', ring(z0, s.tip, s.ri, s.ro), 'mach');
      if (E.ann) add('ann', ring(E.ann.z0, 0, Math.max(s.ro, E.ann.ri), E.ann.ro), null, RGB[E.ann.key]);
      if (hole) add('core', T([[back, 0], [s.tip, 0], [s.tip, s.ri * 0.999], [back, s.ri * 0.999]], half), null, RGB[E.mid]);
    } else if (E.pintle) {
      const p = E.pintle, R = p.D / 2, rb = R - p.w, a = p.skip, b = p.skip + p.span, ro = E.ann.ro, z0 = E.ann.z0;
      add('body', T([[back, R], [z0, R], [z0, ro], [0, ro], [0, E.Rb], [back, E.Rb]], half), 'body'); add('ann', ring(z0, 0, R, ro), null, RGB[E.ann.key]);
      add('pintle', T([[back, rb], [a, rb], [a, R], [back, R]], half), 'mach'); add('tip', T([[b, 0], [p.end, 0], [p.end, R], [b, R]], half), 'mach'); add('bore', T([[back, 0], [b, 0], [b, rb * 0.98], [back, rb * 0.98]], half), null, RGB[p.key]);
      if (p.port.port !== 'gap') {      /* the posts between the ports, and the liquid in each port */
        const n = p.port.port_count, wd = p.port.port_width_mm || p.port.port_d_mm;
        for (let i = 0; i < n; i++) { const t = (180 + 360 * i / n) * RAD; if (t > 2 * Math.PI + 1e-6) continue; const ey = Math.cos(t), ez = Math.sin(t); add('port' + i, S().bar([x0 + (a + b) / 2, off + rb * ey, rb * ez], [x0 + (a + b) / 2, off + (R + 0.04 * p.D) * ey, (R + 0.04 * p.D) * ez], Math.min(wd, p.h) / 2, 0, { n: 12 }), null, RGB[p.key]); }
      } else add('gap', ring(a, b, rb, R * 1.03), null, RGB[p.key]);
      if (p.half != null) { const t = Math.tan(Math.min(p.half, 80) * RAD), n = (E.Rb - R) / t, mz = (a + b) / 2; add('sheet', T([[mz, R], [mz + n, R + n * t], [mz + n, R + n * t + 0.15], [mz - 0.15, R]], half), null, RGB[p.key]); }
    } else if (E.swirls.length) {
      E.swirls.forEach(w => { const at = { from: 180, to: 360, n: 48, at: [x0, off + w.u, 0] }, R = w.Rc + Math.max(0.5, 0.15 * w.Rc); add('sw' + w.key, T([[w.z0 - 1, 0], [w.z0, 0], [w.z0, w.Rc], [w.z1, w.Rc], [w.z1, w.r], [0, w.r], [0, R], [w.z0 - 1, R]], at), 'body'); });
      add('face', S().push([[off - E.Rb, 0], [off - E.Rb, -E.Rb], [off + E.Rb, -E.Rb], [off + E.Rb, 0]], 0.01, { at: [x0 + E.back, 0, 0] }), 'body');
    } else {
      /* drilled holes: the plate behind the section plane, and in each hole the liquid in it, cut in half by the same plane */
      const like = /^like/.test(E.kind);
      add('body', T([[like ? -0.25 : back, 0], [0, 0], [0, E.Rb], [like ? -0.25 : back, E.Rb]], half), 'body');
    }
    for (const w of E.swirls) {      /* the film on the wall of each nozzle and swirl chamber, the tangential inlets, and the sheet that leaves */
      const at = { from: 180, to: 360, n: 48, at: [x0, off + w.u, 0] }, a = w.film != null ? w.r - w.film : w.r * 0.8;
      add('film' + w.key, T([[w.z0, a], [w.exit, a], [w.exit, w.r], [w.z1, w.r], [w.z1, w.Rc], [w.z0, w.Rc]], at), null, RGB[w.key]);
      const zc = (w.z0 + w.z1) / 2, len = w.linl + w.din / 2;
      for (let i = 0; i < w.n; i++) { const t = (90 + 180 / w.n + 360 * i / w.n) * RAD, c = Math.cos(t), s = Math.sin(t), p = [x0 + zc, off + w.u + w.arm * c, w.arm * s], q = [p[0], p[1] - len * s, p[2] + len * c]; if (Math.max(p[2], q[2]) > w.Rc * 0.6) continue; add('in' + w.key + i, S().bar(p, q, w.din / 2, 0, { n: 20 }), null, RGB[w.key]); }
      if (w.angle != null && o.cone !== false) { const t = Math.tan(Math.min(w.angle, 160) * RAD / 2), n = o.cone || E.Rb * 0.35; add('cone' + w.key, T([[w.exit, w.r - 0.12], [w.exit + n, w.r + n * t - 0.12], [w.exit + n, w.r + n * t], [w.exit, w.r]], { from: 180, to: 360, n: 56, at: [x0, off + w.u, 0] }), null, RGB[w.key]); }
    }
    if (!E.swirls.length && !E.mid) {
      const like = /^like/.test(E.kind), front = E.imp ? Math.max(...E.imp.map(p => p.z_mm)) : E.Rb;
      E.holes.forEach((h, i) => {
        const dx = Math.tan(h.a) * Math.cos(h.az), dy = Math.tan(h.a) * Math.sin(h.az), at = z => (like ? [x0 + z, off + h.y + dy * z, h.x + dx * z] : [x0 + z, off + h.x + dx * z, -(h.y + dy * z)]);
        if (!like && -(h.y) > h.d) return;      /* a hole in front of the plane would float in the air */
        add('h' + i, S().bar(at(h.zb), at(0), h.d / 2, 0, { n: 24 }), null, RGB[h.key]);
        const p = E.imp && E.imp.find(q => !q.circuit || q.circuit === h.key), end = p ? (like ? [x0 + p.z_mm, off + p.y_mm, p.x_mm] : [x0 + p.z_mm, off + p.x_mm, -p.y_mm]) : at(front);
        add('j' + i, S().bar(at(0), end, h.d * 0.3, 0, { n: 16 }), null, RGB[h.key]);
      });
    }
    return parts;
  };
  const geoKey = r => JSON.stringify([r.geometry.element, r.geometry.circuits.ox.cone_full_deg, r.face && r.face.body_radius_mm]);
  const cad3 = m => {
    const r = res(m); if (typeof r === 'string') return r; const E = elem(m, r), front = E.pintle ? E.pintle.end : E.imp ? Math.max(...E.imp.map(p => p.z_mm)) : E.Rb * 0.6;
    const span = Math.max(2.5 * E.Rb, (front - E.back) * 0.85);
    return { engine: false, look: [28, 16], at: [(E.back + front) / 2, 0, 0], span, wide: (front - E.back) * 1.35, solids: () => elemParts(E).map(p => Object.assign(p, { key: geoKey(r) })) };
  };
  const elem3 = { id: 'el3', title: 'Element, cut open', sub: () => '3-D, drag to turn, liquid in colour', h: 340, cad: cad3,
    draw(d, m) {
      const r = res(m); if (typeof r === 'string') return r; const E = elem(m, r); flowKey(d, m, r, true);
      if (E.kind !== 'orifice') d.note(...d.at([E.swirls.length || E.mid ? E.back * 0.9 : 0, -E.Rb, 0]), -20, 22, 'Element body ' + dia(2 * E.Rb, 1), { f: 'n' });
      if (E.pintle) d.note(...d.at([E.pintle.end, 0, 0]), 30, -40, 'Pintle ' + dia(E.pintle.D), { f: 'e_pd' });
    } };

  /* ================================================================ the face ================================================================ */
  /* points of the openings of one element seen from the chamber, in its own axes (x radial) */
  const ell = (x, y, a, b, t) => Array.from({ length: 28 }, (_, i) => { const q = i * Math.PI / 14, u = a * Math.cos(q), v = b * Math.sin(q); return [x + u * Math.cos(t || 0) - v * Math.sin(t || 0), y + u * Math.sin(t || 0) + v * Math.cos(t || 0)]; });
  const openings = E => {
    const l = [];
    if (E.pintle) { const p = E.pintle; l.push({ k: E.ann.key, p: ell(0, 0, E.ann.ro, E.ann.ro) }, { k: null, p: ell(0, 0, p.D / 2, p.D / 2) }); for (let i = 0; i < (p.port.port_count || 0); i++) { const t = 2 * Math.PI * i / p.port.port_count, w = (p.port.port_width_mm || p.port.port_d_mm) / 2, c = Math.cos(t), s = Math.sin(t), ri = p.D / 2 - p.w; l.push({ k: p.key, p: [[ri, w], [p.D / 2, w], [p.D / 2, -w], [ri, -w]].map(q => [q[0] * c - q[1] * s, q[0] * s + q[1] * c]) }); } return l; }
    if (E.ann) l.push({ k: E.ann.key, p: ell(0, 0, E.ann.ro, E.ann.ro) }, { k: null, p: ell(0, 0, (E.post && E.post.ro) || E.ann.ri, (E.post && E.post.ro) || E.ann.ri) });
    for (const w of E.swirls.slice().sort((a, b) => b.r - a.r)) { l.push({ k: w.key, p: ell(w.u, 0, w.r, w.r) }); if (E.mid && w.key === E.out) l.push({ k: null, p: ell(0, 0, E.post.ro, E.post.ro) }); }
    for (const h of E.holes) l.push({ k: h.key, p: ell(h.x, h.y, h.d / 2 / Math.cos(h.a), h.d / 2, h.az) });
    return l;
  };
  const turn = (e, p) => { const a = (e.angle_deg || 0) * RAD; return [e.x_mm + p[0] * Math.cos(a) - p[1] * Math.sin(a), e.y_mm + p[0] * Math.sin(a) + p[1] * Math.cos(a)]; };
  /* the face at (cx, 0). o: ring to mark, f: feature of the element outlines */
  const drawFace = (d, E, F, o) => {
    o = o || {}; const cx = o.cx || 0, R = F.chamber_bore_d_mm / 2, sh = p => [p[0] + cx, p[1]];
    if (F.plate_outer_d_mm && o.plate !== false) d.circle(cx, 0, F.plate_outer_d_mm / 2, { fill: V.COL.shell, c: 'ink', f: 'pld l_pld' });
    (F.seals || []).forEach(s => [-1, 1].forEach(k => d.circle(cx, 0, (s.mean_d_mm + k * s.width_mm) / 2, { c: 'soft', w: 0.9 })));
    d.circle(cx, 0, R, { fill: '#e4e7ec', c: 'ink', w: 1.8 });
    F.rings.forEach(q => { if (q.radius_mm > 0) d.circle(cx, 0, q.radius_mm, { c: 'line', dash: '6 4' }); });
    let i0 = 0; const ringOf = []; F.rings.forEach((q, k) => { for (let i = 0; i < q.n; i++) ringOf[i0++] = k; });
    const ops = openings(E);
    F.elements.forEach((e, j) => { const on = o.ring == null || ringOf[j] === o.ring; d.circle(cx + e.x_mm, e.y_mm, F.body_radius_mm, { fill: o.fill ? o.fill(ringOf[j]) : on && o.ring != null ? 'color-mix(in srgb, var(--mod) 28%, #fff)' : '#fff', c: on && o.ring != null ? 'mod' : 'ink', w: 1, f: o.f || 'n' }); ops.forEach(q => d.path(q.p.map(p => sh(turn(e, p))), { fill: q.k ? INK[q.k] : '#c9ced6', c: 'ink', w: 0.6, f: q.k ? CID[q.k] : 'tp pw' })); });
    (F.ports || []).forEach(p => d.circle(cx + p.x_mm, p.y_mm, p.d_mm / 2, { fill: '#fff', c: 'ink', w: 1.6 }));
    return { R, ringOf };
  };
  const bad = (F, re) => (F.checks || []).find(c => !c.ok && re.test(c.name));
  const faceView = (d, m, r, o) => {
    const F = r.face; if (!F || !F.elements || !F.elements.length) return 'Element positions are not given for this injector.';
    o = o || {}; const E = elem(m, r), R = F.chamber_bore_d_mm / 2, Ro = Math.max(R, (F.plate_outer_d_mm || 0) / 2), narrow = d.W < 520;
    d.frame(-Ro, -Ro, Ro, Ro, { pad: [28, narrow ? 12 : 100, 44, narrow ? 12 : 100] }); drawFace(d, E, F, { ring: o.ring });
    const s = d.s, rb = F.body_radius_mm, el = F.elements, q = o.ring != null ? F.rings[o.ring] : F.rings[F.rings.length - 1], i0 = F.rings.slice(0, F.rings.indexOf(q)).reduce((a, x) => a + x.n, 0), ring = el.slice(i0, i0 + q.n);
    d.dim([-R, 0], [R, 0], -(Ro * s + 14), 'Chamber bore ' + dia(2 * R, 1), { along: 'x' });
    if (F.plate_outer_d_mm) d.note(-F.plate_outer_d_mm / 2 * 0.707, F.plate_outer_d_mm / 2 * 0.707, -14, -14, 'Plate ' + dia(F.plate_outer_d_mm, 1), { f: 'pld l_pld' });
    say(d, 6, 16, F.elements.length + (F.elements.length === 1 ? ' element' : ' elements') + (F.rings.length > 1 ? ' on ' + F.rings.length + ' rings' : ''), { a: 'start', f: 'n' });
    (narrow ? [] : F.rings).forEach((x, k) => { if (x.radius_mm > 0 && (o.ring == null || k === o.ring)) { const a = (118 + 22 * k) * RAD; d.note(x.radius_mm * Math.cos(a), x.radius_mm * Math.sin(a), d.X(-Ro) - d.X(x.radius_mm * Math.cos(a)) - 6, -8 - 10 * k, 'Ring radius ' + mm(x.radius_mm, 1), { f: 'n' }); } });
    const top = ring.slice().sort((a, b) => b.y_mm - a.y_mm), c = top[0];
    if (ring.length > 1) {      /* pitch between neighbours at the top of the ring */
      const nb = ring.filter(e => e !== c).sort((a, b) => Math.hypot(a.x_mm - c.x_mm, a.y_mm - c.y_mm) - Math.hypot(b.x_mm - c.x_mm, b.y_mm - c.y_mm) || b.y_mm - a.y_mm)[0], [a, b] = [c, nb].sort((p, q_) => p.x_mm - q_.x_mm);
      d.dim([a.x_mm, a.y_mm], [b.x_mm, b.y_mm], (rb * s) + 8, 'pitch ' + mm(Math.hypot(b.x_mm - a.x_mm, b.y_mm - a.y_mm), 1), { f: 'n' });
    }
    const low = ring.slice().sort((a, b) => a.x_mm - b.x_mm || a.y_mm - b.y_mm)[0], la = Math.atan2(low.y_mm, low.x_mm), gap = R - q.radius_mm - rb;
    if (q.radius_mm > 0) { const g0 = (q.radius_mm + rb), chk = bad(F, /chamber bore|chamber wall/); d.path([[g0 * Math.cos(la), g0 * Math.sin(la)], [R * Math.cos(la), R * Math.sin(la)]], { c: chk ? 'bad' : 'ink', w: 2, same: true }); d.note((g0 + R) / 2 * Math.cos(la), (g0 + R) / 2 * Math.sin(la), narrow ? -4 : -44, 30, 'Wall gap ' + mm(gap, 1), { f: 'n' }); }
    const right = el.slice().sort((a, b) => b.x_mm - a.x_mm || b.y_mm - a.y_mm)[0];
    d.note(right.x_mm + rb * 0.7, right.y_mm + rb * 0.7, narrow ? 2 : (Ro - right.x_mm) * s, -26, (narrow ? 'Body ' : 'Element body ') + dia(2 * rb, 1), { f: 'n' });
    (F.ports || []).forEach(p => d.note(p.x_mm, p.y_mm, -40, 30, p.name + ' ' + dia(p.d_mm, 1)));
    d.key([]); const fails = (F.checks || []).filter(x => !x.ok); if (fails.length) say(d, 6, d.H - 6, 'Cannot be built: ' + fails[0].name + (fails.length > 1 ? ' and ' + (fails.length - 1) + ' more' : ''), { a: 'start', c: 'bad' });
    if (!narrow) { say(d, d.W - 6, 16, '● ' + Cap(name(m, 'ox')), { a: 'end', c: OX }); say(d, d.W - 6, 32, '● Fuel', { a: 'end', c: FU }); }
  };
  const face = { id: 'face', title: 'Face', sub: () => 'seen from the chamber', h: 340, draw: withRes((d, m, r) => faceView(d, m, r)) };

  V.add('6.1', [Object.assign({ when: has }, elemView), Object.assign({ when: has }, elem3), Object.assign({ when: els }, face)]);
  /* the ring pages are made from the design: 6.1/ring1, 6.1/ring2 ... */
  V.add('6.1/*', id => { const i = parseInt(id.slice(8), 10) - 1; return [
    { id: 'ring', title: 'Ring ' + (i + 1) + ' on the face', sub: () => 'seen from the chamber', h: 360, when: els, draw: withRes((d, m, r) => (r.face && r.face.rings[i] ? faceView(d, m, r, { ring: i }) : 'This design has no ring ' + (i + 1) + '.')) },
    Object.assign({ when: els }, elemView, { title: 'Element of this ring', wide: false, h: 360 })]; });

  /* ================================================================ 6.4 element count ================================================================ */
  const counts = m => { const n = inj(m).n_elements || 1, lo = Math.max(1, Math.floor(n / 2)); return lo < n ? [lo, n, 2 * n] : [n, 2 * n, 4 * n]; };
  const scan = m => {
    const l = counts(m), t = task(m, 'injv-count', 'injector', { elements: l }, 'Injector at three element counts'), d = t.d || t.prev;
    if (t.err) return 'No sizing at these element counts: ' + t.err; if (!d || !d.scan || !l.every(n => d.scan[n] && d.scan[n].geometry.type === kind(m))) return 'Sizing ' + l.join(', ') + ' elements.';
    return { l, x: l.map(n => d.scan[n]), n: inj(m).n_elements };
  };
  const smallest = (x) => { const g = x.geometry.element, v = []; for (const k of ['ox', 'fuel']) for (const f of ['inlet_hole_d_mm', 'hole_d_mm', 'gap_mm', 'port_d_mm', 'port_height_mm', 'port_width_mm']) if (g[k] && g[k][f] > 0) v.push([g[k][f], f, k]); return v.sort((a, b) => a[0] - b[0])[0]; };
  const PASS = { inlet_hole_d_mm: 'inlet', hole_d_mm: 'hole', gap_mm: 'gap', port_d_mm: 'port', port_height_mm: 'port', port_width_mm: 'slot' };
  const countFaces = { id: 'counts', title: 'Faces at three element counts', sub: () => 'one scale, this design marked', h: 340, wide: true,
    draw(d, m) {
      const s = scan(m); if (typeof s === 'string') return s; const F = s.x.map(x => x.face); if (F.some(f => !f || !f.elements)) return 'Element positions are not given for this injector.';
      const R = F[0].chamber_bore_d_mm / 2, gap = 2.5 * R, narrow = d.W < 600;
      d.frame(-R, -R, 2 * gap + R, R, { pad: [28, 10, narrow ? 54 : 48, 10] });
      s.x.forEach((x, i) => {
        const E = elem(m, x, x.geometry, x.face), cx = i * gap, own = s.l[i] === s.n; drawFace(d, E, F[i], { cx, plate: false });
        if (own) d.circle(cx, 0, R * 1.05, { c: 'mod', w: 2, same: true });
        const px = d.X(cx), fails = !F[i].buildable, sm = smallest(x);
        say(d, px, 16, s.l[i] + (s.l[i] === 1 ? ' element' : ' elements') + (own && !narrow ? ', this design' : ''), { b: 1, f: 'n', c: own ? 'mod' : 'ink' });
        say(d, px, d.Y(-R) + 20, (narrow ? 'body ' : 'element body ') + dia(2 * F[i].body_radius_mm, 1), { f: 'n' });
        say(d, px, d.Y(-R) + 36, fails ? 'cannot be built' : sm ? (narrow ? '' : 'smallest ') + PASS[sm[1]] + ' ' + dia(sm[0]).replace(sm[1] === 'gap_mm' || /port_h|width/.test(sm[1]) ? 'Ø' : '', '') : '', { f: 'n', c: fails ? 'bad' : 'soft' });
      });
    } };
  const countEls = { id: 'countel', title: 'The element at each count', sub: () => 'cut along its axis, one scale', h: 300, wide: true,
    draw(d, m) {
      const s = scan(m); if (typeof s === 'string') return s; const E = s.x.map(x => elem(m, x, x.geometry, x.face));
      const front = e => (e.imp ? Math.max(...e.imp.map(p => p.z_mm)) * 1.25 : e.pintle ? e.pintle.end * 1.3 : e.Rb * 0.5);
      const like = /^like/.test(kind(m)), wmax = Math.max(...E.map(e => front(e) - e.back)), U = Math.max(...E.map(e => e.Rb)) * (like ? 2.1 : 1), step = Math.max(1.1 * m.rAt(m.xmin), 10 * Math.ceil(wmax * 1.15 / 10));      /* the same for a design that is compared, where it can be */
      d.frame(Math.min(...E.map(e => e.back)), -U, 2 * step + front(E[2]), U, { pad: [28, 16, 40, 16] });
      E.forEach((e, i) => {
        const oz = i * step, own = s.l[i] === s.n, x = s.x[i];
        if (e.imp) fans(e).forEach(f => { drawElem(d, f, { oz, ou: f.ou }); jets(d, f, { oz, ou: f.ou, len: front(e) }); }); else drawElem(d, e, { oz, cones: e.swirls.length ? front(e) : 0 });
        const px = d.X(oz + (e.back + front(e)) / 2), g = x.geometry.element, size = k => { const p = g[k]; return p.nozzle_bore_d_mm || p.hole_d_mm || p.gap_mm || p.port_d_mm || p.port_height_mm; }, what = k => { const p = g[k]; return p.nozzle_bore_d_mm ? 'bore' : p.hole_d_mm ? 'hole' : p.gap_mm ? 'gap' : 'port'; };
        say(d, px, 16, s.l[i] + (s.l[i] === 1 ? ' element' : ' elements'), { b: 1, c: own ? 'mod' : 'ink', f: 'n' });
        ['ox', 'fuel'].forEach((k, j) => say(d, px, d.H - 22 + j * 16, (d.W < 600 ? '' : Cap(name(m, k)) + ' ' + what(k) + ' ') + mm(size(k)), { c: INK[k], f: 'n' }));
      });
    } };
  V.add('6.4', [Object.assign({ when: els }, countFaces), Object.assign({ when: els }, countEls)]);

  /* ================================================================ 6.2 spray and jets ================================================================ */
  /* the full angle of each stream that has one, from the result */
  const angleOf = (m, r) => { const E = elem(m, r); if (E.swirls.length) return { E, sheets: E.swirls.filter(w => w.angle != null).map(w => ({ k: w.key, u: w.u, r: w.r, z: w.exit, half: w.angle / 2 })) }; if (E.pintle && E.pintle.half != null) return { E, sheets: [{ k: E.pintle.key, u: 0, r: E.pintle.D / 2, z: E.pintle.skip + E.pintle.span / 2, half: E.pintle.half, unv: true }] }; return { E, sheets: [] }; };
  /* where each sheet of the outer ring meets the wall, mm past the face */
  const wallHits = (F, sheets) => { const Rc = F.chamber_bore_d_mm / 2, outer = Math.max(...F.rings.map(q => q.radius_mm)); return sheets.map(s => ({ s, x: s.z + (Rc - outer - s.u - s.r) / Math.tan(s.half * RAD) })).filter(h => h.s.half < 89); };
  const chamberSpray = { id: 'spray', title: 'Spray in the chamber', h: 360, wide: true, box: m => [m.xmin, 0, m.xmin + 2.2 * m.rAt(m.xmin), m.rAt(m.xmin)],
    sub: m => (IMP.test(kind(m)) ? 'half section, jets and their resultant as straight lines' : 'half section, straight sheets from the exit angle, no gas drag or break-up'),
    draw: withRes((d, m, r) => {
      const F = r.face, { E, sheets } = angleOf(m, r); if (!F) return 'Element positions are not given for this injector.'; if (!sheets.length && !E.imp) return 'No spray angle is held for plain jets. The jets below show their velocity.';
      const Rc = F.chamber_bore_d_mm / 2, narrow = d.W < 600, rings = F.rings.map(q => q.radius_mm), outer = Math.max(...rings), hits = wallHits(F, sheets);
      const far = E.imp ? Math.max(...E.imp.map(p => p.z_mm)) * 3.5 : Math.max(...hits.map(h => h.x), Rc * 0.6) * 1.35, len = Math.min(Math.max(far, Rc * 2.4), m.xt - m.xmin);
      d.frame(-Rc * 0.22, 0, len, Rc * 1.12, { pad: [34, narrow ? 10 : 30, 44, narrow ? 10 : 30] });
      d.path([[-Rc * 0.22, 0], [0, 0], [0, Rc], [-Rc * 0.22, Rc]], { fill: d.hatch(V.COL.shell), c: 'ink' });
      d.path([[0, 0], [len, 0], [len, Rc], [0, Rc]], { fill: GAS, c: 'none' }); d.path([[0, Rc], [len, Rc], [len, Rc * 1.07], [0, Rc * 1.07]], { fill: d.hatch(V.COL.liner, true), c: 'ink', f: 'n' }); d.axis();
      rings.forEach(re => {
        /* the element on its ring, its openings from the largest to the smallest */
        const bar = (a, b, fill, f) => { if (re + b > 0) d.path([[-Rc * 0.14, Math.max(0, re + a)], [0, Math.max(0, re + a)], [0, re + b], [-Rc * 0.14, re + b]], { fill, c: 'ink', w: 0.8, f }); };
        bar(-E.reach, E.reach, '#fff', 'n');
        openings(E).forEach(o => { const u = o.p.map(p => p[0]); bar(Math.min(...u), Math.max(...u), o.k ? INK[o.k] : '#c9ced6', o.k ? CID[o.k] : 'tp'); });
        if (E.pintle) d.path([[0, 0], [E.pintle.end, 0], [E.pintle.end, re + E.pintle.D / 2], [0, re + E.pintle.D / 2]], { fill: d.hatch(V.COL.shell, true), c: 'ink', f: 'e_pd e_sk' });
        for (const s of sheets) for (const sg of [1, -1]) {
          const t = Math.tan(Math.min(s.half, 88.9) * RAD), u0 = re + s.u + sg * s.r, lim = sg > 0 ? Rc - u0 : u0, n = Math.min(lim / t, len - s.z);
          if (re === 0 && sg < 0) continue;
          d.path([[s.z, u0], [s.z + n, u0 + sg * n * t]], { c: INK[s.k], w: 1.8, f: s.k === 'ox' ? 'cone' : 'e_cf' });
          if (n < len - s.z - 1e-6 && sg > 0) d.circle(s.z + n, Rc, Rc * 0.012, { fill: INK[s.k], c: 'ink' });
        }
        if (E.imp) { for (const h of E.holes) { const p = E.imp.find(q => !q.circuit || q.circuit === h.key); if (p && (/^like/.test(E.kind) || Math.abs(h.y) <= h.d / 2)) d.path([[0, re + h.x], [p.z_mm, re + p.x_mm]], { c: INK[h.key], w: 2 }); }
          const z = Math.max(...E.imp.map(p => p.z_mm)), t = Math.tan((E.el.resultant_angle_deg || 0) * RAD); d.path([[z, re], [len, re + (len - z) * t]], { c: 'ink', w: 1.6, dash: '7 4' }); }
      });
      d.dim([len, 0], [len, Rc], narrow ? 14 : -14, narrow ? '' : 'R ' + mm(Rc, 1), { side: 1 });
      if (outer > 0) d.dim([0, 0], [0, outer], -(len * d.s * 0.86), 'Ring R ' + mm(outer, 1), { f: 'n', side: 1, pos: 0.3 });
      hits.sort((a, b) => a.x - b.x);
      hits.forEach((h, i) => { if (h.x < len) d.note(h.x, Rc, 26 + i * 4, 24 + i * 22, Cap(name(m, h.s.k)) + (h.s.unv ? ' spray' : ' sheet') + ' meets the wall at ' + mm(h.x, 1), { f: h.s.k === 'ox' ? 'cone' : 'e_cf n' }); });
      /* neighbours on the outer ring, out of this plane: half the pitch against the spread of the sheet */
      const q = F.rings[F.rings.length - 1]; if (q.n > 1 && sheets.length) { const half = q.radius_mm * Math.sin(Math.PI / q.n); sheets.filter(s => !E.mid ? false : true).concat(E.mid ? [] : sheets).sort((a, b) => b.half - a.half).slice(0, 1).forEach(s => { const x = s.z + Math.max(0, half - s.r) / Math.tan(s.half * RAD); say(d, narrow ? 8 : d.W - 8, d.H - (narrow ? 44 : 8), (narrow ? 'Neighbouring sheets meet at ' : 'Sheets of neighbouring elements meet ') + mm(x, 1) + (narrow ? '' : ' from the face'), { a: narrow ? 'start' : 'end', f: 'n' }); }); }
      sheets.forEach((s, i) => say(d, 8, d.H - 8 - 16 * (sheets.length - 1 - i), Cap(name(m, s.k)) + (s.unv ? ' spray half-angle ' + deg(s.half) + ', unvalidated' : ' sheet ' + deg(2 * s.half) + ' full angle at exit'), { a: 'start', c: INK[s.k], f: s.k === 'ox' ? 'cone' : 'e_cf' }));
      if (E.imp) { const z = Math.max(...E.imp.map(p => p.z_mm)); d.note(z, outer, 30, 34, 'Jets meet at ' + mm(z, 1), { f: 'e_fl' }); }
    }) };
  /* the exit of one element, magnified, with what leaves it */
  const atExit = { id: 'exit', title: 'At the element exit', sub: () => 'magnified', h: 360,
    draw: withRes((d, m, r) => {
      const E = elem(m, r), J = r.jets && r.jets.circuits; if (!J) return 'No jet values for this injector.';
      const zi = E.imp ? Math.max(...E.imp.map(p => p.z_mm)) : 0, U = E.imp ? E.Rb * (/^like/.test(E.kind) ? 2.1 : 1) : E.holes.length && !E.mid ? E.Rb : E.reach * 1.25, front = E.imp ? zi * 1.7 : E.pintle ? E.pintle.end * 1.4 : U * 0.9, zmin = E.imp ? -0.35 * zi : E.pintle ? -0.4 * U : -0.6 * U;
      d.frame(zmin, -U, front, U, { pad: [28, 14, 108, 14], clip: true });
      const F = Object.assign({}, E, { back: zmin }), cl = E.swirls.length ? Math.min(front, ...E.swirls.filter(w => w.angle != null).map(w => (U - Math.abs(w.u) - w.r) / Math.tan(Math.min(w.angle, 170) * RAD / 2))) : 0, draw1 = e => { drawElem(d, e, { zmin, ou: e.ou, cones: cl }); };
      if (E.imp) fans(F).forEach(e => { draw1(Object.assign(e, { holes: e.holes.map(h => Object.assign({}, h, { zb: Math.max(h.zb, zmin) })) })); jets(d, e, { ou: e.ou, len: front }); });
      else { draw1(Object.assign(F, { ou: 0, holes: E.holes.map(h => Object.assign({}, h, { zb: Math.max(h.zb, zmin) })) })); if (E.holes.length) jets(d, F, { len: front }); }
      if (E.pintle && E.pintle.half != null) { const p = E.pintle, z = p.skip + p.span / 2, t = Math.tan(Math.min(p.half, 85) * RAD), n = Math.min(front - z, (U - p.D / 2) / t); for (const sg of [1, -1]) d.path([[z, sg * p.D / 2], [z + n, sg * (p.D / 2 + n * t)]], { c: INK[p.key], dash: '6 3', w: 1.6 }); }
      J.forEach((j, i) => {
        const k = i ? 'fuel' : 'ox', x = i ? d.W / 2 + 6 : 8, y = d.H - 88; let n = 0; const line = (t, f, c) => say(d, x, y + 16 * n++, t, { a: 'start', f, c });
        line(Cap(name(m, k)) + ' ' + fmt(j.velocity, 1) + ' m/s', CID[k], INK[k]);
        if (j.velocity_tangential) { line('axial ' + fmt(j.velocity_axial, 1) + ' m/s', CID[k]); line('swirl ' + fmt(j.velocity_tangential, 1) + ' m/s', k === 'ox' ? 'nio rbo' : 'nif rbf'); }
        if (j.film_mm) line('film ' + mm(j.film_mm), k === 'ox' ? 'nio' : 'nif');
        if (j.drop_mass_median_um) line('drops ' + C.umT(j.drop_mass_median_um, 0) + ', unvalidated', CID[k]);
        if (isNum(j.momentum_rate_N)) line('momentum ' + C.forceT(j.momentum_rate_N, 2), CID[k]);
      });
      if (r.jets.momentum_ratio_ox_fuel != null) say(d, d.W - 8, 16, 'Momentum ratio ' + fmt(r.jets.momentum_ratio_ox_fuel, 2), { a: 'end', f: 'dpo dpf' });
    }) };
  /* the face in the chamber with every sheet, cut open */
  const spray3 = { id: 'spray3', title: 'Sprays at the face', sub: () => '3-D, drag to turn', h: 360, box: chamberSpray.box,
    cad: m => {
      const r = res(m); if (typeof r === 'string') return r; const F = r.face, { E, sheets } = angleOf(m, r); if (!F || (!sheets.length && !E.imp)) return 'No spray angle is held for plain jets.';
      const Rc = F.chamber_bore_d_mm / 2, x0 = m.xmin, q = F.rings[F.rings.length - 1], pitch = q.n > 1 ? q.radius_mm * Math.sin(Math.PI / q.n) : Rc;
      return { look: [58, 20], at: [x0 + 0.3 * Rc, 0, 0], span: 2.9 * Rc, cut: 90, hide: ['inj', 'chan', 'closeout'], solids: () => {
        const T = S().turn, out = [{ id: 'plate', group: 'mach', ...T([[x0 - 2, 0], [x0, 0], [x0, Rc], [x0 - 2, Rc]], { n: 96 }) }];
        F.elements.forEach((e, i) => {
          const at = [x0, e.y_mm, -e.x_mm];
          sheets.forEach((s, j) => { const t = Math.tan(Math.min(s.half, 75) * RAD), n = Math.max(1.5, (pitch - s.r) / t), c = turn(e, [s.u, 0]); out.push({ id: 'c' + i + '-' + j, paint: RGB[s.k], ...T([[s.z, s.r - 0.2], [s.z + n, s.r + n * t - 0.2], [s.z + n, s.r + n * t], [s.z, s.r]], { n: 48, at: [x0, c[1], -c[0]] }) }); });
          openings(E).forEach((o, j) => { if (!o.k) return; const p = o.p.map(v => turn(e, v)); out.push({ id: 'o' + i + '-' + j, paint: RGB[o.k], ...S().push(p.map(v => [v[1], -v[0]]), 0.15 + j * 0.02, { at: [x0, 0, 0] }) }); });
          if (E.imp) E.holes.forEach((h, j) => { const p = E.imp.find(v => !v.circuit || v.circuit === h.key), a = turn(e, [h.x, h.y]), b = turn(e, [p.x_mm, p.y_mm]); out.push({ id: 'j' + i + '-' + j, paint: RGB[h.key], ...S().bar([x0, a[1], -a[0]], [x0 + p.z_mm, b[1], -b[0]], h.d / 2, 0, { n: 12 }) }); });
        });
        return out.map(p => Object.assign(p, { key: geoKey(r) + F.elements.length + Rc + x0 }));
      } };
    },
    draw(d, m) { const r = res(m); if (typeof r === 'string') return r; const F = r.face; if (F) say(d, 8, 16, F.elements.length + (F.elements.length === 1 ? ' element' : ' elements') + ' in a ' + dia(F.chamber_bore_d_mm, 1) + ' chamber', { a: 'start', f: 'n' }); } };
  const sprays = m => els(m) && !/^(shear_coax|showerhead)$/.test(kind(m));
  V.add('6.2', [Object.assign({ when: sprays }, chamberSpray), Object.assign({ when: has }, atExit), Object.assign({ when: sprays }, spray3)]);

  /* ================================================================ 6.6 sheets and recess ================================================================ */
  const biswirl = m => els(m) && kind(m) === 'coax_swirl';
  const tipData = (m, r) => { const E = elem(m, r), o = E.swirls.find(w => w.key === 'fuel'), i = E.swirls.find(w => w.key === 'ox'), c = r.coax && r.coax.sheets; return c && o && i ? { E, o, i, c } : null; };
  const tipView = { id: 'tip', title: 'Where the two sheets leave', sub: () => 'upper half of the element tip, magnified, straight sheets', h: 380, wide: true,
    draw: withRes((d, m, r) => {
      const t = tipData(m, r); if (!t) return 'No sheet result for this injector.'; const { E, o, i, c } = t, tip = E.tip, rp = E.post.ro, lc = c.collision_length_mm, rec = -tip;
      const ha = c.angles_full_deg.inner_exit / 2, hb = c.angles_full_deg.outer_exit / 2, ti = Math.tan(ha * RAD), to = Math.tan(hb * RAD), left = -(Math.max(lc, rec) + 1.4), right = Math.max(1.4, lc * 1.1), top = o.r + right * to * 0.75 + 0.2, low = i.r - (i.film || 0) - 1, narrow = d.W < 600;
      d.frame(left, low, right, top, { pad: [20, narrow ? 10 : 150, 46, narrow ? 10 : 150], clip: true });
      const rect = (a, b, u0, u1, fill, q) => d.path([[a, u0], [b, u0], [b, u1], [a, u1]], Object.assign({ fill, c: 'ink', w: 1.2 }, q));
      rect(left, right, low, top, GAS, { c: 'none' }); rect(left, 0, o.r, top, d.hatch(V.COL.shell), { f: 'tol' });
      rect(left, 0, o.r - (o.film || 0), o.r, TINT.fuel, { f: 'nif rbf' }); rect(left, tip, i.r, rp, d.hatch(V.COL.shell, true), { f: 'tp pw' }); rect(left, tip, i.r - (i.film || 0), i.r, TINT.ox, { f: 'nio rbo' });
      d.path([[tip, i.r], [right, i.r + (right - tip) * ti]], { c: OX, w: 2.4, f: 'cone rec' }); d.path([[0, o.r], [right, o.r + right * to]], { c: FU, w: 2.4, f: 'nif' });
      /* the post set back far enough for the inner sheet to reach the outer nozzle wall at its exit */
      if (Math.abs(rec - lc) > 0.02) { d.path([[-lc, i.r], [-lc, rp], [left, rp]], { c: 'mod', dash: '5 3', f: 'rec l_rec', same: true }); d.path([[-lc, i.r], [0, o.r]], { c: 'mod', dash: '5 3', w: 1.6, f: 'rec l_rec' }); }
      const zc = tip + c.film_contact_mm; d.circle(zc, i.r + c.film_contact_mm * ti, 0.04, { fill: 'var(--ink)', c: 'ink' });
      d.angle(tip, i.r, ha, deg(ha) + ' half', { R: 36, f: 'cone' }); d.angle(0, o.r, hb, deg(hb) + ' half', { R: 40 });
      d.dim([-lc, low], [0, low], -8, 'Recess to reach the wall ' + mm(lc), { along: 'x', f: 'rec l_rec' });
      if (rec > 0) d.dim([tip, low], [0, low], -28, 'Recess ' + mm(rec), { along: 'x', f: 'rec l_rec' }); else say(d, d.X(0), d.Y(low) + 36, E.recess == null ? 'No recess given: post tip drawn flush' : 'Post tip flush with the face', { f: 'rec l_rec', c: 'soft' });
      const L = (z, u, dx, dy, t_, f) => d.note(z, u, dx, dy, t_, { f });
      L(left * 0.75, (o.r + top) / 2, -20, 0, narrow ? 'Body' : 'Element body', 'tol'); L(left * 0.8, o.r - (o.film || 0) / 2, -20, -4, 'Fuel film ' + mm(o.film), 'nif rbf'); L(left * 0.85, (i.r + rp) / 2, -20, 0, 'Post wall ' + mm(rp - i.r), 'tp pw'); L(left * 0.8, i.r - (i.film || 0) / 2, -20, 8, Cap(name(m, 'ox')) + ' film ' + mm(i.film), 'nio rbo');
      if (!narrow) L(left * 0.5, o.r - (o.film || 0) - Math.max(0, o.r - o.film - rp) / 2, -30, 34, 'Gap to the post ' + mm(Math.max(0, o.r - (o.film || 0) - rp), 3), 'tp rbf');
      if (!narrow) L(zc, i.r + c.film_contact_mm * ti, narrow ? 10 : 50, 56, 'Meets the fuel film ' + mm(c.film_contact_mm) + ' past the tip', 'rec cone');
      say(d, 6, 16, isNum(c.recess_number) ? 'Recess number ' + fmt(c.recess_number, 2) + ', sheets meet ' + c.mixing : 'No recess given, so no recess number', { a: 'start', f: 'rec' });
    }) };
  const tip3 = { id: 'tip3', title: 'Both sheets at the tip', sub: () => '3-D, cut open, drag to turn', h: 340, wide: true,
    cad: m => { const r = res(m); if (typeof r === 'string') return r; const t = tipData(m, r); if (!t) return 'No sheet result for this injector.'; const { E, o } = t, n = o.r * 1.1;
      return { engine: false, look: [35, 18], at: [0.1 * o.r, 0, 0], span: o.r * 5.6, wide: o.r * 6, solids: () => elemParts(Object.assign({}, E, { back: E.back }), { cone: n }).map(p => Object.assign(p, { key: geoKey(r) + 'tip' })) }; },
    draw(d, m) { const r = res(m); if (typeof r === 'string') return r; const t = tipData(m, r); if (!t) return; say(d, 8, 16, Cap(name(m, 'ox')) + ' sheet ' + deg(t.c.angles_full_deg.inner_exit) + ' full angle', { a: 'start', c: OX, f: 'cone' }); say(d, 8, 32, 'Fuel sheet ' + deg(t.c.angles_full_deg.outer_exit) + ' full angle', { a: 'start', c: FU, f: 'nif' }); } };
  V.add('6.6', [Object.assign({ when: biswirl }, tipView), Object.assign({ when: biswirl }, tip3)]);

  /* ================================================================ 6.7 face layout ================================================================ */
  const diam = { id: 'diam', title: 'Section across the face', sub: () => 'cut along a diameter through the first element', h: 320, wide: true,
    draw: withRes((d, m, r) => {
      const F = r.face; if (!F || !F.elements || !F.elements.length) return 'Element positions are not given for this injector.';
      const E = elem(m, r), R = F.chamber_bore_d_mm / 2, Ro = Math.max((F.plate_outer_d_mm || 0) / 2, R + Math.max(3, 0.12 * R)), t = F.plate_thickness_mm, back = t != null ? -t : E.back, deep = Math.min(back, E.back), narrow = d.W < 600;
      const cut = F.elements.filter(e => Math.abs(e.y_mm) < 0.1 * F.body_radius_mm || Math.hypot(e.x_mm, e.y_mm) < 0.01), front = Math.max(0.12 * R, 4);
      d.frame(-Ro, deep, Ro, front, { pad: [30, narrow ? 12 : 90, 44, narrow ? 12 : 50] });
      /* the drawing runs across (u) with the chamber above: z is upright */
      const P = (u, z) => [u, z], box = (u0, u1, z0, z1, fill, q) => d.path([P(u0, z0), P(u1, z0), P(u1, z1), P(u0, z1)], Object.assign({ fill, c: 'ink', w: 1.2 }, q));
      box(-Ro, Ro, back, 0, d.hatch(V.COL.shell), { f: 'plt l_plt', dash: t == null ? '6 4' : null, w: 1.4 });
      box(R, R + 0.04 * R + 1, 0, front, d.hatch(V.COL.liner, true), {}); box(-R - 0.04 * R - 1, -R, 0, front, d.hatch(V.COL.liner, true), {});
      (F.seals || []).forEach(s => [-1, 1].forEach(k => box(k * s.mean_d_mm / 2 - s.width_mm / 2, k * s.mean_d_mm / 2 + s.width_mm / 2, -s.depth_mm, 0, '#fff', {})));
      for (const e of cut) {
        const o = e.x_mm, sg = Math.cos((e.angle_deg || 0) * RAD) < 0 ? -1 : 1, U = u => o + sg * u, poly = (pts, fill, q) => d.path(pts.map(p => P(U(p[1]), p[0])), Object.assign({ fill, c: 'ink', w: 0.9 }, q));
        if (E.ann) poly([[E.ann.z0, -E.ann.ro], [0, -E.ann.ro], [0, E.ann.ro], [E.ann.z0, E.ann.ro]], TINT[E.ann.key]);
        for (const w of E.swirls.slice().sort(a => (E.mid && a.key === E.mid ? 1 : -1))) { if (E.mid && w.key === E.mid) poly([[w.z1, -E.post.ro], [E.post.tip, -E.post.ro], [E.post.tip, E.post.ro], [w.z1, E.post.ro]], d.hatch(V.COL.shell, true)); poly([[w.z0, w.u + w.Rc], [w.z1, w.u + w.Rc], [w.z1, w.u + w.r], [w.exit, w.u + w.r], [w.exit, w.u - w.r], [w.z1, w.u - w.r], [w.z1, w.u - w.Rc], [w.z0, w.u - w.Rc]], TINT[w.key], { f: CID[w.key] }); }
        if (E.pintle) { const p = E.pintle; poly([[E.back, -p.D / 2], [p.end, -p.D / 2], [p.end, p.D / 2], [E.back, p.D / 2]], d.hatch(V.COL.shell, true), { f: 'e_pd' }); poly([[E.back, -p.D / 2 + p.w], [p.skip + p.span, -p.D / 2 + p.w], [p.skip + p.span, p.D / 2 - p.w], [E.back, p.D / 2 - p.w]], TINT[p.key]); }
        for (const h of E.holes) { if (Math.abs(h.y) > h.d / 2) continue; const k = Math.tan(h.a) * Math.cos(h.az), half = h.d / 2 * Math.hypot(1, k); poly([[h.zb, h.x + k * h.zb + half], [0, h.x + half], [0, h.x - half], [h.zb, h.x + k * h.zb - half]], TINT[h.key], { f: CID[h.key] }); }
      }
      d.path([P(-R, 0), P(R, 0)], { c: 'ink', w: 0.6, dash: '2 3' });
      d.dim([-R, front], [R, front], 8, 'Chamber bore ' + dia(2 * R, 1), { along: 'x' });
      d.dim([-Ro, deep], [Ro, deep], -20, F.plate_outer_d_mm ? 'Plate ' + dia(F.plate_outer_d_mm, 1) : 'Plate outer diameter not given', { along: 'x', f: 'pld l_pld' });
      if (t != null) d.dim([Ro, -t], [Ro, 0], -10, narrow ? mm(t, 1) : 'Plate ' + mm(t, 1), { f: 'plt l_plt', side: 1 });
      else say(d, 8, d.H - 6, narrow ? 'Plate thickness not given' : 'Plate thickness not given: drawn to the depth of the elements', { a: 'start', c: 'soft', f: 'plt l_plt' });
      const long = E.back; if (t != null && t < -long - 0.5) say(d, 8, d.H - 6, 'The elements reach ' + mm(-E.back, 1) + ' back, more than the plate', { a: 'start', c: 'soft', f: 'plt' });
      const e = cut.slice().sort((a, b) => a.x_mm - b.x_mm)[0];
      if (e && e.x_mm) d.dim([Math.min(0, e.x_mm), 0], [Math.max(0, e.x_mm), 0], front * d.s * 0.4, 'Element at radius ' + mm(Math.abs(e.x_mm), 1), { f: 'n', along: 'x' });
      d.path([P(0, deep), P(0, front)], { c: 'line', dash: '14 3 2 3', same: true });
    }) };
  const face3 = { id: 'face3', title: 'Face, cut open', sub: () => '3-D, drag to turn', h: 340,
    cad: m => {
      const r = res(m); if (typeof r === 'string') return r; const F = r.face; if (!F || !F.elements.length) return 'Element positions are not given for this injector.';
      const E = elem(m, r), R = F.chamber_bore_d_mm / 2, Ro = Math.max((F.plate_outer_d_mm || 0) / 2, R * 1.15), t = F.plate_thickness_mm || Math.max(3, -E.back);
      return { engine: false, look: [56, 18], at: [R * 0.2, 0, 0], span: Ro * 2.15, wide: Ro * 2.15, solids: () => {
        const T = S().turn, out = [{ id: 'plate', group: 'body', ...T([[-t, 0], [0, 0], [0, Ro], [-t, Ro]], { n: 96 }) }, { id: 'wall', group: 'mach', ...T([[0, R], [R * 0.5, R], [R * 0.5, R * 1.08], [0, R * 1.08]], { n: 96, from: 180, to: 360 }) }];
        F.elements.forEach((e, i) => { openings(E).forEach((o, j) => { const p = o.p.map(v => turn(e, v)); out.push({ id: 'o' + i + '-' + j, ...(o.k ? { paint: RGB[o.k] } : { group: 'mach' }), ...S().push(p.map(v => [v[1], -v[0]]), 0.1 + j * 0.12, {}) }); }); });
        (F.ports || []).forEach((p, i) => out.push({ id: 'p' + i, paint: [0.1, 0.1, 0.12], ...S().bar([0, p.y_mm, -p.x_mm], [0.4, p.y_mm, -p.x_mm], p.d_mm / 2, 0, { n: 40 }) }));
        (F.seals || []).forEach((s, i) => out.push({ id: 's' + i, paint: [0.15, 0.15, 0.17], ...T([[0, (s.mean_d_mm - s.width_mm) / 2], [0.25, (s.mean_d_mm - s.width_mm) / 2], [0.25, (s.mean_d_mm + s.width_mm) / 2], [0, (s.mean_d_mm + s.width_mm) / 2]], { n: 96 }) }));
        return out.map(p => Object.assign(p, { key: geoKey(r) + JSON.stringify([F.elements.length, F.rings, Ro, t, F.ports, F.seals]) }));
      } };
    },
    draw(d, m) { const r = res(m); if (typeof r === 'string') return r; const F = r.face; if (!F || !F.elements.length) return; say(d, 8, d.H - 8, F.elements.length + (F.elements.length === 1 ? ' element, ' : ' elements, ') + (F.buildable ? (d.W < 300 ? 'checks pass' : 'layout checks held pass') : 'cannot be built'), { a: 'start', f: 'n', c: F.buildable ? 'ink' : 'bad' }); } };
  V.add('6.7', [Object.assign({ when: els }, face, { title: 'Face layout' }), Object.assign({ when: els }, face3), Object.assign({ when: els }, diam)]);

  /* ================================================================ 6.9 gas at the wall ================================================================ */
  const wg = r => (r.wall_gas && r.wall_gas.wall && r.wall_gas.rings ? r.wall_gas : null);
  const zones = { id: 'zones', title: 'Mixture on the face', sub: () => 'O/F by ring and at the wall', h: 340,
    draw: withRes((d, m, r) => {
      const g = wg(r), F = r.face; if (!g || !F) return 'No wall gas result for this injector.';
      const E = elem(m, r), R = F.chamber_bore_d_mm / 2, ofs = g.rings.map(x => x.of).concat(g.wall.map(w => w.of)), lo = Math.min(...ofs, g.of * 0.8), hi = Math.max(...ofs, g.of * 1.2), same = Math.max(...ofs) - Math.min(...ofs) < 0.005, col = v => 'color-mix(in srgb, ' + (same ? 'var(--mod) 22%' : V.ramp(v, lo, hi) + ' 55%') + ', #fff)', narrow = d.W < 520;
      d.frame(-R, -R, R, R, { pad: [24, narrow ? 10 : 130, 66, 10] });
      const worst = g.wall.find(w => w.at_wall && !w.error) || g.wall[0], outer = F.rings[F.rings.length - 1].radius_mm;
      drawFace(d, E, F, { plate: false, fill: k => col(g.rings[k].of) });
      d.circle(0, 0, (R + outer + F.body_radius_mm) / 2, { c: col(worst.of), w: Math.max(3, (R - outer - F.body_radius_mm) * d.s * 0.8), same: true });
      d.circle(0, 0, R, { c: 'ink', w: 1.8, same: true });
      let y = 18; const line = (t, c, f) => { say(d, narrow ? 8 : d.W - 122, narrow ? d.H - 54 + y - 18 : y, t, { a: 'start', c, f }); y += 16; };
      if (!narrow) { line('Engine O/F ' + fmt(g.of, 2), 'soft'); y += 6; }
      g.rings.forEach((x, k) => { line('Ring ' + (k + 1) + ': O/F ' + fmt(x.of, 2), 'ink', 'n'); if (!narrow) { line(x.n + (x.n === 1 ? ' element, ' : ' elements, ') + fmt(100 * (x.ox_share * r.geometry.circuits.ox.mdot_kg_s + x.fuel_share * r.geometry.circuits.fuel.mdot_kg_s) / (r.geometry.circuits.ox.mdot_kg_s + r.geometry.circuits.fuel.mdot_kg_s), 0) + ' % of flow', 'soft', 'n'); y += 4; } });
      say(d, d.W / 2, d.H - (narrow ? 4 : 22), 'At the wall: O/F ' + fmt(worst.of, 2) + (worst.T_gas_K ? ', gas ' + C.T(worst.T_gas_K, 0) : ''), { b: 1, f: 'emx' });
      if (!narrow) say(d, d.W / 2, d.H - 5, g.mixing_efficiency == null ? 'No mixing efficiency given: each element fully mixed' : worst.name + ', element mixing efficiency ' + fmt(g.mixing_efficiency, 2), { c: 'soft', f: 'emx' });
    }) };
  const wallT = { id: 'wallgas', title: 'Wall with this gas', sub: () => '1-D temperatures', h: 340, x: true, box: m => [m.xmin, 0, m.xmax, m.rmax],
    draw: withRes((d, m, r) => {
      const g = wg(r); if (!g) return 'No wall gas result for this injector.'; const cases = g.wall.filter(w => w.walls && w.walls.length); if (!cases.length) return 'Wall temperatures need the cooling run. It has no result for this design.';
      d.frame(m.xmin, 0, m.xmax, m.rmax, { pad: [58, 24, 58, 24] }); V.layers(d, m, m.xmin, m.xmax); d.axis();
      const worst = cases.find(w => w.at_wall) || cases[0], base = cases[0];
      worst.walls.forEach((s, i) => {
        const x = s.x_mm, y = m.rAt(x), first = i === 0;
        d.circle(x, y, (m.xmax - m.xmin) * 0.008, { fill: 'var(--mod)', c: 'ink', f: 'emx' });
        const px = d.X(x), anchor = first ? 'start' : 'middle';
        /* the hottest station has a label of its own only where it is clear of the other two */
        if (i < 2 || worst.walls.slice(0, 2).every(o => Math.abs(d.X(o.x_mm) - d.X(x)) > 110)) { const end = i === 2 && d.X(x) > d.W - 60, ax = end ? d.W - 8 : first ? 8 : Math.min(d.W - 60, px); d.raw('<path d="M' + px + ' ' + d.Y(y) + 'L' + (first ? 30 : end ? d.W - 24 : ax) + ' ' + 40 + '" stroke="currentColor" stroke-width="1" fill="none"/>'); say(d, ax, 20, Cap(s.place), { a: end ? 'end' : anchor, b: 1 }); say(d, ax, 35, C.T(s.T_wall_K, 0), { a: end ? 'end' : anchor, f: 'emx' }); }
      });
      const hot = worst.walls.find(s => s.place === 'hottest'), lim = m.t1.limit_defs.T_wg_max && m.t1.limit_defs.T_wg_max.max;
      let n = 0; const line = (t, c, f) => say(d, 8, d.H - 40 + 16 * n++, t, { a: 'start', c, f });
      if (hot) line('Hottest station, x = ' + mm(hot.x_mm, 1) + ': ' + C.T(hot.T_wall_K, 0) + (lim ? ', limit ' + C.T(lim, 0) : ''), lim && hot.T_wall_K > lim ? 'bad' : 'ink', 'emx');
      line(worst === base || !worst.at_wall ? 'All the wall gas at the engine mixture ratio' : Cap(worst.name) + ' at the wall, O/F ' + fmt(worst.of, 2), 'soft', 'emx');
      if (worst !== base && hot) line('Fully mixed gas would give ' + C.T(hot.T_wall_mixed_K, 0) + ' there', 'soft', 'emx');
    }) };
  V.add('6.9', [Object.assign({ when: els }, zones), Object.assign({ when: els }, wallT)]);

  /* ================================================================ 6.8 c* efficiency ================================================================ */
  const burn = { id: 'burn', title: 'Drop burn-up in the chamber', h: 360, wide: true, x: true, box: m => [m.xmin, 0, m.xt, m.rmax],
    sub: () => 'predicted by a model that fails its engine tests, not used by the design',
    draw(d, m) {
      const t = task(m, 'injcstar', 'injector_cstar', {}, 'Efficiency comparison'), q = t.d || t.prev;
      if (t.err) return 'No efficiency comparison for this design.'; if (!q) return 'Comparing the efficiency.'; const md = q.model; if (!md) return 'No burn-up prediction: ' + (q.model_missing || 'the model has no result') + '.';
      const x1 = m.xt + 0.15 * (m.xt - m.xmin), rc = m.rAt(m.xmin), narrow = d.W < 600, a = m.xmin, L95 = md.L95 * 1000, Le = md.L_eff * 1000, xb = a + L95, xmax = Math.max(x1, xb + 4);
      d.frame(a, -rc, xmax, m.rmax, { pad: [52, 20, 84, 20] }); V.layers(d, m, a, Math.min(m.xmax, xmax)); d.path(V.wall(m, a, Math.min(m.xmax, xmax)).map(p => [p[0], -p[1]]), { c: 'ink' }); d.axis();
      d.path([[a, -rc], [xb, -rc], [xb, rc], [a, rc]], { fill: 'color-mix(in srgb, var(--mod) 20%, transparent)', c: 'none', f: 'etai' }); d.path([[xb, -rc], [xb, rc]], { c: 'mod', w: 2, f: 'etai' });
      d.dim([a, -rc], [xb, -rc], -14, '95 % vaporised after ' + mm(L95, 0), { along: 'x' }); d.dim([a, -rc], [m.xt, -m.rt], -36, 'Injector to throat ' + mm(m.xt - a, 0), { along: 'x' });
      if (Math.abs(a + Le - m.xt) > 2) { d.path([[a + Le, -m.rAt(a + Le)], [a + Le, m.rAt(a + Le)]], { c: 'ink', dash: '6 4' }); d.note(a + Le, m.rAt(a + Le) * 0.6, -14, -6, 'Length used by the model ' + mm(Le, 0)); }
      say(d, 8, 17, 'Mean drop ' + (narrow ? '' : 'size: ') + NAME(m) + ' ' + C.umT(md.smd_ox * 1e6, 0) + ', fuel ' + C.umT(md.smd_fuel * 1e6, 0), { a: 'start' });
      say(d, 8, 34, 'Vaporised at the throat ' + fmt(md.eta_vap * 100, 1) + ' %', { a: 'start' });
      const high = md.held_test ? 'the model read ' + fmt(md.held_test.over_low_points, 0) + ' points high on engine tests' : '';
      say(d, d.W / 2, d.H - (narrow ? 38 : 22), 'c* efficiency: input ' + fmt(q.eta_input, 3) + ', model ' + fmt(md.eta_cstar, 3) + (high && !narrow ? ', ' + high : ''), { f: 'etai', b: 1 }); if (high && narrow) say(d, d.W / 2, d.H - 22, Cap(high), { c: 'soft' });
      const p = m.t1.perf; say(d, d.W / 2, d.H - 5, (narrow ? 'Design c* ' : 'The design uses the input: c* ') + fmt(p.cstar, 0) + ' of ' + fmt(p.cstar_ideal, 0) + ' m/s ideal', { f: 'etai', c: 'soft' });
    } };
  V.add('6.8', [Object.assign({ when: has }, burn)]);

  /* ================================================ the picture of the engine: the injector head and what leaves its face (js/focus.js) ================================================ */
  const HI = '#ffe27a', LIT = { ox: '#6fb1ff', fuel: '#f0994f' };
  const mark = C.injMark = {
    head: (d, m) => d.path([[m.x0inj, -m.rmax], [m.xmin, -m.rmax], [m.xmin, m.rmax], [m.x0inj, m.rmax]], { close: true, c: HI, w: 2.2 }),
    face: (d, m) => d.path([[m.xmin, -m.rAt(m.xmin)], [m.xmin, m.rAt(m.xmin)]], { c: HI, w: 5 }),
    zone: (d, m, x1, fill) => { const p = V.wall(m, m.xmin, x1); d.path(p.concat(p.slice().reverse().map(q => [q[0], -q[1]])), { fill: fill || 'rgba(255,226,122,.16)', c: HI, w: 1.4 }); },
    /* the points of the injector head */
    at: m => ({ x: (m.x0inj + m.xmin) / 2, r: 0.75 * m.rAt(m.xmin) }), in: (m, k, r) => ({ x: m.xmin + k * (m.xt - m.xmin), r: r * m.rAt(m.xmin) }),
    /* in place of the tags while there is no result */
    wait: (m, say) => [/^(Sizing|Calculating|Comparing)/.test(say) ? { t: 'Injector', v: 'calculating', ...mark.at(m) } : !has(m) ? { t: 'No injector yet', v: 'add one on 6.1', ...mark.at(m) } : { t: 'Injector', v: 'no result', ...mark.at(m) }]
  };
  const rings = r => ((r.face && r.face.rings) || []);
  const ringMarks = (d, m, r, only) => rings(r).forEach((q, i) => { if (only != null && i !== only) return; for (const s of q.radius_mm > 0 ? [1, -1] : [1]) d.path([[m.xmin - 7, s * q.radius_mm], [m.xmin + 7, s * q.radius_mm]], { c: HI, w: 3 }); });
  /* what leaves each ring, drawn to len past the face or to the wall */
  const sprayMarks = (d, m, r, len) => {
    const { E, sheets } = angleOf(m, r);
    rings(r).forEach(q => { for (const side of q.radius_mm > 0 ? [1, -1] : [1]) for (const h of sheets) for (const sg of [1, -1]) {
      const y = side * q.radius_mm + h.u + sg * h.r, t = Math.tan(Math.min(h.half, 85) * RAD), x = m.xmin + h.z, n = Math.max(0, Math.min(len, (m.rAt(x) - sg * y) / t));
      d.path([[x, y], [x + n, y + sg * n * t]], { c: LIT[h.k], w: 1.4 });
    } });
    if (E.imp) { const z = Math.max(...E.imp.map(p => p.z_mm)); rings(r).forEach(q => { for (const s of q.radius_mm > 0 ? [1, -1] : [1]) d.path([[m.xmin, s * q.radius_mm], [m.xmin + Math.min(len, 3 * z), s * q.radius_mm]], { c: HI, w: 2, dash: '5 3' }); }); }
  };
  const page = (ids, tags, draw, field) => C.focus && C.focus.add(ids, {
    draw: (d, m) => { const r = res(m); draw(d, m, typeof r === 'string' ? null : r); },
    tags: m => { const r = res(m); return typeof r === 'string' ? mark.wait(m, r) : tags(m, r).filter(Boolean); } }, field);
  const headDraw = (d, m, r) => { mark.head(d, m); if (r) ringMarks(d, m, r); };
  const count = (m, r) => { const n = m.cfg.orifice_injector ? null : (r.face && r.face.elements && r.face.elements.length) || inj(m).n_elements; return n ? { t: 'Elements', v: String(n), ...mark.at(m), f: 'n' } : { t: 'Holes', v: m.cfg.orifice_injector.n_holes_ox + ' + ' + m.cfg.orifice_injector.n_holes_fuel, ...mark.at(m), f: 'nho nhf' }; };
  const drops = (m, r) => ['ox', 'fuel'].map(k => ({ t: Cap(name(m, k)) + ' Δp', v: C.barT(r.geometry.circuits[k].dp_bar, 1), ...mark.at(m), low: k === 'fuel', f: k === 'ox' ? 'dpo' : 'dpf' }));
  const perElement = (m, r) => ['ox', 'fuel'].map(k => ({ t: Cap(name(m, k)) + ' per element', v: flow(r.geometry.circuits[k].mdot_kg_s / (r.geometry.operating.n_elements || 1)), ...mark.at(m), low: k === 'fuel' }));
  const body = (m, r) => { const E = elem(m, r); return E.kind === 'orifice' ? null : { t: 'Element body', v: dia(2 * E.Rb, 1), ...mark.in(m, 0.06, 0.5), low: true }; };
  page('injector 6.1', (m, r) => [count(m, r)].concat(drops(m, r), body(m, r)), headDraw, 'plain');
  C.focus && C.focus.add('6.1/*', { draw: (d, m) => { mark.head(d, m); const r = res(m), i = parseInt(C.focus.id().slice(8), 10) - 1; if (typeof r !== 'string') ringMarks(d, m, r, i); }, tags: m => {
    const r = res(m), i = parseInt(C.focus.id().slice(8), 10) - 1; if (typeof r === 'string') return mark.wait(m, r); const F = r.face, q = rings(r)[i]; if (!q) return [count(m, r)];
    const g = wg(r) && r.wall_gas.rings[i], at = { x: m.xmin, r: q.radius_mm };
    return [{ t: 'Ring ' + (i + 1), v: q.n + (q.n === 1 ? ' element' : ' elements'), ...at }, { t: 'Ring radius', v: mm(q.radius_mm, 1), ...at, low: true }, { t: 'Wall gap', v: mm(F.chamber_bore_d_mm / 2 - q.radius_mm - F.body_radius_mm, 1), ...mark.in(m, 0.08, 0.9) }, g && { t: 'O/F of the ring', v: fmt(g.of, 2), ...mark.in(m, 0.12, 0.5), low: true }].filter(Boolean); } }, 'plain');
  const smallTag = (m, r) => { const s = smallest(r); return s && { t: 'Smallest ' + PASS[s[1]], v: mm(s[0]), ...mark.in(m, 0.05, 0.5), low: true }; };
  page('6.4', (m, r) => [count(m, r), ...perElement(m, r), body(m, r), smallTag(m, r)], headDraw, 'plain');
  page('6.2', (m, r) => {
    const F = r.face, { sheets, E } = angleOf(m, r), J = (r.jets && r.jets.circuits) || [], hits = F ? wallHits(F, sheets) : [];
    return hits.sort((a, b) => a.x - b.x).map(h => ({ t: Cap(name(m, h.s.k)) + ' meets wall', v: mm(h.x, 1), x: m.xmin + h.x, r: m.rAt(m.xmin + h.x), low: h.s.k === 'fuel', f: h.s.k === 'ox' ? 'cone' : 'e_cf' }))
      .concat(sheets.map(s => ({ t: Cap(name(m, s.k)) + (s.unv ? ' half-angle, unvalidated' : ' cone angle'), v: deg(s.unv ? s.half : 2 * s.half), ...mark.in(m, 0.04, 0.35), low: s.k === 'fuel' })))
      .concat(E.imp ? [{ t: 'Jets meet at', v: mm(Math.max(...E.imp.map(p => p.z_mm)), 1), ...mark.in(m, 0.05, 0.4) }] : [], J.map((j, i) => ({ t: Cap(name(m, i ? 'fuel' : 'ox')) + ' velocity', v: fmt(j.velocity, 1) + ' m/s', ...mark.at(m), low: !!i })));
  }, (d, m, r) => { mark.head(d, m); if (r) sprayMarks(d, m, r, m.xt - m.xmin); }, 'plain');
  page('6.6', (m, r) => { const c = r.coax && r.coax.sheets; if (!c) return [{ t: 'Sheets', v: 'bi-swirl elements only', ...mark.at(m) }];
    return [{ t: 'Recess', v: isNum(c.recess_mm) ? mm(c.recess_mm) : 'not given', ...mark.at(m), f: 'rec l_rec' }, { t: 'Recess to the wall', v: mm(c.collision_length_mm), ...mark.at(m), low: true }, { t: Cap(name(m, 'ox')) + ' cone angle', v: deg(c.angles_full_deg.inner_exit), ...mark.in(m, 0.05, 0.4), f: 'cone' }, { t: 'Fuel cone angle', v: deg(c.angles_full_deg.outer_exit), ...mark.in(m, 0.05, 0.4), low: true }, isNum(c.recess_number) && { t: 'Recess number', v: fmt(c.recess_number, 2), ...mark.in(m, 0.15, 0.2) }];
  }, (d, m, r) => { mark.face(d, m); if (r) sprayMarks(d, m, r, 0.35 * m.rAt(m.xmin)); }, 'plain');
  page('6.7', (m, r) => { const F = r.face; if (!F || !F.elements || !F.elements.length) return [count(m, r), { t: 'Positions', v: 'not given', ...mark.at(m) }];
    const q = F.rings[F.rings.length - 1], fails = F.checks.filter(x => !x.ok).length, gap = F.chamber_bore_d_mm / 2 - q.radius_mm - F.body_radius_mm;
    return [count(m, r), { t: 'Layout checks', v: fails ? fails + ' fail' : 'pass', ...mark.in(m, 0.2, 0.2), bad: fails > 0 }, { t: 'Chamber bore', v: dia(F.chamber_bore_d_mm, 1), ...mark.in(m, 0.1, 1) }, { t: 'Ring radius', v: mm(q.radius_mm, 1), x: m.xmin, r: q.radius_mm, low: true }, { t: 'Wall gap', v: mm(gap, 1), x: m.xmin, r: q.radius_mm + F.body_radius_mm + gap / 2 }, { t: 'Element body', v: dia(2 * F.body_radius_mm, 1), ...mark.at(m), low: true }];
  }, (d, m, r) => { mark.face(d, m); if (r) ringMarks(d, m, r); }, 'plain');
  const wallOf = g => g.wall.find(w => w.at_wall && !w.error) || g.wall[0];
  page('6.9', (m, r) => { const g = wg(r); if (!g) return [{ t: 'Wall gas', v: 'no result', ...mark.at(m) }]; const w = wallOf(g), h = (w.walls || []).find(s => s.place === 'hottest'), lim = m.t1.limit_defs.T_wg_max && m.t1.limit_defs.T_wg_max.max;
    return [{ t: 'O/F at the wall', v: fmt(w.of, 2), ...mark.in(m, 0.12, 1), f: 'emx' }, w.T_gas_K && { t: 'Gas at the wall', v: C.T(w.T_gas_K, 0), ...mark.in(m, 0.45, 1) }, h && { t: 'Hottest wall', v: C.T(h.T_wall_K, 0), x: h.x_mm, r: m.rAt(h.x_mm), bad: !!lim && h.T_wall_K > lim }, { t: 'Engine O/F', v: fmt(g.of, 2), ...mark.in(m, 0.25, 0.15), low: true }];
  }, (d, m) => { for (const s of [1, -1]) d.path(V.wall(m, m.xmin, m.xt).map(p => [p[0], s * (p[1] - 2.5)]), { c: HI, w: 3 }); }, 'plain');
  const cstar = m => { const t = task(m, 'injcstar', 'injector_cstar', {}, 'Efficiency comparison'); return t.err ? { err: true } : t.d || t.prev || null; };
  C.focus && C.focus.add('6.8', {
    draw: (d, m) => { const q = cstar(m), md = q && q.model; if (md) mark.zone(d, m, Math.min(m.xt, m.xmin + md.L95 * 1000)); },
    tags: m => { const q = cstar(m), p = m.t1.perf; if (!q || q.err) return [{ t: 'c* efficiency', v: q ? 'no result' : 'calculating', ...mark.in(m, 0.5, 0.5) }]; const md = q.model, at = mark.in(m, 0.5, 0.4);
      return [{ t: 'c* efficiency, input', v: fmt(q.eta_input, 3), ...at, f: 'etai' }, md && { t: 'Model, fails tests', v: fmt(md.eta_cstar, 3), ...at, low: true }, md && { t: '95 % vaporised after', v: mm(md.L95 * 1000, 0), x: Math.min(m.xt, m.xmin + md.L95 * 1000), r: m.rAt(Math.min(m.xt, m.xmin + md.L95 * 1000)) }, { t: 'Injector to throat', v: mm(m.xt - m.xmin, 0), x: m.xt, r: m.rt, low: true }, { t: 'c* of the design', v: fmt(p.cstar, 0) + ' m/s', ...mark.in(m, 0.2, 0.2) }].filter(Boolean); } }, 'plain');
})(CAE);
