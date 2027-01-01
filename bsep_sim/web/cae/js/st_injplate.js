// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: stress of the injector face plate and the propellant dome under feed pressure (injector/plate.py, task injector_plate), a branch of the Injector
   stage. The sizes are input rows of structures.injector_plate and structures.injector_dome. The verdicts are the rows of the check list on the Structure page. */
(function (C) {
  const { q, H, A, GL, cv } = C, OP = C.OPTS, mx = C.mx, P = 'injector_plate', D = 'injector_dome', NAME = { [P]: 'Face plate', [D]: 'Propellant dome' }, STEEL = 'IN718_wrought_Haynes';
  const block = k => ((engine.cfg || {}).structures || {})[k] || null, any = () => !!(block(P) || block(D)), data = () => (any() ? C.taskData('injplate') : null);
  const put = (k, v) => engine.edit(engine.cfg.structures ? { ['structures.' + k]: v } : { structures: Object.assign(C.structStart(), { [k]: v }) });

  /* ---- input rows ---- */
  const num = (key, k, lab, f, o) => Object.assign({ k: key, lab, path: 'structures.' + k + '.' + f, kind: 'Lmm', dp: 3, noVar: 1, wk: 'injector-plate', hide: () => !block(k) }, o);
  const pick = (key, k, lab, f, blank, opts) => { const id = 'inj' + key; OP.sets[id] = v => put(k, Object.assign({}, block(k), { [f]: v || null }));
    return { k: key, lab, wk: 'injector-plate', vkey: 'structures.' + k + '.' + f, hide: () => !block(k), html: () => OP.sel(id, block(k)[f] || '', [['', blank]].concat(opts())), stateFn: () => 'fixed' }; };
  const mats = () => (A.materials || []).map(m => [m.name, C.matName(m.name)]), sides = () => [['ox', mx.prop().oxName], ['fuel', mx.prop().fuelName]];
  C.plateRows = [
    num('ip_a', P, 'Plate radius', 'radius'), num('ip_t', P, 'Plate thickness', 'thickness'), num('ip_T', P, 'Plate temperature', 'T', { kind: 'T', opt: 1 }), pick('ip_m', P, 'Plate material', 'material', 'not given', mats),
    pick('ip_e', P, 'Plate edge', 'edge', 'the worse one', () => [['clamped', 'Clamped'], ['simple', 'Simply held']]), num('ip_l', P, 'Metal between the holes', 'ligament_efficiency', { kind: '', opt: 1, ph: 'from layout' }), pick('ip_b', P, 'Behind the plate', 'behind', 'higher pressure', sides),
    num('id_a', D, 'Dome inner radius', 'radius'), num('id_t', D, 'Dome wall', 'thickness'), num('id_h', D, 'Dome inner height', 'height', { opt: 1, ph: 'flat' }), num('id_T', D, 'Dome temperature', 'T', { kind: 'T', opt: 1 }), pick('id_m', D, 'Dome material', 'material', 'not given', mats), pick('id_b', D, 'In the dome', 'behind', 'higher pressure', sides)];
  C.syncInjRows();

  /* ---- start values, one undoable edit each ---- */
  const add = k => { const g = (C.T1_() || {}).geometry || {}, l = (engine.cfg.injector || {}).layout || {}, r = +((g.r_c || 0.03).toPrecision(3));
    put(k, k === P ? { radius: r, thickness: l.plate_thickness || +(r / 4).toPrecision(2), material: STEEL } : { radius: r, thickness: +(r / 15).toPrecision(2), height: r, T: 293.15, material: STEEL, behind: 'ox' }); C.noteChange();
    C.log(NAME[k] + ' added with start values. Replace them with your own.' + (k === P ? ' The plate reads NOT CHECKED until you give its temperature.' : ''), 'k'); };
  const drop = k => { put(k, null); C.noteChange(); };
  /* the thickness that both parts need, up to the next 0.1 mm */
  const short = () => { const d = data(); return d ? Object.keys(d.parts).filter(k => d.parts[k].needed > d.parts[k].thickness) : []; };
  const thicken = () => { const d = data(), e = {}; short().forEach(k => { e['structures.' + k + '.thickness'] = +(Math.ceil(d.parts[k].needed * 1e4 + 1e-6) / 1e4).toFixed(4); }); engine.edit(e); C.noteChange(); C.log('Thickness set to what proof and burst need (one undoable edit).', 'k'); };

  /* ---- the page ---- */
  const th = m => (m == null ? '-' : kd('Lmm', m, U.l === 'mm' ? 2 : 4));      /* a hundredth of an inch is too coarse for a wall */
  const share = m => 1 / (1 + m), tone = m => (m < 0 ? '--crit' : '--a-injector');
  /* both parts to scale on one axis, coloured by what they use of their strength. A plate without a result is grey */
  const section = d => {
    const f = block(P), o = block(D), a = Math.max(f ? f.radius : 0, o ? o.radius + o.thickness : 0), up = o ? (o.height || 0) + o.thickness : 0, dn = f ? f.thickness : 0, W = 420, s = Math.min((W - 40) / (2 * a), 190 / (up + dn)), x = v => (W / 2 + v * s).toFixed(1), gap = 14, y0 = up * s + 22, ink = cv('--ink2');
    const col = k => { const r = d && d.parts[k]; return r && r.MS != null ? cv(tone(Math.min(r.MS, r.MS_burst))) : cv('--axis'); };
    let g = '';
    if (o) { const ro = o.radius + o.thickness, b = o.height || 0, bo = b + o.thickness; g += '<path d="' + (b ? 'M' + x(-ro) + ' ' + y0 + 'A' + (ro * s).toFixed(1) + ' ' + (bo * s).toFixed(1) + ' 0 0 1 ' + x(ro) + ' ' + y0 + 'H' + x(o.radius) + 'A' + (o.radius * s).toFixed(1) + ' ' + (b * s).toFixed(1) + ' 0 0 0 ' + x(-o.radius) + ' ' + y0 + 'Z' : 'M' + x(-ro) + ' ' + y0 + 'H' + x(ro) + 'v' + (-o.thickness * s).toFixed(1) + 'H' + x(-ro) + 'Z') + '" fill="' + col(D) + '" fill-opacity=".45" stroke="' + cv('--ink') + '"/>'; }
    if (f) g += '<rect x="' + x(-f.radius) + '" y="' + (y0 + gap) + '" width="' + (2 * f.radius * s).toFixed(1) + '" height="' + (f.thickness * s).toFixed(1) + '" fill="' + col(P) + '" fill-opacity=".45" stroke="' + cv('--ink') + '"/><text x="' + W / 2 + '" y="' + (y0 + gap + f.thickness * s + 15).toFixed(1) + '" text-anchor="middle" class="tick" fill="' + ink + '">Face plate, Ø' + mx.mm(2e3 * f.radius, 1) + ', ' + th(f.thickness) + ' ' + mx.umm() + ' thick</text>';
    if (o) g += '<text x="' + W / 2 + '" y="12" text-anchor="middle" class="tick" fill="' + ink + '">Dome, inside Ø' + mx.mm(2e3 * o.radius, 1) + ', ' + th(o.thickness) + ' ' + mx.umm() + ' wall</text>';
    return '<svg viewBox="0 0 ' + W + ' ' + Math.ceil(y0 + gap + dn * s + 22) + '" role="img" aria-label="Section of the face plate and the dome, to scale" style="display:block;width:100%;max-width:' + W + 'px">' + g + '</svg>';
  };
  const MP = v => fmt(v / 1e6, 0);
  const fill = () => {
    const h = q('#iplOut'), f = q('#iplBtns'); if (!h) return;
    const btns = !any() ? '' : [P, D].map(k => '<button class="bt sm" data-ipl="' + k + '">' + (block(k) ? 'Remove the ' : 'Add a ') + NAME[k].toLowerCase() + '</button>').join(''); if (f._k !== btns) { f._k = btns; f.innerHTML = btns; }
    if (!any()) { h.innerHTML = mx.startBox('NOT CHECKED. With the size of a part this page shows', ['Stress at proof and burst pressure against the strength', 'Thickness the plate and the dome need'], '<button class="bt sm def mainact" data-ipl="' + P + '">Add a face plate</button><button class="bt sm" data-ipl="' + D + '">Add a propellant dome</button>'); return; }
    if (!C.cardShown('sec-plate')) return;
    const r = mx.auto('injplate', 'injector_plate', {}, 'Face plate and dome', 'injector'), d = r.d; if (!d || (r.t && r.t.err)) { h.innerHTML = r.t && r.t.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(C.unitText(CAE_FIX.plain(r.t.err))) + '</span></div>' : mx.note(r); return; }
    const parts = Object.entries(d.parts), good = parts.filter(([, p]) => p.MS != null), bars = good.flatMap(([k, p]) => [['proof', p.proof.stress / p.Sy, p.MS], ['burst', p.burst.stress / p.Su, p.MS_burst]].concat(p.running ? [['firing', p.running.stress / p.Sy, 0]] : []).map(([w, u, m]) => ({ n: NAME[k] + ', ' + w, v: u, max: 1, c: tone(m), text: fmt(100 * u, 0) + ' %' })));
    h.innerHTML = section(d) + '<div class="sub2">Share of the strength used</div><div id="iplBars"></div>'
      + '<div style="overflow-x:auto">' + mx.table(['Part', 'Pressure ' + ku('P') + '(g)', 'Proof MPa', 'Yield MPa', 'Burst MPa', 'Tensile MPa', 'Needs ' + mx.umm(), 'Has ' + mx.umm()], good.map(([k, p]) => ({ cls: Math.min(p.MS, p.MS_burst) < 0 ? 'sel' : '', cells: [NAME[k], kd('P', p.pressure, 1), MP(p.proof.stress), MP(p.Sy), MP(p.burst.stress), MP(p.Su), th(p.needed), th(p.thickness)] }))) + '</div>'
      + own(d).filter(x => x.why).map(x => '<div class="hint">' + H(x.name) + ': ' + x.status + ', ' + H(C.unitText(CAE_FIX.plain(x.why))) + '</div>').join('');
    C.bars(q('#iplBars'), bars);
  };
  /* the check rows of the parts the design has */
  const own = d => d.rows.filter(x => Object.keys(d.parts).some(k => x.name.startsWith(k === P ? 'Injector plate' : 'Propellant dome')));
  { const S = C.STAGE.injector, h0 = S.html, u0 = S.update;
    S.html = function () { return h0.apply(this, arguments).replace('</div><div class="side">', () => C.card('sec-plate', 'injector-plate', 'Plate and dome stress', 'feed pressure on one side, nothing on the other', '<div class="act" id="iplBtns"></div><div id="iplOut"></div>', OP.badge()) + '</div><div class="side">'); };
    S.update = function () { const r = u0.apply(this, arguments); if (engine.cfg) fill(); return r; }; }
  document.addEventListener('click', e => { const b = e.target.closest('[data-ipl]'); if (b) (block(b.dataset.ipl) ? drop : add)(b.dataset.ipl); });

  C.branch('6.13', { act: { get label() { return any() ? 'Set the thickness needed' : 'Add a face plate'; }, run: () => (any() ? thicken() : add(P)), off: () => { const d = data(); return !any() || short().length ? '' : !d ? 'Calculating' : own(d).every(x => x.status === 'PASS') ? 'Thick enough' : own(d).some(x => x.status === 'FAIL') ? 'No thickness holds this pressure' : 'Not checked'; } },
    key: () => { const d = data(), m = d ? Object.values(d.parts).filter(p => p.MS != null).map(p => Math.min(p.MS, p.MS_burst)) : []; return m.length ? fmt(100 * share(Math.min(...m)), 0) + ' % used' : ''; },
    st: () => { if (!any()) return ['warn', 'Not checked: no sizes']; const d = data(); if (!d) return null; const l = own(d), bad = l.filter(x => x.status === 'FAIL'), open = l.filter(x => x.status !== 'PASS'); return bad.length ? ['fail', bad.map(x => x.name + ', margin ' + fmt(x.value, 2)).join('. ')] : open.length ? ['warn', 'Not checked: ' + C.unitText(CAE_FIX.plain(open[0].why || open[0].name))] : ['pass', 'Holds proof and burst, unvalidated']; } });
})(CAE);
