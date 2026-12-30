# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Time-resolved RANS case (pimpleFoam; the steady solver does not settle) of the built-in fuel manifold (bsep_sim.cad.collector): the jacket channels feed a tapered ring, transfer
passages take the fuel to the injector. SI units. docs/verification/collector-cfd.md.

Flow domain: the fluid volume of the app's preview, plus one round hole per channel through the wall, with the channel's flow
area. Every hole takes the same flow, every passage ends at static pressure 0. How much each channel would really take follows
from the pressure at its hole and the slope of the channel's loss, to first order (as in bsep_sim.feed.manifold).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from bsep_sim.cad import collector
from bsep_sim.feed import manifold as fm

from . import fields
from . import openfoam as of

HOLE_LEN = 2.0          # modelled hole length, in hole diameters
CELL_COARSE, CELL_MEDIUM = 0.40e-3, 0.28e-3
START, HALF = 3, 8              # manifold filling times left out at the start, and in each half of the average
COURANT = 1.0                   # the passage flow moves this many cells in a step
# settled: the two halves of the averaging time give the channel spread within AGREE["spread"] and the drop within DP_LIMIT
DP_LIMIT = 0.01
# agreement of two mesh sizes, written before the runs
AGREE = dict(dp=0.05, spread=0.0025, dead=0.03)
DEAD = 0.10                     # "slow": below this share of the passage speed


@dataclass
class Collector:
    n: int                  # channels
    r_in: float             # outer radius of the jacket at the injector end, m
    area: float             # flow area of one channel, m2
    side: float             # ring side at a passage, m
    side_end: float         # midway between passages, m
    blend: float            # m
    passages: int
    hole_d: float           # hole from a channel into the ring, m
    mdot: float
    rho: float
    mu: float
    dp_ch: float            # channel pressure drop at the mean flow, Pa
    exponent: float         # d ln dp / d ln m of the channel
    bore: float = None      # passage diameter at the ring, m; None = the passages carry the channel flow area
    angle: float = 0.0      # half angle of a passage, deg
    version: str = ""       # "topology": the stored topology-optimised shape; side, passages and bore are its envelope and outlet

    def __post_init__(self):
        if min(self.n, self.r_in, self.area, self.side, self.side_end, self.passages, self.hole_d, self.mdot, self.rho, self.mu, self.dp_ch, self.exponent) <= 0 or self.blend < 0:
            raise ValueError("manifold sizes, properties and flow must be positive")
        if self.side_end > self.side:
            raise ValueError("side_end must not be above side")
        if self.hole_d > 0.9 * self.side_end or self.n * self.hole_d >= 2 * math.pi * self.r_in:
            raise ValueError("the holes from the channels do not fit the ring")

    @property
    def d_passage(self):
        return self.sizes["d"] * 1e-3

    @property
    def sizes(self):
        """Sizes in use, mm, as the preview computes them."""
        return collector.sizes(self.n * self.area * 1e6, self.n, self.side * 1e3, self.side_end * 1e3, self.blend * 1e3, self.passages,
                               None if self.bore is None else self.bore * 1e3, self.angle)

    @property
    def shape(self):
        return fm.Shape(self.side, self.side_end, self.passages, self.r_in, fm.port_offset(self.n, self.passages))

    @property
    def q_hole(self):
        return 0.5 * self.rho * (self.mdot / self.n / (self.rho * math.pi * self.hole_d ** 2 / 4)) ** 2

    @property
    def v_passage(self):
        return self.mdot / self.passages / (self.rho * math.pi * self.d_passage ** 2 / 4)

    @property
    def q_passage(self):
        return 0.5 * self.rho * self.v_passage ** 2

    @property
    def circuit(self):
        return fm.Circuit(n=self.n, mdot=self.mdot, dp_ch=self.dp_ch, exponent=self.exponent, area=self.area, rho=self.rho, mu=self.mu, r_wall=self.r_in, K=1.5, inlet=False)

    @property
    def slope(self):
        """d(channel loss) / d ln m, Pa: a hole pressure above the mean by dp takes the share dp / slope off its channel's flow."""
        c, m0 = self.circuit, self.mdot / self.n
        return c.exponent * c.dp_ch + c.K * m0 * m0 / (c.rho * c.area ** 2)


def from_config(config, res=None, **over):
    """The built-in manifold of an engine config, as the preview draws it: the config's `collector` sizes, else a kept outlet
    ring of `manifold_shape`, else automatic. `over`: any Collector field in SI (side, side_end, blend, passages, hole_d)."""
    import yaml

    from bsep_sim.engine.analysis import analyze
    from bsep_sim.engine.config import EngineConfig

    cfg = config if isinstance(config, EngineConfig) else EngineConfig.model_validate(yaml.safe_load(Path(config).read_text(encoding="utf-8")))
    res = res or analyze(cfg)
    c = fm.circuit(res, inlet=False)
    a = res.circuits[0]["legs"][0].arrays()
    if a["x"][-1] > a["x"][0]:
        raise ValueError("the coolant of this design leaves the jacket at the nozzle end, so there is no manifold at the injector")
    m, use = cfg.manifold_shape, {}
    if m and m.ring == "outlet" and m.side_port:
        use = dict(side=m.side_port, side_end=m.side_end or m.side_port, passages=m.ports)
    if cfg.collector:
        use.update({k: getattr(cfg.collector, k) for k in ("side", "side_end", "blend", "passages", "bore", "angle") if getattr(cfg.collector, k) is not None})
    use.update({k: v for k, v in over.items() if v is not None and k != "hole_d"})
    version = use.pop("version", None) or (cfg.collector.version if cfg.collector else None) or ""
    if version == "topology":
        made = collector.topology()[2]
        use = dict(side=8e-3, side_end=8e-3, blend=0.0, passages=made["passages"], bore=made["d_out"] * 1e-3)
    mm = lambda v: None if v is None else v * 1e3  # noqa: E731
    s = collector.sizes(c.n * c.area * 1e6, c.n, mm(use.get("side")), mm(use.get("side_end")), mm(use.get("blend")), use.get("passages"), mm(use.get("bore")), use.get("angle"))
    return Collector(n=c.n, r_in=c.r_wall, area=c.area, side=s["side"] / 1e3, side_end=s["side_end"] / 1e3, blend=s["blend"] / 1e3, passages=s["passages"],
                     bore=use.get("bore"), angle=use.get("angle") or 0.0, version=version,
                     hole_d=over.get("hole_d") or math.sqrt(4 * c.area / math.pi), mdot=c.mdot, rho=c.rho, mu=c.mu, dp_ch=c.dp_ch, exponent=c.exponent)


# ---------------------------------------------------------------- hand calculation and the app's ring model

def predict(c):
    """Drop from the holes to the passage ends (static, Pa) and channel flow spread, by the app's ring model (bsep_sim.feed.manifold,
    gamma 0 and 1) plus the passage by hand: sharp entry 0.5, friction and the lost exit head on the passage dynamic head."""
    from bsep_sim.heat.regen import colebrook
    re = c.rho * c.v_passage * c.d_passage / c.mu
    f = 64 / re if re < 2300 else colebrook(re, 0.0)
    a2 = (c.d_passage / (c.sizes["d_exit"] * 1e-3)) ** 2       # entry area over exit area
    # opening passage: K = 2.6 sin(half angle) (1 - A1/A2)^2 (Crane TP-410, gradual enlargement), then the lost exit head
    k_cone = 2.6 * math.sin(math.radians(c.angle)) * (1.0 - a2) ** 2
    passage = (0.5 + f * collector.FLANGE_T * 1e-3 / c.d_passage + k_cone + a2 * a2) * c.q_passage
    ring, rows = fm.Ring(c.shape, c.circuit), []
    for g in (0.0, 1.0):
        m0 = np.full(c.n, c.mdot / c.n)
        p = ring.pressures(m0, g)          # collecting: relative to the mean at the passages
        m, _ = fm.flows(c.shape, c.circuit, g)
        rows.append(dict(gamma=g, dp=passage + float(p.mean()), ring=float(p.mean()), spread=float((m.max() - m.min()) / m.mean())))
    return dict(passage=passage, q_hole=c.q_hole, q_passage=c.q_passage, v_passage=c.v_passage, re_passage=re, cases=rows)


# ---------------------------------------------------------------- geometry

def solid(c):
    """(V mm, F, patch name per face): the preview's fluid volume joined with the holes from the channels."""
    import manifold3d as m3
    s = c.sizes
    topo = c.version == "topology"
    if topo:
        V, F, made = collector.topology()
        if made["n_channels"] != c.n or abs(made["r_in"] - c.r_in * 1e3) > 0.01:
            raise ValueError("the topology-optimised shape was made for another jacket (the demo engine's)")
    else:
        V, F, _, _ = collector.fluid(c.r_in * 1e3, 0.0, c.n * c.area * 1e6, c.n, side=s["side"], side_end=s["side_end"], blend=s["blend"], passages=c.passages,
                                     bore=s["d"], angle=s["angle"])
    man = lambda V, F: m3.Manifold(m3.Mesh64(vert_properties=np.asarray(V, np.float64), tri_verts=np.asarray(F, np.uint64)))
    d, length, r0 = c.hole_d * 1e3, HOLE_LEN * c.hole_d * 1e3, (c.r_in - HOLE_LEN * c.hole_d) * 1e3
    parts, axes = [man(V, F)], []
    for j in range(c.n):
        t = 2 * math.pi * j / c.n
        side = 2 * made["hole_x"] if topo else float(c.shape.side(t)) * 1e3
        deeper = 0.8 if topo else 0.0      # mm past the wall, into the optimised volume
        er, ex = np.array([0.0, math.cos(t), math.sin(t)]), np.array([1.0, 0.0, 0.0])
        P, G = collector.passage_mesh(d, length + (deeper if topo else 0.3 * side), 0.0, n_seg=32)
        parts.append(man(P[:, :1] * er + P[:, 1:2] * ex + P[:, 2:] * np.cross(er, ex) + r0 * er + 0.5 * side * ex, G))
        axes.append((er, 0.5 * side))
    mesh = m3.Manifold.batch_boolean(parts, m3.OpType.Add).to_mesh64()
    V, F = np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts, np.int64)
    T = V[F]
    names = np.full(len(F), "walls", dtype=object)
    end = np.all(np.abs(T[:, :, 0] + collector.FLANGE_T) < 1e-4, axis=1)
    for k in range(c.passages):
        t = c.shape.offset + 2 * math.pi * k / c.passages
        away = T[:, :, 1].mean(1) * math.cos(t) + T[:, :, 2].mean(1) * math.sin(t)
        names[end & (away > c.r_in * 1e3 * math.cos(math.pi / c.passages) - 1e-3 if c.passages > 1 else end)] = f"out{k}"
    for j, (er, xc) in enumerate(axes):
        cap = np.all(np.abs(T @ er - r0) < 1e-4, axis=1) & (np.linalg.norm(T.mean(1) - r0 * er - [xc, 0, 0], axis=1) < d)
        names[cap] = f"in{j}"
    found = set(names)
    if len(found) != 1 + c.n + c.passages:
        raise ValueError("the fluid volume lost an inlet or outlet face, check that the holes and passages do not cross")
    return V, F, names


def _stl(V, F, names):
    """ASCII STL in metres with one solid per patch."""
    T = V[F] * 1e-3
    out = []
    for name in sorted(set(names)):
        out.append(f"solid {name}")
        for t in T[names == name]:
            out.append(" facet normal 0 0 0\n  outer loop\n" + "".join("   vertex {:.8g} {:.8g} {:.8g}\n".format(*v) for v in t) + "  endloop\n endfacet")
        out.append(f"endsolid {name}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- case files

def build(c, cell=CELL_COARSE, name="collector"):
    """The case at cell size `cell` (m): blockMesh background 4 cells wide, snappyHexMesh two levels down to `cell`. Started from
    rest, it runs START + 2 x HALF filling times of the manifold."""
    V, F, names = solid(c)
    s = c.side
    lo = np.array([-collector.FLANGE_T * 1e-3 - 2 * cell, -(c.r_in + s) - 2 * cell, -(c.r_in + s) - 2 * cell])
    base = 4 * cell
    n = np.ceil((np.array([s + 3 * cell, c.r_in + s + 2 * cell, c.r_in + s + 2 * cell]) - lo) / base).astype(int)
    hi = lo + n * base
    corners = [(x, y, z) for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])]
    block = of.foam_header("blockMeshDict") + "scale 1;\nvertices (" + " ".join("({:.9g} {:.9g} {:.9g})".format(*corners[i]) for i in (0, 1, 3, 2, 4, 5, 7, 6)) + \
        f");\nblocks (hex (0 1 2 3 4 5 6 7) ({n[0]} {n[1]} {n[2]}) simpleGrading (1 1 1));\nedges ();\nboundary ();\n"
    patches = sorted(set(names))
    t = c.shape.offset + 0.011
    r = c.r_in + 0.5 * float(c.shape.side(t))
    inside = (0.5 * float(c.shape.side(t)) + 0.13 * cell, r * math.cos(t), r * math.sin(t))
    keep = "locationInMesh ({:.9g} {:.9g} {:.9g});".format(*inside)
    if c.version == "topology":      # one branched part per passage, not joined to each other: a point just inside each passage end
        t = c.shape.offset + 2 * math.pi * np.arange(c.passages) / c.passages + 0.004
        x, r = -collector.FLANGE_T * 1e-3 + 1.6 * cell, c.r_in + 0.5 * c.side + 0.13 * cell
        keep = "locationsInMesh (" + " ".join(f"(({x:.9g} {r * math.cos(a):.9g} {r * math.sin(a):.9g}) part{k})" for k, a in enumerate(t)) + ");"
    regions = " ".join(f"{p} {{ name {p}; }}" for p in patches)
    snappy = of.foam_header("snappyHexMeshDict") + f"""castellatedMesh true; snap true; addLayers false;
geometry {{ fluid {{ type triSurfaceMesh; file "fluid.stl"; regions {{ {regions} }} }} }}
castellatedMeshControls
{{
  maxLocalCells 4000000; maxGlobalCells 8000000; minRefinementCells 0; nCellsBetweenLevels 3; resolveFeatureAngle 30;
  features (); allowFreeStandingZoneFaces false;
  refinementSurfaces {{ fluid {{ level (2 2); regions {{ {" ".join(f'{p} {{ level (2 2); patchInfo {{ type {"wall" if p == "walls" else "patch"}; }} }}' for p in patches)} }} }} }}
  refinementRegions {{ fluid {{ mode inside; levels ((1e15 2)); }} }}
  {keep}
}}
snapControls {{ nSmoothPatch 3; tolerance 2.0; nSolveIter 50; nRelaxIter 5; nFeatureSnapIter 10; implicitFeatureSnap true; explicitFeatureSnap false; multiRegionFeatureSnap false; }}
addLayersControls {{ }}
meshQualityControls
{{
  maxNonOrtho 65; maxBoundarySkewness 20; maxInternalSkewness 4; maxConcave 80; minVol 1e-18; minTetQuality 1e-15; minArea -1;
  minTwist 0.05; minDeterminant 0.001; minFaceWeight 0.05; minVolRatio 0.01; minTriangleTwist -1; nSmoothScale 4; errorReduction 0.75;
  relaxed {{ maxNonOrtho 75; }}
}}
mergeTolerance 1e-6;
"""
    fluid = float(abs(np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum()) / 6) * 1e-9      # m3
    fill = fluid * c.rho / c.mdot
    dt = float(f"{COURANT * cell / c.v_passage:.2g}")
    steps = math.ceil((START + 2 * HALF) * fill / dt / 10) * 10
    nu = c.mu / c.rho
    k = 1.5 * (0.05 * c.v_passage) ** 2
    omega = math.sqrt(k) / (0.09 ** 0.25 * 0.07 * c.d_passage)
    q_hole = c.mdot / c.n / c.rho

    def fld(obj, cls, dims, internal, bc):
        return of.foam_header(obj, cls) + f"dimensions [{dims}];\ninternalField uniform {internal};\nboundaryField\n{{\n" + \
            "\n".join(f'  {p} {{ {v} }}' for p, v in bc) + "\n}\n"

    ins, outs = '"in.*"', '"out.*"'

    def patch(nm, p, op, fld_, weight=""):
        return (f"  {nm} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 10; log false; "
                f"writeFields false; regionType patch; name {p}; operation {op}; {weight}fields {fld_}; }}")

    funcs = [f"  pTot {{ type pressure; libs (fieldFunctionObjects); mode total; rho rhoInf; rhoInf {c.rho:.9g}; pRef 0; result pTot; "
             "executeControl timeStep; executeInterval 10; writeControl none; }"]
    for j in range(c.n):
        funcs += [patch(f"ps{j}", f"in{j}", "areaAverage", "(p)"), patch(f"pt{j}", f"in{j}", "weightedAverage", "(pTot)", "weightField phi; ")]
    for j in range(c.passages):
        funcs += [patch(f"q{j}", f"out{j}", "sum", "(phi)"), patch(f"ot{j}", f"out{j}", "weightedAverage", "(pTot)", "weightField phi; ")]
    funcs.append(f"  mean {{ type fieldAverage; libs (fieldFunctionObjects); timeStart {START * fill:.9g}; writeControl writeTime; fields ("
                 "U { mean on; prime2Mean off; base time; } p { mean on; prime2Mean off; base time; }); }")
    x_mid = 0.5 * c.side_end
    funcs.append(fields.surfaces([("ring", (x_mid, 0, 0), (1, 0, 0))]))

    files = {
        "system/blockMeshDict": block,
        "system/snappyHexMeshDict": snappy,
        "system/meshQualityDict": of.foam_header("meshQualityDict"),
        "constant/triSurface/fluid.stl": _stl(V, F, names),
        "system/controlDict": of.foam_header("controlDict")
        + f"application pimpleFoam;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\nendTime {steps * dt:.9g};\ndeltaT {dt:.9g};\n"
          "writeControl timeStep;\nwriteInterval 500;\npurgeWrite 1;\nwriteFormat ascii;\nwritePrecision 8;\ntimeFormat general;\ntimePrecision 9;\n"
          "runTimeModifiable true;\nfunctions\n{\n" + "\n".join(funcs) + "\n}\n",
        "system/fvSchemes": of.foam_header("fvSchemes") + """ddtSchemes { default backward; }
gradSchemes { default Gauss linear; grad(U) cellLimited Gauss linear 1; grad(k) cellLimited Gauss linear 1;
  grad(omega) cellLimited Gauss linear 1; }
divSchemes { default none; div(phi,U) Gauss linearUpwind grad(U); div(phi,k) Gauss linearUpwind grad(k);
  div(phi,omega) Gauss linearUpwind grad(omega); div((nuEff*dev2(T(grad(U))))) Gauss linear; }
laplacianSchemes { default Gauss linear limited corrected 0.5; }
interpolationSchemes { default linear; }
snGradSchemes { default limited corrected 0.5; }
wallDist { method meshWave; }
""",
        "system/fvSolution": of.foam_header("fvSolution") + """solvers {
  "(p|pFinal)" { solver GAMG; smoother GaussSeidel; tolerance 1e-7; relTol 0.01; }
  "(U|k|omega)(|Final)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-8; relTol 0.01; }
}
PIMPLE { nOuterCorrectors 2; nCorrectors 1; nNonOrthogonalCorrectors 1; consistent yes; }
relaxationFactors { equations { ".*" 1; } }
""",
        "constant/transportProperties": of.foam_header("transportProperties") + f"transportModel Newtonian;\nnu {nu:.9g};\n",
        "constant/turbulenceProperties": of.foam_header("turbulenceProperties")
        + "simulationType RAS;\nRAS { RASModel kOmegaSST; turbulence on; printCoeffs on; }\n",
        "0/U": fld("U", "volVectorField", "0 1 -1 0 0 0 0", "(0 0 0)", [
            (ins, f"type flowRateInletVelocity; volumetricFlowRate {q_hole:.9g}; extrapolateProfile false; value uniform (0 0 0);"),
            (outs, "type pressureInletOutletVelocity; value uniform (0 0 0);"), ("walls", "type noSlip;")]),
        "0/p": fld("p", "volScalarField", "0 2 -2 0 0 0 0", "0", [
            (ins, "type zeroGradient;"), (outs, "type fixedValue; value uniform 0;"), ("walls", "type zeroGradient;")]),
        "0/k": fld("k", "volScalarField", "0 2 -2 0 0 0 0", f"{k:.6g}", [
            (ins, f"type turbulentIntensityKineticEnergyInlet; intensity 0.05; value uniform {k:.6g};"),
            (outs, f"type inletOutlet; inletValue uniform {k:.6g}; value uniform {k:.6g};"),
            ("walls", f"type kqRWallFunction; value uniform {k:.6g};")]),
        "0/omega": fld("omega", "volScalarField", "0 0 -1 0 0 0 0", f"{omega:.6g}", [
            (ins, f"type turbulentMixingLengthFrequencyInlet; mixingLength {0.07 * c.hole_d:.6g}; value uniform {omega:.6g};"),
            (outs, f"type inletOutlet; inletValue uniform {omega:.6g}; value uniform {omega:.6g};"),
            ("walls", f"type omegaWallFunction; value uniform {omega:.6g};")]),
        "0/nut": fld("nut", "volScalarField", "0 2 -1 0 0 0 0", "0", [
            (ins, "type calculated; value uniform 0;"), (outs, "type calculated; value uniform 0;"),
            ("walls", "type nutUSpaldingWallFunction; value uniform 0;")]),
    }
    stages = [of.Stage(["blockMesh"]), of.Stage(["snappyHexMesh", "-overwrite"]), of.Stage(["checkMesh"]), of.Stage(["decomposePar"]),
              of.Stage(["pimpleFoam"], parallel=True, solver=True), of.Stage(["reconstructPar", "-latestTime"]),
              of.Stage(["postProcess", "-func", "writeCellVolumes", "-latestTime"]), of.Stage(["postProcess", "-func", "writeCellCentres", "-latestTime"])]
    return of.Case(name, files, stages, int(fluid / cell ** 3 * 1.15), steps * dt, dt, 2.0,
                   meta=dict(kind="collector", cell=cell, ring=asdict(c), fill_time=fill))


# ---------------------------------------------------------------- read back

def _internal(path, n=None):
    """internalField of an ascii OpenFOAM field: (cells,) or (cells, 3)."""
    text = Path(path).read_text(encoding="utf-8")
    head = text.index("internalField")
    if text[head:head + 60].split()[1] == "uniform":
        raise of.OpenFOAMError(f"{path} holds a uniform field, the run did not start")
    start = text.index("(", head)
    count = int(text[head:start].split()[-1])
    vector = "List<vector>" in text[head:start]
    end = text.index("\n)", start)
    values = np.array(text[start + 1:end].replace("(", " ").replace(")", " ").split(), float)
    return values.reshape(count, 3) if vector else values


def _halves(folder, name, end, fill):
    """Mean of one history over each half of the averaging time."""
    a = np.array(of.history(folder, name))
    return [float(a[(a[:, 0] > end - (2 - k) * HALF * fill) & (a[:, 0] <= end - (1 - k) * HALF * fill), 1].mean()) for k in (0, 1)]


def read(folder):
    """Results of a finished run beside the hand calculation: drop, channel spread, passage split and dead volume."""
    folder = Path(folder)
    job = of.status(folder)
    c = Collector(**job["meta"]["ring"])
    fill = job["meta"]["fill_time"]
    names = [f"{k}{j}" for k in ("ps", "pt") for j in range(c.n)] + [f"{k}{j}" for k in ("q", "ot") for j in range(c.passages)]
    end = min(of.history(folder, k)[-1][0] for k in names)
    if end < (START + 2 * HALF) * fill - 20 * job["dt"]:
        raise of.OpenFOAMError(f"the run has not reached its planned length: {end:g} s")
    h = {k: np.array(_halves(folder, k, end, fill)) for k in names}
    ps2 = np.array([h[f"ps{j}"] for j in range(c.n)]) * c.rho                   # p is p/rho in the solver, pTot is already Pa
    ps, pt = ps2.mean(1), np.array([h[f"pt{j}"].mean() for j in range(c.n)])
    q = np.array([h[f"q{j}"].mean() for j in range(c.passages)]) * c.rho
    ot = np.array([h[f"ot{j}"].mean() for j in range(c.passages)])
    flow = 1.0 - (ps - ps.mean()) / c.slope
    spreads = np.ptp(ps2, axis=0) / c.slope
    change = dict(spread=float(abs(spreads[1] - spreads[0])), dp=float(abs(ps2[:, 1].mean() / ps2[:, 0].mean() - 1)))
    r = dict(name=job["name"], ring=dict(job["meta"]["ring"]), cell=job["meta"]["cell"], cells=job["cells"], steps=round(end / job["dt"]), time=float(end),
             dp=float(ps.mean()), dp_total=float(pt.mean() - (ot * q).sum() / q.sum()), hole_pressure=[float(v) for v in ps],
             flow_over_mean=[float(v) for v in flow], spread=float(flow.max() - flow.min()), sum_over_total=float(q.sum() / c.mdot),
             passage_over_mean=[float(v) for v in q / q.mean()], halves=change,
             settled=bool(change["spread"] < AGREE["spread"] and change["dp"] < DP_LIMIT and np.isfinite(ps).all()), prediction=predict(c))
    times = sorted((d for d in folder.iterdir() if d.is_dir() and d.name.replace(".", "").isdigit() and (d / "V").is_file()), key=lambda d: float(d.name))
    if times:
        t = times[-1]
        vol, U, C_, p = _internal(t / "V"), _internal(t / "UMean"), _internal(t / "C"), _internal(t / "pMean") * c.rho
        speed = np.linalg.norm(U, axis=1)
        ring = np.hypot(C_[:, 1], C_[:, 2]) >= c.r_in                           # not the holes
        ring &= C_[:, 0] >= 0.0                                                  # not the passages
        r["dead"] = float(vol[ring & (speed < DEAD * c.v_passage)].sum() / vol[ring].sum())
        r["cells"] = len(vol)
        if c.version != "topology":
            r["view"] = view(c, C_, speed, p)
    return r


def view(c, centres, speed, p, n_theta=144, n_sec=40):
    """What the app draws: the ring's outer skin coloured by wall pressure and its middle cut coloured by speed, sampled at the
    nearest cell. Positions in mm with x from the injector face of the ring."""
    from scipy.spatial import cKDTree
    tree = cKDTree(centres * 1e3)
    s = c.sizes
    V, F = collector.ring_mesh(c.r_in * 1e3, 0.0, lambda t: c.shape.side(t) * 1e3, collector.CORNER * s["side"], n_theta, n_sec)
    skin = p[tree.query(V)[1]]
    # middle cut: x = half the narrowest side, from the inner wall to the outer wall at each angle
    t = np.linspace(0, 2 * np.pi, n_theta, endpoint=False)
    w = c.shape.side(t) * 1e3
    u = np.linspace(0.04, 0.96, 12)
    rad = c.r_in * 1e3 + w[:, None] * u[None, :]
    P = np.stack([np.full_like(rad, 0.5 * s["side_end"]), rad * np.cos(t)[:, None], rad * np.sin(t)[:, None]], axis=-1).reshape(-1, 3)
    cut = speed[tree.query(P)[1]]
    i, j = np.meshgrid(np.arange(n_theta), np.arange(len(u) - 1), indexing="ij")
    a, b = i * len(u) + j, ((i + 1) % n_theta) * len(u) + j
    G = np.concatenate([np.stack([a, b, b + 1], -1).reshape(-1, 3), np.stack([a, b + 1, a + 1], -1).reshape(-1, 3)])
    rnd = lambda v, k: np.round(v, k).ravel().tolist()  # noqa: E731
    return dict(skin=dict(positions=rnd(V, 3), triangles=F.ravel().tolist(), values=rnd(skin / 1e5, 4)),
                cut=dict(positions=rnd(P, 3), triangles=G.ravel().tolist(), values=rnd(cut, 2)))


def compare(a, b):
    """Two mesh sizes of one shape: how far apart, and whether within AGREE."""
    d = dict(dp=abs(a["dp"] / b["dp"] - 1), spread=abs(a["spread"] - b["spread"]), dead=abs(a.get("dead", math.nan) - b.get("dead", math.nan)))
    return dict(difference=d, limit=AGREE, ok=bool(a["settled"] and b["settled"] and all(d[k] <= AGREE[k] for k in AGREE)))


def same_shape(a, b):
    """Whether two runs (ring dicts) are of the same manifold and flow."""
    a, b = ({"bore": None, "angle": 0.0, "version": "", **d} for d in (a, b))        # runs stored before these settings
    return a.keys() == b.keys() and all(a[k] == b[k] if isinstance(a[k], str) or a[k] is None or b[k] is None else math.isclose(a[k], b[k], rel_tol=2e-3, abs_tol=1e-9) for k in a)


def verdict(r, agreement, target):
    """The plain reading of one result, as lines of text. agreement: compare() of two mesh sizes, or None. target: the app's largest
    channel flow spread (ManifoldShape.target)."""
    c = Collector(**r["ring"])
    lines = []
    if agreement is None:
        lines.append("NOT CHECKED: one mesh size only. Two sizes must agree before a number is relied on.")
    elif not agreement["ok"] and any(v > agreement.get("limit", AGREE)[k] for k, v in agreement.get("difference", {"dp": math.inf}).items()):
        lines.append("NOT CHECKED: the two mesh sizes do not agree, so no number here is to be relied on.")
    elif not (r["settled"] and agreement["ok"]):
        lines.append("NOT CHECKED: the flow had not settled.")
    lines.append(f"Channel flows differ by {100 * r['spread']:.1f} % (highest less lowest, over the mean): "
                 f"{'within' if r['spread'] <= target else 'above'} the app's {100 * target:g} % target, a choice with no source.")
    passage = predict(c)["passage"]
    drop = f"{r['dp'] / 1e5:.2f} bar from the channels to the injector end of the passages, {100 * r['dp'] / c.dp_ch:.0f} % of the jacket's own drop. "
    lines.append(drop if c.version == "topology" else drop + f"The passages run at {c.v_passage:.0f} m/s, and by hand they alone take {passage / 1e5:.2f} bar."
                 + (" Most of this shape's pressure loss is in the passages." if passage > 0.5 * r["dp"] else ""))
    if "dead" in r:
        lines.append(f"{100 * r['dead']:.0f} % of the ring moves slower than {100 * DEAD:g} % of the passage speed.")
    lines.append("UNVALIDATED: no measurement exists. Wall strength, print and the injector beyond the passages are NOT CHECKED.")
    return lines


def monitor(folder, points=400):
    c = Collector(**of.status(folder)["meta"]["ring"])
    h = [of.history(folder, f"ps{j}") for j in range(c.n)]
    n = min(len(v) for v in h)
    keep = of.thin(list(range(n)), points)
    return dict(iteration=[h[0][i][0] for i in keep], series=[
        dict(name=f"channel {j}", quantity="pressure above the passage ends", unit="bar", values=[v[i][1] * c.rho / 1e5 for i in keep]) for j, v in enumerate(h)])


def planes(folder):
    c = Collector(**of.status(folder)["meta"]["ring"])

    def inside(y, z):
        r = np.hypot(y, z)
        return (r > c.r_in * 1e3) & (r < (c.r_in + c.side) * 1e3)

    return [fields.Plane("ring", "Ring, cut across the axis", (1, 2), ("y, mm", "z, mm"), inside)], c.rho


def scaled(c, **over):
    """A copy with other shape settings (SI), for studies."""
    return replace(c, **over)
