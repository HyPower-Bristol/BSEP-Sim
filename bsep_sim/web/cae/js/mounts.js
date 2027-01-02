// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* Make > Mounting: how the engine is held (config block `mount`). The meshes and the load rows come from /api/body (js/body.js). */
(function () {
  const fmt = v => Number(Math.round(v + 'e6') + 'e-6');
  /* engine side on: injector at the top, nozzle at the bottom */
  const ENGINE = '<path d="M22 16H42V30L35 38L44 56H20L29 38L22 30Z" fill="currentColor" opacity=".28"/><path d="M18 14H46V17H18Z" fill="currentColor" opacity=".55"/>';
  const eye = (x, y) => '<circle cx="' + x + '" cy="' + y + '" r="3.2" fill="none" stroke="currentColor" stroke-width="2"/>';
  const line = d => '<path d="' + d + '" fill="none" stroke="currentColor" stroke-width="2"/>';
  const TYPES = [
    ['', 'None', '', 'No mount is drawn or built.'],
    ['lugs', 'Side lugs', eye(14, 27) + eye(50, 27) + line('M22 22L14 24M22 34L16 30M42 22L50 24M42 34L48 30'), 'Lugs on the chamber wall that bolt to brackets on the frame. Printed with the engine. The engine does not move.'],
    ['struts', 'Struts', line('M22 30L10 4M42 30L54 4M4 4H60'), 'Struts run from pads on the chamber to a ring on the frame. The pads are printed with the engine. The struts belong to the vehicle and are drawn for reference.'],
    ['plate', 'Thrust plate', line('M10 10H54M14 6V14M50 6V14'), 'A flat plate on the back of the flange that bolts to a bulkhead. A separate machined part. The engine does not move.'],
    ['gimbal', 'Gimbal', eye(32, 5) + line('M22 14L30 7M42 14L34 7M42 32L52 30L52 4'), 'A pivot above the injector and two actuators at right angles steer the engine (thrust vector control). The pivot head is a separate part. The oxidiser feed has to pass round it.'],
    ['trunnion', 'Trunnions', eye(17, 25) + eye(47, 25) + line('M22 25H20M42 25H44M42 19L54 16V4'), 'Two pins on opposite sides of the chamber and one actuator steer the engine about one axis. A second axis needs an outer ring on the vehicle, which is not drawn.']];
  const DEFAULTS = { type: 'lugs', station: 0.45, actuator_station: 0.25, angle: 45, count: 2, bore: 0.008, lug_t: 0.006, reach: 0.018, fillet: 0.005, plate_t: 0.008, plate_radius: null,
    rise: 0.05, frame_radius: 0.09, pivot_d: 0.01, rod_d: 0.012, anchor_radius: null, swing: 5,
    load_factor: 1, load_share: 1, pin_clamp: 0, vibration_asd: null, natural_frequency: null, vibration_q: 10, engine_mass: null, bolt_proof: null, bolt_uts: null, vehicle_t: null, vehicle_yield: null, vehicle_uts: null, temperature: null, actuator_force: null, part_yield: null, part_uts: null, part_E: null };
  const COUNT = { lugs: [2, 1, 4, 'Lugs'], struts: [4, 3, 8, 'Struts'], plate: [6, 3, 12, 'Frame bolts'] };
  /* [key, label, smallest, largest, unit]: unit 'mm' is stored in metres, '%' as a fraction, 'MPa' and 'GPa' in Pa */
  const FIELDS = {
    station: ['Position along the engine', 5, 90, '%'], actuator_station: ['Actuator lug position', 5, 90, '%'], angle: ['Angle about the axis', 0, 360, 'deg'],
    bore: ['Hole diameter', 3, 30, 'mm'], lug_t: ['Lug thickness', 3, 20, 'mm'], reach: ['Lug reach from the wall', 8, 60, 'mm'], fillet: ['Blend radius', 0, 10, 'mm'],
    plate_t: ['Plate thickness', 4, 25, 'mm'], plate_radius: ['Plate radius (blank: from the flange)', 20, 300, 'mm'], swing: ['Swing each way', 0, 15, 'deg'],
    rise: ['Height above the flange', 20, 300, 'mm'], frame_radius: ['Frame ring radius', 20, 500, 'mm'], pivot_d: ['Pivot pin diameter', 4, 30, 'mm'], rod_d: ['Strut or actuator diameter', 4, 50, 'mm'],
    anchor_radius: ['Actuator vehicle end radius (blank: clear of the flange)', 20, 500, 'mm'],
    load_factor: ['Load factor on thrust', 1, 20, 'x'], load_share: ['Busiest lug, strut or screw, over an equal share', 1, 3, 'x'], pin_clamp: ['Pin bolt clamp on the lug faces', 0, 100000, 'F'],
    vibration_asd: ['Random vibration level (blank: in the load factor)', 0.0001, 10, 'g\u00b2/Hz'], natural_frequency: ['Lowest natural frequency', 1, 5000, 'Hz'], vibration_q: ['Amplification at it', 1, 100, 'x'], engine_mass: ['Engine mass on the mount', 0.1, 10000, 'kg'],
    bolt_proof: ['Frame bolts: proof strength (class 8.8: 580)', 10, 2000, 'MPa'], bolt_uts: ['Frame bolts: tensile strength (class 8.8: 800)', 10, 2000, 'MPa'],
    vehicle_t: ['Vehicle bracket or bulkhead: thickness', 1, 100, 'mm'], vehicle_yield: ['Vehicle part: yield strength', 10, 3000, 'MPa'], vehicle_uts: ['Vehicle part: ultimate strength', 10, 3000, 'MPa'],
    temperature: ['Temperature of the printed lugs', 200, 1500, 'T'], actuator_force: ['Actuator stall force', 1, 100000, 'F'],
    part_yield: ['Separate parts and pins: yield strength', 10, 3000, 'MPa'], part_uts: ['Separate parts and pins: ultimate strength', 10, 3000, 'MPa'], part_E: ['Separate parts: Young\u2019s modulus', 1, 450, 'GPa'] };
  const PA = { MPa: 1e6, GPa: 1e9 };
  const imp = unit => (typeof IMPERIAL !== 'undefined' && typeof U !== 'undefined' ? IMPERIAL.conv(unit, U) : null);      /* MPa in ksi, kg in lb */
  /* what the strength checks need, after the shape of each kind */
  const LOADS = 'load_factor load_share vibration_asd natural_frequency vibration_q engine_mass ', VEH = ' vehicle_t vehicle_yield vehicle_uts';
  const NEEDS = { lugs: LOADS + 'pin_clamp temperature part_yield part_uts' + VEH, struts: LOADS + 'pin_clamp temperature part_yield part_uts part_E' + VEH, plate: LOADS + 'part_yield part_uts bolt_proof bolt_uts' + VEH,
    gimbal: LOADS + 'pin_clamp temperature actuator_force part_yield part_uts part_E' + VEH, trunnion: LOADS + 'pin_clamp temperature actuator_force part_yield part_uts part_E' + VEH };
  const SHOWN = { lugs: 'station angle bore lug_t reach fillet', struts: 'station angle bore lug_t reach fillet rise frame_radius rod_d', plate: 'angle bore plate_t plate_radius',
    gimbal: 'swing station angle rise pivot_d plate_t bore lug_t reach fillet rod_d anchor_radius', trunnion: 'swing station actuator_station angle pivot_d rise bore lug_t reach fillet rod_d anchor_radius' };
  const LABEL = { trunnion: { station: 'Pivot position along the engine', rise: 'Actuator vehicle end above the flange' }, gimbal: { station: 'Actuator lug position', rise: 'Pivot height above the flange' },
    struts: { rise: 'Frame ring height above the flange' }, plate: { bore: 'Frame bolt hole diameter', angle: 'Angle of the first frame bolt' } };

  /* the fields stand in these groups. A key that no group names is part of the shape */
  const GROUPS = [['Shape and place'], ['Loads', /^(load_|vibration|natural|engine_mass|pin_clamp|actuator_force)/], ['Strength of the mount', /^(temperature|part_|bolt_)/], ['Vehicle side', /^vehicle_/]];

  function mountHtml(mount, len, kinds) {
    const L = len || { u: () => 'mm', to: v => v * 1000 };
    const K = kinds || { T: { u: () => 'K', to: v => v }, F: { u: () => 'N', to: v => v } }, type = mount ? mount.type : '';
    let t = '<div class="mnts" role="radiogroup" aria-label="Kind of mount">' + TYPES.map(([id, name, art]) => '<button class="mnt" role="radio" data-mount-type="' + id + '" aria-checked="' + (id === type) + '"><svg viewBox="0 0 64 60" aria-hidden="true">' + ENGINE + art + '</svg><span>' + name + '</span></button>').join('') + '</div>';
    t += '<div class="note">' + TYPES.find(x => x[0] === type)[3] + '</div>';
    if (!mount) return t;
    const input = (key, value, lo, hi) => '<input class="v3sel" type="number" data-mount="' + key + '" value="' + value + '" min="' + lo + '" max="' + hi + '" step="any">';
    const row = (label, inner, u) => '<label class="v3r"><span>' + label + '</span>' + inner + '<i>' + (u || '') + '</i></label>';
    const at = GROUPS.map(() => '');
    if (COUNT[type]) at[0] += row(COUNT[type][3], input('count', fmt(mount.count), COUNT[type][1], COUNT[type][2]));
    for (const key of (SHOWN[type] + ' ' + NEEDS[type]).split(' ')) {
      const [label, lo, hi, unit] = FIELDS[key], v = mount[key], c = imp(unit), show = x => (unit === 'mm' ? fmt(L.to(x / 1000)) : c ? fmt(c.f(x)) : x);
      const lim = x => (K[unit] ? fmt(K[unit].to(x)) : show(x));
      const value = v === null || v === undefined ? '' : unit === 'mm' ? fmt(L.to(v)) : unit === '%' ? fmt(v * 100) : K[unit] ? fmt(K[unit].to(v)) : fmt(c ? c.f(v / (PA[unit] || 1)) : v / (PA[unit] || 1));
      const [name, blank] = ((LABEL[type] || {})[key] || label).replace(/(class 8\.8: )(\d+)/, (m, a, x) => a + (c ? fmt(Math.round(c.f(+x))) : x)).split(/ \((?=blank: )|\)$/), g = GROUPS.findIndex(x => x[1] && x[1].test(key));
      at[Math.max(g, 0)] += row(name + (blank ? '<small>' + blank + '</small>' : ''), input(key, value, lim(lo), lim(hi)), unit === 'mm' ? L.u() : unit === 'x' ? 'times' : K[unit] ? K[unit].u() : c ? c.u : unit);
    }
    return t + '<div class="mgs">' + GROUPS.map((x, i) => (at[i] ? '<div class="mg"><b>' + x[0] + '</b>' + at[i] + '</div>' : '')).join('') + '</div>';
  }

  /* one edit: a new type (value '' is none), or one field. Lengths arrive in mm, positions in percent. */
  function mountEdit(mount, key, value) {
    if (key === 'type') {
      if (!TYPES.some(x => x[0] === value) || !value) return null;
      return Object.assign({}, DEFAULTS, mount, { type: value, count: mount && mount.type === value ? mount.count : (COUNT[value] || [2])[0] });
    }
    if (!mount || !(key === 'count' || key in FIELDS)) return mount;
    const auto = key in DEFAULTS && DEFAULTS[key] === null;
    if (value === '' || !Number.isFinite(Number(value))) return auto && value === '' ? Object.assign({}, mount, { [key]: null }) : mount;
    const spec = key === 'count' ? COUNT[mount.type] : null, [lo, hi] = spec ? [spec[1], spec[2]] : FIELDS[key].slice(1, 3), unit = spec ? '' : FIELDS[key][3];
    let v = Math.max(lo, Math.min(hi, Number(value)));
    if (spec) v = Math.round(v); else if (unit === 'mm') v /= 1000; else if (unit === '%') v /= 100; else if (PA[unit]) v *= PA[unit];
    return Object.assign({}, mount, { [key]: v });
  }

  if (typeof module !== 'undefined') { module.exports = { mountHtml, mountEdit, TYPES, DEFAULTS }; return; }

  const C = window.CAE, { q, H } = C, spec = () => engine.cfg.mount || null;
  const render = () => {
    const box = q('#mountBox'); if (!box) return;
    const e = spec() || engine.cfg.body ? C.BODY.state() : null, d = e && e.d;
    C.keepFocus(box, () => {
      box.innerHTML = mountHtml(spec(), KIND.Lmm, { T: KIND.T, F: KIND.F })
        + (spec() && e && !d && !e.err ? '<div class="note">Drawing. The first time takes a few seconds.</div>' : '')
        + (spec() && e && e.err ? '<div class="note">Not shown: ' + H(e.err) + '</div>' : '')
        + (spec() && d ? C.checkTable(d.checks) : '')
        + (spec() && d && d.rows.length ? '<table class="dt"><tbody>' + d.rows.map(r => '<tr><td>' + H(r[0]) + '</td><td class="n">' + H(r[1]) + '</td></tr>').join('') + '</tbody></table>' : '')
        + (spec() && d ? d.notes.map(t => '<div class="note">' + H(t) + '</div>').join('') : '')
        + (spec() && (spec().type === 'plate' || spec().type === 'gimbal') ? '<div class="act"><button class="bt sm" data-mount-stl>Download the ' + (spec().type === 'plate' ? 'plate' : 'pivot head') + ' as STL</button></div>' : '')
        + (spec() ? '<div class="note">Preview in the Plain 3-D view. Lugs and pins are added to the Engine assembly and jacket parts built under CAD parts. Loads are statics only: no friction, inertia or thrust offset (cover them with the load factor), and random vibration only if a level is given. The checks are hand formulas, UNVALIDATED. No result changes.</div>' : '');
      C.checkInputs(box);
    });
  };
  const apply = next => {
    if (JSON.stringify(next) === JSON.stringify(spec())) return render();
    engine.edit('mount', next); C.afterEdit(); if (next) C.BODY.show(); else C.drawView(); render();
  };
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-mount-type]'); if (b) return apply(mountEdit(spec(), 'type', b.dataset.mountType));
    if (e.target.closest && e.target.closest('[data-mount-stl]')) fetch('/api/body', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ config: engine.cfg, stl: true }) })
      .then(r => (r.ok ? r.blob() : r.json().then(d => Promise.reject(new Error(d.error)))))
      .then(blob => { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = (engine.cfg.name || 'engine') + '_mount_' + spec().type + '.stl'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); })
      .catch(err => { const box = q('#mountBox'); if (box) box.insertAdjacentHTML('beforeend', '<div class="note">Not downloaded: ' + H(err.message) + '</div>'); });
  });
  document.addEventListener('change', e => {
    const k = e.target.dataset && e.target.dataset.mount; if (!k) return;
    let v = e.target.value;
    const unit = FIELDS[k] && FIELDS[k][3];
    if ((unit === 'T' || unit === 'F') && v !== '') v = KIND[unit].from(Number(v));
    if (FIELDS[k] && FIELDS[k][3] === 'mm' && v !== '') v = KIND.Lmm.from(Number(v)) * 1000;      // shown in the unit in use, edited in mm
    const c = imp(unit); if (c && unit !== 'T' && unit !== 'F' && unit !== 'mm' && v !== '') v = c.inv(Number(v));
    apply(mountEdit(spec(), k, v));
  });
  C.branch('9.13', { act: { label: 'Show in 3-D', run: () => { C.BODY.show(); const v = C.view3d.stageView(); if (v) v.fit(); }, off: () => (spec() ? '' : 'Choose a mount first') }, key: () => (spec() ? TYPES.find(x => x[0] === spec().type)[1].toLowerCase() : 'none'), st: () => ['idle', ''] });
  C.MOUNT = { render, html: () => C.card('sec-mount', 'make-mounting', 'Mounting', 'how the engine is held', '<div id="mountBox"></div>') };
})();
