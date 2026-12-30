# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Hot-gas side of an engine for OpenFOAM: 2-D axisymmetric wedge along the contour (throat at x = 0), rhoPimpleFoam with local time
stepping, k-omega SST resolved to the wall, SI units. Not validated: on run 262 of JPL TR 32-415 it reads 0.6 to 0.8 of the measured heat
flux at and after the throat, and 1.0 to 1.4 of it before (tools/gas_side_jpl_cfd.py).

Gas as the gas side of the 1-D march takes it: CEA chamber transport with frozen composition, constant cp and Pr, mu = mu0 (T/T0)^0.6
(Bartz 1957), T0 = Tc eta_c*^2. OpenFOAM offers polynomial transport only beside the Peng-Robinson equation of state, so that one is used
with critical constants that make it the perfect gas. Inlet at the injector face with uniform total pressure and temperature, supersonic
outlet at the nozzle exit, wall held at the temperature of the surface the gas touches in the 1-D cooling march (metal plus any deposit
or coating). Numerics as in data/verification/gas_side_study. No gas radiation, no roughness, no combustion.

The energy equation of rhoPimpleFoam has no viscous work. Its divergence, div(muEff grad K) with K = |U|^2 / 2 (the boundary layer form of
div(tau.U)), is built each step by function objects and put in the solver's dpdt field, which the solver is told not to write itself
(`dpdt no`). K is copied with zero gradient at the walls so that no work crosses them. It works in v1912 without compiling anything. read()
compares the enthalpy the gas loses between inlet and outlet with the heat into the wall, and calls the heat flux NOT USABLE if they differ.
"""

from __future__ import annotations

import datetime
import math
from pathlib import Path

import numpy as np

from . import fields
from . import openfoam as of
from .plume_case import WEDGE, _field, _Mesh, _spread, mdot_1d

PRT = 0.85
MU_EXPONENT = 0.6           # mu ~ T^0.6, Bartz 1957 Eq 9
INTENSITY = 0.02            # inlet turbulence, a choice, its effect is not tested
ITERATIONS = 6000           # the demo engine is settled by about 4000
SAMPLES = 60                # of the wall heat flux over a run
CORE = 0.7                  # share of the radius with uniform cells, the rest grows toward the wall
FIRST_CELL = 6e-7 / 0.0126  # first cell over the local radius, 0.6 um at a 12.6 mm throat. y+ of a run is reported, not assumed
BALANCE = 0.05              # largest difference between enthalpy lost and wall heat, over the wall heat
SETTLED = 0.01              # largest change from the third to the fourth quarter of a run
KINDS = dict(front="wedge", back="wedge", inlet="patch", wall="wall", outlet="patch")


def _axial(x_from, x_to, d_from, d_to):
    """(cells, last over first) for cells that go geometrically from size d_from to d_to."""
    length = x_to - x_from
    mean = (d_to - d_from) / math.log(d_to / d_from) if abs(d_to - d_from) > 1e-12 else d_from
    return max(4, round(length / mean)), d_to / d_from


def _wall_grading(height, first, n):
    """Last over first cell of n cells that shrink toward the wall, the last of size `first`, filling `height`."""
    if first * n >= height:
        return 1.0
    lo, hi = 1.0, 10.0
    for _ in range(100):
        q = 0.5 * (lo + hi)
        lo, hi = (q, hi) if first * (q ** n - 1) / (q - 1) < height else (lo, q)
    return q ** -(n - 1)


def _mu_fit(mu0, T0):
    """Degree 7 polynomial of mu0 (T/T0)^0.6 between 200 K and 1.1 T0, lowest power first."""
    T = np.linspace(200.0, 1.1 * T0, 400)
    mu = mu0 * (T / T0) ** MU_EXPONENT
    return np.polynomial.Polynomial.fit(T, mu, 7, w=1 / mu).convert().coef


def _work():
    """Function objects that leave div(muEff grad K) in dpdt, which the energy equation of the next step adds. Their order matters."""
    fo = "libs (fieldFunctionObjects); executeControl timeStep; writeControl none; log false;"
    return (f"  kWall {{ type zeroGradient; {fo} fields (K); result kWall; }}\n"
            f"  gradK {{ type grad; {fo} field kWall; result gradKWall; }}\n"
            f"  muEff {{ type turbulenceFields; {fo} fields (muEff); }}\n"
            f"  workFlux {{ type flux; {fo} field gradKWall; rho turbulenceProperties:muEff; result workFlux; }}\n"
            f"  work {{ type div; {fo} field workFlux; result dpdt; }}\n")


def _pictures():
    """fields.surfaces, with the plane also spelled out the way v1912 needs it."""
    plane = "planeType pointAndNormal; pointAndNormalDict { point (0 0 0); normal (0 0 1); }"
    return fields.surfaces([("gas", (0, 0, 0), (0, 0, 1))]).replace("interpolate false;", "interpolate false; " + plane)


def build(contour, p0, T0, gamma, R, mu0, pr, wall_T, cells_across, iterations=ITERATIONS, name="gas_side", meta=None):
    """contour: radius(x), x_injector, x_exit, throat at x = 0. wall_T: (x, T) of the wall, held at its end values outside."""
    if not 8 <= cells_across <= 200:
        raise ValueError("cells across must be 8 to 200")
    if min(p0, T0, gamma - 1, R, mu0, pr) <= 0:
        raise ValueError("the gas needs positive pressure, temperature, gas constant, viscosity and Prandtl number, and gamma above 1")
    tx, tw = (np.asarray(v, float) for v in wall_T)
    if not len(tx) or not np.isfinite(tw).all() or (np.diff(tx) <= 0).any() or tw.min() <= 0 or tw.max() >= T0:
        raise ValueError("the wall temperature needs rising x and values above 0 and below the total temperature of the gas")
    x0, xe = float(contour.x_injector), float(contour.x_exit)
    if not x0 < 0 < xe:
        raise ValueError("the contour needs its throat at x = 0, between injector and exit")
    wall = lambda x: float(contour.radius(x))  # noqa: E731
    rt = wall(0.0)
    n_core = max(4, round(0.45 * cells_across))
    n_wall = cells_across - n_core
    d_t = 2 * rt / cells_across                                 # axial cell at the throat
    gr = _wall_grading((1 - CORE) * rt, FIRST_CELL * rt, n_wall)
    a = max(0.5 * x0, -4 * rt)
    parts = [(x0, a, 5 * d_t, 5 * d_t), (a, 0.0, 5 * d_t, d_t), (0.0, xe, d_t, 3 * d_t)]
    m = _Mesh()
    faces_x, faces_A = [], []
    for i, (xa, xb, da, db) in enumerate(parts):
        nx, gx = _axial(xa, xb, da, db)
        xs = [float(v) for v in np.linspace(xa, xb, 200)]
        ends = {**({"xlo": "inlet"} if i == 0 else {}), **({"xhi": "outlet"} if i == len(parts) - 1 else {})}
        m.block(xs, lambda x: 0.0, lambda x: CORE * wall(x), nx, n_core, gx, 1.0, ends)
        m.block(xs, lambda x: CORE * wall(x), wall, nx, n_wall, gx, gr, dict(ends, upper="wall"))
        # blockMesh spaces the points of a curved edge by arc length, so the wall faces are placed the same way
        s = np.r_[0.0, np.cumsum(np.hypot(np.diff(xs), np.diff([wall(v) for v in xs])))]
        node = np.interp(_spread(nx, gx) * s[-1], s, xs)
        faces_x.extend(0.5 * (node[1:] + node[:-1]))
        rn = np.array([wall(v) for v in node])
        faces_A.extend(math.pi * (rn[1:] + rn[:-1]) * np.hypot(np.diff(node), np.diff(rn)))
    faces_x = np.array(faces_x)
    faces_T = np.interp(faces_x, tx, tw)

    # start: 1-D isentropic flow by the local area ratio, velocity along the wall slope
    from .euler2d import _mach_from_area
    x, r = (np.concatenate(v) for v in zip(*m.centres))
    cache = {v: (float(_mach_from_area(max((wall(v) / rt) ** 2, 1.0), gamma, v < 0)), wall(v), (wall(min(v + 1e-5, xe)) - wall(max(v - 1e-5, x0))) / (min(v + 1e-5, xe) - max(v - 1e-5, x0)))
             for v in np.unique(x)}
    mach, rw, slope = (np.array(v) for v in zip(*(cache[v] for v in x)))
    f = 1 + (gamma - 1) / 2 * mach ** 2
    T, p = T0 / f, p0 * f ** (-gamma / (gamma - 1))
    s = slope * r / rw
    u = mach * np.sqrt(gamma * R * T) / np.sqrt(1 + s * s)
    length = 0.07 * 2 * wall(x0)
    k_in = 1.5 * (INTENSITY * float(u[x.argmin()])) ** 2
    om_in = math.sqrt(k_in) / (0.09 ** 0.25 * length)

    cp = gamma * R / (gamma - 1)
    mu = _mu_fit(mu0, T0)
    coeffs = lambda c: "(" + " ".join(f"{v:.10g}" for v in np.r_[c, np.zeros(8 - len(c))]) + ")"  # noqa: E731
    every = max(1, iterations // SAMPLES)
    wedge = [("front", "type wedge;"), ("back", "type wedge;")]
    out = lambda v: f"type inletOutlet; inletValue uniform {v}; value uniform {v};"  # noqa: E731
    zero = "type zeroGradient;"
    listed = lambda v: f"nonuniform List<scalar> {len(v)} ({' '.join(f'{q:.7g}' for q in v)})"  # noqa: E731
    bc = lambda inlet, wl, outlet: wedge + [("inlet", inlet), ("wall", wl), ("outlet", outlet)]  # noqa: E731
    scal = lambda v: [f"{q:.7g}" for q in v]  # noqa: E731
    fluxes = "".join(f"  {n} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval {every}; log false; writeFields false; "
                     f"regionType patch; name {n}; operation sum; fields (phi); }}\n" for n in ("inlet", "outlet"))
    fluxes += "".join(f"  h_{n} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval {every}; log false; writeFields false; "
                      f"regionType patch; name {n}; operation weightedSum; weightField phi; fields (h K); }}\n" for n in ("inlet", "outlet"))
    files = {
        "system/blockMeshDict": m.text(KINDS),
        "system/controlDict": of.foam_header("controlDict")
        + f"application rhoPimpleFoam;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\nendTime {iterations};\ndeltaT 1;\n"
          f"writeControl timeStep;\nwriteInterval {max(1, iterations // 6)};\npurgeWrite 2;\nwriteFormat binary;\nwritePrecision 9;\ntimeFormat general;\n"
          "timePrecision 9;\nrunTimeModifiable true;\nfunctions\n{\n" + _work() + fluxes
        + f"  heat {{ type wallHeatFlux; libs (fieldFunctionObjects); patches (wall); writeControl writeTime; log false; }}\n"
          f"  yPlus {{ type yPlus; libs (fieldFunctionObjects); writeControl writeTime; log false; }}\n"
          f"  wallRaw {{ type surfaces; libs (sampling); writeControl timeStep; writeInterval {every}; surfaceFormat raw; interpolationScheme cell;\n"
          "    fields (wallHeatFlux yPlus p T); surfaces { wall { type patch; patches (wall); interpolate false; } } }\n"
        + _pictures() + "\n}\n",
        "system/fvSchemes": of.foam_header("fvSchemes") + """ddtSchemes { default localEuler; }
gradSchemes { default Gauss linear; limited cellLimited Gauss linear 1; }
divSchemes
{
  default none;
  div(phi,U) Gauss linearUpwind limited;
  div(phi,h) Gauss linearUpwind limited;
  div(phi,K) Gauss linear;
  div(phid,p) Gauss limitedLinear 1;
  div(phi,k) Gauss upwind;
  div(phi,omega) Gauss upwind;
  div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
wallDist { method meshWave; }
""",
        "system/fvSolution": of.foam_header("fvSolution") + """solvers
{
  "rho.*" { solver diagonal; }
  "p.*" { solver PBiCGStab; preconditioner { preconditioner GAMG; smoother DILUGaussSeidel; agglomerator faceAreaPair;
          nCellsInCoarsestLevel 20; mergeLevels 1; cacheAgglomeration true; nPreSweeps 0; nPostSweeps 2; tolerance 1e-5; relTol 0; } tolerance 1e-9; relTol 0.01; }
  "(U|h|k|omega).*" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-10; relTol 0.1; }
}
PIMPLE
{
  momentumPredictor yes; transonic yes; nOuterCorrectors 1; nCorrectors 4; nNonOrthogonalCorrectors 0;
  maxCo 0.2; rDeltaTSmoothingCoeff 0.1; rDeltaTDampingCoeff 0.05; maxDeltaT 1e-3;
""" + f"  pMin {0.002 * p0:.6g}; pMax {1.3 * p0:.6g};\n}}\n" + 'relaxationFactors { equations { "(p|rho).*" 1; "(U|h|k|omega).*" 0.7; } }\n',
        "constant/thermophysicalProperties": of.foam_header("thermophysicalProperties") + f"""dpdt no;
thermoType {{ type hePsiThermo; mixture pureMixture; transport polynomial;
  thermo hPolynomial; equationOfState PengRobinsonGas; specie specie; energy sensibleEnthalpy; }}
mixture
{{
  specie {{ molWeight {8314.46261815324 / R:.10g}; }}
  equationOfState {{ Tc 0.001; Vc 1; Zc 1; Pc 1e12; omega 0; }}
  thermodynamics {{ Hf 0; Sf 0; CpCoeffs<8> {coeffs([cp])}; }}
  transport {{ muCoeffs<8> {coeffs(mu)}; kappaCoeffs<8> {coeffs(mu * cp / pr)}; }}
}}
""",
        "constant/turbulenceProperties": of.foam_header("turbulenceProperties")
        + f"simulationType RAS;\nRAS {{ RASModel kOmegaSST; turbulence on; printCoeffs on; kOmegaSSTCoeffs {{ Prt {PRT}; }} }}\n",
        "0/p": _field("p", "volScalarField", "1 -1 -2 0 0 0 0", scal(p), bc(
            f"type totalPressure; p0 uniform {p0:.9g}; gamma {gamma:.9g}; psi thermo:psi; value uniform {p0:.9g};", zero, zero)),
        "0/T": _field("T", "volScalarField", "0 0 0 1 0 0 0", scal(T), bc(
            f"type totalTemperature; T0 uniform {T0:.9g}; gamma {gamma:.9g}; psi thermo:psi; value uniform {T0:.9g};",
            f"type fixedValue; value {listed(faces_T)};", out(f"{0.6 * T0:.6g}"))),
        "0/U": _field("U", "volVectorField", "0 1 -1 0 0 0 0", [f"({a_:.7g} {b:.7g} 0)" for a_, b in zip(u, u * s)], bc(
            "type pressureInletOutletVelocity; value uniform (0 0 0);", "type noSlip;", "type inletOutlet; inletValue uniform (0 0 0); value uniform (0 0 0);")),
        "0/k": _field("k", "volScalarField", "0 2 -2 0 0 0 0", f"{k_in:.6g}", bc(
            f"type turbulentIntensityKineticEnergyInlet; intensity {INTENSITY}; value uniform {k_in:.6g};", "type fixedValue; value uniform 1e-10;", out(f"{k_in:.6g}"))),
        "0/omega": _field("omega", "volScalarField", "0 0 -1 0 0 0 0", f"{om_in:.6g}", bc(
            f"type turbulentMixingLengthFrequencyInlet; mixingLength {length:.6g}; value uniform {om_in:.6g};",
            f"type omegaWallFunction; value uniform {om_in:.6g};", out(f"{om_in:.6g}"))),
        "0/nut": _field("nut", "volScalarField", "0 2 -1 0 0 0 0", "0", bc(
            "type calculated; value uniform 0;", "type nutLowReWallFunction; value uniform 0;", "type calculated; value uniform 0;")),
        "0/alphat": _field("alphat", "volScalarField", "1 -1 -1 0 0 0 0", "0", bc(
            "type calculated; value uniform 0;", f"type compressible::alphatWallFunction; Prt {PRT}; value uniform 0;", "type calculated; value uniform 0;")),
    }
    stages = [of.Stage(["blockMesh"]), of.Stage(["checkMesh"]), of.Stage(["decomposePar"]), of.Stage(["rhoPimpleFoam"], parallel=True, solver=True)]
    xw = np.linspace(x0, xe, 300)
    meta = dict(kind="gas_side", x_from=x0 + wall(x0), gas=dict(p0=p0, T0=T0, gamma=gamma, R=R, mu0=mu0, pr=pr), cells_across=cells_across, r_throat=rt, x_exit=xe,
                wall_x=[float(v) for v in faces_x], wall_area=[float(v) for v in faces_A], wall_T=[float(v) for v in faces_T], contour_x=[float(v) for v in xw],
                contour_r=[wall(v) for v in xw], **(meta or {}))
    return of.Case(name, files, stages, m.cells, float(iterations), 1.0, passes=4.0, meta=meta)


def from_config(config, cells_across=48, iterations=ITERATIONS):
    """The gas side of an engine config (file path or EngineConfig) with a cooling circuit. Wall temperature and the answers the run is
    compared with come from the 1-D cooling march."""
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import _gas_surface_profile, analyze
    from bsep_sim.thermochem import cea
    from bsep_sim.validation import outside
    cfg = io.load(config) if isinstance(config, (str, Path)) else config
    if not cfg.cooling:
        raise of.OpenFOAMError("the design has no cooling circuit, so there is no wall temperature for this case")
    res = analyze(cfg.model_copy(update=dict(structures=None, transient=None, losses=None)))
    o = cfg.operating
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    R = 8314.462618 / res.perf.mw_chamber
    pred = outside.predict("gas_side", ["q", "q_max", "q_throat"], cfg, res)
    march = {q: pred[q][0]["low"] for q in ("q_max", "q_throat") if not isinstance(pred[q], str) and "low" in pred[q][0]}
    march["q_rad_throat"] = res.summary.get("q_rad_throat")
    return build(res.contour, float(o.pc), float(res.perf.tc * o.eta_cstar ** 2), float(tr.cp / (tr.cp - R)), float(R), float(tr.mu), float(tr.pr),
                 _gas_surface_profile(res, res.circuits), cells_across, iterations, meta=dict(march=march, design=outside.design_of(cfg)))


def predict(case):
    """The 1-D answers known before a run: choked mass flow of this gas, and the heat flux of the cooling march."""
    m = case.meta
    return dict(mdot_1d=mdot_1d(m), **{k: v for k, v in m.get("march", {}).items() if v is not None})


# ---------------------------------------------------------------- read back

def _walls(folder):
    """[(iteration, x, q into the wall, y+, p, T)] of every complete wall sample, faces sorted by x."""
    base = Path(folder) / "postProcessing/wallRaw"
    out = []
    for d in sorted((d for d in base.iterdir() if d.is_dir()), key=lambda d: float(d.name)) if base.is_dir() else []:
        got = [fields._raw(d / f"{k}_wall.raw", 4) for k in ("wallHeatFlux", "yPlus", "p", "T")]
        if any(a is None for a in got) or len({len(a) for a in got}) > 1:
            continue
        o = np.argsort(got[0][:, 0], kind="stable")
        out.append((float(d.name), got[0][o, 0], -got[0][o, 3], got[1][o, 3], got[2][o, 3], got[3][o, 3]))
    if not out:
        raise of.OpenFOAMError(f"no results yet in {folder}: the wall heat flux has not been written")
    return out


def _flow(folder, patch, times):
    """Mass flow of the full circle through a patch at the given iterations, kg/s, positive downstream."""
    a = np.array(of.history(folder, patch))
    return np.abs(np.interp(times, a[:, 0], a[:, 1])) * 2 * math.pi / math.sin(WEDGE)


def _balance(folder, times, q, area):
    """(wall heat in W, |enthalpy lost by the gas / wall heat - 1|) at the last sample, or (heat, None) without the enthalpy fluxes."""
    heat = float(q[-1] @ np.asarray(area))
    try:
        lost = 0.0
        for n in ("inlet", "outlet"):
            a = np.array(of.history(folder, "h_" + n))
            lost -= float(np.interp(times[-1], a[:, 0], a[:, 1] + a[:, 2]))
    except of.OpenFOAMError:
        return heat, None
    lost *= 2 * math.pi / math.sin(WEDGE)
    return heat, abs(lost / heat - 1) if heat else math.inf


def read(folder):
    """Heat flux along the wall (mean of the last half of the samples), mass flow, y+. `not_checked` says why nothing is judged."""
    job = of.status(folder)
    meta = job["meta"]
    w = _walls(folder)
    w = [a for a in w if len(a[1]) == len(w[-1][1])]
    late = w[len(w) // 2:]
    t, x = [a[0] for a in late], late[0][1]
    q = np.array([a[2] for a in late])
    mdot_in, mdot_out = _flow(folder, "inlet", t), _flow(folder, "outlet", t)
    at = lambda v: float(np.interp(0.0, x, v))  # noqa: E731
    thr = np.array([at(v) for v in q])
    mean = q.mean(0)
    after = x >= meta["x_from"]              # the inlet faces hold the start of the boundary layer, not a heat flux of this engine
    n = len(late) // 2
    drift = {k: float(abs(v[n:].mean() / v[:n].mean() - 1)) if n and v[:n].mean() else math.nan
             for k, v in (("mdot", mdot_out), ("q_throat", thr), ("wall_heat", q.mean(1)))}
    change = np.abs(q[-1] - q[0]) / np.maximum(np.abs(mean), 0.01 * np.abs(mean).max())
    yplus = float(late[-1][3].max())
    balance = float(abs(mdot_out[-1] / mdot_in[-1] - 1))
    finite = bool(np.isfinite(q).all() and np.isfinite(mdot_out).all())
    why = []
    if not finite:
        why.append("the solution has values that are not numbers")
    if job["state"] != "finished":
        why.append(f"the run is {job['state']}, it has not finished")
    if len(late) < 10:
        why.append(f"only {len(late)} wall samples in the second half of the run, 10 are needed")
    settled = finite and len(late) >= 10 and all(v < SETTLED for v in drift.values()) and balance < 0.005 and float(np.percentile(change, 99)) < 0.02
    if not settled:
        why.append("the run is not settled")
    heat, open_by = _balance(folder, t, q, meta["wall_area"]) if len(meta.get("wall_area", ())) == len(x) else (None, None)
    usable = open_by is not None and open_by < BALANCE
    if not usable:
        why.append("the energy balance was not written, so the heat flux is NOT USABLE" if open_by is None else
                   f"the gas loses a different amount of heat than the wall takes, by {100 * open_by:.0f} %, so the heat flux is NOT USABLE")
    if not yplus < 1:
        why.append(f"y+ is {yplus:.2f}, the wall is resolved only below 1")
    top = float(x[after][mean[after].argmax()])
    if top - meta["x_from"] < 0.1 * (meta["x_from"] - float(meta["contour_x"][0])):
        why.append("q_max stands at the start of the compared wall, so it comes from the young boundary layer behind the inlet")
    why.append("one mesh only")
    res = dict(name=job["name"], state=job["state"], cells=job["cells"], cells_across=meta["cells_across"], iterations=round(job["time"]),
               solver_seconds=job["solver_seconds"], nprocs=job["nprocs"], mdot=float(mdot_out.mean()), mdot_inlet=float(mdot_in.mean()),
               mdot_1d=mdot_1d(meta), mdot_balance=balance, q_throat=float(thr.mean()), q_max=float(mean[after].max()), x_q_max=top, x_from=meta["x_from"],
               q_inlet_max=float(mean.max()),
               yplus_max=yplus, drift=drift, wall_heat=heat, energy_open=open_by, usable=bool(usable), face_change_99=float(np.percentile(change, 99)), settled=bool(settled),
               x=[float(v) for v in x], q=[float(v) for v in mean], T_wall=[float(v) for v in late[-1][5]],
               p_over_p0=[float(v) for v in late[-1][4] / meta["gas"]["p0"]], march=meta.get("march", {}))
    res["not_checked"] = ". ".join(why) + ". Do not design with this heat flux. No gas radiation and no roughness. UNVALIDATED: on one JPL nozzle run it reads 0.6 to 0.8 of the measured heat flux at and after the throat"
    res["checks"] = {
        "settled": dict(value=max(drift.values()) if finite else None, limit=SETTLED, ok=bool(settled), status="pass" if settled else "fail"),
        "energy": dict(value=open_by, limit=BALANCE, ok=bool(usable), status="pass" if usable else "fail"),
        "yplus": dict(value=yplus, limit=1.0, ok=yplus < 1, status="pass" if yplus < 1 else "fail"),
        "mesh_change": dict(value=None, limit=None, ok=None, status="NOT CHECKED", why="one run is one mesh. Run again with more cells across and compare")}
    return res


def monitor(folder, points=400):
    """Heat flux at the throat and mass flow against the iteration."""
    w = of.thin(_walls(folder), points)
    t = [a[0] for a in w]
    return dict(iteration=t, series=[
        dict(name="throat heat flux", quantity="heat flux into the wall at the throat", unit="MW/m2", values=[float(np.interp(0.0, a[1], a[2])) / 1e6 for a in w]),
        dict(name="mass flow", quantity="mass flow at the exit, full circle", unit="kg/s", values=[float(v) for v in _flow(folder, "outlet", t)])])


def planes(folder):
    """(planes, density) of the field pictures. Pressures of this solver are in Pa already."""
    m = of.status(folder)["meta"]
    inside = lambda x, y: (y >= 0) & (y <= np.interp(x, np.array(m["contour_x"]) * 1e3, np.array(m["contour_r"]) * 1e3))  # noqa: E731
    return [fields.Plane("gas", "Hot gas, plane through the axis", (0, 1), ("x, mm", "r, mm"), inside)], 1.0


def outside_result(folder):
    """(document, {file name: text}) for bsep_sim.validation.outside. No limits are set, so every comparison reads NOT CHECKED."""
    r, job = read(folder), of.status(folder)
    design = job["meta"].get("design")
    if design is None:
        raise of.OpenFOAMError("the case was not built from an engine config, so its result cannot be tied to a design")
    used = [(x, q) for x, q in zip(r["x"], r["q"]) if x >= r["x_from"]]
    table = "x,q\n" + "".join(f"{x:.9g},{q:.9g}\n" for x, q in used)
    name = "gas_side_" + str(r["cells_across"])
    values = dict(q=dict(file="gas_side_q.csv", x_column="x", x_unit="m", column="q", unit="W/m2", x_from=used[0][0], x_to=used[-1][0]),
                  q_max=dict(value=r["q_max"], unit="W/m2"), q_throat=dict(value=r["q_throat"], unit="W/m2"))
    if not r["usable"]:
        raise of.OpenFOAMError("the energy balance of this run is open, so its heat flux is NOT USABLE")
    doc = dict(kind="gas_side", name=name, design=design, settled=r["settled"], values=values,
               source=dict(program="OpenFOAM rhoPimpleFoam, k-omega SST", date=datetime.date.fromtimestamp(job["updated"]).isoformat()),
               note=f"Highest heat flux at x = {1e3 * r['x_q_max']:.1f} mm, {r['cells']} cells, y+ {r['yplus_max']:.2f}. No gas radiation, no roughness, "
                    "one mesh. q_max is taken from one chamber radius behind the injector face. UNVALIDATED")
    return doc, {"gas_side_q.csv": table}
