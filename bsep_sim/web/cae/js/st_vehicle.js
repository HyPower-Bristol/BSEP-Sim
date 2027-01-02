// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stage 10 Vehicle, native, optional and off by default. The vehicle starts as the flight example file (illustrative numbers) edited in an input table, or
   comes from an OpenRocket or RASAero file. Its engine is the table's constant thrust or the current design: held, with its start and shutdown, or throttled. Fly runs the
   'flight' task, Find runs 'flight_apogee', the spread runs 'flight_spread' (server/st_vehicle.py). The switch and the vehicle are kept in localStorage. */
(function (C) {
  const { q, qa, H, SY, GL, CHIPG, A, wk, cv, rTable, card, skeleton, emptyMsg } = C, ST = C.STAGE, SS = C.STATE, mx = C.mx;
  const LAB = { nose_shape: 'Nose shape', nose_parameter: 'Nose shape parameter', nose_length: 'Nose length', radius: 'Body radius', body_length: 'Body length', roughness: 'Surface roughness', n: 'Fins', root_chord: 'Root chord', tip_chord: 'Tip chord', semispan: 'Fin span', sweep_x: 'Sweep', thickness: 'Fin thickness', profile: 'Fin edges', root_te_from_tail: 'Root trailing edge from the tail', shear_modulus_psi: 'Fin shear modulus', mass: 'Mass', x_cg: 'Centre of gravity from the nose', i_axial: 'Axial inertia', i_transverse: 'Transverse inertia', x_outlet: 'Outlet from the nose', length: 'Length', radius_: 'Radius', density: 'Propellant density', thrust_sl: 'Thrust, sea level', mdot: 'Flow', of: 'O/F', burn_time: 'Burn time', exit_area: 'Nozzle exit area', nozzle_station: 'Nozzle exit from the nose', test_ambient_pa: 'Ambient p of the thrust test', elevation_deg: 'Elevation', azimuth_deg: 'Azimuth', rail_length: 'Rail length', site_altitude: 'Site altitude', wind_east: 'Wind, east', wind_north: 'Wind, north',
    separation_delay: 'Burnout to separation', ignition_delay: 'Separation to next ignition', diameter: 'Diameter', cd: 'Drag coefficient', event: 'Opens at', altitude: 'Opening altitude', delay: 'Delay', opening_factor: 'Opening load factor' };
  const UN = { nose_length: 'm', radius: 'm', body_length: 'm', roughness: 'm', root_chord: 'm', tip_chord: 'm', semispan: 'm', sweep_x: 'm', thickness: 'm', root_te_from_tail: 'm', shear_modulus_psi: 'psi', mass: 'kg', x_cg: 'm', i_axial: 'kg m²', i_transverse: 'kg m²', x_outlet: 'm', length: 'm', density: 'kg/m³', thrust_sl: 'N', mdot: 'kg/s', burn_time: 's', exit_area: 'm²', nozzle_station: 'm', test_ambient_pa: 'Pa', elevation_deg: '°', azimuth_deg: '°', rail_length: 'm', site_altitude: 'm', wind_east: 'm/s', wind_north: 'm/s', separation_delay: 's', ignition_delay: 's', diameter: 'm', altitude: 'm', delay: 's' };
  const GRP = { body: 'Body', sections: 'Body section', fins: 'Fins', more_fins: 'More fins', dry: 'Dry mass', ox_tank: 'Oxidiser tank', fuel_tank: 'Fuel tank', grain: 'Solid propellant', engine: 'Engine', launch: 'Launch', recovery: 'Parachute', boosters: 'Lower stage' };
  const SEL = { mode: ['Model', ['6dof', '3dof'], { '6dof': '6 degrees of freedom', '3dof': '3 degrees of freedom' }], nose_shape: ['Nose shape', ['cone', 'tangent_ogive', 'ellipsoid', 'haack', 'power', 'parabolic']], profile: ['Fin edges', ['rectangular', 'rounded', 'airfoil']], event: ['Opens at', ['apogee', 'altitude', 'separation']], allow_transonic: ['Mach 0.8 to 1.2', ['false', 'true'], { false: 'stop there', true: 'straight line, marked' }] };
  const WKG = { recovery: 'flight-stages', boosters: 'flight-stages', ox_tank: 'flight-tanks', fuel_tank: 'flight-tanks' };
  const LIM = [['min_rail_exit_speed', 'Speed off the rail, least', 'm/s'], ['min_static_margin', 'Static margin, least', 'cal'], ['max_static_margin', 'Static margin, most', 'cal'], ['max_acceleration', 'Acceleration, most', 'm/s²'], ['min_first_descent_rate', 'First descent rate, least', 'm/s'], ['max_first_descent_rate', 'First descent rate, most', 'm/s'], ['max_landing_speed', 'Landing speed, most', 'm/s'], ['max_landing_distance', 'Landing distance, most', 'm']];
  const SRC = [['table', 'Constant, from the table'], ['steady', 'Design point held'], ['transient', 'Start and shutdown'], ['schedule', 'Throttled']];
  const ENG0 = { mode: 'table', burn: 8, rows: '0, 0\n0.3, 40\n5, 40\n6, 25\n8, 25\n8.2, 0', size: false, ullage: 5 }, E = A.flEng = Object.assign({}, ENG0);
  const S = A.flSpr = { sd: {}, n: 50, bad: {}, ran: null }, SPR = [['wind_east', 'Wind, east', 'm/s'], ['wind_north', 'Wind, north', 'm/s'], ['elevation', 'Elevation', '°'], ['azimuth', 'Azimuth', '°'], ['dry_mass', 'Dry mass', '%'], ['thrust', 'Thrust, flow held', '%']];
  const O = A.flOpt = { of: null, pc: null, eps: null, s: '' };

  A.vehicleOn = (() => { try { return localStorage.getItem('bsepCaeVehicleOn') === '1'; } catch (e) { return false; } })();
  const params = () => {
    const p = { flight: clone(A.fl.cfg) };
    if (E.mode !== 'table') {
      p.thrust = { mode: E.mode };
      if (E.mode === 'schedule') p.thrust.rows = E.rows.split(/\n/).filter(x => x.trim()).map(x => x.split(/[,;\t ]+/).filter(Boolean).map(Number)); else p.thrust.burn = +E.burn;
      if (E.size) p.thrust.ullage = E.ullage / 100;
    }
    return p;
  };
  const keyOf = () => JSON.stringify([params(), E.mode === 'table' ? 0 : engine.key()]);
  /* a row that is not a pass or a fail counts as not checked, so nothing unknown can read as a pass */
  C.vehicleVerdict = checks => {
    const c = checks || [], nm = a => [...new Set(a.map(x => x.name))].join(', '), bad = c.filter(x => x.status === 'fail'), un = c.filter(x => x.status !== 'pass' && x.status !== 'fail');
    if (bad.length) return { status: 'fail', why: 'Over the limit: ' + nm(bad) }; if (un.length) return { status: 'warn', why: 'Not checked: ' + nm(un) };
    return c.some(x => x.min != null || x.max != null) ? { status: 'pass', why: 'Run' } : { status: 'warn', why: 'Flown, no limit set' };
  };
  /* a run of this stage, or null: a cancelled run has no answer, and the error of other inputs says nothing about these */
  const runOf = (id, ran, key) => { const t = A.tk[id]; return t && (t.busy || t.d || t.err && ran === key()) ? t : null; }, flightRun = () => runOf('flight', A.flRan, keyOf), spreadRun = () => runOf('flight_spread', S.ran, sprKey);
  C.vehicleState = () => {
    if (!A.vehicleOn || !A.fl || !A.fl.cfg) return null; const t = flightRun(); if (!t) return null;
    if (t.busy) return { status: 'running', why: 'Running' }; if (t.err) return { status: 'fail', why: t.err.replace(/\.$/, '') };
    if (A.flRan !== keyOf()) return { status: 'stale', why: 'Inputs changed after this flight' };
    const l = outside(A.fl.cfg); if (l.length) return { status: 'fail', why: l[0] };
    return C.vehicleVerdict((t.d || {}).checks);
  };
  { const o = SS.computeState; SS.computeState = m => o(Object.assign({ vehicleOn: A.vehicleOn, vehicle: C.vehicleState() }, m)); }
  /* what of the vehicle lies outside its body, found before a flight: the tanks and the nozzle exit of the top stage. A flight says the same of every stage in its notes (flight/config.py) */
  const outside = C.vehicleOutside = c => {
    const b = c.body, top = b.nose_length + b.body_length + (b.sections || []).reduce((a, x) => a + x.length, 0), m = v => fmt(v, 2) + ' m', e = 1e-9, out = [];
    [['ox_tank', 'oxidiser tank'], ['fuel_tank', 'fuel tank']].forEach(([k, n]) => { const t = c[k]; if (!t) return;
      if (t.x_outlet - t.length < -e || t.x_outlet > top + e) out.push('The ' + n + ' reaches outside the body: it runs from ' + m(t.x_outlet - t.length) + ' to ' + m(t.x_outlet) + ' and the body ends at ' + m(top));
      if (t.radius > Math.max(b.radius, ...(b.sections || []).map(x => x.radius)) + e) out.push('The ' + n + ' is wider than the body'); });
    (c.dry || []).forEach(x => { const end = top + (c.boosters || []).flatMap(s => s.sections || []).reduce((a, s) => a + s.length, 0); if (x.x_cg < -e || x.x_cg > end + e) out.push('The mass "' + nameOf(x.name) + '" lies outside the body, at ' + m(x.x_cg)); });
    if (!(c.boosters || []).length && c.engine && isNum(c.engine.nozzle_station) && c.engine.nozzle_station < top - 0.5) out.push('The nozzle exit is at ' + m(c.engine.nozzle_station) + ', inside a body that ends at ' + m(top));
    if (!(c.boosters || []).length && c.engine && c.engine.nozzle_station > top + 0.5) out.push('The nozzle exit is at ' + m(c.engine.nozzle_station) + ', behind a body that ends at ' + m(top));
    return out;
  };
  const outsideHTML = () => { const l = outside(A.fl.cfg); return l.length ? '<div class="banner bad" id="vehOutside">' + GL.fail + '<span>' + H(l.join('. ')) + '. A flight of this layout is not a result.</span></div>' : ''; };
  /* whose engine flies */
  const engineNote = () => {
    const c = A.fl.cfg, p = engine.s.t1 && engine.s.t1.perf, own = (engine.cfg && engine.cfg.name) || 'the open design';
    return E.mode === 'table' ? '<div class="banner" id="vehEngNote">' + GL.warn + '<span>The engine of this vehicle is ' + (isNum(c.engine.thrust_sl) ? kd('F', c.engine.thrust_sl, 0) + ' ' + ku('F') + ', ' : '') + 'from the vehicle table' + (A.fl.name === EX ? ' of the example' : '') + '. It is not the open design ' + H(own) + (p ? ' (' + kd('F', p.thrust, 0) + ' ' + ku('F') + ')' : '') + '. To fly that one, choose another Thrust on <a class="wk" tabindex="0" role="link" data-brgo="10.3">Engine and tanks</a>.</span></div>' : '';
  };
  const setOn = v => { A.vehicleOn = v; try { localStorage.setItem('bsepCaeVehicleOn', v ? '1' : '0'); } catch (e) { } C.log('Vehicle stage ' + (v ? 'switched on.' : 'switched off.')); C.renderContent(); C.pageRefresh(true); };

  const ENG = ['thrust_sl', 'mdot', 'of', 'burn_time', 'exit_area', 'test_ambient_pa'];
  const NAMES = { structure_avionics_recovery: 'structure, avionics and recovery' }, nameOf = n => NAMES[n] || String(n || '-').replace(/_/g, ' ');      /* of the example vehicle */
  const rowsFor = (o, path, out, grp) => {
    for (const [k, v] of Object.entries(o)) {
      const p = path ? path + '.' + k : k; if (k === 'checks' || k === 'history' || k === 'drag' || k === 'shear_modulus_psi' || k === 'nose_parameter') continue;
      if (Array.isArray(v)) { if (v.length && typeof v[0] !== 'object') continue; v.forEach((it, i) => { out.push({ hd: (GRP[k] || k) + (v.length > 1 ? ' ' + (i + 1) : '') + (it.name ? ': ' + nameOf(it.name) : ''), rm: ['recovery', 'boosters', 'more_fins'].includes(k) || (k === 'dry' && v.length > 1) ? p + '.' + i : null }); rowsFor(it, p + '.' + i, out, k); }); }
      else if (v && typeof v === 'object') { out.push({ hd: (GRP[k] || k) + (v.history && !(p === 'engine' && E.mode !== 'table') ? ', thrust history from the file' : '') }); rowsFor(v, p, out, k); }
      else if (typeof v === 'number') { if (p.startsWith('engine.') && E.mode !== 'table' && ENG.includes(k) || o.history && k !== 'exit_area' && ENG.includes(k)) continue; if (k === 'altitude' && o.event !== 'altitude') continue; out.push({ p, lab: LAB[k === 'radius' && grp !== 'body' ? 'radius_' : k] || k, v, u: UN[k] || '', wk: WKG[grp] || 'flight' }); }
      else if (SEL[k]) out.push({ p, lab: SEL[k][0], v: String(v), sel: SEL[k][1], nm: SEL[k][2] });
    }
    if ('root_chord' in o) out.push({ p: path + '.shear_modulus_psi', lab: LAB.shear_modulus_psi, v: o.shear_modulus_psi, u: UN.shear_modulus_psi, wk: 'flight', opt: 1 });      // the stiffness the flutter screen needs, blank or not
    if (['haack', 'power', 'parabolic'].includes(o.nose_shape)) out.push({ p: path + '.nose_parameter', lab: LAB.nose_parameter, v: o.nose_parameter, u: '', wk: 'flight', opt: 1 });
    return out;
  };
  const cellRow = (lab, inner, w) => '<tr><td class="sy">' + wk(w || 'flight', H(lab)) + '</td><td class="v">' + inner + '</td><td class="s s-fixed">' + CHIPG.fixed + '<span>Fixed</span></td></tr>';
  const formHTML = cfg => '<div class="act"><button class="bt sm" id="vehAddM">Add a dry mass</button><button class="bt sm" id="vehAddP">Add a parachute</button><button class="bt sm" id="vehAddS">Add a lower stage</button></div><div class="vform"><table class="q">'
    + rowsFor(cfg, '', [], '').map((r, i) => r.hd ? (i ? '</table><table class="q">' : '') + '<tr class="gh"><th colspan="3">' + H(r.hd) + (r.rm ? ' <button class="bt sm" data-flrm="' + H(r.rm) + '">Remove</button>' : '') + '</th></tr>'
      : cellRow(r.lab, r.sel ? '<select data-fl="' + H(r.p) + '">' + r.sel.map(c => '<option value="' + c + '"' + (c === r.v ? ' selected' : '') + '>' + (r.nm ? r.nm[c] : c.replace(/_/g, ' ')) + '</option>').join('') + '</select>' : '<input data-fl="' + H(r.p) + '"' + (r.opt ? ' data-null="1" placeholder="not set"' : '') + ' value="' + (isNum(r.v) ? sig(C.uv(r.v, r.u), 6) : '') + '" data-u="' + H(r.u) + '" inputmode="decimal"><u>' + H(C.uu(r.u)) + '</u>', r.wk)).join('') + '</table></div>';
  const redraw = () => { const f = q('#vehForm'); if (f) f.dataset.v = ''; ST.vehicle.update(); };
  C.unitForms.push(() => { if (q('#vehForm') && A.fl && A.fl.cfg) redraw(); });

  const engHTML = () => {
    const i = (k, u) => '<input data-fe="' + k + '" value="' + H(E[k]) + '" inputmode="decimal"><u>' + u + '</u>';
    return '<table class="q">' + cellRow('Thrust', '<select data-fe="mode">' + SRC.map(s => '<option value="' + s[0] + '"' + (s[0] === E.mode ? ' selected' : '') + '>' + s[1] + '</option>').join('') + '</select>', 'flight-history')
      + (E.mode === 'steady' || E.mode === 'transient' ? cellRow('Burn time', i('burn', 's'), 'flight-history') : '')
      + (E.mode === 'table' ? '<tr><td colspan="3" class="hint" id="vehWhose"></td></tr>' : '') + (E.mode !== 'table' ? cellRow('Size the tanks for this burn', '<input type="checkbox" data-fe="size"' + (E.size ? ' checked' : '') + '>', 'flight-tanks') + (E.size ? cellRow('Ullage', i('ullage', '%'), 'flight-tanks') : '') : '') + '</table>'
      + (E.mode === 'schedule' ? '<div class="sub2">Time in s, chamber pressure in bar(abs), then O/F if it changes</div><textarea data-fe="rows" rows="7" spellcheck="false" aria-label="Throttle table" style="width:100%;max-width:340px;font:inherit">' + H(E.rows) + '</textarea>' : '');
  };
  const limHTML = () => { const c = A.fl.cfg.checks || {}; return '<table class="q">' + LIM.map(l => cellRow(l[1], '<input data-fl="checks.' + l[0] + '" data-null="1" placeholder="not set" value="' + (isNum(c[l[0]]) ? sig(C.uv(c[l[0]], l[2]), 6) : '') + '" data-u="' + l[2] + '" inputmode="decimal"><u>' + C.uu(l[2]) + '</u>', 'flight-stages')).join('') + '</table>'; };
  const sprKey = () => JSON.stringify([keyOf(), S.sd, S.n]);
  /* a field that was refused keeps what was typed and holds the button, so the run never takes an older value */
  const REFUSED = { n: 'From 10 to 1000 flights.' }, sprOff = () => { const k = Object.keys(S.bad)[0]; return k ? REFUSED[k] || 'Above zero, or blank.' : ''; };
  const sprHTML = () => '<table class="q">' + SPR.map(r => cellRow(r[1], '<input data-fs="' + r[0] + '"' + (r[0] in S.bad ? ' class="bad"' : '') + ' placeholder="held" value="' + (r[0] in S.bad ? H(S.bad[r[0]]) : isNum(S.sd[r[0]]) ? sig(C.uv(S.sd[r[0]], r[2]), 6) : '') + '" data-u="' + r[2] + '" inputmode="decimal"><u>' + C.uu(r[2]) + '</u>', 'flight-spread')).join('')
    + cellRow('Flights', '<input data-fs="n"' + ('n' in S.bad ? ' class="bad"' : '') + ' value="' + H('n' in S.bad ? S.bad.n : S.n) + '" inputmode="numeric"><u></u>', 'flight-spread') + '</table><div class="act"><button class="bt sm def mainact" id="vehSpr"' + (sprOff() ? ' disabled' : '') + '>Fly the spread</button><span class="hint" id="sprMsg">' + sprOff() + '</span></div><div id="sprOut"></div>';
  const optInit = () => { if (O.of) return; const o = engine.cfg.operating, e = engine.cfg.chamber.eps; O.of = { on: true, lo: sig(o.of * 0.7, 3), hi: sig(o.of * 1.8, 3) }; O.pc = { on: false, lo: sig(o.pc / 1e5 * 0.6, 3), hi: sig(o.pc / 1e5 * 1.2, 3) }; O.eps = { on: true, lo: sig(e * 0.6, 3), hi: sig(e * 2, 3) }; };
  const optHTML = () => { optInit(); const r = (k, l, u) => '<tr><td class="sy"><label><input type="checkbox" data-fo="' + k + '.on"' + (O[k].on ? ' checked' : '') + '> ' + l + '</label></td><td class="v"><input data-fo="' + k + '.lo" value="' + H(O[k].lo) + '" aria-label="Low" inputmode="decimal" style="width:70px"> to <input data-fo="' + k + '.hi" value="' + H(O[k].hi) + '" aria-label="High" inputmode="decimal" style="width:70px"><u>' + u + '</u></td></tr>';
    return '<table class="q">' + r('of', 'O/F', '') + r('pc', SY.pc, 'bar(abs)') + r('eps', SY.eps, '') + '<tr><td class="sy">' + wk('flight-apogee', 'Tank wall stress over density') + '</td><td class="v"><input data-fo="s" value="' + H(O.s) + '" placeholder="not set" inputmode="decimal"><u>m²/s²</u></td></tr></table><div class="act"><button class="bt sm def mainact" id="vehOpt">Find</button><span class="hint" id="optMsg"></span></div><div id="optOut"></div>'; };

  ST.vehicle = {
    html() {
      if (!A.vehicleOn) {
        const s = (id, w, t, l, f) => mx.startCard(id, w, t, 'optional, off', 'With the vehicle on this page holds', l, '<button class="bt sm def mainact"' + (f ? ' id="vehOn"' : ' data-vehon="1"') + '>Switch the vehicle on</button>', f);
        return skeleton(s('sec-veh', 'flight', 'Vehicle', ['Body, fins, masses, tanks and parachutes in one table', 'A drawing of the vehicle with its centre of gravity', 'Vehicles from an OpenRocket or RASAero file'], 1)
          + s('sec-flight', 'flight', 'Flight', ['Altitude, Mach number and dynamic pressure against time', 'Apogee, speed off the rail and static margin', 'Events, parachutes and landing'])
          + s('sec-vehengine', 'flight-history', 'Engine and tanks', ['Thrust of the vehicle: a constant value, or this engine with its start, shutdown or throttle', 'Thrust against time in the flight', 'Propellant for the burn, and the size of the tanks'])
          + s('sec-vehlimits', 'flight-stages', 'Limits', ['Limits of the launch site or your own', 'Each limit against the flight: pass, fail or NOT CHECKED', 'Fin flutter screen'])
          + s('sec-apogee', 'flight-apogee', 'Engine for the highest apogee', ['O/F, chamber pressure and area ratio over ranges you set', 'The engine that flies highest within the limits, beside this one'])
          + s('sec-spread', 'flight-spread', 'Spread of the flight', ['Uncertain wind, rail angle, mass and thrust, as you give them', 'The range of apogee, speeds and static margin', 'A map of the landing points']), '');
      }
      return skeleton(
        card('sec-veh', 'flight', 'Vehicle and launch', '<span id="vehName"></span>', '<div class="act"><button class="bt sm mainact" id="vehOpen">Open a vehicle file</button><button class="bt sm" id="vehSave">Save the vehicle</button><button class="bt sm" id="vehEx">Back to the example</button><input type="file" id="vehFile" accept=".ork,.cdx1,.CDX1,.yaml,.yml,.json" hidden aria-label="Vehicle file"><button class="bt sm" id="vehOff">Switch the vehicle off</button><span class="hint" id="vehMsg"></span></div><div id="vehNotes"></div><div id="vehMass"></div>')
        + card('sec-flight', 'flight', 'Flight', 'against time', '<div class="act"><button class="bt sm def mainact" id="vehFly">Fly</button></div><div id="vehOut"></div><div class="sub2">Altitude, m, the whole flight</div><div id="ch-fa"></div><div class="sub2">Mach number, up to apogee</div><div id="ch-fm"></div><div class="sub2">Dynamic pressure, kPa, up to apogee</div><div id="ch-fq"></div><div class="sub2">Acceleration without its direction, m/s², up to apogee</div><div id="ch-fac"></div><div class="sub2">Static margin, calibres, up to apogee</div><div id="ch-fsm"></div>')
        + card('sec-vehengine', 'flight-history', 'Engine and tanks', '', '<div id="vehEngine"></div><div id="vehTh"><div class="sub2">Thrust, ' + ku('F') + '</div><div id="ch-ft"></div></div><div id="vehTanks"></div>')
        + card('sec-vehlimits', 'flight-stages', 'Limits', 'from your launch site or your own', '<div class="sub2" id="vehRules">' + GL.warn + ' NAR and IREC rules: NOT CHECKED. The rule texts are not held here. Enter the limits from the rules in force.</div><div id="vehLim"></div><div id="vehChecks" style="overflow-x:auto"></div>')
        + card('sec-apogee', 'flight-apogee', 'Engine for the highest apogee', 'same tanks, filled for the engine', '<div id="vehOptBox"></div>')
        + card('sec-spread', 'flight-spread', 'Spread of the flight', 'one standard deviation of each input, blank is held', '<div id="vehSprBox"></div>'),
        '<div class="panelbox" id="vehForm"></div>');
    },
    async update() {
      q('#banner').innerHTML = C.banner(); if (!A.vehicleOn) return;
      if (!A.fl) { await loadExample(); if (!A.fl) return; }
      const f = q('#vehForm'); if (!f) return;
      if (A.fl.err) { f.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(A.fl.err) + '</span></div>'; return; }
      if (!f.firstChild || f.dataset.v !== '1') { f.dataset.v = '1'; f.innerHTML = formHTML(A.fl.cfg); q('#vehEngine').innerHTML = engHTML(); q('#vehLim').innerHTML = limHTML(); q('#vehOptBox').innerHTML = optHTML(); q('#vehSprBox').innerHTML = sprHTML(); }
      q('#vehName').textContent = A.fl.name; q('#vehNotes').innerHTML = (A.fl.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(A.fl.err) + '</span></div>' : '') + outsideHTML() + engineNote() + mx.flags(A.fl.notes);
      this.pic(); this.out(); this.best(); this.spread();
    }
  };
  /* centre of gravity at lift-off and centre of pressure there, m from the nose: the dry masses and the propellant of the flight, and its static margin in body
     diameters. null where the masses do not add up to the lift-off mass of the flight (a lower stage, solid propellant), or the body changes its diameter */
  C.liftoffPoints = (c, d) => {
    if (!d || !d.tanks || !d.summary || (c.boosters || []).length || (c.body.sections || []).length) return null; const lumps = (c.dry || []).map(x => [x.mass, x.x_cg]);
    for (const [k, n] of [['ox', 'ox_tank'], ['fuel', 'fuel_tank']]) { const t = c[n], g = d.tanks[k]; if (!t || !g) return null; lumps.push([g.mass, t.x_outlet - g.mass / (t.density * Math.PI * g.radius * g.radius) / 2]); }
    const m = lumps.reduce((a, x) => a + x[0], 0), cg = lumps.reduce((a, x) => a + x[0] * x[1], 0) / m; if (!(Math.abs(m - d.summary.liftoff_mass) < 0.002 * m) || !isNum(d.summary.static_margin_0)) return null;
    return { cg, cp: cg + d.summary.static_margin_0 * 2 * c.body.radius };
  };
  /* the page's numbers of js/vx_vehicle.js on the picture, as on the picture of the engine. pts: the points that this picture has, in px. foot: px kept free below */
  const HI = '#ffe27a', mark = d => '<path d="' + d + '" fill="none" stroke="' + HI + '" stroke-width="2.2"/>';
  const label = (vp, pts, crop) => {
    const svg = q('svg.eng', vp), n = C.focus && C.focus.now(C.model); if (!svg) return; svg.dataset.crop = crop.map(Math.round).join(' '); if (!n) return;
    const tb = q('.tblock', vp), g = document.createElementNS('http://www.w3.org/2000/svg', 'g'); g.setAttribute('class', 'vpf'); g.innerHTML = C.focus.chips(n.tags.filter(t => pts[t.at]), vp.clientWidth, vp.clientHeight - (tb ? tb.offsetHeight + 4 : 0), t => pts[t.at], 8, true); svg.appendChild(g);
  };
  /* the vehicle to scale in the picture of the stage: its tanks, the centre of gravity, and after a flight the centre of pressure */
  const cgOf = c => { const dry = c.dry || [], m = dry.reduce((a, x) => a + x.mass, 0); return [m, m ? dry.reduce((a, x) => a + x.mass * x.x_cg, 0) / m : null]; };
  const picture = vp => {
    const c = A.fl.cfg, b = c.body, secs = (b.sections || []).concat(...(c.boosters || []).map(x => x.sections)), L = b.nose_length + b.body_length + secs.reduce((a, x) => a + x.length, 0), fins = [].concat(c.fins || [], c.more_fins || []), rm = Math.max(b.radius, ...secs.map(x => x.radius)) + Math.max(0, ...fins.map(f => f.semispan || 0)), fl = flownNow(), lo = C.liftoffPoints(c, fl);
    const W = vp.clientWidth, H2 = vp.clientHeight, s = Math.min((W - 60) / L, (H2 * 0.5) / (2 * rm)), x0 = (W - L * s) / 2, cy = H2 * 0.42, X = x => (x0 + x * s).toFixed(1), Y = r => (cy - r * s).toFixed(1), g = [], line = ' stroke="#10151d" stroke-width="1.2"', body = '#c4c9d3', pt = l => l.map(p => X(p[0]) + ',' + Y(p[1])).join(' '), [m, cg] = cgOf(c);
    let x = b.nose_length, r = b.radius; const nose = '<path d="M' + X(0) + ' ' + Y(0) + 'Q' + X(b.nose_length * 0.45) + ' ' + Y(b.radius) + ' ' + X(b.nose_length) + ' ' + Y(b.radius) + 'L' + X(b.nose_length) + ' ' + Y(-b.radius) + 'Q' + X(b.nose_length * 0.45) + ' ' + Y(-b.radius) + ' ' + X(0) + ' ' + Y(0) + 'Z" fill="' + body + '"' + line + '/>';
    [{ length: b.body_length, radius: b.radius }].concat(secs).forEach(k => { g.push('<polygon points="' + pt([[x, r], [x + k.length, k.radius], [x + k.length, -k.radius], [x, -r]]) + '" fill="' + body + '"' + line + '/>'); x += k.length; r = k.radius; });
    fins.forEach(f => { const te = L - (f.root_te_from_tail || 0), le = te - f.root_chord; [1, -1].forEach(k => g.push('<polygon points="' + pt([[le, k * r], [le + f.sweep_x, k * (r + f.semispan)], [le + f.sweep_x + f.tip_chord, k * (r + f.semispan)], [te, k * r]]) + '" fill="#8d97a6"' + line + '/>')); });
    const tanks = [['ox_tank', '#5aa9e6', C.oxName()], ['fuel_tank', '#f2a65a', 'fuel']].filter(([k]) => c[k] && c[k].length && c[k].radius); tanks.forEach(([k, col]) => { const t = c[k]; g.push('<rect x="' + X(t.x_outlet - t.length) + '" y="' + Y(t.radius) + '" width="' + (t.length * s).toFixed(1) + '" height="' + (2 * t.radius * s).toFixed(1) + '" fill="' + col + '"' + line + '/>' + (t.length * s > 70 && 2 * t.radius * s > 20 ? '<text x="' + (+X(t.x_outlet - t.length) + 6) + '" y="' + (+Y(-t.radius) - 6) + '" fill="#10151d" font-size="12">' + H(t2name(k)) + '</text>' : '')); });
    const yd = +Y(-rm) + 20, gx = lo ? lo.cg : cg, dot = (x, y) => '<circle cx="' + x + '" cy="' + y + '" r="8" fill="#fff" stroke="#10151d" stroke-width="1.5"/>';
    if (cg != null) g.push('<g id="vehCg">' + dot(X(gx), cy) + '<path d="M' + X(gx) + ' ' + cy + 'v-8a8 8 0 0 1 8 8zM' + X(gx) + ' ' + cy + 'v8a8 8 0 0 1 -8 -8z" fill="#10151d"/></g>');
    if (lo) g.push('<g id="vehCp"><circle cx="' + X(lo.cp) + '" cy="' + cy + '" r="8" fill="none" stroke="#b3261e" stroke-width="2.5"/><circle cx="' + X(lo.cp) + '" cy="' + cy + '" r="2.5" fill="#b3261e"/></g>');
    /* the engine of this design, its exit at the nozzle station of the vehicle */
    const mo = C.model, noz = (c.engine || {}).nozzle_station, ex = x => noz - (mo.xmax - x) / 1000, outer = x => (mo.rAt(x) + mo.wallAt(x) + mo.hAt(x) + mo.shellT) / 1000; let eng = null;
    if (mo && noz > 0) { const xs = [mo.xmin].concat(mo.cx.filter((v, i) => !(i % 12) && v > mo.xmin && v < mo.xmax), [mo.xmax]).sort((p, k) => p - k); eng = pt(xs.map(v => [ex(v), outer(v)]).concat(xs.slice().reverse().map(v => [ex(v), -outer(v)]))); g.push('<polygon points="' + eng + '" fill="#6b7483" stroke="#10151d"/>'); }
    const box = k => { const t = c[k]; return 'M' + X(t.x_outlet - t.length) + ' ' + Y(t.radius) + 'H' + X(t.x_outlet) + 'V' + Y(-t.radius) + 'H' + X(t.x_outlet - t.length) + 'Z'; }, fin = fins[0], te = fin && L - (fin.root_te_from_tail || 0), tip = fin && [te - fin.root_chord + fin.sweep_x + fin.tip_chord / 2, b.radius + fin.semispan], page = A.node;
    const span = (x1, x2, y) => 'M' + X(x1) + ' ' + y + 'H' + X(x2) + 'M' + X(x1) + ' ' + (y - 5) + 'v10M' + X(x2) + ' ' + (y - 5) + 'v10', up = (x, r1, r2) => 'M' + X(x) + ' ' + Y(r1) + 'V' + Y(r2) + 'M' + (X(x) - 5) + ' ' + Y(r1) + 'h10M' + (X(x) - 5) + ' ' + Y(r2) + 'h10';
    if (page === '10.1' || page === 'vehicle') g.push(mark(span(0, L, yd) + up(b.nose_length, b.radius, -b.radius) + (page === '10.1' ? span(0, b.nose_length, +Y(rm) - 2) + (fin ? up(tip[0], b.radius, tip[1]) : '') : '')));
    else g.push('<path d="M' + X(0) + ' ' + yd + 'H' + X(L) + 'M' + X(0) + ' ' + (yd - 5) + 'v10M' + X(L) + ' ' + (yd - 5) + 'v10" stroke="#fff" fill="none"/>');
    if (page === '10.3') g.push(mark(tanks.map(t => box(t[0])).join('')));
    if ((page === '10.3' || page === '10.5') && eng) g.push('<polygon points="' + eng + '" fill="none" stroke="' + HI + '" stroke-width="2.2"/>');
    if (page === '10.4' && lo) g.push(mark(span(Math.min(lo.cg, lo.cp), Math.max(lo.cg, lo.cp), +Y(rm) - 2)));
    vp.classList.remove('plain'); vp.innerHTML = '<svg class="eng" role="img" aria-label="Vehicle to scale with its tanks' + (lo ? ', centre of gravity and centre of pressure' : ' and centre of gravity') + '" width="' + W + '" height="' + H2 + '">' + nose + g.join('') + '</svg><div class="tblock">' + H(A.fl.name) + (A.vehicleOn ? '' : '\nThe vehicle is switched off') + (outside(c).length ? '\nWRONG: parts of the vehicle lie outside its body' : '') + (A.view === '3d' ? '\nThe vehicle is drawn as a section only' : '') + (!A.vehicleOn || lo ? '' : '\nCentre of pressure: ' + (fl ? 'not worked out for this layout, static margin ' + fmt(fl.summary.static_margin_0, 1) + ' calibres' : 'after a flight')) + (tanks.length ? '\nTanks: ' + tanks.map(t => t[2] + (t[0] === 'ox_tank' ? ' blue' : ' orange')).join(', ') : '') + '</div>';
    const px = (x, r) => [+X(x), +Y(r)], mid = k => (c[k] ? px(c[k].x_outlet - c[k].length / 2, c[k].radius) : null);
    label(vp, { nose: px(b.nose_length / 2, noseAt(b.nose_length / 2)), dia: px(b.nose_length, b.radius), len: [+X(L / 2), yd], body: px(L * 0.35, b.radius), fin: fin && px(tip[0], tip[1]), cg: cg != null && px(gx, 0), cp: lo && px(lo.cp, 0), ox: mid('ox_tank'), fuel: mid('fuel_tank'), eng: noz > 0 && px(noz - 0.1, 0) }, [x0 - 4, cy - rm * s - 4, L * s + 8, 2 * rm * s + 8]);
    function noseAt(x) { const u = x / b.nose_length; return b.radius * 2 * u * (1 - u) + b.radius * u * u; }
  };
  /* the flight path of 10.2: height against the distance from the pad, each to its own scale, with the events of the climb and the place of the landing. The descent is dashed */
  const pathPic = (vp, d) => {
    const W = vp.clientWidth, H2 = vp.clientHeight, s = d.summary, land = d.descent && isNum(s.landing_distance_m) ? s.landing_distance_m : null, xm = Math.max(1, land || 0, ...d.downrange, ...(d.descent ? d.descent.downrange : [])) * 1.02, ym = Math.max(1, ...d.altitude) * 1.02, x0 = 74, x1 = W - 40, y0 = H2 - 44, y1 = 74;
    const X = x => x0 + (x1 - x0) * x / xm, Y = y => y0 - (y0 - y1) * y / ym, step = (m, n) => { const r = m / n, p = Math.pow(10, Math.floor(Math.log10(r))); return [1, 2, 5, 10].map(k => k * p).find(k => k >= r); }, sx = step(xm, 6), sy = step(ym, 5), g = [], thin = W < 620, tx = (x, y, t, a) => '<text x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" fill="#fff" font-size="13" text-anchor="' + (a || 'middle') + '">' + H(t) + '</text>';
    for (let v = 0; v <= ym; v += sy) g.push('<line x1="' + x0 + '" x2="' + x1 + '" y1="' + Y(v).toFixed(1) + '" y2="' + Y(v).toFixed(1) + '" stroke="#fff" stroke-opacity=".25"/>' + tx(x0 - 6, Y(v) + 4, fmt(v, 0), 'end')); for (let v = 0; v <= xm; v += sx) g.push(tx(X(v), y0 + 16, fmt(v, 0)));
    g.push(tx(4, y1 - 12, 'height, m', 'start') + tx(x1, y0 + 34, 'distance from the pad, m', 'end') + '<path id="vehPath" d="' + d.t.map((_, i) => (i ? 'L' : 'M') + X(d.downrange[i]).toFixed(1) + ' ' + Y(d.altitude[i]).toFixed(1)).join('') + '" fill="none" stroke="#fff" stroke-width="2.2"/>'); if (d.descent) g.push('<path id="vehDown" d="' + d.descent.t.map((_, i) => (i ? 'L' : 'M') + X(d.descent.downrange[i]).toFixed(1) + ' ' + Y(d.descent.altitude[i]).toFixed(1)).join('') + '" fill="none" stroke="#fff" stroke-width="1.6" stroke-dasharray="6 5"/>');
    const at = t => { let i = d.t.findIndex(v => v >= t); if (i < 0) i = d.t.length - 1; return d.downrange[i]; };
    d.events.filter(e => e.t <= s.t_apogee + 1e-6 && e.name !== 'rail exit').reduce((l, e) => { const w = l[l.length - 1]; if (w && Math.abs(w.t - e.t) < 0.05) w.name += ', ' + e.name; else l.push(Object.assign({}, e)); return l; }, []).forEach(e => { const px = X(at(e.t)), py = Y(e.altitude), t = e.name, left = px + 14 + t.length * 7 > W; g.push('<circle cx="' + px.toFixed(1) + '" cy="' + py.toFixed(1) + '" r="4.5" fill="#ffd54a" stroke="#10151d"/>' + tx(px + (left ? -10 : 10), Math.max(py, 16) + (/apogee/.test(e.name) ? -10 : 5), t, left ? 'end' : 'start')); });
    if (land != null) g.push('<circle cx="' + X(land).toFixed(1) + '" cy="' + y0 + '" r="4.5" fill="#ffd54a" stroke="#10151d"/>' ); if (land != null) { const t = 'landing, ' + fmt(land, 0) + (thin ? ' m' : ' m from the pad'), right = X(land) - 8 < t.length * 7; g.push(tx(X(land) + (right ? 8 : -8), y0 - 10, t, right ? 'start' : 'end')); }
    const T = d.descent ? d.descent.t[d.descent.t.length - 1] : d.t[d.t.length - 1], now = Math.max(0, Math.min(T, C.vehNow ? C.vehNow() : 0)), down = d.descent && now > d.t[d.t.length - 1], path = down ? d.descent : d, here = [X(C.interp([0].concat(path.t), [down ? d.downrange[d.downrange.length - 1] : 0].concat(path.downrange), now)), Y(C.interp([0].concat(path.t), [down ? d.summary.apogee_m : 0].concat(path.altitude), now))];
    g.push('<circle cx="' + here[0].toFixed(1) + '" cy="' + here[1].toFixed(1) + '" r="7" fill="none" stroke="' + HI + '" stroke-width="2.6"/>');
    vp.classList.remove('plain'); vp.innerHTML = '<svg class="eng" role="img" aria-label="Flight path to apogee and down" width="' + W + '" height="' + H2 + '">' + g.join('') + '</svg>';
    const top = d.events.find(e => e.name === 'apogee'), rail = d.events.find(e => e.name === 'rail exit');
    label(vp, { now: here, apogee: top && [X(at(top.t)), Y(top.altitude)], rail: rail && [X(at(rail.t)), Y(rail.altitude)], land: land != null && [X(land), y0] }, [0, 0, W, H2]);
  };
  C.vehPaint = () => { const vp = q('#vp'), d = A.stage === 'vehicle' && A.node === '10.2' && A.mode !== 'test' && flownNow(); if (vp && d && vp.clientWidth >= 50) pathPic(vp, d); };
  /* the landing points of 10.6 seen from above, east to the right and north up at one scale, with the ellipse of two standard deviations */
  const sprNow = () => { const t = A.vehicleOn && A.tk.flight_spread; return t && t.d && S.ran === sprKey() ? t.d : null; };
  const landPic = (vp, d) => {
    const W = vp.clientWidth, H2 = vp.clientHeight, e = d.ellipse, ca = Math.cos(e.angle), sa = Math.sin(e.angle), ring = Array.from({ length: 73 }, (_, i) => { const p = i * Math.PI / 36, u = e.a * Math.cos(p), v = e.b * Math.sin(p); return [e.east + u * ca - v * sa, e.north + u * sa + v * ca]; });
    const far = d.east.map((x, i) => Math.hypot(x, d.north[i])).sort((p, k) => p - k), r95 = far[Math.ceil(0.95 * far.length) - 1] || 0, xs = d.east.concat(ring.map(p => p[0]), -r95, r95), ys = d.north.concat(ring.map(p => p[1]), -r95, r95), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), s = Math.min((W - 160) / Math.max(1, x1 - x0), (H2 - 120) / Math.max(1, y1 - y0));
    const X = x => (W / 2 + (x - (x0 + x1) / 2) * s).toFixed(1), Y = y => (H2 / 2 + 18 - (y - (y0 + y1) / 2) * s).toFixed(1), tx = (x, y, t, a) => '<text x="' + x + '" y="' + y + '" fill="#fff" font-size="13" text-anchor="' + (a || 'middle') + '">' + H(t) + '</text>', raw = 120 / s, p10 = Math.pow(10, Math.floor(Math.log10(raw))), bar = [5, 2, 1].map(k => k * p10).find(k => k <= raw);
    vp.classList.remove('plain'); vp.innerHTML = '<svg class="eng" id="vehLand" role="img" aria-label="Landing points seen from above" width="' + W + '" height="' + H2 + '">' + d.east.map((x, i) => '<circle cx="' + X(x) + '" cy="' + Y(d.north[i]) + '" r="3" fill="#ffd54a" stroke="#10151d" stroke-width=".7"/>').join('') + '<path d="M' + ring.map(p => X(p[0]) + ' ' + Y(p[1])).join('L') + 'Z" fill="none" stroke="#fff" stroke-width="1.8"/>'
      + '<path d="M' + (+X(0) - 7) + ' ' + Y(0) + 'h14M' + X(0) + ' ' + (+Y(0) - 7) + 'v14" stroke="#fff" stroke-width="2.4"/>' + tx(X(0), +Y(0) + 22, 'pad') + '<path d="M24 ' + (H2 - 22) + 'h' + (bar * s).toFixed(1) + '" stroke="#fff" stroke-width="3"/>' + tx(24, H2 - 30, fmt(bar, bar < 1 ? 2 : 0) + ' m', 'start') + '<path d="M' + (W - 30) + ' 62V34l-5 9M' + (W - 30) + ' 34l5 9" stroke="#fff" fill="none" stroke-width="2"/>' + tx(W - 30, 26, 'N') + '</svg>';
    const svg = q('svg.eng', vp);
    svg.insertAdjacentHTML('beforeend', '<circle cx="' + X(0) + '" cy="' + Y(0) + '" r="' + (r95 * s).toFixed(1) + '" fill="none" stroke="' + HI + '" stroke-width="2" stroke-dasharray="8 5"/>');
    label(vp, { pad: [+X(0), +Y(0)], centre: [+X(e.east), +Y(e.north)], edge: [+X(ring[18][0]), +Y(ring[18][1])], ring: [+X(0), +Y(0) - r95 * s] }, [+X(x0) - 4, +Y(y1) - 4, (x1 - x0) * s + 8, (y1 - y0) * s + 8]);
  };
  /* the example vehicle stands in the picture while the stage is off, so its pages never show the engine */
  const EX = 'example vehicle, illustrative numbers';
  /* the vehicle, its engine and the spread stay in this browser until Back to the example */
  const keep = () => { if (A.fl && A.fl.cfg) ls.set('CaeVehicle', JSON.stringify({ cfg: A.fl.cfg, name: A.fl.name, notes: A.fl.notes, eng: E, sd: S.sd, n: S.n })); };
  const kept = () => { try { const k = JSON.parse(ls.get('CaeVehicle', 'null')); if (!k || !k.cfg || !k.cfg.body || !Array.isArray(k.cfg.dry)) return; if (!k.cfg.dry.every(x => x && isNum(x.mass) && isNum(x.x_cg))) return; Object.assign(A.fl, { cfg: k.cfg, name: String(k.name), notes: Array.isArray(k.notes) ? k.notes.map(String) : [] }); if (k.eng && SRC.some(x => x[0] === k.eng.mode)) Object.keys(ENG0).forEach(x => { if (typeof k.eng[x] === typeof ENG0[x]) E[x] = k.eng[x]; });
    S.sd = Object.fromEntries(SPR.map(x => [x[0], (k.sd || {})[x[0]]]).filter(x => isNum(x[1]) && x[1] > 0)); if (Number.isInteger(k.n) && k.n >= 10 && k.n <= 1000) S.n = k.n; } catch (e) { /* nothing stored, or not readable */ } };
  const loadExample = async () => {
    if (A.fl || A.flBusy) return; A.flBusy = true; try { const r = await api('GET', '/api/flight/example'); A.fl = { cfg: clone(r.config), ex: clone(r.config), name: EX, notes: [] }; kept(); } catch (e) { A.fl = { err: e.message }; } A.flBusy = false; C.pageRefresh(true);
  };
  const flownNow = () => { const t = A.vehicleOn && A.tk.flight; return t && t.d && A.flRan === keyOf() ? t.d : null; }, t2name = k => (k === 'ox_tank' ? C.oxName() : 'fuel');
  const dv = C.drawView; C.drawView = () => {
    const vp = q('#vp'); if (A.stage !== 'vehicle' || A.mode === 'test' || !vp || vp.clientWidth < 50) { dv(); return; }
    if (C.view3d) C.view3d.park(); C.vpE = null; if (!A.fl) loadExample();
    const say = t => { vp.innerHTML = '<div class="tblock">' + H(t) + '</div>'; }, d = A.node === '10.2' && flownNow(), l = A.node === '10.6' && sprNow(); if (!A.fl || !A.fl.cfg || !A.fl.cfg.body) { say(A.fl ? 'No picture: ' + (A.fl.err || 'the vehicle file has no body') : 'Loading the vehicle'); return; }
    try { if (d) pathPic(vp, d); else if (l) landPic(vp, l); else picture(vp); } catch (e) { console.error(e); say('No picture of this vehicle'); }
  };
  ST.vehicle.pic = function () {
    if (A.stage === 'vehicle') C.drawView(); const t = q('#vehMass'), c = A.fl.cfg; if (!t || !c.body) return; const [m, cg] = cgOf(c);
    t.innerHTML = mx.table(['Dry mass', 'kg', 'From the nose, m'], (c.dry || []).map(d => [H(nameOf(d.name)), fmt(d.mass, 2), fmt(d.x_cg, 2)]).concat([{ cls: 'sel', cells: ['Together', fmt(m, 2), cg == null ? '-' : fmt(cg, 2)] }]));
  };
  /* the results block, kept separate so its destructuring is plain */
  ST.vehicle.out = function () {
    const o = q('#vehOut'); if (!o) return; const who = q('#vehWhose'), en = A.fl.cfg.engine; if (who) who.textContent = en.history ? 'The engine of the vehicle file, not this design.' : 'The engine of the vehicle table, not this design: ' + fmt(en.thrust_sl, 0) + ' N, ' + fmt(en.mdot, 2) + ' kg/s, O/F ' + fmt(en.of, 2) + '.'; const t = flightRun(), tk = q('#vehTanks'), ch = q('#vehChecks'); q('#vehTh').hidden = !(t && t.d); const none = () => { tk.innerHTML = ''; ch.innerHTML = ''; };
    if (!t) { o.innerHTML = '<div class="hint">Not run. Fly the vehicle, about 15 s, for its altitude, Mach number, dynamic pressure, acceleration and static margin against time.</div>'; none(); tk.innerHTML = ch.innerHTML = '<div class="hint">No flight yet. Fly the vehicle for the numbers of this page.</div>'; return; }
    if (t.busy) { o.innerHTML = emptyMsg('Flying, about 15 s'); return; }
    if (t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return none(); }
    const d = t.d; if (!d) return; const s = d.summary, h = d.history, w = 'flight', stale = A.flRan !== keyOf();
    const rows = [['Apogee', fmt(s.apogee_m, 0), 'm', w], ['Time to apogee', fmt(s.t_apogee, 1), 's', w], ['Maximum Mach number', fmt(s.max_mach, 2), '', w], ['Maximum dynamic pressure', fmt(s.max_q_pa / 1e3, 0), 'kPa', w], ['Maximum acceleration', fmt(s.max_acceleration, 0), 'm/s²', w], ['Lift-off mass', fmt(s.liftoff_mass, 1), 'kg', w]];
    if (s.rail_exit_speed != null) rows.push(['Speed leaving the rail', fmt(s.rail_exit_speed, 1), 'm/s', w]);
    rows.push(['Static margin at lift-off', fmt(s.static_margin_0, 2), 'calibres', w]); if (s.static_margin_min != null) rows.push(['Smallest static margin to burnout', fmt(s.static_margin_min, 2), 'calibres', w]);
    if (s.landing_speed != null) rows.push(['Landing speed', fmt(s.landing_speed, 1), 'm/s', 'flight-stages'], ['Landing distance', fmt(s.landing_distance_m, 0), 'm', 'flight-stages']);
    o.innerHTML = (stale ? '<div class="banner stl">' + GL.stale + '<span>The inputs changed after this flight. Press Fly again.</span></div>' : '') + (s.landing_speed != null && !d.descent.devices.length ? '<div class="banner stl">' + GL.warn + '<span>No parachute. The vehicle lands at ' + fmt(s.landing_speed, 0) + ' m/s.</span></div>' : '') + outsideHTML() + engineNote() + rTable('Flight', rows.map(r => r.concat(['solve'])))
      + '<div class="sub2">Events</div>' + mx.table(['Event', 'Time, s', 'Altitude, m', 'Speed, m/s'], d.events.map(e => [H(e.name), fmt(e.t, 2), fmt(e.altitude, 0), fmt(e.speed, 1)]))
      + (d.descent && d.descent.devices.length ? '<div class="sub2">Parachutes</div>' + mx.table(['Device', 'Opening load, ' + ku('F'), 'Descent rate, m/s'], d.descent.devices.map(e => [H(e.name), kd('F', e.load, 0), e.rate == null ? '-' : fmt(e.rate, 1)])) : '')
      + (d.dropped.length ? '<div class="sub2">Dropped stages</div>' + mx.table(['Stage', 'Landing, m/s', 'From the pad, m'], d.dropped.map(e => [H(e.name)].concat(e.landing ? [fmt(e.landing.rate, 1), fmt(e.landing.distance, 0)] : ['not checked', 'not checked']))) : '') + mx.flags(d.flags);
    tk.innerHTML = (h ? rTable('Engine', [['Impulse in vacuum', fmt(h.impulse / 1e3, 2), 'kN s', 'flight-history', 'solve'], ['Oxidiser used', fmt(h.m_ox, 2), 'kg', 'flight-history', 'solve'], ['Fuel used', fmt(h.m_fuel, 2), 'kg', 'flight-history', 'solve']]) : '')
      + (d.tanks ? mx.table(['Tank', 'Loaded, kg', 'Volume, L', 'Length, ' + ku('Lmm')], [['Oxidiser', d.tanks.ox], ['Fuel', d.tanks.fuel]].map(([n, k]) => [n, fmt(k.mass, 2), fmt(k.volume * 1e3, 2), kd('Lmm', k.length, U.l === 'in' ? 1 : 0)])) : '');
    ch.innerHTML = d.checks.length ? mx.table(['Limit', 'Result', 'Value', 'Allowed'], d.checks.map(c => [H(c.name), '<span class="st-pill">' + (c.status === 'pass' ? GL.pass + 'Pass' : c.status === 'fail' ? GL.fail + 'Fail' : GL.warn + 'NOT CHECKED') + '</span>', c.value == null ? '<span class="hint" style="padding:0">' + H(c.note) + '</span>' : fmt(c.value, 2) + ' ' + H(c.unit), [c.min == null ? '' : 'from ' + sig(c.min, 4), c.max == null ? '' : 'to ' + sig(c.max, 4)].filter(Boolean).join(' ')])) : '';
    const x = d.t, de = d.descent, xe = de ? de.t[de.t.length - 1] : x[x.length - 1];
    const one = (id, c, y, f, o2) => C.chart(q(id), Object.assign({ h: 130, series: [{ n: '', c, x, y: y.map(f) }], xlo: x[0], xhi: x[x.length - 1], dec: id === '#ch-fm' ? 2 : 0, right: 24, zero: 1, tipTitle: v => 't ' + fmt(v, 1) + ' s' }, o2 || {}));
    C.chart(q('#ch-fa'), { h: 130, series: [{ n: '', c: '--s1', x: de ? x.concat(de.t) : x, y: de ? d.altitude.concat(de.altitude) : d.altitude }], xlo: x[0], xhi: xe, dec: 0, right: 24, zero: 1, xlab: de ? 'time, s' : '', tipTitle: v => 't ' + fmt(v, 1) + ' s' });
    one('#ch-fm', '--s2', d.mach, v => v); one('#ch-fq', '--s3', d.q, v => v / 1e3); one('#ch-fac', '--s4', d.acceleration, v => v); one('#ch-fsm', '--s1', d.margin, v => v, { xlab: 'time, s', dec: 1 }); one('#ch-ft', '--s4', d.thrust, v => KIND.F.to(v), { xlab: 'time, s' });
  };
  ST.vehicle.best = function () {
    const o = q('#optOut'); if (!o) return; const t = A.tk.flight_apogee; if (!t || !t.busy && !t.err && !t.d) { o.innerHTML = ''; return; }
    if (t.busy) { o.innerHTML = emptyMsg('Flying engines, about a minute'); return; } if (t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
    const d = t.d; if (!d) return; if (!d.best) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>No engine in these ranges flies within the limits.</span></div>'; return; }
    const n = d.now.error ? {} : d.now, f = (v, dp) => (v == null ? '-' : fmt(v, dp)), cur_ = v => getPath(O.cfg || engine.cfg, v.path) / v.scale, atEnd = v => Math.min(v.best - v.low, v.high - v.best) < 0.01 * (v.high - v.low);
    o.innerHTML = mx.table(['', 'This design', 'Best'], d.variables.map(v => [H(v.label) + (v.unit ? ', ' + H(v.unit) : ''), f(cur_(v), 2), f(v.best, 2) + (atEnd(v) ? ', end of range' : '')]).concat([['Apogee, m', f(n.apogee_m, 0), f(d.best.apogee_m, 0)], ['Burn time, s', f(n.flight_burn_s, 1), f(d.best.flight_burn_s, 1)], ['Lift-off mass, kg', f(n.liftoff_mass_kg, 1), f(d.best.liftoff_mass_kg, 1)], ['Speed off the rail, m/s', f(n.rail_exit_m_s, 1), f(d.best.rail_exit_m_s, 1)], ['Exit p over separation p on the pad', '-', f(d.best.pe_over_psep, 2)]]))
      + (d.now.error ? '<div class="hint">This design: ' + H(d.now.error) + '</div>' : '') + (d.study.info.stopped_by ? '<div class="hint">Stopped by ' + H(d.study.info.stopped_by) + '. This is the best engine so far.</div>' : '') + '<div class="act"><button class="bt sm" id="vehUse">Use this engine</button><span class="hint">' + d.n + ' engines flown, 3-DOF, <span class="tag uv">UNVALIDATED</span></span></div>';
  };

  ST.vehicle.spread = function () {
    const o = q('#sprOut'); if (!o) return; const t = spreadRun(); if (!t) { o.innerHTML = '<div class="hint">Not run. Give the standard deviation of at least one input. A flight takes 1 to 4 s.</div>'; return; }
    if (t.busy) { o.innerHTML = C.progBox('flight_spread', 'Flying'); return; } if (t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
    const d = t.d; if (!d) return; const row = (k, l, dp) => (d.stats[k] ? [[l, fmt(d.stats[k].p5, dp), fmt(d.stats[k].p50, dp), fmt(d.stats[k].p95, dp), fmt(d.stats[k].std, dp)]] : []);
    o.innerHTML = (S.ran !== sprKey() ? '<div class="banner stl">' + GL.stale + '<span>The inputs changed after these flights. Press Fly the spread again.</span></div>' : '')
      + mx.table(['', '5 % are below', 'Half are below', '95 % are below', 'Standard deviation'], [].concat(row('apogee_m', 'Apogee, m', 0), row('max_mach', 'Maximum Mach number', 2), row('rail_exit_speed', 'Speed leaving the rail, m/s', 1), row('static_margin_min', 'Smallest static margin to burnout, calibres', 2), row('landing_speed', 'Landing speed, m/s', 1), row('landing_distance_m', 'Landing distance, m', 0)))
      + '<div class="hint">Landing ellipse of two standard deviations: ' + fmt(2 * d.ellipse.a, 0) + ' by ' + fmt(2 * d.ellipse.b, 0) + ' m, centre ' + fmt(Math.hypot(d.ellipse.east, d.ellipse.north), 0) + ' m from the pad. It holds 86 % of landings that are spread normally.</div>'
      + (d.ok < d.n ? '<div class="banner bad">' + GL.fail + '<span>' + (d.n - d.ok) + ' of ' + d.n + ' flights did not work out and are not in the table: ' + H(d.failures.join('. ')) + '</span></div>' : '')
      + '<div class="hint">' + d.ok + ' flights, <span class="tag uv">UNVALIDATED</span>. The table holds the spread of your inputs. The error of the model comes on top.</div>' + (d.dropped ? '<div class="hint">The landing points are those of the top stage. The map leaves out the ' + d.dropped + ' dropped.</div>' : '') + mx.flags(d.flags);
  };

  const refreshState = () => { keep(); C.pageRefresh(true); };
  document.addEventListener('input', e => {
    const el = e.target, D = el.dataset || {}; if (!A.fl || !A.fl.cfg || el.type === 'checkbox' || el.tagName === 'SELECT') return;
    if (D.fl) { const blank = D.null && !el.value.trim(), v = blank ? null : C.si(num(el.value), D.u); if (!blank && !isNum(v)) { el.classList.add('bad'); return; } el.classList.remove('bad'); if (D.fl.startsWith('checks.') && !A.fl.cfg.checks) A.fl.cfg.checks = {}; setPath(A.fl.cfg, D.fl, v); const m = q('#vehMsg'); if (m) m.textContent = ''; }
    else if (D.fe) { if (D.fe === 'rows') E.rows = el.value; else { const v = num(el.value); if (!isNum(v)) { el.classList.add('bad'); return; } el.classList.remove('bad'); E[D.fe] = v; } }
    else if (D.fs) { const blank = !el.value.trim(), v = num(el.value); if (D.fs === 'n' ? !(Number.isInteger(v) && v >= 10 && v <= 1000) : !blank && !(v > 0)) S.bad[D.fs] = el.value; else delete S.bad[D.fs];
      el.classList.toggle('bad', D.fs in S.bad); q('#sprMsg').textContent = sprOff(); const b = q('#vehSpr'); if (b) b.disabled = !!sprOff(); C.branchBar(); if (D.fs in S.bad) return; if (D.fs === 'n') S.n = v; else if (blank) delete S.sd[D.fs]; else S.sd[D.fs] = C.si(v, D.u); }
    else if (D.fo) { const [k, j] = D.fo.split('.'); if (j) O[k][j] = el.value; else O[k] = el.value; }
  });
  document.addEventListener('change', e => {
    const el = e.target, D = el.dataset || {}; if (!A.fl || !A.fl.cfg) return;
    if (D.fl) { if (el.tagName === 'SELECT') { setPath(A.fl.cfg, D.fl, D.fl === 'allow_transonic' ? el.value === 'true' : el.value); redraw(); } refreshState(); }
    else if (D.fe) { if (D.fe === 'mode') { E.mode = el.value; redraw(); } else if (D.fe === 'size') { E.size = el.checked; redraw(); } refreshState(); }
    else if (D.fs) { refreshState(); ST.vehicle.spread(); }
    else if (D.fo && el.type === 'checkbox') O[D.fo.split('.')[0]].on = el.checked;
    else if (el.id === 'vehFile' && el.files[0]) openFile(el.files[0]);
  });
  const openFile = async f => {
    const m = q('#vehMsg'); m.textContent = 'Reading ' + f.name;
    try {
      const b = new Uint8Array(await f.arrayBuffer()); let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
      const r = await api('POST', '/api/upload/vehicle', { name: f.name, data: btoa(s), flight: A.fl.cfg });
      A.fl = { cfg: r.config, ex: A.fl.ex, name: r.name + ', from ' + r.source, notes: r.notes }; if (r.whole) E.mode = 'table'; delete A.tk.flight; delete A.tk.flight_spread; C.log('Vehicle file ' + f.name + ' opened.', 'k'); redraw(); refreshState(); m.textContent = '';
    } catch (x) { m.textContent = ''; A.fl.notes = []; A.fl.err = x.message; C.log('Vehicle file ' + f.name + ': ' + x.message, 'e'); redraw(); }
    const i = q('#vehFile'); if (i) i.value = '';
  };
  const lowerStage = c => {                    // a copy of the top stage's engine and tanks below it, for the user to edit
    const L = (c.boosters || []).reduce((s, b) => s + b.sections.reduce((a, x) => a + x.length, 0), c.body.nose_length + c.body.body_length + (c.body.sections || []).reduce((a, x) => a + x.length, 0)), secs = (c.boosters || []).concat([{ sections: c.body.sections || [] }]).flatMap(b => b.sections), r = secs.length ? secs[secs.length - 1].radius : c.body.radius, len = 2;
    const tank = (k, x) => k ? Object.assign({}, k, { x_outlet: x }) : k;
    return { name: 'lower stage', sections: [{ length: len, radius: r }], fins: c.fins ? [Object.assign({}, c.fins)] : [], dry: [{ name: 'structure', mass: 12, x_cg: L + 1.2, i_axial: 0.05, i_transverse: 4 }], ox_tank: tank(c.ox_tank, L + 0.9), fuel_tank: tank(c.fuel_tank, L + 1.7), grain: c.grain || null, engine: Object.assign({}, c.engine, { nozzle_station: L + len, history: null }), separation_delay: 0.5, ignition_delay: 0.5, recovery: [] };
  };
  const fly = () => { A.flRan = keyOf(); delete A.tk.flight; C.task('flight', 'flight', params(), { run: true, label: 'Flight to apogee', stage: 'vehicle' }); ST.vehicle.out(); C.pageRefresh(true); };
  const flySpread = () => {
    const m = q('#sprMsg'); if (sprOff()) { if (m) m.textContent = sprOff(); return; } if (!Object.keys(S.sd).length) { if (m) m.textContent = 'Give the standard deviation of at least one input.'; return; }
    S.ran = sprKey(); delete A.tk.flight_spread; C.task('flight_spread', 'flight_spread', Object.assign(params(), { sd: Object.assign({}, S.sd), n: S.n }), { run: true, label: 'Spread of the flight', stage: 'vehicle' }); ST.vehicle.spread(); C.pageRefresh(true);
  };
  const example = () => { ls.set('CaeVehicle', 'null'); A.fl = { cfg: clone(A.fl.ex), ex: A.fl.ex, name: EX, notes: [] }; Object.assign(E, ENG0); S.sd = {}; S.bad = {}; S.n = 50; delete A.tk.flight; delete A.tk.flight_spread; redraw(); C.pageRefresh(true); };
  const find = () => {
    const c = A.fl.cfg;
      const p = { flight: clone(c) }, m = q('#optMsg'); let bad = '';
      [['of', 'of'], ['pc', 'pc_bar'], ['eps', 'eps']].forEach(([k, n]) => { if (!O[k].on) return; const lo = num(O[k].lo), hi = num(O[k].hi); if (!(lo > 0 && hi > lo)) bad = 'Give a low and a higher value.'; p[n] = [lo, hi]; });
      if (!bad && !p.of && !p.pc_bar && !p.eps) bad = 'Tick at least one.'; const s = num(O.s); if (String(O.s).trim() && !(s > 0)) bad = 'Stress over density must be above zero.'; m.textContent = bad; if (bad) return; if (s > 0) p.sigma_over_rho = s;
      O.cfg = clone(engine.cfg); delete A.tk.flight_apogee; C.task('flight_apogee', 'flight_apogee', p, { run: true, label: 'Engine for the highest apogee', stage: 'vehicle' }); ST.vehicle.best();
  };
  document.addEventListener('click', e => {
    const hit = s => e.target.closest(s); if (hit('#vehOn,[data-vehon]')) setOn(true); if (hit('#vehOff')) setOn(false); if (!A.fl || !A.fl.cfg) return; const c = A.fl.cfg;
    if (hit('#vehOpen')) q('#vehFile').click();
    if (hit('#vehSave')) { saveText(JSON.stringify(c, null, 2), String(c.name || 'vehicle').replace(/[^\w.-]+/g, '_') + '.json', 'application/json'); C.log(E.mode === 'table' ? 'Vehicle saved. Open it again here, or fly it with bsep flight.' : 'Vehicle saved with the engine and tanks of the vehicle table. The design engine is not in the file: give it to bsep flight with --engine.', 'k'); }
    if (hit('#vehEx')) { example(); return; }
    if (hit('#vehAddM')) { c.dry.push({ name: 'added mass', mass: 1, x_cg: +(c.body.nose_length + c.body.body_length / 2).toPrecision(3), i_axial: 0, i_transverse: 0 }); redraw(); refreshState(); }
    if (hit('#vehAddP')) { c.recovery = c.recovery || []; c.recovery.push(c.recovery.length ? { name: 'main', diameter: 2.5, cd: 0.8, event: 'altitude', altitude: 300, delay: 0, opening_factor: 1 } : { name: 'drogue', diameter: 0.6, cd: 0.8, event: 'apogee', altitude: 0, delay: 0, opening_factor: 1 }); redraw(); refreshState(); }
    if (hit('#vehAddS')) { c.boosters = c.boosters || []; c.boosters.push(lowerStage(c)); redraw(); refreshState(); }
    const rm = hit('[data-flrm]'); if (rm) { const p = rm.dataset.flrm.split('.'), i = +p.pop(); getPath(c, p.join('.')).splice(i, 1); redraw(); refreshState(); }
    if (hit('#vehFly')) fly(); if (hit('#vehOpt')) find(); if (hit('#vehSpr')) flySpread();
    if (hit('#vehUse')) { const d = A.tk.flight_apogee.d, ch = {}; d.variables.forEach(v => { ch[v.path] = +(v.best * v.scale).toPrecision(5); }); C.usePatchChecked(ch, 'Engine for the highest apogee', 'Vehicle stage'); }
  });

  /* ---------- the branches ---------- */
  const on = () => A.vehicleOn, first = { label: 'Switch the vehicle on', run: () => setOn(true) }, busy = id => () => !!(A.tk[id] && A.tk[id].busy), ready = () => (A.fl && A.fl.cfg ? '' : 'Loading'), D = () => { const t = on() && A.tk.flight; return t && t.d && A.flRan === keyOf() ? t.d : null; };
  const flown = label => C.actOr(on, first, { label, doing: 'Flying', run: fly, busy: busy('flight'), off: ready });
  const vs = () => { const v = on() && C.vehicleState(); return v && ['fail', 'stale', 'running', 'warn', 'pass'].includes(v.status) ? [v.status, v.why] : null; };
  C.branch('10.1', { act: C.actOr(on, first, { label: 'Open a vehicle file', run: () => q('#vehFile').click(), off: ready }), key: () => (on() && A.fl && A.fl.cfg ? fmt((A.fl.cfg.dry || []).reduce((a, x) => a + x.mass, 0), 1) + ' kg dry' : ''), st: () => { const l = on() && A.fl && A.fl.cfg ? outside(A.fl.cfg) : []; return l.length ? ['fail', l[0]] : null; } });
  C.branch('10.2', { act: flown('Fly'), key: () => { const d = D(); return d ? fmt(d.summary.apogee_m, 0) + ' m' : ''; }, st: () => { const t = on() && flightRun(); return !t ? null : t.busy ? ['running', 'Flying'] : t.err ? ['fail', t.err] : D() ? null : ['stale', 'Inputs changed after this flight']; } });
  C.branch('10.3', { act: flown('Fly with this engine'), key: () => (on() ? (SRC.find(s => s[0] === E.mode) || [])[1].split(',')[0].toLowerCase() : '') });
  C.branch('10.4', { act: flown('Check the limits'), key: () => { const n = on() && A.fl && A.fl.cfg ? Object.values(A.fl.cfg.checks || {}).filter(isNum).length : 0; return n ? n + ' set' : ''; }, st: vs });
  C.branch('10.5', { act: Object.assign(C.actOr(on, first, { label: 'Find the engine', doing: 'Flying', run: find, busy: busy('flight_apogee'), off: ready }), { cancel: () => engine.cancel('flight_apogee') }), key: () => { const t = on() && A.tk.flight_apogee, b = t && t.d && t.d.best; return b ? fmt(b.apogee_m, 0) + ' m' : ''; } });
  C.branch('10.6', { act: Object.assign(C.actOr(on, first, { label: 'Fly the spread', doing: 'Flying', run: flySpread, busy: busy('flight_spread'), off: () => ready() || sprOff() || (Object.keys(S.sd).length ? '' : 'Give the standard deviation of at least one input') }), { cancel: () => engine.cancel('flight_spread') }),
    key: () => { const d = sprNow(); return d ? fmt(d.stats.apogee_m.p5, 0) + ' to ' + fmt(d.stats.apogee_m.p95, 0) + ' m' : ''; }, st: () => { const t = on() && spreadRun(); return !t ? null : t.busy ? ['running', 'Flying'] : t.err ? ['fail', t.err] : S.ran !== sprKey() ? ['stale', 'Inputs changed after these flights'] : t.d.ok < t.d.n ? ['warn', t.d.n - t.d.ok + ' flights did not work out'] : null; } });
})(CAE);
