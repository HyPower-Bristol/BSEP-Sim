# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flow through one passage of an injector element, a round hole or an annulus, from a feed volume into the chamber space, for
OpenFOAM (simpleFoam, k-omega SST, a 5 degree wedge). SI units. Gives the discharge coefficient and pressure drop of the passage at
the design flow beside the values of the sizing (bsep_sim.injector.design.size). One case holds one circuit, ox or fuel.

Single-phase liquid. A swirl passage holds an air core that a single-phase run cannot have, so it is refused, as are pintle
ports, gases and N2O. The chamber space is filled with the same liquid, there is no spray. A hole of a multi-hole element is run
alone, straight and fed from rest: no impingement angle and no manifold crossflow. Sharp-edged entrance. No fitted constant.
UNVALIDATED.

cd and dp follow bsep_sim.validation.outside.KINDS['injector']: mass flow over pi R^2 (2 rho dp)^0.5 with the full circle of the
outer radius, and static pressure in the feed volume less that at the passage exit. cd_flow_area is on the open area, as the sizing.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

from . import fields
from . import openfoam as of
from .plume_case import WEDGE, _field, _Mesh, _stretch, _turbulence

ITERATIONS = 1500
L_OVER_D, L_OVER_GAP = 4.0, 10.0    # assumed where the design gives no length, and flagged
SETTLED, SWING_ROWS = 0.005, 50     # largest swing of dp over the last 50 samples (500 iterations) of a settled run
CIRCUITS = dict(ox="inner", fuel="outer")       # first and second circuit of the outside-result quantities
KINDS = dict(front="wedge", back="wedge", inlet="patch", outlet="patch", walls="wall")


def passage(config, circuit="ox"):
    """The sized passage that is run: dict of radii and length [m], mass flow through it [kg/s], liquid, sizing values and flags."""
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    from bsep_sim.injector import design, elements, plain_orifice
    from bsep_sim.validation import outside
    if circuit not in CIRCUITS:
        raise of.OpenFOAMError(f"unknown circuit {circuit!r}. Known: {', '.join(CIRCUITS)}")
    cfg = io.load(config) if isinstance(config, (str, Path)) else config
    if cfg.injector is None and cfg.orifice_injector is None:
        raise of.OpenFOAMError("the design has no injector: add an injector or orifice_injector block")
    res = analyze(cfg.model_copy(update=dict(structures=None, transient=None, losses=None)))
    g = design.size(res)["geometry"]
    c, e, n = g["circuits"][circuit], g["element"][circuit], g["operating"]["n_elements"]
    shape = e.get("shape", "swirl" if "nozzle_bore_d_mm" in e else "round")
    if shape == "swirl":
        raise of.OpenFOAMError(f"the {circuit} passage is a swirl nozzle. Its flow holds an air core, which a single-phase run cannot have, so discharge coefficient, "
                               "pressure drop, film thickness and cone angle need a two-phase method, which is not built")
    if shape == "port":
        raise of.OpenFOAMError(f"the {circuit} passage is a pintle port or gap, which this axisymmetric case cannot represent")
    o = res.config.operating
    name = o.oxidizer if circuit == "ox" else o.fuel
    if name == "N2O":
        raise of.OpenFOAMError("N2O flashes in the passage: a single-phase liquid run does not apply")
    stream = elements.Stream(res, circuit, c["T_K"], "nhne")
    p1 = o.pc + c["dp_bar"] * 1e5
    st = stream.state(p1)
    if st["kind"] != "liquid" or st["mu"] is None:
        raise of.OpenFOAMError(f"{name} is not a liquid with a known viscosity at the injector: this case is for liquids only")
    pv = st["p_vap"]
    if pv is not None and pv >= o.pc:
        raise of.OpenFOAMError(f"{name} boils in the passage (vapour pressure {pv / 1e5:.1f} bar, chamber {o.pc / 1e5:.1f} bar): a single-phase run does not apply")
    flags = ["UNVALIDATED: single-phase RANS of one straight passage, the chamber space filled with the same liquid, no spray"]
    if pv is not None and (p1 - pv) / (p1 - o.pc) < plain_orifice.K_INCEPTION_SHARP:
        flags.append(f"cavitation is expected in a sharp-edged passage (K = {(p1 - pv) / (p1 - o.pc):.2f}), and the run has none")
    if shape == "round":
        count = e["hole_count"]
        ro, ri = e["hole_d_mm"] / 2e3, 0.0
        length = e["hole_length_mm"]
        total = count if "shape" not in e else count * n        # a plain orifice plate counts all its holes, the other types those of one element
        mdot = c["mdot_kg_s"] / total
        if length is None:
            length = L_OVER_D * 2e3 * ro
            flags.append(f"the design gives no hole length: {L_OVER_D:g} diameters are assumed")
        if count > 1 and "shape" in e:
            flags.append(f"one of the {count} holes of this circuit in an element is run, alone, without impingement or crossflow")
    else:
        ro, ri = e["outer_d_mm"] / 2e3, e["inner_d_mm"] / 2e3
        mdot = c["mdot_kg_s"] / n
        length = e["length_mm"]
        if length is None:
            length = L_OVER_GAP * 1e3 * (ro - ri)
            flags.append(f"the design gives no annulus length: {L_OVER_GAP:g} gaps are assumed")
    area = math.pi * (ro * ro - ri * ri)
    dp = c["dp_bar"] * 1e5
    return dict(circuit=circuit, shape=shape, ro=ro, ri=ri, length=length / 1e3, mdot=mdot, rho=c["rho_kg_m3"], mu=st["mu"], fluid=name, T=c["T_K"], pc=o.pc,
                sizing=dict(cd_flow_area=mdot / (area * math.sqrt(2 * c["rho_kg_m3"] * dp)), cd=c["cd"], dp_pa=dp), flags=flags,
                design=outside.design_of(cfg))


def _old_form(text):
    """Every cutting plane also in the form OpenFOAM v1912 reads. Later releases read either."""
    return re.sub(r"type cuttingPlane; point (\([^)]*\)); normal (\([^)]*\));",
                  r"\g<0> planeType pointAndNormal; pointAndNormalDict { point \1; normal \2; }", text)


def _mesh(p, n):
    """Wedge of feed volume (x < 0), passage (0 to length) and chamber space. n cells across the hole radius or the annulus gap."""
    ro, ri, length = p["ro"], p["ri"], p["length"]
    gap = ro - ri
    dr = gap / n
    rf = max(6 * ro, math.sqrt(ri * ri + 25 * (ro * ro - ri * ri)))     # feed area 25 times the passage or more, so its velocity head is nothing
    lf, lc = rf - ri, max(20 * gap, 8 * ro)
    flat = lambda r: (lambda x: r)  # noqa: E731
    nf, gf = _stretch(dr, lf, 1.15)
    no, go = _stretch(dr, rf - ro, 1.15)
    nc, gc = _stretch(dr, lc, 1.08)
    nh, gh = _stretch(dr, length / 2, 1.1)
    m = _Mesh()
    bands = [(ri, ro, n, 1.0), (ro, rf, no, go)]
    for lo, up, nr, gr in bands:                                        # feed volume
        sides = dict(xlo="inlet")
        if up == rf:
            sides["upper"] = "walls"
        if lo == ri and ri:                                             # the axis of a round hole is no wall
            sides["lower"] = "walls"
        m.block([-lf, 0.0], flat(lo), flat(up), nf, nr, 1 / gf, gr, sides)
    for a, b, g in ((0.0, length / 2, gh), (length / 2, length, 1 / gh)):    # passage, fine at both ends
        m.block([a, b], flat(ri), flat(ro), nh, n, g, 1.0, dict(upper="walls", **({"lower": "walls"} if ri else {})))
    if ri:
        ni, gi = _stretch(dr, ri, 1.15)
        bands = [(0.0, ri, ni, 1 / gi)] + bands
    for lo, up, nr, gr in bands:                                        # chamber space
        sides = dict(xhi="outlet")
        if up == rf:
            sides["upper"] = "outlet"
        m.block([length, length + lc], flat(lo), flat(up), nc, nr, gc, gr, sides)
    # the faces the passage leaves closed: the plate round it and, on an annulus, the end of the post
    v = lambda x, r, s: m.index[(round(x, 10), round(r, 10), 0 if r == 0 else s)]  # noqa: E731
    for x, lo, up in [(0.0, ro, rf), (length, ro, rf)] + ([(length, 0.0, ri)] if ri else []):
        m.patches["walls"].append([v(x, lo, -1), v(x, up, -1), v(x, up, 1), v(x, lo, 1)])
    return m, dict(rf=rf, lf=lf, lc=lc, dx=dr)


def build(p, cells_across, iterations=ITERATIONS, name=None):
    """The case for a passage of passage(), with `cells_across` cells across the hole radius or the annulus gap."""
    m, ext = _mesh(p, cells_across)
    nu = p["mu"] / p["rho"]
    ro, ri, length = p["ro"], p["ri"], p["length"]
    speed = p["mdot"] / (p["rho"] * math.pi * (ro * ro - ri * ri))
    u_feed = p["mdot"] / (p["rho"] * math.pi * (ext["rf"] ** 2 - ri * ri))
    size = 2 * (ro - ri)
    k, om = _turbulence(speed, size)
    nut_like = k / om
    q = p["mdot"] / p["rho"] * math.sin(WEDGE) / (2 * math.pi)          # the flat-faced wedge of this angle
    calc = "type calculated; value uniform 0;"
    wedge = [("front", "type wedge;"), ("back", "type wedge;")]
    fixed = lambda v: f"type fixedValue; value uniform {v:.6g};"  # noqa: E731
    back = lambda v: f"type inletOutlet; inletValue uniform {v:.6g}; value uniform {v:.6g};"  # noqa: E731
    fld = lambda obj, cls, dims, init, inlet, outlet, wall: _field(obj, cls, dims, init, wedge + [("inlet", inlet), ("outlet", outlet), ("walls", wall)])  # noqa: E731

    def mean(n, kind, what, op="areaAverage", field="p"):
        where = f"regionType patch; name {what};" if kind == "patch" else \
            f"regionType sampledSurface; name {n}; sampledSurfaceDict {{ type cuttingPlane; point ({what:.9g} 0 0); normal (1 0 0); interpolate false; }}"
        return (f"  {n} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval 10; log false; writeFields false; "
                f"{where} operation {op}; fields ({field}); }}")

    functions = [mean("feed", "patch", "inlet"), mean("exit", "plane", length - 0.1 * ext["dx"]), mean("flow", "patch", "outlet", "sum", "phi"),
                 "  yPlus { type yPlus; libs (fieldFunctionObjects); writeControl writeTime; }", fields.surfaces([("passage", (0, 0, 0), (0, 0, 1))])]
    files = {
        "system/blockMeshDict": m.text(KINDS),
        "system/controlDict": of.foam_header("controlDict")
        + f"application simpleFoam;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\nendTime {iterations};\ndeltaT 1;\nwriteControl timeStep;\n"
          "writeInterval 500;\npurgeWrite 1;\nwriteFormat binary;\nwritePrecision 8;\ntimeFormat general;\nrunTimeModifiable true;\nfunctions\n{\n"
        + _old_form("\n".join(functions)) + "\n}\n",
        "system/fvSchemes": of.foam_header("fvSchemes") + """ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; grad(U) cellLimited Gauss linear 1; grad(k) cellLimited Gauss linear 1; grad(omega) cellLimited Gauss linear 1; }
divSchemes { default none; div(phi,U) bounded Gauss linearUpwind grad(U); div(phi,k) bounded Gauss linearUpwind grad(k);
  div(phi,omega) bounded Gauss linearUpwind grad(omega); div((nuEff*dev2(T(grad(U))))) Gauss linear; }
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
wallDist { method meshWave; }
""",
        "system/fvSolution": of.foam_header("fvSolution") + """solvers {
  p { solver GAMG; smoother GaussSeidel; tolerance 1e-9; relTol 0.05; }
  "(U|k|omega)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-10; relTol 0.1; }
}
SIMPLE { nNonOrthogonalCorrectors 0; consistent yes; residualControl { p 1e-6; U 1e-7; "(k|omega)" 1e-7; } }
relaxationFactors { equations { U 0.7; "(k|omega)" 0.6; } }
""",
        "constant/transportProperties": of.foam_header("transportProperties") + f"transportModel Newtonian;\nnu {nu:.9g};\n",
        "constant/turbulenceProperties": of.foam_header("turbulenceProperties") + "simulationType RAS;\nRAS { RASModel kOmegaSST; turbulence on; printCoeffs on; }\n",
        "0/U": fld("U", "volVectorField", "0 1 -1 0 0 0 0", "(0 0 0)",
                   f"type flowRateInletVelocity; volumetricFlowRate {q:.9g}; extrapolateProfile false; value uniform ({u_feed:.6g} 0 0);",
                   "type pressureInletOutletVelocity; value uniform (0 0 0);", "type noSlip;"),
        "0/p": fld("p", "volScalarField", "0 2 -2 0 0 0 0", "0", "type zeroGradient;", "type fixedValue; value uniform 0;", "type zeroGradient;"),
        "0/k": fld("k", "volScalarField", "0 2 -2 0 0 0 0", f"{k:.6g}", fixed(k), back(k), f"type kqRWallFunction; value uniform {k:.6g};"),
        "0/omega": fld("omega", "volScalarField", "0 0 -1 0 0 0 0", f"{om:.6g}", fixed(om), back(om), f"type omegaWallFunction; value uniform {om:.6g};"),
        "0/nut": fld("nut", "volScalarField", "0 2 -1 0 0 0 0", f"{nut_like:.6g}", calc, calc, "type nutUSpaldingWallFunction; value uniform 0;"),
    }
    stages = [of.Stage(["blockMesh"]), of.Stage(["checkMesh"]), of.Stage(["decomposePar"]), of.Stage(["simpleFoam"], parallel=True, solver=True)]
    meta = dict(kind="injector", passage=p, cells_across=cells_across, extent=ext, reynolds=speed * size / nu)
    return of.Case(name or f"injector_{p['circuit']}", files, stages, m.cells, float(iterations), meta=meta)


def from_config(config, cells_across, circuit="ox"):
    """The passage case of one circuit (ox or fuel) of an engine config (file path or EngineConfig)."""
    return build(passage(config, circuit), cells_across)


def predict(case):
    """The sizing values of the passage, known before a run."""
    p = case.meta["passage"]
    return dict(circuit=p["circuit"], shape=p["shape"], mdot=p["mdot"], flags=p["flags"], **p["sizing"])


def _history(folder, meta):
    """Rows of (iteration, dp [Pa], cd on the full circle, outflow over design flow - 1)."""
    p = meta["passage"]
    feed, ex, out = (of.history(folder, k) for k in ("feed", "exit", "flow"))
    q = p["mdot"] / p["rho"] * math.sin(WEDGE) / (2 * math.pi)
    rows = []
    for a, b, c in zip(feed, ex, out):
        dp = (a[1] - b[1]) * p["rho"]
        cd = p["mdot"] / (math.pi * p["ro"] ** 2 * math.sqrt(2 * p["rho"] * dp)) if dp > 0 else math.nan
        rows.append((a[0], dp, cd, c[1] / q - 1))
    if not rows:
        raise of.OpenFOAMError(f"no results yet in {folder}")
    return np.array(rows)


def read(folder):
    """cd and dp of the passage at the design flow beside the sizing, and whether the run settled."""
    job = of.status(folder)
    meta = job["meta"]
    p, s = meta["passage"], meta["passage"]["sizing"]
    h = _history(folder, meta)
    it, dp, cd, err = h[-1]
    last = h[-SWING_ROWS:, 1]
    swing = float(np.ptp(last) / abs(dp)) if dp else math.inf
    converged = bool(job.get("converged"))
    settled = job["state"] == "finished" and math.isfinite(cd) and abs(err) < 0.005 and (converged or len(h) >= SWING_ROWS and swing < SETTLED)
    why = None
    if not np.isfinite(h).all():
        why = "the solution has values that are not numbers or a pressure that does not fall along the passage"
    elif job["state"] != "finished":
        why = f"the run is {job['state']}, it has not finished"
    elif not settled:
        why = f"the run has not settled: the pressure drop still swings by {100 * swing:.2g} %"
    cd_area = cd * p["ro"] ** 2 / (p["ro"] ** 2 - p["ri"] ** 2)
    num = lambda v: float(v) if math.isfinite(v) else None  # noqa: E731
    checks = {k: dict(value=num(v), limit=None, ok=None, status="NOT CHECKED", why=why or "no limit is held: the case is UNVALIDATED")
              for k, v in (("cd_against_sizing", cd_area / s["cd_flow_area"] - 1), ("pressure_drop_against_sizing", dp / s["dp_pa"] - 1))}
    return dict(name=job["name"], circuit=p["circuit"], shape=p["shape"], cells=job["cells"], cells_across=meta["cells_across"], iterations=round(it), state=job["state"],
                solver_converged=converged, settled=settled, swing=swing, reynolds=meta["reynolds"], mdot=p["mdot"], flow_error=float(err), dp_pa=num(dp), cd=num(cd),
                cd_flow_area=num(cd_area), sizing_cd_flow_area=s["cd_flow_area"], sizing_cd_input=s["cd"], sizing_dp_pa=s["dp_pa"], flags=p["flags"],
                solver_seconds=job["solver_seconds"], nprocs=job["nprocs"], core_seconds_per_cell_iteration=of.measured_rate(job), peak_rss_gb=job.get("peak_rss_gb"),
                not_checked=why, checks=checks)


def monitor(folder, points=400):
    """Pressure drop and discharge coefficient against the iteration."""
    h = _history(folder, of.status(folder)["meta"])
    keep = h[of.thin(list(range(len(h))), points)]
    col = lambda i: [float(v) if math.isfinite(v) else None for v in keep[:, i]]  # noqa: E731
    return dict(iteration=[float(v) for v in keep[:, 0]], series=[
        dict(name="pressure drop", quantity="feed less passage exit", unit="bar", values=[None if v is None else v / 1e5 for v in col(1)]),
        dict(name="cd", quantity="full circle of the outer radius", unit="-", values=col(2))])


def planes(folder):
    """(planes, density) of the field pictures."""
    p = of.status(folder)["meta"]["passage"]
    ro, ri, length = p["ro"] * 1e3, p["ri"] * 1e3, p["length"] * 1e3

    w = 4 * min(ro, 2 * (ro - ri))

    def inside(x, y):       # the passage and its surroundings. The far cells are long and thin and would draw with gaps
        near = (x > -w) & (x < length + 3 * w) & (y >= 0) & (y > ri - w) & (y < ro + w)
        return near & np.where(x < 0, y > ri, np.where(x < length, (y > ri) & (y < ro), True))

    return [fields.Plane("passage", f"Injector {p['circuit']} passage, plane through the axis", (0, 1), ("x, mm", "r, mm"), inside)], p["rho"]


def outside_result(folder, coarse=None):
    """(document, tables) of a run for bsep_sim.validation.outside.parse, with a run on a coarser mesh for the mesh change. No limits
    are given, so every check reads NOT CHECKED."""
    job = of.status(folder)
    meta, r = job["meta"], read(folder)
    p = meta["passage"]
    side = CIRCUITS[p["circuit"]]
    tables, specs = {}, {}
    for tag, f in (("run", folder), ("coarse", coarse)):
        if f is None:
            continue
        other = of.status(f)["meta"]["passage"]
        if (other["circuit"], other["design"]["key"]) != (p["circuit"], p["design"]["key"]):
            raise of.OpenFOAMError("the coarse run is of another design or circuit")
        rows = _history(f, of.status(f)["meta"])
        tables[f"{tag}.csv"] = "iteration,dp,cd\n" + "".join(f"{a:g},{b:.9g},{c:.9g}\n" for a, b, c, _ in rows)
    for q, unit in (("cd", "-"), ("dp", "Pa")):
        spec = dict(file="run.csv", column=q, reduce="last", unit=unit)
        if coarse is not None:
            spec["coarse"] = dict(file="coarse.csv", column=q, reduce="last")
        specs[f"{q}_{side}"] = spec
    doc = dict(kind="injector", name=f"injector_{p['circuit']}_{meta['cells_across']}", source=dict(program="OpenFOAM simpleFoam, k-omega SST, wedge"),
               design=p["design"], settled=r["settled"], values=specs,
               note=f"{p['circuit']} {p['shape']} passage, single-phase, UNVALIDATED"[:500])
    return doc, tables
