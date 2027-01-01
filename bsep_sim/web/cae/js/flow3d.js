// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the two 3-D pictures of Results > CFD videos, drawn on the graphics card into a canvas that cfd_video.js puts in its frame: the nozzle and its jet
   with a quarter cut away, and the fuel manifold as glass with the streamlines as lit tubes. Both in parallel projection: [right, up, towards the viewer]. */
(function (C) {
  const TAU = 2 * Math.PI, VS = 'attribute vec3 aP;attribute vec3 aN;attribute vec2 aA;uniform mat3 uR;uniform vec3 uC;uniform vec3 uS;uniform vec2 uO;varying vec3 vN;varying vec2 vA;'
    + 'void main(){vec3 p=uR*(aP-uC);vN=uR*aN;vA=aA;gl_Position=vec4(p.xy*uS.xy+uO,-p.z*uS.z,1.0);}';
  const LIGHT = 'vec3 n=normalize(vN);if(n.z<0.0)n=-n;float d=max(dot(n,normalize(vec3(-0.4,0.65,0.65))),0.0),f=max(dot(n,normalize(vec3(0.7,-0.1,0.5))),0.0),up=0.5+0.5*n.y;'
    + 'float h=pow(max(dot(n,normalize(vec3(-0.22,0.36,0.91))),0.0),HARD),rim=pow(1.0-n.z,3.0);';
  const FS = {
    /* turned metal */
    metal: LIGHT.replace('HARD', '42.0') + 'vec3 c=uB*(0.20+0.22*up+0.66*d+0.16*f)+vec3(0.50,0.46,0.42)*h+vec3(0.16,0.19,0.24)*rim;gl_FragColor=vec4(c,1.0);',
    /* a cut face: the picture of the field on it */
    face: 'gl_FragColor=texture2D(uT,vA);',
    /* the outer side of the jet: the colour of the field there (row 0 of the table), lit softly. vA.y: how much is left of it */
    skin: LIGHT.replace('HARD', '20.0') + 'vec3 c=texture2D(uT,vec2(vA.x,0.5)).rgb*(0.62+0.25*up+0.6*d)+0.07*h;gl_FragColor=vec4(c*vA.y,vA.y);',
    /* glass: seen best where it is edge on */
    glass: 'vec3 n=normalize(vN);float e=pow(1.0-abs(n.z),2.2),h=pow(max(dot(n.z<0.0?-n:n,normalize(vec3(-0.35,0.55,0.75))),0.0),60.0);float a=0.05+0.42*e;gl_FragColor=vec4(vec3(0.62,0.75,0.90)*a+0.35*h,a+0.35*h);',
    /* a tube: vA.x speed over the top of the scale, vA.y time of flight over the gap between two marks */
    tube: LIGHT.replace('HARD', '30.0') + 'float q=fract(vA.y-uF),m=smoothstep(0.62,0.97,q)*(1.0-smoothstep(0.97,1.0,q));vec3 c=texture2D(uT,vec2(vA.x,0.5)).rgb;c=c*(0.70+0.12*up+0.34*d)+0.10*h;c=mix(c,c*1.25+vec3(0.55),0.75*m);gl_FragColor=vec4(c,1.0);'
  };
  let G = null;
  const start = () => {
    if (G) return G; const cv = document.createElement('canvas'), at = { antialias: true, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true }, gl = cv.getContext('webgl2', at) || cv.getContext('webgl', at); if (!gl) return null;
    if (!gl.createVertexArray && !gl.getExtension('OES_element_index_uint')) return null; G = { cv, gl, prog: {}, tex: new Map(), mesh: new WeakMap() }; cv.addEventListener('webglcontextlost', () => { G = null; });
    for (const k in FS) {
      const p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, 'precision highp float;varying vec3 vN;varying vec2 vA;uniform vec3 uB;uniform float uF;uniform sampler2D uT;void main(){' + FS[k] + '}']]) { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); gl.attachShader(p, o); }
      ['aP', 'aN', 'aA'].forEach((n, i) => gl.bindAttribLocation(p, i, n)); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p)); G.prog[k] = { p, u: Object.fromEntries(['uR', 'uC', 'uS', 'uO', 'uB', 'uF', 'uT'].map(n => [n, gl.getUniformLocation(p, n)])) };
    }
    return G;
  };
  /* a surface from a grid of points: at(i, j) -> [x, y, z, nx, ny, nz, a, b] */
  const grid = (ni, nj, at) => { const v = [], t = []; for (let i = 0; i < ni; i++) for (let j = 0; j < nj; j++) { v.push(...at(i, j)); if (i && j) { const k = i * nj + j; t.push(k - nj - 1, k - 1, k, k - nj - 1, k, k - nj); } } return { v: new Float32Array(v), t: new Uint32Array(t) }; };
  const upload = g => { const gl = G.gl; if (g.ctx === G) return g; g.ctx = G; g.vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, g.vb); gl.bufferData(gl.ARRAY_BUFFER, g.v, gl.STATIC_DRAW); g.ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, g.ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, g.t, gl.STATIC_DRAW); return g; };
  /* texture of a canvas, or of a colour table. One texture a slot, filled again when its source changes */
  const texture = (slot, src) => {
    const gl = G.gl; let t = G.tex.get(slot); if (!t) { t = { id: gl.createTexture(), src: null }; G.tex.set(slot, t); } gl.bindTexture(gl.TEXTURE_2D, t.id); if (t.src === src) return;
    t.src = src; gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); if (Array.isArray(src)) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(src.flatMap(c => [c[0], c[1], c[2], 255]))); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  };
  const begin = (w, h) => { const { cv, gl } = G; if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; } gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.depthMask(true); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.disable(gl.BLEND); };
  /* view: { R: rows right, up, towards; centre; s: pixels a unit in a frame w by h; off: [x, y] pixels from the middle; deep: units */
  const show = (kind, g, V, o) => {
    const { gl } = G, P = G.prog[kind], R = V.R; upload(g); gl.useProgram(P.p); gl.uniformMatrix3fv(P.u.uR, false, [R[0][0], R[1][0], R[2][0], R[0][1], R[1][1], R[2][1], R[0][2], R[1][2], R[2][2]]); gl.uniform3fv(P.u.uC, V.centre); gl.uniform3f(P.u.uS, 2 * V.s / V.w, 2 * V.s / V.h, 1 / V.deep); gl.uniform2f(P.u.uO, 2 * V.off[0] / V.w, -2 * V.off[1] / V.h);
    if (o && o.base) gl.uniform3fv(P.u.uB, o.base); if (o && o.at != null) gl.uniform1f(P.u.uF, o.at); gl.bindBuffer(gl.ARRAY_BUFFER, g.vb); [[0, 3, 0], [1, 3, 12], [2, 2, 24]].forEach(([i, n, at]) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 32, at); });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, g.ib); gl.drawElements(gl.TRIANGLES, g.t.length, gl.UNSIGNED_INT, 0);
  };
  const turn = (yaw, pitch) => { const c = Math.cos(yaw), s = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch); return [[c, 0, s], [s * sp, cp, -c * sp], [-s * cp, sp, c * cp]]; };

  /* the wall and the cut of a nozzle. X, R: the inner wall, th its thickness. The quarter between straight up (y) and towards the viewer (z) is cut away */
  const nozzle = (X, R, th) => {
    const n = X.length, N = 160, nrm = X.map((_, i) => { const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1), sl = (R[b] - R[a]) / (X[b] - X[a]), k = Math.hypot(1, sl); return [-sl / k, 1 / k]; }), ang = j => Math.PI / 2 + 1.5 * Math.PI * j / N;
    const ring = (i, e) => [X[i] + e * th * nrm[i][0], R[i] + e * th * nrm[i][1]], round = (e, sg) => grid(n, N + 1, (i, j) => { const [x, r] = ring(i, e), a = ang(j); return [x, r * Math.cos(a), r * Math.sin(a), sg * nrm[i][0], sg * nrm[i][1] * Math.cos(a), sg * nrm[i][1] * Math.sin(a), 0, 0]; });
    const lip = a => grid(n, 2, (i, j) => { const [x, r] = ring(i, j); return [x, r * Math.cos(a), r * Math.sin(a), 0, Math.sin(a), Math.abs(Math.cos(a)), 0, 0]; }), end = (i, s) => grid(2, N + 1, (e, j) => { const [x, r] = ring(i, e), a = ang(j); return [x, r * Math.cos(a), r * Math.sin(a), s, 0, 0, 0, 0]; });
    return { inner: round(0, -1), outer: [round(1, 1)], cut: [lip(TAU), lip(Math.PI / 2), end(0, -1), end(n - 1, 1)] };
  };
  /* o: { x0, x1, r1, wall: {x, r}, th, d, picture (canvas of the half plane, r upwards), skin: null or { x, r, v (0 to 1), a }, table, key, yaw, pitch, w, h, s, off }. Returns the canvas, or null without a graphics card */
  const cutaway = (m, o) => {
    if (!start()) return null; const { gl } = G; begin(o.w, o.h); const V = { R: turn(o.yaw, o.pitch), centre: [(m.x0 + m.x1) / 2, 0, 0], s: o.s, off: o.off, w: o.w, h: o.h, deep: m.x1 - m.x0 };
    const g3 = m.g3 || (m.g3 = Object.assign(nozzle(m.wall.x, m.wall.r, 0.05 * m.d_exit), { face: [[1, 0], [0, 1], [-1, 0]].map(([y, z]) => grid(m.wall.x.length + 2, 2, (i, j) => { const n = m.wall.x.length, x = i < n ? m.wall.x[i] : i === n ? m.x_exit : m.x1, r = j * (i < n ? m.wall.r[i] : m.r1); return [x, r * y, r * z, 0, 0, 1, (x - m.x0) / (m.x1 - m.x0), 1 - r / m.r1]; })), skins: {} }));
    show('metal', g3.inner, V, { base: [0.50, 0.30, 0.20] }); g3.outer.forEach(g => show('metal', g, V, { base: [0.72, 0.44, 0.29] })); g3.cut.forEach(g => show('metal', g, V, { base: [0.86, 0.58, 0.40] })); gl.enable(gl.BLEND);
    if (o.skin) { const k = o.skin, n = k.x.length, g = g3.skins[o.key] || (g3.skins[o.key] = grid(n, 121, (i, j) => { const a = Math.PI / 2 + 1.5 * Math.PI * j / 120, p = Math.max(0, i - 1), q = Math.min(n - 1, i + 1), sl = (k.r[q] - k.r[p]) / (k.x[q] - k.x[p]), c = Math.cos(a), s = Math.sin(a); return [k.x[i], k.r[i] * c, k.r[i] * s, -sl, c, s, k.v[i], k.a[i]]; })); texture('table', o.table); show('skin', g, V); }
    texture('face', o.picture); const order = (o.skin ? [0, 1] : [2, 0, 1]); order.forEach(i => show('face', g3.face[i], V)); return G.cv;
  };

  /* a closed surface of revolution */
  const round = (X, R) => grid(X.length, 121, (i, j) => { const n = X.length, a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1), sl = (R[b] - R[a]) / (X[b] - X[a]), k = Math.hypot(1, sl), t = TAU * j / 120; return [X[i], R[i] * Math.cos(t), R[i] * Math.sin(t), -sl / k, Math.cos(t) / k, Math.sin(t) / k, 0, 0]; });
  /* the surface of the manifold with one normal a corner, and the streamlines as tubes of radius r */
  const ring = (m, r, gap, top) => {
    const P = m.surface.positions, T = m.surface.triangles, N = new Float32Array(P.length);
    for (let i = 0; i < T.length; i += 3) { const [a, b, c] = [3 * T[i], 3 * T[i + 1], 3 * T[i + 2]], u = [0, 1, 2].map(k => P[b + k] - P[a + k]), w = [0, 1, 2].map(k => P[c + k] - P[a + k]), n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]; for (const o of [a, b, c]) for (let k = 0; k < 3; k++) N[o + k] += n[k]; }
    const v = new Float32Array(P.length / 3 * 8); for (let i = 0; i < P.length / 3; i++) v.set([P[3 * i], P[3 * i + 1], P[3 * i + 2], N[3 * i], N[3 * i + 1], N[3 * i + 2], 0, 0], 8 * i);
    return { glass: { v, t: new Uint32Array(T) }, tubes: tubes(m.paths, r, gap, top, 0.618) };
  };
  /* lines [x, y, z, value, time] as tubes of radius r. shift: how far the marks of one line are moved against those of the line before */
  const tubes = (paths, r, gap, top, shift) => {
    const tv = [], tt = [], SIDES = 7;
    paths.forEach((l, n0) => {
      const base = tv.length / 8; let side = null; l.forEach((p, i) => {
        const a = l[Math.max(0, i - 1)], b = l[Math.min(l.length - 1, i + 1)], t = [0, 1, 2].map(k => b[k] - a[k]), lt = Math.hypot(...t) || 1; t.forEach((_, k) => { t[k] /= lt; });
        let u = side || (Math.abs(t[0]) < 0.8 ? [1, 0, 0] : [0, 1, 0]); const d = u[0] * t[0] + u[1] * t[1] + u[2] * t[2]; u = u.map((c, k) => c - d * t[k]); const lu = Math.hypot(...u) || 1; side = u = u.map(c => c / lu); const w = [t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0]];
        for (let j = 0; j < SIDES; j++) { const c = Math.cos(TAU * j / SIDES), s = Math.sin(TAU * j / SIDES), n = u.map((x, k) => x * c + w[k] * s); tv.push(p[0] + r * n[0], p[1] + r * n[1], p[2] + r * n[2], n[0], n[1], n[2], Math.min(0.998, Math.max(0.002, p[3] / top)), p[4] / gap + n0 * shift); if (i) { const k = base + i * SIDES + j, k2 = base + i * SIDES + (j + 1) % SIDES; tt.push(k - SIDES, k2 - SIDES, k2, k - SIDES, k2, k); } }
      });
    });
    return { v: new Float32Array(tv), t: new Uint32Array(tt) };
  };
  /* o: { R, centre, s, off, w, h, deep, table, at, gap, top, tube } */
  const manifold = (m, o) => {
    if (!start()) return null; const { gl } = G; begin(o.w, o.h); const g3 = m.g3 || (m.g3 = ring(m, o.tube, o.gap, o.top)); texture('table', o.table); show('tube', g3.tubes, o, { at: o.at }); gl.enable(gl.BLEND); gl.depthMask(false); show('glass', g3.glass, o); gl.depthMask(true); return G.cv;
  };
  /* the cooled wall of an engine: the liner as metal and the coolant in its channels as tubes. d: { g: answer of the task geom3d, paths: [[x, y, z, 0 to 1, s], ...] in mm }, o: { yaw, swing (all it must fit at, so that the size stays the same), pitch, w, h, table, at, gap } */
  const jacket = (d, o) => {
    if (!start()) return null; const { gl } = G, e = d.g, X = e.x_mm, x0 = X[0], x1 = X[X.length - 1], top = Math.max(...e.r_mm.map((r, i) => r + e.t_mm[i] + e.h_mm[i])), L = x1 - x0; begin(o.w, o.h);
    const w = e.w_normal_mm.map((b, i) => 0.5 * Math.min(b, e.h_mm[i])), rad = Math.min(...w.filter(v => v > 0)), m = d.g3 || (d.g3 = { whole: round(X, e.r_mm.map((r, i) => r + e.t_mm[i])), tubes: tubes(d.paths, rad, o.gap, 1, 0) });
    const R = turn(o.yaw, o.pitch), s = Math.min(...o.swing.map(a => turn(a, o.pitch)).map(R => Math.min(0.94 * o.w / (L * Math.abs(R[0][0]) + 2 * top * Math.abs(R[0][2])), 0.94 * o.h / (2 * top * Math.hypot(R[1][1], R[1][2]) + L * Math.abs(R[1][0]))))), V = { R, centre: [(x0 + x1) / 2, 0, 0], s, off: [0, 0], w: o.w, h: o.h, deep: 2 * L };
    texture('table', o.table); show('metal', m.whole, V, { base: [0.34, 0.37, 0.42] }); show('tube', m.tubes, V, { at: o.at }); gl.disable(gl.BLEND); return G.cv;
  };
  C.flow3d = { cutaway, manifold, jacket };
})(window.CAE);
