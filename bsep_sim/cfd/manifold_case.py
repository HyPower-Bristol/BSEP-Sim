# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""3-D RANS case of a square ring inlet header feeding N axial stubs, written for OpenFOAM, and the 1-D prediction for the
same geometry (bsep_sim.heat.manifold). SI units.

Geometry: ring of square section `side`, centreline radius r_c, z = 0 to side. One square radial port of the same side, or
several at equal angles that share the flow equally.
N stubs of w (tangential) x h (radial) rise from the ring top face for L. From z = side + L_open on, each stub is a
Darcy-Forchheimer zone with no viscous part: dp/dz = 0.5 rho f_porous u^2. Every stub ends at static pressure 0.

Mesh: hexahedra only, built from blocks whose edges follow the stub and port corners, so the wall corners are exact.

Pressure budget of the 1-D model, per stub, q = 0.5 rho (m / (rho w h))^2:
    node static - exit static = porous + friction + K_in q + q
The last q is the head the flow leaves with. In bsep_sim.heat.manifold it is K_out = 1 with p_out the static pressure
past the exit. Derivation and run record: docs/verification/manifold-cfd-results.md.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np

from bsep_sim.heat import manifold as mf
from bsep_sim.heat.regen import colebrook

from . import fields
from . import openfoam as of


@dataclass
class RingCase:
    n: int                  # stubs
    side: float             # header side and port side, m
    r_c: float              # header centreline radius, m
    port_deg: float         # axis angle of the first port from stub 0, deg
    port_len: float         # from the ring outer wall to the inlet plane, m
    w: float                # stub tangential width, m
    h: float                # stub radial height, m
    L: float                # stub length, m
    L_open: float           # stub length before the porous zone, m
    f_porous: float         # Forchheimer coefficient, 1/m
    rho: float
    mu: float
    mdot: float             # total, kg/s
    ports: int = 1          # at equal angles, equal flow in each

    def __post_init__(self):
        if min(self.n, self.side, self.r_c, self.port_len, self.w, self.h, self.L, self.rho, self.mu, self.mdot) <= 0:
            raise ValueError("ring case dimensions, properties and flow must be positive")
        if self.ports < 1 or self.ports != int(self.ports):
            raise ValueError("the ring needs one or more whole ports")
        if not 0 < self.L_open < self.L or self.f_porous < 0:
            raise ValueError("need 0 < L_open < L and f_porous >= 0")
        if self.h >= self.side or self.side >= 2 * self.r_c:
            raise ValueError("the stub must be shorter than the header side, and the header must fit its radius")
        if self.n * 2 * self._half(self.r_c - self.h / 2, self.w) >= 2 * math.pi:
            raise ValueError("the stubs overlap on the ring")
        if self.ports * 2 * self._half(self.r_c + self.side / 2, self.side) >= 2 * math.pi:
            raise ValueError("the ports overlap on the ring")

    @staticmethod
    def _half(r, w):
        return math.asin(w / 2 / r)

    @property
    def a_stub(self):
        return self.w * self.h

    @property
    def q_stub(self):
        return 0.5 * self.rho * (self.mdot / self.n / (self.rho * self.a_stub)) ** 2

    @property
    def q_port(self):
        return 0.5 * self.rho * (self.mdot / self.ports / (self.rho * self.side ** 2)) ** 2

    @property
    def port_angles(self):
        return [math.radians(self.port_deg) + 2 * math.pi * k / self.ports for k in range(self.ports)]

    @property
    def volume(self):
        """Inside volume of the ring without its ports and stubs, m3."""
        return 2 * math.pi * self.r_c * self.side ** 2

    def porous_dp(self, m):
        u = m / (self.rho * self.a_stub)
        return 0.5 * self.rho * self.f_porous * u * abs(u) * (self.L - self.L_open)

    def friction_dp(self, m):
        dh = 2 * self.w * self.h / (self.w + self.h)
        u = abs(m) / (self.rho * self.a_stub)
        re = self.rho * u * dh / self.mu
        if re < 1e-9:
            return 0.0
        f = 64.0 / re if re < 2300 else colebrook(re, 0.0)
        return math.copysign(f * self.L / dh * self.rho * u * u / 2, m)


# Square ring of docs/verification/manifold-cfd-results.md
SQUARE_RING = RingCase(n=9, side=6.4e-3, r_c=30.1e-3, port_deg=20.0, port_len=30e-3, w=1.5e-3, h=3.0e-3, L=40e-3,
                       L_open=10e-3, f_porous=367.80, rho=792.0, mu=2.0e-3, mdot=0.314)


# ---------------------------------------------------------------- 1-D prediction

def predict(c, gammas=(0.0, 1.0), K_in=0.5, K_out=1.0):
    """1-D result for the same ring, one row per tee momentum bound. Pressures are relative to the stub exit static, Pa."""
    m0 = c.mdot / c.n
    rows = []
    for g in gammas:
        inlet = mf.Ring(area=c.side ** 2, dh=c.side, radius=c.r_c, rho=c.rho, mu=c.mu, n_ports=c.ports, gamma=g,
                        port_offset=math.radians(c.port_deg))
        far = mf.Ring(area=1.0, dh=1.0, radius=1.0, rho=c.rho, mu=c.mu, n_ports=c.n, gamma=0.0,
                      port_offset=math.pi / (2 * c.n))
        r = mf.distribute(c.n, c.mdot, inlet, far, lambda m: c.porous_dp(m) + c.friction_dp(m), c.a_stub, c.rho, K_in, K_out)
        if r.flags:
            raise RuntimeError("; ".join(r.flags))
        ps = -float(r.p_out.mean())
        rows.append(dict(
            gamma=g, flow=[float(v) for v in r.m / m0], min_over_mean=float(r.m.min() / m0), max_over_mean=float(r.m.max() / m0),
            port_static=ps, port_total=ps + c.q_port, node_minus_exit_static=float((r.p_in - r.p_out).mean()),
            porous=c.porous_dp(m0), friction=c.friction_dp(m0), entry=K_in * c.q_stub, exit_head=K_out * c.q_stub))
    return rows


def hand_budget(c):
    """Port total pressure by hand for equal stub flows, Pa above the exits, without the network solution. The port loses its
    wall friction and its whole dynamic head where the jet meets the inner ring wall. Each stub loses the sharp-entry loss
    (K = 0.5), wall friction, the porous drop and its exit head."""
    m0 = c.mdot / c.n
    port = c.q_port * (1.0 + colebrook(c.rho * math.sqrt(2 * c.q_port / c.rho) * c.side / c.mu, 0.0) * c.port_len / c.side)
    stub = c.porous_dp(m0) + c.friction_dp(m0) + 1.5 * c.q_stub
    return dict(port_to_node=port, node_to_exit=stub, port_total=port + stub)


# ---------------------------------------------------------------- mesh

def _stations(c):
    """Angles of the block faces round the ring: [(angle, stub index or None)] with the stub and port edges. The second
    entry says which stub the segment after the angle lies in."""
    ds, dp = c._half(c.r_c, c.w), c._half(c.r_c + c.side / 2, c.side)
    edges = []
    for j in range(c.n):
        t = 2 * math.pi * j / c.n
        edges += [t - ds, t + ds]
    for t in [tp + d for tp in c.port_angles for d in (-dp, dp)]:
        t = (t + ds) % (2 * math.pi) - ds
        if min(abs(t - e) for e in edges) < 0.05 * ds:
            raise ValueError("a port edge falls on a stub edge, move the port")
        edges.append(t)
    edges.sort()
    n = len(edges)
    seg = []
    for k, a in enumerate(edges):
        b = edges[(k + 1) % n] + (2 * math.pi if k + 1 == n else 0.0)
        mid = 0.5 * (a + b)
        stub = round(mid * c.n / (2 * math.pi)) % c.n
        off = (mid - 2 * math.pi * stub / c.n + math.pi) % (2 * math.pi) - math.pi
        port = [k for k, tp in enumerate(c.port_angles) if abs((mid - tp + math.pi) % (2 * math.pi) - math.pi) < dp]
        seg.append(dict(a=a, b=b, stub=stub if abs(off) < ds else None, port=port[0] if port else None))
    return seg


def _count(length, size):
    return max(2, round(length / size))


def block_mesh(c, cell, slip=False):
    """blockMeshDict text and the cell count. `cell` is the target size in the header, m. Stub cells are 0.6 of it across
    and stretch along the stub. slip: the sides of the porous blocks are a patch of their own, `slip`, and no wall."""
    seg = _stations(c)
    ns = len(seg)
    ri, ro = c.r_c - c.side / 2, c.r_c + c.side / 2
    r1, r2 = c.r_c - c.h / 2, c.r_c + c.h / 2
    z = [0.0, c.side, c.side + c.L_open, c.side + c.L]
    fine = 0.6 * cell
    n_r = [_count(r1 - ri, cell), _count(c.h, fine), _count(ro - r2, cell)]
    n_z = _count(c.side, cell)
    n_zo, n_zp = _count(c.L_open, 1.25 * cell), _count(c.L - c.L_open, 3.0 * cell)
    n_port = _count(c.port_len, 1.5 * cell)

    verts, index = [], {}

    def vid(key, xyz):
        if key not in index:
            index[key] = len(verts)
            verts.append(xyz)
        return index[key]

    def ring_xy(k, i):
        """Point at radial station k on angle i. Stations 1 and 2 follow the straight stub faces beside a stub."""
        t = seg[i]["a"]
        r = (ri, r1, r2, ro)[k]
        if k in (1, 2):
            for s in (seg[i], seg[i - 1]):
                if s["stub"] is not None:
                    ts = 2 * math.pi * s["stub"] / c.n
                    d = t - ts
                    edge = s is seg[i] and seg[i - 1]["stub"] is None or s is seg[i - 1] and seg[i]["stub"] is None
                    y = math.copysign(c.w / 2, math.sin(d)) if edge else r * math.tan(d)
                    return (r * math.cos(ts) - y * math.sin(ts), r * math.sin(ts) + y * math.cos(ts))
        return (r * math.cos(t), r * math.sin(t))

    def rv(k, i, m):
        i %= ns
        return vid(("r", k, i, m), (*ring_xy(k, i), z[m]))

    blocks, edges, cells = [], [], 0
    outlets = {j: [] for j in range(c.n)}
    inlet, sides = [], []

    def hexa(v, n, zone=""):
        nonlocal cells
        cells += n[0] * n[1] * n[2]
        blocks.append(f"  hex ({' '.join(map(str, v))}) {zone} ({n[0]} {n[1]} {n[2]}) simpleGrading (1 1 1)")

    r_end = ro + c.port_len

    def pv(p, i, m):
        i %= ns
        tp = c.port_angles[p]
        x, y = ring_xy(3, i)
        lat = -x * math.sin(tp) + y * math.cos(tp)
        return vid(("p", p, i, m), (r_end * math.cos(tp) - lat * math.sin(tp), r_end * math.sin(tp) + lat * math.cos(tp), z[m]))

    for i, s in enumerate(seg):
        n_t = _count((s["b"] - s["a"]) * c.r_c, fine if s["stub"] is not None else cell)
        for k in range(3):
            hexa([rv(k, i, 0), rv(k + 1, i, 0), rv(k + 1, i + 1, 0), rv(k, i + 1, 0),
                  rv(k, i, 1), rv(k + 1, i, 1), rv(k + 1, i + 1, 1), rv(k, i + 1, 1)], (n_r[k], n_t, n_z))
        for m in (0, 1):
            for k in range(4):
                if k in (1, 2) and s["stub"] is not None:
                    continue
                (xa, ya), (xb, yb) = ring_xy(k, i), ring_xy(k, (i + 1) % ns)
                r, t = 0.5 * (math.hypot(xa, ya) + math.hypot(xb, yb)), 0.5 * (s["a"] + s["b"])
                edges.append(f"  arc {rv(k, i, m)} {rv(k, i + 1, m)} ({r * math.cos(t):.9g} {r * math.sin(t):.9g} {z[m]:.9g})")
        if s["stub"] is not None:
            for m, nz, zone in ((1, n_zo, ""), (2, n_zp, "porous")):
                lo = [rv(1, i, m), rv(2, i, m), rv(2, i + 1, m), rv(1, i + 1, m)]
                hi = [rv(1, i, m + 1), rv(2, i, m + 1), rv(2, i + 1, m + 1), rv(1, i + 1, m + 1)]
                hexa(lo + hi, (n_r[1], n_t, nz), zone)
                if zone and slip:
                    sides += [[lo[q], lo[(q + 1) % 4], hi[(q + 1) % 4], hi[q]] for q in range(4)]
            outlets[s["stub"]].append(hi)
        if s["port"] is not None:
            p = s["port"]
            hexa([rv(3, i, 0), pv(p, i, 0), pv(p, i + 1, 0), rv(3, i + 1, 0), rv(3, i, 1), pv(p, i, 1), pv(p, i + 1, 1), rv(3, i + 1, 1)],
                 (n_port, n_t, n_z))
            inlet.append([pv(p, i, 0), pv(p, i + 1, 0), pv(p, i + 1, 1), pv(p, i, 1)])

    def patch(name, faces):
        return f"  {name} {{ type patch; faces ({' '.join('(' + ' '.join(map(str, f)) + ')' for f in faces)}); }}"

    text = of.foam_header("blockMeshDict") + "scale 1;\nvertices\n(\n" + "\n".join(
        f"  ({x:.9g} {y:.9g} {zz:.9g})" for x, y, zz in verts) + "\n);\nblocks\n(\n" + "\n".join(blocks) + "\n);\nedges\n(\n" + \
        "\n".join(edges) + "\n);\ndefaultPatch { name walls; type wall; }\nboundary\n(\n" + "\n".join(
        [patch("inlet", inlet)] + ([patch("slip", sides)] if sides else []) + [patch(f"outlet{j}", f) for j, f in outlets.items()]) + "\n);\n"
    return text, cells


# ---------------------------------------------------------------- case files

def _plane(name, point, normal, lo, hi, fields="(p pTot)", op="weightedAverage", weight="weightField U; "):
    v = "({:.9g} {:.9g} {:.9g})".format
    return (f"  {name} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 10; log false; "
            f"writeFields false; regionType sampledSurface; name {name}; operation {op}; {weight}fields {fields};\n"
            f"    sampledSurfaceDict {{ type cuttingPlane; point {v(*point)}; normal {v(*normal)}; interpolate false; "
            f"bounds {v(*lo)} {v(*hi)}; }} }}")


def _functions(c, cell):
    out = [f"  pTot {{ type pressure; libs (fieldFunctionObjects); mode total; rho rhoInf; rhoInf {c.rho:.9g}; pRef 0; result pTot; "
           "executeControl timeStep; executeInterval 10; writeControl none; }"]

    def patch(name, patch_name, op, fields, weight=""):
        return (f"  {name} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 10; log false; "
                f"writeFields false; regionType patch; name {patch_name}; operation {op}; {weight}fields {fields}; }}")

    out.append(patch("port", "inlet", "weightedAverage", "(p pTot)", "weightField phi; "))
    half = 0.5 * math.hypot(c.h, c.w) + 0.2 * min(c.w, c.h)
    for j in range(c.n):
        t = 2 * math.pi * j / c.n
        x, y = c.r_c * math.cos(t), c.r_c * math.sin(t)
        out.append(patch(f"q{j}", f"outlet{j}", "sum", "(phi)"))
        out.append(patch(f"exit{j}", f"outlet{j}", "weightedAverage", "(p pTot)", "weightField phi; "))
        for name, z in (("entry", c.side + 0.1 * cell), ("open", c.side + c.L_open - 0.1 * cell)):
            out.append(_plane(f"{name}{j}", (x, y, z), (0, 0, 1), (x - half, y - half, -1), (x + half, y + half, 1)))
        # ring pressure either side of the stub: planes across the header, area averaged
        d = c._half(c.r_c, c.w) + 0.5 * c.side / c.r_c
        for tag, ts in (("a", t - d), ("b", t + d)):
            px, py = c.r_c * math.cos(ts), c.r_c * math.sin(ts)
            b = c.side
            out.append(_plane(f"node{j}{tag}", (px, py, 0.0), (-math.sin(ts), math.cos(ts), 0), (px - b, py - b, -1),
                              (px + b, py + b, c.side), fields="(p)", op="areaAverage", weight=""))
    out.append("  yPlus { type yPlus; libs (fieldFunctionObjects); writeControl writeTime; }")
    mid = c.side / 2 + 0.1 * cell
    out.append(fields.surfaces([("ring", (0, 0, mid), (0, 0, 1)), ("stub0", (0, 5e-5, 0), (0, 1, 0))]))
    return "functions\n{\n" + "\n".join(out) + "\n}\n"


def slip_block(c):
    """Forchheimer coefficient, 1/m, of a porous block with slip walls that takes the porous drop and the wall friction of its length together. With
    no-slip walls the resistance flattens the velocity, and the thin layer left on the wall adds a drop that no ring mesh resolves
    (docs/verification/manifold-cfd-results.md). With slip walls the flow is even and the drop is 0.5 rho f u^2 L exactly."""
    m0 = c.mdot / c.n
    u = m0 / (c.rho * c.a_stub)
    return (c.porous_dp(m0) + c.friction_dp(m0) * (1 - c.L_open / c.L)) / (0.5 * c.rho * u * u * (c.L - c.L_open))


def build(c, cell, iterations=3000, name="ring", write_interval=500, slip=False):
    """The OpenFOAM case (openfoam.Case) for ring `c` at header cell size `cell` (m), steady simpleFoam. slip: see slip_block()."""
    mesh, cells = block_mesh(c, cell, slip)
    f = slip_block(c) if slip else c.f_porous
    nu = c.mu / c.rho
    u_in = c.mdot / (c.rho * c.ports * c.side ** 2)
    k = 1.5 * (0.05 * u_in) ** 2
    length = 0.07 * c.side
    omega = math.sqrt(k) / (0.09 ** 0.25 * length)
    outs = '"outlet.*"'

    def fld(obj, cls, dims, internal, patches):
        return of.foam_header(obj, cls) + f"dimensions [{dims}];\ninternalField uniform {internal};\nboundaryField\n{{\n" + \
            "\n".join(f"  {p} {{ {v} }}" for p, v in patches) + "\n}\n"

    files = {
        "system/blockMeshDict": mesh,
        "system/controlDict": of.foam_header("controlDict")
        + f"application simpleFoam;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\nendTime {iterations};\ndeltaT 1;\n"
          f"writeControl timeStep;\nwriteInterval {write_interval};\npurgeWrite 1;\nwriteFormat binary;\nwritePrecision 8;\n"
          "timeFormat general;\nrunTimeModifiable true;\n" + _functions(c, cell),
        "system/fvSchemes": of.foam_header("fvSchemes") + """ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; grad(U) cellLimited Gauss linear 1; grad(k) cellLimited Gauss linear 1;
  grad(omega) cellLimited Gauss linear 1; }
divSchemes { default none; div(phi,U) bounded Gauss linearUpwind grad(U); div(phi,k) bounded Gauss linearUpwind grad(k);
  div(phi,omega) bounded Gauss linearUpwind grad(omega); div((nuEff*dev2(T(grad(U))))) Gauss linear; }
laplacianSchemes { default Gauss linear limited corrected 0.5; }
interpolationSchemes { default linear; }
snGradSchemes { default limited corrected 0.5; }
wallDist { method meshWave; }
""",
        "system/fvSolution": of.foam_header("fvSolution") + """solvers {
  p { solver GAMG; smoother GaussSeidel; tolerance 1e-8; relTol 0.05; }
  "(U|k|omega)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-9; relTol 0.1; }
}
SIMPLE { nNonOrthogonalCorrectors 1; consistent yes; residualControl { p 1e-5; U 1e-6; "(k|omega)" 1e-6; } }
relaxationFactors { equations { U 0.8; ".*" 0.7; } fields { p 1.0; } }
""",
        "constant/transportProperties": of.foam_header("transportProperties") + f"transportModel Newtonian;\nnu {nu:.9g};\n",
        "constant/turbulenceProperties": of.foam_header("turbulenceProperties")
        + "simulationType RAS;\nRAS { RASModel kOmegaSST; turbulence on; printCoeffs on; }\n",
        "constant/fvOptions": of.foam_header("fvOptions") + f"""porosity
{{
  type explicitPorositySource;
  explicitPorositySourceCoeffs
  {{
    selectionMode cellZone; cellZone porous; type DarcyForchheimer;
    d (0 0 0); f ({f:.9g} {f:.9g} {f:.9g});
    coordinateSystem {{ origin (0 0 0); e1 (1 0 0); e2 (0 1 0); }}
  }}
}}
""",
        "0/U": fld("U", "volVectorField", "0 1 -1 0 0 0 0", "(0 0 0)", [
            ("inlet", f"type flowRateInletVelocity; volumetricFlowRate {c.mdot / c.rho:.9g}; extrapolateProfile false; value uniform (0 0 0);"),
            (outs, "type pressureInletOutletVelocity; value uniform (0 0 0);"), ("walls", "type noSlip;")]),
        "0/p": fld("p", "volScalarField", "0 2 -2 0 0 0 0", "0", [
            ("inlet", "type zeroGradient;"), (outs, "type fixedValue; value uniform 0;"), ("walls", "type zeroGradient;")]),
        "0/k": fld("k", "volScalarField", "0 2 -2 0 0 0 0", f"{k:.6g}", [
            ("inlet", f"type turbulentIntensityKineticEnergyInlet; intensity 0.05; value uniform {k:.6g};"),
            (outs, f"type inletOutlet; inletValue uniform {k:.6g}; value uniform {k:.6g};"),
            ("walls", f"type kqRWallFunction; value uniform {k:.6g};")]),
        "0/omega": fld("omega", "volScalarField", "0 0 -1 0 0 0 0", f"{omega:.6g}", [
            ("inlet", f"type turbulentMixingLengthFrequencyInlet; mixingLength {length:.6g}; value uniform {omega:.6g};"),
            (outs, f"type inletOutlet; inletValue uniform {omega:.6g}; value uniform {omega:.6g};"),
            ("walls", f"type omegaWallFunction; value uniform {omega:.6g};")]),
        "0/nut": fld("nut", "volScalarField", "0 2 -1 0 0 0 0", "0", [
            ("inlet", "type calculated; value uniform 0;"), (outs, "type calculated; value uniform 0;"),
            ("walls", "type nutUSpaldingWallFunction; value uniform 0;")]),
    }
    stages = [of.Stage(["blockMesh"]), of.Stage(["checkMesh"]), of.Stage(["decomposePar"]),
              of.Stage(["simpleFoam"], parallel=True, solver=True)]
    if slip:
        for f, bc in {"0/U": "type slip;", "0/p": "type zeroGradient;", "0/k": "type zeroGradient;", "0/omega": "type zeroGradient;", "0/nut": "type calculated; value uniform 0;"}.items():
            files[f] = files[f].replace("boundaryField\n{\n", f"boundaryField\n{{\n  slip {{ {bc} }}\n")
    return of.Case(name, files, stages, cells, float(iterations), 1.0, meta=dict(kind="manifold_ring", cell=cell, ring=asdict(c), **({"block": "slip"} if slip else {})))


WRITE, SWING = 10, 200      # steps between two history samples, and iterations over which a steady flow has to stand still
START, HALF = 2, 4          # ring filling times left out at the start, and in each half of the average


def build_time(c, cell, courant=1.5, slip=False):
    """Time-resolved version of the same ring (pimpleFoam, second order in time) for a flow that does not settle in the steady
    solver. Same mesh, turbulence model, space schemes and boundaries, started from rest. The step moves the port flow
    `courant` header cells, or the stub flow when there are several ports and it is the faster. The run lasts START + 2 x HALF filling times of the ring (ring volume over volume flow)."""
    fill = 2 * math.pi * c.r_c * c.side ** 2 * c.rho / c.mdot
    speed = c.mdot / c.ports / (c.rho * c.side ** 2)
    if c.ports > 1:
        speed = max(speed, c.mdot / c.n / (c.rho * c.a_stub))
    dt = float(f"{courant * cell / speed:.2g}")
    steps = math.ceil((START + 2 * HALF) * fill / dt / 10) * 10
    case = build(c, cell, name="ring_time", slip=slip)
    ctl = case.files["system/controlDict"]
    for old, new in (("application simpleFoam;", "application pimpleFoam;"), ("endTime 3000;", f"endTime {steps * dt:.9g};"),
                     ("deltaT 1;", f"deltaT {dt:.9g};"), ("writePrecision 8;", "writePrecision 8;\ntimePrecision 9;")):
        assert ctl.count(old) == 1
        ctl = ctl.replace(old, new)
    case.files["system/controlDict"] = ctl
    case.files["system/fvSchemes"] = case.files["system/fvSchemes"].replace("steadyState", "backward").replace("bounded Gauss", "Gauss")
    case.files["system/fvSolution"] = of.foam_header("fvSolution") + """solvers {
  "(p|pFinal)" { solver GAMG; smoother GaussSeidel; tolerance 1e-7; relTol 0.01; }
  "(U|k|omega)(|Final)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-8; relTol 0.01; }
}
PIMPLE { nOuterCorrectors 2; nCorrectors 1; nNonOrthogonalCorrectors 1; consistent yes; }
relaxationFactors { equations { ".*" 1; } }
"""
    case.stages[-1] = of.Stage(["pimpleFoam"], parallel=True, solver=True)
    case.dt, case.end, case.passes = dt, steps * dt, 2.0
    case.meta.update(kind="manifold_ring_time", fill_time=fill)
    return case


# ---------------------------------------------------------------- read back

def read(folder, window=None):
    """Results of a ring run beside the 1-D prediction. Steady: means over the last 1000 iterations and the per-stub flow
    swing over the last 200. Time-resolved: means over 2 x HALF filling times, and how far the two halves differ. `window`
    changes the averaging length. pTot is in Pa, p from the solver is p/rho and is converted here.

    `not_checked` says why a run cannot be judged, and is None when it can. flow_settled is then None and every check reads
    NOT CHECKED."""
    job = of.status(folder)
    c = RingCase(**job["meta"]["ring"])
    names = ["port"] + [f"{k}{j}{s}" for j in range(c.n) for k, s in (("q", ""), ("entry", ""), ("open", ""), ("exit", ""), ("node", "a"), ("node", "b"))]
    hist = {k: np.array(of.history(folder, k)) for k in names}
    if not all(len(a) for a in hist.values()):
        raise of.OpenFOAMError(f"no results yet in {folder}: a history is still empty")
    end = min(a[-1, 0] for a in hist.values())
    timed = job["meta"]["kind"] == "manifold_ring_time"
    window = window or (2 * HALF * job["meta"]["fill_time"] if timed else 1000)
    judged = 2 * HALF * job["meta"]["fill_time"] if timed else SWING

    def rows(name, last):
        a = hist[name]
        return a[(a[:, 0] > end - last + 1e-9) & (a[:, 0] <= end)]

    flow = np.array([rows(f"q{j}", window)[:, 1].mean() for j in range(c.n)]) * c.rho
    mean = c.mdot / c.n

    def swing(last):
        return [float(np.ptp(rows(f"q{j}", last)[:, 1]) * c.rho / mean) for j in range(c.n)]

    def avg(name, col):
        v = rows(name, window)[:, col].mean()
        return float(v * c.rho if col == 1 else v)

    per = {k: np.array([[avg(f"{k}{j}", 1), avg(f"{k}{j}", 2)] for j in range(c.n)]) for k in ("entry", "open", "exit")}
    node = np.array([0.5 * (avg(f"node{j}a", 1) + avg(f"node{j}b", 1)) for j in range(c.n)])
    port = (avg("port", 1), avg("port", 2))
    res = dict(
        name=job["name"], ring=dict(job["meta"]["ring"]), **({"block": job["meta"]["block"]} if "block" in job["meta"] else {}), cells=job["cells"], cell=job["meta"]["cell"], iterations=round(end / job["dt"]), end=end, window=min(window, end),
        state=job["state"], solver_converged=job.get("converged", False), residuals=job["residuals"],
        flow_over_mean=[float(v) for v in flow / mean], sum_over_total=float(flow.sum() / c.mdot),
        min_over_mean=float(flow.min() / mean), max_over_mean=float(flow.max() / mean),
        swing_window=swing(window),
        port_static=port[0], port_total=port[1], node_static=[float(v) for v in node],
        entry_static=per["entry"][:, 0].tolist(), entry_total=per["entry"][:, 1].tolist(),
        open_static=per["open"][:, 0].tolist(), open_total=per["open"][:, 1].tolist(), exit_total=per["exit"][:, 1].tolist(),
        node_minus_exit_static=float((node - per["exit"][:, 0]).mean()),
        node_minus_open_static=float((node - per["open"][:, 0]).mean()),
        q_stub=c.q_stub, q_port=c.q_port, solver_seconds=job["solver_seconds"], nprocs=job["nprocs"],
        core_seconds_per_cell_iteration=of.measured_rate(job), peak_rss_gb=job.get("peak_rss_gb"))
    if timed:
        half = lambda name, col: float(np.ptp([v[:, col].mean() for v in _halves(rows(name, window), end - window / 2)]))  # noqa: E731
        res["halves_flow"] = [half(f"q{j}", 1) * c.rho / mean for j in range(c.n)]
        res["halves_port_total"] = half("port", 2) / port[1]
        settled = max(res["halves_flow"]) < 1e-3 and res["halves_port_total"] < 5e-3
    else:
        res["swing_200"] = swing(SWING)
        settled = max(res["swing_200"]) < 1e-3
    res["not_checked"] = _why_not(job, hist, end, judged, rows)
    res["flow_settled"] = None if res["not_checked"] else settled
    res["prediction"] = predict(c)
    res["hand"] = hand_budget(c)
    res["checks"] = checks(res, c)
    return res


def _why_not(job, hist, end, window, rows):
    """Why a run cannot be judged, or None. A comparison with a value that is not a number is false in Python and max() can pass over
    one, so every history is looked at before anything is compared."""
    bad = [k for k, a in hist.items() if not np.isfinite(a).all()]
    if bad:
        return f"the solution has values that are not numbers ({', '.join(bad[:4])}{' and more' if len(bad) > 4 else ''})"
    if job["state"] != "finished" and not (job.get("converged") and job["state"] != "running"):
        return f"the run is {job['state']}, it has not finished"
    if any(a[-1, 0] > end + 1e-9 for a in hist.values()):
        return "the histories do not end at the same time"
    need = math.floor(window / (WRITE * job["dt"]) + 1e-6)
    have = min(len(rows(k, window)) for k in hist)
    if have < need:
        return f"the run holds {have} of the {need} samples of the window that is judged"
    if job["meta"]["kind"] == "manifold_ring_time" and end < job["end"] - (WRITE - 0.5) * job["dt"]:      # a whole sample is missing
        return "the run did not reach its planned length"
    return None


def _halves(a, t):
    return a[a[:, 0] <= t], a[a[:, 0] > t]


def checks(res, c):
    """The limits of docs/verification/manifold-cfd-results.md, written before the runs, applied to one result. Each has a value, a limit,
    `ok` and a status: pass, fail, NOT CHECKED (the run cannot be judged, `ok` is None) or no limit."""
    pred, m0 = res["prediction"], c.mdot / c.n
    up = c.friction_dp(m0) * c.L_open / c.L
    head = (res["node_minus_open_static"] - 0.5 * c.q_stub - up) / c.q_stub
    rest = float(np.mean(res["open_static"])) / (c.porous_dp(m0) + c.friction_dp(m0) - up) - 1.0
    flow = max(abs(a / b - 1.0) for r in pred for a, b in zip(res["flow_over_mean"], r["flow"]))
    port = [res["port_total"] / r["port_total"] - 1.0 for r in pred]
    if "swing_200" in res:
        still = dict(swing_200_max=dict(value=max(res["swing_200"]), limit=1e-3, ok=max(res["swing_200"]) < 1e-3))
    else:
        still = dict(halves_flow_max=dict(value=max(res["halves_flow"]), limit=1e-3, ok=max(res["halves_flow"]) < 1e-3),
                     halves_port_total=dict(value=res["halves_port_total"], limit=5e-3, ok=res["halves_port_total"] < 5e-3))
    out = dict(
        **still,
        exit_head_over_q=dict(value=head, limit=[0.7, 1.3], ok=0.7 < head < 1.3),
        open_to_exit_static=dict(value=rest, limit=0.03, ok=abs(rest) < 0.03),
        stub_flow_worst=dict(value=flow, limit=0.015, ok=flow < 0.015),
        port_total_over_1d=dict(value=port, ok=None))
    for v in out.values():
        if res.get("not_checked"):
            v.update(ok=None, status="NOT CHECKED")
        else:
            v["status"] = "no limit" if v["ok"] is None else "pass" if v["ok"] else "fail"
    return out


# ---------------------------------------------------------------- from an engine config

def from_config(path, area_ratio=1.0, res=None):
    """Inlet ring of circuit 0 of an engine config (file path or EngineConfig), as a RingCase.

    Taken from the engine analysis: channel count, section at the inlet end, coolant density and viscosity, flow, and the
    jacket pressure drop. The header area is the config's manifold inlet_area, or area_ratio x the total channel area when
    the config has no manifold block. Stubs are straight, 20 hydraulic diameters long, and their porous zone starts after 5.
    It is sized so porous plus friction equals the jacket drop at the mean flow. The first port sits midway between two
    channels. `res`: an analysis of the same engine, when there is one already."""
    from pathlib import Path

    import yaml

    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig

    cfg = path if isinstance(path, EngineConfig) else EngineConfig.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
    if not cfg.cooling:
        raise ValueError("the engine has no cooling circuit, so it has no inlet ring")
    res = res or analyze(cfg)
    ci = res.circuits[0]
    a = ci["legs"][0].arrays()
    x = float(a["x"][0])
    r_wall = float(res.contour.radius(x))
    w, h, t, _, _, area, _ = ci["channels"].section(x, r_wall)
    n = ci["cfg"].n_channels * ci["channels"].branches(x)
    st = ci["cool"].state_Tp(float(a["T_b"][0]), float(a["p"][0]))
    man = ci["cfg"].manifold
    side = math.sqrt(man.inlet_area if man else area_ratio * n * area)
    if man and abs(man.inlet_dh / side - 1.0) > 0.01:
        raise ValueError("the ring case needs a square inlet header, and this engine gives a hydraulic diameter of another shape")
    if side <= h:
        raise ValueError("the header side is not larger than the channel height")
    dh = 2 * w * h / (w + h)
    t_close = (cfg.structures.closeout_thickness or 0.0) if cfg.structures else 0.0
    ring = RingCase(n=n, side=side, r_c=r_wall + t + h + t_close + side / 2, port_deg=180.0 / n, port_len=5 * side, w=w, h=h,
                    L=20 * dh, L_open=5 * dh, f_porous=0.0, rho=st.rho, mu=st.mu, mdot=ci["mdot"], ports=man.ports_in if man else 1)
    m0 = ring.mdot / ring.n
    left = float(a["p"][0] - a["p"][-1]) - ring.friction_dp(m0)
    if left <= 0:
        raise ValueError("the jacket drop is smaller than the stub friction")
    u = m0 / (ring.rho * ring.a_stub)
    ring.mdot = float(ring.mdot)
    ring.f_porous = float(left / (0.5 * ring.rho * u * u * (ring.L - ring.L_open)))
    return ring


# ---------------------------------------------------------------- following a run

def monitor(folder, points=400):
    """Flow of every stub over the mean and the port total pressure against the iteration, from the run so far."""
    c = RingCase(**of.status(folder)["meta"]["ring"])
    q = [of.history(folder, f"q{j}") for j in range(c.n)]
    port = of.history(folder, "port")
    n = min(len(port), *(len(v) for v in q))                    # the files are written one after the other
    keep = of.thin(list(range(n)), points)
    flow = [dict(name=f"stub {j}", quantity="flow over the mean", unit="-", values=[v[i][1] * c.rho * c.n / c.mdot for i in keep])
            for j, v in enumerate(q)]
    return dict(iteration=[port[i][0] for i in keep], series=flow + [
        dict(name="port total", quantity="pressure above the exits", unit="bar", values=[port[i][2] / 1e5 for i in keep])])


def planes(folder):
    """(planes, density) of the field pictures of a run."""
    c = RingCase(**of.status(folder)["meta"]["ring"])
    r_c, half = c.r_c * 1e3, c.side * 5e2

    def ring(x, y):
        inside = abs(np.hypot(x, y) - r_c) < half
        for tp in c.port_angles:
            along, across = x * math.cos(tp) + y * math.sin(tp), -x * math.sin(tp) + y * math.cos(tp)
            inside = inside | ((along > r_c) & (abs(across) < half))
        return inside

    def stub(x, z):
        return ((z < c.side * 1e3) & (abs(x - r_c) < half)) | ((x > 0) & (abs(x - r_c) < c.h * 5e2))

    return [fields.Plane("ring", "Ring, plane at mid height", (0, 1), ("x, mm", "y, mm"), ring),
            fields.Plane("stub0", "Ring and stub 0, plane through the axis", (0, 2), ("x, mm", "z, mm"), stub)], c.rho
