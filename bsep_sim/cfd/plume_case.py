# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compressible axisymmetric free jets and nozzle plumes for OpenFOAM (rhoCentralFoam, time-resolved), SI units.

  jet     uniform parallel flow of given Mach number and static pressure from a round exit into still gas, for comparison with the
          measured shock positions of NASA TR R-6 (docs/sources/nozzle/19980228067.md)
  nozzle  a thrust-chamber contour with its plume, same perfect gas everywhere, as in the fast solver bsep_sim.cfd.euler2d

One wedge of 5 degrees, one cell thick. Uniform cells over the first shock cells, stretched beyond. Turbulence: k-omega SST in the
free shear layer. Solid walls are frictionless, so nozzle results have no boundary layer. Run record: docs/verification/plume-cfd.md.
"""

from __future__ import annotations

import csv
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from . import fields
from . import openfoam as of

WEDGE = math.radians(5.0)
T_AMB = 300.0
DATA = Path(__file__).resolve().parents[2] / "data/extracted/nozzle/19980228067_Fig8_shock_position_figure_digitised.csv"
COURANT = 0.2
JUDGED, NEAR_2D = 88, 0.01  # cells across the exit from which a nozzle is judged against the 2-D solver, and the limit: the medium mesh of docs/verification/plume-cfd.md
SAMPLES = 400               # axis profiles written over a run
PLANES = 200                # samples of the exit plane and the wall in a run, half of them used
MU = 1.8e-5                 # Pa s, air near 300 K. Only the eddy viscosity matters in the shear layer


@dataclass
class Jet:
    mach: float             # at the exit
    ratio: float            # exit static pressure over ambient
    d: float = 0.01         # exit diameter, m
    T0: float = 300.0
    gamma: float = 1.4
    R: float = 287.05
    p_amb: float = 101325.0
    length: float = 10.0    # domain behind the exit and to the side, exit diameters
    width: float = 5.0
    fine_length: float = 5.0    # region of uniform cells
    fine_width: float = 1.75

    def __post_init__(self):
        if min(self.mach - 0.999, self.ratio, self.d, self.T0, self.gamma - 1, self.R, self.p_amb) <= 0:
            raise ValueError("a jet needs Mach number 1 or more, and positive pressure ratio, size and gas data")

    def exit(self):
        """Static pressure, temperature and speed at the exit."""
        T = self.T0 / (1 + (self.gamma - 1) / 2 * self.mach ** 2)
        return self.ratio * self.p_amb, T, self.mach * math.sqrt(self.gamma * self.R * T)


def measured_shock(mach, ratio, angle=0.0):
    """Measured distance from the exit to the normal shock over the exit diameter, between the two nearest points of TR R-6 Fig 8."""
    with open(DATA, encoding="utf-8") as fh:
        pts = sorted((float(r["pj_over_pinf"]), float(r["l_over_dj"])) for r in csv.DictReader(fh) if abs(float(r["jet_mach"]) - mach) < 1e-6
                     and float(r["nozzle_angle_deg"]) == angle)
    if not pts or not pts[0][0] <= ratio <= pts[-1][0]:
        return None
    return float(np.interp(ratio, *zip(*pts)))


def wavelength_fit(mach, ratio):
    """Length of the first shock cell over the exit diameter, TR R-6 Eqs 1 and 2 (nozzle angle 0)."""
    b = math.sqrt(mach ** 2 - 1)
    if ratio <= 2:
        return 1.55 * math.sqrt(mach ** 2 * ratio - 1) - 0.55 * b
    return 1.52 * ratio ** 0.437 + 1.55 * (math.sqrt(2 * mach ** 2 - 1) - 1) - 0.55 * b + 0.5 * (math.sqrt((ratio - 2) * b) / 1.55 - 1)


def top_speed(gamma, R, T0, mach_max):
    """Largest flow speed plus speed of sound of an isentropic flow up to mach_max, for the time step."""
    m = np.linspace(0, mach_max, 400)
    return float(((m + 1) / np.sqrt(1 + (gamma - 1) / 2 * m * m)).max() * math.sqrt(gamma * R * T0))


# ---------------------------------------------------------------- mesh

class _Mesh:
    """Blocks of a wedge about the x axis. Each block is given by radius functions of x at its lower and upper side."""

    def __init__(self):
        self.verts, self.index, self.blocks, self.edges, self.patches, self.cells, self.centres = [], {}, [], set(), {}, 0, []

    def v(self, x, r, side):
        a = WEDGE / 2 * (0 if r == 0 else side)
        key = (round(x, 10), round(r, 10), 0 if r == 0 else side)
        if key not in self.index:
            self.index[key] = len(self.verts)
            self.verts.append((x, r * math.cos(a), r * math.sin(a)))
        return self.index[key]

    def block(self, xs, lower, upper, nx, nr, gx=1.0, gr=1.0, sides=None):
        """xs: x of the shaped edges, ends included. gx, gr: last cell over first cell. sides: {xlo, xhi, lower, upper: patch}."""
        (xa, xb), (la, lb), (ua, ub) = (xs[0], xs[-1]), (lower(xs[0]), lower(xs[-1])), (upper(xs[0]), upper(xs[-1]))
        f = [self.v(x, r, -1) for x, r in ((xa, la), (xb, lb), (xb, ub), (xa, ua))]
        b = [self.v(x, r, 1) for x, r in ((xa, la), (xb, lb), (xb, ub), (xa, ua))]
        self.blocks.append(f"  hex ({' '.join(map(str, f + b))}) ({nx} {nr} 1) simpleGrading ({gx:.9g} {gr:.9g} 1)")
        self.cells += nx * nr
        for fn in (lower, upper):
            mid = [(x, fn(x)) for x in xs[1:-1]]
            if mid and max(abs(r - (fn(xa) + (fn(xb) - fn(xa)) * (x - xa) / (xb - xa))) for x, r in mid) > 1e-9:
                for s in (-1, 1):
                    a = WEDGE / 2 * s
                    pts = " ".join(f"({x:.9g} {r * math.cos(a):.9g} {r * math.sin(a):.9g})" for x, r in mid)
                    self.edges.add(f"  polyLine {self.v(xa, fn(xa), s)} {self.v(xb, fn(xb), s)} ({pts})")
        self._patch("front", f)
        self._patch("back", b)
        for name, (i, j) in (("xlo", (0, 3)), ("xhi", (1, 2)), ("lower", (0, 1)), ("upper", (3, 2))):
            p = (sides or {}).get(name)
            if p:
                self._patch(p, [f[i], f[j], b[j], b[i]])
        # cell centres in the order blockMesh numbers them: x runs first, then r
        ex, er = _spread(nx, gx), _spread(nr, gr)
        x = xa + (xb - xa) * 0.5 * (ex[1:] + ex[:-1])
        eta = 0.5 * (er[1:] + er[:-1])
        lo, up = np.array([lower(t) for t in x]), np.array([upper(t) for t in x])
        self.centres.append((np.tile(x, nr), (lo + np.outer(eta, up - lo)).ravel()))

    def _patch(self, name, face):
        self.patches.setdefault(name, []).append(face)

    def text(self, kinds):
        body = "\n".join(f"  {n} {{ type {kinds[n]}; faces ({' '.join('(' + ' '.join(map(str, q)) + ')' for q in p)}); }}" for n, p in self.patches.items())
        return of.foam_header("blockMeshDict") + "scale 1;\nvertices\n(\n" + "\n".join(f"  ({x:.9g} {y:.9g} {z:.9g})" for x, y, z in self.verts) + \
            "\n);\nblocks\n(\n" + "\n".join(self.blocks) + "\n);\nedges\n(\n" + "\n".join(sorted(self.edges)) + "\n);\nboundary\n(\n" + body + "\n);\n"


def _spread(n, g):
    """Node positions from 0 to 1 of n cells with last over first cell g."""
    if n == 1 or abs(g - 1) < 1e-12:
        return np.linspace(0, 1, n + 1)
    q = g ** (1 / (n - 1))
    return (q ** np.arange(n + 1) - 1) / (q ** n - 1)


def _stretch(first, length, growth=1.06):
    """Number of cells and last over first for cells that grow from `first` over `length`."""
    n = max(3, math.ceil(math.log(1 + length * (growth - 1) / first) / math.log(growth)))
    lo, hi = 1.0, 1.5
    for _ in range(80):
        q = 0.5 * (lo + hi)
        lo, hi = (q, hi) if first * (q ** n - 1) / (q - 1) < length else (lo, q)
    return n, q ** (n - 1)


KINDS = dict(front="wedge", back="wedge", inlet="patch", plate="wall", nozzle="wall", outlet="patch", side="patch")


def _plume_blocks(m, x0, re, dx, dr, n_core, fine_length, fine_width, length, width):
    """Blocks behind an exit of radius re at x0: core in line with the nozzle, shear and ambient region."""
    n1 = round(fine_length / dx)
    n2, g2 = _stretch(dx, length - fine_length)
    nr1 = max(2, round((fine_width - re) / dr))
    nr2, gr2 = _stretch(dr, width - fine_width)
    flat = lambda r: (lambda x: r)  # noqa: E731
    x1, x2 = x0 + fine_length, x0 + length
    for a, b, nx, g in ((x0, x1, n1, 1.0), (x1, x2, n2, g2)):
        for lo, up, nr, gr, side in ((0.0, re, n_core, 1.0, None), (re, fine_width, nr1, 1.0, None), (fine_width, width, nr2, gr2, "side")):
            s = {"upper": side} if side else {}
            if a == x0 and lo > 0:
                s["xlo"] = "plate"
            if b == x2:
                s["xhi"] = "outlet"
            m.block([a, b], flat(lo), flat(up), nx, nr, g, gr, s)


# ---------------------------------------------------------------- case files

def _field(obj, cls, dims, values, patches):
    kind = "vector" if cls == "volVectorField" else "scalar"
    body = "\n".join(map(str, values)) if not isinstance(values, str) else None
    inner = f"uniform {values}" if body is None else f"nonuniform List<{kind}>\n{len(values)}\n(\n{body}\n)"
    return of.foam_header(obj, cls) + f"dimensions [{dims}];\ninternalField {inner};\nboundaryField\n{{\n" + \
        "\n".join(f"  {p} {{ {v} }}" for p, v in patches) + "\n}\n"


def _case(m, gas, p_amb, T_amb, init, inlet, dt, end, axis_y, x_axis, name, meta, planes):
    """The files every case shares. gas: (gamma, R). init: (p, T, axial and radial speed) per cell. inlet: boundary entries for p, T, U and (k, omega)."""
    gamma, R = gas
    p, T, u, v = init
    steps = round(end / dt)
    every = max(1, steps // SAMPLES)
    k_in, om_in = inlet["k"], inlet["omega"]
    k_amb, om_amb = 1e-2, 1e-2 / (10 * MU / (p_amb / (R * T_amb)))
    zero = "type zeroGradient;"
    wedge = [("front", "type wedge;"), ("back", "type wedge;")]
    walls = '"(plate|nozzle)"'
    far = f"type waveTransmissive; field p; psi thermo:psi; gamma {gamma:.9g}; fieldInf {p_amb:.9g}; lInf {meta['far']:.9g}; value uniform {p_amb:.9g};"
    back = lambda v: f"type inletOutlet; inletValue uniform {v:.6g}; value uniform {v:.6g};"  # noqa: E731
    scal = lambda a: [f"{v:.7g}" for v in a]  # noqa: E731
    files = {
        "system/blockMeshDict": m.text(KINDS),
        "system/controlDict": of.foam_header("controlDict")
        + f"application rhoCentralFoam;\nstartFrom latestTime;\nstartTime 0;\nstopAt endTime;\nendTime {steps * dt:.9g};\ndeltaT {dt:.9g};\n"
          f"writeControl timeStep;\nwriteInterval {max(1, steps // 8)};\npurgeWrite 2;\nwriteFormat binary;\nwritePrecision 9;\ntimeFormat general;\n"
          "timePrecision 9;\nrunTimeModifiable true;\nfunctions\n{\n"
          f"  axis {{ type sets; libs (sampling); writeControl timeStep; writeInterval {every}; interpolationScheme cell; setFormat raw; fields (p);\n"
          f"    sets {{ line {{ type midPoint; axis x; start ({x_axis[0]:.9g} {axis_y:.9g} 0); end ({x_axis[1]:.9g} {axis_y:.9g} 0); }} }} }}\n"
        + "".join(f"  {n} {{ type surfaceFieldValue; libs (fieldFunctionObjects); writeControl timeStep; writeInterval {every}; log false; writeFields false; "
                  f"regionType patch; name {n}; operation sum; fields (phi); }}\n" for n in ("inlet",))
        + planes.replace("@EVERY@", str(max(1, steps // PLANES))) + "\n}\n",
        "system/fvSchemes": of.foam_header("fvSchemes") + """fluxScheme Kurganov;
ddtSchemes { default Euler; }
gradSchemes { default Gauss linear; }
divSchemes { default none; div(tauMC) Gauss linear; div(phi,k) bounded Gauss upwind; div(phi,omega) bounded Gauss upwind; }
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; reconstruct(rho) vanLeer; reconstruct(U) vanLeerV; reconstruct(T) vanLeer; }
snGradSchemes { default corrected; }
wallDist { method meshWave; }
""",
        "system/fvSolution": of.foam_header("fvSolution") + """solvers {
  "(rho|rhoU|rhoE)" { solver diagonal; }
  "(U|e|k|omega)" { solver smoothSolver; smoother symGaussSeidel; nSweeps 2; tolerance 1e-10; relTol 0.01; }
}
""",
        "constant/thermophysicalProperties": of.foam_header("thermophysicalProperties") + f"""thermoType {{ type hePsiThermo; mixture pureMixture; transport const;
  thermo hConst; equationOfState perfectGas; specie specie; energy sensibleInternalEnergy; }}
mixture {{ specie {{ molWeight {8314.46261815324 / R:.10g}; }} thermodynamics {{ Cp {gamma * R / (gamma - 1):.10g}; Hf 0; }}
  transport {{ mu {MU:.6g}; Pr 0.7; }} }}
""",
        "constant/turbulenceProperties": of.foam_header("turbulenceProperties")
        + "simulationType RAS;\nRAS { RASModel kOmegaSST; turbulence on; printCoeffs on; }\n",
        "0/p": _field("p", "volScalarField", "1 -1 -2 0 0 0 0", scal(p), wedge + [("inlet", inlet["p"]), (walls, zero), ('"(outlet|side)"', far)]),
        "0/T": _field("T", "volScalarField", "0 0 0 1 0 0 0", scal(T), wedge + [("inlet", inlet["T"]), (walls, zero), ('"(outlet|side)"', back(T_amb))]),
        "0/U": _field("U", "volVectorField", "0 1 -1 0 0 0 0", [f"({a:.7g} {b:.7g} 0)" for a, b in zip(u, v)], wedge + [
            ("inlet", inlet["U"]), (walls, "type slip;"), ('"(outlet|side)"', "type pressureInletOutletVelocity; value uniform (0 0 0);")]),
        "0/k": _field("k", "volScalarField", "0 2 -2 0 0 0 0", f"{k_amb:.6g}", wedge + [
            ("inlet", f"type fixedValue; value uniform {k_in:.6g};"), (walls, zero), ('"(outlet|side)"', back(k_amb))]),
        "0/omega": _field("omega", "volScalarField", "0 0 -1 0 0 0 0", f"{om_amb:.6g}", wedge + [
            ("inlet", f"type fixedValue; value uniform {om_in:.6g};"), (walls, zero), ('"(outlet|side)"', back(om_amb))]),
        "0/nut": _field("nut", "volScalarField", "0 2 -1 0 0 0 0", "0", wedge + [
            ("inlet", "type calculated; value uniform 0;"), (walls, zero), ('"(outlet|side)"', "type calculated; value uniform 0;")]),
        "0/alphat": _field("alphat", "volScalarField", "1 -1 -1 0 0 0 0", "0", wedge + [
            ("inlet", "type calculated; value uniform 0;"), (walls, zero), ('"(outlet|side)"', "type calculated; value uniform 0;")]),
    }
    stages = [of.Stage(["blockMesh"]), of.Stage(["checkMesh"]), of.Stage(["decomposePar"]), of.Stage(["rhoCentralFoam"], parallel=True, solver=True)]
    return of.Case(name, files, stages, m.cells, steps * dt, dt, meta=meta)


def _turbulence(speed, size):
    k = 1.5 * (0.01 * speed) ** 2           # 1 % turbulence at the inlet, mixing length 7 % of the size
    return k, math.sqrt(k) / (0.09 ** 0.25 * 0.07 * size)


def _pictures():
    return fields.surfaces([("plume", (0, 0, 0), (0, 0, 1))])


def build_jet(j, cells, passes=8.0, name="jet", turbulence=True, limiter=None):
    """A free jet with `cells` cells across the exit diameter. The run lasts `passes` times the passage of the domain at the exit speed.
    turbulence False leaves the turbulence model out. limiter replaces van Leer in the reconstruction (Minmod is the one that smears most)."""
    p, T, u = j.exit()
    dx, re = j.d / cells, j.d / 2
    m = _Mesh()
    _plume_blocks(m, 0.0, re, dx, dx, round(cells / 2), j.fine_length * j.d, j.fine_width * j.d, j.length * j.d, j.width * j.d)
    text_inlet = m.patches.setdefault("inlet", [])
    b = m.index
    f = [b[(0.0, 0.0, 0)], b[(0.0, round(re, 10), -1)], b[(0.0, round(re, 10), 1)], b[(0.0, 0.0, 0)]]
    text_inlet.append(f)
    x, r = (np.concatenate(a) for a in zip(*m.centres))
    jet = r < re
    init = (np.where(jet & (x < j.d), p, j.p_amb), np.where(jet & (x < j.d), T, T_AMB), np.where(jet & (x < j.d), u, 0.0), 0 * x)
    k, om = _turbulence(u, j.d)
    inlet = dict(p=f"type fixedValue; value uniform {p:.9g};", T=f"type fixedValue; value uniform {T:.9g};", U=f"type fixedValue; value uniform ({u:.9g} 0 0);",
                 k=k, omega=om)
    dt = float(f"{COURANT * dx / top_speed(j.gamma, j.R, j.T0, 8.0):.2g}")
    meta = dict(kind="jet", jet=asdict(j), cells_across=cells, x_exit=0.0, d_exit=j.d, far=j.width * j.d)
    case = _case(m, (j.gamma, j.R), j.p_amb, T_AMB, init, inlet, dt, passes * j.length * j.d / u, 0.5 * dx, (0.0, j.length * j.d), name, meta, _pictures())
    if not turbulence:
        meta["turbulence"] = False
        case.files["constant/turbulenceProperties"] = of.foam_header("turbulenceProperties") + "simulationType laminar;\n"
    if limiter:
        meta["limiter"] = limiter
        case.files["system/fvSchemes"] = case.files["system/fvSchemes"].replace("vanLeerV", limiter + "V").replace("vanLeer;", limiter + ";")
    return case


def build_nozzle(contour, p0, T0, gamma, R, p_amb, cells, passes=12.0, name="nozzle", startup=None):
    """A thrust chamber and its plume. `cells`: across the exit radius, the same number across the throat. The chamber starts three
    radii ahead of the convergent, as in the fast solver. The run lasts `passes` times the passage of 10 exit diameters at the exit speed.

    startup: (ramp seconds, run seconds, frames) makes a start-up run instead. The gas is still and at ambient pressure everywhere, the total
    pressure at the inlet rises in a straight line over the ramp to p0, and `frames` field pictures are written for a video."""
    from bsep_sim.cfd import euler2d
    x0, xe = euler2d._x_start(contour), float(contour.x_exit)
    wall = lambda x: float(contour.radius(x))  # noqa: E731
    re, d = wall(xe), 2 * wall(xe)
    dr = re / cells
    dx = 1.5 * dr
    m = _Mesh()
    parts = [x0, 0.0, xe]                  # contours have their throat at x = 0
    for i, (a, b) in enumerate(zip(parts[:-1], parts[1:])):
        xs = [float(v) for v in np.linspace(a, b, 160)]
        m.block(xs, lambda x: 0.0, wall, max(4, round((b - a) / dx)), cells, sides=dict(upper="nozzle", **({"xlo": "inlet"} if i == 0 else {})))
    inside = len(m.centres)
    _plume_blocks(m, xe, re, dx, dr, cells, 5 * d, 1.25 * d, 10 * d, 5 * d)
    x, r = (np.concatenate(a) for a in zip(*m.centres))
    mach = np.zeros_like(x)
    n = sum(len(c[0]) for c in m.centres[:inside])
    rt = min(wall(v) for v in np.linspace(x0, xe, 2000))
    area = {v: (wall(v) / rt) ** 2 for v in np.unique(x[:n])}
    M = {v: euler2d._mach_from_area(max(q, 1.0), gamma, v < 0) for v, q in area.items()}
    mach[:n] = [M[v] for v in x[:n]]
    core = (np.arange(len(x)) >= n) & (r < re) & (x < xe + d)
    mach_e = float(euler2d._mach_from_area((re / rt) ** 2, gamma, False))
    mach[core] = mach_e
    gas = (np.arange(len(x)) < n) | core
    f = 1 + (gamma - 1) / 2 * mach ** 2
    T = np.where(gas, T0 / f, T_AMB)
    q = np.where(gas, mach * np.sqrt(gamma * R * T), 0.0)
    slope = np.zeros_like(x)            # velocity along the cone that runs with the wall. Without it the start leaves a void behind the throat
    h = 1e-5
    s = {v: (wall(min(v + h, xe)) - wall(max(v - h, x0))) / (min(v + h, xe) - max(v - h, x0)) / wall(v) for v in np.unique(x[:n])}
    slope[:n] = [s[v] for v in x[:n]] * r[:n]
    slope[core] = s[max(s)] * r[core]
    c = 1 / np.sqrt(1 + slope ** 2)
    init = (np.where(gas, p0 * f ** (-gamma / (gamma - 1)), p_amb), T, q * c, q * slope * c)
    ue = mach_e * math.sqrt(gamma * R * T0 / (1 + (gamma - 1) / 2 * mach_e ** 2))
    k, om = _turbulence(float(init[2][0]), 2 * wall(x0))
    # static values of the chamber Mach number, about 0.1, with the speed free. Total-pressure inlets run away beside the axis, and the
    # total pressure here follows the chamber Mach number, 0.02 % for 1 % of mass flow
    inlet = dict(p=f"type fixedValue; value uniform {init[0][0]:.9g};", T=f"type fixedValue; value uniform {T[0]:.9g};",
                 U="type zeroGradient;", k=k, omega=om)
    dt = float(f"{COURANT * min(dx, 1.5 * rt / cells) / top_speed(gamma, R, T0, 5.0):.2g}")
    end = passes * 10 * d / ue
    extra = ""
    if startup:
        ramp, end, frames = startup
        if not 0 < ramp < 0.5 * end or not 10 <= frames <= 1000:
            raise of.OpenFOAMError("a start-up needs a ramp shorter than half the run, and 10 to 1000 frames")
        # A reservoir behind the inlet: total pressure ramped up to p0, total temperature T0. A set static pressure, as the settled plume
        # case uses, rang in the chamber during the start-up and ended in a negative temperature (demo engine, 0.74 ms).
        both = f"gamma {gamma:.9g}; psi thermo:psi; U U; phi phi;"
        inlet.update(p=f"type uniformTotalPressure; p0 table ((0 {p_amb:.9g}) ({ramp:.9g} {p0:.9g})); {both} rho none; value uniform {p_amb:.9g};",
                     T=f"type totalTemperature; T0 uniform {T0:.9g}; {both} value uniform {T_AMB:.9g};",
                     U="type pressureInletOutletVelocity; value uniform (0 0 0);")
        init = (np.full_like(x, p_amb), np.full_like(x, T_AMB), 0 * x, 0 * x)
        extra = "\n" + _movie_plane(max(1, round(end / dt) // frames))
    meta = dict(kind="nozzle_plume", gas=dict(p0=p0, T0=T0, gamma=gamma, R=R, p_amb=p_amb), cells_across=2 * cells, x_exit=xe, d_exit=d, r_throat=rt,
                r_last=wall(float(x[:n].max())), x_start=x0, far=5 * d)
    planes = _pictures() + "\n" + _exit_plane(xe - 0.25 * dx) + "\n" + WALL + extra
    if startup:
        meta["startup"] = dict(ramp=ramp, frames=frames, x_wall=[float(v) for v in np.linspace(x0, xe, 121)])
        meta["startup"]["r_wall"] = [wall(v) for v in meta["startup"]["x_wall"]]
    return _case(m, (gamma, R), p_amb, T_AMB, init, inlet, dt, end, 0.5 * dr, (x0, xe + 10 * d), name, meta, planes)


# pressure on the nozzle wall, one value a face
WALL = ("  wallRaw { type surfaces; libs (sampling); writeControl timeStep; writeInterval @EVERY@; surfaceFormat raw; interpolationScheme cell; fields (p);\n"
        "    surfaces { wall { type patch; patches (nozzle); interpolate false; } } }")


def _exit_plane(x):
    """Pressure, velocity and temperature on a plane just ahead of the exit, for the mass flow and thrust."""
    return ("  exitRaw { type surfaces; libs (sampling); writeControl timeStep; writeInterval @EVERY@; surfaceFormat raw; interpolationScheme cell; fields (p U T);\n"
            f"    surfaces {{ exit {{ type cuttingPlane; point ({x:.9g} 0 0); normal (1 0 0); interpolate false; }} }} }}")


def _movie_plane(every):
    """Pressure, velocity and temperature on the cut through the axis, kept for every frame of a start-up video."""
    return (f"  movie {{ type surfaces; libs (sampling); writeControl timeStep; writeInterval {every}; surfaceFormat raw; interpolationScheme cell; fields (p U T);\n"
            "    surfaces { cut { type cuttingPlane; point (0 0 0); normal (0 0 1); interpolate false; } } }")


def from_engine(res, cells, **kw):
    """The nozzle and plume of an analysed engine, with the gas of the fast solver (euler2d.from_engine)."""
    from bsep_sim.thermochem import cea
    cfg, o = res.config, res.config.operating
    tr = cea.chamber_transport(o.pc, o.of, cfg.chamber.eps, o.ipa_dfh_source, frozen=True, fuel_T=o.fuel_T, **o.prop)
    R = 8314.462618 / res.perf.mw_chamber
    return build_nozzle(res.contour, float(o.pc), float(res.perf.tc * o.eta_cstar ** 2), float(tr.cp / (tr.cp - R)), float(R), float(o.p_amb), cells, **kw)


def from_config(config, cells, startup=None):
    """The nozzle and plume of an engine config (file path or EngineConfig), with the answers that the run is compared with: the 1-D mass flow, and mass flow and
    thrust of the 2-D solver without friction. The walls of the case are frictionless, so a nozzle that separates is not judged."""
    from pathlib import Path

    from bsep_sim.cfd import euler2d
    from bsep_sim.engine import io
    from bsep_sim.engine.analysis import analyze
    cfg = io.load(config) if isinstance(config, (str, Path)) else config
    res = analyze(cfg.model_copy(update=dict(structures=None, transient=None, losses=None)), run_regen=False)
    case = from_engine(res, cells, passes=6.0, name="nozzle_startup" if startup else "nozzle_plume", startup=startup)
    s = euler2d.from_engine(res, quality="fast").summary
    split = res.summary.get("nozzle_separated")
    case.meta["flow_2d"] = dict(mdot=float(s["mdot"]), thrust_vac=float(s["thrust_vac"]))
    case.meta["separated"] = None if split is None else bool(split)
    return case


# ---------------------------------------------------------------- read back

def axis_profiles(folder):
    """(times, x, p) of the pressure along the axis, p with one row per time."""
    base = Path(folder) / "postProcessing/axis"
    out = {}
    for f in base.glob("*/line*p*"):
        out[float(f.parent.name)] = f
    if not out:
        raise of.OpenFOAMError(f"no results yet in {folder}: the axis pressure has not been written")
    t, rows, x = [], [], None
    for k in sorted(out):
        a = np.array(of.read_table(out[k]))
        if x is None:
            x = a[:, 0]
        if len(a) == len(x):                # the newest file can still be incomplete
            t.append(k)
            rows.append(a[:, 1])
    return np.array(t), x, np.array(rows)


# Seen on the axis of 12 measured jets and the demo plume: internal shocks up to 0.44 of the largest rise, first main shocks down to 0.39, against
# the rule's 0.5 (docs/verification/plume-cfd.md). A rise this close to the rule may be either
DOUBT = 0.15


def _axis_rises(x, p, x_exit):
    """(place, rise of ln p) of every rise of the axis pressure behind the exit, from a minimum to the next maximum. The place is the steepest point."""
    use = x > x_exit
    x, q = x[use], np.log(np.maximum(p[use], 1e-6))
    rises, low = [], 0
    for i in range(1, len(q)):
        if q[i] < q[i - 1]:                 # falling: a rise that ended at i - 1 is complete
            if q[i - 1] > q[low]:
                rises.append((low, i - 1))
            low = i
    if len(q) and q[-1] > q[low]:
        rises.append((low, len(q) - 1))
    out = []
    for a, b in rises:
        k = a + int(np.argmax(np.diff(q[a:b + 1]) / np.diff(x[a:b + 1])))
        out.append((float(0.5 * (x[k] + x[k + 1])), float(q[b] - q[a])))
    return out


def shock_position(x, p, x_exit, p_amb, share=0.5, near=None):
    """x of the first main shock on the axis behind the exit, or None. Every rise of the pressure from a minimum to the next maximum is
    taken. The first one with at least `share` of the largest rise of ln p counts, if that is more than a factor of two, and its place is
    the steepest point. The weaker rise that a conical nozzle sends to the axis from the end of its throat arc is passed over.
    `shock_doubt` says when the choice was a close one.

    With `near`, the rise by more than a factor of two whose steepest point is closest to `near` counts. A single sample of an unsteady
    plume can have a second shock more than twice as strong as the first, so `read` picks the shock on the time average and follows it."""
    rises = _axis_rises(x, p, x_exit)
    top = max((s for _, s in rises), default=0.0)
    if not rises or top < math.log(2):
        return None
    if near is not None:
        return min((v for v, s in rises if s >= math.log(2)), key=lambda v: abs(v - near))
    return next(v for v, s in rises if s >= share * top)


def shock_doubt(x, p, x_exit, d_exit, share=0.5, band=DOUBT):
    """Why the choice of `shock_position` was a close one, or None: a rise up to and including the chosen one lies within `band` of `share`."""
    rises = _axis_rises(x, p, x_exit)
    top = max((s for _, s in rises), default=0.0)
    if top < math.log(2):
        return None
    at = next(i for i, (_, s) in enumerate(rises) if s >= share * top)
    close = [(v, s / top) for v, s in rises[:at + 1] if abs(s / top - share) <= band]
    if not close:
        return None
    say = lambda v: f"{(v - x_exit) / d_exit:.2f}"  # noqa: E731
    return (f"the first shock is a close choice. {say(rises[at][0])} exit diameters was taken, and a rise counts from {share:.2f} of the largest one on. "
            + ". ".join(f"The rise at {say(v)} has {r:.2f}" for v, r in close))


def exit_integrals(folder, gas, r_exit, cells, r_last):
    """(mass flow, thrust in vacuum) at the exit, one row for each time kept in the second half of the run.

    The sampled plane holds the values of the last cells, which belong to the middle of those cells. There the wall has the radius `r_last`, less
    than `r_exit` in a nozzle that still opens. So the flow is summed over the area at `r_last`: cells are equal in radius, and each
    carries the ring between its edges. The wall from there to the exit adds the pressure of the outermost cell on the area between the two."""
    base = Path(folder) / "postProcessing/exitRaw"
    times = sorted((d for d in base.iterdir() if d.is_dir()), key=lambda d: float(d.name)) if base.is_dir() else []
    out = []
    for d in times[len(times) // 2:]:
        p, U, T = (fields._raw(d / f"{k}_exit.raw", n) for k, n in (("p", 4), ("U", 6), ("T", 4)))
        if p is None or U is None or T is None:
            continue
        r = np.hypot(p[:, 1], p[:, 2])
        use = r < r_exit
        r, p, u, T = r[use], p[use, 3], U[use, 3], T[use, 3]
        e = np.round(r / (r_exit / cells) - 0.5)
        area = math.pi * (r_last / cells) ** 2 * ((e + 1) ** 2 - e ** 2)
        rho = p / (gas["R"] * T)
        out.append(((rho * u * area).sum(), ((p + rho * u * u) * area).sum() + p[np.argmax(r)] * math.pi * (r_exit ** 2 - r_last ** 2)))
    if not out:
        raise of.OpenFOAMError(f"no results yet in {folder}: the exit plane has not been written")
    return np.array(out)


def wall_pressure(folder):
    """(x, p) along the nozzle wall, a mean over the times kept in the second half of the run, or None for a run made without it."""
    base = Path(folder) / "postProcessing/wallRaw"
    times = sorted((d for d in base.iterdir() if d.is_dir()), key=lambda d: float(d.name)) if base.is_dir() else []
    got = [a for d in times[len(times) // 2:] if (a := fields._raw(d / "p_wall.raw", 4)) is not None]
    if not got:
        return None
    got = [a[np.argsort(a[:, 0], kind="stable")] for a in got if len(a) == len(got[0])]
    return got[0][:, 0], np.mean([a[:, 3] for a in got], axis=0)


def read(folder):
    """Shock position of a jet or plume over the second half of the run, with the measured value, and for a nozzle the mass flow and
    thrust. `not_checked` says why a run cannot be judged."""
    job = of.status(folder)
    meta = job["meta"]
    jet = meta["kind"] == "jet"
    p_amb = meta["jet"]["p_amb"] if jet else meta["gas"]["p_amb"]
    t, x, p = axis_profiles(folder)
    late = t > 0.5 * job["end"]
    main = shock_position(x, p[late].mean(0), meta["x_exit"], p_amb) if late.any() else None
    pos = np.array([v if (v := shock_position(x, q, meta["x_exit"], p_amb, near=main)) is not None else math.nan for q in p[late]])
    pos = (pos - meta["x_exit"]) / meta["d_exit"]
    why = None
    if not np.isfinite(p).all():
        why = "the solution has values that are not numbers"
    elif job["state"] != "finished":
        why = f"the run is {job['state']}, it has not finished"
    elif late.sum() < 20:
        why = f"the run holds {int(late.sum())} of the 20 samples needed in its second half"
    res = dict(name=job["name"], cells=job["cells"], cells_across=meta["cells_across"], steps=round(job["time"] / job["dt"]), end=job["time"], state=job["state"],
               samples=int(late.sum()), shock_share=float(np.isfinite(pos).mean()) if len(pos) else 0.0, solver_seconds=job["solver_seconds"],
               nprocs=job["nprocs"], core_seconds_per_cell_iteration=of.measured_rate(job), peak_rss_gb=job.get("peak_rss_gb"))
    good = np.isfinite(pos)
    if good.any():
        h = len(pos) // 2
        halves = [float(np.nanmean(q)) if np.isfinite(q).any() else math.nan for q in (pos[:h], pos[h:])] if h else [math.nan] * 2
        res.update(shock_over_d=float(np.nanmean(pos)), shock_swing=float(np.nanmax(pos) - np.nanmin(pos)), halves_differ=abs(halves[1] / halves[0] - 1))
    if jet:
        j = Jet(**meta["jet"])
        m = measured_shock(j.mach, j.ratio)
        res.update(measured_over_d=m, wavelength_fit_over_d=wavelength_fit(j.mach, j.ratio), mean_axis_p=[float(v) for v in p[late].mean(0) / p_amb],
                   axis_x_over_d=[float(v) for v in x / j.d])
    else:
        r_last = meta.get("r_last")
        if r_last is None:
            why = why or "the case was written by an older version, which did not keep the wall radius needed for its mass flow and thrust. Make the case again"
        q = exit_integrals(folder, meta["gas"], meta["d_exit"] / 2, meta["cells_across"] // 2, r_last or meta["d_exit"] / 2)
        res.update(mdot=float(q[:, 0].mean()), thrust_vac=float(q[:, 1].mean()), thrust=float(q[:, 1].mean() - p_amb * math.pi * meta["d_exit"] ** 2 / 4),
                   mdot_swing=float(np.ptp(q[:, 0]) / q[:, 0].mean()))
        g = [h[:, 1].mean() / h[:, 0].mean() for h in (q[:len(q) // 2], q[len(q) // 2:]) if len(h)]
        if len(q) > 1:                                  # third against fourth quarter of the run, each by itself
            a, b = q[:len(q) // 2].mean(0), q[len(q) // 2:].mean(0)
            res.update(mdot_halves=float(abs(b[0] / a[0] - 1)), thrust_vac_halves=float(abs(b[1] / a[1] - 1)))
        w = wall_pressure(folder)
        if w is not None:                               # sampled often enough to compare the halves
            res.update(thrust_halves=float(abs(g[-1] / g[0] - 1)), plane_samples=len(q), wall_x=[float(v) for v in w[0]], wall_p_over_pc=[float(v) for v in w[1] / meta["gas"]["p0"]])
        if "flow_2d" in meta:
            res.update(mdot_1d=mdot_1d(meta), mdot_2d=meta["flow_2d"]["mdot"], thrust_vac_2d=meta["flow_2d"]["thrust_vac"], separated=meta["separated"])
        res.update(axis_x_over_d=[float(v) for v in (x - meta["x_exit"]) / meta["d_exit"]], mean_axis_p=[float(v) for v in p[late].mean(0) / p_amb])
    res["not_checked"] = why
    return dict(res, checks=checks(res))


def checks(res):
    """The checks of one run, from its result: shock_over_d, measured_over_d (jets), shock_share, halves_differ, not_checked."""
    jet, why, out = "measured_over_d" in res, res["not_checked"], {}
    if res.get("measured_over_d") and "shock_over_d" in res:
        v = res["shock_over_d"] / res["measured_over_d"] - 1
        out["shock_position"] = dict(value=v, limit=0.05, ok=abs(v) < 0.05)
    out["shock_in_every_sample"] = dict(value=res["shock_share"], limit=1.0, ok=res["shock_share"] == 1.0)
    if "halves_differ" in res:
        out["averaged_long_enough"] = dict(value=res["halves_differ"], limit=0.02, ok=res["halves_differ"] < 0.02)
    if "thrust_halves" in res:
        out["thrust_averaged_long_enough"] = dict(value=res["thrust_halves"], limit=0.001, ok=res["thrust_halves"] < 0.001)
    # a position is judged only when every sample has a shock and its average stands still
    loose = ("the shock is missing in some samples" if res["shock_share"] < 1.0 else
             None if out.get("averaged_long_enough", dict(ok=False))["ok"] else "the average has not settled")
    for k, c in out.items():
        stop = why or (loose if k == "shock_position" else None)
        c["status"] = "NOT CHECKED" if stop else "pass" if c["ok"] else "fail"
        if stop:
            c.update(ok=None, why=stop)
    if "mdot_2d" in res:                                # a nozzle of the user: the 2-D solver is the measure, and the shocks of the plume are no result to judge
        out = {}
        for k, name in (("mdot_halves", "mass_flow_averaged_long_enough"), ("thrust_vac_halves", "thrust_averaged_long_enough")):
            v = res.get(k)
            ok = None if why or v is None else v < 0.001
            out[name] = dict(value=v, limit=0.001, ok=ok, status="NOT CHECKED" if ok is None else "pass" if ok else "fail", **({"why": why or "too few samples"} if ok is None else {}))
        steady = all(c["ok"] for c in out.values())
        stop = why or ("the flow separates in this nozzle, and the walls of the case are frictionless, so it cannot show that" if res["separated"] else
                       "whether the flow separates in this nozzle is not known" if res["separated"] is None else
                       f"the limit holds from {JUDGED} cells across the exit, and this run has {res['cells_across']}" if res["cells_across"] < JUDGED else
                       None if steady else "the mass flow or the thrust was not averaged long enough")
        for k, name in (("mdot", "mass_flow_against_2_d"), ("thrust_vac", "vacuum_thrust_against_2_d")):
            v = res[k] / res[k + "_2d"] - 1
            out[name] = dict(value=v, limit=NEAR_2D, ok=None if stop else abs(v) < NEAR_2D, status="NOT CHECKED" if stop else "pass" if abs(v) < NEAR_2D else "fail", **({"why": stop} if stop else {}))
    out["mesh_change"] = dict(value=None, limit=0.03 if jet else 0.01, ok=None, status="NOT CHECKED", why="one run is one mesh. " + ("Run this nozzle again with more cells across and compare" if "mdot_2d" in res else "Compare two with tools/compare_plume.py"))
    return out


def predict(case):
    """What is known before a run: the measured shock position and the wavelength fit of a jet, or the 1-D mass flow of a nozzle."""
    m = case.meta
    if m["kind"] == "jet":
        j = Jet(**m["jet"])
        return dict(shock_over_d=measured_shock(j.mach, j.ratio), wavelength_over_d=wavelength_fit(j.mach, j.ratio))
    return dict(mdot_1d=mdot_1d(m), **({"mdot_2d": m["flow_2d"]["mdot"], "thrust_vac_2d": m["flow_2d"]["thrust_vac"]} if "flow_2d" in m else {}))


def mdot_1d(m):
    """Mass flow of a choked throat in 1-D flow, from the meta block of a nozzle case."""
    g = m["gas"]
    k = g["gamma"]
    return g["p0"] * math.sqrt(k / (g["R"] * g["T0"])) * (2 / (k + 1)) ** ((k + 1) / (2 * (k - 1))) * math.pi * m["r_throat"] ** 2


def monitor(folder, points=400):
    """Position of the first shock behind the exit against time."""
    m = of.status(folder)["meta"]
    p_amb = (m["jet"] if m["kind"] == "jet" else m["gas"])["p_amb"]
    t, x, p = axis_profiles(folder)
    keep = of.thin(list(range(len(t))), points)
    pos = [shock_position(x, p[i], m["x_exit"], p_amb) for i in keep]
    return dict(iteration=[float(t[i]) for i in keep], series=[
        dict(name="first shock", quantity="distance from the exit over the exit diameter", unit="-",
             values=[None if v is None else (v - m["x_exit"]) / m["d_exit"] for v in pos])])


def planes(folder):
    """(planes, density) of the field pictures. Pressures of this solver are in Pa already."""
    return [fields.Plane("plume", "Nozzle and plume, plane through the axis", (0, 1), ("x, mm", "r, mm"), lambda x, y: y >= 0)], 1.0
