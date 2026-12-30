// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the Test sequence card of the Feed page: purge, chill-down, start, burn, stop and purge against time, from the 'feed_sequence' task
   (bsep_sim/feed/sequence.py, docs/models/sequence.md). */
(function (C) {
  const { q, H, GL, A, cv, rTable, card } = C, mx = C.mx, { XK, at, inp } = C.fsKit, P = 'feed_system.sequence.';
  Object.assign(XK, { s: { to: v => v, from: v => v, u: () => 's' }, g: { to: v => v * 1e3, from: v => v / 1e3, u: () => 'g' }, kg: { to: v => v, from: v => v, u: () => 'kg' } });
  const COL = { ox: '--s3', fuel: '--s1', igniter: '--s4', engine: '--s2' };
  const name = s => (s === 'ox' ? mx.prop().oxName : s === 'fuel' ? mx.prop().fuelName : '');
  const tm = v => (Math.abs(v) >= 10 ? fmt(v, 1) : fmt(v, 3));
  /* bars against time. The three windows (before, start, stop) differ by a factor of 100, so each has its own scale */
  function bars(host, ev, a, b, title) {
    const E = ev.filter(e => e.end > a && e.start < b), W = Math.max(250, host.clientWidth || 300), rh = 20, m = { t: 20, b: 20 }, Ht = m.t + E.length * rh + m.b, X = v => 6 + (Math.min(Math.max(v, a), b) - a) / (b - a) * (W - 12), ink = cv('--ink'), ink2 = cv('--ink2');
    let s = '<text x="6" y="13" class="lab strong" fill="' + ink + '">' + title + '</text>';
    niceTicks(a, b, W < 320 ? 3 : 5).filter(t => t >= a && t <= b).forEach(t => { s += '<line x1="' + X(t) + '" x2="' + X(t) + '" y1="' + m.t + '" y2="' + (Ht - m.b) + '" stroke="' + cv('--grid') + '"/><text x="' + Math.min(Math.max(X(t), 12), W - 14) + '" y="' + (Ht - 6) + '" text-anchor="middle" class="tick" fill="' + ink2 + '">' + (+t.toFixed(3)) + '</text>'; });
    E.forEach((e, i) => {
      const y = m.t + i * rh, x = X(e.start), w = Math.max(3, X(e.end) - x), lab = e.name + (name(e.side) ? ', ' + name(e.side) : ''), right = x + w + 6 + lab.length * 6.2 < W;
      s += '<rect x="' + x + '" y="' + (y + 4) + '" width="' + w + '" height="' + (rh - 8) + '" fill="' + cv(COL[e.side]) + '"' + (e.bound ? ' fill-opacity=".45"' : '') + '><title>' + H(lab) + ' ' + tm(e.start) + ' to ' + tm(e.end) + ' s</title></rect>';
      s += right ? '<text x="' + (x + w + 5) + '" y="' + (y + 14) + '" class="tick" fill="' + ink + '">' + H(lab) + '</text>' : x > lab.length * 6.2 + 6 ? '<text x="' + (x - 5) + '" y="' + (y + 14) + '" text-anchor="end" class="tick" fill="' + ink + '">' + H(lab) + '</text>'
        : '<text x="' + (x + 6) + '" y="' + (y + 14) + '" class="tick" fill="' + ink + '">' + H(lab) + '</text>';
    });
    host.innerHTML = mx.svg(W, Ht, s);
  }
  const M = C.sequenceCard = {
    html: () => card('sec-sequence', 'sequence', 'Test sequence', 'purge, chill-down, start, stop and purge, seconds from the start command', '<div id="sqIn"></div><div class="act"><button class="bt sm def mainact" id="sqRun">Run the sequence</button></div><div class="two" id="sqCh" hidden><div id="sq-a"></div><div id="sq-b"></div><div id="sq-c"></div></div><div id="sqOut"></div>'),
    draw() {
      const i = q('#sqIn'), o = q('#sqOut'), ch = q('#sqCh'), b = q('#sqRun'); if (!i) return; const fs = engine.cfg.feed_system, g = fs && fs.sequence, t = A.tk['feed-sequence'], a = document.activeElement; C.needCard('sec-sequence', !fs); if (!C.cardShown('sec-sequence')) return;
      const off = h => { i.innerHTML = h; o.innerHTML = ''; ch.hidden = b.hidden = true; };
      if (!fs) return off(C.needFeed('sec-sequence')); const box = (lead, b_) => off(mx.startBox(lead, ['Purge, chill-down, start, stop and purge against time', 'Shortest chill-down and the propellant it takes', 'Which propellant arrives first'], b_));
      if (!fs.start) return box('With valve times this page shows', '<button class="bt sm def mainact" data-fs="times">Add valve times</button>');
      if (!g) return box('With a sequence in the design this page shows', '<button class="bt sm def mainact" id="sqAdd">Add a sequence</button>');
      b.hidden = false; const c = g.chill;
      if (!(a && a.closest('#sqIn') && a.dataset.fp)) {
        const F = P + 'purge_fuel.', O = P + 'purge_ox.', row = (l, f, k) => [l, g.purge_fuel ? inp(F + f, k) : '-', g.purge_ox ? inp(O + f, k) : '-'];
        i.innerHTML = '<div class="act"><label>Hold before the start ' + inp(P + 'hold', 's') + '</label><label>Stop command at ' + inp(P + 'burn', 's') + '</label></div><div class="two"><div>'
          + (c ? mx.table(['Chill-down, ' + name('ox'), ''], [['Line pressure', inp(P + 'chill.p', 'P')], ['Vent area', inp(P + 'chill.vent_cda', 'mm2')], ['Pipe wall', inp(P + 'chill.wall', 'Lmm', { opt: 1, ph: 'none' })], ['Planned time', inp(P + 'chill.time', 's', { opt: 1, ph: 'none' })]].concat((c.metal || []).map((m, j) => [H(m.name || 'Metal') + ', mass', inp(P + 'chill.metal.' + j + '.mass', 'kg')]))) : '<div class="hint">No chill-down entered</div>')
          + '</div><div>' + mx.table(['Purge', name('fuel'), name('ox')], [row('Supply', 'p', 'P'), row('Area', 'cda', 'mm2'), row('Line volumes', 'volumes', '')]) + '</div></div>';
      }
      ch.hidden = !(t && t.d && !t.busy && !t.err);
      if (t && t.busy) { o.innerHTML = C.progBox('feed_sequence', 'Sequence'); return; } if (t && t.err) { o.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
      if (!t || !t.d) { o.innerHTML = '<div class="hint">Not run. About 20 s.</div>'; return; }
      const d = t.d, e = d.events, k = d.chill, sd = d.sides;
      bars(q('#sq-a'), e.filter(x => x.end <= 0), Math.min(d.begins, -0.1), 0, 'Before the start, s'); bars(q('#sq-b'), e.filter(x => x.start >= 0 && x.start < d.burn), 0, Math.max(d.t_90 || 0, d.t_ignition) * 1.25, 'Start, s'); bars(q('#sq-c'), e.filter(x => x.start >= d.burn), d.burn, d.ends, 'Stop, s');
      o.innerHTML = (C.fresh('feed-sequence', {}) ? '' : '<div class="hint">Inputs changed since this run</div>')
        + (k && k.needed ? rTable('Chill-down', [['Shortest possible time', fmt(k.time_min, 1), 's', 'sequence-chill', 'limit'], ['Planned time', k.time == null ? 'none' : fmt(k.time, 1), 's', 'sequence-chill', k.time == null ? 'need' : 'fixed'], [name('ox') + ' used', fmt(k.use_min, 2) + ' to ' + fmt(k.use_max, 2), 'kg', 'sequence-chill'], ['Heat in the metal', fmt(k.heat / 1e3, 0), 'kJ', 'sequence-chill']]) : '')
        + mx.table(['Event', 'From, s', 'To, s'], e.map(x => [x.name + (name(x.side) ? ', ' + name(x.side) : '') + (x.bound ? ' (shortest)' : ''), tm(x.start), tm(x.end)]))
        + rTable('Start', [[(d.lead < 0 ? name('fuel') : name('ox')) + ' reaches the chamber first, by', fmt(Math.abs(d.lead) * 1e3, 0), 'ms', 'sequence'], ['Engine burns at', fmt(d.t_ignition * 1e3, 0), 'ms', 'sequence']])
        + mx.table(['Purge', name('fuel'), name('ox')], [['Air left before the start', 'air_left', v => fmt(100 * v, 1) + ' %'], ['Liquid to push out', 'liquid_left', v => fmt(v * 1e3, 0) + ' g']].map(r => [r[0]].concat(['fuel', 'ox'].map(s => (sd[s][r[1]] == null ? '-' : r[2](sd[s][r[1]]))))))
        + mx.table(['Check', 'Model', 'Check value', 'Ratio'], d.checks.map(x => ['<span title="' + H(x.method) + '">' + H(x.quantity) + '</span>', fmt(x.sim, 3) + ' s', fmt(x.hand, 3) + ' s', fmt(x.ratio, 3)])) + mx.flags(d.flags);
    }
  };
  document.addEventListener('change', e => { const f = e.target.dataset && e.target.dataset.fp; if (f && f.startsWith('feed_system.')) M.draw(); });
  const sys = () => engine.cfg.feed_system, add = async k => { try { const d = (await engine.run('feed_example', {})).system; if (k) engine.edit('feed_system.' + k, d[k]); else engine.edit('feed_system', d); C.noteChange(); C.pageRefresh(); } catch (er) { C.log(er.message, 'e'); } };
  C.addFeedPart = add;      /* a part of the demo feed system: '' for all of it, start for the valve times */
  const run = () => { C.task('feed-sequence', 'feed_sequence', {}, { run: true, label: 'Sequence', stage: 'feed' }); M.draw(); };
  document.addEventListener('click', e => { if (e.target.closest('#sqAdd')) add('sequence'); if (e.target.closest('#sqRun')) run(); });
  C.branch('7.9', { act: C.actOr(() => sys() && sys().start && sys().sequence, { get label() { return !sys() ? 'Start from the demo system' : !sys().start ? 'Add valve times' : 'Add a sequence'; }, run: () => add(!sys() ? '' : !sys().start ? 'start' : 'sequence') },
    { label: 'Run the sequence', doing: 'Running', run, busy: () => !!(A.tk['feed-sequence'] && A.tk['feed-sequence'].busy) }), key: () => { const d = sys() && C.taskData('feed-sequence'); return d && d.chill && d.chill.needed ? 'chill ' + fmt(d.chill.time_min, 0) + ' s' : ''; }, st: C.runState(['feed-sequence'], sys) });
})(CAE);
