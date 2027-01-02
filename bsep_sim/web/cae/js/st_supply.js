// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Fittings, manifolds and turns card of the Feed page: the losses between the delivery point and the chamber that the jacket and injector drops
   leave out (bsep_sim/engine/supply.py, docs/models/supply-losses.md). Kept in feed.path_fuel and feed.path_ox. A blank one is listed as not included. */
(function (C) {
  const { q, H, SY, A, card } = C, mx = C.mx, { kn } = C.fsKit, SIDES = () => [['fuel', mx.prop().fuelName], ['ox', mx.prop().oxName]];
  const KIND_ = { '': 'Not entered', exit: 'Exit, K 1', entrance: 'Entrance, K 0.5', elbow_90: '90° elbow, K 0.9', elbow_90_medium: '90° elbow medium, K 0.75', elbow_90_long: '90° elbow long, K 0.6', elbow_45: '45° elbow, K 0.42', tee: 'Tee, K 1.8', K: 'Own K', dp: 'Measured drop' };
  const TURN = ['turn_in', 'pass_turn', 'turn_out'];
  const saved = s => ((engine.cfg.feed || {})['path_' + s]) || {};
  const how = v => (!v ? '' : v.fitting || (v.K != null ? 'K' : v.dp != null ? 'dp' : ''));
  /* what is typed so far, kept until it is complete. It starts again when the design changes under it */
  const sig_ = v => JSON.stringify(v || null), draft = (s, k) => { const D = A.supply = A.supply || {}, id = s + '.' + k, v = saved(s)[k]; if (!D[id] || D[id].from !== sig_(v)) D[id] = { from: sig_(v), v: Object.assign({ how: how(v) }, v) }; return D[id].v; };
  const fields = (k, h) => (!h ? [] : (h === 'dp' ? [['dp', 'drop', 'P'], ['mdot_ref', 'at', 'M']] : (h === 'K' ? [['K', 'K', '']] : []).concat([['bore', 'bore', 'Lmm', TURN.includes(k)], ['paths', 'side by side', '']])).concat(h === 'K' || h === 'dp' ? [['source', 'source', 'text']] : []));
  /* the entered loss as the config wants it, null when blank, or a message on what is missing */
  const build = (s, k) => {
    const d = draft(s, k), f = fields(k, d.how); if (!d.how) return null; const o = d.how === 'K' || d.how === 'dp' ? {} : { fitting: d.how };
    const gap = f.filter(x => !x[3] && x[0] !== 'paths' && (d[x[0]] == null || d[x[0]] === '')).map(x => (x[0] === 'mdot_ref' ? 'its flow' : x[1])); if (gap.length) return 'enter ' + gap.join(' and '); f.forEach(x => { if (d[x[0]] != null && d[x[0]] !== '') o[x[0]] = d[x[0]]; }); return o;
  };
  const input = (s, k, f) => { const v = draft(s, k)[f[0]], text = f[2] === 'text'; return '<span>' + f[1] + ' <input class="txt" style="width:' + (text ? 150 : 56) + 'px' + (text ? '' : ';text-align:right') + '" data-sup="' + s + '.' + k + '.' + f[0] + '" data-k="' + f[2] + '" value="' + (v == null ? '' : text ? H(v) : +kn(f[2]).to(v).toPrecision(5)) + '" placeholder="' + (f[3] ? 'channel' : f[0] === 'paths' ? '1' : '') + '" aria-label="' + H(k + ' ' + f[1]) + '">' + (text ? '' : ' ' + kn(f[2]).u()) + '</span>'; };
  C.supplyBudget = s => { const t2 = T2(), t1 = T1(); return ((t2 && t2.feed_budget) || (t1 && t1.feed && t1.feed.budget) || {})[s] || null; };
  C.supplyLeft = b => {
    if (!b || !b.missing.length) return ''; const D = { 'Line loss: ': 'Line loss not checked: ', 'Boiling: ': 'Not checked: ', 'No density: ': 'Not checked: ' }, key = x => Object.keys(D).find(k => x.startsWith(k)), out = b.missing.filter(x => !key(x)), doubt = b.missing.filter(key);
    return (out.length ? 'Not included: ' + out.map(x => x[0].toLowerCase() + x.slice(1)).join(', ') + '. The real pressure needed is higher. ' : '') + doubt.map(x => D[key(x)] + x.slice(key(x).length) + '.').join(' ');
  };
  const drop = r => (r && r.included ? kd('P', r.dp, 2) : 'not included');
  const M = C.supplyCard = {
    html: () => card('sec-supply', 'supply-losses', 'Fittings, manifolds and turns', 'losses between the delivery point and the chamber', '<div id="supIn"></div>'),
    draw(all) {
      const b = q('#supIn'), f = T1() && T1().feed, a = document.activeElement; if (!b || !T1()) return; if (!f || !f.fuel) { b.innerHTML = '<div class="hint">Enter the injector first. These losses are added to the pressure that it needs.</div>'; return; }
      if (!all && a && a.closest('#supIn') && a.tagName === 'INPUT') {      /* someone is typing: only the results change */
        SIDES().forEach(([s]) => { const bud = C.supplyBudget(s); f[s].parts.forEach(([k]) => { const c = q('#supIn [data-supdp="' + s + '.' + k + '"]'), r = bud && bud.rows.find(x => x.key === k); if (c) c.textContent = drop(r); }); }); return;
      }
      b.innerHTML = '<div class="two">' + SIDES().map(([s, name]) => {
        const bud = C.supplyBudget(s), row = k => (bud ? bud.rows.find(r => r.key === k) : null), sum = bud && bud.rows.find(r => r.key === 'ring');
        return '<div><div class="sub2">' + name + ' side</div><table class="q mt"><tr class="gh"><th>Loss</th><th class="n">' + SY.dp + ' ' + ku('P') + '</th></tr>' + f[s].parts.map(([k, label]) => {
          const d = draft(s, k), m = build(s, k), r = row(k), bad = typeof m === 'string';
          return '<tr><td class="sy">' + H(label) + '<div class="fsin"><span><select data-sup="' + s + '.' + k + '.how" aria-label="' + H(label) + '">' + Object.keys(KIND_).map(x => '<option value="' + x + '"' + (x === d.how ? ' selected' : '') + '>' + KIND_[x] + '</option>').join('') + '</select></span>' + fields(k, d.how).map(x => input(s, k, x)).join('') + (bad ? '<span class="g need">' + m + '</span>' : '') + '</div></td><td class="n" data-supdp="' + s + '.' + k + '">' + drop(r) + '</td></tr>';
        }).join('') + (sum ? '<tr><td class="sy">Ring manifolds and turns<div class="hint">from the manifold block of the jacket</div></td><td class="n">' + kd('P', sum.dp, 2) + '</td></tr>' : '') + '</table></div>';
      }).join('') + '</div><div class="hint">A blank loss is not taken as zero: it is listed as not included and the supply pressure reads not checked.</div>';
    }
  };
  document.addEventListener('change', e => {
    const p = e.target.dataset && e.target.dataset.sup; if (!p) return; const [s, k, f] = p.split('.'), d = draft(s, k), v = e.target.value.trim();
    if (f === 'how') d.how = v; else if (f === 'source') d.source = v; else { const x = num(v), ok = v === '' || (isNum(x) && (f === 'K' || f === 'dp' ? x >= 0 : x > 0) && (f !== 'paths' || Number.isInteger(x))); e.target.classList.toggle('bad', !ok); if (!ok) return; d[f] = v === '' ? null : kn(e.target.dataset.k).from(x); }
    const out = {}; T1().feed[s].parts.forEach(([key]) => { const m = build(s, key); out[key] = m && typeof m === 'object' ? m : saved(s)[key] && typeof m === 'string' ? saved(s)[key] : null; if (!out[key]) delete out[key]; });
    if (JSON.stringify(out) !== JSON.stringify(Object.fromEntries(Object.entries(saved(s)).filter(x => x[1])))) { engine.edit('feed.path_' + s, Object.keys(out).length ? out : null); C.noteChange(); }
    T1().feed[s].parts.forEach(([key]) => { const o = A.supply[s + '.' + key]; if (o) o.from = sig_(saved(s)[key]); });
    const typing = f !== 'how'; setTimeout(() => { const a = document.activeElement, id = a && a.dataset && a.dataset.sup; M.draw(true); const el = typing && id && q('#supIn [data-sup="' + id + '"]'); if (el) el.focus(); }, 0);
  });
  C.branch('7.1/loss', { act: { label: 'See the pressure budget', run: () => C.openNode('7.1') }, about: () => 'Fittings, manifolds and turns between the delivery point and the chamber', st: () => { const n = ['fuel', 'ox'].map(C.supplyBudget).filter(Boolean).map(C.supplyLeft).filter(Boolean); return n.length ? ['warn', n[0]] : null; },
    key: () => { const b = ['fuel', 'ox'].map(C.supplyBudget).filter(Boolean), n = b.reduce((a, x) => a + x.missing.length, 0); return !b.length ? '' : n ? n + ' not included' : 'all included'; } });
  document.addEventListener('click', e => { if (e.target.closest('[data-supgo]')) C.gotoStage('feed', 'sec-supply'); });
})(CAE);
