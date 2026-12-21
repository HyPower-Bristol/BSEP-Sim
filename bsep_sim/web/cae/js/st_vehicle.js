// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 10 Vehicle, native, optional and off by default. The vehicle is the flight example file (illustrative numbers, not BSEP data) edited in
   an input table; "Take the engine from this design" fills the engine block from the design; Fly runs the 'flight' task. The switch is kept in localStorage and read by the
   state function (the stage is Off until it is switched on). */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, A, wk, cap, rTable, card, skeleton, emptyMsg, T1_ } = C, ST = C.STAGE, SS = C.STATE, mx = C.mx;
  const LAB = { nose_shape: 'Nose shape', nose_length: 'Nose length', radius: 'Body radius', body_length: 'Body length', roughness: 'Surface roughness', n: 'Fins', root_chord: 'Root chord', tip_chord: 'Tip chord', semispan: 'Fin span', sweep_x: 'Sweep', thickness: 'Fin thickness', root_te_from_tail: 'Root trailing edge from the tail', shear_modulus_psi: 'Fin shear modulus', mass: 'Mass', x_cg: 'Centre of gravity from the nose', i_axial: 'Axial inertia', i_transverse: 'Transverse inertia', x_outlet: 'Outlet from the nose', length: 'Length', radius_: 'Radius', density: 'Propellant density', thrust_sl: 'Thrust, sea level', mdot: 'Flow', of: 'O/F', burn_time: 'Burn time', exit_area: 'Nozzle exit area', nozzle_station: 'Nozzle exit from the nose', test_ambient_pa: 'Ambient p of the thrust test', elevation_deg: 'Elevation', azimuth_deg: 'Azimuth', rail_length: 'Rail length', site_altitude: 'Site altitude', wind_east: 'Wind, east', wind_north: 'Wind, north' };
  const UN = { nose_length: 'm', radius: 'm', body_length: 'm', roughness: 'm', root_chord: 'm', tip_chord: 'm', semispan: 'm', sweep_x: 'm', thickness: 'm', root_te_from_tail: 'm', mass: 'kg', x_cg: 'm', i_axial: 'kg m²', i_transverse: 'kg m²', x_outlet: 'm', length: 'm', density: 'kg/m³', thrust_sl: 'N', mdot: 'kg/s', burn_time: 's', exit_area: 'm²', nozzle_station: 'm', test_ambient_pa: 'Pa', elevation_deg: '°', azimuth_deg: '°', rail_length: 'm', site_altitude: 'm', wind_east: 'm/s', wind_north: 'm/s' };
  const GRP = { body: 'Body', fins: 'Fins', dry: 'Dry masses', ox_tank: 'Oxidiser tank', fuel_tank: 'Fuel tank', engine: 'Engine', launch: 'Launch' };
  const WK = { engine: 'flight', launch: 'flight' };

  A.vehicleOn = (() => { try { return localStorage.getItem('bsepCaeVehicleOn') === '1'; } catch (e) { return false; } })();
  { const o = SS.computeState; SS.computeState = m => o(Object.assign({ vehicleOn: A.vehicleOn }, m)); }
  const setOn = v => { A.vehicleOn = v; try { localStorage.setItem('bsepCaeVehicleOn', v ? '1' : '0'); } catch (e) { } C.log('Vehicle stage ' + (v ? 'switched on.' : 'switched off.')); C.renderContent(); C.pageRefresh(true); };

  const rowsFor = (o, path, out, grp) => {
    for (const [k, v] of Object.entries(o)) {
      const p = path ? path + '.' + k : k;
      if (Array.isArray(v)) v.forEach((it, i) => { out.push({ hd: GRP[k] ? GRP[k] + (v.length > 1 ? ' ' + (i + 1) + (it.name ? ', ' + String(it.name).replace(/_/g, ' ') : '') : '') : k }); rowsFor(it, p + '.' + i, out, k); });
      else if (v && typeof v === 'object') { out.push({ hd: GRP[k] || k }); rowsFor(v, p, out, k); }
      else if (typeof v === 'number') out.push({ p, lab: LAB[k === 'radius' && grp !== 'body' ? 'radius_' : k] || k, v, u: UN[k] || '', wk: WK[grp] || 'flight' });
      else if (k === 'nose_shape' || k === 'mode') out.push({ p, lab: k === 'mode' ? 'Model' : 'Nose shape', v, sel: k === 'mode' ? ['6dof', '3dof'] : ['cone', 'tangent_ogive', 'ellipsoid'] });
    }
    return out;
  };
  const formHTML = cfg => '<table class="q"><tr class="gh"><th colspan="3">Vehicle and launch</th></tr>' + rowsFor(cfg, '', [], '').map(r => r.hd ? '<tr class="gh"><th colspan="3" style="padding-top:8px;color:var(--ink2)">' + H(r.hd) + '</th></tr>'
    : '<tr><td class="sy">' + wk(r.wk || 'flight', H(r.lab)) + '</td><td class="v">' + (r.sel ? '<select data-fl="' + r.p + '">' + r.sel.map(c => '<option' + (c === r.v ? ' selected' : '') + '>' + c + '</option>').join('') + '</select>' : '<input data-fl="' + r.p + '" value="' + sig(r.v, 6) + '" inputmode="decimal"><u>' + H(r.u) + '</u>') + '</td><td class="s s-fixed">' + CHIPG.fixed + '<span>Fixed</span></td></tr>').join('') + '</table>';

  ST.vehicle = {
    html() {
      const on = A.vehicleOn;
      if (!on) return skeleton(card('sec-veh', 'flight', 'Vehicle', 'optional, off', '<div class="coming" style="padding:14px 12px;color:var(--ink2)">Vehicle stage off. Switch on for trajectory, flutter screen and apogee. The tree, stale count and Next skip it while off.</div><div class="act"><button class="bt sm def" id="vehOn">Switch the vehicle on</button></div>'),
        '<div class="panelbox"><div class="hint" style="padding:8px 0">Inputs: thrust history (Nozzle), tank mass (Feed). Thrust need goes back to the requirements as advice.</div></div>');
      return skeleton(
        card('sec-veh', 'flight', 'Vehicle and launch', 'the example vehicle file; numbers are illustrative', '<div class="act"><button class="bt sm" id="vehEng">Take the engine from this design</button><button class="bt sm def" id="vehFly">Fly</button><button class="bt sm" id="vehOff">Switch the vehicle off</button><span class="hint" id="vehMsg"></span></div><div id="vehOut"></div>')
        + card('sec-flight', 'flight', 'Trajectory', 'altitude, Mach number and dynamic pressure against time', '<div class="sub2">Altitude, m</div><div id="ch-fa"></div><div class="sub2">Mach number</div><div id="ch-fm"></div><div class="sub2">Dynamic pressure, kPa</div><div id="ch-fq"></div>'),
        '<div class="panelbox" id="vehForm"></div>');
    },
    async update() {
      q('#banner').innerHTML = C.banner(); if (!A.vehicleOn) return;
      if (!A.fl) { if (A.flBusy) return; A.flBusy = true; try { const r = await api('GET', '/api/flight/example'); A.fl = { cfg: clone(r.config), base: clone(r.config) }; } catch (e) { A.fl = { err: e.message }; } A.flBusy = false; }
      const f = q('#vehForm'); if (!f) return;
      if (A.fl.err) { f.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(A.fl.err) + '</span></div>'; return; }
      if (!f.firstChild || f.dataset.v !== '1') { f.dataset.v = '1'; f.innerHTML = formHTML(A.fl.cfg); }
      this.out();
    }
  };
  /* the results block, kept separate so its destructuring is plain */
  ST.vehicle.out = function () {
    const o = q('#vehOut'); if (!o) return; const t = A.tk.flight;
    if (!t) { o.innerHTML = '<div class="hint">Not run. Press Fly.</div>'; return; }
    if (t.busy) { o.innerHTML = emptyMsg('Flying, about 5 s'); return; }
    if (t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
    const d = t.d; if (!d) return; const s = d.summary, stale = A.flRan !== JSON.stringify(A.fl.cfg);
    o.innerHTML = (stale ? '<div class="banner stl">' + GL.stale + '<span>The inputs changed after this flight. Press Fly again.</span></div>' : '')
      + rTable('Flight', [['Apogee', fmt(s.apogee_m, 0), 'm', 'flight'], ['Time to apogee', fmt(s.t_apogee, 1), 's', 'flight'], ['Maximum Mach number', fmt(s.max_mach, 2), '', 'flight'], ['Maximum dynamic pressure', fmt(s.max_q_pa / 1e3, 0), 'kPa', 'flight'], ['Lift-off mass', fmt(s.liftoff_mass, 1), 'kg', 'flight']].concat(s.rail_exit_speed != null ? [['Speed leaving the rail', fmt(s.rail_exit_speed, 1), 'm/s', 'flight']] : [], [['Static margin at lift-off', fmt(s.static_margin_0, 2), 'calibres', 'flight']]).map(r => r.concat(['solve']))) + mx.flags(d.flags);
    const x = d.t, one = (id, y, c, u, f) => { const yy = y.map(f); C.chart(q(id), { h: 130, series: [{ n: u, c, x, y: yy }], xlo: x[0], xhi: x[x.length - 1], dec: id === '#ch-fm' ? 2 : 0, xlab: id === '#ch-fq' ? 'time, s' : '', right: 24, zero: 1, tipTitle: v => 't ' + fmt(v, 1) + ' s' }); };
    one('#ch-fa', d.altitude, '--s1', 'Altitude', v => v); one('#ch-fm', d.mach, '--s2', 'Mach', v => v); one('#ch-fq', d.q, '--s3', 'q', v => v / 1e3);
  };

  document.addEventListener('input', e => { const el = e.target, p = el.dataset && el.dataset.fl; if (!p || !A.fl || !A.fl.cfg || el.tagName !== 'INPUT') return; const v = num(el.value); if (!isNum(v)) { el.classList.add('bad'); return; } el.classList.remove('bad'); setPath(A.fl.cfg, p, v); const m = q('#vehMsg'); if (m) m.textContent = ''; });
  document.addEventListener('change', e => { const el = e.target, p = el.dataset && el.dataset.fl; if (p && el.tagName === 'SELECT' && A.fl && A.fl.cfg) setPath(A.fl.cfg, p, el.value); });
  document.addEventListener('click', e => {
    if (e.target.closest('#vehOn')) setOn(true); if (e.target.closest('#vehOff')) setOn(false);
    if (e.target.closest('#vehEng')) { const t = T1_(); if (!t || !A.fl || !A.fl.cfg) return; const p = t.perf, g = t.geometry, c = A.fl.cfg.engine; c.thrust_sl = +p.thrust.toPrecision(6); c.mdot = +p.mdot.toPrecision(6); c.of = engine.cfg.operating.of; c.exit_area = +g.A_e.toPrecision(6); q('#vehForm').dataset.v = ''; ST.vehicle.update(); C.log('Flight engine block filled from the design (burn time and nozzle station unchanged).', 'k'); }
    if (e.target.closest('#vehFly') && A.fl && A.fl.cfg) { A.flRan = JSON.stringify(A.fl.cfg); delete A.tk.flight; C.task('flight', 'flight', { flight: clone(A.fl.cfg) }, { run: true, label: 'Flight to apogee', stage: 'vehicle' }); ST.vehicle.out(); }
  });
})(CAE);
