// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Make > Engraving: lettering, logos and patterns on the body, raised or cut (config `engraving`), drawn by view3d.js from /api/engraving. */
(function (C) {
  const MAX = 20, SVG_MAX = 60000;
  const BASE = { on: true, text: null, svg: null, art: null, place: 'chamber', mode: 'raised', size: 0.012, depth: 0.0005, station: 0.5, angle: 90, tilt: 0, copies: 1 };
  /* an own zigzag band, as a starting point for a pattern */
  const CHEVRON = '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 30 L20 0 L40 30 L32 30 L20 12 L8 30 Z M0 54 L20 24 L40 54 L32 54 L20 36 L8 54 Z"/></svg>';
  const NEW = { text: { text: 'BSEP-SIM' }, pattern: { svg: CHEVRON, copies: 24, size: 0.008, place: 'chamber', station: 0.85 } };
  /* our own artwork (cad/artwork.py): [name, what a new mark of it starts with] */
  const ART = { streams: ['Flow lines with rolled-up eddies', { size: 0.03 }], band: ['Band of shock diamonds', { size: 0.0075, copies: 0, place: 'flange' }], bridge: ['Suspension bridge', { size: 0.024 }],
    plate: ['Data plate of this design', { size: 0.024 }], contour: ['Nozzle with shock diamonds', { size: 0.011 }], rosette: ['Injector rosette', { size: 0.014, place: 'lug' }] };
  const PLACES = [['chamber', 'Chamber wall'], ['nozzle', 'Nozzle, above the exit ring'], ['flange', 'Flange edge']]
    .concat([['exit', 'Nozzle end face'], ['lug', 'Mount lug'], ['ring', 'Injector-end ring'], ['exit_ring', 'Nozzle-end ring']].map(p => [p[0], p[1] + ' (full render only)']));
  /* field: [label, scale from the stored value to the box, lowest, highest in box units, step]. `len` fields are in the length unit in use */
  const NUM = { size: ['Height', 1000, 2, 80, 'any', 'len'], depth: ['Depth', 1000, 0.1, 2, 'any', 'len'], station: ['Along, %', 100, 0, 100, 1], angle: ['Angle round, deg', 1, 0, 360, 1], tilt: ['Turn, deg', 1, -180, 180, 1], copies: ['Copies round, 0 for as many as fit', 1, 0, 48, 1] };
  const SHOP = { min_stroke: ['Thinnest stroke that prints', 0.1, 3], max_depth: ['Depth limit', 0.2, 2] };

  const num = v => Number(Math.round(v + 'e6') + 'e-6');
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  /* one edit of the block `engraving`: the new block, or null when it holds no mark. `key` is "add", "art" (add artwork), "3.remove", "3.size" or "min_stroke";
     lengths come in mm, `station` in per cent */
  function edit(block, key, value) {
    const next = Object.assign({ min_stroke: 0.0005, max_depth: 0.001 }, block, { marks: ((block && block.marks) || []).map(m => Object.assign({}, m)) });
    const [a, field] = key.split('.'), m = next.marks[Number(a)];
    if (key === 'add') { if (next.marks.length < MAX) next.marks.push(Object.assign({}, BASE, value)); }
    else if (key === 'art') { if (next.marks.length < MAX && ART[value]) next.marks.push(Object.assign({}, BASE, { art: value }, ART[value][1])); }
    else if (key === 'temperature') next.temperature = value !== '' && Number.isFinite(Number(value)) ? clamp(Number(value), 200, 1500) : null;
    else if (key in SHOP) { if (Number.isFinite(Number(value)) && value !== '') next[key] = clamp(Number(value), SHOP[key][1], SHOP[key][2]) / 1000; }
    else if (!m) return block || null;
    else if (field === 'remove') next.marks.splice(Number(a), 1);
    else if (field === 'on') m.on = Boolean(value);
    else if (field === 'text') { if (String(value).trim()) Object.assign(m, { text: String(value).slice(0, 40), svg: null, art: null }); }
    else if (field === 'art') { if (ART[value]) Object.assign(m, { art: value, text: null, svg: null }); }
    else if (field === 'place' || field === 'mode') m[field] = value;
    else if (field in NUM) {
      const [, scale, lo, hi] = NUM[field];
      if (value !== '' && Number.isFinite(Number(value))) m[field] = field === 'copies' ? Math.round(clamp(Number(value), lo, hi)) : num(clamp(Number(value), lo, hi) / scale);
    }
    return next.marks.length ? next : null;
  }

  function html(block, len, rows, temp) {
    const T = temp || { u: () => 'K', to: v => v };
    const L = len || { u: () => 'mm', to: v => v * 1000 };
    const sel = (key, v, list) => '<select class="v3sel" data-eng="' + key + '">' + list.map(o => '<option value="' + o[0] + '"' + (o[0] === v ? ' selected' : '') + '>' + o[1] + '</option>').join('') + '</select>';
    const box = (label, key, v, min, max, step) => '<label class="v3r"><span>' + label + '</span><input class="v3sel" type="number" data-eng="' + key + '" value="' + v + '" min="' + min + '" max="' + max + '" step="' + step + '"></label>';
    const arts = Object.keys(ART).map(k => [k, ART[k][0]]);
    let out = '';
    ((block && block.marks) || []).forEach((m, i) => {
      const row = (rows || []).find(r => r.index === i);
      out += '<div class="eng-mark"><div class="v3h">' + (m.art ? 'Artwork' : m.text ? 'Text' : 'Logo or pattern') + ' ' + (i + 1) + '</div>'
        + '<label class="v3l"><input type="checkbox" data-eng="' + i + '.on"' + (m.on !== false ? ' checked' : '') + '> On</label>'
        + (m.art ? '<label class="v3r"><span>Artwork</span>' + sel(i + '.art', m.art, arts) + '</label>' : '')
        + (m.text !== null && m.text !== undefined ? '<label class="v3r"><span>Text</span><input class="txt" data-eng="' + i + '.text" value="' + esc(m.text) + '" maxlength="40"></label>' : '')
        + '<label class="v3r"><span>Where</span>' + sel(i + '.place', m.place, PLACES) + '</label>'
        + '<label class="v3r"><span>Raised or cut</span>' + sel(i + '.mode', m.mode, [['raised', 'Raised'], ['cut', 'Cut in']]) + '</label>';
      for (const k in NUM) {
        const [label, scale, lo, hi, step, isLen] = NUM[k];
        out += isLen ? box(label + ', ' + L.u(), i + '.' + k, num(L.to(m[k])), num(L.to(lo / 1000)), num(L.to(hi / 1000)), step) : box(label, i + '.' + k, num(m[k] * scale), lo, hi, step);
      }
      out += '<button class="bt sm" data-engdo="' + i + '.remove">Remove</button>'
        + (row && m.copies === 0 && row.copies ? '<div class="note">' + row.copies + ' copies fit.</div>' : '')
        + (row && row.error ? '<div class="note">Not drawn: ' + esc(row.error) + '</div>' : '')
        + (row ? row.warnings.map(w => '<div class="note eng-warn">Warning: ' + esc(w) + '</div>').join('') : '') + '</div>';
    });
    const full = block && block.marks.length >= MAX;
    out += '<div class="act"><button class="bt sm" data-engdo="text"' + (full ? ' disabled' : '') + '>Add text</button><label class="bt sm">Load an SVG logo or pattern<input type="file" data-engfile accept=".svg,image/svg+xml" hidden' + (full ? ' disabled' : '') + '></label><button class="bt sm" data-engdo="pattern"' + (full ? ' disabled' : '') + '>Add a chevron pattern</button></div>'
      + '<div class="act"><select class="v3sel" data-engart aria-label="Artwork to add">' + arts.map(o => '<option value="' + o[0] + '">' + o[1] + '</option>').join('') + '</select><button class="bt sm" data-engdo="art"' + (full ? ' disabled' : '') + '>Add artwork</button></div>';
    if (block && block.marks.some(m => m.mode === 'cut')) out += box('Wall temperature for the cut check, ' + T.u(), 'temperature', block.temperature ? num(T.to(block.temperature)) : '', '', '', 'any');
    if (block) for (const k in SHOP) out += box(SHOP[k][0] + ', ' + L.u(), k, num(L.to(block[k])), num(L.to(SHOP[k][1] / 1000)), num(L.to(SHOP[k][2] / 1000)), 'any');
    return out;
  }

  if (typeof module !== 'undefined') { module.exports = { edit, html }; return; }

  const { q, H, A } = C, got = {};
  const spec = () => engine.cfg.engraving || null;
  const floats = s => new Float32Array(Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer);
  let now = '', message = '', shown = null, checks = [];
  /* the meshes of the design as it stands, or null while they load (then `done` runs) and when they cannot be made */
  const meshes = done => {
    if (!spec()) return null;
    now = JSON.stringify(engine.cfg);
    const e = got[now]; if (e) { if (!e.d && !e.err && done) e.wait.add(done); return e.d; }
    const keys = Object.keys(got); if (keys.length > 5) keys.forEach(k => delete got[k]);
    const n = got[now] = { d: null, err: null, wait: new Set(done ? [done] : []) };
    fetch('/api/engraving', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"config":' + now + '}' }).then(r => r.json()).then(d => {
      if (d.error) n.err = d.error; else n.d = d.marks.map(m => m.positions ? Object.assign(m, { positions: floats(m.positions), normals: floats(m.normals) }) : m), n.checks = d.checks;
    }, err => { n.err = String(err); }).then(() => { render(); n.wait.forEach(f => f()); });
    render();
    return null;
  };
  const render = () => { const b = q('#engBox'); if (b) C.keepFocus(b, fill); }, fill = () => {
    const el = q('#engBox'); if (!el) return;
    const e = spec() ? got[now] : null;
    if (e && e.d) shown = e.d, checks = e.checks || [];      // the last warnings stay up while the next drawing loads, so the page does not jump
    el.innerHTML = html(spec(), KIND.Lmm, spec() ? (e && e.d) || shown : null, KIND.T)
      + (spec() ? C.checkTable(checks) : '')
      + (e && !e.d && !e.err ? '<div class="note">Drawing.</div>' : '')
      + (e && e.err ? '<div class="note">Not shown: ' + H(e.err) + '</div>' : '')
      + (message ? '<div class="note">' + H(message) + '</div>' : '')
      + '<div class="note">Preview in the Plain 3-D view, where a cut shows as dark lettering on the surface. The CAD parts (Engine assembly, Flange or a jacket) raise or cut it for real, except at places marked full render only. No result changes. The print limits are workshop settings with no standard behind them. The strength check covers cut marks under coolant pressure, UNVALIDATED.</div>';
    C.checkInputs(el);
  };
  const show = () => { if (A.view !== '3d') C.setView('3d'); else C.drawView(); const v = C.view3d && C.view3d.stageView(); if (v && v.st.axial) v.setCheck('axial', false); };
  /* turns the camera to a mark: in the view, angle 0 is +y and 90 is +z */
  const face = m => {
    const v = C.view3d && C.view3d.stageView(); if (!v || !m) return;
    const a = m.angle * Math.PI / 180, off = 0.3, y = Math.cos(off) * Math.cos(a), z = Math.cos(off) * Math.sin(a);
    v.cam.pitch = clamp(Math.asin(y), -1.2, 1.2); v.cam.yaw = Math.atan2(Math.sin(off), z); v.fit();
  };
  const apply = (key, value) => {
    const added = key === 'add' || key === 'art';
    const next = edit(spec(), key, value);
    if (JSON.stringify(next) !== JSON.stringify(spec())) { engine.edit('engraving', next); C.afterEdit(); if (next) show(); else C.drawView();
      if (next && (added || /\.angle$/.test(key))) face(next.marks[added ? next.marks.length - 1 : Number(key.split('.')[0])]); }
    render();
  };
  document.addEventListener('change', e => {
    const el = e.target, d = el.dataset || {};
    if (d.engfile !== undefined) {
      const f = el.files[0]; if (!f) return; el.value = ''; message = '';
      if (f.size > SVG_MAX) { message = 'The SVG is over 60 kB. Simplify it first.'; render(); return; }
      const rd = new FileReader();
      rd.onload = () => apply('add', { svg: String(rd.result), size: 0.02 });
      rd.onerror = () => { message = 'The file could not be read.'; render(); };
      rd.readAsText(f); return;
    }
    const k = d.eng; if (!k) return;
    let v = el.type === 'checkbox' ? el.checked : el.value;
    if (k === 'temperature' && v !== '') v = KIND.T.from(Number(v));
    if ((/\.(size|depth)$/.test(k) || k in SHOP) && v !== '') v = KIND.Lmm.from(Number(v)) * 1000;      // shown in the unit in use, edited in mm
    apply(k, v);
  });
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-engdo]'); if (!b) return; const k = b.dataset.engdo;
    message = ''; if (NEW[k]) apply('add', NEW[k]); else apply(k, k === 'art' ? b.previousElementSibling.value : undefined);
  });
  const count = () => ((spec() && spec().marks) || []).filter(m => m.on !== false).length;
  C.branch('9.15', { act: { label: 'Show in 3-D', run: () => { show(); face(spec().marks.find(m => m.on !== false)); }, off: () => (count() ? '' : 'Add text or a logo first') }, key: () => count() + ' on', st: () => ['idle', ''] });
  C.ENGRAVE = { meshes, render: () => { if (spec()) meshes(() => C.view3d && C.view3d.stageView() && C.view3d.stageView().invalidate()); render(); }, html: () => C.card('sec-engrave', 'make-engraving', 'Engraving', 'text, logos and patterns on the body', '<div id="engBox"></div>') };
})(typeof window === 'undefined' ? null : CAE);
