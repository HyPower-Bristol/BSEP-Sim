// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the outer edge of a wall layer in the section view, a distance d along the normal outside the gas-side contour. Drawn thicker than it is, a
   layer can be thicker than the radius of the throat arc: the normals then cross and the edge folds into a point. Here the edge is what a disc of radius d
   covers when it runs along the contour, and a ball of radius ball rolled over it from outside rounds the hollow at the throat.
   Pure, tested in node (tests/test_section_offset.py). x: rising stations, r: radius, d: distance at each station. Returns the radius of the edge at x. */
(function (root) {
  const sweep = (x, r, d, sign) => x.map((xi, i) => {
    let best = sign > 0 ? -Infinity : Infinity;
    const take = j => { const dx = x[j] - xi, dj = d[j]; if (Math.abs(dx) > dj) return false; const v = r[j] + sign * Math.sqrt(dj * dj - dx * dx); best = sign > 0 ? Math.max(best, v) : Math.min(best, v); return true; };
    const top = Math.max(...d); for (let j = i; j < x.length && x[j] - xi <= top; j++) take(j); for (let j = i - 1; j >= 0 && xi - x[j] <= top; j--) take(j); return best;
  });
  const edge = (x, r, d, ball) => {
    if (!d.some(v => v > 0)) return r.slice(); const o = sweep(x, r, d, 1); if (!(ball > 0)) return o;
    /* the ends run on straight for one ball, so that the ball does not tip over them */
    const n = x.length, h = (x[n - 1] - x[0]) / (n - 1), k = Math.ceil(2 * ball / h), X = [], R = []; for (let i = k; i > 0; i--) { X.push(x[0] - i * h); R.push(o[0]); } X.push(...x); R.push(...o); for (let i = 1; i <= k; i++) { X.push(x[n - 1] + i * h); R.push(o[n - 1]); }
    const b = X.map(() => ball), c = sweep(X, sweep(X, R, b, 1), b, -1).slice(k, k + n); return c.map((v, i) => Math.max(v, o[i]));
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = { edge }; else root.WALL_EDGE = edge;
})(typeof window !== 'undefined' ? window : globalThis);
