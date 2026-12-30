# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Topology optimisation of the built-in fuel manifold of the demo engine with OpenFOAM's adjointOptimisationFoam (porosity-based,
continuous adjoint: Borrvall and Petersson 2003; Papoutsis-Kiachagias and Giannakoglou 2016). docs/verification/collector-cfd.md.

    python tools/collector_topology.py case DIR      writes the case
    (run in DIR)  blockMesh && topoSet && createPatch -overwrite && decomposePar && mpirun -np 4 adjointOptimisationFoam -parallel
                  && reconstructPar -latestTime
    python tools/collector_topology.py shape DIR     reads the porosity, applies the print limits, stores the shape

The domain is half of one passage's sector (symmetry planes), from the outer wall of the jacket to H outward and from the far face of
the flange to H downstream. The flow is laminar with a constant effective viscosity; the result is judged by the turbulent CFD."""
from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

import numpy as np

from bsep_sim.cad import collector
from bsep_sim.cfd import collector_case as cc
from bsep_sim.cfd import openfoam as of

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data/verification/collector_cfd/topology.npz"
H = 8.0             # mm, design envelope outward of the jacket and downstream of the flange face
CELL = 0.4          # mm
PASSAGES = 6
D_OUT = 6.0             # mm, the shape-tuned passage's exit, so both meet the same injector hole
FLUID = 0.30        # largest fluid share of the domain: the shape-tuned version's volume
RE_EFF = 500.0      # passage Reynolds number of the effective viscosity
CYCLES = 70


def base():
    return cc.from_config(ROOT / "configs/demo_3kN_40bar.yaml", passages=PASSAGES)


def grid(c):
    offset = c.shape.offset
    span = math.pi / PASSAGES
    r_in = c.r_in * 1e3
    r_c = r_in + 0.5 * H
    n = (round((H + collector.FLANGE_T) / CELL), round(H / CELL), round(span * r_c / CELL))
    holes = [t for j in range(c.n) for t in [(2 * math.pi * j / c.n - offset) % (2 * math.pi)] if t <= span + 1e-9]
    return offset, span, r_in, r_c, n, holes


def case(folder):
    c = base()
    offset, span, r_in, r_c, (nx, nr, nt), holes = grid(c)
    folder = Path(folder)
    d, m = c.hole_d * 1e3, 1e-3
    v_in = c.mdot / c.n / (c.rho * math.pi * c.hole_d ** 2 / 4)
    nu = c.v_passage * c.d_passage / RE_EFF
    pt = lambda x, r, t: (x * m, r * m * math.cos(t), r * m * math.sin(t))
    x0, x1, r1 = -collector.FLANGE_T, H, r_in + H
    verts = [pt(x, r, t) for t in (0.0, span) for r in (r_in, r1) for x in (x0, x1)]       # 0..3 at t=0, 4..7 at t=span
    arcs = "".join(f"arc {a} {b} ({'{:.9g} {:.9g} {:.9g}'.format(*pt(x, r, span / 2))})\n"
                   for a, b, x, r in ((0, 4, x0, r_in), (1, 5, x1, r_in), (2, 6, x0, r1), (3, 7, x1, r1)))
    block = of.foam_header("blockMeshDict") + "scale 1;\nvertices (" + " ".join("({:.9g} {:.9g} {:.9g})".format(*v) for v in verts) + \
        f");\nblocks (hex (0 1 3 2 4 5 7 6) ({nx} {nr} {nt}) simpleGrading (1 1 1));\nedges ({arcs});\nboundary (\n" + \
        "  walls { type wall; faces ((0 1 5 4) (2 6 7 3) (0 4 6 2) (1 3 7 5)); }\n" + \
        "  sym0 { type symmetry; faces ((0 2 3 1)); }\n  sym1 { type symmetry; faces ((4 5 7 6)); }\n);\n"

    def cyl(name, p1, p2, radius, kind="faceSet", source="cylinderToFace", action="subset"):
        return (f"{{ name {name}; type {kind}; action {action}; source {source}; point1 ({'{:.9g} {:.9g} {:.9g}'.format(*p1)}); "
                f"point2 ({'{:.9g} {:.9g} {:.9g}'.format(*p2)}); radius {radius * m:.9g}; }}")

    outlet = (pt(x0 - 0.1, r_c, 0.0), pt(x0 + 0.1, r_c, 0.0), D_OUT / 2)
    ports = [(pt(0.5 * H, r_in - 0.6, t), pt(0.5 * H, r_in + 0.3, t), d / 2) for t in holes]
    actions = []
    for name, (p1, p2, radius) in [(f"in{k}", h) for k, h in enumerate(ports)] + [("out", outlet)]:
        actions += [f"{{ name {name}; type faceSet; action new; source patchToFace; patch walls; }}", cyl(name, p1, p2, radius)]
    # fluid kept clear in front of every opening
    keep = [cyl("keep", pt(0.5 * H, r_in, t), pt(0.5 * H, r_in + 3 * CELL, t), d / 2, "cellSet", "cylinderToCell",
                "new" if k == 0 else "add") for k, t in enumerate(holes)]
    keep.append(cyl("keep", pt(x0, r_c, 0.0), pt(x0 + 3 * CELL, r_c, 0.0), D_OUT / 2, "cellSet", "cylinderToCell", "add"))
    keep.append("{ name keep; type cellZoneSet; action new; source setToCellZone; set keep; }")
    topo = of.foam_header("topoSetDict") + "actions (\n" + "\n".join(actions + keep) + "\n);\n"
    ins = [f"in{k}" for k in range(len(ports))]
    patches = of.foam_header("createPatchDict") + "pointSync false;\npatches (\n" + "\n".join(
        f"{{ name {p}; patchInfo {{ type patch; }} constructFrom set; set {p}; }}" for p in ins + ["out"]) + "\n);\n"

    def fld(obj, cls, dims, internal, inlet, outlet_):
        bc = [("walls", "type fixedValue; value uniform (0 0 0);" if cls == "volVectorField" else "type zeroGradient;"),
              ('"sym.*"', "type symmetry;"), ('"in.*"', inlet), ("out", outlet_)]
        return of.foam_header(obj, cls) + f"dimensions [{dims}];\ninternalField uniform {internal};\nboundaryField\n{{\n" + \
            "".join(f"  {p} {{ {v} }}\n" for p, v in bc) + "}\n"

    def solver(n):
        return f"solutionControls {{ nIters {n}; consistent true; residualControl {{ \"p.*\" 1e-6; \"U.*\" 1e-6; \"pa.*\" 1e-6; }} }}"

    adj = "type incompressible; solver adjointSimple;"
    opt = of.foam_header("optimisationDict") + f"""optimisationManager steadyOptimisation;
primalSolvers {{ op1 {{ active true; type incompressible; solver simple; {solver(200)} }} }}
adjointManagers {{ m1 {{ primalSolver op1; adjointSolvers {{
  losses {{ active true; {adj} ATCModel {{ ATCModel standard; }} {solver(200)}
    objectives {{ type incompressible; objectiveNames {{ losses {{ weight 1; type PtLosses; patches ("in.*" out); normalise true; }} }} }} }}
  vol {{ active true; type null; isConstraint true;
    objectives {{ type geometric; objectiveNames {{ vol {{ weight 1; type topOVolume; percentage {FLUID}; }} }} }} }}
}} }} }}
optimisation
{{
  designVariables {{ type topO; sensitivityType topO; fixedZeroPorousZones (keep);
    regularisation {{ regularise true; growFromWalls false; radius {0.8 * m:.9g}; function tanh; b 20; }}
    betaMaxType Darcy; DarcyCoeffs {{ inletPatches (in0); }} maxInitChange 0.2; }}
  updateMethod {{ method ISQP; targetConstraintReduction 0.1; preconditioner ShermanMorrison; }}
}}
"""
    files = {
        "system/blockMeshDict": block, "system/topoSetDict": topo, "system/createPatchDict": patches, "system/optimisationDict": opt,
        "system/decomposeParDict": of.decompose_dict(4),
        "system/controlDict": of.foam_header("controlDict") + f"application adjointOptimisationFoam;\nstartFrom latestTime;\nstartTime 0;\n"
        f"stopAt endTime;\nendTime {CYCLES};\ndeltaT 1;\nwriteControl timeStep;\nwriteInterval 10;\npurgeWrite 2;\nwriteFormat ascii;\n"
        "writePrecision 7;\ntimeFormat general;\ntimePrecision 6;\nrunTimeModifiable true;\n",
        "system/fvSchemes": of.foam_header("fvSchemes") + """ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; gradUATC cellLimited Gauss linear 1; gradUConv cellLimited Gauss linear 1; gradUaConv cellLimited Gauss linear 1; }
divSchemes { default Gauss linear; div(phi,U) bounded Gauss linearUpwindV gradUConv; "div\\(-phi,Ua.*\\)" bounded Gauss linearUpwindV gradUaConv; }
interpolationSchemes { default linear; }
laplacianSchemes { default Gauss linear corrected; }
snGradSchemes { default corrected; }
""",
        "system/fvSolution": of.foam_header("fvSolution") + """SIMPLE { nNonOrthogonalCorrectors 0; }
solvers { "p|pa.*|bTilda" { solver PCG; preconditioner DIC; tolerance 1e-12; relTol 0.01; }
  "U|Ua.*" { solver smoothSolver; smoother GaussSeidel; tolerance 1e-12; relTol 0.1; } }
relaxationFactors { fields { p 0.6; "pa.*" 0.6; } equations { U 0.8; "Ua.*" 0.6; } }
""",
        "system/fvOptions": of.foam_header("fvOptions") + "momSource { type topOSource; names (U Ua); function BorrvallPetersson; b 100; interpolationField beta; }\n",
        "constant/transportProperties": of.foam_header("transportProperties") + f"transportModel Newtonian;\nnu {nu:.9g};\n",
        "constant/turbulenceProperties": of.foam_header("turbulenceProperties") + "simulationType laminar;\n",
        "constant/adjointRASProperties": of.foam_header("adjointRASProperties") + "adjointRASModel adjointLaminar;\nadjointTurbulence on;\n",
        "0/U": fld("U", "volVectorField", "0 1 -1 0 0 0 0", "(0 0 0)",
                   f"type surfaceNormalFixedValue; refValue uniform {-v_in:.9g}; value uniform (0 0 0);", "type zeroGradient;"),
        "0/Ua": fld("Ua", "volVectorField", "0 1 -1 0 0 0 0", "(0 0 0)", "type adjointInletVelocity; value uniform (0 0 0);",
                    "type adjointOutletVelocityFlux; value uniform (0 0 0);"),
        "0/p": fld("p", "volScalarField", "0 2 -2 0 0 0 0", "0", "type zeroGradient;", "type fixedValue; value uniform 0;"),
        "0/pa": fld("pa", "volScalarField", "0 2 -2 0 0 0 0", "0", "type zeroGradient;", "type adjointOutletPressure; value uniform 0;"),
    }
    shutil.rmtree(folder, ignore_errors=True)
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")


def printable(solid, wall=1, channel=1):
    """Print limits on the voxel shape solid[x, r, t] (x is the build direction, cubic cells): no metal thinner than 2 x wall + 1 cells and
    no fluid thinner than 2 x channel + 1 cells, then the additive manufacturing filter of Langelaar (2017): metal with no metal
    below it within 45 degrees cannot be built and becomes fluid."""
    from scipy import ndimage
    ball = ndimage.generate_binary_structure(3, 1)
    thick = lambda a, n: ndimage.binary_opening(np.pad(a, n + 1, mode="edge"), ball, iterations=n)[(slice(n + 1, -n - 1),) * 3]
    out = thick(solid, wall)
    out = ~thick(~out, channel)
    for i in range(1, len(out)):
        # below the lowest r layer is the metal of the jacket; the sides are symmetry planes
        below = np.pad(out[i - 1], 1, mode="edge")
        below[0] = True
        out[i] &= ndimage.maximum_filter(below, 3)[1:-1, 1:-1]
    return out


def shape(folder):
    """Reads the porosity of the last cycle, applies the print limits and stores the fluid surface of one passage's sector."""
    import manifold3d as m3
    from scipy import ndimage
    c = base()
    offset, span, r_in, r_c, (nx, nr, nt), holes = grid(c)
    times = [p for p in Path(folder).iterdir() if (p / "beta").is_file() and p.name != "0"]
    beta = cc._internal(max(times, key=lambda p: float(p.name)) / "beta").reshape(nt, nr, nx).transpose(2, 1, 0)
    pad_x, pad_r = round(H / CELL), 2
    solid = np.ones((nx + pad_x, nr + pad_r, nt), bool)
    solid[:nx, :nr] = beta > 0.5
    dx, dr, dt = (H + collector.FLANGE_T) / nx, H / nr, span / nt
    x = -collector.FLANGE_T + (np.arange(len(solid)) + 0.5) * dx
    r = r_in + (np.arange(nr + pad_r) + 0.5) * dr
    t = (np.arange(nt) + 0.5) * dt
    disc = np.hypot(r[:, None] * np.cos(t) - r_c, r[:, None] * np.sin(t))       # distance from the passage axis on the flange face
    face = int(round(1.0 / dx))
    solid[:face] |= disc > D_OUT / 2                     # only the passage leaves the flange face
    solid = printable(solid)
    solid[:face] = (disc > D_OUT / 2)[None]
    fluid = ~solid
    label = ndimage.label(fluid)[0]
    fluid = label == label[0][disc < D_OUT / 4][0]       # what is joined to the passage
    # one passage's sector (both halves), with a cell of the neighbours so that the copies overlap
    both = np.concatenate([fluid[:, :, ::-1], fluid], axis=2)
    both = np.concatenate([both[:, :, -2:], both, both[:, :, :2]], axis=2)
    field = np.pad(ndimage.gaussian_filter(both.astype(float), 0.7, mode="nearest"), ((2, 2), (2, 2), (0, 0)))
    field[:2] = field[2]                                 # runs on through the flange face, cut off flat below
    sample = lambda i, j, k: float(ndimage.map_coordinates(field, [[i], [j], [k]], order=1, mode="nearest")[0]) - 0.5
    body = m3.Manifold.level_set(sample, [0.0, 0.0, 0.5] + [field.shape[0] - 1.0, field.shape[1] - 1.0, field.shape[2] - 1.5], 0.8)
    mesh = body.to_mesh64()
    P = np.asarray(mesh.vert_properties)[:, :3]
    X = -collector.FLANGE_T + (P[:, 0] - 2 + 0.5) * dx
    R = r_in + (P[:, 1] - 2 + 0.5) * dr
    T = (P[:, 2] - 2 - nt + 0.5) * dt                    # zero on the passage axis
    V = np.column_stack([X, R * np.cos(T), R * np.sin(T)])
    F = np.asarray(mesh.tri_verts, np.int64)
    if np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() < 0:
        F = F[:, ::-1]
    body = m3.Manifold(m3.Mesh64(vert_properties=V, tri_verts=np.asarray(F, np.uint64)))
    if body.is_empty():
        raise ValueError(f"no closed surface: {body.status()}")
    mesh = body.simplify(0.1).trim_by_plane((1.0, 0.0, 0.0), -collector.FLANGE_T).to_mesh64()
    V = np.asarray(mesh.vert_properties)[:, :3]
    np.savez_compressed(STORE, V=np.round(V * 1000).astype(np.int32), F=np.asarray(mesh.tri_verts, np.int32), passages=PASSAGES, d_out=D_OUT,
                        r_in=r_in, n_channels=c.n, hole_x=0.5 * H)
    print(len(mesh.tri_verts), "triangles", STORE.stat().st_size, "bytes")


if __name__ == "__main__":
    what, folder = sys.argv[1], sys.argv[2]
    {"case": case, "shape": shape}[what](folder)
