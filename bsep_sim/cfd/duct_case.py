# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Small OpenFOAM case with an exact answer, used to prove an installation and time it: laminar flow in a square duct with
no-slip walls, followed by a slip-walled porous block. SI units.

Exact values: fully developed laminar square duct, Darcy f Re = 56.908 (series solution, exact_f_re). Porous block with
uniform flow, dp = 0.5 rho f u^2 L.
"""

from __future__ import annotations

import math

from . import fields
from . import openfoam as of

D, RE, U, RHO = 0.01, 50.0, 0.1, 1000.0
L_DUCT, L_REST, L_POR, F_POR = 10 * D, 2 * D, 5 * D, 400.0
X1, X2 = 6 * D, 9 * D


def exact_f_re(terms=60):
    """Darcy f Re of a square duct from the Fourier series of the velocity (half side a, dp/dx = -G, mu = 1)."""
    s = sum(math.tanh(n * math.pi / 2) / n ** 5 for n in range(1, 2 * terms, 2))
    mean = (1.0 / 3.0) * (1 - 192 / math.pi ** 5 * s)       # u_mean mu / (G a^2)
    return 8.0 / mean                                       # f = 2 G Dh / (rho u^2), Dh = 2 a


def build(n, iterations=1000):
    """n cells across the duct. The porous block is a separate slip-walled duct with its own inlet."""
    nx, nr, np_ = round(L_DUCT / D * n / 2), round(L_REST / D * n / 2), round(L_POR / D * n / 2)
    y2 = 2 * D
    verts, blocks = [], []

    def box(x0, x1, y0, nx_, zone=""):
        b = len(verts)
        verts.extend([(x0, y0, 0), (x1, y0, 0), (x1, y0 + D, 0), (x0, y0 + D, 0),
                      (x0, y0, D), (x1, y0, D), (x1, y0 + D, D), (x0, y0 + D, D)])
        blocks.append(f"  hex ({' '.join(str(b + i) for i in range(8))}) {zone} ({nx_} {n} {n}) simpleGrading (1 1 1)")

    box(0, L_DUCT, 0, nx)
    box(0, L_REST, y2, nr)
    box(L_REST, L_REST + L_POR, y2, np_, "porous")
    sides = lambda b: f"({b} {b+1} {b+5} {b+4}) ({b+3} {b+7} {b+6} {b+2}) ({b} {b+3} {b+2} {b+1}) ({b+4} {b+5} {b+6} {b+7})"  # noqa: E731
    mesh = of.foam_header("blockMeshDict") + "scale 1;\nvertices\n(\n" + "\n".join(f"  ({x:.9g} {y:.9g} {z:.9g})" for x, y, z in verts) + \
        "\n);\nblocks\n(\n" + "\n".join(blocks) + "\n);\nboundary\n(\n" + \
        f"  walls {{ type wall; faces ({sides(0)}); }}\n  slip {{ type patch; faces ({sides(8)} {sides(16)}); }}\n" \
        "  inlet { type patch; faces ((0 4 7 3) (8 12 15 11)); }\n  outlet { type patch; faces ((1 2 6 5) (17 18 22 21)); }\n" \
        "  joinA { type patch; faces ((9 10 14 13)); }\n  joinB { type patch; faces ((16 20 23 19)); }\n);\n" \
        "mergePatchPairs ( (joinA joinB) );\n"

    def plane(name, x, y0):
        return (f"  {name} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 10; log false; "
                f"writeFields false; regionType sampledSurface; name {name}; operation areaAverage; fields (p);\n    sampledSurfaceDict "
                f"{{ type cuttingPlane; point ({x:.9g} 0 0); normal (1 0 0); interpolate true; "
                f"bounds (-1 {y0 - 0.1 * D:.9g} -1) (1 {y0 + 1.1 * D:.9g} 1); }} }}")

    fld = lambda obj, cls, dims, v, bc: of.foam_header(obj, cls) + f"dimensions [{dims}];\ninternalField uniform {v};\nboundaryField\n{{\n{bc}\n}}\n"  # noqa: E731
    files = {
        "system/blockMeshDict": mesh,
        "system/controlDict": of.foam_header("controlDict") + "application simpleFoam;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\n"
        f"endTime {iterations};\ndeltaT 1;\nwriteControl timeStep;\nwriteInterval 100;\npurgeWrite 1;\nwriteFormat binary;\n"
        "writePrecision 8;\nrunTimeModifiable true;\nfunctions\n{\n" + "\n".join(
            [plane("p1", X1, 0), plane("p2", X2, 0), plane("por1", L_REST / 2, y2),
             fields.surfaces([("duct", (0, 0, D / 2 + 0.1 * D / n), (0, 0, 1))])]) + "\n}\n",
        "system/fvSchemes": of.foam_header("fvSchemes") + "ddtSchemes { default steadyState; }\ngradSchemes { default Gauss linear; }\n"
        "divSchemes { default none; div(phi,U) bounded Gauss linearUpwind grad(U); div((nuEff*dev2(T(grad(U))))) Gauss linear; }\n"
        "laplacianSchemes { default Gauss linear corrected; }\ninterpolationSchemes { default linear; }\nsnGradSchemes { default corrected; }\n",
        "system/fvSolution": of.foam_header("fvSolution") + "solvers {\n  p { solver GAMG; smoother GaussSeidel; tolerance 1e-10; relTol 0.01; }\n"
        "  U { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-11; relTol 0.01; }\n}\n"
        "SIMPLE { nNonOrthogonalCorrectors 0; consistent yes; residualControl { p 1e-6; U 1e-7; } }\n"
        "relaxationFactors { equations { U 0.9; } }\n",
        "constant/transportProperties": of.foam_header("transportProperties") + f"transportModel Newtonian;\nnu {U * D / RE:.9g};\n",
        "constant/turbulenceProperties": of.foam_header("turbulenceProperties") + "simulationType laminar;\n",
        "constant/fvOptions": of.foam_header("fvOptions") + "porosity { type explicitPorositySource; explicitPorositySourceCoeffs {\n"
        f"  selectionMode cellZone; cellZone porous; type DarcyForchheimer; d (0 0 0); f ({F_POR} {F_POR} {F_POR});\n"
        "  coordinateSystem { origin (0 0 0); e1 (1 0 0); e2 (0 1 0); } } }\n",
        "0/U": fld("U", "volVectorField", "0 1 -1 0 0 0 0", f"({U} 0 0)", f"  inlet {{ type fixedValue; value uniform ({U} 0 0); }}\n"
                   f"  outlet {{ type zeroGradient; }}\n  walls {{ type noSlip; }}\n  slip {{ type slip; }}\n"
                   "  \"join.*\" { type slip; }"),
        "0/p": fld("p", "volScalarField", "0 2 -2 0 0 0 0", "0", "  outlet { type fixedValue; value uniform 0; }\n"
                   "  \"(inlet|walls|slip|join.*)\" { type zeroGradient; }"),
    }
    cells = (nx + nr + np_) * n * n
    return of.Case(f"duct_{n}", files, [of.Stage(["blockMesh"]), of.Stage(["checkMesh"]), of.Stage(["decomposePar"]),
                                       of.Stage(["simpleFoam"], parallel=True, solver=True)], cells, float(iterations),
                   meta=dict(kind="duct", n=n))


def read(folder):
    job = of.status(folder)
    last = {k: of.history(folder, k)[-1][1] for k in ("p1", "p2", "por1")}          # p / rho
    f_re = (last["p1"] - last["p2"]) / (X2 - X1) * D / (0.5 * U * U) * RE
    por, por_exact = last["por1"], 0.5 * F_POR * U * U * L_POR
    return dict(name=job["name"], cells=job["cells"], iterations=job["time"], solver_converged=job.get("converged", False),
                f_re=f_re, f_re_exact=exact_f_re(), f_re_error=f_re / exact_f_re() - 1.0,
                porous_error=por / por_exact - 1.0, solver_seconds=job["solver_seconds"], nprocs=job["nprocs"],
                core_seconds_per_cell_iteration=of.measured_rate(job), peak_rss_gb=job.get("peak_rss_gb"))


def monitor(folder, points=400):
    """f Re of the duct and the porous drop over their exact values against the iteration."""
    p1, p2, por = (of.history(folder, k) for k in ("p1", "p2", "por1"))
    n = min(len(p1), len(p2), len(por))
    keep = of.thin(list(range(n)), points)
    k = 1.0 / (X2 - X1) * D / (0.5 * U * U) * RE / exact_f_re()
    return dict(iteration=[p1[i][0] for i in keep], series=[
        dict(name="duct f Re", quantity="over the exact value", unit="-", values=[(p1[i][1] - p2[i][1]) * k for i in keep]),
        dict(name="porous drop", quantity="over the exact value", unit="-", values=[por[i][1] / (0.5 * F_POR * U * U * L_POR) for i in keep])])


def planes(folder):
    """(planes, density) of the field pictures of a run."""
    d, end = D * 1e3, (L_REST + L_POR) * 1e3

    def inside(x, y):
        return ((y > 0) & (y < d)) | ((y > 2 * d) & (y < 3 * d) & (x < end))

    return [fields.Plane("duct", "Duct and porous block, plane at mid height", (0, 1), ("x, mm", "y, mm"), inside)], RHO
