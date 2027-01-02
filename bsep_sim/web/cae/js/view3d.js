// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the 3-D engine viewport (raw WebGL2 with a WebGL1 fallback, no libraries). One module for the stage viewport (view.js, 3-D mode)
   and Results > 3-D wall (results.js). Geometry comes from the server task geom3d: hot-gas contour revolved, liner, helical channels swept along x
   (width, height, helix angle, slope-following roof facets, 9 channels splitting to 18), rib tops, closeout jacket, injector plate, manifold rings when
   the circuit has them. Fields are painted per vertex from station arrays with the same banded legend and spectrum toggle as the 2-D viewport.
   Cuts (axial plane, cross-section plane) are discarded in the fragment shader and capped with meshes built from the true channel sections.
   API: CAE.view3d.draw(vp, model, opts) for the stage viewport, CAE.view3d.results(host, cfg) for the results page, CAE.view3d.stats(). */
(function (C) {
  const { q, qa, H, cv, A, interp } = C, V = C.view3d = {};
  const TAU = Math.PI * 2, D2R = Math.PI / 180;
  const REDUCED = () => !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  /* ================================================================ maths (column-major 4x4) ================================================================ */
  const mul = (a, b) => { const o = new Float32Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + i] * b[j * 4 + k]; o[j * 4 + i] = s; } return o; };
  const persp = (fy, asp, n, f) => { const t = 1 / Math.tan(fy / 2); return Float32Array.from([t / asp, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]); };
  const ortho = (hw, hh, n, f) => Float32Array.from([1 / hw, 0, 0, 0, 0, 1 / hh, 0, 0, 0, 0, -2 / (f - n), 0, 0, 0, -(f + n) / (f - n), 1]);
  const vsub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], vdot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const vcross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const vnorm = a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const lookAt = (e, t, u) => { const z = vnorm(vsub(e, t)), x = vnorm(vcross(u, z)), y = vcross(z, x); return Float32Array.from([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -vdot(x, e), -vdot(y, e), -vdot(z, e), 1]); };
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  /* ================================================================ GL wrapper with object counters ================================================================ */
  const COUNT = { buffers: 0, textures: 0, programs: 0, fbos: 0, rbos: 0, contexts: 0, meshes: 0 };
  function makeGL(canvas) {
    const attrs = { antialias: true, alpha: true, premultipliedAlpha: true, depth: true, stencil: false, preserveDrawingBuffer: false, powerPreference: 'high-performance' };
    const only1 = /[?#&]gl=1\b/.test(location.search + location.hash);   // ?gl=1 or #gl=1 forces WebGL1 (to test the fallback)
    let gl = only1 ? null : canvas.getContext('webgl2', attrs), v2 = !!gl;
    if (!gl) gl = canvas.getContext('webgl', attrs) || canvas.getContext('experimental-webgl', attrs);
    if (!gl) return null;
    if (!v2 && !gl.getExtension('OES_element_index_uint')) return null;
    COUNT.contexts++;
    gl._v2 = v2; return gl;
  }
  const shader = (gl, type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const program = (gl, vs, fs, attrs) => {
    const p = gl.createProgram(), a = shader(gl, gl.VERTEX_SHADER, vs), b = shader(gl, gl.FRAGMENT_SHADER, fs); gl.attachShader(p, a); gl.attachShader(p, b);
    attrs.forEach((n, i) => gl.bindAttribLocation(p, i, n)); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    gl.deleteShader(a); gl.deleteShader(b); COUNT.programs++; const u = {}; const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const info = gl.getActiveUniform(p, i), nm = info.name.replace(/\[0\]$/, ''); u[nm] = gl.getUniformLocation(p, info.name); }
    return { p, u };
  };
  const buf = (gl, target, data, usage) => { const b = gl.createBuffer(); gl.bindBuffer(target, b); gl.bufferData(target, data, usage || gl.STATIC_DRAW); COUNT.buffers++; return b; };
  const delBuf = (gl, b) => { if (b) { gl.deleteBuffer(b); COUNT.buffers--; } };

  const VS = 'attribute vec3 aP;attribute vec3 aN;attribute float aV;uniform mat4 uMVP;uniform mat4 uMV;uniform vec3 uShift;varying vec3 vN;varying vec3 vW;varying vec3 vE;varying float vV;varying vec3 vO;'
    + 'void main(){vec3 p=aP+uShift;vO=aN;vW=p;vN=mat3(uMV)*aN;vE=(uMV*vec4(p,1.0)).xyz;vV=aV;gl_Position=uMVP*vec4(p,1.0);}';
  const CLIP = 'uniform vec2 uAx;uniform float uAxOn;uniform float uXOn;uniform float uXc;uniform float uXLoOn;uniform float uXLo;uniform float uArc;'
    + 'bool clipped(vec3 w){if(uAxOn>0.5&&dot(w.yz,uAx)>0.002)return true;if(uXOn>0.5&&w.x>uXc+0.002)return true;if(uXLoOn>0.5&&w.x<uXLo)return true;if(uArc>0.0&&fract(atan(w.z,w.y)/6.2831853+0.25)>uArc)return true;return false;}';
  /* plain view only: satin metal (GGX) under an analytic studio, filmic tone curve; the camera carries the lights. Result colours never come through here. */
  const METAL = 'uniform float uMetal;uniform float uRough;uniform float uLamp;uniform vec3 uShade;uniform vec3 uKey;uniform float uFull;uniform mat4 uLMVP;uniform sampler2D uSM;'
    + 'float lit(vec3 w){vec3 p=(uLMVP*vec4(w,1.0)).xyz*0.5+0.5;float s=0.0;for(int i=0;i<4;i++){vec2 o=(vec2(mod(float(i),2.0),floor(float(i)/2.0))-0.5)/1536.0;s+=step(p.z-0.004,dot(texture2D(uSM,p.xy+o),vec4(1.0,1.0/255.0,1.0/65025.0,1.0/16581375.0)));}return s/4.0;}'
    + 'float soft(float x,float c,float w){float d=(x-c)/w;return exp(-d*d);}'
    + 'vec3 studio(vec3 r,float rough){float b=rough*0.3;vec3 c=mix(vec3(0.05,0.06,0.09),vec3(0.30,0.36,0.46),smoothstep(-0.7-b,0.7+b,r.y));'
    + 'c+=vec3(1.05,1.0,0.95)*soft(r.y,0.55,0.16+b)*smoothstep(-0.9,-0.2,r.z);'                       // long overhead softbox
    + 'c+=vec3(0.55,0.62,0.75)*soft(r.y,-0.42,0.07+b);'                                             // strip below, so the underside keeps a line
    + 'c+=vec3(0.7,0.65,0.6)*soft(r.x,-0.72,0.14+b)*smoothstep(-0.2,0.5,r.y+0.3);'                  // side box
    + 'c+=vec3(0.7,0.85,1.1)*soft(r.x,0.9,0.12+b);return c;}'
    /* polished steel in the full render: a dark room with hard-edged lamps all round, so that every facet and chamfer reads apart */
    + 'vec3 lamps(vec3 r,float rough){float w=rough*0.25;vec3 c=mix(vec3(0.012,0.012,0.014),vec3(0.085,0.09,0.11),smoothstep(-0.2,0.9,r.y));'
    + 'c+=vec3(1.5,1.4,1.3)*soft(r.x,-0.52,0.11+w)+vec3(0.6,0.75,1.0)*soft(r.x,0.68,0.08+w)+vec3(1.3,1.3,1.35)*soft(r.y,0.78,0.12+w);'
    + 'c+=vec3(0.5,0.45,0.42)*soft(r.y,-0.6,0.1+w)+vec3(1.0,1.0,1.05)*soft(r.z,0.95,0.2+w)*(0.75+r.x+r.y);return c;}'
    + 'vec3 metal(vec3 albedo,vec3 n,vec3 v,float rough,float sh){vec3 f0=pow(albedo,vec3(2.2))*0.82;float a=rough*rough,a2=a*a;vec3 l=normalize(uKey);vec3 h=normalize(v+l);'
    + 'float nv=max(dot(n,v),1e-3),nl=max(dot(n,l),0.0),nh=max(dot(n,h),0.0);vec3 F=f0+(1.0-f0)*pow(1.0-max(dot(v,h),0.0),5.0);'
    + 'float dd=nh*nh*(a2-1.0)+1.0,k=(rough+1.0)*(rough+1.0)/8.0;vec3 spec=F*(a2/(dd*dd))*nl/(4.0*(nv*(1.0-k)+k)*(nl*(1.0-k)+k));'
    + 'vec3 Fe=f0+(max(vec3(1.0-rough),f0)-f0)*pow(1.0-nv,5.0);Fe*=mix(vec3(1.0),albedo,0.75*uFull);vec3 c=min(spec,vec3(4.0))*0.5*sh+mix(studio(reflect(-v,n),rough),lamps(normalize(reflect(-v,n)+0.2*uLamp*sin(vW.zxy*0.4+vec3(0.0,2.0,4.0))),rough),uFull*uLamp)*Fe*(1.0-0.45*uFull*(1.0-sh))+f0*0.05;'
    + 'c=c*(1.0-0.33*uFull)+uFull*(f0*0.2*smoothstep(0.25,0.5,rough)*step(uLamp,0.01)*smoothstep(0.0,0.25,f0.r-f0.g)+f0*nl*nl*sh*0.3*smoothstep(0.25,0.5,rough)+vec3(0.35,0.5,0.8)*pow(1.0-nv,3.0)*0.08);'
    + 'c=clamp((c*(2.51*c+0.03))/(c*(2.43*c+0.59)+0.14),0.0,1.0);return pow(c,vec3(1.0/2.2));}';
  /* surface texture of a finish, in object millimetres (x is the engine axis and the build direction): grain, print layers as rings of constant x, turning
     marks as rings round the axis on end faces. Each detail fades out as it nears the pixel size uPx. A picture of more
     than 1080 lines counts as 1080, or the whole engine at 4K comes out speckled. uFin = grain, layer, tool strength. */
  const GRAIN = 'uniform mat4 uMV;uniform vec3 uFin;uniform float uPx;varying vec3 vO;'
    + 'float hash(vec3 p){p=fract(p*vec3(0.1031,0.1030,0.0973));p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}'
    + 'float vnoise(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.0-2.0*f);return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),'
    + 'mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);}'
    + 'void finish(inout vec3 albedo,inout vec3 n,inout float rough){vec3 q=vW/0.5;float fg=clamp(1.5-uPx/0.1,0.0,1.0)*uFin.x,g=(vnoise(q)-0.5)*fg;'
    + 'float l=sin(vW.x*7.854)*uFin.y*clamp(1.6-uPx/0.1,0.0,1.0);'                                                 // 0.8 mm pitch
    + 'float r=length(vW.yz),t=sin(r*7.854)*uFin.z*clamp(1.6-uPx/0.1,0.0,1.0)*smoothstep(0.8,0.95,abs(normalize(vO).x));'
    + 'vec3 d=(vec3(vnoise(q+1.1),vnoise(q+2.3),vnoise(q+3.7))-0.5)*fg*0.5+vec3(l*0.16,vW.yz/max(r,0.001)*t*0.12);'
    + 'n=normalize(n+mat3(uMV)*d);albedo=clamp(albedo*(1.0+g*0.3-l*0.05+t*0.05),0.0,1.0);rough=clamp(rough+g*0.3+abs(l)*0.08,0.05,1.0);}';
  /* soft contact shadow: a strip on a floor below the engine that follows its outline */
  const VSS = 'attribute vec3 aP;attribute vec3 aC;uniform mat4 uMVP;varying vec3 vC;void main(){vC=aC;gl_Position=uMVP*vec4(aP,1.0);}';
  const FSS = 'precision highp float;varying vec3 vC;uniform float uStr;void main(){float u=vC.x/vC.z,q=max(1.0-u*u,0.0),a=q*q*q*vC.y*uStr;gl_FragColor=vec4(0.0,0.0,0.0,a);}';
  const FS = 'precision highp float;varying vec3 vN;varying vec3 vW;varying vec3 vE;varying float vV;uniform sampler2D uLut;uniform float uNB;uniform vec3 uBase;uniform float uAlpha;uniform float uOrtho;uniform float uBright;uniform vec3 uFlat;uniform float uFlatOn;' + CLIP + METAL + GRAIN
    + 'void main(){if(clipped(vW))discard;vec3 n=normalize(vN);vec3 vd=uOrtho>0.5?vec3(0.0,0.0,1.0):normalize(-vE);if(dot(n,vd)<0.0)n=-n;'
    + 'vec3 base=uBase;if(vV>=0.0){float b=floor(min(vV,0.9999)*uNB);base=texture2D(uLut,vec2((b+0.5)/uNB,0.5)).rgb;}if(uFlatOn>0.5)base=uFlat;'
    + 'if(uMetal>0.5&&vV<0.0&&uFlatOn<0.5){float rough=uRough;finish(base,n,rough);float tn=-vV-1.0;base*=tn>0.0?mix(vec3(1.0),uShade,min(tn,1.0)):mix(vec3(1.0),vec3(1.37,1.34,1.27),min(-tn,1.0));gl_FragColor=vec4(metal(base,n,vd,rough,uFull>0.5?lit(vW):1.0)*uAlpha,uAlpha);return;}'
    + 'vec3 k=normalize(vec3(-0.45,0.62,0.64));float d=max(dot(n,k),0.0);float hemi=0.5+0.5*n.y;'
    + 'vec3 r=normalize(vec3(0.72,0.22,-0.66));float rimd=max(dot(n,r),0.0);float fres=pow(1.0-max(dot(n,vd),0.0),2.4);'
    + 'float sp=pow(max(dot(n,normalize(k+vd)),0.0),44.0);'
    + 'vec3 c=base*(0.27+0.2*hemi+0.6*d)*uBright+vec3(0.62,0.74,0.95)*(0.5*fres*rimd+0.12*fres)+vec3(1.0)*sp*0.2;gl_FragColor=vec4(c*uAlpha,uAlpha);}';
  const FSP = 'precision highp float;varying vec3 vN;varying vec3 vW;varying vec3 vE;varying float vV;uniform float uId;uniform float uX0;uniform float uX1;' + CLIP
    + 'void main(){if(clipped(vW))discard;float f=clamp((vW.x-uX0)/(uX1-uX0),0.0,1.0);float v=floor(f*65535.0+0.5);float a=atan(vW.z,vW.y)/6.2831853+0.5;'
    + 'gl_FragColor=vec4(floor(v/256.0)/255.0,mod(v,256.0)/255.0,a,uId/255.0);}';
  const VSL = 'attribute vec3 aP;uniform mat4 uMVP;varying vec3 vW;void main(){vW=aP;gl_Position=uMVP*vec4(aP,1.0);}';
  const FSL = 'precision highp float;varying vec3 vW;uniform vec4 uCol;uniform float uClipOn;' + CLIP + 'void main(){if(uClipOn>0.5&&clipped(vW))discard;gl_FragColor=vec4(uCol.rgb*uCol.a,uCol.a);}';
  const VSPT = 'attribute vec3 aP;attribute vec3 aC;uniform mat4 uMVP;uniform float uSize;varying vec3 vC;varying vec3 vW;void main(){vC=aC;vW=aP;gl_Position=uMVP*vec4(aP,1.0);gl_PointSize=uSize;}';
  const FSPT = 'precision highp float;varying vec3 vC;varying vec3 vW;' + CLIP + 'void main(){if(clipped(vW))discard;vec2 d=gl_PointCoord-vec2(0.5);float r=length(d);if(r>0.5)discard;float a=smoothstep(0.5,0.35,r);gl_FragColor=vec4(vC*a,a);}';

  /* ================================================================ growable vertex / index builders ================================================================ */
  class VB {
    constructor(cap) { cap = cap || 1 << 14; this.n = 0; this.cap = cap; this.p = new Float32Array(cap * 3); this.nm = new Float32Array(cap * 3); this.s = new Float32Array(cap); this.w = new Float32Array(cap); this.rg = new Uint8Array(cap); }
    grow() { const c = this.cap * 2, g = (A_, k) => { const o = new A_.constructor(c * k); o.set(A_); return o; }; this.p = g(this.p, 3); this.nm = g(this.nm, 3); this.s = g(this.s, 1); this.w = g(this.w, 1); this.rg = g(this.rg, 1); this.cap = c; }
    add(px, py, pz, nx, ny, nz, s, w, rg) { if (this.n === this.cap) this.grow(); const i = this.n++, j = i * 3; this.p[j] = px; this.p[j + 1] = py; this.p[j + 2] = pz; this.nm[j] = nx; this.nm[j + 1] = ny; this.nm[j + 2] = nz; this.s[i] = s; this.w[i] = w; this.rg[i] = rg; return i; }
  }
  class IB {
    constructor() { this.a = new Uint32Array(1 << 14); this.n = 0; }
    tri(a, b, c) { if (this.n + 3 > this.a.length) { const o = new Uint32Array(this.a.length * 2); o.set(this.a); this.a = o; } this.a[this.n++] = a; this.a[this.n++] = b; this.a[this.n++] = c; }
    quad(a, b, c, d) { this.tri(a, b, c); this.tri(b, d, c); }
    out() { return this.a.slice(0, this.n); }
  }

  /* ================================================================ palettes ================================================================ */
  const PLAIN = { liner: '#c4c9d3', coolant: '#aeb6c4', shell: '#b3b8c3', inj: '#bcc1cc', cut: '#d3d7df' }, STEEL = { liner: '#8d97a6', coolant: '#7c8696', shell: '#9aa3b2', inj: '#a3abb8', cut: '#a9b1bf' };
  const GREY = '#8f96a3';
  const baseColour = (key, mode) => {
    if (mode === 'assign') return hex(key === 'inj' ? cv('--warn-fill') : key === 'coolant' ? cv('--fluid') : cv('--mat'));
    if (mode === 'elements') return hex(key === 'inj' ? cv('--a-injector') : PLAIN[key]);
    if (mode === 'steel') return hex(STEEL[key]);
    if (mode === 'field') return hex(GREY);
    return hex(PLAIN[key]);
  };
  /* plain-view finishes: [colour, roughness, grain, layers, turning marks] per metal family; the family follows the liner material of the design */
  const FINISH = {
    copper: { printed: ['#bd7f68', 0.6, 0.6, 1, 0], machined: ['#eaa68a', 0.3, 0.15, 0, 0.7] },
    nickel: { printed: ['#a8a49d', 0.62, 0.55, 1, 0], machined: ['#cbc8c2', 0.32, 0.12, 0, 0.7] },
    aluminium: { printed: ['#b4b6b8', 0.62, 0.45, 0.9, 0], machined: ['#dcdee0', 0.3, 0.1, 0, 0.7] },
    titanium: { printed: ['#8d8883', 0.6, 0.55, 1, 0], machined: ['#b6afa8', 0.33, 0.12, 0, 0.6] },
    steel: ['#c2c8d0', 0.24, 0.1, 0, 0.3]
  };
  const srgb = c => '#' + c.map(x => Math.round(255 * Math.pow(x, 1 / 2.2)).toString(16).padStart(2, '0')).join('');      // linear RGB of the full render
  const family = mat => /^(cu|grcop|grx|ofhc|c1\d|narloy)/i.test(mat || '') ? (/^grx/i.test(mat) ? 'nickel' : 'copper') : /^al/i.test(mat || '') ? 'aluminium' : /^ti/i.test(mat || '') ? 'titanium' : 'nickel';
  const FIN_PARTS = [['liner', 'Liner'], ['closeout', 'Outer wall'], ['inj', 'Injector']], FIN_KINDS = [['auto', 'From design'], ['printed', 'As printed'], ['machined', 'Machined'], ['steel', 'Steel']];
  const finishOf = (mat, group, cut, choice) => {
    if (group === 'fit' || group === 'hero-steel') return FINISH.steel;
    if (group === 'mach') return FINISH[family(mat)].machined;      // faces of the mount machined after printing
    if (group === 'hero-blast') return ['#c6c9d0', 0.46, 0.2, 0, 0];      // the bead blasted mount hardware of the full render
    if (group === 'hero-faced') return ['faced', 0.34, 0.05, 0, 0.5];
    if (group === 'hero-washer') return ['#edad79', 0.22, 0.05, 0, 0];
    if (group === 'body' || group === 'engcut') group = 'closeout';      // lugs, ribs and flange are printed with the outer wall
    if (group === 'col') return ['#3d8fc4', 0.35, 0, 0, 0];      // the fuel itself, not a metal
    const part = group === 'chan' ? 'liner' : group, kind = cut ? 'machined' : (choice && choice[part] && choice[part] !== 'auto') ? choice[part] : part === 'inj' ? 'machined' : 'printed';
    return kind === 'steel' ? FINISH.steel : FINISH[family(mat)][kind];
  };

  const FL3 = { coolant_t: ['Coolant T', 'K'], q: ['Heat flux', 'MW/m²'], T_wg: ['Hot-wall T', 'K'], T_wc: ['Coolant-side wall T', 'K'], T_b: ['Coolant T', 'K'], p: ['Coolant pressure', 'bar(abs)'], press: ['Coolant pressure', 'bar(abs)'], life: ['Life used', ''], wall_t: ['Wall T', 'K'], mises: ['S, Mises', 'MPa'], roof: ['Overhang from vertical', '°'], util: ['Utilisation', ''] };
  const nameOf = f => (FL3[f] && FL3[f][0]) || (C.fieldName && C.fieldName[f]) || f;
  const unitOf = f => { if (FL3[f]) return C.dispU(f, FL3[f][1]); const row = Object.values(C.FIELDS || {}).flat().find(a => a[0] === f); return row ? C.dispU(f, row[2]) : ''; };
  const fmtv0 = (f, v) => f === 'life' ? (v && v < 0.02 ? v.toFixed(5) : v.toFixed(3)) : (f === 'mach' || f === 'util') ? v.toFixed(2) : (f === 'wall_p' || f === 'roof' || f === 'q') ? v.toFixed(1) : (f === 'p' || f === 'press' ? v.toFixed(1) : String(Math.round(v)));
  const fmtv = (f, v) => ((f === 'p' || f === 'press') && C.model ? C.dispV(f, v).toFixed(C.pressDp(C.model)) : fmtv0(f, C.dispV(f, v)));
  const REGN = ['core', 'liner', 'coolant', 'shell'];

  /* ================================================================ geometry: stations -> meshes ================================================================ */
  const arrF = a => Float64Array.from(a || [], v => (v == null ? NaN : v));
  function prepGeom(G) {
    const n = G.n_stations || G.x_mm.length, g = { n, nb: G.n_channels || 0, flow: G.flow_dir || -1, manifold: G.manifold || null, co: G.closeout_mm || 1, raw: G };
    g.x = arrF(G.x_mm); g.r = arrF(G.r_mm); g.t = arrF(G.t_mm); g.h = arrF(G.h_mm); g.wc = arrF(G.w_circ_mm); g.br = Int16Array.from(G.branches || new Array(n).fill(1));
    g.th = arrF(G.phase_rad); g.psi = arrF(G.helix_deg).map(v => v * D2R); g.f = arrF(G.roof_apex_frac); g.apex = arrF(G.apex_mm); g.floor = arrF(G.floor_normal_mm); g.roofDeg = arrF(G.roof_angle_deg);
    g.cps = g.psi.map(v => Math.cos(v)); g.fl = g.floor.map((v, i) => v / g.cps[i]); g.ap = g.apex.map((v, i) => v / g.cps[i]);
    /* thickness and channel height are measured along the wall normal; a section at constant x cuts them at 1 / cos(wall slope) */
    g.k = g.x.map((_, i) => { const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1), sl = (g.r[b] - g.r[a]) / ((g.x[b] - g.x[a]) || 1); return Math.min(3, Math.sqrt(1 + sl * sl)); });
    g.t = g.t.map((v, i) => v * g.k[i]); g.h = g.h.map((v, i) => v * g.k[i]);
    g.rin = g.r.map((v, i) => v + g.t[i]); g.rtop = g.rin.map((v, i) => v + g.h[i]); g.rout = g.rtop.map((v, i) => v + g.co * g.k[i]);
    g.x0 = g.x[0]; g.x1 = g.x[n - 1]; g.rmax = Math.max(...g.rout); g.dx = (g.x1 - g.x0) / (n - 1);
    g.sOf = x => (x - g.x0) / (g.x1 - g.x0) * (n - 1);
    let it = 0; for (let i = 1; i < n; i++) if (g.r[i] < g.r[it]) it = i; g.it = it; g.xt = g.x[it];
    g.split = null; for (let i = 1; i < n; i++) if (g.br[i] !== g.br[i - 1]) { g.split = 0.5 * (g.x[i] + g.x[i - 1]); break; }
    return g;
  }
  const lerpA = (a, s) => { const i = clamp(Math.floor(s), 0, a.length - 2), f = clamp(s - i, 0, 1); return a[i] + (a[i + 1] - a[i]) * f; };
  /* geometry at a fractional station; the channel count of a cell is the smaller of its two stations (extra channels end on a station) */
  function gAt(g, s) {
    s = clamp(s, 0, g.n - 1); const i = clamp(Math.floor(s), 0, g.n - 2), L = k => lerpA(g[k], s);
    return { s, r: L('r'), t: L('t'), h: L('h'), wc: L('wc'), fl: L('fl'), ap: L('ap'), f: L('f'), th: L('th'), rin: L('rin'), rtop: L('rtop'), rout: L('rout'), br: Math.min(g.br[i], g.br[i + 1]) };
  }
  /* y interval of the channel cavity at angle theta in a section; null = rib. Polygon (circumferential arc at the floor radius): left wall at 0, floor 0..fl, gable apex at (fl + ap, f h) */
  function cavity(g, e, theta, N) {
    const sp = TAU / N; let u = (theta - (e.th - e.wc / (2 * e.rin))) % sp; if (u < 0) u += sp; const s = u * e.rin;
    if (s > e.fl + e.ap) return null; if (s <= e.fl) return [0, e.h];
    const qq = (s - e.fl) / e.ap; return [e.f * e.h * qq, e.f * e.h + (1 - e.f) * e.h * (1 - qq)];
  }
  const corner = (g, i, ang0, c) => { // 3-D position of polygon corner c at station i for a channel whose centre angle is ang0 (without the helix phase)
    const fl = g.fl[i], ap = g.ap[i], h = g.h[i], f = g.f[i], rin = g.rin[i], P = [[0, 0], [fl, 0], [fl + ap, f * h], [fl, h], [0, h]][c];
    const th = g.th[i] + ang0 - g.wc[i] / (2 * rin) + P[0] / rin, rho = rin + P[1];
    return [g.x[i], rho * Math.cos(th), rho * Math.sin(th)];
  };

  /* revolved profile (x_i, rho_i) with a per-point station coordinate: returns first vertex index; rows = profile points, columns = nth + 1 */
  function revolve(vb, px, pr, ps, w, reg, nth) {
    const base = vb.n, np = px.length;
    for (let i = 0; i < np; i++) {
      const a = Math.max(0, i - 1), b = Math.min(np - 1, i + 1); let dx = px[b] - px[a], dr = pr[b] - pr[a]; const l = Math.hypot(dx, dr) || 1; dx /= l; dr /= l;
      for (let j = 0; j <= nth; j++) { const th = TAU * j / nth, c = Math.cos(th), s = Math.sin(th); vb.add(px[i], pr[i] * c, pr[i] * s, -dr, dx * c, dx * s, ps[i], w, reg); }
    }
    return base;
  }
  function gridIdx(ib, base, nth, iv, jv) {
    for (let a = 0; a < iv.length - 1; a++) for (let b = 0; b < jv.length - 1; b++) ib.quad(base + iv[a] * (nth + 1) + jv[b], base + iv[a] * (nth + 1) + jv[b + 1], base + iv[a + 1] * (nth + 1) + jv[b], base + iv[a + 1] * (nth + 1) + jv[b + 1]);
  }
  const strided = (n, st) => { const o = []; for (let i = 0; i < n; i += st) o.push(i); if (o[o.length - 1] !== n - 1) o.push(n - 1); return o; };

  function buildScene(g, quality) {
    const NTH = quality || 144, vb = new VB(1 << 17), parts = {}, lines = [], n = g.n, S = Array.from({ length: n }, (_, i) => i);
    const part = (name, group, base, reg, t, id) => (parts[name] = { name, group, base, reg, t, id, fine: new IB(), coarse: new IB() });
    const rev = (name, group, base, reg, t, id, radii, w) => {
      const p = part(name, group, base, reg, t, id), b0 = revolve(vb, Array.from(g.x), radii, S, w, reg, NTH);
      gridIdx(p.fine, b0, NTH, strided(n, 1), strided(NTH + 1, 1)); gridIdx(p.coarse, b0, NTH, strided(n, 3), strided(NTH + 1, Math.max(1, Math.round(NTH / 48)))); return p;
    };
    rev('hot', 'liner', 'liner', 1, 0, 1, Array.from(g.r), 0);
    { const p = rev('gas', 'gas', 'coolant', 0, 0, 5, Array.from(g.r, v => v - 0.15), 0), b0 = revolve(vb, [g.x1, g.x1], [g.r[n - 1] - 0.15, 0], [n - 1, n - 1], 0, 0, NTH);      // the exit plane closes the gas body
      gridIdx(p.fine, b0, NTH, [0, 1], strided(NTH + 1, 1)); gridIdx(p.coarse, b0, NTH, [0, 1], strided(NTH + 1, Math.max(1, Math.round(NTH / 48)))); }
    if (g.nb > 0) rev('cli', 'closeout', 'shell', 3, 0, 4, Array.from(g.rtop), 0);
    rev('clo', 'closeout', 'shell', 3, 1, 4, Array.from(g.rout), 1);
    if (g.nb === 0) { parts.clo.group = 'closeout'; }
    /* injector plate: a short cylinder closing the chamber head (profile: back face, side, gas-side face) */
    { const p = part('inj', 'inj', 'inj', 5, 0, 8), L = 22, R = g.rout[0], px = [g.x0 - L, g.x0 - L, g.x0, g.x0], pr = [0, R, R, 0], ps = [0, 0, 0, 0];
      const b0 = revolve(vb, px, pr, ps, 0, 5, NTH); gridIdx(p.fine, b0, NTH, [0, 1, 2, 3], strided(NTH + 1, 1)); gridIdx(p.coarse, b0, NTH, [0, 1, 2, 3], strided(NTH + 1, Math.max(1, Math.round(NTH / 48)))); }
    /* manifold rings: square headers of the stated flow area around the closeout, at the two channel ends */
    if (g.manifold) {
      const mk = (name, area, xc) => { const a = Math.sqrt(area), p = part(name, 'closeout', 'shell', 3, 1, 9), rc = (xc === g.x0 ? g.rout[0] : g.rout[n - 1]) + a / 2; const sx = [xc - a / 2, xc - a / 2, xc + a / 2, xc + a / 2, xc - a / 2], sr = [rc - a / 2, rc + a / 2, rc + a / 2, rc - a / 2, rc - a / 2];
        const b0 = revolve(vb, sx, sr, [0, 0, 0, 0, 0].map(() => xc === g.x0 ? 0 : n - 1), 1, 3, NTH); gridIdx(p.fine, b0, NTH, [0, 1, 2, 3, 4], strided(NTH + 1, 1)); gridIdx(p.coarse, b0, NTH, [0, 1, 2, 3, 4], strided(NTH + 1, Math.max(1, Math.round(NTH / 48)))); };
      mk('man_a', g.manifold.inlet_area_mm2, g.x0); mk('man_b', g.manifold.outlet_area_mm2, g.x1);
    }
    /* channels, ribs */
    if (g.nb > 0) {
      const nb = g.nb, rib = part('rib', 'liner', 'liner', 1, 1, 2), chw = part('chw', 'chan', 'coolant', 2, 0, 3), Pc = [[0, 1], [1, 2], [2, 3], [4, 0]];
      const seg = (ang0, ia, ib_, hp) => {
        const tg = hp ? [chw, hp] : [chw];
        const cor = [0, 1, 2, 3, 4].map(c => { const o = []; for (let i = ia; i <= ib_; i++) o.push(corner(g, i, ang0, c)); return o; }), m = ib_ - ia + 1;
        for (const [ca, cb] of Pc) {
          const b0 = vb.n;
          for (let k = 0; k < m; k++) {
            const A_ = cor[ca][k], B_ = cor[cb][k], T = vsub(cor[ca][Math.min(m - 1, k + 1)], cor[ca][Math.max(0, k - 1)]), E = vsub(B_, A_), nn = vnorm(vcross(T, E));
            vb.add(A_[0], A_[1], A_[2], nn[0], nn[1], nn[2], ia + k, 0.5, 2); vb.add(B_[0], B_[1], B_[2], nn[0], nn[1], nn[2], ia + k, 0.5, 2);
          }
          for (let k = 0; k < m - 1; k++) { for (const t of tg) t.fine.quad(b0 + 2 * k, b0 + 2 * k + 1, b0 + 2 * k + 2, b0 + 2 * k + 3); }
          for (let k = 0; k < m - 1; k += 2) { const k2 = Math.min(m - 1, k + 2); for (const t of tg) t.coarse.quad(b0 + 2 * k, b0 + 2 * k + 1, b0 + 2 * k2, b0 + 2 * k2 + 1); }
        }
        for (const [k, sg] of [[0, -1], [m - 1, 1]]) { const b0 = vb.n; for (let c = 0; c < 5; c++) { const P = cor[c][k]; vb.add(P[0], P[1], P[2], sg, 0, 0, ia + k, 0.5, 2); } for (const ib of tg.flatMap(t => [t.fine, t.coarse])) { ib.tri(b0, b0 + 1, b0 + 2); ib.tri(b0, b0 + 2, b0 + 3); ib.tri(b0, b0 + 3, b0 + 4); } }
        for (let c = 0; c < 5; c++) { const pc = cor[c]; for (let k = 0; k < m - 1; k++) lines.push(...pc[k], ...pc[k + 1]); }
        for (const k of [0, m - 1]) for (let c = 0; c < 5; c++) lines.push(...cor[c][k], ...cor[(c + 1) % 5][k]);
      };
      for (let b = 0; b < nb; b++) seg(TAU * b / nb, 0, n - 1, part('chh' + b, 'chan', 'coolant', 2, 0, 3));   // chh<b>: the same triangles again, drawn flat when channel b is the faulty one
      for (let b = 0; b < nb; b++) { let i = 0; while (i < n) { if (g.br[i] >= 2) { let j = i; while (j + 1 < n && g.br[j + 1] >= 2) j++; if (j > i) seg(TAU * (b + 0.5) / nb, i, j); i = j + 1; } else i++; } }
      /* rib tops between channel openings, per cell, three strips per gap */
      for (let i = 0; i < n - 1; i++) {
        const N = nb * Math.min(g.br[i], g.br[i + 1], 2), per = TAU / N;
        for (let k = 0; k < N; k++) {
          const ths = st => g.th[st] + per * k - g.wc[st] / (2 * g.rin[st]) + g.fl[st] / g.rin[st], the = st => g.th[st] + per * (k + 1) - g.wc[st] / (2 * g.rin[st]);
          const SUB = 3, row = [];
          for (let u = 0; u <= SUB; u++) for (const st of [i, i + 1]) { const th = ths(st) + (the(st) - ths(st)) * u / SUB, rr = g.rtop[st]; row.push(vb.add(g.x[st], rr * Math.cos(th), rr * Math.sin(th), 0, Math.cos(th), Math.sin(th), st, 1, 1)); }
          for (let u = 0; u < SUB; u++) { rib.fine.quad(row[2 * u], row[2 * u + 1], row[2 * u + 2], row[2 * u + 3]); rib.coarse.quad(row[2 * u], row[2 * u + 1], row[2 * u + 2], row[2 * u + 3]); }
        }
      }
    }
    /* feature rings on the outer surface and the hot face */
    for (const [arr, st] of [[g.rout, 0], [g.rout, g.it], [g.rout, n - 1], [g.r, 0], [g.r, g.it], [g.r, n - 1]]) for (let j = 0; j < 96; j++) { const a = TAU * j / 96, b = TAU * (j + 1) / 96, r_ = arr[st] + (arr === g.rout ? 0.02 : -0.02); lines.push(g.x[st], r_ * Math.cos(a), r_ * Math.sin(a), g.x[st], r_ * Math.cos(b), r_ * Math.sin(b)); }
    return { vb, parts, lines: Float32Array.from(lines) };
  }

  /* floor strip for the contact shadow: per station two vertices (position, then offset across, fade at the two ends, half width; the ratio is taken per pixel so the trapezoids do not stripe) */
  function shadowStrip(g) {
    const y = -1.3 * g.rmax, pad = 0.6 * g.rmax, out = [], N = 64, a = g.x0 - pad, b = g.x1 + pad;
    for (let i = 0; i <= N; i++) { const x = a + (b - a) * i / N, E = gAt(g, g.sOf(x)), w = 1.7 * E.rout, t = clamp(Math.min(x - a, b - x) / (2 * pad), 0, 1), fade = t * t * (3 - 2 * t); out.push(x, y, -w, -w, fade, w, x, y, w, w, fade, w); }
    return Float32Array.from(out);
  }

  /* ---- cut-face meshes (rebuilt when a cut moves) ---- */
  function capMesh(g, kind, p) {
    const vb = new VB(1 << 15), subs = { liner: new IB(), rib: new IB(), cl: new IB(), gas: new IB() };
    const quad = (ib, A_, B_, C_, D_, nrm, s, ws, reg) => { const i = [A_, B_, C_, D_].map((P, k) => vb.add(P[0], P[1], P[2], nrm[0], nrm[1], nrm[2], s, ws[k], reg)); ib.quad(i[0], i[1], i[2], i[3]); };
    if (kind === 'axial') {
      const al = p.ang * D2R, e = [-Math.sin(al), Math.cos(al)], nrm = [0, Math.cos(al), Math.sin(al)], xe = p.xOn ? Math.min(g.x1, p.xc) : g.x1, nc = Math.max(2, Math.min(1600, Math.round((xe - g.x0) / 0.2)));
      const P = (x, rho, sg) => [x, e[0] * rho * sg, e[1] * rho * sg];
      for (let c = 0; c < nc; c++) {
        const xa = g.x0 + (xe - g.x0) * c / nc, xb = g.x0 + (xe - g.x0) * (c + 1) / nc, s = g.sOf(0.5 * (xa + xb)), E = gAt(g, s);
        for (const sg of [1, -1]) {
          const thc = al + sg * Math.PI / 2, iv = g.nb ? cavity(g, E, thc, g.nb * E.br) : null;
          quad(subs.gas, P(xa, 0, sg), P(xb, 0, sg), P(xa, E.r, sg), P(xb, E.r, sg), nrm, s, [0, 0, 0, 0], 0);
          quad(subs.liner, P(xa, E.r, sg), P(xb, E.r, sg), P(xa, E.rin, sg), P(xb, E.rin, sg), nrm, s, [0, 0, 1, 1], 1);
          if (g.nb) {
            const lo = iv ? iv[0] : E.h, hi = iv ? iv[1] : E.h;
            if (lo > 1e-6) quad(subs.rib, P(xa, E.rin, sg), P(xb, E.rin, sg), P(xa, E.rin + lo, sg), P(xb, E.rin + lo, sg), nrm, s, [1, 1, 1, 1], 1);
            if (E.h - hi > 1e-6) quad(subs.rib, P(xa, E.rin + hi, sg), P(xb, E.rin + hi, sg), P(xa, E.rtop, sg), P(xb, E.rtop, sg), nrm, s, [1, 1, 1, 1], 1);
          }
          quad(subs.cl, P(xa, E.rtop, sg), P(xb, E.rtop, sg), P(xa, E.rout, sg), P(xb, E.rout, sg), nrm, s, [0, 0, 0, 0], 3);
        }
      }
    } else {
      const s = g.sOf(p.xc), E = gAt(g, s), x = p.xc, nrm = [1, 0, 0], N = g.nb * E.br, nth = 1440, a0 = p.half ? p.ang * D2R + Math.PI / 2 : 0, a1 = p.half ? p.ang * D2R + 3 * Math.PI / 2 : TAU;
      const P = (th, rho) => [x, rho * Math.cos(th), rho * Math.sin(th)];
      for (let j = 0; j < nth; j++) {
        const ta = a0 + (a1 - a0) * j / nth, tb = a0 + (a1 - a0) * (j + 1) / nth, iv = g.nb ? cavity(g, E, 0.5 * (ta + tb), N) : null;
        quad(subs.gas, P(ta, 0), P(tb, 0), P(ta, E.r), P(tb, E.r), nrm, s, [0, 0, 0, 0], 0);
        quad(subs.liner, P(ta, E.r), P(tb, E.r), P(ta, E.rin), P(tb, E.rin), nrm, s, [0, 0, 1, 1], 1);
        if (g.nb) {
          const lo = iv ? iv[0] : E.h, hi = iv ? iv[1] : E.h;
          if (lo > 1e-6) quad(subs.rib, P(ta, E.rin), P(tb, E.rin), P(ta, E.rin + lo), P(tb, E.rin + lo), nrm, s, [1, 1, 1, 1], 1);
          if (E.h - hi > 1e-6) quad(subs.rib, P(ta, E.rin + hi), P(tb, E.rin + hi), P(ta, E.rtop), P(tb, E.rtop), nrm, s, [1, 1, 1, 1], 1);
        }
        quad(subs.cl, P(ta, E.rtop), P(tb, E.rtop), P(ta, E.rout), P(tb, E.rout), nrm, s, [0, 0, 0, 0], 3);
      }
    }
    return { vb, subs };
  }

  /* ================================================================ field profiles ================================================================ */
  const niceR = (lo, hi) => { if (!(hi > lo)) { hi = lo + 1; } const t = niceTicks(lo, hi, 6); return [Math.min(lo, t[0]), Math.max(hi, t[t.length - 1])]; };
  function fieldProfile(f, m, g) {
    if (!m || ['plain', 'assign', 'elements'].includes(f)) return null;
    const xs = g.x, NS = g.n, L = m.L, P = [null, null, null, null], mk = fn => { const a = new Float64Array(NS); for (let i = 0; i < NS; i++) a[i] = fn(xs[i]); return a; };
    const Lk = k => L ? (x => interp(L.x, L[k], x)) : null;
    const own = { T_wg: 'T_wg', T_wc: 'T_wc', T_b: 'T_b', q: 'q_MW_m2', p: 'p_bar' }, cool = f === 'coolant_t' || f === 'press';      /* fields of the coolant alone, over the range of the jacket: the pressure falls by a few bar in it */
    if (own[f] || cool) {
      if (!L) return null; const k = f === 'coolant_t' ? 'T_b' : f === 'press' ? 'p_bar' : own[f], fn = Lk(k), a = mk(fn), fin = Array.from(a).filter(Number.isFinite);
      const lo = Math.min(...fin), hi = Math.max(...fin), rg = f === 'q' ? niceR(0, hi) : f === 'p' || f === 'press' ? C.pressRange(Array.from(L.p_bar)) : niceR(Math.floor(lo / 10) * 10, Math.ceil(hi / 10) * 10);
      const prof = cool ? [null, null, [a, a], null] : [null, [a, a], [a, a], [a, a]];      /* the outer wall takes the station's value too: the side view sees nothing else */
      return { id: f, name: nameOf(f), unit: unitOf(f), lo: rg[0], hi: rg[1], P: prof };
    }
    if (f === 'wall_t' && L) {  /* through-wall: hot face to coolant side, coolant at bulk T */
      const g0 = mk(m.hot ? x => interp(L.x, m.hot, x) : Lk('T_wg')), g1 = mk(Lk('T_wc')), tb = mk(Lk('T_b')), rg = m.ranges.wall_t || [290, 1300];
      return { id: f, name: nameOf(f), unit: ku('T'), lo: rg[0], hi: rg[1], P: [null, [g0, g1], [tb, tb], [tb, tb]] };
    }
    let any = false;
    REGN.forEach((rn, ri) => {
      const a0 = new Float64Array(NS), a1 = new Float64Array(NS); let ok = false;
      for (let i = 0; i < NS; i++) { const v0 = C.viewValue(f, rn, xs[i], 0, m), v1 = C.viewValue(f, rn, xs[i], 1, m); if (v0 != null && isFinite(v0)) { ok = true; a0[i] = v0; a1[i] = v1; } else { a0[i] = NaN; a1[i] = NaN; } }
      if (ok) { P[ri] = [a0, a1]; any = true; }
    });
    if (!any) return null; const rg = (m.ranges || {})[f]; if (!rg) return null; if (f === 'roof') { P[1] = null; P[0] = null; }
    return { id: f, name: nameOf(f), unit: unitOf(f), lo: rg[0], hi: rg[1], P };
  }
  const profAt = (F, ri, s, w) => { const pr = F.P[ri]; if (!pr) return NaN; const i = clamp(Math.floor(s), 0, pr[0].length - 2), f = clamp(s - i, 0, 1); return (pr[0][i] + (pr[0][i + 1] - pr[0][i]) * f) * (1 - w) + (pr[1][i] + (pr[1][i + 1] - pr[1][i]) * f) * w; };
  function applyField(mesh, F) {
    const n = mesh.n, val = mesh.val, s = mesh.s, w = mesh.w, rg = mesh.rg;
    if (!F) { val.fill(-1); return; }
    const span = (F.hi - F.lo) || 1, lo = F.lo, P = F.P, ok = [!!P[0], !!P[1], !!P[2], !!P[3]];
    for (let v = 0; v < n; v++) {
      const r = rg[v]; if (r > 3 || !ok[r]) { val[v] = -1; continue; }
      const pr = P[r], ss = s[v], ww = w[v], i = ss | 0, i2 = i >= pr[0].length - 1 ? i : i + 1, f = ss - i;
      const a = pr[0][i] + (pr[0][i2] - pr[0][i]) * f, b = pr[1][i] + (pr[1][i2] - pr[1][i]) * f, x = a + (b - a) * ww;
      val[v] = x === x ? clamp((x - lo) / span, 0, 1) : -1;
    }
  }

  /* ================================================================ the viewer ================================================================ */
  const PARTS = [['liner', 'Liner'], ['chan', 'Channels'], ['closeout', 'Outer wall'], ['gas', 'Gas'], ['inj', 'Injector']];
  const ICONS = {
    png: '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.3"><rect x="2" y="4" width="12" height="9" rx="1"/><circle cx="8" cy="8.5" r="2.4"/><path d="M5.5 4l1-1.5h3L10.5 4"/></svg>',
    rec: '<svg viewBox="0 0 16 16" width="13" height="13"><circle cx="8" cy="8" r="4.5" fill="currentColor"/></svg>',
    stop: '<svg viewBox="0 0 16 16" width="13" height="13"><rect x="4" y="4" width="8" height="8" fill="currentColor"/></svg>'
  };
  const VIEWS = { iso: [38, 28], front: [0, 0], side: [90, 0], top: [0, 89.9], axis: [90, 0] };

  function Viewer(kind) {
    const S = this; S.kind = kind; S.gl = null; S.alive = true; S.g = null; S.F = null; S.mode = 'plain'; S.model = null; S.dirty = false; S.anim = false; S.lodUntil = 0; S.busy = false;
    S.cam = { yaw: 38 * D2R, pitch: 28 * D2R, dist: 500, target: [0, 0, 0], ortho: false, fov: 34 * D2R };
    S.st = { liner: true, chan: true, closeout: true, gas: false, inj: true, alpha: 1, axial: true, ang: 0, cross: false, xc: 0, follow: false, edges: false, flow: false, turn: false, panel: false, fin: {} }; S.autoCut = true;
    S.fieldId = null; S.fieldList = []; S.stats = { frames: 0, t0: 0, fps: 0 }; S.draws = []; S.caps = {}; S.part = {}; S.particles = null; S.rec = null; S.hover = null; S.sceneKey = null; S.capKey = null;
    const root = S.root = document.createElement('div'); root.className = 'v3root';
    root.innerHTML = '<canvas class="v3c"></canvas><div class="legend v3leg" hidden></div><canvas class="v3tri" width="120" height="120"></canvas><div class="v3bar"></div><div class="v3panel" hidden></div><div class="v3cap"></div><div class="probe v3probe" hidden></div><div class="v3msg" hidden></div>';
    S.canvas = q('.v3c', root); S.leg = q('.v3leg', root); S.tri = q('.v3tri', root); S.bar = q('.v3bar', root); S.panel = q('.v3panel', root); S.capEl = q('.v3cap', root); S.probe = q('.v3probe', root); S.msg = q('.v3msg', root);
    S.buildBar(); S.bind();
    S.ro = new ResizeObserver(() => { if (S.root.isConnected) S.invalidate(); }); S.ro.observe(root);
  }
  const VP = Viewer.prototype;
  VP.fmtField = function (v) { return fmtv(this.F.id, v); };

  VP.fail = function (t, soft) { this.msg.hidden = false; this.msg.innerHTML = '<div class="' + (soft ? 'v3wait' : 'banner bad') + '">' + H(t) + '</div>'; };
  VP.initGL = function () {
    if (this.gl || this.glFailed) return !!this.gl; const gl = makeGL(this.canvas);
    if (!gl) { this.glFailed = true; this.fail('WebGL is not available in this browser, so the 3-D view cannot start.'); return false; }
    try {
      this.P = { main: program(gl, VS, FS, ['aP', 'aN', 'aV']), pick: program(gl, VS, FSP, ['aP', 'aN', 'aV']), line: program(gl, VSL, FSL, ['aP']), pt: program(gl, VSPT, FSPT, ['aP', 'aC']), shadow: program(gl, VSS, FSS, ['aP', 'aC']) };
    } catch (e) { this.glFailed = true; this.fail('The 3-D view could not start: ' + e.message); return false; }
    this.gl = gl; this.lut = gl.createTexture(); COUNT.textures++; gl.bindTexture(gl.TEXTURE_2D, this.lut);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.lutKey = null;
    /* 1x1 pick target */
    this.pk = { tex: gl.createTexture(), fbo: gl.createFramebuffer(), rb: gl.createRenderbuffer() }; COUNT.textures++; COUNT.fbos++; COUNT.rbos++;
    gl.bindTexture(gl.TEXTURE_2D, this.pk.tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.bindRenderbuffer(gl.RENDERBUFFER, this.pk.rb); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, 1, 1);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.pk.fbo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.pk.tex, 0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, this.pk.rb); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    this.lineBuf = null; this.ptBuf = null; this.ringBuf = buf(gl, gl.ARRAY_BUFFER, new Float32Array(97 * 3 * 2), gl.DYNAMIC_DRAW);
    this.canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.lost = true; });
    this.canvas.addEventListener('webglcontextrestored', () => { this.lost = false; this.disposeScene(); this.gl = null; this.glFailed = false; this.sceneKey = null; this.capKey = null; this.invalidate(); });
    return true;
  };

  /* ---- scene lifetime ---- */
  VP.disposeMesh = function (m) { if (!m) return; const gl = this.gl; delBuf(gl, m.vbo); delBuf(gl, m.vval); (m.ibs || []).forEach(b => delBuf(gl, b)); COUNT.meshes--; };
  VP.disposeScene = function () {
    const gl = this.gl; if (!gl) return; Object.values(this.fitCache || {}).forEach(e => { this.disposeMesh(e.mesh); delBuf(gl, e.ib); }); this.fitCache = {}; Object.values(this.part).forEach(p => { delBuf(gl, p.ibF); delBuf(gl, p.ibC); }); this.disposeMesh(this.mainMesh); this.mainMesh = null; this.part = {};
    this.disposeCaps(); delBuf(gl, this.lineBuf); this.lineBuf = null; delBuf(gl, this.shadowBuf); this.shadowBuf = null; delBuf(gl, this.ptBuf); this.ptBuf = null; delBuf(gl, this.tcBuf); this.tcBuf = null; this.nLines = 0;
  };
  VP.disposeCaps = function () { const gl = this.gl; if (!gl) return; for (const k of ['axial', 'cross']) { const c = this.caps[k]; if (c) { this.disposeMesh(c.mesh); Object.values(c.ibs).forEach(b => delBuf(gl, b.buf)); } } this.caps = {}; };
  VP.dispose = function () {
    this.alive = false; this.stopRec(true); if (this.gl) { this.disposeScene(); const gl = this.gl; for (const k in this.P) { gl.deleteProgram(this.P[k].p); COUNT.programs--; } delBuf(gl, this.ringBuf); gl.deleteTexture(this.lut); COUNT.textures--;
      gl.deleteTexture(this.pk.tex); COUNT.textures--; gl.deleteFramebuffer(this.pk.fbo); COUNT.fbos--; gl.deleteRenderbuffer(this.pk.rb); COUNT.rbos--; const ext = gl.getExtension('WEBGL_lose_context'); if (ext) ext.loseContext(); COUNT.contexts--; this.gl = null; }
    this.ro.disconnect(); this.root.remove();
  };
  const mkMesh = (gl, vb) => {
    const n = vb.n, inter = new Float32Array(n * 6); for (let i = 0; i < n; i++) { inter.set(vb.p.subarray(i * 3, i * 3 + 3), i * 6); inter.set(vb.nm.subarray(i * 3, i * 3 + 3), i * 6 + 3); }
    const m = { n, s: vb.s.subarray(0, n), w: vb.w.subarray(0, n), rg: vb.rg.subarray(0, n), val: new Float32Array(n).fill(-1), vbo: buf(gl, gl.ARRAY_BUFFER, inter), vval: null, ibs: [] };
    m.vval = buf(gl, gl.ARRAY_BUFFER, m.val, gl.DYNAMIC_DRAW); COUNT.meshes++; return m;
  };
  VP.pushVal = function (m) { const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, m.vval); gl.bufferData(gl.ARRAY_BUFFER, m.val, gl.DYNAMIC_DRAW); };

  VP.setGeometry = function (G, key) {
    if (!this.initGL()) return; if (key === this.sceneKey) return; this.sceneKey = key; const gl = this.gl, t0 = performance.now();
    this.disposeScene(); const g = this.g = prepGeom(G), sc = buildScene(g, 144), m = this.mainMesh = mkMesh(gl, sc.vb);
    for (const nm in sc.parts) { const p = sc.parts[nm]; p.ibF = buf(gl, gl.ELEMENT_ARRAY_BUFFER, p.fine.out()); p.ibC = buf(gl, gl.ELEMENT_ARRAY_BUFFER, p.coarse.out()); p.nF = p.fine.n; p.nC = p.coarse.n; p.mesh = m; delete p.fine; delete p.coarse; this.part[nm] = p; }
    const sh = shadowStrip(g); this.shadowBuf = buf(gl, gl.ARRAY_BUFFER, sh); this.nShadow = sh.length / 6; this.lineBuf = buf(gl, gl.ARRAY_BUFFER, sc.lines); this.nLines = sc.lines.length / 3; this.buildMs = performance.now() - t0; this.tris = Object.values(this.part).reduce((a, p) => a + p.nF / 3, 0);
    this.capKey = null; this.particles = null; this.fieldKey = null;
    if (!this.camSet) { this.camSet = true; this.setView('iso'); } else this.invalidate();
  };
  VP.rebuildCaps = function () {
    const gl = this.gl, g = this.g, s = this.st; if (!gl || !g) return; const key = [s.axial, s.ang, s.cross, s.xc.toFixed(2), this.sceneKey].join('|'); if (key === this.capKey) return; this.capKey = key; this.disposeCaps();
    const mk = (kind, p) => { const c = capMesh(g, kind, p), mesh = mkMesh(gl, c.vb), ibs = {}; for (const k in c.subs) { const ib = c.subs[k]; ibs[k] = { buf: buf(gl, gl.ELEMENT_ARRAY_BUFFER, ib.out()), n: ib.n }; } this.caps[kind] = { mesh, ibs }; };
    if (s.axial) mk('axial', { ang: s.ang, xOn: s.cross, xc: s.xc });
    if (s.cross) mk('cross', { ang: s.ang, xc: s.xc, half: s.axial });
    this.fieldKey = null;
  };

  /* ---- field, mode, legend ---- */
  VP.setField = function (id, m) {
    this.fieldId = id; this.model = m || this.model; const g = this.g; if (!g) return;
    const mode = this.opts.test ? 'steel' : id === 'assign' ? 'assign' : id === 'elements' ? 'elements' : id === 'plain' || !id ? 'plain' : 'field';
    this.F = this.opts.test ? null : fieldProfile(id, this.model, g); this.mode = this.F ? 'field' : (mode === 'field' ? 'plain' : mode); this.chanOnly = !!(this.F && !this.F.P[1] && this.F.P[2] && !this.F.P[3]); this.gasOnly = !!(this.F && this.F.P[0] && !this.F.P[1] && !this.F.P[2] && !this.F.P[3]); this.fieldKey = null; this.fieldVer = (this.fieldVer || 0) + 1;
    if (this.st.axial === this.autoCut) { const cut = this.mode !== 'plain'; if (cut !== this.st.axial) this.capKey = null; this.st.axial = this.autoCut = cut; if (this.syncPanel) this.syncPanel(); }      // whole as a finished engine, cut open for results, until someone sets the cut
    this.renderLegend();
  };
  VP.refreshField = function () {  // updates the per-vertex values after the field, the cut meshes or a transient frame changed
    const gl = this.gl; if (!gl || !this.mainMesh) return; applyField(this.mainMesh, this.F); this.pushVal(this.mainMesh);
    for (const k in this.caps) { applyField(this.caps[k].mesh, this.F); this.pushVal(this.caps[k].mesh); }
  };
  VP.lutUpdate = function () {
    const gl = this.gl, f = this.F && this.F.id, cols = C.fieldCols(f), key = cols[0] + cols[cols.length - 1] + '|' + cols.length; if (this.lutKey === key) return; this.lutKey = key;
    const nb = C.NB(), px = new Uint8Array(nb * 4); cols.forEach((h, i) => { const c = hex(h); px.set([c[0] * 255, c[1] * 255, c[2] * 255, 255].map(Math.round), i * 4); });
    gl.bindTexture(gl.TEXTURE_2D, this.lut); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, nb, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, px);
  };
  VP.renderLegend = function () {
    const F = this.F, el = this.leg; if (!F) { el.hidden = true; el.innerHTML = ''; return; }
    const pal = A.cmap === 'rainbow' ? C.RAINBOW : C.PERCEPT, lv = []; for (let i = 6; i >= 0; i--) lv.push(F.lo + (F.hi - F.lo) * i / 6);
    el.hidden = false; el.innerHTML = '<div class="lt">' + H(F.name) + '</div><div class="lsc"><div>' + C.swatch(C.fieldCols(F.id)) + '</div><div>' + lv.map(v => '<div class="lr"><span>' + fmtv(F.id, v) + '</span></div>').join('') + '</div></div><div class="lu">' + H(F.unit || '') + '</div>'
      + (this.st.flow ? '<div class="lk"><div class="lu" style="margin-top:4px;border-top:1px solid #bbb;padding-top:3px">Particles: coolant T, K</div><div class="pgrad" style="background:linear-gradient(90deg,' + pal.join(',') + ')"></div><div class="prow"><span>' + Math.round(this.tbRange()[0]) + '</span><span>' + Math.round(this.tbRange()[1]) + '</span></div></div>' : '') + C.legStrip(H(F.name + (F.unit ? ', ' + F.unit : '')), F.lo, F.hi, v => fmtv(F.id, v), C.fieldCols(F.id));
  };
  VP.tbRange = function () { const L = this.model && this.model.L; if (!L) return [293, 600]; const a = L.T_b.filter(Number.isFinite); return [Math.min(...a), Math.max(...a)]; };

  /* ================================================================ camera ================================================================ */
  VP.basis = function () { const c = this.cam, cp = Math.cos(c.pitch), b = [Math.sin(c.yaw) * cp, Math.sin(c.pitch), Math.cos(c.yaw) * cp], r = vnorm(vcross([0, 1, 0], b)), u = vcross(b, r); return { b, r, u }; };
  VP.size = function () { const r = this.root; return this.shot ? this.shot.slice() : [Math.max(1, r.clientWidth), Math.max(1, r.clientHeight)]; };
  VP.halfH = function () { return this.cam.dist * Math.tan(this.cam.fov / 2); };
  VP.fit = function () {
    const g = this.g; if (!g) return; const { b, r, u } = this.basis(), [W, Hh] = this.size(); if (W < 50 || Hh < 50) { this.needFit = true; return; } this.needFit = false; const asp = W / Hh, c = this.cam, ctr = [(g.x0 + g.x1) / 2, 0, 0], room = !this.shot && W < C.SLIM ? Math.max(0.3, 1 - 110 / Hh) : 1, ty0 = Math.tan(c.fov / 2) * 0.93, tx = ty0 * asp, ty = ty0 * room; let d = 1;      // a narrow view has the buttons above the engine and the colour key below it
    c.target = ctr; const R = Math.max(g.rmax, ...Object.values(this.fitCache || {}).map(e => e.reach));
    const F_ = Object.values(this.fitCache || {}), x0 = Math.min(g.x0 - 22, ...F_.map(e => e.x0)), x1 = Math.max(g.x1, ...F_.map(e => e.x1));
    c.target = [(x0 + x1) / 2, 0, 0]; ctr[0] = c.target[0];
    for (const x of [x0, x1]) for (const y of [-R, R]) for (const z of [-g.rmax, g.rmax]) { const p = vsub([x, y, z], ctr), px = vdot(p, r), py = vdot(p, u), pz = vdot(p, b); d = Math.max(d, c.ortho ? Math.max(Math.abs(py) / ty, Math.abs(px) / tx) : Math.max(Math.abs(px) / tx + pz, Math.abs(py) / ty + pz)); }
    c.dist = d; this.invalidate();
  };
  VP.setView = function (name) { const v = VIEWS[name] || VIEWS.iso; this.cam.yaw = v[0] * D2R; this.cam.pitch = v[1] * D2R; this.fit(); this.updateBar(); };
  VP.zoomAt = function (k, px, py) {
    const c = this.cam, { r, u } = this.basis(), [W, Hh] = this.size(), hh = this.halfH(), hw = hh * W / Hh, nx = (px / W) * 2 - 1, ny = 1 - (py / Hh) * 2;
    const P = [c.target[0] + r[0] * nx * hw + u[0] * ny * hh, c.target[1] + r[1] * nx * hw + u[1] * ny * hh, c.target[2] + r[2] * nx * hw + u[2] * ny * hh];
    k = clamp(k, 0.02 / c.dist, 3000 / c.dist); c.target = [P[0] + (c.target[0] - P[0]) * k, P[1] + (c.target[1] - P[1]) * k, P[2] + (c.target[2] - P[2]) * k]; c.dist *= k; this.lod(); this.invalidate();
  };
  VP.matrices = function () {
    const c = this.cam, { b, u } = this.basis(), [W, Hh] = this.size(), asp = W / Hh, R = (this.g ? this.g.x1 - this.g.x0 : 300);
    const eye = [c.target[0] + b[0] * c.dist, c.target[1] + b[1] * c.dist, c.target[2] + b[2] * c.dist], V_ = lookAt(eye, c.target, [0, 1, 0]); let Pm;
    if (c.ortho) { const hh = this.halfH(); Pm = ortho(hh * asp, hh, c.dist - 3 * R, c.dist + 3 * R); } else Pm = persp(c.fov, asp, Math.max(0.05, c.dist * 0.02), c.dist + 3 * R);
    const o = { V: V_, P: Pm, MVP: mul(Pm, V_), eye }; return this.tweak ? this.tweak(o) : o;
  };
  VP.lod = function () { this.lodUntil = performance.now() + 170; if (!this._lt) this._lt = setTimeout(() => { this._lt = 0; this.invalidate(); }, 190); };

  /* ================================================================ drawing ================================================================ */
  VP.invalidate = function () { if (V.looks) V.looks.stop(this); if (this.dirty || !this.alive) return; this.dirty = true; requestAnimationFrame(t => this.frame(t)); };
  VP.frame = function (t) {
    this.dirty = false; if (!this.alive || !this.root.isConnected || this.shot) return; if (this.needFit && !this.bu) this.fit(); const dt = this.lastT ? Math.min(0.1, (t - this.lastT) / 1000) : 0.016; this.lastT = t;
    if (this.st.turn && !REDUCED()) { this.cam.yaw -= dt * 0.5; this.lod(); }
    if (this.bu) V.build.tick(this, dt);
    if (this.st.flow) this.stepParticles(dt);
    this.draw(); this.stats.frames++; if (!this.stats.t0) this.stats.t0 = t; if (t - this.stats.t0 > 1000) { this.stats.fps = Math.round(this.stats.frames * 1000 / (t - this.stats.t0)); this.stats.frames = 0; this.stats.t0 = t; }
    if (this.rec) this.recFrame();
    const moving = (this.st.turn && !REDUCED()) || (this.st.flow && !REDUCED()) || this.rec || this.anim; this.lastT = moving ? t : 0; if (moving) this.invalidate(); else if (V.looks) V.looks.idle(this);
  };
  const partVisible = (S, p) => {
    const s = S.st; if (p.group === 'gas' && S.gasOnly) return true; if (!s[p.group]) return false; if (p.name === 'rib' && !S.bu) return !(s.closeout && s.alpha >= 0.98) || S.chanOnly; if (p.name === 'cli' && !s.closeout) return false; return true;
  };
  VP.setUniforms = function (P, m) {
    const gl = this.gl, s = this.st, u = P.u, al = s.ang * D2R;
    gl.uniformMatrix4fv(u.uMVP, false, m.MVP); if (u.uMV) gl.uniformMatrix4fv(u.uMV, false, m.V);
    gl.uniform2f(u.uAx, Math.cos(al), Math.sin(al)); gl.uniform1f(u.uAxOn, s.axial ? 1 : 0); gl.uniform1f(u.uXOn, s.cross ? 1 : 0); gl.uniform1f(u.uXc, s.xc);
    if (u.uOrtho) gl.uniform1f(u.uOrtho, this.cam.ortho ? 1 : 0);
  };
  VP.bindMesh = function (mesh) { const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, mesh.vbo); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12); gl.bindBuffer(gl.ARRAY_BUFFER, mesh.vval); gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 1, gl.FLOAT, false, 0, 0); };
  VP.drawList = function () {  // [{mesh, ib, n, base, id, alpha, group}]
    if (this.bu) return V.build.apply(this);
    return this.heroDraws() || this.partDraws().concat(this.fitDraws());
  };
  VP.partDraws = function () {      // the engine's own parts and cut faces
    const L = [], s = this.st, coarse = performance.now() < this.lodUntil, wire = A.wire, a = wire ? 0.13 : 1;
    const fc = this.faultCh;
    for (const nm in this.part) { const p = this.part[nm]; if (!partVisible(this, p) || (/^man_/.test(nm) && (this.fitCache || {})['body-cut-head-ring'] && this.shiny())) continue; if (/^chh\d+$/.test(nm) && +nm.slice(3) !== fc) continue; const tr = (p.group === 'closeout' && (s.alpha < 0.98)) || (p.group === 'gas' && !this.gasOnly) || (this.chanOnly && (p.name === 'hot' || p.group === 'closeout' || p.name === 'rib')); let alpha = p.group === 'gas' ? (this.gasOnly ? 1 : 0.3) : p.group === 'closeout' ? s.alpha : 1; const ghost = this.chanOnly && (p.name === 'hot' || p.group === 'closeout' || p.name === 'rib'); if (ghost) alpha = Math.min(alpha, 0.16);
      L.push({ mesh: p.mesh, ib: coarse ? p.ibC : p.ibF, n: coarse ? p.nC : p.nF, base: p.base, id: p.id, alpha: alpha * a, tr: tr || wire, off: p.name === 'cli' || p.name === 'gas' ? 1 : /^chh/.test(nm) ? -1 : 0, hi: /^chh/.test(nm) ? 1 : 0, reg: p.reg, t: p.t, name: p.name, group: p.group, whole: p.group === 'gas' && this.gasOnly }); }      // a field of the gas is drawn on the whole gas body, inside the cut wall
    const mapk = { liner: 'liner', rib: 'liner', cl: 'shell', gas: 'coolant' }, SUBS = ['liner', 'rib', 'cl', 'gas'];
    for (const kind of ['axial', 'cross']) { const c = this.caps[kind]; if (!c) continue; for (const k in c.ibs) { const grp = k === 'gas' ? 'gas' : k === 'cl' ? 'closeout' : 'liner'; if (k === 'gas' && this.gasOnly && kind === 'axial') continue; if (!s[grp] && !(grp === 'gas' && this.gasOnly)) continue; const alpha = k === 'gas' ? (this.gasOnly ? 1 : 0.55) : k === 'cl' ? Math.max(s.alpha, 0.55) : 1; L.push({ mesh: c.mesh, ib: c.ibs[k].buf, n: c.ibs[k].n, base: k === 'gas' ? 'coolant' : mapk[k], id: 10 + (kind === 'axial' ? 0 : 4) + SUBS.indexOf(k), alpha: alpha * a, tr: (k === 'gas' && !this.gasOnly) || alpha < 0.98 || wire, off: 0, cap: 1, name: 'cap_' + k, group: grp, capKey: k }); } }
    return L;
  };
  /* the Metal and Full render looks of the plain view draw the finished engine (js/hero.js) in place of the engine's parts and caps */
  VP.hero = function () {
    if ((this.opts.ext && this.g && (!this.g.nb || this.g.raw.bare)) || !(C.HERO && V.looks && this.shiny() && !this.F && this.g)) return false; const look = V.looks.look(), s = this.st;
    return look === 'full' || (look === 'metal' && (this.bu || this.whole || (s.liner && s.closeout && s.alpha >= 0.98 && !s.axial && !s.cross && !s.gas && !s.flow)) && !(C.FIT && C.FIT.paint()));      // cut open or taken apart, the Metal look shows the engine's own parts
  };
  VP.heroDraws = function () {
    if (!this.hero()) return null; const H_ = C.HERO.meshes(() => this.invalidate()); if (!H_) return null;
    return this.fitDraws(H_);
  };
  /* inlet and outlet fittings (config `fittings`, js/fittings.js), plain view only: on the tapped bosses that the CAD parts build */
  VP.fitDraws = function (hero, build) {      // `build`: with the two walls that only the build-up shows
    const F = (engine.cfg && engine.cfg.fittings) || {}, K = (engine.cfg && engine.cfg.collector) || {}, man = K.route === 'manifold', g = this.g, gl = this.gl, out = [], want = {};
    if (!C.FIT || !g) return out; this.fitCache = this.fitCache || {}; const redraw = () => this.invalidate(), bare = this.solids;      // `solids`: a picture of a part brings its own (js/views3.js)
    if (bare) Object.assign(want, bare());
    else if (this.extParts) Object.assign(want, this.extParts);      /* the flange and bolts of a nozzle extension (st_extension.js) */
    /* a mesh whose positions are already in view coordinates */
    const asIs = M => ({ P: M.positions, N: M.normals, turn: v => v, shift: [0, 0, 0] });
    const solid = hero && hero.meshes.some(M => /^body-/.test(M.name));      // the solid engine brings its own raised engraving, and the two walls of the build-up
    if (hero) { for (const M of hero.meshes) if (M.finish !== 'cut' && (build || !/^build-/.test(M.name))) want['hero-' + M.name] = { key: ['hero', M.name, this.sceneKey, hero.key].join('|'), group: 'hero-' + M.finish, P: M.P, N: M.N, index: M.index, tint: M.tint, colour: hero.colour, shade: hero.mottle && hero.colour.map((c, i) => Math.pow(hero.mottle[i] / c, 1 / 2.2)), turn: p => p, shift: [this.g.x0, 0, 0] }; }
    else if (!bare && this.shiny()) {
      const B = C.BODY && C.BODY.meshes(redraw), bodyKey = B ? JSON.stringify(engine.cfg) : '';
      for (const port of ['inlet', 'outlet']) {      /* on the bosses that the CAD parts build (/api/body `ports`): the middle of the face, then the way out of it */
        const spec = F[port], at = B && B.ports && B.ports[port]; if (!spec || !at) continue; const M = C.FIT.mesh(spec, redraw); if (!M) continue;
        const d = at.slice(3), e = vnorm(vcross(d, Math.abs(d[0]) < 0.9 ? [1, 0, 0] : [0, 0, 1])), f = vcross(d, e);
        want[port] = { key: [port, this.sceneKey, C.FIT.key(spec), at].join('|'), group: 'fit', P: M.positions, N: M.normals, turn: v => d.map((_, i) => v[0] * d[i] + v[1] * e[i] + v[2] * f[i]), shift: [g.x0 + at[0], at[1], at[2]] };      // mesh (u, a, b): u out of the port
      }
      for (const M of (B ? B.meshes : [])) if (!(/^cut-.*-ring$/.test(M.name) && !this.st.closeout)) want['body-' + M.name] = { key: ['body', M.name, this.sceneKey, bodyKey].join('|'), group: /^(ref-|mount-(plate|gimbal))/.test(M.name) ? 'fit' : /^mount-(face|pin)/.test(M.name) ? 'mach' : 'body', P: M.positions, N: M.normals, turn: p => p, shift: [g.x0, 0, 0] };
      const F3 = man && C.FIT.paint();      // a CFD result colours the manifold, on the same banded legend as the other fields
      if (F3) { const lo = Math.min(...F3.values), hi = Math.max(...F3.values), P = [], N = [], val = [];
        for (let i = 0; i + 2 < F3.triangles.length; i += 3) { const [a, b, c] = F3.triangles.slice(i, i + 3).map(k => F3.positions.slice(3 * k, 3 * k + 3).map((v, j) => v + (j ? 0 : g.x0))), n = vnorm(vcross(vsub(b, a), vsub(c, a)));
          for (let k = 0; k < 3; k++) { P.push(...[a, b, c][k]); N.push(...n); val.push((F3.values[F3.triangles[i + k]] - lo) / (hi - lo || 1)); } }
        want.manifold = { key: ['paint', this.sceneKey, F3.name, lo, hi].join('|'), group: 'col', P, N, val, turn: v => v, shift: [0, 0, 0] }; }
      else if (man) { const M = C.FIT.manifold(g, redraw); if (M) want.manifold = Object.assign({ key: ['manifold', this.sceneKey, JSON.stringify(M.sizes)].join('|'), group: 'col' }, asIs(M)); }
    }
    if (!bare && (hero || this.shiny())) {      /* engraving, on the engine's own parts and on the finished body of the Full render look */
      const E = C.ENGRAVE && C.ENGRAVE.meshes(redraw), engKey = E ? JSON.stringify(engine.cfg) : '';
      for (const M of (E || [])) if (M.positions && !(solid && M.mode !== 'cut')) {
        const cut = M.mode === 'cut', full = hero && !cut;
        want['eng-' + M.index] = { key: ['eng', M.index, this.sceneKey, engKey, hero ? hero.key : ''].join('|'), group: cut ? 'engcut' : full ? 'hero-body' : 'body', P: M.positions, N: M.normals, turn: p => p, shift: [g.x0, 0, 0],
          tint: full ? new Float32Array(M.positions.length / 3) : undefined, colour: full ? hero.colour : undefined };
      }
    }
    for (const name in this.fitCache) if (want[name] ? want[name].key !== this.fitCache[name].key : !this.bu && !bare) { const e = this.fitCache[name]; this.disposeMesh(e.mesh); delBuf(gl, e.ib); delete this.fitCache[name]; this.needFit = true; this.invalidate(); }
    for (const name in want) {
      const w = want[name]; let e = this.fitCache[name];
      if (!e) {
        const vb = new VB(w.P.length / 3 + 16), ib = new IB(); let reach = 0, x0 = Infinity, x1 = -Infinity, cy = 0, cz = 0;
        for (let i = 0; i < w.P.length; i += 3) { const p = w.turn([w.P[i], w.P[i + 1], w.P[i + 2]]), n = w.turn([w.N[i], w.N[i + 1], w.N[i + 2]]), x = w.shift[0] + p[0], y = w.shift[1] + p[1], z = w.shift[2] + p[2]; reach = Math.max(reach, Math.hypot(y, z)); x0 = Math.min(x0, x); x1 = Math.max(x1, x); cy += 3 * y / w.P.length; cz += 3 * z / w.P.length; vb.add(x, y, z, n[0], n[1], n[2], g.sOf(x), 0, 3); }
        if (w.index) ib.a = w.index, ib.n = w.index.length; else for (let i = 0; i + 2 < w.P.length / 3; i += 3) ib.tri(i, i + 1, i + 2);
        e = this.fitCache[name] = { key: w.key, mesh: mkMesh(gl, vb), ib: buf(gl, gl.ELEMENT_ARRAY_BUFFER, ib.out()), n: ib.n, reach, x0, x1, cy, cz, field: !!w.val };
        if (w.val) { e.mesh.val.set(w.val); this.pushVal(e.mesh); }
        if (w.tint) { for (let i = 0; i < w.tint.length; i++) e.mesh.val[i] = -1 - w.tint[i]; this.pushVal(e.mesh); e.colour = w.colour; e.shade = w.shade; }
        this.needFit = true; this.invalidate();      // the view grows to hold it
      }
      out.push({ field: e.field, mesh: e.mesh, ib: e.ib, n: e.n, base: w.group === 'col' ? 'coolant' : 'shell', id: 0, alpha: 1, tr: false, off: 0, hi: w.group === 'engcut' || w.paint ? 1 : 0, paint: w.paint, fin: w.fin, reg: 3, t: 0, name: 'fit-' + name, group: w.group, colour: e.colour, shade: e.shade, whole: !!hero || !!bare || w.group === 'col' });      // the axial cut takes the features off with the wall they stand on
    }
    return out;
  };
  VP.shiny = function () { return this.mode === 'plain' && !this.opts.test && !A.wire; };
  VP.metal = function (d) { return this.shiny() && d.group !== 'gas' && !(V.looks && V.looks.look() === 'simple'); };
  VP.drawSet = function (P, list, m, pick) {
    const gl = this.gl, u = P.u;
    for (const d of list) {
      if (!d.n) continue; this.bindMesh(d.mesh); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, d.ib);
      if (pick) gl.uniform1f(u.uId, d.id); else { const mode = this.mode === 'field' ? 'field' : this.mode; const col = baseColour(d.cap && !this.F ? 'cut' : d.base, this.opts.test ? 'steel' : (mode === 'assign' || mode === 'elements') ? mode : mode === 'field' ? 'field' : 'plain'); gl.uniform3fv(u.uBase, col); gl.uniform1f(u.uAlpha, d.alpha); gl.uniform1f(u.uBright, d.cap && !this.tone ? 1.12 : 1); gl.uniform1f(u.uFlatOn, d.hi ? 1 : 0); gl.uniform1f(u.uMetal, this.metal(d) && !d.field ? 1 : 0); if (this.metal(d) && !d.field) { const f = d.fin ? d.fin.slice() : this.tone && this.tone(d) ? this.tone(d) : d.group === 'hero-body' ? [srgb(d.colour.map((c, i) => c * (d.colour[0] > 2 * d.colour[1] ? [1, 1.08, 1.1][i] : 1.3))), 0.5, 0.25, 0.15, 0] : finishOf(this.liner || (engine.cfg && engine.cfg.liner), d.group, d.cap, this.st.fin); if (d.group === 'hero-steel' && V.looks.look() === 'full') f[0] = '#bcc0c9'; if (f[0] === 'faced') f[0] = srgb(d.colour.map((c, i) => Math.min((d.colour[0] > 2 * d.colour[1] ? [1.7, 2.5, 2.6][i] : 1.6) * c, 0.9))); gl.uniform3fv(u.uBase, hex(f[0])); gl.uniform3fv(u.uShade, d.group === 'hero-steel' ? [0.45, 0.45, 0.48] : d.shade || [0.62, 0.54, 0.6]); gl.uniform1f(u.uRough, f[1]); gl.uniform1f(u.uLamp, d.group === 'hero-steel' ? 1 : d.group === 'hero-blast' ? 0.4 : 0); gl.uniform3f(u.uFin, f[2], f[3], f[4]); gl.uniform1f(u.uPx, 2 * this.halfH() / Math.min(this.canvas.height, 1080)); } if (d.group === 'body' && d.name.startsWith('fit-eng') && this.metal(d)) gl.uniform3fv(u.uBase, hex(finishOf(engine.cfg && engine.cfg.liner, d.group, d.cap, this.st.fin)[0]).map(c => c * 0.68)); if (d.hi) gl.uniform3f(u.uFlat, ...(d.paint ? d.paint : d.group === 'engcut' ? [0.2, 0.11, 0.08] : [0.86, 0.12, 0.12])); }
      gl.uniform1f(u.uAxOn, this.st.axial && !d.whole ? 1 : 0); gl.uniform1f(u.uXOn, d.clip != null || this.st.cross ? 1 : 0); gl.uniform1f(u.uXc, d.clip != null ? d.clip : this.st.xc); gl.uniform1f(u.uXLoOn, d.lo != null ? 1 : 0); gl.uniform1f(u.uXLo, d.lo || 0); gl.uniform1f(u.uArc, d.arc != null ? d.arc : 0); gl.uniform3fv(u.uShift, d.shift || [0, 0, 0]);
      if (d.off) { gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(d.off * 1, d.off * 1); } else if (!d.cap) { gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(0.5, 0.5); } else gl.disable(gl.POLYGON_OFFSET_FILL);
      gl.drawElements(gl.TRIANGLES, d.n, gl.UNSIGNED_INT, 0);
    }
    gl.disable(gl.POLYGON_OFFSET_FILL);
  };
  VP.sizeCanvas = function () {
    const [W, Hh] = this.size(), dpr = this.shot ? 1 : Math.min(window.devicePixelRatio || 1, 2), w = Math.round(W * dpr), h = Math.round(Hh * dpr), c = this.canvas;
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } return [w, h];
  };
  VP.draw = function () {
    if (!this.gl || this.lost || !this.g || !this.mainMesh) return; this.faultCh = C.faultChannel ? C.faultChannel(this) : -1; const gl = this.gl, s = this.st, [w, h] = this.sizeCanvas(); this.rebuildCaps();
    this.lutUpdate(); if (this.fieldKey !== this.fieldVer + '|' + this.capKey) { this.fieldKey = this.fieldVer + '|' + this.capKey; this.refreshField(); }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.disable(gl.CULL_FACE); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const m = this.matrices(), list = this.drawList(), P = this.P.main; if (this.metal({}) && !(V.looks && V.looks.look() === 'full')) this.drawShadow(m); if (V.looks) V.looks.before(this, m, list); gl.useProgram(P.p); this.setUniforms(P, m); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.lut); gl.uniform1i(P.u.uLut, 0); gl.uniform1f(P.u.uNB, C.NB());
    gl.depthMask(true); this.drawSet(P, list.filter(d => !d.tr), m);
    /* edges and cursor ring */
    const PL = this.P.line; gl.useProgram(PL.p); this.setUniforms(PL, m); gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(2);
    if (s.edges || A.wire) { gl.bindBuffer(gl.ARRAY_BUFFER, this.lineBuf); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0); gl.uniform1f(PL.u.uClipOn, 1); gl.uniform4f(PL.u.uCol, 0.04, 0.06, 0.1, 0.8); gl.drawArrays(gl.LINES, 0, this.nLines); }
    gl.useProgram(P.p); gl.depthMask(false); this.drawSet(P, list.filter(d => d.tr), m);   // transparent: closeout, gas
    if (this.bu) V.build.extra(this, m); else if (this.st.flow && this.particles) this.drawParticles(m);
    gl.useProgram(PL.p); if (!this.shot) { if (!this.hero() && !this.bu) this.drawCursor(PL); if (!this.bu) this.drawTC(PL, m); } gl.depthMask(true); gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(2);
    if (!this.shot) { this.drawTriad(m); this.updateCaption(); }
  };
  VP.drawShadow = function (m) {
    if (this.cam.pitch < 0) return; const gl = this.gl, P = this.P.shadow;      // the floor is not drawn over the engine when seen from below
    gl.useProgram(P.p); gl.uniformMatrix4fv(P.u.uMVP, false, m.MVP); gl.uniform1f(P.u.uStr, 0.6 * clamp(this.cam.pitch / 0.25, 0, 1)); gl.disableVertexAttribArray(2);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.shadowBuf); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
    gl.depthMask(false); gl.drawArrays(gl.TRIANGLE_STRIP, 0, this.nShadow); gl.depthMask(true);
  };
  VP.drawCursor = function (PL) {
    const gl = this.gl, g = this.g, x = A.cursor; if (x == null || !g || x < g.x0 || x > g.x1) return; const E = gAt(g, g.sOf(x)), r_ = E.rout + 0.6, a = new Float32Array(97 * 3);
    for (let j = 0; j <= 96; j++) { const t = TAU * j / 96; a[j * 3] = x; a[j * 3 + 1] = r_ * Math.cos(t); a[j * 3 + 2] = r_ * Math.sin(t); }
    gl.bindBuffer(gl.ARRAY_BUFFER, this.ringBuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, a); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.uniform1f(PL.u.uClipOn, 1); gl.uniform4f(PL.u.uCol, 1, 0.95, 0.35, 1); gl.disable(gl.DEPTH_TEST); gl.drawArrays(gl.LINE_STRIP, 0, 97); gl.enable(gl.DEPTH_TEST);
  };
  /* planned thermocouples (r8_tc.js, C.tcMarks3): a radial leader from the outside to the deepest junction and a dot per depth, drawn over the solids.
     Angle 0 is the channel centre (the helix phase at the station); a rib centre is half a pitch round. */
  VP.drawTC = function (PL, m) { (C.tcMarksAll ? C.tcMarksAll() : [C.tcMarks3 && C.tcMarks3()]).forEach(T => this.drawTC1(PL, m, T)); };
  VP.drawTC1 = function (PL, m, T) {
    const gl = this.gl, g = this.g; if (!T || !g || T.x < g.x0 || T.x > g.x1) return;
    const E = gAt(g, g.sOf(T.x)), nl = Math.max(1, g.nb * (E.br >= 2 ? 2 : 1)), th = E.th + (T.angleMode === 'rib' ? Math.PI / nl : T.angleMode === 'custom' ? T.angle * D2R : 0);
    const c = Math.cos(th), sn = Math.sin(th), dmax = Math.max(...T.depths), rd = d => E.r + d, rout = E.rout + 0.6;
    const ln = new Float32Array([T.x, rout * c, rout * sn, T.x, rd(dmax) * c, rd(dmax) * sn]);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.ringBuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, ln); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.uniform1f(PL.u.uClipOn, 0); gl.uniform4f(PL.u.uCol, 1, 0.82, 0.25, 1); gl.disable(gl.DEPTH_TEST); gl.drawArrays(gl.LINES, 0, 2);
    const P = this.P.pt, d = new Float32Array(T.depths.length * 6); T.depths.forEach((dp, i) => d.set([T.x, rd(dp) * c, rd(dp) * sn, 1, 0.82, 0.25], i * 6));
    if (!this.tcBuf) this.tcBuf = buf(gl, gl.ARRAY_BUFFER, new Float32Array(12 * 6), gl.DYNAMIC_DRAW);
    gl.useProgram(P.p); this.setUniforms(P, m); gl.bindBuffer(gl.ARRAY_BUFFER, this.tcBuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, d);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
    gl.uniform1f(P.u.uSize, Math.max(6, 9 * Math.min(window.devicePixelRatio || 1, 2) * clamp(260 / this.cam.dist, 0.7, 2.2))); gl.drawArrays(gl.POINTS, 0, T.depths.length);
    gl.disableVertexAttribArray(1); gl.enable(gl.DEPTH_TEST); gl.useProgram(PL.p);
  };
  VP.drawTriad = function (m) {
    const c = this.tri.getContext('2d'), W = this.tri.width, { r, u, b } = this.basis(); c.clearRect(0, 0, W, W); const o = [W * 0.34, W * 0.66], L = W * 0.27;
    const axes = [['X', [1, 0, 0], '#e8392f'], ['Y', [0, 1, 0], '#2fc454'], ['Z', [0, 0, 1], '#4a86f0']].map(([n, v, col]) => ({ n, col, x: vdot(v, r), y: -vdot(v, u), z: vdot(v, b) })).sort((a_, b_) => a_.z - b_.z);
    c.lineWidth = 3; c.lineCap = 'round'; c.font = 'bold 15px Verdana,sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
    for (const a of axes) { c.strokeStyle = a.col; c.beginPath(); c.moveTo(o[0], o[1]); c.lineTo(o[0] + a.x * L, o[1] + a.y * L); c.stroke(); c.fillStyle = '#fff'; c.fillText(a.n, o[0] + a.x * (L + 12), o[1] + a.y * (L + 12)); }
    c.fillStyle = '#2755d6'; c.beginPath(); c.arc(o[0], o[1], 3.2, 0, TAU); c.fill();
  };
  VP.updateCaption = function () {
    const o = this.opts, F = this.F, s = this.st, t = [], slim = this.root.clientWidth < C.SLIM;
    t.push((o.title || (engine.cfg && engine.cfg.name) || 'engine') + ' (BSEP-Sim)'); if (this.hero() && !this.bu) t.push(C.HERO.caption()); t.push(o.test ? (A.frozen ? 'Frozen copy, geometry locked' : 'The open design, not frozen') : (F ? 'Primary var: ' + F.name : 'Model: ' + (nameOf(this.fieldId) || 'Plain')));
    if (o.ext) t.push(o.ext); const n = t.length; t.push([this.cam.ortho ? 'Orthographic' : 'Perspective', s.axial ? 'axial cut ' + Math.round(s.ang) + '°' : '', s.cross ? 'section x ' + C.mmT(s.xc, 1) : ''].filter(Boolean).join(', '));
    if (F && F.id === 'press' && this.model && this.model.pressNote && !o.test) { t[1] += ', ' + ku('P') + '(abs)'; t.push(...this.model.pressNote); }
    if (this.faultCh >= 0) t.push('Faulty channel (' + (this.faultCh + 1) + ' of ' + this.g.nb + ') in red');
    const tcm = (C.tcMarksAll ? C.tcMarksAll() : [C.tcMarks3 && C.tcMarks3()]).filter(v => v && this.g && v.x >= this.g.x0 && v.x <= this.g.x1); if (tcm.length) t.push('Thermocouples (' + tcm[0].depths.length + ' each) at x ' + tcm.map(v => kd('Lmm', v.x * 1e-3, U.l === 'in' ? 2 : 1)).join(', ') + ' ' + ku('Lmm') + ', depths ' + tcm[0].depths.map(v => sig(KIND.Lmm.to(v * 1e-3), 3)).join(', ') + ' ' + ku('Lmm'));
    const txt = this._cap = t.join('\n'), shown = slim ? t.slice(1, n - 1).concat(t.slice(n + 1)).join('\n') : txt; if (this.capEl.textContent !== shown) this.capEl.textContent = shown;      // a narrow view keeps only what its key and the page title do not say
  };

  /* ---- coolant particles ---- */
  VP.initParticles = function () {
    const g = this.g; if (!g || !g.nb) return null; const NP = 1100, segs = [], n = g.n;
    for (let b = 0; b < g.nb; b++) segs.push({ ang: TAU * b / g.nb, ia: 0, ib: n - 1 });
    for (let b = 0; b < g.nb; b++) { let i = 0; while (i < n) { if (g.br[i] >= 2) { let j = i; while (j + 1 < n && g.br[j + 1] >= 2) j++; if (j > i) segs.push({ ang: TAU * (b + 0.5) / g.nb, ia: i, ib: j }); i = j + 1; } else i++; } }
    const tot = segs.reduce((a, s_) => a + (s_.ib - s_.ia), 0), P = [];
    for (let k = 0; k < NP; k++) { let u = Math.random() * tot, sg = segs[0]; for (const s_ of segs) { if (u < s_.ib - s_.ia) { sg = s_; break; } u -= s_.ib - s_.ia; } P.push({ sg, s: sg.ia + u, a: Math.random(), b: Math.random() }); }
    /* mm of channel per station (the channel winds at the helix angle up the sloping wall), and how much the flow is slowed so that the fastest coolant takes about 2.5 s from end to end */
    const mm = g.k.map((k, i) => g.dx * k / g.cps[i]), L = this.model && this.model.L, vmax = L ? Math.max(...L.velocity.filter(Number.isFinite)) : 10;
    return { P, NP, mm, slow: Math.max(1, vmax * 1000 * 2.5 / mm.reduce((a, v) => a + v, 0)), pos: new Float32Array(NP * 3), col: new Float32Array(NP * 3) };
  };
  /* a point of the channel whose centre angle is ang, at station s; a and b (0 to 1) place it across the width and the height */
  VP.chanAt = function (ang, s, a, b) {
    const g = this.g, i = clamp(Math.floor(s), 0, g.n - 2), x = g.x[i] + (g.x[i + 1] - g.x[i]) * (s - i), E = gAt(g, s);
    return { x, E, th: E.th + ang - E.wc / (2 * E.rin) + (E.fl * 0.5 + (a - 0.5) * E.fl * 0.55) / E.rin, rho: E.rin + E.h * (0.15 + 0.7 * b) };
  };
  VP.stepParticles = function (dt) {
    const g = this.g; if (!g || !g.nb) return; if (!this.particles) { this.particles = this.initParticles(); if (!this.particles) return; }
    const pt = this.particles, L = this.model && this.model.L, pal = (A.cmap === 'rainbow' ? C.RAINBOW : C.PERCEPT).map(hex), [tlo, thi] = this.tbRange(), dir = g.flow, n = g.n;
    const vAt = x => L && L.velocity ? interp(L.x, L.velocity, x) : 10, tAt = x => L && L.T_b ? interp(L.x, L.T_b, x) : 300, move = REDUCED() ? 0 : 1;
    for (let k = 0; k < pt.NP; k++) {
      const p = pt.P[k], sg = p.sg; if (move) { const at = clamp(Math.round(p.s), 0, n - 1); p.s += dir * dt * vAt(g.x[at]) * 1000 / pt.slow / pt.mm[at]; if (dir > 0 ? p.s > sg.ib : p.s < sg.ia) p.s = dir > 0 ? sg.ia : sg.ib; }
      const c = this.chanAt(sg.ang, p.s, p.a, p.b), x = c.x;
      pt.pos[k * 3] = x; pt.pos[k * 3 + 1] = c.rho * Math.cos(c.th); pt.pos[k * 3 + 2] = c.rho * Math.sin(c.th);
      const tt = clamp((tAt(x) - tlo) / ((thi - tlo) || 1), 0, 1) * 11, c0 = pal[Math.floor(tt)], c1 = pal[Math.min(11, Math.floor(tt) + 1)], fr = tt - Math.floor(tt);
      for (let q_ = 0; q_ < 3; q_++) pt.col[k * 3 + q_] = c0[q_] + (c1[q_] - c0[q_]) * fr;
    }
  };
  VP.drawParticles = function (m) {
    const gl = this.gl, pt = this.particles, P = this.P.pt; if (!pt) return; if (!this.ptBuf) { this.ptBuf = buf(gl, gl.ARRAY_BUFFER, new Float32Array(pt.NP * 6), gl.DYNAMIC_DRAW); }
    const d = new Float32Array(pt.NP * 6); for (let k = 0; k < pt.NP; k++) { d.set(pt.pos.subarray(k * 3, k * 3 + 3), k * 6); d.set(pt.col.subarray(k * 3, k * 3 + 3), k * 6 + 3); }
    gl.useProgram(P.p); this.setUniforms(P, m); gl.bindBuffer(gl.ARRAY_BUFFER, this.ptBuf); gl.bufferData(gl.ARRAY_BUFFER, d, gl.DYNAMIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
    gl.uniform1f(P.u.uSize, Math.max(4, 7.5 * Math.min(window.devicePixelRatio || 1, 2) * clamp(260 / this.cam.dist, 0.7, 2.2))); gl.depthMask(false); gl.drawArrays(gl.POINTS, 0, pt.NP);
    gl.disableVertexAttribArray(1);
  };

  /* ---- picking: render the visible solids into a 1 x 1 target with the pixel under the pointer ---- */
  const IDS = { 1: ['Hot face', 'liner', 0], 2: ['Rib top', 'liner', 1], 3: ['Channel wall', 'coolant', 0], 4: ['Closeout', 'shell', 0], 5: ['Gas', 'core', 0], 8: ['Injector plate', null, 0], 9: ['Manifold', null, 0], 10: ['Cut face, liner', 'liner', 0.5], 11: ['Cut face, rib', 'liner', 1], 12: ['Cut face, closeout', 'shell', 0], 13: ['Cut face, gas', 'core', 0], 14: ['Section, liner', 'liner', 0.5], 15: ['Section, rib', 'liner', 1], 16: ['Section, closeout', 'shell', 0], 17: ['Section, gas', 'core', 0] };
  VP.pick = function (px, py) {
    const gl = this.gl, g = this.g; if (!gl || this.lost || !g || !this.mainMesh) return null; const dpr = this.canvas.width / this.size()[0], cx = Math.floor(px * dpr), cy = Math.floor(this.canvas.height - py * dpr - 1);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.pk.fbo); gl.viewport(-cx, -cy, this.canvas.width, this.canvas.height); gl.disable(gl.BLEND); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.depthMask(true);
    const P = this.P.pick, m = this.matrices(); gl.useProgram(P.p); this.setUniforms(P, m); gl.uniform1f(P.u.uX0, g.x0); gl.uniform1f(P.u.uX1, g.x1);
    const list = this.drawList().filter(d => d.group !== 'fit' && d.group !== 'body' && d.group !== 'mach' && d.group !== 'engcut' && (this.gasOnly || d.id !== 5 && d.id !== 13 && d.id !== 17) && !(d.group === 'closeout' && d.alpha < 0.5)); this.drawSet(P, list, m, true);
    const o = new Uint8Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, o); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.enable(gl.BLEND); gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    if (!o[3]) return null; const x = g.x0 + (o[0] * 256 + o[1]) / 65535 * (g.x1 - g.x0), ang = ((o[2] / 255 - 0.5) * 360 + 360) % 360; return { x, ang, id: o[3], list };
  };
  VP.probeText = function (h) {
    const g = this.g, F = this.F, ri = { core: 0, liner: 1, coolant: 2, shell: 3 }, ent = IDS[h.id] || ['', null, 0]; let txt = 'x ' + C.mmT(h.x, 1) + ', angle ' + Math.round(h.ang) + '°  ' + ent[0];
    if (F && ent[1]) { const v = profAt(F, ri[ent[1]], g.sOf(h.x), ent[2]); if (Number.isFinite(v)) txt += '  ' + F.name + ' ' + fmtv(F.id, v) + ' ' + (F.unit || ''); }
    else if (this.fieldId === 'assign' && ent[1]) txt += '  ' + (ent[1] === 'coolant' ? ((engine.cfg.cooling || [])[0] || {}).coolant : engine.cfg.liner);
    return txt;
  };

  /* ================================================================ interaction ================================================================ */
  VP.bind = function () {
    const S = this, cvs = S.canvas; let drag = null; const ptr = new Map();
    const rect = () => cvs.getBoundingClientRect();
    cvs.addEventListener('contextmenu', e => e.preventDefault());
    cvs.addEventListener('pointerdown', e => {
      cvs.setPointerCapture(e.pointerId); ptr.set(e.pointerId, [e.clientX, e.clientY]); S.probe.hidden = true;
      if (ptr.size === 2) { const [a, b] = [...ptr.values()]; drag = { mode: 'pinch', d0: Math.hypot(a[0] - b[0], a[1] - b[1]), dist0: S.cam.dist }; return; }
      const mode = e.button === 1 || e.shiftKey || (A.tool === 'pan' && e.button === 0) || e.button === 2 ? 'pan' : 'orbit';
      drag = { mode, x: e.clientX, y: e.clientY, yaw: S.cam.yaw, pitch: S.cam.pitch, target: [...S.cam.target], moved: false, cx: e.clientX, cy: e.clientY };
    });
    cvs.addEventListener('pointermove', e => {
      if (ptr.has(e.pointerId)) ptr.set(e.pointerId, [e.clientX, e.clientY]);
      if (!drag) { S.hoverAt(e); return; }
      if (drag.mode === 'pinch' && ptr.size === 2) { const [a, b] = [...ptr.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); S.cam.dist = clamp(drag.dist0 * drag.d0 / Math.max(10, d), 1, 5000); S.lod(); S.invalidate(); return; }
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true; if (!drag.moved) return;
      if (drag.mode === 'orbit') { S.cam.yaw = drag.yaw - dx * 0.0065; S.cam.pitch = clamp(drag.pitch + dy * 0.0065, -89.9 * D2R, 89.9 * D2R); }
      else { const { r, u } = S.basis(), upp = 2 * S.halfH() / S.size()[1]; S.cam.target = [0, 1, 2].map(i => drag.target[i] - r[i] * dx * upp + u[i] * dy * upp); }
      S.lod(); S.invalidate(); S.updateBar();
    });
    const up = e => { ptr.delete(e.pointerId); if (drag && !drag.moved && drag.mode !== 'pinch' && e.button === 0) S.clickAt(e); if (ptr.size < 2 && drag && drag.mode === 'pinch') drag = null; else if (!ptr.size) drag = null; S.invalidate(); };
    cvs.addEventListener('pointerup', up); cvs.addEventListener('pointercancel', up); cvs.addEventListener('pointerleave', () => { S.probe.hidden = true; });
    cvs.addEventListener('wheel', e => { if (!C.wheelZooms(cvs, e)) return; e.preventDefault(); const r = rect(); S.zoomAt(Math.exp(e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0016)), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
    cvs.addEventListener('dblclick', () => S.fit());
    S.root.addEventListener('click', e => { const b = e.target.closest('[data-v3]'); if (b) S.act(b.dataset.v3, b); });
    S.root.addEventListener('input', e => { const t = e.target; if (t.dataset && t.dataset.v3r) S.setRange(t.dataset.v3r, +t.value); });
    S.root.addEventListener('change', e => { const t = e.target; if (t.dataset && t.dataset.v3c) S.setCheck(t.dataset.v3c, t.checked); if (t.dataset && t.dataset.v3fin) { S.st.fin[t.dataset.v3fin] = t.value; S.invalidate(); } if (t.dataset && t.dataset.v3f) S.opts.setField && S.opts.setField(t.value); });
  };
  VP.hoverAt = function (e) {
    if (this._hp) return; const S = this, r = S.canvas.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top; this._hp = requestAnimationFrame(() => {
      S._hp = 0; if (!S.alive || !S.root.isConnected) return; const h = S.pick(px, py), pr = S.probe; if (!h) { pr.hidden = true; return; }
      pr.hidden = false; pr.textContent = S.probeText(h); pr.style.left = Math.min(S.root.clientWidth - pr.offsetWidth - 6, px + 14) + 'px'; pr.style.top = Math.max(2, py - 28) + 'px';
    });
  };
  VP.clickAt = function (e) { const r = this.canvas.getBoundingClientRect(), h = this.pick(e.clientX - r.left, e.clientY - r.top); if (h && this.g) C.setCursor(clamp(h.x, this.g.x0, this.g.x1), 'vp'); };
  VP.act = function (a, el) {
    const s = this.st;
    if (a.startsWith('view:')) { this.setView(a.slice(5)); return; }
    switch (a) {
      case 'persp': this.cam.ortho = !this.cam.ortho; this.fit(); this.updateBar(); break;
      case 'fit': this.fit(); break; case 'edges': s.edges = !s.edges; this.updateBar(); this.invalidate(); break;
      case 'panel': if (this.exp) this.exp.hidden = true; s.panel = !s.panel; this.panel.hidden = !s.panel; this.updateBar(); if (s.panel) this.buildPanel(); break;
      case 'export': V.looks.panel(this); break; case 'png': this.snapshot(); break; case 'rec': this.rec ? this.stopRec() : this.startRec(); break;
      case 'throat': s.xc = this.g.xt; this.syncPanel(); this.capKey = null; this.invalidate(); break;
      case 'split': if (this.g.split != null) { s.xc = this.g.split; this.syncPanel(); this.capKey = null; this.invalidate(); } break;
    }
  };
  VP.setCheck = function (k, v) {
    const s = this.st; s[k] = v;
    if (k === 'flow') { this.particles = null; if (v && s.closeout && s.alpha > 0.5 && !s.axial) { s.alpha = 0.3; this.syncPanel(); } this.renderLegend(); }
    if (k === 'axial' || k === 'cross') this.capKey = null; if (k === 'turn') this.lastT = 0;
    this.syncPanel(); this.updateBar(); this.invalidate();
  };
  VP.setRange = function (k, v) { const s = this.st; if (k === 'alpha') s.alpha = v / 100; else if (k === 'ang') { s.ang = v; this.capKey = null; } else if (k === 'xc') { s.xc = v; this.capKey = null; s.follow = false; } this.syncPanel(true); this.lod(); this.invalidate(); };

  /* ---- bar and panel ---- */
  VP.buildBar = function () {
    const b = (a, t, tip) => '<button class="v3b" data-v3="' + a + '" title="' + (tip || t) + '">' + t + '</button>';
    this.bar.innerHTML = b('view:iso', 'Iso', 'Isometric view') + b('view:front', 'Front', 'Side elevation, axis horizontal') + b('view:top', 'Top', 'Looking down') + b('view:axis', 'Axis', 'Looking along the engine axis') + '<span class="v3s"></span>'
      + b('persp', 'Persp', 'Perspective or orthographic') + b('fit', 'Fit', 'Fit the engine to the view (double click)') + b('edges', 'Edges', 'Channel edges and feature rings') + '<span class="v3s"></span>'
      + (V.looks ? V.looks.select() : '') + b('panel', 'Options', 'Parts, cuts, field, flow') + b('export', 'Export', '4K picture or turntable video') + b('png', ICONS.png, 'Save a PNG') + b('rec', '<span class="v3ic">' + ICONS.rec + '</span><span class="v3t"></span>', 'Record a clip');
    this.updateBar();
  };
  VP.updateBar = function () {
    const s = this.st, set = (a, on, txt) => { const e = q('[data-v3="' + a + '"]', this.bar); if (e) { e.classList.toggle('on', !!on); if (txt != null) e.textContent = txt; } };
    set('persp', this.cam.ortho, this.cam.ortho ? 'Ortho' : 'Persp'); set('edges', s.edges || A.wire); set('panel', s.panel);
    const rb = q('[data-v3="rec"]', this.bar); if (rb) { rb.classList.toggle('on', !!this.rec); const ic = q('.v3ic', rb), on = this.rec ? '1' : '0'; if (ic.dataset.s !== on) { ic.dataset.s = on; ic.innerHTML = this.rec ? ICONS.stop : ICONS.rec; } q('.v3t', rb).textContent = this.rec ? Math.round((performance.now() - this.rec.t0) / 1000) + ' s' : ''; }
  };
  VP.buildPanel = function () {
    const s = this.st, g = this.g, lst = this.fieldList || [], ck = (k, t) => '<label class="v3l"><input type="checkbox" data-v3c="' + k + '"' + (s[k] ? ' checked' : '') + '> ' + t + '</label>';
    const x0 = g ? g.x0 : 0, x1 = g ? g.x1 : 1;
    this.panel.innerHTML = '<div class="v3h">Field</div><select data-v3f="1" class="v3sel">' + lst.map(f => '<option value="' + f[0] + '"' + (f[0] === this.fieldId ? ' selected' : '') + '>' + H(f[1]) + '</option>').join('') + '</select>'
      + '<div class="v3h">Parts</div><div class="v3g">' + PARTS.map(p => ck(p[0], p[1])).join('') + '</div>'
      + '<div class="v3h">Finish (Plain view)</div>' + FIN_PARTS.map(p => '<div class="v3r"><span>' + p[1] + '</span><select class="v3sel" data-v3fin="' + p[0] + '" aria-label="' + p[1] + ' finish">' + FIN_KINDS.map(k => '<option value="' + k[0] + '"' + ((s.fin[p[0]] || 'auto') === k[0] ? ' selected' : '') + '>' + k[1] + '</option>').join('') + '</select></div>').join('')
      + '<div class="v3r"><span>Wall opacity</span><input type="range" min="0" max="100" step="1" data-v3r="alpha" value="' + Math.round(s.alpha * 100) + '"><b data-v3o="alpha">' + Math.round(s.alpha * 100) + ' %</b></div>'
      + '<div class="v3h">Cut</div>' + ck('axial', 'Axial plane')
      + '<div class="v3r"><span>Plane angle</span><input type="range" min="-180" max="180" step="1" data-v3r="ang" value="' + s.ang + '"><b data-v3o="ang">' + Math.round(s.ang) + '°</b></div>'
      + ck('cross', 'Section at x') + '<div class="v3r"><span>x</span><input type="range" min="' + x0 + '" max="' + x1 + '" step="0.25" data-v3r="xc" value="' + s.xc + '"><b data-v3o="xc">' + C.mmT(s.xc, 1) + '</b></div>'
      + '<div class="v3g"><button class="v3b" data-v3="throat">Throat</button><button class="v3b" data-v3="split"' + (g && g.split != null ? '' : ' disabled') + '>Split</button>' + ck('follow', 'Follow cursor') + '</div>'
      + '<div class="v3h">Display</div><div class="v3g">' + ck('flow', 'Coolant flow') + ck('turn', 'Turntable') + '</div>';
  };
  VP.syncPanel = function (light) {
    if (!this.st.panel) return; const s = this.st, set = (k, t) => { const e = q('[data-v3o="' + k + '"]', this.panel); if (e) e.textContent = t; };
    set('alpha', Math.round(s.alpha * 100) + ' %'); set('ang', Math.round(s.ang) + '°'); set('xc', C.mmT(s.xc, 1)); if (light) return; this.buildPanel();
  };

  /* ---- export ---- */
  VP.compose = function () {
    const c = document.createElement('canvas'), [w, h] = [this.canvas.width, this.canvas.height]; c.width = w; c.height = h; const x = c.getContext('2d'), k = w / this.size()[0];
    const gr = x.createLinearGradient(0, 0, 0, h), dark = V.looks && V.looks.look() === 'full'; gr.addColorStop(0, cv('--body-top')); gr.addColorStop(0.45, cv('--body-mid')); gr.addColorStop(0.82, '#9fb2cc'); gr.addColorStop(1, cv('--body-bot')); x.fillStyle = gr; x.fillRect(0, 0, w, h); if (dark) V.looks.paint(x, w, h);
    x.drawImage(this.acc && !this.acc.hidden ? this.acc : this.canvas, 0, 0, w, h); x.drawImage(this.tri, 12 * k, h - 132 * k, 120 * k, 120 * k);
    const F = this.F; if (F) {
      const bx = 14 * k, by = 12 * k, bw = 96 * k, bh = 12 * 13 * k + 34 * k; x.fillStyle = '#fff'; x.fillRect(bx, by, bw, bh); x.strokeStyle = '#444'; x.strokeRect(bx, by, bw, bh);
      x.fillStyle = '#000'; x.font = (11.5 * k) + 'px Verdana,sans-serif'; x.fillText(F.name, bx + 8 * k, by + 15 * k); x.font = (10 * k) + 'px Verdana,sans-serif';
      { const nb = C.NB(), pn = C.fieldCols(F.id); for (let i = 0; i < nb; i++) { x.fillStyle = pn[nb - 1 - i]; x.fillRect(bx + 8 * k, by + (24 + i * 144 / nb) * k, 15 * k, 144 / nb * k + 0.6 * k); } }
      x.fillStyle = '#000'; for (let i = 0; i <= 12; i++) x.fillText(fmtv(F.id, F.lo + (F.hi - F.lo) * (12 - i) / 12), bx + 30 * k, by + (26 + i * 12) * k); x.fillText(F.unit || '', bx + 8 * k, by + (24 + 13 * 12 + 8) * k);
    }
    x.fillStyle = '#fff'; x.font = (10.5 * k) + 'px Verdana,sans-serif'; const L = this._cap.split('\n'); L.forEach((l, i) => x.fillText(l, 140 * k, h - (12 + (L.length - 1 - i) * 14) * k)); return c;
  };
  const shot = (S, ext) => ((engine.cfg && engine.cfg.name) || 'engine').replace(/[^\w.-]+/g, '_') + '_3d_' + (S.fieldId || 'plain') + '.' + ext;      /* design and view */
  VP.snapshot = function () { this.draw(); this.compose().toBlob(bl => { if (bl) saveBlob(bl, shot(this, 'png')); }); };
  VP.startRec = function () {
    if (!videoTypes(true).length) { C.log('This browser cannot record the 3-D view.', 'w'); return; }
    this.draw(); const cv_ = this.recCanvas = this.compose(), stream = cv_.captureStream(30), mime = videoTypes(true)[0], ext = /mp4/.test(mime) ? 'mp4' : 'webm';
    const mr = new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: 6e6 }), chunks = []; mr.ondataavailable = e => e.data.size && chunks.push(e.data);
    mr.onstop = () => { const bl = new Blob(chunks, { type: 'video/' + ext }); this.lastRec = bl.size; if (!this.recDiscard) { if (bl.size > 1000) saveBlob(bl, shot(this, ext)); else C.log('Not saved: the recording is empty.', 'w'); } this.rec = null; this.updateBar(); };
    this.rec = { mr, t0: performance.now(), canvas: cv_ }; this.recDiscard = false; mr.start(250); this.updateBar(); this.invalidate();
  };
  VP.recFrame = function () { const r = this.rec; if (!r) return; const c = this.compose(), x = r.canvas.getContext('2d'); if (c.width === r.canvas.width && c.height === r.canvas.height) { x.clearRect(0, 0, c.width, c.height); x.drawImage(c, 0, 0); } this.updateBar(); };
  VP.stopRec = function (discard) { if (!this.rec) return; this.recDiscard = !!discard; try { this.rec.mr.stop(); } catch (e) { this.rec = null; } };

  /* ---- measure: milliseconds per frame while orbiting (GPU finished each frame) ---- */
  VP.bench = function (n) {
    n = n || 90; const gl = this.gl, y0 = this.cam.yaw, t0 = performance.now(); this.lodUntil = 0; const sync = () => { const o = new Uint8Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, o); }; this.draw(); sync(); const tf = performance.now();
    for (let i = 0; i < n; i++) { this.cam.yaw = y0 + i * 0.03; this.draw(); } sync(); const dtt = performance.now() - tf; this.cam.yaw = y0; this.lodUntil = 0;
    this.lodUntil = performance.now() + 1e5; const tc0 = performance.now(); for (let i = 0; i < n; i++) { this.cam.yaw = y0 + i * 0.03; this.draw(); } sync(); const dtc = performance.now() - tc0; this.lodUntil = 0; this.cam.yaw = y0; this.invalidate();
    return { frames: n, fine_ms: dtt / n, coarse_ms: dtc / n, tris: this.tris, build_ms: this.buildMs, w: this.canvas.width, h: this.canvas.height, v2: !!gl._v2 };
  };

  /* ================================================================ binding: stage viewport and Results ================================================================ */
  const taskG = stage => C.task('g3d', 'geom3d', { nx: 220 }, { run: true, label: '3-D geometry', stage: stage || A.stage });
  const fallbackG = m => {  // no cooling circuit: contour and a plain wall only
    const n = 200, x = [], r = []; for (let i = 0; i < n; i++) { const xx = m.xmin + (m.xmax - m.xmin) * i / (n - 1); x.push(xx); r.push(m.rAt(xx)); }
    return { n_stations: n, n_channels: 0, flow_dir: -1, x_mm: x, r_mm: r, t_mm: x.map(() => m.wall0), h_mm: x.map(() => 0), w_circ_mm: x.map(() => 0), floor_normal_mm: x.map(() => 0), apex_mm: x.map(() => 0), branches: x.map(() => 1), helix_deg: x.map(() => 0), phase_rad: x.map(() => 0), roof_apex_frac: x.map(() => 0.5), roof_angle_deg: x.map(() => 90), closeout_mm: m.shellT, manifold: null };
  };
  const fieldChoices = (m, stage) => {
    const base = (C.FIELDS[stage] || []).map(a => [a[0], a[1]]); const ids = new Set(base.map(a => a[0])), ex = [];
    if (m && m.L) for (const f of ['wall_t', 'coolant_t', 'q', 'press']) if (!ids.has(f)) ex.push([f, f === 'press' ? 'Coolant pressure' : nameOf(f)]);
    if (m && m.F && m.F.life && !ids.has('life')) ex.push(['life', 'Life used']); if (m && m.F && !ids.has('mises')) ex.push(['mises', 'von Mises']);
    if (m && m.S && !ids.has('roof')) ex.push(['roof', 'Overhang']);
    return base.filter(a => a[0] !== 'plain').concat(ex, [['plain', 'Plain']]);
  };
  
  let stageViewer = null, resViewer = null;
  const attach = (S, host) => { if (S.root.parentNode !== host) { host.innerHTML = ''; host.appendChild(S.root); } };
  const noteWipe = host => qa('.note', host).forEach(n => n.remove());

  /* a signature of the geometry itself, so an edit that leaves the engine shape alone does not rebuild the GPU meshes */
  const sum = a => { let t = 0; for (const v of a || []) t += v == null ? 0 : v; return Math.round(t * 1e4) / 1e4; };
  const geomSig = G => [G.bare, G.n_stations, G.n_channels, G.x_mm[0], G.x_mm[G.x_mm.length - 1], sum(G.r_mm), sum(G.h_mm), sum(G.t_mm), sum(G.w_circ_mm), sum(G.floor_normal_mm), sum(G.apex_mm), sum(G.phase_rad), sum(G.branches), sum(G.roof_apex_frac), G.closeout_mm, G.manifold ? G.manifold.inlet_area_mm2 : 0].join('|');
  const setGeom = (S, G) => { const key = geomSig(G); if (key === S.sceneKey) return; S.setGeometry(G, key); if (S.g && (S.st.xc === 0 || S.st.xc < S.g.x0 || S.st.xc > S.g.x1)) S.st.xc = S.g.xt; };

  /* the stage viewport (view.js calls this when the toggle is 3-D) */
  V.draw = (vp, m) => {
    vp.classList.remove('plain'); const test = A.mode === 'test'; let S = stageViewer;
    if (!S) { S = stageViewer = new Viewer('stage'); S.opts = {}; }
    attach(S, vp); noteWipe(vp);
    S.opts.test = test; S.opts.title = (engine.cfg && engine.cfg.name) || 'engine'; S.model = m; S.msg.hidden = true; S.msg.innerHTML = '';
    const cool = engine.cfg && (engine.cfg.cooling || []).length, t = cool ? taskG() : null;
    const long = !test && A.stage === 'extension' && C.extGeom ? C.extGeom(m, t && t.d) : null; S.opts.ext = !test && A.stage === 'extension' ? C.extNote(!!long) : ''; S.extParts = long && C.extSolids(m);
    if (long) setGeom(S, long); else if (!cool) setGeom(S, fallbackG(m)); else if (t.d) setGeom(S, t.d); else if (!S.g && t.prev) setGeom(S, t.prev);
    if (cool && !long && !t.d) S.fail(t.err ? t.err : S.g ? 'Updating the 3-D geometry' : 'Building the 3-D geometry', !t.err);
    const st = A.stage, f = A.field[st]; if (S.stageSeen !== st + '|' + f) { S.stageSeen = st + '|' + f; S.override = null; }
    const fid = S.override || f; S.fieldList = fieldChoices(m, st);
    S.opts.setField = id => { S.override = id; S.setField(id, C.model || m); S.invalidate(); };
    S.setField(fid, m); if (S.bu) V.build.refresh(S); if (S.g) { if (S.st.follow && A.cursor != null) { S.st.xc = clamp(A.cursor, S.g.x0, S.g.x1); S.capKey = null; } S.invalidate(); }
    if (S.st.panel) { const sel = q('.v3sel', S.panel); if (sel) sel.innerHTML = S.fieldList.map(a => '<option value="' + a[0] + '"' + (a[0] === fid ? ' selected' : '') + '>' + H(a[1]) + '</option>').join(''); else S.buildPanel(); }
    S.updateBar(); return true;
  };
  V.park = () => { if (stageViewer && stageViewer.root.parentNode) stageViewer.root.remove(); };
  V.fit = () => { if (stageViewer) stageViewer.fit(); };
  V.zoom = k => { if (stageViewer) { const [w, h] = stageViewer.size(); stageViewer.zoomAt(k, w / 2, h / 2); } };
  V.cursor = () => { [stageViewer, resViewer].forEach(S => { if (S && S.alive && S.root.isConnected) { if (S.st.follow && S.g && A.cursor != null) { S.st.xc = clamp(A.cursor, S.g.x0, S.g.x1); S.capKey = null; S.syncPanel(); } S.invalidate(); } }); };
  const uvc = C.updateViewCursor; C.updateViewCursor = () => { if (uvc) uvc(); V.cursor(); };

  /* Results > 3-D wall: same viewer in a host div, field chosen from the page's buttons */
  V.RES_FIELDS = [['T_wg', 'Hot-wall T'], ['T_wc', 'Coolant-side wall T'], ['T_b', 'Coolant T'], ['q', 'Heat flux'], ['p', 'Coolant pressure']];
  V.results = (host, fid, onField) => {
    let S = resViewer; if (!S) { S = resViewer = new Viewer('results'); S.opts = {}; S.autoCut = null; S.st.axial = false; S.st.alpha = 0.35; S.st.edges = true; }
    attach(S, host); const m = C.model || (C.buildModel && C.buildModel()); S.opts.test = false; S.opts.title = (engine.cfg && engine.cfg.name) || 'engine'; S.model = m; S.msg.hidden = true;
    const t = taskG('cooling'); if (t.d) setGeom(S, t.d); else if (!S.g && t.prev) setGeom(S, t.prev); if (!t.d) S.fail(t.err ? t.err : S.g ? 'Updating the 3-D geometry' : 'Building the 3-D geometry', !t.err);
    S.fieldList = V.RES_FIELDS.concat(m && m.F ? [['mises', 'von Mises']] : [], [['wall_t', 'Wall T through the wall']]); S.opts.setField = id => { S.setField(id, C.model || m); S.invalidate(); if (onField) onField(id); };
    S.setField(fid, m); S.invalidate(); S.updateBar();
    clearTimeout(S.waitT); if (!t.d && !t.err) S.waitT = setTimeout(() => { if (S.alive && host.isConnected) V.results(host, fid, onField); }, 1500);
    return S;
  };
  V.resView = () => resViewer; V.stageView = () => stageViewer;
  V.stats = () => ({ ...COUNT, heapMB: performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576 * 10) / 10 : null });
  V.disposeAll = () => { [stageViewer, resViewer].forEach(S => S && S.dispose()); stageViewer = resViewer = null; };
  V.gl = { makeGL, program, buf, delBuf, mul, ortho, lookAt, CLIP };      // shared with cad.js
  V._Viewer = Viewer; V._build = { finishOf, geomSig, fallbackG, prepGeom, buildScene, capMesh, cavity, gAt, fieldProfile };
})(CAE);
