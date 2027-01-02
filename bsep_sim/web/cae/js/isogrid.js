// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Make > Isogrid: a rib pattern on the outer shell (config block `isogrid`). The mesh and the checks come from /api/body (js/body.js). */
(function () {
  const fmt = v => Number(Math.round(v + 'e6') + 'e-6');
  const DEFAULTS = { mode: 'functional', pattern: 'iso', cells: 24, aspect: 1, angle: 45, twist: 0, rib_w: 0.0015, rib_h: 0.003, skin: 0, fillet: 0.0008, node_d: 0, self_support: true,
    start: 0.05, end: 0.95, throat_gap: 0, fade: 0.008, axial_load: null, moment: 0, pressure: 0, temperature: 400, safety: 1.5, stiffness: 2 };
  const PATTERNS = [['iso', 'Triangles (isogrid)'], ['ortho', 'Rectangles (orthogrid)'], ['diamond', 'Diamonds'], ['hex', 'Hexagons']];
  /* [key, label, smallest, largest, unit]: 'mm' is stored in metres, '%' as a fraction, 'MPa' in Pa, 'kN' in N */
  const SHAPE = [['cells', 'Cells around', 6, 80, ''], ['aspect', 'Cell length over width', 0.4, 3, ''], ['angle', 'Rib angle from the axis', 20, 70, 'deg'], ['twist', 'Spiral', -45, 45, 'deg']];
  const SIZES = [['rib_w', 'Rib thickness', 0.8, 8, 'mm'], ['rib_h', 'Rib height', 0.5, 12, 'mm'], ['skin', 'Skin added over the closeout', 0, 5, 'mm'], ['fillet', 'Blend at the foot of a rib', 0, 4, 'mm'], ['node_d', 'Boss at crossings, diameter (0 is none)', 0, 12, 'mm']];
  const REGION = [['start', 'Starts at, from the injector face', 0, 100, '%'], ['end', 'Ends at', 0, 100, '%'], ['throat_gap', 'Plain each side of the throat', 0, 40, '%'], ['fade', 'Fade length at ends, throat and mount lugs', 0, 50, 'mm']];
  const LOADS = [['axial_load', 'Compression along the engine (blank: thrust)', 0.001, 10000, 'kN'], ['moment', 'Bending moment, N m', 0, 1000000, ''], ['pressure', 'Pressure held by the shell alone', 0, 30, 'MPa'],
    ['temperature', 'Shell temperature', 250, 1200, 'K'], ['safety', 'Factor on loads', 1, 4, ''], ['stiffness', 'Least mass keeps stiffness, times plain', 1, 50, '']];
  const FIELDS = [...SHAPE, ...SIZES, ...REGION, ...LOADS];
  const SCALE = { mm: 0.001, '%': 0.01, MPa: 1e6, kN: 1000 };
  const imp = unit => (typeof IMPERIAL !== 'undefined' && typeof U !== 'undefined' ? IMPERIAL.conv(unit, U) : null);      /* MPa shown in ksi */

  function isoHtml(iso, len) {
    const L = len || { u: () => 'mm', to: v => v * 1000 }, mode = iso ? iso.mode : '';
    const pick = [['', 'Off'], ['look', 'Look only'], ['functional', 'Functional']].map(([id, name]) => '<button class="bt sm" role="radio" data-iso-mode="' + id + '" aria-checked="' + (id === mode) + '">' + name + '</button>').join(' ');
    let t = '<div role="radiogroup" aria-label="Rib pattern" class="isomode">' + pick + '</div>';
    if (!iso) return t + '<div class="note">Ribs on the outer shell. Nothing is cut from the channel closeout.</div>';
    t += '<div class="note">' + (mode === 'look' ? 'Look only. Strength is NOT CHECKED.' : 'Ribs checked for buckling and stress. UNVALIDATED: no test to compare with.') + '</div>';
    const row = (label, inner) => '<label class="v3r"><span>' + label + '</span>' + inner + '</label>';
    const field = ([key, label, lo, hi, unit]) => {
      const v = iso[key], c = imp(unit), show = x => (unit === 'mm' ? fmt(L.to(x / 1000)) : c ? fmt(c.f(x)) : x);
      const value = v === null || v === undefined ? '' : unit === 'mm' ? fmt(L.to(v)) : unit in SCALE ? fmt(c ? c.f(v / SCALE[unit]) : v / SCALE[unit]) : fmt(v);
      const u = unit === 'mm' ? ', ' + L.u() : unit ? ', ' + (c ? c.u : unit) : '';
      return row(label + u, '<input class="v3sel" type="number" data-iso="' + key + '" value="' + value + '" min="' + show(lo) + '" max="' + show(hi) + '" step="any">');
    };
    const used = { aspect: 'ortho', angle: 'diamond' };
    t += row('Pattern', '<select class="v3sel" data-iso="pattern">' + PATTERNS.map(([id, name]) => '<option value="' + id + '"' + (id === iso.pattern ? ' selected' : '') + '>' + name + '</option>').join('') + '</select>');
    t += SHAPE.filter(f => !used[f[0]] || used[f[0]] === iso.pattern).map(field).join('') + SIZES.map(field).join('');
    t += row('45 degree underside for printing', '<input type="checkbox" data-iso="self_support"' + (iso.self_support ? ' checked' : '') + '>');
    t += '<div class="iso-h">Where</div>' + REGION.map(field).join('');
    if (mode === 'functional') t += '<div class="iso-h">Loads</div>' + LOADS.map(field).join('');
    return t;
  }

  /* one edit: the mode (value '' is off) or one field. Lengths arrive in mm, positions in percent, loads in kN and MPa. */
  function isoEdit(iso, key, value) {
    if (key === 'mode') return value === 'look' || value === 'functional' ? Object.assign({}, DEFAULTS, iso, { mode: value }) : null;
    if (!iso) return iso;
    if (key === 'pattern') return PATTERNS.some(p => p[0] === value) ? Object.assign({}, iso, { pattern: value }) : iso;
    if (key === 'self_support') return Object.assign({}, iso, { self_support: !!value });
    const f = FIELDS.find(x => x[0] === key); if (!f) return iso;
    if (value === '' || !Number.isFinite(Number(value))) return key === 'axial_load' && value === '' ? Object.assign({}, iso, { axial_load: null }) : iso;
    const [, , lo, hi, unit] = f;
    let v = Math.max(lo, Math.min(hi, Number(value)));
    if (key === 'cells') v = Math.round(v);
    return Object.assign({}, iso, { [key]: unit in SCALE ? fmt(v * SCALE[unit]) : v });
  }

  if (typeof module !== 'undefined') { module.exports = { isoHtml, isoEdit, DEFAULTS }; return; }

  const C = window.CAE, { q, H } = C, spec = () => engine.cfg.isogrid || null;
  let search = null;      // { for: config text, busy, d, err }
  const table = (head, rows) => '<table class="dt">' + (head ? '<thead><tr>' + head.map(h => '<th>' + h + '</th>').join('') + '</tr></thead>' : '') + '<tbody>' + rows.map(r => '<tr>' + r.map((c, i) => '<td' + (i ? ' class="n"' : '') + '>' + H(String(c)) + '</td>').join('') + '</tr>').join('') + '</tbody></table>';
  const render = () => {
    const box = q('#isoBox'); if (!box) return;
    const s = spec(), e = s ? C.BODY.state() : null, d = e && e.d && e.d.iso;
    let t = isoHtml(s, KIND.Lmm);
    if (s && e && !e.d && !e.err) t += '<div class="note" role="status">Drawing. The first time takes a few seconds.</div>';
    if (s && e && e.err) t += '<div class="note">Not shown: ' + H(e.err) + '</div>';
    if (s && d) t += table(null, d.rows) + (d.checks.length ? table(['Check', 'Result', ''], d.checks) : '') + d.faults.map(x => '<div class="note">Will not print: ' + H(x) + '</div>').join('');
    if (s && e && e.d) t += e.d.notes.map(x => '<div class="note">' + H(x) + '</div>').join('');
    if (s && s.mode === 'functional') {
      const mine = search && search.for === JSON.stringify(engine.cfg) ? search : null;
      t += '<div class="act"><button class="bt sm" data-iso-find' + (mine && mine.busy ? ' disabled' : '') + '>' + (mine && mine.busy ? 'Searching' : 'Find the least mass') + '</button></div>';
      if (mine && mine.err) t += '<div class="note">' + H(mine.err) + '</div>';
      if (mine && mine.d) t += table(['', 'Cells', ...['Rib t', 'Rib h', 'Skin'].map(x => x + ', ' + 'mm'), 'Added g, smeared', 'Stiffness', 'Checks'], [['By hand', ...mine.d.now], ['Least mass', ...mine.d.found]])
        + '<div class="act"><button class="bt sm" data-iso-use>Use the least-mass sizes</button></div>';
    }
    if (s) t += '<div class="note">Preview in the Plain 3-D view, and in its Metal look. The ribs are added to the Engine assembly and jacket parts built under CAD parts. The Full render look and the Blender pictures show them on the finished body, a look model, where thin ribs come out softer. The liner and channels are not counted as carrying any load. No result changes.</div>';
    C.keepFocus(box, () => { box.innerHTML = t; });
  };
  const apply = next => {
    if (JSON.stringify(next) === JSON.stringify(spec())) return render();
    engine.edit('isogrid', next); C.afterEdit(); if (next) C.BODY.show(); else C.drawView(); render();
  };
  document.addEventListener('click', e => {
    const hit = a => e.target.closest && e.target.closest(a);
    const m = hit('[data-iso-mode]'); if (m) return apply(isoEdit(spec(), 'mode', m.dataset.isoMode));
    if (hit('[data-iso-use]') && search && search.d) return apply(Object.assign({}, spec(), search.d.best));
    if (hit('[data-iso-find]')) {
      const mine = search = { for: JSON.stringify(engine.cfg), busy: true };
      fetch('/api/isogrid/optimise', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"config":' + mine.for + '}' }).then(r => r.json())
        .then(d => { if (d.error) mine.err = d.error; else mine.d = d; }, err => { mine.err = String(err); }).then(() => { mine.busy = false; render(); });
      render();
    }
  });
  document.addEventListener('change', e => {
    const k = e.target.dataset && e.target.dataset.iso; if (!k) return;
    let v = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    const f = [...SIZES, ...REGION].find(x => x[0] === k);
    if (f && f[4] === 'mm' && v !== '') v = KIND.Lmm.from(Number(v)) * 1000;      // shown in the unit in use, edited in mm
    const l = LOADS.find(x => x[0] === k), c = l && imp(l[4]); if (c && v !== '') v = c.inv(Number(v));
    apply(isoEdit(spec(), k, v));
  });
  C.branch('9.14', { act: { label: 'Show in 3-D', run: () => { C.BODY.show(); const v = C.view3d.stageView(); if (v) v.fit(); }, off: () => (spec() ? '' : 'Switch the pattern on first') }, key: () => (spec() ? (spec().mode === 'look' ? 'look only' : 'functional') : 'off'), st: () => ['idle', ''] });
  C.ISO = { render, html: () => C.card('sec-iso', 'make-isogrid', 'Isogrid', 'ribs on the outer shell', '<div id="isoBox"></div>') };
})();
