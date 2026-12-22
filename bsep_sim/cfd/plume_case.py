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
SAMPLES = 400               # axis profiles written over a run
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


def measured_shock(mach, ratio):
    """Measured distance from the exit to the normal shock over the exit diameter, between the two nearest points of TR R-6 Fig 8."""
    with open(DATA, encoding="utf-8") as fh:
        pts = sorted((float(r["pj_over_pinf"]), float(r["l_over_dj"])) for r in csv.DictReader(fh) if abs(float(r["jet_mach"]) - mach) < 1e-6)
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
    """The files every case shares. gas: (gamma, R). init: (p, T, u) per cell. inlet: boundary entries for p, T, U and (k, omega)."""
    gamma, R = gas
    p, T, u = init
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
        + planes + "\n}\n",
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
        "0/U": _field("U", "volVectorField", "0 1 -1 0 0 0 0", [f"({v:.7g} 0 0)" for v in u], wedge + [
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


def build_jet(j, cells, passes=8.0, name="jet"):
    """A free jet with `cells` cells across the exit diameter. The run lasts `passes` times the passage of the domain at the exit speed."""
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
    init = (np.where(jet & (x < j.d), p, j.p_amb), np.where(jet & (x < j.d), T, T_AMB), np.where(jet & (x < j.d), u, 0.0))
    k, om = _turbulence(u, j.d)
    inlet = dict(p=f"type fixedValue; value uniform {p:.9g};", T=f"type fixedValue; value uniform {T:.9g};", U=f"type fixedValue; value uniform ({u:.9g} 0 0);",
                 k=k, omega=om)
    dt = float(f"{COURANT * dx / top_speed(j.gamma, j.R, j.T0, 8.0):.2g}")
    meta = dict(kind="jet", jet=asdict(j), cells_across=cells, x_exit=0.0, d_exit=j.d, far=j.width * j.d)
    return _case(m, (j.gamma, j.R), j.p_amb, T_AMB, init, inlet, dt, passes * j.length * j.d / u, 0.5 * dx, (0.0, j.length * j.d), name, meta, _pictures())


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


def shock_position(x, p, x_exit, p_amb):
    """x of the first strong compression on the axis behind the exit: the steepest rise of ln p ahead of the first pressure maximum
    above half the ambient pressure that follows the first minimum. None without one."""
    use = x > x_exit
    x, q = x[use], np.log(np.maximum(p[use], 1e-6))
    low = None
    for i in range(1, len(q) - 1):
        if low is None:
            if q[i] <= q[i - 1] and q[i] < q[i + 1]:
                low = i
        elif q[i] < q[low]:
            low = i
        elif q[i] >= q[i - 1] and q[i] > q[i + 1] and q[i] - q[low] > 0.7:
            s = np.diff(q[low:i + 1]) / np.diff(x[low:i + 1])
            k = int(np.argmax(s))
            return float(0.5 * (x[low + k] + x[low + k + 1]))
    return None
