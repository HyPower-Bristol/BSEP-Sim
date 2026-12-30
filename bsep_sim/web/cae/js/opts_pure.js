// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: pure helpers of the cooling options (no DOM; tests/test_cae_opts.py runs them in node). */
(function (root) {
  const P = {};
  P.KS_FROM_RMS = (k, sk) => 4.43 * k * Math.pow(1 + (sk || 0), 1.37);
  P.RMS_FROM_RA = ra => Math.sqrt(Math.PI / 2) * ra;
  /* the same sand-grain ks in another basis (Flack and Schultz 2010 Eq 27, Gaussian Ra), so switching the basis does not change the result */
  P.convert = (g, to) => {
    const sk = g.skewness || 0, from = g.ks != null ? 'ks' : g.k_rms != null ? 'k_rms' : 'ra';
    const ks = from === 'ks' ? g.ks : from === 'k_rms' ? P.KS_FROM_RMS(g.k_rms, sk) : P.KS_FROM_RMS(P.RMS_FROM_RA(g.ra), sk);
    const rms = ks / (4.43 * Math.pow(1 + sk, 1.37)), out = Object.assign({}, g, { ks: null, k_rms: null, ra: null });
    out[to] = to === 'ks' ? ks : to === 'k_rms' ? rms : rms / Math.sqrt(Math.PI / 2); return out;
  };
  /* "10, 25, 50" -> [0.1, 0.25, 0.5] (percent in, fractions out); null when any item is not a number */
  P.parseList = (txt, scale) => { const t = String(txt || '').trim(); if (!t) return []; const v = t.split(/[,;\s]+/).filter(Boolean).map(x => Number(x)); return v.every(x => isFinite(x) && x > 0) ? v.map(x => x * scale) : null; };
  P.finishedShade = rj => (rj && rj.finished_mm ? { x0: Math.min(rj.finished_mm[0], rj.finished_mm[1]), x1: Math.max(rj.finished_mm[0], rj.finished_mm[1]) } : null);
  P.regime = ksp => (ksp == null ? '' : ksp < 5 ? 'hydraulically smooth' : ksp < 70 ? 'transitionally rough' : 'fully rough');
  P.sci = v => (v == null || !isFinite(v) ? '-' : v === 0 ? '0' : Math.abs(v) < 1e-3 ? v.toExponential(1).replace('e-', ' e-').replace('+', '') : Number(v.toPrecision(3)).toString());
  /* peaks with the heat that spreads sideways in the wall where it could be solved, else of the run alone */
  P.faultStats = (c) => { if (!c || !c.faulty || c.faulty.T_wg_max == null) return null; const two = c.faulty.T_wall_max != null && c.others.T_wall_max != null, k = two ? 'T_wall_max' : 'T_wg_max'; return { f: c.faulty[k], o: c.others[k], d: c.faulty[k] - c.others[k] }; };

  if (typeof module !== 'undefined' && module.exports) module.exports = P; else root.CAE_OPTS = P;
})(typeof window !== 'undefined' ? window : globalThis);
